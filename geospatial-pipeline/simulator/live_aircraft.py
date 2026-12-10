#!/usr/bin/env python3
"""Streams REAL aircraft positions from the OpenSky Network into the pipeline.

OpenSky aggregates ADS-B broadcasts from volunteer receivers. This polls its free
anonymous REST API for aircraft inside a bounding box (default: the SF Bay Area)
and POSTs each new position to /api/positions, so real flights trigger real
boundary crossings against the seeded regions (e.g. SFO Terminal Area).

    python3 live_aircraft.py                     # poll every 30 s
    python3 live_aircraft.py --interval 60

Anonymous access is rate limited (a few hundred requests per day), so keep the
interval generous; HTTP 429 responses are handled by backing off.
"""
import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

MS_TO_KNOTS = 1.94384
M_TO_FT = 3.28084
OPENSKY_URL = "https://opensky-network.org/api/states/all"


def fetch_states(bbox):
    lamin, lomin, lamax, lomax = bbox
    url = f"{OPENSKY_URL}?lamin={lamin}&lomin={lomin}&lamax={lamax}&lomax={lomax}"
    with urllib.request.urlopen(url, timeout=20) as response:
        return (json.load(response).get("states") or [])


def post(api, payload):
    request = urllib.request.Request(
        f"{api}/positions", data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(request, timeout=10) as response:
        return json.load(response)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--api", default="http://localhost:8000/api")
    parser.add_argument("--interval", type=int, default=30, help="seconds between OpenSky polls")
    parser.add_argument("--bbox", default="37.2,-122.9,38.2,-121.6",
                        help="lat_min,lon_min,lat_max,lon_max (default: SF Bay Area)")
    args = parser.parse_args()
    bbox = [float(v) for v in args.bbox.split(",")]

    last_seen = {}  # icao24 -> last position timestamp posted (reports must move forward in time)
    print(f"Polling OpenSky every {args.interval}s for bbox {bbox}. Ctrl+C to stop.")
    while True:
        wait = args.interval
        try:
            states = fetch_states(bbox)
            posted = 0
            for s in states:
                icao24, callsign, _, time_position, _, lon, lat, baro_alt, on_ground, velocity, track = s[:11]
                if lon is None or lat is None or time_position is None or on_ground:
                    continue
                if last_seen.get(icao24, 0) >= time_position:
                    continue
                last_seen[icao24] = time_position
                result = post(args.api, {
                    "asset_id": (callsign or icao24).strip() or icao24,
                    "asset_type": "AIRCRAFT",
                    "timestamp": datetime.fromtimestamp(time_position, timezone.utc).isoformat().replace("+00:00", "Z"),
                    "latitude": lat,
                    "longitude": lon,
                    "speed_knots": round(velocity * MS_TO_KNOTS, 1) if velocity is not None else None,
                    "heading": track,
                    "metadata": {
                        "source": "opensky", "icao24": icao24, "origin_country": s[2],
                        "altitude_ft": round(baro_alt * M_TO_FT) if baro_alt is not None else None,
                    },
                })
                posted += 1
                for crossing in result["region_crossings"]:
                    print(f"   {datetime.now():%H:%M:%S}  {(callsign or icao24).strip():<10} "
                          f"{crossing['crossing_type']:<5} {crossing['region_name']}")
            print(f"{datetime.now():%H:%M:%S}  {len(states)} aircraft in area, {posted} new positions posted")
        except urllib.error.HTTPError as error:
            if error.code == 429:
                wait = int(error.headers.get("X-Rate-Limit-Retry-After-Seconds", 300))
                print(f"OpenSky rate limit hit - backing off {wait}s")
            else:
                print(f"HTTP {error.code} from {error.url}")
        except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
            print(f"Network error: {error} - retrying")
        try:
            time.sleep(wait)
        except KeyboardInterrupt:
            sys.exit(0)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(0)
