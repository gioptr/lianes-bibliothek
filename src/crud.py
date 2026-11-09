"""Alle Datenbank-Funktionen der App (CRUD = Create, Read, Update, Delete).

Diese Datei kennt KEINE Buttons und keine Seiten – nur SQL.
Die Seiten in seiten/ rufen diese Funktionen auf und zeigen das Ergebnis an.

Drei Grundregeln, die überall gelten:
1. SQL wird immer mit text() und gebundenen Parametern (:name) geschrieben,
   nie mit f-Strings aus Nutzereingaben  -> Schutz vor SQL-Injection.
2. Geschrieben wird immer in einer Transaktion (engine.begin()):
   Entweder klappt alles oder nichts wird gespeichert.
3. Datenbankfehler werden in verständliche deutsche Meldungen übersetzt
   (BibliothekFehler). Die App zeigt nur diese Meldung, nie einen Traceback.
"""

from __future__ import annotations

import re
from contextlib import contextmanager
from datetime import date

import pandas as pd
import streamlit as st
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from src import db

# ---------------------------------------------------------------------
# Feste Werte – sie spiegeln die CHECK-Regeln aus der Datenbank
# ---------------------------------------------------------------------
ZUSTAENDE = ["neu", "gut", "gebraucht", "beschädigt"]
BESTANDSSTATUS = ["im Bestand", "in Reparatur", "verloren", "ausgemustert"]
MIN_LEIHDAUER = 7
MAX_LEIHDAUER = 120
STANDARD_LEIHDAUER = 30
MAX_VERLAENGERUNGEN = 2
SPRACHEN = {
    "de": "Deutsch",
    "en": "Englisch",
    "fr": "Französisch",
    "it": "Italienisch",
    "es": "Spanisch",
    "tr": "Türkisch",
    "nl": "Niederländisch",
    "pl": "Polnisch",
}


class BibliothekFehler(Exception):
    """Ein Fehler mit einer Meldung, die Liane direkt lesen kann."""


# =====================================================================
#  Grundbausteine: lesen, schreiben, Fehler übersetzen
# =====================================================================

@st.cache_data(ttl=15, show_spinner=False)
def _lese(sql: str, params: dict | None = None) -> pd.DataFrame:
    """R: Führt ein SELECT aus und gibt das Ergebnis als Tabelle (DataFrame) zurück.

    Das Ergebnis wird 15 Sekunden gemerkt (Cache), damit nicht jeder Klick die
    Datenbank fragt. Nach jedem Schreibvorgang wird der Cache geleert, damit
    die Seiten sofort den neuen Stand zeigen.
    """
    with db.get_engine().connect() as conn:
        return pd.read_sql(text(sql), conn, params=params or {})


@contextmanager
def _transaktion():
    """C/U/D: Öffnet eine Transaktion zum Schreiben.

    - Alles im with-Block gehört zusammen (Commit am Ende, sonst Rollback).
    - Danach wird der Lese-Cache geleert.
    - Datenbankfehler werden in eine verständliche Meldung übersetzt.
    """
    try:
        with db.get_engine().begin() as conn:
            yield conn
    except SQLAlchemyError as fehler:
        raise BibliothekFehler(_uebersetze(fehler)) from fehler
    finally:
        st.cache_data.clear()


def cache_leeren() -> None:
    """Vergisst alle gemerkten Abfrage-Ergebnisse (z. B. nach Änderungen direkt in der Workbench)."""
    st.cache_data.clear()


def _uebersetze(fehler: Exception) -> str:
    """Macht aus einer MySQL-Fehlermeldung einen Satz für Menschen."""
    original = getattr(fehler, "orig", fehler)
    args = getattr(original, "args", ())
    code = args[0] if args and isinstance(args[0], int) else None
    meldung = str(args[1]) if len(args) > 1 else str(original)
    klein = meldung.lower()

    # 1062 = UNIQUE verletzt (etwas gibt es schon)
    if code == 1062:
        if "offenesexemplarid" in klein:
            return "Dieses Exemplar ist gerade schon verliehen. Bitte zuerst die Rückgabe eintragen."
        if "isbn" in klein:
            return "Ein Buch mit dieser ISBN gibt es schon in deiner Bibliothek."
        if "email" in klein:
            return "Diese E-Mail-Adresse gehört schon zu einem anderen Mitglied."
        if "genre" in klein:
            return "Dieses Genre gibt es schon."
        if "verlag" in klein:
            return "Diesen Verlag gibt es schon."
        return "Diesen Eintrag gibt es schon."

    # 3819 = CHECK verletzt (ein Wert ist nicht erlaubt)
    if code == 3819:
        regeln = {
            "chk_buch_isbn": "Die ISBN muss aus genau 13 Ziffern bestehen.",
            "chk_buch_jahr": "Das Erscheinungsjahr muss zwischen 1450 und 2100 liegen.",
            "chk_buch_seiten": "Die Seitenzahl muss größer als 0 sein.",
            "chk_buch_bewertung": "Die Bewertung muss zwischen 1 und 5 Sternen liegen.",
            "chk_autor_geburtsjahr": "Das Geburtsjahr sieht nicht richtig aus.",
            "chk_exemplar_zustand": "Dieser Zustand ist nicht erlaubt.",
            "chk_exemplar_status": "Dieser Bestandsstatus ist nicht erlaubt.",
            "chk_ausleihe_dauer": f"Die Leihdauer muss zwischen {MIN_LEIHDAUER} und {MAX_LEIHDAUER} Tagen liegen.",
            "chk_ausleihe_verlaengerung": f"Ein Buch kann höchstens {MAX_VERLAENGERUNGEN}-mal verlängert werden.",
            "chk_ausleihe_rueckgabe": "Das Rückgabedatum darf nicht vor dem Ausleihdatum liegen.",
            "chk_ausleihe_zustand_aus": "Dieser Zustand ist nicht erlaubt.",
            "chk_ausleihe_zustand_ein": "Dieser Zustand ist nicht erlaubt.",
            "chk_ausleihe_zustand_rueck": "Zur Rückgabe gehört immer auch der Zustand des Buchs.",
        }
        for name, satz in regeln.items():
            if name in klein:
                return satz
        return "Ein Wert passt nicht zu den Regeln der Bibliothek."

    # 1451 = Löschen verboten, weil noch etwas daran hängt (FK RESTRICT)
    if code == 1451:
        return ("Das lässt sich nicht löschen, weil es dazu schon Ausleihen gibt. "
                "Die Ausleih-Geschichte bleibt immer erhalten.")
    # 1452 = verknüpfter Eintrag fehlt (FK)
    if code == 1452:
        return "Ein verknüpfter Eintrag wurde nicht gefunden. Bitte Seite neu laden und noch einmal versuchen."
    # 1644 = eigene Meldung aus einem Trigger (sql/02_erweiterungen.sql)
    if code == 1644:
        return meldung
    # 1406 = Text zu lang
    if code == 1406:
        return "Ein Text ist zu lang für dieses Feld."
    # 2003 / 2006 / 2013 = Server nicht erreichbar
    if code in (2003, 2006, 2013):
        return "Die Datenbank ist gerade nicht erreichbar. Läuft der MySQL-Server?"

    return "Das hat leider nicht geklappt. Bitte noch einmal versuchen."


