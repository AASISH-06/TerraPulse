"""
scripts/run_analytics_pipeline.py — Master orchestration script for TerraPulse Analytical System.

Executes in strict dependency order:
  1. Database Audit & Schema Verification (scripts/audit_db.py)
  2. Analytical Query Layer & CSV Exports (scripts/query_analysis.py)
  3. Feature Engineering Pipeline (scripts/feature_engineering.py)
  4. Anomaly Detection Pipeline (scripts/anomaly_detection.py)
  5. Disruption Event Analysis & Intelligence (scripts/disruption_analysis.py)

Usage:
  $env:TERRAPULSE_DB_PASSWORD='<password>'; python scripts/run_analytics_pipeline.py
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%S",
)
logger = logging.getLogger(__name__)


def run_all(password: str | None = None) -> None:
    logger.info("================================================================================")
    logger.info("  STARTING TERRAPULSE MASTER ANALYTICS PIPELINE")
    logger.info("================================================================================")

    # 1. Database Audit
    if password:
        logger.info("\n--- STEP 1/5: Database Audit & Integrity Verification ---")
        from scripts.audit_db import main as audit_main
        try:
            audit_main()
        except SystemExit:
            pass
    else:
        logger.info("\n--- STEP 1/5: Skipping live DB audit (TERRAPULSE_DB_PASSWORD not set) ---")

    # 2. Analytical Queries
    logger.info("\n--- STEP 2/5: Analytical Query Layer & CSV Reports ---")
    from scripts.query_analysis import main as query_main
    try:
        query_main()
    except SystemExit:
        pass

    # 3. Feature Engineering
    logger.info("\n--- STEP 3/5: Feature Engineering ---")
    from scripts.feature_engineering import run_feature_engineering
    run_feature_engineering(password=password)

    # 4. Anomaly Detection
    logger.info("\n--- STEP 4/5: Anomaly Detection ---")
    from scripts.anomaly_detection import run_anomaly_detection
    run_anomaly_detection()

    # 5. Disruption Intelligence
    logger.info("\n--- STEP 5/5: Disruption Analysis & Cross-Domain Intelligence ---")
    from scripts.disruption_analysis import run_disruption_analysis
    run_disruption_analysis()

    logger.info("\n================================================================================")
    logger.info("  TERRAPULSE MASTER ANALYTICS PIPELINE COMPLETED SUCCESSFULLY")
    logger.info("  All outputs exported to reports/analysis/, reports/features/, reports/anomalies/, and reports/disruptions/")
    logger.info("================================================================================")


def main() -> None:
    parser = argparse.ArgumentParser(description="Master TerraPulse Analytics Pipeline")
    args = parser.parse_args()

    pwd = os.getenv("TERRAPULSE_DB_PASSWORD")
    run_all(password=pwd)


if __name__ == "__main__":
    main()
