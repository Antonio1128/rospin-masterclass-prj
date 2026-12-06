import importlib

from pipeline.common import APP_OUTPUT, BOUNDARY, OUTPUT, clip_to_boundary, write

STEPS = ["02_buildings", "02b_typology", "03_damage", "04_validate", "05_triage", "06_cost"]


def main():
    buildings = None
    for name in STEPS:
        module = importlib.import_module(f"pipeline.{name}")
        buildings = module.run(buildings)
        print(f"{name}: {len(buildings)} buildings")
    write(buildings)
    print(f"wrote {OUTPUT}")
    if BOUNDARY.exists():
        demo = clip_to_boundary(buildings)
        write(demo, APP_OUTPUT)
        print(f"wrote {APP_OUTPUT} ({len(demo)} buildings)")


if __name__ == "__main__":
    main()
