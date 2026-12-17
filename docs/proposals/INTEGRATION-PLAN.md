# FamilyFrame integration plan: one product from two codebases

_2026-12-16, revised the same day after checking against both real schemas (§4) · For Anton and Zach · Status: **proposal**. Nothing here changes `main` or the Pi until the decisions
in [DECISIONS.md](../DECISIONS.md) (I1–I6) are approved._

Pinned sources:

- **Production:** `family-dashboard` `main` @ `df415a5` (v0.10.0). It runs on the Pi and has 77 tests.
- **Original:** `pi-display-ui` `familyframe` @ `0700ccc`. It has 84 backend tests and 5 browser tests and has never
  run on a Pi. `scripts/reference.py` pins this commit (`PINNED`).

## 1. What changed since the last review

The earlier review compared a clock page with a full product. That comparison no longer holds. `main` now has
ten milestones, all verified on the Pi:

- reminders with times, repeats, "show from", "important" and on-screen pop-ups with a chime;
- a local calendar plus a read-only Google iCal sync;
- a photo wallpaper uploaded from phones;
- weather and night mode;
- logins with CSRF and HTTPS for phones through Caddy;
- an admin status page over Tailscale;
- the kiosk watchdog, nightly backups pulled to the Mac, and deploy with automatic rollback.

The Pi also holds the family's own data. "Reuse the tested code" therefore now applies to **both** codebases:

- **The original** brings what production lacks: dashboards, layouts, widgets, schedules, themes, notes, lists,
  messages, albums, a richer calendar, QR pairing, live sync, the Svelte display and the phone app.
- **Production** brings what the original lacks: everything listed above that has been proven on the hardware.

## 2. Target

