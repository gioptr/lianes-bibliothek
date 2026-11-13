"""Tests für src/crud.py gegen die ECHTE MySQL-Datenbank.

ACHTUNG: Die Tests verändern Daten (verleihen, zurückgeben, anlegen, löschen).
Danach die Datenbank bitte neu importieren (liane_bibliothek.sql + 02_erweiterungen.sql).

Die erwarteten Zahlen passen zu einem frischen Import der Testdaten im November 2026.
Später verschieben sich "überfällig" und "bald fällig", weil die Testdaten feste Daten haben.

Start im Projektordner:   python tests/test_crud.py
"""

import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import text  # noqa: E402

from src import crud, db  # noqa: E402
from src.crud import BibliothekFehler  # noqa: E402

bestanden = 0


def ok(bedingung: bool, name: str) -> None:
    """Zählt einen bestandenen Test oder bricht mit dem Namen ab."""
    global bestanden
    assert bedingung, f"FEHLGESCHLAGEN: {name}"
    bestanden += 1
    print(f"  ✔ {name}")


def erwarte_fehler(funktion, teiltext: str, name: str) -> None:
    """Die Funktion MUSS einen BibliothekFehler werfen, der `teiltext` enthält."""
    try:
        funktion()
    except BibliothekFehler as fehler:
        ok(teiltext.lower() in str(fehler).lower(), f"{name}  →  „{fehler}“")
        return
    raise AssertionError(f"FEHLGESCHLAGEN (kein Fehler geworfen): {name}")


def sql(befehl: str, **params):
    """Roh-SQL über dieselbe Fehlerübersetzung wie die App (zum Testen der DB-Regeln)."""
    with crud._transaktion() as conn:
        return conn.execute(text(befehl), params)


def wert(befehl: str, **params):
    with db.get_engine().connect() as conn:
        return conn.execute(text(befehl), params).scalar()


print("\n1) Lesen")
k = crud.kennzahlen()
ok(k["Buecher"] == 15 and k["Exemplare"] == 17, f"Kennzahlen: {k}")
ok(k["Verliehen"] == 6 and k["Ueberfaellig"] == 2, "6 verliehen, 2 überfällig")
kat = crud.katalog()
ok(len(kat) == 15, "Katalog hat 15 Bücher")
ok(kat.set_index("Titel").loc["Ein gutes Omen", "Status"] == "in Reparatur", "Ein gutes Omen: in Reparatur")
ok(kat.set_index("Titel").loc["Siddhartha", "Status"] == "verfügbar", "Siddhartha: 1 von 2 verfügbar")
ok(kat.set_index("Titel").loc["Das Parfum", "Status"] == "verliehen", "Das Parfum: verliehen")
ok(len(crud.katalog("hesse")) == 2, "Suche 'hesse' findet 2 Bücher (Autor)")
ok(len(crud.katalog("wüsten")) == 1, "Suche 'wüsten' findet 1 Buch (Titel)")
ok(len(crud.katalog("'; DROP TABLE Buch; --")) == 0, "SQL-Injection-Versuch findet einfach nichts")
ok(wert("SELECT COUNT(*) FROM Buch") == 15, "… und die Tabelle Buch ist noch da")
frei = crud.verfuegbare_exemplare()
ok(len(frei) == 10, f"10 Exemplare verfügbar ({len(frei)})")
ok("Ein gutes Omen" not in set(frei["Titel"]), "Exemplar in Reparatur ist NICHT in der Verleih-Auswahl")
ok(len(crud.offene_ausleihen()) == 6, "6 offene Ausleihen")
ok(list(crud.ueberfaellige()["Mitglied"]) == ["Tobias Schmidt", "Mara Klein"], "Überfällig: Tobias, Mara")
ok(len(crud.mitglieder()) == 8, "8 Mitglieder")
ok(len(crud.stat_meistverliehen()) > 0 and len(crud.stat_genres()) == 7, "Statistiken liefern Daten")
ok(crud.stat_puenktlichkeit()["quote"] == 75, "Pünktlichkeitsquote 75 % (9 von 12)")
ok(crud.stat_ausleihen_pro_monat()["Ausleihen"].sum() == 18, "Ausleihen pro Monat: Summe 18")

