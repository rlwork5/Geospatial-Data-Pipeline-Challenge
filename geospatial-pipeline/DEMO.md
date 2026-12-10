# Geospatial Pipeline: the 5-minute demo

## What is this?

**A tracker that raises an alert when something enters or leaves an area on a map.**

Think of the "arrived home" notification on your phone. It works by drawing a virtual fence around your house and
noticing when your phone crosses it. This app does the same thing for **ships, planes and trucks** around San Francisco
Bay. The virtual fence is called a **geofence**, and the alert is called a **boundary crossing**.

Real uses: fleet tracking, port security, airspace monitoring, "tell me when a ship enters a restricted zone."

## The whole idea in one picture

```
  1. Locations arrive        2. The app checks them        3. You see the result
  ───────────────────        ─────────────────────         ─────────────────────
  "Ship A is at              "Was it outside the fence     Map with moving ships,
   lat 37.82, lon -122.42"    a minute ago, and is it       planes and trucks, and
                              inside now?"                  a list of alerts
        │                           │                              ▲
        └──────────► Backend ───────┴──► Database ────────────────┘
                     (Python)             (PostGIS)         (React map)
```

## Where does the data come from?

Two options, both started with one command:

| Command | What you get |
|---|---|
| `./demo.sh` | A **simulation**: 9 made-up vessels, planes and trucks following scripted routes around the Bay. It is repeatable, so the demo is the same every time. |
| `./demo.sh live` | **Real aircraft** flying over the Bay Area right now, from the free OpenSky Network. |

The database starts empty apart from 5 **fences** (regions): San Francisco Bay, Golden Gate Strait, Port of Oakland,
SFO airport area, and a restricted zone around **Alcatraz island**.

## Run it

```bash
cd geospatial-pipeline
./start.sh     # starts everything (first time takes a few minutes)
./demo.sh      # loads the simulation and plays it live (about 3.5 minutes)
./stop.sh      # shuts everything down and cleans up leftover Docker files to save disk space
```

`./stop.sh --deep` also deletes the app's Docker images (frees about 2 GB more; the next `./start.sh` takes about 4 minutes
because it downloads everything again).

Open **http://localhost:3000**. In Codespaces, open the **Ports** tab and click the link for port 3000.
Open the page **before** you run `./demo.sh` so you can watch it fill in.

## What to show (and say)

| When | What happens on screen | What to say |
|---|---|---|
| Start | The map shows only the colored fences. | "These are the virtual fences. Nothing is moving yet." |
| 0:00 | Ships, planes and trucks appear and leave trails. | "Each icon is the latest position of something we're tracking." |
| 0:30 | Green and orange dots appear. A truck enters the Port of Oakland and a plane enters the SFO area. | "Green is entering a fence and orange is leaving. The app works this out by itself." |
| **1:20** | A **red alert**: a helicopter enters the Alcatraz restricted zone. | "This zone is off-limits, so entering it raises an alert." |
| **1:44** | A second red alert: a sailboat enters the same zone. | "Different vehicle, same rule." |
| 2:25 | The sailboat leaves the zone. | "We know when it entered and when it left, so we know how long it stayed." |

**Try the filters on the left** (no typing needed, they apply instantly):
- **Show**: click Vessels, Aircraft or Vehicles to switch them on or off.
- **Time window**: "Last 30 min" shows only recent activity.
- **Region**: pick "Alcatraz Exclusion Zone" and the map zooms in and shows only who was there.

**Click an alert** in the list and the map jumps to the exact spot where it happened.

**Auto-refresh / Paused** (top right): the page refreshes itself every 2 seconds, which is why things move. Click it to
**pause** the screen while you explain something. It only freezes what you see; the data feed keeps running underneath.

## How it works (the code behind it)

There are only three ideas. Each has a small piece of code.

### Idea 1: Every location is saved the moment it arrives
A tracker sends its position to the backend. The backend stores it and checks it straight away.

`backend/app/crud.py`
```python
geom = WKTElement(f'POINT({position.longitude} {position.latitude})', srid=4326)
db_position = models.PositionReport(asset_id=position.asset_id, location=geom, ...)
db.add(db_position); db.commit()
crossings = check_crossings(db, db_position)   # now check if it crossed a fence
```

### Idea 2: A "crossing" is a change between two locations in a row
One location alone says nothing. The app compares **where the asset was** with **where it is now**, for every fence.

`backend/app/crud.py`
```python
prev_in = is_point_in_region(prev_position.location, region.boundary)   # was it inside?
curr_in = is_point_in_region(position.location, region.boundary)        # is it inside now?

if not prev_in and curr_in:   crossing_type = 'ENTRY'    # outside -> inside
elif prev_in and not curr_in: crossing_type = 'EXIT'     # inside  -> outside
```

That is the heart of the app. Everything else is storing, drawing and filtering.

### Idea 3: The database understands maps
The database is **PostGIS**, an add-on that lets PostgreSQL store real map shapes (points and fences), not just numbers.

`init.sql`
```sql
location GEOGRAPHY(POINT, 4326),        -- where an asset is
boundary GEOGRAPHY(POLYGON, 4326),      -- the shape of a fence

-- A fence is just a list of corner points, e.g. the Alcatraz zone:
'POLYGON((-122.423 37.83074, -122.42168 37.8306, ... ))'
```

### The map: how the screen stays up to date
The page asks the backend for fresh data every 2 seconds, which is why ships appear to move.

`frontend/src/App.js`
```js
const timer = setInterval(refresh, POLL_MS);   // POLL_MS = 2000 (2 seconds)
```

### The simulation: how made-up ships move realistically
Each simulated vessel is just a list of waypoints and speeds. The script turns them into a stream of GPS positions.

`simulator/simulate.py`
```python
{"id": "SV-WANDERER", "type": "VESSEL",           # a sailboat that wanders into Alcatraz
 "legs": [(-122.476, 37.856, 0), ..., (-122.4225, 37.8265, 2, 480), ...]}   # (lon, lat, knots, wait seconds)
```

## Where to find things

| File | What it does |
|---|---|
| `init.sql` | Creates the tables and the 5 fences |
| `backend/app/crud.py` | **The crossing detection logic** |
| `backend/app/main.py` | The web addresses (endpoints) the map talks to |
| `frontend/src/components/MapView.jsx` | Draws the map, icons, trails and fences |
| `frontend/src/components/FilterPanel.jsx` | The filters on the left |
| `simulator/simulate.py` | Makes the pretend ships, planes and trucks |
| `simulator/live_aircraft.py` | Pulls in real aircraft |

## Honest limits (good things to mention)

- It checks fences **between GPS updates**, so a very fast object could skip over a thin fence unnoticed.
- Updates must arrive **in time order** for each asset.
- It is a demo: no logins, and fences can only be changed by editing `init.sql`.

## If something looks wrong

| Problem | Fix |
|---|---|
| The map is empty | Run `./demo.sh backfill` to load all the data at once. |
| Page won't load | Run `./start.sh` again and wait for it to say "ready". |
| `./demo.sh live` shows a rate-limit message | The free service has limits; wait a minute or use `./demo.sh live --interval 60`. |
| Map tiles missing (403) | The free map provider can block some shared hosts; this is cosmetic. |
