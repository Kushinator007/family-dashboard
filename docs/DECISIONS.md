# Decisions

Only the **Approved** table is binding. Who approves is in [GOVERNANCE.md](GOVERNANCE.md): Zach for the famdash
Pi (`famdash-live`), Anton for `main`. Each row names who actually approved it. Proposals live in a separate
table until approved, rejected or amended; an approved proposal moves to the Approved table with its date.

## Approved

Newest first.

| Date | Decision | Status | Why / alternatives rejected |
|---|---|---|---|
| 2026-12-20 | **A3 hybrid household access** (details in the Access table below): Tailscale phones signed in automatically as Household (A1, unchanged); home-Wi-Fi phones unlock the same Household person with one household password; revocable sessions; admin stays Tailscale + personal password; touchscreen no login. Revises the home-Wi-Fi part of A1/I6 | Approved (Zach, device owner, 2026-12-20); deployed from `famdash-live`. Not reviewed by Anton | Parents and visitors without Tailscale need a way in without personal accounts; Tailscale-only locks them out, no LAN login would let anyone on the Wi-Fi change things. |
| 2026-12-20 | Governance: Zach (device owner) approves changes and deployments for the famdash Pi; `famdash-live` is the deployment branch; `main` keeps Anton's PR review | Decided by Zach, 2026-12-20 | See GOVERNANCE.md. |
| 2026-12-17 | Build Clock, Calendar, Photo (theater) and Notes modes in the Jinja app now, after Zach's FamilyFrame screenshots; albums stored as settings (`album_background`, `album_theater`, max 5); notes in migration 009; any phone switches modes (Settings → Screen) | Approved (Anton: "do that") | `pi-display-ui` source isn't in the repo or reachable, so the Svelte screens can't be built yet. Zach's staged migrations 009-013 must be renumbered to start at 010. |
| 2026-12-17 | **FamilyFrame integration approved in full** (Zach's checklist, `familyframe-dev`: `docs/proposals/FAMILYFRAME-REVIEW.md`): A1 household access through Tailscale with automatic shared "Household" session (**reverses** 2026-12-15 "parents use the home LAN"; LAN site + CA stay as fallback); A2 touchscreen Wi-Fi via NetworkManager + polkit, no sudo; I1 one backend/one DB, additive migrations 009-013; I2 Svelte display and phone app built on a workstation, built files committed (**amends** "no SPA, no build step"); I3 Svelte display only after Pi benchmark + 24 h soak; I4 Svelte phone app replaces Jinja pages only after parity + a week of use; I5 `python-dateutil`, `segno`; I6 no individual accounts (sessions, CSRF, admin password, people list kept); I7 CSP `frame-ancestors 'self'`; D1-D3 dev tooling; D4 Linux CI | Approved (Anton: "approve all suggestions") | Reuse FamilyFrame's tested UI instead of rebuilding. Full-screen modes are **paused** in the Jinja app: FamilyFrame already has clock, photos/albums, month calendar, notes. Anton (2026-12-17): any household phone may control the screen and switch modes; admin (status page, restarts) stays Anton and Zach only. Anton's 2026-12-17 mode answers (theme, person colours, two albums, 30-min return, calendar without reminders) apply to the FamilyFrame modes too. |
| 2026-12-17 | Theme black and white with red accents everywhere; person colors purple/orange/green/blue; full-screen modes return to the dashboard after 30 min; calendar mode without reminders; two photo albums (background, theater) | Approved (Anton) | Anton's answers to the mode questions. |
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

## FamilyFrame proposals (all approved by Anton 2026-12-17, see Approved table)

Full reasoning, options and evidence: [proposals/FAMILYFRAME-REVIEW.md](proposals/FAMILYFRAME-REVIEW.md).
"In use on `familyframe-dev`" means dev-only tooling already on the branch; nothing proposed here
runs on the Pi.

Integration plan: [proposals/INTEGRATION-PLAN.md](proposals/INTEGRATION-PLAN.md). Pins: `main` @ `df415a5`,
original `pi-display-ui` @ `0700ccc`.

**Product model (Zach, 2026-12-16):** FamilyFrame is one shared household appliance: one screen, one
backend, one database, one shared website, the same content for everyone. Phones reach it through
Tailscale from anywhere; Wi-Fi is set up on the touchscreen. Checklist and reasoning:
[proposals/FAMILYFRAME-REVIEW.md](proposals/FAMILYFRAME-REVIEW.md).

**Essential (needed to start integration)**

| ID | Proposal | Recommendation | Status |
|---|---|---|---|
| A1 | Household access through Tailscale: a second Caddy site `https://famdash.<tailnet>.ts.net` (certificate from tailscaled, Tailscale addresses only, `X-Dashboard-Via: tailnet`). A phone arriving that way is signed in automatically as the shared non-login "Household" person (normal session, CSRF and Secure cookie kept). Parents get the machine shared to their own Tailscale accounts; the tailnet policy allows them port 443 only. `/admin`, SSH and root actions stay Anton's. **Reverses the approved 2026-12-15 "Parents use the home LAN; Tailscale-for-all rejected"**; the LAN site and its CA stay as a fallback until A1 has run for a while, then retiring them is a separate decision. Staged and tested in `integration/access/` | Approve | **Approved 2026-12-17** |
| A2 | Wi-Fi on the touchscreen: reuse the original's hardware layer, network service (status, scan, connect with rollback, saved networks, automatic retry) and Wi-Fi panel with on-screen keyboard. Changes allowed from the kiosk (`is_local()`) and Anton only; phones see status. **No sudo and no root helper:** the app (user `dashboard`, `NoNewPrivileges` kept) talks to NetworkManager, allowed by a polkit rule for that one user; Wi-Fi passwords never on a command line. The setup hotspot stays off by default (recovery only) | Approve | **Approved 2026-12-17** |
| I1 | One backend and one database: `app.main` hosts the original FamilyFrame's API modules (adapted under `app/ff/` to production's column names); the live DB moves forward with **additive** migrations 009-013 (new tables + added columns only; no existing value, id or password hash changes; v0.10 still runs on the result). Staged and tested in `integration/` | Approve | **Approved 2026-12-17** |
| I2 | Frontend: the original's Svelte display and phone app, built on a workstation, built files committed or released; no Node on the Pi. **Amends the core stack and CLAUDE.md's "no SPA, no build step"** | Approve | **Approved 2026-12-17** |
| I3 | Gate: the Svelte display replaces `/display` only after the Pi benchmark (like for like) and a 24 h soak pass; unit memory limits set from the results | Approve | **Approved 2026-12-17** |
| I4 | The Svelte phone app replaces the Jinja form pages once it has reminder parity and the parents used both for a week. **Amends "phone pages use plain HTML forms"** | Approve | **Approved 2026-12-17** |
| I5 | New runtime dependencies: `python-dateutil`, `segno` (pure Python; Pillow already approved) | Approve | **Approved 2026-12-17** |
| I6 | **Revised for A1:** no individual accounts, registration, QR pairing, FamilyFrame login screens, account management or extra roles. Kept: production's sessions and CSRF, the admin password for Anton, the people list (names and colours for "for whom"), and the original's live sync (SSE). The S1 fix still applies to any ported code | Approve | **Approved 2026-12-17** |
| I7 | With I2/I3: CSP `frame-ancestors 'self'` instead of `'none'`, so the phone app can show the live preview of the frame (`/display?preview`, same origin only; read-only, uses the phone's session) | Approve | **Approved 2026-12-17** |

**Dev tooling (branch only, no effect on the Pi)**

| ID | Proposal | Recommendation | Status |
|---|---|---|---|
| D1 | Dev wrapper `app.dev.server` (studio, simulator, demo data, review states) around the unchanged production app, plus `app/hardware.py`; production never imports it (tested) | Approve | **Approved 2026-12-17** |
| D2 | Workstation-only browser tests: Playwright + axe (`requirements-e2e.txt`) | Approve | **Approved 2026-12-17** |
| D3 | Reference instance of the original (127.0.0.1:8100) and a copy with the proposed fixes and product additions (8101, own backend copy); git-ignored, pinned; Node on the workstation only; removed after integration | Approve | **Approved 2026-12-17** |
| D4 | Optional CI: GitHub Actions on Debian Trixie, x86-64 and arm64 (tests, migration rehearsal, `systemd-analyze verify`, `caddy validate`, shellcheck). Staged at `integration/ci/linux-validation.yml`, inactive until approved | Anton's call | **Approved 2026-12-17** |

## Maintenance proposals (2026-12-20, awaiting Zach's decision)

| ID | Proposal | Recommendation | Status |
|---|---|---|---|
| M1 | **External monitoring with Healthchecks.io** (free hosted dead-man's switch). Two checks: *device* (the Pi's `scripts/heartbeat.sh` pings every 5 min only when the app answers, the screen checked in within 3 min, no under-voltage now and disk < 95 %; grace 15 min, so router restarts and watchdog recoveries don't notify) and *backup* (`backup.sh` pings after a complete run; period 1 day, grace 3 h). Alerts by e-mail to Anton and Zach. Sends no household data: only the ping, and after 15 min unhealthy a short generic reason ("screen last checked in 400s ago"). Ping URLs live in `/etc/family-dashboard/healthchecks.env` (root:dashboard 640), never in Git. Code is in place and inert until that file exists. Alternatives: Uptime Kuma (needs another always-on server), Tailscale's own device status (no alerts) | Approve | Proposed |
| M2 | **Encrypted off-device backups.** Daily `offsite-DATE.tar.gpg` (database, config, photos, system identity) encrypted to the admins' GnuPG public keys; the Pi holds no private key. Pulled by any admin computer (`scripts/pull-backups.sh`, catches up after days off, keeps 90 days). Long-term: an encrypted copy in a cloud folder the admin already has (the bundles are safe to store anywhere), synced from the admin computer, so no extra server is needed for FamilyFrame to run. Plain config archives never leave the Pi | Approve | Implemented on `ff-hardware`, needs admin keys |

## Access (A3 approved by Zach 2026-12-20, see Approved table)

| ID | Proposal | Recommendation | Status |
|---|---|---|---|
| A3 | **Hybrid household access.** Revises the home-Wi-Fi part of A1/I6. *Tailscale:* unchanged, phones on the household site (`https://famdash.<tailnet>.ts.net`) are signed in automatically as the shared Household person. *Home Wi-Fi without Tailscale:* `https://famdash.local` asks for **one household password** (min 10 characters, scrypt hash on the disabled Household person) and gives the same Household session: same content, same CSRF, one year, revocable. Throttled per phone address (5 per 15 min, keyed on the connection address Caddy reports, never on a header) and for all phones together (30 per 15 min). *Revocation:* "Sign out every household phone" on `/admin`, or `python -m app.manage household-sign-out-all`; changing the password (`household-password`) also signs every household phone out. *Admin:* unchanged, `:8090` over Tailscale with a personal admin password; a household session can never open `/admin`. *Touchscreen:* unchanged, no login, loopback without Caddy's marker only. The household password grants nothing outside the app (no SSH, no OS account). Until a household password is set, the home-Wi-Fi site keeps today's per-person form, so this is inert until switched on. Also: `100.115.92.0/23` is no longer treated as a Tailscale address (Tailscale's firewall admits that range from other interfaces); name login refuses disabled people. No new dependency, service or table. Alternatives: personal accounts for everyone (today, more to manage); no LAN login (unsafe, anyone on the Wi-Fi could change things); Tailscale only (guests and parents without the app are locked out) | Approve | **Approved (Zach, 2026-12-20)**, deployed |

**One address for home and away?** Not without extra moving parts. `famdash.local` is found by mDNS, which
does not cross Tailscale, and its certificate comes from the Pi's own CA. `famdash.<tailnet>.ts.net` has a
real certificate but resolves only while the phone's Tailscale is on. Two ways to get a single address: (a)
a local DNS entry on the router pointing the ts.net name at the Pi's LAN address plus a home-Wi-Fi branch on
the household site (works only if the router supports local DNS records; most ISP gateways don't); (b) an own
domain with split DNS and a DNS-01 certificate (new account, cost and moving parts). Recommendation: parents
use the ts.net address with Tailscale's VPN On Demand, which works at home too (Tailscale connects directly
over the home Wi-Fi). `famdash.local` with the household password is the no-Tailscale entry for visitors, or
when Tailscale is off. Both lead to the same Household person and the same content; they are separate
home-screen icons.

**Optional, later:** O1 HEIC uploads · O2 brightness and screen power (no sudo) · O4 restore from file in the
admin page · O5 iPhone notifications · O7 "FamilyFrame" name in the UI · O8 visual direction. (O3 → A2,
O6 → A1.) Details in the review.

**Superseded (2026-12-16):** P1-P3 → D1-D3; P5, P6, P9 → I1, I6; P7 → I2, I3; P8 → I5 (Pillow approved for M6);
P11 → O2, O3; P12 → covered by the approved `deploy.sh`. **Withdrawn:** P4 (dev server on the LAN) and P10
(`0.0.0.0:8000`); Caddy already gives phones HTTPS access.
