"""
London public EV charging: many chargers is not the same as fast chargers.
BENV0093 mini-hackathon, Topic 2.

Run (from this folder):   streamlit run app.py
Needs:                    streamlit, pandas, plotly
Data:                     dashboard_data/  (made by prep_data.py from the two classroom GeoJSON files)
"""
import json
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

# ==========================================================
# 1. PAGE CONFIGURATION AND COLOURS
# ==========================================================

st.set_page_config(page_title="London EV charging: many vs fast", layout="wide")

DATA = Path(__file__).parent / "dashboard_data"

TYPES = ["Slow", "Fast", "Rapid", "Ultra-rapid"]
RAPID = ["Rapid", "Ultra-rapid"]
TYPE_COLOR = {"Slow": "#00b894", "Fast": "#257de0", "Rapid": "#f47230", "Ultra-rapid": "#6a4ce2"}

INNER_COLOR, OUTER_COLOR = "#334155", "#94a3b8"          # neutral pair: hues stay reserved for charger types
SEQ = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]   # one hue, light -> dark
SIZE_COLOR = ["#84b9f3", "#338ced", "#1b64be", "#0e3d7e"]  # ordered ramp for location size
TEXT, MUTED, GRID = "#172B40", "#64748B", "#E2E8F0"

# Each map metric: column, label, number format, log colour scale?
METRICS = {
    "Charger records per km²": ("density", "records / km²", "{:.1f}", True),
    "Rapid & ultra-rapid share": ("rapid_share", "% of records", "{:.1f}%", False),
    "Rapid & ultra-rapid per km²": ("rapid_density", "rapid+ / km²", "{:.2f}", False),
    "Records per location": ("per_site", "records / location", "{:.2f}", False),
}

st.markdown(
    f"""
<style>
html, body, .stApp, h1, h2, h3, h4, p, label, button, input {{
    font-family: Arial, Helvetica, sans-serif !important;
}}
.stApp {{ background-color: #F3F5F7; color: {TEXT}; }}
[data-testid="stHeader"], [data-testid="stToolbar"], [data-testid="stDecoration"] {{ display: none !important; }}
.block-container {{ padding: 15px 22px !important; max-width: 100% !important; }}
.header {{ background: {TEXT}; color: #fff; padding: 16px 22px; border-radius: 6px;
           font-size: 26px; font-weight: 700; line-height: 1.3; }}
.subtitle {{ font-size: 15px; color: {MUTED}; margin: 10px 0 14px 2px; line-height: 1.5; }}
.kpi {{ background: #fff; border: 1px solid #DCE2E8; border-radius: 7px; padding: 14px 18px; min-height: 112px; }}
.kpi-label {{ font-size: 13px; color: {MUTED}; margin-bottom: 6px; }}
.kpi-value {{ font-size: 28px; font-weight: 700; color: {TEXT}; line-height: 1.2; }}
.kpi-note {{ font-size: 12px; color: {MUTED}; margin-top: 6px; line-height: 1.4; }}
.section {{ font-size: 19px; font-weight: 700; color: {TEXT}; margin: 12px 0 2px 0; }}
.caption {{ font-size: 13px; color: {MUTED}; margin-bottom: 6px; line-height: 1.5; }}
.strip {{ background: #fff; border: 1px solid #DCE2E8; border-left: 4px solid {TYPE_COLOR['Rapid']};
          border-radius: 6px; padding: 9px 14px; font-size: 14px; color: {TEXT}; margin-bottom: 8px; }}
.strip b {{ font-size: 16px; }}
table.cmp {{ width: 100%; border-collapse: collapse; background: #fff; border: 1px solid #DCE2E8; font-size: 14px; }}
table.cmp th, table.cmp td {{ padding: 7px 10px; border-bottom: 1px solid {GRID}; text-align: right; color: {TEXT}; }}
table.cmp th:first-child, table.cmp td:first-child {{ text-align: left; color: {MUTED}; }}
</style>
""",
    unsafe_allow_html=True,
)


# ==========================================================
# 2. DATA
# ==========================================================

@st.cache_data
def load_data():
    sites = pd.read_csv(DATA / "sites.csv")                       # one row per (location, charger type)
    geo = json.loads((DATA / "boroughs.geojson").read_text(encoding="utf-8"))
    london = json.loads((DATA / "london.json").read_text(encoding="utf-8"))
    areas = pd.DataFrame(
        [(f["properties"]["NAME"], f["properties"]["inner"], f["properties"]["area_km2"]) for f in geo["features"]],
        columns=["borough", "inner", "area_km2"],
    ).set_index("borough")
    return sites, geo, london, areas


