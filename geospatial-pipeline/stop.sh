#!/usr/bin/env bash
# Stops the app and frees the disk space that rebuilds leave behind.
#
#   ./stop.sh          stop; delete containers, the DB volume, build cache and old untagged images
#   ./stop.sh --deep   also delete this app's images (next ./start.sh re-downloads everything, ~3 min)
set -euo pipefail

cd "$(dirname "$0")"

docker compose down --remove-orphans --volumes

# Build cache and untagged images from earlier builds are what slowly fill the disk
docker builder prune -af > /dev/null
docker image prune -f > /dev/null

if [ "${1:-}" = "--deep" ]; then
  docker compose down --rmi all --remove-orphans > /dev/null 2>&1 || true
  docker image prune -af > /dev/null
fi

echo "All services stopped. Disk free: $(df -h / | awk 'NR==2 {print $4}')"
