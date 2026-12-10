-- Trainingsdaten fuer den Perlensortierer.
-- Einmalig in die MariaDB beim Hoster importieren (z.B. ueber phpMyAdmin).
--
-- messlauf  1 : n  farbe  1 : n  messung
--   messlauf = eine Trainings-Sitzung mit einem bestimmten Hardware-Stand (aufbau)
--   farbe    = ein Durchgang mit einer einzigen Farbe im Becher (oder "leer")
--   messung  = ein Sensorwert; die Messungen einer Perle haben dieselbe perle-Nummer
--
-- Das Protokoll der Live-Sortierung steht in schema_sortierung.sql.

CREATE TABLE messlauf (
    id             INT UNSIGNED      NOT NULL AUTO_INCREMENT,
    aufbau         VARCHAR(50)       NOT NULL COMMENT 'Hardware-Stand, z.B. schwarz-8',
    gain           TINYINT UNSIGNED  NOT NULL COMMENT 'Sensor-Gain (1, 4, 16, 60)',
    integration_ms SMALLINT UNSIGNED NOT NULL COMMENT 'Sensor-Integrationszeit',
    bemerkung      VARCHAR(255)      NULL,
    erstellt       TIMESTAMP         NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    KEY idx_messlauf_aufbau (aufbau)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4;

CREATE TABLE farbe (
    id          INT UNSIGNED NOT NULL AUTO_INCREMENT,
    messlauf_id INT UNSIGNED NOT NULL,
    name        VARCHAR(30)  NOT NULL COMMENT 'z.B. gelb, blau_hell, leer',
    fach        TINYINT      NULL     COMMENT 'Servo-Fach, NULL bei leer',
    erstellt    TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    CONSTRAINT fk_farbe_messlauf FOREIGN KEY (messlauf_id) REFERENCES messlauf (id) ON DELETE CASCADE
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4;

CREATE TABLE messung (
    id         INT UNSIGNED      NOT NULL AUTO_INCREMENT,
    farbe_id   INT UNSIGNED      NOT NULL,
    perle      SMALLINT UNSIGNED NOT NULL COMMENT 'laufende Nummer der Perle innerhalb der Farbe',
    nr         TINYINT UNSIGNED  NOT NULL COMMENT 'Messung innerhalb der Perle (0..3)',
    r          SMALLINT UNSIGNED NOT NULL,
    g          SMALLINT UNSIGNED NOT NULL,
    b          SMALLINT UNSIGNED NOT NULL,
    c          SMALLINT UNSIGNED NOT NULL COMMENT 'Clear-Kanal (Gesamthelligkeit)',
    ignorieren TINYINT(1)        NOT NULL DEFAULT 0 COMMENT '1 = beim Training weglassen, z.B. falsche Perle im Becher',
    erstellt   TIMESTAMP         NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    -- verhindert doppelte Zeilen, wenn der ESP32 nach einem Timeout nochmals sendet
    UNIQUE KEY uq_messung (farbe_id, perle, nr),
    CONSTRAINT fk_messung_farbe FOREIGN KEY (farbe_id) REFERENCES farbe (id) ON DELETE CASCADE
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4;
