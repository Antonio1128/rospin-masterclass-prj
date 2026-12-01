import importlib

import geopandas as gpd
import pandas as pd
import pytest
from shapely.geometry import box

from pipeline.common import SCHEMA_FIELDS

validate_step = importlib.import_module("pipeline.04_validate")

LON, LAT = 36.30, 50.00


@pytest.fixture
def source_path(tmp_path):
    rows = [
        {"building_id": "a", "unosat_label": "severe", "geometry": box(LON, LAT, LON + 0.001, LAT + 0.001)},
        {"building_id": "b", "unosat_label": "moderate", "geometry": box(LON + 0.01, LAT, LON + 0.011, LAT + 0.001)},
        {"building_id": "c", "unosat_label": "fara_eticheta", "geometry": box(LON + 0.02, LAT, LON + 0.021, LAT + 0.001)},
    ]
    path = tmp_path / "integrated.geojson"
    gpd.GeoDataFrame(rows, geometry="geometry", crs=4326).to_file(path, driver="GeoJSON")
    return path


@pytest.fixture
def buildings():
    ids = ["osm_a", "osm_b", "osm_c", "osm_d"]
    rows = [{"building_id": i, "geometry": box(LON + n, LAT, LON + n + 0.001, LAT + 0.001)} for n, i in enumerate(ids)]
    return gpd.GeoDataFrame(rows, geometry="geometry", crs=4326)


def test_label_is_joined_by_prefixed_id(source_path, buildings, monkeypatch):
    monkeypatch.setattr(validate_step, "SOURCE", source_path)
    out = validate_step.run(buildings).set_index("building_id")
    assert out.loc["osm_a", "unosat_label"] == "severe"
    assert out.loc["osm_b", "unosat_label"] == "moderate"


def test_unlabelled_buildings_stay_null(source_path, buildings, monkeypatch):
    monkeypatch.setattr(validate_step, "SOURCE", source_path)
    out = validate_step.run(buildings).set_index("building_id")
    assert pd.isna(out.loc["osm_c", "unosat_label"])
    assert pd.isna(out.loc["osm_d", "unosat_label"])


def test_missing_source_passes_data_through(tmp_path, buildings, monkeypatch):
    monkeypatch.setattr(validate_step, "SOURCE", tmp_path / "missing.geojson")
    out = validate_step.run(buildings)
    assert list(out.columns) == SCHEMA_FIELDS + ["geometry"]
    assert out["unosat_label"].isna().all()
