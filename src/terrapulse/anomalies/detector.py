"""
src/terrapulse/anomalies/detector.py — Explainable agricultural anomaly detection.

Detects meteorological anomalies (rainfall deficit/excess, heat stress, prolonged dry spells)
and market anomalies (price spikes/crashes, arrival shifts) using robust statistical baselines.
All anomaly thresholds are explicit, configurable, and non-destructive.
"""

from __future__ import annotations

from typing import Any
import pandas as pd


def detect_weather_anomalies(
    monthly_df: pd.DataFrame,
    daily_df: pd.DataFrame | None = None,
    deficit_threshold_pct: float = -40.0,
    excess_threshold_pct: float = 50.0,
    temp_anomaly_threshold_c: float = 1.2,
    min_zscore: float = 1.0,
) -> pd.DataFrame:
    """
    Detect meteorological anomalies from monthly feature records.
    Requires statistical significance (Z-score) and agronomic relevance
    to avoid triggering on tiny 1-2 mm dry-season rainfall variations.
    """
    anomalies: list[dict[str, Any]] = []

    for _, row in monthly_df.iterrows():
        dist_id = row["district_id"]
        period = row["year_month"]
        year = int(row["year"])
        month = int(row["month"])

        # 1. Rainfall Deficit Anomaly
        # In agro-meteorology, percentage deficit on near-zero baseline is noisy.
        # Deficit requires BOTH percentage departure AND statistical significance (Z-score),
        # plus meaningful baseline rainfall (>=15mm) or absolute shortfall >= 20mm.
        rain_dep_pct = float(row["rain_departure_pct"])
        rain_z = float(row["rain_zscore"])
        baseline_rain = float(row["baseline_rain_mean"])
        rain_dep_mm = float(row["rain_departure_mm"]) if "rain_departure_mm" in row and pd.notna(row["rain_departure_mm"]) else (float(row["monthly_rain_mm"]) - baseline_rain)
        is_crop_season = month in [6, 7, 8, 9, 10, 11, 12, 1, 2, 3]

        has_meaningful_baseline = (baseline_rain >= 15.0) or (abs(rain_dep_mm) >= 20.0)
        is_deficit = (
            is_crop_season
            and has_meaningful_baseline
            and (rain_dep_pct <= deficit_threshold_pct)
            and (rain_z <= -min_zscore)
        )

        if is_deficit:
            # High severity requires severe percentage departure, strong z-score, and substantial volumetric shortfall
            severity = "High" if (rain_dep_pct <= -60.0 and rain_z <= -1.5 and abs(rain_dep_mm) >= 35.0) else "Medium"
            anomalies.append({
                "anomaly_id": f"WTH_DEF_{dist_id}_{period.replace('-', '_')}",
                "domain": "Weather",
                "district_id": dist_id,
                "market_name": None,
                "commodity": None,
                "observation_period": period,
                "anomaly_type": "RAINFALL_DEFICIT",
                "severity": severity,
                "metric_name": "rain_departure_pct",
                "observed_value": round(float(row["monthly_rain_mm"]), 1),
                "baseline_value": round(baseline_rain, 1),
                "departure_pct": round(rain_dep_pct, 1),
                "z_score": round(rain_z, 2),
                "explanation": (
                    f"Rainfall deficit of {rain_dep_pct:.1f}% ({row['monthly_rain_mm']:.1f} mm vs "
                    f"6-year baseline of {baseline_rain:.1f} mm; absolute shortfall: {abs(rain_dep_mm):.1f} mm; "
                    f"Z-score: {rain_z:.2f}) in district {dist_id} during month {month}."
                ),
            })

        # 2. Rainfall Excess Anomaly
        # Requires percentage excess, positive Z-score, and significant absolute precipitation (>= 100 mm)
        obs_rain = float(row["monthly_rain_mm"])
        is_excess = (
            rain_dep_pct >= excess_threshold_pct
            and rain_z >= min_zscore
            and obs_rain >= 100.0
        )
        if is_excess:
            severity = (
                "High"
                if ((rain_dep_pct >= 80.0 and rain_z >= 1.75 and obs_rain >= 150.0) or
                    (row["heavy_rain_days_count"] >= 3 and obs_rain >= 150.0))
                else "Medium"
            )
            anomalies.append({
                "anomaly_id": f"WTH_EXC_{dist_id}_{period.replace('-', '_')}",
                "domain": "Weather",
                "district_id": dist_id,
                "market_name": None,
                "commodity": None,
                "observation_period": period,
                "anomaly_type": "RAINFALL_EXCESS",
                "severity": severity,
                "metric_name": "rain_departure_pct",
                "observed_value": round(obs_rain, 1),
                "baseline_value": round(baseline_rain, 1),
                "departure_pct": round(rain_dep_pct, 1),
                "z_score": round(rain_z, 2),
                "explanation": (
                    f"Rainfall excess of +{rain_dep_pct:.1f}% ({obs_rain:.1f} mm vs "
                    f"baseline {baseline_rain:.1f} mm; {int(row['heavy_rain_days_count'])} heavy rain days >=50mm; "
                    f"Z-score: {rain_z:.2f}) in district {dist_id}."
                ),
            })

        # 3. Heat Stress Anomaly
        # Must be statistically elevated above normal for that specific calendar month
        temp_anom = float(row["temp_anomaly_c"])
        temp_z = float(row["temp_zscore"])
        heat_days = int(row["heat_stress_days_count"])

        is_heat_anomaly = (
            (temp_anom >= temp_anomaly_threshold_c and temp_z >= 1.0)
            or (heat_days >= 12 and temp_z >= 1.0)
        )
        if is_heat_anomaly:
            severity = (
                "High"
                if ((temp_anom >= 2.0 and temp_z >= 1.5) or (heat_days >= 18 and temp_z >= 1.25))
                else "Medium"
            )
            anomalies.append({
                "anomaly_id": f"WTH_HEAT_{dist_id}_{period.replace('-', '_')}",
                "domain": "Weather",
                "district_id": dist_id,
                "market_name": None,
                "commodity": None,
                "observation_period": period,
                "anomaly_type": "HEAT_STRESS",
                "severity": severity,
                "metric_name": "temp_anomaly_c",
                "observed_value": round(float(row["monthly_mean_t2m_c"]), 2),
                "baseline_value": round(float(row["baseline_t2m_mean"]), 2),
                "departure_pct": round(float((temp_anom / row["baseline_t2m_mean"]) * 100), 1) if row["baseline_t2m_mean"] > 0 else 0.0,
                "z_score": round(temp_z, 2),
                "explanation": (
                    f"Mean temperature +{temp_anom:.2f}°C above 6-year monthly baseline "
                    f"({row['monthly_mean_t2m_c']:.2f}°C vs {row['baseline_t2m_mean']:.2f}°C; Z-score: {temp_z:.2f}) with "
                    f"{heat_days} heat stress days (T2M_MAX >= 38°C) in district {dist_id}."
                ),
            })

    # 4. Prolonged Dry Spell from daily features (if provided)
    if daily_df is not None:
        dry_spells = daily_df[
            (daily_df["consecutive_dry_days"] >= 21) &
            (daily_df["observation_date"].dt.month.isin([6, 7, 8, 9, 10]))
        ]
        # Take the peak of each spell per district and month
        if not dry_spells.empty:
            for (dist_id, ym), grp in dry_spells.groupby(["district_id", dry_spells["observation_date"].dt.to_period("M").astype(str)]):
                max_dry = int(grp["consecutive_dry_days"].max())
                anomalies.append({
                    "anomaly_id": f"WTH_DRY_{dist_id}_{ym.replace('-', '_')}",
                    "domain": "Weather",
                    "district_id": dist_id,
                    "market_name": None,
                    "commodity": None,
                    "observation_period": ym,
                    "anomaly_type": "PROLONGED_DRY_SPELL",
                    "severity": "High" if max_dry >= 28 else "Medium",
                    "metric_name": "consecutive_dry_days",
                    "observed_value": max_dry,
                    "baseline_value": 7.0,  # Expected dry run
                    "departure_pct": round(((max_dry - 7.0) / 7.0) * 100.0, 1),
                    "z_score": round((max_dry - 7.0) / 4.0, 2),
                    "explanation": (
                        f"Prolonged dry spell of {max_dry} consecutive days without significant rain (<1mm) "
                        f"during critical Kharif crop growth period in district {dist_id} ({ym})."
                    ),
                })

    WEATHER_ANOM_COLUMNS = [
        "anomaly_id", "domain", "district_id", "market_name", "commodity",
        "observation_period", "anomaly_type", "severity", "metric_name",
        "observed_value", "baseline_value", "departure_pct", "z_score", "explanation"
    ]
    return pd.DataFrame(anomalies) if anomalies else pd.DataFrame(columns=WEATHER_ANOM_COLUMNS)


