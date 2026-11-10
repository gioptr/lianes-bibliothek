"""Wiederverwendbare Bausteine für die Oberfläche.

Hier steht alles, was mehrere Seiten gemeinsam benutzen: Farben, das Aussehen
(CSS), Datumsformate, Status-Schildchen, Kennzahlen-Leiste, Diagramme und die
Texte/Links für Erinnerungen. In dieser Datei steht KEIN SQL.
"""

from __future__ import annotations

from datetime import date, datetime
from html import escape
from urllib.parse import quote

import altair as alt
import pandas as pd
import streamlit as st

# ---------------------------------------------------------------------
# Farben – dieselben Werte wie in .streamlit/config.toml
# ---------------------------------------------------------------------
PAPIER = "#F4EFE4"       # Hintergrund
KARTE = "#FBF8F0"        # Karteikarten, Eingabefelder
LEINEN = "#23403A"       # Seitenleiste (dunkles Buchleinen)
TINTE = "#24211D"        # Text
GRAU = "#6A6459"         # Nebentext
LINIE = "#D6CCB6"        # feine Linien
GRUEN = "#2C5E50"        # Hauptfarbe, "verfügbar"
MESSING = "#9A7524"      # Sterne, "verliehen"
STEMPELROT = "#A93226"   # "überfällig"
STEMPELBLAU = "#2F4A8A"  # Datumsstempel

# Die Seiten der App – an EINER Stelle, damit Links überall gleich heißen
SEITEN = {
    "start": "seiten/start.py",
    "verleihen": "seiten/verleihen.py",
    "rueckgabe": "seiten/rueckgabe.py",
    "ueberfaellig": "seiten/ueberfaellig.py",
    "katalog": "seiten/katalog.py",
    "buecher": "seiten/buecher.py",
    "mitglieder": "seiten/mitglieder.py",
    "statistik": "seiten/statistik.py",
}

def seiten_merken(seiten: dict) -> None:
    """app.py legt hier die fertigen Seiten-Objekte ab (einmal pro Durchlauf)."""
    st.session_state["_seiten"] = seiten


def gehe_zu(name: str) -> None:
    """Wechselt zu einer anderen Seite, z. B. gehe_zu("verleihen")."""
    st.switch_page(st.session_state["_seiten"][name])


MONATE = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli",
          "August", "September", "Oktober", "November", "Dezember"]
MONATE_KURZ = ["Jan.", "Feb.", "März", "Apr.", "Mai", "Juni", "Juli",
               "Aug.", "Sept.", "Okt.", "Nov.", "Dez."]
WOCHENTAGE = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]


# =====================================================================
#  Aussehen (CSS)
# =====================================================================

