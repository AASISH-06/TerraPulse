"""
src/terrapulse/features/market_features.py — Feature engineering for agricultural market prices and arrivals.

Operates purely on available observed data without interpolation or synthesis.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def compute_market_price_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Compute price spreads, month-over-month percentage changes, and rolling benchmarks.
    Input must contain: ['district_id', 'market_name', 'commodity', 'variety',
                         'observation_date', 'min_price', 'modal_price', 'max_price', 'arrivals_qt']
    """
    out = df.copy()
    out["observation_date"] = pd.to_datetime(out["observation_date"])
    out = out.sort_values(
        ["market_name", "commodity", "variety", "observation_date"]
    ).reset_index(drop=True)

    # Price spread (intra-day or monthly reporting range)
    out["price_spread"] = (out["max_price"] - out["min_price"]).round(2)
    out["price_spread_pct"] = np.where(
        out["modal_price"] > 0,
        ((out["price_spread"] / out["modal_price"]) * 100.0).round(2),
        0.0,
    )

    # Series group key
    group_cols = ["market_name", "commodity", "variety"]
    grouped = out.groupby(group_cols)

    # Lagged modal price (previous observation in this series)
    out["prev_modal_price"] = grouped["modal_price"].shift(1)
    out["days_since_prev_obs"] = grouped["observation_date"].diff().dt.days

    # Month-over-month / observation-to-observation price change
    out["price_change_abs"] = (out["modal_price"] - out["prev_modal_price"]).round(2)
    out["price_change_pct"] = np.where(
        out["prev_modal_price"] > 0,
        ((out["price_change_abs"] / out["prev_modal_price"]) * 100.0).round(2),
        np.nan,
    )

    # Arrival percentage change (when previous observation exists and > 0)
    out["prev_arrivals_qt"] = grouped["arrivals_qt"].shift(1)
    out["arrivals_change_pct"] = np.where(
        (out["prev_arrivals_qt"].notna()) & (out["prev_arrivals_qt"] > 0),
        (((out["arrivals_qt"] - out["prev_arrivals_qt"]) / out["prev_arrivals_qt"]) * 100.0).round(2),
        np.nan,
    )

    # Observation interval classification
    out["is_consecutive_monthly"] = (out["days_since_prev_obs"] >= 20) & (out["days_since_prev_obs"] <= 45)
    out["is_consecutive_quarterly"] = (out["days_since_prev_obs"] >= 75) & (out["days_since_prev_obs"] <= 105)

    # Series-level baseline median and MAD (Median Absolute Deviation)
    medians = out.groupby(group_cols)["modal_price"].transform("median").round(2)
    out["series_median_price"] = medians

    # Compute MAD per series
    mads = []
    for _, row in out.iterrows():
        key = (row["market_name"], row["commodity"], row["variety"])
        series_prices = out[
            (out["market_name"] == key[0]) &
            (out["commodity"] == key[1]) &
            (out["variety"] == key[2])
        ]["modal_price"]
        med = float(np.median(series_prices))
        mad = float(np.median(np.abs(series_prices - med)))
        mads.append(round(mad, 2) if mad > 0 else 1.0)

    out["series_price_mad"] = mads
    out["price_robust_zscore"] = (
        0.6745 * (out["modal_price"] - out["series_median_price"]) / out["series_price_mad"]
    ).round(2)

    return out
