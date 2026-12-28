# TerraPulse data sources and usage

This document distinguishes public access from redistribution permission.
It does not grant rights that are not established in writing by the source
organization.

| Source | Organization | Verified or documented use | Acquisition | Repository status |
|---|---|---|---|---|
| NASA POWER | NASA | Public API access is documented; attribution is requested. The repository does not include a source-specific data redistribution statement. | API point queries | Raw, processed and weather-derived files are excluded unless independently cleared |
| Andhra Pradesh Directorate of Economics and Statistics | Government of Andhra Pradesh | Publicly accessible reports are documented, but a reusable dataset redistribution licence was not verified during this audit. | Manual report/CSV compilation | Raw, processed and derived files are excluded |
| AGMARKNET | Directorate of Marketing and Inspection, Government of India | Government Open Data Licence v1.0 is asserted in existing project configuration, but the source terms page is not accessible for independent verification here. | Public portal/manual download | Raw, processed and market-derived files are excluded |
| ANGRAU AMIC | Acharya N.G. Ranga Agricultural University | No standalone reuse licence or permission was verified. | Published outlook reports | Raw, processed and derived figures are excluded |
| CEDA | Ashoka University | CEDA's published republishing policy permits non-commercial reuse with attribution and applies a sharing/adaptation policy; commercial use is not permitted. | API/manual compilation reported | Not cleared for unrestricted public redistribution |
| OGD/data.gov.in | Government of India | A machine-readable data-specific licence could not be independently verified during this audit. | API requires a user key | Unused/private access remains excluded |
| IMD station data | India Meteorological Department | Access requires separate institutional approval and/or payment in the project records. | No public data included | Not included |
| LGD district directory | Ministry of Panchayati Raj / Government of India | The official site describes LGD as a standardized directory and source of location codes; a source-specific reuse licence was not found in the reviewed page. | Directory lookup | Public template retains names and project IDs only; LGD codes are null |
| Census of India 2011 | Office of the Registrar General and Census Commissioner / Government of India | The official website policy says reproduction of its material requires permission and prominent acknowledgment. | Census table/code reference | Census codes are null in the public template pending permission |

## Public-source locations

- NASA POWER: https://power.larc.nasa.gov/
- AGMARKNET 2.0: https://agmarknet.gov.in/
- OGD India: https://www.data.gov.in/
- CEDA: https://ceda.ifre.org.in/
- Andhra Pradesh DES: https://des.ap.gov.in/

## Repository publication decisions

- `data/raw/`, `data/interim/`, and `data/processed/` are excluded.
- Generated CSV reports in `reports/**/*.csv` are excluded pending source-by-source clearance.
- Generated collection, data-quality and disruption-summary reports are excluded pending source-by-source clearance.
- Markdown methodology and data dictionaries remain eligible.
- The three synthetic observation fixtures are eligible; the district master
  reference CSV is excluded pending source and reuse verification.
- `config/districts.yaml` remains necessary project configuration and contains
  the original local codes and geographic reference values; it is ignored by
  Git and preserved locally. The tracked `config/districts.example.yaml`
  retains factual district names, project IDs, regions and aliases, while
  leaving LGD/Census codes and centroid coordinates null. No permission or
  coordinate provenance is inferred.
- Public users must obtain and process datasets under the applicable source terms.

## Attribution

Users of NASA-derived data must retain the project citation and verify the NASA
terms for the selected product. CEDA-derived material requires CEDA and author
attribution and must remain within CEDA's non-commercial guidelines. Government
and university sources require separate verification for the exact downloaded
item or report.

## Removing or replacing data

Before adding any real data or derived report:

1. Record the source URL and acquisition date.
2. Save the applicable terms or policy as evidence.
3. Confirm rights for public redistribution, adaptation, and commercial use.
4. Remove personal or confidential fields.
5. Re-run the credential audit and update this document.

For the district setup, copy `config/districts.example.yaml` to the ignored
`config/districts.yaml`, then enter only code/coordinate values obtained from a
source whose terms permit this use. The application cannot collect weather or
build a district master until valid coordinates are locally configured.
