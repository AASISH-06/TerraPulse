"""
scripts/feature_engineering.py — TerraPulse Feature Engineering Pipeline.

Calculates:
  1. Weather daily rolling metrics (7d, 30d rain, dry days, heat stress degree days)
  2. Weather monthly aggregates and baseline departures (2020-2025 empirical baseline)
  3. Market price spreads, period-over-period changes, and robust z-scores

Usage:
  $env:TERRAPULSE_DB_PASSWORD='<password>'; python scripts/feature_engineering.py
  (Falls back to data/processed/*.csv if DB credentials are not set)
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
from pathlib import Path
import warnings

import mysql.connector
import pandas as pd

# Suppress DBAPI2 warning
warnings.filterwarnings("ignore", category=UserWarning, module="pandas.io.sql")

ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from terrapulse.features.weather_features import (
    compute_daily_weather_features,
    compute_monthly_weather_features,
)
from terrapulse.features.market_features import compute_market_price_features

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%S",
)
logger = logging.getLogger(__name__)

DEFAULT_OUTPUT_DIR = ROOT / "reports" / "features"


def load_weather_data(password: str | None = None) -> pd.DataFrame:
    """Load weather data from MySQL or fallback to data/processed/weather_daily.csv."""
    if password:
        try:
            conn = mysql.connector.connect(
                host=os.getenv("TERRAPULSE_DB_HOST", "localhost"),
                port=int(os.getenv("TERRAPULSE_DB_PORT", "3306")),
                user=os.getenv("TERRAPULSE_DB_USER", "root"),
                password=password,
                database="terrapulse_db",
            )
            query = """
            SELECT
                w.district_id,
                d.canonical_name AS district_name,
                w.observation_date,
                w.t2m,
                w.t2m_min,
                w.t2m_max,
                w.precipitation_mm,
                w.relative_humidity_pct,
                w.wind_speed_ms,
                w.radiation_kwh_m2_day
            FROM weather_daily w
            JOIN districts d ON w.district_id = d.district_id
            ORDER BY w.district_id, w.observation_date
            """
            df = pd.read_sql(query, conn)
            conn.close()
            logger.info("Loaded %d daily weather records from MySQL terrapulse_db", len(df))
            return df
        except Exception as e:
            logger.warning("Could not load from MySQL (%s); falling back to processed CSV", e)

    csv_path = ROOT / "data" / "processed" / "weather_daily.csv"
    if not csv_path.exists():
        raise FileNotFoundError(f"Weather dataset not found at {csv_path}")
    df = pd.read_csv(csv_path)
    # Standardize column names if needed
    col_map = {
        "date": "observation_date",
        "T2M": "t2m",
        "T2M_MIN": "t2m_min",
        "T2M_MAX": "t2m_max",
        "PRECTOTCORR": "precipitation_mm",
        "RH2M": "relative_humidity_pct",
        "WS10M": "wind_speed_ms",
        "ALLSKY_SFC_SW_DWN": "radiation_kwh_m2_day",
    }
    df = df.rename(columns={k: v for k, v in col_map.items() if k in df.columns})
    logger.info("Loaded %d daily weather records from %s", len(df), csv_path)
    return df


def load_market_data(password: str | None = None) -> pd.DataFrame:
    """Load market prices from MySQL or fallback to data/processed/market_prices.csv."""
    if password:
        try:
            conn = mysql.connector.connect(
                host=os.getenv("TERRAPULSE_DB_HOST", "localhost"),
                port=int(os.getenv("TERRAPULSE_DB_PORT", "3306")),
                user=os.getenv("TERRAPULSE_DB_USER", "root"),
                password=password,
                database="terrapulse_db",
            )
            query = """
            SELECT
                mp.district_id,
                d.canonical_name AS district_name,
                mp.market_name,
                mp.observation_date,
                mp.commodity,
                mp.variety,
                mp.min_price,
                mp.modal_price,
                mp.max_price,
                mp.arrivals_qt,
                mp.price_unit,
                mp.aggregation_period
            FROM market_prices mp
            JOIN districts d ON mp.district_id = d.district_id
            ORDER BY mp.market_name, mp.commodity, mp.variety, mp.observation_date
            """
            df = pd.read_sql(query, conn)
            conn.close()
            logger.info("Loaded %d market price records from MySQL terrapulse_db", len(df))
            return df
        except Exception as e:
            logger.warning("Could not load from MySQL (%s); falling back to processed CSV", e)

    csv_path = ROOT / "data" / "processed" / "market_prices.csv"
    if not csv_path.exists():
        raise FileNotFoundError(f"Market prices dataset not found at {csv_path}")
    df = pd.read_csv(csv_path)
    if "date" in df.columns and "observation_date" not in df.columns:
        df = df.rename(columns={"date": "observation_date"})
    logger.info("Loaded %d market price records from %s", len(df), csv_path)
    return df


def run_feature_engineering(output_dir: Path = DEFAULT_OUTPUT_DIR, password: str | None = None) -> dict[str, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    results = {}

    # 1. Weather features
    weather_raw = load_weather_data(password)
    logger.info("Computing daily weather rolling metrics...")
    weather_daily_feat = compute_daily_weather_features(weather_raw)
    daily_path = output_dir / "weather_daily_features.csv"
    weather_daily_feat.to_csv(daily_path, index=False)
    results["weather_daily"] = daily_path
    logger.info("Saved %d daily weather feature rows to %s", len(weather_daily_feat), daily_path)

    logger.info("Computing monthly weather aggregates and 2020-2025 baseline departures...")
    weather_monthly_feat = compute_monthly_weather_features(weather_daily_feat)
    monthly_path = output_dir / "weather_monthly_features.csv"
    weather_monthly_feat.to_csv(monthly_path, index=False)
    results["weather_monthly"] = monthly_path
    logger.info("Saved %d monthly weather feature rows to %s", len(weather_monthly_feat), monthly_path)

    # 2. Market price features
    market_raw = load_market_data(password)
    logger.info("Computing market price spreads, period changes, and robust z-scores...")
    market_feat = compute_market_price_features(market_raw)
    market_path = output_dir / "market_price_features.csv"
    market_feat.to_csv(market_path, index=False)
    results["market_prices"] = market_path
    logger.info("Saved %d market price feature rows to %s", len(market_feat), market_path)

    # Log summary statistics
    print("\n=== Feature Engineering Summary ===")
    print(f"Weather Daily Rows       : {len(weather_daily_feat):,}")
    print(f"Weather Monthly Rows     : {len(weather_monthly_feat):,}")
    print(f"Market Price Feature Rows: {len(market_feat):,}")
    print("\nRainfall Category Distribution (Monthly):")
    print(weather_monthly_feat["rain_category"].value_counts().to_string())
    print("\nHeat Stress Days (Total across 10 districts, 2020-2025):")
    print(f"Days with T2M_MAX >= 38.0°C: {weather_daily_feat['is_heat_stress_day'].sum():,}")

    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="TerraPulse feature engineering pipeline")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    args = parser.parse_args()

    pwd = os.getenv("TERRAPULSE_DB_PASSWORD")
    run_feature_engineering(output_dir=args.output_dir, password=pwd)


if __name__ == "__main__":
    main()
