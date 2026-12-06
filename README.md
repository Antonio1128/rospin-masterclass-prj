# re:build (DOCORO)

ROSPIN Satellite Data Processing Masterclass 2026 - Enterprise Software track, Defense domain.

A map of the large buildings in a bombed city (demo: Kharkiv) where each building gets a triage colour: red (destroyed), orange (standing, priority inspection), yellow (monitor), green (nothing urgent), plus an estimated reconstruction cost. Built from free Sentinel-1 radar data and public building data.

## Repository layout

| Folder | Content |
|---|---|
| `pipeline/` | One script per step, run in order, building `buildings.geojson` end to end: `02_buildings`, `02b_typology`, `03_damage`, `04_validate`, `05_triage`, `06_cost.py` |
| `app/` | Streamlit app that reads `buildings.geojson` |
| `docs/schema.md` | Per-building fields, the contract between Data/AI and Development |
| `notebooks/` | Exploration; final code moves to `pipeline/` |
| `tests/` | pytest suite and fixtures |
| `data/` | Local inputs, not in Git. See `data/README.md` |

## Setup

Python 3.11.

```
pip install -r requirements.txt
```

You do not need any keys to run the app or the pipeline as it is now. Keys are only needed to regenerate the satellite results: step 03 (PWTT on Earth Engine) needs `GEE_PROJECT`. In that case put them in a `.env` file in the project root (it is gitignored):

```
GEE_PROJECT=your-earth-engine-project
```

Never commit keys, tokens or service-account files.

## Run the app

```
streamlit run app/main.py
```

It opens at http://localhost:8501 and shows the 2,228 buildings of 400 m2 or larger in Saltivka, read from `app/data/buildings.geojson`. That file is precomputed and committed, so the app runs without any other data. Click a building to see its card, use the sidebar to filter by triage colour, and look for the blue outline: buildings where UNOSAT recorded damage.

Two more pages are listed in the sidebar: **Export** (CSV and GeoJSON download, with optional filters) in `app/pages/1_Export.py`, and **Data and limitations** in `app/pages/2_Data_and_limitations.py`. Both read the same file through `app/buildings_data.py`.

The app needs only `app/requirements.txt` (Streamlit, streamlit-folium, folium), so it can be deployed on Streamlit Community Cloud with `app/main.py` as the main file.

## Run the pipeline

```
python -m pipeline.run_all
```

Runs steps 02, 02b, 03, 04, 05 and 06 in order and writes `data/output/buildings.geojson` (all of Kharkiv) and `app/data/buildings.geojson` (the buildings inside the Saltivka outline, which the app reads). Each step is a module in `pipeline/` with a `run(buildings)` function that takes the buildings table and returns it with its fields filled in. Step 02 reads `data/in_use/buildings_osm_ghsl.geojson`, keeps buildings of at least 400 m2 and converts them to the schema. Height and epoch come from GHSL (a height of 0 counts as missing); levels fall back to the GHSL height divided by 3. The epoch is the dominant one of the GHSL cell, not the age of the building. Step 02b reads `data/in_use/saltivka_typology.geojson` and copies the estimated structural type and its vulnerability index into `typology` and `vuln_score`; unknown types stay `null`. Step 03 reads `data/in_use/saltivka_integrated.geojson` and copies `damage_score`, the PWTT damage score per building computed by Data/AI (90th percentile of the PWTT pixels inside the building, rescaled to 0-1). Scores marked unreliable (fewer than 4 valid pixels) and buildings outside Saltivka keep `damage_score` as `null`. Step 04 reads the same file and copies `unosat_label` (moderate, severe or possible); buildings without a UNOSAT label, or outside Saltivka, keep it `null`. Step 05 sets `triage_status` to `red` for buildings with `damage_score` of 0.83 or more, the same cut-off Data/AI uses for `prezis_avariata`. `exposure_score` is the number of other red buildings within 200 m divided by 10, at most 1. Risk is exposure times `vuln_score` (0.60 when unknown): 0.40 or more is `orange`, 0.15 or more is `yellow`, otherwise `green`. Buildings without a damage score are never green; they stay `null` unless their risk makes them orange or yellow. All thresholds and the default vulnerability are provisional. Step 06 sets `cost_estimate_usd` to floor area (footprint times levels times 0.8) times 650 USD/m2 (29,318 UAH/m2 at 45.07 UAH/USD) times a share of the rebuild cost: 1.0 for red with a damage score of 0.92 or more, 0.6 for other red, 0.15 orange, 0.05 yellow, 0 green. Buildings without a triage status have no cost.

If `data/output/buildings.geojson` is open in QGIS the run fails when writing it. Close the layer first.

## Data contract

Every building is a GeoJSON Feature (Polygon) with these properties. Fields that are not computed yet are `null`, and the app must handle that. Geometry is stored in EPSG:4326; areas and distances are computed in EPSG:32637.

| Field | Type | Example | Filled by | Step |
|---|---|---|---|---|
| building_id | string | osm_123456 | Data/AI | 2 |
| area_m2 | number | 1250 | Data/AI | 2 |
| levels | integer | 9 | Data/AI | 2 |
| height_m | number | 27.0 | Data/AI | 2 |
| epoch | string | 1975-1990 | Data/AI | 2 |
| typology | string | large_panel_candidate | Data/AI | 2b |
| vuln_score | number 0-1 | 0.6 | Data/AI | 2b |
| damage_score | number 0-1 | 0.82 | Data/AI | 3 |
| unosat_label | string | destroyed | Data/AI | 4 |
| exposure_score | number 0-1 | 0.4 | Data/AI | 5 |
| triage_status | red / orange / yellow / green | red | Data/AI | 5 |
| cost_estimate_usd | number | 1850000 | Data/AI | 6 |

Triage colours: red = destroyed, orange = standing and highly exposed (priority inspection), yellow = near hit areas (monitor), green = no signs.

The same table, with more detail, lives in [docs/schema.md](docs/schema.md). Keep both in sync when a field changes.

## Tests

```
pytest
```

## Working on the project

- One branch per feature, for example `feat/pipeline-run-all`, merged into `main` through a pull request.
- `main` must always work. Do not push to it directly.
- Add files by name, not with `git add .`.

## Status

| Part | State |
|---|---|
| Repo structure, schema, fake sample data | Done |
| Streamlit map on fake data | Done |
| Pipeline runner and step 02 (real Kharkiv buildings, 15,811 above 400 m2) | Done |
| Pipeline step 03 (damage score from the Data/AI integrated file, 2,194 of 15,811 buildings scored) | Done |
| Pipeline step 04 (UNOSAT label, 82 of 15,811 buildings labelled) | Done; precision, recall and F1 not computed yet |
| Pipeline step 02b (structural type and vulnerability) | Done; most large buildings have an unknown type |
| Pipeline step 05 (provisional triage with exposure and four colours) | Partial; thresholds not validated |
| Pipeline step 06 (rough reconstruction cost per building) | Done; the rate and the shares are provisional |
| Online deploy, export, "Data and limitations" page | Done |
