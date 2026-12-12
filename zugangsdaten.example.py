# Vorlage: kopieren nach zugangsdaten.py und Server-Zugang eintragen (nur fürs Training nötig).
# zugangsdaten.py ist in .gitignore und kommt nicht ins Repository.

# http statt https: HTTPS braucht auf dem ESP32 mehr Speicher, als während des Trainings frei ist
API_URL = "http://dein-hoster.example/perlensortierer/api.php"
# der Geräteschlüssel (API_KEY_GERAET aus server/config.php), nicht der PC-Schlüssel
API_KEY = "hier-den-geraeteschluessel-aus-server/config.php-eintragen"
