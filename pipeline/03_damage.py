import pandas as pd

from pipeline.common import INTEGRATED, ensure_schema, read_integrated

SOURCE = INTEGRATED


def load_scores(path):
    table = read_integrated(path, ["damage_score", "scor_nesigur"])
    score = pd.to_numeric(table["damage_score"], errors="coerce").clip(0, 1)
    return score.where(~table["scor_nesigur"].astype(bool))


def run(buildings):
    if not SOURCE.exists():
        return ensure_schema(buildings)
    scored = buildings.copy()
    scored["damage_score"] = scored["building_id"].map(load_scores(SOURCE))
    return ensure_schema(scored)
