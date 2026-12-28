"""
scripts/expand_weather_collection.py

Executes NASA POWER daily weather collection for all in-scope AP districts
across the 2020–2025 historical period.
"""

from __future__ import annotations

import logging
import pathlib
import sys
import time

_SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
_PROJECT_ROOT = _SCRIPT_DIR.parent
_SRC_DIR = _PROJECT_ROOT / "src"
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from terrapulse.common.logging_config import setup_logging
setup_logging()

from terrapulse.common.config import get_district_centroids
from terrapulse.ingestion.weather import NASAPowerIngestor

logger = logging.getLogger(__name__)

def main() -> int:
    ingestor = NASAPowerIngestor()
    centroids = get_district_centroids()
    start_year = 2020
    end_year = 2025

    logger.info("=== Starting Expanded Weather Collection (2020–2025) ===")
    logger.info("Target districts (%d): %s", len(centroids), list(centroids.keys()))
    logger.info("Target years: %d to %d", start_year, end_year)

    total_files = 0
    skipped_files = 0
    failed_files = 0

    for district_name, (lat, lon) in centroids.items():
        logger.info("--- District: %s (Lat: %.2f, Lon: %.2f) ---", district_name, lat, lon)
        for year in range(start_year, end_year + 1):
            try:
                record = ingestor._fetch_district_year(
                    district_name=district_name,
                    lat=lat,
                    lon=lon,
                    year=year,
                    overwrite=False,
                )
                if record:
                    total_files += 1
                    checksum_str = record.get('sha256_checksum') or record.get('checksum') or ''
                    logger.info("Downloaded %s %d (Checksum: %s...)", district_name, year, str(checksum_str)[:12])
                else:
                    skipped_files += 1
                # Respect NASA POWER throttling (500ms)
                time.sleep(0.5)
            except Exception as exc:
                failed_files += 1
                logger.error("Failed to fetch %s for year %d: %s", district_name, year, exc)

    logger.info(
        "=== Weather Collection Finished: %d downloaded, %d skipped, %d failed ===",
        total_files, skipped_files, failed_files
    )
    return 0 if failed_files == 0 else 1

if __name__ == "__main__":
    sys.exit(main())
