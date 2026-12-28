"""
tests/conftest.py — Shared pytest fixtures for TerraPulse.

All fixtures use data from data/samples/ (synthetic only).
No real data is loaded here.
"""

from __future__ import annotations

import pathlib
import sys

import pandas as pd
import pytest

# Ensure src/ is on the path when running tests directly
_TESTS_DIR = pathlib.Path(__file__).resolve().parent
_PROJECT_ROOT = _TESTS_DIR.parent
_SRC_DIR = _PROJECT_ROOT / "src"
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

SAMPLES_DIR = _PROJECT_ROOT / "data" / "samples"


@pytest.fixture(scope="session")
def samples_dir() -> pathlib.Path:
    return SAMPLES_DIR


@pytest.fixture
def sample_weather_df() -> pd.DataFrame:
    """Synthetic weather_daily fixture — valid rows only."""
    return pd.DataFrame(
        {
            "district_id":       ["GNT", "GNT", "KRI", "KRI"],
            "district_name":     ["Guntur", "Guntur", "Krishna", "Krishna"],
            "date":              ["2020-06-01", "2020-06-02", "2020-06-01", "2020-06-02"],
            "source_id":         ["NASA_POWER"] * 4,
            "data_type":         ["gridded_model"] * 4,
            "latitude_queried":  [16.30, 16.30, 16.61, 16.61],
            "longitude_queried": [80.43, 80.43, 80.65, 80.65],
            "T2M":               [28.5, 29.1, 27.8, 30.2],
            "T2M_MAX":           [34.0, 35.2, 33.5, 36.0],
            "T2M_MIN":           [23.0, 24.1, 22.5, 25.0],
            "PRECTOTCORR":       [5.2, 0.0, 12.3, 0.5],
            "RH2M":              [78.0, 72.3, 81.0, 68.5],
            "WS10M":             [2.1, 3.4, 1.8, 4.2],
            "ALLSKY_SFC_SW_DWN": [5.3, 6.1, 4.8, 6.7],
        }
    )


@pytest.fixture
def sample_weather_df_with_issues(sample_weather_df) -> pd.DataFrame:
    """Weather fixture with injected anomalies for testing rejections."""
    df = sample_weather_df.copy()
    # Row with NASA POWER missing sentinel
    df.loc[len(df)] = {
        "district_id": "KNL", "district_name": "Kurnool",
        "date": "2020-06-01", "source_id": "NASA_POWER",
        "data_type": "gridded_model",
        "latitude_queried": 15.83, "longitude_queried": 78.04,
        "T2M": -999.0,  # sentinel
        "T2M_MAX": 38.0, "T2M_MIN": 28.0, "PRECTOTCORR": 0.0,
        "RH2M": 45.0, "WS10M": 2.0, "ALLSKY_SFC_SW_DWN": 7.0,
    }
    # Row with temperature out of physical bounds
    df.loc[len(df)] = {
        "district_id": "KNL", "district_name": "Kurnool",
        "date": "2020-06-03", "source_id": "NASA_POWER",
        "data_type": "gridded_model",
        "latitude_queried": 15.83, "longitude_queried": 78.04,
        "T2M": 75.0,  # physically impossible for AP
        "T2M_MAX": 80.0, "T2M_MIN": 60.0, "PRECTOTCORR": 0.0,
        "RH2M": 45.0, "WS10M": 2.0, "ALLSKY_SFC_SW_DWN": 7.0,
    }
    return df


@pytest.fixture
def sample_market_prices_df() -> pd.DataFrame:
    """Synthetic market prices fixture — valid rows."""
    return pd.DataFrame(
        {
            "district_id":      ["GNT", "GNT", "KRI", "KRI", "KNL"],
            "district_name":    ["Guntur", "Guntur", "Krishna", "Krishna", "Kurnool"],
            "market_name":      ["Guntur APMC", "Guntur APMC", "Vijayawada", "Vijayawada", "Kurnool APMC"],
            "date":             ["2020-10-01", "2020-10-02", "2020-10-01", "2020-10-02", "2020-10-01"],
            "commodity":        ["Chilli", "Chilli", "Paddy", "Paddy", "Groundnut"],
            "variety":          ["LCA-334", "LCA-334", "Common", "Common", "Bold"],
            "min_price":        [8000.0, 8200.0, 1400.0, 1420.0, 3800.0],
            "modal_price":      [9500.0, 9800.0, 1550.0, 1560.0, 4200.0],
            "max_price":        [11000.0, 11500.0, 1700.0, 1700.0, 4600.0],
            "arrivals_qt":      [500.0, 620.0, 1200.0, 1350.0, 300.0],
            "source_id":        ["CEDA_AGMARKNET"] * 5,
        }
    )


@pytest.fixture
def sample_market_prices_df_with_issues(sample_market_prices_df) -> pd.DataFrame:
    """Market prices fixture with injected violations."""
    df = sample_market_prices_df.copy()
    # Price ordering violation: min > modal
    df.loc[len(df)] = {
        "district_id": "GNT", "district_name": "Guntur",
        "market_name": "Guntur APMC", "date": "2020-10-05",
        "commodity": "Chilli", "variety": "LCA-334",
        "min_price": 12000.0, "modal_price": 9000.0, "max_price": 14000.0,
        "arrivals_qt": 100.0, "source_id": "CEDA_AGMARKNET",
    }
    # Duplicate row (same as first)
    df.loc[len(df)] = df.iloc[0].to_dict()
    return df


@pytest.fixture
def sample_crop_production_df() -> pd.DataFrame:
    """Synthetic crop production fixture — valid rows."""
    return pd.DataFrame(
        {
            "district_id":     ["GNT", "GNT", "KRI", "KRI", "KNL", "KNL"],
            "district_name":   ["Guntur", "Guntur", "Krishna", "Krishna", "Kurnool", "Kurnool"],
            "state_name":      ["Andhra Pradesh"] * 6,
            "fiscal_year":     ["2020-21", "2021-22", "2020-21", "2021-22", "2020-21", "2021-22"],
            "season":          ["Kharif", "Kharif", "Kharif", "Kharif", "Rabi", "Rabi"],
            "commodity":       ["Paddy", "Paddy", "Paddy", "Paddy", "Groundnut", "Groundnut"],
            "area_ha":         [120000.0, 125000.0, 95000.0, 98000.0, 45000.0, 43000.0],
            "production_mt":   [480000.0, 510000.0, 375000.0, 400000.0, 70000.0, 67000.0],
            "yield_kg_per_ha": [4000.0, 4080.0, 3947.0, 4082.0, 1556.0, 1558.0],
            "source_id":       ["OGD_MANUAL"] * 6,
        }
    )