def _leer_zu_none(wert):
    """Leere Eingaben ('' oder nur Leerzeichen) werden zu NULL in der Datenbank."""
    if wert is None:
        return None
    if isinstance(wert, str):
        wert = wert.strip()
        return wert or None
    return wert


def _zahlen(df: pd.DataFrame, spalten: list[str]) -> pd.DataFrame:
    """SUM()/COUNT() kommen aus MySQL teils als Decimal – hier werden daraus ganze Zahlen."""
    for spalte in spalten:
        df[spalte] = pd.to_numeric(df[spalte]).fillna(0).astype(int)
    return df


# =====================================================================
#  ISBN prüfen
# =====================================================================

def isbn_bereinigen(isbn: str) -> str:
    """Entfernt Bindestriche/Leerzeichen und wandelt eine alte ISBN-10 in ISBN-13 um."""
    roh = re.sub(r"[\s\-]", "", isbn or "").upper()
    if re.fullmatch(r"\d{9}[\dX]", roh):  # ISBN-10 -> 978 davor, Prüfziffer neu berechnen
        kern = "978" + roh[:9]
        return kern + _isbn13_pruefziffer(kern)
    return roh


def _isbn13_pruefziffer(erste_zwoelf: str) -> str:
    """Berechnet die 13. Ziffer: Ziffern abwechselnd mal 1 und mal 3 nehmen."""
    summe = sum(int(z) * (1 if i % 2 == 0 else 3) for i, z in enumerate(erste_zwoelf))
    return str((10 - summe % 10) % 10)


def isbn_pruefen(isbn: str) -> str:
    """Prüft eine ISBN-13 und gibt sie bereinigt zurück. Bei Fehlern: BibliothekFehler."""
    sauber = isbn_bereinigen(isbn)
    if not sauber:
        raise BibliothekFehler("Bitte die ISBN eintragen. Sie steht meist hinten auf dem Buch über dem Strichcode.")
    if not re.fullmatch(r"\d{13}", sauber):
        raise BibliothekFehler(
            f"Die ISBN muss aus 13 Ziffern bestehen – eingegeben wurden {len(sauber)} Zeichen. "
            "Bindestriche darfst du weglassen oder mittippen."
        )
    if _isbn13_pruefziffer(sauber[:12]) != sauber[12]:
        raise BibliothekFehler(
            "Diese ISBN kann nicht stimmen (die Prüfziffer passt nicht). "
            "Bitte noch einmal Ziffer für Ziffer vergleichen."
        )
    return sauber


# =====================================================================
#  R – Übersicht / Dashboard
# =====================================================================

def kennzahlen() -> dict:
    """R: Die Zahlen für die Startseite (Bücher, Exemplare, verliehen, überfällig …)."""
    df = _lese(
        """
        SELECT
            (SELECT COUNT(DISTINCT BuchID) FROM Exemplar
              WHERE Bestandsstatus IN ('im Bestand', 'in Reparatur'))          AS Buecher,
            (SELECT COUNT(*) FROM Exemplar
              WHERE Bestandsstatus IN ('im Bestand', 'in Reparatur'))          AS Exemplare,
            (SELECT COUNT(*) FROM vw_Ausleihuebersicht WHERE ZurueckAm IS NULL) AS Verliehen,
            (SELECT COUNT(*) FROM vw_Ueberfaellig)                              AS Ueberfaellig,
            (SELECT COUNT(*) FROM vw_Verfuegbarkeit WHERE Status = 'verfügbar') AS Verfuegbar,
            (SELECT COUNT(*) FROM Mitglied WHERE IstAktiv = 1)                  AS Mitglieder
        """
    )
    return {spalte: int(df.iloc[0][spalte]) for spalte in df.columns}


def bald_faellig(tage: int = 7) -> pd.DataFrame:
    """R: Offene Ausleihen, die in den nächsten `tage` Tagen fällig werden."""
    offen = offene_ausleihen()
    return offen[(offen["RestTage"] >= 0) & (offen["RestTage"] <= tage)]


# =====================================================================
#  R – Katalog
# =====================================================================

def katalog(suche: str = "") -> pd.DataFrame:
    """R: Alle Bücher mit Autor:innen, Genre und Verfügbarkeit (eine Zeile pro Buch).

    Nutzt die Sichten vw_Katalog und vw_Verfuegbarkeit.
    `suche` filtert nach Titel ODER Autor – als gebundener Parameter (:muster).
    """
    df = _lese(
        """
        SELECT  k.BuchID, k.Titel, k.Autoren, k.Genre, k.Verlag,
                k.Erscheinungsjahr, k.Bewertung,
                b.ISBN, b.Sprache, b.Seiten,
                COALESCE(s.Exemplare, 0)      AS Exemplare,
                COALESCE(s.Aktiv, 0)          AS Aktiv,
                COALESCE(s.Verfuegbar, 0)     AS Verfuegbar,
                COALESCE(s.Verliehen, 0)      AS Verliehen,
                COALESCE(s.InReparatur, 0)    AS InReparatur,
                s.NaechsteRueckgabe, s.VerliehenAn, s.Standorte
        FROM    vw_Katalog k
        JOIN    Buch b ON b.BuchID = k.BuchID
        LEFT JOIN (
            -- Verfügbarkeit pro Buch zusammenzählen (ein Buch kann mehrere Exemplare haben)
            SELECT  e.BuchID,
                    COUNT(*)                                             AS Exemplare,
                    SUM(e.Bestandsstatus IN ('im Bestand', 'in Reparatur')) AS Aktiv,
                    SUM(v.Status = 'verfügbar')                          AS Verfuegbar,
                    SUM(v.Status = 'ausgeliehen')                        AS Verliehen,
                    SUM(e.Bestandsstatus = 'in Reparatur')               AS InReparatur,
                    MIN(v.FaelligAm)                                     AS NaechsteRueckgabe,
                    GROUP_CONCAT(DISTINCT v.AusgeliehenVon ORDER BY v.FaelligAm SEPARATOR ', ') AS VerliehenAn,
                    GROUP_CONCAT(DISTINCT CASE WHEN v.Status = 'verfügbar' THEN e.Standort END
                                 ORDER BY e.Standort SEPARATOR ', ')     AS Standorte
            FROM    vw_Verfuegbarkeit v
            JOIN    Exemplar e ON e.ExemplarID = v.ExemplarID
            GROUP BY e.BuchID
        ) s ON s.BuchID = k.BuchID
        WHERE   :suche = '' OR k.Titel LIKE :muster OR k.Autoren LIKE :muster
        ORDER BY k.Titel
        """,
        {"suche": suche.strip(), "muster": f"%{suche.strip()}%"},
    )
    df = _zahlen(df, ["Exemplare", "Aktiv", "Verfuegbar", "Verliehen", "InReparatur"])
    df["Autoren"] = df["Autoren"].fillna("Unbekannt")

    # Ein klarer Status pro Buch für die Anzeige
    def status(zeile) -> str:
        if zeile["Verfuegbar"] > 0:
            return "verfügbar"
        if zeile["Verliehen"] > 0:
            return "verliehen"
        if zeile["InReparatur"] > 0:
            return "in Reparatur"
        return "nicht im Bestand"

    df["Status"] = df.apply(status, axis=1) if len(df) else pd.Series(dtype=str)
    return df


