import pandas as pd
import streamlit as st

from buildings_data import pick, read_collection, select, sort_by_damage, to_csv, to_geojson

TABLE_FIELDS = ["building_id", "triage_status", "damage_score", "unosat_label", "area_m2", "levels", "epoch"]


@st.cache_data
def load():
    return read_collection()


st.set_page_config(page_title="re:build - Export", layout="wide")
st.title("Export")
st.write(
    "Download buildings with their triage status and scores. "
    "Tick the buildings you want in the table, or leave it empty to download everything that matches the filters."
)

features = load()["features"]
only_red = st.checkbox("Only buildings marked red (high damage score)")
only_unosat = st.checkbox("Only buildings with a UNOSAT damage label")
matching = sort_by_damage(select(features, only_red=only_red, only_unosat=only_unosat))

table = pd.DataFrame(
    [{"Select": False, **{field: f["properties"].get(field) for field in TABLE_FIELDS}} for f in matching]
)
edited = st.data_editor(
    table,
    hide_index=True,
    height=420,
    width="stretch",
    disabled=TABLE_FIELDS,
    column_config={"Select": st.column_config.CheckboxColumn("Select", default=False)},
    key=f"table-{only_red}-{only_unosat}",
)
ticked = edited.loc[edited["Select"], "building_id"].tolist() if len(edited) else []
chosen = pick(matching, ticked) if ticked else matching

if ticked:
    st.write(f"{len(chosen)} ticked buildings will be downloaded.")
else:
    st.write(f"Nothing ticked: all {len(chosen)} matching buildings will be downloaded.")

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
    "The table is sorted by damage score, highest first. Click a column header to sort by it. "
    "Empty values mean the field has not been computed for that building. "
    "The CSV has the approximate centre of each building; the GeoJSON has the full outlines. "
    "Read the Data and limitations page before using the numbers."
)
