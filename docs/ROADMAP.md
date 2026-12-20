# Roadmap

## Milestone 1: boots to a clock on the wall (in progress)
- [x] Flash Raspberry Pi OS 64-bit, hostname `famdash`
- [x] SSH key login from the Mac
- [x] Tailscale installed; remote SSH verified from a phone hotspot
- [x] Display runs native 1024x600 @ 60 Hz; power `throttled=0x0`
- [ ] Touch verified on the ROADOM monitor (temporary monitor had no working touch)
- [x] App service + Chromium kiosk autostart (`scripts/pi-setup-m1.sh`); boots to clock (2026-12-16)
- [x] Power-cut recovery: with `--disable-gpu`, all cuts recovered under 90 s (2026-12-16)
- [x] Crash recovery (Chromium and app), no LAN exposure, `throttled=0x0`
- [ ] Acceptance checks:
  1. Power-on to full-screen clock within 90 s, no desktop or dialogs
  2. Native 1024x600, no borders
  3. Touch accurate at corners and centre
  4. `vcgencmd get_throttled` = 0x0 after 30 min
  5. Pull power 5 times: always returns to the clock
  6. Kill Chromium or the app: back within 15 s
  7. RAM used < 70% after 24 h
  8. SSH over Tailscale from another network
  9. No app port reachable from the LAN

## Milestone 2: reminders from the phone (built, installing)
- [x] SQLite + migrations, accounts (CLI), sessions, CSRF, login throttling, audit log
- [x] Kiosk: reminders panel, tap to tick off, refreshes every 30 s
- [x] Phone pages: add (title, due date, for whom), edit, tick off, delete, done-this-week
- [x] HTTPS on the LAN via Caddy local CA (verified locally with Caddy 2.6.2)
- [x] 16 automated tests
- [x] Installed on the Pi; accounts created; tested from an iPhone
- [ ] Touch tick-off tested on the ROADOM

## Milestone 3: calendar (built, installing)
- [x] Local events: add, edit, delete from phones (all-day or timed, per person or everyone)
- [x] Google calendars read-only via secret iCal URLs, 15-min sync timer, keeps last good copy
- [x] Kiosk shows next events under the clock; phones show 14-day agenda
- [x] 23 automated tests
- [x] Installed on the Pi; local event checked on screen
- [ ] Google calendar URLs added (Anton: later)

## Milestone 4: hardening and move (built, installing)
- [x] Nightly backups on the Pi (14 days) + Mac pull job over Tailscale
- [x] `scripts/deploy.sh`: safe update with automatic rollback
- [x] `scripts/health.sh`: one-command health report
- [x] Nightly Chromium refresh; events without an end show for 1 hour
- [x] Moving checklist (`docs/MOVING.md`)
- [x] Installed on the Pi; backup and health report verified (2026-12-16)
- [x] Mac pull job set up and tested (2026-12-16)
- [ ] Moved to parents' home

## Milestone 5: recurring reminders (done 2026-12-16)
- [x] Repeats: every day, every weekday, every week, every month (keeps the day of month; clamps to short months)
- [x] Ticking off creates the next one; undo removes it. Missed ones skip ahead instead of piling up
- [x] One item per repeating reminder: once ticked it stays ticked (phone and screen) until its next day, then comes back unticked; marked ↻
- [x] Deleting a repeating reminder stops the series
- [x] 29 automated tests
- [x] Installed on the Pi and tested from an iPhone

## Milestone 6: photo wallpaper (done 2026-12-16)
- [x] Photos tab on phones: upload up to 30 at once, thumbnails, delete
- [x] Resize to the screen, fix rotation, strip location data, random file names
- [x] Screen cross-fades to the next photo every 5 minutes, with a shade so the clock stays readable
- [x] Per photo: "Show whole photo" (default, dark edges) or "Fill screen" (edges trimmed); phone previews match the screen
- [x] Photos included in the nightly backup (and the Mac pull)
- [x] 37 automated tests
- [x] Installed on the Pi and tested from an iPhone

