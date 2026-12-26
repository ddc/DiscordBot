#!/usr/bin/env bash
set -euo pipefail

PROJECT_NAME=discordbot
PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
EXCLUDED_SERVICES=""
MAX_RESTART_ATTEMPTS=5
SLEEP_DURATION=10
RETRY_SLEEP=5

pushd "$PROJECT_DIR" > /dev/null

if [ -n "${EXCLUDED_SERVICES}" ]; then
    ALL_SERVICES=$(docker compose config --services | grep -vE "^(${EXCLUDED_SERVICES//,/|})$" | xargs)
else
    ALL_SERVICES=$(docker compose config --services | xargs)
fi
EXPECTED_COUNT=$(wc -w <<< "${ALL_SERVICES}")

echo "Building services: ${ALL_SERVICES}"
docker compose build --pull ${ALL_SERVICES}

docker compose down

# ensure logs dir is writable by container's user (uid 65534, matches Dockerfile USER)
sudo chown -RH 65534:65534 "$PROJECT_DIR/logs"
sudo chmod 755 "$PROJECT_DIR/logs"

docker image prune -f --filter "label=com.docker.compose.project=${PROJECT_NAME}"

echo "Starting services: ${ALL_SERVICES}"
docker compose up -d --force-recreate ${ALL_SERVICES} || echo "WARNING: docker compose up reported a failure"

echo "Waiting for services to settle..."
sleep "${SLEEP_DURATION}"

echo ""
echo "Checking for containers that failed to start..."
ATTEMPT=1

while [ "${ATTEMPT}" -le "${MAX_RESTART_ATTEMPTS}" ]; do
    CREATED_SERVICES=$(docker compose ps -a --status created --services ${ALL_SERVICES})

    if [ -z "${CREATED_SERVICES}" ]; then
        break
    fi

    echo "Attempt ${ATTEMPT}/${MAX_RESTART_ATTEMPTS}: Found services in 'Created' state:"
    echo "${CREATED_SERVICES}"

    echo "Recreating failed services..."
    for service in ${CREATED_SERVICES}; do
        docker compose up -d --force-recreate "${service}" || true
    done

    sleep "${RETRY_SLEEP}"
    ATTEMPT=$((ATTEMPT + 1))
done

RUNNING_COUNT=$(docker compose ps --status running --services ${ALL_SERVICES} | wc -l)

echo ""
docker compose ps -a ${ALL_SERVICES}
echo ""
echo "Running services: ${RUNNING_COUNT}/${EXPECTED_COUNT}"

if [ "${RUNNING_COUNT}" -ne "${EXPECTED_COUNT}" ]; then
    echo "WARNING: Some services are not running. Check them with: docker compose logs"
    exit 1
fi
echo "All services are running successfully!"

popd > /dev/null
