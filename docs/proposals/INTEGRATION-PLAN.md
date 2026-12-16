# FamilyFrame integration plan: one product from two codebases

_2026-12-16 · For Anton and Zach · Status: **proposal**. Nothing here changes `main` or the Pi until the decisions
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
| Accounts, sessions, CSRF | **Original's model, production's rules** | Roles, display sessions, pairing, session list; same scrypt parameters as production | Production: login throttling, Tailscale-only admin, the "kiosk = localhost" rule (no display token needed) |
| QR pairing, setup code | **Original** | Production has none | Gives parents a way in without the CLI |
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
| C10 | Migrations | `NNN_*.sql`, `PRAGMA user_version` = 8 on the Pi | `NNNN_*.sql`, also `user_version`; refuses to start if the version is newer | **Hard conflict**: the original would refuse the Pi's database. Use one runner (production's); the original's schema arrives as migrations 009+ (§4); the original's runner is not used |
| C11 | Table names | `users`, `sessions`, `events`, `photos`, `settings` | Same names, different columns | Table rebuilds with data copy in migrations 009-013 (§4) |
| C12 | Session cookie | `fd_session`; CSRF token in a form field | `ff_session` + `ff_display`; CSRF in the `X-CSRF-Token` header | One `sessions` table, cookie `fd_session` (no forced re-login). Both CSRF forms accepted on their own routes until the Jinja forms retire |
| C13 | Kiosk identity | Localhost without `X-Dashboard-Via` → kiosk, no login | Display token file → `display` session | Production's rule: `optional_principal()` returns a display principal for `is_local()` requests. The token file and `/dev/display-token` are not needed |
| C14 | Loopback trust | Treats Caddy-proxied requests as LAN | `client_is_loopback()` trusts any 127.0.0.1 client, including proxied phones (LAN switch, `X-Forwarded-Proto`) | **Security fix required (S1)**: every loopback check uses production's `is_local()`. Test: a request with `X-Dashboard-Via: lan` from 127.0.0.1 is never a kiosk or admin |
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

Migrations continue production's numbering. Each one runs in a transaction. Each is rehearsed on a **copy of the
latest Pi backup** (`scripts/backup.sh` output) before deploy. `deploy.sh` already backs up first and rolls the code
back if health fails. Restoring the pre-update backup undoes a migration.

| Migration | Change | Data rule |
|---|---|---|
| 009_users_sessions | Rebuild `users`: add `username` (= current `name`), `display_name` (= `name`), `disabled`; role `family` → `member`. Rebuild `sessions`: add `id`, `role`, `label`, `last_seen_at` | Password hashes converted from `scrypt$salt_hex$dk_hex` to the original's `scrypt$16384$8$1$salt_b64$dk_b64` (same parameters, so lossless; nobody re-enters a password). Existing sessions kept (`role` from the user) |
| 010_familyframe_tables | Create `pairing_codes`, `albums`, `calendars`, `event_categories`, `notes`, `lists`, `list_items`, `messages`, `scenes`, `schedules`, `overrides`, `system_log` exactly as in the original's `0001` | Seeded by the original's `seed.py` (built-in scenes, categories, schedules) on first start |
| 011_events | Rebuild `events` to the original's columns + `owner_user_id` (kept from production) + `deleted_at` | Each production event → calendar "Family" (local); `starts_at`/`ends_at` → `start_local`/`end_local` (all-day end made exclusive: +1 day); `tz` = the Pi's zone |
| 012_photos | Rebuild `photos` to the original's columns | The 1280×800 files are re-ingested by a one-off script through the original's pipeline (derivatives, sha256, dominant colour). `fit` "fill" → "crop", "fit" → "fit" |
| 013_settings | Add `updated_at` to `settings`; values become JSON | Production's keys (`night_*`, `weather_*`, `units`, `photo_minutes`, `night_dim`) are added to the original's settings schema; `photo_minutes` → `slideshow_seconds` |
| (kept) | `tasks`, `audit_log`, `calendar_cache`, `calendar_sync`, `weather_cache` | Unchanged; the original's calendar occurrences query also reads `calendar_cache` as a read-only calendar |

## 5. File-level plan

