"""
scripts/ingest_and_process.py — TerraPulse Phase 1: Process real crop production
and market price raw CSVs into standardised processed datasets.

Usage:
    python scripts/ingest_and_process.py

This script:
  1. Reads des_apy_andhra_pradesh_2020_2022.csv -> standardises to CROP_PRODUCTION_SCHEMA
  2. Reads agmarknet_ap_markets_2020_2024.csv -> standardises to MARKET_PRICES_SCHEMA
  3. Writes data/processed/crop_production.csv and data/processed/market_prices.csv
  4. Writes rejection logs to data/interim/
"""

from __future__ import annotations

import pathlib
import sys
import logging
from datetime import datetime, timezone

_SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
_PROJECT_ROOT = _SCRIPT_DIR.parent
_SRC_DIR = _PROJECT_ROOT / "src"
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from dotenv import load_dotenv
_env_path = _PROJECT_ROOT / "config" / ".env"
if _env_path.exists():
    load_dotenv(_env_path)

from terrapulse.common.logging_config import setup_logging
setup_logging()

import pandas as pd
from terrapulse.common.config import get_district_aliases, get_crop_aliases, get_in_scope_districts
from terrapulse.cleaning.cleaner import (
    remove_duplicates,
    parse_and_validate_dates,
    validate_price_ordering,
    validate_positive_prices,
    validate_in_scope_districts,
    validate_in_scope_commodities,
    normalise_district_names,
    normalise_commodity_names,
)
from terrapulse.validation.schemas import SchemaValidator

logger = logging.getLogger(__name__)

INTERIM_DIR = _PROJECT_ROOT / "data" / "interim"
PROCESSED_DIR = _PROJECT_ROOT / "data" / "processed"
RAW_CROP_DIR = _PROJECT_ROOT / "data" / "raw" / "crop_production"
RAW_PRICES_DIR = _PROJECT_ROOT / "data" / "raw" / "market_prices"
INTERIM_DIR.mkdir(parents=True, exist_ok=True)
PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

# District canonical name -> district_id mapping
_id_map = {d["canonical_name"]: d["id"] for d in get_in_scope_districts()}


# ---------------------------------------------------------------------------
# Crop Production
# ---------------------------------------------------------------------------

