# re:build (DOCORO)

ROSPIN Satellite Data Processing Masterclass 2026 - Enterprise Software track, Defense domain.

A web map of the large buildings (400 m2 or more) of Saltivka, a district of Kharkiv, Ukraine. Each building gets a triage colour, a damage score, a risk based on its surroundings and a rough reconstruction cost, built from free Sentinel-1 radar data and public building data. It helps decide which buildings to inspect first. It does not say whether a building is structurally safe.

**Live app: https://rebuild-docoro.streamlit.app**

| Colour | Meaning |
|---|---|
| Red | Radar shows a strong change after the start of the war (damage score 0.83 or more) |
| Orange | Not red, but many red buildings nearby and a vulnerable structure: priority inspection |
| Yellow | Some red buildings nearby: monitor |
| Green | Assessed, no strong signal. Not a guarantee that the building is safe |
| Grey | Not assessed (too few radar pixels) |

A blue outline means UNOSAT recorded damage on the building. The data covers February to June 2022, not the situation today. Read the **Data and limitations** page of the app before using the numbers.

## Run it in under 10 minutes

You need Python 3.11 and Git. No keys and no extra data are needed: the results are precomputed and committed in `app/data/buildings.geojson`.

```
git clone https://github.com/Antonio1128/rospin-masterclass-prj.git
cd rospin-masterclass-prj
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
streamlit run app/main.py
```

On macOS or Linux, activate with `source .venv/bin/activate` instead. The app opens at http://localhost:8501.

Run the tests with `pytest`. They use a small fake dataset in `tests/fixtures` and run on every push through GitHub Actions.

## What is in the app

- **Map** (`app/main.py`): buildings coloured by triage, filters, a building card and a list of inspection priorities linked to the map.
- **Export** (`app/pages/1_Export.py`): CSV and GeoJSON download, with filters or ticked buildings.
- **Data and limitations** (`app/pages/2_Data_and_limitations.py`): how each colour is decided, where the data comes from and what it cannot tell.

The app reads only `app/data/buildings.geojson` and needs only `app/requirements.txt` (Streamlit, streamlit-folium, folium), which is what Streamlit Community Cloud installs, with `app/main.py` as the main file.

## Repository layout

| Path | Content |
|---|---|
| `app/` | Streamlit app and its precomputed data |
| `pipeline/` | One module per step, run in order |
| `tests/` | pytest suite and fixtures |
| `docs/schema.md` | The per-building fields |
| `data/` | Local inputs and outputs, not in Git. See `data/README.md` |

## The pipeline

```
python -m pipeline.run_all
```

This rebuilds the data from the input files in `data/in_use/` (copy them from the team Drive, see `data/README.md`). It writes `data/output/buildings.geojson` (all of Kharkiv) and `app/data/buildings.geojson` (the Saltivka buildings the app reads). If the output file is open in QGIS, close it first.

Each step has a `run(buildings)` function that takes the buildings table and returns it with more fields filled in.

| Step | What it does |
|---|---|
| `02_buildings` | Reads OSM footprints with GHSL height and age, keeps buildings of 400 m2 or more, converts them to the schema. Levels fall back to the GHSL height divided by 3. The epoch is that of the GHSL grid cell, not of the building |
| `02b_typology` | Copies the estimated structural type and its vulnerability index (EMS-98 classes mapped to 0-1). Unknown types stay empty |
| `03_damage` | Copies `damage_score`, the Sentinel-1 PWTT change score (90th percentile of the pixels inside the building, rescaled to 0-1). Scores based on fewer than 4 pixels stay empty |
| `04_validate` | Copies the UNOSAT damage label (moderate, severe or possible) used as reference |
| `05_triage` | Red if `damage_score` is 0.83 or more. Otherwise `exposure_score` (red buildings within 200 m, divided by 10, at most 1) times `vuln_score` (0.60 when unknown) gives a risk: 0.40 or more is orange, 0.15 or more is yellow, otherwise green. Buildings without a damage score are never green |
| `06_cost` | Floor area (footprint times levels times 0.8) times 650 USD/m2 (29,318 UAH/m2 at 45.07 UAH/USD) times a share of the rebuild cost: 1.0 for red with a damage score of 0.92 or more, 0.6 for other red, 0.15 orange, 0.05 yellow, 0 green |

The thresholds, the default vulnerability and the cost rate are provisional and have not been validated. Fields that no step has filled are `null`, and the app handles that. The fields are described in [docs/schema.md](docs/schema.md).

## Data sources

- Sentinel-1 GRD radar images (Copernicus), processed with the open-source PWTT method.
- Building footprints: OpenStreetMap contributors (ODbL). Height and construction period: GHSL, European Commission JRC.
- Damage reference: UNOSAT assessments of 24 Apr and 15 Jun 2022, via the Humanitarian Data Exchange (CC BY-SA).

## Working on the project

- One branch per change, merged into `main` through a pull request. The tests must pass.
- Python 3.11, pinned `requirements.txt`, no keys or data in Git.
- Add files by name, not with `git add .`.
