#!/usr/bin/env python3
"""Replays a scripted San Francisco Bay Area scenario into the pipeline API.

Every asset follows a hand-built route (waypoints + speeds). Routes are sampled
into position reports, sorted by time, and POSTed to /api/positions exactly like
a real GPS/AIS/ADS-B feed would. The backend turns them into boundary crossings.

    python3 simulate.py --speed 30     # 90 simulated minutes in ~3 minutes
    python3 simulate.py --speed 0      # post everything instantly (backfill)
"""
import argparse
import json
import math
import random
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

KNOT_MS = 0.514444  # metres per second per knot
EARTH_RADIUS_M = 6371000


def haversine(a, b):
    lon1, lat1, lon2, lat2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * EARTH_RADIUS_M * math.asin(math.sqrt(h))


def bearing(a, b):
    lon1, lat1, lon2, lat2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    y = math.sin(lon2 - lon1) * math.cos(lat2)
    x = math.cos(lat1) * math.sin(lat2) - math.sin(lat1) * math.cos(lat2) * math.cos(lon2 - lon1)
    return (math.degrees(math.atan2(y, x)) + 360) % 360


def orbit(center, radius_m, points_per_turn, turns=1, start_deg=0, kt=40):
    """Waypoints circling `center` - used for the loitering helicopter."""
    legs = []
    for i in range(points_per_turn * turns + 1):
        angle = math.radians(start_deg + 360 * i / points_per_turn)
        dlat = radius_m * math.cos(angle) / 111320
        dlon = radius_m * math.sin(angle) / (111320 * math.cos(math.radians(center[1])))
        legs.append((center[0] + dlon, center[1] + dlat, kt))
    return legs


