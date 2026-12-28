"""
terrapulse.ingestion.market_prices — CEDA / AGMARKNET market price ingestion.

Two access paths are supported:
  1. CEDA API  (api.ceda.ashoka.edu.in/v1)  — programmatic, no auth required.
  2. Manual CSV export from agmarknet.gov.in — for gaps not covered by the API.

Usage:
    from terrapulse.ingestion.market_prices import MarketPriceIngestor
    ingestor = MarketPriceIngestor()

    # Via CEDA API
    ingestor.run_api(start_date="2020-01-01", end_date="2024-12-31")

    # Load manually downloaded CSVs
    ingestor.load_manual_csvs()

Environment variables:
    HTTP_MAX_RETRIES, HTTP_TIMEOUT_SECONDS, HTTP_THROTTLE_SECONDS
"""

from __future__ import annotations

import csv
import json
import logging
import pathlib
from datetime import date, datetime

import pandas as pd

from terrapulse.common.config import (
    get_in_scope_districts,
    get_in_scope_crops,
    get_source,
    PROJECT_ROOT,
)
from terrapulse.common.utils import post_with_retry, safe_write, sha256_file, build_provenance

logger = logging.getLogger(__name__)

RAW_PRICES_DIR = PROJECT_ROOT / "data" / "raw" / "market_prices"


class MarketPriceIngestor:
    """
    Downloads or loads market price data from CEDA/AGMARKNET.

    CEDA API endpoints (base: https://api.ceda.ashoka.edu.in/v1):
        POST /agmarknet/prices       — daily mandi prices
        POST /agmarknet/quantities   — daily arrival quantities
        GET  /agmarknet/commodities  — commodity list
        GET  /agmarknet/geographies  — geography list

    Raw files are saved as JSON (API) or CSV (manual) under data/raw/market_prices/.
    """

    CEDA_BASE = "https://api.ceda.ashoka.edu.in/v1"
    SOURCE_ID = "CEDA_AGMARKNET"

    def __init__(self) -> None:
        self.source_cfg = get_source(self.SOURCE_ID)
        self.districts = get_in_scope_districts()
        self.crops = get_in_scope_crops()
        RAW_PRICES_DIR.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------
    # API ingestion
    # ------------------------------------------------------------------

    def run_api(
        self,
        start_date: str = "2020-01-01",
        end_date: str | None = None,
        overwrite: bool = False,
    ) -> list[dict]:
        """
        Fetch prices via CEDA API for all in-scope district × crop combinations.

        Args:
            start_date : ISO date string (YYYY-MM-DD).
            end_date   : ISO date string; defaults to today.
            overwrite  : Skip existing files if False.

        Returns:
            List of provenance dicts.
        """
        if end_date is None:
            end_date = date.today().isoformat()

        provenance_records: list[dict] = []
        try:
            for crop in self.crops:
                for district in self.districts:
                    record = self._fetch_prices(
                        crop_name=crop["canonical_name"],
                        district_name=district["canonical_name"],
                        start_date=start_date,
                        end_date=end_date,
                        overwrite=overwrite,
                    )
                    if record:
                        provenance_records.append(record)
        except PermissionError as exc:
            logger.warning(
                "Halting automated CEDA API requests: %s. "
                "CEDA API requires institutional credentials/token. "
                "Proceeding with manual AGMARKNET files if present.",
                exc,
            )

        logger.info(
            "CEDA market price ingestion complete. %d file(s) written.",
            len(provenance_records),
        )
        return provenance_records

    def _fetch_prices(
        self,
        crop_name: str,
        district_name: str,
        start_date: str,
        end_date: str,
        overwrite: bool,
    ) -> dict | None:
        """Fetch prices for one crop × district combination."""
        crop_slug = crop_name.lower().replace(" ", "_")
        district_slug = district_name.lower().replace(" ", "_")
        dest = RAW_PRICES_DIR / f"ceda_prices_{crop_slug}_{district_slug}.json"

        if dest.exists() and not overwrite:
            logger.info("Skipping (exists): %s", dest.name)
            return None

        url = f"{self.CEDA_BASE}/agmarknet/prices"
        body = {
            "commodity": crop_name,
            "state": "Andhra Pradesh",
            "district": district_name,
            "start_date": start_date,
            "end_date": end_date,
            "level": "district",
        }

        logger.info(
            "CEDA API: crop=%s district=%s %s -> %s",
            crop_name,
            district_name,
            start_date,
            end_date,
        )

        try:
            resp = post_with_retry(url, json_body=body)
        except Exception as exc:
            logger.error(
                "CEDA API failed for %s / %s: %s. "
                "Fallback: use manual AGMARKNET download.",
                crop_name,
                district_name,
                exc,
            )
            if "401" in str(exc) or "Unauthorized" in str(exc):
                raise PermissionError(f"CEDA API 401 Unauthorized: {exc}")
            return None

        payload = resp.json()
        payload["_terrapulse_meta"] = {
            "source_id": self.SOURCE_ID,
            "crop_name": crop_name,
            "district_name": district_name,
            "start_date": start_date,
            "end_date": end_date,
            "retrieved_at_utc": datetime.utcnow().isoformat() + "Z",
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
            url=url,
            method="api",
            dest_path=dest,
            checksum=checksum,
        )
        prov.update({"crop_name": crop_name, "district_name": district_name})
        return prov

    # ------------------------------------------------------------------
    # Manual CSV loader
    # ------------------------------------------------------------------

    def load_manual_csvs(self) -> pd.DataFrame:
        """
        Load all manually downloaded AGMARKNET CSVs from data/raw/market_prices/.

        Expected filename convention:
            agmarknet_<commodity>_<district>_<year>.csv

        Files that do not match this convention are logged and skipped.

        Returns:
            Combined DataFrame with a 'source_file' column for traceability.
            Returns an empty DataFrame if no files are found.
        """
        csv_files = list(RAW_PRICES_DIR.glob("agmarknet_*.csv"))
        if not csv_files:
            logger.warning(
                "No manual AGMARKNET CSV files found in %s. "
                "See reports/source_inventory.md for manual download instructions.",
                RAW_PRICES_DIR,
            )
            return pd.DataFrame()

        frames: list[pd.DataFrame] = []
        for fpath in sorted(csv_files):
            logger.info("Loading manual CSV: %s", fpath.name)
            try:
                df = pd.read_csv(fpath, encoding="utf-8", dtype=str)
            except UnicodeDecodeError:
                try:
                    df = pd.read_csv(fpath, encoding="latin-1", dtype=str)
                    logger.warning("Used latin-1 fallback encoding for %s", fpath.name)
                except Exception as exc:
                    logger.error("Cannot read %s: %s", fpath.name, exc)
                    continue
            except Exception as exc:
                logger.error("Cannot read %s: %s", fpath.name, exc)
                continue

            df["source_file"] = fpath.name
            df["source_id"] = "AGMARKNET_MANUAL"
            frames.append(df)

        if not frames:
            return pd.DataFrame()

        combined = pd.concat(frames, ignore_index=True)
        logger.info(
            "Loaded %d rows from %d manual AGMARKNET CSV(s).",
            len(combined),
            len(frames),
        )
        return combined

    def list_raw_files(self) -> list[pathlib.Path]:
        """Return all raw market price files on disk."""
        return sorted(RAW_PRICES_DIR.iterdir())
