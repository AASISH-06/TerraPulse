"""
terrapulse.cleaning.cleaner — Reusable cleaning and standardisation functions.

All functions are pure transformations: they accept a DataFrame and return
(cleaned_df, rejection_df). Rejected rows are never silently discarded —
each rejection record includes the original row, the rejection reason, and
the cleaning function that flagged it.

Design rules:
  - Do NOT replace missing values with zero.
  - Do NOT fabricate records to fill temporal gaps.
  - Do NOT silently drop rows — every removal must appear in the rejection log.
  - Preserve the original raw value in a _raw_<column> column when transforming.
"""

from __future__ import annotations

import logging
import re
from typing import Tuple

import numpy as np
import pandas as pd

from terrapulse.common.config import get_district_aliases, get_crop_aliases

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Type alias
# ---------------------------------------------------------------------------
CleanResult = Tuple[pd.DataFrame, pd.DataFrame]


# ---------------------------------------------------------------------------
# Rejection log helpers
# ---------------------------------------------------------------------------

def _make_rejection_row(row: pd.Series, reason: str, function_name: str) -> dict:
    return {
        **row.to_dict(),
        "_rejection_reason": reason,
        "_rejection_function": function_name,
    }


def _build_rejection_df(rows: list[dict]) -> pd.DataFrame:
    if not rows:
        return pd.DataFrame(
            columns=["_rejection_reason", "_rejection_function"]
        )
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# 1. Missing required columns
# ---------------------------------------------------------------------------

def check_required_columns(df: pd.DataFrame, required_columns: list[str]) -> CleanResult:
    """
    Return rows that have nulls in any of the required_columns, and clean rows that don't.

    Args:
        df               : Input DataFrame.
        required_columns : Column names that must be non-null.

    Returns:
        (clean_df, rejection_df)
    """
    fn = "check_required_columns"
    mask_bad = df[required_columns].isnull().any(axis=1)
    rejections = []
    for idx, row in df[mask_bad].iterrows():
        missing = [c for c in required_columns if pd.isnull(row[c])]
        rejections.append(
            _make_rejection_row(row, f"Null in required column(s): {missing}", fn)
        )
    return df[~mask_bad].copy(), _build_rejection_df(rejections)


# ---------------------------------------------------------------------------
# 2. Duplicate detection
# ---------------------------------------------------------------------------

def remove_duplicates(df: pd.DataFrame, subset: list[str]) -> CleanResult:
    """
    Identify and remove duplicate rows based on *subset* columns.
    Keeps the first occurrence; all subsequent duplicates go to rejection_df.

    Args:
        df     : Input DataFrame.
        subset : Columns that together define uniqueness.

    Returns:
        (clean_df, rejection_df)
    """
    fn = "remove_duplicates"
    duplicated_mask = df.duplicated(subset=subset, keep="first")
    rejections = []
    for idx, row in df[duplicated_mask].iterrows():
        rejections.append(
            _make_rejection_row(row, f"Duplicate key on columns: {subset}", fn)
        )
    return df[~duplicated_mask].copy(), _build_rejection_df(rejections)


# ---------------------------------------------------------------------------
# 3. Date parsing and validation
# ---------------------------------------------------------------------------

def parse_and_validate_dates(
    df: pd.DataFrame,
    date_column: str,
    date_format: str = "%Y-%m-%d",
    start_date: str = "2020-01-01",
    end_date: str = "2025-12-31",
) -> CleanResult:
    """
    Parse *date_column* to datetime, then reject rows outside [start_date, end_date].

    On parsing failure, the row is rejected with reason 'Invalid date format'.
    On out-of-range, the row is rejected with reason 'Date out of scope'.
    The original string value is preserved in _raw_<date_column>.

    Returns:
        (clean_df, rejection_df)
    """
    fn = "parse_and_validate_dates"
    df = df.copy()
    df[f"_raw_{date_column}"] = df[date_column]

    parsed = pd.to_datetime(df[date_column], format=date_format, errors="coerce")
    parse_fail_mask = parsed.isna() & df[date_column].notna()

    rejections = []
    for idx, row in df[parse_fail_mask].iterrows():
        rejections.append(
            _make_rejection_row(
                row,
                f"Invalid date format in column '{date_column}': '{row[date_column]}'",
                fn,
            )
        )

    df[date_column] = parsed
    df = df[~parse_fail_mask].copy()

    lo = pd.Timestamp(start_date)
    hi = pd.Timestamp(end_date)
    oor_mask = (df[date_column] < lo) | (df[date_column] > hi)
    for idx, row in df[oor_mask].iterrows():
        rejections.append(
            _make_rejection_row(
                row,
                f"Date {row[date_column].date()} outside scope [{start_date}, {end_date}]",
                fn,
            )
        )

    return df[~oor_mask].copy(), _build_rejection_df(rejections)


# ---------------------------------------------------------------------------
# 4. Fiscal year format validation
# ---------------------------------------------------------------------------

