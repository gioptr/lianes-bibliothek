-- =====================================================================
--  Lianes Bibliotheksverwaltungssystem
--  MySQL 8.0+  |  Normalisiert bis 3NF  |  Deutsche Bezeichner
-- =====================================================================
--
--  Namenskonvention
--  * Tabellen in der Einzahl: Buch, Exemplar, Ausleihe ...
--  * Keine Umlaute/ß in Tabellen- und Spaltennamen (ae, oe, ue, ss),
--    damit es später in Website-Code und URLs keine Probleme gibt.
--    In den DATEN selbst sind Umlaute ganz normal erlaubt.
--
--  ENTWURF (Entitäten & Beziehungen)
--  ---------------------------------
--  Autor     1 ── n  BuchAutor  n ── 1  Buch      (Buch ↔ Autor: n:m)
--  Genre     1 ── n  Buch                         (ein Buch hat ein Genre)
--  Verlag    1 ── n  Buch                         (ein Buch hat einen Verlag)
--  Buch      1 ── n  Exemplar                     (ein Titel, mehrere Exemplare)
--  Exemplar  1 ── n  Ausleihe  n ── 1  Mitglied   (Exemplar ↔ Mitglied: n:m über Ausleihe)
--
--  Warum diese Aufteilung?
--  * Titel, Autor, Verlag & Genre stehen jeweils nur EINMAL in der DB
--    → keine Widersprüche, wenn sich etwas ändert.
--  * Ein Buch kann mehrere Autor:innen haben → Verknüpfungstabelle BuchAutor.
--  * Liane kann ein Buch mehrfach besitzen → ausgeliehen wird ein konkretes
--    Exemplar, nicht der abstrakte Titel.
--  * "Ausgeliehen" wird NICHT gespeichert, sondern aus Ausleihe abgeleitet
--    (ZurueckAm IS NULL = noch unterwegs). Gespeichert wäre es redundant.
--  * Namen & Adressen sind atomar aufgeteilt (Vorname/Nachname, Strasse/Ort) → 1NF.
-- =====================================================================


-- ---------------------------------------------------------------------
-- 0) Schema anlegen
-- ---------------------------------------------------------------------
DROP SCHEMA IF EXISTS LianeBibliothek;
CREATE SCHEMA LianeBibliothek
    DEFAULT CHARACTER SET utf8mb4
    DEFAULT COLLATE utf8mb4_unicode_ci;
USE LianeBibliothek;


-- ---------------------------------------------------------------------
-- 1) DDL: Tabellen
--    Reihenfolge: zuerst Tabellen ohne Fremdschlüssel, dann die abhängigen.
-- ---------------------------------------------------------------------

-- Autor:innen
CREATE TABLE Autor (
    AutorID        INT AUTO_INCREMENT PRIMARY KEY,
    Vorname        VARCHAR(100) NOT NULL,
    Nachname       VARCHAR(100) NOT NULL,
    Geburtsjahr    SMALLINT,
    Nationalitaet  VARCHAR(100),
    CONSTRAINT chk_autor_geburtsjahr CHECK (Geburtsjahr IS NULL OR Geburtsjahr BETWEEN 1000 AND 2100)
);

-- Genres (eigene Tabelle statt Freitext → keine Schreibvarianten wie "Krimi"/"krimi")
CREATE TABLE Genre (
    GenreID  INT AUTO_INCREMENT PRIMARY KEY,
    Name     VARCHAR(50) NOT NULL UNIQUE
);

-- Verlage
CREATE TABLE Verlag (
    VerlagID  INT AUTO_INCREMENT PRIMARY KEY,
    Name      VARCHAR(150) NOT NULL UNIQUE,
    Ort       VARCHAR(100)
);

