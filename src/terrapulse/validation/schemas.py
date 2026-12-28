"""
terrapulse.validation.schemas — Dataset schemas and column-level validation rules.

Each schema is a dict mapping column names to their specification.
The SchemaValidator class checks a DataFrame against a schema and
returns (valid_df, rejection_df) following the same contract as cleaner.py.
"""

from __future__ import annotations

import logging
from typing import Any, Callable

import pandas as pd

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Schema definitions
# Each column spec uses keys:
#   dtype        : 'str' | 'float' | 'int' | 'date' | 'bool'
#   nullable     : bool  — whether nulls are allowed
#   unique_key   : bool  — whether this column is part of the unique key
#   min_value    : float | None
#   max_value    : float | None
#   allowed_values: list | None — closed enumeration
#   description  : str  — human-readable purpose
#   unit         : str | None
# ---------------------------------------------------------------------------

DISTRICT_MASTER_SCHEMA: dict[str, dict[str, Any]] = {
    "district_id":      {"dtype": "str",  "nullable": False, "unique_key": True,  "description": "3-letter code from config/districts.yaml"},
    "canonical_name":   {"dtype": "str",  "nullable": False, "unique_key": False, "description": "Canonical district name"},
    "region":           {"dtype": "str",  "nullable": False, "unique_key": False, "description": "Coastal Andhra | Rayalaseema"},
    "lgd_code":         {"dtype": "int",  "nullable": True,  "unique_key": False, "description": "Local Government Directory code"},
    "census_2011_code": {"dtype": "str",  "nullable": True,  "unique_key": False, "description": "Census 2011 district code"},
    "latitude_centroid":{"dtype": "float","nullable": False, "unique_key": False, "min_value": 12.0, "max_value": 20.0, "unit": "degrees_N"},
    "longitude_centroid":{"dtype":"float","nullable": False, "unique_key": False, "min_value": 76.0, "max_value": 85.0, "unit": "degrees_E"},
    "in_scope":         {"dtype": "bool", "nullable": False, "unique_key": False, "description": "Phase 1 inclusion flag"},
}

WEATHER_DAILY_SCHEMA: dict[str, dict[str, Any]] = {
    "district_id":      {"dtype": "str",   "nullable": False, "unique_key": True},
    "district_name":    {"dtype": "str",   "nullable": False, "unique_key": False},
    "date":             {"dtype": "date",  "nullable": False, "unique_key": True, "description": "YYYY-MM-DD"},
    "source_id":        {"dtype": "str",   "nullable": False, "unique_key": False, "allowed_values": ["NASA_POWER", "IMD_STATION"]},
    "data_type":        {"dtype": "str",   "nullable": False, "unique_key": False, "allowed_values": ["gridded_model", "station_observation"]},
    "latitude_queried": {"dtype": "float", "nullable": False, "unique_key": False, "min_value": 12.0, "max_value": 20.0, "unit": "degrees_N"},
    "longitude_queried":{"dtype": "float", "nullable": False, "unique_key": False, "min_value": 76.0, "max_value": 85.0, "unit": "degrees_E"},
    "T2M":              {"dtype": "float", "nullable": True,  "unique_key": False, "min_value": -10.0, "max_value": 55.0, "unit": "degC"},
    "T2M_MAX":          {"dtype": "float", "nullable": True,  "unique_key": False, "min_value": -5.0,  "max_value": 60.0, "unit": "degC"},
    "T2M_MIN":          {"dtype": "float", "nullable": True,  "unique_key": False, "min_value": -15.0, "max_value": 50.0, "unit": "degC"},
    "PRECTOTCORR":      {"dtype": "float", "nullable": True,  "unique_key": False, "min_value": 0.0,   "max_value": 500.0,"unit": "mm/day"},
    "RH2M":             {"dtype": "float", "nullable": True,  "unique_key": False, "min_value": 0.0,   "max_value": 100.0,"unit": "percent"},
    "WS10M":            {"dtype": "float", "nullable": True,  "unique_key": False, "min_value": 0.0,   "max_value": 60.0, "unit": "m/s"},
    "ALLSKY_SFC_SW_DWN":{"dtype": "float", "nullable": True,  "unique_key": False, "min_value": 0.0,  "max_value": 12.0, "unit": "kWh/m2/day"},
    "source_file":      {"dtype": "str",   "nullable": True,  "unique_key": False, "description": "Original raw filename"},
    "retrieved_at_utc": {"dtype": "str",   "nullable": True,  "unique_key": False, "description": "ISO-8601 retrieval timestamp"},
}

