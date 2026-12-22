#!/usr/bin/env bash
set -euo pipefail

PROJECT_USERNAME=ddc
PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

pushd "$PROJECT_DIR" > /dev/null

# update project
git fetch --all
git reset --hard origin/master

# change perms
chown -R "$PROJECT_USERNAME":"$PROJECT_USERNAME" "$PROJECT_DIR"
find "$PROJECT_DIR" -type d -exec chmod 755 {} +
find "$PROJECT_DIR" -type f -exec chmod 644 {} +
chmod 600 "$PROJECT_DIR/.env"
chmod 755 "$PROJECT_DIR/utilities"/*.sh

popd > /dev/null