# A leg is (lon, lat, speed_kt, hold_s, altitude_ft). Speed is the speed used to
# travel TO that point; hold is how long the asset sits there; the first leg is
# the starting position. Trailing fields are optional.
ASSETS = [
    {
        "id": "MV-PACIFIC-VOYAGER", "type": "VESSEL", "start_min": 0, "interval_s": 30, "jitter_m": 6,
        "metadata": {"vessel_name": "MV Pacific Voyager", "flag": "SG", "cargo": "containers", "destination": "OAKLAND"},
        "legs": [(-122.58, 37.780, 14), (-122.510, 37.800, 14), (-122.4783, 37.8185, 10), (-122.45, 37.822, 8),
                 (-122.40, 37.818, 8), (-122.380, 37.802, 8), (-122.350, 37.795, 8), (-122.335, 37.797, 6),
                 (-122.318, 37.797, 4, 600)],
    },
    {
        "id": "MT-CASCADE-SPIRIT", "type": "VESSEL", "start_min": 18, "interval_s": 30, "jitter_m": 6,
        "metadata": {"vessel_name": "MT Cascade Spirit", "flag": "US", "cargo": "fuel oil", "destination": "OPEN SEA"},
        "legs": [(-122.318, 37.797, 0), (-122.335, 37.797, 6), (-122.350, 37.795, 9), (-122.380, 37.802, 12),
                 (-122.40, 37.818, 12), (-122.45, 37.822, 12), (-122.4783, 37.8185, 12), (-122.51, 37.80, 12),
                 (-122.60, 37.77, 14)],
    },
    {
        "id": "FERRY-SAUSALITO", "type": "VESSEL", "start_min": 0, "interval_s": 30, "jitter_m": 5,
        "metadata": {"vessel_name": "Golden Gate Ferry", "flag": "US", "route": "Sausalito - Ferry Building"},
        "legs": [(-122.4800, 37.8590, 0, 120), (-122.4500, 37.8440, 14), (-122.4350, 37.8400, 16),
                 (-122.4050, 37.8230, 16), (-122.3935, 37.7965, 8, 240),
                 (-122.4050, 37.8230, 8), (-122.4350, 37.8400, 16), (-122.4500, 37.8440, 16),
                 (-122.4800, 37.8590, 14, 120)],
    },
    {
        # The "bad actor": a sailboat that wanders into the Alcatraz exclusion zone, loiters, leaves.
        "id": "SV-WANDERER", "type": "VESSEL", "start_min": 20, "interval_s": 30, "jitter_m": 8,
        "metadata": {"vessel_name": "SV Wanderer", "flag": "US", "vessel_type": "sailing yacht"},
        "legs": [(-122.4760, 37.8560, 0), (-122.4500, 37.8450, 6), (-122.4350, 37.8360, 6),
                 (-122.4230, 37.8300, 4), (-122.4225, 37.8265, 2, 480), (-122.4250, 37.8225, 3),
                 (-122.4380, 37.8200, 5), (-122.4520, 37.8300, 6), (-122.4760, 37.8560, 6)],
    },
    {
        "id": "TRUCK-4471", "type": "VEHICLE", "start_min": 5, "interval_s": 30, "jitter_m": 10,
        "metadata": {"driver": "R. Alvarez", "carrier": "Bay Drayage", "load": "TEU x2"},
        "legs": [(-122.2700, 37.7300, 0), (-122.2800, 37.7600, 38), (-122.2900, 37.7900, 38),
                 (-122.2850, 37.8040, 30), (-122.3050, 37.8040, 25), (-122.3200, 37.8010, 15, 600),
                 (-122.3050, 37.8040, 20), (-122.2850, 37.8040, 30), (-122.2700, 37.7500, 40)],
    },
    {
        "id": "TRUCK-2290", "type": "VEHICLE", "start_min": 12, "interval_s": 30, "jitter_m": 10,
        "metadata": {"driver": "M. Chen", "carrier": "Harbor Freight", "load": "empty chassis"},
        "legs": [(-122.3150, 37.8000, 0), (-122.3050, 37.8040, 20), (-122.2850, 37.8040, 30),
                 (-122.2800, 37.7700, 40), (-122.2600, 37.7300, 45)],
    },
    {
        "id": "UAL-421", "type": "AIRCRAFT", "start_min": 10, "interval_s": 10, "jitter_m": 0,
        "metadata": {"callsign": "UAL421", "airline": "United", "route": "SEA-SFO", "aircraft": "B739"},
        "legs": [(-121.80, 37.450, 0, 0, 9000), (-122.00, 37.520, 250, 0, 6000), (-122.20, 37.580, 200, 0, 3000),
                 (-122.358, 37.613, 150, 0, 60), (-122.385, 37.621, 90, 0, 0), (-122.392, 37.617, 15, 60, 0)],
    },
    {
        "id": "DAL-1190", "type": "AIRCRAFT", "start_min": 40, "interval_s": 10, "jitter_m": 0,
        "metadata": {"callsign": "DAL1190", "airline": "Delta", "route": "SFO-LAX", "aircraft": "A321"},
        "legs": [(-122.358, 37.613, 0, 30, 0), (-122.393, 37.625, 140, 0, 0), (-122.46, 37.650, 180, 0, 1500),
                 (-122.65, 37.700, 250, 0, 7000), (-122.90, 37.740, 300, 0, 14000)],
    },
    {
        # Helicopter that flies into and orbits the Alcatraz zone: a restricted-zone violation by air.
        "id": "N88TV", "type": "AIRCRAFT", "start_min": 35, "interval_s": 10, "jitter_m": 3,
        "metadata": {"callsign": "N88TV", "operator": "News Channel 7", "aircraft": "AS350"},
        "legs": [(-122.300, 37.870, 0, 0, 1000), (-122.360, 37.850, 90, 0, 1000), (-122.400, 37.835, 80, 0, 800)]
                + orbit((-122.4230, 37.8267), 330, 14, turns=3, start_deg=60, kt=40)
                + [(-122.400, 37.860, 70), (-122.340, 37.890, 90), (-122.290, 37.900, 90)],
    },
]


