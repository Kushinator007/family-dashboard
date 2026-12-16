# Decisions

Only the **Approved** table is binding. Proposals live in a separate table until Anton approves,
rejects or amends them; an approved proposal moves to the Approved table with its date.

## Approved

Newest first.

| Date | Decision | Status | Why / alternatives rejected |
|---|---|---|---|
| 2026-12-16 | Per-reminder `show_from` (NULL = always, N = days before due) replaces "repeating ones hide until their day"; a ticked repeating reminder stays shown (ticked) until its next copy is due | Implemented (0.10, Anton asked) | One rule covers pinning, early warnings and repeats. Existing repeating reminders migrated to "from its day", so nothing changes until someone picks another option. |
| 2026-12-16 | Timed reminders alert on the screen only (pop-up + WebAudio chime; Chromium `--autoplay-policy=no-user-gesture-required`) | Implemented (M9) | Works without phones, accounts or Apple push. iPhone notifications remain a possible later step. |
| 2026-12-16 | Admin status page on Caddy port 8090, plain HTTP, Tailscale addresses only; admin role required | Implemented (M8, Anton chose this next) | Tailscale already encrypts traffic, so no second certificate to manage. Two locks: Caddy 403s non-Tailscale addresses and the app checks the admin login. Actions that need root (update, backup, reboot) stay on SSH. |
| 2026-12-16 | Weather from Open-Meteo (free, no API key), fetched by a 30-min systemd timer; town and settings stored in SQLite | Implemented (M7) | No account or secret to manage. Only the town's coordinates leave the house. The place is personal, so it lives in the database, not Git. |
| 2026-12-16 | Night mode dims with a black overlay in the page (not by turning HDMI off) | Implemented (M7) | Works on any monitor and keeps touch-to-wake simple. Turning the panel off with `wlr-randr` can be added later if the dimmed glow is still too bright. |
| 2026-12-16 | Wallpaper: photos re-encoded to 1280x800 JPEG with Pillow on upload; screen rotates every 5 min with a 2 s cross-fade | Implemented (M6) | Small files keep Chromium's memory low on 1 GB and re-encoding strips location data. iOS Safari converts HEIC to JPEG when uploading, so no HEIC library is needed. |
| 2026-12-16 | Recurring reminders: ticking one off creates the next as a new row (linked by `next_id`); kiosk shows it from its due day | Implemented (M5) | Keeps a simple history of each completion and makes undo easy. A repeat with no due date starts today. Missed occurrences skip to the next date after today. |
| 2026-12-16 | Updates via `scripts/deploy.sh`: backup, checkout a git commit, re-run setup, health check, automatic rollback to the previous commit | Approved (Anton, 2026-12-16) | Phase 0 proposed versioned release directories + a symlink. A git checkout in one directory gives the same rollback with less code and disk; the database lives outside the repo so it isn't affected. |
| 2026-12-16 | Nightly backups at 03:30 on the Pi (14 days), pulled daily by a Mac launchd job over Tailscale | Implemented (M4) | Implements approved D4. Pi copies readable by group adm so the pull needs no root. |
| 2026-12-16 | Kiosk restarts Chromium nightly at 3 AM | Implemented (M4) | Limits slow memory growth on a 1 GB Pi; invisible at that hour. |
| 2026-12-16 | Timed events with no end time show for 1 hour | Implemented | Otherwise they vanished from the screen the moment they started. |
| 2026-12-16 | Calendar: local events + read-only Google via `icalendar` and `recurring-ical-events`, synced every 15 min by a systemd timer | Implemented (M3) | Within approved D2. Two small pure-Python libraries handle iCal recurrence correctly; hand-rolled RRULE parsing rejected. |
| 2026-12-16 | Phones use HTTPS on the LAN via Caddy with its own local CA; each iPhone trusts the CA once | Approved (Anton chose over plain HTTP) | Encrypts LAN traffic and allows Secure cookies. Cost: one-time profile install per phone, and re-trust after an SD re-flash. Plain HTTP rejected. |
| 2026-12-16 | Accounts and passwords managed by CLI (`app.manage`); scrypt from the standard library | Implemented (M2) | No admin UI needed yet; avoids an extra crypto dependency. |
| 2026-12-16 | Phone pages use plain HTML forms; htmx only on the kiosk | Implemented (M2) | Works without JavaScript on any phone; simplest to maintain. |
| 2026-12-16 | Kiosk Chromium runs with `--disable-gpu` (set in `/etc/family-dashboard/kiosk.env`) | Approved after test | Pi 3 VC4 is GLES 2.0 only; Chromium's GPU process failed ES 3.0 contexts and the kiosk hung on some cold boots. With software rendering, 4-5 power cuts in a row all recovered under 90 s. Watchdog stays as a safety net. |
| 2026-12-16 | Persistent journald logs capped at 100 MB | Implemented | Debian default kept logs in RAM only, so a failed boot left no evidence. 100 MB cap limits SD wear. |
| 2026-12-16 | Kiosk page heartbeat + watchdog restarts Chromium | Implemented (M1 fix) | Power-cut test 2 left Chromium running but never loading the page (white screen). A heartbeat catches any cause, not just this one. |
| 2026-12-16 | Admin SSH uses OpenSSH keys over Tailscale; Tailscale SSH disabled | Approved (setup) | Tailscale SSH closed sessions under default policy; plain key auth already worked and is simpler. |
| 2026-12-15 | 64-bit Raspberry Pi OS (Trixie) desktop | Approved | Long-term support and library availability (voice/ML) outweigh small RAM cost. 32-bit considered. |
| 2026-12-16 | Accounts: `Mom`, `Dad`, `Zach` (family), `Anton` (admin) | Approved | Anton's list; Zach added as a family user. |
| 2026-12-15 | Users: two parents on iPhones (family role); Anton admin only | Approved | |
| 2026-12-15 | Parents use the home LAN; admin uses Tailscale | Approved | Least friction for parents; no Tailscale app on their phones. Tailscale-for-all and public tunnels rejected. |
| 2026-12-15 | Calendar: editable local calendar in the app + read-only display of 1-2 Google calendars via secret iCal URLs | Approved | Google Calendar API OAuth in Testing mode expires refresh tokens after 7 days; two-way sync not needed. |
| 2026-12-15 | Core stack: Chromium kiosk, FastAPI + Jinja + htmx, SQLite, systemd, Tailscale; no Docker | Approved | Flask equally viable; SPA + FullCalendar too heavy for 1 GB; Postgres and containers add cost without benefit. |
| 2026-12-15 | Off-device backups: admin Mac pulls nightly backups over Tailscale | Approved | Encrypted cloud bucket considered. |
| 2026-12-15 | Monitor powered by its own adapter, not from the Pi's USB | Approved | Pi 3B+ USB budget ~1.2 A; monitor adapter is 3 A; first boot failed under Pi power. |