def borough_table(sites, areas):
    """Counts and the four map metrics for every borough (boroughs with no records stay in, as zeros)."""
    counts = sites.pivot_table(index="borough", columns="power_band", values="n", aggfunc="sum", fill_value=0)
    t = areas.join(counts.reindex(columns=TYPES, fill_value=0)).fillna(0)
    t["total"] = t[TYPES].sum(axis=1)
    t["rapid"] = t[RAPID].sum(axis=1)
    t["locations"] = sites.groupby("borough")["site_id"].nunique().reindex(t.index).fillna(0)
    t["density"] = t["total"] / t["area_km2"]
    t["rapid_share"] = 100 * t["rapid"] / t["total"]
    t["rapid_density"] = t["rapid"] / t["area_km2"]
    t["per_site"] = t["total"] / t["locations"]
    t["group"] = t["inner"].map({True: "Inner London", False: "Outer London"})
    return t


def locations(sites, chosen_types):
    """Collapse the chosen charger types to one row per location."""
    s = sites[sites["power_band"].isin(chosen_types)]
    if s.empty:
        return pd.DataFrame(columns=["site_id", "lon", "lat", "borough", "inner", "n", "main_type"])
    main = s.sort_values("n", ascending=False).drop_duplicates("site_id").set_index("site_id")["power_band"]
    loc = s.groupby(["site_id", "lon", "lat", "borough", "inner"], as_index=False)["n"].sum()
    loc["main_type"] = loc["site_id"].map(main)
    return loc


try:
    sites, geo, london, areas = load_data()
except FileNotFoundError:
    st.error("dashboard_data/ not found. Keep app.py next to the dashboard_data folder (or run prep_data.py).")
    st.stop()

boroughs = borough_table(sites, areas)
names = sorted(boroughs.index)


# ==========================================================
# 3. SIDEBAR CONTROLS
# ==========================================================

with st.sidebar:
    st.markdown("### 1. What should the map show?")
    metric_name = st.radio("Map metric", list(METRICS), label_visibility="collapsed")

    st.markdown("### 2. Charging locations")
    show_points = st.toggle("Show locations on the map", value=False)
    chosen_types = st.multiselect("Charger types", TYPES, default=TYPES)
    min_size = st.slider("Minimum records at one location", 1, 25, 1,
                         help="1 = every location. Drag right to keep only charging hubs.")

    st.markdown("### 3. Compare two boroughs")
    borough_a = st.selectbox("Borough A", names, index=names.index("Westminster"))
    borough_b = st.selectbox("Borough B", names, index=names.index("Havering"))

column, unit, fmt, use_log = METRICS[metric_name]


# ==========================================================
# 4. HEADER AND KPI CARDS
# ==========================================================

st.markdown('<div class="header">London public EV charging: many chargers ≠ fast chargers</div>',
            unsafe_allow_html=True)
st.markdown('<div class="subtitle">Where are the most charging records, where are the fastest ones, '
            'and are they scattered posts or charging hubs? Switch the map metric on the left.</div>',
            unsafe_allow_html=True)

by_group = boroughs.groupby("group")[["total", "rapid", "area_km2"]].sum()
g_density = by_group["total"] / by_group["area_km2"]
g_share = 100 * by_group["rapid"] / by_group["total"]


def kpi(col, label, value, note):
    col.markdown(f'<div class="kpi"><div class="kpi-label">{label}</div>'
                 f'<div class="kpi-value">{value}</div><div class="kpi-note">{note}</div></div>',
                 unsafe_allow_html=True)


k1, k2, k3, k4 = st.columns(4)
kpi(k1, "Charging records", f"{london['records']:,}",
    f"at {london['locations']:,} unique locations · "
    f"{100 * boroughs['rapid'].sum() / boroughs['total'].sum():.1f}% rapid or ultra-rapid")
kpi(k2, "Records per km²: Inner vs Outer", f"{g_density['Inner London']:.1f} vs {g_density['Outer London']:.1f}",
    f"Inner London is {g_density['Inner London'] / g_density['Outer London']:.1f}× denser")
kpi(k3, "Rapid & ultra-rapid share: Inner vs Outer", f"{g_share['Inner London']:.1f}% vs {g_share['Outer London']:.1f}%",
    "The mix reverses: Outer London's records are far more often rapid")