def build_reports(asset, rng):
    """Turn an asset's waypoints into timed position reports (offsets in seconds)."""
    legs = asset["legs"]
    segments = []
    t = 0.0
    prev = legs[0]
    if len(prev) > 3 and prev[3]:
        segments.append((t, t + prev[3], prev, prev, 0))
        t += prev[3]
    for leg in legs[1:]:
        speed_kt = max(leg[2], 1)
        duration = haversine(prev, leg) / (speed_kt * KNOT_MS)
        segments.append((t, t + duration, prev, leg, leg[2]))
        t += duration
        if len(leg) > 3 and leg[3]:
            segments.append((t, t + leg[3], leg, leg, 0))
            t += leg[3]
        prev = leg

    reports = []
    heading = 0.0
    ts = 0.0
    index = 0
    while ts <= t:
        while index < len(segments) - 1 and ts > segments[index][1]:
            index += 1
        t0, t1, p0, p1, speed_kt = segments[index]
        frac = 0 if t1 == t0 else min(1, (ts - t0) / (t1 - t0))
        lon = p0[0] + (p1[0] - p0[0]) * frac
        lat = p0[1] + (p1[1] - p0[1]) * frac
        if haversine(p0, p1) > 1:
            heading = bearing(p0, p1)
        jitter = asset["jitter_m"]
        lon += rng.uniform(-jitter, jitter) / (111320 * math.cos(math.radians(lat)))
        lat += rng.uniform(-jitter, jitter) / 111320
        meta = dict(asset["metadata"])
        alt0 = p0[4] if len(p0) > 4 else None
        alt1 = p1[4] if len(p1) > 4 else None
        if alt0 is not None and alt1 is not None:
            meta["altitude_ft"] = round(alt0 + (alt1 - alt0) * frac)
        reports.append({
            "offset_s": asset["start_min"] * 60 + ts,
            "payload": {
                "asset_id": asset["id"],
                "asset_type": asset["type"],
                "latitude": round(lat, 6),
                "longitude": round(lon, 6),
                "speed_knots": round(speed_kt * rng.uniform(0.97, 1.03), 1),
                "heading": round(heading, 1),
                "metadata": meta,
            },
        })
        ts += asset["interval_s"]
    return reports


def post(api, payload, retries=15):
    request = urllib.request.Request(
        f"{api}/positions", data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"}
    )
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            sys.exit(f"API rejected report: {error.code} {error.read().decode()[:200]}")
        except (urllib.error.URLError, ConnectionError):
            if attempt == retries - 1:
                sys.exit(f"Cannot reach the API at {api}. Is the stack running? (./start.sh)")
            time.sleep(2)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--api", default="http://localhost:8000/api", help="API base URL")
    parser.add_argument("--speed", type=float, default=30,
                        help="simulated seconds per wall-clock second; 0 posts everything instantly")
    parser.add_argument("--seed", type=int, default=7, help="random seed for GPS jitter")
    args = parser.parse_args()

    rng = random.Random(args.seed)
    reports = [r for asset in ASSETS for r in build_reports(asset, rng)]
    reports.sort(key=lambda r: r["offset_s"])  # crossing detection needs per-asset time order
    window_s = reports[-1]["offset_s"]

    # Anchor the scenario so it ENDS now: it reads as "the last ~2 hours of Bay traffic".
    base = datetime.now(timezone.utc).replace(microsecond=0) - timedelta(seconds=window_s)
    wall_minutes = window_s / args.speed / 60 if args.speed else 0
    print(f"{len(reports)} reports from {len(ASSETS)} assets covering {window_s / 60:.0f} simulated minutes"
          + (f" (~{wall_minutes:.1f} min at {args.speed:g}x)" if args.speed else " (instant backfill)"))

    started = time.monotonic()
    crossings = 0
    for i, report in enumerate(reports, 1):
        if args.speed:
            delay = report["offset_s"] / args.speed - (time.monotonic() - started)
            if delay > 0:
                time.sleep(delay)
        payload = dict(report["payload"])
        payload["timestamp"] = (base + timedelta(seconds=report["offset_s"])).isoformat().replace("+00:00", "Z")
        result = post(args.api, payload)
        for crossing in result["region_crossings"]:
            crossings += 1
            marker = "!!" if crossing["region_name"] == "Alcatraz Exclusion Zone" else "  "
            print(f"{marker} {payload['timestamp'][11:19]}  {payload['asset_id']:<20} "
                  f"{crossing['crossing_type']:<5} {crossing['region_name']}")
        if i % 200 == 0:
            print(f"   ... {i}/{len(reports)} reports posted")
    print(f"Done: {len(reports)} reports, {crossings} boundary crossings detected.")


if __name__ == "__main__":
    main()
