import importlib

import geopandas as gpd
import pytest
from shapely.geometry import box

from pipeline.common import SCHEMA_FIELDS

cost_step = importlib.import_module("pipeline.06_cost")


def make(rows):
    data = [
        {
            "building_id": f"osm_{i}",
            "area_m2": row.get("area", 1000),
            "levels": row.get("levels", 5),
            "triage_status": row.get("status"),
            "damage_score": row.get("damage"),
            "geometry": box(i, 0, i + 0.001, 0.001),
        }
        for i, row in enumerate(rows)
    ]
    return gpd.GeoDataFrame(data, geometry="geometry", crs=4326)


def full_cost(area=1000, levels=5):
    return area * levels * cost_step.NET_FACTOR * cost_step.USD_PER_M2


def test_destroyed_building_costs_the_full_rebuild():
    out = cost_step.run(make([{"status": "red", "damage": 0.95}]))
    assert out.loc[0, "cost_estimate_usd"] == pytest.approx(full_cost(), abs=500)


def test_red_below_the_destroyed_threshold_costs_a_share():
    out = cost_step.run(make([{"status": "red", "damage": 0.85}]))
    assert out.loc[0, "cost_estimate_usd"] == pytest.approx(0.6 * full_cost(), abs=500)


def test_cost_falls_with_the_triage_colour():
    rows = [{"status": s, "damage": 0.5} for s in ["orange", "yellow", "green"]]
    costs = list(cost_step.run(make(rows))["cost_estimate_usd"])
    assert costs[0] > costs[1] > costs[2] == 0


def test_unassessed_buildings_have_no_cost():
    out = cost_step.run(make([{"status": None}]))
    assert out["cost_estimate_usd"].isna().all()


def test_missing_levels_fall_back_to_height_then_one():
    rows = make([{"status": "red", "damage": 1.0, "levels": None}])
    rows["height_m"] = [9.0]
    assert cost_step.run(rows).loc[0, "cost_estimate_usd"] == pytest.approx(full_cost(levels=3), abs=500)


def test_output_keeps_the_schema_columns():
    out = cost_step.run(make([{"status": "red", "damage": 1.0}]))
    assert list(out.columns) == SCHEMA_FIELDS + ["geometry"]
