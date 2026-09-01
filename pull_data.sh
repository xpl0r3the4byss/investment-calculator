#!/bin/bash
set -e

REMOTE="futurejanitor"
REMOTE_DATA="/volume1/docker/containers/acorns-early/data"
LOCAL_DATA="/Users/brevig/repos/investment-calculator/data"

echo "→ Pulling data from Synology..."
for child in trip michael easton ava millie; do
  ssh "${REMOTE}" "cat ${REMOTE_DATA}/${child}.csv" > "${LOCAL_DATA}/${child}.csv"
  echo "  ✓ ${child}.csv"
done
echo "✓ Done"
