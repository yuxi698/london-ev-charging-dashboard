"""
prep_data.py  -  run ONCE before the dashboard (already run; outputs are in dashboard_data/).

Turns the two classroom files into three small files the Streamlit app reads:
    dashboard_data/boroughs.geojson   borough polygons in WGS84 + land area (km2) + inner/outer flag
    dashboard_data/sites.csv          one row per (location, charger type) with the borough it falls in
    dashboard_data/london.json        London-wide straight-line distance figures

Needs: geopandas, scipy  (the dashboard itself only needs streamlit, pandas, plotly)
Run:   python prep_data.py
"""
import json
import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
from scipy.spatial import cKDTree
from shapely.geometry import Point

DATA = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent
OUT = DATA / "dashboard_data"
OUT.mkdir(exist_ok=True)

# ---------------------------------------------------------------- 1. load + FIX THE CRS
# Both files *say* CRS84 (lon/lat) but the numbers are British National Grid metres
# (x ~ 530000, y ~ 180000). So we OVERRIDE the label - we do not reproject.
boroughs = gpd.read_file(DATA / "london_borough.geojson").set_crs(27700, allow_override=True)
chargers = gpd.read_file(DATA / "london_chargers.geojson").set_crs(27700, allow_override=True)

# ---------------------------------------------------------------- 2. boroughs
boroughs["area_km2"] = boroughs.geometry.area / 1e6          # polygon area = land area (tidal Thames excluded)
boroughs["inner"] = boroughs["ONS_INNER"].eq("T")             # ONS inner / outer London flag

# ---------------------------------------------------------------- 3. spatial join (in metres, EPSG:27700)
joined = gpd.sjoin(chargers, boroughs[["NAME", "inner", "geometry"]], how="left", predicate="within")
assert len(joined) == len(chargers), "a point matched two boroughs"
assert joined["NAME"].notna().all(), "a point fell outside every borough"

# A "location" = one unique coordinate (rounded to 0.1 m). Several records can share one.
joined["x"] = joined.geometry.x.round(1)
joined["y"] = joined.geometry.y.round(1)
joined["site_id"] = joined.groupby(["x", "y"]).ngroup()

lonlat = joined.geometry.to_crs(4326)                         # web maps need lon/lat
joined["lon"] = lonlat.x.round(6)
joined["lat"] = lonlat.y.round(6)

sites = (
    joined.groupby(["site_id", "lon", "lat", "NAME", "inner", "power_band"])
    .size()
    .reset_index(name="n")
    .rename(columns={"NAME": "borough"})
)
sites.to_csv(OUT / "sites.csv", index=False)

# ---------------------------------------------------------------- 4. borough polygons for the web map
web = boroughs[["NAME", "inner", "area_km2", "geometry"]].copy()
web["geometry"] = web.geometry.simplify(25)                   # 25 m tolerance: smaller file, same look
web = web.to_crs(4326)
web["area_km2"] = web["area_km2"].round(3)
web.to_file(OUT / "boroughs.geojson", driver="GeoJSON")

# ---------------------------------------------------------------- 5. straight-line distance on a 500 m grid
minx, miny, maxx, maxy = boroughs.total_bounds
grid = gpd.GeoDataFrame(
    geometry=[Point(x, y) for x in np.arange(minx, maxx, 500) for y in np.arange(miny, maxy, 500)],
    crs=27700,
)
grid = gpd.sjoin(grid, boroughs[["geometry"]], predicate="within")
G = np.c_[grid.geometry.x, grid.geometry.y]


def nearest(points):
    return cKDTree(np.c_[points.geometry.x, points.geometry.y]).query(G)[0]


rapid = chargers[chargers["power_band"].isin(["Rapid", "Ultra-rapid"])]
d_any, d_rapid = nearest(chargers), nearest(rapid)

summary = {
    "records": int(len(chargers)),
    "locations": int(joined["site_id"].nunique()),
    "grid_cell_m": 500,
    "grid_points": int(len(G)),
    "median_m_to_any": round(float(np.median(d_any))),
    "median_m_to_rapid": round(float(np.median(d_rapid))),
    "area_share_over_1km_from_any": round(float((d_any > 1000).mean()), 3),
    "area_share_over_1km_from_rapid": round(float((d_rapid > 1000).mean()), 3),
}
(OUT / "london.json").write_text(json.dumps(summary, indent=2))
print(json.dumps(summary, indent=2))
print("rows in sites.csv:", len(sites))
