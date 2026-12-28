"""
tests/test_db_integration.py — Integration tests against live MySQL terrapulse_db.

Tests are skipped if TERRAPULSE_DB_PASSWORD is not set in the environment.
"""

from __future__ import annotations

import os
import pytest
import mysql.connector
import pandas as pd

from scripts.query_analysis import (
    get_connection,
    query_yield_trends,
    query_weather_crop_join,
    query_price_seasonality,
    query_coverage,
)

PASSWORD = os.getenv("TERRAPULSE_DB_PASSWORD")
requires_db = pytest.mark.skipif(
    not PASSWORD,
    reason="TERRAPULSE_DB_PASSWORD environment variable not set; skipping live DB tests",
)


@pytest.fixture(scope="module")
def db_conn():
    if not PASSWORD:
        pytest.skip("TERRAPULSE_DB_PASSWORD not set")
    conn = get_connection(PASSWORD)
    yield conn
    conn.close()


@requires_db
class TestDatabaseIntegrity:
    def test_districts_table(self, db_conn):
        cursor = db_conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM districts")
        count = cursor.fetchone()[0]
        assert count == 13

    def test_data_sources_table(self, db_conn):
        cursor = db_conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM data_sources")
        count = cursor.fetchone()[0]
        assert count == 6

    def test_weather_daily_counts_and_nulls(self, db_conn):
        cursor = db_conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM weather_daily")
        count = cursor.fetchone()[0]
        assert count == 21920

        # Check for null values in critical columns
        cursor.execute("""
            SELECT COUNT(*) FROM weather_daily
            WHERE t2m IS NULL
               OR precipitation_mm IS NULL
               OR relative_humidity_pct IS NULL
               OR wind_speed_ms IS NULL
               OR radiation_kwh_m2_day IS NULL
        """)
        nulls = cursor.fetchone()[0]
        assert nulls == 0

    def test_crop_production_counts_and_units(self, db_conn):
        cursor = db_conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM crop_production")
        count = cursor.fetchone()[0]
        assert count == 63

        # Verify unit distribution: Cotton in Bales, others in Tonnes
        cursor.execute("""
            SELECT commodity, production_unit, COUNT(*)
            FROM crop_production
            GROUP BY commodity, production_unit
        """)
        rows = cursor.fetchall()
        for comm, unit, _ in rows:
            if comm == "Cotton":
                assert unit == "Bales"
            else:
                assert unit == "Tonnes"

        # Verify no negative values
        cursor.execute("""
            SELECT COUNT(*) FROM crop_production
            WHERE area_ha < 0 OR production_value < 0 OR yield_kg_per_ha < 0
        """)
        negatives = cursor.fetchone()[0]
        assert negatives == 0

    def test_market_prices_metadata_and_ordering(self, db_conn):
        cursor = db_conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM market_prices")
        count = cursor.fetchone()[0]
        assert count == 85

        # Check that metadata fields are populated
        cursor.execute("""
            SELECT COUNT(*) FROM market_prices
            WHERE price_unit IS NULL OR aggregation_period IS NULL
        """)
        null_metadata = cursor.fetchone()[0]
        assert null_metadata == 0

        # Verify prices ordering
        cursor.execute("""
            SELECT COUNT(*) FROM market_prices
            WHERE min_price > modal_price OR modal_price > max_price
        """)
        ordering_violations = cursor.fetchone()[0]
        assert ordering_violations == 0


@requires_db
class TestAnalyticalQueries:
    def test_query_yield_trends(self, db_conn):
        df = query_yield_trends(db_conn)
        assert isinstance(df, pd.DataFrame)
        assert len(df) == 63
        assert {"district", "commodity", "fiscal_year", "yield_kg_per_ha"}.issubset(df.columns)

    def test_query_weather_crop_join(self, db_conn):
        df = query_weather_crop_join(db_conn)
        assert isinstance(df, pd.DataFrame)
        assert len(df) == 63
        assert {"district", "fiscal_year", "commodity", "annual_avg_t2m", "annual_total_rain_mm"}.issubset(df.columns)

    def test_query_price_seasonality(self, db_conn):
        df = query_price_seasonality(db_conn)
        assert isinstance(df, pd.DataFrame)
        assert len(df) > 0
        assert {"commodity", "market_name", "avg_modal_price", "price_unit", "aggregation_period"}.issubset(df.columns)

    def test_query_coverage(self, db_conn):
        df = query_coverage(db_conn)
        assert isinstance(df, pd.DataFrame)
        assert len(df) == 10  # 10 in-scope districts
        assert {"district", "has_weather", "has_crop", "has_prices"}.issubset(df.columns)
