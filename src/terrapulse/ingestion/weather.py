"""
terrapulse.ingestion.weather — NASA POWER Daily API ingestion.

Downloads daily meteorological data for each in-scope AP district centroid
and saves one JSON file per district-year under data/raw/weather/.

Usage:
    from terrapulse.ingestion.weather import NASAPowerIngestor
    ingestor = NASAPowerIngestor()
    ingestor.run(start_year=2020, end_year=2024)

Environment variables (see config/env.example):
    HTTP_MAX_RETRIES, HTTP_TIMEOUT_SECONDS, HTTP_THROTTLE_SECONDS
"""

from __future__ import annotations

import json
import logging
import pathlib
from datetime import date, datetime

from terrapulse.common.config import (
    get_district_centroids,
    get_in_scope_districts,
    get_source,
    PROJECT_ROOT,
)
from terrapulse.common.utils import get_with_retry, safe_write, sha256_file, build_provenance

logger = logging.getLogger(__name__)

RAW_WEATHER_DIR = PROJECT_ROOT / "data" / "raw" / "weather"

# NASA POWER parameters requested (Agriculture community)
POWER_PARAMETERS = [
    "T2M",           # Temperature at 2 m (°C)
    "T2M_MAX",       # Daily max temperature at 2 m (°C)
    "T2M_MIN",       # Daily min temperature at 2 m (°C)
    "PRECTOTCORR",   # Corrected precipitation (mm/day)
    "RH2M",          # Relative humidity at 2 m (%)
    "WS10M",         # Wind speed at 10 m (m/s)
    "ALLSKY_SFC_SW_DWN",  # Surface shortwave radiation (kWh/m²/day)
]

MISSING_VALUE = -999  # NASA POWER fill value for missing data