def buch(buch_id: int) -> dict:
    """R: Ein einzelnes Buch mit allen Feldern + Liste der AutorIDs (zum Bearbeiten)."""
    df = _lese("SELECT * FROM Buch WHERE BuchID = :id", {"id": int(buch_id)})
    if df.empty:
        raise BibliothekFehler("Dieses Buch gibt es nicht mehr.")
    daten = df.iloc[0].to_dict()
    autoren_df = _lese("SELECT AutorID FROM BuchAutor WHERE BuchID = :id", {"id": int(buch_id)})
    daten["AutorIDs"] = [int(a) for a in autoren_df["AutorID"]]
    return daten


def exemplare_von_buch(buch_id: int) -> pd.DataFrame:
    """R: Alle Exemplare eines Buchs mit aktuellem Status (aus vw_Verfuegbarkeit)."""
    df = _lese(
        """
        SELECT  e.ExemplarID, e.Zustand, e.Standort, e.Bestandsstatus, e.Vermerk,
                e.Anschaffungsdatum, v.Status, v.AusgeliehenVon, v.FaelligAm,
                (SELECT COUNT(*) FROM Ausleihe a WHERE a.ExemplarID = e.ExemplarID) AS Ausleihen
        FROM    Exemplar e
        JOIN    vw_Verfuegbarkeit v ON v.ExemplarID = e.ExemplarID
        WHERE   e.BuchID = :id
        ORDER BY e.ExemplarID
        """,
        {"id": int(buch_id)},
    )
    return _zahlen(df, ["Ausleihen"])


def ausleihen_von_buch(buch_id: int) -> pd.DataFrame:
    """R: Ausleih-Geschichte eines Buchs (neueste zuerst)."""
    return _lese(
        """
        SELECT  u.Mitglied, u.AusgeliehenAm, u.FaelligAm, u.ZurueckAm, u.Ausleihstatus,
                u.ZustandBeiAusleihe, u.ZustandBeiRueckgabe, u.Vermerk
        FROM    vw_Ausleihuebersicht u
        JOIN    Ausleihe a ON a.AusleiheID = u.AusleiheID
        JOIN    Exemplar e ON e.ExemplarID = a.ExemplarID
        WHERE   e.BuchID = :id
        ORDER BY u.AusgeliehenAm DESC
        """,
        {"id": int(buch_id)},
    )


# =====================================================================
#  R – Stammdaten für Auswahllisten
# =====================================================================

def genres() -> pd.DataFrame:
    """R: Alle Genres (für Auswahllisten)."""
    return _lese("SELECT GenreID, Name FROM Genre ORDER BY Name")


def verlage() -> pd.DataFrame:
    """R: Alle Verlage (für Auswahllisten)."""
    return _lese("SELECT VerlagID, Name, Ort FROM Verlag ORDER BY Name")


def autoren() -> pd.DataFrame:
    """R: Alle Autor:innen (für Auswahllisten)."""
    return _lese(
        "SELECT AutorID, CONCAT(Vorname, ' ', Nachname) AS Name FROM Autor ORDER BY Nachname, Vorname"
    )


def standorte() -> list[str]:
    """R: Alle Regal-Standorte, die es schon gibt (als Vorschläge beim Eintragen)."""
    df = _lese("SELECT DISTINCT Standort FROM Exemplar WHERE Standort IS NOT NULL ORDER BY Standort")
    return list(df["Standort"])


# =====================================================================
#  C/U/D – Bücher und Exemplare
# =====================================================================

def _name_teilen(name: str) -> tuple[str, str]:
    """'Astrid Lindgren' oder 'Lindgren, Astrid' -> ('Astrid', 'Lindgren')."""
    name = " ".join(name.split())
    if "," in name:
        nachname, vorname = [teil.strip() for teil in name.split(",", 1)]
    else:
        vorname, _, nachname = name.rpartition(" ")
    if not vorname or not nachname:
        raise BibliothekFehler(
            f"Bei „{name}“ fehlt der Vor- oder Nachname. Bitte so eintragen: Astrid Lindgren."
        )
    return vorname, nachname


def _genre_id(conn, genre) -> int:
    """Gibt die GenreID zurück. Ein neuer Name (Text) wird gleich angelegt (C)."""
    if not isinstance(genre, str):
        return int(genre)
    name = genre.strip()
    if not name:
        raise BibliothekFehler("Bitte ein Genre auswählen.")
    vorhanden = conn.execute(text("SELECT GenreID FROM Genre WHERE Name = :n"), {"n": name}).scalar()
    if vorhanden:
        return int(vorhanden)
    return conn.execute(text("INSERT INTO Genre (Name) VALUES (:n)"), {"n": name}).lastrowid


def _verlag_id(conn, verlag) -> int | None:
    """Gibt die VerlagID zurück (oder None). Ein neuer Name wird gleich angelegt (C)."""
    if verlag is None:
        return None
    if not isinstance(verlag, str):
        return int(verlag)
    name = verlag.strip()
    if not name:
        return None
    vorhanden = conn.execute(text("SELECT VerlagID FROM Verlag WHERE Name = :n"), {"n": name}).scalar()
    if vorhanden:
        return int(vorhanden)
    return conn.execute(text("INSERT INTO Verlag (Name) VALUES (:n)"), {"n": name}).lastrowid


