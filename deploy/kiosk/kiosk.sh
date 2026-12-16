#!/bin/bash
# Launches Chromium full-screen on the dashboard and relaunches it if it exits.
# Started from the desktop user's labwc autostart (see docs/DEPLOYMENT.md).
URL="http://127.0.0.1:8000/display"
BROWSER="$(command -v chromium || command -v chromium-browser)"

# Wait (up to ~2 min) for the app to answer before opening the page.
for _ in $(seq 1 60); do
  curl -fs "http://127.0.0.1:8000/healthz" >/dev/null && break
  sleep 2
done

while true; do
  # Clear Chromium's "didn't shut down correctly" flags after power loss.
  PREFS="$HOME/.config/chromium/Default/Preferences"
  [ -f "$PREFS" ] && sed -i 's/"exited_cleanly":false/"exited_cleanly":true/; s/"exit_type":"Crashed"/"exit_type":"Normal"/' "$PREFS"

  "$BROWSER" --kiosk --noerrdialogs --disable-infobars --no-first-run \
    --disable-session-crashed-bubble --disable-features=Translate \
    --password-store=basic --ozone-platform=wayland \
    --check-for-update-interval=31536000 "$URL"
  sleep 3
done
