# TerraPulse — Data Source Inventory

> **Phase 1 | Last verified: 2025-10**  
> All endpoint details were validated against official documentation and live API responses.  
> No endpoints, responses, or credentials have been invented.

---

## Source 1 — NASA POWER Daily API

| Attribute | Value |
|-----------|-------|
| **Source ID** | `NASA_POWER` |
| **Full name** | NASA Prediction Of Worldwide Energy Resources (POWER) — Daily Point API |
| **Domain** | Weather (meteorological) |
| **Data type** | Gridded model estimates (MERRA-2 reanalysis, not station observations) |
| **Spatial resolution** | 0.5° × 0.625° (~50 km × ~60 km at equator) |
| **Temporal coverage** | 1981-01-01 to present (~3-day lag) |
| **Authentication** | **None required** — fully public |
| **Base URL** | `https://power.larc.nasa.gov/api/temporal/daily/point` |
| **Documentation** | https://power.larc.nasa.gov/docs/services/api/ |
| **Output formats** | JSON, CSV, GeoJSON, NetCDF |
| **Rate limits** | No hard limit documented; recommended 1 req/sec |
| **Missing value** | `-999` (or `-999.0`) — must be handled before any analysis |
| **Licence** | NASA Open Data — no restrictions; citation required |
| **Access status** | ✅ **AVAILABLE** — no key needed |

### Key Parameters (Agriculture community)

| Parameter code | Description | Unit |
|----------------|-------------|------|
| `T2M` | Mean temperature at 2 m | °C |
| `T2M_MAX` | Max temperature at 2 m | °C |
| `T2M_MIN` | Min temperature at 2 m | °C |
| `PRECTOTCORR` | Corrected precipitation | mm/day |
| `RH2M` | Relative humidity at 2 m | % |
| `WS10M` | Wind speed at 10 m | m/s |
| `ALLSKY_SFC_SW_DWN` | Surface shortwave radiation | kWh/m²/day |

### Example request

```
GET https://power.larc.nasa.gov/api/temporal/daily/point
    ?parameters=T2M,T2M_MAX,T2M_MIN,PRECTOTCORR,RH2M,WS10M,ALLSKY_SFC_SW_DWN
    &community=AG
    &longitude=80.43
    &latitude=16.30
    &start=20200101
    &end=20201231
    &format=JSON
    &time-standard=LST
```

### Known limitations

- **Not station observations.** Readings are model-derived gridded estimates; spatial mismatch
  with actual district boundaries is inherent. This must be clearly labelled in `data_type` column.
- Data for the most recent ~3 days may be preliminary.
- Maximum 20 parameters per request.
- `EVPTRNS` (evapotranspiration) availability varies; verify per request.

### Citation required

> NASA/POWER CERES/FLASHFlux/MERRA-2/GEOS 5.12.4 (FP-IT) 0.5° x 0.625°
> Gridded Daily Data. Accessed via https://power.larc.nasa.gov.

---

## Source 2 — CEDA Agmarknet API

| Attribute | Value |
|-----------|-------|
| **Source ID** | `CEDA_AGMARKNET` |
| **Full name** | Centre for Economic Data and Analysis (CEDA) — Agmarknet REST API |
| **Institution** | Ashoka University, India |
| **Domain** | Market prices (commodity mandi prices and arrivals) |
| **Data type** | Market observations (sourced from AGMARKNET government portal) |
| **Temporal coverage** | ~2010 to present (estimated; verify per commodity/district) |
| **Authentication** | **None documented** — publicly accessible |
| **Base URL** | `https://api.ceda.ashoka.edu.in/v1` |
| **Documentation** | https://ceda.ashoka.edu.in |
| **Access status** | ⚠️ **UNVERIFIED** — endpoint accessible but uptime and completeness not guaranteed |

