# Einstellungen für Sortierer und Training

# --- Scheibe ---
# Lochabstand und Länge des Hall-Fensters misst scheibe.vermesse() beim Start selbst,
# daraus ergeben sich Lochzahl und Abstand Sensor -> Auswurf.
SCHRITTE_PRO_UMDREHUNG = 1600   # 200-Schritt-Motor mit 1/8-Mikroschritten (stepSize 3)
AUSWURF_WINKEL = 90             # Sensor bei 9 Uhr, Auswurf bei 12 Uhr
stepSize = 3
stepTime = 5

# --- Sortieren ---
AUSSCHUSS_FACH = -1         # Servo auf 0°, dorthin kommen unsichere Perlen
NACHMESSEN = 1              # so oft wird eine unsichere Perle nochmals gemessen
AUSWURF_PAUSE_MS = 300      # Mindestzeit nach einer Bewegung, bevor der Servo umstellt
SCHNELL_LESEN = False       # True: Sensor ohne 20-ms-Pausen auslesen (zuerst testen)

# Server-Zugang fürs Training steht in zugangsdaten.py (nicht im Git)
