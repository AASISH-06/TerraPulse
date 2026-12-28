# TerraPulse — Data Dictionary

> **Phase 1 | Last updated: 2025-10**  
> This document defines all seven dataset schemas: column names, data types, units,
> nullability, unique keys, source fields, and validation rules.

---

## 1. `district_master.csv`

**Location:** `data/processed/district_master.csv`  
**Purpose:** Canonical reference table for all Andhra Pradesh districts in Phase 1 scope.

| Column | Type | Unit | Nullable | Unique Key | Validation Rules |
|--------|------|------|----------|-----------|-----------------|
| `district_id` | string | — | No | **Yes** | 3-letter uppercase code; must match config/districts.yaml |
| `canonical_name` | string | — | No | No | Official district name as per LGD |
| `region` | string | — | No | No | Must be "Coastal Andhra" or "Rayalaseema" |
| `lgd_code` | integer | — | Yes | No | Local Government Directory code (Census 2011 base) |
| `census_2011_code` | string | — | Yes | No | Format: 5-digit string |
| `latitude_centroid` | float | degrees_N | No | No | Range: 12.0–20.0 |
| `longitude_centroid` | float | degrees_E | No | No | Range: 76.0–85.0 |
| `in_scope` | boolean | — | No | No | True = Phase 1 inclusion |

**Notes:**
- AP was reorganised into 28 districts on 2022-04-04. Phase 1 uses the 13-district schema (2014–2022 boundaries).
- Any data referencing post-2022 sub-districts must be mapped back to the parent 13-district boundary before merging.

---

## 2. `weather_daily.csv`

**Location:** `data/processed/weather_daily.csv`  
**Purpose:** Daily meteorological observations or estimates for each in-scope district.

| Column | Type | Unit | Nullable | Unique Key | Validation Rules |
|--------|------|------|----------|-----------|-----------------|
| `district_id` | string | — | No | **Yes** | Foreign key → district_master |
| `district_name` | string | — | No | No | Must be a canonical name |
| `date` | date | YYYY-MM-DD | No | **Yes** | Range: 2020-01-01 to 2025-12-31 |
| `source_id` | string | — | No | No | Allowed: `NASA_POWER`, `IMD_STATION` |
| `data_type` | string | — | No | No | Allowed: `gridded_model`, `station_observation` |
| `latitude_queried` | float | degrees_N | No | No | Range: 12.0–20.0 |
| `longitude_queried` | float | degrees_E | No | No | Range: 76.0–85.0 |
| `T2M` | float | °C | Yes | No | Range: −10 to 55; −999 = missing |
| `T2M_MAX` | float | °C | Yes | No | Range: −5 to 60; −999 = missing |
| `T2M_MIN` | float | °C | Yes | No | Range: −15 to 50; −999 = missing |
| `PRECTOTCORR` | float | mm/day | Yes | No | Range: 0–500; −999 = missing |
| `RH2M` | float | % | Yes | No | Range: 0–100; −999 = missing |
| `WS10M` | float | m/s | Yes | No | Range: 0–60; −999 = missing |
| `ALLSKY_SFC_SW_DWN` | float | kWh/m²/day | Yes | No | Range: 0–12; −999 = missing |
| `source_file` | string | — | Yes | No | Original raw filename for traceability |
| `retrieved_at_utc` | string | ISO-8601 | Yes | No | Retrieval timestamp |

**Critical notes:**
- NASA POWER data is a **gridded model estimate**, NOT a station observation. The `data_type` column must be `gridded_model`. Do not merge with station observations without flagging the difference.
- The NASA POWER missing-value sentinel is **−999**. Rows with this value must go to the rejection log; do NOT replace with zero or NULL without explicit documentation.
- Unique key: `(district_id, date)` — one row per district per day per source; if multiple sources are used, include `source_id` in the unique key.

---

## 3. `crop_production.csv`

**Location:** `data/processed/crop_production.csv`  
**Purpose:** Seasonal crop area, production, and yield for each district.

