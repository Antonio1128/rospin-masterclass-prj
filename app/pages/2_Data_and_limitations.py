import streamlit as st

from buildings_data import DATA, read_collection, summary

RED_THRESHOLD = 0.83


@st.cache_data
def load(modified_ns):
    return read_collection()


st.set_page_config(page_title="re:build - Data and limitations", layout="wide")
st.title("Data and limitations")
st.write(
    "re:build is a screening tool. It helps decide which buildings to look at first. "
    "It does not say whether a building is structurally safe."
)

try:
    with st.spinner("Loading building data…"):
        features = load(DATA.stat().st_mtime_ns)["features"]
except (OSError, ValueError, TypeError) as error:
    st.error("Building data could not be loaded. Check app/data/buildings.geojson and reload the app.")
    with st.expander("Error details"):
        st.code(str(error))
    st.stop()

if not features:
    st.info("No buildings are available in this dataset.")
    st.stop()
stats = summary(features)
labels = stats["labels"]
with_vulnerability = sum(f["properties"].get("vuln_score") is not None for f in features)

st.header("What the map covers")
st.write(
    f"The Saltivka district of Kharkiv, {stats['total']:,} buildings of 400 m2 or larger. "
    "Smaller buildings and other districts are not included."
)
first, second, third, fourth = st.columns(4)
first.metric("Buildings", f"{stats['total']:,}")
second.metric("With a damage score", f"{stats['scored']:,}")
third.metric("Marked red", f"{stats['red']:,}")
fourth.metric("With a UNOSAT label", f"{stats['labelled']:,}")

st.header("How each colour is decided")
st.markdown(
    f"""
- **Red**: the damage score is {RED_THRESHOLD} or higher. This threshold is provisional. It is the cut-off used by the Data/AI team for predicted damage and has not been calibrated against enough reference data.
- **Orange**: not red, and risk is 0.40 or higher. Risk is exposure multiplied by vulnerability.
- **Yellow**: not red, and risk is from 0.15 up to 0.40.
- **Green**: has a damage score and risk is below 0.15. It means no strong signal, not that the building is safe.
- **Grey (not assessed)**: no damage score and not enough red neighbours to be orange or yellow.
- **Exposure**: the number of other red buildings within 200 m, divided by 10, at most 1.
- **Vulnerability**: taken from the estimated structural type. When the type is unknown, 0.60 is assumed. The orange and yellow thresholds and this assumed value are provisional and have not been validated.
- **Blue outline**: UNOSAT recorded damage on the building (labels: {', '.join(f'{name} ({count})' for name, count in sorted(labels.items())) or 'none'}).
"""
)

st.header("Where the numbers come from")
st.markdown(
    """
- **Damage score**: Sentinel-1 radar images (10 m pixels) compared before and after the start of the war, with the open-source PWTT method. Before: 24 Feb 2021 to 24 Feb 2022. After: 24 Feb 2022 to 15 Jun 2022. The score is the 90th percentile of the pixel values inside each building, rescaled to 0-1. Buildings with fewer than 4 valid pixels get no score.
- **Buildings, height and age**: OpenStreetMap footprints, with height and construction period from the Global Human Settlement Layer (GHSL).
- **Structural type and vulnerability**: estimates prepared by the Data/AI team, with indices based on EMS-98 vulnerability classes.
- **UNOSAT labels**: damage assessments of 24 Apr 2022 and 15 Jun 2022, used as reference data.
"""
)

st.header("Known limitations")
st.markdown(
    f"""
- **Radar sees change, not damage.** A high score can also come from demolition, construction, vegetation or snow. A low score can hide damage that radar does not pick up.
- **The validation set is small.** Using UNOSAT moderate and severe labels as reference, the score ranks buildings well (AUC about 0.89 on the calibration half and 0.88 on the test half), but the test half has only 31 such buildings. At a cut-off close to the one used here, precision was about 0.25 and recall about 0.32. Treat these as first indications, not as final accuracy.
- **UNOSAT is incomplete.** It did not label every damaged building, so some red buildings without a label may be real damage. There is no "destroyed" class in Saltivka: the labels are moderate, severe and possible.
- **Age is approximate.** The construction period is the dominant one of the GHSL grid cell, not the age of the individual building, and most large buildings fall in "before 1975". Height is a 2018 reference value.
- **Vulnerability is mostly assumed.** Only {with_vulnerability:,} of {stats['total']:,} buildings have an estimated structural type. The others show "n/a" on the card but are triaged with 0.60, which is higher than the 0.37 of the most common known type, so an unidentified building can get a more urgent colour than an identified one. With 0.37 a building cannot become orange.
- **Types are estimates.** They are inferred from OpenStreetMap use, floors and location, mapped to EMS-98 vulnerability classes. They were not checked building by building and the scores were not validated for blast damage.
- **Exposure depends on the red buildings.** It inherits the errors of the damage score, so a false red raises the colour of its neighbours.
- **The cost is a rough order of magnitude.** It is the floor area (footprint times floors, 80% usable) times one unit rate for Kharkiv, converted to US dollars, multiplied by a share that depends on the colour: 100% for red with a damage score of 0.92 or more, 60% for other red, 15% for orange, 5% for yellow and 0% for green. Every red building is counted as damaged, although in testing only about one in four was confirmed, so the total is probably too high. The rate and the shares are provisional and the number of floors is not always reliable. Buildings that were not assessed have no cost.
- **InSAR coherence was not used.** There are not enough free repeat acquisitions to measure building-level change in Ukraine.
- **One district, one period.** Results for other cities or dates have not been tested.
"""
)

st.header("Sources and licences")
st.markdown(
    """
- Contains Copernicus Sentinel-1 data.
- Building footprints: OpenStreetMap contributors (ODbL).
- Height and construction period: GHSL, European Commission Joint Research Centre.
- Damage labels: UNOSAT, via the Humanitarian Data Exchange (CC BY-SA).
"""
)
