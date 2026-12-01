import streamlit as st

from buildings_data import read_collection, select, to_csv, to_geojson


@st.cache_data
def load():
    return read_collection()


st.set_page_config(page_title="re:build - Export", layout="wide")
st.title("Export")
st.write("Download the buildings shown on the map, with their triage status and scores.")

features = load()["features"]
only_red = st.checkbox("Only buildings marked red (high damage score)")
only_unosat = st.checkbox("Only buildings with a UNOSAT damage label")
chosen = select(features, only_red=only_red, only_unosat=only_unosat)
st.write(f"{len(chosen)} of {len(features)} buildings selected.")

left, right = st.columns(2)
with left:
    st.download_button(
        "Download CSV",
        data=to_csv(chosen),
        file_name="rebuild_saltivka_buildings.csv",
        mime="text/csv",
        disabled=not chosen,
    )
with right:
    st.download_button(
        "Download GeoJSON",
        data=to_geojson(chosen),
        file_name="rebuild_saltivka_buildings.geojson",
        mime="application/geo+json",
        disabled=not chosen,
    )

st.caption(
    "Empty values mean the field has not been computed for that building. "
    "The CSV has the approximate centre of each building; the GeoJSON has the full outlines. "
    "Read the Data and limitations page before using the numbers."
)
