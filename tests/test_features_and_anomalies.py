"""
tests/test_features_and_anomalies.py — Unit tests for feature engineering, anomaly detection, and disruption logic.

Uses deterministic fixtures without database dependencies.
"""

from __future__ import annotations

import pandas as pd
import numpy as np
import pytest

from terrapulse.features.weather_features import (
    calculate_consecutive_dry_days,
    compute_daily_weather_features,
    compute_monthly_weather_features,
)
from terrapulse.features.market_features import compute_market_price_features
from terrapulse.anomalies.detector import (
    detect_weather_anomalies,
    detect_market_anomalies,
)
from terrapulse.disruptions.analyzer import analyze_disruption_events
from terrapulse.dashboard.app import get_summary, get_crops, get_disruptions


# ---------------------------------------------------------------------------
# 1. Feature Engineering Unit Tests
# ---------------------------------------------------------------------------

def test_calculate_consecutive_dry_days():
    # Sequence of rain values: 0, 0.5, 0, 10.0, 0, 0
    rain = pd.Series([0.0, 0.5, 0.0, 10.0, 0.0, 0.0])
    dry_counts = calculate_consecutive_dry_days(rain, threshold=1.0)
    assert dry_counts.tolist() == [1, 2, 3, 0, 1, 2]


def test_daily_weather_features_rolling_and_heat_stress():
    dates = pd.date_range("2021-05-01", periods=10, freq="D")
    df = pd.DataFrame({
        "district_id": ["GNT"] * 10,
        "observation_date": dates,
        "t2m": [30.0 + i * 0.5 for i in range(10)],
        "t2m_min": [25.0] * 10,
        "t2m_max": [35.0, 36.0, 37.0, 38.0, 39.0, 40.0, 37.0, 36.0, 38.5, 39.5],
        "precipitation_mm": [0.0, 5.0, 0.0, 0.0, 0.0, 20.0, 0.0, 0.0, 0.0, 0.0],
    })
    res = compute_daily_weather_features(df)

    assert "rain_7d_sum_mm" in res.columns
    assert "consecutive_dry_days" in res.columns
    assert "is_heat_stress_day" in res.columns
    assert "heat_degree_days" in res.columns

    # T2M_MAX = 39.0 at index 4 -> heat stress = 1, heat degree days = 1.0
    assert res.loc[4, "is_heat_stress_day"] == 1
    assert res.loc[4, "heat_degree_days"] == 1.0
    # T2M_MAX = 35.0 at index 0 -> heat stress = 0, heat degree days = 0.0
    assert res.loc[0, "is_heat_stress_day"] == 0
    assert res.loc[0, "heat_degree_days"] == 0.0


def test_monthly_weather_features_departure_categories():
    dates = pd.date_range("2020-01-01", periods=730, freq="D")  # 2 years
    np.random.seed(42)
    daily = pd.DataFrame({
        "district_id": ["GNT"] * 730,
        "observation_date": dates,
        "t2m": np.random.uniform(25.0, 35.0, 730),
        "t2m_min": np.random.uniform(20.0, 25.0, 730),
        "t2m_max": np.random.uniform(32.0, 42.0, 730),
        "precipitation_mm": np.random.exponential(3.0, 730),
        "relative_humidity_pct": np.random.uniform(50.0, 90.0, 730),
        "wind_speed_ms": np.random.uniform(1.0, 5.0, 730),
        "radiation_kwh_m2_day": np.random.uniform(4.0, 7.0, 730),
    })
    monthly = compute_monthly_weather_features(daily)
    assert len(monthly) == 24  # 24 months
    assert {"rain_departure_mm", "rain_departure_pct", "rain_category", "temp_anomaly_c"}.issubset(monthly.columns)
    assert set(monthly["rain_category"].unique()).issubset({"Large Deficit", "Deficit", "Normal", "Excess", "Large Excess"})


def test_market_price_features():
    df = pd.DataFrame({
        "district_id": ["GNT", "GNT", "GNT"],
        "market_name": ["Guntur APMC", "Guntur APMC", "Guntur APMC"],
        "commodity": ["Chilli", "Chilli", "Chilli"],
        "variety": ["LCA-334", "LCA-334", "LCA-334"],
        "observation_date": ["2022-01-10", "2022-02-10", "2022-03-10"],
        "min_price": [10000.0, 12000.0, 15000.0],
        "modal_price": [12000.0, 14000.0, 18000.0],
        "max_price": [14000.0, 16000.0, 20000.0],
        "arrivals_qt": [1000.0, 800.0, 500.0],
    })
    res = compute_market_price_features(df)
    assert len(res) == 3
    assert res.loc[1, "price_change_abs"] == 2000.0
    assert res.loc[1, "price_change_pct"] == round((2000.0 / 12000.0) * 100, 2)
    assert res.loc[2, "arrivals_change_pct"] == round(((500.0 - 800.0) / 800.0) * 100, 2)
    assert "price_robust_zscore" in res.columns


