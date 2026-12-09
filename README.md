# London public EV charging: many chargers ≠ fast chargers

A Streamlit dashboard built for the BENV0093 (Spatial Analysis of Energy Data, UCL) mini-hackathon, Topic 2.

**Question.** If a borough has the most public EV charging records, is it also the best place to charge fast?

**Finding.** London has two charging networks with different geographies. Slow and fast records are about seven
times denser in Inner London and mostly stand alone at their coordinate. Rapid and ultra-rapid records are spread
fairly evenly across the city (1.33 vs 0.85 per km²) and cluster at shared coordinates. A single ranking by total
count hides this.

## Run

```
pip install -r requirements.txt
streamlit run app.py
```

If `streamlit` is not recognised, use `python -m streamlit run app.py`.

## Files

| File | What it is |
| --- | --- |
| `app.py` | The dashboard. Needs only streamlit, pandas and plotly. |
| `dashboard_data/` | Three small processed files the dashboard reads. |
| `prep_data.py` | Builds `dashboard_data/` from the two classroom GeoJSON files (also needs geopandas and scipy). |
| `london_chargers.geojson`, `london_borough.geojson` | Instructor-provided classroom extracts. |
| `.streamlit/config.toml` | Forces the light theme. |

## Method

- Both source files are labelled CRS84 but hold British National Grid metres, so the CRS is overridden to
  EPSG:27700 (not reprojected). Web-map display uses WGS84.
- Records are joined to boroughs with a spatial join in EPSG:27700. All 19,723 records match exactly one borough.
- Area is polygon land area. A "location" is one unique coordinate (15,061 of them).
- Distances are straight-line from a 500 m grid inside London.

## Limitations

- A record is not proven to be one device. Shared coordinates may be connectors or duplicates. Counting each
  coordinate once keeps the direction: about 1% rapid in Inner London against 5% in Outer London.
- No demand data (population, vehicles, off-street parking), so no borough can be called under-served.
- `power_band` is a category, not a kW rating. Nothing shows whether a charger works, is busy, or what it costs.
- Straight-line distance is not driving time, and chargers just outside London are missing.
- The −0.90 rank correlation between density and rapid share is partly built in, because total records are the
  share's denominator. Rapid records per km² barely follow overall density (ρ = 0.19).
- Data source, date and licence of the classroom extracts are unknown. Keep this repository private.
