import json
import re
from collections import Counter
from html import escape
from pathlib import Path

import folium
import streamlit as st
from streamlit_folium import st_folium

from buildings_data import inspection_priorities, to_csv

DATA = Path(__file__).resolve().parent / "data" / "buildings.geojson"
COLORS = {
    "red": "#b91c1c",
    "orange": "#e9a000",
    "yellow": "#e8df35",
    "green": "#008765",
    None: "#8b9199",
}
LABELS = {
    "red": "Destroyed",
    "orange": "Priority inspection",
    "yellow": "Monitor",
    "green": "No strong signals",
    None: "Not assessed",
}

@st.cache_data
def load_buildings(path, modified_ns):
    collection = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if collection.get("type") != "FeatureCollection" or not isinstance(collection.get("features"), list):
        raise ValueError("Expected a GeoJSON FeatureCollection.")
    for feature in collection["features"]:
        props = feature.get("properties") or {}
        geometry = feature.get("geometry") or {}
        if not props.get("building_id") or props.get("triage_status") not in COLORS:
            raise ValueError("A building has an invalid ID or triage status.")
        if geometry.get("type") != "Polygon" or not geometry.get("coordinates", [[]])[0]:
            raise ValueError("Expected building footprints with Polygon geometry.")
    return collection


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
    m = folium.Map(tiles="OpenStreetMap", zoom_control="bottomright")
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


def format_value(value, suffix="", decimals=0):
    if value is None:
        return "Unavailable"
    if isinstance(value, (int, float)):
        return f"{value:,.{decimals}f}{suffix}"
    return str(value).replace("_", " ")


def status_badge(status):
    st.html(
        f'<span class="status-badge" style="background:{COLORS[status]}15;color:{COLORS[status]}">'
        f'● &nbsp; {LABELS[status]}</span>'
    )


def reset_filters(statuses):
    for status in statuses:
        st.session_state["status-" + status] = True
    st.session_state["minimum_area"] = 0
    st.session_state["building_search"] = ""
    st.session_state["_building_search"] = ""


def filter_buildings(collection):
    features = collection["features"]
    counts = Counter(f["properties"].get("triage_status") for f in features)
    statuses = [status or "none" for status in COLORS if counts[status]]
    symbols = {
        "red": ":red[✕]", "orange": ":orange[!]", "yellow": ":orange[●]",
        "green": ":green[○]", "none": ":gray[●]",
    }
    with st.sidebar.container(gap="small"):
        title, reset = st.columns([3, 2], vertical_alignment="center")
        title.markdown("**Filters**")
        reset.button("Reset", on_click=reset_filters, args=(statuses,), type="tertiary")
        st.caption("BUILDING STATUS")
        chosen = []
        for status in statuses:
            actual_status = None if status == "none" else status
            key = "status-" + status
            st.session_state.setdefault(key, status in st.session_state.get("triage_filter", statuses))
            check, count = st.columns([5, 1], vertical_alignment="center")
            if check.checkbox(f"{symbols[status]} {LABELS[actual_status]}", key=key):
                chosen.append(status)
            count.caption(f"{counts[actual_status]:,}")
        st.session_state["triage_filter"] = chosen
        st.divider()
        area = st.slider("Minimum footprint area (m²)", min_value=0, max_value=5000,
            step=100, key="minimum_area")
        st.caption("0 m² — 5,000+ m²")
        search = st.session_state.get("building_search", "").strip().casefold()
        selected = [
            f for f in features
            if (f["properties"].get("triage_status") or "none") in chosen
            and (f["properties"].get("area_m2") or 0) >= area
            and search in f["properties"]["building_id"].casefold()
        ]
        st.divider()
        st.markdown(f"**{len(selected):,} buildings shown**")
        st.caption(f"of {len(features):,} in the selected area")
        st.caption("Blue outline: UNOSAT damage label.")
    return selected


def legend():
    st.html('<div class="map-legend">' + "".join(
        f'<span><span class="legend-dot" style="background:{COLORS[status]}"></span>{label}</span>'
        for status, label in LABELS.items()
    ) + '</div>')


