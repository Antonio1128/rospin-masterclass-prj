import json
import re
from pathlib import Path

import folium
import streamlit as st
from streamlit_folium import st_folium

from buildings_data import inspection_priorities

DATA = Path(__file__).resolve().parent / "data" / "buildings.geojson"
COLORS = {
    "red": "#d73027",
    "orange": "#fc8d59",
    "yellow": "#fee08b",
    "green": "#1a9850",
    None: "#9e9e9e",
}
LABELS = {
    "red": "Destroyed",
    "orange": "Priority inspection",
    "yellow": "Monitor",
    "green": "Nothing urgent",
    None: "Not assessed",
}
FIELDS = [
    ("building_id", "ID"),
    ("triage_status", "Triage"),
    ("area_m2", "Area (m2)"),
    ("levels", "Levels"),
    ("height_m", "Height (m)"),
    ("epoch", "Built"),
    ("typology", "Typology"),
    ("vuln_score", "Vulnerability"),
    ("damage_score", "Damage score"),
    ("unosat_label", "UNOSAT label"),
    ("exposure_score", "Exposure"),
    ("cost_estimate_usd", "Cost estimate (USD)"),
]


@st.cache_data
def load_buildings(path):
    return json.loads(Path(path).read_text())


def style(feature):
    props = feature["properties"]
    confirmed = props.get("unosat_label") is not None
    return {
        "fillColor": COLORS[props["triage_status"]],
        "color": "#0057ff" if confirmed else "#333333",
        "weight": 3 if confirmed else 1,
        "fillOpacity": 0.8,
    }


def build_map(collection, selected_id=None):
    feats = collection["features"]
    selected = next((f for f in feats if f["properties"]["building_id"] == selected_id), None)
    focus = [selected] if selected else feats
    lons = [c[0] for f in focus for c in f["geometry"]["coordinates"][0]]
    lats = [c[1] for f in focus for c in f["geometry"]["coordinates"][0]]
    m = folium.Map(tiles="OpenStreetMap")
    m.fit_bounds(
        [[min(lats), min(lons)], [max(lats), max(lons)]],
        padding=(20, 20),
        max_zoom=18,
    )
    folium.GeoJson(
        {"type": "FeatureCollection", "features": feats},
        style_function=style,
        highlight_function=lambda f: {"weight": 3, "color": "#000000"},
        tooltip=folium.GeoJsonTooltip(fields=["building_id", "triage_status"], aliases=["ID", "Triage"]),
    ).add_to(m)
    if selected:
        folium.GeoJson(
            selected,
            style_function=lambda feature: {
                "color": "#111111", "weight": 5, "fillOpacity": 0,
            },
            interactive=False,
        ).add_to(m)
    return m


def building_card(props):
    st.subheader(props["building_id"])
    st.markdown(f"**{LABELS[props['triage_status']]}**")
    for key, label in FIELDS[1:]:
        value = props[key]
        st.write(f"{label}: {'n/a' if value is None else value}")


def main():
    st.set_page_config(page_title="re:build", layout="wide")
    st.title("re:build")
    collection = load_buildings(DATA)
    statuses = sorted({f["properties"]["triage_status"] or "none" for f in collection["features"]})
    chosen = st.sidebar.multiselect("Triage status", statuses, default=statuses)
    st.sidebar.caption("Blue outline: damage confirmed by UNOSAT")
    feats = [
        f
        for f in collection["features"]
        if (f["properties"]["triage_status"] or "none") in chosen
    ]
    if not feats:
        st.info("Nicio clădire nu corespunde filtrelor selectate.")
        return
    visible = {f["properties"]["building_id"]: f for f in feats}
    selected_id = st.session_state.get("selected_building")
    if selected_id not in visible:
        selected_id = None
        st.session_state["selected_building"] = None

    priorities = inspection_priorities(feats)
    left, right = st.columns([3, 2])
    with right:
        st.subheader("Inspection priorities")
        st.caption("Up to 50 buildings, highest damage score first. Red and unassessed buildings are excluded.")
        if priorities:
            ids = [f["properties"]["building_id"] for f in priorities]
            table_key = "inspection-" + "|".join(ids)

            def select_building():
                rows = st.session_state[table_key]["selection"]["rows"]
                if rows:
                    st.session_state["selected_building"] = ids[rows[0]]

            st.dataframe(
                [
                    {
                        "ID": f["properties"]["building_id"],
                        "Status": LABELS[f["properties"]["triage_status"]],
                        "Damage score": f["properties"].get("damage_score"),
                        "Area (m2)": f["properties"].get("area_m2"),
                        "Levels": f["properties"].get("levels"),
                    }
                    for f in priorities
                ],
                hide_index=True,
                height=300,
                on_select=select_building,
                selection_mode="single-row",
                key=table_key,
            )
        else:
            st.info("No assessed buildings eligible for inspection match the filters.")

    with left:
        result = st_folium(
            build_map({"features": feats}, selected_id),
            height=560,
            use_container_width=True,
            key="map-" + str(selected_id) + "-" + "|".join(chosen),
            returned_objects=["last_object_clicked_tooltip"],
        )
    clicked = (result or {}).get("last_object_clicked_tooltip")
    if clicked:
        match = next(
            (building_id for building_id in visible
             if re.search(r"(?<![\w])" + re.escape(building_id) + r"(?![\w])", clicked)),
            None,
        )
        if match and match != selected_id:
            st.session_state["selected_building"] = match
            st.rerun()
    with right:
        if selected_id:
            building_card(visible[selected_id]["properties"])
        else:
            st.info("Select a table row or click a building to see its card.")


main()
