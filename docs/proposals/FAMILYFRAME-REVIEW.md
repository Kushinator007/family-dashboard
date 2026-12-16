# FamilyFrame: one product from both codebases (decisions for Anton)

_Updated 2026-12-16 on branch `familyframe-dev`, now synchronized with `main` @ `df415a5` (v0.10.0). Nothing here
is approved or deployed; the Pi runs `main`._

## TL;DR

- **The situation changed.** `main` has ten milestones verified on the Pi: reminders and alerts, calendar with
  Google iCal, photos, weather, night mode, HTTPS for phones, an admin page, a watchdog, backups and deploy with
  rollback. Zach's original FamilyFrame (`pi-display-ui` @ `0700ccc`) has what production lacks: dashboards,
  layouts and widgets, schedules, themes, notes, lists, messages, albums, a richer calendar, QR pairing, live sync,
  and a finished Svelte display and phone app. It has 84 backend tests and has never run on a Pi.
- **Goal:** one product. One backend (`app.main`), one database (your live one, migrated forward), one display, one
  phone app, one deploy (`deploy.sh`), one test suite. Your Pi setup, Caddy, watchdog, backups and governance stay.
- **Approach:** reuse both. For each concept, the more complete implementation wins. Production keeps the
  operations side (reminders, weather, iCal and so on); the original brings content and UI. Details:
  [INTEGRATION-PLAN.md](INTEGRATION-PLAN.md) (per-file plan, 24 conflicts resolved, migrations, milestones).
- **Gated on the Pi:** the Svelte display replaces `/display` only after a like-for-like benchmark and a 24 h soak
  on the Pi pass ([PI-BENCHMARK.md](PI-BENCHMARK.md)). A failure means fixing the bottleneck first, not an automatic
  rewrite.
- **Needed from you:** six essential decisions (I1-I6) to start, and the first milestone I-1 "One database".
  Optional ones can wait.
- **See it yourself:** `python scripts/dev.py --reference`, then http://127.0.0.1:8000/dev/studio. It shows your
  production screens with demo data, the original's every screen, and the proposed fixes side by side
  ([DEVELOPMENT.md](../DEVELOPMENT.md)).

## Essential decisions (needed to start integration)

