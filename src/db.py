"""Verbindung zur MySQL-Datenbank.

Hier steht NUR, wie wir uns verbinden. Alle SQL-Abfragen stehen in crud.py.
Die Zugangsdaten kommen aus .streamlit/secrets.toml (nie aus dem Code!).
"""

import streamlit as st
from sqlalchemy import URL, create_engine, text
from sqlalchemy.engine import Engine


@st.cache_resource(show_spinner=False)
def get_engine() -> Engine:
    """Baut die Engine (= Verbindungs-Fabrik) genau einmal und merkt sie sich.

    st.cache_resource sorgt dafür, dass nicht bei jedem Klick eine neue
    Verbindung aufgebaut wird.
    """
    cfg = st.secrets["mysql"]  # Abschnitt [mysql] aus secrets.toml

    # URL.create kümmert sich um Sonderzeichen im Passwort (z. B. @ oder #)
    url = URL.create(
        "mysql+pymysql",
        username=cfg["user"],
        password=cfg["password"],
        host=cfg.get("host", "localhost"),
        port=int(cfg.get("port", 3306)),
        database=cfg.get("database", "LianeBibliothek"),
        query={"charset": "utf8mb4"},  # damit Umlaute sauber ankommen
    )
    # pool_pre_ping: prüft vor jeder Nutzung, ob die Verbindung noch lebt
    return create_engine(url, pool_pre_ping=True, pool_recycle=1800)


def verbindung_pruefen() -> tuple[bool, str, str]:
    """Testet die Verbindung. Gibt (ok, problem, technisches_detail) zurück.

    problem ist ein kurzer Code, aus dem die App eine verständliche
    Hilfeseite baut: "secrets", "passwort", "server", "datenbank",
    "tabellen", "paket" oder "unbekannt".
    """
    try:
        engine = get_engine()
        with engine.connect() as conn:
            # Gibt es die Sichten? Dann ist der Import gelaufen.
            conn.execute(text("SELECT 1 FROM vw_Katalog LIMIT 1"))
        return True, "", ""
    except Exception as fehler:  # noqa: BLE001 – wir wollen hier wirklich alles abfangen
        get_engine.clear()  # kaputte Engine vergessen, damit ein neuer Versuch klappt
        detail = str(getattr(fehler, "orig", fehler))
        klein = detail.lower()
        name = type(fehler).__name__

        if name in ("FileNotFoundError", "StreamlitSecretNotFoundError", "KeyError") or "secrets" in klein:
            return False, "secrets", detail
        if "1045" in detail or "access denied" in klein:
            return False, "passwort", detail
        if "2003" in detail or "can't connect" in klein or "connection refused" in klein:
            return False, "server", detail
        if "1049" in detail or "unknown database" in klein:
            return False, "datenbank", detail
        if "1146" in detail or "doesn't exist" in klein:
            return False, "tabellen", detail
        if "cryptography" in klein or name == "ModuleNotFoundError":
            return False, "paket", detail
        return False, "unbekannt", detail
