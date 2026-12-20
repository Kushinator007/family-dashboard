#!/bin/bash
# One-screen health report. Run ON THE PI, or from the Mac:  ssh famdash /opt/family-dashboard/scripts/health.sh
ok()  { printf '  \033[32m✓\033[0m %s\n' "$*"; }
bad() { printf '  \033[31m✗\033[0m %s\n' "$*"; }

echo "famdash  $(date '+%Y-%m-%d %H:%M %Z')  up $(uptime -p | sed 's/^up //')"
echo "Code: $(git -c safe.directory=/opt/family-dashboard -C /opt/family-dashboard describe --always --tags 2>/dev/null)"

for unit in family-dashboard caddy family-dashboard-calsync.timer family-dashboard-backup.timer family-dashboard-weather.timer tailscaled; do
  systemctl is-active --quiet "$unit" && ok "$unit running" || bad "$unit NOT running"
done

H=$(curl -fs -m 3 http://127.0.0.1:8000/healthz)
if [ -n "$H" ]; then
  ok "app $(echo "$H" | python3 -c 'import json,sys;d=json.load(sys.stdin);s=d["seconds_since_display_ping"];print("v"+d["version"]+", screen last checked in", "never" if s is None else f"{s}s ago")')"
else
  bad "app not answering"
fi

# vcgencmd needs the video group; fall back to passwordless sudo, else report "unknown" (never a false OK).
vc() { vcgencmd "$@" 2>/dev/null | grep -q '=' && vcgencmd "$@" 2>/dev/null || sudo -n vcgencmd "$@" 2>/dev/null; }
T=$(vc get_throttled | cut -d= -f2)
[[ "$T" =~ ^0x[0-9a-fA-F]+$ ]] || T=""
if [ -z "$T" ]; then bad "power state unknown"
elif (( T & 0xF )); then bad "UNDER-VOLTAGE or throttling NOW ($T): check the power supply and cable"
elif (( T & 0xF0000 )); then ok "power OK now; a dip was seen since boot ($T, $(journalctl -k -b -q --no-pager | grep -c 'Undervoltage detected') under-voltage events)"
else ok "power OK (throttled=0x0)"; fi
echo "  · temp $(awk '{printf "%.1f°C", $1/1000}' /sys/class/thermal/thermal_zone0/temp)"
free -m | awk '/Mem:/ {printf "  · memory %d/%d MB used (%d MB available)\n", $3, $2, $7}'
df -h / | awk 'NR==2 {printf "  · disk %s used of %s\n", $3, $2}'

LAST=$(ls -1t /var/backups/family-dashboard/dashboard-*.db 2>/dev/null | head -1)
[ -n "$LAST" ] && ok "last backup $(basename "$LAST")" || bad "no backups yet"
[ -r /var/backups/family-dashboard/LAST_SUCCESS ] && echo "  · backup finished $(cat /var/backups/family-dashboard/LAST_SUCCESS)"
SYNC=$(journalctl -u family-dashboard-calsync -n 20 --no-pager -o cat 2>/dev/null | grep -E 'ok|FAILED|nothing to sync' | tail -2)
[ -n "$SYNC" ] && echo "$SYNC" | sed 's/^/  · calendar: /'
echo "  · wifi: $(nmcli -t -f ACTIVE,SIGNAL dev wifi 2>/dev/null | awk -F: '$1=="yes"{print "connected, signal "$2"%"}' | head -1 || true)"
echo "  · tailscale: $(tailscale status --json 2>/dev/null | python3 -c 'import json,sys;print("online" if json.load(sys.stdin)["Self"]["Online"] else "OFFLINE")' 2>/dev/null || echo unknown)"
WX=$(journalctl -u family-dashboard-weather -n 5 --no-pager -o cat 2>/dev/null | grep '^weather:' | tail -1)
[ -n "$WX" ] && echo "  · $WX"