_CSS = f"""
<style>
/* Überschriften-Schrift liegt im Ordner static/ (funktioniert auch ohne Internet) */
@font-face {{
    font-family: "Fraunces";
    src: url("app/static/fraunces.woff2") format("woff2");
    font-weight: 100 900;
    font-display: swap;
}}
:root {{
    --papier: {PAPIER}; --karte: {KARTE}; --tinte: {TINTE}; --grau: {GRAU}; --linie: {LINIE};
    --gruen: {GRUEN}; --messing: {MESSING}; --rot: {STEMPELROT}; --blau: {STEMPELBLAU};
    --serif: "Fraunces", "Source Serif 4", "Source Serif Pro", Georgia, serif;
    --sans: "Source Sans", "Source Sans 3", "Source Sans Pro", sans-serif;
}}

/* Grundlayout: etwas mehr Luft, angenehme Zeilenlänge */
.block-container {{ padding-top: 2.6rem; padding-bottom: 4rem; max-width: 1180px; }}
h1, h2, h3, h4 {{ font-family: var(--serif) !important; letter-spacing: -0.01em; color: var(--tinte); }}

/* Seitenkopf */
.lb-kopf h1 {{ font-size: 2.5rem; font-weight: 600; line-height: 1.1; margin: 0 0 .35rem 0; padding: 0; }}
.lb-kopf p {{ color: var(--grau); font-size: 1.08rem; margin: 0 0 .6rem 0; max-width: 46rem; }}
.lb-abschnitt {{ font-family: var(--serif); font-size: 1.45rem; font-weight: 600; margin: 1.6rem 0 .2rem 0; }}

/* Begrüßung auf der Startseite */
.lb-gruss {{ font-family: var(--serif); font-size: clamp(2.4rem, 5vw, 3.6rem); font-weight: 600;
            line-height: 1.05; letter-spacing: -0.02em; margin: 0; }}
.lb-gruss-datum {{ color: var(--grau); font-size: 1.05rem; margin: 0 0 .3rem 0; }}
.lb-gruss-satz {{ font-size: 1.3rem; line-height: 1.45; max-width: 40rem; margin: .7rem 0 0 0; }}
.lb-gruss-satz b.rot {{ color: var(--rot); }}

/* Kennzahlen als eine ruhige Leiste (wie eine Zeile im Bestandsbuch) */
/* Der 1px-Abstand zeigt die Linienfarbe des Hintergrunds -> feine Trennlinien, egal wie viele Zellen */
.lb-kennzahlen {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(165px, 1fr)); gap: 1px;
                 background: var(--linie); border: 1px solid var(--linie); border-radius: 6px;
                 overflow: hidden; margin: 1.2rem 0 .4rem 0; }}
.lb-kz {{ padding: 1.05rem 1.3rem 1rem 1.3rem; background: var(--karte); }}
.lb-kz-wert {{ font-family: var(--serif); font-size: 2.5rem; font-weight: 600; line-height: 1;
              font-variant-numeric: tabular-nums; }}
.lb-kz-name {{ font-size: 1rem; margin-top: .4rem; }}
.lb-kz-zusatz {{ font-size: .88rem; color: var(--grau); }}
.lb-kz.rot .lb-kz-wert {{ color: var(--rot); }}
@media (max-width: 768px) {{ .block-container {{ padding-top: 4.2rem; }} }}

/* Status-Schildchen */
.lb-badge {{ display: inline-flex; align-items: center; gap: .4rem; padding: .16rem .6rem .18rem .5rem;
            border-radius: 99px; font-size: .88rem; font-weight: 600; line-height: 1.35;
            border: 1px solid transparent; }}
.lb-badge::before {{ content: ""; width: .5rem; height: .5rem; border-radius: 50%; background: currentColor; flex: none; }}
.lb-badge.gruen {{ color: #1F4D40; background: #DCE9E2; border-color: #B9D2C6; }}
.lb-badge.gelb  {{ color: #6B4E0E; background: #F3E6C4; border-color: #E0CB93; }}
.lb-badge.orange {{ color: #7A3C0B; background: #F6DDC4; border-color: #E6BE96; }}
.lb-badge.rot   {{ color: #8A241B; background: #F4D9D4; border-color: #E3B3AB; }}
.lb-badge.grau  {{ color: #4E493F; background: #E8E2D4; border-color: #D2C9B5; }}

/* Karteikarte (Katalog): Titel über der roten Linie, wie auf einer echten Karteikarte */
.lb-kk-titel {{ font-family: var(--serif); font-size: 1.22rem; font-weight: 600; line-height: 1.22;
               min-height: 3rem; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical;
               overflow: hidden; }}
.lb-kk-linie {{ height: 2px; background: #C98A80; margin: .5rem 0 .55rem 0; }}
.lb-kk-autor {{ font-size: 1rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.lb-kk-meta {{ font-size: .9rem; color: var(--grau); margin-bottom: .6rem; white-space: nowrap;
              overflow: hidden; text-overflow: ellipsis; display: flex; justify-content: space-between; gap: .6rem; }}
.lb-kk-meta > span:first-child {{ overflow: hidden; text-overflow: ellipsis; }}
.lb-sterne {{ color: var(--messing); letter-spacing: .08em; font-size: 1rem; }}
.lb-sterne .leer {{ color: #CFC5AE; }}
.lb-kk-fuss {{ display: flex; align-items: center; min-height: 1.7rem; min-width: 0; }}
.lb-kk-fuss .lb-badge {{ max-width: 100%; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; display: inline-block; }}
.lb-kk-fuss .lb-badge::before {{ display: inline-block; margin-right: .4rem; vertical-align: .05rem; }}

/* Leihzettel (offene Ausleihen) */
.lb-lz-titel {{ font-family: var(--serif); font-size: 1.2rem; font-weight: 600; line-height: 1.25; }}
.lb-lz-wer {{ font-size: 1.02rem; margin-top: .1rem; }}
.lb-lz-meta {{ font-size: .9rem; color: var(--grau); margin-top: .25rem; }}

/* Datumsstempel – das Erkennungszeichen der App */
.lb-stempel {{ display: inline-block; text-align: center; color: var(--blau); border: 2px solid currentColor;
              border-radius: 5px; padding: .28rem .7rem .3rem .7rem; transform: rotate(-2.5deg);
              font-family: var(--serif); line-height: 1.15; opacity: .92; white-space: nowrap; }}
.lb-stempel small {{ display: block; font-size: .68rem; font-weight: 600; letter-spacing: .12em; text-transform: uppercase; }}
.lb-stempel b {{ display: block; font-family: var(--sans); font-size: 1.08rem;
                font-weight: 700; letter-spacing: .05em; text-transform: uppercase; font-variant-numeric: tabular-nums; }}
.lb-stempel.rot {{ color: var(--rot); }}
.lb-stempel.gruen {{ color: var(--gruen); }}
.lb-stempel-box {{ display: flex; justify-content: center; align-items: center; height: 100%; padding-top: .35rem; }}

/* Leerer Zustand */
.lb-leer {{ border: 1px dashed #BFB59D; border-radius: 6px; padding: 1.6rem 1.5rem; text-align: left; margin: .6rem 0; }}
.lb-leer b {{ font-family: var(--serif); font-size: 1.2rem; font-weight: 600; display: block; margin-bottom: .2rem; }}
.lb-leer span {{ color: var(--grau); }}

/* Hinweis-Band für überfällige Bücher */
.lb-hinweis {{ background: #F4D9D4; border: 1px solid #E3B3AB; border-left: 5px solid var(--rot); border-radius: 6px;
              padding: .9rem 1.1rem; font-size: 1.05rem; color: #5E1A13; }}
.lb-hinweis b {{ font-family: var(--serif); font-size: 1.15rem; }}

/* Angaben als Liste (Detailansichten) */
.lb-angaben {{ display: grid; grid-template-columns: max-content 1fr; gap: .25rem 1.2rem; margin: .3rem 0 .6rem 0;
              padding: 0 !important; }}
.lb-angaben dt {{ color: var(--grau); margin: 0 !important; padding: 0 !important; font-weight: 400; }}
.lb-angaben dd {{ margin: 0 !important; padding: 0 !important; }}

/* Zuverlässigkeits-Balken */
.lb-meter {{ height: 10px; background: #E3DCCB; border-radius: 99px; overflow: hidden; margin: .3rem 0 .25rem 0; }}
.lb-meter i {{ display: block; height: 100%; background: var(--gruen); border-radius: 99px; }}

/* Karten (Container mit Rahmen) bekommen Karteikarten-Farbe */
div[data-testid="stVerticalBlockBorderWrapper"]:has(> div > [class*="st-key-karte_"]),
[class*="st-key-karte_"] {{ background: var(--karte); }}

/* Große, klare Buttons */
.stButton > button, .stDownloadButton > button, .stLinkButton > a, .stFormSubmitButton > button {{
    min-height: 2.9rem; font-size: 1.02rem; font-weight: 600; border-radius: 6px; }}
.stButton > button[kind="primary"]:not(:disabled), .stFormSubmitButton > button[kind="primary"]:not(:disabled) {{
    box-shadow: 0 1px 0 #1b3b32; }}
button:focus-visible, a:focus-visible, input:focus-visible {{ outline: 3px solid var(--blau) !important; outline-offset: 2px; }}

/* Eingabefelder: etwas größer, gut lesbar */
.stTextInput input, .stNumberInput input, .stTextArea textarea, .stDateInput input {{ font-size: 1.02rem; }}
label[data-testid="stWidgetLabel"] p {{ font-size: 1rem; font-weight: 600; }}

/* Seitenleiste */
section[data-testid="stSidebar"][aria-expanded="true"] {{ min-width: 300px; }}
[data-testid="stSidebarHeader"] img, img[data-testid="stSidebarLogo"], img[data-testid="stLogo"] {{
    height: 3.6rem !important; max-width: 100% !important; }}
[data-testid="stSidebarHeader"] {{ padding-top: 1.4rem; padding-bottom: 1.2rem; height: auto; }}
section[data-testid="stSidebar"] [data-testid="stSidebarNavLink"] {{ padding-top: .5rem; padding-bottom: .5rem; }}
section[data-testid="stSidebar"] [data-testid="stSidebarNavLink"] span {{ font-size: 1.04rem; }}
section[data-testid="stSidebar"] [data-testid="stNavSectionHeader"] {{ font-size: .86rem; opacity: .75; }}
section[data-testid="stSidebar"] .stButton > button {{ min-height: 2.2rem; font-size: .92rem; font-weight: 400; opacity: .8; }}

/* Erinnerungstext: normale Schrift statt Schreibmaschinen-Schrift */
div[role="dialog"] [data-testid="stCode"] pre, div[role="dialog"] [data-testid="stCode"] code {{
    font-family: var(--sans) !important; font-size: 1.04rem !important; line-height: 1.5 !important; }}

/* Tabs und Dialoge */
button[data-baseweb="tab"] p {{ font-size: 1.05rem; font-weight: 600; }}
div[role="dialog"] h2 {{ font-family: var(--serif) !important; }}

@media (prefers-reduced-motion: reduce) {{ * {{ transition: none !important; animation: none !important; }} }}
</style>
"""


