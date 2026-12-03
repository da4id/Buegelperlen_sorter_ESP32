<?php
// Kopieren nach config.php und die Werte eintragen. config.php nicht weitergeben.

const DB_DSN = 'mysql:host=localhost;dbname=perlensortierer;charset=utf8mb4';
const DB_USER = 'benutzer';
const DB_PASS = 'passwort';

// Langer Zufallswert, derselbe kommt in zugangsdaten.py (API_KEY) und in PERLEN_API_KEY auf dem PC.
// Erzeugen z.B. mit: python -c "import secrets; print(secrets.token_hex(24))"
const API_KEY = 'hier-einen-langen-zufaelligen-schluessel-eintragen';