print("\n2) Verleihen")
steppenwolf = int(frei[frei["Titel"] == "Der Steppenwolf"].iloc[0]["ExemplarID"])
faellig = crud.verleihen(steppenwolf, 3, 30, "gebraucht", "Testausleihe")
ok(faellig == date.today() + timedelta(days=30), f"Verleihen klappt, fällig am {faellig}")
erwarte_fehler(lambda: crud.verleihen(steppenwolf, 2), "schon verliehen", "Doppelverleih (App-Funktion)")
erwarte_fehler(
    lambda: sql("INSERT INTO Ausleihe (ExemplarID, MitgliedID, ZustandBeiAusleihe) VALUES (6, 2, 'gut')"),
    "schon verliehen", "Doppelverleih (direkt in der DB: UNIQUE OffenesExemplarID)")
erwarte_fehler(lambda: crud.verleihen(9, 2), "nicht verliehen werden", "Exemplar in Reparatur verleihen")
erwarte_fehler(lambda: crud.verleihen(4, 2, 5), "zwischen 7 und 120", "Leihdauer 5 Tage")
erwarte_fehler(lambda: crud.verleihen(4, 2, 365), "zwischen 7 und 120", "Leihdauer 365 Tage")
erwarte_fehler(
    lambda: sql("INSERT INTO Ausleihe (ExemplarID, MitgliedID, LeihdauerTage, ZustandBeiAusleihe) VALUES (4, 1, 365, 'gut')"),
    "zwischen 7 und 120", "Leihdauer 365 direkt in der DB (CHECK)")
crud.mitglied_aktiv_setzen(8, False)
erwarte_fehler(lambda: crud.verleihen(4, 8), "deaktiviert", "Deaktiviertes Mitglied leiht aus")
ok(8 not in set(crud.mitglieder(nur_aktive=True)["MitgliedID"]), "Deaktiviertes Mitglied fehlt in der Auswahl")
crud.mitglied_aktiv_setzen(8, True)
ok(8 in set(crud.mitglieder(nur_aktive=True)["MitgliedID"]), "Reaktivieren klappt")
rueck = crud.verleihen(4, 2, 14, ausgeliehen_am=date.today() - timedelta(days=10))
ok(rueck == date.today() + timedelta(days=4), "Rückdatiert verleihen (vor 10 Tagen, 14 Tage)")
ok(len(crud.bald_faellig(7)) == 1, "… erscheint unter 'bald fällig'")

print("\n3) Verlängern")
aid = wert("SELECT AusleiheID FROM Ausleihe WHERE ExemplarID = :e AND ZurueckAm IS NULL", e=steppenwolf)
ok(crud.verlaengern(aid, 14) == date.today() + timedelta(days=44), "1. Verlängerung (+14 Tage)")
ok(crud.verlaengern(aid, 14) == date.today() + timedelta(days=58), "2. Verlängerung (+14 Tage)")
erwarte_fehler(lambda: crud.verlaengern(aid, 7), "2-mal verlängert", "3. Verlängerung (App-Funktion)")
erwarte_fehler(
    lambda: sql("UPDATE Ausleihe SET Verlaengerungen = 3 WHERE AusleiheID = :a", a=aid),
    "höchstens 2-mal", "3. Verlängerung direkt in der DB (CHECK)")
lena = wert("SELECT AusleiheID FROM Ausleihe WHERE ExemplarID = 15 AND ZurueckAm IS NULL")
erwarte_fehler(lambda: crud.verlaengern(lena, 90), "höchstens noch 60", "Verlängern über 120 Tage hinaus")

