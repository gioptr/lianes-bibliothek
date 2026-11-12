-- =====================================================================
--  Lianes Bibliothek – Erweiterungen zur Datenbank
--  Läuft NACH liane_bibliothek.sql. Ändert keine Tabelle und keine View,
--  sondern ergänzt nur zwei Trigger als Sicherheitsnetz.
--  Die Datei kann beliebig oft ausgeführt werden (DROP ... IF EXISTS).
--
--  Die App funktioniert auch OHNE diese Datei – sie prüft dieselben
--  Regeln schon selbst. Die Trigger schützen zusätzlich vor Fehlern,
--  wenn jemand direkt in der Workbench Daten einträgt.
-- =====================================================================

USE LianeBibliothek;


-- ---------------------------------------------------------------------
-- 1) Trigger: Nur verleihbare Exemplare an aktive Mitglieder verleihen
--
--    Warum? Das Schema verhindert Doppelverleih (OffenesExemplarID +
--    UNIQUE), aber NICHT, dass ein Exemplar verliehen wird, das
--    "in Reparatur", "verloren" oder "ausgemustert" ist – oder dass ein
--    deaktiviertes Mitglied etwas ausleiht. Ein CHECK kann das nicht,
--    weil er nur die eigene Zeile sieht. Ein Trigger darf in andere
--    Tabellen schauen.
--
--    Gilt nur für OFFENE Ausleihen (ZurueckAm IS NULL). Alte,
--    abgeschlossene Ausleihen lassen sich weiterhin nachtragen.
-- ---------------------------------------------------------------------
DROP TRIGGER IF EXISTS trg_ausleihe_vor_insert;

DELIMITER $$
CREATE TRIGGER trg_ausleihe_vor_insert
BEFORE INSERT ON Ausleihe
FOR EACH ROW
BEGIN
    DECLARE v_status VARCHAR(15);
    DECLARE v_aktiv  TINYINT;

    IF NEW.ZurueckAm IS NULL THEN
        SELECT Bestandsstatus INTO v_status
        FROM   Exemplar
        WHERE  ExemplarID = NEW.ExemplarID;

        IF v_status <> 'im Bestand' THEN
            SIGNAL SQLSTATE '45000'
                SET MESSAGE_TEXT = 'Dieses Exemplar ist nicht im Bestand und kann nicht verliehen werden.';
        END IF;

        SELECT IstAktiv INTO v_aktiv
        FROM   Mitglied
        WHERE  MitgliedID = NEW.MitgliedID;

        IF v_aktiv = 0 THEN
            SIGNAL SQLSTATE '45000'
                SET MESSAGE_TEXT = 'Dieses Mitglied ist deaktiviert und kann nichts ausleihen.';
        END IF;
    END IF;
END$$
DELIMITER ;


-- ---------------------------------------------------------------------
-- 2) Trigger: Ein verliehenes Exemplar nicht aussortieren
--
--    Warum? Sonst gäbe es Exemplare, die gleichzeitig "ausgemustert"
--    bzw. "in Reparatur" UND bei jemandem zu Hause sind – ein
--    Widerspruch. Erst die Rückgabe eintragen, dann den Status ändern.
--    "verloren" bleibt erlaubt: Genau das passiert ja unterwegs.
-- ---------------------------------------------------------------------
DROP TRIGGER IF EXISTS trg_exemplar_vor_update;

DELIMITER $$
CREATE TRIGGER trg_exemplar_vor_update
BEFORE UPDATE ON Exemplar
FOR EACH ROW
BEGIN
    IF NEW.Bestandsstatus IN ('in Reparatur', 'ausgemustert')
       AND NEW.Bestandsstatus <> OLD.Bestandsstatus
       AND EXISTS (SELECT 1 FROM Ausleihe
                   WHERE ExemplarID = NEW.ExemplarID AND ZurueckAm IS NULL) THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Dieses Exemplar ist gerade verliehen. Bitte zuerst die Rückgabe eintragen.';
    END IF;
END$$
DELIMITER ;


-- Kontrolle: Diese Abfrage muss zwei Zeilen liefern.
SELECT TRIGGER_NAME, EVENT_MANIPULATION, EVENT_OBJECT_TABLE
FROM   information_schema.TRIGGERS
WHERE  TRIGGER_SCHEMA = 'LianeBibliothek';
