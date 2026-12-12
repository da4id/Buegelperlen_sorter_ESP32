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


# Messungen inkl. Clear-Kanal um das Loch, None wenn das Hall-Fenster nicht passt.
# Ohne nochEine (Training): 4 Messungen symmetrisch um das Loch.
# Mit nochEine(messungen) (Sortieren): nur die beiden mittleren Messpunkte, den zweiten nur,
# wenn nochEine nach der ersten Messung True meldet.
def messePerle(nochEine=None):
    stepper.moveToNextStop(e.stepSize, e.stepTime, schritteProLoch + 50)
    loch = fenster // 2 + e.LOCH_VERSATZ
    halb = e.MESS_ABSTAND // 2
    messpunkte = (loch - 3 * halb, loch - halb, loch + halb, loch + 3 * halb)
    if nochEine is not None:
        messpunkte = messpunkte[1:3]
    messungen = []
    schritte = 0
    while stepper.pos.value() == 0:
        if schritte >= fenster * 2:
            # Scheibe klemmt im Fenster: abbrechen, miss() dreht zurück und misst neu
            print("Scheibe klemmt, drehe zurück")
            return None
        if schritte in messpunkte and (nochEine is None or not messungen or nochEine(messungen)):
            messungen.append(list(colorObj.readColorRgbc()))
        stepper.doStep(e.stepSize, e.stepTime, True)
        schritte += 1
    if messungen and fenster * 0.8 <= schritte <= fenster * 1.3:
        return messungen
    return None


# misst das aktuelle Loch; bei ungültigem Fenster zurückdrehen und nochmals
def miss(nochEine=None):
    messungen = messePerle(nochEine)
    while messungen is None:
        stepper.turnBack(e.stepSize, e.stepTime)
        messungen = messePerle(nochEine)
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
