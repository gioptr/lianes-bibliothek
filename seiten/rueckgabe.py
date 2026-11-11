"""Rückgabe & Verlängern: alle offenen Ausleihen auf einen Blick."""

from datetime import date, timedelta
from html import escape

import streamlit as st

from src import crud, ui

ui.kopf("Rückgabe & Verlängern", "Alles, was gerade unterwegs ist. Das Dringendste steht oben.")


# ---------------------------------------------------------------------
# Fenster: Rückgabe eintragen
# ---------------------------------------------------------------------
@ui.dialog("Rückgabe eintragen")
def rueckgabe(a: dict) -> None:
    st.html(
        f'<div class="lb-lz-titel">{escape(a["Titel"])}</div>'
        f'<div class="lb-lz-wer">kommt von {escape(a["Mitglied"])} zurück</div>'
    )
    zustand = st.segmented_control(
        "In welchem Zustand ist das Buch?", crud.ZUSTAENDE, default=a["ZustandBeiAusleihe"],
        format_func=str.capitalize, key=f"r_zustand_{a['AusleiheID']}",
    ) or a["ZustandBeiAusleihe"]
    st.caption(f'Beim Verleihen war es: {a["ZustandBeiAusleihe"]}.')

    ausgeliehen = ui.als_datum(a["AusgeliehenAm"])
    zurueck_am = st.date_input(
        "Wann kam es zurück?", value=date.today(), min_value=ausgeliehen, max_value=date.today(),
        format="DD.MM.YYYY", key=f"r_datum_{a['AusleiheID']}",
    )
    # Was passiert danach mit dem Exemplar? (Bestandsstatus in der Datenbank)
    wohin = {
        "im Bestand": "Zurück ins Regal",
        "in Reparatur": "Muss erst repariert werden",
        "verloren": "Ist verloren gegangen",
    }
    danach = st.radio(
        "Was passiert jetzt mit dem Buch?", list(wohin), format_func=wohin.get,
        index=1 if zustand == "beschädigt" else 0, key=f"r_danach_{a['AusleiheID']}_{zustand}",
    )
    vermerk = st.text_input("Notiz (wenn du magst)", placeholder="z. B. Eselsohr auf Seite 40",
                            key=f"r_vermerk_{a['AusleiheID']}")

    if st.button("Rückgabe eintragen", type="primary", icon=":material/check:", width="stretch"):
        try:
            crud.zurueckgeben(a["AusleiheID"], zustand, vermerk, zurueck_am, danach)  # U
        except crud.BibliothekFehler as fehler:
            st.error(str(fehler), icon=":material/error:")
        else:
            ui.merke_meldung(f"„{a['Titel']}“ ist wieder da. Rückgabe eingetragen.")
            st.rerun()