def aussehen_laden() -> None:
    """Lädt das CSS. Wird einmal pro Seitenaufruf von app.py aufgerufen."""
    st.html(_CSS)


# =====================================================================
#  Datum und kleine Text-Helfer
# =====================================================================

def als_datum(wert) -> date | None:
    """Macht aus allem, was die Datenbank liefert (date, Timestamp, None/NaT), ein date."""
    if wert is None or (not isinstance(wert, (date, datetime)) and pd.isna(wert)):
        return None
    if isinstance(wert, pd.Timestamp):
        return None if pd.isna(wert) else wert.date()
    if isinstance(wert, datetime):
        return wert.date()
    return wert


def datum(wert) -> str:
    """13.11.2026"""
    d = als_datum(wert)
    return f"{d:%d.%m.%Y}" if d else "–"


def datum_lang(wert) -> str:
    """Freitag, 13. November 2026"""
    d = als_datum(wert)
    return f"{WOCHENTAGE[d.weekday()]}, {d.day}. {MONATE[d.month - 1]} {d.year}" if d else "–"


def datum_stempel(wert) -> str:
    """13. Nov. 2026 (für den Datumsstempel)"""
    d = als_datum(wert)
    return f"{d.day}. {MONATE_KURZ[d.month - 1]} {d.year}" if d else "–"


