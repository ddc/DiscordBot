#!/usr/bin/env bash
set -euo pipefail

PROJECT_USERNAME=ddc
PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

pushd "$PROJECT_DIR" > /dev/null

# update project
sudo chown -R "$PROJECT_USERNAME":"$PROJECT_USERNAME" "$PROJECT_DIR"
git fetch --all
git reset --hard origin/master

# change perms
find "$PROJECT_DIR" -type d -exec chmod 755 {} +
find "$PROJECT_DIR" -type f ! -name .env ! -name .env.prod -exec chmod 644 {} +
chmod 600 "$PROJECT_DIR/.env"
if [ -f "$PROJECT_DIR/.env.prod" ]; then chmod 600 "$PROJECT_DIR/.env.prod"; fi
chmod 755 "$PROJECT_DIR/utilities"/*.sh
if [ -d "$PROJECT_DIR/logs" ]; then sudo chown -RH 65534:65534 "$PROJECT_DIR/logs"; fi

popd > /dev/null
