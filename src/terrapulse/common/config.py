"""
terrapulse.common.config — YAML configuration loader.

Provides cached access to districts.yaml, crops.yaml, and sources.yaml.
All paths are resolved relative to the project root (two levels above src/).
"""

from __future__ import annotations

import functools
import pathlib
from typing import Any

import yaml

# ---------------------------------------------------------------------------
# Path resolution
# ---------------------------------------------------------------------------

# src/terrapulse/common/config.py → project root is 3 levels up
_SRC_DIR = pathlib.Path(__file__).resolve().parent       # common/
_TERRAPULSE_DIR = _SRC_DIR.parent                        # terrapulse/
_SRC_TOP = _TERRAPULSE_DIR.parent                        # src/
PROJECT_ROOT = _SRC_TOP.parent                           # project root

CONFIG_DIR = PROJECT_ROOT / "config"


# ---------------------------------------------------------------------------
# Loader
# ---------------------------------------------------------------------------

@functools.lru_cache(maxsize=None)
def _load_yaml(filename: str) -> Any:
    """Load and cache a YAML file from the config directory."""
    path = CONFIG_DIR / filename
    if not path.exists():
        raise FileNotFoundError(
            f"Configuration file not found: {path}\n"
            f"Expected location: {CONFIG_DIR}"
        )
    with path.open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh)


# ---------------------------------------------------------------------------
# Public accessors
# ---------------------------------------------------------------------------

def get_districts() -> list[dict]:
    """Return the full list of district records from districts.yaml."""
    data = _load_yaml("districts.yaml")
    return data["districts"]


def get_in_scope_districts() -> list[dict]:
    """Return only the districts where in_scope is True."""
    return [d for d in get_districts() if d.get("in_scope", False)]


def get_district_aliases() -> dict[str, str]:
    """
    Return a flat alias → canonical_name mapping for all districts.

    Example:
        {"KRISHNA": "Krishna", "krishna": "Krishna", ...}
    """
    mapping: dict[str, str] = {}
    for district in get_districts():
        canonical = district["canonical_name"]
        mapping[canonical] = canonical
        mapping[canonical.upper()] = canonical
        mapping[canonical.lower()] = canonical
        for alias in district.get("aliases", []):
            mapping[alias] = canonical
    return mapping


def get_crops() -> list[dict]:
    """Return the full list of commodity records from crops.yaml."""
    data = _load_yaml("crops.yaml")
    return data["commodities"]


def get_in_scope_crops() -> list[dict]:
    """Return only the commodities where in_scope is True."""
    return [c for c in get_crops() if c.get("in_scope", True)]


def get_crop_aliases() -> dict[str, str]:
    """
    Return a flat alias → canonical_name mapping for all commodities.

    Example:
        {"PADDY": "Paddy", "Dhan": "Paddy", ...}
    """
    mapping: dict[str, str] = {}
    for crop in get_crops():
        canonical = crop["canonical_name"]
        mapping[canonical] = canonical
        mapping[canonical.upper()] = canonical
        mapping[canonical.lower()] = canonical
        for alias in crop.get("aliases", []):
            mapping[alias] = canonical
    return mapping


def get_sources() -> list[dict]:
    """Return the full list of source records from sources.yaml."""
    data = _load_yaml("sources.yaml")
    return data["sources"]


def get_source(source_id: str) -> dict:
    """Return a single source record by ID, or raise KeyError."""
    for source in get_sources():
        if source["id"] == source_id:
            return source
    raise KeyError(f"Source ID '{source_id}' not found in sources.yaml")


def get_district_centroids() -> dict[str, tuple[float, float]]:
    """
    Return {canonical_name: (latitude, longitude)} for in-scope districts.
    Used by the weather ingestion module to determine query coordinates.
    """
    return {
        d["canonical_name"]: (d["latitude_centroid"], d["longitude_centroid"])
        for d in get_in_scope_districts()
        if isinstance(d.get("latitude_centroid"), (int, float))
        and not isinstance(d.get("latitude_centroid"), bool)
        and isinstance(d.get("longitude_centroid"), (int, float))
        and not isinstance(d.get("longitude_centroid"), bool)
    }
