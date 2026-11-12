"""Statistiken: Was wird gelesen, wer leiht aus, wie pünktlich kommt alles zurück?"""

from html import escape

import streamlit as st

from src import crud, ui

ui.kopf("Statistiken", "Was in deiner Bibliothek los ist: beliebte Bücher, fleißige Leser:innen und Pünktlichkeit.")

puenktlich = crud.stat_puenktlichkeit()
if puenktlich["gesamt"] == 0:
    ui.leerer_zustand("Noch keine Ausleihen", "Sobald du das erste Buch verliehen hast, erscheinen hier Auswertungen.")
    st.stop()

# ---------------------------------------------------------------------
# Kennzahlen
# ---------------------------------------------------------------------
dauer = crud.stat_leihdauer()
ui.kennzahlen_leiste([
    {"wert": puenktlich["gesamt"], "name": "Ausleihen insgesamt", "zusatz": "seit dem ersten Eintrag"},
    {"wert": "–" if puenktlich["quote"] is None else f'{puenktlich["quote"]} %', "name": "Pünktlich zurück",
     "zusatz": f'{puenktlich["puenktlich"]} von {puenktlich["puenktlich"] + puenktlich["verspaetet"]} Rückgaben'},
    {"wert": "–" if dauer is None else f"{dauer:.0f}", "name": "Tage unterwegs", "zusatz": "im Durchschnitt pro Ausleihe"},
    {"wert": puenktlich["offen"] + puenktlich["ueberfaellig"], "name": "Gerade unterwegs",
     "zusatz": f'{puenktlich["ueberfaellig"]} davon überfällig', "rot": False},
])


def tabelle_dazu(df, dateiname: str) -> None:
    """Unter jedem Diagramm: dieselben Zahlen als Tabelle + Download."""
    with st.expander("Zahlen als Tabelle"):
        st.dataframe(df, hide_index=True, width="stretch")
        ui.csv_knopf(df, dateiname)


# ---------------------------------------------------------------------
# Meistverliehene Bücher  |  Wer leiht am meisten?
# ---------------------------------------------------------------------
links, rechts = st.columns(2, gap="large")

with links:
    ui.abschnitt("Meistverliehene Bücher")
    beliebt = crud.stat_meistverliehen(8)
    ui.zeige_diagramm(ui.balken_liste(beliebt, "Titel", "Ausleihen", "Ausleihen"))
    tabelle_dazu(beliebt, "meistverliehen.csv")

with rechts:
    ui.abschnitt("Wer leiht am meisten?")
    mitglieder = crud.mitglieder()
    fleissig = (mitglieder[mitglieder["Ausleihen"] > 0]
                .sort_values(["Ausleihen", "Name"], ascending=[False, True])
                .head(8)[["Name", "Ausleihen", "Puenktlich", "Verspaetet", "Ueberfaellig"]])
    ui.zeige_diagramm(ui.balken_liste(fleissig, "Name", "Ausleihen", "Ausleihen"))
    tabelle_dazu(
        fleissig.rename(columns={"Puenktlich": "Pünktlich zurück", "Verspaetet": "Verspätet zurück",
                                 "Ueberfaellig": "Gerade überfällig"}),
        "ausleiher.csv",
    )

# ---------------------------------------------------------------------
# Ausleihen pro Monat
# ---------------------------------------------------------------------
ui.abschnitt("Ausleihen pro Monat")
monate = crud.stat_ausleihen_pro_monat()
ui.zeige_diagramm(ui.saeulen_monate(monate, "Ausleihen", "Ausleihen"))
monate_tabelle = monate.assign(Monat=[f"{ui.MONATE[m.month - 1]} {m.year}" for m in monate["Monat"]])
tabelle_dazu(monate_tabelle, "ausleihen_pro_monat.csv")

# ---------------------------------------------------------------------
# Genres  |  Pünktlichkeit
# ---------------------------------------------------------------------
links, rechts = st.columns(2, gap="large")

with links:
    ui.abschnitt("Genres")
    genres = crud.stat_genres()
    # Zwei Maße mit unterschiedlicher Bedeutung -> umschalten statt zwei Achsen in einem Diagramm
    sicht = st.segmented_control("Was zählen?", ["Bücher im Bestand", "Ausleihen"], default="Bücher im Bestand",
                                 label_visibility="collapsed") or "Bücher im Bestand"
    spalte = "Buecher" if sicht == "Bücher im Bestand" else "Ausleihen"
    ui.zeige_diagramm(ui.balken_liste(genres, "Genre", spalte, sicht))
    tabelle_dazu(genres.rename(columns={"Buecher": "Bücher"}), "genres.csv")

with rechts:
    ui.abschnitt("Pünktlichkeit")
    # Kein Tortendiagramm: vier Zeilen mit Balken und Zahl lassen sich genauer vergleichen
    zeilen = [
        ("Pünktlich zurück", puenktlich["puenktlich"], ui.GRUEN),
        ("Verspätet zurück", puenktlich["verspaetet"], "#C0842B"),
        ("Noch unterwegs, in der Zeit", puenktlich["offen"], "#8C8674"),
        ("Überfällig", puenktlich["ueberfaellig"], ui.STEMPELROT),
    ]
    groesste = max(wert for _, wert, _ in zeilen) or 1
    html = ""
    for name, wert, farbe in zeilen:
        html += (
            '<div style="display:grid;grid-template-columns:13rem 1fr 2.2rem;gap:.8rem;align-items:center;'
            'padding:.42rem 0">'
            f"<span>{escape(name)}</span>"
            f'<span style="display:block;height:18px;width:{max(100 * wert / groesste, 1.5):.1f}%;'
            f'background:{farbe};border-radius:0 4px 4px 0"></span>'
            f'<span style="text-align:right;font-variant-numeric:tabular-nums">{wert}</span></div>'
        )
    st.html(f'<div style="margin-top:.7rem">{html}</div>')
    if puenktlich["quote"] is not None:
        st.caption(
            f'Von {puenktlich["puenktlich"] + puenktlich["verspaetet"]} abgeschlossenen Ausleihen kamen '
            f'{puenktlich["puenktlich"]} pünktlich zurück – das sind {puenktlich["quote"]}\u00a0%.'
        )
