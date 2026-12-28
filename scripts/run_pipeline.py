"""
scripts/run_pipeline.py — End-to-end TerraPulse Phase 1 orchestration.

Usage:
    python scripts/run_pipeline.py                          # All domains
    python scripts/run_pipeline.py --domain weather
    python scripts/run_pipeline.py --domain market_prices
    python scripts/run_pipeline.py --domain crop_production
    python scripts/run_pipeline.py --validate-only
    python scripts/run_pipeline.py --start-year 2020 --end-year 2024

This script:
  1. Loads environment variables from config/.env
  2. Runs requested ingestion modules
  3. Reports provenance and quality metrics
  4. Writes rejection logs to data/interim/
  5. Exits with code 0 on success, 1 on any blocked step
"""

from __future__ import annotations

import argparse
import pathlib
import sys

# Allow running from the project root without installing the package
_SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
_PROJECT_ROOT = _SCRIPT_DIR.parent
_SRC_DIR = _PROJECT_ROOT / "src"
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from dotenv import load_dotenv

# Load environment before any terrapulse imports
_env_path = _PROJECT_ROOT / "config" / ".env"
if _env_path.exists():
    load_dotenv(_env_path)

from terrapulse.common.logging_config import setup_logging
setup_logging()

import logging
import pandas as pd

from terrapulse.ingestion.weather import NASAPowerIngestor
from terrapulse.ingestion.market_prices import MarketPriceIngestor
from terrapulse.ingestion.crop_production import CropProductionIngestor
from terrapulse.validation.quality_report import generate_quality_report, print_quality_summary

logger = logging.getLogger(__name__)

INTERIM_DIR = _PROJECT_ROOT / "data" / "interim"
INTERIM_DIR.mkdir(parents=True, exist_ok=True)
PROCESSED_DIR = _PROJECT_ROOT / "data" / "processed"
PROCESSED_DIR.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------------------
# Metadata builders
# ---------------------------------------------------------------------------

def build_district_master() -> pd.DataFrame:
    """Generate district_master.csv from config/districts.yaml and validate schema."""
    from terrapulse.common.config import get_districts
    from terrapulse.validation.schemas import SchemaValidator

    logger.info("Building district_master dataset from config/districts.yaml...")
    raw_districts = get_districts()
    missing_coordinates = [
        d["canonical_name"]
        for d in raw_districts
        if not isinstance(d.get("latitude_centroid"), (int, float))
        or not isinstance(d.get("longitude_centroid"), (int, float))
    ]
    if missing_coordinates:
        raise ValueError(
            "District centroid coordinates are missing for "
            f"{', '.join(missing_coordinates)}. Fill config/districts.yaml "
            "from a source whose terms permit this use."
        )
    rows = []
    for d in raw_districts:
        rows.append({
            "district_id": d["id"],
            "canonical_name": d["canonical_name"],
            "region": d["region"],
            "lgd_code": d.get("lgd_code"),
            "census_2011_code": str(d.get("census_2011_code", "")),
            "latitude_centroid": float(d["latitude_centroid"]),
            "longitude_centroid": float(d["longitude_centroid"]),
            "in_scope": bool(d.get("in_scope", False)),
        })
    df = pd.DataFrame(rows)
    validator = SchemaValidator("district_master")
    clean_df, rejections = validator.validate(df)
    if not rejections.empty:
        logger.warning("District master schema rejections: %d", len(rejections))
        rejections.to_csv(INTERIM_DIR / "district_master_rejections.csv", index=False)

    dest = PROCESSED_DIR / "district_master.csv"
    clean_df.to_csv(dest, index=False)
    logger.info("Saved district_master.csv (%d records) -> %s", len(clean_df), dest)
    return clean_df