def show_summary(features):
    st.subheader("Area overview")
    counts = Counter(f["properties"].get("triage_status") for f in features)
    for column, (status, label) in zip(st.columns(5), LABELS.items()):
        column.metric(label, f"{counts[status]:,}")
    costs = [f["properties"].get("cost_estimate_usd") for f in features]
    known = [cost for cost in costs if cost is not None]
    with st.container(border=True):
        st.markdown("**Estimated reconstruction cost · current selection**")
        st.metric("USD", format_value(sum(known)) if known else "Unavailable")
        st.caption(f"Cost estimates available for {len(known):,} of {len(features):,} buildings.")


def focus_on_map(building_id):
    st.session_state["focus_building"] = building_id
    st.session_state["city_view_mode"] = "Map"


def building_table(features, key, details_page, map_page, ranked=False, rank_start=1):
    rows = []
    for rank, feature in enumerate(features, start=rank_start):
        props = feature["properties"]
        row = {
            "ID": props["building_id"],
            "Status": LABELS[props.get("triage_status")],
            "Damage score": props.get("damage_score"),
            "Levels": props.get("levels"),
            "Area (m²)": props.get("area_m2"),
            "Reconstruction cost (USD)": format_value(props.get("cost_estimate_usd")),
        }
        if ranked:
            row = {
                "Rank": f"{rank:02d}",
                **row,
                "Priority basis": (
                    f"Damage {format_value(props.get('damage_score'), decimals=4)} · "
                    f"exposure {format_value(props.get('exposure_score'), decimals=2)}"
                ),
            }
        rows.append(row)
    table_key = key + "-" + "|".join(f["properties"]["building_id"] for f in features)
    import pandas as pd

    table = pd.DataFrame(rows)
    palette = {LABELS[status]: color for status, color in COLORS.items()}
    styled = table.style.map(
        lambda value: f"background-color: {palette[value]}18; color: {palette[value]}; font-weight: 600",
        subset=["Status"],
    )
    event = st.dataframe(
        styled, hide_index=True, height=390, width="stretch",
        on_select="rerun", selection_mode="single-row", key=table_key,
        column_order=(["Rank", "ID", "Status", "Priority basis", "Levels", "Area (m²)",
            "Damage score", "Reconstruction cost (USD)"] if ranked else None),
        column_config={
            "Damage score": st.column_config.NumberColumn(format="%.4f"),
            "Area (m²)": st.column_config.NumberColumn(format="%.1f"),
            "Levels": st.column_config.NumberColumn(format="%d"),
            "Reconstruction cost (USD)": st.column_config.TextColumn(),
        },
    )
    selected_rows = event.selection.rows
    if selected_rows:
        building_id = features[selected_rows[0]]["properties"]["building_id"]
        st.session_state["selected_building"] = building_id
        st.caption(f"Selected building · {building_id}")
        left, right = st.columns(2)
        if left.button("Open building details", key=key + "-details", type="primary"):
            st.switch_page(details_page)
        if right.button("Show on city map", key=key + "-map",
            on_click=focus_on_map, args=(building_id,)):
            st.switch_page(map_page)
    return selected_rows


def update_building_search():
    st.session_state["building_search"] = st.session_state["_building_search"]


