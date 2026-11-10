"""Mitglieder: anlegen, ansehen, bearbeiten, deaktivieren/reaktivieren, löschen."""

from html import escape

import streamlit as st

from src import crud, ui

ui.kopf("Mitglieder", "Alle, die bei dir Bücher ausleihen dürfen.")

MODI = ["Alle Mitglieder", "Neues Mitglied"]
modus = st.segmented_control("Ansicht", MODI, default=MODI[0], key="mitglieder_modus",
                             label_visibility="collapsed") or MODI[0]


def mitglied_felder(schluessel: str, v: dict | None = None) -> dict:
    """Eingabefelder für ein Mitglied – gemeinsam für Anlegen und Bearbeiten."""
    v = v or {}
    s1, s2 = st.columns(2)
    vorname = s1.text_input("Vorname", value=ui.text(v.get("Vorname"), ""), key=f"{schluessel}_vorname")
    nachname = s2.text_input("Nachname", value=ui.text(v.get("Nachname"), ""), key=f"{schluessel}_nachname")
    email = s1.text_input("E-Mail", value=ui.text(v.get("Email"), ""), placeholder="für Erinnerungen",
                          key=f"{schluessel}_email")
    telefon = s2.text_input("Telefon", value=ui.text(v.get("Telefon"), ""), placeholder="+49 170 …  (für WhatsApp)",
                            key=f"{schluessel}_telefon")
    strasse = st.text_input("Straße und Hausnummer", value=ui.text(v.get("Strasse"), ""), key=f"{schluessel}_strasse")
    s3, s4 = st.columns([1, 2])
    plz = s3.text_input("PLZ", value=ui.text(v.get("PLZ"), ""), key=f"{schluessel}_plz")
    ort = s4.text_input("Ort", value=ui.text(v.get("Ort"), ""), key=f"{schluessel}_ort")
    return {"vorname": vorname, "nachname": nachname, "email": email, "telefon": telefon,
            "strasse": strasse, "plz": plz, "ort": ort}


# ---------------------------------------------------------------------
# Fenster: ein Mitglied ansehen und bearbeiten
# ---------------------------------------------------------------------
@ui.dialog("Mitglied ansehen", breit=True)
def mitglied_ansehen(mitglied_id: int) -> None:
    alle = crud.mitglieder()
    treffer = alle[alle["MitgliedID"] == mitglied_id]
    if treffer.empty:
        st.info("Dieses Mitglied gibt es nicht mehr.")
        return
    m = treffer.iloc[0].to_dict()
    aktiv = bool(m["IstAktiv"])
    urteil, farbe, quote = ui.zuverlaessigkeit(m["Puenktlich"], m["Verspaetet"], m["Ueberfaellig"])

    st.html(
        f'<div class="lb-kk-titel" style="font-size:1.7rem;min-height:0">{escape(m["Name"])}</div>'
        '<div class="lb-kk-linie"></div>'
        + ("" if aktiv else ui.badge("Deaktiviert – kann nichts ausleihen", "grau"))
    )

    links, rechts = st.columns(2, gap="large")
    with links:
        adresse = ", ".join(t for t in [ui.text(m["Strasse"], ""), f'{ui.text(m["PLZ"], "")} {ui.text(m["Ort"], "")}'.strip()] if t)
        ui.angaben([
            ("E-Mail", ui.text(m["Email"])),
            ("Telefon", ui.text(m["Telefon"])),
            ("Adresse", adresse or "–"),
            ("Dabei seit", ui.datum(m["Beitrittsdatum"])),
        ])
    with rechts:
        st.markdown("**Zuverlässigkeit**")
        bewertet = m["Puenktlich"] + m["Verspaetet"] + m["Ueberfaellig"]
        zeile = ui.badge(urteil, farbe)
        if quote is not None:
            zeile += ui.meter(quote)
            zeile += (f'<div class="lb-lz-meta">{m["Puenktlich"]} von {bewertet} pünktlich zurück, '
                      f'{m["Verspaetet"]} verspätet, {m["Ueberfaellig"]} gerade überfällig</div>')
        else:
            zeile += '<div class="lb-lz-meta">Es gibt noch keine abgeschlossene Ausleihe.</div>'
        st.html(zeile)

    st.markdown("**Ausleihen**")
    ui.ausleih_tabelle(crud.ausleihen_von_mitglied(mitglied_id), "Titel")

    # ----- Aktionen -----
    k1, k2, k3 = st.columns(3)
    with k1.popover("Angaben ändern", icon=":material/edit:", width="stretch"):
        with st.form(f"mitglied_aendern_{mitglied_id}", border=False):
            eingaben = mitglied_felder(f"m_{mitglied_id}", m)
            if st.form_submit_button("Speichern", type="primary"):
                try:
                    crud.mitglied_aendern(mitglied_id, **eingaben)  # U
                except crud.BibliothekFehler as fehler:
                    st.error(str(fehler), icon=":material/error:")
                else:
                    ui.merke_meldung("Änderungen gespeichert.")
                    st.rerun()

    if aktiv:
        with k2.popover("Deaktivieren", icon=":material/person_off:", width="stretch"):
            st.write(f"{m['Vorname']} kann dann nichts mehr ausleihen und taucht beim Verleihen nicht mehr auf. "
                     "Die Ausleih-Geschichte bleibt erhalten. Du kannst das jederzeit rückgängig machen.")
            if m["Offen"] > 0:
                st.warning(f"{m['Vorname']} hat noch {m['Offen']} "
                           f"{'Buch' if m['Offen'] == 1 else 'Bücher'} von dir.", icon=":material/warning:")
            if st.button("Ja, deaktivieren", type="primary", key=f"m_aus_{mitglied_id}"):
                crud.mitglied_aktiv_setzen(mitglied_id, False)  # U: IstAktiv = 0
                ui.merke_meldung(f"{m['Name']} ist jetzt deaktiviert.")
                st.rerun()
    else:
        if k2.button("Wieder aktivieren", icon=":material/person_check:", width="stretch",
                     key=f"m_an_{mitglied_id}"):
            crud.mitglied_aktiv_setzen(mitglied_id, True)  # U: IstAktiv = 1
            ui.merke_meldung(f"{m['Name']} ist wieder aktiv.")
            st.rerun()

    # Wirklich löschen geht nur ohne Ausleih-Geschichte (sonst verbietet es die Datenbank)
    if m["Ausleihen"] == 0:
        with k3.popover("Löschen", icon=":material/delete:", width="stretch"):
            st.write(f"{m['Name']} hat noch nie etwas ausgeliehen und wird **endgültig gelöscht**.")
            if st.button("Ja, endgültig löschen", type="primary", key=f"m_weg_{mitglied_id}"):
                try:
                    crud.mitglied_loeschen(mitglied_id)  # D
                except crud.BibliothekFehler as fehler:
                    st.error(str(fehler), icon=":material/error:")
                else:
                    ui.merke_meldung(f"{m['Name']} wurde gelöscht.")
                    st.rerun()
    else:
        k3.caption("Löschen geht nicht, weil es schon Ausleihen gibt. Deaktivieren ist der richtige Weg.")