kpi(k4, "London's area over 1 km from a rapid charger", f"{100 * london['area_share_over_1km_from_rapid']:.0f}%",
    f"Straight-line, {london['grid_cell_m']} m grid. Share of land area, not of people")


# ==========================================================
# 5. MAP + RANKING
# ==========================================================

# Plotly renamed its map traces in v5.24 (mapbox -> map). Support both.
NEW_MAPS = hasattr(go, "Choroplethmap")
Choro = go.Choroplethmap if NEW_MAPS else go.Choroplethmapbox
Scatter = go.Scattermap if NEW_MAPS else go.Scattermapbox
MAP_KEY = "map" if NEW_MAPS else "mapbox"


def borough_outline(name):
    """Longitude / latitude lists tracing one borough's boundary (None breaks between rings)."""
    lons, lats = [], []
    for f in geo["features"]:
        if f["properties"]["NAME"] != name:
            continue
        g = f["geometry"]
        polygons = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        for polygon in polygons:
            for ring in polygon:
                lons += [p[0] for p in ring] + [None]
                lats += [p[1] for p in ring] + [None]
    return lons, lats



def show(fig, config):
    """Draw a Plotly chart at full column width (the argument name changed in Streamlit 1.50)."""
    # Set every label colour here, so a dark-mode browser cannot turn labels white on our white charts
    fig.update_layout(font=dict(color=TEXT), legend=dict(font=dict(color=TEXT), title=dict(font=dict(color=TEXT))))
    fig.update_xaxes(tickfont=dict(color=MUTED), title=dict(font=dict(color=TEXT)))
    fig.update_yaxes(tickfont=dict(color=TEXT), title=dict(font=dict(color=TEXT)))
    major, minor = (int(p) for p in st.__version__.split(".")[:2])
    if (major, minor) >= (1, 50):
        st.plotly_chart(fig, width="stretch", config=config)
    else:
        st.plotly_chart(fig, use_container_width=True, config=config)


def make_map():
    import math

    values = boroughs[column]
    z = values.apply(math.log10) if use_log else values
    if use_log:
        ticks = [v for v in (1, 3, 10, 30, 100) if values.min() * 0.9 <= v <= values.max() * 1.1]
        colorbar = dict(tickvals=[math.log10(v) for v in ticks], ticktext=[str(v) for v in ticks])
    else:
        colorbar = {}
    colorbar.update(title=dict(text=unit, side="right", font=dict(color=TEXT)), tickfont=dict(color=TEXT),
                    thickness=12, len=0.55, x=0.99, xanchor="right",
                    bgcolor="rgba(255,255,255,0.85)", outlinewidth=0)

    fig = go.Figure()
    fig.add_trace(Choro(
        geojson=geo, featureidkey="properties.NAME", locations=boroughs.index, z=z,
        colorscale=[[i / (len(SEQ) - 1), c] for i, c in enumerate(SEQ)],
        marker=dict(opacity=0.35 if show_points else 0.8, line=dict(color="#ffffff", width=1.2)),
        colorbar=colorbar,
        customdata=list(zip(boroughs["group"], boroughs["total"], boroughs["density"], boroughs["rapid_share"],
                            boroughs["rapid_density"], boroughs["per_site"])),
        hovertemplate="<b>%{location}</b> · %{customdata[0]}<br>%{customdata[1]:,.0f} records<br>"
                      "%{customdata[2]:.1f} per km²<br>%{customdata[3]:.1f}% rapid or ultra-rapid<br>"
                      "%{customdata[4]:.2f} rapid+ per km²<br>%{customdata[5]:.2f} records per location<extra></extra>",
        name="",
    ))

    for name in dict.fromkeys([borough_a, borough_b]):           # outline the two compared boroughs
        lons, lats = borough_outline(name)
        fig.add_trace(Scatter(lon=lons, lat=lats, mode="lines", line=dict(color=TEXT, width=2.5),
                              hoverinfo="skip", showlegend=False))

    if show_points and len(shown):
        for t in TYPES:                                           # fixed order, so colours never change
            part = shown[shown["main_type"] == t]
            if part.empty:
                continue
            fig.add_trace(Scatter(
                lon=part["lon"], lat=part["lat"], mode="markers", name=t,
                marker=dict(color=TYPE_COLOR[t], opacity=0.8,
                            size=(3.5 + 2.6 * part["n"] ** 0.5).clip(upper=22)),
                customdata=list(zip(part["borough"], part["n"])),
                hovertemplate="<b>" + t + "</b> · %{customdata[0]}<br>%{customdata[1]} records here<extra></extra>",
            ))

    fig.update_layout(**{MAP_KEY: dict(style="carto-positron", center=dict(lat=51.49, lon=-0.11), zoom=9.05)},
                      height=610, margin=dict(l=0, r=0, t=0, b=0), paper_bgcolor="rgba(0,0,0,0)",
                      font=dict(family="Arial", color=TEXT, size=12),
                      legend=dict(orientation="h", yanchor="top", y=0.99, xanchor="left", x=0.01,
                                  bgcolor="rgba(255,255,255,0.9)", title=dict(text="Main type at location  ")))
    return fig