CROP_PRODUCTION_SCHEMA: dict[str, dict[str, Any]] = {
    "district_id":      {"dtype": "str",   "nullable": False, "unique_key": True},
    "district_name":    {"dtype": "str",   "nullable": False, "unique_key": False},
    "state_name":       {"dtype": "str",   "nullable": False, "unique_key": False},
    "fiscal_year":      {"dtype": "str",   "nullable": False, "unique_key": True,  "description": "YYYY-YY format e.g. 2020-21"},
    "season":           {"dtype": "str",   "nullable": False, "unique_key": True,  "allowed_values": ["Kharif", "Rabi", "Zaid", "Whole Year"]},
    "commodity":        {"dtype": "str",   "nullable": False, "unique_key": True},
    "area_ha":          {"dtype": "float", "nullable": True,  "unique_key": False, "min_value": 0.0, "unit": "hectares"},
    "production_mt":    {"dtype": "float", "nullable": True,  "unique_key": False, "min_value": 0.0, "unit": "metric_tonnes"},
    "yield_kg_per_ha":  {"dtype": "float", "nullable": True,  "unique_key": False, "min_value": 0.0, "unit": "kg/ha"},
    "source_id":        {"dtype": "str",   "nullable": False, "unique_key": False},
    "source_file":      {"dtype": "str",   "nullable": True,  "unique_key": False},
    "retrieved_at_utc": {"dtype": "str",   "nullable": True,  "unique_key": False},
}

MARKET_PRICES_SCHEMA: dict[str, dict[str, Any]] = {
    "district_id":      {"dtype": "str",   "nullable": False, "unique_key": True},
    "district_name":    {"dtype": "str",   "nullable": False, "unique_key": False},
    "market_name":      {"dtype": "str",   "nullable": True,  "unique_key": True,  "description": "APMC / mandi name"},
    "date":             {"dtype": "date",  "nullable": False, "unique_key": True,  "description": "YYYY-MM-DD"},
    "commodity":        {"dtype": "str",   "nullable": False, "unique_key": True},
    "variety":          {"dtype": "str",   "nullable": True,  "unique_key": True},
    "min_price":        {"dtype": "float", "nullable": True,  "unique_key": False, "min_value": 0.0, "unit": "Rs/Quintal"},
    "modal_price":      {"dtype": "float", "nullable": True,  "unique_key": False, "min_value": 0.0, "unit": "Rs/Quintal"},
    "max_price":        {"dtype": "float", "nullable": True,  "unique_key": False, "min_value": 0.0, "unit": "Rs/Quintal"},
    "arrivals_qt":      {"dtype": "float", "nullable": True,  "unique_key": False, "min_value": 0.0, "unit": "Quintals"},
    "source_id":        {"dtype": "str",   "nullable": False, "unique_key": False},
    "source_file":      {"dtype": "str",   "nullable": True,  "unique_key": False},
    "retrieved_at_utc": {"dtype": "str",   "nullable": True,  "unique_key": False},
}

WEATHER_ALERTS_SCHEMA: dict[str, dict[str, Any]] = {
    "alert_id":         {"dtype": "str",   "nullable": False, "unique_key": True},
    "district_id":      {"dtype": "str",   "nullable": False, "unique_key": False},
    "date":             {"dtype": "date",  "nullable": False, "unique_key": False},
    "alert_type":       {"dtype": "str",   "nullable": False, "unique_key": False,
                         "allowed_values": ["Extreme_Rainfall", "Heatwave", "Drought", "Cyclone", "Flood"]},
    "severity":         {"dtype": "str",   "nullable": True,  "unique_key": False,
                         "allowed_values": ["Low", "Moderate", "High", "Extreme", None]},
    "threshold_value":  {"dtype": "float", "nullable": True,  "unique_key": False},
    "observed_value":   {"dtype": "float", "nullable": True,  "unique_key": False},
    "source_id":        {"dtype": "str",   "nullable": False, "unique_key": False},
}

DATA_SOURCES_SCHEMA: dict[str, dict[str, Any]] = {
    "source_id":            {"dtype": "str", "nullable": False, "unique_key": True},
    "source_name":          {"dtype": "str", "nullable": False, "unique_key": False},
    "domain":               {"dtype": "str", "nullable": False, "unique_key": False},
    "access_type":          {"dtype": "str", "nullable": False, "unique_key": False},
    "base_url":             {"dtype": "str", "nullable": True,  "unique_key": False},
    "licence":              {"dtype": "str", "nullable": True,  "unique_key": False},
    "temporal_start":       {"dtype": "str", "nullable": True,  "unique_key": False},
    "temporal_end":         {"dtype": "str", "nullable": True,  "unique_key": False},
    "last_verified_date":   {"dtype": "str", "nullable": True,  "unique_key": False},
    "access_status":        {"dtype": "str", "nullable": False, "unique_key": False,
                             "allowed_values": ["AVAILABLE", "REQUIRES_KEY", "BLOCKED", "MANUAL_ONLY"]},
}