## Milestone 7: night mode and weather (done 2026-12-16)
- [x] Settings tab on phones: night hours, town, °F/°C
- [x] Night mode: screen dims during set hours; a tap brightens it for a minute (and doesn't tick anything)
- [x] Weather under the date: now, high/low, rain chance when 30%+ (Open-Meteo, no account; every 30 min; hidden if older than 6 h)
- [x] 45 automated tests
- [x] Installed on the Pi; town set; night mode checked

## Milestone 8: admin status page (done 2026-12-16)
- [x] `http://famdash.<your-tailnet>.ts.net:8090/admin` (full Tailscale name; the short `famdash` often doesn't resolve in browsers) over Tailscale only (Caddy answers 403 to anything else), admin login required
- [x] Health at a glance, logs (app, kiosk, Chromium, calendar, weather, backup), recent activity
- [x] Restart screen browser / restart app buttons (no root needed)
- [x] 51 automated tests
- [x] Installed on the Pi; opened from the phone over Tailscale (v0.8.2 fixed a login loop)

## Milestone 9: timed reminders (built, installing)
- [x] Optional time on a reminder (phone add/edit); shown as 8:30 AM style
- [x] At that time the screen shows a big pop-up with Done / In 10 minutes, above night mode, with a soft chime (if the monitor has speakers)
- [x] Repeating reminders keep their time; Done ticks it everywhere
- [x] 61 automated tests
- [ ] Installed on the Pi; pop-up and chime checked

## Update 0.10: more control (built, installing)
- [x] Per reminder "Show on the screen": always / from its day / 1, 3 or 7 days before (automatic default keeps old behaviour)
- [x] "Important" reminders: highlighted, listed first
- [x] Phone: "Coming up, not on the screen yet" list
- [x] Screen: tap a reminder for its notes, date, time; Done / Close (closes itself after 45 s)
- [x] Settings: photo interval (1 min to daily), night darkness (a little dim / dim / nearly off)
- [x] Friendlier dates ("tomorrow", "Sat", "Dec 20")
- [x] 70 automated tests
- [ ] Installed on the Pi and tested

## Update 0.11: full-screen mode framework (built, installing)
- [x] Admin page → Screen mode (Anton and Zach only); screen switches within ~10 s
- [x] Shared base for modes: night dimming, reminder pop-ups, heartbeat, switching
- [x] Placeholders for Photos, Clock, Calendar, Notes, Health; specs in `docs/MODES.md`
- [x] 75 automated tests
- [ ] Installed; Zach made admin and given Tailscale access

## Design session: dock and phone Screen pages (branch `feature/family-dashboard-schedules`, not merged)
- [x] Dock along the bottom of every wall screen; tap switches mode; hide setting (default hidden in Theater)
- [x] New full-screen modes: Reminders, Messages
- [x] Phone landing page `/screen` + one page per mode with Start/Stop and options
- [x] Design decisions recorded in `docs/DESIGN.md`
- [ ] Anton's further layout and in-mode control choices
- [ ] Dock memory check and touch test on the Pi (ROADOM)

## Next: one mode per thread/PR, in this order (docs/MODES.md)
1. Clock mode  2. Photo mode + albums  3. Calendar mode  4. Notes mode  5. Health placeholders
## Development environment and FamilyFrame integration (branch `familyframe-dev`, not on the Pi)
- [x] Workstation launcher `scripts/dev.py`, touchscreen simulator, phone preview, gallery, simulated hardware
- [x] Browser tests (Playwright) and axe accessibility checks; baseline screenshots
- [x] Original FamilyFrame (pi-display-ui) inspected, tests re-run (84 + 5 pass); reference instance + studio
- [x] Branch synchronised with `main` up to 0.10 (2026-12-16); dev tools now wrap the production app without changing it
- [x] Integration plan for Anton: `docs/proposals/INTEGRATION-PLAN.md`; decisions in `docs/DECISIONS.md` (Proposed)
- [x] Studio: production states with demo data, every screen of the original, appearance controls, phone pages; demo reset (`dev.py --reset-demo`)
- [x] Proposed visual fixes V1-V5 (now V6) for the original (patch + before/after); responsive production display proposal; finding P-1 (800×480)
- [x] Pi benchmark/soak plan and security review written (`docs/proposals/PI-BENCHMARK.md`, `SECURITY-REVIEW.md`)
- [x] Staged FamilyFrame migrations 009-013 (additive, `integration/`, not applied) with a rehearsal on synthetic data:
      upgrade keeps every value, v0.10 still logs everyone in, backup/restore, failed and interrupted migration
- [x] `db.migrate()` atomic per migration; tests close SQLite connections explicitly (Windows workaround removed)
- [x] Security: real Caddy config checked on loopback (23 checks); S1 in the original proven and its fix staged;
      cookies isolated between the three local instances
- [x] Phone ↔ display workflow tests (reminders both ways, photo upload, login required, restart keeps data)
- [x] Studio: compare original and fixes side by side, clean window, screenshots; visual fix V6 (minimum label size);
      finding P-2 (kiosk shows 8 reminders, no "+N more")
- [x] Product model simplified (one shared appliance): Tailscale household access staged (A1, `integration/access/`),
      touchscreen Wi-Fi reuse planned (A2); studio simulates Wi-Fi, internet and Tailscale failures; V7 Wi-Fi panel fixes
- [x] Pre-hardware product work on the original + patch (`familyframe-product.patch`): phone preview of the frame
      (Home, Frame, live while editing), widget look and text size, weather and "on this day" widgets, holiday
      countdowns, V8 widget fixes, touchscreen Wi-Fi forget and saved reconnect, account pages hidden from family phones
- [x] Product browser tests (13: shared content, uploads, calendar, dashboards, schedules, offline, restart,
      backup/restore, Wi-Fi, access), workstation soak harness, reproducible frontend build; Linux CI staged (inactive)
- [x] Hardware-readiness checklist: `docs/HARDWARE-READINESS.md`
- [ ] Anton decides A1, A2 and I1-I6: checklist in `docs/proposals/FAMILYFRAME-REVIEW.md`
- [ ] First milestone after approval: A-1 Tailscale household access (small; works on v0.10)
- [ ] Pi benchmark and 24 h soak run, needs Anton's go-ahead and the Pi
- [ ] Then I-1a "schema only" (`INTEGRATION-PLAN.md` §6, §9)

## Later (Phases 3-4)
Notifications, PIR motion wake, voice, wearable (WHOOP/NOOP) research.

## Baseline measurements (2026-12-16, idle desktop)
RAM 904 Mi total, 620 Mi available; swap 903 Mi; disk 108 G free; 38.6 °C.
Power-cut test (2026-12-16): cut 1 recovered in 82 s; cut 2 left a white screen (Chromium never requested /display). Fixed with lock cleanup + heartbeat watchdog (v0.1.1); Re-test with v0.1.1: cut 1 = 83 s; cut 2 hung again and the watchdog recovered it at 230 s. v0.1.2 cuts the watchdog threshold to 75 s and logs Chromium output (`journalctl -t chromium`) to find the root cause. Crash recovery, LAN exposure and throttling checks passed.

Kiosk running (Chromium + app), just after boot: 526 Mi used of 904 Mi (58%), 378 Mi available, 103 Mi swap used. 24 h check pending.

**Baseline v0.16.0 (2026-12-20, `a28b38b`, read-only remote check by Zach; Jinja display, idle at the dashboard, 1 h 50 min after boot).**
Pi 3B+ Rev 1.4, Trixie arm64, kernel 6.18; ROADOM-type 1024×600 HDMI panel (DZX Z3) with USB touch (`yldzkj USB2IIC_CTP_CONTROL`), mapped in labwc.
RAM 490 Mi used of 904, 414-424 Mi available, 124 Mi zram swap used. Chromium 13 processes, 348 Mi PSS (766 Mi RSS, shared pages counted twice);
uvicorn 32 Mi PSS. CPU over 120 s: system 3.2 % of 4 cores, Chromium 7.2 % of one core, uvicorn 1.2 %. 46-49 °C. Disk 107 G free; data dir 680 K.
Response times on the Pi (10 requests, median): `/healthz` 8 ms, `/display` 25 ms (5.9 KB), static CSS 7 ms; from a LAN PC through Caddy HTTPS: 41 ms median.
Boot to graphical target 48 s (NetworkManager 16 s). DB schema version 14, `quick_check` ok; nightly backups present for the last 3 days.
Findings: `get_throttled=0x50000` and "Undervoltage detected" in the kernel log at boot (normalised 2 s later): check the Pi's power supply.
`rpcbind` listens on 0.0.0.0:111 (NFS helper, unused): candidate to disable. The household Tailscale site (A1) is not configured yet
(`/etc/family-dashboard/tailnet.env` absent, `/etc/caddy/sites/` empty) and the A2 polkit rule isn't installed. Google calendar URLs not set.

## FamilyFrame integration (approved 2026-12-17)
- [x] Anton approved A1, A2, I1-I7, D1-D4 (see DECISIONS.md)
- [ ] Zach merges `main` (v0.12.1) into `familyframe-dev`
- [x] Zach's branch merged into main; his migrations adopted as 010-014 (2026-12-17)
- [x] v0.14: A-1 Tailscale household access switched on (Anton: Tailscale steps in DEPLOYMENT.md); Linux CI active
- [ ] Pi benchmark + 24 h soak (needs the Pi)
- [ ] I-1a schema migrations 009-013 (rehearse on a backup copy first)
- [x] v0.13: Clock, Calendar, Photo (theater albums), Notes modes built in this app after FamilyFrame's screenshots; phone mode switch
- [x] v0.15: shared lists (phone Lists tab, tick on screen in Notes mode) and family messages (banner or full screen, over every screen)
- [ ] Custom dashboards: widgets, layouts, schedules (FamilyFrame scenes/schedules tables)
- [ ] Touchscreen Wi-Fi (A2)
- [ ] Health mode (placeholders)
- [ ] Swap in FamilyFrame's Svelte screens once `pi-display-ui` is shared (I2/I3)
