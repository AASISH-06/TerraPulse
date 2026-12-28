"""
terrapulse.ingestion.crop_production — data.gov.in OGD API + manual CSV ingestion.

Two access paths:
  1. OGD API (api.data.gov.in/resource/<RESOURCE_ID>) — requires API key in .env.
  2. Manual CSV fallback — place files in data/raw/crop_production/.

Usage:
    from terrapulse.ingestion.crop_production import CropProductionIngestor
    ingestor = CropProductionIngestor()
    ingestor.run_api()          # Requires OGD_API_KEY in config/.env
    ingestor.load_manual_csvs() # For files downloaded manually

Environment variables:
    OGD_API_KEY — required for API access (see config/env.example)
    HTTP_MAX_RETRIES, HTTP_TIMEOUT_SECONDS, HTTP_THROTTLE_SECONDS
"""

from __future__ import annotations

import json
import logging
import os
import pathlib
from datetime import datetime

import pandas as pd
from dotenv import load_dotenv

from terrapulse.common.config import PROJECT_ROOT, get_source
from terrapulse.common.utils import get_with_retry, safe_write, sha256_file, build_provenance

logger = logging.getLogger(__name__)

# Load .env from config/ directory
_ENV_PATH = PROJECT_ROOT / "config" / ".env"
if _ENV_PATH.exists():
    load_dotenv(_ENV_PATH)

RAW_CROP_DIR = PROJECT_ROOT / "data" / "raw" / "crop_production"

# Known OGD resource IDs for AP crop production.
# IMPORTANT: These IDs must be verified on data.gov.in before use.
# Resource IDs can change when datasets are updated.
# Set VERIFIED=False until cross-checked on the portal.
KNOWN_RESOURCE_IDS: list[dict] = [
    {
        "resource_id": "9ef84268-d588-465a-a308-a864a43d0070",
        "description": "District Wise Season Wise Crop Production Statistics (2011–2019 approx.)",
        "verified": False,
        "note": "Verify this ID at https://data.gov.in before use. ID is illustrative.",
    },
]


