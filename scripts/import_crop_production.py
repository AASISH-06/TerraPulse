
import os
from pathlib import Path

import pandas as pd
import mysql.connector

ROOT = Path(__file__).resolve().parent.parent
CSV_PATH = ROOT / "data" / "processed" / "crop_production.csv"

DB_CONFIG = {
    "host": os.getenv("TERRAPULSE_DB_HOST", "localhost"),
    "port": int(os.getenv("TERRAPULSE_DB_PORT", "3306")),
    "user": os.getenv("TERRAPULSE_DB_USER", "root"),
    "password": os.getenv("TERRAPULSE_DB_PASSWORD", ""),
    "database": "terrapulse_db",
}

def main():
    df = pd.read_csv(CSV_PATH)

    required = [
        "district_id", "fiscal_year", "season", "commodity",
        "area_ha", "production_mt", "yield_kg_per_ha",
        "source_id", "source_file", "retrieved_at_utc",
        "_raw_production_unit",
    ]

    missing = sorted(set(required) - set(df.columns))
    if missing:
        raise ValueError(f"Missing required CSV columns: {missing}")

    if df.duplicated(
        ["district_id", "fiscal_year", "season", "commodity"]
    ).any():
        raise ValueError(
            "Duplicate crop keys detected. Resolve them before importing."
        )

    conn = mysql.connector.connect(**DB_CONFIG)
    cursor = conn.cursor()

    try:
        cursor.execute("SELECT district_id FROM districts")
        valid_districts = {r[0] for r in cursor.fetchall()}

        cursor.execute("SELECT source_id FROM data_sources")
        valid_sources = {r[0] for r in cursor.fetchall()}

        if not set(df["district_id"].dropna()).issubset(valid_districts):
            raise ValueError("CSV contains unknown district IDs.")

        if not set(df["source_id"].dropna()).issubset(valid_sources):
            raise ValueError("CSV contains unknown source IDs.")

        df["retrieved_at_utc"] = pd.to_datetime(
            df["retrieved_at_utc"], utc=True, errors="raise"
        ).dt.tz_localize(None)

        rows = []
        for r in df.to_dict(orient="records"):
            unit = r["_raw_production_unit"]

            rows.append((
                r["district_id"],
                r["fiscal_year"],
                r["season"],
                r["commodity"],
                r["area_ha"],
                r["production_mt"],
                unit,
                r["yield_kg_per_ha"],
                r["source_id"],
                r["source_file"],
                r["retrieved_at_utc"],
            ))

        sql = """
            INSERT INTO crop_production (
                district_id, fiscal_year, season, commodity,
                area_ha, production_value, production_unit,
                yield_kg_per_ha, source_id, source_file,
                retrieved_at_utc
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """

        cursor.executemany(sql, rows)
        conn.commit()

        cursor.execute("SELECT COUNT(*) FROM crop_production")
        total = cursor.fetchone()[0]

        print(f"CSV records: {len(df)}")
        print(f"Database records: {total}")
        print("Crop production import successful.")

    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()
        conn.close()

if __name__ == "__main__":
    main()
