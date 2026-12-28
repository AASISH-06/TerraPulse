# TerraPulse synthetic samples

The three eligible observation CSV files in this directory are **synthetic
demonstration fixtures**. Their rows are reproduced as hand-authored test data
in `tests/conftest.py`; the fixture values are not live observations.

They are designed to preserve TerraPulse column names and foreign-key shapes
for unit tests and first-run demonstrations. They are **not** measurements,
official observations, market transactions, crop estimates, or a substitute
for the excluded real datasets.

Identifiers and source labels that resemble real systems are illustrative only.
For example, source IDs may be retained for schema compatibility; they do not
claim that a synthetic row was obtained from that source.

`district_master_sample.csv` is intentionally excluded from Git because it
contains actual geographic and census reference values rather than synthetic
observations, and its redistribution terms have not been independently
established. It remains untouched locally.

Do not use these files for agricultural, market, policy, or investment decisions.