def make_ranking():
    t = boroughs.sort_values(column)                              # largest ends up at the top
    labels = [f"<b>{n} ◀</b>" if n in (borough_a, borough_b) else n for n in t.index]
    fig = go.Figure()
    for group, color in (("Inner London", INNER_COLOR), ("Outer London", OUTER_COLOR)):
        mask = (t["group"] == group).values
        fig.add_trace(go.Bar(
            y=[lab for lab, m in zip(labels, mask) if m], x=t[column][mask], orientation="h", name=group,
            marker=dict(color=color, line=dict(color="#ffffff", width=1)),
            text=[fmt.format(v) for v in t[column][mask]], textposition="outside",
            textfont=dict(size=11, color=TEXT), cliponaxis=False,
            hovertemplate="<b>%{y}</b><br>" + metric_name + ": %{text}<extra>" + group + "</extra>",
        ))
    fig.update_layout(
        height=640, margin=dict(l=0, r=46, t=30, b=0), bargap=0.25, plot_bgcolor="#fff", paper_bgcolor="#fff",
        font=dict(family="Arial", color=TEXT, size=12),
        legend=dict(orientation="h", yanchor="bottom", y=1.0, xanchor="left", x=0),
        xaxis=dict(showgrid=True, gridcolor=GRID, zeroline=False, title=None, tickfont=dict(color=MUTED)),
        yaxis=dict(categoryorder="array", categoryarray=labels, tickfont=dict(size=11)),
    )
    return fig


all_loc = locations(sites, chosen_types)
shown = all_loc[all_loc["n"] >= min_size]

map_col, rank_col = st.columns([2.15, 1])

with map_col:
    st.markdown(f'<div class="section">{metric_name}, by borough</div>', unsafe_allow_html=True)
    if not chosen_types:
        st.markdown('<div class="strip">Pick at least one charger type to see locations.</div>',
                    unsafe_allow_html=True)
    else:
        total_n = all_loc["n"].sum()
        outer_share = 100 * (~shown["inner"]).mean() if len(shown) else 0
        what = "all types" if len(chosen_types) == len(TYPES) else " + ".join(chosen_types)
        st.markdown(
            f'<div class="strip">Locations with at least <b>{min_size}</b> record{"s" if min_size > 1 else ""} '
            f'({what}): <b>{len(shown):,}</b> of {len(all_loc):,} locations hold '
            f'<b>{100 * shown["n"].sum() / total_n:.0f}%</b> of those records · '
            f'<b>{outer_share:.0f}%</b> of them are in Outer London'
            f'{"" if show_points else " · <i>switch on “Show locations” to see them</i>"}</div>',
            unsafe_allow_html=True)
    show(make_map(), config={"displayModeBar": False, "scrollZoom": True})

with rank_col:
    st.markdown('<div class="section">Borough ranking</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="caption">{unit}. The order changes with the metric; ◀ marks the two compared boroughs.</div>',
                unsafe_allow_html=True)
    show(make_ranking(), config={"displayModeBar": False})


# ==========================================================
# 6. COMPARISON, RELATIONSHIP, LOCATION SIZE
# ==========================================================

cmp_col, scatter_col, size_col = st.columns([1.05, 1, 1])