def tage(anzahl: int) -> str:
    """'1 Tag' / '5 Tage' (für Sätze wie: noch 5 Tage)."""
    return "1 Tag" if int(anzahl) == 1 else f"{int(anzahl)} Tage"


def tagen(anzahl: int) -> str:
    """'1 Tag' / '5 Tagen' (für Sätze wie: seit 5 Tagen, in 5 Tagen)."""
    return "1 Tag" if int(anzahl) == 1 else f"{int(anzahl)} Tagen"


def leer(wert) -> bool:
    """True, wenn ein Datenbankwert fehlt (None, NaN oder leerer Text)."""
    if wert is None:
        return True
    if isinstance(wert, str):
        return wert.strip() == ""
    try:
        return bool(pd.isna(wert))
    except (TypeError, ValueError):
        return False


def text(wert, ersatz: str = "–") -> str:
    """Gibt den Wert als Text zurück oder einen Strich, wenn er fehlt."""
    return ersatz if leer(wert) else str(wert)


def ganzzahl(wert, ersatz: str = "–") -> str:
    """1927.0 -> '1927' (Zahlen mit fehlenden Werten kommen als Kommazahl aus pandas)."""
    return ersatz if leer(wert) else str(int(wert))


def tageszeit_gruss() -> str:
    stunde = datetime.now().hour
    if stunde < 11:
        return "Guten Morgen"
    if stunde < 18:
        return "Guten Tag"
    return "Guten Abend"


# =====================================================================
#  Meldungen, die einen Seitenwechsel überleben
# =====================================================================

def merke_meldung(meldung: str, icon: str = ":material/check_circle:") -> None:
    """Merkt sich eine Erfolgsmeldung; sie erscheint nach dem nächsten Neuladen als Toast."""
    st.session_state.setdefault("_meldungen", []).append((meldung, icon))


def zeige_meldungen() -> None:
    """Zeigt gemerkte Meldungen an und vergisst sie wieder."""
    for meldung, icon in st.session_state.pop("_meldungen", []):
        st.toast(meldung, icon=icon)