DATA_QUALITY_SCHEMA: dict[str, dict[str, Any]] = {
    "run_id":               {"dtype": "str",  "nullable": False, "unique_key": True},
    "run_timestamp_utc":    {"dtype": "str",  "nullable": False, "unique_key": False},
    "dataset":              {"dtype": "str",  "nullable": False, "unique_key": True},
    "total_rows":           {"dtype": "int",  "nullable": False, "unique_key": False, "min_value": 0},
    "accepted_rows":        {"dtype": "int",  "nullable": False, "unique_key": False, "min_value": 0},
    "rejected_rows":        {"dtype": "int",  "nullable": False, "unique_key": False, "min_value": 0},
    "duplicate_rows":       {"dtype": "int",  "nullable": False, "unique_key": False, "min_value": 0},
    "missing_value_count":  {"dtype": "int",  "nullable": False, "unique_key": False, "min_value": 0},
    "date_range_start":     {"dtype": "str",  "nullable": True,  "unique_key": False},
    "date_range_end":       {"dtype": "str",  "nullable": True,  "unique_key": False},
    "district_count":       {"dtype": "int",  "nullable": True,  "unique_key": False, "min_value": 0},
    "commodity_count":      {"dtype": "int",  "nullable": True,  "unique_key": False, "min_value": 0},
    "notes":                {"dtype": "str",  "nullable": True,  "unique_key": False},
}

# Registry of all schemas
ALL_SCHEMAS: dict[str, dict[str, dict[str, Any]]] = {
    "district_master":   DISTRICT_MASTER_SCHEMA,
    "weather_daily":     WEATHER_DAILY_SCHEMA,
    "crop_production":   CROP_PRODUCTION_SCHEMA,
    "market_prices":     MARKET_PRICES_SCHEMA,
    "weather_alerts":    WEATHER_ALERTS_SCHEMA,
    "data_sources":      DATA_SOURCES_SCHEMA,
    "data_quality":      DATA_QUALITY_SCHEMA,
}


# ---------------------------------------------------------------------------
# Schema validator
# ---------------------------------------------------------------------------

class SchemaValidator:
    """
    Validates a DataFrame against a named schema.

    Usage:
        validator = SchemaValidator("weather_daily")
        clean_df, rejection_df = validator.validate(df)
    """

    def __init__(self, schema_name: str) -> None:
        if schema_name not in ALL_SCHEMAS:
            raise ValueError(
                f"Unknown schema '{schema_name}'. "
                f"Available: {sorted(ALL_SCHEMAS.keys())}"
            )
        self.schema_name = schema_name
        self.schema = ALL_SCHEMAS[schema_name]

    def validate(self, df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
        """
        Run all schema checks against df.

        Returns:
            (accepted_df, rejection_df)
        """
        rejections: list[dict] = []
        clean_mask = pd.Series(True, index=df.index)

        # 1. Required column presence
        missing_cols = [c for c in self.schema if not self.schema[c]["nullable"] and c not in df.columns]
        if missing_cols:
            raise ValueError(
                f"DataFrame is missing required columns for schema '{self.schema_name}': {missing_cols}"
            )

        # 2. Nullable check
        for col, spec in self.schema.items():
            if col not in df.columns:
                continue
            if not spec.get("nullable", True):
                null_mask = df[col].isnull()
                for idx, row in df[null_mask].iterrows():
                    rejections.append({
                        **row.to_dict(),
                        "_rejection_reason": f"Required column '{col}' is null",
                        "_rejection_function": "SchemaValidator.validate",
                    })
                clean_mask &= ~null_mask

        # 3. Numeric range checks
        for col, spec in self.schema.items():
            if col not in df.columns:
                continue
            if spec.get("dtype") in ("float", "int"):
                numeric = pd.to_numeric(df[col], errors="coerce")
                lo = spec.get("min_value")
                hi = spec.get("max_value")
                if lo is not None:
                    bad = numeric < lo
                    for idx, row in df[bad & numeric.notna()].iterrows():
                        rejections.append({
                            **row.to_dict(),
                            "_rejection_reason": f"Column '{col}' = {row[col]} < min {lo}",
                            "_rejection_function": "SchemaValidator.validate",
                        })
                    clean_mask &= ~(bad & numeric.notna())
                if hi is not None:
                    bad = numeric > hi
                    for idx, row in df[bad & numeric.notna()].iterrows():
                        rejections.append({
                            **row.to_dict(),
                            "_rejection_reason": f"Column '{col}' = {row[col]} > max {hi}",
                            "_rejection_function": "SchemaValidator.validate",
                        })
                    clean_mask &= ~(bad & numeric.notna())

        # 4. Allowed-values checks
        for col, spec in self.schema.items():
            if col not in df.columns:
                continue
            allowed = spec.get("allowed_values")
            if allowed is not None:
                bad = ~df[col].isin([v for v in allowed if v is not None])
                for idx, row in df[bad].iterrows():
                    rejections.append({
                        **row.to_dict(),
                        "_rejection_reason": (
                            f"Column '{col}' value '{row[col]}' not in allowed: {allowed}"
                        ),
                        "_rejection_function": "SchemaValidator.validate",
                    })
                clean_mask &= ~bad

        rejection_df = pd.DataFrame(rejections) if rejections else pd.DataFrame(
            columns=["_rejection_reason", "_rejection_function"]
        )
        return df[clean_mask].copy(), rejection_df

    def get_unique_key_columns(self) -> list[str]:
        """Return the list of columns that together form the unique key."""
        return [c for c, spec in self.schema.items() if spec.get("unique_key")]
