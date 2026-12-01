import streamlit as st

from buildings_data import read_collection, summary

RED_THRESHOLD = 0.83


@st.cache_data
def load():
    return read_collection()


st.set_page_config(page_title="re:build - Data and limitations", layout="wide")
st.title("Data and limitations")
st.write(
    "re:build is a screening tool. It helps decide which buildings to look at first. "
    "It does not say whether a building is structurally safe."
)

stats = summary(load()["features"])
labels = stats["labels"]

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
- **Grey (not assessed)**: every other building. Orange, yellow and green need an exposure score, which is not available yet, so no building is shown in those colours.
- **Blue outline**: UNOSAT recorded damage on the building (labels: {', '.join(f'{name} ({count})' for name, count in sorted(labels.items())) or 'none'}).
"""
)

st.header("Where the numbers come from")
st.markdown(
    """
- **Damage score**: Sentinel-1 radar images (10 m pixels) compared before and after the start of the war, with the open-source PWTT method. Before: 24 Feb 2021 to 24 Feb 2022. After: 24 Feb 2022 to 15 Jun 2022. The score is the 90th percentile of the pixel values inside each building, rescaled to 0-1. Buildings with fewer than 4 valid pixels get no score.
- **Buildings, height and age**: OpenStreetMap footprints, with height and construction period from the Global Human Settlement Layer (GHSL).
- **UNOSAT labels**: damage assessments of 24 Apr 2022 and 15 Jun 2022, used as reference data.
"""
)

st.header("Known limitations")
st.markdown(
    """
- **Radar sees change, not damage.** A high score can also come from demolition, construction, vegetation or snow. A low score can hide damage that radar does not pick up.
- **The validation set is small.** Using UNOSAT moderate and severe labels as reference, the score ranks buildings well (AUC about 0.89 on the calibration half and 0.88 on the test half), but the test half has only 31 such buildings. At a cut-off close to the one used here, precision was about 0.25 and recall about 0.32. Treat these as first indications, not as final accuracy.
- **UNOSAT is incomplete.** It did not label every damaged building, so some red buildings without a label may be real damage. There is no "destroyed" class in Saltivka: the labels are moderate, severe and possible.
- **Age is approximate.** The construction period is the dominant one of the GHSL grid cell, not the age of the individual building, and most large buildings fall in "before 1975". Height is a 2018 reference value.
- **Typology and vulnerability are not shown yet.** About 70% of the large buildings have no structural type, so the vulnerability score cannot be computed for them.
- **Exposure and reconstruction cost are not available yet.** The cards show "n/a".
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