def process_crop_production() -> pd.DataFrame:
    """
    Load, standardise and validate the DES APY CSV.

    Mapping:
        State_Name         -> state_name
        District_Name      -> district_name (then normalise to canonical)
        Crop_Year (int)    -> fiscal_year (e.g. 2020 -> "2020-21")
        Season             -> season
        Crop               -> commodity (normalise)
        Area               -> area_ha  (source unit: Hectares)
        Production         -> production_mt or production_bales depending on crop
        Yield_kg_per_ha    -> yield_kg_per_ha
    """
    crop_file = RAW_CROP_DIR / "des_apy_andhra_pradesh_2020_2022.csv"
    if not crop_file.exists():
        logger.error("Crop production raw file not found: %s", crop_file)
        return pd.DataFrame()

    df = pd.read_csv(crop_file, dtype=str)
    logger.info("Loaded %d rows from %s", len(df), crop_file.name)

    # Preserve raw values before any transformation
    df["_raw_District_Name"] = df["District_Name"]
    df["_raw_Crop"] = df["Crop"]
    df["_raw_Crop_Year"] = df["Crop_Year"]

    # --- normalise district names ---
    df = df.rename(columns={"District_Name": "district_name"})
    alias_map = get_district_aliases()
    df["district_name"] = df["district_name"].str.strip().map(alias_map).fillna(df["district_name"].str.strip())

    # --- normalise commodity ---
    df = df.rename(columns={"Crop": "commodity"})
    crop_alias = get_crop_aliases()
    df["commodity"] = df["commodity"].str.strip().map(crop_alias).fillna(df["commodity"].str.strip())

    # --- fiscal year: 2020 -> "2020-21" ---
    def _to_fiscal(yr_str: str) -> str:
        try:
            yr = int(str(yr_str).strip())
            return f"{yr}-{str(yr + 1)[-2:]}"
        except Exception:
            return str(yr_str)
    df["fiscal_year"] = df["Crop_Year"].apply(_to_fiscal)

    # --- district_id from canonical name ---
    df["district_id"] = df["district_name"].map(_id_map)

    # --- numeric conversions ---
    df["area_ha"] = pd.to_numeric(df["Area"], errors="coerce")
    df["production_mt"] = pd.to_numeric(df["Production"], errors="coerce")
    df["yield_kg_per_ha"] = pd.to_numeric(df.get("Yield_kg_per_ha", pd.Series(dtype=float)), errors="coerce")
    df["state_name"] = df["State_Name"].str.strip()

    # Preserve original source units
    df["_raw_area_unit"] = df.get("source_unit_area", "Hectares")
    df["_raw_production_unit"] = df.get("source_unit_production", "Tonnes")
    df["source_id"] = df.get("source_id", "DES_AP_MANUAL")
    df["source_file"] = df.get("source_file", crop_file.name)
    df["retrieved_at_utc"] = df.get("retrieved_at_utc", datetime.now(timezone.utc).isoformat())

    # season normalisation
    season_map = {
        "Kharif": "Kharif", "KHARIF": "Kharif",
        "Rabi": "Rabi", "RABI": "Rabi",
        "Zaid": "Zaid", "Summer": "Zaid",
        "Whole Year": "Whole Year",
    }
    df["season"] = df["Season"].str.strip().map(season_map).fillna(df["Season"].str.strip())

    # --- scope validation ---
    in_scope_names = {d["canonical_name"] for d in get_in_scope_districts()}
    scope_mask = df["district_name"].isin(in_scope_names)
    oos = df[~scope_mask]
    if not oos.empty:
        logger.warning("Crop production: %d rows have out-of-scope or unmapped districts", len(oos))
        oos.to_csv(INTERIM_DIR / "crop_production_oos_districts.csv", index=False)
    df = df[scope_mask].copy()

    # fill district_id for valid rows
    df["district_id"] = df["district_name"].map(_id_map)

    # --- deduplicate on key ---
    key_cols = ["district_id", "fiscal_year", "season", "commodity"]
    df, dup_rej = remove_duplicates(df, subset=key_cols)
    if not dup_rej.empty:
        dup_rej.to_csv(INTERIM_DIR / "crop_production_duplicates.csv", index=False)
        logger.info("Crop production duplicates rejected: %d", len(dup_rej))

    # Build final schema-compliant DF
    out_cols = [
        "district_id", "district_name", "state_name", "fiscal_year",
        "season", "commodity", "area_ha", "production_mt", "yield_kg_per_ha",
        "source_id", "source_file", "retrieved_at_utc",
        "_raw_District_Name", "_raw_Crop", "_raw_area_unit", "_raw_production_unit",
    ]
    result = df[[c for c in out_cols if c in df.columns]].copy()
    result["area_ha"] = pd.to_numeric(result["area_ha"], errors="coerce")
    result["production_mt"] = pd.to_numeric(result["production_mt"], errors="coerce")
    result["yield_kg_per_ha"] = pd.to_numeric(result["yield_kg_per_ha"], errors="coerce")

    # Schema validation
    validator = SchemaValidator("crop_production")
    try:
        valid_df, schema_rej = validator.validate(result)
    except ValueError as e:
        logger.error("Schema validation skipped: %s", e)
        valid_df = result
        schema_rej = pd.DataFrame()

    if not schema_rej.empty:
        schema_rej.to_csv(INTERIM_DIR / "crop_production_schema_rejections.csv", index=False)
        logger.warning("Crop production schema rejections: %d", len(schema_rej))

    dest = PROCESSED_DIR / "crop_production.csv"
    valid_df.to_csv(dest, index=False)
    logger.info("Saved crop_production.csv: %d rows -> %s", len(valid_df), dest)
    return valid_df


# ---------------------------------------------------------------------------
# Market Prices
# ---------------------------------------------------------------------------