| Column | Type | Unit | Nullable | Unique Key | Validation Rules |
|--------|------|------|----------|-----------|-----------------|
| `district_id` | string | — | No | **Yes** | Foreign key → district_master |
| `district_name` | string | — | No | No | Canonical name |
| `state_name` | string | — | No | No | Must be "Andhra Pradesh" |
| `fiscal_year` | string | — | No | **Yes** | Format: YYYY-YY (e.g. 2020-21); range 2019-20 to 2024-25 |
| `season` | string | — | No | **Yes** | Allowed: `Kharif`, `Rabi`, `Zaid`, `Whole Year` |
| `commodity` | string | — | No | **Yes** | Canonical name from config/crops.yaml |
| `area_ha` | float | hectares | Yes | No | ≥ 0 |
| `production_mt` | float | metric tonnes | Yes | No | ≥ 0 |
| `yield_kg_per_ha` | float | kg/ha | Yes | No | ≥ 0 |
| `source_id` | string | — | No | No | Source identifier |
| `source_file` | string | — | Yes | No | Original raw filename |
| `retrieved_at_utc` | string | ISO-8601 | Yes | No | Retrieval timestamp |

**Critical notes:**
- **Coverage gap:** data.gov.in typically only has data through 2020-21. Years 2021-22 through 2024-25 may be missing — document gaps; do not fabricate records.
- Cotton production is reported in **bales** in government statistics (1 bale = 170 kg seed cotton). Do not convert without retaining original value and a unit column.
- Groundnut may be reported in-shell or shelled — always retain `unit_note` in interim data.

---

## 4. `market_prices.csv`

**Location:** `data/processed/market_prices.csv`  
**Purpose:** Daily mandi (wholesale market) prices and arrival quantities by district, commodity, and market.

| Column | Type | Unit | Nullable | Unique Key | Validation Rules |
|--------|------|------|----------|-----------|-----------------|
| `district_id` | string | — | No | **Yes** | Foreign key → district_master |
| `district_name` | string | — | No | No | Canonical name |
| `market_name` | string | — | Yes | **Yes** | APMC / mandi name |
| `date` | date | YYYY-MM-DD | No | **Yes** | Range: 2020-01-01 to 2025-12-31 |
| `commodity` | string | — | No | **Yes** | Canonical name |
| `variety` | string | — | Yes | **Yes** | Source-reported variety (retain raw) |
| `min_price` | float | Rs/Quintal | Yes | No | > 0; min_price ≤ modal_price |
| `modal_price` | float | Rs/Quintal | Yes | No | > 0; modal_price ≤ max_price |
| `max_price` | float | Rs/Quintal | Yes | No | > 0 |
| `arrivals_qt` | float | Quintals | Yes | No | ≥ 0 |
| `source_id` | string | — | No | No | Source identifier |
| `source_file` | string | — | Yes | No | Original raw filename |
| `retrieved_at_utc` | string | ISO-8601 | Yes | No | Retrieval timestamp |

**Critical notes:**
- Price ordering rule: **min_price ≤ modal_price ≤ max_price**. Violations must go to rejection log.
- Banana prices may be quoted per dozen in some mandis vs per quintal in others — always retain source unit in raw data.
- Varieties (e.g. "LCA-334" for chilli) must be retained verbatim; do not aggregate across varieties without explicit documentation.

---

## 5. `weather_alerts.csv`

**Location:** `data/processed/weather_alerts.csv`  
**Purpose:** Derived extreme weather event flags (Phase 1: not yet populated; schema defined for Phase 2).

| Column | Type | Unit | Nullable | Unique Key | Validation Rules |
|--------|------|------|----------|-----------|-----------------|
| `alert_id` | string | — | No | **Yes** | UUID |
| `district_id` | string | — | No | No | Foreign key → district_master |
| `date` | date | YYYY-MM-DD | No | No | |
| `alert_type` | string | — | No | No | Allowed: `Extreme_Rainfall`, `Heatwave`, `Drought`, `Cyclone`, `Flood` |
| `severity` | string | — | Yes | No | Allowed: `Low`, `Moderate`, `High`, `Extreme` |
| `threshold_value` | float | varies | Yes | No | Threshold that triggered the alert |
| `observed_value` | float | varies | Yes | No | Observed value that crossed threshold |
| `source_id` | string | — | No | No | Source of the alert determination |