| ID | Proposed decision | Justification | Risks | Alternatives | Validation | Unblocks |
|---|---|---|---|---|---|---|
| **I1** | One backend and DB: `app.main` hosts the original's API modules (adapted under `app/ff/`); your DB moves forward with migrations 009-013 (table rebuilds with data copy) | Both use FastAPI + stdlib SQLite + `user_version`; reuses 84 + 77 tests; no data re-entry (password hashes convert losslessly) | Migration on live family data | Two apps side by side (two DBs, two logins); rewrite the features (months) | Rehearsed on a copy of the newest Pi backup; deploy + rollback drill; old passwords log in | I-1, I-2; everything else |
| **I2** | Frontend: the original's Svelte display and phone app, **built on a workstation**, built files committed (or attached to a release); no Node on the Pi. **Amends** the core stack (Jinja + htmx) and CLAUDE.md's "no SPA, no build step" | ~6,500 lines of tested UI exist today; Svelte compiles to plain JS (no virtual DOM); the Pi only serves files | Build step for contributors; Pi rendering cost (→ I3) | Rewrite every screen in Jinja + htmx | I3 gate; CSP clean; all screens at 1024×600 in the studio | I-3, I-4 |
| **I3** | Gate: the Svelte display goes live only after [PI-BENCHMARK.md](PI-BENCHMARK.md) passes (like-for-like vs today's page) and a 24 h soak; then add `MemoryHigh`/`MemoryMax` to the unit from the numbers | Only Pi numbers decide; workstation numbers are not enough | Needs half a day of your time on the Pi | Ship without measuring; never ship it | The benchmark report committed to `docs/` | I-3 |
| **I4** | Phone UI: the Svelte phone app replaces the Jinja form pages once it does everything they do (reminder editor with time, repeat, show-from, important) and the parents have used both for a week. **Amends** "phone pages use plain HTML forms" | One phone UI; adds lists, notes, albums, messages, scenes, pairing | Parents relearn; needs JavaScript on the phone | Keep both UIs forever | A week of parallel use; old URLs redirect | I-4, I-5 |
| **I5** | Runtime dependencies: `python-dateutil` (recurrence) and `segno` (QR codes), both pure Python. Pillow is already approved | Needed by the reused calendar and pairing code; small; no native build | Two more packages to update | Hand-written RRULE (rejected for iCal already); no QR pairing | `pip install` on the Pi in the I-1 rehearsal | I-1, I-2 |
| **I6** | Accounts and network: the original's roles (admin, member, display), sessions, QR pairing and live sync (SSE) **inside production's network model**: app on 127.0.0.1, Caddy for phones, kiosk = localhost without `X-Dashboard-Via`, admin over Tailscale. The original's loopback trust is fixed first ([SECURITY-REVIEW.md](SECURITY-REVIEW.md) S1) | Keeps every approved network decision; pairing removes CLI-only onboarding | Pairing code seen by anyone at the screen (10 min, single use) | Keep CLI-only accounts | Spoofing tests; QR pairing over Caddy HTTPS on a real iPhone | I-1 |

## Dev tooling on this branch (no effect on the Pi)

| ID | Proposal | Status |
|---|---|---|
| D1 | Dev wrapper `app.dev.server` (studio, simulator, demo data, review states), `app/hardware.py`. Production never imports it (tested) | In use on `familyframe-dev` |
| D2 | Workstation-only browser tests: Playwright + axe (`requirements-e2e.txt`) | In use |
| D3 | Reference instance of the original (127.0.0.1:8100) and a patched copy with the visual fixes (8101), git-ignored, pinned to `0700ccc`; removed after I-5 | In use |

## Optional, later (not needed to start)

| ID | Proposal | Notes |
|---|---|---|
| O1 | HEIC uploads (`pi-heif`) | iOS converts to JPEG on upload today |
| O2 | Brightness and screen power from the app | `wlr-randr` from the kiosk user, or a two-verb systemd path unit; no sudo |
| O3 | Wi-Fi setup and setup hotspot | Risky remotely at the parents' home; only after the Pi is in place and with a rollback |
| O4 | Restore from a backup file in the admin page | `backup.sh` + SSH restore works today |
| O5 | iPhone notifications | Web Push needs the PWA (I4) |
| O6 | Tailscale for the parents' phones (access away from home) | Only if they ask |
| O7 | Product name "FamilyFrame" in the UI (repo and service names unchanged) | Cosmetic |
| O8 | Visual direction (A/B/C in `/dev/directions`) and the visual fixes V1-V5 | Fixes go in with I-3; direction is Zach's and yours to pick |

## Earlier proposals P1-P12

They are replaced by the table above:

- **P1-P3** become D1-D3.
- **P4** (dev server on the LAN) and **P10** (`0.0.0.0:8000`) are **withdrawn**. Caddy covers phones, and
  real-phone tests run against the Pi.
- **P5, P6 and P9** become I1 and I6.
- **P7** becomes I2 and I3.
- **P8**: Pillow is already approved; the rest is I5.
- **P11** becomes O2 and O3.
- **P12** is covered by your approved `deploy.sh`, with the build handled in I2.

## First milestone after approval: I-1 "One database"

On a new branch from `main`:

1. Bring in the original's DB helpers, config, settings, auth, pairing and program wiring under `app/ff/`.
2. Add migrations 009 (users, sessions), 010 (new tables) and 013 (settings).
3. Mount its API. The UI does not change yet.
4. Run all 77 production tests plus the ported original tests, a migration test on a v8 fixture DB, the spoofing
   tests and the watchdog-contract test.
5. Rehearse on a backup copy, then deploy with `deploy.sh`. Check that:
   - an existing password still logs in;
   - a second phone pairs by QR;
   - the kiosk is unchanged;
   - one deliberate rollback works.

Details: [INTEGRATION-PLAN.md §6](INTEGRATION-PLAN.md#6-milestones).

## Also on this branch

- **Visual fixes for the original** (checklist clipping, portrait dashboard, small calendar text, photo-overlay
  clock, responsive clock): a 6-file patch with before/after screenshots and measurements. See
  [VISUAL-REVIEW.md](VISUAL-REVIEW.md#proposed-fixes-v1-v5).
- **A production finding (P-1):** at 800×480 the production clock is pushed off the top on a busy day. It is fine on
  the 1024×600 panel, so this matters only for other screens. A responsive stylesheet that fixes it is at
  `/dev/proposals/display`.
- **Two small changes to your files** (commit `5458388`): `platform.node()` in `app/admin.py` and `gc.collect()` in
  `tests/conftest.py`, so the suite runs on Windows. They behave the same on the Pi. Keep them or drop them.
- Feature inventory of both codebases: [CODE-REUSE.md](CODE-REUSE.md).
