"""
src/terrapulse/disruptions/analyzer.py — Disruption event analysis and cross-domain signal integration.

Combines weather anomalies, crop calendar context, and APMC market signals without fabricating causality.
Distinguishes multi-signal observed disruptions from single-domain signals with strict temporal and geographic bounds.
"""

from __future__ import annotations

from typing import Any
import pandas as pd

# Active agronomic biological and marketing cycle months per commodity in AP
COMMODITY_ACTIVE_MONTHS = {
    "Chilli": [7, 8, 9, 10, 11, 12, 1, 2, 3, 4],       # Jul-Sep transplanting, Oct-Dec fruiting, Jan-Apr picking/arrivals
    "Cotton": [6, 7, 8, 9, 10, 11, 12, 1, 2, 3],       # Jun-Jul sowing, Sep-Nov boll formation, Oct-Mar arrivals
    "Groundnut": [6, 7, 8, 9, 10, 11, 12, 1, 2, 3, 4], # Jun-Nov Kharif rainfed; Nov-Apr Rabi irrigated
    "Paddy": [6, 7, 8, 9, 10, 11, 12, 1, 2, 3, 4, 5],  # Sarva Kharif (Jun-Dec) & Dalwa Rabi (Dec-May) dual seasons
    "Tomato": [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12], # Continuous vegetable flush in Madanapalle / Chittoor
}

# Empirical crop production catalog by district and season (from DES AP data)
DISTRICT_SEASON_CROPS = {
    "ANT": {"Kharif": ["Groundnut"], "Rabi": ["Groundnut"]},
    "CHT": {"Kharif": ["Tomato"], "Rabi": ["Groundnut", "Tomato"]},
    "EGD": {"Kharif": ["Paddy"], "Rabi": ["Paddy"]},
    "GNT": {"Kharif": ["Chilli", "Cotton", "Maize", "Paddy"], "Rabi": ["Paddy"]},
    "KDP": {"Kharif": ["Groundnut", "Red Gram"], "Rabi": []},
    "KRI": {"Kharif": ["Paddy"], "Rabi": ["Paddy"]},
    "KNL": {"Kharif": ["Cotton", "Groundnut", "Maize"], "Rabi": ["Groundnut", "Red Gram"]},
    "NEL": {"Kharif": ["Paddy"], "Rabi": ["Paddy"]},
    "PRA": {"Kharif": ["Chilli", "Cotton", "Maize"], "Rabi": []},
    "WGD": {"Kharif": ["Maize", "Paddy"], "Rabi": ["Paddy"]},
}