# =====================================================================
#  Neues Mitglied
# =====================================================================
if modus == "Neues Mitglied":
    runde = st.session_state.setdefault("mitglied_runde", 0)
    with st.form(f"neues_mitglied_{runde}", border=True):
        eingaben = mitglied_felder(f"neu_{runde}")
        st.caption("Nur Vor- und Nachname sind Pflicht. Mit E-Mail oder Telefon kannst du später bequem erinnern.")
        gesendet = st.form_submit_button("Mitglied anlegen", type="primary", icon=":material/person_add:")
    if gesendet:
        try:
            crud.mitglied_anlegen(**eingaben)  # C
        except crud.BibliothekFehler as fehler:
            st.error(str(fehler), icon=":material/error:")
        else:
            ui.merke_meldung(f"{eingaben['vorname'].strip()} {eingaben['nachname'].strip()} ist jetzt Mitglied.")
            st.session_state["mitglied_runde"] = runde + 1
            st.rerun()
    st.stop()

# =====================================================================
#  Alle Mitglieder
# =====================================================================
s1, s2 = st.columns([3, 2], vertical_alignment="center")
suche = s1.text_input("Suche", placeholder="Nach Name oder Ort suchen …", icon=":material/search:",
                      label_visibility="collapsed")
auch_inaktive = s2.toggle("Auch deaktivierte zeigen")

liste = crud.mitglieder(nur_aktive=not auch_inaktive)
if suche:
    wort = suche.strip().lower()
    liste = liste[liste["Name"].str.lower().str.contains(wort, regex=False)
                  | liste["Ort"].fillna("").str.lower().str.contains(wort, regex=False)]

if liste.empty:
    ui.leerer_zustand(
        "Niemand gefunden" if suche else "Noch keine Mitglieder",
        "Probier einen anderen Namen." if suche else "Lege oben unter „Neues Mitglied“ die erste Person an.",
    )
else:
    st.caption(f"{len(liste)} {'Mitglied' if len(liste) == 1 else 'Mitglieder'}")
    for position, (_, m) in enumerate(liste.iterrows()):
        if position % 3 == 0:
            spalten = st.columns(3)  # alle drei Karten beginnt eine neue Zeile
        urteil, farbe, _quote = ui.zuverlaessigkeit(m["Puenktlich"], m["Verspaetet"], m["Ueberfaellig"])
        if not m["IstAktiv"]:
            lage = ui.badge("Deaktiviert", "grau")
        elif m["Ueberfaellig"] > 0:
            lage = ui.badge(f'{m["Ueberfaellig"]} überfällig', "rot")
        elif m["Offen"] > 0:
            lage = ui.badge(f'{m["Offen"]} {"Buch" if m["Offen"] == 1 else "Bücher"} ausgeliehen', "gelb")
        else:
            lage = ui.badge("Nichts ausgeliehen", "gruen")
        with spalten[position % 3].container(border=True, key=f"karte_mitglied_{m['MitgliedID']}"):
            st.html(
                f'<div class="lb-kk-titel" style="min-height:0">{escape(m["Name"])}</div>'
                '<div class="lb-kk-linie"></div>'
                f'<div class="lb-kk-meta"><span>{escape(ui.text(m["Ort"], "Ort unbekannt"))} – {urteil.lower()}</span></div>'
                f'<div class="lb-kk-fuss">{lage}</div>'
            )
            if st.button("Ansehen", key=f"m_ansehen_{m['MitgliedID']}", width="stretch"):
                mitglied_ansehen(int(m["MitgliedID"]))

    ui.csv_knopf(
        liste[["Vorname", "Nachname", "Email", "Telefon", "Strasse", "PLZ", "Ort", "Beitrittsdatum",
               "Ausleihen", "Puenktlich", "Verspaetet", "Ueberfaellig"]]
        .rename(columns={"Email": "E-Mail", "Strasse": "Straße", "Beitrittsdatum": "Dabei seit",
                         "Puenktlich": "Pünktlich zurück", "Verspaetet": "Verspätet zurück",
                         "Ueberfaellig": "Gerade überfällig"}),
        "mitglieder.csv", "Liste speichern (CSV für Excel)",
    )
