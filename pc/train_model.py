"""Rechnet aus den Trainingsdaten das Farbmodell (model.json) fuer den ESP32.

Pro Farbe ein Gauss-Modell (Mittelwert + Kovarianz) auf den Merkmalen
r/(r+g+b), b/(r+g+b) und ln(r+g+b). Vorher werden leere Loecher und
Ausreisser (z.B. eine falsche Perle im Becher) entfernt.

    python train_model.py --uebersicht           Laeufe in der Datenbank anzeigen
    python train_model.py --aufbau schwarz-8     alle Laeufe eines Aufbaus
    python train_model.py --lauf 3,4             bestimmte Laeufe
    python train_model.py --csv daten.csv        offline aus gespeicherten Rohdaten

Server-Zugang ueber die Umgebungsvariablen PERLEN_API_URL und PERLEN_API_KEY.
"""
import argparse
import csv
import io
import json
import os
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter, defaultdict

import numpy as np

AUSREISSER_SIGMA = 4.0
LEER_FACH = 0  # wie einstellungen.LEER_FACH auf dem ESP32: leere Loecher kommen ins Fach von schwarz
ERSTE_PERLEN_WEGLASSEN = 2  # die ersten Loecher jeder Farbe sind oft noch leer, die Perlen rutschen erst nach
FEHLER_KOSTEN = 5  # eine Perle im falschen Fach ist so schlimm wie 5 Perlen im Ausschuss
MIN_PERLEN = 10
FOLDS = 5


def holeVomServer(parameter):
    url = os.environ.get("PERLEN_API_URL")
    key = os.environ.get("PERLEN_API_KEY")
    if not url or not key:
        sys.exit("PERLEN_API_URL und PERLEN_API_KEY setzen (oder --csv verwenden)")
    if parameter:
        url += "?" + urllib.parse.urlencode(parameter)
    anfrage = urllib.request.Request(url, headers={"X-Api-Key": key})
    try:
        with urllib.request.urlopen(anfrage, timeout=60) as antwort:
            return antwort.read().decode("utf-8")
    except urllib.error.HTTPError as fehler:
        sys.exit("Server meldet HTTP %d: %s" % (fehler.code, fehler.read().decode("utf-8", "replace")))
    except urllib.error.URLError as fehler:
        if isinstance(fehler.reason, ssl.SSLCertVerificationError):
            sys.exit("HTTPS-Zertifikat konnte nicht geprueft werden: %s\n"
                     "Mac mit Python von python.org: einmal 'Install Certificates.command' im Ordner "
                     "/Applications/Python 3.x ausfuehren." % fehler.reason.verify_message)
        raise


def zeigeUebersicht():
    zeilen = json.loads(holeVomServer({"uebersicht": 1}))
    print("%5s  %-14s %-19s %-14s %6s" % ("Lauf", "Aufbau", "Erstellt", "Farbe", "Perlen"))
    for z in zeilen:
        print("%5s  %-14s %-19s %-14s %6s" % (z["lauf"], z["aufbau"], z["erstellt"], z["farbe"] or "-", z["perlen"]))


def ladeDaten(args):
    if args.csv:
        with open(args.csv, encoding="utf-8") as f:
            text = f.read()
    else:
        parameter = {}
        if args.aufbau:
            parameter["aufbau"] = args.aufbau
        if args.lauf:
            parameter["lauf"] = args.lauf
        text = holeVomServer(parameter)
        with open("daten.csv", "w", encoding="utf-8", newline="") as f:
            f.write(text)
        print("Rohdaten gespeichert in daten.csv (offline wiederverwenden mit --csv daten.csv)")

    zeilen = list(csv.DictReader(io.StringIO(text)))
    if args.aufbau:
        zeilen = [z for z in zeilen if z["aufbau"] == args.aufbau]
    if args.lauf:
        laeufe = set(args.lauf.split(","))
        zeilen = [z for z in zeilen if z["lauf"] in laeufe]
    if not zeilen:
        sys.exit("Keine Messungen gefunden")
    return zeilen


def merkmale(rgb):
    s = np.maximum(rgb.sum(1), 1.0)
    return np.column_stack([rgb[:, 0] / s, rgb[:, 2] / s, np.log(s)])


def gruppiere(zeilen):
    # Messungen derselben Perle zusammenfassen, Perlen nach Farbname sammeln
    perlen = defaultdict(list)
    info = {}
    for z in zeilen:
        if int(z["perle"]) < ERSTE_PERLEN_WEGLASSEN:
            continue
        schluessel = (int(z["farbe_id"]), int(z["perle"]))
        perlen[schluessel].append((int(z["r"]), int(z["g"]), int(z["b"])))
        info[schluessel] = (z["farbe"], int(z["fach"]) if z["fach"] != "" else None)

    klassen = defaultdict(list)
    faecher = defaultdict(Counter)
    for schluessel, messungen in perlen.items():
        name, fach = info[schluessel]
        klassen[name].append(merkmale(np.array(messungen, dtype=float)))
        faecher[name][fach] += 1
    for name, zaehler in faecher.items():
        if len(zaehler) > 1:
            print("Warnung: %s hat verschiedene Faecher %s, nehme das haeufigste" % (name, dict(zaehler)))
    fach = {name: zaehler.most_common(1)[0][0] for name, zaehler in faecher.items()}
    return dict(klassen), fach


