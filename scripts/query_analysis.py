"""
scripts/query_analysis.py — TerraPulse Phase 1: Analytical queries.

Produces three reports from the live database:
  1. Yield trends  — season-wise yield per commodity per district (2020-23)
  2. Weather-crop join — district-year joined view ready for correlation
  3. Price seasonality — monthly min/modal/max summary per commodity

Usage:
    python scripts/query_analysis.py [--output-dir reports/analysis]

Reads DB credentials from environment variables:
    TERRAPULSE_DB_HOST    (default: localhost)
    TERRAPULSE_DB_PORT    (default: 3306)
    TERRAPULSE_DB_USER    (default: root)
    TERRAPULSE_DB_PASSWORD
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
from getpass import getpass
from pathlib import Path

import mysql.connector
import pandas as pd
import warnings

# Suppress pandas warning regarding DBAPI2 connections (project standard is mysql-connector)
warnings.filterwarnings("ignore", category=UserWarning, module="pandas.io.sql")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%S",
)
logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = ROOT / "reports" / "analysis"


def get_connection(password: str) -> mysql.connector.MySQLConnection:
    return mysql.connector.connect(
        host=os.getenv("TERRAPULSE_DB_HOST", "localhost"),
        port=int(os.getenv("TERRAPULSE_DB_PORT", "3306")),
        user=os.getenv("TERRAPULSE_DB_USER", "root"),
        password=password,
        database="terrapulse_db",
    )


# ---------------------------------------------------------------------------
# Query 1: Yield trends per commodity per district
# ---------------------------------------------------------------------------

YIELD_TREND_SQL = """
SELECT
    d.canonical_name                      AS district,
    cp.commodity,
    cp.fiscal_year,
    cp.season,
    cp.area_ha,
    cp.production_value                   AS production,
    cp.production_unit,
    cp.yield_kg_per_ha
FROM crop_production cp
JOIN districts d ON cp.district_id = d.district_id
WHERE cp.yield_kg_per_ha IS NOT NULL
ORDER BY cp.commodity, d.canonical_name, cp.fiscal_year, cp.season
"""


def query_yield_trends(conn) -> pd.DataFrame:
    df = pd.read_sql(YIELD_TREND_SQL, conn)
    logger.info("Yield trends: %d records across %d commodity/district combinations",
                len(df), df.groupby(["commodity", "district"]).ngroups)
    return df


# ---------------------------------------------------------------------------
# Query 2: Weather-crop annual join (district × fiscal year)
# ---------------------------------------------------------------------------

WEATHER_CROP_JOIN_SQL = """
WITH tagged_weather AS (
    SELECT
        w.district_id,
        w.observation_date,
        w.t2m,
        w.t2m_min,
        w.t2m_max,
        w.precipitation_mm,
        w.relative_humidity_pct,
        w.wind_speed_ms,
        w.radiation_kwh_m2_day,
        -- Kharif: June 1 to November 30 (Southwest Monsoon)
        -- Rabi: November 1 to March 31 of following calendar year (Northeast Monsoon & Winter)
        CASE
            WHEN MONTH(w.observation_date) BETWEEN 6 AND 11 THEN 'Kharif'
            WHEN MONTH(w.observation_date) IN (11, 12, 1, 2, 3) THEN 'Rabi'
            ELSE NULL
        END AS season,
        -- Agricultural year begins June 1:
        CASE
            WHEN MONTH(w.observation_date) >= 6 THEN YEAR(w.observation_date)
            ELSE YEAR(w.observation_date) - 1
        END AS agri_year_start
    FROM weather_daily w
),
season_weather AS (
    -- Pre-aggregated seasonal weather per district to prevent Cartesian multiplication
    SELECT
        district_id,
        CONCAT(agri_year_start, '-', LPAD((agri_year_start + 1) % 100, 2, '0')) AS fiscal_year,
        season,
        ROUND(AVG(t2m), 3)                   AS season_avg_t2m,
        ROUND(MIN(t2m_min), 2)               AS season_min_t2m,
        ROUND(MAX(t2m_max), 2)               AS season_max_t2m,
        ROUND(SUM(precipitation_mm), 1)      AS season_total_rain_mm,
        ROUND(AVG(relative_humidity_pct), 2) AS season_avg_rh,
        ROUND(AVG(wind_speed_ms), 3)         AS season_avg_ws,
        ROUND(AVG(radiation_kwh_m2_day), 4)  AS season_avg_radiation,
        COUNT(*)                             AS season_days
    FROM tagged_weather
    WHERE season IS NOT NULL
      AND agri_year_start >= 2020 AND agri_year_start <= 2024
    GROUP BY district_id, agri_year_start, season
),
annual_weather AS (
    -- Pre-aggregated full agricultural year (June 1 - May 31)
    SELECT
        district_id,
        CONCAT(agri_year_start, '-', LPAD((agri_year_start + 1) % 100, 2, '0')) AS fiscal_year,
        ROUND(AVG(t2m), 3)                   AS annual_avg_t2m,
        ROUND(SUM(precipitation_mm), 1)      AS annual_total_rain_mm
    FROM tagged_weather
    WHERE agri_year_start >= 2020 AND agri_year_start <= 2024
    GROUP BY district_id, agri_year_start
)
SELECT
    d.canonical_name                         AS district,
    cp.fiscal_year,
    cp.season,
    cp.commodity,
    cp.area_ha,
    cp.production_value                      AS production,
    cp.production_unit,
    cp.yield_kg_per_ha,
    sw.season_avg_t2m,
    sw.season_min_t2m,
    sw.season_max_t2m,
    sw.season_total_rain_mm,
    sw.season_avg_rh,
    sw.season_avg_ws,
    sw.season_avg_radiation,
    sw.season_days,
    aw.annual_avg_t2m,
    aw.annual_total_rain_mm
