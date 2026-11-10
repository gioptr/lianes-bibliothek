"""Lianes Bibliothek – Einstieg der App.

Start im Terminal (im Projektordner):   streamlit run app.py

Diese Datei läuft bei JEDEM Klick einmal durch. Sie
1. stellt Seitentitel und Aussehen ein,
2. prüft die Verbindung zur Datenbank (und hilft, wenn etwas fehlt),
3. baut die Navigation in der Seitenleiste und
4. startet die ausgewählte Seite aus dem Ordner seiten/.
"""

import logging

import streamlit as st

from src import crud, db, ui

st.set_page_config(page_title="Lianes Bibliothek", page_icon="📚", layout="wide")
ui.aussehen_laden()


def hilfe_bei_verbindungsproblem(problem: str, detail: str) -> None:
    """Zeigt statt einer Fehlermeldung eine Schritt-für-Schritt-Hilfe."""
    hilfen = {
        "secrets": (
            "Die Zugangsdaten fehlen noch",
            "Im Ordner `.streamlit` gibt es noch keine Datei `secrets.toml` (oder der Abschnitt `[mysql]` fehlt).",
            ["Die Datei `.streamlit/secrets.toml.example` kopieren.",
             "Die Kopie in `secrets.toml` umbenennen.",
             "Darin bei `password` dein MySQL-Passwort eintragen und speichern."],
        ),
        "passwort": (
            "Benutzername oder Passwort stimmen nicht",
            "MySQL hat die Anmeldung abgelehnt.",
            ["Die Datei `.streamlit/secrets.toml` öffnen.",
             "`user` und `password` prüfen – es ist dasselbe Passwort wie in der MySQL Workbench.",
             "Speichern und unten auf „Noch einmal versuchen“ klicken."],
        ),
        "server": (
            "Der MySQL-Server antwortet nicht",
            "Wahrscheinlich läuft MySQL gerade nicht.",
            ["Windows: Startmenü → „Dienste“ → `MySQL80` → Starten.",
             "Mac: Systemeinstellungen → MySQL → „Start MySQL Server“.",
             "Dann unten auf „Noch einmal versuchen“ klicken."],
        ),
        "datenbank": (
            "Die Datenbank „LianeBibliothek“ gibt es noch nicht",
            "Der Server läuft, aber die Bibliothek wurde noch nicht importiert.",
            ["MySQL Workbench öffnen und verbinden.",
             "Datei → „Open SQL Script…“ → `sql/liane_bibliothek.sql` → mit dem Blitz ⚡ ausführen.",
             "Danach genauso `sql/02_erweiterungen.sql` ausführen."],
        ),
        "tabellen": (
            "Die Datenbank ist unvollständig",
            "Es fehlen Tabellen oder Sichten (z. B. `vw_Katalog`).",
            ["In der MySQL Workbench `sql/liane_bibliothek.sql` noch einmal komplett ausführen.",
             "Danach `sql/02_erweiterungen.sql` ausführen."],
        ),
        "paket": (
            "Es fehlt ein Python-Paket",
            "Für die Anmeldung an MySQL 8 wird das Paket `cryptography` gebraucht.",
            ["Im Terminal: `conda activate lianes-lib-env`",
             "Dann: `conda env update -f environment.yml`",
             "App neu starten: `streamlit run app.py`"],
        ),
    }
    titel, erklaerung, schritte = hilfen.get(
        problem,
        ("Die Datenbank ist nicht erreichbar", "Die Verbindung hat nicht geklappt.",
         ["Läuft der MySQL-Server?", "Stimmen die Angaben in `.streamlit/secrets.toml`?"]),
    )
    st.html('<div style="height:2rem"></div>')  # etwas Abstand nach oben (hier gibt es keine Seitenleiste)
    ui.kopf("Fast geschafft", "Die App findet die Bibliotheks-Datenbank noch nicht.")
    with st.container(border=True):
        st.subheader(titel)
        st.write(erklaerung)
        for nummer, schritt in enumerate(schritte, start=1):
            st.markdown(f"{nummer}. {schritt}")
        if st.button("Noch einmal versuchen", type="primary", icon=":material/refresh:"):
            st.rerun()
    with st.expander("Technische Meldung (für die Fehlersuche)"):
        st.code(detail or "keine Angabe", language=None)


