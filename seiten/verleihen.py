"""Verleihen: Wer bekommt welches Buch, und bis wann?"""

from datetime import date, timedelta
from html import escape

import streamlit as st

from src import crud, ui

ui.kopf("Buch verleihen", "Drei Angaben, dann ist das Buch eingetragen.")

# ---------------------------------------------------------------------
# Bestätigung nach dem Verleihen (bleibt stehen, bis Liane weiterklickt)
# ---------------------------------------------------------------------
erfolg = st.session_state.get("verleih_erfolg")
if erfolg:
    with st.container(border=True, key="karte_verliehen"):
        info, stempel = st.columns([3, 2], vertical_alignment="center")
        info.html(
            '<div class="lb-lz-meta">Eingetragen</div>'
            f'<div class="lb-lz-titel" style="font-size:1.5rem">„{escape(erfolg["titel"])}“ ist jetzt bei '
            f'{escape(erfolg["name"])}</div>'
            f'<div class="lb-lz-wer">Zurück bis {ui.datum_lang(erfolg["faellig"])}.</div>'
        )
        stempel.html(ui.stempel("Fällig", erfolg["faellig"]))
    k1, k2, _ = st.columns([2, 2, 3])
    if k1.button("Noch ein Buch verleihen", type="primary", icon=":material/menu_book:", width="stretch"):
        del st.session_state["verleih_erfolg"]
        st.rerun()
    if k2.button("Zur Startseite", icon=":material/home:", width="stretch"):
        del st.session_state["verleih_erfolg"]
        ui.gehe_zu("start")
    st.stop()

# ---------------------------------------------------------------------
# Daten laden
# ---------------------------------------------------------------------
mitglieder = crud.mitglieder(nur_aktive=True)    # nur aktive Mitglieder dürfen ausleihen
exemplare = crud.verfuegbare_exemplare()         # nur wirklich verfügbare Exemplare

if mitglieder.empty:
    ui.leerer_zustand("Noch keine Mitglieder", "Lege zuerst unter „Mitglieder“ jemanden an, der ausleihen darf.")
    st.stop()
if exemplare.empty:
    ui.leerer_zustand("Gerade steht kein Buch im Regal", "Alle Exemplare sind unterwegs oder nicht verleihbar.")
    st.stop()

# Nach jedem erfolgreichen Verleihen zählt 'runde' hoch -> alle Felder starten leer
runde = st.session_state.setdefault("verleih_runde", 0)

mitglied_namen = dict(zip(mitglieder["MitgliedID"], mitglieder["Name"]))

# Beschriftung je Exemplar: Titel – Autor (Regal). Bei mehreren Exemplaren desselben Buchs
# kommt der Zustand dazu, damit man sie unterscheiden kann. IDs sieht Liane nie.
mehrfach = exemplare["BuchID"].duplicated(keep=False)
exemplar_namen = {}
for (_, e), doppelt in zip(exemplare.iterrows(), mehrfach):
    name = f'{e["Titel"]} – {e["Autoren"]} ({ui.text(e["Standort"], "ohne Standort")})'
    exemplar_namen[int(e["ExemplarID"])] = name + (f', Exemplar „{e["Zustand"]}“' if doppelt else "")

# Kommt Liane vom Katalog oder vom "Buch des Tages"? Dann ist das Buch schon ausgewählt.
vorauswahl = None
gewuenscht = st.session_state.pop("verleih_buch", None)
if gewuenscht is not None:
    passend = exemplare[exemplare["BuchID"] == gewuenscht]
    if not passend.empty:
        vorauswahl = list(exemplar_namen).index(int(passend.iloc[0]["ExemplarID"]))

links, rechts = st.columns([3, 2], gap="large")

