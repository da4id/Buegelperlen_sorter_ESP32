<?php
// Kopieren nach config.php und die Werte eintragen. config.php nicht weitergeben.

const DB_DSN = 'mysql:host=localhost;dbname=perlensortierer;charset=utf8mb4';
const DB_USER = 'benutzer';
const DB_PASS = 'passwort';

// Zwei verschiedene lange Zufallswerte, z.B. mit: python -c "import secrets; print(secrets.token_hex(24))"
// PC (PERLEN_API_KEY fuer train_model.py): darf alles, nur ueber HTTPS
const API_KEY = 'hier-einen-langen-zufaelligen-schluessel-eintragen';
// ESP32 (API_KEY in zugangsdaten.py): darf nur Messlaeufe, Farben und Perlen anlegen, auch ueber HTTP
const API_KEY_GERAET = 'hier-einen-anderen-langen-zufaelligen-schluessel-eintragen';
