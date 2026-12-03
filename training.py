# Trainingsmodus: eine Farbe nach der anderen durch die Maschine lassen und alle
# Messungen an die Datenbank schicken (server/api.php). Das Modell wird danach am
# PC mit train_model.py gerechnet. Server-Adresse und Schlüssel in zugangsdaten.py.
#
# In main.py MODUS = "training" setzen, dann im (Web)REPL:
#   import training
#   training.starteLauf("schwarz-8", "erster Versuch")
#   training.lerneFarbe("leer", anzahl=50)           # Becher leer
#   training.lerneFarbe("gelb")                      # nur gelbe Perlen im Becher
#   training.lerneFarbe("blau_hell", fach=5)         # eigener Ton, gleiches Fach wie blau
#   training.lerneFarbe("schwarz", stoppNachLeer=0)  # kein Auto-Stopp, beenden mit Ctrl-C
import json
import os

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

LEER_DATEI = "leer.json"
OFFEN_DATEI = "offen.jsonl"

servoObj = servo.Servo()

messlaufId = None
fehlerInFolge = 0


def _post(daten):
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


def lerneFarbe(name, fach=None, anzahl=None, stoppNachLeer=10):
    if messlaufId is None:
        print("Zuerst starteLauf(...) aufrufen")
        return
    istLeerLauf = name == "leer"
    if istLeerLauf:
        fach = None
        if anzahl is None:
            anzahl = 50
    elif fach is None:
        fach = servoObj.getBinNrByColor(name)
        if fach < 0:
            print("Fach angeben, z.B. lerneFarbe('%s', fach=5)" % name)
            return

    leer = None if istLeerLauf else _ladeLeer()
    if leer is None and not istLeerLauf and stoppNachLeer:
        print("Keine Leer-Referenz (zuerst lerneFarbe('leer')), Auto-Stopp aus. Beenden mit Ctrl-C.")

    try:
        farbeId = _post({"aktion": "farbe_start", "messlauf_id": messlaufId, "name": name, "fach": fach})["farbe_id"]
    except Exception as e:
        print("Server nicht erreichbar, Farbe nicht gestartet:", e)
        return
    if fach is not None:
        servoObj.setBin(fach)

    alleMessungen = []  # nur für die Leer-Referenz
    perle = 0
    leerInFolge = 0
    scheibe.start()
    try:
        while anzahl is None or perle < anzahl:
            messungen = scheibe.miss()
            _sendePerle(farbeId, perle, messungen)
            if istLeerLauf:
                alleMessungen.extend(messungen)
            elif leer is not None and _istLeer(messungen, leer):
                leerInFolge += 1
            else:
                leerInFolge = 0
            print(name, perle, messungen[0], "(leer?)" if leerInFolge else "")
            perle += 1

            scheibe.weiter()
            if stoppNachLeer and leerInFolge >= stoppNachLeer:
                print(leerInFolge, "leere Löcher in Folge, Becher ist leer")
                break
    except KeyboardInterrupt:
        print("Abgebrochen")

    if istLeerLauf and len(alleMessungen) > 1:
        _speichereLeer(alleMessungen)
    print(name, ":", perle, "Perlen aufgezeichnet")
    nachsenden()


def _sendePerle(farbeId, perle, messungen):
    global fehlerInFolge
    daten = {"aktion": "perlen", "farbe_id": farbeId, "perlen": [{"perle": perle, "messungen": messungen}]}
    # nach 3 Fehlern in Folge nicht mehr bei jeder Perle aufs Timeout warten
    if fehlerInFolge < 3:
        try:
            _post(daten)
            fehlerInFolge = 0
            return
        except Exception as e:
            fehlerInFolge += 1
            print("Senden fehlgeschlagen, speichere lokal:", e)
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


# Leer-Referenz nur für den Auto-Stopp; das eigentliche Aussortieren leerer
# Löcher macht train_model.py am PC
def _speichereLeer(alleMessungen):
    n = len(alleMessungen)
    mittel = [sum(m[i] for m in alleMessungen) / n for i in range(4)]
    streuung = [max(5, (sum((m[i] - mittel[i]) ** 2 for m in alleMessungen) / (n - 1)) ** 0.5) for i in range(4)]
    with open(LEER_DATEI, "w") as f:
        json.dump({"mittel": mittel, "streuung": streuung}, f)
    print("Leer-Referenz gespeichert:", [int(x) for x in mittel])


def _ladeLeer():
    try:
        with open(LEER_DATEI) as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _istLeer(messungen, leer):
    for i in range(4):
        wert = sum(m[i] for m in messungen) / len(messungen)
        if abs(wert - leer["mittel"][i]) > 4 * leer["streuung"][i]:
            return False
    return True
