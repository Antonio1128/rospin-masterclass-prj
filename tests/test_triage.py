import importlib

import geopandas as gpd
import pandas as pd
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


def test_scores_below_the_threshold_stay_null():
    out = triage_step.run(make([0.1, triage_step.RED_THRESHOLD - 0.01]))
    assert out["triage_status"].isna().all()


def test_buildings_without_a_score_stay_null():
    out = triage_step.run(make([None, float("nan")]))
    assert out["triage_status"].isna().all()


def test_output_keeps_the_schema_columns():
    out = triage_step.run(make([0.9, 0.2]))
    assert list(out.columns) == SCHEMA_FIELDS + ["geometry"]
    assert pd.isna(out.loc[1, "triage_status"])
