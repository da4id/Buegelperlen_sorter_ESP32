# Trainingsmodus: eine Farbe nach der anderen durch die Maschine lassen und alle
# Messungen an die Datenbank schicken (server/api.php). Auf dem Gerät wird nichts
# ausgewertet, das macht train_model.py am PC (inkl. leere Löcher aussortieren).
# Server-Adresse und Geräteschlüssel in zugangsdaten.py (http, HTTPS braucht zu viel Speicher).
#
# Messlauf und Farbe werden direkt in der Datenbank angelegt, jede Perle geht sofort weg.
# Klappt das auch nach einer kurzen Pause nicht, kommt die Perle in offen.jsonl und wird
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
PAUSE_S = 3  # Wartezeit vor dem zweiten Sendeversuch

servoObj = servo.Servo()

messlaufId = None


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


# zwei Versuche mit kurzer Pause dazwischen
def _postMitWiederholung(daten):
    for versuch in range(2):
        if versuch:
            time.sleep(PAUSE_S)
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

    perle = 0
    scheibe.start()
    try:
        while anzahl is None or perle < anzahl:
            messungen = scheibe.miss()
            _sendePerle(farbeId, perle, messungen)
            print(name, perle, messungen[0], "|", _speicherInfo())
            perle += 1
            scheibe.weiter()
    except KeyboardInterrupt:
        print("Abgebrochen")

    print(name, ":", perle, "Perlen aufgezeichnet")
    nachsenden()


# schickt eine Perle; klappt das nicht, kommt sie in offen.jsonl (auch bei Ctrl-C mitten im Senden)
def _sendePerle(farbeId, perle, messungen):
    daten = {"aktion": "perlen", "farbe_id": farbeId, "perlen": [{"perle": perle, "messungen": messungen}]}
    try:
        _postMitWiederholung(daten)
    except KeyboardInterrupt:
        _speichereLokal(daten)
        raise
    except Exception:
        _speichereLokal(daten)
        print("Perle", perle, "in", OFFEN_DATEI, "gespeichert")


def _speichereLokal(daten):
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
                try:
                    _postMitWiederholung(json.loads(zeile))
                    gesendet += 1
                    continue
                except Exception as e:
                    print("Nachsenden abgebrochen:", e)
            rest.write(zeile)
            offen += 1
    os.remove(OFFEN_DATEI)
    if offen:
        os.rename(REST_DATEI, OFFEN_DATEI)
        print("Nachgesendet:", gesendet, "- noch offen:", offen, "-> später nochmals training.nachsenden()")
    else:
        os.remove(REST_DATEI)
        print("Nachgesendet:", gesendet, "- alles in der Datenbank")