-- Bücher (das Werk, unabhängig von der Anzahl physischer Exemplare)
CREATE TABLE Buch (
    BuchID            INT AUTO_INCREMENT PRIMARY KEY,
    ISBN              CHAR(13) NOT NULL UNIQUE,          -- ISBN-13, nur Ziffern, feste Länge → CHAR
    Titel             VARCHAR(255) NOT NULL,
    Erscheinungsjahr  SMALLINT,
    Sprache           CHAR(2) NOT NULL DEFAULT 'de',     -- ISO-Sprachcode: de, en, ...
    Seiten            SMALLINT UNSIGNED,
    GenreID           INT NOT NULL,
    VerlagID          INT,
    CONSTRAINT chk_buch_isbn    CHECK (ISBN REGEXP '^[0-9]{13}$'),
    CONSTRAINT chk_buch_jahr    CHECK (Erscheinungsjahr IS NULL OR Erscheinungsjahr BETWEEN 1450 AND 2100),
    CONSTRAINT chk_buch_seiten  CHECK (Seiten IS NULL OR Seiten > 0),
    CONSTRAINT fk_buch_genre    FOREIGN KEY (GenreID)  REFERENCES Genre(GenreID),
    CONSTRAINT fk_buch_verlag   FOREIGN KEY (VerlagID) REFERENCES Verlag(VerlagID)
);

-- Verknüpfungstabelle Buch ↔ Autor (Viele-zu-viele)
-- Zusammengesetzter Primärschlüssel: dieselbe Kombination darf es nur einmal geben.
CREATE TABLE BuchAutor (
    BuchID   INT NOT NULL,
    AutorID  INT NOT NULL,
    PRIMARY KEY (BuchID, AutorID),
    CONSTRAINT fk_buchautor_buch  FOREIGN KEY (BuchID)  REFERENCES Buch(BuchID)   ON DELETE CASCADE,
    CONSTRAINT fk_buchautor_autor FOREIGN KEY (AutorID) REFERENCES Autor(AutorID) ON DELETE CASCADE
);

-- Physische Exemplare
CREATE TABLE Exemplar (
    ExemplarID         INT AUTO_INCREMENT PRIMARY KEY,
    BuchID             INT NOT NULL,
    Anschaffungsdatum  DATE NOT NULL DEFAULT (CURRENT_DATE),
    Zustand            VARCHAR(10) NOT NULL DEFAULT 'gut',      -- aktueller Zustand
    Standort           VARCHAR(20),                              -- z. B. "Regal A3"
    -- Bestandsstatus ≠ "ausgeliehen": Ausgeliehen wird aus Ausleihe abgeleitet.
    -- Hier steht nur, ob das Exemplar überhaupt verleihbar ist.
    Bestandsstatus     VARCHAR(15) NOT NULL DEFAULT 'im Bestand',
    Vermerk            TEXT,
    CONSTRAINT chk_exemplar_zustand CHECK (Zustand IN ('neu', 'gut', 'gebraucht', 'beschädigt')),
    CONSTRAINT chk_exemplar_status  CHECK (Bestandsstatus IN ('im Bestand', 'in Reparatur', 'verloren', 'ausgemustert')),
    CONSTRAINT fk_exemplar_buch     FOREIGN KEY (BuchID) REFERENCES Buch(BuchID)
);

-- Mitglieder (Lianes Freund:innen, die Bücher ausleihen)
CREATE TABLE Mitglied (
    MitgliedID      INT AUTO_INCREMENT PRIMARY KEY,
    Vorname         VARCHAR(100) NOT NULL,
    Nachname        VARCHAR(100) NOT NULL,
    Email           VARCHAR(255) UNIQUE,
    Telefon         VARCHAR(20),                     -- VARCHAR wegen "+49 ..." und führender Nullen
    Strasse         VARCHAR(150),
    PLZ             VARCHAR(10),
    Ort             VARCHAR(100),
    Beitrittsdatum  DATE NOT NULL DEFAULT (CURRENT_DATE),
    IstAktiv        TINYINT(1) NOT NULL DEFAULT 1,
    CONSTRAINT chk_mitglied_aktiv CHECK (IstAktiv IN (0, 1))
);

