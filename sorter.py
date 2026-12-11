import time

import classifier
import einstellungen as e
import scheibe
import servo

servoObj = servo.Servo()
modell = classifier.Modell()
protokoll = None
if e.SORTIERUNG_LOGGEN:
    import protokoll


# nach der ersten Messung: braucht es noch eine zweite?
def _nochEine(messungen):
    return modell.bewerte(messungen)[2] < e.ZWEITE_MESSUNG_UNTER


# misst die Perle beim Sensor, bei Unsicherheit nochmals; gibt (name, fach, marge, unsicher, messungen) zurück
def bestimmeFarbe():
    messungen = scheibe.miss(_nochEine if e.ZWEITE_MESSUNG_UNTER is not None else None)
    name, fach, marge = modell.bewerte(messungen)
    for _ in range(e.NACHMESSEN):
        if marge >= modell.schwelle:
            break
        scheibe.zurueck()
        messungen += scheibe.miss()  # beim Nachmessen alle 4 Messpunkte
        name, fach, marge = modell.bewerte(messungen)
    if marge < modell.schwelle:
        return name, e.AUSSCHUSS_FACH, marge, True, messungen
    return name, fach, marge, False, messungen


def doSorting():
    print("Modell", modell.aufbau, "-", len(modell.klassen), "Farben, Schwelle unsicher", modell.schwelle)
    # was beim Start und beim Vermessen der Scheibe herausfällt, wurde nie gemessen
    servoObj.setBin(e.AUSSCHUSS_FACH)
    scheibe.start()
    # Fächer der Perlen zwischen Sensor (9 Uhr) und Auswurf (12 Uhr)
    warteschlange = [e.AUSSCHUSS_FACH] * (scheibe.loecherBisAuswurf - 1)
    statistik = {}
    tot = 0
    try:
        while True:
            name, fach, marge, unsicher, messungen = bestimmeFarbe()
            tot += 1
            schluessel = "unsicher" if unsicher else name
            statistik[schluessel] = statistik.get(schluessel, 0) + 1
            print(tot, name + ("? -> Ausschuss" if unsicher else ""), "Sicherheit %.1f" % marge)
            if protokoll:
                protokoll.perle(name, fach, marge, unsicher, messungen)

            # Servo auf das Fach der Perle, die bei der nächsten Bewegung bei 12 Uhr herausfällt
            warteschlange.append(fach)
            fachAuswurf = warteschlange.pop(0)
            if fachAuswurf is not None:  # None nur bei LEER_FACH = None: leeres Loch, Servo bleibt stehen
                # die zuletzt ausgeworfene Perle muss den Arm verlassen haben
                rest = e.AUSWURF_PAUSE_MS - time.ticks_diff(time.ticks_ms(), scheibe.letzteBewegung)
                if rest > 0:
                    time.sleep_ms(rest)
                servoObj.setBin(fachAuswurf)
            scheibe.weiter()
    except KeyboardInterrupt:
        print("Gestoppt nach", tot, "Löchern:", statistik)
        if protokoll:
            print("Protokoll:", protokoll.gesendet, "gesendet,", protokoll.fehlgeschlagen, "fehlgeschlagen")