def _autor_id(conn, autor) -> int:
    """Gibt die AutorID zurück. Ein neuer Name wird gleich angelegt (C)."""
    if not isinstance(autor, str):
        return int(autor)
    vorname, nachname = _name_teilen(autor)
    vorhanden = conn.execute(
        text("SELECT AutorID FROM Autor WHERE Vorname = :v AND Nachname = :n"),
        {"v": vorname, "n": nachname},
    ).scalar()
    if vorhanden:
        return int(vorhanden)
    return conn.execute(
        text("INSERT INTO Autor (Vorname, Nachname) VALUES (:v, :n)"),
        {"v": vorname, "n": nachname},
    ).lastrowid


def _buch_pruefen(titel: str, genre, autoren: list) -> str:
    """Gemeinsame Pflichtfeld-Prüfung für Anlegen und Ändern."""
    titel = (titel or "").strip()
    if not titel:
        raise BibliothekFehler("Bitte einen Titel eintragen.")
    if genre is None or genre == "":
        raise BibliothekFehler("Bitte ein Genre auswählen.")
    if not autoren:
        raise BibliothekFehler("Bitte mindestens eine Autorin oder einen Autor angeben.")
    return titel


def buch_anlegen(
    titel: str,
    isbn: str,
    genre,
    autoren: list,
    *,
    jahr: int | None = None,
    sprache: str = "de",
    seiten: int | None = None,
    verlag=None,
    bewertung: int | None = None,
    anzahl_exemplare: int = 1,
    standort: str | None = None,
    zustand: str = "gut",
) -> int:
    """C: Legt ein Buch an – samt Autor-Verknüpfungen und Exemplaren, in EINER Transaktion.

    genre / verlag / autoren dürfen IDs (vorhandene Einträge) oder Namen (neue
    Einträge) sein. Neue Einträge werden automatisch mit angelegt.
    Gibt die neue BuchID zurück.
    """
    titel = _buch_pruefen(titel, genre, autoren)
    isbn = isbn_pruefen(isbn)
    if anzahl_exemplare < 1:
        raise BibliothekFehler("Ein Buch braucht mindestens ein Exemplar.")

    with _transaktion() as conn:
        # 1) Buch (INSERT INTO Buch)
        buch_id = conn.execute(
            text(
                """
                INSERT INTO Buch (ISBN, Titel, Erscheinungsjahr, Sprache, Seiten, GenreID, VerlagID, Bewertung)
                VALUES (:isbn, :titel, :jahr, :sprache, :seiten, :genre, :verlag, :bewertung)
                """
            ),
            {
                "isbn": isbn,
                "titel": titel,
                "jahr": jahr or None,
                "sprache": sprache,
                "seiten": seiten or None,
                "genre": _genre_id(conn, genre),
                "verlag": _verlag_id(conn, verlag),
                "bewertung": bewertung or None,
            },
        ).lastrowid

        # 2) Autor:innen verknüpfen (INSERT INTO BuchAutor) – set() vermeidet Doppelte
        for autor_id in {_autor_id(conn, a) for a in autoren}:
            conn.execute(
                text("INSERT INTO BuchAutor (BuchID, AutorID) VALUES (:b, :a)"),
                {"b": buch_id, "a": autor_id},
            )

        # 3) Exemplare (INSERT INTO Exemplar) – Anschaffungsdatum = heute (DEFAULT)
        for _ in range(int(anzahl_exemplare)):
            conn.execute(
                text("INSERT INTO Exemplar (BuchID, Zustand, Standort) VALUES (:b, :z, :s)"),
                {"b": buch_id, "z": zustand, "s": _leer_zu_none(standort)},
            )
    return int(buch_id)


def buch_aendern(
    buch_id: int,
    titel: str,
    isbn: str,
    genre,
    autoren: list,
    *,
    jahr: int | None = None,
    sprache: str = "de",
    seiten: int | None = None,
    verlag=None,
    bewertung: int | None = None,
) -> None:
    """U: Ändert die Angaben eines Buchs und ersetzt die Autor-Verknüpfungen."""
    titel = _buch_pruefen(titel, genre, autoren)
    alt = buch(buch_id)
    isbn = isbn_bereinigen(isbn)
    if isbn != alt["ISBN"]:  # nur eine GEÄNDERTE ISBN wird streng geprüft
        isbn = isbn_pruefen(isbn)

    with _transaktion() as conn:
        conn.execute(
            text(
                """
                UPDATE Buch
                SET    ISBN = :isbn, Titel = :titel, Erscheinungsjahr = :jahr, Sprache = :sprache,
                       Seiten = :seiten, GenreID = :genre, VerlagID = :verlag, Bewertung = :bewertung
                WHERE  BuchID = :id
                """
            ),
            {
                "id": int(buch_id),
                "isbn": isbn,
                "titel": titel,
                "jahr": jahr or None,
                "sprache": sprache,
                "seiten": seiten or None,
                "genre": _genre_id(conn, genre),
                "verlag": _verlag_id(conn, verlag),
                "bewertung": bewertung or None,
            },
        )
        # Autor:innen: alte Verknüpfungen weg, neue rein
        conn.execute(text("DELETE FROM BuchAutor WHERE BuchID = :id"), {"id": int(buch_id)})
        for autor_id in {_autor_id(conn, a) for a in autoren}:
            conn.execute(
                text("INSERT INTO BuchAutor (BuchID, AutorID) VALUES (:b, :a)"),
                {"b": int(buch_id), "a": autor_id},
            )


def buch_bewerten(buch_id: int, bewertung: int | None) -> None:
    """U: Setzt die Sterne-Bewertung (1–5) oder entfernt sie (None)."""
    with _transaktion() as conn:
        conn.execute(
            text("UPDATE Buch SET Bewertung = :b WHERE BuchID = :id"),
            {"b": bewertung or None, "id": int(buch_id)},
        )