# ---------------------------------------------------------------------------
# 2. Anomaly Detection Unit Tests
# ---------------------------------------------------------------------------

def test_detect_weather_anomalies_triggers():
    monthly_df = pd.DataFrame([{
        "district_id": "GNT",
        "year": 2022,
        "month": 7,  # Kharif
        "year_month": "2022-07",
        "monthly_rain_mm": 15.0,
        "baseline_rain_mean": 120.0,
        "rain_departure_pct": -87.5,
        "rain_zscore": -2.3,
        "heavy_rain_days_count": 0,
        "monthly_mean_t2m_c": 33.5,
        "baseline_t2m_mean": 30.0,
        "temp_anomaly_c": 3.5,
        "temp_zscore": 2.5,
        "heat_stress_days_count": 22,
    }])
    anoms = detect_weather_anomalies(monthly_df)
    types = anoms["anomaly_type"].tolist()
    assert "RAINFALL_DEFICIT" in types
    assert "HEAT_STRESS" in types
    # Severe deficit and heat should both be High severity
    assert (anoms["severity"] == "High").all()


def test_detect_market_anomalies_triggers():
    market_df = pd.DataFrame([{
        "district_id": "KNL",
        "market_name": "Kurnool APMC",
        "commodity": "Cotton",
        "variety": "Long Staple",
        "observation_date": "2022-03-10",
        "modal_price": 11500.0,
        "series_median_price": 6800.0,
        "price_robust_zscore": 2.45,
        "price_change_pct": 35.0,
        "arrivals_qt": 200.0,
        "prev_arrivals_qt": 1000.0,
        "arrivals_change_pct": -80.0,
    }])
    anoms = detect_market_anomalies(market_df)
    types = anoms["anomaly_type"].tolist()
    assert "PRICE_SPIKE" in types
    assert "ARRIVAL_CONTRACTION" in types


# ---------------------------------------------------------------------------
# 3. Disruption Signal Integration Tests
# ---------------------------------------------------------------------------

def test_analyze_disruption_events_tiers():
    weather_anoms = pd.DataFrame([{
        "anomaly_id": "WTH_DEF_GNT_2022_10",
        "domain": "Weather",
        "district_id": "GNT",
        "market_name": None,
        "commodity": None,
        "observation_period": "2022-10",
        "anomaly_type": "RAINFALL_DEFICIT",
        "severity": "High",
        "explanation": "Severe deficit in GNT",
    }, {
        "anomaly_id": "WTH_DEF_ANT_2022_08",
        "domain": "Weather",
        "district_id": "ANT",
        "market_name": None,
        "commodity": None,
        "observation_period": "2022-08",
        "anomaly_type": "RAINFALL_DEFICIT",
        "severity": "High",
        "explanation": "Severe deficit in ANT",
    }])

    market_anoms = pd.DataFrame([{
        "anomaly_id": "MKT_SPIKE_GNT_CHI_2022_11",
        "domain": "Market",
        "district_id": "GNT",
        "market_name": "Guntur APMC",
        "commodity": "Chilli",
        "observation_period": "2022-11-10",
        "anomaly_type": "PRICE_SPIKE",
        "severity": "High",
        "explanation": "Price spiked at Guntur APMC",
    }])

    events = analyze_disruption_events(weather_anom_df=weather_anoms, market_anom_df=market_anoms)
    tiers = events["signal_tier"].tolist()

    # GNT has co-occurring weather + market shock -> MULTI_SIGNAL_OBSERVED
    assert "MULTI_SIGNAL_OBSERVED" in tiers
    # ANT has severe weather shock during Kharif but no market series -> WEATHER_CROP_VULNERABILITY
    assert "WEATHER_CROP_VULNERABILITY" in tiers


# ---------------------------------------------------------------------------
# 4. Dashboard Endpoints Smoke Tests
# ---------------------------------------------------------------------------

def test_dashboard_endpoints_smoke():
    summary = get_summary()
    assert summary["weather_records"] == 21920
    assert summary["crop_records"] == 63
    assert summary["market_records"] == 85
    assert len(summary["coverage"]) == 10

    crops = get_crops(district="GNT")
    assert isinstance(crops, list)
    if crops:
        assert crops[0]["district"] == "Guntur"

    disruptions = get_disruptions(tier="MULTI_SIGNAL_OBSERVED")
    assert isinstance(disruptions, list)
    assert len(disruptions) >= 1