class CropProductionIngestor:
    """
    Downloads crop production statistics from data.gov.in OGD API or manual CSVs.

    OGD API pattern:
        GET https://api.data.gov.in/resource/{RESOURCE_ID}
            ?api-key={OGD_API_KEY}
            &format=json
            &limit=100
            &offset=<N>
            &filters[State_Name]=Andhra Pradesh

    Authentication:
        OGD_API_KEY environment variable (set in config/.env, never in code).

    Limitations documented at runtime:
        - API key must be pre-obtained from data.gov.in.
        - Most recent available year is typically 2020-21 or earlier.
        - Resource IDs must be confirmed on the portal.
    """

    OGD_BASE = "https://api.data.gov.in/resource"
    SOURCE_ID = "OGD_CROP_PRODUCTION"
    PAGE_SIZE = 100

    def __init__(self) -> None:
        self.source_cfg = get_source(self.SOURCE_ID)
        self.api_key = os.getenv("OGD_API_KEY")
        RAW_CROP_DIR.mkdir(parents=True, exist_ok=True)

    def check_credentials(self) -> bool:
        """Return True if OGD_API_KEY is set (non-empty). Log a clear error if not."""
        if not self.api_key:
            logger.error(
                "OGD_API_KEY is not set. "
                "Register at https://data.gov.in/user/register, obtain an API key, "
                "and add it to config/.env as OGD_API_KEY=<your_key>."
            )
            return False
        return True

    def run_api(
        self,
        resource_id: str | None = None,
        state_filter: str = "Andhra Pradesh",
        overwrite: bool = False,
    ) -> list[dict]:
        """
        Download all pages for a given resource ID.

        Args:
            resource_id  : OGD resource ID (verified on data.gov.in).
                           If None, uses the first verified ID in KNOWN_RESOURCE_IDS.
            state_filter : State name to filter on.
            overwrite    : Skip existing file if False.

        Returns:
            List of provenance dicts (one per downloaded file).
        """
        if not self.check_credentials():
            logger.warning(
                "Skipping OGD API ingestion — no API key. "
                "Use load_manual_csvs() as fallback."
            )
            return []

        if resource_id is None:
            verified = [r for r in KNOWN_RESOURCE_IDS if r.get("verified")]
            if not verified:
                logger.error(
                    "No verified OGD resource IDs available. "
                    "Visit data.gov.in, find the crop production dataset for Andhra Pradesh, "
                    "and note the Resource ID. Update KNOWN_RESOURCE_IDS in "
                    "src/terrapulse/ingestion/crop_production.py."
                )
                return []
            resource_id = verified[0]["resource_id"]

        dest_prefix = f"ogd_crop_{resource_id[:8]}"
        all_records: list[dict] = []
        offset = 0
        total_fetched = 0

        while True:
            url = f"{self.OGD_BASE}/{resource_id}"
            params = {
                "api-key": self.api_key,
                "format": "json",
                "limit": self.PAGE_SIZE,
                "offset": offset,
                "filters[State_Name]": state_filter,
            }

            logger.info(
                "OGD API: resource=%s offset=%d", resource_id[:8] + "…", offset
            )

            try:
                resp = get_with_retry(url, params=params)
            except Exception as exc:
                logger.error("OGD API request failed at offset %d: %s", offset, exc)
                break

            data = resp.json()
            records = data.get("records", [])
            if not records:
                logger.info("No more records at offset %d.", offset)
                break

            all_records.extend(records)
            total_fetched += len(records)
            logger.info(
                "Fetched %d records (total so far: %d).", len(records), total_fetched
            )

            total_count = int(data.get("total", 0))
            if total_fetched >= total_count:
                break
            offset += self.PAGE_SIZE

        if not all_records:
            logger.warning("No records fetched for resource %s.", resource_id)
            return []

        dest = RAW_CROP_DIR / f"{dest_prefix}_{state_filter.replace(' ', '_')}.json"
        payload = {
            "_terrapulse_meta": {
                "source_id": self.SOURCE_ID,
                "resource_id": resource_id,
                "state_filter": state_filter,
                "record_count": len(all_records),
                "retrieved_at_utc": datetime.utcnow().isoformat() + "Z",
            },
            "records": all_records,
        }

        try:
            safe_write(dest, json.dumps(payload, indent=2, ensure_ascii=False), overwrite=overwrite)
        except FileExistsError as exc:
            logger.warning("%s", exc)
            return []

        checksum = sha256_file(dest)
        prov = build_provenance(
            source_id=self.SOURCE_ID,
            url=f"{self.OGD_BASE}/{resource_id}",
            method="api",
            dest_path=dest,
            checksum=checksum,
        )
        prov["record_count"] = len(all_records)
        return [prov]

    # ------------------------------------------------------------------
    # Manual CSV loader
    # ------------------------------------------------------------------

    def load_manual_csvs(self) -> pd.DataFrame:
        """
        Load all CSV files placed manually in data/raw/crop_production/.

        Expected filename convention (not enforced, but recommended):
            <state>_crop_production_<season>_<year>.csv

        Returns:
            Combined DataFrame with a 'source_file' column, or empty DataFrame.
        """
        csv_files = list(RAW_CROP_DIR.glob("*.csv"))
        if not csv_files:
            logger.warning(
                "No CSV files found in %s. "
                "Download from data.gov.in or desagri.gov.in and place them here.",
                RAW_CROP_DIR,
            )
            return pd.DataFrame()

        frames: list[pd.DataFrame] = []
        for fpath in sorted(csv_files):
            logger.info("Loading manual crop production CSV: %s", fpath.name)
            try:
                df = pd.read_csv(fpath, encoding="utf-8", dtype=str)
            except UnicodeDecodeError:
                df = pd.read_csv(fpath, encoding="latin-1", dtype=str)
                logger.warning("Used latin-1 fallback for %s", fpath.name)
            except Exception as exc:
                logger.error("Cannot read %s: %s", fpath.name, exc)
                continue

            df["source_file"] = fpath.name
            df["source_id"] = "OGD_MANUAL"
            frames.append(df)

        if not frames:
            return pd.DataFrame()

        combined = pd.concat(frames, ignore_index=True)
        logger.info(
            "Loaded %d rows from %d manual crop production CSV(s).",
            len(combined),
            len(frames),
        )
        return combined

    def list_raw_files(self) -> list[pathlib.Path]:
        """Return all raw crop production files on disk."""
        return sorted(RAW_CROP_DIR.iterdir())
