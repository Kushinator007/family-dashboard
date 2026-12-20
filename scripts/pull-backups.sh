#!/bin/bash
# Run on an admin computer (Mac, Linux, or Windows Git Bash): copies the Pi's backups off the SD card.
#   scripts/pull-backups.sh [ssh-host] [destination]     defaults: famdash  ~/FamilyFrameBackups
# Works over the LAN or Tailscale (whatever the ssh host alias points at). Needs no rsync.
# Database and config copies are readable by the adm group; the root-only system archive (Wi-Fi, Tailscale and
# SSH host keys) is copied only if the admin has passwordless sudo on the Pi. Every database copy is checked.
set -euo pipefail
HOST="${1:-famdash}"
DEST="${2:-$HOME/FamilyFrameBackups}/latest"
mkdir -p "$DEST"
chmod 700 "${DEST%/latest}" 2>/dev/null || true

ssh "$HOST" 'tar -C /var/backups/family-dashboard --exclude="system-*" -cf - .' | tar -C "$DEST" -xf -
for f in $(ssh "$HOST" 'ls /var/backups/family-dashboard/ | grep "^system-" || true'); do
  [ -s "$DEST/$f" ] && continue
  ssh "$HOST" "sudo -n cat /var/backups/family-dashboard/$f" > "$DEST/$f.part" && mv "$DEST/$f.part" "$DEST/$f" \
    || { rm -f "$DEST/$f.part"; echo "skipped $f (needs passwordless sudo on the Pi)"; }
done

PY=$(command -v python3 || command -v python)
"$PY" - "$DEST" <<'PY'
import glob, os, sqlite3, sys
bad = 0
for f in sorted(glob.glob(os.path.join(sys.argv[1], "dashboard-*.db"))):
    c = sqlite3.connect(f"file:{f}?mode=ro", uri=True)
    ok = c.execute("PRAGMA integrity_check").fetchone()[0]
    c.close()
    if ok != "ok":
        bad += 1
        print(f"CORRUPT: {os.path.basename(f)}: {ok}")
print(f"checked {len(glob.glob(os.path.join(sys.argv[1], 'dashboard-*.db')))} database copies, {bad} bad")
sys.exit(1 if bad else 0)
PY
echo "$(date '+%Y-%m-%d %H:%M') pulled backups from $HOST into $DEST (last Pi backup: $(cat "$DEST/LAST_SUCCESS" 2>/dev/null || echo 'marker not yet written'))"
