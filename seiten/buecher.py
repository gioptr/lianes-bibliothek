"""Bücher verwalten: neues Buch aufnehmen, Angaben ändern, Exemplare pflegen, aussortieren."""

from html import escape

import streamlit as st

from src import crud, ui

ui.kopf("Bücher verwalten", "Nimm ein neues Buch auf oder ändere die Angaben zu einem vorhandenen.")

MODI = ["Neues Buch", "Buch bearbeiten"]
modus = st.segmented_control("Was möchtest du tun?", MODI, default=MODI[0], key="buecher_modus",
                             label_visibility="collapsed") or MODI[0]

# Auswahllisten laden (R). Die IDs bleiben unsichtbar – angezeigt werden nur die Namen.
genre_namen = dict(zip(crud.genres()["GenreID"], crud.genres()["Name"]))
verlag_namen = dict(zip(crud.verlage()["VerlagID"], crud.verlage()["Name"]))
autor_namen = dict(zip(crud.autoren()["AutorID"], crud.autoren()["Name"]))
BEWERTUNGEN = {None: "Noch keine Bewertung", 1: "★", 2: "★★", 3: "★★★", 4: "★★★★", 5: "★★★★★  Lieblingsbuch"}


def name_oder_neu(namen: dict):
    """Zeigt zu einer ID den Namen. Neu eingetippte Einträge sind Text und bleiben, wie sie sind."""
    return lambda wert: namen.get(wert, wert)


def buch_felder(schluessel: str, vorgabe: dict | None = None) -> dict:
    """Die Eingabefelder für ein Buch – gemeinsam für 'Neues Buch' und 'Buch bearbeiten'."""
    v = vorgabe or {}
    titel = st.text_input("Titel", value=v.get("Titel", ""), key=f"{schluessel}_titel")
    autoren = st.multiselect(
        "Autor:innen", list(autor_namen), default=v.get("AutorIDs", []), format_func=name_oder_neu(autor_namen),
        accept_new_options=True, placeholder="Auswählen – oder neuen Namen eintippen und Enter drücken",
        help="Neue Namen einfach eintippen: Vorname Nachname (z. B. Astrid Lindgren).",
        key=f"{schluessel}_autoren",
    )
    s1, s2, s3 = st.columns(3)
    isbn = s1.text_input("ISBN", value=v.get("ISBN", ""), placeholder="978-3-…", key=f"{schluessel}_isbn",
                         help="Die 13-stellige Nummer über dem Strichcode. Bindestriche sind egal.")
    genre_ids = list(genre_namen)
    genre = s2.selectbox(
        "Genre", genre_ids, index=genre_ids.index(v["GenreID"]) if v.get("GenreID") in genre_ids else None,
        format_func=name_oder_neu(genre_namen), accept_new_options=True,
        placeholder="Auswählen oder neu eintippen", key=f"{schluessel}_genre",
    )
    verlag_ids = list(verlag_namen)
    verlag = s3.selectbox(
        "Verlag", verlag_ids, index=verlag_ids.index(v["VerlagID"]) if v.get("VerlagID") in verlag_ids else None,
        format_func=name_oder_neu(verlag_namen), accept_new_options=True,
        placeholder="Auswählen, neu eintippen oder leer lassen", key=f"{schluessel}_verlag",
    )
    s4, s5, s6, s7 = st.columns(4)
    jahr = s4.number_input("Erscheinungsjahr", min_value=1450, max_value=2100, step=1,
                           value=None if ui.leer(v.get("Erscheinungsjahr")) else int(v["Erscheinungsjahr"]),
                           placeholder="z. B. 1995", key=f"{schluessel}_jahr")
    seiten = s5.number_input("Seiten", min_value=1, max_value=65000, step=1,
                             value=None if ui.leer(v.get("Seiten")) else int(v["Seiten"]),
                             placeholder="z. B. 320", key=f"{schluessel}_seiten")
    sprachen = list(crud.SPRACHEN)
    if v.get("Sprache") and v["Sprache"] not in sprachen:
        sprachen.append(v["Sprache"])
    sprache = s6.selectbox("Sprache", sprachen, index=sprachen.index(v.get("Sprache", "de")),
                           format_func=lambda s: crud.SPRACHEN.get(s, s), key=f"{schluessel}_sprache")
    bewertung_alt = None if ui.leer(v.get("Bewertung")) else int(v["Bewertung"])
    bewertung = s7.selectbox("Bewertung", list(BEWERTUNGEN), index=list(BEWERTUNGEN).index(bewertung_alt),
                             format_func=BEWERTUNGEN.get, key=f"{schluessel}_bewertung")
    return {"titel": titel, "isbn": isbn, "genre": genre, "autoren": autoren, "jahr": jahr,
            "sprache": sprache, "seiten": seiten, "verlag": verlag, "bewertung": bewertung}


