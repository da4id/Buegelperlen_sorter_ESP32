<?php
// Schnittstelle fuer die Trainingsdaten des Perlensortierers.
// Jede Anfrage braucht den Header  X-Api-Key: <Schluessel aus config.php>
//   API_KEY_GERAET  ESP32: darf nur anlegen (POST), auch ueber HTTP, weil HTTPS auf dem ESP32 zu viel Speicher braucht
//   API_KEY         PC: darf alles, aber nur ueber HTTPS
//
// POST (JSON):
//   {"aktion": "lauf_start", "aufbau": "schwarz-8", "gain": 16, "integration_ms": 154, "bemerkung": "..."}
//       -> {"messlauf_id": 3}
//   {"aktion": "farbe_start", "messlauf_id": 3, "name": "gelb", "fach": 7}      (fach null bei leer)
//       -> {"farbe_id": 12}
//   {"aktion": "perlen", "farbe_id": 12, "perlen": [{"perle": 0, "messungen": [[r, g, b, c], ...]}, ...]}
//       -> {"gespeichert": 4}
//   {"aktion": "sortierung", "klasse": "blau", "fach": 5, "marge": 412.3, "unsicher": false,
//    "messungen": [[r, g, b, c], ...]}                                          (Protokoll beim Sortieren)
//       -> {"perle": 1234}
//
// GET:
//   api.php?uebersicht=1                      -> JSON: Laeufe mit Farben und Anzahl Perlen
//   api.php  [?aufbau=schwarz-8] [&lauf=3,4]  -> CSV aller Messungen (ohne ignorieren = 1)

require __DIR__ . '/config.php';

function antwort($status, $daten)
{
    http_response_code($status);
    header('Content-Type: application/json; charset=utf-8');
    // MySQL-Fehlermeldungen sind je nach Server nicht UTF-8, ohne SUBSTITUTE kaeme eine leere Antwort
    echo json_encode($daten, JSON_UNESCAPED_UNICODE | JSON_INVALID_UTF8_SUBSTITUTE);
    exit;
}

function zahl($quelle, $feld, $min, $max)
{
    if (!isset($quelle[$feld]) || !is_int($quelle[$feld]) || $quelle[$feld] < $min || $quelle[$feld] > $max) {
        antwort(400, ['fehler' => "Feld '$feld' muss eine Ganzzahl von $min bis $max sein"]);
    }
    return $quelle[$feld];
}

function text($quelle, $feld, $muster)
{
    if (!isset($quelle[$feld]) || !is_string($quelle[$feld]) || !preg_match($muster, $quelle[$feld])) {
        antwort(400, ['fehler' => "Feld '$feld' fehlt oder enthaelt unerlaubte Zeichen"]);
    }
    return $quelle[$feld];
}

function laufStart($db, $in)
{
    $bemerkung = null;
    if (isset($in['bemerkung']) && is_string($in['bemerkung']) && $in['bemerkung'] !== '') {
        $bemerkung = function_exists('mb_substr') ? mb_substr($in['bemerkung'], 0, 255) : substr($in['bemerkung'], 0, 255);
    }
    $st = $db->prepare('INSERT INTO messlauf (aufbau, gain, integration_ms, bemerkung) VALUES (?, ?, ?, ?)');
    $st->execute([
        text($in, 'aufbau', '/^[A-Za-z0-9_.-]{1,50}$/'),
        zahl($in, 'gain', 1, 60),
        zahl($in, 'integration_ms', 1, 700),
        $bemerkung,
    ]);
    antwort(200, ['messlauf_id' => (int)$db->lastInsertId()]);
}

function farbeStart($db, $in)
{
    $messlaufId = zahl($in, 'messlauf_id', 1, 4294967295);
    $fach = isset($in['fach']) ? zahl($in, 'fach', 0, 99) : null;
    $name = text($in, 'name', '/^[A-Za-z0-9_-]{1,30}$/');

    $st = $db->prepare('SELECT id FROM messlauf WHERE id = ?');
    $st->execute([$messlaufId]);
    if (!$st->fetch()) {
        antwort(404, ['fehler' => "Messlauf $messlaufId gibt es nicht"]);
    }
    $st = $db->prepare('INSERT INTO farbe (messlauf_id, name, fach) VALUES (?, ?, ?)');
    $st->execute([$messlaufId, $name, $fach]);
    antwort(200, ['farbe_id' => (int)$db->lastInsertId()]);
}