class NASAPowerIngestor:
    """
    Downloads NASA POWER daily data for each in-scope district centroid.

    One JSON file is written per (district, year) to data/raw/weather/.
    Files are named: nasa_power_<district_id>_<year>.json

    The ingestion is idempotent: existing files are NOT overwritten unless
    the caller explicitly passes overwrite=True.
    """

    BASE_URL = "https://power.larc.nasa.gov/api/temporal/daily/point"
    SOURCE_ID = "NASA_POWER"

    def __init__(self) -> None:
        self.source_cfg = get_source(self.SOURCE_ID)
        self.centroids = get_district_centroids()
        RAW_WEATHER_DIR.mkdir(parents=True, exist_ok=True)

    def run(
        self,
        start_year: int = 2020,
        end_year: int | None = None,
        overwrite: bool = False,
    ) -> list[dict]:
        """
        Download data for all in-scope districts and the given year range.

        Args:
            start_year : First year to download (inclusive).
            end_year   : Last year to download (inclusive). Defaults to current year.
            overwrite  : If False, skip files that already exist.

        Returns:
            List of provenance dicts for every file written.
        """
        if end_year is None:
            end_year = date.today().year

        missing_centroids = [
            district["canonical_name"]
            for district in get_in_scope_districts()
            if district["canonical_name"] not in self.centroids
        ]
        if missing_centroids:
            raise ValueError(
                "Valid district centroid coordinates are missing for "
                f"{', '.join(missing_centroids)}. Fill config/districts.yaml "
                "from a source whose terms permit this use before collecting "
                "weather data."
            )

        provenance_records: list[dict] = []
        for district_name, (lat, lon) in self.centroids.items():
            for year in range(start_year, end_year + 1):
                record = self._fetch_district_year(
                    district_name, lat, lon, year, overwrite
                )
                if record:
                    provenance_records.append(record)

        logger.info(
            "NASA POWER ingestion complete. %d file(s) written.",
            len(provenance_records),
        )
        return provenance_records

    def _fetch_district_year(
        self,
        district_name: str,
        lat: float,
        lon: float,
        year: int,
        overwrite: bool,
    ) -> dict | None:
        """
        Fetch one district-year and save to disk.

        Returns provenance dict on success, None if file was skipped.
        """
        district_slug = district_name.lower().replace(" ", "_")
        dest = RAW_WEATHER_DIR / f"nasa_power_{district_slug}_{year}.json"

        if dest.exists() and not overwrite:
            logger.info("Skipping (already exists): %s", dest.name)
            return None

        # NASA POWER does not serve future years
        if year > date.today().year:
            logger.warning("Skipping future year %d for district '%s'.", year, district_name)
            return None

        start_str = f"{year}0101"
        end_str = f"{year}1231" if year < date.today().year else date.today().strftime("%Y%m%d")

        params = {
            "parameters": ",".join(POWER_PARAMETERS),
            "community": "AG",
            "longitude": lon,
            "latitude": lat,
            "start": start_str,
            "end": end_str,
            "format": "JSON",
            "time-standard": "LST",
        }

        url = self.BASE_URL
        logger.info(
            "Fetching NASA POWER: district=%s year=%d lat=%.4f lon=%.4f",
            district_name,
            year,
            lat,
            lon,
        )

        try:
            resp = get_with_retry(url, params=params)
        except Exception as exc:
            logger.error(
                "Failed to fetch NASA POWER for %s %d: %s",
                district_name,
                year,
                exc,
            )
            return None

        # Enrich with our own metadata before saving
        payload = resp.json()
        payload["_terrapulse_meta"] = {
            "district_name": district_name,
            "latitude_queried": lat,
            "longitude_queried": lon,
            "year": year,
            "source_id": self.SOURCE_ID,
            "retrieved_at_utc": datetime.utcnow().isoformat() + "Z",
            "data_type": "gridded_model",
            "spatial_resolution_model": "Parameter-specific: GMAO MERRA-2 0.5°×0.625° for meteorological variables; CERES/SYN1DEG 1.0°×1.0° for surface solar radiation.",
            "parameter_resolutions": {
                "T2M": "0.5°×0.625° (GMAO MERRA-2)",
                "T2M_MAX": "0.5°×0.625° (GMAO MERRA-2)",
                "T2M_MIN": "0.5°×0.625° (GMAO MERRA-2)",
                "PRECTOTCORR": "0.5°×0.625° (GMAO MERRA-2)",
                "RH2M": "0.5°×0.625° (GMAO MERRA-2)",
                "WS10M": "0.5°×0.625° (GMAO MERRA-2)",
                "ALLSKY_SFC_SW_DWN": "1.0°×1.0° (CERES / SYN1DEG)",
            },
            "spatial_note": (
                "Gridded model estimates queried at district centroid coordinates. "
                "Not direct weather station observations."
            ),
        }

        content = json.dumps(payload, indent=2, ensure_ascii=False)
        try:
            safe_write(dest, content, overwrite=overwrite)
        except FileExistsError as exc:
            logger.warning("%s", exc)
            return None

        checksum = sha256_file(dest)
        prov = build_provenance(
            source_id=self.SOURCE_ID,
            url=resp.url,
            method="api",
            dest_path=dest,
            checksum=checksum,
        )
        prov["district_name"] = district_name
        prov["year"] = year
        return prov

    def list_raw_files(self) -> list[pathlib.Path]:
        """Return all NASA POWER raw JSON files present on disk."""
        return sorted(RAW_WEATHER_DIR.glob("nasa_power_*.json"))

    def parse_raw_file(self, path: pathlib.Path) -> pd.DataFrame:
        """Parse a single NASA POWER raw JSON file into a weather_daily DataFrame."""
        import pandas as pd
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)

        meta = data.get("_terrapulse_meta", {})
        district_name = meta.get("district_name", "")

        district_id = None
        from terrapulse.common.config import get_districts, get_district_aliases
        for d in get_districts():
            if d["canonical_name"].lower() == district_name.lower():
                district_id = d["id"]
                break
        if not district_id:
            aliases = get_district_aliases()
            canon = aliases.get(district_name) or aliases.get(district_name.lower())
            if canon:
                for d in get_districts():
                    if d["canonical_name"].lower() == canon.lower():
                        district_id = d["id"]
                        break
        if not district_id:
            district_id = "UNKNOWN"

        lat = meta.get("latitude_queried", data.get("geometry", {}).get("coordinates", [0, 0])[1])
        lon = meta.get("longitude_queried", data.get("geometry", {}).get("coordinates", [0, 0])[0])
        source_id = meta.get("source_id", self.SOURCE_ID)
        data_type = meta.get("data_type", "gridded_model")
        retrieved_at = meta.get("retrieved_at_utc", "")

        param_dict = data.get("properties", {}).get("parameter", {})
        dates = set()
        for p_data in param_dict.values():
            dates.update(p_data.keys())

        param_meta = data.get("parameters", {}).get("ALLSKY_SFC_SW_DWN", {})
        rad_units = param_meta.get("units", "")

        rows = []
        for d_str in sorted(dates):
            if len(d_str) == 8:
                formatted_date = f"{d_str[:4]}-{d_str[4:6]}-{d_str[6:]}"
            else:
                formatted_date = d_str

            row = {
                "district_id": district_id,
                "district_name": district_name,
                "date": formatted_date,
                "source_id": source_id,
                "data_type": data_type,
                "latitude_queried": float(lat),
                "longitude_queried": float(lon),
                "T2M": param_dict.get("T2M", {}).get(d_str),
                "T2M_MAX": param_dict.get("T2M_MAX", {}).get(d_str),
                "T2M_MIN": param_dict.get("T2M_MIN", {}).get(d_str),
                "PRECTOTCORR": param_dict.get("PRECTOTCORR", {}).get(d_str),
                "RH2M": param_dict.get("RH2M", {}).get(d_str),
                "WS10M": param_dict.get("WS10M", {}).get(d_str),
                "source_file": path.name,
                "retrieved_at_utc": retrieved_at,
            }
            rad_val = param_dict.get("ALLSKY_SFC_SW_DWN", {}).get(d_str)
            if rad_val is not None and "MJ" in rad_units:
                # Standardize units: NASA POWER MJ/m^2/day -> kWh/m^2/day (1 kWh = 3.6 MJ)
                # Keep _raw_ALLSKY_SFC_SW_DWN for provenance tracking
                row["_raw_ALLSKY_SFC_SW_DWN"] = rad_val
                row["ALLSKY_SFC_SW_DWN"] = round(rad_val / 3.6, 4)
            else:
                row["ALLSKY_SFC_SW_DWN"] = rad_val

            rows.append(row)
        return pd.DataFrame(rows)

    def load_all_raw(self) -> pd.DataFrame:
        """Parse all raw JSON files in data/raw/weather into a single DataFrame."""
        import pandas as pd
        frames = [self.parse_raw_file(p) for p in self.list_raw_files()]
        if not frames:
            return pd.DataFrame()
        return pd.concat(frames, ignore_index=True)