-- Ausleihen (verbindet Exemplar und Mitglied + Zeitraum)
CREATE TABLE Ausleihe (
    AusleiheID           INT AUTO_INCREMENT PRIMARY KEY,
    ExemplarID           INT NOT NULL,
    MitgliedID           INT NOT NULL,
    AusgeliehenAm        DATE NOT NULL DEFAULT (CURRENT_DATE),       -- Tag des Ausleihens
    LeihdauerTage        SMALLINT NOT NULL DEFAULT 30,               -- z. B. 30 oder 60 Tage
    -- Voraussichtlicher Rückgabetag: wird BERECHNET, nicht eingetippt
    -- → kann nie im Widerspruch zu AusgeliehenAm + LeihdauerTage stehen.
    FaelligAm            DATE AS (AusgeliehenAm + INTERVAL LeihdauerTage DAY) STORED,
    ZurueckAm            DATE NULL,                                  -- tatsächliche Rückgabe; NULL = noch unterwegs
    Verlaengerungen      TINYINT NOT NULL DEFAULT 0,                 -- Anzahl Verlängerungen
    ZustandBeiAusleihe   VARCHAR(10) NOT NULL,
    ZustandBeiRueckgabe  VARCHAR(10) NULL,
    Vermerk              TEXT,                                       -- Sonstiges
    -- Hilfsspalte: enthält die ExemplarID nur, solange die Ausleihe offen ist.
    -- Der UNIQUE-Index verhindert, dass dasselbe Exemplar zweimal gleichzeitig verliehen wird.
    OffenesExemplarID    INT AS (IF(ZurueckAm IS NULL, ExemplarID, NULL)) STORED UNIQUE,
    CONSTRAINT chk_ausleihe_dauer         CHECK (LeihdauerTage BETWEEN 7 AND 120),
    CONSTRAINT chk_ausleihe_verlaengerung CHECK (Verlaengerungen BETWEEN 0 AND 2),
    CONSTRAINT chk_ausleihe_rueckgabe     CHECK (ZurueckAm IS NULL OR ZurueckAm >= AusgeliehenAm),
    CONSTRAINT chk_ausleihe_zustand_aus   CHECK (ZustandBeiAusleihe  IN ('neu', 'gut', 'gebraucht', 'beschädigt')),
    CONSTRAINT chk_ausleihe_zustand_ein   CHECK (ZustandBeiRueckgabe IN ('neu', 'gut', 'gebraucht', 'beschädigt')),
    -- Rückgabezustand gibt es genau dann, wenn das Buch zurück ist
    CONSTRAINT chk_ausleihe_zustand_rueck CHECK ((ZurueckAm IS NULL) = (ZustandBeiRueckgabe IS NULL)),
    -- RESTRICT: Ein Exemplar / Mitglied mit Ausleihhistorie kann nicht einfach gelöscht werden.
    CONSTRAINT fk_ausleihe_exemplar FOREIGN KEY (ExemplarID) REFERENCES Exemplar(ExemplarID) ON DELETE RESTRICT,
    CONSTRAINT fk_ausleihe_mitglied FOREIGN KEY (MitgliedID) REFERENCES Mitglied(MitgliedID) ON DELETE RESTRICT
);

-- Indizes für häufige Abfragen (Fremdschlüssel bekommen in MySQL automatisch einen Index)
CREATE INDEX idx_buch_titel     ON Buch(Titel);
CREATE INDEX idx_autor_name     ON Autor(Nachname, Vorname);
CREATE INDEX idx_ausleihe_offen ON Ausleihe(ZurueckAm, FaelligAm);


-- ---------------------------------------------------------------------
-- 2) DML: Daten einfügen
--    Hinweis: Personen, Adressen, E-Mails und ISBNs sind synthetische Testdaten.
-- ---------------------------------------------------------------------

INSERT INTO Genre (Name) VALUES
    ('Roman'),            -- 1
    ('Krimi'),            -- 2
    ('Science-Fiction'),  -- 3
    ('Fantasy'),          -- 4
    ('Sachbuch'),         -- 5
    ('Philosophie'),      -- 6
    ('Kinderbuch');       -- 7

