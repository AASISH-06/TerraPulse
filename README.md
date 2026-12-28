# TerraPulse

TerraPulse is a local agricultural analytics project for Andhra Pradesh, India.
It combines weather observations, district crop statistics and APMC market
price series to demonstrate anomaly detection and cross-domain disruption
analysis.

This repository is for research, testing and educational evaluation. It does
not provide confirmed crop-loss assessments or disaster declarations.

## Objectives

- Standardize district, crop and source identifiers.
- Analyze weather trends and seasonal crop relationships.
- Detect explainable weather and market anomalies.
- Generate potential disruption signals with explicit causal disclaimers.
- Provide local CLI and dashboard demonstrations.

## Implemented features

- District, crop and source configuration.
- Raw-to-processed ingestion and validation workflows.
- Daily and monthly weather feature engineering.
- Market-price feature engineering.
- Weather and market anomaly detection.
- Cross-domain disruption categorization.
- Analytical CSV exports and Markdown reports.
- A FastAPI local dashboard and a terminal CLI.
- Unit and live-MySQL integration tests.

## Architecture

```text
External data sources
        |
        v
Raw ingestion / cleaning / validation
        |
        v
MySQL terrapulse_db (local)
        |
        v
Analytical queries / features / anomaly detection
        |
        v
Reports + local FastAPI dashboard
```

## Technology stack

- Python 3.10 or newer
- pandas and NumPy
- PyYAML and python-dotenv
- MySQL and mysql-connector-python
- FastAPI and Uvicorn
- pytest

## Database structure

The application expects a local MySQL database named `terrapulse_db` with:

- `districts`
- `data_sources`
- `weather_daily`
- `crop_production`
- `market_prices`

The structure-only MySQL 8 schema export is available at
[`sql/schema.sql`](sql/schema.sql). It defines `terrapulse_db` and the five
application tables. Static review confirmed five table definitions, five
primary keys, two named unique constraints, six foreign-key relationships,
and nine named indexes. No destructive drop statements, credentials, dump
metadata, or dataset records are present.

The schema has been statically reviewed but has not been executed against a
fresh database by this audit. Test it in an isolated database if fresh-schema
validation is required. See [sql/README.md](sql/README.md).

## Prerequisites

- Python 3.10+
- MySQL
- Access to the project source
- Independently obtained data, where required

## Installation

Windows PowerShell:

```powershell
py -3.13 -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install -e .
```

Use a Python version compatible with your environment. The project has not
been certified for every Python release.

## Environment configuration

Copy the example:

```powershell
Copy-Item config\env.example config\.env
if (-not (Test-Path config\districts.yaml)) {
    Copy-Item config\districts.example.yaml config\districts.yaml
}
```

Set database values only in your local environment or local ignored config:

```powershell
$env:TERRAPULSE_DB_HOST="localhost"
$env:TERRAPULSE_DB_PORT="3306"
$env:TERRAPULSE_DB_USER="root"
$env:TERRAPULSE_DB_PASSWORD="<your-local-password>"
```

Never put a real password or API key in tracked files.

The public district template preserves district names and project identifiers,
but leaves LGD/Census codes and centroid coordinates unset. Before weather
collection or district-master generation, fill those fields locally using
source data whose terms allow the intended use. The original local `config/districts.yaml` is ignored by Git and is not
overwritten by this instruction. No coordinates or codes are fabricated in
the template.

## Data acquisition

The repository intentionally excludes:

- `data/raw/`
- `data/interim/`
- `data/processed/`
- Generated CSV reports and selected generated Markdown summaries in `reports/`

Real datasets and generated analytical outputs are not available automatically
after cloning. Obtain data independently under the applicable source terms,
then follow the source inventory and collection scripts. The local reports
directory may have outputs excluded from Git pending redistribution clearance.

See [docs/DATA_SOURCES_AND_USAGE.md](docs/DATA_SOURCES_AND_USAGE.md).

