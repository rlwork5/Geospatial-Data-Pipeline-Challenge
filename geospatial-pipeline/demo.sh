#!/usr/bin/env bash
# One-command demo driver.
#
#   ./demo.sh                 reset data, then replay the Bay Area scenario in real time (~4 min)
#   ./demo.sh backfill        reset data, load the whole scenario instantly
#   ./demo.sh live            stream REAL aircraft over the Bay Area from OpenSky (no reset)
#   ./demo.sh reset           just clear all positions and crossings
#
# Extra arguments are passed to the Python script, e.g. ./demo.sh replay --speed 60
set -euo pipefail

cd "$(dirname "$0")"

MODE="${1:-replay}"
shift || true

if ! curl -sf -m3 -o /dev/null http://localhost:8000/api/regions; then
  echo "Stack is not running - starting it first..."
  ./start.sh
fi

reset_data() {
  docker compose exec -T postgres psql -q -U pipeline -d pipeline \
    -c "TRUNCATE position_reports, region_crossings RESTART IDENTITY;"
  echo "Cleared positions and crossings."
}

case "$MODE" in
  replay)   reset_data; echo "Open http://localhost:3000 and watch the map."; python3 -u simulator/simulate.py "$@" ;;
  backfill) reset_data; python3 -u simulator/simulate.py --speed 0 "$@" ;;
  live)     python3 -u simulator/live_aircraft.py "$@" ;;
  reset)    reset_data ;;
  *) echo "Usage: $0 [replay|backfill|live|reset] [extra args]"; exit 1 ;;
esac