INSERT INTO Verlag (Name, Ort) VALUES
    ('Suhrkamp',     'Berlin'),     -- 1
    ('Diogenes',     'Zürich'),     -- 2
    ('Heyne',        'München'),    -- 3
    ('Rowohlt',      'Hamburg'),    -- 4
    ('dtv',          'München'),    -- 5
    ('Reclam',       'Ditzingen'),  -- 6
    ('Thienemann',   'Stuttgart');  -- 7

INSERT INTO Autor (Vorname, Nachname, Geburtsjahr, Nationalitaet) VALUES
    ('Hermann',   'Hesse',        1877, 'Deutschland/Schweiz'),  -- 1
    ('Friedrich', 'Dürrenmatt',   1921, 'Schweiz'),              -- 2
    ('Patrick',   'Süskind',      1949, 'Deutschland'),          -- 3
    ('Frank',     'Herbert',      1920, 'USA'),                  -- 4
    ('Ursula K.', 'Le Guin',      1929, 'USA'),                  -- 5
    ('Terry',     'Pratchett',    1948, 'Großbritannien'),       -- 6
    ('Neil',      'Gaiman',       1960, 'Großbritannien'),       -- 7
    ('Yuval Noah','Harari',       1976, 'Israel'),               -- 8
    ('Immanuel',  'Kant',         1724, 'Preußen'),              -- 9
    ('Michael',   'Ende',         1929, 'Deutschland'),          -- 10
    ('Juli',      'Zeh',          1974, 'Deutschland'),          -- 11
    ('Cixin',     'Liu',          1963, 'China');                -- 12

INSERT INTO Buch (ISBN, Titel, Erscheinungsjahr, Sprache, Seiten, GenreID, VerlagID) VALUES
    ('9783518000001', 'Der Steppenwolf',                         1927, 'de', 288, 1, 1),    -- 1
    ('9783518000002', 'Siddhartha',                              1922, 'de', 128, 1, 1),    -- 2
    ('9783257000003', 'Der Richter und sein Henker',             1952, 'de', 128, 2, 2),    -- 3
    ('9783257000004', 'Das Parfum',                              1985, 'de', 320, 1, 2),    -- 4
    ('9783453000005', 'Der Wüstenplanet',                        1965, 'de', 800, 3, 3),    -- 5
    ('9783453000006', 'Die linke Hand der Dunkelheit',           1969, 'de', 352, 3, 3),    -- 6
    ('9783453000007', 'Ein gutes Omen',                          1990, 'de', 464, 4, 3),    -- 7
    ('9783453000008', 'Die drei Sonnen',                         2008, 'de', 592, 3, 3),    -- 8
    ('9783423000009', 'Eine kurze Geschichte der Menschheit',    2011, 'de', 528, 5, 5),    -- 9
    ('9783150000010', 'Kritik der reinen Vernunft',              1781, 'de', 1008, 6, 6),   -- 10
    ('9783522000011', 'Die unendliche Geschichte',               1979, 'de', 480, 7, 7),    -- 11
    ('9783522000012', 'Momo',                                    1973, 'de', 304, 7, 7),    -- 12
    ('9783630000013', 'Unterleuten',                             2016, 'de', 640, 1, NULL), -- 13 (Verlag unbekannt)
    ('9780000000014', 'The Ones Who Walk Away from Omelas',      1973, 'en', 32,  3, NULL), -- 14
    ('9783499000015', 'Homo Deus',                               2015, 'de', 576, 5, 4);    -- 15

-- Buch ↔ Autor (Buch 7 hat zwei Autoren → Grund für die n:m-Tabelle)
INSERT INTO BuchAutor (BuchID, AutorID) VALUES
    (1, 1), (2, 1),
    (3, 2),
    (4, 3),
    (5, 4),
    (6, 5), (14, 5),
    (7, 6), (7, 7),
    (8, 12),
    (9, 8), (15, 8),
    (10, 9),
    (11, 10), (12, 10),
    (13, 11);