## Proposed (awaiting Anton)

Full reasoning, options and evidence: [proposals/FAMILYFRAME-REVIEW.md](proposals/FAMILYFRAME-REVIEW.md).
"In use on `familyframe-dev`" means dev-only tooling already on the branch; nothing proposed here
runs on the Pi.

| ID | Proposal | Recommendation | Status |
|---|---|---|---|
| P1 | Dev-only module `app/dev` (simulator, studio, previews, simulated-hardware API) mounted only when `FAMILY_DASHBOARD_DEV=1`, plus `app/hardware.py` | Approve | Proposed 2026-12-15, in use on `familyframe-dev` |
| P2 | Workstation-only browser tests: Playwright + axe (`requirements-e2e.txt`) | Approve | Proposed 2026-12-15, in use on `familyframe-dev` |
| P3 | Dev-only reference instance of the original FamilyFrame (`scripts/reference.py`): git-ignored clone, run on 127.0.0.1:8100; needs Node on the workstation only, to build it | Approve | Proposed 2026-12-16, in use on `familyframe-dev` |
| P4 | Opt-in LAN mode for the **dev** server (`scripts/dev.py --lan`) to test on a real phone | Approve for Phase 1 | Proposed 2026-12-15, **not implemented** (conflicts with the CLAUDE.md dev-server rule until approved) |
| P5 | Product scope: adopt the FamilyFrame feature set as the target, delivered in the phased roadmap | Approve phased scope | Proposed 2026-12-16 |
| P6 | Reuse the original FamilyFrame backend (FastAPI + stdlib SQLite, already the approved stack) and its tests as the basis of this repo's app | Approve | Proposed 2026-12-16 |
| P7 | Frontend: ship the original's Svelte 5 frontend, prebuilt on a workstation (Node never on the Pi), instead of rewriting it in Jinja + htmx. **Amends the approved core stack** | Approve, gated on a Pi measurement (P7-gate) | Proposed 2026-12-16 |
| P8 | New runtime dependencies: Pillow, python-dateutil, segno; pi-heif optional | Approve | Proposed 2026-12-16 |
| P9 | Live updates over Server-Sent Events; auth with admin/member/display roles, scrypt sessions, CSRF tokens, on-screen setup code and QR pairing | Approve | Proposed 2026-12-16 |
| P10 | LAN listener for phones: bind `0.0.0.0:8000` (no extra capability), phones join by QR code; kiosk keeps using 127.0.0.1. **Changes the 127.0.0.1-only rule** | Approve option (b) | Proposed 2026-12-16 |
| P11 | Root helper for privileged actions, phased: reboot, restart kiosk, screen power, brightness, time zone first; Wi-Fi and setup hotspot only after Pi validation | Approve phase 1 verbs only | Proposed 2026-12-16 |
| P12 | Deployment: keep the verified desktop-Trixie kiosk and `git pull` updates; commit the built frontend until release/rollback (M4) replaces that with release archives | Approve | Proposed 2026-12-16 |