def city_view(features, details_page, map_page):
    title, view = st.columns([3, 2], vertical_alignment="center")
    title.title("City map")
    title.caption("Saltivka · Explore buildings and inspection priorities")
    with view:
        with st.container(key="view-switch"):
            st.session_state.setdefault("city_view_mode", "Map")
            mode = st.segmented_control("View", ["Map", "Building list"], required=True,
                label_visibility="collapsed", key="city_view_mode")
    with st.container(key="city-map-surface"):
        with st.container(key="map-search"):
            st.session_state.setdefault("_building_search", st.session_state.get("building_search", ""))
            st.text_input("Search building ID", placeholder="Search building ID",
                icon=":material/search:", label_visibility="collapsed",
                key="_building_search", on_change=update_building_search)
        if not features:
            st.info("No buildings match the selected filters. Reset the filters to see all buildings.")
            return
        if mode == "Building list":
            building_table(features, "city-buildings", details_page, map_page)
        else:
            focus = st.session_state.get("focus_building")
            visible = {f["properties"]["building_id"] for f in features}
            if focus not in visible:
                focus = None
            with st.spinner("Rendering the map…"):
                result = st_folium(
                    build_map({"features": features}, focus), height=560, use_container_width=True,
                    key="city-map-" + str(focus) + "-" + str(st.session_state.get("minimum_area")) + "-" + str(st.session_state.get("triage_filter")) + "-" + st.session_state.get("building_search", ""),
                    returned_objects=["last_object_clicked_tooltip"],
                )
            clicked = (result or {}).get("last_object_clicked_tooltip")
            if clicked:
                selected = next((building_id for building_id in visible
                    if re.search(r"(?<![\w])" + re.escape(building_id) + r"(?![\w])", clicked)), None)
                if selected:
                    st.session_state["selected_building"] = selected
                    st.switch_page(details_page)
            if focus:
                if st.button("Show entire selection"):
                    st.session_state.pop("focus_building", None)
                    st.rerun()
    legend()
    show_summary(features)


def risk_indicator(props, key, label):
    value = props.get(key)
    st.write(f"{label}: {format_value(value, ' / 1', 4 if key == 'damage_score' else 2)}")
    if value is not None:
        st.progress(max(0.0, min(1.0, float(value))))


def details_view(collection, map_page):
    back, breadcrumb = st.columns([3, 2])
    with back:
        st.page_link(map_page, label="← Back to city map")
    buildings = {f["properties"]["building_id"]: f for f in collection["features"]}
    selected_id = st.session_state.get("selected_building")
    if selected_id not in buildings:
        st.title("Building details")
        st.info("Select a building on the city map or in the inspection priorities list.")
        return
    feature = buildings[selected_id]
    props = feature["properties"]
    breadcrumb.caption(f"Buildings / {selected_id}")
    heading, badge = st.columns([3, 2], vertical_alignment="center")
    heading.title(selected_id)
    with badge:
        status_badge(props.get("triage_status"))
    st.write("Satellite-derived indicators support the prioritisation of on-site inspections.")
    st.caption("Kharkiv · Saltivka · Preliminary assessment")
    left, right = st.columns([2, 1], gap="medium")
    with left:
        with st.container(border=True, key="reconstruction-card"):
            st.subheader("Estimated reconstruction cost")
            cost = props.get("cost_estimate_usd")
            st.html(f'<div class="cost-hero">{escape(format_value(cost))}'
                f'<span class="cost-unit"> USD</span></div>')
            st.caption("Preliminary estimate" if cost is not None else "Cost estimate is not available for this building.")
        info, signals = st.columns([1, 1.4], gap="medium")
        with info, st.container(border=True, key="building-info-card"):
            st.subheader("Building information")
            for key, label, suffix, decimals in [
                ("area_m2", "Footprint area", " m²", 1),
                ("levels", "Levels", "", 0),
                ("height_m", "Height", " m", 1),
                ("epoch", "Construction period", "", 0),
                ("typology", "Estimated typology", "", 0),
            ]:
                st.caption(label)
                st.write(format_value(props.get(key), suffix, decimals))
            st.divider()
            st.caption("Source: OpenStreetMap / GHSL")
            osm_id = selected_id.removeprefix("osm_")
            if len(osm_id) > 1 and osm_id[0] in "wnr" and osm_id[1:].isdigit():
                kind = {"w": "way", "n": "node", "r": "relation"}[osm_id[0]]
                st.link_button("View in OpenStreetMap ↗", f"https://www.openstreetmap.org/{kind}/{osm_id[1:]}")
        with signals, st.container(border=True, key="satellite-card"):
            st.subheader("Satellite signals")
            risk_indicator(props, "damage_score", "Damage score")
            st.caption("0 · low radar change — 1 · high radar change")
            st.caption("Sentinel-1 · PWTT")
            st.divider()
            st.markdown("**UNOSAT**")
            st.write(format_value(props.get("unosat_label")))
            st.caption("Reference damage assessment")
    with right:
        with st.container(border=True, key="location-card"):
            label, action = st.columns([1, 1.2], vertical_alignment="center")
            label.markdown("**Location**")
            if action.button("Open map ↗", on_click=focus_on_map, args=(selected_id,), type="tertiary"):
                st.switch_page(map_page)
            st_folium(build_map({"features": [feature]}, selected_id), height=230,
                use_container_width=True, returned_objects=[], key="location-" + selected_id)
            st.caption("Kharkiv · Saltivka")
        with st.container(border=True, key="risk-card"):
            st.subheader("Exposure and vulnerability")
            risk_indicator(props, "exposure_score", "Exposure")
            st.caption("Nearby buildings classified as destroyed")
            risk_indicator(props, "vuln_score", "Vulnerability")
            st.caption("Estimated structural type. Unknown values may use a default during triage.")
    st.caption("Inspection prioritisation supports on-site assessment and does not establish structural safety.")


