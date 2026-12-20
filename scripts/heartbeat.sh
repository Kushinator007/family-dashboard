#!/bin/bash
# Health heartbeat for external monitoring (proposal M1, docs/DECISIONS.md). Run every 5 min by
# family-dashboard-heartbeat.timer. Does nothing until /etc/family-dashboard/healthchecks.env sets HC_DEVICE_URL.
#
# It pings only when the appliance is genuinely healthy: the app answers, the touchscreen page checked in recently,
# there is no under-voltage right now, and the disk isn't nearly full. If the Pi is off, offline or unhealthy, the
# pings stop and the monitoring service alerts after its grace period (set it to ~15 min there, so a router restart
# or a watchdog recovery doesn't notify anyone). After 3 unhealthy runs in a row (15 min) it reports "fail" with a
# short generic reason so the alert says what is wrong. No household data is ever sent.
set -uo pipefail
ENV="${HC_ENV:-/etc/family-dashboard/healthchecks.env}"
[ -r "$ENV" ] || exit 0
# shellcheck disable=SC1090
. "$ENV"
[ -n "${HC_DEVICE_URL:-}" ] || exit 0
STATE="${RUNTIME_DIRECTORY:-/tmp}/fails"

reasons=()
H=$(curl -fs -m 5 http://127.0.0.1:8000/healthz) || reasons+=("app not answering")
if [ -n "$H" ]; then
  PING=$(echo "$H" | python3 -c 'import json,sys; s=json.load(sys.stdin).get("seconds_since_display_ping"); print(-1 if s is None else s)' 2>/dev/null || echo -1)
  UP=$(echo "$H" | python3 -c 'import json,sys; print(json.load(sys.stdin).get("uptime_seconds",0))' 2>/dev/null || echo 0)
  if [ "$PING" -eq -1 ]; then
    [ "$UP" -gt 300 ] && reasons+=("screen has not checked in since the app started")
  elif [ "$PING" -gt 180 ]; then
    reasons+=("screen last checked in ${PING}s ago")
  fi
fi
T=$(vcgencmd get_throttled 2>/dev/null | cut -d= -f2)
[[ "$T" =~ ^0x[0-9a-fA-F]+$ ]] && (( T & 0x1 )) && reasons+=("under-voltage now")
DISK=$(df --output=pcent / | tail -1 | tr -dc 0-9)
[ "${DISK:-0}" -ge 95 ] && reasons+=("disk ${DISK}% full")

if [ "${#reasons[@]}" -eq 0 ]; then
  rm -f "$STATE"
  curl -fsS -m 10 --retry 3 -o /dev/null "$HC_DEVICE_URL" || true
  exit 0
fi
n=$(( $(cat "$STATE" 2>/dev/null || echo 0) + 1 )); echo "$n" > "$STATE"
msg=$(IFS='; '; echo "${reasons[*]}")
echo "unhealthy ($n): $msg"
[ "$n" -ge 3 ] && curl -fsS -m 10 --retry 3 -o /dev/null --data-raw "$msg" "$HC_DEVICE_URL/fail" || true
exit 0