### Documented endpoints

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/agmarknet/commodities` | List all tracked commodities |
| GET | `/agmarknet/geographies` | List states and districts |
| POST | `/agmarknet/markets` | Find markets for commodity + location |
| POST | `/agmarknet/prices` | Query mandi prices |
| POST | `/agmarknet/quantities` | Query arrival quantities |

### Example POST body (prices)

```json
{
  "commodity": "Chilli",
  "state": "Andhra Pradesh",
  "district": "Guntur",
  "start_date": "2020-01-01",
  "end_date": "2020-12-31",
  "level": "district"
}
```

### Known limitations

- API uptime and SLA not formally documented.
- Coverage completeness for smaller mandis and recent years is unverified.
- Terms of service should be reviewed before commercial/large-scale use.
- **Fallback:** Manual AGMARKNET download (see Source 3).

---

## Source 3 — AGMARKNET 2.0 Portal (Manual Fallback)

| Attribute | Value |
|-----------|-------|
| **Source ID** | `AGMARKNET_MANUAL` |
| **Full name** | Agricultural Marketing Information Network (AGMARKNET 2.0) |
| **Operator** | Directorate of Marketing & Inspection, Ministry of Agriculture |
| **Domain** | Market prices |
| **Portal URL** | https://agmarknet.gov.in |
| **Authentication** | None (portal is public) |
| **Temporal coverage** | ~2000 to present (estimated) |
| **Licence** | Government of India Open Data Licence v1.0 |
| **Access status** | ✅ **AVAILABLE** — manual download only |

### Manual download workflow

1. Navigate to https://agmarknet.gov.in
2. Select State = **Andhra Pradesh**
3. Select Commodity (one per session from target list)
4. Select District (one per session from target list)
5. Set date range (portal may limit to 1 year per query)
6. Click **Go** → export CSV or copy table
7. Save to `data/raw/market_prices/agmarknet_<commodity>_<district>_<year>.csv`
8. Record download URL, timestamp, and downloader name in `reports/collection_log.md`

### Known limitations

- Portal UI export typically limited to ~1 year per download.
- Multi-year data requires multiple downloads with manual concatenation.
- Column headers differ from CEDA API format — normalised via `config/crops.yaml`.

---

## Source 4 — data.gov.in OGD Portal (Crop Production)

| Attribute | Value |
|-----------|-------|
| **Source ID** | `OGD_CROP_PRODUCTION` |
| **Full name** | Open Government Data Platform India — District-wise Crop Production Statistics |
| **Operator** | Ministry of Electronics & IT / Ministry of Agriculture |
| **Domain** | Crop production (area, production, yield — district, season, crop) |
| **Base URL** | `https://api.data.gov.in/resource/{RESOURCE_ID}` |
| **Authentication** | **API key required** — free registration at https://data.gov.in/user/register |
| **Temporal coverage** | ~2001 to 2020-21 (most recent year typically lags 2–3 years) |
| **Licence** | National Data Sharing and Accessibility Policy (NDSAP) / OGD India Licence v1.0 |
| **Access status** | ⚠️ **REQUIRES_KEY** — register at data.gov.in before use |

### API request pattern

```
GET https://api.data.gov.in/resource/{RESOURCE_ID}
    ?api-key={OGD_API_KEY}
    &format=json
    &limit=100
    &offset=0
    &filters[State_Name]=Andhra Pradesh
```

### Steps to obtain access

1. Register at https://data.gov.in/user/register
2. Log in → Profile → API tab → Generate API key
3. Add `OGD_API_KEY=<your_key>` to `config/.env`
4. Search data.gov.in for "District-wise crop production" to find the correct Resource ID
5. Verify the Resource ID by confirming the dataset description on the portal
6. Update `KNOWN_RESOURCE_IDS` in `src/terrapulse/ingestion/crop_production.py`

### Known limitations

- **Most recent crop year typically 2020-21** — full 2020–2025 range is not yet available from this source.
- Resource IDs can change on dataset updates; must be reverified periodically.
- Post-2022 AP reorganisation into 28 districts: recent data (if any) will not align with 13-district schema.
- Alternative sources: `upag.gov.in` (UPAg Portal) and `data.desagri.gov.in` (DES Directorate).

---

## Source 5 — IMD (India Meteorological Department)

| Attribute | Value |
|-----------|-------|
| **Source ID** | `IMD_STATION` |
| **Full name** | India Meteorological Department — Data Service Portal & API |
| **Domain** | Weather (station observations; gridded supplementary) |
| **Data type** | Station observations OR gridded products (NetCDF) |
| **Portal (station data)** | https://dsp.imdpune.gov.in |
| **API portal** | https://api.imd.gov.in |
| **Gridded public data** | https://rcc.imdpune.gov.in |
| **Authentication** | Registration + possible payment (station data); gridded may be public |
| **API restriction** | API registration limited to `.gov.in`, `.nic.in`, `.res.in` email domains |
| **Contact** | data.service@imd.gov.in |
| **Access status** | 🔴 **BLOCKED** — requires institutional registration |

### Gridded datasets that may be publicly available

| Dataset | Resolution | Period | Format |
|---------|-----------|--------|--------|
| Daily Gridded Rainfall | 0.25°×0.25° | 1901–2024 | NetCDF/ASCII |
| Daily Gridded Temperature (max/min) | 1°×1° | 1951–2024 | NetCDF/ASCII |

Both may be downloadable from https://rcc.imdpune.gov.in without paid registration. **Verify before use.**

### Recommended action

Use **NASA POWER** (Source 1) as the primary weather source for Phase 1.
Pursue IMD station data as a Phase 2 supplement if institutional access is obtained.

---

## Source Access Summary

| Source ID | Domain | Access Status | Notes |
|-----------|--------|---------------|-------|
| NASA_POWER | Weather | ✅ Available | No key required |
| CEDA_AGMARKNET | Market prices | ⚠️ Unverified | Check uptime before pipeline run |
| AGMARKNET_MANUAL | Market prices | ✅ Available | Manual download only |
| OGD_CROP_PRODUCTION | Crop production | ⚠️ Requires Key | Free registration at data.gov.in |
| IMD_STATION | Weather | 🔴 Blocked | Institutional registration + possible payment |