_FISCAL_YEAR_RE = re.compile(r"^\d{4}-\d{2}$")  # e.g. "2020-21"


def validate_fiscal_years(df: pd.DataFrame, fiscal_year_column: str) -> CleanResult:
    """
    Reject rows where the fiscal year column does not match YYYY-YY format.
    Also rejects fiscal years outside the 2020-25 scope.
    """
    fn = "validate_fiscal_years"
    rejections = []
    bad_mask = ~df[fiscal_year_column].astype(str).str.match(_FISCAL_YEAR_RE)

    for idx, row in df[bad_mask].iterrows():
        rejections.append(
            _make_rejection_row(
                row,
                f"Invalid fiscal year format: '{row[fiscal_year_column]}' (expected YYYY-YY)",
                fn,
            )
        )

    clean = df[~bad_mask].copy()

    # Range check: first component of YYYY-YY must be 2019..2024
    def _fy_in_scope(fy_str: str) -> bool:
        try:
            start_yr = int(str(fy_str).split("-")[0])
            return 2019 <= start_yr <= 2024
        except (ValueError, AttributeError):
            return False

    oor_mask = ~clean[fiscal_year_column].apply(_fy_in_scope)
    for idx, row in clean[oor_mask].iterrows():
        rejections.append(
            _make_rejection_row(
                row,
                f"Fiscal year '{row[fiscal_year_column]}' outside scope 2019-20 to 2024-25",
                fn,
            )
        )

    return clean[~oor_mask].copy(), _build_rejection_df(rejections)


# ---------------------------------------------------------------------------
# 5. Numeric range validation
# ---------------------------------------------------------------------------

WEATHER_BOUNDS: dict[str, tuple[float, float]] = {
    "T2M":      (-10.0, 55.0),   # °C — physically plausible for AP
    "T2M_MAX":  (-5.0,  60.0),
    "T2M_MIN":  (-15.0, 50.0),
    "PRECTOTCORR": (0.0, 500.0), # mm/day — extreme monsoon possible
    "RH2M":     (0.0,   100.0),  # %
    "WS10M":    (0.0,   60.0),   # m/s
    "ALLSKY_SFC_SW_DWN": (0.0, 12.0),  # kWh/m²/day
}


def validate_weather_ranges(
    df: pd.DataFrame,
    nasa_missing_value: float = -999.0,
) -> CleanResult:
    """
    Reject weather rows where any bounded parameter is outside physical limits
    or equals the NASA POWER missing-value sentinel (-999).

    Parameters are only checked if their column exists in df.
    Rows with the missing-value sentinel are flagged as 'Missing data sentinel',
    not dropped silently — the caller decides whether to impute or exclude.
    """
    fn = "validate_weather_ranges"
    rejections = []
    clean_mask = pd.Series(True, index=df.index)

    for col, (lo, hi) in WEATHER_BOUNDS.items():
        if col not in df.columns:
            continue
        numeric = pd.to_numeric(df[col], errors="coerce")

        sentinel_mask = numeric == nasa_missing_value
        for idx, row in df[sentinel_mask].iterrows():
            rejections.append(
                _make_rejection_row(
                    row, f"Column '{col}' contains NASA POWER missing-value sentinel (-999)", fn
                )
            )
        clean_mask &= ~sentinel_mask

        oor_mask = (numeric < lo) | (numeric > hi)
        for idx, row in df[oor_mask & ~sentinel_mask].iterrows():
            rejections.append(
                _make_rejection_row(
                    row, f"Column '{col}' value {row[col]} outside bounds [{lo}, {hi}]", fn
                )
            )
        clean_mask &= ~oor_mask

    return df[clean_mask].copy(), _build_rejection_df(rejections)


# ---------------------------------------------------------------------------
# 6. Market price logic checks
# ---------------------------------------------------------------------------

def validate_price_ordering(
    df: pd.DataFrame,
    min_col: str = "min_price",
    modal_col: str = "modal_price",
    max_col: str = "max_price",
) -> CleanResult:
    """
    Reject rows where min_price > modal_price or modal_price > max_price.

    Only applies where all three columns are present and non-null.
    """
    fn = "validate_price_ordering"
    cols = [min_col, modal_col, max_col]
    missing_cols = [c for c in cols if c not in df.columns]
    if missing_cols:
        logger.debug("Columns %s not found; skipping price ordering check.", missing_cols)
        return df.copy(), pd.DataFrame()

    subset = df[cols].apply(pd.to_numeric, errors="coerce")
    all_present_mask = subset.notna().all(axis=1)

    bad_mask = (
        (subset[min_col] > subset[modal_col]) |
        (subset[modal_col] > subset[max_col])
    ) & all_present_mask

    rejections = []
    for idx, row in df[bad_mask].iterrows():
        rejections.append(
            _make_rejection_row(
                row,
                f"Price ordering violation: min={row[min_col]} modal={row[modal_col]} max={row[max_col]}",
                fn,
            )
        )

    return df[~bad_mask].copy(), _build_rejection_df(rejections)