with cmp_col:
    st.markdown(f'<div class="section">{borough_a} vs {borough_b}</div>', unsafe_allow_html=True)
    st.markdown('<div class="caption">Same city, two different kinds of provision.</div>', unsafe_allow_html=True)
    a, b = boroughs.loc[borough_a], boroughs.loc[borough_b]
    rows = [
        ("Type", a["group"], b["group"]),
        ("Charger records", f"{a['total']:,.0f}", f"{b['total']:,.0f}"),
        ("Records per km²", f"{a['density']:.1f}", f"{b['density']:.1f}"),
        ("Rapid & ultra-rapid records", f"{a['rapid']:,.0f}", f"{b['rapid']:,.0f}"),
        ("Rapid & ultra-rapid share", f"{a['rapid_share']:.1f}%", f"{b['rapid_share']:.1f}%"),
        ("Rapid & ultra-rapid per km²", f"{a['rapid_density']:.2f}", f"{b['rapid_density']:.2f}"),
        ("Records per location", f"{a['per_site']:.2f}", f"{b['per_site']:.2f}"),
    ]
    body = "".join(f"<tr><td>{r[0]}</td><td>{r[1]}</td><td>{r[2]}</td></tr>" for r in rows)
    st.markdown(f'<table class="cmp"><tr><th></th><th>{borough_a}</th><th>{borough_b}</th></tr>{body}</table>',
                unsafe_allow_html=True)

    mix = go.Figure()
    pair = list(dict.fromkeys([borough_b, borough_a]))            # plotted bottom-up, so A ends on top
    for t in TYPES:
        share = [100 * boroughs.loc[n, t] / boroughs.loc[n, "total"] for n in pair]
        mix.add_trace(go.Bar(
            y=pair, x=share, orientation="h", name=t,
            marker=dict(color=TYPE_COLOR[t], line=dict(color="#ffffff", width=2)),
            text=[f"{v:.0f}%" if v >= 9 else "" for v in share], textposition="inside", insidetextanchor="middle",
            textfont=dict(color="#ffffff", size=12),
            hovertemplate="<b>%{y}</b><br>" + t + ": %{x:.1f}% of records<extra></extra>",
        ))
    mix.update_layout(barmode="stack", height=170, margin=dict(l=0, r=8, t=34, b=0), plot_bgcolor="#fff",
                      paper_bgcolor="#fff", font=dict(family="Arial", color=TEXT, size=12),
                      legend=dict(orientation="h", yanchor="bottom", y=1.0, xanchor="left", x=0, traceorder="normal"),
                      xaxis=dict(range=[0, 100], ticksuffix="%", showgrid=False, tickfont=dict(color=MUTED)),
                      yaxis=dict(tickfont=dict(size=12)))
    show(mix, config={"displayModeBar": False})

with scatter_col:
    ranks = boroughs[["density", "rapid_share"]].rank()
    rho = ranks["density"].corr(ranks["rapid_share"])            # Spearman = Pearson on ranks
    rho_rapid = ranks["density"].corr(boroughs["rapid_density"].rank())
    st.markdown('<div class="section">Denser boroughs have a slower mix</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="caption">33 boroughs. Spearman ρ = {rho:.2f}, but partly built in: total records '
                f'are the share\'s denominator. Rapid chargers per km² barely follow density (ρ = {rho_rapid:.2f}): '
                'slow charging piles up in the centre, rapid charging does not.</div>', unsafe_allow_html=True)
    sc = go.Figure()
    for group, color in (("Inner London", INNER_COLOR), ("Outer London", OUTER_COLOR)):
        part = boroughs[boroughs["group"] == group]
        picked = part.index.isin([borough_a, borough_b])
        sc.add_trace(go.Scatter(
            x=part["density"], y=part["rapid_share"], mode="markers+text", name=group,
            marker=dict(color=color, size=[14 if p else 10 for p in picked],
                        line=dict(color=[TEXT if p else "#ffffff" for p in picked], width=2)),
            text=[n if p else "" for n, p in zip(part.index, picked)],
            textposition=["top left" if d > 20 else "top right" for d in part["density"]],
            textfont=dict(color=TEXT, size=12), customdata=part.index,
            hovertemplate="<b>%{customdata}</b><br>%{x:.1f} records per km²<br>%{y:.1f}% rapid or ultra-rapid"
                          "<extra>" + group + "</extra>",
        ))
    sc.update_layout(
        height=420, margin=dict(l=0, r=10, t=30, b=0), plot_bgcolor="#fff", paper_bgcolor="#fff",
        font=dict(family="Arial", color=TEXT, size=12),
        legend=dict(orientation="h", yanchor="bottom", y=1.0, xanchor="left", x=0),
        xaxis=dict(type="log", title="Charger records per km² (log scale)", gridcolor=GRID, range=[-0.05, 2.25],
                   tickvals=[1, 3, 10, 30, 100], tickfont=dict(color=MUTED)),
        yaxis=dict(title="Rapid & ultra-rapid share", ticksuffix="%", gridcolor=GRID, rangemode="tozero",
                   tickfont=dict(color=MUTED)),
    )
    show(sc, config={"displayModeBar": False})

