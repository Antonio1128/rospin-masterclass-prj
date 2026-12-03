import importlib

import geopandas as gpd
import pytest
from shapely.geometry import box

from pipeline.common import SCHEMA_FIELDS

triage_step = importlib.import_module("pipeline.05_triage")


def make(scores):
    rows = [
        {"building_id": f"osm_{i}", "damage_score": score, "geometry": box(i, 0, i + 0.001, 0.001)}
        for i, score in enumerate(scores)
    ]
    return gpd.GeoDataFrame(rows, geometry="geometry", crs=4326)


def test_scores_at_or_above_the_threshold_are_red():
    out = triage_step.run(make([triage_step.RED_THRESHOLD, 1.0]))
    assert list(out["triage_status"]) == ["red", "red"]


def cluster(scores, vuln=None):
    rows = [
        {
            "building_id": f"osm_{i}",
            "damage_score": score,
            "vuln_score": vuln,
            "geometry": box(36.3 + i * 0.0001, 50.0, 36.30005 + i * 0.0001, 50.00005),
        }
        for i, score in enumerate(scores)
    ]
    return gpd.GeoDataFrame(rows, geometry="geometry", crs=4326)


def test_scored_buildings_away_from_red_ones_are_green():
    out = triage_step.run(make([0.1, triage_step.RED_THRESHOLD - 0.01]))
    assert list(out["triage_status"]) == ["green", "green"]


def test_buildings_without_a_score_or_risk_stay_null():
    out = triage_step.run(make([None, float("nan")]))
    assert out["triage_status"].isna().all()
    assert out["exposure_score"].isna().all()


def test_many_red_neighbours_make_a_building_orange():
    out = triage_step.run(cluster([0.1] + [0.9] * 7))
    assert out.loc[0, "exposure_score"] == pytest.approx(0.7)
    assert out.loc[0, "triage_status"] == "orange"


def test_some_red_neighbours_make_a_building_yellow():
    out = triage_step.run(cluster([None] + [0.9] * 3))
    assert out.loc[0, "triage_status"] == "yellow"


def test_known_vulnerability_replaces_the_default():
    out = triage_step.run(cluster([0.1] + [0.9] * 3, vuln=0.37))
    assert out.loc[0, "triage_status"] == "green"


def test_output_keeps_the_schema_columns():
    out = triage_step.run(make([0.9, 0.2]))
    assert list(out.columns) == SCHEMA_FIELDS + ["geometry"]
    assert out.loc[1, "triage_status"] == "green"
