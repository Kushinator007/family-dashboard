#!/bin/bash
# Safe update. Run ON THE PI as an admin (anton or zach):   /opt/family-dashboard/scripts/deploy.sh [--full] [git-ref]
# Default ref: FD_DEPLOY_REF from /etc/family-dashboard/deploy.env (the famdash Pi: origin/famdash-live,
# docs/GOVERNANCE.md), else origin/main. Backs up first, updates, checks health, and rolls the
# code back automatically if the new version doesn't come up healthy.
# Normally only what changed is applied: app code -> restart the app; requirements.txt -> reinstall Python
# packages; setup script or deploy/ files -> the full setup. --full always runs the full setup (scripts/pi-setup.sh).
set -uo pipefail
umask 002   # files this deploy writes stay group-writable for the other admins (checkout is group sudo)
cd /opt/family-dashboard || exit 1
# The kiosk's desktop user. Passed to the setup script explicitly so that rolling back to an older pi-setup.sh
# (which took the user from SUDO_USER) can't move the touchscreen's auto-login to whoever runs this.
DESKTOP_USER="$(sed -n 's/^autologin-user=//p' /etc/lightdm/lightdm.conf 2>/dev/null | tail -1)"
DESKTOP_USER="${DESKTOP_USER:-anton}"
FULL=0
if [ "${1:-}" = "--full" ]; then FULL=1; shift; fi
DEPLOY_REF=origin/main
if [ -r /etc/family-dashboard/deploy.env ]; then
  v=$(sed -n 's/^FD_DEPLOY_REF=//p' /etc/family-dashboard/deploy.env | tail -1)
  case "$v" in origin/[A-Za-z0-9._/-]*) DEPLOY_REF="$v" ;; "") ;; *) echo "Ignoring odd FD_DEPLOY_REF in deploy.env";; esac
fi
REF="${1:-$DEPLOY_REF}"
PREV=$(git rev-parse HEAD)

echo "==> Version $(git describe --always --tags "$PREV")"
echo "==> Backup before update"
sudo /opt/family-dashboard/scripts/backup.sh || { echo "Backup failed; not updating."; exit 1; }

echo "==> Fetch and switch to $REF"
# origin may be an SSH URL only the repo owner has a key for; the repo is public, so fall back to HTTPS.
PUBLIC_URL="https://github.com/Kushinator007/family-dashboard.git"
git fetch --tags --quiet origin 2>/dev/null \
  || git fetch --tags --quiet "$PUBLIC_URL" '+refs/heads/*:refs/remotes/origin/*' \
  || { echo "git fetch failed"; exit 1; }
NEW=$(git rev-parse "$REF") || { echo "Unknown ref $REF"; exit 1; }
if [ "$NEW" = "$PREV" ] && [ "$FULL" = 0 ]; then echo "Already at $REF ($(git describe --always))."; exit 0; fi
git checkout --quiet --detach "$NEW"

healthy() {
  for _ in $(seq 1 20); do
    curl -fs -m 3 http://127.0.0.1:8000/healthz >/dev/null && return 0
    sleep 2
  done
  return 1
}

# What a move between two commits needs: "full" (setup script or deploy/ changed), "pip" (requirements.txt),
# or "app" (code, templates, docs: restarting the app is enough; it runs database migrations on start).
needs() {
  local changed; changed=$(git diff --name-only "$1" "$2")
  if [ "$FULL" = 1 ] || echo "$changed" | grep -qE '^(scripts/pi-setup\.sh|deploy/(systemd|caddy)/)'; then echo full
  elif echo "$changed" | grep -qx 'requirements.txt'; then echo pip
  else echo app; fi
}
apply() {  # $1 = full | pip | app
  case "$1" in
    full) sudo env SUDO_USER="$DESKTOP_USER" FD_DESKTOP_USER="$DESKTOP_USER" scripts/pi-setup.sh ;;
    pip)  sudo .venv/bin/pip install -q -r requirements.txt && sudo chmod -R a+rX . && sudo systemctl restart family-dashboard ;;
    app)  sudo chmod -R a+rX . && sudo systemctl restart family-dashboard ;;
  esac
}

STEP=$(needs "$PREV" "$NEW")
echo "==> Apply ($STEP)"
if apply "$STEP" && healthy; then
  # Kiosk relaunches with the new page. Chromium runs as the desktop user, so another admin needs sudo to stop it;
  # -u keeps the match to the kiosk's own processes (never this deploy's own command line).
  sudo -n pkill -u "$DESKTOP_USER" -f "chromium.*127.0.0.1:8000" || pkill -u "$DESKTOP_USER" -f "chromium.*127.0.0.1:8000" || true
  echo "Updated $(git describe --always "$PREV") -> $(git describe --always "$NEW"). Healthy."
  exit 0
fi

echo "!! New version unhealthy; rolling back to $(git describe --always "$PREV")"
git checkout --quiet --detach "$PREV"
apply "$(needs "$NEW" "$PREV")" >/dev/null && healthy && echo "Rolled back; healthy again." \
  || echo "Rollback did not come up healthy: check 'journalctl -u family-dashboard -n 50'."
echo "If the database was migrated, restore the pre-update backup (docs/DEPLOYMENT.md, Restore)."
exit 1
