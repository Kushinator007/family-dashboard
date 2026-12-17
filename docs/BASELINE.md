# Product baseline (2026-12-15)

Where the code stands relative to the wider FamilyFrame wish list, as of `main` at `28def3d`. This assesses what
exists; it doesn't commit anyone to building everything listed.

## Summary

The repository is at **Milestone 1: boots to a clock on the wall.** Hardware bring-up, remote admin access and the
kiosk boot chain are done and verified on the Pi. The app itself is deliberately a placeholder: one page showing
the time and date. Data storage, the phone (family) view, calendar and reminders are planned (Milestones 2-3) but
not started. The architecture for them is already approved in `docs/DECISIONS.md`.

## What exists

| Part | File(s) | State |
|---|---|---|
| Web app (FastAPI + Jinja) | `app/main.py` | `/` redirects to `/display`; `/display` (clock page); `/healthz` |
| Kiosk page | `app/templates/display.html`, `app/static/clock.js`, `display.css` | Client-side clock and date in the browser's locale; reloads itself hourly; cursor hidden on touch (shown when a mouse is the main pointer); tuned for 1024×600 |
| Service | `deploy/systemd/family-dashboard.service` | uvicorn on 127.0.0.1:8000 as unprivileged `dashboard` user, systemd hardening |
| Kiosk launcher | `deploy/kiosk/kiosk.sh` | Waits for `/healthz`, runs Chromium `--kiosk` on Wayland, relaunches it if it exits, clears crash flags |
| Pi setup | `scripts/pi-setup-m1.sh` | Idempotent: packages, service user, venv, systemd, labwc autostart, auto-login, no blanking |
| Tests | `tests/test_app.py` | 3 tests: health, display renders, root redirect |
| Docs | `docs/*.md` | Architecture, decisions, roadmap, deployment, security |

No database, no data model, no JavaScript beyond the clock, no htmx yet (approved but unused), no auth, no CI.

## Feature inventory

Key: **Tested** = implemented with automated tests · **Untested** = implemented, no tests · **Partial** ·
**Placeholder** · **Missing** = not implemented · **HW** = needs checking on the physical Pi.

### Frame display

| Feature | State | Notes |
|---|---|---|
| Clock | **Tested**, HW | Unit test plus browser tests (time, ticking, offline, five resolutions). Readability on the panel is HW |
| Date | **Tested**, HW | Browser locale; Pi locale/time zone must be set correctly (M4 "switch time zone") |
| Background | Placeholder | Fixed CSS gradient. Photo "wallpaper" is planned for M2 |
| Photo slideshow, albums | Missing | Not on the roadmap; M2 plans a single wallpaper |
| Calendar | Missing | M3: local calendar plus read-only Google iCal |
| Interactive checklists (reminders) | Missing | M2 "tasks"; "tick tasks" on the kiosk |
| Notes, family messages | Missing | Not on the roadmap |
| Combined dashboard, mode rotation, scheduling | Missing | Not on the roadmap |
| Themes, night mode | Missing | Not on the roadmap; PIR motion wake listed for "later" |
| Touch interaction | Missing (app), HW | Nothing on the page reacts to touch. Touch on the ROADOM panel not yet verified (ROADMAP) |
| Self-update (hourly reload) | **Tested** | Browser test confirms the reload |
| Offline operation | **Tested** (clock) | Clock keeps running with the network off |

### Phone / web app

| Feature | State | Notes |
|---|---|---|
| Family view at `/` | Missing | M2. Today `/` redirects phones to the kiosk page |
| Photo upload/delete, albums | Missing | Upload rules already in SECURITY.md (size cap, re-encode, strip EXIF) |
| Remote display selection/configuration | Missing | |
| Calendar events | Missing | M3 |
| Notes, checklists | Missing | M2 (reminders) |
| Persistent settings | Missing | `settings` table planned |
| Wi-Fi configuration | Missing | Would need privileged system changes from a sandboxed web app: needs a decision |
| Login, pairing | Missing | M2: parent login, CSRF, secure cookies |
| Remote access | Partial (infra) | Admin over Tailscale + SSH works. Parents on LAN is approved but needs a LAN listener (M2) |
| Storage/system management | Missing | M4 health page; `app/hardware.py` now gives it a testable seam |

### Platform

| Item | State |
|---|---|
| Health endpoint | **Tested** |
| systemd service, kiosk autostart, setup script | Untested in CI; **verified on the Pi** (ROADMAP, 2026-12-16) |
| Milestone 1 acceptance checks (boot time, touch, throttling, power-pull, RAM after 24 h, LAN exposure) | HW, mostly pending |
| Backups, release/rollback | Missing (M4) |

