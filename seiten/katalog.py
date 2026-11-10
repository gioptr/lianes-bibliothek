"""Katalog: alle Bücher durchsuchen, filtern und im Detail ansehen."""

from html import escape

import streamlit as st

from src import crud, ui

ui.kopf("Katalog", "Alle deine Bücher auf einen Blick. Such nach einem Titel oder einem Namen.")


# ---------------------------------------------------------------------
# Detailansicht eines Buchs (öffnet sich als Fenster über der Seite)
# ---------------------------------------------------------------------
@ui.dialog("Buch ansehen", breit=True)
def buch_ansehen(buch_id: int) -> None:
    treffer = crud.katalog()
    treffer = treffer[treffer["BuchID"] == buch_id]
    if treffer.empty:
        st.info("Dieses Buch gibt es nicht mehr.")
        return
    b = treffer.iloc[0]
    beschriftung, farbe = ui.buch_status(b)

    st.html(
        f'<div class="lb-kk-titel" style="font-size:1.7rem;min-height:0">{escape(b["Titel"])}</div>'
        '<div class="lb-kk-linie"></div>'
        f'<div class="lb-kk-autor" style="font-size:1.1rem">{escape(b["Autoren"])}</div>'
        f'<div style="margin:.6rem 0 .2rem 0">{ui.badge(beschriftung, farbe)}</div>'
    )

    links, rechts = st.columns([3, 2], gap="large")
    with links:
        ui.angaben([
            ("Genre", ui.text(b["Genre"])),
            ("Verlag", ui.text(b["Verlag"])),
            ("Erschienen", ui.ganzzahl(b["Erscheinungsjahr"])),
            ("Sprache", crud.SPRACHEN.get(b["Sprache"], b["Sprache"])),
            ("Seiten", ui.ganzzahl(b["Seiten"])),
            ("ISBN", ui.text(b["ISBN"])),
        ])
    with rechts:
        st.markdown("**Deine Bewertung**")
        # Sterne-Auswahl: liefert 0–4 (oder None). Vorbelegt mit der gespeicherten Bewertung.
        schluessel = f"sterne_{buch_id}"
        gespeichert = None if ui.leer(b["Bewertung"]) else int(b["Bewertung"])
        if schluessel not in st.session_state:
            st.session_state[schluessel] = None if gespeichert is None else gespeichert - 1
        auswahl = st.feedback("stars", key=schluessel)
        neu = None if auswahl is None else auswahl + 1
        if neu != gespeichert:
            crud.buch_bewerten(buch_id, neu)  # U: Bewertung sofort speichern
            st.caption("Bewertung gespeichert.")
        if (neu or 0) == 5:
            st.caption("❤ Eines deiner Lieblingsbücher")

    # Exemplare
    st.markdown("**Exemplare**")
    for nummer, (_, e) in enumerate(crud.exemplare_von_buch(buch_id).iterrows(), start=1):
        if e["Status"] == "verfügbar":
            status = ui.badge("Im Regal", "gruen")
        elif e["Status"] == "ausgeliehen":
            status = ui.badge(f'Bei {e["AusgeliehenVon"]} bis {ui.datum(e["FaelligAm"])}', "gelb")
        else:
            status = ui.badge(e["Bestandsstatus"].capitalize(), "grau")
        vermerk = f' – {escape(e["Vermerk"])}' if not ui.leer(e["Vermerk"]) else ""
        st.html(
            f'<div style="display:flex;gap:.8rem;align-items:center;flex-wrap:wrap;padding:.3rem 0;'
            f'border-bottom:1px solid var(--linie)">'
            f'<span style="min-width:6.5rem">Exemplar {nummer}</span>{status}'
            f'<span style="color:var(--grau)">{escape(ui.text(e["Standort"], "ohne Standort"))}, '
            f'Zustand {escape(e["Zustand"])}{vermerk}</span></div>'
        )

    # Ausleih-Geschichte
    st.markdown("**Wer hatte dieses Buch schon?**")
    ui.ausleih_tabelle(crud.ausleihen_von_buch(buch_id), "Mitglied")

    knopf1, knopf2 = st.columns(2)
    if knopf1.button("Dieses Buch verleihen", type="primary", icon=":material/menu_book:",
                     width="stretch", disabled=b["Status"] != "verfügbar", key=f"d_verleihen_{buch_id}"):
        st.session_state["verleih_buch"] = int(buch_id)
        ui.gehe_zu("verleihen")
    if knopf2.button("Angaben bearbeiten", icon=":material/edit:", width="stretch", key=f"d_bearbeiten_{buch_id}"):
        st.session_state["bearbeite_buch"] = int(buch_id)
        st.session_state["buecher_modus"] = "Buch bearbeiten"
        ui.gehe_zu("buecher")


