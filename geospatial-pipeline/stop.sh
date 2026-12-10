#!/usr/bin/env bash
# Stops and removes the backend, frontend, and database containers and the network.
set -euo pipefail

cd "$(dirname "$0")"

docker compose down --remove-orphans

echo "All services stopped."