def change_priority_page(key, page):
    st.session_state[key] = page


def priorities_view(features, details_page, map_page):
    st.caption("DAMAGE ASSESSMENT / INSPECTION PLANNING")
    st.title("Inspection priorities – top 50")
    st.write("Orange first, then yellow, then green; highest damage score first within each group.")
    eligible = [f for f in features if f["properties"].get("triage_status") in {"orange", "yellow", "green"}]
    counts = Counter(f["properties"]["triage_status"] for f in eligible)
    labels = {
        "all": f"All statuses · {len(eligible):,}",
        "orange": f"! Priority inspection · {counts['orange']:,}",
        "yellow": f"● Monitor · {counts['yellow']:,}",
        "green": f"○ No strong signals · {counts['green']:,}",
    }
    with st.container(key="priority-status-tabs"):
        choice = st.pills("Filter by building status", list(labels),
            format_func=labels.get, default="all", key="priority-status", label_visibility="collapsed") or "all"
    matching = eligible if choice == "all" else [f for f in eligible if f["properties"]["triage_status"] == choice]
    priorities = inspection_priorities(matching)
    if not priorities:
        st.info("No assessed buildings eligible for inspection match the filters.")
        return
    page_count = (len(priorities) + 9) // 10
    signature = "|".join(f["properties"]["building_id"] for f in priorities)
    page_key = "priority-page-" + signature
    st.session_state.setdefault(page_key, 1)
    page = st.session_state[page_key]
    start = (page - 1) * 10
    with st.container(border=True, key="priority-table-card"):
        count, order = st.columns([2, 1])
        count.markdown(f"**{len(priorities)} priority buildings**")
        order.caption("Status, then damage score ↓")
        building_table(priorities[start:start + 10], "inspection-priorities", details_page,
            map_page, ranked=True, rank_start=start + 1)
        status, pagination = st.columns([2, 3], vertical_alignment="center")
        status.caption(f"Showing {start + 1}–{min(start + 10, len(priorities))} of {len(priorities)}")
        buttons = pagination.columns(page_count + 2)
        buttons[0].button("←", disabled=page == 1, key=page_key + "previous",
            on_click=change_priority_page, args=(page_key, page - 1))
        for number in range(1, page_count + 1):
            buttons[number].button(str(number), type="primary" if page == number else "tertiary",
                key=page_key + str(number), on_click=change_priority_page, args=(page_key, number))
        buttons[-1].button("→", disabled=page == page_count, key=page_key + "next",
            on_click=change_priority_page, args=(page_key, page + 1))
    with st.container(border=True, key="priority-footer"):
        total, chosen, export = st.columns([2, 2, 2], vertical_alignment="center")
        costs = [f["properties"].get("cost_estimate_usd") for f in priorities]
        known = [cost for cost in costs if cost is not None]
        total.caption("Estimated reconstruction cost · listed buildings")
        total.markdown(f"### {format_value(sum(known)) if known else 'Unavailable'} USD")
        total.caption(f"Costs available for {len(known)} of {len(priorities)} buildings")
        selected_id = st.session_state.get("selected_building")
        feature = next((f for f in priorities if f["properties"]["building_id"] == selected_id), None)
        chosen.caption(f"Selected building · {selected_id}" if feature else "Select a row to view a building")
        if feature:
            chosen.markdown(f"**{format_value(feature['properties'].get('cost_estimate_usd'))} USD**")
        export.download_button("↓ Export list (CSV)", to_csv(priorities),
            file_name="rebuild_inspection_priorities.csv", mime="text/csv", type="primary")
        export.caption(f"Includes all {len(priorities)} listed buildings")
    st.caption("Destroyed and unassessed buildings are excluded from inspection priorities.")