with links:
    # 1) Wer?
    mitglied_id = st.selectbox(
        "Wer leiht aus?", list(mitglied_namen), index=None, format_func=mitglied_namen.get,
        placeholder="Namen auswählen oder eintippen", key=f"v_mitglied_{runde}",
    )
    if mitglied_id is not None:
        m = mitglieder[mitglieder["MitgliedID"] == mitglied_id].iloc[0]
        if m["Ueberfaellig"] > 0:
            st.warning(
                f'{m["Vorname"]} hat noch {m["Ueberfaellig"]} überfällige'
                f'{"s Buch" if m["Ueberfaellig"] == 1 else " Bücher"} von dir.',
                icon=":material/warning:",
            )
        elif m["Offen"] > 0:
            st.caption(f'{m["Vorname"]} hat gerade {m["Offen"]} {"Buch" if m["Offen"] == 1 else "Bücher"} von dir.')

    # 2) Welches Buch?
    exemplar_id = st.selectbox(
        "Welches Buch?", list(exemplar_namen), index=vorauswahl, format_func=exemplar_namen.get,
        placeholder="Titel auswählen oder eintippen", key=f"v_exemplar_{runde}",
        help="Hier stehen nur Bücher, die gerade im Regal stehen.",
    )

    # 3) Wie lange?
    dauer_wahl = st.segmented_control(
        "Wie lange?", [7, 14, 30, 60, 90, "andere"], default=crud.STANDARD_LEIHDAUER,
        format_func=lambda d: "Andere Dauer" if d == "andere" else f"{d} Tage", key=f"v_dauer_{runde}",
    )
    if dauer_wahl == "andere":
        leihdauer = st.slider("Tage", crud.MIN_LEIHDAUER, crud.MAX_LEIHDAUER, crud.STANDARD_LEIHDAUER,
                              key=f"v_tage_{runde}")
    else:
        leihdauer = dauer_wahl or crud.STANDARD_LEIHDAUER

    # Zustand und Vermerk
    aktueller_zustand = "gut"
    if exemplar_id is not None:
        aktueller_zustand = exemplare[exemplare["ExemplarID"] == exemplar_id].iloc[0]["Zustand"]
    zustand = st.segmented_control(
        "In welchem Zustand geht das Buch raus?", crud.ZUSTAENDE, default=aktueller_zustand,
        format_func=str.capitalize, key=f"v_zustand_{runde}_{exemplar_id}",
    ) or aktueller_zustand
    vermerk = st.text_input("Notiz (wenn du magst)", placeholder="z. B. für den Urlaub", key=f"v_vermerk_{runde}")

    # Nachtragen: Das Buch ist schon länger weg
    ausgeliehen_am = None
    if st.toggle("Das Buch ist schon seit ein paar Tagen weg", key=f"v_frueher_{runde}"):
        ausgeliehen_am = st.date_input(
            "Seit wann?", value=date.today(), max_value=date.today(),
            min_value=date.today() - timedelta(days=crud.MAX_LEIHDAUER), format="DD.MM.YYYY",
            key=f"v_datum_{runde}",
        )

with rechts:
    # Zusammenfassung mit Fälligkeitsstempel – ändert sich live mit den Eingaben
    faellig = (ausgeliehen_am or date.today()) + timedelta(days=int(leihdauer))
    with st.container(border=True, key="karte_zusammenfassung"):
        if mitglied_id is None or exemplar_id is None:
            st.html(
                '<div class="lb-lz-meta">Leihzettel</div>'
                '<div class="lb-lz-wer" style="color:var(--grau)">Wähle links aus, wer welches Buch bekommt. '
                "Hier siehst du dann, bis wann es zurück sein soll.</div>"
            )
        else:
            titel = exemplare[exemplare["ExemplarID"] == exemplar_id].iloc[0]["Titel"]
            st.html(
                '<div class="lb-lz-meta">Leihzettel</div>'
                f'<div class="lb-lz-titel">{escape(titel)}</div>'
                f'<div class="lb-lz-wer">für {escape(mitglied_namen[mitglied_id])}</div>'
                f'<div class="lb-lz-meta">{ui.tage(leihdauer)}, Zustand {escape(zustand)}</div>'
                f'<div style="margin:1rem 0 .6rem 0">{ui.stempel("Fällig", faellig)}</div>'
                f'<div class="lb-lz-meta" style="text-align:center">{ui.datum_lang(faellig)}</div>'
            )
        if faellig < date.today():
            st.warning("Mit diesen Angaben wäre das Buch schon überfällig.", icon=":material/warning:")

    if st.button("Jetzt verleihen", type="primary", icon=":material/check:", width="stretch",
                 disabled=mitglied_id is None or exemplar_id is None):
        try:
            # C: neue Ausleihe eintragen
            faellig_am = crud.verleihen(exemplar_id, mitglied_id, int(leihdauer), zustand, vermerk, ausgeliehen_am)
        except crud.BibliothekFehler as fehler:
            st.error(str(fehler), icon=":material/error:")
        else:
            st.session_state["verleih_erfolg"] = {
                "titel": exemplare[exemplare["ExemplarID"] == exemplar_id].iloc[0]["Titel"],
                "name": mitglied_namen[mitglied_id],
                "faellig": faellig_am,
            }
            st.session_state["verleih_runde"] = runde + 1
            ui.merke_meldung("Ausleihe eingetragen.")
            st.rerun()
