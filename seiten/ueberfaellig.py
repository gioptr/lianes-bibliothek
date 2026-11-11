"""Überfällig & Erinnern: wer muss erinnert werden – mit fertigem Text und Links."""

from html import escape

import streamlit as st

from src import crud, ui

ui.kopf("Überfällig", "Diese Bücher sollten längst zurück sein. Eine freundliche Erinnerung ist schon vorbereitet.")


# ---------------------------------------------------------------------
# Fenster: Erinnerung schreiben
# ---------------------------------------------------------------------
@ui.dialog("Erinnerung schreiben", breit=True)
def erinnern(a: dict) -> None:
    nachricht = ui.erinnerungstext(a["Vorname"], a["Titel"], a["FaelligAm"], a["TageUeberfaellig"])

    st.markdown(f'**Nachricht an {a["Mitglied"]}**')
    st.code(nachricht, language=None, wrap_lines=True)
    st.caption("Zum Kopieren mit der Maus auf den Text gehen und oben rechts auf das Kopier-Symbol klicken.")

    # Links nur anbieten, wenn die Kontaktdaten vorhanden sind
    hat_mail = not ui.leer(a["Email"])
    wa = None if ui.leer(a["Telefon"]) else ui.whatsapp_link(a["Telefon"], nachricht)
    k1, k2 = st.columns(2)
    if hat_mail:
        k1.link_button(
            "E-Mail öffnen", ui.mailto_link(a["Email"], f'Erinnerung: „{a["Titel"]}“', nachricht),
            icon=":material/mail:", width="stretch",
        )
    else:
        k1.caption(f'Für {a["Vorname"]} ist keine E-Mail-Adresse eingetragen.')
    if wa:
        k2.link_button("WhatsApp öffnen", wa, icon=":material/chat:", width="stretch")
    else:
        k2.caption(f'Für {a["Vorname"]} ist keine Telefonnummer eingetragen.')

    st.divider()
    st.markdown("**Schon erinnert? Dann halte es fest.**")
    wege = ["E-Mail", "WhatsApp", "Anruf", "persönlich"]
    weg = st.segmented_control("Wie hast du erinnert?", wege, default="E-Mail" if hat_mail else "WhatsApp",
                               key=f"e_weg_{a['AusleiheID']}") or ""
    if st.button("Als erinnert vermerken", type="primary", icon=":material/check:", width="stretch",
                 key=f"e_merken_{a['AusleiheID']}"):
        notiz = crud.erinnerung_vermerken(a["AusleiheID"], weg)  # U: Vermerk ergänzen
        ui.merke_meldung(f'Notiert: {notiz}.')
        st.rerun()


# ---------------------------------------------------------------------
# Liste
# ---------------------------------------------------------------------
ueber = crud.ueberfaellige()

if ueber.empty:
    ui.leerer_zustand("Nichts überfällig", "Alle halten sich an die Abmachung. Schön!")
    st.stop()

anzahl = len(ueber)
st.caption(f"{anzahl} {'Buch' if anzahl == 1 else 'Bücher'} überfällig – am längsten zuerst.")

for _, zeile in ueber.iterrows():
    a = zeile.to_dict()
    farbe, _stufe = ui.ueberfaellig_stufe(a["TageUeberfaellig"])
    notiz = (f'<div class="lb-lz-meta">Notiz: {escape(a["Vermerk"])}</div>'
             if not ui.leer(a["Vermerk"]) else
             '<div class="lb-lz-meta">Noch nicht erinnert.</div>')

    schild = ui.badge(f'Seit {ui.tagen(a["TageUeberfaellig"])} überfällig', farbe)

    with st.container(border=True, key=f"karte_ueber_{a['AusleiheID']}"):
        info, stempel, knoepfe = st.columns([5, 2.4, 2.6], vertical_alignment="center")
        info.html(
            f'<div class="lb-lz-titel">{escape(a["Titel"])}</div>'
            f'<div class="lb-lz-wer">bei {escape(a["Mitglied"])}</div>'
            f'<div style="margin:.35rem 0 .1rem 0">'
            f"{schild}</div>"
            f"{notiz}"
        )
        stempel.html(ui.stempel("Fällig war", a["FaelligAm"], "rot"))
        if knoepfe.button("Erinnerung schreiben", type="primary", icon=":material/notifications:",
                          key=f"erinnern_{a['AusleiheID']}", width="stretch"):
            erinnern(a)
        if knoepfe.button("Ist zurück", icon=":material/assignment_return:", key=f"zurueck_{a['AusleiheID']}",
                          width="stretch", help="Öffnet die Seite „Rückgabe & Verlängern“."):
            ui.gehe_zu("rueckgabe")

ui.csv_knopf(
    ueber[["Titel", "Mitglied", "Email", "Telefon", "AusgeliehenAm", "FaelligAm", "TageUeberfaellig", "Vermerk"]]
    .rename(columns={"Email": "E-Mail", "AusgeliehenAm": "Ausgeliehen am", "FaelligAm": "Fällig am",
                     "TageUeberfaellig": "Tage überfällig"}),
    "ueberfaellig.csv", "Liste speichern (CSV für Excel)",
)