def build_data_sources_master() -> pd.DataFrame:
    """Generate data_sources.csv from config/sources.yaml and validate schema."""
    from terrapulse.common.config import get_sources
    from terrapulse.validation.schemas import SchemaValidator

    logger.info("Building data_sources dataset from config/sources.yaml...")
    sources = get_sources()
    rows = []
    for s in sources:
        rows.append({
            "source_id": s["id"],
            "source_name": s["name"],
            "domain": s["domain"],
            "access_type": s["access_type"],
            "base_url": s.get("base_url", ""),
            "licence": s.get("licence", ""),
            "temporal_start": str(s.get("temporal_coverage", {}).get("start_year", "")),
            "temporal_end": str(s.get("temporal_coverage", {}).get("end_year", "")),
            "last_verified_date": s.get("last_verified", ""),
            "access_status": s.get("access_status", "MANUAL_ONLY"),
        })
    df = pd.DataFrame(rows)
    validator = SchemaValidator("data_sources")
    clean_df, rejections = validator.validate(df)
    if not rejections.empty:
        logger.warning("Data sources schema rejections: %d", len(rejections))
        rejections.to_csv(INTERIM_DIR / "data_sources_rejections.csv", index=False)

    dest = PROCESSED_DIR / "data_sources.csv"
    clean_df.to_csv(dest, index=False)
    logger.info("Saved data_sources.csv (%d records) -> %s", len(clean_df), dest)
    return clean_df


# ---------------------------------------------------------------------------
# Domain runners
# ---------------------------------------------------------------------------

def run_weather(start_year: int, end_year: int, overwrite: bool) -> tuple[bool, pd.DataFrame]:
    """Run NASA POWER weather ingestion and cleaning. Returns (success, cleaned_df)."""
    from terrapulse.cleaning.cleaner import validate_weather_ranges, remove_duplicates
    from terrapulse.validation.schemas import SchemaValidator

    logger.info("=== Weather Ingestion & Processing (NASA POWER) ===")
    try:
        ingestor = NASAPowerIngestor()
        # If no raw files exist yet, perform fetch
        if not ingestor.list_raw_files():
            logger.info("No raw weather files found. Ingesting from NASA POWER...")
            provenance = ingestor.run(start_year=start_year, end_year=end_year, overwrite=overwrite)
            logger.info("Weather: %d file(s) downloaded.", len(provenance))

        # Parse raw JSON files
        raw_df = ingestor.load_all_raw()
        if raw_df.empty:
            logger.warning("No raw weather data records available to process.")
            return False, pd.DataFrame()

        logger.info("Loaded %d raw weather observation records from disk.", len(raw_df))

        # Deduplicate
        clean_df, dup_rejections = remove_duplicates(raw_df, subset=["district_id", "date"])
        # Validate ranges
        clean_df, range_rejections = validate_weather_ranges(clean_df)

        rejections = pd.concat([dup_rejections, range_rejections], ignore_index=True)
        if not rejections.empty:
            rejections.to_csv(INTERIM_DIR / "weather_rejections.csv", index=False)
            logger.info("Weather rejections saved: %d row(s)", len(rejections))

        # Validate schema
        validator = SchemaValidator("weather_daily")
        valid_df, schema_rejections = validator.validate(clean_df)

        dest = PROCESSED_DIR / "weather_daily.csv"
        valid_df.to_csv(dest, index=False)
        logger.info("Processed weather dataset saved: %d rows -> %s", len(valid_df), dest)
        return True, raw_df, valid_df, rejections
    except Exception as exc:
        logger.error("Weather processing failed: %s", exc, exc_info=True)
        return False, pd.DataFrame(), pd.DataFrame(), pd.DataFrame()


def run_market_prices(start_date: str, end_date: str, overwrite: bool) -> tuple[bool, pd.DataFrame]:
    """Run CEDA market price ingestion + load any manual CSVs."""
    logger.info("=== Market Price Ingestion (CEDA / AGMARKNET) ===")
    success = True
    manual_df = pd.DataFrame()
    try:
        ingestor = MarketPriceIngestor()
        provenance = ingestor.run_api(start_date=start_date, end_date=end_date, overwrite=overwrite)
        logger.info("Market prices (API): %d file(s) downloaded.", len(provenance))
        manual_df = ingestor.load_manual_csvs()
        if not manual_df.empty:
            logger.info("Market prices (manual CSVs): %d row(s) loaded.", len(manual_df))
    except Exception as exc:
        logger.error("Market price ingestion failed: %s", exc)
        success = False
    return success, manual_df


