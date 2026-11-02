#!/bin/bash
set -e

REMOTE="futurejanitor"
REMOTE_PATH="/volume1/docker/containers/acorns-early"
IMAGE="acorns-early"
CONTAINER="acorns-early"
DOCKER="/usr/local/bin/docker"

echo "→ Syncing code to Synology..."
tar -czf - \
  --exclude venv \
  --exclude __pycache__ \
  --exclude .git \
  --exclude .DS_Store \
  --exclude data \
  -C /Users/brevig/repos/investment-calculator . \
  | ssh "${REMOTE}" "tar -xzf - -C ${REMOTE_PATH}/"

echo "→ Building image on Synology..."
ssh "${REMOTE}" "${DOCKER} build --no-cache -t ${IMAGE} ${REMOTE_PATH}"

APP_PASSWORD=""
if [ -f "$(dirname "$0")/.env.deploy" ]; then
  APP_PASSWORD=$(grep '^APP_PASSWORD=' "$(dirname "$0")/.env.deploy" | cut -d= -f2-)
fi
if [ -z "$APP_PASSWORD" ]; then
  echo "⚠ No APP_PASSWORD found in .env.deploy — app will be unprotected"
fi

echo "→ Restarting container..."
ssh "${REMOTE}" "${DOCKER} stop ${CONTAINER} 2>/dev/null; ${DOCKER} rm ${CONTAINER} 2>/dev/null; ${DOCKER} run -d \
  --name ${CONTAINER} \
  --restart unless-stopped \
  -p 8383:8501 \
  -v ${REMOTE_PATH}/data:/app/data \
  -e APP_PASSWORD='${APP_PASSWORD}' \
  ${IMAGE}"

echo "✓ Done — http://futurejanitor:8383"
