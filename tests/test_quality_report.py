"""
tests/test_quality_report.py — Unit tests for the quality report generator.
"""

import pandas as pd
import pytest

from terrapulse.validation.quality_report import generate_quality_report, reports_to_dataframe


def test_quality_report_basic(sample_weather_df, sample_weather_df_with_issues):
    # Treat sample_weather_df_with_issues as "raw" and sample_weather_df as "clean"
    raw = sample_weather_df_with_issues
    clean = sample_weather_df
    rejected = raw.iloc[len(clean):].copy()
    rejected["_rejection_reason"] = "Test rejection"
    rejected["_rejection_function"] = "test"

    report = generate_quality_report(
        dataset_name="weather_daily",
        raw_df=raw,
        clean_df=clean,
        rejection_df=rejected,
        date_column="date",
        district_column="district_name",
    )

    assert report["dataset"] == "weather_daily"
    assert report["total_rows"] == len(raw)
    assert report["accepted_rows"] == len(clean)
    assert report["rejected_rows"] == len(rejected)
    assert report["date_range_start"] is not None
    assert report["date_range_end"] is not None
    assert report["district_count"] >= 2


def test_quality_report_empty_dataframe():
    report = generate_quality_report(
        dataset_name="empty_test",
        raw_df=pd.DataFrame(),
        clean_df=pd.DataFrame(),
        rejection_df=pd.DataFrame(),
    )
    assert report["total_rows"] == 0
    assert report["accepted_rows"] == 0
    assert report["rejected_rows"] == 0


def test_reports_to_dataframe():
    reports = [
        generate_quality_report(
            dataset_name="test_ds",
            raw_df=pd.DataFrame({"a": [1]}),
            clean_df=pd.DataFrame({"a": [1]}),
            rejection_df=pd.DataFrame(),
        )
    ]
    df = reports_to_dataframe(reports)
    assert isinstance(df, pd.DataFrame)
    assert "dataset" in df.columns
    assert df.iloc[0]["dataset"] == "test_ds"


def test_report_has_run_id_and_timestamp():
    report = generate_quality_report(
        "ds", pd.DataFrame(), pd.DataFrame(), pd.DataFrame()
    )
    assert "run_id" in report
    assert "run_timestamp_utc" in report
    assert len(report["run_id"]) == 36  # UUID format