-- Exemplare (manche Bücher besitzt Liane doppelt)
INSERT INTO Exemplar (BuchID, Anschaffungsdatum, Zustand, Standort) VALUES
    (1,  '2019-03-12', 'gebraucht', 'Regal A1'),  -- 1
    (2,  '2019-03-12', 'gut',       'Regal A1'),  -- 2
    (2,  '2023-08-01', 'neu',       'Regal A1'),  -- 3  (zweites Exemplar)
    (3,  '2020-01-20', 'gut',       'Regal B2'),  -- 4
    (4,  '2018-11-05', 'gebraucht', 'Regal A2'),  -- 5
    (5,  '2021-06-15', 'gut',       'Regal C1'),  -- 6
    (5,  '2024-02-10', 'neu',       'Regal C1'),  -- 7  (zweites Exemplar)
    (6,  '2022-04-02', 'gut',       'Regal C1'),  -- 8
    (7,  '2020-12-24', 'beschädigt','Regal C3'),  -- 9
    (8,  '2023-05-30', 'neu',       'Regal C2'),  -- 10
    (9,  '2021-09-09', 'gut',       'Regal D1'),  -- 11
    (10, '2017-10-01', 'gebraucht', 'Regal D3'),  -- 12
    (11, '2016-12-24', 'gebraucht', 'Regal E1'),  -- 13
    (12, '2016-12-24', 'gut',       'Regal E1'),  -- 14
    (13, '2022-07-18', 'gut',       'Regal A3'),  -- 15
    (14, '2024-09-03', 'neu',       'Regal C2'),  -- 16
    (15, '2022-01-11', 'gut',       'Regal D1');  -- 17

-- Exemplar 9 hat einen Kaffeefleck abbekommen (siehe Ausleihe) und ist nicht verleihbar
UPDATE Exemplar
SET    Bestandsstatus = 'in Reparatur',
       Vermerk        = 'Kaffeefleck S. 120, Seiten wellig – trocknen lassen'
WHERE  ExemplarID = 9;

INSERT INTO Mitglied (Vorname, Nachname, Email, Telefon, Strasse, PLZ, Ort, Beitrittsdatum) VALUES
    ('Mara',    'Klein',     'mara.klein@example.com',    '+49 170 1111111', 'Lindenstraße 4',   '20095', 'Hamburg',   '2023-01-10'),  -- 1
    ('Jonas',   'Weber',     'jonas.weber@example.com',   '+49 171 2222222', 'Bergweg 12',       '70173', 'Stuttgart', '2023-02-14'),  -- 2
    ('Selin',   'Arslan',    'selin.arslan@example.com',  '+49 172 3333333', 'Hafenstraße 7',    '20459', 'Hamburg',   '2023-03-03'),  -- 3
    ('Tobias',  'Schmidt',   'tobias.schmidt@example.com',NULL,              'Am Markt 1',       '10115', 'Berlin',    '2023-06-21'),  -- 4
    ('Lena',    'Hoffmann',  'lena.hoffmann@example.com', '+49 174 5555555', 'Rosenweg 9',       '80331', 'München',   '2024-01-05'),  -- 5
    ('Amir',    'Haddad',    'amir.haddad@example.com',   '+49 175 6666666', 'Elbchaussee 30',   '22763', 'Hamburg',   '2024-04-18'),  -- 6
    ('Sophie',  'Becker',    NULL,                        '+49 176 7777777', 'Gartenstraße 2',   '70176', 'Stuttgart', '2024-09-01'),  -- 7
    ('Paul',    'Neumann',   'paul.neumann@example.com',  '+49 177 8888888', 'Kirchplatz 5',     '50667', 'Köln',      '2025-03-15');  -- 8

