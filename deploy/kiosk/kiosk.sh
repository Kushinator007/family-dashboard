#!/bin/bash
# Launches Chromium full-screen on the dashboard, relaunches it if it exits, and
# restarts it if the page stops checking in (white screen / hung renderer).
# Started from the desktop user's labwc autostart (see docs/DEPLOYMENT.md).
APP="http://127.0.0.1:8000"
URL="$APP/display"
BROWSER="${KIOSK_BROWSER:-$(command -v chromium || command -v chromium-browser)}"
PROFILE="$HOME/.config/chromium"
STALE_AFTER="${KIOSK_STALE_AFTER:-75}"   # seconds without a page check-in before restarting Chromium

log() { logger -t kiosk "$*"; }

# Optional per-device overrides, e.g. KIOSK_EXTRA_FLAGS="--disable-gpu" (not in Git).
[ -r /etc/family-dashboard/kiosk.env ] && . /etc/family-dashboard/kiosk.env

# Prints "uptime since_ping" from /healthz, or nothing if the app is down.
health() {
  curl -fs -m 5 "$APP/healthz" | python3 -c 'import json,sys
d=json.load(sys.stdin); s=d.get("seconds_since_display_ping")
print(d.get("uptime_seconds",0), -1 if s is None else s, d.get("screen_restarts",0))' 2>/dev/null
}

# Wait (up to ~2 min) for the app to answer before opening the page.
for _ in $(seq 1 60); do [ -n "$(health)" ] && break; sleep 2; done

while true; do
  # Clean up after power loss: stale profile locks and "didn't shut down correctly" flags.
  rm -f "$PROFILE"/Singleton*
  PREFS="$PROFILE/Default/Preferences"
  [ -f "$PREFS" ] && sed -i 's/"exited_cleanly":false/"exited_cleanly":true/; s/"exit_type":"Crashed"/"exit_type":"Normal"/' "$PREFS"

  log "starting chromium ${KIOSK_EXTRA_FLAGS}"
  "$BROWSER" --kiosk --noerrdialogs --disable-infobars --no-first-run \
    --disable-session-crashed-bubble --disable-features=Translate \
    --password-store=basic --ozone-platform=wayland --autoplay-policy=no-user-gesture-required \
    --check-for-update-interval=31536000 $KIOSK_EXTRA_FLAGS "$URL" \
    > >(logger -t chromium) 2>&1 &
  PID=$!
  STARTED=$(date +%s)

  # Watchdog: while Chromium runs, check that the page keeps pinging the app.
  read -r _ _ RESTARTS0 <<< "$(health)"
  while kill -0 "$PID" 2>/dev/null; do
    sleep "${KIOSK_CHECK_EVERY:-15}"
    AGE=$(( $(date +%s) - STARTED ))
    read -r UPTIME SINCE RESTARTS <<< "$(health)"
    # Restart asked for from the admin page (the counter changed since this Chromium started).
    if [ -n "$RESTARTS" ] && [ -n "$RESTARTS0" ] && [ "$RESTARTS" != "$RESTARTS0" ] && [ "$RESTARTS" != "0" ]; then
      log "restart requested from admin page"; kill "$PID"; sleep 5; kill -9 "$PID" 2>/dev/null; continue
    fi
    # Nightly refresh at 3 AM keeps Chromium's memory use from creeping up over weeks.
    if [ "$(date +%H)" = "03" ] && [ "$AGE" -gt 3600 ]; then
      log "nightly chromium restart"; kill "$PID"; sleep 5; kill -9 "$PID" 2>/dev/null; continue
    fi
    [ -z "$UPTIME" ] && continue              # app down: systemd restarts it; don't blame Chromium
    [ "$AGE" -lt "$STALE_AFTER" ] && continue # give a fresh Chromium time to load
    if [ "$SINCE" -eq -1 ]; then
      # No ping since the app (re)started; only stale once the app has been up long enough.
      [ "$UPTIME" -lt "$STALE_AFTER" ] && continue
    elif [ "$SINCE" -lt "$STALE_AFTER" ]; then
      continue
    fi
    log "page not checking in (age=${AGE}s since_ping=${SINCE}); restarting chromium"
    kill "$PID"; sleep 5; kill -9 "$PID" 2>/dev/null
  done
  wait "$PID" 2>/dev/null
  sleep 3
done
