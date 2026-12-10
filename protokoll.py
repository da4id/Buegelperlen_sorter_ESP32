# Protokolliert beim Sortieren jede Perle in der Datenbank (Tabelle sortierung, server/api.php):
# die Messwerte und was das Modell erkannt hat. Fire and forget: ein Versuch mit kurzem Timeout,
# Fehler werden ignoriert, damit das Netz das Sortieren nicht bremst.
import gc

try:
    import requests
except ImportError:
    import urequests as requests

try:
    import zugangsdaten
except ImportError:
    zugangsdaten = None
    print("zugangsdaten.py fehlt, die Sortierung wird nicht protokolliert")

gesendet = 0
fehlgeschlagen = 0


def perle(klasse, fach, marge, unsicher, messungen):
    global gesendet, fehlgeschlagen
    if zugangsdaten is None:
        return
    gc.collect()
    daten = {"aktion": "sortierung", "klasse": klasse, "fach": fach, "marge": min(marge, 1e6),
             "unsicher": unsicher, "messungen": messungen}
    kopf = {"X-Api-Key": zugangsdaten.API_KEY}
    try:
        try:
            r = requests.post(zugangsdaten.API_URL, json=daten, headers=kopf, timeout=3)
        except TypeError:  # ältere urequests kennen kein timeout
            r = requests.post(zugangsdaten.API_URL, json=daten, headers=kopf)
        ok = r.status_code == 200
        r.close()
    except Exception:
        ok = False
    if ok:
        gesendet += 1
    else:
        fehlgeschlagen += 1