-- Ausleihen: abgeschlossene (mit ZurueckAm) und offene (ZurueckAm = NULL)
-- FaelligAm fehlt bewusst: MySQL berechnet es aus AusgeliehenAm + LeihdauerTage.
INSERT INTO Ausleihe (ExemplarID, MitgliedID, AusgeliehenAm, LeihdauerTage, ZurueckAm, ZustandBeiAusleihe, ZustandBeiRueckgabe, Vermerk) VALUES
    (1,  1, '2025-01-05', 30, '2025-01-28', 'gebraucht', 'gebraucht', NULL),
    (6,  2, '2025-02-01', 30, '2025-03-10', 'gut',       'gut',       'Eine Woche zu spät – war im Urlaub'),
    (11, 3, '2025-03-10', 30, '2025-04-02', 'gut',       'gut',       NULL),
    (4,  4, '2025-04-02', 60, '2025-05-20', 'gut',       'gut',       NULL),
    (13, 7, '2025-05-20', 30, '2025-06-15', 'gebraucht', 'gebraucht', NULL),
    (2,  5, '2025-06-01', 30, '2025-06-28', 'gut',       'gut',       NULL),
    (10, 6, '2025-08-14', 60, '2025-10-01', 'neu',       'neu',       NULL),
    (8,  1, '2025-10-01', 30, '2025-11-15', 'gut',       'gut',       NULL),
    (9,  8, '2026-01-12', 30, '2026-02-05', 'gut',       'beschädigt','Kaffeefleck S. 120 – Paul bietet Ersatz an'),
    (12, 2, '2026-03-03', 30, '2026-04-10', 'gebraucht', 'gebraucht', NULL),
    (16, 3, '2026-06-10', 30, '2026-06-25', 'neu',       'neu',       NULL),
    -- noch offen:
    (6,  1, '2026-10-01', 30, NULL, 'gut',       NULL, NULL),                              -- überfällig
    (3,  2, '2026-10-28', 30, NULL, 'neu',       NULL, NULL),
    (5,  4, '2026-08-20', 30, NULL, 'gebraucht', NULL, 'Am 01.10. per WhatsApp erinnert'), -- überfällig
    (15, 5, '2026-11-01', 60, NULL, 'gut',       NULL, NULL),
    (17, 6, '2026-11-05', 30, NULL, 'gut',       NULL, NULL),
    (14, 7, '2026-11-08', 30, NULL, 'gut',       NULL, 'Für die Tochter');


-- ---------------------------------------------------------------------
-- 3) DDL/DML in Aktion: typische Pflegevorgänge
-- ---------------------------------------------------------------------

-- ALTER: Liane möchte Bewertungen notieren
ALTER TABLE Buch
    ADD COLUMN Bewertung TINYINT NULL,
    ADD CONSTRAINT chk_buch_bewertung CHECK (Bewertung IS NULL OR Bewertung BETWEEN 1 AND 5);

UPDATE Buch SET Bewertung = 5 WHERE BuchID IN (1, 5, 12);
UPDATE Buch SET Bewertung = 4 WHERE BuchID IN (3, 7, 9);

-- UPDATE: Jonas bringt "Siddhartha" (Exemplar 3) zurück – Datum + Zustand erfassen
UPDATE Ausleihe
SET    ZurueckAm           = '2026-11-12',
       ZustandBeiRueckgabe = 'gut',
       Vermerk             = 'Eselsohr S. 40'
WHERE  ExemplarID = 3 AND ZurueckAm IS NULL;

UPDATE Exemplar SET Zustand = 'gut' WHERE ExemplarID = 3;   -- aktueller Zustand des Exemplars

-- UPDATE: Amir verlängert "Homo Deus" um 30 Tage → FaelligAm rechnet sich automatisch neu
UPDATE Ausleihe
SET    LeihdauerTage   = LeihdauerTage + 30,
       Verlaengerungen = Verlaengerungen + 1
WHERE  ExemplarID = 17 AND ZurueckAm IS NULL;

-- INSERT: Neue Ausleihe (heutiges Datum und 30 Tage Leihdauer kommen aus den DEFAULTs)
INSERT INTO Ausleihe (ExemplarID, MitgliedID, ZustandBeiAusleihe)
VALUES (3, 8, 'gut');

-- DELETE: Ein nie benutztes Mitglied ohne Ausleihen entfernen
-- (Mitglieder mit Ausleihhistorie verhindert der Fremdschlüssel mit ON DELETE RESTRICT)
INSERT INTO Mitglied (Vorname, Nachname, Email) VALUES ('Test', 'Person', 'test@example.com');
DELETE FROM Mitglied WHERE Email = 'test@example.com';


-- ---------------------------------------------------------------------
-- 4) Views: praktische Sichten für den Alltag (und später für die Website)
-- ---------------------------------------------------------------------