def dialog(titel: str, breit: bool = False):
    """Wie st.dialog – lädt aber die Seite neu, wenn das Fenster mit X geschlossen wird.

    (Ältere Streamlit-Versionen kennen on_dismiss noch nicht, dann geht es ohne.)
    """
    breite = "large" if breit else "small"
    try:
        return st.dialog(titel, width=breite, on_dismiss="rerun")
    except TypeError:
        return st.dialog(titel, width=breite)


def ausleih_tabelle(df: pd.DataFrame, erste_spalte: str) -> None:
    """Zeigt eine Ausleih-Geschichte als Tabelle. erste_spalte: 'Titel' oder 'Mitglied'."""
    if df.empty:
        leerer_zustand("Noch keine Ausleihen", "Sobald etwas verliehen wurde, steht es hier.")
        return
    anzeige = pd.DataFrame({
        "Buch" if erste_spalte == "Titel" else "Wer": df[erste_spalte],
        "Ausgeliehen": [datum(d) for d in df["AusgeliehenAm"]],
        "Fällig": [datum(d) for d in df["FaelligAm"]],
        "Zurück": [datum(d) for d in df["ZurueckAm"]],
        "Status": [ausleih_status(s)[0] for s in df["Ausleihstatus"]],
        "Vermerk": [text(v, "") for v in df["Vermerk"]],
    })
    st.dataframe(anzeige, hide_index=True, width="stretch")


def csv_knopf(df: pd.DataFrame, dateiname: str, beschriftung: str = "Als Tabelle speichern (CSV)") -> None:
    """Download-Knopf: Semikolon + BOM, damit Excel Umlaute und Spalten richtig erkennt."""
    st.download_button(
        beschriftung,
        df.to_csv(index=False, sep=";").encode("utf-8-sig"),
        file_name=dateiname,
        mime="text/csv",
        icon=":material/download:",
        key=f"csv_{dateiname}",
    )


# =====================================================================
#  HTML-Bausteine
# =====================================================================

def kopf(titel: str, untertitel: str = "") -> None:
    """Seitentitel mit einem erklärenden Satz darunter."""
    zeige_meldungen()
    st.html(
        f'<div class="lb-kopf"><h1>{escape(titel)}</h1>'
        + (f"<p>{escape(untertitel)}</p>" if untertitel else "")
        + "</div>"
    )


def abschnitt(titel: str) -> None:
    """Zwischenüberschrift."""
    st.html(f'<div class="lb-abschnitt">{escape(titel)}</div>')


def badge(beschriftung: str, farbe: str = "grau") -> str:
    """HTML für ein Status-Schildchen. farbe: gruen, gelb, orange, rot, grau."""
    return f'<span class="lb-badge {farbe}">{escape(beschriftung)}</span>'


def sterne(bewertung) -> str:
    """HTML für die Sterne-Bewertung (★★★★☆). Ohne Bewertung: leer."""
    if leer(bewertung):
        return ""
    n = int(bewertung)
    return (f'<span class="lb-sterne" title="{n} von 5 Sternen">{"★" * n}'
            f'<span class="leer">{"★" * (5 - n)}</span></span>')


def stempel(oben: str, wert, farbe: str = "") -> str:
    """HTML für den Datumsstempel, z. B. 'Fällig / 13. Dez. 2026'."""
    return (f'<div class="lb-stempel-box"><div class="lb-stempel {farbe}">'
            f"<small>{escape(oben)}</small><b>{escape(datum_stempel(wert))}</b></div></div>")


def kennzahlen_leiste(eintraege: list[dict]) -> None:
    """Zeigt Kennzahlen nebeneinander. Jeder Eintrag: wert, name, zusatz, rot (optional)."""
    zellen = "".join(
        f'<div class="lb-kz{" rot" if e.get("rot") else ""}">'
        f'<div class="lb-kz-wert">{escape(str(e["wert"]))}</div>'
        f'<div class="lb-kz-name">{escape(e["name"])}</div>'
        f'<div class="lb-kz-zusatz">{escape(e.get("zusatz", ""))}</div></div>'
        for e in eintraege
    )
    st.html(f'<div class="lb-kennzahlen">{zellen}</div>')


def leerer_zustand(titel: str, hinweis: str = "") -> None:
    """Freundlicher Platzhalter, wenn es nichts anzuzeigen gibt."""
    st.html(f'<div class="lb-leer"><b>{escape(titel)}</b><span>{escape(hinweis)}</span></div>')


