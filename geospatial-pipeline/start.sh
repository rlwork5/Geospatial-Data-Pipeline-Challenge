#!/usr/bin/env bash
# Builds and starts the full stack, waiting for Postgres and the API to be ready.
set -euo pipefail

cd "$(dirname "$0")"

API_URL="http://localhost:8000/api/regions"
FRONTEND_URL="http://localhost:3000"
TIMEOUT=120

wait_for() {
  local name="$1" url="$2" elapsed=0
  printf "Waiting for %s" "$name"
  until curl -sf -m3 -o /dev/null "$url"; do
    if (( elapsed >= TIMEOUT )); then
      echo " timed out"
      docker compose logs --tail 30
      exit 1
    fi
    printf "."
    sleep 2
    elapsed=$((elapsed + 2))
  done
  echo " ready"
}

# The compose file makes the backend wait for a healthy Postgres.
docker compose up -d --build

wait_for "backend" "$API_URL"
wait_for "frontend" "$FRONTEND_URL"

echo
echo "Frontend: $FRONTEND_URL"
echo "API:      http://localhost:8000 (docs: http://localhost:8000/docs)"
echo "Stop with: docker compose down"
