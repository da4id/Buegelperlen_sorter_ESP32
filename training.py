# Trainingsmodus: eine Farbe nach der anderen durch die Maschine lassen und alle
# Messungen an die Datenbank schicken (server/api.php). Auf dem Gerät wird nichts
# ausgewertet, das macht train_model.py am PC (inkl. leere Löcher aussortieren).
# Server-Adresse und Schlüssel in zugangsdaten.py.
#
# In main.py MODUS = "training" setzen, dann im (Web)REPL:
#   import training
#   training.starteLauf("schwarz-8", "erster Versuch")
#   training.lerneFarbe("leer", anzahl=50)       # Becher leer
#   training.lerneFarbe("gelb")                  # nur gelbe Perlen im Becher, beenden mit Ctrl-C
#   training.lerneFarbe("blau_hell", fach=5)     # eigener Ton, gleiches Fach wie blau
import gc
import json
import os
import time

import scheibe
import servo

try:
    import requests
except ImportError:
    import urequests as requests

try:
    import zugangsdaten
except ImportError:
    raise ImportError("zugangsdaten.py fehlt: Vorlage zugangsdaten.example.py kopieren und ausfüllen")

OFFEN_DATEI = "offen.jsonl"
PERLEN_PRO_POST = 10  # jede HTTPS-Verbindung kostet auf dem ESP32 viel Speicher und 1-3 s

servoObj = servo.Servo()

messlaufId = None
fehlerInFolge = 0
puffer = []


def _post(daten):
    gc.collect()  # der TLS-Handshake braucht viel zusammenhängenden Speicher
    kopf = {"X-Api-Key": zugangsdaten.API_KEY}
    try:
        r = requests.post(zugangsdaten.API_URL, json=daten, headers=kopf, timeout=10)
    except TypeError:  # ältere urequests kennen kein timeout
        r = requests.post(zugangsdaten.API_URL, json=daten, headers=kopf)
    try:
        if r.status_code != 200:
            raise OSError("HTTP %d: %s" % (r.status_code, r.text))
        return r.json()
    finally:
        r.close()  # sonst bleiben Sockets offen und der Speicher läuft voll


def starteLauf(aufbau, bemerkung=""):
    global messlaufId
    try:
        antwort = _post({
            "aktion": "lauf_start",
            "aufbau": aufbau,
            "gain": scheibe.colorObj.tcs.getGain(),
            "integration_ms": int(scheibe.colorObj.tcs.getIntegration_time() + 0.5),
            "bemerkung": bemerkung,
        })
    except Exception as e:
        print("Server nicht erreichbar, Messlauf nicht gestartet:", e)
        return
    messlaufId = antwort["messlauf_id"]
    print("Messlauf", messlaufId, "gestartet")
    nachsenden()


# misst Loch für Loch und schickt alles an die Datenbank, bis anzahl erreicht ist oder Ctrl-C
def lerneFarbe(name, fach=None, anzahl=None):
    if messlaufId is None:
        print("Zuerst starteLauf(...) aufrufen")
        return
    if name == "leer":
        fach = None
        if anzahl is None:
            anzahl = 50
    elif fach is None:
        fach = servoObj.getBinNrByColor(name)
        if fach < 0:
            print("Fach angeben, z.B. lerneFarbe('%s', fach=5)" % name)
            return

    try:
        farbeId = _post({"aktion": "farbe_start", "messlauf_id": messlaufId, "name": name, "fach": fach})["farbe_id"]
    except Exception as e:
        print("Server nicht erreichbar, Farbe nicht gestartet:", e)
        return
    if fach is not None:
        servoObj.setBin(fach)

    perle = 0
    scheibe.start()
    try:
        while anzahl is None or perle < anzahl:
            messungen = scheibe.miss()
            _sendePerle(farbeId, perle, messungen)
            print(name, perle, messungen[0])
            perle += 1
            scheibe.weiter()
    except KeyboardInterrupt:
        print("Abgebrochen")

    _sendePuffer(farbeId)
    print(name, ":", perle, "Perlen aufgezeichnet")
    nachsenden()


# sammelt Perlen und schickt sie paketweise
def _sendePerle(farbeId, perle, messungen):
    puffer.append({"perle": perle, "messungen": messungen})
    if len(puffer) >= PERLEN_PRO_POST:
        _sendePuffer(farbeId)


def _sendePuffer(farbeId):
    global fehlerInFolge, puffer
    if not puffer:
        return
    daten = {"aktion": "perlen", "farbe_id": farbeId, "perlen": puffer}
    puffer = []
    # nach 3 Fehlern in Folge nicht mehr bei jedem Paket aufs Timeout warten
    if fehlerInFolge < 3:
        for _ in range(2):  # einzelne Timeouts: einmal sofort wiederholen
            start = time.ticks_ms()
            try:
                _post(daten)
                fehlerInFolge = 0
                print(len(daten["perlen"]), "Perlen gesendet in %.1f s" % (time.ticks_diff(time.ticks_ms(), start) / 1000))
                return
            except Exception as e:
                print("Senden fehlgeschlagen nach %.1f s (frei: %d Bytes):"
                      % (time.ticks_diff(time.ticks_ms(), start) / 1000, gc.mem_free()), e)
        fehlerInFolge += 1
        print("Paket lokal gespeichert, wird später nachgesendet")
    with open(OFFEN_DATEI, "a") as f:
        f.write(json.dumps(daten) + "\n")


def nachsenden():
    global fehlerInFolge
    fehlerInFolge = 0
    try:
        with open(OFFEN_DATEI) as f:
            zeilen = f.readlines()
    except OSError:
        return
    gesendet = 0
    for zeile in zeilen:
        try:
            _post(json.loads(zeile))
        except Exception as e:
            print("Nachsenden fehlgeschlagen:", e)
            break
        gesendet += 1
    rest = zeilen[gesendet:]
    if rest:
        with open(OFFEN_DATEI, "w") as f:
            for zeile in rest:
                f.write(zeile)
    else:
        os.remove(OFFEN_DATEI)
    print("Nachgesendet:", gesendet, "- noch offen:", len(rest))

