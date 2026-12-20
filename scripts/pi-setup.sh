#!/bin/bash
# Pi setup and update. Run ON THE PI from inside the cloned repo:
#   cd /opt/family-dashboard && sudo scripts/pi-setup.sh
# Safe to re-run.
set -euo pipefail

APP_DIR=/opt/family-dashboard
DATA_DIR=/var/lib/family-dashboard
# The kiosk runs in the desktop session of the auto-login user. Take it from LightDM, not from
# whoever runs sudo: another admin running this script must not move the auto-login to their account.
DESKTOP_USER="${FD_DESKTOP_USER:-$(sed -n 's/^autologin-user=//p' /etc/lightdm/lightdm.conf 2>/dev/null | tail -1)}"
DESKTOP_USER="${DESKTOP_USER:-anton}"

if [ "$(id -u)" -ne 0 ]; then echo "Run with sudo." >&2; exit 1; fi
if [ "$(pwd)" != "$APP_DIR" ]; then echo "Run from $APP_DIR." >&2; exit 1; fi

echo "==> Packages"
# Only touch apt when something is missing (apt-get update alone takes a minute on a Pi 3).
NEED=()
for pkg in python3-venv curl caddy; do dpkg -s "$pkg" >/dev/null 2>&1 || NEED+=("$pkg"); done
command -v chromium >/dev/null || command -v chromium-browser >/dev/null || NEED+=(chromium)
if [ "${#NEED[@]}" -gt 0 ]; then
  apt-get update -q
  apt-get install -y -q "${NEED[@]}"
else
  echo "    all installed"
fi

echo "==> Service user and data directory"
id dashboard >/dev/null 2>&1 || useradd --system --home "$DATA_DIR" --shell /usr/sbin/nologin dashboard
# Admin status page: read logs (systemd-journal) and power/throttle state via vcgencmd (video).
usermod -aG systemd-journal,video dashboard
install -d -o dashboard -g dashboard -m 750 "$DATA_DIR"

echo "==> Shared admin access to the code (any sudo-group admin can deploy; no new privileges)"
# Members of the sudo group can already become root, so letting them write the checkout adds nothing.
chgrp -R sudo "$APP_DIR"
chmod -R g+rwX "$APP_DIR"
find "$APP_DIR" -type d -exec chmod g+s {} +
# Trust the checkout for every admin (git refuses repos owned by another user), then share its object store.
git config --system --get-all safe.directory 2>/dev/null | grep -cx "$APP_DIR" >/dev/null || git config --system --add safe.directory "$APP_DIR"
git -c safe.directory="$APP_DIR" -C "$APP_DIR" config core.sharedRepository group

echo "==> Python environment"
if [ ! -d .venv ]; then
  python3 -m venv .venv
  .venv/bin/pip install -q --upgrade pip
fi
.venv/bin/pip install -q -r requirements.txt
chmod -R a+rX "$APP_DIR"

echo "==> systemd service"
install -m 644 deploy/systemd/family-dashboard.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now family-dashboard.service
systemctl restart family-dashboard.service
sleep 2  # let the app run database migrations

echo "==> Calendar sync timer and secrets file"
install -d -m 755 /etc/family-dashboard
if [ ! -f /etc/family-dashboard/secrets.env ]; then
  install -m 600 -o root -g root secrets.env.example /etc/family-dashboard/secrets.env
fi
install -m 644 deploy/systemd/family-dashboard-calsync.service deploy/systemd/family-dashboard-calsync.timer \
  deploy/systemd/family-dashboard-backup.service deploy/systemd/family-dashboard-backup.timer \
  deploy/systemd/family-dashboard-weather.service deploy/systemd/family-dashboard-weather.timer \
  deploy/systemd/family-dashboard-heartbeat.service deploy/systemd/family-dashboard-heartbeat.timer /etc/systemd/system/
systemctl daemon-reload
# The heartbeat timer is harmless without /etc/family-dashboard/healthchecks.env (proposal M1): it exits at once.
systemctl enable --now family-dashboard-calsync.timer family-dashboard-backup.timer family-dashboard-weather.timer \
  family-dashboard-heartbeat.timer

echo "==> Caddy (HTTPS for phones on the LAN; household site over Tailscale if configured)"
install -m 644 deploy/caddy/Caddyfile /etc/caddy/Caddyfile
install -d -m 755 /etc/caddy/sites
FD_TAILNET=""
[ -f /etc/family-dashboard/tailnet.env ] && . /etc/family-dashboard/tailnet.env
if [[ "$FD_TAILNET" =~ ^[a-z0-9-]+$ ]]; then
  sed "s/__TAILNET__/$FD_TAILNET/" deploy/caddy/household.caddy.template > /etc/caddy/sites/household.caddy
  # Let Caddy ask tailscaled for the *.ts.net certificate.
  if ! grep -q '^TS_PERMIT_CERT_UID=caddy' /etc/default/tailscaled 2>/dev/null; then
    echo 'TS_PERMIT_CERT_UID=caddy' >> /etc/default/tailscaled
    systemctl restart tailscaled
    sleep 3
  fi
  echo "    household site: https://famdash.$FD_TAILNET.ts.net"
else
  rm -f /etc/caddy/sites/household.caddy
fi
caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile >/dev/null
systemctl enable caddy >/dev/null
systemctl reload-or-restart caddy

echo "==> Kiosk Chromium flags (software rendering avoids GPU start-up hangs on the Pi 3)"
install -d /etc/family-dashboard
[ -f /etc/family-dashboard/kiosk.env ] || echo 'KIOSK_EXTRA_FLAGS="--disable-gpu"' > /etc/family-dashboard/kiosk.env

echo "==> Kiosk autostart for $DESKTOP_USER"
AUTOSTART_DIR="/home/$DESKTOP_USER/.config/labwc"
install -d -o "$DESKTOP_USER" -g "$DESKTOP_USER" "$AUTOSTART_DIR"
echo "$APP_DIR/deploy/kiosk/kiosk.sh &" > "$AUTOSTART_DIR/autostart"
chown "$DESKTOP_USER:$DESKTOP_USER" "$AUTOSTART_DIR/autostart"

echo "==> Desktop auto-login and no screen blanking"
# raspi-config picks the auto-login user from SUDO_USER, so pass the desktop user explicitly.
SUDO_USER="$DESKTOP_USER" raspi-config nonint do_boot_behaviour B4 || true
SUDO_USER="$DESKTOP_USER" raspi-config nonint do_blanking 1 || true

echo "==> Persistent, size-capped system logs (for remote troubleshooting)"
install -d /etc/systemd/journald.conf.d
JCONF=/etc/systemd/journald.conf.d/50-family-dashboard.conf
if [ "$(cat "$JCONF" 2>/dev/null)" != "$(printf '[Journal]\nStorage=persistent\nSystemMaxUse=100M')" ]; then
  printf '[Journal]\nStorage=persistent\nSystemMaxUse=100M\n' > "$JCONF"
  systemctl restart systemd-journald
else
  echo "    unchanged"
fi

echo "==> Health check"
sleep 3
curl -fs http://127.0.0.1:8000/healthz && echo
echo "Done. Phones: https://famdash.local (see docs/IPHONE_SETUP.md)."
echo "Add accounts: sudo -u dashboard $APP_DIR/.venv/bin/python -m app.manage add-user NAME"
