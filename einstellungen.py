# Einstellungen für Sortierer und Training

# --- Scheibe ---
LOECHER = 4                 # nach dem Umbau: 8
SCHRITTE_PRO_LOCH = 400     # 4 Löcher: 400, 8 Löcher: 200 -> mit scheibe.kalibriere() prüfen
LOECHER_BIS_AUSWURF = LOECHER // 4   # Sensor bei 9 Uhr, Auswurf bei 12 Uhr = 90°
stepSize = 3
stepTime = 5

# --- Sortieren ---
AUSSCHUSS_FACH = -1         # Servo auf 0°, dorthin kommen unsichere Perlen
NACHMESSEN = 1              # so oft wird eine unsichere Perle nochmals gemessen
AUSWURF_PAUSE_MS = 300      # Mindestzeit nach einer Bewegung, bevor der Servo umstellt
SCHNELL_LESEN = False       # True: Sensor ohne 20-ms-Pausen auslesen (zuerst testen)

# --- Training (server/api.php) ---
API_URL = "https://www.example.ch/perlensortierer/api.php"
API_KEY = "hier-den-schluessel-aus-config.php-eintragen"
