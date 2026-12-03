# Scheibe drehen und die Perle im Loch beim Sensor messen (für Sortierer und Training)
import time

import color
import einstellungen as e
import stepper

colorObj = color.Color()
letzteBewegung = time.ticks_ms()


def start():
    print("Suche nächstes Loch....")
    stepper.moveToNextStop(e.stepSize, e.stepTime, e.SCHRITTE_PRO_LOCH * 3 // 2)


# Messungen bei Schritt 6..9 im Hall-Fenster inkl. Clear-Kanal, None wenn das Fenster nicht passt
def messePerle():
    stepper.moveToNextStop(e.stepSize, e.stepTime, e.SCHRITTE_PRO_LOCH + 50)
    messungen = []
    schritte = 0
    while stepper.pos.value() == 0:
        if 6 <= schritte <= 9:
            messungen.append(list(colorObj.readColorRgbc()))
        schritte += 1
        stepper.doSteps(e.stepSize, e.stepTime, 4)
    if 8 <= schritte <= 13:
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


# ein Loch weiter
def weiter():
    global letzteBewegung
    stepper.doSteps(e.stepSize, e.stepTime, e.SCHRITTE_PRO_LOCH - 50)
    stepper.moveToNextStop(e.stepSize, e.stepTime, e.SCHRITTE_PRO_LOCH + 50)
    letzteBewegung = time.ticks_ms()


# eine Umdrehung: Länge der Hall-Fenster und Schritte von Loch zu Loch ausgeben
def kalibriere():
    while stepper.pos.value() == 0:
        stepper.doStep(e.stepSize, e.stepTime, True)
    stepper.moveToNextStop(e.stepSize, e.stepTime, 10000)
    for loch in range(e.LOECHER):
        fenster = 0
        while stepper.pos.value() == 0:
            stepper.doStep(e.stepSize, e.stepTime, True)
            fenster += 1
        luecke = 0
        while stepper.pos.value() == 1:
            stepper.doStep(e.stepSize, e.stepTime, True)
            luecke += 1
            if luecke > 10000:
                print("Kein Magnet gefunden")
                return
        print("Loch", loch, ": Hall-Fenster", fenster, "Schritte, bis zum nächsten Loch", fenster + luecke, "Schritte")