# ---------------------------------------------------------------------------
# 5. Targeted Regression Tests for Confirmed Calculation Defects
# ---------------------------------------------------------------------------

def test_regression_rain_departure_pct_clamped_at_minus_100():
    """
    Regression Test for Issue 1:
    Rainfall cannot be negative. Rainfall departure percentage must never drop
    below -100.0% (e.g. -100.1%) even due to rounding artifacts of intermediate floats.
    """
    dates = pd.date_range("2020-01-01", periods=730, freq="D")
    daily = pd.DataFrame({
        "district_id": ["KNL"] * 730,
        "observation_date": dates,
        "t2m": [30.0] * 730,
        "t2m_min": [22.0] * 730,
        "t2m_max": [38.0] * 730,
        # Completely dry months in year 2 (zero rain) while year 1 had baseline rain
        "precipitation_mm": [2.4766 if d.year == 2020 else 0.0 for d in dates],
        "relative_humidity_pct": [60.0] * 730,
        "wind_speed_ms": [2.0] * 730,
        "radiation_kwh_m2_day": [5.5] * 730,
    })
    monthly = compute_monthly_weather_features(daily)
    min_departure = monthly["rain_departure_pct"].min()
    assert min_departure >= -100.0
    # Exactly zero rain with positive baseline must evaluate to exactly -100.0%
    zero_rain_months = monthly[monthly["monthly_rain_mm"] == 0.0]
    for _, r in zero_rain_months.iterrows():
        if r["baseline_rain_mean"] > 0:
            assert r["rain_departure_pct"] == -100.0


def test_regression_low_baseline_dry_month_not_flagged_as_drought():
    """
    Regression Test for Issues 2 & 3:
    In dry months (e.g., January in Kurnool with 2.3 mm vs 3.9 mm normal, deficit -41.4%),
    a small 1.6 mm difference with a non-significant Z-score (-0.26) must NOT trigger
    a severe or moderate drought anomaly.
    """
    dry_winter_df = pd.DataFrame([{
        "district_id": "KNL",
        "year": 2021,
        "month": 1,
        "year_month": "2021-01",
        "monthly_rain_mm": 2.3,
        "baseline_rain_mean": 3.9,
        "rain_departure_mm": -1.6,
        "rain_departure_pct": -41.4,
        "rain_zscore": -0.26,
        "heavy_rain_days_count": 0,
        "monthly_mean_t2m_c": 26.5,
        "baseline_t2m_mean": 26.0,
        "temp_anomaly_c": 0.5,
        "temp_zscore": 0.4,
        "heat_stress_days_count": 0,
    }])
    anoms = detect_weather_anomalies(dry_winter_df)
    # Must produce 0 anomalies (no deficit anomaly and no heat anomaly)
    deficit_anoms = anoms[anoms["anomaly_type"] == "RAINFALL_DEFICIT"]
    assert len(deficit_anoms) == 0


def test_regression_severity_consistency():
    """
    Regression Test for Issue 3:
    Verifies severity assignments are strictly consistent with evidentiary thresholds:
    - High requires deficit <= -60%, Z <= -1.5, and absolute shortfall >= 35 mm.
    - Medium requires deficit <= -40%, Z <= -1.0, and baseline >= 15 mm (or shortfall >= 20 mm).
    """
    df = pd.DataFrame([
        {
            # High severity candidate
            "district_id": "GNT",
            "year": 2022,
            "month": 7,
            "year_month": "2022-07",
            "monthly_rain_mm": 15.0,
            "baseline_rain_mean": 120.0,
            "rain_departure_mm": -105.0,
            "rain_departure_pct": -87.5,
            "rain_zscore": -2.1,
            "heavy_rain_days_count": 0,
            "monthly_mean_t2m_c": 31.0,
            "baseline_t2m_mean": 30.5,
            "temp_anomaly_c": 0.5,
            "temp_zscore": 0.3,
            "heat_stress_days_count": 2,
        },
        {
            # Medium severity candidate (moderate deficit)
            "district_id": "GNT",
            "year": 2022,
            "month": 8,
            "year_month": "2022-08",
            "monthly_rain_mm": 50.0,
            "baseline_rain_mean": 100.0,
            "rain_departure_mm": -50.0,
            "rain_departure_pct": -50.0,
            "rain_zscore": -1.2,
            "heavy_rain_days_count": 0,
            "monthly_mean_t2m_c": 30.0,
            "baseline_t2m_mean": 30.0,
            "temp_anomaly_c": 0.0,
            "temp_zscore": 0.0,
            "heat_stress_days_count": 0,
        }
    ])
    anoms = detect_weather_anomalies(df)
    july_anom = anoms[anoms["observation_period"] == "2022-07"]
    aug_anom = anoms[anoms["observation_period"] == "2022-08"]

    assert len(july_anom) == 1
    assert july_anom.iloc[0]["severity"] == "High"

    assert len(aug_anom) == 1
    assert aug_anom.iloc[0]["severity"] == "Medium"


