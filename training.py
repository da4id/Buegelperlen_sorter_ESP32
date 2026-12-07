# Trainingsmodus: eine Farbe nach der anderen durch die Maschine lassen und alle
# Messungen an die Datenbank schicken (server/api.php). Auf dem Gerät wird nichts
# ausgewertet, das macht train_model.py am PC (inkl. leere Löcher aussortieren).
# Server-Adresse und Geräteschlüssel in zugangsdaten.py (http, HTTPS braucht zu viel Speicher).
#
# Messlauf und Farbe werden direkt in der Datenbank angelegt, die Perlen gehen in Paketen
# zu 25 weg. Ist der Server nicht erreichbar, landen die Pakete in offen.jsonl und werden
# am Ende der Farbe, bei starteLauf/fortsetzen oder mit training.nachsenden() nachgeschickt.
#
# In main.py MODUS = "training" setzen, dann im (Web)REPL:
#   import training
#   training.starteLauf("schwarz-8", "erster Versuch")
#   training.lerneFarbe("leer", anzahl=50)       # Becher leer
#   training.lerneFarbe("gelb")                  # nur gelbe Perlen im Becher, beenden mit Ctrl-C
#   training.lerneFarbe("blau_hell", fach=5)     # eigener Ton, gleiches Fach wie blau
# nach einem Neustart im selben Messlauf weitermachen:
#   training.fortsetzen(6)
#   training.lerneFarbe("rot")
import esp32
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
REST_DATEI = "offen.tmp"
PERLEN_PRO_PAKET = 25  # pro Request bzw. pro Zeile in offen.jsonl

servoObj = servo.Servo()

messlaufId = None
puffer = []
netzOk = True  # nach einem gescheiterten Paket geht der Rest der Farbe direkt in die Datei


# gc.mem_free() kennt nur den Python-Speicher, HTTPS braucht den Systemspeicher
def _speicherInfo():
    frei = groesster = 0
    for gesamt, freiBereich, block, minimum in esp32.idf_heap_info(esp32.HEAP_DATA):
        frei += freiBereich
        groesster = max(groesster, block)
    return "Python frei %d KB, System frei %d KB, grösster Block %d KB" % (
        gc.mem_free() // 1024, frei // 1024, groesster // 1024)


def _post(daten):
    gc.collect()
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


# zwei Versuche, einzelne Timeouts kommen vor
def _postMitWiederholung(daten):
    for _ in range(2):
        start = time.ticks_ms()
        try:
            return _post(daten)
        except Exception as e:
            fehler = e
            print("Senden fehlgeschlagen nach %.1f s (%s):"
                  % (time.ticks_diff(time.ticks_ms(), start) / 1000, _speicherInfo()), e)
    raise fehler


def starteLauf(aufbau, bemerkung=""):
    global messlaufId
    try:
        antwort = _postMitWiederholung({
            "aktion": "lauf_start",
            "aufbau": aufbau,
            "gain": scheibe.colorObj.tcs.getGain(),
            "integration_ms": int(scheibe.colorObj.tcs.getIntegration_time() + 0.5),
            "bemerkung": bemerkung,
        })
    except Exception as e:
        print("Messlauf nicht gestartet:", e)
        return
    messlaufId = antwort["messlauf_id"]
    print("Messlauf", messlaufId, "gestartet")
    nachsenden()


# nach einem Neustart im bestehenden Messlauf weitermachen (Nummer aus starteLauf
# oder train_model.py --uebersicht); gibt es ihn nicht, lehnt der Server lerneFarbe ab
def fortsetzen(nummer):
    global messlaufId
    messlaufId = nummer
    print("Weitere Farben kommen in Messlauf", messlaufId)
    nachsenden()


# misst Loch für Loch bis anzahl erreicht ist oder Ctrl-C
def lerneFarbe(name, fach=None, anzahl=None):
    global netzOk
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
        farbeId = _postMitWiederholung(
            {"aktion": "farbe_start", "messlauf_id": messlaufId, "name": name, "fach": fach})["farbe_id"]
    except Exception as e:
        print("Farbe nicht gestartet:", e)
        return
    if fach is not None:
        servoObj.setBin(fach)

    netzOk = True
    perle = 0
    scheibe.start()
    try:
        while anzahl is None or perle < anzahl:
            messungen = scheibe.miss()
            puffer.append({"perle": perle, "messungen": messungen})
            if len(puffer) >= PERLEN_PRO_PAKET:
                _sendePaket(farbeId)
            print(name, perle, messungen[0])
            perle += 1
            scheibe.weiter()
    except KeyboardInterrupt:
        print("Abgebrochen")

    _sendePaket(farbeId)
    print(name, ":", perle, "Perlen aufgezeichnet")
    nachsenden()


# schickt die gesammelten Perlen; klappt das nicht, kommen sie in offen.jsonl
def _sendePaket(farbeId):
    global puffer, netzOk
    if not puffer:
        return
    daten = {"aktion": "perlen", "farbe_id": farbeId, "perlen": puffer}
    puffer = []
    if netzOk:
        try:
            _postMitWiederholung(daten)
            return
        except Exception:
            netzOk = False
            print("Server nicht erreichbar, die Perlen dieser Farbe kommen in", OFFEN_DATEI)
    with open(OFFEN_DATEI, "a") as f:
        f.write(json.dumps(daten) + "\n")


# lädt offen.jsonl Zeile für Zeile hoch; was nicht durchgeht, bleibt für den nächsten Versuch
def nachsenden():
    try:
        os.stat(OFFEN_DATEI)
    except OSError:
        return
    gesendet = offen = 0
    with open(OFFEN_DATEI) as quelle, open(REST_DATEI, "w") as rest:
        for zeile in quelle:
            if not offen:
                start = time.ticks_ms()
                try:
                    daten = json.loads(zeile)
                    _postMitWiederholung(daten)
                    gesendet += 1
                    print(len(daten["perlen"]), "Perlen hochgeladen in %.1f s"
                          % (time.ticks_diff(time.ticks_ms(), start) / 1000))
                    continue
                except Exception as e:
                    print("Hochladen abgebrochen:", e)
            rest.write(zeile)
            offen += 1
    os.remove(OFFEN_DATEI)
    if offen:
        os.rename(REST_DATEI, OFFEN_DATEI)
        print("Hochgeladen:", gesendet, "Pakete - noch offen:", offen, "-> später nochmals training.nachsenden()")
    else:
        os.remove(REST_DATEI)
        print("Hochgeladen:", gesendet, "Pakete - alles in der Datenbank")
