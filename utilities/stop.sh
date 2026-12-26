#!/usr/bin/env bash
set -euo pipefail

PROJECT_NAME=discordbot
PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
pushd "$PROJECT_DIR" > /dev/null

docker compose down --timeout 5 || true

docker compose kill 2>/dev/null || true
docker compose rm -f 2>/dev/null || true

# Delete the app image to force a fresh build next time
docker rmi -f "localhost/${PROJECT_NAME}:latest" 2>/dev/null || true
docker image prune -f --filter "label=com.docker.compose.project=${PROJECT_NAME}"

popd > /dev/null