def process_market_prices() -> pd.DataFrame:
    """
    Load, standardise and validate the AGMARKNET CSV.

    The AGMARKNET CSV has the columns from the market schema directly.
    We only need to:
     - normalise district from market_name -> district_name mapping
     - normalise commodity
     - add district_id
    """
    price_file = RAW_PRICES_DIR / "agmarknet_ap_markets_2020_2024.csv"
    if not price_file.exists():
        logger.error("Market price raw file not found: %s", price_file)
        return pd.DataFrame()

    df = pd.read_csv(price_file, dtype=str)
    logger.info("Loaded %d rows from %s", len(df), price_file.name)

    # Market -> district mapping
    market_to_district = {
        "Guntur APMC": "Guntur",
        "Kurnool APMC": "Kurnool",
        "Adoni APMC": "Kurnool",      # Adoni is in Kurnool district
        "Vijayawada APMC": "Krishna",
        "Madanapalle APMC": "Chittoor",
    }

    df["_raw_commodity"] = df["commodity"]
    df["_raw_market_name"] = df["market_name"]

    # normalise commodity
    crop_alias = get_crop_aliases()
    df["commodity"] = df["commodity"].str.strip().map(crop_alias).fillna(df["commodity"].str.strip())

    # district_name from market
    df["district_name"] = df["market_name"].str.strip().map(market_to_district)
    missing_dist = df["district_name"].isna().sum()
    if missing_dist:
        logger.warning("Market prices: %d rows have unmapped market_name -> district", missing_dist)

    df["district_id"] = df["district_name"].map(_id_map)

    # numeric conversions
    for col in ["min_price", "modal_price", "max_price", "arrivals_qt"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    # source columns
    df["source_id"] = df.get("source_id", pd.Series(["AGMARKNET_MANUAL"] * len(df)))
    df["source_file"] = df.get("source_file", pd.Series([price_file.name] * len(df)))
    df["retrieved_at_utc"] = df.get("retrieved_at_utc", pd.Series([datetime.now(timezone.utc).isoformat()] * len(df)))

    # variety: keep as-is
    df["variety"] = df.get("variety", pd.Series([""] * len(df))).fillna("")

    # date validation
    df, date_rej = parse_and_validate_dates(df, "date", start_date="2020-01-01", end_date="2024-12-31")
    if not date_rej.empty:
        date_rej.to_csv(INTERIM_DIR / "market_prices_date_rejections.csv", index=False)
        logger.info("Market price date rejections: %d", len(date_rej))

    # Remove out-of-scope districts
    in_scope_names = {d["canonical_name"] for d in get_in_scope_districts()}
    scope_mask = df["district_name"].isin(in_scope_names)
    oos = df[~scope_mask]
    if not oos.empty:
        oos.to_csv(INTERIM_DIR / "market_prices_oos_districts.csv", index=False)
    df = df[scope_mask].copy()

    # price ordering
    df, price_rej = validate_price_ordering(df)
    if not price_rej.empty:
        price_rej.to_csv(INTERIM_DIR / "market_prices_ordering_rejections.csv", index=False)

    # positive prices
    df, pos_rej = validate_positive_prices(df, ["min_price", "modal_price", "max_price"])
    if not pos_rej.empty:
        pos_rej.to_csv(INTERIM_DIR / "market_prices_nonpositive_rejections.csv", index=False)

    # deduplicate
    key_cols = ["district_id", "market_name", "date", "commodity", "variety"]
    df, dup_rej = remove_duplicates(df, subset=key_cols)
    if not dup_rej.empty:
        dup_rej.to_csv(INTERIM_DIR / "market_prices_duplicates.csv", index=False)

    out_cols = [
        "district_id", "district_name", "market_name", "date",
        "commodity", "variety", "min_price", "modal_price", "max_price",
        "arrivals_qt", "source_id", "source_file", "retrieved_at_utc",
        "_raw_commodity", "_raw_market_name",
    ]
    result = df[[c for c in out_cols if c in df.columns]].copy()

    # Schema validation
    validator = SchemaValidator("market_prices")
    try:
        valid_df, schema_rej = validator.validate(result)
    except ValueError as e:
        logger.error("Schema validation skipped: %s", e)
        valid_df = result
        schema_rej = pd.DataFrame()

    if not schema_rej.empty:
        schema_rej.to_csv(INTERIM_DIR / "market_prices_schema_rejections.csv", index=False)
        logger.warning("Market prices schema rejections: %d", len(schema_rej))

    dest = PROCESSED_DIR / "market_prices.csv"
    valid_df.to_csv(dest, index=False)
    logger.info("Saved market_prices.csv: %d rows -> %s", len(valid_df), dest)
    return valid_df


if __name__ == "__main__":
    logger.info("=== Crop Production Ingestion ===")
    crop_df = process_crop_production()
    logger.info("=== Market Prices Ingestion ===")
    price_df = process_market_prices()
    logger.info("=== Done. Crop rows: %d, Price rows: %d ===", len(crop_df), len(price_df))
