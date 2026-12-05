# Scheibe drehen und die Perle im Loch beim Sensor messen (für Sortierer und Training)
import time

import color
import einstellungen as e
import stepper

colorObj = color.Color()
letzteBewegung = time.ticks_ms()

# ermittelt vermesse() beim ersten start()
schritteProLoch = None
fenster = None              # Länge des Hall-Fensters in Schritten
loecher = None
loecherBisAuswurf = None


def start():
    if schritteProLoch is None:
        vermesse()
    print("Suche nächstes Loch....")
    stepper.moveToNextStop(e.stepSize, e.stepTime, schritteProLoch * 3 // 2)


# vorwärts, bis der Hall-Sensor wert meldet; gibt die Schritte zurück
def _schritteBis(wert):
    schritte = 0
    while stepper.pos.value() != wert:
        stepper.doStep(e.stepSize, e.stepTime, True)
        schritte += 1
        if schritte > e.SCHRITTE_PRO_UMDREHUNG:
            raise OSError("Kein Magnet gefunden, Hall-Sensor und Scheibe prüfen")
    return schritte


# misst Lochabstand und Hall-Fenster an drei Löchern; der Median hilft, falls eine Perle kurz klemmt
def vermesse():
    global schritteProLoch, fenster, loecher, loecherBisAuswurf
    _schritteBis(1)
    _schritteBis(0)
    abstaende = []
    fensterLaengen = []
    for _ in range(3):
        laenge = _schritteBis(1)
        abstaende.append(laenge + _schritteBis(0))
        fensterLaengen.append(laenge)
    schritteProLoch = sorted(abstaende)[1]
    fenster = sorted(fensterLaengen)[1]
    loecher = round(e.SCHRITTE_PRO_UMDREHUNG / schritteProLoch)
    loecherBisAuswurf = max(1, round(e.SCHRITTE_PRO_UMDREHUNG * e.AUSWURF_WINKEL / 360 / schritteProLoch))
    print("Scheibe:", loecher, "Löcher,", schritteProLoch, "Schritte pro Loch, Hall-Fenster", fenster,
          "Schritte, Auswurf", loecherBisAuswurf, "Loch" if loecherBisAuswurf == 1 else "Löcher", "nach dem Sensor")
    if abs(loecher * schritteProLoch - e.SCHRITTE_PRO_UMDREHUNG) > e.SCHRITTE_PRO_UMDREHUNG // 10:
        print("Warnung: Lochabstand passt nicht zu SCHRITTE_PRO_UMDREHUNG =", e.SCHRITTE_PRO_UMDREHUNG)


# Messungen kurz nach der Mitte des Hall-Fensters inkl. Clear-Kanal, None wenn das Fenster nicht passt
def messePerle():
    stepper.moveToNextStop(e.stepSize, e.stepTime, schritteProLoch + 50)
    durchgaenge = (fenster + 3) // 4    # das Fenster in Durchgängen zu 4 Schritten
    erste = durchgaenge // 2 + 1
    messungen = []
    schritte = 0
    while stepper.pos.value() == 0:
        if erste <= schritte <= erste + 3:
            messungen.append(list(colorObj.readColorRgbc()))
        schritte += 1
        stepper.doSteps(e.stepSize, e.stepTime, 4)
    if messungen and durchgaenge * 0.8 <= schritte <= durchgaenge * 1.3:
        return messungen
    return None


# misst das aktuelle Loch; bei ungültigem Fenster zurückdrehen und nochmals
def miss():
    messungen = messePerle()
    while messungen is None:
        stepper.turnBack(e.stepSize, e.stepTime)
        messungen = messePerle()
    return messungen


# zurück vor das zuletzt gemessene Loch, damit miss() es nochmals misst
def zurueck():
    stepper.turnBack(e.stepSize, e.stepTime)


# ein Loch weiter: blind bis kurz vor das nächste Fenster, den Rest sucht moveToNextStop
def weiter():
    global letzteBewegung
    stepper.doSteps(e.stepSize, e.stepTime, schritteProLoch - fenster - schritteProLoch // 8)
    stepper.moveToNextStop(e.stepSize, e.stepTime, schritteProLoch + 50)
    letzteBewegung = time.ticks_ms()