### Wish-list items that need a decision before they can be built

The FamilyFrame wish list is wider than the approved roadmap. These would need a new `docs/DECISIONS.md` entry
approved by Anton: photo albums and slideshow (vs. the planned single wallpaper), notes and messages, display
modes and scheduling, themes and night mode, Wi-Fi setup from the phone (privileged), and any remote access for
parents beyond the home LAN (Tailscale-for-all and public tunnels were rejected).

## Known issues and technical debt

| Issue | Impact | Suggested handling |
|---|---|---|
| Display sizes are fixed pixels (`180px` clock) | Small at 1920×1080, wraps to two lines in portrait and on phones. Fine at the real 1024×600 | Size with `vmin`/`clamp()` if another panel or portrait is chosen |
| Hourly `location.reload()` with no server check | If the app is down at that moment, Chromium may sit on an error page until Chromium restarts | Validate on the Pi (acceptance check 6); if so, fetch `/healthz` before reloading |
| `system-ui` font | Renders as Segoe UI (Windows), SF (Mac) and a Linux font on the Pi: screenshots on a workstation aren't what the Pi shows | Pick and self-host one font when the visual design is decided |
| `/` redirects to `/display` | Phones get the kiosk page | Replaced by the family view in M2 |
| Starlette warns that `TestClient` with `httpx` is deprecated | Tests may break on a future Starlette | Watch when upgrading; pin if needed |
| No lock file; requirements are ranges | Pi and workstations can resolve different versions | Consider pinning (e.g. `pip freeze` into a constraints file) before M2 |
| No CI | Tests only run when someone remembers | GitHub Actions (proposal) |
| Docs assumed a Mac | Windows contributor | `docs/DEVELOPMENT.md` now lists both |

## Interface assessment (no changes made)

Screenshots: `docs/screenshots/baseline-28def3d/`.

- **Overall:** calm, minimal and legible: a large thin clock and date on a dark blue-grey gradient. It reads well
  as a placeholder but doesn't yet feel like a premium household object; there's no photography, warmth or texture.
- **Readability across a room:** good at 1024×600: the 180 px clock and 44 px date are big and high-contrast with a
  soft shadow. The light 300 weight may thin out on the real panel; check it on the Pi.
- **Typography:** relies on `system-ui`, so the look depends on the OS (see above). "AM/PM" takes nearly half the
  clock's width; a smaller AM/PM or a 24-hour option would free space once other content shares the screen.
- **Spacing and layout:** centred single column; fine for one element. There's no grid for future widgets yet.
- **Colour:** single dark palette, white text; no light or night variant.
- **Touch targets, navigation:** none exist yet.
- **Responsive behaviour:** correct only around 1024×600 (see "fixed pixels" above).
- **Accessibility (axe):** no serious or critical issues. One moderate: no `<h1>` on the page (harmless for a
  kiosk). The version label in the corner is intentionally faint.
- **Frame and phone consistency:** can't be judged; there's no phone view yet.

## Raspberry Pi 3B+ compatibility

| Area | Assessment | Validate on Pi? |
|---|---|---|
| Browser | Chromium dominates memory: 526 MiB used of 904 MiB just after boot with the kiosk running (ROADMAP). Each future display feature must be measured | Yes: RAM after 24 h (< 70% target) |
| Frontend size | ~2 KB of CSS + JS, no build step. htmx (approved) is ~15 KB | No |
| Backend | One uvicorn worker; FastAPI + pydantic are pure Python or have aarch64 wheels | Measure RSS when M2 adds the DB |
| Dev tools | `app/dev/` isn't imported on the Pi; Playwright is never installed there. Zero cost | Check `/dev` returns 404 on the Pi |
| Image processing (future) | Pillow has aarch64 wheels. Decoding large phone photos can use 100+ MB: resize on upload, one at a time, and serve pre-sized files | Yes, when uploads land |
| Database (future) | SQLite on microSD: fine for this scale; use WAL and keep writes small to spare the card | Yes, card wear and latency |
| Storage | 108 GB free; photos are the only real growth | Health page (M4) |
| Linux-specific | `kiosk.sh` (labwc, Wayland, `sed -i`), the setup script (`raspi-config`, `apt`), systemd, `DeviceHardware` (`/proc`, `/sys`). The app itself is portable | Yes |
| Kiosk, continuous running | Relaunch loop and crash-flag cleanup in place; hourly reload | Acceptance checks 1, 5, 6 |
| Offline | Clock is fully client-side and keeps running. Calendar sync (M3) must cache and show staleness | Unplug the router |