def buch_entfernen(buch_id: int) -> str:
    """D/U: Entfernt ein Buch aus der Bibliothek.

    - Gerade verliehen            -> Fehler (erst Rückgabe eintragen)
    - Schon einmal verliehen      -> alle Exemplare werden 'ausgemustert' (U),
                                     die Ausleih-Geschichte bleibt erhalten
    - Noch nie verliehen          -> Buch und Exemplare werden wirklich gelöscht (D)
    Gibt 'ausgemustert' oder 'geloescht' zurück.
    """
    with _transaktion() as conn:
        zahlen = conn.execute(
            text(
                """
                SELECT COUNT(a.AusleiheID)                    AS Ausleihen,
                       COALESCE(SUM(a.AusleiheID IS NOT NULL AND a.ZurueckAm IS NULL), 0) AS Offen
                FROM   Exemplar e
                LEFT JOIN Ausleihe a ON a.ExemplarID = e.ExemplarID
                WHERE  e.BuchID = :id
                """
            ),
            {"id": int(buch_id)},
        ).one()

        if int(zahlen.Offen) > 0:
            raise BibliothekFehler(
                "Dieses Buch ist gerade verliehen. Bitte zuerst die Rückgabe eintragen."
            )
        if int(zahlen.Ausleihen) > 0:
            conn.execute(
                text("UPDATE Exemplar SET Bestandsstatus = 'ausgemustert' WHERE BuchID = :id"),
                {"id": int(buch_id)},
            )
            return "ausgemustert"

        conn.execute(text("DELETE FROM Exemplar WHERE BuchID = :id"), {"id": int(buch_id)})
        conn.execute(text("DELETE FROM Buch WHERE BuchID = :id"), {"id": int(buch_id)})
        return "geloescht"


def exemplar_hinzufuegen(buch_id: int, zustand: str = "gut", standort: str | None = None) -> int:
    """C: Fügt einem Buch ein weiteres Exemplar hinzu."""
    with _transaktion() as conn:
        return conn.execute(
            text("INSERT INTO Exemplar (BuchID, Zustand, Standort) VALUES (:b, :z, :s)"),
            {"b": int(buch_id), "z": zustand, "s": _leer_zu_none(standort)},
        ).lastrowid


def exemplar_aendern(
    exemplar_id: int, zustand: str, standort: str | None, bestandsstatus: str, vermerk: str | None
) -> None:
    """U: Ändert Zustand, Standort, Bestandsstatus und Vermerk eines Exemplars."""
    with _transaktion() as conn:
        verliehen = conn.execute(
            text("SELECT COUNT(*) FROM Ausleihe WHERE ExemplarID = :id AND ZurueckAm IS NULL"),
            {"id": int(exemplar_id)},
        ).scalar()
        if verliehen and bestandsstatus in ("in Reparatur", "ausgemustert"):
            raise BibliothekFehler(
                "Dieses Exemplar ist gerade verliehen. Bitte zuerst die Rückgabe eintragen."
            )
        conn.execute(
            text(
                """
                UPDATE Exemplar
                SET    Zustand = :z, Standort = :s, Bestandsstatus = :b, Vermerk = :v
                WHERE  ExemplarID = :id
                """
            ),
            {
                "id": int(exemplar_id),
                "z": zustand,
                "s": _leer_zu_none(standort),
                "b": bestandsstatus,
                "v": _leer_zu_none(vermerk),
            },
        )


def exemplar_entfernen(exemplar_id: int) -> str:
    """D/U: Löscht ein nie verliehenes Exemplar (D) – sonst wird es ausgemustert (U)."""
    with _transaktion() as conn:
        zahlen = conn.execute(
            text(
                """
                SELECT COUNT(*)                              AS Ausleihen,
                       COALESCE(SUM(ZurueckAm IS NULL), 0)   AS Offen
                FROM   Ausleihe WHERE ExemplarID = :id
                """
            ),
            {"id": int(exemplar_id)},
        ).one()
        if int(zahlen.Offen) > 0:
            raise BibliothekFehler(
                "Dieses Exemplar ist gerade verliehen. Bitte zuerst die Rückgabe eintragen."
            )
        if int(zahlen.Ausleihen) > 0:
            conn.execute(
                text("UPDATE Exemplar SET Bestandsstatus = 'ausgemustert' WHERE ExemplarID = :id"),
                {"id": int(exemplar_id)},
            )
            return "ausgemustert"
        conn.execute(text("DELETE FROM Exemplar WHERE ExemplarID = :id"), {"id": int(exemplar_id)})
        return "geloescht"


# =====================================================================
#  Ausleihen: verleihen, zurückgeben, verlängern, erinnern
# =====================================================================

def verfuegbare_exemplare() -> pd.DataFrame:
    """R: Alle Exemplare, die JETZT verliehen werden können (Status 'verfügbar')."""
    return _lese(
        """
        SELECT  v.ExemplarID, e.BuchID, v.Titel, k.Autoren, v.Standort, v.Zustand
        FROM    vw_Verfuegbarkeit v
        JOIN    Exemplar e   ON e.ExemplarID = v.ExemplarID
        JOIN    vw_Katalog k ON k.BuchID = e.BuchID
        WHERE   v.Status = 'verfügbar'
        ORDER BY v.Titel, v.ExemplarID
        """
    )


def verleihen(
    exemplar_id: int,
    mitglied_id: int,
    leihdauer: int = STANDARD_LEIHDAUER,
    zustand: str | None = None,
    vermerk: str | None = None,
    ausgeliehen_am: date | None = None,
) -> date:
    """C: Trägt eine neue Ausleihe ein (INSERT INTO Ausleihe). Gibt das Fälligkeitsdatum zurück.

    Vorher wird geprüft, was die Datenbank allein nicht verhindert:
    Exemplar muss 'im Bestand' sein, das Mitglied aktiv.
    Den Doppelverleih verhindert die Datenbank selbst (UNIQUE auf OffenesExemplarID).
    """
    if not MIN_LEIHDAUER <= int(leihdauer) <= MAX_LEIHDAUER:
        raise BibliothekFehler(
            f"Die Leihdauer muss zwischen {MIN_LEIHDAUER} und {MAX_LEIHDAUER} Tagen liegen."
        )
    if ausgeliehen_am and ausgeliehen_am > date.today():
        raise BibliothekFehler("Das Ausleihdatum darf nicht in der Zukunft liegen.")

    with _transaktion() as conn:
        # FOR UPDATE sperrt die Zeile kurz, damit nicht zwei Vorgänge gleichzeitig prüfen
        exemplar = conn.execute(
            text(
                """
                SELECT e.Bestandsstatus, e.Zustand, b.Titel
                FROM   Exemplar e JOIN Buch b ON b.BuchID = e.BuchID
                WHERE  e.ExemplarID = :id FOR UPDATE
                """
            ),
            {"id": int(exemplar_id)},
        ).one_or_none()
        if exemplar is None:
            raise BibliothekFehler("Dieses Exemplar gibt es nicht mehr.")
        if exemplar.Bestandsstatus != "im Bestand":
            raise BibliothekFehler(
                f"„{exemplar.Titel}“ kann gerade nicht verliehen werden (Status: {exemplar.Bestandsstatus})."
            )

        mitglied = conn.execute(
            text("SELECT Vorname, IstAktiv FROM Mitglied WHERE MitgliedID = :id"),
            {"id": int(mitglied_id)},
        ).one_or_none()
        if mitglied is None:
            raise BibliothekFehler("Dieses Mitglied gibt es nicht mehr.")
        if not mitglied.IstAktiv:
            raise BibliothekFehler(
                f"{mitglied.Vorname} ist deaktiviert und kann gerade nichts ausleihen."
            )

        zustand = zustand or exemplar.Zustand
        ausleihe_id = conn.execute(
            text(
                """
                INSERT INTO Ausleihe (ExemplarID, MitgliedID, AusgeliehenAm, LeihdauerTage,
                                      ZustandBeiAusleihe, Vermerk)
                VALUES (:exemplar, :mitglied, COALESCE(:am, CURRENT_DATE), :dauer, :zustand, :vermerk)
                """
            ),
            {
                "exemplar": int(exemplar_id),
                "mitglied": int(mitglied_id),
                "am": ausgeliehen_am,
                "dauer": int(leihdauer),
                "zustand": zustand,
                "vermerk": _leer_zu_none(vermerk),
            },
        ).lastrowid

        # Der Zustand beim Verleihen ist ab jetzt auch der aktuelle Zustand des Exemplars
        conn.execute(
            text("UPDATE Exemplar SET Zustand = :z WHERE ExemplarID = :id"),
            {"z": zustand, "id": int(exemplar_id)},
        )

        # FaelligAm berechnet die Datenbank selbst (generated column) – wir lesen es nur aus
        return conn.execute(
            text("SELECT FaelligAm FROM Ausleihe WHERE AusleiheID = :id"), {"id": ausleihe_id}
        ).scalar()