# =====================================================================
#  Neues Buch
# =====================================================================
if modus == "Neues Buch":
    # 'runde' zählt nach jedem gespeicherten Buch hoch -> das Formular startet wieder leer
    runde = st.session_state.setdefault("buch_runde", 0)
    with st.form(f"neues_buch_{runde}", border=True):
        eingaben = buch_felder(f"neu_{runde}")

        ui.abschnitt("Wie viele Exemplare hast du?")
        e1, e2, e3 = st.columns(3)
        anzahl = e1.number_input("Anzahl", min_value=1, max_value=20, value=1, step=1)
        standort = e2.selectbox("Wo steht es?", crud.standorte(), index=None, accept_new_options=True,
                                placeholder="z. B. Regal A1")
        zustand = e3.selectbox("Zustand", crud.ZUSTAENDE, index=crud.ZUSTAENDE.index("gut"),
                               format_func=str.capitalize)
        gesendet = st.form_submit_button("Buch aufnehmen", type="primary", icon=":material/add:")

    if gesendet:
        try:
            # C: Buch + Autor-Verknüpfungen + Exemplare in einer Transaktion
            crud.buch_anlegen(**eingaben, anzahl_exemplare=int(anzahl), standort=standort, zustand=zustand)
        except crud.BibliothekFehler as fehler:
            st.error(str(fehler), icon=":material/error:")
        else:
            ui.merke_meldung(f"„{eingaben['titel'].strip()}“ steht jetzt in deiner Bibliothek.")
            st.session_state["buch_runde"] = runde + 1
            st.rerun()

