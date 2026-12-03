import time

import classifier
import einstellungen as e
import scheibe
import servo

servoObj = servo.Servo()
modell = classifier.Modell()


# misst die Perle beim Sensor, bei Unsicherheit nochmals; gibt (name, fach, marge, unsicher) zurück
def bestimmeFarbe():
    messungen = scheibe.miss()
    name, fach, marge = modell.bewerte(messungen)
    for _ in range(e.NACHMESSEN):
        if marge >= modell.schwelle:
            break
        scheibe.zurueck()
        messungen += scheibe.miss()
        name, fach, marge = modell.bewerte(messungen)
    if marge < modell.schwelle:
        return name, e.AUSSCHUSS_FACH, marge, True
    return name, fach, marge, False


def doSorting():
    print("Modell", modell.aufbau, "-", len(modell.klassen), "Farben, Schwelle unsicher", modell.schwelle)
    # Fächer der Perlen zwischen Sensor (9 Uhr) und Auswurf (12 Uhr). Was beim Start
    # schon in diesen Löchern liegt, wurde nie gemessen und kommt in den Ausschuss.
    warteschlange = [e.AUSSCHUSS_FACH] * (e.LOECHER_BIS_AUSWURF - 1)
    servoObj.setBin(e.AUSSCHUSS_FACH)
    statistik = {}
    tot = 0
    scheibe.start()
    try:
        while True:
            name, fach, marge, unsicher = bestimmeFarbe()
            tot += 1
            schluessel = "unsicher" if unsicher else name
            statistik[schluessel] = statistik.get(schluessel, 0) + 1
            print(tot, name + ("? -> Ausschuss" if unsicher else ""), "Sicherheit %.1f" % marge)

            # Servo auf das Fach der Perle, die bei der nächsten Bewegung bei 12 Uhr herausfällt
            warteschlange.append(fach)
            fachAuswurf = warteschlange.pop(0)
            if fachAuswurf is not None:  # None = leeres Loch, Servo bleibt stehen
                # die zuletzt ausgeworfene Perle muss den Arm verlassen haben
                rest = e.AUSWURF_PAUSE_MS - time.ticks_diff(time.ticks_ms(), scheibe.letzteBewegung)
                if rest > 0:
                    time.sleep_ms(rest)
                servoObj.setBin(fachAuswurf)
            scheibe.weiter()
    except KeyboardInterrupt:
        print("Gestoppt nach", tot, "Löchern:", statistik)
