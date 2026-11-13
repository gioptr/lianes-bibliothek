"""Lädt jede Seite der App einmal mit Streamlits Test-Werkzeug (AppTest).

Geprüft wird: Die Seite läuft ohne Absturz durch und zeigt keine Fehlermeldung.
Dieser Test liest nur – er verändert keine Daten.

Start im Projektordner:   python tests/test_app.py
"""

import sys
from pathlib import Path

PROJEKT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJEKT))

from streamlit.testing.v1 import AppTest  # noqa: E402

from src import ui  # noqa: E402

fehler = 0
for name, pfad in ui.SEITEN.items():
    at = AppTest.from_file(str(PROJEKT / "app.py"), default_timeout=30).run()
    if name != "start":
        at.switch_page(pfad).run()
    probleme = [str(e.value) for e in at.exception] + [e.value for e in at.error]
    if probleme:
        fehler += 1
        print(f"  ✘ {name}: {probleme}")
    else:
        print(f"  ✔ {name}: {len(at.button)} Knöpfe, {len(at.selectbox)} Auswahllisten, keine Fehler")

print("\nAlle Seiten laden fehlerfrei ✅" if not fehler else f"\n{fehler} Seite(n) mit Fehlern ❌")
sys.exit(1 if fehler else 0)
