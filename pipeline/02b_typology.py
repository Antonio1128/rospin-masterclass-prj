from pipeline.common import TYPOLOGY, ensure_schema, read_integrated

SOURCE = TYPOLOGY
TYPES = {
    "large_panel_candidate",
    "panel_construction_candidate",
    "brick_construction_candidate",
    "monolithic_frame_candidate",
}


def load_typology(path):
    table = read_integrated(path, ["typology_estimated", "vuln_index_v0"])
    known = table["typology_estimated"].isin(TYPES)
    table["typology"] = table["typology_estimated"].where(known)
    table["vuln_score"] = table["vuln_index_v0"].where(known).clip(0, 1)
    return table[["typology", "vuln_score"]]


def run(buildings):
    out = ensure_schema(buildings)
    if not SOURCE.exists():
        return out
    table = load_typology(SOURCE)
    for field in table.columns:
        out[field] = out["building_id"].map(table[field])
    return out