-- Bücherkatalog mit Autor:innen, Genre und Verlag (ein Buch = eine Zeile)
CREATE VIEW vw_Katalog AS
SELECT  b.BuchID,
        b.Titel,
        GROUP_CONCAT(CONCAT(a.Vorname, ' ', a.Nachname) ORDER BY a.Nachname SEPARATOR ', ') AS Autoren,
        g.Name   AS Genre,
        v.Name   AS Verlag,
        b.Erscheinungsjahr,
        b.Bewertung
FROM    Buch b
JOIN    Genre g            ON g.GenreID = b.GenreID
LEFT JOIN Verlag v         ON v.VerlagID = b.VerlagID
LEFT JOIN BuchAutor ba     ON ba.BuchID = b.BuchID
LEFT JOIN Autor a          ON a.AutorID = ba.AutorID
GROUP BY b.BuchID, b.Titel, g.Name, v.Name, b.Erscheinungsjahr, b.Bewertung;

-- Verfügbarkeit je Exemplar – abgeleitet, nicht gespeichert
CREATE VIEW vw_Verfuegbarkeit AS
SELECT  e.ExemplarID,
        b.Titel,
        e.Standort,
        e.Zustand,
        CASE
            WHEN au.AusleiheID IS NOT NULL     THEN 'ausgeliehen'
            WHEN e.Bestandsstatus <> 'im Bestand' THEN CONCAT('nicht verfügbar (', e.Bestandsstatus, ')')
            ELSE 'verfügbar'
        END AS Status,
        CONCAT(m.Vorname, ' ', m.Nachname) AS AusgeliehenVon,
        au.FaelligAm
FROM    Exemplar e
JOIN    Buch b            ON b.BuchID = e.BuchID
LEFT JOIN Ausleihe au     ON au.ExemplarID = e.ExemplarID AND au.ZurueckAm IS NULL
LEFT JOIN Mitglied m      ON m.MitgliedID = au.MitgliedID;

-- Überfällige Ausleihen
CREATE VIEW vw_Ueberfaellig AS
SELECT  au.AusleiheID,
        b.Titel,
        CONCAT(m.Vorname, ' ', m.Nachname) AS Mitglied,
        m.Email,
        au.AusgeliehenAm,
        au.FaelligAm,
        DATEDIFF(CURRENT_DATE, au.FaelligAm) AS TageUeberfaellig
FROM    Ausleihe au
JOIN    Exemplar e   ON e.ExemplarID = au.ExemplarID
JOIN    Buch b       ON b.BuchID = e.BuchID
JOIN    Mitglied m   ON m.MitgliedID = au.MitgliedID
WHERE   au.ZurueckAm IS NULL
  AND   au.FaelligAm < CURRENT_DATE;

-- Alle Ausleihen mit berechnetem Status und Resttagen (zum Kalkulieren)
CREATE VIEW vw_Ausleihuebersicht AS
SELECT  au.AusleiheID,
        b.Titel,
        CONCAT(m.Vorname, ' ', m.Nachname) AS Mitglied,
        au.AusgeliehenAm,
        au.LeihdauerTage,
        au.FaelligAm,
        au.ZurueckAm,
        CASE
            WHEN au.ZurueckAm IS NULL AND au.FaelligAm < CURRENT_DATE THEN 'überfällig'
            WHEN au.ZurueckAm IS NULL                                 THEN 'offen'
            WHEN au.ZurueckAm > au.FaelligAm                          THEN 'verspätet zurück'
            ELSE 'pünktlich zurück'
        END AS Ausleihstatus,
        CASE WHEN au.ZurueckAm IS NULL THEN DATEDIFF(au.FaelligAm, CURRENT_DATE) END AS RestTage,
        au.Verlaengerungen,
        au.ZustandBeiAusleihe,
        au.ZustandBeiRueckgabe,
        au.Vermerk
FROM    Ausleihe au
JOIN    Exemplar e   ON e.ExemplarID = au.ExemplarID
JOIN    Buch b       ON b.BuchID = e.BuchID
JOIN    Mitglied m   ON m.MitgliedID = au.MitgliedID;


