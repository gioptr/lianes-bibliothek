"""Startseite: Begrüßung, Kennzahlen, Überfällige, bald Fälliges, Buch des Tages."""

from datetime import date
from html import escape

import streamlit as st

from src import crud, ui

ui.zeige_meldungen()

zahlen = crud.kennzahlen()
heute = date.today()

# ---------------------------------------------------------------------
# Begrüßung mit einem Satz, der die Lage zusammenfasst
# ---------------------------------------------------------------------
if zahlen["Verliehen"] == 0:
    satz = "Alle Bücher stehen im Regal."
elif zahlen["Ueberfaellig"] == 0:
    satz = (f"{zahlen['Verliehen']} {'Buch ist' if zahlen['Verliehen'] == 1 else 'Bücher sind'} "
            "gerade unterwegs – alle noch in der Zeit.")
else:
    satz = (f"{zahlen['Verliehen']} {'Buch ist' if zahlen['Verliehen'] == 1 else 'Bücher sind'} gerade unterwegs, "
            f"<b class='rot'>{zahlen['Ueberfaellig']} davon "
            f"{'ist' if zahlen['Ueberfaellig'] == 1 else 'sind'} überfällig.</b>")

links, rechts = st.columns([5, 2], gap="large", vertical_alignment="bottom")
with links:
    st.html(
        f'<p class="lb-gruss-datum">{ui.datum_lang(heute)}</p>'
        f'<p class="lb-gruss">{ui.tageszeit_gruss()}, Liane 👋</p>'
        f'<p class="lb-gruss-satz">{satz}</p>'
    )
with rechts:
    if st.button("Buch verleihen", type="primary", icon=":material/menu_book:", width="stretch"):
        ui.gehe_zu("verleihen")
    if st.button("Rückgabe eintragen", icon=":material/assignment_return:", width="stretch"):
        ui.gehe_zu("rueckgabe")
    if st.button("Neues Buch aufnehmen", icon=":material/add:", width="stretch"):
        ui.gehe_zu("buecher")

# ---------------------------------------------------------------------
# Kennzahlen
# ---------------------------------------------------------------------
ui.kennzahlen_leiste([
    {"wert": zahlen["Buecher"], "name": "Bücher", "zusatz": "verschiedene Titel"},
    {"wert": zahlen["Exemplare"], "name": "Exemplare", "zusatz": f"{zahlen['Verfuegbar']} stehen im Regal"},
    {"wert": zahlen["Verliehen"], "name": "Gerade verliehen",
     "zusatz": "sind bei Freund:innen" if zahlen["Verliehen"] else "alles ist zu Hause"},
    {"wert": zahlen["Ueberfaellig"], "name": "Überfällig",
     "zusatz": "Zeit für eine Erinnerung" if zahlen["Ueberfaellig"] else "alles im grünen Bereich",
     "rot": zahlen["Ueberfaellig"] > 0},
])

# ---------------------------------------------------------------------
# Hinweis auf überfällige Bücher – mit direktem Weg zur Erinnerung
# ---------------------------------------------------------------------
if zahlen["Ueberfaellig"]:
    ueber = crud.ueberfaellige()
    zeilen = [f"„{escape(z['Titel'])}“ bei {escape(z['Mitglied'])}, seit {ui.tagen(z['TageUeberfaellig'])} überfällig"
              for _, z in ueber.iterrows()]
    spalte_text, spalte_knopf = st.columns([5, 2], gap="large", vertical_alignment="center")
    with spalte_text:
        st.html(
            '<div class="lb-hinweis"><b>Diese Bücher hättest du schon zurückhaben sollen</b><br>'
            + "<br>".join(zeilen[:3])
            + (f"<br>… und {len(zeilen) - 3} weitere" if len(zeilen) > 3 else "")
            + "</div>"
        )
    with spalte_knopf:
        if st.button("Jetzt erinnern", icon=":material/notifications:", width="stretch"):
            ui.gehe_zu("ueberfaellig")

# ---------------------------------------------------------------------
# Bald fällig (nächste 7 Tage)  |  Buch des Tages
# ---------------------------------------------------------------------
spalte_bald, spalte_tipp = st.columns([3, 2], gap="large")

with spalte_bald:
    ui.abschnitt("In den nächsten 7 Tagen fällig")
    bald = crud.bald_faellig(7)
    if bald.empty:
        ui.leerer_zustand("Diese Woche wird nichts fällig",
                          "Sobald eine Rückgabe näher rückt, steht sie hier.")
    for _, zeile in bald.iterrows():
        with st.container(border=True, key=f"karte_bald_{zeile['AusleiheID']}"):
            info, stempel = st.columns([3, 2], vertical_alignment="center")
            rest = int(zeile["RestTage"])
            wann = "heute" if rest == 0 else ("morgen" if rest == 1 else f"in {rest} Tagen")
            info.html(
                f'<div class="lb-lz-titel">{escape(zeile["Titel"])}</div>'
                f'<div class="lb-lz-wer">bei {escape(zeile["Mitglied"])}</div>'
                f'<div class="lb-lz-meta">kommt {wann} zurück</div>'
            )
            stempel.html(ui.stempel("Fällig", zeile["FaelligAm"]))

with spalte_tipp:
    ui.abschnitt("Buch des Tages")
    katalog = crud.katalog()
    im_regal = katalog[katalog["Status"] == "verfügbar"].reset_index(drop=True)
    if im_regal.empty:
        ui.leerer_zustand("Heute ist alles unterwegs", "Kein Buch steht gerade im Regal.")
    else:
        # Jeden Tag ein anderes Buch – aber den ganzen Tag über dasselbe
        tipp = im_regal.iloc[heute.toordinal() % len(im_regal)]
        with st.container(border=True, key="karte_tipp"):
            st.html(
                f'<div class="lb-kk-titel">{escape(tipp["Titel"])}</div>'
                '<div class="lb-kk-linie"></div>'
                f'<div class="lb-kk-autor">{escape(tipp["Autoren"])}</div>'
                f'<div class="lb-kk-meta"><span>{escape(tipp["Genre"])}, {ui.ganzzahl(tipp["Erscheinungsjahr"], "o. J.")}'
                f' – steht in {escape(ui.text(tipp["Standorte"], "deinem Regal"))}</span>'
                f'{ui.sterne(tipp["Bewertung"])}</div>'
            )
            if st.button("Dieses Buch verleihen", icon=":material/menu_book:", key="tipp_verleihen", width="stretch"):
                st.session_state["verleih_buch"] = int(tipp["BuchID"])
                ui.gehe_zu("verleihen")
