-- Protokoll der Live-Sortierung: jede Messung jeder sortierten Perle und was das Modell
-- erkannt hat. Zusaetzlich zu schema.sql importieren.
-- Eine Zeile pro Messung; die Messungen einer Perle haben dieselbe perle-Nummer.

CREATE TABLE sortierung (
    id       INT UNSIGNED      NOT NULL AUTO_INCREMENT,
    erstellt TIMESTAMP         NOT NULL DEFAULT CURRENT_TIMESTAMP,
    perle    INT UNSIGNED      NOT NULL COMMENT 'fortlaufende Nummer der Perle, vom Server vergeben',
    nr       TINYINT UNSIGNED  NOT NULL COMMENT 'Messung innerhalb der Perle (mit Nachmessen bis 7)',
    r        SMALLINT UNSIGNED NOT NULL,
    g        SMALLINT UNSIGNED NOT NULL,
    b        SMALLINT UNSIGNED NOT NULL,
    c        SMALLINT UNSIGNED NOT NULL,
    klasse   VARCHAR(30)       NOT NULL COMMENT 'vom Modell erkannte Farbe',
    fach     TINYINT           NULL     COMMENT 'Fach, in das die Perle ging (-1 = Ausschuss)',
    marge    FLOAT             NOT NULL COMMENT 'Sicherheit: Abstand zur besten Farbe mit anderem Fach',
    unsicher TINYINT(1)        NOT NULL DEFAULT 0 COMMENT '1 = als unsicher in den Ausschuss',
    PRIMARY KEY (id),
    KEY idx_sortierung_perle (perle),
    KEY idx_sortierung_erstellt (erstellt)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4;
