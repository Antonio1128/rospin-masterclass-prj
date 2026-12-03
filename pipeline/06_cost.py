import pandas as pd
from pipeline.common import ensure_schema

UAH_PER_M2 = 29318        # costul unitar de reconstructie pentru Harkiv
UAH_PER_USD = 45.07       # curs oficial BNU, 1 dec 2026
USD_PER_M2 = UAH_PER_M2 / UAH_PER_USD     # ~650 $/m2
NET_FACTOR = 0.8          # suprafata utila e aprox 80% din intreaga suprafata, restu sunt peretii
DESTROYED_THRESHOLD = 0.92   # damage_score peste asta = distrusa complet, nu mai este de interes pentru noi

GRADES = {
    "destroyed": (1.0, 0.8, 1.0),
    "severe":    (0.6, 0.4, 0.8),
    "orange":    (0.15, 0.05, 0.3),
    "yellow":    (0.05, 0.0, 0.1),
    "green":     (0.0, 0.0, 0.0),
}


def run(buildings):
    out = ensure_schema(buildings)

    levels = pd.to_numeric(out["levels"], errors="coerce")
    height = pd.to_numeric(out["height_m"], errors="coerce")
    levels = levels.fillna((height / 3).round()).fillna(1).clip(lower=1)    # un etaj are aprx 3m, daca nu isi da seama cate etaje are le scoate din impartire
    area = pd.to_numeric(out["area_m2"], errors="coerce").fillna(0)
    gross = area * levels

    damage = pd.to_numeric(out["damage_score"], errors="coerce").fillna(0)
    status = out["triage_status"].fillna("green")
    cls = status.where(status != "red",
                       damage.ge(DESTROYED_THRESHOLD).map({True: "destroyed", False: "severe"}))
    g = cls.map(lambda c: GRADES.get(c, GRADES["green"]))

    out["floor_area_m2"] = (gross * NET_FACTOR).round()
    out["cost_estimate_usd"] = (gross * NET_FACTOR * USD_PER_M2 * g.apply(lambda t: t[0])).round(-3)
    out["cost_low_usd"] = (gross * 0.75 * USD_PER_M2 * g.apply(lambda t: t[1])).round(-3)
    out["cost_high_usd"] = (gross * 0.85 * USD_PER_M2 * g.apply(lambda t: t[2])).round(-3)
    return out