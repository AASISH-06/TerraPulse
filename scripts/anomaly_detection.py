"""
scripts/anomaly_detection.py — TerraPulse Anomaly Detection Pipeline.

Detects:
  1. Weather anomalies: Rainfall deficit, rainfall excess, severe heat stress, prolonged dry spells
  2. Market anomalies: Price spikes, price crashes, sharp arrival drops

Usage:
  python scripts/anomaly_detection.py [--features-dir reports/features] [--output-dir reports/anomalies]
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from terrapulse.anomalies.detector import (
    detect_weather_anomalies,
    detect_market_anomalies,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%S",
)
logger = logging.getLogger(__name__)

DEFAULT_FEATURES_DIR = ROOT / "reports" / "features"
DEFAULT_OUTPUT_DIR = ROOT / "reports" / "anomalies"


def run_anomaly_detection(
    features_dir: Path = DEFAULT_FEATURES_DIR,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
) -> dict[str, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    results = {}

    monthly_path = features_dir / "weather_monthly_features.csv"
    daily_path = features_dir / "weather_daily_features.csv"
    market_path = features_dir / "market_price_features.csv"

    if not monthly_path.exists() or not market_path.exists():
        logger.info("Feature files missing; running feature engineering first...")
        from scripts.feature_engineering import run_feature_engineering
        run_feature_engineering(output_dir=features_dir)

    # 1. Weather anomalies
    monthly_df = pd.read_csv(monthly_path)
    daily_df = pd.read_csv(daily_path) if daily_path.exists() else None
    if daily_df is not None:
        daily_df["observation_date"] = pd.to_datetime(daily_df["observation_date"])

    logger.info("Running explainable weather anomaly detection...")
    weather_anom_df = detect_weather_anomalies(monthly_df=monthly_df, daily_df=daily_df)
    w_out = output_dir / "weather_anomalies.csv"
    weather_anom_df.to_csv(w_out, index=False)
    results["weather_anomalies"] = w_out
    logger.info("Detected %d weather anomalies -> %s", len(weather_anom_df), w_out)

    # 2. Market anomalies
    market_df = pd.read_csv(market_path)
    logger.info("Running explainable market anomaly detection...")
    market_anom_df = detect_market_anomalies(market_df=market_df)
    m_out = output_dir / "market_anomalies.csv"
    market_anom_df.to_csv(m_out, index=False)
    results["market_anomalies"] = m_out
    logger.info("Detected %d market anomalies -> %s", len(market_anom_df), m_out)

    # 3. Combined anomalies
    all_anom_df = pd.concat([weather_anom_df, market_anom_df], ignore_index=True)
    all_out = output_dir / "all_anomalies.csv"
    all_anom_df.to_csv(all_out, index=False)
    results["all_anomalies"] = all_out
    logger.info("Saved combined anomalies (%d rows) -> %s", len(all_anom_df), all_out)

    # Summary report
    print("\n=== Anomaly Detection Summary ===")
    print(f"Total Weather Anomalies: {len(weather_anom_df)}")
    print(f"Total Market Anomalies : {len(market_anom_df)}")
    print(f"Total Combined         : {len(all_anom_df)}")
    print("\nAnomalies by Type:")
    print(all_anom_df["anomaly_type"].value_counts().to_string())
    print("\nAnomalies by Severity:")
    print(all_anom_df["severity"].value_counts().to_string())
    print("\nSample Detected Anomalies:")
    for _, r in all_anom_df.head(5).iterrows():
        print(f"[{r['severity']}] {r['anomaly_type']} ({r['observation_period']}, {r['district_id']}): {r['explanation']}")

    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="TerraPulse Anomaly Detection")
    parser.add_argument("--features-dir", type=Path, default=DEFAULT_FEATURES_DIR)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    args = parser.parse_args()

    run_anomaly_detection(features_dir=args.features_dir, output_dir=args.output_dir)


if __name__ == "__main__":
    main()