One FastAPI process (`app.main:app`, Anton's entry point and systemd unit), one SQLite database
(`/var/lib/family-dashboard/dashboard.db`, evolving from today's schema v8), one display page, one phone app, one
deploy script and one test suite.

```mermaid
flowchart LR
  subgraph Pi["Raspberry Pi 3B+ (desktop Trixie, unchanged)"]
    K["Chromium kiosk + watchdog (kiosk.sh, unchanged)"] -->|127.0.0.1:8000/display| APP
    CAD["Caddy :443 local CA · :8090 Tailscale admin (unchanged)"] -->|X-Dashboard-Via| APP
    APP["app.main (one uvicorn on 127.0.0.1:8000)\nproduction routes + original API routers + prebuilt Svelte (/app, /display)"] --> DB[(one SQLite DB)]
    T["systemd timers: calsync, weather, backup (unchanged)"] --> DB
  end
  PH["Parents' phones"] -->|https://famdash.local/app/| CAD
  AD["Anton"] -->|Tailscale: SSH, :8090/admin| Pi
```

### Which implementation owns each concept

The rule: keep the implementation that is more complete for that concept. Where production's is proven on the Pi
and the original has no equivalent, production's wins.

| Concept | Owner | Why | What the other side contributes |
|---|---|---|---|
| Process, entry point, systemd, kiosk, watchdog, Caddy, deploy, backup, health | **Production** | Verified on the Pi; approved | Original: `MemoryMax`/`OOMScoreAdjust` lines for the unit, Chromium low-memory flags (measure first) |
| Network model (127.0.0.1 + Caddy, `X-Dashboard-Via`, kiosk = localhost without the header) | **Production** | Approved; safer than the original's `0.0.0.0:80` | The original's `client_is_loopback` checks are rewritten to use it (§3, S1) |
| Accounts, sessions, CSRF | **Production** (revised by A1/I6) | Household phones get a session automatically over Tailscale; no individual logins | Production: sessions, CSRF, login throttling, Tailscale-only admin, the "kiosk = localhost" rule |
| QR pairing, setup code | **Not ported** (A1) | Tailscale membership replaces pairing | The original's code stays in its repository |
| Wi-Fi, hotspot, network status | **Original** (A2) | Hardware layer, network service, Wi-Fi panel, keyboard, offline badge | Production: no sudo; NetworkManager through polkit |
| Reminders (time, repeat, show-from, important, alerts, snooze, audit) | **Production** (`app/tasks.py`) | Richer than anything in the original; live data | A Svelte reminders card and pop-up for the display; reminder pages for the phone app |
| Lists (shopping, checklists), notes, messages | **Original** | Production has none | n/a |
| Calendar model (calendars, categories, RRULE, birthdays, event reminders) | **Original** | Superset of production's local events | Production: `calsync.py` iCal import (approved), shown as a read-only calendar |
| Photos (albums, derivatives, de-duplication, storage policy, captions) | **Original** | Superset of production's wallpaper | Production: the "fill/fit" per-photo choice maps onto the original's `fit` column |
| Weather | **Production** (`weather.py` + timer) | Original has none | A Svelte weather widget (new, small) |
| Night mode | **Original schedules** (night clock + brightness) | More general; already in its UI | Production: the dim-overlay level and tap-to-wake behaviour |
| Scenes, dashboards, layouts, widgets, schedules, overrides, themes | **Original** | Production has none | n/a |
| Live updates | **Original** (SSE `/api/events`) | Production polls (htmx every 20-120 s) | n/a |
| Admin status page | **Production** (Jinja, :8090 over Tailscale) | Verified; root-free | Original's system/health API feeds it later if wanted |
| Display UI | **Original Svelte**, prebuilt | Has every layout and widget | Gains reminders, alerts, weather and the watchdog ping (§5) |
| Phone UI | **Original Svelte PWA**, prebuilt | Has every page | Gains reminder editing (time, repeat, show-from, important) and settings for weather and night |
| Hardware: Wi-Fi, hotspot, root helper | **Deferred** | Remote network changes at the parents' home are risky | Only the simulated version runs (dev) |

## 3. Conflicts investigated

| # | Area | Production | Original | Resolution |
|---|---|---|---|---|
| C1 | Entry point | `app.main:app`, module-level app, `lifespan` runs `db.migrate()` | `create_app()` factory, `AppState` with background loops | Keep `app.main`. Build `AppState` in its lifespan, set `app.state.ff`, include the original's routers. `AppState.start()/stop()` join the lifespan |
| C2 | `/` | Kiosk → `/display`, phones → `/tasks` | → `/app/` | Kiosk → `/display`, phones → `/app/` once the phone app replaces the Jinja pages (I-4); until then unchanged |
| C3 | `/display` | Jinja page + `/display/*` htmx partials | Svelte `display.html` | Svelte page served at `/display` only after I-3 passes on the Pi. Before that it is at `/display/next` for side-by-side testing. Partials stay until the Jinja page is retired |
| C4 | `/static` | `app/static` (CSS, htmx, JS) | `dist/static` (icons) | Mount the original's at `/static/ff/` (Vite `base` setting or a copy step) |
| C5 | `/media/...` | `/media/photos/{name}`, `/media/thumbs/{name}` | `/media/{kind}/{name}` (kinds display, thumb, original) | Register production's two routes first until its photos are migrated (I-2), then retire them |
| C6 | Phone pages | `/login`, `/tasks`, `/calendar`, `/photos`, `/settings` (forms) | `/api/...` JSON + `/app/` | Both live during transition. Paths don't collide (`/api` prefix). Jinja pages retire in I-4 |
| C7 | Health | `/healthz` with `seconds_since_display_ping`, `screen_restarts` (the watchdog and `deploy.sh` depend on it) | `/api/health` | Keep `/healthz` exactly; `/api/health` may stay as an alias |
| C8 | Watchdog ping | Page POSTs `/api/v1/display/ping` every 30 s | Display POSTs `/api/display/heartbeat` every 30 s | The heartbeat handler also updates production's ping time (one line). A test asserts the watchdog contract |
| C9 | Database file | `DASHBOARD_DB` (one file) | `FF_DATA_DIR` (DB + media + secrets) | One file: production's. The original's config reads its paths from production's settings |
| C10 | Migrations | `NNN_*.sql`, `PRAGMA user_version` = 8 on the Pi | `NNNN_*.sql`, also `user_version`; refuses to start if the version is newer | **Hard conflict**: the original would refuse the Pi's database. Use one runner (production's, made atomic per file in `4aa686a`); the original's schema arrives as migrations 009+ (§4); the original's runner is not used |
| C11 | Table names | `users`, `sessions`, `events`, `photos`, `settings` | Same names, different columns | **Revised:** no rebuilds. Production tables keep their columns; the original's gain-only columns are added, and its SQL is adapted to production's column names (§4) |
| C12 | Session cookie | `fd_session`; CSRF token in a form field | `ff_session` + `ff_display`; CSRF in the `X-CSRF-Token` header | One `sessions` table, cookie `fd_session` (no forced re-login). Both CSRF forms accepted on their own routes until the Jinja forms retire |
| C13 | Kiosk identity | Localhost without `X-Dashboard-Via` → kiosk, no login | Display token file → `display` session | Production's rule: `optional_principal()` returns a display principal for `is_local()` requests. The token file and `/dev/display-token` are not needed |
| C14 | Loopback trust | Treats Caddy-proxied requests as LAN | `client_is_loopback()` trusts any 127.0.0.1 client, including proxied phones (LAN switch, `X-Forwarded-Proto`) | **Security fix required (S1), staged and proven:** `integration/trust.py` rebinds the original's two helpers at all 5 call sites to production's rules; `tests/integration/test_trust.py` reproduces the leak on the pinned original and shows it closed |
| C15 | Security headers | CSP `default-src 'self'`, `frame-ancestors 'none'`, `X-Frame-Options: DENY` | CSP adds `img-src blob:`, `font-src data:`, `object-src 'none'`, `base-uri 'self'`; `frame-ancestors 'self'`; `Permissions-Policy`; `Cache-Control: no-store` on `/api` | Union, keeping `frame-ancestors 'none'` and DENY. The dev wrapper (not production) relaxes framing |
| C16 | Listeners | 127.0.0.1:8000 only | `0.0.0.0:80` with `CAP_NET_BIND_SERVICE` | 127.0.0.1:8000 only; `FF_HOST`/`FF_PORT` unused |
| C17 | LAN access switch, hotspot captive portal | n/a | Middleware in `main.py` | Dropped for now (Caddy decides exposure). The hotspot comes back only with I-optional O3 |
| C18 | systemd permissions | `dashboard` user, `ProtectSystem=strict`, writes only `/var/lib/family-dashboard` | `ff-helper` via sudoers for power, brightness, Wi-Fi | No sudo. Brightness and screen power become optional O2 (a two-verb helper, or `wlr-randr` from the kiosk user) |
| C19 | Background work | systemd timers (calsync 15 min, weather 30 min, backup 03:30) | asyncio loops: program changes, event reminders, housekeeping, daily DB snapshot | Keep the timers. Keep the program and reminder loops. Drop the daily in-app snapshot (the nightly backup covers it) |
| C20 | Backup and restore | `scripts/backup.sh` (DB + photos + secrets + Caddy CA), Mac pull | In-app snapshot, download and restore | Keep production's. Add the original's restore-from-file as optional O4. Backups gain the original's media folders |
| C21 | Hardware abstraction | `app/hardware.py` (dev simulator, read-only on device) | `hardware/{base,mock,pi}.py` (writes through the helper) | Original's `mock.py` for dev; production's read-only reads for the admin page. `pi.py` waits for O2/O3 |
| C22 | Dev-only code | `app/dev` (wrapper, studio, demo data) | `/dev/simulator`, `/dev/display-token`, `/dev/mock/*` when `FF_ENV=dev` | Not ported. The dev wrapper replaces them; the original's mock events move into `app/dev` |
| C23 | Dependencies | fastapi, uvicorn, jinja2, python-multipart, icalendar, recurring-ical-events, pillow | + python-dateutil, segno (pydantic comes with fastapi); pi-heif optional | Adds two small pure-Python packages (I5) |
| C24 | Frontend build | None on the Pi | Vite build needs Node | Built on a workstation; `frontend/dist` committed or attached to a release; Node never on the Pi (I2) |

## 4. One database: schema unification

**Revised after checking both real schemas: additive only.** The first draft rebuilt `users`,
`sessions`, `events`, `photos` and `settings` into the original's shape. Checked against the actual
v0.10 schema and the original's code, that is unnecessary risk to live data:

- the original's SQL can be adapted to production's column names, for example `name` instead of
  `username`, `starts_at` instead of `start_local`, `notes` instead of `description`;
- role `family` maps to `member` in code;
- the settings key sets don't overlap, and each side reads only its own keys;
- password hashes use the same scrypt parameters, so the adapted code can call production's
  `hash_password`/`verify_password`.

The staged migrations therefore only **create tables** and **add columns**.

| Staged file (`integration/migrations/`) | Change | Existing data |
|---|---|---|
| 009_familyframe_tables | The original's 12 new tables, verbatim; calendar 1 "Family" (local) + one read-only `ics` calendar per `calendar_sync` row (the source key, never the URL) | untouched |
| 010_users_sessions | `users.disabled`; `sessions.role`, `label`, `last_seen_at` | untouched; hashes not rewritten; sessions stay valid |
| 011_events | 11 calendar columns (`calendar_id`, `rrule`, `kind`, `reminders`…); events join calendar 1 | values untouched (only `calendar_id` filled) |
| 012_photos | Album, caption, favourite, hash… columns; files on disk not touched | untouched |
| 013_settings | `settings.updated_at` | untouched |

**Verified (synthetic data):** `tests/integration/test_migrations.py` and `python -m integration.rehearsal` cover:

- clean install 001→013;
- upgrade from v0.10, with every pre-existing value, id, timestamp, hash and `next_id` link
  identical (row-by-row comparison);
- `integrity_check` and `foreign_key_check` clean;
- a second start changes nothing;
- a failed migration and a killed process (`os._exit` mid-file) leave the previous version, with
  nothing half-applied;
- backup, migrate, restore returns the exact previous state;
- **v0.10 itself on the migrated DB:** existing passwords and pre-migration sessions log in, the
  kiosk shows reminders and events, and photos are served. Rolling back the code needs no data
  restore.

Hash conversion is proven with each codebase's real verify function, in
`tests/integration/test_passwords.py`. The revised plan doesn't need it.

**Before I-1 ships:**

1. Run `python -m integration.rehearsal --backup <copy of the newest Pi backup>` on a workstation.
   It opens the file read-only and migrates a temp copy.
2. `deploy.sh` backs up and rolls back as today.

The live Pi is never migrated by these tools.
## 5. File-level plan

Paths: **O** = `pi-display-ui/backend/familyframe/`, **OF** = `pi-display-ui/frontend/`, **P** = this repo.
New backend code goes under `app/ff/` (the original's package, adapted), so production modules keep their paths.
Complexity: S < 1 day, M 1-3 days, L > 3 days (one person, with tests).

| # | Component | Original source | Target | Depends on | Adaptations | Concerns | Existing tests to keep | New integration tests | Approval | Size | Order |
|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 | DB access helpers | O `db.py` (`Database`, `iso`, `parse_iso`) | `app/ff/db.py` | n/a | Drop its migration runner; open `db.db_path()`; queries use production column names (§4) | Two access layers on one file (WAL handles it) | via all suites | one runner, version 8 → 13 on a v8 copy | I1 | S | 1 |
| F2 | Unified schema (**staged**: `integration/migrations/`, tested) | O `migrations/0001_initial.sql` | `app/migrations/009-013_*.sql` | F1 | §4, additive | Live family data | P all (77) | migrate a v8 fixture DB with sample rows; idempotence; hash conversion verifies old passwords | I1 | M | 1 |
| F3 | Config | O `config.py` | `app/ff/config.py` | F1 | Paths from `DASHBOARD_DB`'s folder; no host/port/helper | n/a | O `conftest.py` | n/a | I1 | S | 1 |
| F4 | App state and wiring | O `app_state.py`, `deps.py`, `events.py`, `main.py` (routers only) | `app/ff/state.py`, `app/ff/deps.py`, `app/ff/events.py`; 15 lines in `app/main.py` lifespan | F1-F3 | Display principal from `is_local()`; no LAN switch or hotspot middleware; no daily snapshot | Background loops in the single worker; memory on the Pi | O `test_program_sync` (12) | `/healthz` contract unchanged; heartbeat updates the watchdog ping; SSE through a Caddy-like proxy header | I1, I3 | M | 2 |
| F5 | Sessions for the original's API (revised: no pairing, no own login) | P `auth.py`; O `deps.py` principals | `app/ff/deps.py` | F2, F4 | Cookie `fd_session`; household session from A1; admin APIs require `via_tailnet()` and the admin login (I6) | One login (Anton's) left | O `test_auth` (18 + params), P `test_app` login tests | LAN-header spoof tests (S1); CLI `app.manage` still works on the new schema | I1, I6 | M | 2 |
| F6 | Settings | O `services/settings.py` | `app/ff/settings.py`; `app/settings.py` delegates | F2 | Production keys added to `DEFAULTS` | Two callers during transition | P `test_settings_weather` (9) | Values survive 013 | I1 | S | 2 |
| F7 | Lists, notes, messages | O `routers/notes.py` | `app/ff/routers/notes.py` | F4, F5 | Audit writes to `audit_log` | n/a | via O suites | CSRF on every write | I1 | S | 3 |
| F8 | Calendar | O `services/calendar.py`, `routers/calendar.py` | `app/ff/calendar.py`, routes | F2, F4 | Occurrences include `calendar_cache` (iCal) read-only; event reminders feed the alert overlay | RRULE via python-dateutil (I5) | O `test_calendar` (10), P `test_calendar` (8) adapted to the new table | iCal events appear read-only; migrated events keep owner and times | I1, I5 | M | 3 |
| F9 | Photos | O `services/photos.py`, `routers/photos.py` | `app/ff/photos.py`, routes | F2, F4 | Upload limits match production (25 MB, 30 per batch); keep EXIF/GPS stripping | Pi CPU on large uploads (benchmark B6) | O `test_photos` (14), P `test_photos` (6) | Re-ingest script; old URLs 404 cleanly after the switch | I1 | M | 4 |
| F10 | Scenes, schedules, program, overrides | O `services/program.py`, `routers/display.py`, `services/seed.py` | `app/ff/program.py`, routes | F4, F6 | Night schedule uses production's night hours on first migration | n/a | O `test_program_sync` | Forced scene survives a schedule boundary | I1 | S | 3 |
| F11 | Reminders API for Svelte | n/a (production logic exists) | `app/ff/routers/reminders.py` over `app/tasks.py` | F4, F5 | JSON wrappers for create, edit, toggle, snooze, alerts; SSE "tasks" topic | Two UIs editing the same rows during transition | P `test_repeat`, `test_alerts`, `test_show_options` (23) | JSON and form routes give identical results | I1 | M | 3 |
| F12 | Weather API | n/a | `app/ff/routers/weather.py` over `app/weather.py` | F4 | n/a | n/a | P `test_settings_weather` | n/a | I1 | S | 3 |
| F13 | Display frontend | OF `src/display/**`, `src/lib/**` | `frontend/` (source) + built `frontend/dist` | F4-F12 | Add a reminders card and timed-alert pop-up with chime (port `alerts.js` behaviour); weather widget; keep the 30 s heartbeat. Apply [visual fixes](patches/familyframe-product.patch) | Pi memory and CPU (I3 gate) | O e2e `sync.spec` (5) → Python Playwright | 1024×600 screenshots per scene; no half rows; watchdog contract in the browser | I2, I3 | L | 4 |
| F14 | Phone frontend | OF `src/app/**` | same build | F5-F12 | Reminder editor (time, repeat, show-from, important, assignee); weather and night settings; hide Wi-Fi pages until O3 | iPhone PWA over Caddy's local CA (service worker needs HTTPS: Caddy already provides it) | O e2e | Phone → frame round trip over HTTPS through Caddy (staging on the Pi) | I2 | L | 5 |
| F15 | Serving the build | O `main.py` (`page()`, manifest, sw.js, `/assets`) | `app/main.py` | F13 | `/static/ff/` for its icons (C4); `Cache-Control` as the original | n/a | n/a | Every built file served; CSP clean (axe + console) | I2 | S | 4 |
| F16 | Retire Jinja pages | n/a | remove `app/templates/{tasks,calendar,photos,settings,edit,event_edit,login}.html` and routes | F14 accepted by parents | n/a | Muscle memory: keep redirects from old paths | P `test_app` parts move to JSON-route tests | Old URLs redirect into `/app/#/...` | I4 | S | 6 |
| F17 | Systemd unit hardening | deployment `familyframe.service` | `deploy/systemd/family-dashboard.service` | n/a | Add `MemoryHigh=250M`, `MemoryMax=350M`, `OOMScoreAdjust=-200` (values from the benchmark) | Too low a cap kills uploads | n/a | Benchmark B11 | I3 | S | 4 |
| F18 | Chromium flags | deployment `kiosk/start-browser.sh` | `/etc/family-dashboard/kiosk.env` (`KIOSK_EXTRA_FLAGS`) | n/a | Only flags that the benchmark shows help | Must not regress the power-cut recovery tests | n/a | Power-cut test ×5 after any change | Anton | S | 4 |
| F19 | Backup coverage | n/a | `scripts/backup.sh` | F9 | Include `media/` (originals, derivatives) | Disk and Mac pull time | n/a | Restore drill on a spare SD card | I1 | S | 4 |
| F20 | Tests | O `backend/tests/*`, `frontend/e2e/*` | `tests/ff/`, `tests/e2e/` | each component | Fixtures use production's `fresh_db`; Node e2e rewritten in Python Playwright (one browser toolchain) | n/a | all | n/a | I1 | M | with each |
| F21 | Docs | O `docs/USER_GUIDE`, `ADMIN_GUIDE`, `DESIGN_SYSTEM`, `PERFORMANCE_BUDGET` | `docs/` | n/a | Desktop kiosk, Caddy, Tailscale admin | n/a | n/a | n/a | n/a | S | with each |
| n/a | Not ported now | O `services/network.py`, `hardware/pi.py`, `deployment/install.sh`, `ff-helper`, `ff-watchdog`, `update.sh`, Lite kiosk service, hotspot middleware | n/a | n/a | n/a | Production equivalents are verified (installer, deploy, watchdog) or the feature is deferred (O2, O3) | n/a | n/a | O2, O3 | n/a | n/a |

## 6. Milestones

Each milestone ends deployed on the Pi with a test the family would notice, and can be rolled back with `deploy.sh`.

| Milestone | Delivers | Gate |
|---|---|---|
| **A-1 Tailscale household access** (independent of I1-I5; works on v0.10) | `integration/access/` into `main`: Caddy site, `login_form` auto-entry, "Household" hidden from people lists, docs (`IPHONE_SETUP.md` → Tailscale) | Proxy check extended to the new site; from a parent's phone on mobile data: site opens, SSH and :8090 don't |
| **I-0 Pi benchmark** (no code changes on `main`) | [PI-BENCHMARK.md](PI-BENCHMARK.md) run on the Pi: production page vs the original's display with the same data | Anton runs it; I3 decided on the numbers |
| **I-1 One database** | F1-F6: migrations 009-013, original API mounted (no UI change yet); no pairing (I6 revised). Jinja pages keep working on the new schema | All 77 + 84 tests pass; migration rehearsed on a backup copy; deploy + rollback drill |
| **I-2 New content** | F7, F8, F10-F12: lists, notes, messages, calendar model, program, JSON for reminders and weather | Same; data visible through the API from a phone |
| **A-2 Network service** | The original's hardware layer and `services/network.py` under `app/ff/`, kiosk-only network routes, polkit rule in `scripts/pi-setup.sh` | On a spare SD card first: join, wrong password rolls back, router off and on, hotspot recovery |
| **I-3 Svelte display** | F13, F15, F17-F19: `/display/next`, then `/display` | 24 h soak green (benchmark) and Anton's sign-off; watchdog still restarts a hung page |
| **I-4 Phone app** | F9, F14: Svelte phone app at `/app/` with reminders and photos | Parents use it for a week alongside the old pages |
| **I-5 One UI** | F16: Jinja phone pages and htmx partials retired; `/` → `/app/` | Old URLs redirect; reference instance and fixes copy removed from `scripts/` |

### First milestone after approval: I-1 "One database"

Two PRs into `main`, each small enough to review in one sitting.

1. **I-1a, schema only.** Move `integration/migrations/009-013` into `app/migrations/` and
   `tests/integration/test_migrations.py` into `tests/`. Then:
   - run `python -m integration.rehearsal --backup <copy of the newest Pi backup>` on the Mac;
   - deploy with `deploy.sh`;
   - roll back once on purpose. v0.10 runs on the migrated DB (tested), so a code rollback needs no restore.

   Nothing visible changes.
2. **I-1b, shared state and live sync.** On branch `ff/i1-core` from `main`:
   - add `app/ff/{db,config,settings,state,deps,events}.py` from the pinned original, adapted per
     F1-F6: production column names, S1 rules from `integration/trust.py`, and production's sessions
     as the only login. Pairing, roles and the original's login routes are not ported (I6 revised);
   - bring `test_program_sync`, and keep the watchdog-contract and proxy checks.

   On the Pi: a household phone over Tailscale and the kiosk see the same reminders, live.
## 7. From the side-by-side setup to one product

The reference instance (`scripts/reference.py`, port 8100), the fixes copy (8101), `app/dev/reference.py` and the
studio's "Original" sources are **temporary**. They keep running until I-3 so every screen can be compared. Then:

| Step | Remove | Replaced by |
|---|---|---|
| After I-1 | `/dev/display-token` use, the reference's own demo admin | Dev wrapper demo data seeds the unified schema (`app/dev/demo.py` grows lists, notes, scenes) |
| After I-3 | "Original + fixes" source, `prepare-fixes`, the patch file | The fixes live in `frontend/` |
| After I-5 | `scripts/reference.py`, `scripts/reference_serve.py`, `scripts/reference_shots.py`, `app/dev/reference.py`, `.reference/` | Studio shows only production and proposals; screenshots come from the dev wrapper |

## 8. Optional, later (not needed to start)

O1 HEIC uploads (pi-heif) · O2 brightness and screen power from the app · O4 restore from a backup file in the
admin page · O5 iPhone push notifications. (O3 and O6 became A2 and A1.) See
[DECISIONS.md](../DECISIONS.md).

## 9. Where each piece of work stands (2026-12-16)

| Can proceed now, no approval needed (dev branch, tests only) | Needs Anton's approval | Needs the Pi | Optional, later |
|---|---|---|---|
| ✅ Staged migrations 009-013 + rehearsal + tests (`integration/`) | I1: move them into `app/migrations/` and port F1-F6 (milestone I-1) | Rehearsal on a copy of a real backup (Anton provides the file; still no Pi change) | O1-O8 |
| ✅ S1 fix staged and proven on the original (`integration/trust.py`) | I6 (revised): no accounts or pairing; sessions, admin password and live sync kept |
| ✅ A1 Tailscale household access staged (`integration/access/`, 12 tests incl. the Caddy site) | A1: Tailscale for the household (reverses an approved decision) | Tailnet setup by Anton (HTTPS certs, sharing, policy) | |
| ✅ Studio: Wi-Fi, internet and Tailscale failures; touchscreen Wi-Fi panel fixes (V7) | A2: touchscreen Wi-Fi, polkit instead of sudo | polkit + `nmcli` on Trixie, password hand-over, hotspot on the Pi 3B+ radio | | I-1 deploy + rollback drill | |
| ✅ Real-Caddy proxy check (`scripts/proxy_check.py`, 23 checks) | I5: `python-dateutil`, `segno` | Benchmark I-0 / 24 h soak ([PI-BENCHMARK.md](PI-BENCHMARK.md)) | |
| ✅ Production workflow browser tests (parity baseline) | I2: Svelte build in the repo | Touch latency, Chromium memory, temperature | |
| ✅ Visual fixes V1-V8 and product additions for the original (one patch, [VISUAL-REVIEW.md](VISUAL-REVIEW.md)): phone preview, widget looks and sizes, weather and "on this day" widgets, touchscreen Wi-Fi forget, household-only settings | I3: gate for the Svelte display | | |
| ✅ Product browser tests (13), workstation soak harness, reproducible frontend build (`integration/build_frontend.py`) | D4: CI service for Linux validation (`integration/ci/`, staged, not active); I7: CSP for the phone preview | | |
| ✅ Two small fixes to production code, for Anton to take or drop: atomic migrations (`4aa686a`), test connections closed (`8a8393e`) | I4: phone app replaces the Jinja pages | | |
| Next without approval: adapt the original's settings, notes/lists and program services to production column names **as staged code with tests** under `integration/`, run against a migrated fixture DB | | | |

Contracts the product copy now relies on, for the port:

- `GET /api/weather` returns production's `weather.current()` fields `{temp, code, high, low, rain, text}` plus
  `units`. The copy only has demo data. In the unified app it is a few lines over `app/weather.py` (F12).
- `GET /api/photos/memories` returns photos from earlier years within ±3 days. It reads only `photos.taken_at`.
- The phone preview loads `/display?preview` in an iframe, so the unified app's CSP needs `frame-ancestors 'self'`
  (as the original has; production has `'none'`, C15). Requests with a `?preview` Referer use the phone's session,
  never the kiosk's, so in the unified app the kiosk rule (`is_local()` without the Caddy header) stays as it is.
- `POST /api/network/forget` is allowed from the touchscreen as well as by the admin, the same rule as connect (A2).

Small, reviewable steps after approval, each its own PR into `main`, each deployable and revertible:

0. Tailscale household access (A1). Independent of everything below.
1. Migrations 009-013 alone. No code uses them yet, and v0.10 runs on the result (tested).
2. Shared state and live sync with the S1 rules (F5, no pairing).
3. Settings and program (F6, F10).
4. Lists, notes and messages (F7).
5. Calendar model (F8).
6. JSON for reminders and weather (F11, F12).
7. Network service and polkit rule (A2), tested on a spare SD card.
8. The Svelte display at `/display/next` (F13) with the Wi-Fi panel, then the I3 gate.
9. Phone app (F14) once the checklist below is complete.
10. Jinja pages retired (F16).

## 10. Feature-parity checklist (before the Svelte phone app replaces the Jinja pages, I4)

Every workflow production has today, its current test, and what the original offers. A row is done when the
Svelte app does it and the listed production test (or its JSON equivalent) passes against the new UI.

| Area | Production workflow today (route) | Covered by | Original today | Gap to close |
|---|---|---|---|---|
| Authentication | Log in by name + password (`/login`), throttled; log out; 1-year session; CLI accounts | `test_app` login/throttle/cookie tests; `proxy_check` | Username + password, pairing by QR, setup code, sessions list, password change | Revised (A1): household phones need no login over Tailscale; Anton's admin login and throttling stay; pairing not ported |
| Reminders: add | Title, notes, due date, due **time**, repeat (daily/weekdays/weekly/monthly), "show on screen" (always / from day / 1, 3, 7 days before), important, assignee (`POST /tasks`) | `test_app`, `test_repeat`, `test_alerts`, `test_show_options`; e2e `test_workflows` | Lists/notes only (no due time, repeat, show-from, important) | **Whole reminder editor** (F11 JSON + Svelte page) |
| Reminders: tick / undo / edit / delete | `/tasks/{id}/toggle`, `/edit`, `/delete`; ticking a repeating one creates the next; undo removes it | `test_repeat`, `test_show_options` | List items tick/delete | Repeat chain semantics via F11 |
| Reminders on the display | List (max 8, important first), tap for detail card, tick on screen, timed pop-up + chime, snooze, "coming up" | `test_alerts`, `test_show_options`, e2e `test_workflows` | Checklist widget, event reminders | Reminder card + alert pop-up + chime in Svelte (F13); fix P-2 (no "+N more") |
| Calendar | Add/edit/delete local events (day, start/end time, owner); Google events read-only; finished events hidden; no-end = 1 h | `test_calendar` (8) | Month/week/agenda, categories, RRULE, birthdays, reminders | iCal calendars as read-only (009 rows), owner→person mapping |
| Photos | Upload (multi, 25 MB, EXIF stripped), list, fill/fit per photo, delete; media needs login from LAN | `test_photos` (6); e2e `test_workflows` | Albums, favourites, captions, bulk, storage policy | `fit` mapping ('fill' = original 'crop'); upload limits |
| Weather | Town (geocoded), units, shown on display; keeps last reading | `test_settings_weather` | none | Settings fields + widget (F12) |
| Settings | Night mode on/off, start, end, dim level; photo interval; weather place; units | `test_settings_weather` | Appearance, slideshow, schedules (night = schedule) | Map night hours to the Night schedule; dim level; units |
| Admin | Status page over Tailscale: health, logs whitelist, restart screen, restart app, recent activity | `test_admin` (8) | System page (health, logs, power via helper) | Keep production's page (no change) |
| Backup controls | None in the UI: nightly `backup.sh` + Mac pull; restore by SSH | n/a (ops scripts) | Snapshot, download, restore in the app | Keep production's; in-app restore is O4 |
| Device health | `/healthz`, admin page readings, watchdog counters | `test_app`, `test_admin` | `/api/health`, system page | Keep `/healthz` contract (C7) |
| Display controls | Kiosk is fixed (one page); night overlay; tap to wake | e2e `test_display` | Scenes, overrides, schedules, brightness | Addition; must not override night/watchdog behaviour |
| Security | CSRF on every form, kiosk routes localhost-only, Tailscale-only admin | `test_app`, `test_admin`, `proxy_check` | CSRF header, roles | Both CSRF styles tested per route (S5); S1 fix |