---

## 6. `data_sources.csv`

**Location:** `data/processed/data_sources.csv`  
**Purpose:** Machine-readable registry of all data sources, their status, and access metadata.

| Column | Type | Nullable | Unique Key | Validation Rules |
|--------|------|----------|-----------|-----------------|
| `source_id` | string | No | **Yes** | Matches config/sources.yaml |
| `source_name` | string | No | No | Human-readable name |
| `domain` | string | No | No | `weather`, `market_prices`, `crop_production` |
| `access_type` | string | No | No | `public_api`, `api_with_key`, `manual_download`, `registration_required` |
| `base_url` | string | Yes | No | |
| `licence` | string | Yes | No | |
| `temporal_start` | string | Yes | No | ISO date or estimated year |
| `temporal_end` | string | Yes | No | ISO date or "present" |
| `last_verified_date` | string | Yes | No | Date source was last confirmed accessible |
| `access_status` | string | No | No | Allowed: `AVAILABLE`, `REQUIRES_KEY`, `BLOCKED`, `MANUAL_ONLY` |

---

## 7. `data_quality_report.csv`

**Location:** `data/processed/data_quality_report.csv`  
**Purpose:** Per-pipeline-run quality metrics for each processed dataset.

| Column | Type | Nullable | Unique Key | Validation Rules |
|--------|------|----------|-----------|-----------------|
| `run_id` | string | No | **Yes** | UUID |
| `run_timestamp_utc` | string | No | No | ISO-8601 |
| `dataset` | string | No | **Yes** | e.g. `weather_daily`, `market_prices` |
| `total_rows` | integer | No | No | ≥ 0 |
| `accepted_rows` | integer | No | No | ≥ 0 |
| `rejected_rows` | integer | No | No | ≥ 0 |
| `duplicate_rows` | integer | No | No | ≥ 0 |
| `missing_value_count` | integer | No | No | ≥ 0 |
| `date_range_start` | string | Yes | No | ISO date |
| `date_range_end` | string | Yes | No | ISO date |
| `district_count` | integer | Yes | No | ≥ 0 |
| `commodity_count` | integer | Yes | No | ≥ 0 |
| `notes` | string | Yes | No | Free text |

---

## District Mapping Notes

The pipeline uses a three-level district mapping:

1. **Raw source name** — preserved in `_raw_district` column during cleaning.
2. **Alias resolution** — via `config/districts.yaml` aliases → `canonical_name`.
3. **Scope enforcement** — only canonical names of in-scope districts pass to `data/processed/`.

Known source-to-canonical name differences:

| Source Name | Canonical Name | Source |
|------------|---------------|--------|
| `CUDDAPAH` | Kadapa | Historical AGMARKNET |
| `Y.S.R. Kadapa` | Kadapa | OGD, newer AGMARKNET |
| `W.Godavari` | West Godavari | AGMARKNET abbreviation |
| `E.Godavari` | East Godavari | AGMARKNET abbreviation |
| `Anantapuramu` / `Anantapuram` | Anantapur | Newer government usage |
| `NELLORE` / `Sri Potti Sriramulu Nellore` | Nellore | Formal vs common name |

---

## Commodity Mapping Notes

| Source Name | Canonical Name | Source |
|------------|---------------|--------|
| `Dhan`, `DHAN` | Paddy | Regional language names |
| `Chilly`, `CHILLY` | Chilli | Spelling variant |
| `Kapas`, `KAPAS` | Cotton | Hindi name |
| `Tur`, `Arhar` | Red Gram | Hindi names |
| `Moongphali` | Groundnut | Hindi name |
| `Tamatar` | Tomato | Hindi name |
| `Kela`, `Plantain` | Banana | Alternative names |
