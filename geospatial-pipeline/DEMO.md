# Demo Guide: Geospatial Pipeline

A walkthrough for demoing this app and explaining what it does. Allow about 10 minutes.

## What this is, in one sentence

A pipeline that ingests a stream of GPS position reports (ships, aircraft, trucks), stores them with PostGIS, and
**detects when an asset enters or exits a geographic region (a geofence)**, showing everything live on a map.

The same pattern powers fleet tracking, maritime domain awareness, airspace monitoring and "alert me when X enters
zone Y" products.

```
 Data sources                    Pipeline                              UI
 ────────────                    ────────                              ──
 simulator/simulate.py   ─┐
 (scripted scenario)      ├─ POST /api/positions ─▶ FastAPI ─▶ PostGIS ─▶ React + Leaflet map
 simulator/live_aircraft ─┘   (one JSON per fix)     │  ▲                  (polls every 2 s)
 (real ADS-B via OpenSky)                            ▼  │
                                          crossing detection: ENTRY / EXIT
```

## Where the data comes from

The database starts **empty except for 5 seeded regions** (`init.sql`). All movement data arrives through the API, from
two interchangeable sources:

| Source | Command | What it is |
|---|---|---|
| **Scripted scenario** | `./demo.sh` | 9 assets (ships, trucks, planes, a helicopter) following hand-built San Francisco Bay routes, designed so every kind of crossing happens, including a restricted-zone violation. Deterministic, so the demo is repeatable. |
| **Real aircraft** | `./demo.sh live` | Live ADS-B positions of actual flights over the Bay Area from the [OpenSky Network](https://opensky-network.org) free API. Real flights land at SFO and trigger real crossings. |

Both feed the same endpoint a real GPS/AIS feed would, so the backend can't tell the difference.

Other real sources to extend with: [aisstream.io](https://aisstream.io) (free live ship AIS over WebSocket, needs an API
key), NOAA's [MarineCadastre](https://marinecadastre.gov/ais/) (historical AIS downloads), and GTFS-realtime feeds
(buses/trains). Each needs only a small adapter that converts a record to the JSON that `POST /api/positions` expects;
see `simulator/live_aircraft.py` for a ~60-line example.

## Regions (geofences)

| Region | Type | Why it exists |
|---|---|---|
| San Francisco Bay | `BAY` | Large area: ships and planes enter and leave it constantly |
| Golden Gate Strait | `CHOKEPOINT` | Count ships transiting the entrance |
| **Alcatraz Exclusion Zone** | `RESTRICTED` | 450 m zone, `severity: HIGH`; entries raise a red alert |
| Port of Oakland | `PORT` | Arrival geofence for ships and trucks |
| SFO Terminal Area | `AIRSPACE` | 12 km circle around the airport |

Outlines are approximate (the Bay is a coarse polygon), which is fine for a demo.

## Run it

```bash
cd geospatial-pipeline
./start.sh      # builds and starts everything (first time takes a few minutes)
./demo.sh       # clears data, then replays the scenario at 30x (~3.5 minutes)
```

Open http://localhost:3000 (in Codespaces: Ports tab → port 3000) **before** starting the replay.

| Command | Result |
|---|---|
| `./demo.sh` | Clear data, replay scenario at 30x speed |
| `./demo.sh replay --speed 60` | Same, faster |
| `./demo.sh backfill` | Clear data, load everything instantly |
| `./demo.sh live` | Stream real aircraft (no reset; Ctrl+C to stop) |
| `./demo.sh reset` | Clear positions and crossings |
| `./stop.sh` | Stop everything |

## Suggested demo script

**1. Set the scene (before data).** Run `./demo.sh reset`. The map shows only the colored regions. Point out the legend
and hover over a region for its name.

> "These are geofences stored as polygons in PostGIS. Right now there's no traffic."

**2. Start the replay** (`./demo.sh`) and narrate as it plays. Times are wall-clock at default 30x.

| ~Time | What happens | What to say |
|---|---|---|
| 0:00 | Ferry, cargo ship, trucks and planes start moving. Markers and trails appear. | "Each marker is the latest position per asset. Each trail is the track." |
| 0:28 | `TRUCK-4471` **ENTRY Port of Oakland**; `TRUCK-2290` **EXIT** | "Vehicles work the same as ships: any asset type, any region." |
| 0:33 | `UAL-421` **ENTRY SFO Terminal Area** | "A flight inbound to SFO enters the airspace zone." |
| 0:41 | `MV-PACIFIC-VOYAGER` **ENTRY Golden Gate Strait** | "One position can trigger several regions at once because regions overlap (Strait + Bay)." |
| **1:20** | 🚨 `N88TV` helicopter **ENTRY Alcatraz Exclusion Zone** (red flashing alert) | "A news helicopter orbits Alcatraz. High-severity zones get a distinct alert." |
| **1:44** | 🚨 `SV-WANDERER` sailboat **ENTRY Alcatraz Exclusion Zone** | "Same zone, different asset type, which is a policy violation detected automatically." |
| 2:25 | `SV-WANDERER` **EXIT** zone | "Entry and exit are both recorded, so you get dwell time (about 20 simulated minutes)." |

**3. Interact with the map.**
- Click a **crossing** in the left panel: the map jumps to the exact spot where the boundary was crossed.
- Click a **marker**: popup shows speed, heading and metadata (vessel name, callsign, altitude); its track highlights.
- Toggle the **Vessels / Aircraft / Vehicles** chips: markers, tracks and alerts filter together.
- Pick a **Region**: the map zooms to it and the table shows only reports inside it (PostGIS `ST_Intersects`).
- Untick **Live** in the header to freeze polling.

**4. Show it's real.** In a second terminal run `./demo.sh live` (no reset). Real aircraft appear within seconds; watch
for a real flight to trigger `ENTRY SFO Terminal Area`. Then open http://localhost:8000/docs and call
`GET /api/crossings`, showing there's a clean REST API behind the UI.

**5. Show the raw API** (optional):

```bash
curl -s localhost:8000/api/assets/latest | head -c 400
curl -s "localhost:8000/api/crossings?limit=3"
curl -s localhost:8000/api/positions/SV-WANDERER/track | head -c 300   # GeoJSON LineString
```

## Using the filters (step by step)

There is nothing to type. Filters apply instantly (no Apply button) and **Reset** clears them.

| Filter | What it does | What changes |
|---|---|---|
| **Show** (Vessels / Aircraft / Vehicles) | Click a chip to toggle that asset type. The number is how many of that type are tracked. | Map, trails, alerts, table |
| **Time window** | "Last 15 / 30 min / hour" is measured back from the **newest report**, so it works however old the data is. The hint under it shows the clock times. | Map, trails, alerts, table |
| **Region** | Zooms the map to that region and dims the others. | Map, alerts, table (PostGIS `ST_Intersects`) |

**Suggested click path (about 1 minute):**
1. Look at the full picture: 9 assets, trails, 30 crossings.
2. Click **Vessels** and **Vehicles** off, leaving **Aircraft**: only planes remain. Click them back on.
3. Choose Region **Alcatraz Exclusion Zone**: the map zooms in and the alerts list shows the 4 events there
   (helicopter in/out, sailboat in/out). The table shows only reports that were physically inside the polygon.
4. Set Time window **Last 30 min** with Alcatraz still selected: only the most recent visit remains.
5. **Reset**.

The time window is applied in the browser and passed to the API as `start_time`; the region filter becomes
`GET /api/positions?region_id=3`, which the backend answers with a PostGIS geometry test.

## How it works: the key code

### 1. A position report comes in and triggers detection
[`backend/app/crud.py`](backend/app/crud.py): saves the point, then immediately checks it.

```python
geom = WKTElement(f'POINT({position.longitude} {position.latitude})', srid=4326)
db_position = models.PositionReport(asset_id=..., location=geom, ...)
db.add(db_position); db.commit()
crossings = check_crossings(db, db_position)      # <- the interesting part
```

### 2. Crossing detection = compare previous state to current state
A crossing is not a property of one point. It's a **state change** between consecutive reports for the same asset:

```python
prev_in = is_point_in_region(prev_position.location, region.boundary)
curr_in = is_point_in_region(position.location, region.boundary)
if not prev_in and curr_in:   crossing_type = 'ENTRY'
elif prev_in and not curr_in: crossing_type = 'EXIT'
```

`prev_position` is the asset's latest earlier report (`ORDER BY timestamp DESC LIMIT 1`). Each region is evaluated
independently, so a ship can enter the Strait and the Bay in one step.

### 3. Geography stored natively in PostGIS
[`init.sql`](init.sql): `GEOGRAPHY(..., 4326)` means real lat/lon on the WGS-84 ellipsoid (distances in metres, no
projection math). GiST indexes keep spatial queries fast as data grows.

```sql
location GEOGRAPHY(POINT, 4326) NOT NULL,
boundary GEOGRAPHY(POLYGON, 4326) NOT NULL,
CREATE INDEX idx_position_reports_location ON position_reports USING GIST (location);
```

Note the coordinate order: **WKT and GeoJSON are `lon lat` (x, y)**, but Leaflet wants `[lat, lon]`. That's why
[`MapView.jsx`](frontend/src/components/MapView.jsx) flips coordinates when drawing:

```jsx
positions={region.boundary.coordinates[0].map(coord => [coord[1], coord[0]])}
```

### 4. "Where is everything now?" = latest row per asset
`GET /api/assets/latest` uses Postgres `DISTINCT ON` instead of loading all history:

```python
db.query(PositionReport).distinct(PositionReport.asset_id) \
  .order_by(PositionReport.asset_id, PositionReport.timestamp.desc())
```

### 5. Tracks are GeoJSON LineStrings
`GET /api/tracks` groups positions per asset into `{"type": "LineString", "coordinates": [[lon, lat], ...]}`, a
standard format any map library can draw.

### 6. The simulator makes realistic movement
[`simulator/simulate.py`](simulator/simulate.py) defines each asset as waypoints with speeds and converts them to
timed GPS fixes using real distance and bearing math (haversine), with small GPS jitter:

```python
{"id": "SV-WANDERER", "type": "VESSEL", "start_min": 20, "interval_s": 30,
 "legs": [(-122.476, 37.856, 0), ..., (-122.4225, 37.8265, 2, 480), ...]}   # lon, lat, knots, hold_s
```

All reports are **sorted by timestamp** before posting, which matters: see limitations below.

### 7. The UI polls and re-renders
[`App.js`](frontend/src/App.js) refreshes latest positions, tracks and crossings every 2 s (`POLL_MS`). Production
systems would use WebSockets or server-sent events instead, which would be a natural next step.

## Honest limitations (good discussion points)

These are the trade-offs you'd raise as "what I'd do next":

1. **Crossings are detected between samples, not along the path.** If an asset jumps over a thin region between two
   reports, no crossing is recorded, and the crossing time/position is the *second* point, not the actual boundary
   intersection. Fix: intersect the segment (prev → current) with the polygon (`ST_Intersection`) and interpolate.
2. **Reports must arrive in time order per asset.** A late/out-of-order report is compared to the wrong predecessor and
   can create or miss crossings. Fix: a message queue with per-asset ordering or re-evaluation of neighbours.
3. **Point-in-polygon runs in Python (Shapely)** after loading every region on every report. At scale, push it into
   PostGIS (`ST_Covers` with the GiST index) and cache regions.
4. **Boundary points count as outside** (`Polygon.contains` excludes the edge); `ST_Covers` would include them.
5. **No auth, no region-management API.** Regions are seeded in SQL only.
6. **Positions grow unbounded.** Real systems partition by time (TimescaleDB) and downsample old tracks.

## Troubleshooting

| Symptom | Fix |
|---|---|
| Map has no markers | Run `./demo.sh backfill`; check `curl localhost:8000/api/assets/latest` |
| Seeded regions look stale/old | `./stop.sh && ./start.sh` (the seed only runs on a fresh database) |
| Frontend edits not showing | Rebuild: `docker compose up -d --build frontend` (source is copied at build time) |
| `./demo.sh live` shows 429 / rate limit | OpenSky's anonymous tier is limited; wait or use `--interval 60` |
| Live aircraft markers stay put after leaving the area | Expected: a marker shows the last known position. `./demo.sh reset` clears |
| OSM tiles blocked (403) | Referrer policy is set in `index.html`/`MapView.jsx`; if the Codespaces domain is blocked, switch tile provider |