def offene_ausleihen() -> pd.DataFrame:
    """R: Alles, was gerade verliehen ist – mit Kontaktdaten, nach Fälligkeit sortiert."""
    df = _lese(
        """
        SELECT  u.AusleiheID, u.Titel, u.Mitglied, u.AusgeliehenAm, u.LeihdauerTage, u.FaelligAm,
                u.Ausleihstatus, u.RestTage, u.Verlaengerungen, u.ZustandBeiAusleihe, u.Vermerk,
                a.ExemplarID, a.MitgliedID, m.Vorname, m.Email, m.Telefon,
                e.Standort, k.Autoren
        FROM    vw_Ausleihuebersicht u
        JOIN    Ausleihe a   ON a.AusleiheID = u.AusleiheID
        JOIN    Mitglied m   ON m.MitgliedID = a.MitgliedID
        JOIN    Exemplar e   ON e.ExemplarID = a.ExemplarID
        JOIN    vw_Katalog k ON k.BuchID = e.BuchID
        WHERE   u.ZurueckAm IS NULL
        ORDER BY u.FaelligAm, u.Titel
        """
    )
    return _zahlen(df, ["RestTage", "Verlaengerungen", "LeihdauerTage"])


def ueberfaellige() -> pd.DataFrame:
    """R: Überfällige Ausleihen (Sicht vw_Ueberfaellig) + Telefon und Vermerk."""
    df = _lese(
        """
        SELECT  u.AusleiheID, u.Titel, u.Mitglied, u.Email, u.AusgeliehenAm, u.FaelligAm,
                u.TageUeberfaellig, m.Vorname, m.Telefon, a.Vermerk, a.Verlaengerungen,
                a.LeihdauerTage
        FROM    vw_Ueberfaellig u
        JOIN    Ausleihe a ON a.AusleiheID = u.AusleiheID
        JOIN    Mitglied m ON m.MitgliedID = a.MitgliedID
        ORDER BY u.TageUeberfaellig DESC
        """
    )
    return _zahlen(df, ["TageUeberfaellig", "Verlaengerungen", "LeihdauerTage"])


def zurueckgeben(
    ausleihe_id: int,
    zustand: str,
    vermerk: str | None = None,
    zurueck_am: date | None = None,
    bestandsstatus: str = "im Bestand",
) -> None:
    """U: Trägt die Rückgabe ein und aktualisiert das Exemplar – in EINER Transaktion.

    1) UPDATE Ausleihe: ZurueckAm + ZustandBeiRueckgabe (gehören laut CHECK zusammen)
    2) UPDATE Exemplar: aktueller Zustand (+ z. B. 'in Reparatur', wenn es beschädigt ist)
    """
    with _transaktion() as conn:
        ausleihe = conn.execute(
            text("SELECT ExemplarID, ZurueckAm, Vermerk FROM Ausleihe WHERE AusleiheID = :id FOR UPDATE"),
            {"id": int(ausleihe_id)},
        ).one_or_none()
        if ausleihe is None:
            raise BibliothekFehler("Diese Ausleihe gibt es nicht mehr.")
        if ausleihe.ZurueckAm is not None:
            raise BibliothekFehler("Dieses Buch ist schon als zurückgegeben eingetragen.")

        # Neuen Vermerk an einen vorhandenen anhängen, nichts überschreiben
        teile = [t for t in (ausleihe.Vermerk, _leer_zu_none(vermerk)) if t]
        conn.execute(
            text(
                """
                UPDATE Ausleihe
                SET    ZurueckAm = COALESCE(:am, CURRENT_DATE),
                       ZustandBeiRueckgabe = :zustand,
                       Vermerk = :vermerk
                WHERE  AusleiheID = :id
                """
            ),
            {
                "id": int(ausleihe_id),
                "am": zurueck_am,
                "zustand": zustand,
                "vermerk": " · ".join(teile) or None,
            },
        )
        conn.execute(
            text("UPDATE Exemplar SET Zustand = :z, Bestandsstatus = :b WHERE ExemplarID = :id"),
            {"z": zustand, "b": bestandsstatus, "id": ausleihe.ExemplarID},
        )