def test_regression_market_first_observation_not_flagged_as_crash_or_spike():
    """
    Regression Test for Issue 4:
    Initial observation of a market time series has no prior observation (price_change_pct is NaN).
    It must NOT be flagged as a price crash or spike simply because of small sample robust z-scores.
    """
    market_df = pd.DataFrame([{
        "district_id": "KNL",
        "market_name": "Adoni APMC",
        "commodity": "Groundnut",
        "variety": "Local",
        "observation_date": "2020-03-15",
        "modal_price": 4200.0,
        "prev_modal_price": np.nan,
        "price_change_pct": np.nan,
        "series_median_price": 5400.0,
        "price_robust_zscore": -2.2,  # Low z-score due to small N
        "arrivals_qt": 1500.0,
        "prev_arrivals_qt": np.nan,
        "arrivals_change_pct": np.nan,
        "market_cadence": "seasonal",
        "is_consecutive_monthly": False,
        "is_consecutive_quarterly": False,
    }])
    anoms = detect_market_anomalies(market_df)
    assert len(anoms) == 0


def test_regression_disruption_temporal_proximity_and_crop_calendar():
    """
    Regression Test for Issue 5:
    1. Co-occurring weather shock (lag 0) is prioritized over lagged weather shocks (lag 2).
    2. Weather shocks occurring in districts/months without active crops are classified
       as WEATHER_ONLY_SIGNAL, not falsely attributed to inactive crops.
    """
    weather_anoms = pd.DataFrame([
        {
            "anomaly_id": "WTH_DEF_GNT_2022_09",
            "domain": "Weather",
            "district_id": "GNT",
            "market_name": None,
            "commodity": None,
            "observation_period": "2022-09",
            "anomaly_type": "RAINFALL_DEFICIT",
            "severity": "High",
            "explanation": "Lagged deficit 2 months prior",
        },
        {
            "anomaly_id": "WTH_DEF_GNT_2022_11",
            "domain": "Weather",
            "district_id": "GNT",
            "market_name": None,
            "commodity": None,
            "observation_period": "2022-11",
            "anomaly_type": "RAINFALL_DEFICIT",
            "severity": "High",
            "explanation": "Concurrent deficit",
        },
        {
            "anomaly_id": "WTH_DEF_PKM_2022_02",
            "domain": "Weather",
            "district_id": "PKM",
            "market_name": None,
            "commodity": None,
            "observation_period": "2022-02",  # February: Prakasam only has Kharif crops
            "anomaly_type": "RAINFALL_DEFICIT",
            "severity": "High",
            "explanation": "Dry spell in Prakasam",
        }
    ])

    market_anoms = pd.DataFrame([{
        "anomaly_id": "MKT_SPIKE_GNT_CHI_2022_11",
        "domain": "Market",
        "district_id": "GNT",
        "market_name": "Guntur APMC",
        "commodity": "Chilli",
        "observation_period": "2022-11-10",
        "anomaly_type": "PRICE_SPIKE",
        "severity": "High",
        "explanation": "Price spike at Guntur APMC",
    }])

    events = analyze_disruption_events(weather_anom_df=weather_anoms, market_anom_df=market_anoms)

    # Check GNT Chilli co-occurrence prioritized lag 0 over lag 2
    gnt_events = events[events["district_id"] == "GNT"]
    assert len(gnt_events) > 0
    multi_signal = gnt_events[gnt_events["signal_tier"] == "MULTI_SIGNAL_OBSERVED"]
    assert len(multi_signal) > 0
    assert multi_signal.iloc[0]["lag_months"] == 0
    assert multi_signal.iloc[0]["weather_period"] == "2022-11"

    # Check PKM February anomaly is WEATHER_ONLY_SIGNAL because PKM has no Rabi crops
    pkm_events = events[events["district_id"] == "PKM"]
    assert len(pkm_events) > 0
    assert (pkm_events["signal_tier"] == "WEATHER_ONLY_SIGNAL").all()