with size_col:
    st.markdown('<div class="section">Scattered posts vs charging hubs</div>', unsafe_allow_html=True)
    st.markdown('<div class="caption">Share of records by how many records of the same speed group '
                'sit at one coordinate.</div>', unsafe_allow_html=True)
    bins = ["1 (single)", "2–3", "4–9", "10 or more"]
    groups = {"Rapid & ultra-rapid": RAPID, "Slow & fast": ["Slow", "Fast"]}
    shares = {}
    for label, members in groups.items():
        per_loc = sites[sites["power_band"].isin(members)].groupby("site_id")["n"].sum()
        cut = pd.cut(per_loc, [0, 1, 3, 9, 10_000], labels=bins)
        shares[label] = 100 * per_loc.groupby(cut, observed=False).sum() / per_loc.sum()
    hub = go.Figure()
    for i, name in enumerate(bins):
        vals = [shares[g][name] for g in groups]
        hub.add_trace(go.Bar(
            y=list(groups), x=vals, orientation="h", name=name,
            marker=dict(color=SIZE_COLOR[i], line=dict(color="#ffffff", width=2)),
            text=[f"{v:.0f}%" if v >= 8 else "" for v in vals], textposition="inside", insidetextanchor="middle",
            textfont=dict(color="#ffffff" if i else TEXT, size=12),
            hovertemplate="<b>%{y}</b><br>" + name + " records at the location: %{x:.1f}%<extra></extra>",
        ))
    hub.update_layout(barmode="stack", height=230, margin=dict(l=0, r=8, t=50, b=0), plot_bgcolor="#fff",
                      paper_bgcolor="#fff", font=dict(family="Arial", color=TEXT, size=12),
                      legend=dict(orientation="h", yanchor="bottom", y=1.0, xanchor="left", x=0,
                                  traceorder="normal", title=dict(text="Records at the location  ")),
                      xaxis=dict(range=[0, 100], ticksuffix="%", showgrid=False, tickfont=dict(color=MUTED)),
                      yaxis=dict(tickfont=dict(size=12)))
    show(hub, config={"displayModeBar": False})
    rapid_hub = shares["Rapid & ultra-rapid"][["4–9", "10 or more"]].sum()
    single_slow = shares["Slow & fast"]["1 (single)"]
    st.markdown(f'<div class="caption"><b>{rapid_hub:.0f}%</b> of rapid and ultra-rapid records sit at locations '
                f'with 4 or more of them; <b>{single_slow:.0f}%</b> of slow and fast records stand alone. '
                'The cut-off of 4 is our choice. Shared coordinates may be connectors or duplicates, not separate devices.</div>',
                unsafe_allow_html=True)


# ==========================================================
# 7. FOOTER: METHOD, DATA, LIMITATIONS
# ==========================================================

with st.expander("Method, data and limitations", expanded=False):
    st.markdown(f"""
**Data.** `london_chargers.geojson` ({london['records']:,} point records, one field: `power_band`) and
`london_borough.geojson` (33 boroughs). Instructor-provided classroom extracts; original publisher, date and licence unknown.

**Method.** Both files are labelled CRS84 but hold British National Grid metres, so the CRS was overridden to EPSG:27700
(not reprojected). Points were joined to boroughs with a spatial join in EPSG:27700; every record matched exactly one borough.
Area is polygon land area. A "location" is one unique coordinate. Distances are straight-line from a
{london['grid_cell_m']} m grid ({london['grid_points']:,} points inside London). Web-map display uses WGS84.

**What this cannot tell you.**
- A record is not proven to be one device; records sharing a coordinate may be duplicates or several sockets
  (shared rapid coordinates mostly hold even numbers of records, which points to connectors). Counting each coordinate once
  keeps the direction: about 1% rapid in Inner London against 5% in Outer London.
- No demand data: no population, vehicles or off-street parking, so no borough can be called "under-served" from this.
- `power_band` is a category, not a kW rating. Nothing here shows whether a charger works, is busy, or what it costs.
- Straight-line distance is not driving time, and chargers just outside London are missing (edge effect).
- A high rapid *share* in Outer London reflects small totals: per km², Inner London still has more rapid chargers.
""")
