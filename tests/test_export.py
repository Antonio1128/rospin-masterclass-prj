import csv
import importlib
import io
import json

import pytest

buildings_data = importlib.import_module("app.buildings_data")


def feature(building_id, triage=None, label=None, damage=None):
    return {
        "type": "Feature",
        "geometry": {"type": "Polygon", "coordinates": [[[0, 0], [2, 0], [2, 2], [0, 2], [0, 0]]]},
        "properties": {
            "building_id": building_id,
            "triage_status": triage,
            "unosat_label": label,
            "damage_score": damage,
        },
    }


@pytest.fixture
def features():
    return [
        feature("a", triage="red", label="severe", damage=0.9),
        feature("b", label="moderate", damage=0.5),
        feature("c", damage=0.2),
        feature("d"),
    ]


def test_select_without_filters_keeps_everything(features):
    assert len(buildings_data.select(features)) == 4


def test_select_only_red(features):
    chosen = buildings_data.select(features, only_red=True)
    assert [f["properties"]["building_id"] for f in chosen] == ["a"]


def test_select_only_unosat(features):
    chosen = buildings_data.select(features, only_unosat=True)
    assert [f["properties"]["building_id"] for f in chosen] == ["a", "b"]


def test_centre_is_the_mean_of_the_corners():
    assert buildings_data.centre(feature("a")["geometry"]) == (1.0, 1.0)


def test_csv_has_a_row_per_building_with_empty_nulls(features):
    rows = list(csv.DictReader(io.StringIO(buildings_data.to_csv(features))))
    assert len(rows) == 4
    assert rows[0]["triage_status"] == "red"
    assert rows[3]["damage_score"] == ""
    assert rows[0]["centre_lon"] == "1.0"


def test_geojson_round_trips(features):
    collection = json.loads(buildings_data.to_geojson(features))
    assert collection["type"] == "FeatureCollection"
    assert len(collection["features"]) == 4


def test_summary_counts(features):
    stats = buildings_data.summary(features)
    assert stats == {"total": 4, "scored": 3, "red": 1, "labelled": 2, "labels": {"severe": 1, "moderate": 1}}


def test_pick_keeps_only_the_given_ids(features):
    chosen = buildings_data.pick(features, ["b", "d"])
    assert [f["properties"]["building_id"] for f in chosen] == ["b", "d"]


def test_sort_by_damage_puts_highest_first_and_missing_last(features):
    ordered = buildings_data.sort_by_damage(features)
    assert [f["properties"]["building_id"] for f in ordered] == ["a", "b", "c", "d"]


def test_inspection_priorities_exclude_red_and_unassessed():
    candidates = [
        feature("red", triage="red", damage=1),
        feature("unknown", damage=0.8),
        feature("green", triage="green", damage=0.2),
        feature("orange", triage="orange", damage=0.7),
        feature("yellow", triage="yellow", damage=0.4),
        feature("missing-score", triage="yellow"),
    ]
    result = buildings_data.inspection_priorities(candidates)
    assert [f["properties"]["building_id"] for f in result] == [
        "orange", "yellow", "missing-score", "green",
    ]


def test_inspection_priorities_limit_after_sorting():
    candidates = [feature(str(i), triage="orange", damage=i / 100) for i in range(60)]
    result = buildings_data.inspection_priorities(candidates)
    assert len(result) == 50
    assert result[0]["properties"]["building_id"] == "59"
    assert result[-1]["properties"]["building_id"] == "10"


def test_inspection_priorities_rank_status_before_damage_score():
    candidates = [
        feature("green-high", triage="green", damage=0.82),
        feature("yellow", triage="yellow", damage=0.5),
        feature("orange-low", triage="orange", damage=0.3),
    ]
    result = buildings_data.inspection_priorities(candidates)
    assert [f["properties"]["building_id"] for f in result] == ["orange-low", "yellow", "green-high"]
