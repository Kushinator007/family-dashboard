# Code reuse assessment: pi-display-ui → family-dashboard

_2026-12-16. Source: pi-display-ui, branch `familyframe` at `0700ccc` (read-only; never modified).
Verdicts assume P6 and P7 (see [FAMILYFRAME-REVIEW.md](FAMILYFRAME-REVIEW.md)); where P7 is rejected, the
frontend rows become "rewrite"._

**Default: reuse.** Code is rewritten only for a concrete reason, which is given in the row.

Verdicts: **Transfer** = copy with only path/name changes, tests included · **Adapt** = keep the logic, change it to
fit this repo's approved decisions · **Keep ours** = this repo's version is verified on the Pi or fits better ·
**Defer** = transfer in a later phase · **New** = exists in neither.

## Backend (`backend/familyframe/`, ~5,000 lines; 84 tests)

| Component | Files | Verdict | Adaptation / reason | Tests to bring | Phase |
|---|---|---|---|---|---|
| SQL schema + migration runner | `db.py`, `migrations/0001_initial.sql` | Transfer | Data path → `/var/lib/family-dashboard` | via all suites | 1 |
| Config | `config.py` | Adapt | Our paths and service names; one dev flag (`FAMILY_DASHBOARD_DEV` ↔ `FF_ENV`); default host/port per P10 | `conftest.py` | 1 |
| App assembly | `main.py`, `app_state.py`, `deps.py` | Adapt | Merge with our `app/main.py`: keep `/display`, keep `/healthz` (the kiosk launcher polls it) beside `/api/health`; mount `app/dev` in dev; start the network watchdog only from Phase 6 | `test_program_sync.py` (parts) | 1 |
| Auth, sessions, CSRF, setup code, pairing, users | `services/auth.py`, `routers/auth.py` | Transfer | Role mapping: parents → `member`, Anton → `admin`; display token path under our data dir | `test_auth.py` (18 tests, more when parametrised) | 1 |
| Settings | `services/settings.py` | Transfer | n/a | via suites | 1 |
| Live sync (SSE) | `events.py`, `/api/events` in `routers/display.py` | Transfer | n/a | `test_program_sync.py` | 1 |
| Notes, lists, messages | `routers/notes.py` | Transfer | n/a | via suites | 1 |
| Calendar + recurrence, birthdays, reminders | `services/calendar.py`, `routers/calendar.py` | Transfer | n/a | `test_calendar.py` | 2 |
| Google iCal read-only import | n/a | **New** | Approved here, missing there; schema already has `source`/`source_ref`/`sync_state` | new | 2 |
| Photos: upload, validation, derivatives, albums, storage policy | `services/photos.py`, `routers/photos.py` | Transfer | Needs Pillow (P8) | `test_photos.py` | 3 |
| Display program: scenes, dashboards, overrides, schedules, rotation | `services/program.py`, `routers/display.py` | Transfer | n/a | `test_program_sync.py` | 4 |
| Demo content (generated landscapes, events, notes, lists) | `demo.py`, `services/seed.py` | Transfer | Dev only; fills the "demo data + reset" gap from the baseline | n/a | 1 |
| System, health, power, brightness | `routers/system.py` | Adapt | Only phase-1 helper verbs (P11) | `test_persistence_backup_network.py` (parts) | 5 |
| Backups, verified restore, daily snapshot | `services/backup.py` | Transfer | Add the approved "Mac pulls over Tailscale" job | `test_persistence_backup_network.py` | 5 |
| Wi-Fi, setup hotspot, captive portal | `services/network.py`, NetworkManager conf | Defer | Risky to change remotely at the parents' home; needs Pi validation first (P11c) | `test_persistence_backup_network.py` (network parts) | 6 |
| Hardware abstraction | `hardware/base.py`, `mock.py`, `pi.py` | Transfer, **replaces our `app/hardware.py`** | Theirs covers brightness backends, screen power and network. Ours (written this week) is simpler; our simulator UI is rewired to their mock | `test_helper.py` | 1/5 |

## Frontend (`frontend/`, ~6,500 lines Svelte 5 + TS; type check 0 errors)

| Component | Verdict | Adaptation / reason | Phase |
|---|---|---|---|
| Design tokens, base CSS, fonts (Fraunces, Figtree: SIL OFL, bundled) | Transfer (with or without P7) | Plain CSS; usable from Jinja too | 1 |
| Shared components: clocks, month grid, agenda, slideshow | Transfer (P7) | n/a | 1-4 |
| Display: scenes, widgets, dashboard registry, touch controls, overlays, on-screen keyboard, setup/pair panels | Transfer (P7) | Fix the clipping found in [VISUAL-REVIEW.md](VISUAL-REVIEW.md) | 1-4 |
| Phone app: home, photos, calendar, lists, frame control, screen editor, settings, PWA | Transfer (P7) | Settings pages for Wi-Fi/hotspot hidden until Phase 6 | 1-6 |
| Simulator page (`/dev/simulator` there) | Keep ours | `/dev/studio` already covers it and labels production/proposal/reference; avoids a second dev UI | n/a |
| Build | Adapt | Built on a workstation; `frontend/dist` committed until release archives (P12) | 1 |