def main():
    st.set_page_config(page_title="re:build", layout="wide")
    st.html("""
        <style>
        .stApp { background: #f7f8f6; color: #24282f; }
        [data-testid="stSidebar"] { background: #ffffff; border-right: 1px solid #dfe3e8; }
        h1, h2, h3 { color: #24282f; }
        [data-testid="stMain"] h1 { font-size:2rem !important; line-height:1.25; }
        [data-testid="stMain"] h3 { font-size:1.08rem !important; }
        [data-testid="stMainBlockContainer"] { padding-top:5.5rem; }
        .st-key-priority-status-tabs button[aria-checked="true"] {
            background:#243d70 !important; color:white !important; border-color:#243d70 !important;
        }
        .st-key-priority-status-tabs button { padding:9px 16px; background:white; }
        [data-testid="stSidebar"] a { text-decoration:none; }

        [data-testid="stSidebarNav"] { padding-bottom: 12px; }
        [data-testid="stSidebarNav"] a[aria-current="page"] { background: #edf1f8; color: #243d70; }
        [data-testid="stSidebar"] [data-testid="stVerticalBlock"] { gap: 0.6rem; }
        [data-testid="stSidebar"] [data-testid="stCheckbox"] p { font-size: 0.875rem; }
        [data-testid="stSidebar"] hr { margin: 0.6rem 0; }

        [data-testid="stVerticalBlockBorderWrapper"] { border-radius: 12px; }
        [data-testid="stMetric"] { background: white; border: 1px solid #dfe3e8;
            border-radius: 10px; padding: 14px; }
        .status-badge { display:inline-block; padding:9px 14px; border-radius:6px; font-size:14px; font-weight:600; }
        .cost-hero { font-size:clamp(28px,4vw,60px); line-height:1.3; font-weight:700; margin:18px 0; }
        .cost-unit { font-size:20px; font-weight:400; color:#62666b; }
        .st-key-reconstruction-card, .st-key-building-info-card, .st-key-satellite-card,
        .st-key-location-card, .st-key-risk-card, .st-key-priority-table-card, .st-key-priority-footer {
            background:white; border-radius:10px;
        }
        .st-key-building-info-card, .st-key-satellite-card { min-height:380px; }
        .st-key-priority-status-tabs { margin:12px 0; }
        .st-key-priority-status-tabs button { border-radius:6px !important; }
        .st-key-priority-table-card [data-testid="stHorizontalBlock"] { align-items:center; }

        .map-legend { background: white; padding: 12px; border: 1px solid #dfe3e8;
            border-radius: 8px; display:flex; flex-wrap:wrap; gap:14px; margin-bottom:12px; }
        .legend-dot { display:inline-block; width:12px; height:12px; border-radius:3px; margin-right:6px; }
        .st-key-view-switch { display:flex; align-items:center; }
        .st-key-view-switch [data-testid="stSegmentedControl"] { margin-left:auto; }
        .st-key-view-switch [data-testid="stButtonGroup"] {
            background:#e9eae7; padding:4px; border-radius:8px; width:fit-content; margin-left:auto;
        }
        .st-key-view-switch button { border:0 !important; border-radius:5px !important;
            background:transparent !important; color:#62666b !important; box-shadow:none !important; }
        .st-key-view-switch button[aria-checked="true"] {
            background:#ffffff !important; color:#243d70 !important;
            box-shadow:0 1px 3px #00000012 !important;
        }
        .st-key-city-map-surface { position:relative; }
        .st-key-city-map-surface:has(iframe) .st-key-map-search {
            position:absolute; top:34px; left:18px; z-index:1000;
            width:min(380px, calc(100% - 36px));
        }
        .st-key-map-search [data-testid="stTextInputRootElement"] {
            background:#ffffff; border:1px solid #d6d9dc; border-radius:9px;
            box-shadow:0 2px 8px #00000012;
        }

        @media (max-width: 760px) {
            [data-testid="stMain"] [data-testid="stHorizontalBlock"] { flex-wrap:wrap; }
            [data-testid="stMain"] [data-testid="stColumn"] { min-width:100% !important; flex-basis:100% !important; }
            .block-container { padding-left:1rem; padding-right:1rem; }
        }
        </style>
    """)
    collection = None
    features = []

    def city_screen():
        city_view(features, pages["details"], pages["city"])

    def details_screen():
        details_view(collection, pages["city"])

    def priorities_screen():
        priorities_view(features, pages["details"], pages["city"])

    pages = {
        "city": st.Page(city_screen, title="City map", icon=":material/map:", default=True),
        "details": st.Page(details_screen, title="Building details", icon=":material/apartment:", url_path="building"),
        "priorities": st.Page(priorities_screen, title="Inspection priorities", icon=":material/checklist:", url_path="priorities"),
        "export": st.Page("pages/1_Export.py", title="Export", icon=":material/download:", url_path="Export"),
        "methodology": st.Page("pages/2_Data_and_limitations.py", title="Data and limitations", icon=":material/info:", url_path="Data_and_limitations"),
    }
    current = st.navigation(list(pages.values()), position="hidden")
    priority_screen = current.title == "Inspection priorities"
    # Preserve filter widget values while their controls are absent on other screens.
    for key in ["minimum_area", "_building_search", "city_view_mode", *["status-" + (status or "none") for status in COLORS]]:
        if key in st.session_state:
            st.session_state[key] = st.session_state[key]

    with st.sidebar:
        for name, page in pages.items():
            if name != "export":
                st.page_link(page)
        st.divider()
    logo, zone, export = st.columns([2, 4, 2], vertical_alignment="center")
    logo.image(str(Path(__file__).resolve().parent / "assets" / "rebuild_logo.png"), width=190)
    zone.markdown("**Kharkiv · Saltivka**")
    with export:
        st.page_link(pages["export"], label="Export report", icon=":material/download:")
    st.divider()
    if current.title in {"City map", "Building details", "Inspection priorities"}:
        try:
            with st.spinner("Loading building data…"):
                collection = load_buildings(DATA, DATA.stat().st_mtime_ns)
        except (OSError, ValueError, TypeError, KeyError) as error:
            st.error("Building data could not be loaded. Check app/data/buildings.geojson and reload the app.")
            with st.expander("Error details"):
                st.code(str(error))
            return
        if not collection["features"]:
            st.info("No buildings are available in this dataset.")
            return
        # Entry-point widgets keep filters stable when navigating between screens.
        if current.title == "City map":
            features = filter_buildings(collection)
        else:
            features = collection["features"]
        selected = st.session_state.get("selected_building")
        if selected and not priority_screen:
            st.sidebar.caption("Selected building")
            st.sidebar.write(selected)
            st.sidebar.caption("Kharkiv · Saltivka")
            if current.title == "Building details":
                st.sidebar.caption("ON THIS PAGE")
                st.sidebar.markdown("[Reconstruction estimate](#estimated-reconstruction-cost)\n\n"
                    "[Building information](#building-information)\n\n"
                    "[Satellite signals](#satellite-signals)\n\n"
                    "[Exposure and vulnerability](#exposure-and-vulnerability)")
    current.run()
    st.divider()
    st.caption("Preliminary assessment · OpenStreetMap · GHSL · Sentinel-1 PWTT · UNOSAT")


main()
