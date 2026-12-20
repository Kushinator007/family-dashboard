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
#     sudo rules, and the kiosk desktop session. It holds Wi-Fi passwords and private keys, so it only ever
#     exists encrypted (step 4); without backup keys it is built in a private temp dir and discarded.
SYS_PATHS=()
for p in /etc/ssh/ssh_host_* /etc/NetworkManager/system-connections /var/lib/tailscale /etc/default/tailscaled \
         /etc/sudoers.d /etc/lightdm/lightdm.conf /etc/caddy/sites /etc/hostname /etc/hosts; do
  [ -e "$p" ] && SYS_PATHS+=("${p#/}")       # absolute globs: a relative one would expand against the cwd
done
for h in /home/*; do
  for p in .ssh/authorized_keys .config/labwc; do [ -e "$h/$p" ] && SYS_PATHS+=("${h#/}/$p"); done
done
WORK=$(mktemp -d); trap 'rm -rf "$WORK"' EXIT; chmod 700 "$WORK"
tar -czf "$WORK/system-$STAMP.tar.gz" --exclude='var/lib/tailscale/*.log*' -C / "${SYS_PATHS[@]}"
tar -tzf "$WORK/system-$STAMP.tar.gz" | grep -c '^etc/ssh/ssh_host_ed25519_key$' >/dev/null || { echo "system archive lacks SSH host key" >&2; exit 1; }
gzip -t "$WORK/system-$STAMP.tar.gz" && gzip -t "$DEST/config-$STAMP.tar.gz"

# 3. Wallpaper photos: mirrored (not dated); new ones are added, nothing is removed.
for sub in photos thumbs; do
  [ -d "/var/lib/family-dashboard/$sub" ] || continue
  install -d -m 750 -o root -g adm "$DEST/$sub"
  cp -a --no-clobber "/var/lib/family-dashboard/$sub/." "$DEST/$sub/"
  chgrp -R adm "$DEST/$sub"; chmod -R g+rX "$DEST/$sub"
done

# 4. Off-device copy: one encrypted bundle per day (database, config, system identity, photos). Encrypted to the
#    admins' public keys in /etc/family-dashboard/backup-recipients.asc; the Pi holds no private key, so a lost Pi
#    or a copied bundle can't be read. Only these .gpg bundles may leave the Pi (scripts/pull-backups.sh).
RECIPIENTS=/etc/family-dashboard/backup-recipients.asc
if [ -s "$RECIPIENTS" ]; then
  export GNUPGHOME="$WORK/gnupg"; install -d -m 700 "$GNUPGHOME"
  gpg --batch --quiet --import "$RECIPIENTS"
  mapfile -t FPRS < <(gpg --batch --with-colons --list-keys | awk -F: '$1=="pub"{p=1;next} p&&$1=="fpr"{print $10;p=0}')
  [ "${#FPRS[@]}" -gt 0 ] || { echo "no usable keys in $RECIPIENTS" >&2; exit 1; }
  R=(); for f in "${FPRS[@]}"; do R+=(-r "$f"); done
  cp "$DEST/dashboard-$STAMP.db" "$DEST/config-$STAMP.tar.gz" "$WORK/"
  for sub in photos thumbs; do [ -d "/var/lib/family-dashboard/$sub" ] && cp -a "/var/lib/family-dashboard/$sub" "$WORK/"; done
  tar -cf - -C "$WORK" --exclude=gnupg . \
    | gpg --batch --yes --trust-model always "${R[@]}" -o "$DEST/offsite-$STAMP.tar.gpg.part" --encrypt
  # Structure check (the Pi can't decrypt): one session key per admin key, then the encrypted data.
  PK=$(gpg --batch --list-packets "$DEST/offsite-$STAMP.tar.gpg.part" 2>/dev/null | grep -c '^:pubkey enc packet' || true)
  [ "$PK" -eq "${#FPRS[@]}" ] || { echo "encrypted bundle malformed ($PK of ${#FPRS[@]} keys)" >&2; exit 1; }
  mv "$DEST/offsite-$STAMP.tar.gpg.part" "$DEST/offsite-$STAMP.tar.gpg"
  chgrp adm "$DEST/offsite-$STAMP.tar.gpg"; chmod 640 "$DEST/offsite-$STAMP.tar.gpg"
  echo "encrypted off-device bundle for ${#FPRS[@]} key(s): offsite-$STAMP.tar.gpg"
else
  echo "note: no $RECIPIENTS; system identity not kept and nothing prepared for off-device copies"
fi

chgrp adm "$DEST"/dashboard-"$STAMP".db "$DEST"/config-"$STAMP".tar.gz
find "$DEST" -maxdepth 1 -type f -mtime +14 -delete
date -Is > "$DEST/LAST_SUCCESS"; chgrp adm "$DEST/LAST_SUCCESS"
# External monitoring (proposal M1): tell the backup check this run finished. Inactive without the env file.
if [ -r /etc/family-dashboard/healthchecks.env ]; then
  # shellcheck disable=SC1091
  . /etc/family-dashboard/healthchecks.env
  [ -n "${HC_BACKUP_URL:-}" ] && curl -fsS -m 10 --retry 3 -o /dev/null "$HC_BACKUP_URL" || true
fi
echo "backup ok: $DEST/dashboard-$STAMP.db"