def fitte(perlen):
    F = np.vstack(perlen)
    mu = F.mean(0)
    C = np.cov(F.T) + np.eye(3) * 1e-9
    return mu, np.linalg.inv(C), np.linalg.slogdet(C)[1]


def perlenPunkte(modell, perle):
    # Hoehe der Glocke (log) jeder Klasse, gemittelt ueber die Messungen der Perle
    spalten = []
    for mu, ic, ld in modell:
        d = perle - mu
        spalten.append(-0.5 * (np.einsum("ij,jk,ik->i", d, ic, d) + ld))
    return np.column_stack(spalten).mean(0)


def abstand(mu, ic, perle):
    d = perle - mu
    return np.sqrt(np.einsum("ij,jk,ik->i", d, ic, d).mean())


def bereinige(klassen, fach):
    behalten = {name: list(perlen) for name, perlen in klassen.items()}
    leerEntfernt = Counter()
    if "leer" in klassen and len(klassen["leer"]) >= MIN_PERLEN:
        leerModell = fitte(klassen["leer"])
        for name in behalten:
            # Farben im Fach von leer (schwarz) nicht filtern: dunkle schwarze Perlen sehen aus wie
            # leere Loecher, und ein leeres Loch im Schwarz-Lauf gehoert ohnehin ins selbe Fach
            if name == "leer" or fach[name] == LEER_FACH or len(behalten[name]) < MIN_PERLEN:
                continue
            eigenesModell = fitte(behalten[name])
            vorher = len(behalten[name])
            behalten[name] = [p for p in behalten[name] if perlenPunkte([eigenesModell, leerModell], p).argmax() == 0]
            leerEntfernt[name] = vorher - len(behalten[name])

    ausreisser = Counter()
    for name in behalten:
        for _ in range(2):
            if len(behalten[name]) < MIN_PERLEN:
                break
            mu, ic, _ld = fitte(behalten[name])
            vorher = len(behalten[name])
            behalten[name] = [p for p in behalten[name] if abstand(mu, ic, p) <= AUSREISSER_SIGMA]
            ausreisser[name] += vorher - len(behalten[name])

    print("\n%-14s %7s %7s %10s %9s" % ("Farbe", "Perlen", "leer", "Ausreisser", "behalten"))
    for name in sorted(klassen):
        print("%-14s %7d %7d %10d %9d" % (name, len(klassen[name]), leerEntfernt[name], ausreisser[name], len(behalten[name])))
    zuWenig = [name for name in behalten if len(behalten[name]) < MIN_PERLEN]
    for name in zuWenig:
        print("Warnung: %s hat weniger als %d Perlen und kommt nicht ins Modell" % (name, MIN_PERLEN))
        del behalten[name]
    return behalten


def bewerte(behalten, namen, faecher):
    # Kreuzvalidierung ueber Perlen: jede Perle wird mit einem Modell ohne sie selbst klassifiziert.
    # Marge wie auf dem ESP32: Abstand zur besten Farbe mit anderem Fach
    zufall = np.random.default_rng(1)
    falten = {name: zufall.permutation(len(behalten[name])) % FOLDS for name in namen}
    wahr, vorhergesagt, marge = [], [], []
    for k in range(FOLDS):
        modell = [fitte([p for p, f in zip(behalten[name], falten[name]) if f != k]) for name in namen]
        for i, name in enumerate(namen):
            for p, f in zip(behalten[name], falten[name]):
                if f == k:
                    punkte = perlenPunkte(modell, p)
                    beste = int(punkte.argmax())
                    andere = [punkte[j] for j in range(len(namen)) if faecher[j] != faecher[beste]]
                    wahr.append(i)
                    vorhergesagt.append(beste)
                    marge.append(punkte[beste] - max(andere) if andere else np.inf)
    return np.array(wahr), np.array(vorhergesagt), np.array(marge)


def bestimmeSchwelle(marge, imFach):
    # Schwelle fuer "unsicher" aus den tatsaechlichen Verwechslungen: ein falsches Fach kostet FEHLER_KOSTEN,
    # eine unnoetig aussortierte Perle 1. Ohne Verwechslungen ergibt das 0, also kein Ausschuss.
    kandidaten = [0.0] + [m + 1e-6 for m in np.unique(marge[np.isfinite(marge)])]
    besteKosten, besteSchwelle = None, 0.0
    for schwelle in kandidaten:
        kosten = FEHLER_KOSTEN * np.sum(~imFach & (marge >= schwelle)) + np.sum(imFach & (marge < schwelle))
        if besteKosten is None or kosten < besteKosten:
            besteKosten, besteSchwelle = kosten, schwelle
    return float(besteSchwelle)


