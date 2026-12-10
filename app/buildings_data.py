import csv
import io
import json
from collections import Counter
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data" / "buildings.geojson"
STATUS_ORDER = {"orange": 0, "yellow": 1, "green": 2}
FIELDS = [
    "building_id",
    "area_m2",
    "levels",
    "height_m",
    "epoch",
    "typology",
    "vuln_score",
    "damage_score",
    "unosat_label",
    "exposure_score",
    "triage_status",
    "cost_estimate_usd",
]


def read_collection(path=DATA):
    collection = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if not isinstance(collection, dict) or collection.get("type") != "FeatureCollection":
        raise ValueError("Expected a GeoJSON FeatureCollection.")
    features = collection.get("features")
    if not isinstance(features, list):
        raise ValueError("Expected a list of building features.")
    for feature in features:
        if not isinstance(feature, dict) or feature.get("type") != "Feature":
            raise ValueError("Invalid building feature.")
        props = feature.get("properties")
        geometry = feature.get("geometry")
        if not isinstance(props, dict) or not props.get("building_id"):
            raise ValueError("A building is missing its ID or properties.")
        if props.get("triage_status") not in {"red", "orange", "yellow", "green", None}:
            raise ValueError("A building has an invalid triage status.")
        if not isinstance(geometry, dict) or geometry.get("type") != "Polygon":
            raise ValueError("Expected building footprints with Polygon geometry.")
        rings = geometry.get("coordinates")
        if not isinstance(rings, list) or not rings or not isinstance(rings[0], list) or len(rings[0]) < 4:
            raise ValueError("A building has an invalid polygon outline.")
        if any(not isinstance(point, list) or len(point) < 2
               or any(not isinstance(value, (int, float)) for value in point[:2]) for point in rings[0]):
            raise ValueError("A building has invalid coordinates.")
    return collection


def centre(geometry):
    ring = geometry["coordinates"][0]
    points = ring[:-1] or ring
    lon = sum(point[0] for point in points) / len(points)
    lat = sum(point[1] for point in points) / len(points)
    return lon, lat


def select(features, only_red=False, only_unosat=False):
    chosen = features
    if only_red:
        chosen = [f for f in chosen if f["properties"].get("triage_status") == "red"]
    if only_unosat:
        chosen = [f for f in chosen if f["properties"].get("unosat_label") is not None]
    return chosen


def sort_by_damage(features):
    def key(feature):
        score = feature["properties"].get("damage_score")
        return (score is None, -(score or 0))

    return sorted(features, key=key)


def pick(features, ids):
    wanted = set(ids)
    return [f for f in features if f["properties"]["building_id"] in wanted]


def to_csv(features):
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=FIELDS + ["centre_lon", "centre_lat"], lineterminator="\n")
    writer.writeheader()
    for feature in features:
        lon, lat = centre(feature["geometry"])
        row = {field: feature["properties"].get(field) for field in FIELDS}
        row["centre_lon"] = round(lon, 6)
        row["centre_lat"] = round(lat, 6)
        writer.writerow(row)
    return buffer.getvalue()


def to_geojson(features):
    return json.dumps({"type": "FeatureCollection", "features": features}, ensure_ascii=False)


def summary(features):
    properties = [f["properties"] for f in features]
    labels = Counter(p["unosat_label"] for p in properties if p.get("unosat_label") is not None)
    return {
        "total": len(properties),
        "scored": sum(p.get("damage_score") is not None for p in properties),
        "red": sum(p.get("triage_status") == "red" for p in properties),
        "labelled": sum(labels.values()),
        "labels": dict(labels),
    }


def inspection_priorities(features):
    eligible = [
        feature for feature in features
        if feature["properties"].get("triage_status") in {"orange", "yellow", "green"}
    ]
    return sorted(sort_by_damage(eligible), key=lambda f: STATUS_ORDER[f["properties"]["triage_status"]])[:50]
