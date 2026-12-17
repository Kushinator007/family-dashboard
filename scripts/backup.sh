#!/bin/bash
# Nightly backup (run as root by family-dashboard-backup.timer).
# Writes to /var/backups/family-dashboard (root:adm, 750) and keeps 14 days.
# The admin Mac pulls this folder over Tailscale (scripts/mac-pull-backups.sh).
set -euo pipefail
DEST=/var/backups/family-dashboard
DB=/var/lib/family-dashboard/dashboard.db
STAMP=$(date +%Y-%m-%d)
install -d -m 750 -o root -g adm "$DEST"
umask 027

# 1. Database: consistent online copy via SQLite's backup API, then verify it.
python3 - "$DB" "$DEST/dashboard-$STAMP.db" <<'PY'
import sqlite3, sys
src = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True)
dst = sqlite3.connect(sys.argv[2])
src.backup(dst)
ok = dst.execute("PRAGMA integrity_check").fetchone()[0]
dst.close(); src.close()
if ok != "ok":
    sys.exit(f"integrity check failed: {ok}")
PY

# 2. Config needed to rebuild the Pi: secrets, kiosk flags, and Caddy's local CA
#    (restoring the CA means phones don't need to re-trust a new certificate).
CONFIG_PATHS=(etc/family-dashboard)
[ -d /var/lib/caddy/.local/share/caddy/pki ] && CONFIG_PATHS+=(var/lib/caddy/.local/share/caddy/pki)
tar -czf "$DEST/config-$STAMP.tar.gz" -C / "${CONFIG_PATHS[@]}"

# 3. Wallpaper photos: mirrored (not dated); new ones are added, nothing is removed.
for sub in photos thumbs; do
  [ -d "/var/lib/family-dashboard/$sub" ] || continue
  install -d -m 750 -o root -g adm "$DEST/$sub"
  cp -a --no-clobber "/var/lib/family-dashboard/$sub/." "$DEST/$sub/"
  chgrp -R adm "$DEST/$sub"; chmod -R g+rX "$DEST/$sub"
done

chgrp adm "$DEST"/*-"$STAMP".*
find "$DEST" -maxdepth 1 -type f -mtime +14 -delete
echo "backup ok: $DEST/dashboard-$STAMP.db"
