"""
tests/test_config.py — Unit tests for terrapulse.common.config.
"""

from pathlib import Path

import pytest
import yaml

from terrapulse.common import config as config_module
from terrapulse.common.config import (
    get_districts,
    get_in_scope_districts,
    get_district_aliases,
    get_crops,
    get_in_scope_crops,
    get_crop_aliases,
    get_sources,
    get_source,
    get_district_centroids,
)


class TestDistricts:
    def test_districts_loaded(self):
        districts = get_districts()
        assert isinstance(districts, list)
        assert len(districts) > 0

    def test_in_scope_districts_count(self):
        in_scope = get_in_scope_districts()
        # Phase 1 selects exactly 10 districts
        assert len(in_scope) == 10

    def test_in_scope_district_fields(self):
        for d in get_in_scope_districts():
            assert "canonical_name" in d
            assert "latitude_centroid" in d
            assert "longitude_centroid" in d
            assert "lgd_code" in d

    def test_canonical_names_unique(self):
        names = [d["canonical_name"] for d in get_districts()]
        assert len(names) == len(set(names)), "Duplicate canonical district names found"

    def test_district_aliases_resolve_to_canonical(self):
        alias_map = get_district_aliases()
        assert alias_map.get("KRISHNA") == "Krishna"
        assert alias_map.get("krishna") == "Krishna"
        assert alias_map.get("Cuddapah") == "Kadapa"
        assert alias_map.get("W.Godavari") == "West Godavari"
        assert alias_map.get("Anantapuramu") == "Anantapur"

    def test_centroids_within_ap_bounds(self):
        centroids = get_district_centroids()
        for name, (lat, lon) in centroids.items():
            assert 12.0 <= lat <= 20.0, f"{name} lat {lat} out of AP range"
            assert 76.0 <= lon <= 85.0, f"{name} lon {lon} out of AP range"

    def test_public_template_has_unset_reference_values(self, monkeypatch):
        template_path = Path(__file__).resolve().parents[1] / "config" / "districts.example.yaml"
        template = yaml.safe_load(template_path.read_text(encoding="utf-8"))
        districts = template["districts"]

        assert len(districts) == 13
        assert sum(d["in_scope"] for d in districts) == 10
        for district in districts:
            assert "latitude_centroid" in district
            assert "longitude_centroid" in district
            assert "lgd_code" in district
            assert "census_2011_code" in district
            assert district["latitude_centroid"] is None
            assert district["longitude_centroid"] is None
            assert district["lgd_code"] is None
            assert district["census_2011_code"] is None

        monkeypatch.setattr(
            config_module,
            "_load_yaml",
            lambda filename: template if filename == "districts.yaml" else None,
        )
        assert len(config_module.get_districts()) == 13
        assert len(config_module.get_in_scope_districts()) == 10
        assert config_module.get_district_aliases()["Cuddapah"] == "Kadapa"
        assert config_module.get_district_centroids() == {}


class TestCrops:
    def test_crops_loaded(self):
        crops = get_crops()
        assert len(crops) >= 8  # At least 8 candidate crops

    def test_in_scope_crops(self):
        crops = get_in_scope_crops()
        canonical_names = {c["canonical_name"] for c in crops}
        expected = {"Paddy", "Chilli", "Cotton", "Maize", "Groundnut", "Red Gram", "Banana", "Tomato"}
        assert expected.issubset(canonical_names)

    def test_crop_aliases_resolve(self):
        alias_map = get_crop_aliases()
        assert alias_map.get("Dhan") == "Paddy"
        assert alias_map.get("Tur") == "Red Gram"
        assert alias_map.get("Arhar") == "Red Gram"
        assert alias_map.get("Kapas") == "Cotton"
        assert alias_map.get("Tamatar") == "Tomato"
        assert alias_map.get("Moongphali") == "Groundnut"


class TestSources:
    def test_sources_loaded(self):
        sources = get_sources()
        assert len(sources) >= 4

    def test_source_lookup(self):
        src = get_source("NASA_POWER")
        assert src["domain"] == "weather"
        assert src["authentication_required"] is False

    def test_source_not_found(self):
        with pytest.raises(KeyError):
            get_source("NONEXISTENT_SOURCE")

    def test_ogd_requires_key(self):
        src = get_source("OGD_CROP_PRODUCTION")
        assert src["authentication_required"] is True

    def test_ceda_base_url(self):
        src = get_source("CEDA_AGMARKNET")
        assert src["base_url"].startswith("https://")