def zeigeKonfusion(namen, wahr, vorhergesagt):
    breite = max(len(n) for n in namen)
    print("\nVerwechslungen (Zeile = echte Farbe, Spalte = erkannt):")
    print(" " * breite + " " + " ".join("%6s" % n[:6] for n in namen))
    for i, name in enumerate(namen):
        anzahl = [int(np.sum((wahr == i) & (vorhergesagt == j))) for j in range(len(namen))]
        print(name.ljust(breite) + " " + " ".join("%6d" % a for a in anzahl))


def main():
    ap = argparse.ArgumentParser(description="Farbmodell fuer den Perlensortierer rechnen")
    ap.add_argument("--aufbau", help="nur Laeufe mit diesem Aufbau, z.B. schwarz-8")
    ap.add_argument("--lauf", help="nur diese Laeufe, z.B. 3,4")
    ap.add_argument("--csv", help="Rohdaten aus Datei statt vom Server")
    ap.add_argument("--uebersicht", action="store_true", help="Laeufe in der Datenbank anzeigen")
    ap.add_argument("--ausgabe", default="model.json")
    args = ap.parse_args()

    if args.uebersicht:
        zeigeUebersicht()
        return

    zeilen = ladeDaten(args)
    aufbauten = sorted(set(z["aufbau"] for z in zeilen))
    if len(aufbauten) > 1:
        print("Warnung: Daten aus mehreren Aufbauten gemischt:", ", ".join(aufbauten))
    laeufe = sorted(set(int(z["lauf"]) for z in zeilen))
    print("%d Messungen aus Lauf %s" % (len(zeilen), ", ".join(map(str, laeufe))))

    klassen, fach = gruppiere(zeilen)
    behalten = bereinige(klassen, fach)
    namen = sorted(behalten)
    if len(namen) < 2:
        sys.exit("Mindestens zwei Farben noetig")

    faecher = [fach[n] if fach[n] is not None else LEER_FACH for n in namen]
    wahr, vorhergesagt, marge = bewerte(behalten, namen, faecher)
    zeigeKonfusion(namen, wahr, vorhergesagt)
    imFach = np.array([faecher[w] == faecher[v] for w, v in zip(wahr, vorhergesagt)])
    print("\nRichtig erkannt: %.1f %% von %d Perlen" % (np.mean(wahr == vorhergesagt) * 100, len(wahr)))
    print("Im richtigen Fach: %.1f %% (leer zaehlt als Fach %s)" % (np.mean(imFach) * 100, LEER_FACH))
    schwelle = bestimmeSchwelle(marge, imFach)
    ausschuss = marge < schwelle
    print("\nSchwelle unsicher: %.2f (falsches Fach zaehlt %dx so viel wie Ausschuss)" % (schwelle, FEHLER_KOSTEN))
    print("%-14s %8s %10s %14s" % ("Farbe", "Perlen", "Ausschuss", "falsches Fach"))
    for i, name in enumerate(namen):
        diese = wahr == i
        print("%-14s %8d %9.1f%% %13.1f%%" % (name, np.sum(diese), np.mean(ausschuss[diese]) * 100,
                                             np.mean(~imFach[diese] & ~ausschuss[diese]) * 100))
    print("%-14s %8d %9.1f%% %13.1f%%" % ("gesamt", len(wahr), np.mean(ausschuss) * 100,
                                         np.mean(~imFach & ~ausschuss) * 100))

    klassenDaten = []
    for name in namen:
        mu, ic, ld = fitte(behalten[name])
        klassenDaten.append({
            "name": name,
            "fach": fach[name],
            "perlen": len(behalten[name]),
            "mu": [float(x) for x in mu],
            # obere Haelfte der invertierten Kovarianz: [00, 01, 02, 11, 12, 22]
            "ic": [float(ic[0, 0]), float(ic[0, 1]), float(ic[0, 2]), float(ic[1, 1]), float(ic[1, 2]), float(ic[2, 2])],
            "ld": float(ld),
        })
    modell = {
        "aufbau": ", ".join(aufbauten),
        "laeufe": laeufe,
        "erstellt": time.strftime("%Y-%m-%d %H:%M"),
        "merkmale": "r/(r+g+b), b/(r+g+b), ln(r+g+b); Score gemittelt ueber die Messungen einer Perle",
        "schwelle_unsicher": schwelle,
        "klassen": klassenDaten,
    }
    with open(args.ausgabe, "w", encoding="utf-8") as f:
        json.dump(modell, f, indent=1)
    print("\nModell geschrieben:", args.ausgabe, "-> per WebREPL auf den ESP32 kopieren")


if __name__ == "__main__":
    main()
