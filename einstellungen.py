# Einstellungen für Sortierer und Training

# --- Scheibe ---
# Lochabstand und Länge des Hall-Fensters misst scheibe.vermesse() beim Start selbst,
# daraus ergeben sich Lochzahl und Abstand Sensor -> Auswurf.
SCHRITTE_PRO_UMDREHUNG = 1600   # 200-Schritt-Motor mit 1/8-Mikroschritten (stepSize 3)
AUSWURF_WINKEL = 90             # Sensor bei 9 Uhr, Auswurf bei 12 Uhr
# Schritte ab Mitte des Hall-Fensters, bis die Perle genau unter dem Sensor ist (negativ = früher).
# Die Perle liegt wegen der Schwerkraft tiefer im Loch: Lauf 9 war bei +6..+7 am hellsten.
LOCH_VERSATZ = 7
# Schritte zwischen den 4 Messungen (gerade Zahl), symmetrisch um LOCH_VERSATZ verteilt.
# 2 -> Messungen bei +4, +6, +8, +10; in Lauf 9 waren +6 und +10 am gleichmässigsten.
MESS_ABSTAND = 2
stepSize = 3
stepTime = 5

# --- Sortieren ---
AUSSCHUSS_FACH = -1         # Servo auf 0°, dorthin kommen unsichere Perlen
LEER_FACH = 0               # leere Löcher wie schwarz: eine als leer verkannte schwarze Perle landet trotzdem
                            # richtig, ein leeres Loch kostet nichts; None = Servo bleibt bei leer stehen
NACHMESSEN = 1              # so oft wird eine unsichere Perle nochmals gemessen
ZWEITE_MESSUNG_UNTER = 20   # nur bei +6 messen, +8 nur bei Sicherheit darunter; None = alle 4 wie im Training
AUSWURF_PAUSE_MS = 300      # Mindestzeit nach einer Bewegung, bevor der Servo umstellt
SCHNELL_LESEN = False       # True: Sensor ohne 20-ms-Pausen auslesen (zuerst testen)
SORTIERUNG_LOGGEN = True    # jede sortierte Perle in die Datenbank (Tabelle sortierung), braucht zugangsdaten.py

# Server-Zugang fürs Training steht in zugangsdaten.py (nicht im Git)
