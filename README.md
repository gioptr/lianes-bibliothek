# 📚 Lianes Bibliothek

**Eine Web-App, mit der eine nicht technikaffine Privatperson ihre Bücher verleiht, zurücknimmt und an Überfälliges erinnert.**
Gebaut mit Python & Streamlit auf einer MySQL-Datenbank. Projekt aus der Weiterbildung *Data Analytics & AI* an der WBS Coding School (Nov. 2026).

![Python](https://img.shields.io/badge/Python-3776AB?style=flat-square&logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-FF4B4B?style=flat-square&logo=streamlit&logoColor=white)
![MySQL](https://img.shields.io/badge/MySQL_8-4479A1?style=flat-square&logo=mysql&logoColor=white)
![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-D71F00?style=flat-square)

![Startseite der App](screenshots/v1_start.png)

## 🎯 Die Aufgabe

Liane verleiht ständig Bücher und verliert den Überblick, wer was hat. Ziel war keine Datenbank-Maske, sondern etwas, das sich wie eine fertige App anfühlt: wenige große Knöpfe, keine IDs, keine Fehlermeldungen in Technik-Sprache.

## ✨ Was die App kann

| Seite | Funktion |
|---|---|
| **Start** | Begrüßung, Kennzahlen (Bücher, Exemplare, verliehen, überfällig), Warnung bei Überfälligem, „Buch des Tages“ |
| **Verleihen** | Buch und Person wählen, Leihdauer per Klick, Leihzettel mit Fälligkeits-Stempel; Warnung, wenn die Person noch etwas Überfälliges hat |
| **Rückgabe & Verlängern** | Rückgabe mit Zustand und Notiz, max. 2 Verlängerungen mit verständlicher Meldung |
| **Überfällig** | Farbige Dringlichkeit, fertiger Erinnerungstext mit Knöpfen für E-Mail und WhatsApp |
| **Katalog** | Suche nach Titel und Autor:in, Filter, Buch-Details mit Exemplaren, Bewertung und Ausleih-Geschichte |
| **Bücher verwalten** | Bücher und Exemplare anlegen/bearbeiten, ISBN-Prüfung über die Prüfziffer |
| **Mitglieder** | Anlegen, bearbeiten, deaktivieren (statt löschen), Pünktlichkeits-Profil |
| **Statistiken** | Meistverliehene Bücher, Ausleihen pro Monat, Genres, Pünktlichkeit |

<p>
  <img src="screenshots/v1_katalog.png" width="49%" alt="Katalog">
  <img src="screenshots/v1_rueckgabe.png" width="49%" alt="Rückgabe">
</p>

## 🛠️ Technische Highlights

- **Saubere Architektur:** Oberfläche (`seiten/`, `src/ui.py`) und Datenzugriff (`src/crud.py`, rund 50 Funktionen) sind strikt getrennt.
- **Sicher gegen SQL-Injection:** Alle Eingaben gehen als gebundene Parameter an die Datenbank.
- **Transaktionen:** Rückgabe, Neuaufnahme usw. laufen als Transaktion. Entweder klappt alles oder nichts.
- **Datenbank-Regeln verständlich gemacht:** CHECK-Constraints, UNIQUE-Index gegen Doppelverleih und Fremdschlüssel werden in der App als klare Sätze erklärt.
- **Zwei zusätzliche Trigger** als Sicherheitsnetz (`sql/02_erweiterungen.sql`).
- **Eigenes Design:** eigene Farben, Logo und Überschriften-Schrift, Navigation mit `st.navigation`.
- **Automatische Tests:** Seiten-Ladetest und CRUD-Tests gegen die echte Datenbank.
- **Zugangsdaten** nur über `st.secrets`, nie im Code.

## 👤 Mein Beitrag

Komplett selbst umgesetzt: Datenbank-Design in MySQL (8 Tabellen in 3NF, 4 Views, Constraints, Trigger), die Datenzugriffs-Schicht, alle 8 Seiten der App, Design, und Tests.

## 🚀 Lokal starten

```bash
conda env update -f environment.yml      # einmalig: Pakete installieren/aktualisieren
conda activate lianes-lib-env
streamlit run app.py                     # App starten -> http://localhost:8501
```

Vorher einmalig:

1. In der MySQL Workbench `sql/liane_bibliothek.sql` ausführen, danach `sql/02_erweiterungen.sql`.
2. `.streamlit/secrets.toml.example` kopieren, die Kopie `secrets.toml` nennen und das MySQL-Passwort eintragen.

Wichtig: Es muss **MySQL 8** sein (nicht MariaDB), weil die Datenbank berechnete Spalten und CHECK-Regeln nutzt.

## 🗂️ Projektstruktur

```
app.py                        Einstieg: Aussehen, Verbindungsprüfung, Navigation
src/db.py                     Verbindung zur Datenbank (Zugangsdaten aus st.secrets)
src/crud.py                   ALLE SQL-Funktionen (Create, Read, Update, Delete) + Fehlermeldungen
src/ui.py                     Bausteine der Oberfläche: Farben, Stempel, Schildchen, Diagramme
seiten/start.py               Startseite mit Kennzahlen, Überfälligen, „bald fällig“
seiten/verleihen.py           Buch verleihen
seiten/rueckgabe.py           Rückgabe und Verlängerung
seiten/ueberfaellig.py        Überfällige Bücher und Erinnerungen
seiten/katalog.py             Suche, Filter, Buch-Details, Bewertung
seiten/buecher.py             Buch aufnehmen, bearbeiten, Exemplare pflegen, aussortieren
seiten/mitglieder.py          Mitglieder anlegen, bearbeiten, deaktivieren
seiten/statistik.py           Auswertungen und Diagramme
sql/liane_bibliothek.sql      Datenbank: Tabellen, Views, Testdaten
sql/02_erweiterungen.sql      Zwei Trigger als zusätzliches Sicherheitsnetz
.streamlit/config.toml        Farben und Einstellungen der App
.streamlit/secrets.toml       Zugangsdaten (liegt NICHT im Git)
static/                       Logo und Überschriften-Schrift
tests/                        Automatische Tests (CRUD gegen die echte Datenbank, Seiten-Ladetest)
notebooks/                    Verbindungstest und erste Diagramme
```

Der Ordner heißt bewusst `seiten/` und nicht `pages/`: Einen Ordner namens `pages/` erkennt Streamlit
automatisch als eigene Navigation. Das kam sich in Tests mit der eigenen Navigation (`st.navigation` in `app.py`)
in die Quere.

## Auswertung „Ausleihen pro Monat“

Ein eigenständiges Skript erzeugt das Diagramm auch ohne App:

```bash
conda activate lianes-lib-env
python src/ausleihen_pro_monat.py     # fragt das MySQL-Passwort ab, speichert reports/ausleihen_pro_monat.png
```

Dieselbe Auswertung gibt es jetzt auch interaktiv in der App unter „Statistiken“.

## Tests

```bash
python tests/test_app.py      # lädt jede Seite einmal, verändert nichts
python tests/test_crud.py     # testet alle Datenbank-Funktionen – VERÄNDERT DATEN, danach SQL neu importieren
```

## Hinweise

- Zugangsdaten stehen nur in `.streamlit/secrets.toml`. Die Datei ist in `.gitignore` eingetragen.
- Alle Personen, Adressen und ISBNs in den Testdaten sind erfunden.
- Die Schrift „Fraunces“ (Ordner `static/`) steht unter der SIL Open Font License.