# ---------------------------------------------------------------------
# Suche und Filter
# ---------------------------------------------------------------------
suche = st.text_input(
    "Suche", placeholder="Titel oder Autor:in eintippen und Enter drücken …",
    icon=":material/search:", label_visibility="collapsed",
)
buecher = crud.katalog(suche)  # R: die Suche läuft als gebundener Parameter in SQL

f1, f2, f3 = st.columns([3, 2, 3])
genre_wahl = f1.multiselect("Genre", sorted(crud.genres()["Name"]), placeholder="Alle Genres")
sprachen = sorted(buecher["Sprache"].unique()) if len(buecher) else []
sprache_wahl = f2.selectbox(
    "Sprache", [None, *sprachen],
    format_func=lambda s: "Alle Sprachen" if s is None else crud.SPRACHEN.get(s, s),
)
verfuegbar_wahl = f3.segmented_control(
    "Verfügbarkeit", ["Alle", "Im Regal", "Verliehen"], default="Alle",
)
t1, t2 = st.columns([3, 5])
nur_lieblinge = t1.toggle("Nur Lieblingsbücher (5 Sterne)")
auch_alte = t2.toggle("Auch aussortierte Bücher zeigen")

# Filter anwenden (hier in pandas – die Liste ist klein)
if genre_wahl:
    buecher = buecher[buecher["Genre"].isin(genre_wahl)]
if sprache_wahl:
    buecher = buecher[buecher["Sprache"] == sprache_wahl]
if verfuegbar_wahl == "Im Regal":
    buecher = buecher[buecher["Status"] == "verfügbar"]
elif verfuegbar_wahl == "Verliehen":
    buecher = buecher[buecher["Status"] == "verliehen"]
if nur_lieblinge:
    buecher = buecher[buecher["Bewertung"] == 5]
if not auch_alte:
    buecher = buecher[buecher["Status"] != "nicht im Bestand"]

# ---------------------------------------------------------------------
# Ergebnis als Karteikarten
# ---------------------------------------------------------------------
if buecher.empty:
    ui.leerer_zustand(
        "Kein Buch gefunden",
        "Probier einen anderen Suchbegriff oder nimm einen Filter heraus."
        if (suche or genre_wahl or sprache_wahl or nur_lieblinge or verfuegbar_wahl not in (None, "Alle"))
        else "Deine Bibliothek ist noch leer. Unter „Bücher verwalten“ nimmst du dein erstes Buch auf.",
    )
else:
    st.caption(f"{len(buecher)} {'Buch' if len(buecher) == 1 else 'Bücher'}")
    for position, (_, b) in enumerate(buecher.iterrows()):
        if position % 3 == 0:
            spalten = st.columns(3)  # alle drei Bücher beginnt eine neue Zeile
        beschriftung, farbe = ui.buch_status(b)
        with spalten[position % 3].container(border=True, key=f"karte_buch_{b['BuchID']}"):
            st.html(
                f'<div class="lb-kk-titel">{escape(b["Titel"])}</div>'
                '<div class="lb-kk-linie"></div>'
                f'<div class="lb-kk-autor">{escape(b["Autoren"])}</div>'
                f'<div class="lb-kk-meta"><span>{escape(b["Genre"])}, {ui.ganzzahl(b["Erscheinungsjahr"], "o. J.")}</span>'
                f'{ui.sterne(b["Bewertung"])}</div>'
                f'<div class="lb-kk-fuss">{ui.badge(beschriftung, farbe)}</div>'
            )
            if st.button("Ansehen", key=f"ansehen_{b['BuchID']}", width="stretch"):
                buch_ansehen(int(b["BuchID"]))

    # Export der gefilterten Liste
    export = buecher[["Titel", "Autoren", "Genre", "Verlag", "Erscheinungsjahr", "Sprache", "Seiten",
                      "ISBN", "Bewertung", "Exemplare", "Status", "VerliehenAn"]].rename(
        columns={"Autoren": "Autor:innen", "VerliehenAn": "Verliehen an"})
    ui.csv_knopf(export, "katalog.csv", "Diese Liste speichern (CSV für Excel)")
