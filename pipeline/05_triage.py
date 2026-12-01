import numpy as np
import pandas as pd

from pipeline.common import ensure_schema

RED_THRESHOLD = 0.83


def run(buildings):
    triaged = ensure_schema(buildings)
    score = pd.to_numeric(triaged["damage_score"], errors="coerce")
    triaged["triage_status"] = pd.Series(
        np.where(score >= RED_THRESHOLD, "red", None), index=triaged.index, dtype=object
    )
    return triaged