function perlen($db, $in)
{
    $farbeId = zahl($in, 'farbe_id', 1, 4294967295);
    if (!isset($in['perlen']) || !is_array($in['perlen']) || count($in['perlen']) > 500) {
        antwort(400, ['fehler' => "Feld 'perlen' muss eine Liste mit hoechstens 500 Perlen sein"]);
    }

    // erst alles pruefen, dann in einer Transaktion schreiben
    $zeilen = [];
    foreach ($in['perlen'] as $perle) {
        if (!is_array($perle)) {
            antwort(400, ['fehler' => 'Jede Perle muss ein Objekt sein']);
        }
        $perleNr = zahl($perle, 'perle', 0, 65535);
        if (!isset($perle['messungen']) || !is_array($perle['messungen']) || count($perle['messungen']) > 20) {
            antwort(400, ['fehler' => "Perle $perleNr: 'messungen' muss eine Liste mit hoechstens 20 Eintraegen sein"]);
        }
        foreach (array_values($perle['messungen']) as $nr => $messung) {
            if (!is_array($messung) || count($messung) !== 4) {
                antwort(400, ['fehler' => "Perle $perleNr: jede Messung braucht [r, g, b, c]"]);
            }
            $werte = array_values($messung);
            foreach ($werte as $wert) {
                if (!is_int($wert) || $wert < 0 || $wert > 65535) {
                    antwort(400, ['fehler' => "Perle $perleNr: Messwerte muessen Ganzzahlen von 0 bis 65535 sein"]);
                }
            }
            $zeilen[] = array_merge([$farbeId, $perleNr, $nr], $werte);
        }
    }

    $st = $db->prepare('SELECT id FROM farbe WHERE id = ?');
    $st->execute([$farbeId]);
    if (!$st->fetch()) {
        antwort(404, ['fehler' => "Farbe $farbeId gibt es nicht"]);
    }

    // IGNORE: eine nochmals gesendete Perle wird nicht doppelt gespeichert
    $st = $db->prepare('INSERT IGNORE INTO messung (farbe_id, perle, nr, r, g, b, c) VALUES (?, ?, ?, ?, ?, ?, ?)');
    $db->beginTransaction();
    $neu = 0;
    foreach ($zeilen as $zeile) {
        $st->execute($zeile);
        $neu += $st->rowCount();
    }
    $db->commit();
    antwort(200, ['gespeichert' => $neu]);
}

// eine beim Sortieren erkannte Perle protokollieren (Tabelle sortierung, eine Zeile pro Messung)
function sortierung($db, $in)
{
    $klasse = text($in, 'klasse', '/^[A-Za-z0-9_-]{1,30}$/');
    $fach = isset($in['fach']) ? zahl($in, 'fach', -1, 99) : null;
    if (!isset($in['marge']) || !(is_int($in['marge']) || is_float($in['marge'])) || !is_finite($in['marge'])) {
        antwort(400, ['fehler' => "Feld 'marge' muss eine Zahl sein"]);
    }
    $unsicher = !empty($in['unsicher']) ? 1 : 0;
    if (!isset($in['messungen']) || !is_array($in['messungen']) || count($in['messungen']) < 1 || count($in['messungen']) > 20) {
        antwort(400, ['fehler' => "'messungen' muss eine Liste mit 1 bis 20 Eintraegen sein"]);
    }
    $messungen = [];
    foreach (array_values($in['messungen']) as $messung) {
        if (!is_array($messung) || count($messung) !== 4) {
            antwort(400, ['fehler' => 'Jede Messung braucht [r, g, b, c]']);
        }
        foreach ($messung as $wert) {
            if (!is_int($wert) || $wert < 0 || $wert > 65535) {
                antwort(400, ['fehler' => 'Messwerte muessen Ganzzahlen von 0 bis 65535 sein']);
            }
        }
        $messungen[] = array_values($messung);
    }

    $db->beginTransaction();
    $perle = (int)$db->query('SELECT COALESCE(MAX(perle), 0) + 1 FROM sortierung FOR UPDATE')->fetchColumn();
    $st = $db->prepare('INSERT INTO sortierung (perle, nr, r, g, b, c, klasse, fach, marge, unsicher)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)');
    foreach ($messungen as $nr => $m) {
        $st->execute([$perle, $nr, $m[0], $m[1], $m[2], $m[3], $klasse, $fach, $in['marge'], $unsicher]);
    }
    $db->commit();
    antwort(200, ['perle' => $perle]);
}