FROM crop_production cp
JOIN districts d ON cp.district_id = d.district_id
LEFT JOIN season_weather sw
    ON cp.district_id = sw.district_id
    AND cp.fiscal_year = sw.fiscal_year
    AND cp.season = sw.season
LEFT JOIN annual_weather aw
    ON cp.district_id = aw.district_id
    AND cp.fiscal_year = aw.fiscal_year
WHERE cp.yield_kg_per_ha IS NOT NULL
ORDER BY cp.commodity, d.canonical_name, cp.fiscal_year, cp.season;
"""


def query_weather_crop_join(conn) -> pd.DataFrame:
    df = pd.read_sql(WEATHER_CROP_JOIN_SQL, conn)
    logger.info(
        "Weather-crop join: %d rows — pre-aggregated seasonal alignment complete", len(df)
    )
    return df


# ---------------------------------------------------------------------------
# Query 3: Price seasonality by commodity
# ---------------------------------------------------------------------------

PRICE_SEASONALITY_SQL = """
SELECT
    mp.commodity,
    mp.variety,
    mp.market_name,
    d.canonical_name                     AS district,
    mp.price_unit,
    mp.aggregation_period,
    YEAR(mp.observation_date)            AS price_year,
    MONTH(mp.observation_date)           AS price_month,
    MONTHNAME(mp.observation_date)       AS month_name,
    ROUND(AVG(mp.min_price), 2)          AS avg_min_price,
    ROUND(AVG(mp.modal_price), 2)        AS avg_modal_price,
    ROUND(AVG(mp.max_price), 2)          AS avg_max_price,
    ROUND(MIN(mp.modal_price), 2)        AS min_modal_price,
    ROUND(MAX(mp.modal_price), 2)        AS max_modal_price,
    ROUND(AVG(mp.arrivals_qt), 1)        AS avg_arrivals_qt,
    COUNT(*)                             AS n_records
FROM market_prices mp
JOIN districts d ON mp.district_id = d.district_id
GROUP BY
    mp.commodity, mp.variety, mp.market_name, d.canonical_name,
    mp.price_unit, mp.aggregation_period,
    YEAR(mp.observation_date), MONTH(mp.observation_date),
    MONTHNAME(mp.observation_date)