def angaben(paare: list[tuple[str, str]]) -> None:
    """Zeigt Bezeichnung/Wert-Paare untereinander (fehlende Werte werden ausgelassen)."""
    zeilen = "".join(
        f"<dt>{escape(name)}</dt><dd>{escape(str(wert))}</dd>"
        for name, wert in paare
        if not leer(wert) and str(wert) != "–"
    )
    st.html(f'<dl class="lb-angaben">{zeilen}</dl>')


# =====================================================================
#  Fachliche Anzeige-Helfer
# =====================================================================

def buch_status(zeile) -> tuple[str, str]:
    """Macht aus einer Katalog-Zeile (Beschriftung, Farbe) für das Status-Schildchen."""
    if zeile["Status"] == "verfügbar":
        if zeile["Aktiv"] > 1:
            return f'Verfügbar ({zeile["Verfuegbar"]} von {zeile["Aktiv"]})', "gruen"
        return "Verfügbar", "gruen"
    if zeile["Status"] == "verliehen":
        faellig = als_datum(zeile["NaechsteRueckgabe"])
        wer = text(zeile["VerliehenAn"], "jemandem")
        if faellig and faellig < date.today():
            return f"Überfällig – bei {wer}", "rot"
        return f"Verliehen an {wer} bis {faellig:%d.%m.}", "gelb"
    if zeile["Status"] == "in Reparatur":
        return "In Reparatur", "grau"
    return "Nicht mehr im Bestand", "grau"


def ausleih_status(status: str) -> tuple[str, str]:
    """Beschriftung und Farbe für den Status einer Ausleihe (aus vw_Ausleihuebersicht)."""
    return {
        "überfällig": ("Überfällig", "rot"),
        "offen": ("Unterwegs", "gelb"),
        "verspätet zurück": ("Verspätet zurück", "orange"),
        "pünktlich zurück": ("Pünktlich zurück", "gruen"),
    }.get(status, (status, "grau"))


def ueberfaellig_stufe(tage_ueberfaellig: int) -> tuple[str, str]:
    """Farbliche Abstufung: bis 14 Tage gelb, bis 30 Tage orange, danach rot."""
    if tage_ueberfaellig <= 14:
        return "gelb", "Kurz überfällig"
    if tage_ueberfaellig <= 30:
        return "orange", "Deutlich überfällig"
    return "rot", "Lange überfällig"


def zuverlaessigkeit(puenktlich: int, verspaetet: int, ueberfaellig: int) -> tuple[str, str, int | None]:
    """Bewertet, wie zuverlässig jemand zurückgibt: (Beschriftung, Farbe, Quote in %)."""
    gesamt = puenktlich + verspaetet + ueberfaellig
    if gesamt == 0:
        return "Noch keine Rückgaben", "grau", None
    quote = round(100 * puenktlich / gesamt)
    if quote >= 90:
        return "Sehr zuverlässig", "gruen", quote
    if quote >= 60:
        return "Meist pünktlich", "gelb", quote
    return "Oft verspätet", "rot", quote


def meter(prozent: int) -> str:
    """HTML für einen schmalen Fortschrittsbalken (0–100 %)."""
    return f'<div class="lb-meter"><i style="width:{max(0, min(100, int(prozent)))}%"></i></div>'


# =====================================================================
#  Erinnerungen: Text und Links
# =====================================================================

def erinnerungstext(vorname: str, titel: str, faellig_am, tage_ueberfaellig: int) -> str:
    """Fertiger Erinnerungstext – freundlich, bei langer Verspätung etwas deutlicher."""
    if tage_ueberfaellig <= 30:
        return (
            f"Hallo {vorname},\n\n"
            f"ich hoffe, „{titel}“ hat dir gefallen! Das Buch war am {datum(faellig_am)} fällig. "
            "Magst du es mir in den nächsten Tagen zurückbringen? "
            "Wenn du noch etwas Zeit brauchst, sag einfach kurz Bescheid.\n\n"
            "Liebe Grüße\nLiane"
        )
    return (
        f"Hallo {vorname},\n\n"
        f"„{titel}“ ist inzwischen seit {tage_ueberfaellig} Tagen überfällig "
        f"(Rückgabe war am {datum(faellig_am)}). Ich hätte das Buch gern zurück. "
        "Bringst du es mir bitte bis zum Wochenende vorbei oder sagst mir, wann es klappt?\n\n"
        "Danke dir und liebe Grüße\nLiane"
    )


