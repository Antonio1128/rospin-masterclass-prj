from pipeline.common import INTEGRATED, ensure_schema, read_integrated

SOURCE = INTEGRATED
NO_LABEL = "fara_eticheta"


def load_labels(path):
    labels = read_integrated(path, ["unosat_label"])["unosat_label"]
    return labels.where(labels != NO_LABEL)


def run(buildings):
    if not SOURCE.exists():
        return ensure_schema(buildings)
    labelled = buildings.copy()
    labelled["unosat_label"] = labelled["building_id"].map(load_labels(SOURCE))
    return ensure_schema(labelled)