print("\n4) Rückgabe")
crud.zurueckgeben(aid, "beschädigt", "Wasserschaden", bestandsstatus="in Reparatur")
ok(wert("SELECT ZustandBeiRueckgabe FROM Ausleihe WHERE AusleiheID = :a", a=aid) == "beschädigt", "Rückgabe mit Zustand")
ok(wert("SELECT Vermerk FROM Ausleihe WHERE AusleiheID = :a", a=aid) == "Testausleihe · Wasserschaden", "Vermerk wird angehängt")
ok(wert("SELECT CONCAT(Zustand, '/', Bestandsstatus) FROM Exemplar WHERE ExemplarID = :e", e=steppenwolf)
   == "beschädigt/in Reparatur", "Exemplar: Zustand + 'in Reparatur' aktualisiert")
erwarte_fehler(lambda: crud.zurueckgeben(aid, "gut"), "schon als zurückgegeben", "Doppelte Rückgabe")
erwarte_fehler(lambda: crud.verlaengern(aid, 7), "schon zurück", "Verlängern nach Rückgabe")
erwarte_fehler(
    lambda: sql("UPDATE Ausleihe SET ZurueckAm = CURRENT_DATE WHERE AusleiheID = 12"),
    "zustand", "Rückgabe ohne Zustand direkt in der DB (CHECK)")
erwarte_fehler(
    lambda: crud.zurueckgeben(12, "gut", zurueck_am=date(2026, 1, 1)),
    "nicht vor dem ausleihdatum", "Rückgabedatum vor Ausleihdatum (CHECK)")

print("\n5) Erinnern")
notiz = crud.erinnerung_vermerken(14, "WhatsApp")
ok(wert("SELECT Vermerk FROM Ausleihe WHERE AusleiheID = 14") == f"Am 01.10. per WhatsApp erinnert · {notiz}", "Erinnerung an vorhandenen Vermerk angehängt")
crud.erinnerung_vermerken(12, "E-Mail")
ok(wert("SELECT Vermerk FROM Ausleihe WHERE AusleiheID = 12").startswith("Erinnert am"), "Erinnerung bei leerem Vermerk")

print("\n6) Bücher")
erwarte_fehler(lambda: crud.buch_anlegen("Test", "123", 1, [1]), "13 Ziffern", "Ungültige ISBN (zu kurz)")
erwarte_fehler(lambda: crud.buch_anlegen("Test", "9783257229531", 1, [1]), "prüfziffer", "Ungültige ISBN (Prüfziffer)")
erwarte_fehler(lambda: crud.buch_anlegen("", "9783257229530", 1, [1]), "titel", "Buch ohne Titel")
erwarte_fehler(lambda: crud.buch_anlegen("Test", "9783257229530", 1, []), "autor", "Buch ohne Autor")
erwarte_fehler(
    lambda: sql("INSERT INTO Buch (ISBN, Titel, GenreID) VALUES ('123', 'Kaputte ISBN', 1)"),
    "13 ziffern", "Ungültige ISBN direkt in der DB (CHECK)")
ok(crud.isbn_bereinigen("3-257-22953-2") == "9783257229530", "ISBN-10 wird in ISBN-13 umgewandelt")
neu = crud.buch_anlegen(
    "Der Vorleser", "978-3-257-22953-0", 1, ["Bernhard Schlink", 1], jahr=1995, seiten=208,
    verlag=2, bewertung=5, anzahl_exemplare=2, standort="Regal B1", zustand="neu")