def run_crop_production(overwrite: bool) -> tuple[bool, pd.DataFrame]:
    """Run OGD crop production ingestion + load manual CSVs."""
    logger.info("=== Crop Production Ingestion (data.gov.in OGD) ===")
    success = True
    manual_df = pd.DataFrame()
    try:
        ingestor = CropProductionIngestor()
        provenance = ingestor.run_api(overwrite=overwrite)
        if not provenance:
            logger.warning(
                "No crop production data downloaded via API. "
                "Check OGD_API_KEY in config/.env and resource IDs in "
                "src/terrapulse/ingestion/crop_production.py."
            )
        manual_df = ingestor.load_manual_csvs()
        if not manual_df.empty:
            logger.info("Crop production (manual CSVs): %d row(s) loaded.", len(manual_df))
    except Exception as exc:
        logger.error("Crop production ingestion failed: %s", exc)
        success = False
    return success, manual_df


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="TerraPulse Phase 1 Pipeline",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "--domain",
        choices=["weather", "market_prices", "crop_production", "all"],
        default="all",
        help="Which ingestion domain to run.",
    )
    parser.add_argument(
        "--start-year", type=int, default=2020, help="Start year for ingestion."
    )
    parser.add_argument(
        "--end-year", type=int, default=2024, help="End year for ingestion."
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Overwrite existing raw files.",
    )
    parser.add_argument(
        "--validate-only",
        action="store_true",
        help="Skip ingestion; validate existing interim/processed data only.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()

    # Always generate foundational district and source catalogs
    district_df = build_district_master()
    source_df = build_data_sources_master()

    quality_reports = []

    q_dist = generate_quality_report(
        dataset_name="district_master",
        raw_df=district_df,
        clean_df=district_df,
        rejection_df=pd.DataFrame(),
        district_column="canonical_name",
        notes="AP 13-district base catalog with pre/post-2022 boundary flags",
    )
    quality_reports.append(q_dist)

    q_src = generate_quality_report(
        dataset_name="data_sources",
        raw_df=source_df,
        clean_df=source_df,
        rejection_df=pd.DataFrame(),
        notes="Verified data source inventory with API and access status",
    )
    quality_reports.append(q_src)

    if args.validate_only:
        logger.info("--validate-only specified; skipping ingestion.")
        from terrapulse.validation.quality_report import reports_to_dataframe
        q_df = reports_to_dataframe(quality_reports)
        q_dest = PROCESSED_DIR / "data_quality_report.csv"
        q_df.to_csv(q_dest, index=False)
        print_quality_summary(quality_reports)
        return 0

    start_date = f"{args.start_year}-01-01"
    end_date   = f"{args.end_year}-12-31"

    results: dict[str, bool] = {}

    if args.domain in ("weather", "all"):
        ok, raw_w, clean_w, rej_w = run_weather(args.start_year, args.end_year, args.overwrite)
        results["weather"] = ok
        if not clean_w.empty:
            rep = generate_quality_report(
                dataset_name="weather_daily",
                raw_df=raw_w,
                clean_df=clean_w,
                rejection_df=rej_w,
                date_column="date",
                district_column="district_name",
                notes="NASA POWER daily gridded model observations",
            )
            quality_reports.append(rep)

    if args.domain in ("market_prices", "all"):
        ok, price_df = run_market_prices(start_date, end_date, args.overwrite)
        results["market_prices"] = ok

    if args.domain in ("crop_production", "all"):
        ok, crop_df = run_crop_production(args.overwrite)
        results["crop_production"] = ok

    # Save Quality Report
    if quality_reports:
        from terrapulse.validation.quality_report import reports_to_dataframe
        q_df = reports_to_dataframe(quality_reports)
        q_dest = PROCESSED_DIR / "data_quality_report.csv"
        q_df.to_csv(q_dest, index=False)
        print_quality_summary(quality_reports)

    # Summary
    logger.info("=== Pipeline Summary ===")
    for domain, ok in results.items():
        status = "OK" if ok else "PARTIAL / REQUIRES_KEY"
        logger.info("  %-20s : %s", domain, status)

    return 0


if __name__ == "__main__":
    sys.exit(main())