The three eligible observation CSVs in `data/samples/` are synthetic fixtures
for demonstration and tests, not real agricultural observations.
`district_master_sample.csv` is excluded because it contains real reference
values whose redistribution terms have not been verified.

## Running the analytics pipeline

After creating and populating the local MySQL schema and configuring
`TERRAPULSE_DB_PASSWORD`, run:

```powershell
python scripts/run_analytics_pipeline.py
```

The pipeline uses live MySQL by default where credentials are supplied.
Individual scripts can also support documented local data fallbacks.

## Running the dashboard

```powershell
python scripts/run_dashboard.py --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000`. The dashboard reads locally generated report
CSV files; those generated outputs are excluded from Git pending rights review.

## Running tests

```powershell
pytest -v
```

The baseline suite completed with **74 passing tests and 9 live-DB tests
skipped** because no password was available. The integration tests issue only
read-only `SELECT` queries. To run those nine tests locally, enter your
password at the secure prompt; it is placed in the current PowerShell process
environment only for the test invocation, then removed:

```powershell
$env:TERRAPULSE_DB_HOST = "localhost"
$env:TERRAPULSE_DB_PORT = "3306"
$env:TERRAPULSE_DB_USER = "root"
$securePassword = Read-Host "MySQL password" -AsSecureString
$passwordPointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($securePassword)
try {
    $env:TERRAPULSE_DB_PASSWORD = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($passwordPointer)
    python -m pytest -v tests/test_db_integration.py
    $testExitCode = $LASTEXITCODE
}
finally {
    Remove-Item Env:TERRAPULSE_DB_PASSWORD -ErrorAction SilentlyContinue
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($passwordPointer)
    $securePassword.Dispose()
}
if ($testExitCode -ne 0) {
    throw "The live database integration tests failed (exit code $testExitCode)."
}
```

Change host, port, or user locally if needed. The test target database name is
fixed in application code as `terrapulse_db`. Do not run pipeline/import
scripts as part of this test command.

Verified test results are reported separately:

- Non-database tests: **75 passed**
- Live MySQL integration tests: **9 passed in 1.32 seconds**
- Combined: **84 passed across separate executions**
- Latest live MySQL execution: **no failures and no skips**

## Analytical output interpretation

Generated anomaly and disruption outputs are local analytical classifications,
not confirmed real-world events. Generated CSVs and selected narrative summaries
are excluded from public Git pending source-by-source redistribution review.
Weather and market analyses have limited coverage and use an empirical baseline
rather than a verified 30-year climatological normal.

## Repository structure

```text
config/       Project configuration and source metadata
data/samples/ Synthetic test fixtures
docs/         Public release and data-source documentation
reports/      Locally generated documentation and reports
scripts/      Pipeline, import and demonstration entry points
src/terrapulse/ Reusable application modules
tests/        Unit and live-integration tests
sql/          Database setup status; schema export is still pending
```

## Data attribution and limitations

- Weather: NASA POWER gridded model estimates, not station observations.
- Crop production: documented as DES AP and ANGRAU derived in local records.
- Market prices: documented as AGMARKNET and ANGRAU derived in local records.
- CEDA, AP DES, data.gov.in and ANGRAU reuse conditions require review.
- Raw and generated real-world data are excluded until redistribution rights
  are established for each source and derived output.

Public accessibility does not by itself establish redistribution permission.

## Known limitations

- The SQL schema has been statically reviewed but has not been executed against
  a fresh database in this audit.
- The public district template has no codes or centroid coordinates until the
  user supplies values from a source whose terms permit their use.
- APMCs and crop domains have uneven coverage.
- The project does not prove causation.
- API access may require registration or may change.
- Synthetic samples must not be used as real observations.

## Code licensing

No code license is currently claimed or granted by this repository. No
`LICENSE` file has been added; this is an owner decision, not a technical
GitHub publication blocker. Third-party data remain subject to their own terms.

## Public release

See [docs/PUBLIC_RELEASE_READINESS_REPORT.md](docs/PUBLIC_RELEASE_READINESS_REPORT.md)
for the final security and publication review.
