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

# 2b. System identity, for rebuilding onto a new SD card without re-pairing anything: SSH host keys (phones and
#     admins keep trusting the same machine), saved Wi-Fi networks, Tailscale's node key, admin SSH keys and
#     sudo rules, and the kiosk desktop session. Root-only (600): it holds Wi-Fi passwords and private keys.
SYS_PATHS=()
for p in etc/ssh/ssh_host_* etc/NetworkManager/system-connections var/lib/tailscale etc/default/tailscaled \
         etc/sudoers.d etc/lightdm/lightdm.conf etc/caddy/sites etc/hostname etc/hosts; do
  [ -e "/$p" ] && SYS_PATHS+=("$p")
done
for h in /home/*; do
  for p in .ssh/authorized_keys .config/labwc; do [ -e "$h/$p" ] && SYS_PATHS+=("${h#/}/$p"); done
done
(umask 077; tar -czf "$DEST/system-$STAMP.tar.gz" -C / "${SYS_PATHS[@]}")
chmod 600 "$DEST/system-$STAMP.tar.gz"
gzip -t "$DEST/system-$STAMP.tar.gz" && gzip -t "$DEST/config-$STAMP.tar.gz"

# 3. Wallpaper photos: mirrored (not dated); new ones are added, nothing is removed.
for sub in photos thumbs; do
  [ -d "/var/lib/family-dashboard/$sub" ] || continue
  install -d -m 750 -o root -g adm "$DEST/$sub"
  cp -a --no-clobber "/var/lib/family-dashboard/$sub/." "$DEST/$sub/"
  chgrp -R adm "$DEST/$sub"; chmod -R g+rX "$DEST/$sub"
done

chgrp adm "$DEST"/dashboard-"$STAMP".db "$DEST"/config-"$STAMP".tar.gz
find "$DEST" -maxdepth 1 -type f -mtime +14 -delete
date -Is > "$DEST/LAST_SUCCESS"; chgrp adm "$DEST/LAST_SUCCESS"
echo "backup ok: $DEST/dashboard-$STAMP.db"
