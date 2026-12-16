# Roadmap

## Milestone 1: boots to a clock on the wall (in progress)
- [x] Flash Raspberry Pi OS 64-bit, hostname `famdash`
- [x] SSH key login from the Mac
- [x] Tailscale installed; remote SSH verified from a phone hotspot
- [x] Display runs native 1024x600 @ 60 Hz; power `throttled=0x0`
- [ ] Touch verified on the ROADOM monitor (temporary monitor had no working touch)
- [x] App service + Chromium kiosk autostart (`scripts/pi-setup-m1.sh`); boots to clock (2026-12-16)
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

## Development environment (branch `familyframe-dev`, 2026-12-15)
- [x] Workstation launcher `scripts/dev.py`, touchscreen simulator, phone preview, gallery, simulated hardware
- [x] Browser tests (Playwright) and axe accessibility checks; baseline screenshots
- [x] Baseline assessment: `docs/BASELINE.md`
- [x] Branch pushed to GitHub for review (2026-12-16)
- [x] Original FamilyFrame (pi-display-ui) inspected, tests re-run (84 + 5 pass); reference instance + studio (2026-12-16)
- [x] Review for Anton: `docs/proposals/FAMILYFRAME-REVIEW.md`, code reuse, visual review
- [ ] Anton to decide P1-P12 in `docs/DECISIONS.md`. A **proposed phased roadmap** that would replace M2-M4 is in
  the review (§7); this file stays the approved plan until then
- [ ] P7-gate: 24 h measurement of the reference display on the Pi (needs Anton's go-ahead)
- [ ] Demo data and reset: comes with the original's demo generator in Phase 1

## Milestone 2: reminders from the phone
Tasks with SQLite persistence, mobile pages, parent login on LAN, CSRF.

## Milestone 3: calendar
Local editable calendar + read-only Google iCal sync.

## Milestone 4: hardening and move
Release/rollback scheme, backups, health page, switch Wi-Fi and time zone, move to parents' home.

## Later (Phases 3-4)
Recurring reminders, notifications, PIR motion wake, voice, wearable (WHOOP/NOOP) research.

## Baseline measurements (2026-12-16, idle desktop)
RAM 904 Mi total, 620 Mi available; swap 903 Mi; disk 108 G free; 38.6 °C.
Kiosk running (Chromium + app), just after boot: 526 Mi used of 904 Mi (58%), 378 Mi available, 103 Mi swap used. 24 h check pending.