ORDER BY mp.commodity, mp.market_name, price_year, price_month
"""


def query_price_seasonality(conn) -> pd.DataFrame:
    df = pd.read_sql(PRICE_SEASONALITY_SQL, conn)
    logger.info(
        "Price seasonality: %d month-commodity rows across %d markets",
        len(df), df["market_name"].nunique(),
    )
    return df


# ---------------------------------------------------------------------------
# Query 4: Coverage summary (how many districts have all three domains)
# ---------------------------------------------------------------------------

COVERAGE_SQL = """
SELECT
    d.canonical_name                                                   AS district,
    d.region,
    MAX(CASE WHEN w.district_id IS NOT NULL THEN 1 ELSE 0 END)        AS has_weather,
    COALESCE(MAX(CASE WHEN w.district_id IS NOT NULL
                      THEN w.n_weather END), 0)                        AS weather_rows,
    MAX(CASE WHEN cp.district_id IS NOT NULL THEN 1 ELSE 0 END)       AS has_crop,
    COALESCE(MAX(CASE WHEN cp.district_id IS NOT NULL
                      THEN cp.n_crop END), 0)                          AS crop_rows,
    MAX(CASE WHEN mp.district_id IS NOT NULL THEN 1 ELSE 0 END)       AS has_prices,
    COALESCE(MAX(CASE WHEN mp.district_id IS NOT NULL
                      THEN mp.n_prices END), 0)                        AS price_rows
FROM districts d
LEFT JOIN (SELECT district_id, COUNT(*) AS n_weather FROM weather_daily
           GROUP BY district_id) w ON d.district_id = w.district_id
LEFT JOIN (SELECT district_id, COUNT(*) AS n_crop FROM crop_production
           GROUP BY district_id) cp ON d.district_id = cp.district_id
LEFT JOIN (SELECT district_id, COUNT(*) AS n_prices FROM market_prices
           GROUP BY district_id) mp ON d.district_id = mp.district_id
WHERE d.in_scope = 1
GROUP BY d.district_id, d.canonical_name, d.region
ORDER BY d.canonical_name
"""


def query_coverage(conn) -> pd.DataFrame:
    df = pd.read_sql(COVERAGE_SQL, conn)
    logger.info("Coverage summary: %d in-scope districts", len(df))
    return df


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def save(df: pd.DataFrame, out_dir: Path, name: str) -> None:
    path = out_dir / f"{name}.csv"
    df.to_csv(path, index=False)
    logger.info("Saved %s (%d rows) -> %s", name, len(df), path)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="TerraPulse analytical queries")
    parser.add_argument(
        "--output-dir", type=Path, default=DEFAULT_OUTPUT,
        help="Directory to write CSV reports (default: reports/analysis/)",
    )
    args = parser.parse_args(argv)

    args.output_dir.mkdir(parents=True, exist_ok=True)

    pwd = os.getenv("TERRAPULSE_DB_PASSWORD", "")
    if not pwd:
        pwd = getpass("MySQL password: ")

    conn = get_connection(pwd)
    logger.info("Connected to terrapulse_db")

    try:
        yield_df = query_yield_trends(conn)
        save(yield_df, args.output_dir, "yield_trends")

        join_df = query_weather_crop_join(conn)
        save(join_df, args.output_dir, "weather_crop_join")

        price_df = query_price_seasonality(conn)
        save(price_df, args.output_dir, "price_seasonality")

        coverage_df = query_coverage(conn)
        save(coverage_df, args.output_dir, "district_coverage")

        # Print coverage summary to stdout
        print("\n--- District Coverage Summary ---")
        print(coverage_df.to_string(index=False))

        # Print yield range summary
        print("\n--- Yield Range by Commodity (kg/ha) ---")
        yt = yield_df.groupby("commodity")["yield_kg_per_ha"].agg(
            ["min", "mean", "max", "count"]
        ).round(0)
        print(yt.to_string())

        # Print price range summary
        print("\n--- Modal Price Range by Commodity (Rs/quintal) ---")
        pt = price_df.groupby("commodity")["avg_modal_price"].agg(
            ["min", "mean", "max"]
        ).round(0)
        print(pt.to_string())

    finally:
        conn.close()
        logger.info("Done. Reports written to: %s", args.output_dir)


if __name__ == "__main__":
    main()