ok(wert("SELECT COUNT(*) FROM Exemplar WHERE BuchID = :b", b=neu) == 2, "Buch mit 2 Exemplaren angelegt")
ok(wert("SELECT COUNT(*) FROM BuchAutor WHERE BuchID = :b", b=neu) == 2, "… und 2 Autoren verknüpft (1 neu angelegt)")
ok(wert("SELECT COUNT(*) FROM Autor WHERE Nachname = 'Schlink'") == 1, "Neuer Autor 'Bernhard Schlink' existiert")
erwarte_fehler(lambda: crud.buch_anlegen("Kopie", "9783257229530", 1, [1]), "isbn gibt es schon", "Doppelte ISBN (UNIQUE)")
ok(wert("SELECT COUNT(*) FROM Buch WHERE Titel = 'Kopie'") == 0, "Rollback: fehlgeschlagenes Buch wurde nicht gespeichert")
vorher = wert("SELECT COUNT(*) FROM Genre")
erwarte_fehler(lambda: crud.buch_anlegen("Kopie", "9783257229530", "Lyrik", ["Neu Autor"]), "isbn gibt es schon", "Doppelte ISBN mit neuem Genre")
ok(wert("SELECT COUNT(*) FROM Genre") == vorher, "Rollback: das neue Genre wurde NICHT angelegt")
crud.buch_aendern(neu, "Der Vorleser (Neuausgabe)", "9783257229530", "Zeitgeschichte", ["Schlink, Bernhard"],
                  jahr=1997, verlag="Kleiner Testverlag", bewertung=4)
b = crud.buch(neu)
ok(b["Titel"].endswith("(Neuausgabe)") and b["Erscheinungsjahr"] == 1997 and len(b["AutorIDs"]) == 1, "Buch ändern")
ok(wert("SELECT COUNT(*) FROM Genre WHERE Name = 'Zeitgeschichte'") == 1, "Neues Genre beim Ändern angelegt")
ok(wert("SELECT COUNT(*) FROM Verlag WHERE Name = 'Kleiner Testverlag'") == 1, "Neuer Verlag beim Ändern angelegt")
crud.buch_aendern(1, "Der Steppenwolf", "9783518000001", 1, [1], jahr=1927, seiten=288, verlag=1, bewertung=5)
ok(True, "Bestehendes Buch mit Test-ISBN lässt sich weiter speichern")
erwarte_fehler(lambda: crud.buch_aendern(1, "Der Steppenwolf", "9783518000009", 1, [1]), "prüfziffer", "Geänderte ISBN wird geprüft")
crud.buch_bewerten(2, 3)
ok(wert("SELECT Bewertung FROM Buch WHERE BuchID = 2") == 3, "Bewertung setzen")
erwarte_fehler(lambda: sql("UPDATE Buch SET Bewertung = 9 WHERE BuchID = 2"), "1 und 5", "Bewertung 9 (CHECK)")
ex = crud.exemplar_hinzufuegen(neu, "gut", "Regal B1")
ok(crud.exemplar_entfernen(ex) == "geloescht", "Nie verliehenes Exemplar wird gelöscht")
ok(crud.exemplar_entfernen(1) == "ausgemustert", "Exemplar mit Geschichte wird ausgemustert")
erwarte_fehler(lambda: crud.exemplar_entfernen(6), "gerade verliehen", "Verliehenes Exemplar entfernen")
erwarte_fehler(lambda: crud.exemplar_aendern(6, "gut", "Regal C1", "ausgemustert", None), "gerade verliehen", "Verliehenes Exemplar ausmustern")
crud.exemplar_aendern(9, "gut", "Regal C3", "im Bestand", None)
ok("Ein gutes Omen" in set(crud.verfuegbare_exemplare()["Titel"]), "Repariertes Exemplar ist wieder verleihbar")
ok(crud.buch_entfernen(neu) == "geloescht", "Nie verliehenes Buch wird gelöscht")
ok(wert("SELECT COUNT(*) FROM BuchAutor WHERE BuchID = :b", b=neu) == 0, "… Autor-Verknüpfungen sind mit weg (CASCADE)")
erwarte_fehler(lambda: crud.buch_entfernen(4), "gerade verliehen", "Verliehenes Buch entfernen")
ok(crud.buch_entfernen(10) == "ausgemustert", "Buch mit Geschichte wird ausgemustert")
ok(crud.katalog().set_index("Titel").loc["Kritik der reinen Vernunft", "Status"] == "nicht im Bestand", "Ausgemustertes Buch: 'nicht im Bestand'")
ok(wert("SELECT COUNT(*) FROM Ausleihe a JOIN Exemplar e ON e.ExemplarID = a.ExemplarID WHERE e.BuchID = 10") == 1, "… die Ausleih-Geschichte ist noch da")

