"""
tests/test_cleaner.py — Unit tests for terrapulse.cleaning.cleaner.

All tests use synthetic fixtures from conftest.py — no real data is loaded.
"""

import pandas as pd
import pytest

from terrapulse.cleaning.cleaner import (
    check_required_columns,
    remove_duplicates,
    parse_and_validate_dates,
    validate_fiscal_years,
    validate_weather_ranges,
    validate_price_ordering,
    validate_positive_prices,
    normalise_district_names,
    normalise_commodity_names,
    validate_in_scope_districts,
    validate_in_scope_commodities,
    aggregate_rejections,
)


class TestRequiredColumns:
    def test_all_present(self, sample_weather_df):
        clean, rejected = check_required_columns(sample_weather_df, ["district_id", "date"])
        assert len(rejected) == 0
        assert len(clean) == len(sample_weather_df)

    def test_null_values_rejected(self):
        df = pd.DataFrame({"a": [1, None, 3], "b": ["x", "y", "z"]})
        clean, rejected = check_required_columns(df, ["a"])
        assert len(clean) == 2
        assert len(rejected) == 1
        assert "a" in rejected.iloc[0]["_rejection_reason"]

    def test_rejection_has_metadata(self):
        df = pd.DataFrame({"a": [None], "b": ["x"]})
        _, rejected = check_required_columns(df, ["a"])
        assert "_rejection_reason" in rejected.columns
        assert "_rejection_function" in rejected.columns


class TestDuplicateRemoval:
    def test_no_duplicates(self, sample_weather_df):
        clean, rejected = remove_duplicates(sample_weather_df, subset=["district_id", "date"])
        assert len(rejected) == 0

    def test_duplicate_detected(self, sample_market_prices_df_with_issues):
        clean, rejected = remove_duplicates(
            sample_market_prices_df_with_issues,
            subset=["district_id", "date", "commodity", "market_name"]
        )
        assert len(rejected) >= 1
        assert "Duplicate key" in rejected.iloc[0]["_rejection_reason"]

    def test_keeps_first_occurrence(self):
        df = pd.DataFrame({"id": [1, 1, 2], "val": ["a", "b", "c"]})
        clean, _ = remove_duplicates(df, subset=["id"])
        assert len(clean) == 2
        assert clean.iloc[0]["val"] == "a"


class TestDateValidation:
    def test_valid_dates_pass(self, sample_weather_df):
        clean, rejected = parse_and_validate_dates(
            sample_weather_df, "date", start_date="2020-01-01", end_date="2025-12-31"
        )
        assert len(rejected) == 0

    def test_invalid_date_rejected(self):
        df = pd.DataFrame({"date": ["2020-13-01", "2020-06-01"]})
        clean, rejected = parse_and_validate_dates(df, "date")
        assert len(rejected) == 1
        assert "Invalid date format" in rejected.iloc[0]["_rejection_reason"]

    def test_out_of_range_date_rejected(self):
        df = pd.DataFrame({"date": ["2015-01-01", "2020-06-01"]})
        clean, rejected = parse_and_validate_dates(
            df, "date", start_date="2020-01-01", end_date="2025-12-31"
        )
        assert len(rejected) == 1
        assert "outside scope" in rejected.iloc[0]["_rejection_reason"]

    def test_raw_value_preserved(self):
        df = pd.DataFrame({"date": ["2020-06-01"]})
        clean, _ = parse_and_validate_dates(df, "date")
        assert "_raw_date" in clean.columns


class TestFiscalYearValidation:
    def test_valid_fiscal_years(self, sample_crop_production_df):
        clean, rejected = validate_fiscal_years(sample_crop_production_df, "fiscal_year")
        assert len(rejected) == 0

    def test_bad_format_rejected(self):
        df = pd.DataFrame({"fiscal_year": ["2020-2021", "2020-21"]})
        clean, rejected = validate_fiscal_years(df, "fiscal_year")
        assert len(rejected) == 1

    def test_out_of_scope_year_rejected(self):
        df = pd.DataFrame({"fiscal_year": ["2015-16", "2020-21"]})
        clean, rejected = validate_fiscal_years(df, "fiscal_year")
        assert len(rejected) == 1
        assert "outside scope" in rejected.iloc[0]["_rejection_reason"]


