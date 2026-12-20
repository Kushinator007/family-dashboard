#!/bin/bash
# Run on an admin computer (Mac, Linux, or Windows Git Bash): copies the Pi's backups off the SD card.
#   scripts/pull-backups.sh [ssh-host] [destination]     defaults: famdash  ~/FamilyFrameBackups
# Works over the LAN or Tailscale (whatever the ssh alias points at). Needs no rsync. Safe to run when the
# computer was off for days: it copies whatever the Pi still keeps (14 days) and skips what it already has.
# Copies: encrypted daily bundles (offsite-*.tar.gpg: database, config, system identity, photos), plain database
# copies (passwords and session tokens are stored hashed), and the photo mirror. Never the plain config archives.
set -euo pipefail
HOST="${1:-famdash}"
ROOT="${2:-$HOME/FamilyFrameBackups}"
DEST="$ROOT/latest"
KEEP_DAYS="${KEEP_DAYS:-90}"
mkdir -p "$DEST"; chmod 700 "$ROOT" 2>/dev/null || true

ssh "$HOST" 'cd /var/backups/family-dashboard && tar -cf - --exclude="config-*" --exclude="*.part" --exclude="./predeploy" .' | tar -C "$DEST" -xf -
rm -f "$DEST"/config-*.tar.gz

# Long-term copies: keep each day's encrypted bundle and database for KEEP_DAYS (the Pi keeps 14).
mkdir -p "$ROOT/archive"
cp -n "$DEST"/offsite-*.tar.gpg "$DEST"/dashboard-*.db "$ROOT/archive/" 2>/dev/null || true
find "$ROOT/archive" -type f -mtime +"$KEEP_DAYS" -delete

PY=$(command -v python3 || command -v python)
"$PY" - "$ROOT/archive" <<'PY'
import glob, os, sqlite3, sys
d = sys.argv[1]; bad = 0
dbs = sorted(glob.glob(os.path.join(d, "dashboard-*.db")))
for f in dbs:
    c = sqlite3.connect(f"file:{f}?mode=ro&immutable=1", uri=True)
    ok = c.execute("PRAGMA integrity_check").fetchone()[0]; c.close()
    if ok != "ok":
        bad += 1; print(f"CORRUPT: {os.path.basename(f)}: {ok}")
print(f"checked {len(dbs)} database copies, {bad} bad")
sys.exit(1 if bad else 0)
PY
n=0; for f in "$ROOT"/archive/offsite-*.tar.gpg; do
  [ -e "$f" ] || continue
  gpg --batch --list-packets "$f" 2>/dev/null | grep -c '^:pubkey enc packet' >/dev/null || { echo "MALFORMED bundle: $f"; exit 1; }
  n=$((n+1))
done
[ "$n" -gt 0 ] && echo "checked $n encrypted bundles (structure; a full restore test needs the private key)" \
  || echo "no encrypted bundles yet: add admin public keys to /etc/family-dashboard/backup-recipients.asc on the Pi"
echo "$(date '+%Y-%m-%d %H:%M') pulled from $HOST into $ROOT (last Pi backup: $(cat "$DEST/LAST_SUCCESS" 2>/dev/null || echo 'marker not yet written'))"
