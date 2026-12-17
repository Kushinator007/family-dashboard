# Raspberry Pi benchmark and 24-hour soak test (plan)

_2026-12-16 · For Anton (who has the hardware) and Zach · Status: **plan only**. Nothing here has been run on the Pi.
It needs Anton's go-ahead and hands on the Pi._

## Why

Workstation numbers are not enough to decide on the Svelte frontend (decision I3). Earlier Windows measurements
compared an empty clock page with a full dashboard. Production now shows a full dashboard too, so this time the
comparison is **like for like**: the same household data and the same screen size, on the Pi 3B+ with the ROADOM
panel.

## Rules

- Run with the family's normal setup, without touching the live data. Use the benchmark database (B0), which is a
  copy, and restore the real one afterwards.
- Measure; don't tune during a run. If something is slow, record it and continue. Fixes come after, one at a time,
  each re-measured.
- Pass/fail limits are below. A failure means "find the bottleneck and fix it" (step 6), not "rewrite the
  frontend".

## B0. Setup (Pi, as anton)

1. Back up, then stop the app (Pi):
   `sudo /opt/family-dashboard/scripts/backup.sh && sudo systemctl stop family-dashboard`
2. Swap in a benchmark database built from the dev demo data (Mac).
   - Workstation: generate `.devdata/dashboard.db` with `python scripts/dev.py --reset-demo`, stop it, then copy it to the Pi:
     `scp .devdata/dashboard.db famdash:/tmp/bench.db`
   - Pi: `sudo install -o dashboard -g dashboard -m 600 /tmp/bench.db /var/lib/family-dashboard/dashboard.db`
3. Start the candidate. Two candidates, run one after the other on the same data:
   - **A, production:** today's `main` page `/display`.
   - **B, original display:** the I-1/I-3 integration branch serving the Svelte display at `/display`, built on the
     workstation. Until I-1 exists, B is the reference instance run on the Pi with the same demo content. Steps
     are in `docs/DEVELOPMENT.md` (Reference instance). Use its scene "Family dashboard" and the "Photo &
     household" layout, which are closest to production's page.
4. Restore afterwards (Pi): `sudo systemctl stop family-dashboard` and then restore the pre-benchmark backup
   (`docs/DEPLOYMENT.md`, Restore).

## B1-B17. What to measure

Sample every 10 s with the sampler below (B1-B8, B15), plus the scripted checks.

| # | Metric | How (Pi unless noted) | Limit for "pass" |
|---|---|---|---|
| B1 | Total and available RAM | `/proc/meminfo` MemTotal, MemAvailable | Available ≥ 150 MB at all times |
| B2 | Chromium process tree memory (PSS) | sum of `Pss` from `/proc/<pid>/smaps_rollup` for all `chromium` processes | B ≤ A + 60 MB |
| B3 | Backend memory (uvicorn PSS) | same, for the `uvicorn` process | ≤ 120 MB |
| B4 | JS heap | Chromium DevTools over SSH tunnel: `--remote-debugging-port=9222` (benchmark kiosk.env only), `Performance.getMetrics` JSHeapUsedSize every 5 min | No upward trend over 24 h (≤ +20 %) |
| B5 | CPU utilisation | `/proc/stat` total; `/proc/<pid>/stat` per process | Idle screen: Chromium ≤ 25 % of one core on average |
| B6 | CPU temperature, throttling | `vcgencmd measure_temp`, `vcgencmd get_throttled` | < 75 °C; throttled stays `0x0` |
| B7 | Swap | `/proc/meminfo` SwapTotal-SwapFree; `vmstat 10` si/so | No sustained swap-in (si = 0 most samples) |
| B8 | Storage writes | `/proc/diskstats` sectors written for mmcblk0 | ≤ 50 MB/hour while idle |
| B9 | Rendering responsiveness | DevTools `Performance.getMetrics` (TaskDuration delta) + a 10 s trace while idle and while changing scene | Long tasks > 200 ms: none while idle |
| B10 | Touch latency | Phone slow-motion video (240 fps) of a finger tapping a reminder tick; count frames from touch to tick | ≤ 150 ms median of 10 taps |
| B11 | Slideshow | Photo scene, 5 s interval, 30 min: frame drops from DevTools `Performance` (frames), memory trend | No visible stutter; memory flat |
| B12 | High-resolution uploads | Workstation: upload 30 × 12 MP JPEGs in one batch from a phone-sized browser (Playwright script) | Each processed ≤ 8 s; available RAM ≥ 100 MB; kiosk keeps updating |
| B13 | Multiple phones | Workstation: 4 browser contexts on `/app/` (B) or `/tasks` (A), each ticking an item every 10 s for 10 min | Change visible on the kiosk ≤ 2 s (B, SSE) / ≤ 30 s (A, polling) |
| B14 | Live sync | Tick on the kiosk → phone shows it; tick on a phone → kiosk shows it | Same limits as B13 |
| B15 | Dashboard rendering | Time from `/display` navigation to first full paint (DevTools `Page.loadEventFired`) | ≤ 5 s cold, ≤ 2 s warm |
| B16 | Memory growth, 24 h | B2-B4 over the soak | Chromium PSS growth ≤ 50 MB in 24 h (nightly 3 AM restart excluded) |
| B17 | Watchdog and recovery | (a) `kill -STOP` the renderer → watchdog restarts Chromium; (b) restart the app → page recovers; (c) 2 power cuts | (a) ≤ 2 min; (b) ≤ 1 min; (c) both recover ≤ 90 s, as in the M1 tests |

