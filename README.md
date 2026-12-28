<div align="center">
  <img src="docs/assets/terrapulse-banner.svg"
       alt="TerraPulse — Agricultural Disruption Intelligence and Analytics"
       width="100%">
</div>

<div align="center">

[![Python](https://img.shields.io/badge/Python-3.10%2B-064E3B?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![MySQL](https://img.shields.io/badge/MySQL-8-111827?style=flat-square&logo=mysql&logoColor=white)](https://www.mysql.com/)
[![FastAPI](https://img.shields.io/badge/FastAPI-API-10B981?style=flat-square&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pandas](https://img.shields.io/badge/Pandas-Data-150458?style=flat-square&logo=pandas&logoColor=white)](https://pandas.pydata.org/)
[![Pytest](https://img.shields.io/badge/Local%20validation-84%20passed-10B981?style=flat-square&logo=pytest&logoColor=white)](#16-testing-and-validation)

</div>

<div align="center">

**Agricultural data engineering for a changing landscape.**

[Overview](#03-real-world-problem) · [Features](#06-core-capabilities) · [Architecture](#07-system-architecture) ·
[Coverage](#05-project-scope-and-coverage) · [Database](#09-database-architecture) · [Getting Started](#15-getting-started) · [Testing](#16-testing-and-validation)

</div>

---

## Table of Contents

1. [Project introduction](#01-project-introduction)
2. [Project at a glance](#02-project-at-a-glance)
3. [Real-world problem](#03-real-world-problem)
4. [Project overview](#04-project-overview)
5. [Project scope and coverage](#05-project-scope-and-coverage)
6. [Core capabilities](#06-core-capabilities)
7. [System architecture](#07-system-architecture)
8. [Data engineering pipeline](#08-data-engineering-pipeline)
9. [Database architecture](#09-database-architecture)
10. [Analytical methodology](#10-analytical-methodology)
11. [Data sources and provenance](#11-data-sources-and-provenance)
12. [Application and dashboard](#12-application-and-dashboard)
13. [Technology stack](#13-technology-stack)
14. [Repository structure](#14-repository-structure)
15. [Getting started](#15-getting-started)
16. [Testing and validation](#16-testing-and-validation)
17. [Data governance and reproducibility](#17-data-governance-security-and-reproducibility)
18. [Research limitations](#18-research-limitations)
19. [Future roadmap](#19-future-roadmap)
20. [Author and acknowledgements](#20-author-and-acknowledgements)

---

## 01. Project introduction

**TerraPulse** is a local agricultural intelligence and data-engineering platform
for Andhra Pradesh, India. It connects weather information, district crop
production, APMC market prices and reproducible analytical workflows in a
MySQL-backed environment.

The system is designed to make fragmented agricultural signals inspectable:

- precipitation and temperature trends,
- crop yield and production context,
- market prices and arrival quantities,
- statistical weather and market anomalies,
- potential cross-domain disruption signals.

TerraPulse reports **statistical co-occurrence and potential disruption
signals**, not confirmed disasters or proven causal effects.

> **Public repository:** [AASISH-06/TerraPulse](https://github.com/AASISH-06/TerraPulse)

---

## 02. Project at a glance

| Validated local research metric | Evidence-backed value |
|---|---:|
| Weather observations | 21,920 |
| Crop production records | 63 |
| Market price observations | 85 |
| Target Phase 1 districts | 10 |
| Study period | 2020–2025 |
| Database tables | 5 |
| Non-database tests passed | 75 |
| Live MySQL integration tests passed | 9 |
| Combined separate executions | 84 |

<p align="center">
  <img src="docs/assets/terrapulse-project-metrics.svg"
       alt="TerraPulse project metrics: 21,920 weather observations, 63 crop records, 85 market records, 10 target districts, 5 database tables"
       width="100%">
</p>

These numbers describe a validated local research snapshot. They do not mean
that raw or processed datasets are included in this public repository. The
district configuration contains 13 reference records, while 10 are selected
for the current Phase 1 weather, crop and market scope. Weather coverage is
continuous for the in-scope weather series; crop and market coverage are
uneven and are not continuous across every district or commodity.
Market prices are currently documented for **four of ten** in-scope districts,
and crop production coverage is partial rather than complete across all target
districts and commodities.

---

## 03. Real-world problem

Agricultural decisions can require information that is distributed across
unrelated systems:

- gridded or station weather observations,
- district-level crop reports,
- market price and arrival records,
- seasonal crop calendars,
- inconsistent regional names and units.

Downloaded tables alone do not establish whether an observation is duplicated,
physically plausible or compatible with another domain. TerraPulse adds
controlled standardization, quality checks, a warehouse schema and explainable
analytical outputs so that cross-domain patterns can be inspected without
silently filling gaps or presenting correlation as causation.

---

## 04. Project overview

### Purpose

TerraPulse provides a reproducible research and portfolio implementation for:

1. ingesting and cleaning weather, crop and market data;
2. loading standardized records into MySQL;
3. producing seasonal weather, crop and market features;
4. identifying explicitly thresholded anomalies;
5. grouping co-occurring weather and market signals;
6. exposing analytical results through a local terminal and FastAPI dashboard.

### Scope

- **Geography:** Andhra Pradesh, India
- **Target period:** 2020–2025
- **Target districts:** 10 Phase 1 in-scope districts
- **Primary sources:** NASA POWER, AP DES publications and AGMARKNET
- **Intended users:** academic evaluators, researchers and engineering learners

The implementation supports local evaluation and reproducible analytics. It is
not a production agricultural warning system or a nationwide platform.

---

## 05. Project scope and coverage

| Domain | Current local scope |
|---|---|
| Weather | 21,920 daily observations for 10 target districts, 2020–2025 |
| Crop production | 63 records across 6 commodities and partial district coverage |
| Market prices | 85 observations from 5 APMCs in 4 of 10 in-scope districts |
| District reference | 13 reference records; 10 selected for Phase 1 |

The 10-district weather scope should not be interpreted as complete coverage
for crops or markets. The crop and market series have documented temporal,
district and commodity gaps.

---

## 06. Core capabilities

| Capability | Implemented behavior |
|---|---|
| Weather data ingestion | NASA POWER point queries and raw JSON loading |
| Data validation | Required-column checks, duplicate handling and physical range checks |
| District normalization | Canonical names and aliases from local YAML configuration |
| Crop analytics | Yield trends, season, commodity and production-unit preservation |
| Market analytics | Minimum, modal and maximum prices, arrivals, spreads and changes |
| Feature engineering | 7/30-day rainfall, dry days, heat-degree days and monthly departures |
| Statistical anomalies | Deficit/excess rainfall, temperature departures, dry spells and market signals |
| Cross-domain analysis | Seasonal joins and same-district/temporal signal integration |
| MySQL warehouse | Five-table structure for districts, sources and analytical domains |
| Dashboard | FastAPI HTML interface plus JSON APIs for summary, crops, markets, weather and disruptions |
| CLI demonstration | Terminal inspection of coverage, crops, markets and disruption output |

The repository does not include a field-survey verification module or a causal
disruption adjudication service.

---

## 07. System architecture

```mermaid
flowchart LR
  subgraph Sources["External sources"]
    NASA["NASA POWER"]
    DES["AP Directorate of Economics and Statistics"]
    APMC["AGMARKNET / manual market records"]
  end

  subgraph Acquire["Acquisition"]
    API["API ingestion"]
    CSV["Manual / public CSV acquisition"]
  end

  subgraph Process["Standardization"]
    CLEAN["Cleaning and duplicate checks"]
    VALID["Schema and range validation"]
    PROV["Source and retrieval metadata"]
  end

  subgraph Warehouse["MySQL warehouse"]
    MYSQL[("terrapulse_db")]
  end

  subgraph Analytics["Analysis"]
    QUERY["Analytical joins"]
    FEATURE["Feature engineering"]
    ANOM["Anomaly detection"]
    SIGNAL["Disruption signal integration"]
  end

  subgraph Delivery["Local delivery"]
    REPORT["CSV and Markdown reports"]
    DASH["FastAPI dashboard"]
    CLI["Terminal CLI"]
  end

  NASA --> API
  DES --> CSV
  APMC --> CSV
  API --> CLEAN
  CSV --> CLEAN
  CLEAN --> VALID --> PROV --> MYSQL
  MYSQL --> QUERY --> REPORT
  MYSQL --> FEATURE --> ANOM --> SIGNAL
  SIGNAL --> REPORT
  REPORT --> DASH
  REPORT --> CLI
  MYSQL --> DASH
```

The diagram reflects the implemented scripts and modules. It does not represent
external cloud deployment or an operational nationwide service.

---

## 08. Data engineering pipeline

```mermaid
flowchart TD
  A["Source access<br/>API or manual acquisition"] --> B["Raw input<br/>JSON or CSV"]
  B --> C["Required-field and schema checks"]
  C --> D{"Duplicate or range violation?"}
  D -->|"Yes"| E["Log rejection with reason"]
  D -->|"No"| F["District, source and unit standardization"]
  F --> G["MySQL warehouse loading"]
  G --> H["Cross-domain SQL queries"]
  G --> I["Feature engineering"]
  I --> J["Weather and market anomaly detection"]
  J --> K["Cross-domain signal categorization"]
  H --> L["Analytical CSV reports"]
  K --> L
  L --> M["FastAPI dashboard or terminal CLI"]
```

Pipeline entry points include `scripts/run_pipeline.py`,
`scripts/run_analytics_pipeline.py`, `scripts/query_analysis.py`,
`scripts/feature_engineering.py`, `scripts/anomaly_detection.py`, and
`scripts/disruption_analysis.py`.

---

## 09. Database architecture

The structure-only MySQL 8 export is [`sql/schema.sql`](sql/schema.sql).
It has been statically reviewed but has not been executed against a fresh
database by this audit.

```mermaid
erDiagram
  DISTRICTS ||--o{ WEATHER_DAILY : district_id
  DISTRICTS ||--o{ CROP_PRODUCTION : district_id
  DISTRICTS ||--o{ MARKET_PRICES : district_id
  DATA_SOURCES ||--o{ WEATHER_DAILY : source_id
  DATA_SOURCES ||--o{ CROP_PRODUCTION : source_id
  DATA_SOURCES ||--o{ MARKET_PRICES : source_id

  DISTRICTS {
    varchar district_id PK
    varchar canonical_name
    varchar region
    int lgd_code
    int census_2011_code
    decimal latitude_centroid
    decimal longitude_centroid
    tinyint in_scope
  }

  DATA_SOURCES {
    varchar source_id PK
    varchar source_name
    varchar domain
    varchar access_type
    varchar base_url
    varchar licence
    date temporal_start
    date temporal_end
    date last_verified_date
    varchar access_status
  }

  WEATHER_DAILY {
    varchar district_id PK,FK
    date observation_date PK
    varchar source_id FK
    decimal precipitation_mm
    decimal t2m
    decimal t2m_min
    decimal t2m_max
  }

  CROP_PRODUCTION {
    bigint production_id PK
    varchar district_id FK
    varchar fiscal_year
    varchar season
    varchar commodity
    varchar source_id FK
    decimal yield_kg_per_ha
  }

  MARKET_PRICES {
    bigint price_id PK
    varchar district_id FK
    varchar market_name
    date observation_date
    varchar commodity
    varchar variety
    varchar source_id FK
  }
```

| Table | Purpose |
|---|---|
| `districts` | Canonical district identifiers and project scope |
| `data_sources` | Source registry and access metadata |
| `weather_daily` | Daily gridded weather observations |
| `crop_production` | District, season, crop, area and production records |
| `market_prices` | District/market commodity prices and arrival quantities |

The export includes **six foreign-key relationships**, two named unique
constraints, primary keys and named indexes. No rows or credentials are included.

---

## 10. Analytical methodology

### Weather features

Daily precipitation is grouped by district to calculate 7-day and 30-day
rainfall sums, a 7-day temperature mean, consecutive dry days, heat-stress
flags and heavy-rain flags.

Monthly features aggregate daily values and compare each district-month against
the empirical 2020–2025 district/month baseline in the local dataset. Z-scores
are calculated against that baseline; they are not 30-year IMD climatological
normalizations.

### Crop yield analysis

Crop trends preserve source units. Cotton is preserved in bales and other crop
production values follow the source unit metadata. SQL reporting joins crop
records to pre-aggregated seasonal weather instead of joining row-by-row.

### Market features

Market analysis calculates price spreads, observation-to-observation changes,
arrival changes, median prices and robust MAD-based z-scores.

### Anomaly detection

The implemented detectors use explicit thresholds:

- rainfall deficit and excess,
- temperature departures and heat-stress days,
- prolonged dry spells,
- market price spikes/crashes,
- market arrival contractions.

Anomaly outputs are explainable classifications. They are not field-confirmed
damage, disaster declarations or causal proof.

### Disruption signals

Cross-domain analysis distinguishes:

- `MULTI_SIGNAL_OBSERVED`,
- `WEATHER_CROP_VULNERABILITY`,
- `MARKET_ONLY_SIGNAL`,
- `WEATHER_ONLY_SIGNAL`.

Temporal and district matches are constrained by implementation rules, and
the output carries a scientific disclaimer. External trade, logistics,
procurement and field conditions may explain a market signal without a local
weather anomaly.

---

## 11. Data sources and provenance

| Source | Purpose | Access method | Public redistribution status |
|---|---|---|---|
| [NASA POWER](https://power.larc.nasa.gov/) | Gridded daily weather indicators | Public API; no API key used | Public attribution required; source-specific redistribution should be verified |
| [AP Directorate of Economics and Statistics](https://des.ap.gov.in/) | Crop production and agricultural statistical reports | Manual reports/compilation | Reuse rights not independently established here |
| [AGMARKNET](https://agmarknet.gov.in/) | APMC market prices and arrivals | Public/manual data acquisition | Source terms and exact downloaded-data rights require verification |

The repository also identifies CEDA, OGD/data.gov.in and IMD in source
configuration, but they are not treated as automatically reusable public
datasets. Public accessibility does not establish redistribution permission.

Raw, interim and processed datasets are excluded from Git. Generated analytical
CSV reports and selected narrative reports are also excluded pending
source-by-source clearance. See
[Data Sources and Usage](docs/DATA_SOURCES_AND_USAGE.md).

The public project does not claim unrestricted rights to NASA, DES AP,
ANGRAU AMIC, AGMARKNET or CEDA materials.

---

## 12. Application and dashboard

The FastAPI application in `src/terrapulse/dashboard/app.py` provides:

- an HTML dashboard;
- summary KPIs and district coverage;
- crop filtering by district and commodity;
- market filtering by commodity and market;
- monthly weather metrics by district and year;
- disruption filtering by tier, district, commodity and severity.

Implemented API routes:

| Route | Purpose |
|---|---|
| `/` | HTML dashboard |
| `/api/summary` | Warehouse summary and coverage |
| `/api/crops` | Crop trends |
| `/api/markets` | Market seasonality |
| `/api/weather/monthly` | Monthly weather features |
| `/api/disruptions` | Cross-domain potential signals |

### Genuine screenshots

No dashboard screenshot is included. A generated report or live dashboard may
contain locally prepared real-world or restricted analytical data. No
credentials, private values or unapproved reports should be screenshot-tested.
Add screenshots only after a publication review confirms that all visible
content is approved and synthetic or public.

---

## 13. Technology stack

| Responsibility | Technologies |
|---|---|
| Language | Python 3.10+ |
| Data processing | pandas, NumPy |
| Configuration | PyYAML, python-dotenv |
| Database | MySQL 8, mysql-connector-python |
| Backend/API | FastAPI |
| Local server | Uvicorn |
| Validation | Cerberus, jsonschema |
| HTTP/retries | requests, urllib3, tenacity |
| Testing | pytest, pytest-cov |
| Reporting | pandas CSV output, tabulate |

No license, build, deployment or coverage badge is used because those results
have not been independently established by this repository.

---

## 14. Repository structure

```text
TerraPulse/
├── config/
│   ├── env.example
│   ├── crops.yaml
│   ├── sources.yaml
│   └── districts.example.yaml
├── data/
│   └── samples/                 # Synthetic test fixtures
├── docs/
│   ├── assets/
│   ├── DATA_SOURCES_AND_USAGE.md
│   └── PUBLIC_RELEASE_READINESS_REPORT.md
├── scripts/
│   ├── run_pipeline.py
│   ├── run_analytics_pipeline.py
│   ├── query_analysis.py
│   ├── feature_engineering.py
│   ├── anomaly_detection.py
│   ├── disruption_analysis.py
│   └── run_dashboard.py
├── sql/
│   ├── schema.sql
│   └── README.md
├── src/terrapulse/
│   ├── cleaning/
│   ├── common/
│   ├── anomalies/
│   ├── disruptions/
│   ├── features/
│   ├── ingestion/
│   ├── validation/
│   └── dashboard/
├── tests/
├── requirements.txt
├── setup.py
└── README.md
```

Private or restricted directories such as `data/raw/`, `data/interim/`,
`data/processed/`, and `config/districts.yaml` are not public repository
contents. The public district template is the supported configuration starting
point.

---

## 15. Getting started

### Prerequisites

- Python 3.10 or newer
- Git
- MySQL 8 or a compatible local MySQL installation
- Locally acquired data under source terms that permit the intended use

### Clone

```bash
git clone https://github.com/AASISH-06/TerraPulse.git
cd TerraPulse
```

### Python environment

**Windows PowerShell**

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install -e .
```

**Linux/macOS**

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install -e .
```

### Public configuration

```bash
cp config/env.example config/.env
cp config/districts.example.yaml config/districts.yaml
```

PowerShell equivalent:

```powershell
Copy-Item config\env.example config\.env
Copy-Item config\districts.example.yaml config\districts.yaml
```

The district template has null LGD/Census codes and centroid coordinates.
Before geographic ingestion or district-master generation, configure locally
obtained values from a source whose terms permit the intended use. Never
invent coordinates or source IDs.

The public `config/sources.yaml` contains source metadata and endpoint
definitions, but a fresh clone does not contain raw or processed datasets.
The pipeline builds a district master and data-source master from
`districts.yaml` and `sources.yaml`; it does not populate missing district
codes or coordinates, obtain source credentials, verify API resource IDs, or
download separately licensed data on behalf of the user.

Before domain imports:

- Fill `districts.yaml` with authorized district codes and centroids.
- Obtain weather data through NASA POWER or approved local files.
- Supply an OGD API key and verify the resource ID before crop API ingestion;
  otherwise provide approved manual crop records.
- Supply approved market CSVs or an authorized CEDA/AGMARKNET workflow.

Set database values only in the local process environment or ignored local
configuration:

```powershell
$env:TERRAPULSE_DB_HOST="localhost"
$env:TERRAPULSE_DB_PORT="3306"
$env:TERRAPULSE_DB_USER="terrapulse_app"
$env:TERRAPULSE_DB_PASSWORD="replace-with-your-local-password"
```

Replace `terrapulse_app` and `replace-with-your-local-password` with values
created in your local MySQL installation. Do not place real credentials in
tracked files.

### Database initialization

[`sql/schema.sql`](sql/schema.sql) is structure-only and includes no dataset
rows or credentials. Before execution, review it and use an isolated database.
The script creates `terrapulse_db` only if absent.

```bash
mysql -u terrapulse_app -p < sql/schema.sql
```

PowerShell:

```powershell
Get-Content .\sql\schema.sql -Raw | mysql -u terrapulse_app -p
```

Replace `terrapulse_app` with a MySQL account that exists on your local
machine and is authorized for the isolated setup database.

The static schema review is complete. Fresh-database execution was not
performed by this audit. Do not execute it against a database containing data
that you have not authorized for the operation.

### Supported pipelines

After separately acquiring approved datasets and configuring the local district
file and MySQL database:

```bash
python scripts/run_pipeline.py --domain all
python scripts/run_analytics_pipeline.py
```

Validation-only mode skips acquisition:

```bash
python scripts/run_pipeline.py --validate-only
```

The public clone does not contain a populated dashboard dataset. Import and
analytical report preparation require separately acquired data and a live
warehouse.

### Dashboard

```bash
python scripts/run_dashboard.py --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000`. The dashboard exposes the implemented HTML and
JSON routes listed above.

### Terminal demo

```bash
python scripts/demo_cli.py
python scripts/demo_cli.py --district GNT --commodity Chilli
```

---

## 16. Testing and validation

| Execution category | Passed | Failures | Skips |
|---|---:|---:|---:|
| Non-database tests | 75 | 0 | 0 |
| Live MySQL integration tests | 9 | 0 | 0 |
| **Combined separate executions** | **84** | **0** | **0** |

The live MySQL integration run completed in **1.32 seconds**. It was executed
locally and separately from the non-database suite. The 84 result is therefore
not a single full-suite result.

The nine live tests verify:

- district and source catalog counts;
- weather row counts and critical null checks;
- crop record count and unit/negative-value rules;
- market record count, metadata and price ordering;
- analytical yield, weather/crop join, seasonality and coverage queries.

Run non-database tests:

```bash
python -m pytest -q --ignore=tests/test_db_integration.py
```

Run live integration tests with a secure local password prompt:

```powershell
$env:TERRAPULSE_DB_HOST="localhost"
$env:TERRAPULSE_DB_PORT="3306"
$env:TERRAPULSE_DB_USER = "terrapulse_app"
$securePassword = Read-Host "MySQL password" -AsSecureString
$passwordPointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($securePassword)
try {
  $env:TERRAPULSE_DB_PASSWORD = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($passwordPointer)
  python -m pytest -v tests/test_db_integration.py
}
finally {
  Remove-Item Env:TERRAPULSE_DB_PASSWORD -ErrorAction SilentlyContinue
  [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($passwordPointer)
  $securePassword.Dispose()
}
```

---

## 17. Data governance, security and reproducibility

- Keep real credentials in local environment variables or ignored files.
- Never commit `.env`, private keys, credentials or database dumps.
- Keep `data/raw/`, `data/interim/` and `data/processed/` out of Git.
- Keep generated report CSVs out of Git until redistribution rights are clear.
- Keep `config/districts.yaml` local; use `districts.example.yaml` publicly.
- Preserve source, retrieval time and source-file metadata where available.
- Do not present public access as redistribution permission.
- Do not add an unapproved license or claim code licensing.
- Do not interpret correlations as confirmed crop damage or causal effects.

The public repository contains synthetic demonstration fixtures and
configuration templates, while real-world datasets and generated analytical
outputs remain locally controlled.

---

## 18. Research limitations

- Coverage is limited to the project's Phase 1 Andhra Pradesh scope.
- Weather is gridded model data, not a complete station-observation network.
- - Crop production coverage is partial across the 10 target districts and
  commodities.
- Market prices cover four of ten in-scope districts, with five APMCs.
- The weather baseline is empirical (2020–2025), not a 30-year climatology.
- Market signals may reflect trade, logistics, procurement or policy factors.
- Disruption signals are correlation and co-occurrence classifications.
- Field surveys are required to confirm actual crop loss or damage.
- The public clone does not include a populated warehouse or restricted source
  datasets.
- The public schema is statically reviewed but has not been executed against a
  fresh database in this audit.
- Redistribution terms for several real-world sources remain unresolved.

---

## 19. Future roadmap

- Broaden district and commodity coverage.
- Add automated source-status and provenance checks.
- Incorporate additional approved satellite or station indicators.
- Improve seasonal and geospatial anomaly visualization.
- Add configurable anomaly thresholds and sensitivity reports.
- Add verified public sample datasets with explicit licences.
- Improve import idempotency and reproducible database migrations.
- Execute the public schema in an isolated test database.
- Add verified dashboard screenshots using only approved or synthetic data.
- Extend explainable decision-support features without claiming guaranteed
  forecasts or confirmed damage.

---

## 20. Author and acknowledgements

<div align="center">
  <img src="docs/assets/terrapulse-mark.svg"
       alt="TerraPulse original leaf and pulse mark"
       width="96">

  **Aasish Lebaka**  
  B.Tech — Computer Science and Engineering, Specialization: Cloud Computing  
  SRM Institute of Science and Technology, Ramapuram Campus

  [GitHub](https://github.com/AASISH-06)
</div>

This is described as an IBM internship project context. It does not imply
official IBM ownership, certification, sponsorship or endorsement.

Acknowledgement is due to the organizations and portals represented in the
source configuration: NASA POWER, Andhra Pradesh DES, AGMARKNET and the
institutions explicitly cited in source documentation.

---

<div align="center">

**Understanding agricultural change through data, engineering and explainable intelligence.**

<a href="#top">Back to top</a>

</div>
