"""
tests/test_schemas.py — Unit tests for terrapulse.validation.schemas.
"""

import pandas as pd
import pytest

from terrapulse.validation.schemas import SchemaValidator, ALL_SCHEMAS


class TestSchemaRegistry:
    def test_all_seven_schemas_present(self):
        expected = {
            "district_master", "weather_daily", "crop_production",
            "market_prices", "weather_alerts", "data_sources", "data_quality"
        }
        assert expected.issubset(set(ALL_SCHEMAS.keys()))

    def test_invalid_schema_name_raises(self):
        with pytest.raises(ValueError, match="Unknown schema"):
            SchemaValidator("nonexistent_schema")


class TestWeatherDailySchema:
    def test_valid_df_passes(self, sample_weather_df):
        validator = SchemaValidator("weather_daily")
        clean, rejected = validator.validate(sample_weather_df)
        assert len(rejected) == 0
        assert len(clean) == len(sample_weather_df)

    def test_invalid_source_id_rejected(self, sample_weather_df):
        df = sample_weather_df.copy()
        df.loc[0, "source_id"] = "INVENTED_SOURCE"
        _, rejected = SchemaValidator("weather_daily").validate(df)
        assert len(rejected) >= 1
        assert "INVENTED_SOURCE" in rejected.iloc[0]["_rejection_reason"]

    def test_out_of_bounds_latitude_rejected(self, sample_weather_df):
        df = sample_weather_df.copy()
        df.loc[0, "latitude_queried"] = 45.0  # Outside AP bounds
        _, rejected = SchemaValidator("weather_daily").validate(df)
        assert len(rejected) >= 1

    def test_null_required_column_rejected(self, sample_weather_df):
        df = sample_weather_df.copy()
        df.loc[0, "district_id"] = None
        _, rejected = SchemaValidator("weather_daily").validate(df)
        assert len(rejected) >= 1

    def test_unique_key_columns(self):
        validator = SchemaValidator("weather_daily")
        keys = validator.get_unique_key_columns()
        assert "district_id" in keys
        assert "date" in keys


class TestCropProductionSchema:
    def test_valid_df_passes(self, sample_crop_production_df):
        validator = SchemaValidator("crop_production")
        clean, rejected = validator.validate(sample_crop_production_df)
        assert len(rejected) == 0

    def test_invalid_season_rejected(self, sample_crop_production_df):
        df = sample_crop_production_df.copy()
        df.loc[0, "season"] = "Monsoon"  # Not in allowed values
        _, rejected = SchemaValidator("crop_production").validate(df)
        assert len(rejected) >= 1

    def test_negative_area_rejected(self, sample_crop_production_df):
        df = sample_crop_production_df.copy()
        df.loc[0, "area_ha"] = -100.0
        _, rejected = SchemaValidator("crop_production").validate(df)
        assert len(rejected) >= 1


class TestMarketPricesSchema:
    def test_valid_df_passes(self, sample_market_prices_df):
        validator = SchemaValidator("market_prices")
        clean, rejected = validator.validate(sample_market_prices_df)
        assert len(rejected) == 0

    def test_negative_price_rejected(self, sample_market_prices_df):
        df = sample_market_prices_df.copy()
        df.loc[0, "min_price"] = -500.0
        _, rejected = SchemaValidator("market_prices").validate(df)
        assert len(rejected) >= 1


class TestMissingRequiredColumnRaisesError:
    def test_missing_column_raises_value_error(self):
        # A DataFrame missing 'district_id' should raise ValueError, not silently skip
        df = pd.DataFrame({"date": ["2020-01-01"], "source_id": ["NASA_POWER"]})
        validator = SchemaValidator("weather_daily")
        with pytest.raises(ValueError, match="missing required columns"):
            validator.validate(df)