# ---------------------------------------------------------------------
# 1) Verbindung prüfen – einmal pro Sitzung
# ---------------------------------------------------------------------
if not st.session_state.get("_db_ok"):
    ok, problem, detail = db.verbindung_pruefen()
    if not ok:
        hilfe_bei_verbindungsproblem(problem, detail)
        st.stop()
    st.session_state["_db_ok"] = True

# Schriftzug oben in der Seitenleiste (icon_image: kleines Zeichen, wenn die Leiste eingeklappt ist)
st.logo("static/logo.svg", size="large", icon_image="static/logo-klein.svg")

# ---------------------------------------------------------------------
# 2) Navigation
# ---------------------------------------------------------------------
try:
    anzahl_ueberfaellig = crud.kennzahlen()["Ueberfaellig"]
except Exception:  # noqa: BLE001 – die Navigation soll auch bei einem DB-Aussetzer erscheinen
    anzahl_ueberfaellig = 0

# Jede Seite einmal anlegen: Datei, Name in der Seitenleiste, Symbol
seiten = {
    "start": st.Page(ui.SEITEN["start"], title="Start", icon=":material/home:", default=True),
    "verleihen": st.Page(ui.SEITEN["verleihen"], title="Verleihen", icon=":material/menu_book:"),
    "rueckgabe": st.Page(ui.SEITEN["rueckgabe"], title="Rückgabe & Verlängern", icon=":material/assignment_return:"),
    "ueberfaellig": st.Page(
        ui.SEITEN["ueberfaellig"],
        title=f"Überfällig ({anzahl_ueberfaellig})" if anzahl_ueberfaellig else "Überfällig",
        icon=":material/notifications:",
    ),
    "katalog": st.Page(ui.SEITEN["katalog"], title="Katalog", icon=":material/library_books:"),
    "buecher": st.Page(ui.SEITEN["buecher"], title="Bücher verwalten", icon=":material/edit_note:"),
    "mitglieder": st.Page(ui.SEITEN["mitglieder"], title="Mitglieder", icon=":material/group:"),
    "statistik": st.Page(ui.SEITEN["statistik"], title="Statistiken", icon=":material/bar_chart:"),
}
ui.seiten_merken(seiten)  # damit Knöpfe mit ui.gehe_zu("verleihen") die Seite wechseln können

# Seitenleiste in Gruppen
seite = st.navigation(
    {
        "": [seiten["start"]],
        "Ausleihe": [seiten["verleihen"], seiten["rueckgabe"], seiten["ueberfaellig"]],
        "Bestand": [seiten["katalog"], seiten["buecher"], seiten["mitglieder"]],
        "Auswertung": [seiten["statistik"]],
    }
)

# Ganz unten in der Seitenleiste: Daten frisch aus der Datenbank holen.
# Nützlich, wenn jemand nebenher direkt in der Workbench etwas geändert hat.
with st.sidebar:
    if st.button("Daten neu laden", icon=":material/refresh:", type="tertiary",
                 help="Holt alle Daten frisch aus der Datenbank."):
        crud.cache_leeren()
        st.rerun()

# ---------------------------------------------------------------------
# 3) Ausgewählte Seite starten – Fehler freundlich abfangen
# ---------------------------------------------------------------------
try:
    seite.run()
except crud.BibliothekFehler as fehler:
    st.error(str(fehler), icon=":material/error:")
except Exception:  # noqa: BLE001 – Liane soll nie einen Traceback sehen
    logging.exception("Unerwarteter Fehler in der App")  # steht für uns im Terminal
    st.session_state["_db_ok"] = False  # beim nächsten Klick die Verbindung neu prüfen
    st.error(
        "Da ist etwas schiefgelaufen. Deine Daten sind sicher. "
        "Bitte lade die Seite neu (Taste F5) und versuche es noch einmal.",
        icon=":material/error:",
    )