def mailto_link(email: str, betreff: str, nachricht: str) -> str:
    """Link, der das E-Mail-Programm mit fertigem Text öffnet."""
    return f"mailto:{quote(email)}?subject={quote(betreff)}&body={quote(nachricht)}"


def whatsapp_link(telefon: str, nachricht: str) -> str | None:
    """Link zu WhatsApp mit fertigem Text. wa.me braucht die Nummer nur aus Ziffern, mit Ländervorwahl."""
    ziffern = "".join(z for z in telefon if z.isdigit())
    if telefon.strip().startswith("+"):
        pass                                  # +49 170 … -> 49170…
    elif ziffern.startswith("00"):
        ziffern = ziffern[2:]                 # 0049 … -> 49…
    elif ziffern.startswith("0"):
        ziffern = "49" + ziffern[1:]          # 0170 … -> 49170… (deutsche Nummer)
    if len(ziffern) < 8:
        return None
    return f"https://wa.me/{ziffern}?text={quote(nachricht)}"


# =====================================================================
#  Diagramme (Altair) – eine Farbe, ruhige Achsen, Werte direkt am Balken
# =====================================================================

def _ruhig(diagramm: alt.Chart) -> alt.Chart:
    """Gemeinsames Aussehen aller Diagramme."""
    return (
        diagramm.configure(background="transparent", font="Source Sans, Source Sans 3, Source Sans Pro, sans-serif")
        .configure_view(stroke=None)
        .configure_axis(labelColor=GRAU, titleColor=GRAU, labelFontSize=13, titleFontSize=13,
                        gridColor="#E3DCCB", domainColor=LINIE, tickColor=LINIE)
    )


def balken_liste(df: pd.DataFrame, name: str, wert: str, einheit: str) -> alt.Chart:
    """Waagerechte Balken, größter oben – zum Vergleichen von Mengen (z. B. Ausleihen je Buch)."""
    basis = alt.Chart(df).encode(
        y=alt.Y(f"{name}:N", sort=alt.EncodingSortField(field=wert, order="descending"), title=None,
                axis=alt.Axis(labelLimit=250, ticks=False, domain=False, labelColor=TINTE,
                              labelFontSize=14, labelPadding=8)),
        x=alt.X(f"{wert}:Q", title=None, axis=None, scale=alt.Scale(domainMin=0, nice=False)),
        tooltip=[alt.Tooltip(f"{name}:N", title=name), alt.Tooltip(f"{wert}:Q", title=einheit)],
    )
    balken = basis.mark_bar(color=GRUEN, size=18, cornerRadiusEnd=4)
    zahlen = basis.mark_text(align="left", dx=7, color=TINTE, fontSize=14).encode(text=f"{wert}:Q")
    return _ruhig((balken + zahlen).properties(height=alt.Step(34)))


def saeulen_monate(df: pd.DataFrame, wert: str, einheit: str) -> alt.Chart:
    """Säulen über die Zeit (eine Säule pro Monat)."""
    daten = df.copy()
    daten["Beschriftung"] = [f"{MONATE_KURZ[m.month - 1]} {m.year}" for m in daten["Monat"]]
    reihenfolge = list(daten["Beschriftung"])
    # Nur jeden dritten Monat beschriften, sonst wird die Achse zu voll
    zeigen = reihenfolge[::3]
    diagramm = (
        alt.Chart(daten)
        .mark_bar(color=GRUEN, cornerRadiusEnd=4, size=min(24, max(8, 560 // max(len(daten), 1))))
        .encode(
            x=alt.X("Beschriftung:N", sort=reihenfolge, title=None,
                    axis=alt.Axis(values=zeigen, labelAngle=0, ticks=False, labelPadding=8)),
            y=alt.Y(f"{wert}:Q", title=None,
                    axis=alt.Axis(tickMinStep=1, format="d", domain=False, ticks=False, labelPadding=8)),
            tooltip=[alt.Tooltip("Beschriftung:N", title="Monat"), alt.Tooltip(f"{wert}:Q", title=einheit)],
        )
        .properties(height=260)
    )
    return _ruhig(diagramm)


def zeige_diagramm(diagramm: alt.Chart) -> None:
    """Zeigt ein Altair-Diagramm in voller Breite mit unserem eigenen Aussehen."""
    try:
        st.altair_chart(diagramm, theme=None, width="stretch")
    except TypeError:  # ältere Streamlit-Versionen kennen hier nur use_container_width
        st.altair_chart(diagramm, theme=None, use_container_width=True)
