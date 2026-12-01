import importlib

import geopandas as gpd
import pandas as pd
import pytest
from shapely.geometry import box

from pipeline.common import SCHEMA_FIELDS

damage_step = importlib.import_module("pipeline.03_damage")

LON, LAT = 36.30, 50.00


@pytest.fixture
def source_path(tmp_path):
    rows = [
        {"building_id": "a", "damage_score": 0.40, "scor_nesigur": False, "geometry": box(LON, LAT, LON + 0.001, LAT + 0.001)},
        {"building_id": "b", "damage_score": 1.30, "scor_nesigur": False, "geometry": box(LON + 0.01, LAT, LON + 0.011, LAT + 0.001)},
        {"building_id": "c", "damage_score": 0.55, "scor_nesigur": True, "geometry": box(LON + 0.02, LAT, LON + 0.021, LAT + 0.001)},
    ]
    path = tmp_path / "integrated.geojson"
    gpd.GeoDataFrame(rows, geometry="geometry", crs=4326).to_file(path, driver="GeoJSON")
    return path


@pytest.fixture
def buildings():
    ids = ["osm_a", "osm_b", "osm_c", "osm_d"]
    rows = [{"building_id": i, "geometry": box(LON + n, LAT, LON + n + 0.001, LAT + 0.001)} for n, i in enumerate(ids)]
    return gpd.GeoDataFrame(rows, geometry="geometry", crs=4326)


def test_score_is_joined_by_prefixed_id(source_path, buildings, monkeypatch):
    monkeypatch.setattr(damage_step, "SOURCE", source_path)
    out = damage_step.run(buildings).set_index("building_id")
    assert out.loc["osm_a", "damage_score"] == pytest.approx(0.40)


def test_score_is_clipped_to_one(source_path, buildings, monkeypatch):
    monkeypatch.setattr(damage_step, "SOURCE", source_path)
    out = damage_step.run(buildings).set_index("building_id")
    assert out.loc["osm_b", "damage_score"] == 1.0


def test_unreliable_scores_become_null(source_path, buildings, monkeypatch):
    monkeypatch.setattr(damage_step, "SOURCE", source_path)
    out = damage_step.run(buildings).set_index("building_id")
    assert pd.isna(out.loc["osm_c", "damage_score"])


def test_buildings_outside_the_source_stay_null(source_path, buildings, monkeypatch):
    monkeypatch.setattr(damage_step, "SOURCE", source_path)
    out = damage_step.run(buildings).set_index("building_id")
    assert pd.isna(out.loc["osm_d", "damage_score"])


def test_missing_source_passes_data_through(tmp_path, buildings, monkeypatch):
    monkeypatch.setattr(damage_step, "SOURCE", tmp_path / "missing.geojson")
    out = damage_step.run(buildings)
    assert list(out.columns) == SCHEMA_FIELDS + ["geometry"]
    assert out["damage_score"].isna().all()
