"""
src/terrapulse/features/weather_features.py — Feature engineering for daily, monthly, and seasonal weather.

Provides pure functions operating on pandas DataFrames for easy unit testing.
All calculations preserve physical units and explicit, configurable thresholds.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

# Documented thresholds
DRY_DAY_THRESHOLD_MM = 1.0        # Daily precipitation < 1.0 mm is considered a dry day
HEAVY_RAIN_THRESHOLD_MM = 50.0    # Daily precipitation >= 50.0 mm is heavy rainfall
HEAT_STRESS_TEMP_C = 38.0         # T2M_MAX >= 38.0 °C (ICAR/CRIDA benchmark for semi-arid tropics; experimental)


def calculate_consecutive_dry_days(precip_series: pd.Series, threshold: float = DRY_DAY_THRESHOLD_MM) -> pd.Series:
    """
    Compute running count of consecutive dry days.
    Resets to 0 whenever daily precipitation >= threshold.
    """
    is_dry = (precip_series < threshold).astype(int)
    counts = []
    current = 0
    for dry in is_dry:
        if dry:
            current += 1
        else:
            current = 0
        counts.append(current)
    return pd.Series(counts, index=precip_series.index)


def compute_daily_weather_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Compute rolling metrics, dry spells, and heat-stress flags on daily weather records.
    Input must contain: ['district_id', 'observation_date', 't2m', 't2m_min', 't2m_max', 'precipitation_mm']
    """
    out = df.copy()
    out["observation_date"] = pd.to_datetime(out["observation_date"])
    out = out.sort_values(["district_id", "observation_date"]).reset_index(drop=True)

    # Grouped rolling calculations per district
    grouped = out.groupby("district_id")

    # 7-day and 30-day cumulative precipitation
    out["rain_7d_sum_mm"] = grouped["precipitation_mm"].transform(
        lambda s: s.rolling(window=7, min_periods=1).sum().round(2)
    )
    out["rain_30d_sum_mm"] = grouped["precipitation_mm"].transform(
        lambda s: s.rolling(window=30, min_periods=1).sum().round(2)
    )

    # 7-day rolling mean temperature
    out["t2m_7d_mean_c"] = grouped["t2m"].transform(
        lambda s: s.rolling(window=7, min_periods=1).mean().round(2)
    )

    # Consecutive dry days
    out["consecutive_dry_days"] = grouped["precipitation_mm"].transform(
        calculate_consecutive_dry_days
    )

    # Heat stress indicators
    out["is_heat_stress_day"] = (out["t2m_max"] >= HEAT_STRESS_TEMP_C).astype(int)
    out["heat_degree_days"] = np.maximum(0.0, out["t2m_max"] - HEAT_STRESS_TEMP_C).round(2)

    # Heavy rain indicator
    out["is_heavy_rain_day"] = (out["precipitation_mm"] >= HEAVY_RAIN_THRESHOLD_MM).astype(int)

    return out


