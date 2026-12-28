"""
terrapulse.validation.quality_report — Data quality report generator.

Produces a structured quality report for any cleaned DataFrame:
  - Row counts (total, accepted, rejected, duplicates)
  - Missing value counts per column
  - Date range actually present
  - District and commodity coverage

Results are returned as a dict and can be serialised to data_quality_report.csv
or printed to the terminal.
"""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Any

import pandas as pd

logger = logging.getLogger(__name__)


def generate_quality_report(
    dataset_name: str,
    raw_df: pd.DataFrame,
    clean_df: pd.DataFrame,
    rejection_df: pd.DataFrame,
    date_column: str | None = None,
    district_column: str | None = None,
    commodity_column: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """
    Generate a quality report comparing raw_df to clean_df.

    Args:
        dataset_name    : Short name of the dataset (e.g. 'weather_daily').
        raw_df          : DataFrame before any cleaning.
        clean_df        : DataFrame after cleaning.
        rejection_df    : DataFrame of rejected rows.
        date_column     : Column name holding dates (optional).
        district_column : Column for district (optional).
        commodity_column: Column for commodity (optional).
        notes           : Free-text notes to include.

    Returns:
        dict conforming to DATA_QUALITY_SCHEMA.
    """
    total_rows = len(raw_df)
    accepted_rows = len(clean_df)
    rejected_rows = len(rejection_df)
    duplicate_rows = int(raw_df.duplicated().sum())
    missing_value_count = int(clean_df.isnull().sum().sum())

    date_range_start: str | None = None
    date_range_end: str | None = None
    if date_column and date_column in clean_df.columns:
        dates = pd.to_datetime(clean_df[date_column], errors="coerce").dropna()
        if not dates.empty:
            date_range_start = dates.min().strftime("%Y-%m-%d")
            date_range_end = dates.max().strftime("%Y-%m-%d")

    district_count: int | None = None
    if district_column and district_column in clean_df.columns:
        district_count = int(clean_df[district_column].nunique())

    commodity_count: int | None = None
    if commodity_column and commodity_column in clean_df.columns:
        commodity_count = int(clean_df[commodity_column].nunique())

    report = {
        "run_id": str(uuid.uuid4()),
        "run_timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "dataset": dataset_name,
        "total_rows": total_rows,
        "accepted_rows": accepted_rows,
        "rejected_rows": rejected_rows,
        "duplicate_rows": duplicate_rows,
        "missing_value_count": missing_value_count,
        "date_range_start": date_range_start,
        "date_range_end": date_range_end,
        "district_count": district_count,
        "commodity_count": commodity_count,
        "notes": notes,
    }

    logger.info(
        "Quality report [%s]: total=%d accepted=%d rejected=%d missing_vals=%d",
        dataset_name,
        total_rows,
        accepted_rows,
        rejected_rows,
        missing_value_count,
    )

    if not rejection_df.empty and "_rejection_reason" in rejection_df.columns:
        top_reasons = (
            rejection_df["_rejection_reason"]
            .value_counts()
            .head(5)
            .to_dict()
        )
        logger.info("Top rejection reasons for %s: %s", dataset_name, top_reasons)

    return report


def reports_to_dataframe(reports: list[dict[str, Any]]) -> pd.DataFrame:
    """Convert a list of quality report dicts to a DataFrame."""
    return pd.DataFrame(reports)


def print_quality_summary(reports: dict[str, Any] | list[dict[str, Any]]) -> None:
    """Print human-readable quality summary/summaries to stdout."""
    if isinstance(reports, dict):
        reports_list = [reports]
    else:
        reports_list = reports

    for report in reports_list:
        print(f"\n{'='*60}")
        print(f"  Quality Report: {report['dataset']}")
        print(f"  Run: {report['run_timestamp_utc']}")
        print(f"{'='*60}")
        print(f"  Total rows      : {report['total_rows']:>8,}")
        print(f"  Accepted rows   : {report['accepted_rows']:>8,}")
        print(f"  Rejected rows   : {report['rejected_rows']:>8,}")
        print(f"  Duplicate rows  : {report['duplicate_rows']:>8,}")
        print(f"  Missing values  : {report['missing_value_count']:>8,}")
        if report.get("date_range_start"):
            print(f"  Date range      : {report['date_range_start']} to {report['date_range_end']}")
        if report.get("district_count") is not None:
            print(f"  Districts       : {report['district_count']}")
        if report.get("commodity_count") is not None:
            print(f"  Commodities     : {report['commodity_count']}")
        if report.get("notes"):
            print(f"  Notes           : {report['notes']}")
        print(f"{'='*60}\n")