def analyze_disruption_events(
    weather_anom_df: pd.DataFrame,
    market_anom_df: pd.DataFrame,
    crop_prod_df: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """
    Integrate weather anomalies and market anomalies into explainable disruption events.
    Strictly separates:
      - MULTI_SIGNAL_OBSERVED: Co-occurring weather shock + market price/arrival shock in same district/window
      - WEATHER_CROP_VULNERABILITY: Severe weather shock during active crop season for crops verified in that district
      - MARKET_ONLY_SIGNAL: Price/arrival shock without concurrent local weather anomaly
      - WEATHER_ONLY_SIGNAL: Significant weather shock in district without active crop calendar
    """
    events: list[dict[str, Any]] = []

    mkt_anoms = market_anom_df.copy()
    if not mkt_anoms.empty:
        mkt_anoms["obs_period_ym"] = mkt_anoms["observation_period"].str[:7]

    wth_anoms = weather_anom_df.copy()
    wth_anoms["obs_period_ym"] = wth_anoms["observation_period"].str[:7]

    matched_mkt_ids = set()
    matched_wth_ids = set()

    # 1. Multi-signal matching in districts with APMC price series (GNT, KNL, KRI, CHT)
    for _, mkt in mkt_anoms.iterrows():
        dist_id = mkt["district_id"]
        comm = mkt["commodity"]
        period_ym = mkt["obs_period_ym"]
        mkt_id = mkt["anomaly_id"]

        m_year, m_month = int(period_ym[:4]), int(period_ym[5:7])

        # Prioritize temporal proximity: concurrent month (offset 0), then 1 month prior, then 2 months prior
        candidate_lags = []
        for offset in range(3):
            cur_m = m_month - offset
            cur_y = m_year
            if cur_m <= 0:
                cur_m += 12
                cur_y -= 1
            candidate_lags.append((offset, f"{cur_y:04d}-{cur_m:02d}"))

        matched_wth = None
        match_lag = 0

        # Verify whether commodity is agronomically active
        active_months = COMMODITY_ACTIVE_MONTHS.get(comm, list(range(1, 13)))

        for offset, cand_period in candidate_lags:
            cand_month = int(cand_period[5:7])
            # Only link weather anomaly if it occurred during the crop's active biological/marketing cycle
            if cand_month not in active_months:
                continue

            cand_matches = wth_anoms[
                (wth_anoms["district_id"] == dist_id) &
                (wth_anoms["obs_period_ym"] == cand_period)
            ]
            if not cand_matches.empty:
                # Prefer High severity anomaly if present in candidate month
                matched_wth = cand_matches.sort_values(
                    by="severity", ascending=False
                ).iloc[0]
                match_lag = offset
                break

        if matched_wth is not None:
            matched_mkt_ids.add(mkt_id)
            wth_id = matched_wth["anomaly_id"]
            matched_wth_ids.add(wth_id)

            # Plausible mechanism explanation
            w_type = matched_wth["anomaly_type"]
            m_type = mkt["anomaly_type"]
            lag_desc = "concurrent month" if match_lag == 0 else f"{match_lag} month(s) preceding"

            is_aligned_mechanism = (
                (w_type in ["RAINFALL_DEFICIT", "HEAT_STRESS", "PROLONGED_DRY_SPELL"] and m_type in ["PRICE_SPIKE", "ARRIVAL_CONTRACTION"])
                or (w_type == "RAINFALL_EXCESS" and m_type in ["PRICE_CRASH", "ARRIVAL_CONTRACTION"])
            )

            disclaimer_suffix = (
                "Agronomically plausible supply-side disruption mechanism."
                if is_aligned_mechanism
                else "Notice: Price movement occurred alongside weather anomaly; external trade or quality factors may dominate."
            )

            events.append({
                "event_id": f"DISRUPT_{dist_id}_{comm[:3].upper()}_{period_ym.replace('-', '_')}",
                "signal_tier": "MULTI_SIGNAL_OBSERVED",
                "district_id": dist_id,
                "commodity": comm,
                "market_name": mkt["market_name"],
                "period": period_ym,
                "weather_period": matched_wth["obs_period_ym"],
                "lag_months": match_lag,
                "weather_anomaly_type": w_type,
                "weather_severity": matched_wth["severity"],
                "market_anomaly_type": m_type,
                "market_severity": mkt["severity"],
                "composite_severity": "High" if ("High" in [matched_wth["severity"], mkt["severity"]]) else "Medium",
                "evidence_summary": (
                    f"Co-occurring weather shock ({w_type}, {lag_desc}) and market shock ({m_type}) for {comm} in {dist_id}. "
                    f"Market: {mkt['explanation']} Weather: {matched_wth['explanation']}"
                ),
                "scientific_disclaimer": (
                    f"Statistical correlation observed. {disclaimer_suffix} "
                    "Does not prove exclusive causality; field loss verification required."
                ),
            })
        else:
            # Market anomaly without local weather shock
            events.append({
                "event_id": f"MKT_ONLY_{dist_id}_{comm[:3].upper()}_{period_ym.replace('-', '_')}",
                "signal_tier": "MARKET_ONLY_SIGNAL",
                "district_id": dist_id,
                "commodity": comm,
                "market_name": mkt["market_name"],
                "period": period_ym,
                "weather_period": None,
                "lag_months": None,
                "weather_anomaly_type": "None",
                "weather_severity": "None",
                "market_anomaly_type": mkt["anomaly_type"],
                "market_severity": mkt["severity"],
                "composite_severity": mkt["severity"],
                "evidence_summary": (
                    f"Market disruption observed at {mkt['market_name']} without concurrent local weather shock. "
                    f"{mkt['explanation']}"
                ),
                "scientific_disclaimer": (
                    "Market signal only. Likely driven by interstate arrivals, broad macroeconomic factors, or festive demand."
                ),
            })

    # 2. Weather shocks during active crop seasons in major producing districts
    high_wth = wth_anoms[
        (wth_anoms["severity"] == "High") &
        (~wth_anoms["anomaly_id"].isin(matched_wth_ids))
    ]

    for _, wth in high_wth.iterrows():
        dist_id = wth["district_id"]
        period_ym = wth["obs_period_ym"]
        m = int(period_ym[5:7])
        season = "Kharif" if 6 <= m <= 11 else ("Rabi" if m in [12, 1, 2, 3] else "Summer/Off-season")

        # Determine which crops are actually grown in this district during this season
        dist_crops = DISTRICT_SEASON_CROPS.get(dist_id, {}).get(season, [])
        has_active_crops = len(dist_crops) > 0
        has_market_data = dist_id in ["GNT", "KNL", "KRI", "CHT"]

        tier = "WEATHER_CROP_VULNERABILITY" if has_active_crops else "WEATHER_ONLY_SIGNAL"
        crop_label = ", ".join(dist_crops) if has_active_crops else "None recorded in season"

        events.append({
            "event_id": f"WTH_VULN_{dist_id}_{period_ym.replace('-', '_')}",
            "signal_tier": tier,
            "district_id": dist_id,
            "commodity": crop_label,
            "market_name": "No APMC price series in warehouse" if not has_market_data else "No concurrent market shock",
            "period": period_ym,
            "weather_period": period_ym,
            "lag_months": 0,
            "weather_anomaly_type": wth["anomaly_type"],
            "weather_severity": wth["severity"],
            "market_anomaly_type": "No Market Anomaly",
            "market_severity": "None",
            "composite_severity": "High" if tier == "WEATHER_CROP_VULNERABILITY" else "Medium",
            "evidence_summary": (
                f"Severe {wth['anomaly_type']} in {dist_id} during {season} ({period_ym}). "
                f"Target district crops: {crop_label}. {wth['explanation']}"
            ),
            "scientific_disclaimer": (
                "Meteorological shock identified during verified cropping season. "
                "In-field ground-truth survey required to confirm actual crop damage."
            ),
        })

    return pd.DataFrame(events)