## Sampler (Pi)

Read-only; writes one CSV line every 10 seconds to `/tmp/bench-<label>.csv`. Paste it as a file once (Pi):
`nano /tmp/sample.sh`

```sh
#!/bin/sh
# usage: sh /tmp/sample.sh A   (or B). Ctrl+C to stop. Read-only.
L=${1:-A}; OUT=/tmp/bench-$L.csv
echo "t,mem_avail_mb,swap_used_mb,chromium_pss_mb,uvicorn_pss_mb,cpu_busy_pct,temp_c,throttled,mmc_write_mb" > $OUT
pss() { for p in $(pgrep -f "$1"); do awk '/^Pss:/{print $2}' /proc/$p/smaps_rollup 2>/dev/null; done | awk '{s+=$1} END{printf "%d", s/1024}'; }
read _ a b c d e f g h _ < /proc/stat; PT=$((a+b+c+d+e+f+g+h)); PI=$((d+e))
PW=$(awk '$3=="mmcblk0"{print $10}' /proc/diskstats)
while true; do
  sleep 10
  read _ a b c d e f g h _ < /proc/stat; T=$((a+b+c+d+e+f+g+h)); I=$((d+e))
  BUSY=$(( (100*((T-PT)-(I-PI)))/((T-PT)>0?(T-PT):1) )); PT=$T; PI=$I
  W=$(awk '$3=="mmcblk0"{print $10}' /proc/diskstats); WMB=$(( (W-PW)*512/1048576 ))
  MA=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo)
  SW=$(awk '/SwapTotal/{t=$2}/SwapFree/{f=$2}END{print int((t-f)/1024)}' /proc/meminfo)
  echo "$(date +%s),$MA,$SW,$(pss chromium),$(pss uvicorn),$BUSY,$(vcgencmd measure_temp | tr -dc 0-9.),$(vcgencmd get_throttled | cut -d= -f2),$WMB" >> $OUT
done
```

Start it detached (Pi): `nohup sh /tmp/sample.sh A >/dev/null 2>&1 &`; stop it (Pi): `pkill -f /tmp/sample.sh`;
copy the results to the Mac (Mac): `scp famdash:/tmp/bench-*.csv ~/FamilyDashboardBench/`

## Procedure

| Step | Duration | What |
|---|---|---|
| 1 | 10 min | Candidate A idle on the dashboard: B1-B9, B15 |
| 2 | 15 min | A: B10, B12-B14 (workload scripts from the workstation over Tailscale or the LAN) |
| 3 | 30 min | A: B11 (photos), then B17 (a), (b) |
| 4 | Same 55 min | Candidate B, same steps, same data |
| 5 | 24 h | **Soak** the better candidate, or B if both pass: sampler running; every 2 h one scripted phone change; the 3 AM nightly Chromium restart stays on; one power cut at hour 20 (B17 c) |
| 6 | as needed | If a limit fails: profile (DevTools trace, `py-spy dump` on uvicorn), fix the top bottleneck, re-run only that step. Known levers for B: fewer DOM nodes per dashboard (898 vs 230 measured on Windows), lower photo derivative size, slideshow decode off the main thread, longer SSE keep-alive, Chromium `--renderer-process-limit=1`, `--disk-cache-size`, cache on tmpfs |

## Report

One table per candidate with min, median and max for each metric, the 24 h plot of B2/B3/B4 and the pass/fail
column. Commit it as `docs/BENCHMARK-<date>.md` with the CSVs (no personal data: demo database only).