# =====================================================================
#  Buch bearbeiten
# =====================================================================
else:
    alle = crud.katalog()
    if alle.empty:
        ui.leerer_zustand("Noch keine Bücher", "Nimm zuerst unter „Neues Buch“ ein Buch auf.")
        st.stop()

    buch_titel = {int(b["BuchID"]): f'{b["Titel"]} – {b["Autoren"]}' for _, b in alle.iterrows()}
    ids = list(buch_titel)
    gewuenscht = st.session_state.pop("bearbeite_buch", None)   # kommt aus dem Katalog
    if gewuenscht in ids:
        st.session_state["bearbeiten_auswahl"] = gewuenscht
    buch_id = st.selectbox("Welches Buch?", ids, index=None, format_func=buch_titel.get,
                           placeholder="Titel auswählen oder eintippen", key="bearbeiten_auswahl")
    if buch_id is None:
        st.stop()

    daten = crud.buch(buch_id)  # R: aktuelle Angaben + AutorIDs

    # ----- Angaben ändern -----
    with st.form(f"buch_aendern_{buch_id}", border=True):
        eingaben = buch_felder(f"b_{buch_id}", daten)
        gesendet = st.form_submit_button("Änderungen speichern", type="primary", icon=":material/save:")
    if gesendet:
        try:
            crud.buch_aendern(buch_id, **eingaben)  # U
        except crud.BibliothekFehler as fehler:
            st.error(str(fehler), icon=":material/error:")
        else:
            ui.merke_meldung("Änderungen gespeichert.")
            st.rerun()

    # ----- Exemplare -----
    ui.abschnitt("Exemplare")
    exemplare = crud.exemplare_von_buch(buch_id)
    if exemplare.empty:
        ui.leerer_zustand("Kein Exemplar vorhanden", "Füge unten ein Exemplar hinzu, damit du das Buch verleihen kannst.")

    for nummer, (_, e) in enumerate(exemplare.iterrows(), start=1):
        exemplar_id = int(e["ExemplarID"])
        verliehen = e["Status"] == "ausgeliehen"
        if verliehen:
            status = ui.badge(f'Bei {e["AusgeliehenVon"]} bis {ui.datum(e["FaelligAm"])}', "gelb")
        elif e["Bestandsstatus"] == "im Bestand":
            status = ui.badge("Im Regal", "gruen")
        else:
            status = ui.badge(e["Bestandsstatus"].capitalize(), "grau")

        with st.container(border=True, key=f"karte_exemplar_{exemplar_id}"):
            info, aendern, weg = st.columns([5, 2, 2], vertical_alignment="center")
            notiz = f'<div class="lb-lz-meta">Notiz: {escape(e["Vermerk"])}</div>' if not ui.leer(e["Vermerk"]) else ""
            wie_oft = f'{e["Ausleihen"]}-mal verliehen' if e["Ausleihen"] else "noch nie verliehen"
            info.html(
                f'<div class="lb-lz-wer"><b>Exemplar {nummer}</b> &nbsp;{status}</div>'
                f'<div class="lb-lz-meta">{escape(ui.text(e["Standort"], "ohne Standort"))}, Zustand {escape(e["Zustand"])}, '
                f'angeschafft am {ui.datum(e["Anschaffungsdatum"])}, {wie_oft}</div>{notiz}'
            )
            with aendern.popover("Ändern", icon=":material/edit:", width="stretch"):
                with st.form(f"exemplar_{exemplar_id}", border=False):
                    z = st.selectbox("Zustand", crud.ZUSTAENDE, index=crud.ZUSTAENDE.index(e["Zustand"]),
                                     format_func=str.capitalize)
                    s = st.text_input("Wo steht es?", value=ui.text(e["Standort"], ""))
                    b = st.selectbox("Status", crud.BESTANDSSTATUS,
                                     index=crud.BESTANDSSTATUS.index(e["Bestandsstatus"]),
                                     format_func=str.capitalize,
                                     help="„Im Bestand“ heißt: kann verliehen werden.")
                    n = st.text_input("Notiz", value=ui.text(e["Vermerk"], ""))
                    if st.form_submit_button("Speichern", type="primary"):
                        try:
                            crud.exemplar_aendern(exemplar_id, z, s, b, n)  # U
                        except crud.BibliothekFehler as fehler:
                            st.error(str(fehler), icon=":material/error:")
                        else:
                            ui.merke_meldung(f"Exemplar {nummer} gespeichert.")
                            st.rerun()
            with weg.popover("Entfernen", icon=":material/delete:", width="stretch", disabled=verliehen,
                             help="Geht erst nach der Rückgabe." if verliehen else None):
                if e["Ausleihen"] > 0:
                    st.write("Dieses Exemplar wurde schon verliehen. Es wird deshalb **aussortiert**, "
                             "nicht gelöscht – die Ausleih-Geschichte bleibt erhalten.")
                else:
                    st.write("Dieses Exemplar wurde noch nie verliehen und wird **endgültig gelöscht**.")
                if st.button("Ja, entfernen", key=f"exemplar_weg_{exemplar_id}", type="primary"):
                    try:
                        ergebnis = crud.exemplar_entfernen(exemplar_id)  # D oder U
                    except crud.BibliothekFehler as fehler:
                        st.error(str(fehler), icon=":material/error:")
                    else:
                        ui.merke_meldung(f"Exemplar {nummer} wurde "
                                         f"{'aussortiert' if ergebnis == 'ausgemustert' else 'gelöscht'}.")
                        st.rerun()

    with st.popover("Weiteres Exemplar hinzufügen", icon=":material/add:"):
        with st.form(f"exemplar_neu_{buch_id}", border=False):
            z = st.selectbox("Zustand", crud.ZUSTAENDE, index=crud.ZUSTAENDE.index("gut"), format_func=str.capitalize)
            s = st.selectbox("Wo steht es?", crud.standorte(), index=None, accept_new_options=True,
                             placeholder="z. B. Regal A1")
            if st.form_submit_button("Hinzufügen", type="primary"):
                crud.exemplar_hinzufuegen(buch_id, z, s)  # C
                ui.merke_meldung("Exemplar hinzugefügt.")
                st.rerun()

    # ----- Buch aus der Bibliothek nehmen -----
    ui.abschnitt("Buch aus der Bibliothek nehmen")
    hat_geschichte = int(exemplare["Ausleihen"].sum()) > 0 if len(exemplare) else False
    ist_verliehen = bool((exemplare["Status"] == "ausgeliehen").any()) if len(exemplare) else False
    if ist_verliehen:
        st.info("Dieses Buch ist gerade verliehen. Trage zuerst die Rückgabe ein, dann kannst du es aussortieren.",
                icon=":material/info:")
    else:
        with st.popover("Aussortieren" if hat_geschichte else "Buch löschen", icon=":material/delete:"):
            if hat_geschichte:
                st.write(f"„{daten['Titel']}“ wurde schon verliehen. Es wird **aussortiert**: Es verschwindet "
                         "aus dem Katalog, aber die Ausleih-Geschichte bleibt erhalten.")
            else:
                st.write(f"„{daten['Titel']}“ wurde noch nie verliehen und wird **endgültig gelöscht**.")
            if st.button("Ja, aus der Bibliothek nehmen", type="primary", key=f"buch_weg_{buch_id}"):
                try:
                    ergebnis = crud.buch_entfernen(buch_id)  # D oder U
                except crud.BibliothekFehler as fehler:
                    st.error(str(fehler), icon=":material/error:")
                else:
                    ui.merke_meldung(f"„{daten['Titel']}“ wurde "
                                     f"{'aussortiert' if ergebnis == 'ausgemustert' else 'gelöscht'}.")
                    st.session_state.pop("bearbeiten_auswahl", None)
                    st.rerun()