function uebersicht($db)
{
    $st = $db->query(
        'SELECT l.id AS lauf, l.aufbau, l.erstellt, l.bemerkung, f.id AS farbe_id, f.name AS farbe, f.fach,
                COUNT(DISTINCT m.perle) AS perlen
         FROM messlauf l
         LEFT JOIN farbe f ON f.messlauf_id = l.id
         LEFT JOIN messung m ON m.farbe_id = f.id AND m.ignorieren = 0
         GROUP BY l.id, l.aufbau, l.erstellt, l.bemerkung, f.id, f.name, f.fach
         ORDER BY l.id, f.id'
    );
    antwort(200, $st->fetchAll());
}

function export($db)
{
    $sql = 'SELECT l.id AS lauf, l.aufbau, f.id AS farbe_id, f.name AS farbe, f.fach, m.perle, m.nr, m.r, m.g, m.b, m.c
            FROM messung m
            JOIN farbe f ON f.id = m.farbe_id
            JOIN messlauf l ON l.id = f.messlauf_id
            WHERE m.ignorieren = 0';
    $param = [];
    if (isset($_GET['aufbau']) && is_string($_GET['aufbau']) && $_GET['aufbau'] !== '') {
        $sql .= ' AND l.aufbau = ?';
        $param[] = $_GET['aufbau'];
    }
    if (isset($_GET['lauf']) && is_string($_GET['lauf']) && $_GET['lauf'] !== '') {
        $ids = array_map('intval', explode(',', $_GET['lauf']));
        $sql .= ' AND l.id IN (' . implode(',', array_fill(0, count($ids), '?')) . ')';
        $param = array_merge($param, $ids);
    }
    $sql .= ' ORDER BY l.id, f.id, m.perle, m.nr';

    $st = $db->prepare($sql);
    $st->execute($param);
    header('Content-Type: text/csv; charset=utf-8');
    $aus = fopen('php://output', 'w');
    fputcsv($aus, ['lauf', 'aufbau', 'farbe_id', 'farbe', 'fach', 'perle', 'nr', 'r', 'g', 'b', 'c'], ',', '"', '');
    while ($zeile = $st->fetch()) {
        fputcsv($aus, $zeile, ',', '"', '');
    }
    exit;
}

$schluessel = isset($_SERVER['HTTP_X_API_KEY']) ? $_SERVER['HTTP_X_API_KEY'] : '';
$istPc = hash_equals(API_KEY, $schluessel);
$istGeraet = defined('API_KEY_GERAET') && hash_equals(API_KEY_GERAET, $schluessel);
if (!$istPc && !$istGeraet) {
    antwort(403, ['fehler' => 'Ungueltiger API-Schluessel']);
}
$https = (isset($_SERVER['HTTPS']) && $_SERVER['HTTPS'] !== '' && $_SERVER['HTTPS'] !== 'off')
    || (isset($_SERVER['REQUEST_SCHEME']) && $_SERVER['REQUEST_SCHEME'] === 'https')
    || (isset($_SERVER['SERVER_PORT']) && (int)$_SERVER['SERVER_PORT'] === 443);
if ($istPc && !$https) {
    antwort(403, ['fehler' => 'Der PC-Schluessel ist nur ueber HTTPS erlaubt']);
}

try {
    $db = new PDO(DB_DSN, DB_USER, DB_PASS, [
        PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION,
        PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC,
    ]);

    if ($_SERVER['REQUEST_METHOD'] === 'GET') {
        if (!$istPc) {
            antwort(403, ['fehler' => 'Abrufen nur mit dem PC-Schluessel']);
        }
        if (isset($_GET['uebersicht'])) {
            uebersicht($db);
        }
        export($db);
    }
    if ($_SERVER['REQUEST_METHOD'] !== 'POST') {
        antwort(405, ['fehler' => 'Nur GET und POST']);
    }

    $in = json_decode(file_get_contents('php://input'), true);
    if (!is_array($in) || !isset($in['aktion'])) {
        antwort(400, ['fehler' => "JSON mit Feld 'aktion' erwartet"]);
    }
    // jede Funktion beendet die Anfrage selbst mit antwort()
    switch ($in['aktion']) {
        case 'lauf_start':
            laufStart($db, $in);
            break;
        case 'farbe_start':
            farbeStart($db, $in);
            break;
        case 'perlen':
            perlen($db, $in);
            break;
        case 'sortierung':
            sortierung($db, $in);
            break;
        default:
            antwort(400, ['fehler' => 'Unbekannte aktion']);
    }
} catch (PDOException $e) {
    error_log('Perlensortierer api.php: ' . $e->getMessage());
    // Details nur fuer den PC-Schluessel, der Geraeteschluessel geht evtl. unverschluesselt uebers Netz
    antwort(500, $istPc ? ['fehler' => 'Datenbankfehler', 'detail' => $e->getMessage()] : ['fehler' => 'Datenbankfehler']);
}