-- ---------------------------------------------------------------------
-- 5) Beispielabfragen
-- ---------------------------------------------------------------------

-- Katalog
SELECT * FROM vw_Katalog ORDER BY Titel;

-- Was steht gerade im Regal, was ist unterwegs?
SELECT * FROM vw_Verfuegbarkeit ORDER BY Status, Titel;

-- Wer muss erinnert werden?
SELECT * FROM vw_Ueberfaellig ORDER BY TageUeberfaellig DESC;

-- Alle offenen Ausleihen: wann kommt was zurück?
SELECT Titel, Mitglied, AusgeliehenAm, LeihdauerTage, FaelligAm, RestTage, Ausleihstatus, Verlaengerungen
FROM   vw_Ausleihuebersicht
WHERE  ZurueckAm IS NULL
ORDER BY FaelligAm;

-- Bücher, die in schlechterem Zustand zurückkamen
SELECT Titel, Mitglied, ZurueckAm, ZustandBeiAusleihe, ZustandBeiRueckgabe, Vermerk
FROM   vw_Ausleihuebersicht
WHERE  ZustandBeiRueckgabe <> ZustandBeiAusleihe;

-- Beliebteste Bücher (Anzahl Ausleihen über alle Exemplare)
SELECT  b.Titel, COUNT(au.AusleiheID) AS AnzahlAusleihen
FROM    Buch b
LEFT JOIN Exemplar e  ON e.BuchID = b.BuchID
LEFT JOIN Ausleihe au ON au.ExemplarID = e.ExemplarID
GROUP BY b.BuchID, b.Titel
ORDER BY AnzahlAusleihen DESC, b.Titel
LIMIT 5;

-- Ausleihverhalten pro Mitglied
SELECT  CONCAT(m.Vorname, ' ', m.Nachname)  AS Mitglied,
        COUNT(au.AusleiheID)                AS Ausleihen,
        SUM(au.ZurueckAm > au.FaelligAm)    AS VerspaetetZurueck,
        SUM(au.ZurueckAm IS NULL)           AS AktuellAusgeliehen
FROM    Mitglied m
LEFT JOIN Ausleihe au ON au.MitgliedID = m.MitgliedID
GROUP BY m.MitgliedID, Mitglied
ORDER BY Ausleihen DESC;


-- ---------------------------------------------------------------------
-- 6) Constraint-Tests (auskommentiert – zum Ausprobieren einzeln ausführen,
--    jede Zeile muss mit einem Fehler abbrechen)
-- ---------------------------------------------------------------------
-- INSERT INTO Buch (ISBN, Titel, GenreID) VALUES ('123', 'Kaputte ISBN', 1);                  -- CHECK ISBN-Format
-- INSERT INTO Buch (ISBN, Titel, GenreID) VALUES ('9783518000001', 'Doppelte ISBN', 1);        -- UNIQUE ISBN
-- INSERT INTO Buch (ISBN, Titel, GenreID) VALUES ('9783518999999', 'Ohne Genre', 99);         -- FOREIGN KEY Genre
-- INSERT INTO Ausleihe (ExemplarID, MitgliedID, LeihdauerTage, ZustandBeiAusleihe) VALUES (1, 1, 365, 'gut'); -- CHECK Leihdauer
-- INSERT INTO Ausleihe (ExemplarID, MitgliedID, ZustandBeiAusleihe) VALUES (6, 2, 'gut');     -- UNIQUE: Exemplar 6 ist schon verliehen
-- UPDATE Ausleihe SET ZurueckAm = CURRENT_DATE WHERE AusleiheID = 12;                         -- CHECK: Rückgabe ohne Zustand
-- UPDATE Ausleihe SET Verlaengerungen = 3 WHERE AusleiheID = 12;                              -- CHECK: max. 2 Verlängerungen
-- INSERT INTO Genre (Name) VALUES (NULL);                                                      -- NOT NULL
-- DELETE FROM Mitglied WHERE MitgliedID = 1;                                                   -- FK RESTRICT (hat Ausleihen)