def verlaengern(ausleihe_id: int, tage: int) -> date:
    """U: Verlängert eine Ausleihe um `tage` Tage. Gibt das neue Fälligkeitsdatum zurück.

    Regeln aus der Datenbank: höchstens 2 Verlängerungen, insgesamt höchstens 120 Tage.
    Wir prüfen vorher selbst, um eine genaue Meldung geben zu können.
    """
    if int(tage) < 1:
        raise BibliothekFehler("Bitte mindestens einen Tag verlängern.")
    with _transaktion() as conn:
        ausleihe = conn.execute(
            text(
                "SELECT LeihdauerTage, Verlaengerungen, ZurueckAm FROM Ausleihe "
                "WHERE AusleiheID = :id FOR UPDATE"
            ),
            {"id": int(ausleihe_id)},
        ).one_or_none()
        if ausleihe is None:
            raise BibliothekFehler("Diese Ausleihe gibt es nicht mehr.")
        if ausleihe.ZurueckAm is not None:
            raise BibliothekFehler("Dieses Buch ist schon zurück – da gibt es nichts zu verlängern.")
        if ausleihe.Verlaengerungen >= MAX_VERLAENGERUNGEN:
            raise BibliothekFehler(
                f"Dieses Buch wurde schon {MAX_VERLAENGERUNGEN}-mal verlängert. Mehr geht nicht."
            )
        rest = MAX_LEIHDAUER - ausleihe.LeihdauerTage
        if int(tage) > rest:
            if rest <= 0:
                raise BibliothekFehler(
                    f"Die Höchstdauer von {MAX_LEIHDAUER} Tagen ist schon erreicht."
                )
            raise BibliothekFehler(
                f"So lange geht es nicht: Es sind höchstens noch {rest} Tage möglich "
                f"(Höchstdauer {MAX_LEIHDAUER} Tage)."
            )

        conn.execute(
            text(
                """
                UPDATE Ausleihe
                SET    LeihdauerTage   = LeihdauerTage + :tage,
                       Verlaengerungen = Verlaengerungen + 1
                WHERE  AusleiheID = :id
                """
            ),
            {"tage": int(tage), "id": int(ausleihe_id)},
        )
        return conn.execute(
            text("SELECT FaelligAm FROM Ausleihe WHERE AusleiheID = :id"), {"id": int(ausleihe_id)}
        ).scalar()


def erinnerung_vermerken(ausleihe_id: int, weg: str = "") -> str:
    """U: Hängt 'Erinnert am TT.MM.JJJJ' an den Vermerk der Ausleihe an."""
    notiz = f"Erinnert am {date.today():%d.%m.%Y}" + (f" ({weg})" if weg else "")
    with _transaktion() as conn:
        conn.execute(
            text(
                """
                UPDATE Ausleihe
                SET    Vermerk = CONCAT_WS(' · ', NULLIF(TRIM(Vermerk), ''), :notiz)
                WHERE  AusleiheID = :id
                """
            ),
            {"notiz": notiz, "id": int(ausleihe_id)},
        )
    return notiz


# =====================================================================
#  Mitglieder
# =====================================================================

def mitglieder(nur_aktive: bool = False) -> pd.DataFrame:
    """R: Alle Mitglieder mit ihren Ausleih-Zahlen (für Liste und Zuverlässigkeit)."""
    df = _lese(
        """
        SELECT  m.MitgliedID, m.Vorname, m.Nachname,
                CONCAT(m.Vorname, ' ', m.Nachname) AS Name,
                m.Email, m.Telefon, m.Strasse, m.PLZ, m.Ort, m.Beitrittsdatum, m.IstAktiv,
                COUNT(a.AusleiheID)                                              AS Ausleihen,
                COALESCE(SUM(a.AusleiheID IS NOT NULL AND a.ZurueckAm IS NULL), 0) AS Offen,
                COALESCE(SUM(a.ZurueckAm IS NULL AND a.FaelligAm < CURRENT_DATE), 0) AS Ueberfaellig,
                COALESCE(SUM(a.ZurueckAm >  a.FaelligAm), 0)                     AS Verspaetet,
                COALESCE(SUM(a.ZurueckAm <= a.FaelligAm), 0)                     AS Puenktlich
        FROM    Mitglied m
        LEFT JOIN Ausleihe a ON a.MitgliedID = m.MitgliedID
        WHERE   :alle = 1 OR m.IstAktiv = 1
        GROUP BY m.MitgliedID
        ORDER BY m.Nachname, m.Vorname
        """,
        {"alle": 0 if nur_aktive else 1},
    )
    return _zahlen(df, ["IstAktiv", "Ausleihen", "Offen", "Ueberfaellig", "Verspaetet", "Puenktlich"])


def ausleihen_von_mitglied(mitglied_id: int) -> pd.DataFrame:
    """R: Ausleih-Geschichte eines Mitglieds (neueste zuerst)."""
    return _lese(
        """
        SELECT  u.Titel, u.AusgeliehenAm, u.FaelligAm, u.ZurueckAm, u.Ausleihstatus,
                u.Verlaengerungen, u.Vermerk
        FROM    vw_Ausleihuebersicht u
        JOIN    Ausleihe a ON a.AusleiheID = u.AusleiheID
        WHERE   a.MitgliedID = :id
        ORDER BY u.AusgeliehenAm DESC
        """,
        {"id": int(mitglied_id)},
    )


def _mitglied_pruefen(vorname: str, nachname: str, email: str | None) -> None:
    """Pflichtfelder und E-Mail-Form prüfen (bevor die Datenbank es tut)."""
    if not (vorname or "").strip() or not (nachname or "").strip():
        raise BibliothekFehler("Bitte Vorname und Nachname eintragen.")
    email = _leer_zu_none(email)
    if email and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise BibliothekFehler("Die E-Mail-Adresse sieht nicht richtig aus (Beispiel: mara@example.com).")


def mitglied_anlegen(
    vorname: str,
    nachname: str,
    email: str | None = None,
    telefon: str | None = None,
    strasse: str | None = None,
    plz: str | None = None,
    ort: str | None = None,
) -> int:
    """C: Legt ein neues Mitglied an (INSERT INTO Mitglied). Gibt die MitgliedID zurück."""
    _mitglied_pruefen(vorname, nachname, email)
    with _transaktion() as conn:
        return conn.execute(
            text(
                """
                INSERT INTO Mitglied (Vorname, Nachname, Email, Telefon, Strasse, PLZ, Ort)
                VALUES (:vorname, :nachname, :email, :telefon, :strasse, :plz, :ort)
                """
            ),
            {
                "vorname": vorname.strip(),
                "nachname": nachname.strip(),
                "email": _leer_zu_none(email),
                "telefon": _leer_zu_none(telefon),
                "strasse": _leer_zu_none(strasse),
                "plz": _leer_zu_none(plz),
                "ort": _leer_zu_none(ort),
            },
        ).lastrowid


