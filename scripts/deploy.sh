#!/bin/bash
# Safe update. Run ON THE PI as anton:   /opt/family-dashboard/scripts/deploy.sh [git-ref]
# Default ref: origin/main. Backs up first, updates, checks health, and rolls the
# code back automatically if the new version doesn't come up healthy.
set -uo pipefail
cd /opt/family-dashboard || exit 1
REF="${1:-origin/main}"
PREV=$(git rev-parse HEAD)

echo "==> Backup before update"
sudo /opt/family-dashboard/scripts/backup.sh || { echo "Backup failed; not updating."; exit 1; }

echo "==> Fetch and switch to $REF"
git fetch --tags --quiet origin || { echo "git fetch failed"; exit 1; }
NEW=$(git rev-parse "$REF") || { echo "Unknown ref $REF"; exit 1; }
if [ "$NEW" = "$PREV" ]; then echo "Already at $REF ($(git describe --always))."; exit 0; fi
git checkout --quiet --detach "$NEW"

healthy() {
  for _ in $(seq 1 20); do
    curl -fs -m 3 http://127.0.0.1:8000/healthz >/dev/null && return 0
    sleep 2
  done
  return 1
}

echo "==> Apply"
if sudo scripts/pi-setup.sh && healthy; then
  pkill -f "chromium.*127.0.0.1:8000" || true   # kiosk relaunches with the new page
  echo "Updated $(git describe --always "$PREV") -> $(git describe --always "$NEW"). Healthy."
  exit 0
fi

echo "!! New version unhealthy; rolling back to $(git describe --always "$PREV")"
git checkout --quiet --detach "$PREV"
sudo scripts/pi-setup.sh >/dev/null && healthy && echo "Rolled back; healthy again." \
  || echo "Rollback did not come up healthy: check 'journalctl -u family-dashboard -n 50'."
echo "If the database was migrated, restore the pre-update backup (docs/DEPLOYMENT.md, Restore)."
exit 1