Paths: **O** = `pi-display-ui/backend/familyframe/`, **OF** = `pi-display-ui/frontend/`, **P** = this repo.
New backend code goes under `app/ff/` (the original's package, adapted), so production modules keep their paths.
Complexity: S < 1 day, M 1-3 days, L > 3 days (one person, with tests).

| # | Component | Original source | Target | Depends on | Adaptations | Concerns | Existing tests to keep | New integration tests | Approval | Size | Order |
|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 | DB access helpers | O `db.py` (`Database`, `iso`, `parse_iso`) | `app/ff/db.py` | n/a | Drop its migration runner; open `db.db_path()` | Two access layers on one file (WAL handles it) | via all suites | one runner, version 8 → 13 on a v8 copy | I1 | S | 1 |
| F2 | Unified schema | O `migrations/0001_initial.sql` | `app/migrations/009-013_*.sql` | F1 | §4 | Live family data | P all (77) | migrate a v8 fixture DB with sample rows; idempotence; hash conversion verifies old passwords | I1 | M | 1 |
| F3 | Config | O `config.py` | `app/ff/config.py` | F1 | Paths from `DASHBOARD_DB`'s folder; no host/port/helper | n/a | O `conftest.py` | n/a | I1 | S | 1 |
| F4 | App state and wiring | O `app_state.py`, `deps.py`, `events.py`, `main.py` (routers only) | `app/ff/state.py`, `app/ff/deps.py`, `app/ff/events.py`; 15 lines in `app/main.py` lifespan | F1-F3 | Display principal from `is_local()`; no LAN switch or hotspot middleware; no daily snapshot | Background loops in the single worker; memory on the Pi | O `test_program_sync` (12) | `/healthz` contract unchanged; heartbeat updates the watchdog ping; SSE through a Caddy-like proxy header | I1, I3 | M | 2 |
| F5 | Accounts, pairing, sessions | O `services/auth.py`, `routers/auth.py` | `app/ff/auth.py`, `app/ff/routers/auth.py` | F2, F4 | Cookie `fd_session`; keep production's throttle; admin APIs require `via_tailnet()` or a paired admin phone (I6) | Two login pages during transition | O `test_auth` (18 + params), P `test_app` login tests | LAN-header spoof tests (S1); CLI `app.manage` still works on the new schema | I1, I6 | M | 2 |
| F6 | Settings | O `services/settings.py` | `app/ff/settings.py`; `app/settings.py` delegates | F2 | Production keys added to `DEFAULTS` | Two callers during transition | P `test_settings_weather` (9) | Values survive 013 | I1 | S | 2 |
| F7 | Lists, notes, messages | O `routers/notes.py` | `app/ff/routers/notes.py` | F4, F5 | Audit writes to `audit_log` | n/a | via O suites | CSRF on every write | I1 | S | 3 |
| F8 | Calendar | O `services/calendar.py`, `routers/calendar.py` | `app/ff/calendar.py`, routes | F2, F4 | Occurrences include `calendar_cache` (iCal) read-only; event reminders feed the alert overlay | RRULE via python-dateutil (I5) | O `test_calendar` (10), P `test_calendar` (8) adapted to the new table | iCal events appear read-only; migrated events keep owner and times | I1, I5 | M | 3 |
| F9 | Photos | O `services/photos.py`, `routers/photos.py` | `app/ff/photos.py`, routes | F2, F4 | Upload limits match production (25 MB, 30 per batch); keep EXIF/GPS stripping | Pi CPU on large uploads (benchmark B6) | O `test_photos` (14), P `test_photos` (6) | Re-ingest script; old URLs 404 cleanly after the switch | I1 | M | 4 |
| F10 | Scenes, schedules, program, overrides | O `services/program.py`, `routers/display.py`, `services/seed.py` | `app/ff/program.py`, routes | F4, F6 | Night schedule uses production's night hours on first migration | n/a | O `test_program_sync` | Forced scene survives a schedule boundary | I1 | S | 3 |
| F11 | Reminders API for Svelte | n/a (production logic exists) | `app/ff/routers/reminders.py` over `app/tasks.py` | F4, F5 | JSON wrappers for create, edit, toggle, snooze, alerts; SSE "tasks" topic | Two UIs editing the same rows during transition | P `test_repeat`, `test_alerts`, `test_show_options` (23) | JSON and form routes give identical results | I1 | M | 3 |
| F12 | Weather API | n/a | `app/ff/routers/weather.py` over `app/weather.py` | F4 | n/a | n/a | P `test_settings_weather` | n/a | I1 | S | 3 |
| F13 | Display frontend | OF `src/display/**`, `src/lib/**` | `frontend/` (source) + built `frontend/dist` | F4-F12 | Add a reminders card and timed-alert pop-up with chime (port `alerts.js` behaviour); weather widget; keep the 30 s heartbeat. Apply [visual fixes](patches/familyframe-visual-fixes.patch) | Pi memory and CPU (I3 gate) | O e2e `sync.spec` (5) → Python Playwright | 1024×600 screenshots per scene; no half rows; watchdog contract in the browser | I2, I3 | L | 4 |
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
| **I-0 Pi benchmark** (no code changes on `main`) | [PI-BENCHMARK.md](PI-BENCHMARK.md) run on the Pi: production page vs the original's display with the same data | Anton runs it; I3 decided on the numbers |
| **I-1 One database** | F1-F6: migrations 009-013, original API mounted (no UI change yet), pairing. Jinja pages keep working on the new schema | All 77 + 84 tests pass; migration rehearsed on a backup copy; deploy + rollback drill |
| **I-2 New content** | F7, F8, F10-F12: lists, notes, messages, calendar model, program, JSON for reminders and weather | Same; data visible through the API from a phone |
| **I-3 Svelte display** | F13, F15, F17-F19: `/display/next`, then `/display` | 24 h soak green (benchmark) and Anton's sign-off; watchdog still restarts a hung page |
| **I-4 Phone app** | F9, F14: Svelte phone app at `/app/` with reminders and photos | Parents use it for a week alongside the old pages |
| **I-5 One UI** | F16: Jinja phone pages and htmx partials retired; `/` → `/app/` | Old URLs redirect; reference instance and fixes copy removed from `scripts/` |

### First milestone after approval: I-1 "One database"

1. Branch `ff/i1-one-database` from `main`.
2. Add `app/ff/{db,config,settings,state,deps,events,auth}.py` and `app/ff/routers/{auth,display}.py` from the pinned
   original, adapted per F1-F6.
3. Write migrations 009 (users and sessions), 010 (new tables) and 013 (settings). 011 and 012 wait for I-2 and I-4
   so events and photos move with the UIs that use them.
4. Tests:
   - bring `test_auth` and `test_program_sync`;
   - add a v8 fixture database with sample users, sessions, tasks and settings, and test migrating it;
   - add the S1 spoofing tests;
   - add a test that the watchdog contract is unchanged.
5. Rehearse on the Mac against a copy of the newest Pi backup, then deploy with `deploy.sh`:
   - log in on a phone with an existing password;
   - pair a second phone by QR from the kiosk;
   - check the kiosk shows the same reminders as before;
   - roll back once on purpose to prove the path.

## 7. From the side-by-side setup to one product

The reference instance (`scripts/reference.py`, port 8100), the fixes copy (8101), `app/dev/reference.py` and the
studio's "Original" sources are **temporary**. They keep running until I-3 so every screen can be compared. Then:

| Step | Remove | Replaced by |
|---|---|---|
| After I-1 | `/dev/display-token` use, the reference's own demo admin | Dev wrapper demo data seeds the unified schema (`app/dev/demo.py` grows lists, notes, scenes) |
| After I-3 | "Original + fixes" source, `prepare-fixes`, the patch file | The fixes live in `frontend/` |
| After I-5 | `scripts/reference.py`, `scripts/reference_serve.py`, `scripts/reference_shots.py`, `app/dev/reference.py`, `.reference/` | Studio shows only production and proposals; screenshots come from the dev wrapper |

## 8. Optional, later (not needed to start)

O1 HEIC uploads (pi-heif) · O2 brightness and screen power from the app · O3 Wi-Fi setup and hotspot · O4 restore
from a backup file in the admin page · O5 iPhone push notifications · O6 Tailscale for parents. See
[DECISIONS.md](../DECISIONS.md).