def validate_positive_prices(
    df: pd.DataFrame, price_columns: list[str] | None = None
) -> CleanResult:
    """Reject rows where any price column is ≤ 0."""
    fn = "validate_positive_prices"
    if price_columns is None:
        price_columns = [c for c in df.columns if "price" in c.lower() or "arrival" in c.lower()]

    rejections = []
    clean_mask = pd.Series(True, index=df.index)

    for col in price_columns:
        if col not in df.columns:
            continue
        numeric = pd.to_numeric(df[col], errors="coerce")
        bad = numeric <= 0
        for idx, row in df[bad & numeric.notna()].iterrows():
            rejections.append(
                _make_rejection_row(
                    row, f"Non-positive value in price column '{col}': {row[col]}", fn
                )
            )
        clean_mask &= ~(bad & numeric.notna())

    return df[clean_mask].copy(), _build_rejection_df(rejections)


# ---------------------------------------------------------------------------
# 7. Commodity and district name normalisation
# ---------------------------------------------------------------------------

def normalise_district_names(df: pd.DataFrame, district_column: str = "district") -> pd.DataFrame:
    """
    Map raw district name variants to canonical names using config/districts.yaml aliases.

    Rows whose district cannot be resolved are left with the original value;
    a boolean column '_district_mapped' indicates success.
    No rows are dropped here — use validate_in_scope() for scope enforcement.
    """
    alias_map = get_district_aliases()
    df = df.copy()
    df[f"_raw_{district_column}"] = df[district_column]
    df[district_column] = df[district_column].map(alias_map).fillna(df[district_column])
    df["_district_mapped"] = df[district_column].isin(
        {v for v in alias_map.values()}
    )
    unmapped_count = (~df["_district_mapped"]).sum()
    if unmapped_count:
        logger.warning(
            "%d row(s) have unmapped district names. "
            "Add aliases to config/districts.yaml if the districts are valid.",
            unmapped_count,
        )
    return df


def normalise_commodity_names(df: pd.DataFrame, commodity_column: str = "commodity") -> pd.DataFrame:
    """
    Map raw commodity name variants to canonical names using config/crops.yaml aliases.

    Leaves unresolved names unchanged; sets '_commodity_mapped' boolean column.
    """
    alias_map = get_crop_aliases()
    df = df.copy()
    df[f"_raw_{commodity_column}"] = df[commodity_column]
    df[commodity_column] = df[commodity_column].map(alias_map).fillna(df[commodity_column])
    df["_commodity_mapped"] = df[commodity_column].isin(
        {v for v in alias_map.values()}
    )
    unmapped_count = (~df["_commodity_mapped"]).sum()
    if unmapped_count:
        logger.warning(
            "%d row(s) have unmapped commodity names. "
            "Add aliases to config/crops.yaml if the commodities are valid.",
            unmapped_count,
        )
    return df


# ---------------------------------------------------------------------------
# 8. Scope enforcement
# ---------------------------------------------------------------------------

def validate_in_scope_districts(
    df: pd.DataFrame, district_column: str = "district"
) -> CleanResult:
    """Reject rows whose district is not in the in-scope canonical district list."""
    from terrapulse.common.config import get_in_scope_districts
    fn = "validate_in_scope_districts"
    in_scope = {d["canonical_name"] for d in get_in_scope_districts()}
    bad_mask = ~df[district_column].isin(in_scope)
    rejections = []
    for idx, row in df[bad_mask].iterrows():
        rejections.append(
            _make_rejection_row(
                row,
                f"District '{row[district_column]}' not in Phase 1 scope.",
                fn,
            )
        )
    return df[~bad_mask].copy(), _build_rejection_df(rejections)


def validate_in_scope_commodities(
    df: pd.DataFrame, commodity_column: str = "commodity"
) -> CleanResult:
    """Reject rows whose commodity is not in the in-scope canonical commodity list."""
    from terrapulse.common.config import get_in_scope_crops
    fn = "validate_in_scope_commodities"
    in_scope = {c["canonical_name"] for c in get_in_scope_crops()}
    bad_mask = ~df[commodity_column].isin(in_scope)
    rejections = []
    for idx, row in df[bad_mask].iterrows():
        rejections.append(
            _make_rejection_row(
                row,
                f"Commodity '{row[commodity_column]}' not in Phase 1 scope.",
                fn,
            )
        )
    return df[~bad_mask].copy(), _build_rejection_df(rejections)


# ---------------------------------------------------------------------------
# 9. Rejection log aggregation
# ---------------------------------------------------------------------------

def aggregate_rejections(frames: list[pd.DataFrame]) -> pd.DataFrame:
    """
    Concatenate multiple rejection DataFrames into a single audit log.
    Returns an empty DataFrame with the expected columns if no rejections exist.
    """
    non_empty = [f for f in frames if not f.empty]
    if not non_empty:
        return pd.DataFrame(columns=["_rejection_reason", "_rejection_function"])
    return pd.concat(non_empty, ignore_index=True)
