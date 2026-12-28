"""
scripts/fetch_nasa_power_sample.py

Standalone script to fetch a small NASA POWER sample for Guntur district
(2020-01-01 to 2020-01-07) and save it to data/raw/weather/.

This script verifies that the NASA POWER API is accessible and that the
response structure matches the expected format.

Usage:
    python scripts/fetch_nasa_power_sample.py

No API key or environment variables required.
"""

from __future__ import annotations

import json
import pathlib
import sys
import urllib.request
import urllib.parse
from datetime import datetime

_SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
_PROJECT_ROOT = _SCRIPT_DIR.parent
sys.path.insert(0, str(_PROJECT_ROOT / "src"))

BASE_URL = "https://power.larc.nasa.gov/api/temporal/daily/point"
PARAMS = {
    "parameters": "T2M,T2M_MAX,T2M_MIN,PRECTOTCORR,RH2M,WS10M,ALLSKY_SFC_SW_DWN",
    "community": "AG",
    "longitude": "80.43",    # Guntur centroid
    "latitude": "16.30",
    "start": "20200101",
    "end": "20200107",
    "format": "JSON",
    "time-standard": "LST",
}

DEST = _PROJECT_ROOT / "data" / "raw" / "weather" / "nasa_power_guntur_sample_2020_jan.json"


def main() -> int:
    print(f"[{datetime.utcnow().isoformat()}Z] Fetching NASA POWER sample for Guntur 2020-01-01:07")
    query = urllib.parse.urlencode(PARAMS)
    url = f"{BASE_URL}?{query}"
    print(f"URL: {url}")

    try:
        with urllib.request.urlopen(url, timeout=30) as resp:
            raw_bytes = resp.read()
    except Exception as exc:
        print(f"ERROR: Could not connect to NASA POWER API: {exc}")
        print("Check your internet connection and try again.")
        return 1

    try:
        payload = json.loads(raw_bytes)
    except json.JSONDecodeError as exc:
        print(f"ERROR: Response is not valid JSON: {exc}")
        return 1

    # Basic sanity checks
    if "properties" not in payload:
        print(f"WARNING: 'properties' key not in response. Keys present: {list(payload.keys())}")
    else:
        params_returned = payload.get("properties", {}).get("parameter", {})
        print(f"Parameters returned: {list(params_returned.keys())}")
        first_param = next(iter(params_returned.values()), {})
        dates_returned = sorted(first_param.keys())[:3]
        print(f"First three dates: {dates_returned}")

    # Enrich with meta
    payload["_terrapulse_meta"] = {
        "district_name": "Guntur",
        "latitude_queried": 16.30,
        "longitude_queried": 80.43,
        "source_id": "NASA_POWER",
        "data_type": "gridded_model",
        "retrieved_at_utc": datetime.utcnow().isoformat() + "Z",
        "spatial_note": "0.5°×0.625° gridded model — not a station observation.",
    }

    DEST.parent.mkdir(parents=True, exist_ok=True)
    if DEST.exists():
        print(f"File already exists: {DEST} — skipping overwrite.")
        return 0

    with DEST.open("w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2, ensure_ascii=False)

    import hashlib
    sha256 = hashlib.sha256(DEST.read_bytes()).hexdigest()
    print(f"Saved: {DEST}")
    print(f"SHA-256: {sha256}")
    print(f"Size: {DEST.stat().st_size} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