def mitglied_aendern(
    mitglied_id: int,
    vorname: str,
    nachname: str,
    email: str | None = None,
    telefon: str | None = None,
    strasse: str | None = None,
    plz: str | None = None,
    ort: str | None = None,
) -> None:
    """U: Ändert die Angaben eines Mitglieds (UPDATE Mitglied)."""
    _mitglied_pruefen(vorname, nachname, email)
    with _transaktion() as conn:
        conn.execute(
            text(
                """
                UPDATE Mitglied
                SET    Vorname = :vorname, Nachname = :nachname, Email = :email, Telefon = :telefon,
                       Strasse = :strasse, PLZ = :plz, Ort = :ort
                WHERE  MitgliedID = :id
                """
            ),
            {
                "id": int(mitglied_id),
                "vorname": vorname.strip(),
                "nachname": nachname.strip(),
                "email": _leer_zu_none(email),
                "telefon": _leer_zu_none(telefon),
                "strasse": _leer_zu_none(strasse),
                "plz": _leer_zu_none(plz),
                "ort": _leer_zu_none(ort),
            },
        )


def mitglied_aktiv_setzen(mitglied_id: int, aktiv: bool) -> None:
    """U: Deaktiviert (IstAktiv = 0) oder reaktiviert (IstAktiv = 1) ein Mitglied.

    Das ist unser 'Löschen' für Mitglieder mit Ausleih-Geschichte: Die Person
    verschwindet aus der Auswahl beim Verleihen, die Geschichte bleibt erhalten.
    """
    with _transaktion() as conn:
        conn.execute(
            text("UPDATE Mitglied SET IstAktiv = :a WHERE MitgliedID = :id"),
            {"a": 1 if aktiv else 0, "id": int(mitglied_id)},
        )


def mitglied_loeschen(mitglied_id: int) -> None:
    """D: Löscht ein Mitglied – aber nur, wenn es noch nie etwas ausgeliehen hat.

    Mit Ausleih-Geschichte verbietet das die Datenbank (FK ON DELETE RESTRICT).
    Wir prüfen vorher selbst und schlagen stattdessen das Deaktivieren vor.
    """
    with _transaktion() as conn:
        ausleihen = conn.execute(
            text("SELECT COUNT(*) FROM Ausleihe WHERE MitgliedID = :id"), {"id": int(mitglied_id)}
        ).scalar()
        if ausleihen:
            raise BibliothekFehler(
                "Dieses Mitglied hat schon Bücher ausgeliehen und kann deshalb nicht gelöscht werden. "
                "Du kannst es stattdessen deaktivieren – die Ausleih-Geschichte bleibt dann erhalten."
            )
        conn.execute(text("DELETE FROM Mitglied WHERE MitgliedID = :id"), {"id": int(mitglied_id)})


# =====================================================================
#  R – Statistiken
# =====================================================================

def stat_meistverliehen(anzahl: int = 8) -> pd.DataFrame:
    """R: Die am häufigsten verliehenen Bücher (über alle Exemplare gezählt)."""
    df = _lese(
        """
        SELECT  b.Titel, COUNT(a.AusleiheID) AS Ausleihen
        FROM    Buch b
        JOIN    Exemplar e ON e.BuchID = b.BuchID
        JOIN    Ausleihe a ON a.ExemplarID = e.ExemplarID
        GROUP BY b.BuchID, b.Titel
        ORDER BY Ausleihen DESC, b.Titel
        LIMIT   :anzahl
        """,
        {"anzahl": int(anzahl)},
    )
    return _zahlen(df, ["Ausleihen"])


def stat_ausleihen_pro_monat() -> pd.DataFrame:
    """R: Anzahl Ausleihen je Monat – Monate ohne Ausleihe werden mit 0 aufgefüllt."""
    df = _lese(
        """
        SELECT  YEAR(AusgeliehenAm) AS Jahr, MONTH(AusgeliehenAm) AS MonatNr, COUNT(*) AS Ausleihen
        FROM    Ausleihe
        GROUP BY YEAR(AusgeliehenAm), MONTH(AusgeliehenAm)
        ORDER BY Jahr, MonatNr
        """
    )
    if df.empty:
        return pd.DataFrame({"Monat": pd.Series(dtype="datetime64[ns]"), "Ausleihen": pd.Series(dtype=int)})
    df["Monat"] = pd.to_datetime(
        df["Jahr"].astype(int).astype(str) + "-" + df["MonatNr"].astype(int).astype(str) + "-01"
    )
    # Lücken füllen: jeder Monat vom ersten bis heute bekommt eine Zeile
    alle_monate = pd.date_range(df["Monat"].min(), pd.Timestamp.today().normalize().replace(day=1), freq="MS")
    df = df.set_index("Monat")[["Ausleihen"]].reindex(alle_monate, fill_value=0)
    df.index.name = "Monat"
    return _zahlen(df.reset_index(), ["Ausleihen"])


def stat_genres() -> pd.DataFrame:
    """R: Pro Genre – wie viele Bücher gibt es, wie oft wurden sie verliehen?"""
    df = _lese(
        """
        SELECT  g.Name AS Genre,
                COUNT(DISTINCT b.BuchID)    AS Buecher,
                COUNT(a.AusleiheID)         AS Ausleihen
        FROM    Genre g
        JOIN    Buch b          ON b.GenreID = g.GenreID
        LEFT JOIN Exemplar e    ON e.BuchID = b.BuchID
        LEFT JOIN Ausleihe a    ON a.ExemplarID = e.ExemplarID
        GROUP BY g.GenreID, g.Name
        ORDER BY Buecher DESC, g.Name
        """
    )
    return _zahlen(df, ["Buecher", "Ausleihen"])


def stat_puenktlichkeit() -> dict:
    """R: Wie viele Ausleihen kamen pünktlich / verspätet zurück, wie viele sind offen / überfällig?"""
    df = _lese("SELECT Ausleihstatus, COUNT(*) AS Anzahl FROM vw_Ausleihuebersicht GROUP BY Ausleihstatus")
    zahlen = {zeile["Ausleihstatus"]: int(zeile["Anzahl"]) for _, zeile in df.iterrows()}
    puenktlich = zahlen.get("pünktlich zurück", 0)
    verspaetet = zahlen.get("verspätet zurück", 0)
    zurueck = puenktlich + verspaetet
    return {
        "puenktlich": puenktlich,
        "verspaetet": verspaetet,
        "offen": zahlen.get("offen", 0),
        "ueberfaellig": zahlen.get("überfällig", 0),
        "gesamt": sum(zahlen.values()),
        "quote": round(100 * puenktlich / zurueck) if zurueck else None,
    }


def stat_leihdauer() -> float | None:
    """R: Wie viele Tage war ein Buch im Schnitt weg (nur abgeschlossene Ausleihen)?"""
    df = _lese(
        "SELECT AVG(DATEDIFF(ZurueckAm, AusgeliehenAm)) AS Tage FROM Ausleihe WHERE ZurueckAm IS NOT NULL"
    )
    wert = df.iloc[0]["Tage"]
    return None if pd.isna(wert) else float(wert)