print("\n7) Mitglieder")
erwarte_fehler(lambda: crud.mitglied_loeschen(1), "deaktivieren", "Mitglied mit Geschichte löschen (App-Funktion)")
erwarte_fehler(lambda: sql("DELETE FROM Mitglied WHERE MitgliedID = 1"), "ausleih-geschichte", "… direkt in der DB (FK RESTRICT)")
erwarte_fehler(lambda: crud.mitglied_anlegen("", "Ohne"), "vorname und nachname", "Mitglied ohne Vornamen")
erwarte_fehler(lambda: crud.mitglied_anlegen("Eva", "Test", "keine-mail"), "e-mail", "Kaputte E-Mail-Adresse")
erwarte_fehler(lambda: crud.mitglied_anlegen("Eva", "Test", "mara.klein@example.com"), "anderen mitglied", "Doppelte E-Mail (UNIQUE)")
m1 = crud.mitglied_anlegen("Eva", "Test", "", "  ", ort="Michelstadt")
m2 = crud.mitglied_anlegen("Udo", "Test")
ok(wert("SELECT Email IS NULL AND Telefon IS NULL FROM Mitglied WHERE MitgliedID = :m", m=m1) == 1, "Leere Felder werden NULL (zwei Mitglieder ohne E-Mail möglich)")
crud.mitglied_aendern(m1, "Eva", "Beispiel", "eva@example.com", "+49 151 000000", "Weg 1", "64720", "Michelstadt")
ok(wert("SELECT Nachname FROM Mitglied WHERE MitgliedID = :m", m=m1) == "Beispiel", "Mitglied ändern")
crud.mitglied_loeschen(m1)
crud.mitglied_loeschen(m2)
ok(wert("SELECT COUNT(*) FROM Mitglied WHERE Nachname IN ('Test', 'Beispiel')") == 0, "Mitglied ohne Geschichte wird gelöscht")
mara = crud.mitglieder().set_index("Name").loc["Mara Klein"]
ok((mara["Ausleihen"], mara["Puenktlich"], mara["Verspaetet"], mara["Ueberfaellig"]) == (3, 1, 1, 1), "Zuverlässigkeit Mara: 1 pünktlich, 1 verspätet, 1 überfällig")
ok(len(crud.ausleihen_von_mitglied(1)) == 3 and len(crud.ausleihen_von_buch(5)) == 2, "Ausleih-Geschichte je Mitglied und je Buch")

print("\n8) Trigger aus 02_erweiterungen.sql (falls importiert)")
if wert("SELECT COUNT(*) FROM information_schema.TRIGGERS WHERE TRIGGER_SCHEMA = DATABASE()") >= 2:
    sql("UPDATE Exemplar SET Bestandsstatus = 'verloren' WHERE ExemplarID = 16")
    erwarte_fehler(
        lambda: sql("INSERT INTO Ausleihe (ExemplarID, MitgliedID, ZustandBeiAusleihe) VALUES (16, 1, 'gut')"),
        "nicht im bestand", "Trigger: verlorenes Exemplar direkt per SQL verleihen")
    erwarte_fehler(
        lambda: sql("UPDATE Exemplar SET Bestandsstatus = 'ausgemustert' WHERE ExemplarID = 6"),
        "gerade verliehen", "Trigger: verliehenes Exemplar direkt per SQL ausmustern")
    sql("INSERT INTO Ausleihe (ExemplarID, MitgliedID, AusgeliehenAm, ZurueckAm, ZustandBeiAusleihe, ZustandBeiRueckgabe) "
        "VALUES (16, 1, '2024-01-01', '2024-01-20', 'gut', 'gut')")
    ok(True, "Trigger: alte, abgeschlossene Ausleihe lässt sich weiterhin nachtragen")
else:
    print("  – übersprungen (Trigger nicht installiert)")

print(f"\nAlle {bestanden} Prüfungen bestanden ✅  –  bitte die Datenbank jetzt neu importieren.\n")