## Deployment (`deployment/`, ~1,000 lines; written, never run on Linux)

| Component | Verdict | Reason |
|---|---|---|
| `install.sh` (Pi OS Lite) | Keep ours | `scripts/pi-setup-m1.sh` is verified on the installed desktop Trixie; borrow individual steps (journald cap, group setup) |
| `familyframe-kiosk.service`, `kiosk/labwc/rc.xml` | Keep ours | Desktop autostart + `kiosk.sh` verified; their service targets Lite with no desktop |
| `kiosk/start-browser.sh` Chromium flags | Adapt | Low-end flags, cache on tmpfs, nightly reload → into `kiosk.sh` (measure on the Pi) |
| `familyframe.service` hardening | Adapt | Add `MemoryMax`/`MemoryHigh`, `OOMScoreAdjust`, `StartLimitIntervalSec=0` to our unit; keep `ProtectSystem=strict` unless P11 needs otherwise |
| `ff-helper` + sudoers | Adapt (P11) | Phase-1 verbs only; keep argument validation and stdin secrets |
| `ff-watchdog` + timer | Transfer (Phase 5) | Restarts a hung server or bloated browser |
| `update.sh`, `scripts/build_release.py` | Transfer (Phase 5) | Implements the approved M4 release/rollback |
| journald conf | Transfer | SD-card care |

## Tests

| Suite | Verdict |
|---|---|
| Backend pytest (84) | Transfer with each component, unchanged except fixtures for our paths |
| End-to-end `sync.spec.mjs` (5, Node Playwright) | Rewrite in Python Playwright (small: 5 tests). Reason: one test toolchain; ours already runs 37 browser tests |
| Ours (16 unit + 37 browser) | Keep; update the clock tests when the display changes |

## Documentation

USER_GUIDE, ADMIN_GUIDE, BACKUP_AND_RECOVERY, HARDWARE_REQUIREMENTS, PERFORMANCE_BUDGET and DESIGN_SYSTEM: adapt into
`docs/` as each phase lands (paths, names and the desktop kiosk differ).

## Proposed feature inventory

Where each requested feature stands. "Here" is this repo's `main`; "Original" is pi-display-ui (workstation-tested
only).

| Feature | Here | Original | Plan | Approval |
|---|---|---|---|---|
| Clock and date | ✅ Pi-verified | ✅ digital, analog, night, agenda | Phase 1 (Svelte) or scalable-clock proposal | M1 ✅ |
| Photo slideshow, albums | ❌ | ✅ | Phase 3, transfer | P5 |
| Calendar, upcoming events | ❌ | ✅ (no iCal) | Phase 2, transfer + iCal new | M3 ✅ |
| Notes | ❌ | ✅ sticky notes | Phase 1, transfer | P5 |
| Interactive checklists | ❌ | ✅ tick on frame or phone | Phase 1, transfer | M2 ✅ |
| Dashboards, multiple modes, rotation | ❌ | ✅ 6 layouts, screen editor | Phase 4, transfer | P5 |
| Time-based schedules, night mode | ❌ | ✅ | Phase 4, transfer | P5 |
| Themes and appearance | ❌ | ✅ cream/light/dark/night + accents | Phase 4, transfer | P5 |
| Touchscreen interaction | ❌ (touch HW unverified) | ✅ controls, keyboard | Phase 1+, validate touch on the ROADOM | M1 check |
| Remote messages | ❌ | ✅ | Phase 4, transfer | P5 |
| Phone: view and change the frame | ❌ | ✅ | Phase 1, transfer | M2 ✅ + P7 |
| Phone: photos, albums, events, notes, lists | ❌ | ✅ | Phases 1-3 | P5 |
| Phone: layouts, schedules, appearance, brightness | ❌ | ✅ | Phase 4 | P5 |
| Wi-Fi configuration | ❌ | ✅ simulated | Phase 6 | P11c |
| Users and permissions, pairing | ❌ | ✅ | Phase 1 | M2 ✅ + P9 |
| System health | ❌ (`/healthz` only) | ✅ | Phase 5 | M4 ✅ |
| Backups | ❌ | ✅ | Phase 5 | approved (Mac pull) |
| Tailscale admin access | ✅ verified | documented, optional | keep ours | ✅ |
| Offline operation | ✅ clock | ✅ designed in | each phase | n/a |
| Automatic start and recovery | ✅ verified | ✅ written | keep ours + watchdog (Phase 5) | M4 ✅ |