# ---------------------------------------------------------------------
# Fenster: Verlängern
# ---------------------------------------------------------------------
@ui.dialog("Ausleihe verlängern")
def verlaengern(a: dict) -> None:
    faellig = ui.als_datum(a["FaelligAm"])
    st.html(
        f'<div class="lb-lz-titel">{escape(a["Titel"])}</div>'
        f'<div class="lb-lz-wer">bei {escape(a["Mitglied"])}, bisher fällig am {ui.datum(faellig)}</div>'
    )
    rest_tage = crud.MAX_LEIHDAUER - a["LeihdauerTage"]

    # Die beiden Regeln aus der Datenbank verständlich erklären, statt einen Fehler zu zeigen
    if a["Verlaengerungen"] >= crud.MAX_VERLAENGERUNGEN:
        st.info(f"Dieses Buch wurde schon {crud.MAX_VERLAENGERUNGEN}-mal verlängert. Mehr geht nicht.",
                icon=":material/info:")
        return
    if rest_tage <= 0:
        st.info(f"Die Höchstdauer von {crud.MAX_LEIHDAUER} Tagen ist erreicht.", icon=":material/info:")
        return

    auswahl = [t for t in (7, 14, 30) if t <= rest_tage] or [rest_tage]
    mehr = st.segmented_control(
        "Um wie viele Tage?", auswahl, default=auswahl[min(1, len(auswahl) - 1)],
        format_func=lambda t: f"{t} Tage", key=f"l_tage_{a['AusleiheID']}",
    ) or auswahl[0]
    neu = faellig + timedelta(days=int(mehr))
    st.html(ui.stempel("Neu fällig", neu, "gruen" if neu >= date.today() else "rot"))
    st.caption(
        f'Verlängerung {a["Verlaengerungen"] + 1} von {crud.MAX_VERLAENGERUNGEN}. '
        f"Insgesamt sind höchstens {crud.MAX_LEIHDAUER} Tage möglich."
    )
    if neu < date.today():
        st.warning("Auch mit dieser Verlängerung wäre das Buch noch überfällig.", icon=":material/warning:")

    if st.button("Verlängern", type="primary", icon=":material/check:", width="stretch"):
        try:
            neu_faellig = crud.verlaengern(a["AusleiheID"], int(mehr))  # U
        except crud.BibliothekFehler as fehler:
            st.error(str(fehler), icon=":material/error:")
        else:
            ui.merke_meldung(f"Verlängert. „{a['Titel']}“ ist jetzt am {ui.datum(neu_faellig)} fällig.")
            st.rerun()


# ---------------------------------------------------------------------
# Liste der offenen Ausleihen
# ---------------------------------------------------------------------
offen = crud.offene_ausleihen()

if offen.empty:
    ui.leerer_zustand("Alle Bücher sind zu Hause", "Gerade ist nichts verliehen.")
    st.stop()

suche = st.text_input("Suche", placeholder="Nach Name oder Titel suchen …", icon=":material/search:",
                      label_visibility="collapsed")
if suche:
    wort = suche.strip().lower()
    offen = offen[offen["Titel"].str.lower().str.contains(wort, regex=False)
                  | offen["Mitglied"].str.lower().str.contains(wort, regex=False)]
    if offen.empty:
        ui.leerer_zustand("Nichts gefunden", "Unter diesem Namen oder Titel ist gerade nichts verliehen.")

for _, zeile in offen.iterrows():
    a = zeile.to_dict()
    rest = int(a["RestTage"])
    if rest < 0:
        lage = ui.badge(f"Seit {ui.tagen(-rest)} überfällig", "rot")
    elif rest == 0:
        lage = ui.badge("Heute fällig", "gelb")
    elif rest <= 7:
        lage = ui.badge(f"Noch {ui.tage(rest)}", "gelb")
    else:
        lage = ui.badge(f"Noch {ui.tage(rest)}", "gruen")

    zusatz = [f'verliehen am {ui.datum(a["AusgeliehenAm"])}']
    if a["Verlaengerungen"]:
        zusatz.append(f'{a["Verlaengerungen"]}-mal verlängert')
    if not ui.leer(a["Vermerk"]):
        zusatz.append(f'Notiz: {a["Vermerk"]}')

    with st.container(border=True, key=f"karte_leihe_{a['AusleiheID']}"):
        info, stempel, knoepfe = st.columns([5, 2.4, 2.6], vertical_alignment="center")
        info.html(
            f'<div class="lb-lz-titel">{escape(a["Titel"])}</div>'
            f'<div class="lb-lz-wer">bei {escape(a["Mitglied"])}</div>'
            f'<div style="margin:.35rem 0 .1rem 0">{lage}</div>'
            f'<div class="lb-lz-meta">{escape(", ".join(zusatz))}</div>'
        )
        stempel.html(ui.stempel("Fällig", a["FaelligAm"], "rot" if rest < 0 else ""))
        if knoepfe.button("Zurückgeben", type="primary", icon=":material/assignment_return:",
                          key=f"zurueck_{a['AusleiheID']}", width="stretch"):
            rueckgabe(a)
        if knoepfe.button("Verlängern", icon=":material/update:", key=f"laenger_{a['AusleiheID']}",
                          width="stretch"):
            verlaengern(a)