def detect_market_anomalies(
    market_df: pd.DataFrame,
    price_change_threshold_pct: float = 25.0,
    robust_zscore_threshold: float = 1.75,
    arrival_drop_threshold_pct: float = -50.0,
) -> pd.DataFrame:
    """
    Detect price spikes/drops and arrival disruptions from market feature records.
    Requires verified preceding observations to evaluate spikes and crashes.
    """
    anomalies: list[dict[str, Any]] = []

    for _, row in market_df.iterrows():
        dist_id = row["district_id"]
        market = row["market_name"]
        commodity = row["commodity"]
        variety = row.get("variety", "General")
        date_str = str(row["observation_date"])[:10]
        period = date_str[:7]

        modal_price = float(row["modal_price"])
        series_median = float(row.get("series_median_price", modal_price))
        robust_z = float(row.get("price_robust_zscore", 0.0))
        pct_change = row.get("price_change_pct")
        days = row.get("days_since_prev_obs")

        # Determine interval context
        if pd.isna(pct_change):
            # First observation of series: Cannot be a spike or crash from previous observation.
            # Only flag if extreme statistical outlier across the entire series.
            if abs(robust_z) >= 2.5:
                anomalies.append({
                    "anomaly_id": f"MKT_OUTLIER_{dist_id}_{commodity[:3].upper()}_{date_str.replace('-', '_')}",
                    "domain": "Market",
                    "district_id": dist_id,
                    "market_name": market,
                    "commodity": commodity,
                    "observation_period": date_str,
                    "anomaly_type": "HISTORICAL_PRICE_OUTLIER",
                    "severity": "Medium",
                    "metric_name": "modal_price",
                    "observed_value": modal_price,
                    "baseline_value": series_median,
                    "departure_pct": round(((modal_price - series_median) / series_median) * 100.0, 1) if series_median > 0 else 0.0,
                    "z_score": robust_z,
                    "explanation": (
                        f"Initial series observation of {commodity} ({variety}) at {market} of Rs {modal_price:,.0f}/quintal "
                        f"is an extreme statistical outlier (robust Z-score: {robust_z:.2f} relative to series median Rs {series_median:,.0f})."
                    ),
                })
            continue

        pct_chg_val = float(pct_change)
        days_val = int(days) if pd.notna(days) else 30
        if days_val <= 45:
            interval_label = "month-over-month (consecutive monthly)"
        elif days_val <= 105:
            interval_label = f"quarter-over-quarter (~{days_val} days)"
        else:
            interval_label = f"inter-seasonal shift ({days_val} days elapsed)"

        # 1. Price Spike
        is_spike = (
            (pct_chg_val >= price_change_threshold_pct and robust_z >= 1.0)
            or (pct_chg_val >= 35.0)
            or (robust_z >= 2.0 and pct_chg_val >= 15.0)
        )
        if is_spike:
            severity = "High" if (pct_chg_val >= 40.0 or robust_z >= 2.25) else "Medium"
            anomalies.append({
                "anomaly_id": f"MKT_SPIKE_{dist_id}_{commodity[:3].upper()}_{date_str.replace('-', '_')}",
                "domain": "Market",
                "district_id": dist_id,
                "market_name": market,
                "commodity": commodity,
                "observation_period": date_str,
                "anomaly_type": "PRICE_SPIKE",
                "severity": severity,
                "metric_name": "modal_price",
                "observed_value": modal_price,
                "baseline_value": series_median,
                "departure_pct": round(((modal_price - series_median) / series_median) * 100.0, 1) if series_median > 0 else 0.0,
                "z_score": robust_z,
                "explanation": (
                    f"Modal price of {commodity} ({variety}) at {market} spiked to Rs {modal_price:,.0f}/quintal "
                    f"(+{pct_chg_val:.1f}% {interval_label}; robust Z-score: {robust_z:.2f} relative to series median Rs {series_median:,.0f})."
                ),
            })

        # 2. Price Crash
        is_crash = (
            (pct_chg_val <= -price_change_threshold_pct and robust_z <= -1.0)
            or (pct_chg_val <= -35.0)
            or (robust_z <= -2.0 and pct_chg_val <= -15.0)
        )
        if is_crash:
            severity = "High" if (pct_chg_val <= -40.0 or robust_z <= -2.25) else "Medium"
            anomalies.append({
                "anomaly_id": f"MKT_CRASH_{dist_id}_{commodity[:3].upper()}_{date_str.replace('-', '_')}",
                "domain": "Market",
                "district_id": dist_id,
                "market_name": market,
                "commodity": commodity,
                "observation_period": date_str,
                "anomaly_type": "PRICE_CRASH",
                "severity": severity,
                "metric_name": "modal_price",
                "observed_value": modal_price,
                "baseline_value": series_median,
                "departure_pct": round(((modal_price - series_median) / series_median) * 100.0, 1) if series_median > 0 else 0.0,
                "z_score": robust_z,
                "explanation": (
                    f"Modal price of {commodity} ({variety}) at {market} fell sharply to Rs {modal_price:,.0f}/quintal "
                    f"({pct_chg_val:.1f}% {interval_label}; robust Z-score: {robust_z:.2f} relative to series median Rs {series_median:,.0f})."
                ),
            })

        # 3. Arrival Contraction
        arr_chg = row.get("arrivals_change_pct")
        if pd.notna(arr_chg) and float(arr_chg) <= arrival_drop_threshold_pct and row.get("arrivals_qt", 0) > 0 and days_val <= 60:
            severity = "High" if float(arr_chg) <= -70.0 else "Medium"
            anomalies.append({
                "anomaly_id": f"MKT_ARR_{dist_id}_{commodity[:3].upper()}_{date_str.replace('-', '_')}",
                "domain": "Market",
                "district_id": dist_id,
                "market_name": market,
                "commodity": commodity,
                "observation_period": date_str,
                "anomaly_type": "ARRIVAL_CONTRACTION",
                "severity": severity,
                "metric_name": "arrivals_qt",
                "observed_value": float(row["arrivals_qt"]),
                "baseline_value": float(row.get("prev_arrivals_qt", row["arrivals_qt"])),
                "departure_pct": round(float(arr_chg), 1),
                "z_score": -1.5,
                "explanation": (
                    f"Market arrivals for {commodity} at {market} dropped by {abs(float(arr_chg)):.1f}% "
                    f"to {row['arrivals_qt']:,.0f} quintals {interval_label}."
                ),
            })

    MKT_ANOM_COLUMNS = [
        "anomaly_id", "domain", "district_id", "market_name", "commodity",
        "observation_period", "anomaly_type", "severity", "metric_name",
        "observed_value", "baseline_value", "departure_pct", "z_score", "explanation"
    ]
    return pd.DataFrame(anomalies) if anomalies else pd.DataFrame(columns=MKT_ANOM_COLUMNS)
