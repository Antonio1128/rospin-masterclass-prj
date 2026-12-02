import numpy as np
import pandas as pd
import geopandas as gpd

from pipeline.common import ensure_schema

RED_THRESHOLD = 0.83

RAZA_M = 200            # raza pentru expunere, in metri
N_MAX = 10              # 10+ cladiri distruse in jur = expunere maxima (1.0)
VULN_DEFAULT = 0.60
ORANGE_THRESHOLD = 0.40
YELLOW_THRESHOLD = 0.15


def _exposure(buildings, destroyed):
    proj = buildings.to_crs(32637)
    centres = proj.geometry.centroid
    circles = gpd.GeoDataFrame(geometry=centres.buffer(RAZA_M), crs=proj.crs)
    hits = gpd.GeoDataFrame(geometry=centres[destroyed], crs=proj.crs)

    joined = gpd.sjoin(circles, hits, predicate="contains", how="left")
    counts = joined.groupby(level=0)["index_right"].count().reindex(buildings.index, fill_value=0)

    n = (counts - destroyed.astype(int)).clip(lower=0)
    return n, (n / N_MAX).clip(0, 1)


def run(buildings):
    triaged = ensure_schema(buildings)

    damage = pd.to_numeric(triaged["damage_score"], errors="coerce").fillna(0)
    vuln = pd.to_numeric(triaged["vuln_score"], errors="coerce").fillna(VULN_DEFAULT)

    destroyed = damage >= RED_THRESHOLD
    n_destroyed, exposure = _exposure(triaged, destroyed)
    triaged["n_destroyed_200m"] = n_destroyed
    triaged["exposure_score"] = exposure

    risk = exposure * vuln
    triaged["triage_status"] = pd.Series(
        np.select(
            [destroyed, risk >= ORANGE_THRESHOLD, risk >= YELLOW_THRESHOLD],
            ["red", "orange", "yellow"],
            default="green",
        ),
        index=triaged.index,
        dtype=object,
    )
    return triaged