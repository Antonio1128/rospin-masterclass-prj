import pandas as pd

from pipeline.common import ensure_schema

UAH_PER_M2 = 29318
UAH_PER_USD = 45.07
USD_PER_M2 = UAH_PER_M2 / UAH_PER_USD
NET_FACTOR = 0.8
DESTROYED_THRESHOLD = 0.92
FLOOR_HEIGHT_M = 3

SHARE_OF_REBUILD_COST = {
    "destroyed": 1.0,
    "severe": 0.6,
    "orange": 0.15,
    "yellow": 0.05,
    "green": 0.0,
}


def damage_class(status, damage):
    if status != "red":
        return status
    return "destroyed" if damage >= DESTROYED_THRESHOLD else "severe"


def run(buildings):
    out = ensure_schema(buildings)

    levels = pd.to_numeric(out["levels"], errors="coerce")
    height = pd.to_numeric(out["height_m"], errors="coerce")
    levels = levels.fillna((height / FLOOR_HEIGHT_M).round()).fillna(1).clip(lower=1)
    area = pd.to_numeric(out["area_m2"], errors="coerce")
    damage = pd.to_numeric(out["damage_score"], errors="coerce").fillna(0)

    classes = [damage_class(s, d) for s, d in zip(out["triage_status"], damage)]
    share = pd.Series(classes, index=out.index).map(SHARE_OF_REBUILD_COST)
    cost = (area * levels * NET_FACTOR * USD_PER_M2 * share).round(-3)
    out["cost_estimate_usd"] = cost.where(out["triage_status"].notna() & area.notna())
    return out
