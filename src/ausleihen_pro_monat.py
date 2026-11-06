from getpass import getpass
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd
from sqlalchemy import URL, create_engine
from sqlalchemy.engine import Engine


PROJECT_ROOT = Path(__file__).resolve().parents[1]
OUTPUT_FILE = PROJECT_ROOT / "reports" / "ausleihen_pro_monat.png"
QUERY = """
SELECT
    DATE_FORMAT(AusgeliehenAm, '%Y-%m-01') AS Monat,
    COUNT(*) AS Anzahl
FROM Ausleihe
GROUP BY DATE_FORMAT(AusgeliehenAm, '%Y-%m-01')
ORDER BY Monat
"""


def load_monthly_loans(engine: Engine) -> pd.DataFrame:
    with engine.connect() as connection:
        return pd.read_sql_query(QUERY, connection)


def save_chart(monthly_loans: pd.DataFrame, output_file: Path) -> None:
    if monthly_loans.empty:
        raise ValueError("Die Datenbank enthält noch keine Ausleihen.")

    monthly_loans["Monat"] = pd.to_datetime(monthly_loans["Monat"])
    labels = monthly_loans["Monat"].dt.strftime("%Y-%m")

    figure, axis = plt.subplots(figsize=(10, 5))
    axis.bar(labels, monthly_loans["Anzahl"], color="#4472C4")
    axis.set_title("Ausleihen pro Monat")
    axis.set_xlabel("Monat")
    axis.set_ylabel("Anzahl der Ausleihen")
    axis.tick_params(axis="x", labelrotation=45)
    figure.tight_layout()

    output_file.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(output_file, dpi=150)
    plt.close(figure)


def main() -> None:
    password = getpass("MySQL-Passwort für root: ")
    engine = create_engine(
        URL.create(
            "mysql+pymysql",
            username="root",
            password=password,
            host="localhost",
            port=3306,
            database="LianeBibliothek",
        )
    )
    try:
        monthly_loans = load_monthly_loans(engine)
    finally:
        engine.dispose()

    save_chart(monthly_loans, OUTPUT_FILE)
    print(f"Diagramm gespeichert: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
