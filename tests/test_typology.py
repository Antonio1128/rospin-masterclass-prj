import importlib

import geopandas as gpd
import pandas as pd
import pytest
from shapely.geometry import box

from pipeline.common import SCHEMA_FIELDS

typology_step = importlib.import_module("pipeline.02b_typology")

LON, LAT = 36.30, 50.00


def square(n):
    return box(LON + n * 0.01, LAT, LON + n * 0.01 + 0.001, LAT + 0.001)


@pytest.fixture
def source_path(tmp_path):
    rows = [
        {"building_id": "a", "typology_estimated": "large_panel_candidate", "vuln_index_v0": 0.37, "geometry": square(0)},
        {"building_id": "b", "typology_estimated": "unknown", "vuln_index_v0": None, "geometry": square(1)},
        {"building_id": "c", "typology_estimated": "R6", "vuln_index_v0": None, "geometry": square(2)},
    ]
    path = tmp_path / "typology.geojson"
    gpd.GeoDataFrame(rows, geometry="geometry", crs=4326).to_file(path, driver="GeoJSON")
    return path


@pytest.fixture
def buildings():
    ids = ["osm_a", "osm_b", "osm_c", "osm_d"]
    rows = [{"building_id": i, "geometry": square(n)} for n, i in enumerate(ids)]
    return gpd.GeoDataFrame(rows, geometry="geometry", crs=4326)


def test_known_typology_is_joined_by_prefixed_id(source_path, buildings, monkeypatch):
    monkeypatch.setattr(typology_step, "SOURCE", source_path)
    out = typology_step.run(buildings).set_index("building_id")
    assert out.loc["osm_a", "typology"] == "large_panel_candidate"
    assert out.loc["osm_a", "vuln_score"] == pytest.approx(0.37)


def test_unknown_invalid_and_missing_stay_null(source_path, buildings, monkeypatch):
    monkeypatch.setattr(typology_step, "SOURCE", source_path)
    out = typology_step.run(buildings).set_index("building_id")
    for building_id in ["osm_b", "osm_c", "osm_d"]:
        assert pd.isna(out.loc[building_id, "typology"])
        assert pd.isna(out.loc[building_id, "vuln_score"])


def test_missing_source_passes_data_through(tmp_path, buildings, monkeypatch):
    monkeypatch.setattr(typology_step, "SOURCE", tmp_path / "missing.geojson")
    out = typology_step.run(buildings)
    assert list(out.columns) == SCHEMA_FIELDS + ["geometry"]
    assert out["typology"].isna().all()
