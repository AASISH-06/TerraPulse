"""
scripts/audit_db.py — Read-only database audit for TerraPulse.

Verifies row counts, FK integrity, date ranges, duplicate keys,
missing-value rates, district coverage, and source references.

Usage (set env vars first):
    $env:TERRAPULSE_DB_PASSWORD="<password>"
    python scripts/audit_db.py
"""

import os, sys
from pathlib import Path
from getpass import getpass
import mysql.connector

ROOT = Path(__file__).resolve().parent.parent
DB_CONFIG = {
    "host": os.getenv("TERRAPULSE_DB_HOST", "localhost"),
    "port": int(os.getenv("TERRAPULSE_DB_PORT", "3306")),
    "user": os.getenv("TERRAPULSE_DB_USER", "root"),
    "password": os.getenv("TERRAPULSE_DB_PASSWORD", ""),
    "database": "terrapulse_db",
}

def q(cursor, sql, params=None):
    cursor.execute(sql, params or ())
    return cursor.fetchall()

def h(title):
    print(f"\n{'='*60}")
    print(f"  {title}")
    print(f"{'='*60}")

def main():
    pwd = os.getenv("TERRAPULSE_DB_PASSWORD", "")
    if not pwd:
        from getpass import getpass
        pwd = getpass("MySQL password: ")
    DB_CONFIG["password"] = pwd

    conn = mysql.connector.connect(**DB_CONFIG)
    cur = conn.cursor(dictionary=True)

    h("1. TABLE ROW COUNTS")
    tables = ["districts", "data_sources", "weather_daily",
              "crop_production", "market_prices"]
    for t in tables:
        rows = q(cur, f"SELECT COUNT(*) AS n FROM {t}")
        print(f"  {t:<22} : {rows[0]['n']:>8,} rows")

    h("2. SCHEMA — SHOW CREATE (summary)")
    for t in tables:
        cur.execute(f"SHOW CREATE TABLE {t}")
        row = cur.fetchone()
        ddl = (list(row.values())[1] if row else "").split("\n")
        # Print first and key-constraint lines only
        key_lines = [l.strip() for l in ddl if any(
            k in l.upper() for k in ("PRIMARY", "UNIQUE", "FOREIGN", "KEY"))]
        print(f"\n  -- {t}")
        for l in key_lines[:6]:
            print(f"     {l}")

    h("3. WEATHER_DAILY — integrity")
    rows = q(cur, """
        SELECT
          COUNT(*)                                    AS total,
          COUNT(DISTINCT district_id)                 AS districts,
          MIN(observation_date)                       AS date_min,
          MAX(observation_date)                       AS date_max,
          SUM(t2m IS NULL)                            AS null_t2m,
          SUM(precipitation_mm IS NULL)               AS null_prec,
          SUM(relative_humidity_pct IS NULL)          AS null_rh,
          SUM(wind_speed_ms IS NULL)                  AS null_ws,
          SUM(radiation_kwh_m2_day IS NULL)           AS null_rad
        FROM weather_daily
    """)
    for k, v in rows[0].items():
        print(f"  {k:<30}: {v}")

    # Duplicate (district_id, date)
    dups = q(cur, """
        SELECT COUNT(*) AS dup_groups FROM (
            SELECT district_id, observation_date
            FROM weather_daily
            GROUP BY district_id, observation_date
            HAVING COUNT(*) > 1
        ) x
    """)
    print(f"  {'duplicate (district,date) groups':<30}: {dups[0]['dup_groups']}")

    # FK orphans
    orph_w = q(cur, """
        SELECT COUNT(*) AS orphans FROM weather_daily w
        LEFT JOIN districts d ON w.district_id = d.district_id
        WHERE d.district_id IS NULL
    """)
    print(f"  {'FK orphans (no districts row)':<30}: {orph_w[0]['orphans']}")

    src_orph_w = q(cur, """
        SELECT COUNT(*) AS orphans FROM weather_daily w
        LEFT JOIN data_sources s ON w.source_id = s.source_id
        WHERE s.source_id IS NULL
    """)
    print(f"  {'FK orphans (no data_sources row)':<30}: {src_orph_w[0]['orphans']}")

    # district breakdown
    print("\n  Per-district record counts:")
    dist_cts = q(cur, """
        SELECT d.canonical_name, COUNT(*) AS n,
               MIN(w.observation_date) AS d_min,
               MAX(w.observation_date) AS d_max
        FROM weather_daily w
        JOIN districts d ON w.district_id = d.district_id
        GROUP BY d.canonical_name
        ORDER BY d.canonical_name
    """)
    for r in dist_cts:
        print(f"    {r['canonical_name']:<20} {r['n']:>5} rows  "
              f"({r['d_min']} -> {r['d_max']})")

    h("4. CROP_PRODUCTION — integrity")
    rows = q(cur, """
        SELECT
          COUNT(*)                           AS total,
          COUNT(DISTINCT district_id)        AS districts,
          COUNT(DISTINCT commodity)          AS commodities,
          COUNT(DISTINCT fiscal_year)        AS fiscal_years,
          SUM(area_ha IS NULL)               AS null_area,
          SUM(production_value IS NULL)      AS null_production,
          SUM(yield_kg_per_ha IS NULL)       AS null_yield
        FROM crop_production
    """)
    for k, v in rows[0].items():
        print(f"  {k:<30}: {v}")

    dup_cp = q(cur, """
        SELECT COUNT(*) AS dup_groups FROM (
            SELECT district_id, fiscal_year, season, commodity
            FROM crop_production
            GROUP BY district_id, fiscal_year, season, commodity
            HAVING COUNT(*) > 1
        ) x
    """)
    print(f"  {'duplicate key groups':<30}: {dup_cp[0]['dup_groups']}")

    orph_cp = q(cur, """
        SELECT COUNT(*) AS orphans FROM crop_production cp
        LEFT JOIN districts d ON cp.district_id = d.district_id
        WHERE d.district_id IS NULL
    """)
    print(f"  {'FK orphans (districts)':<30}: {orph_cp[0]['orphans']}")

    print("\n  Commodity breakdown:")
    comms = q(cur, """
        SELECT commodity, COUNT(*) AS n, SUM(area_ha) AS total_area_ha
        FROM crop_production GROUP BY commodity ORDER BY commodity
    """)
    for r in comms:
        print(f"    {r['commodity']:<15} {r['n']:>3} records  "
              f"area_ha={float(r['total_area_ha'] or 0):,.0f}")

    print("\n  Production unit distribution:")
    units = q(cur, """
        SELECT production_unit, COUNT(*) AS n
        FROM crop_production GROUP BY production_unit
    """)
    for r in units:
        print(f"    {str(r['production_unit']):<20} : {r['n']}")

    print("\n  Fiscal year breakdown:")
    fys = q(cur, """
        SELECT fiscal_year, COUNT(*) AS n FROM crop_production
        GROUP BY fiscal_year ORDER BY fiscal_year
    """)
    for r in fys:
        print(f"    {r['fiscal_year']}  {r['n']} records")

    h("5. MARKET_PRICES — integrity")
    rows = q(cur, """
        SELECT
          COUNT(*)                         AS total,
          COUNT(DISTINCT district_id)      AS districts,
          COUNT(DISTINCT market_name)      AS markets,
          COUNT(DISTINCT commodity)        AS commodities,
          MIN(observation_date)            AS date_min,
          MAX(observation_date)            AS date_max,
          SUM(min_price IS NULL)           AS null_min,
          SUM(modal_price IS NULL)         AS null_modal,
          SUM(max_price IS NULL)           AS null_max,
          SUM(arrivals_qt IS NULL)         AS null_arrivals,
          SUM(price_unit IS NULL)          AS null_price_unit,
          SUM(aggregation_period IS NULL)  AS null_agg_period
        FROM market_prices
    """)
    for k, v in rows[0].items():
        print(f"  {k:<34}: {v}")

    # Price ordering violations
    price_viol = q(cur, """
        SELECT COUNT(*) AS violations FROM market_prices
        WHERE NOT (min_price <= modal_price AND modal_price <= max_price)
    """)
    print(f"  {'price ordering violations':<34}: {price_viol[0]['violations']}")

    # Negative prices
    neg_p = q(cur, """
        SELECT COUNT(*) AS negatives FROM market_prices
        WHERE min_price <= 0 OR modal_price <= 0 OR max_price <= 0
    """)
    print(f"  {'non-positive prices':<34}: {neg_p[0]['negatives']}")

    dup_mp = q(cur, """
        SELECT COUNT(*) AS dup_groups FROM (
            SELECT district_id, market_name, observation_date,
                   commodity, variety
            FROM market_prices
            GROUP BY district_id, market_name, observation_date,
                     commodity, variety
            HAVING COUNT(*) > 1
        ) x
    """)
    print(f"  {'duplicate key groups':<34}: {dup_mp[0]['dup_groups']}")

    orph_mp = q(cur, """
        SELECT COUNT(*) AS orphans FROM market_prices mp
        LEFT JOIN districts d ON mp.district_id = d.district_id
        WHERE d.district_id IS NULL
    """)
    print(f"  {'FK orphans (districts)':<34}: {orph_mp[0]['orphans']}")

    print("\n  Market/commodity cross-tab:")
    mkt = q(cur, """
        SELECT market_name, commodity, COUNT(*) AS n,
               MIN(observation_date) AS d_min,
               MAX(observation_date) AS d_max
        FROM market_prices
        GROUP BY market_name, commodity
        ORDER BY market_name, commodity
    """)
    for r in mkt:
        print(f"    {r['market_name']:<22} {r['commodity']:<12} "
              f"{r['n']:>3} records  {r['d_min']} -> {r['d_max']}")

    h("6. CROSS-DOMAIN DISTRICT COVERAGE")
    cov = q(cur, """
        SELECT d.canonical_name,
               MAX(CASE WHEN w.district_id IS NOT NULL THEN 1 ELSE 0 END) AS has_weather,
               MAX(CASE WHEN cp.district_id IS NOT NULL THEN 1 ELSE 0 END) AS has_crop,
               MAX(CASE WHEN mp.district_id IS NOT NULL THEN 1 ELSE 0 END) AS has_prices
        FROM districts d
        LEFT JOIN (SELECT DISTINCT district_id FROM weather_daily) w
            ON d.district_id = w.district_id
        LEFT JOIN (SELECT DISTINCT district_id FROM crop_production) cp
            ON d.district_id = cp.district_id
        LEFT JOIN (SELECT DISTINCT district_id FROM market_prices) mp
            ON d.district_id = mp.district_id
        GROUP BY d.district_id, d.canonical_name
        ORDER BY d.canonical_name
    """)
    print(f"  {'District':<22}  Weather  Crop  Prices")
    print(f"  {'-'*46}")
    for r in cov:
        w = "Y" if r["has_weather"] else "N"
        c = "Y" if r["has_crop"] else "N"
        p = "Y" if r["has_prices"] else "N"
        print(f"  {r['canonical_name']:<22}  {w:^7}  {c:^4}  {p:^6}")

    h("7. DATA_SOURCES — inventory")
    srcs = q(cur, "SELECT source_id, source_name, access_status FROM data_sources")
    for r in srcs:
        print(f"  {r['source_id']:<25} {r['source_name']:<30} {r['access_status']}")

    cur.close()
    conn.close()
    print("\n" + "="*60)
    print("  AUDIT COMPLETE (read-only; no data modified)")
    print("="*60)

if __name__ == "__main__":
    main()
