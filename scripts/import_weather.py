
import os
from pathlib import Path

import pandas as pd
import mysql.connector
from mysql.connector import Error

# Project paths
ROOT = Path(__file__).resolve().parent.parent
CSV_PATH = ROOT / "data" / "processed" / "weather_daily.csv"

# Set these environment variables in PowerShell before running.
DB_CONFIG = {
    "host": os.getenv("TERRAPULSE_DB_HOST", "localhost"),
    "port": int(os.getenv("TERRAPULSE_DB_PORT", "3306")),
    "user": os.getenv("TERRAPULSE_DB_USER", "root"),
    "password": os.getenv("TERRAPULSE_DB_PASSWORD", ""),
    "database": "terrapulse_db",
}

def main():
    if not CSV_PATH.exists():
        raise FileNotFoundError(f"CSV not found: {CSV_PATH}")

    df = pd.read_csv(CSV_PATH)
    required = [
        "district_id", "date", "source_id", "data_type",
        "latitude_queried", "longitude_queried",
        "T2M", "T2M_MAX", "T2M_MIN", "PRECTOTCORR",
        "RH2M", "WS10M", "_raw_ALLSKY_SFC_SW_DWN",
        "ALLSKY_SFC_SW_DWN", "source_file", "retrieved_at_utc",
    ]
    missing = sorted(set(required) - set(df.columns))
    if missing:
        raise ValueError(f"CSV is missing required columns: {missing}")

    # Validate reference IDs before attempting the import.
    conn = mysql.connector.connect(**DB_CONFIG)
    cursor = conn.cursor()

    try:
        cursor.execute("SELECT district_id FROM districts")
        district_ids = {row[0] for row in cursor.fetchall()}
        cursor.execute("SELECT source_id FROM data_sources")
        source_ids = {row[0] for row in cursor.fetchall()}

        unknown_districts = sorted(set(df["district_id"].dropna()) - district_ids)
        unknown_sources = sorted(set(df["source_id"].dropna()) - source_ids)

        if unknown_districts or unknown_sources:
            raise ValueError(
                f"Unknown district IDs: {unknown_districts}; "
                f"unknown source IDs: {unknown_sources}"
            )

        # Convert dates and missing values without changing the CSV.
        df["date"] = pd.to_datetime(df["date"], errors="raise").dt.date
        df["retrieved_at_utc"] = pd.to_datetime(
            df["retrieved_at_utc"], utc=True, errors="raise"
        ).dt.tz_localize(None)

        # Ensure one record per district/date, matching the table key.
        duplicate_mask = df.duplicated(
            subset=["district_id", "date"], keep=False
        )
        if duplicate_mask.any():
            raise ValueError(
                f"CSV contains {int(duplicate_mask.sum())} rows participating "
                "in duplicate district/date keys. Resolve and document them "
                "before import; no rows have been inserted."
            )

        rows = []
        for r in df.to_dict(orient="records"):
            rows.append((
                r["district_id"], r["date"], r["source_id"], r["data_type"],
                r["latitude_queried"], r["longitude_queried"],
                r["T2M"], r["T2M_MAX"], r["T2M_MIN"], r["PRECTOTCORR"],
                r["RH2M"], r["WS10M"], r["_raw_ALLSKY_SFC_SW_DWN"],
                r["ALLSKY_SFC_SW_DWN"], r["source_file"],
                r["retrieved_at_utc"],
            ))

        insert_sql = """
            INSERT INTO weather_daily (
                district_id, observation_date, source_id, data_type,
                latitude_queried, longitude_queried, t2m, t2m_max,
                t2m_min, precipitation_mm, relative_humidity_pct,
                wind_speed_ms, radiation_raw_mj_m2_day,
                radiation_kwh_m2_day, source_file, retrieved_at_utc
            ) VALUES (
                %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                %s, %s, %s, %s
            )
        """

        try:
            cursor.executemany(insert_sql, rows)
            conn.commit()
        except Exception:
            conn.rollback()
            raise

        cursor.execute("SELECT COUNT(*) FROM weather_daily")
        db_count = cursor.fetchone()[0]

        print(f"CSV rows validated: {len(df)}")
        print(f"Rows submitted: {len(rows)}")
        print(f"Database weather rows after import: {db_count}")

        if db_count != len(rows):
            raise RuntimeError(
                "Database row count does not match CSV row count. "
                "Investigate before continuing."
            )

        print("Weather import completed successfully.")

    finally:
        cursor.close()
        conn.close()


if __name__ == "__main__":
    main()