def compute_monthly_weather_features(daily_df: pd.DataFrame) -> pd.DataFrame:
    """
    Aggregate daily weather into monthly totals, means, and calculate departures
    from the empirical 2020-2025 monthly baseline.
    """
    df = daily_df.copy()
    df["observation_date"] = pd.to_datetime(df["observation_date"])
    df["year"] = df["observation_date"].dt.year
    df["month"] = df["observation_date"].dt.month
    df["year_month"] = df["observation_date"].dt.to_period("M").astype(str)

    # Ensure daily indicators are present
    if "is_heat_stress_day" not in df.columns:
        df = compute_daily_weather_features(df)

    agg_funcs = {
        "precipitation_mm": "sum",
        "t2m": ["mean", "min", "max"],
        "t2m_min": "min",
        "t2m_max": "max",
        "relative_humidity_pct": "mean",
        "wind_speed_ms": "mean",
        "radiation_kwh_m2_day": "mean",
        "is_heat_stress_day": "sum",
        "heat_degree_days": "sum",
        "consecutive_dry_days": "max",
        "is_heavy_rain_day": "sum",
    }

    monthly = df.groupby(["district_id", "year", "month", "year_month"]).agg(agg_funcs)
    # Flatten multi-level columns
    monthly.columns = [
        "monthly_rain_mm",
        "monthly_mean_t2m_c",
        "monthly_min_mean_t2m_c",
        "monthly_max_mean_t2m_c",
        "monthly_abs_min_t2m_c",
        "monthly_abs_max_t2m_c",
        "monthly_mean_rh_pct",
        "monthly_mean_ws_ms",
        "monthly_mean_radiation",
        "heat_stress_days_count",
        "heat_degree_days_sum",
        "max_consecutive_dry_days",
        "heavy_rain_days_count",
    ]
    monthly = monthly.reset_index()

    # Round aggregations
    monthly["monthly_rain_mm"] = monthly["monthly_rain_mm"].round(2)
    monthly["monthly_mean_t2m_c"] = monthly["monthly_mean_t2m_c"].round(2)
    monthly["monthly_abs_min_t2m_c"] = monthly["monthly_abs_min_t2m_c"].round(2)
    monthly["monthly_abs_max_t2m_c"] = monthly["monthly_abs_max_t2m_c"].round(2)
    monthly["monthly_mean_rh_pct"] = monthly["monthly_mean_rh_pct"].round(2)
    monthly["monthly_mean_ws_ms"] = monthly["monthly_mean_ws_ms"].round(2)
    monthly["monthly_mean_radiation"] = monthly["monthly_mean_radiation"].round(3)
    monthly["heat_degree_days_sum"] = monthly["heat_degree_days_sum"].round(2)

    # Compute empirical 6-year baseline per (district_id, month)
    baseline = monthly.groupby(["district_id", "month"]).agg(
        baseline_rain_mean=("monthly_rain_mm", "mean"),
        baseline_rain_std=("monthly_rain_mm", "std"),
        baseline_t2m_mean=("monthly_mean_t2m_c", "mean"),
        baseline_t2m_std=("monthly_mean_t2m_c", "std"),
    ).reset_index()

    baseline["baseline_rain_std"] = baseline["baseline_rain_std"].fillna(1.0)
    baseline["baseline_t2m_std"] = baseline["baseline_t2m_std"].fillna(0.5)

    merged = monthly.merge(baseline, on=["district_id", "month"], how="left")

    # Departures and Z-scores
    raw_rain_dep_mm = merged["monthly_rain_mm"] - merged["baseline_rain_mean"]
    merged["rain_departure_mm"] = raw_rain_dep_mm.round(2)

    # Calculate percentage departure directly from unrounded difference.
    # Physically, rainfall departure cannot be below -100.0% (zero rainfall = -100.0% departure).
    raw_dep_pct = np.where(
        merged["baseline_rain_mean"] > 1.0,
        (raw_rain_dep_mm / merged["baseline_rain_mean"]) * 100.0,
        0.0,
    )
    merged["rain_departure_pct"] = np.clip(raw_dep_pct, -100.0, None).round(1)

    merged["rain_zscore"] = (
        (merged["monthly_rain_mm"] - merged["baseline_rain_mean"]) / (merged["baseline_rain_std"] + 1e-6)
    ).round(2)

    merged["temp_anomaly_c"] = (merged["monthly_mean_t2m_c"] - merged["baseline_t2m_mean"]).round(2)
    merged["temp_zscore"] = (
        (merged["monthly_mean_t2m_c"] - merged["baseline_t2m_mean"]) / (merged["baseline_t2m_std"] + 1e-6)
    ).round(2)

    # Categorize rainfall anomaly using adapted IMD threshold benchmarks
    # Note: IMD uses +/-19% for Normal, -20% to -59% for Deficit, <=-60% for Large Deficit,
    # +20% to +59% for Excess, >=+60% for Large Excess.
    def categorize_rain(dep_pct: float) -> str:
        if dep_pct <= -60.0:
            return "Large Deficit"
        elif dep_pct <= -20.0:
            return "Deficit"
        elif dep_pct >= 60.0:
            return "Large Excess"
        elif dep_pct >= 20.0:
            return "Excess"
        else:
            return "Normal"

    merged["rain_category"] = merged["rain_departure_pct"].apply(categorize_rain)

    return merged