class TestWeatherRanges:
    def test_valid_weather_passes(self, sample_weather_df):
        clean, rejected = validate_weather_ranges(sample_weather_df)
        assert len(rejected) == 0

    def test_missing_sentinel_rejected(self, sample_weather_df_with_issues):
        _, rejected = validate_weather_ranges(sample_weather_df_with_issues)
        sentinel_rejections = rejected[rejected["_rejection_reason"].str.contains("sentinel")]
        assert len(sentinel_rejections) >= 1

    def test_out_of_range_temperature_rejected(self, sample_weather_df_with_issues):
        _, rejected = validate_weather_ranges(sample_weather_df_with_issues)
        oor_rejections = rejected[rejected["_rejection_reason"].str.contains("outside bounds")]
        assert len(oor_rejections) >= 1


class TestPriceOrdering:
    def test_valid_prices_pass(self, sample_market_prices_df):
        clean, rejected = validate_price_ordering(sample_market_prices_df)
        assert len(rejected) == 0

    def test_price_violation_rejected(self, sample_market_prices_df_with_issues):
        _, rejected = validate_price_ordering(sample_market_prices_df_with_issues)
        violations = rejected[rejected["_rejection_reason"].str.contains("Price ordering")]
        assert len(violations) >= 1

    def test_missing_columns_handled_gracefully(self):
        df = pd.DataFrame({"a": [1, 2]})  # No price columns
        clean, rejected = validate_price_ordering(df)
        assert len(rejected) == 0

    def test_positive_prices(self, sample_market_prices_df):
        clean, rejected = validate_positive_prices(sample_market_prices_df)
        assert len(rejected) == 0

    def test_zero_price_rejected(self):
        df = pd.DataFrame({
            "min_price": [0.0], "modal_price": [100.0], "max_price": [200.0]
        })
        _, rejected = validate_positive_prices(df, price_columns=["min_price"])
        assert len(rejected) == 1


class TestNameNormalisation:
    def test_district_normalisation(self):
        df = pd.DataFrame({"district": ["KRISHNA", "W.Godavari", "Cuddapah", "UnknownDistrict"]})
        result = normalise_district_names(df)
        assert result.loc[0, "district"] == "Krishna"
        assert result.loc[1, "district"] == "West Godavari"
        assert result.loc[2, "district"] == "Kadapa"
        # Unknown should be left as-is
        assert result.loc[3, "district"] == "UnknownDistrict"
        assert not bool(result.loc[3, "_district_mapped"])

    def test_commodity_normalisation(self):
        df = pd.DataFrame({"commodity": ["Dhan", "Kapas", "Tamatar", "UnknownCrop"]})
        result = normalise_commodity_names(df)
        assert result.loc[0, "commodity"] == "Paddy"
        assert result.loc[1, "commodity"] == "Cotton"
        assert result.loc[2, "commodity"] == "Tomato"
        assert not bool(result.loc[3, "_commodity_mapped"])

    def test_raw_value_preserved_on_normalisation(self):
        df = pd.DataFrame({"district": ["KRISHNA"]})
        result = normalise_district_names(df)
        assert "_raw_district" in result.columns
        assert result.loc[0, "_raw_district"] == "KRISHNA"


class TestScopeValidation:
    def test_in_scope_districts_pass(self, sample_weather_df):
        clean, rejected = validate_in_scope_districts(sample_weather_df, "district_name")
        assert len(rejected) == 0

    def test_out_of_scope_district_rejected(self):
        df = pd.DataFrame({"district_name": ["Hyderabad", "Guntur"]})
        clean, rejected = validate_in_scope_districts(df, "district_name")
        assert len(rejected) == 1
        assert "Hyderabad" in rejected.iloc[0]["_rejection_reason"]

    def test_in_scope_commodities_pass(self, sample_market_prices_df):
        clean, rejected = validate_in_scope_commodities(sample_market_prices_df, "commodity")
        assert len(rejected) == 0

    def test_out_of_scope_commodity_rejected(self):
        df = pd.DataFrame({"commodity": ["Wheat", "Chilli"]})
        clean, rejected = validate_in_scope_commodities(df, "commodity")
        assert len(rejected) == 1
        assert "Wheat" in rejected.iloc[0]["_rejection_reason"]


class TestRejectionAggregation:
    def test_empty_frames_produce_empty_result(self):
        result = aggregate_rejections([pd.DataFrame(), pd.DataFrame()])
        assert result.empty

    def test_aggregation_concatenates(self):
        df1 = pd.DataFrame({"_rejection_reason": ["r1"], "_rejection_function": ["f1"]})
        df2 = pd.DataFrame({"_rejection_reason": ["r2"], "_rejection_function": ["f2"]})
        result = aggregate_rejections([df1, df2])
        assert len(result) == 2
