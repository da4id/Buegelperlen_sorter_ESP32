# Farbe einer Perle aus model.json bestimmen (gerechnet mit pc/train_model.py).
# Pro Farbe ein Gauss-Modell: Mittelwert mu und invertierte Kovarianz ic auf den
# Merkmalen r/(r+g+b), b/(r+g+b), ln(r+g+b).
import json
import math

import einstellungen as e


class Modell:
    def __init__(self, datei="model.json"):
        try:
            with open(datei) as f:
                daten = json.load(f)
        except OSError:
            raise OSError(datei + " fehlt: zuerst trainieren und mit pc/train_model.py rechnen")
        # leer hat im Modell kein Fach, beim Sortieren gilt LEER_FACH
        self.klassen = [(k["name"], k["fach"] if k["fach"] is not None else e.LEER_FACH, k["mu"], k["ic"], k["ld"])
                        for k in daten["klassen"]]
        self.schwelle = daten.get("schwelle_unsicher", 0)
        self.aufbau = daten.get("aufbau", "?")

    # gibt (name, fach, marge) zurück; marge = Abstand zur besten Farbe mit anderem Fach, klein = unsicher.
    # Knapp zwischen zwei Farben mit gleichem Fach (z.B. leer und schwarz) ist also nicht unsicher.
    def bewerte(self, messungen):
        summe = [0.0] * len(self.klassen)
        for m in messungen:
            s = max(m[0] + m[1] + m[2], 1)
            x0 = m[0] / s
            x1 = m[2] / s
            x2 = math.log(s)
            for i, (name, fach, mu, ic, ld) in enumerate(self.klassen):
                d0 = x0 - mu[0]
                d1 = x1 - mu[1]
                d2 = x2 - mu[2]
                abstand = (ic[0] * d0 * d0 + ic[3] * d1 * d1 + ic[5] * d2 * d2
                           + 2 * (ic[1] * d0 * d1 + ic[2] * d0 * d2 + ic[4] * d1 * d2))
                summe[i] += -0.5 * (abstand + ld)

        besterIndex = 0
        for i in range(len(summe)):
            if summe[i] > summe[besterIndex]:
                besterIndex = i
        name, fach = self.klassen[besterIndex][0], self.klassen[besterIndex][1]
        zweiter = -1e30
        for i in range(len(summe)):
            if self.klassen[i][1] != fach and summe[i] > zweiter:
                zweiter = summe[i]
        return name, fach, (summe[besterIndex] - zweiter) / len(messungen)
