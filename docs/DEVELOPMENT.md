# Development without the Pi

How to run, see and test the dashboard on a workstation (Mac or Windows) with no Raspberry Pi attached.
Everything here runs the **real production app** with demo data. The development tools are wrapped around it.

## Start and stop

Commands run on the **workstation** (Mac or Windows), from the repo root. Python 3.10+ is the only prerequisite.

| Action | Mac | Windows |
|---|---|---|
| Start (Ctrl+C stops) | `python3 scripts/dev.py` | `python scripts/dev.py` |
| Start and open the browser | `python3 scripts/dev.py --open` | `python scripts/dev.py --open` |
| With the original FamilyFrame (and the fixes copy, if prepared) | `python3 scripts/dev.py --reference` | `python scripts/dev.py --reference` |
| Fresh demo data (stop first) | `python3 scripts/dev.py --reset-demo` | `python scripts/dev.py --reset-demo` |
| Fresh demo data for the original too | `python3 scripts/dev.py --reset-demo --reference` | `python scripts/dev.py --reset-demo --reference` |
| Stop one started elsewhere | `python3 scripts/dev.py --stop` | `python scripts/dev.py --stop` |
| Other port | `python3 scripts/dev.py --port 8010` | `python scripts/dev.py --port 8010` |

The first time, and again whenever the requirements change, the launcher:

1. checks the Python version;
2. creates `./.venv`;
3. installs `requirements-dev.txt`.

It then starts `uvicorn app.dev.server:app` on **127.0.0.1 only**. It uses the demo database
`.devdata/dashboard.db`, which is created and seeded on first start. It waits for `/healthz` and prints the URLs. If
startup fails, it prints the last log lines; the full log is `.venv/dev-server.log`. Nothing is installed globally.

On Windows, auto-reload can miss changes. Use `--stop` and start again.

## URLs

| URL | What it is |
|---|---|
| http://127.0.0.1:8000/dev/studio | **Studio**: touchscreen + phone side by side; every source and state (below) |
| http://127.0.0.1:8000/dev | Dev home: links and simulated hardware summary |
| http://127.0.0.1:8000/display | The real kiosk page, exactly as on the Pi, with demo data (F11 for fullscreen) |
| http://127.0.0.1:8000/dev/login/Sam?next=/tasks | Sign in as a demo family member and open a phone page (`Alex`, `Sam`, `Robin`, `Admin`) |
| http://127.0.0.1:8000/admin | Admin status page (after signing in as `Admin`); in production only over Tailscale |
| http://127.0.0.1:8000/dev/proposals/display | Proposal: the production page with a responsive stylesheet |
| http://127.0.0.1:8000/dev/directions | Design directions of the original, compared screen by screen |
| http://127.0.0.1:8000/dev/gallery | Every production view at once |
| http://127.0.0.1:8000/dev/simulator | Touchscreen simulator |
| http://127.0.0.1:8000/dev/phone | Phone preview next to the display |
| http://127.0.0.1:8100/display, `/app/` | The original FamilyFrame (with `--reference`) |
| http://127.0.0.1:8101/display, `/app/` | The original with the proposed visual fixes (after `prepare-fixes`) |

Demo password for every demo user: `demo-dev-only`. Throwaway, local only.

## How dev mode is kept out of production

- `app/dev/server.py` is a separate app. It imports the unchanged production `app.main:app`, mounts it, and adds
  `/dev/*` around it. The systemd unit runs `app.main:app`, which never imports `app.dev`. `tests/test_dev.py`
  checks that production has no `/dev` routes and no dev imports.
- Only the wrapper relaxes framing (`SAMEORIGIN` instead of `DENY`) so the studio can show pages in frames, and
  marks `/admin` requests as coming over Tailscale. Production headers are unchanged (tested).
- Demo data is guarded. `app/dev/demo.py` refuses any database outside `.devdata/` or the system temp folder, so it
  can't touch `/var/lib/family-dashboard`.
- Playwright and axe are in `requirements-e2e.txt`, which the Pi setup never installs.
- Security review of all of this: [proposals/SECURITY-REVIEW.md](proposals/SECURITY-REVIEW.md).

## Studio (`/dev/studio`)

One page for reviewing everything. The sidebar has:

- **Touchscreen source:** Production (`/display`), Production + responsive proposal, Original, Original + fixes, or
  **Compare original / fixes**: both side by side at the same size, with the same screen, direction, appearance and
  events applied to both.
- **Clean window** opens the screen alone at the exact size (two windows when comparing); press F11 there for
  fullscreen. **Screenshot** saves a PNG of the screen or the phone page at its real size to
  `.devoutput/screenshots/`.
- **Screen size and orientation:** 800×480, 1024×600 (the ROADOM panel), 1280×720, 1920×1080, portrait; Reload.
- **Production: show:** one click puts the demo data into a state:
  - night mode on or off;
  - a timed reminder pop-up, or dismiss all pop-ups;
  - no photos;
  - weather on or off;
  - an empty day or a busy day.

  **Reset demo data** restores everything.
- **Original:** what it is showing now; every scene grouped (built-in screens, review layouts, review widgets
  and styles, screens added on the phone) with Prev and Next; **Back to schedule**; directions A, B and C; appearance (theme, accent,
  font, clock style, UI scale); simulated events (Wi-Fi down or back, internet out or back, Tailscale off or on, a message, a reminder, clock
  unsynced; on the touchscreen's Wi-Fi panel, a wrong password or the weak network shows the failure path); and
  **Restore defaults**.
- **Phone source:** a production page (sign in, reminders, calendar, photos, settings, admin status) as a demo user, or any page of the
  original's phone app (18 pages) signed in as its demo admin.

A **forced scene in the original is an override, so its schedules and night mode cannot replace it**. "Back to
schedule" lifts it. The review scenes are created once and kept tidy (duplicates removed).

## Review every display mode and phone page

1. Start with `python scripts/dev.py --reference --open` and open the Studio. Keep the screen at **1024×600**.
2. **Production display:** source "Production". Click each "Production: show" state. The screen reloads after each
   one; check the night overlay, pop-up, weather and empty or busy layouts. Finish with **Reset demo data**.
3. **Responsive proposal:** source "Production + proposal", then try 800×480 and portrait. Production at 800×480
   shows finding P-1.
4. **Original, every layout and widget:** source "Original". Step through the scene list with **Next**, which covers:
   - 6 layouts (photo + clock, split, calendar focus, clock + agenda, noticeboard, multi);
   - 2 widget sheets with all 12 widget types;
   - every clock style;
   - month, week and agenda calendars;
   - photo screens;
   - the night clock.

   Then use **Back to schedule**.
5. **Appearance:** directions A, B, C, then theme, accent, font, clock style and UI scale one at a time. **Restore
   defaults** afterwards.
6. **Visual fixes:** pick a scene, then flip the source between "Original" and "Original + fixes".
7. **Phones:** choose each page in the phone picker (production as Sam; the original's 18 pages as its admin).
   Changes made in the phone pane show on the touchscreen pane.
8. **Hardware and events:** simulated Wi-Fi drop, message, reminder and clock-unsynced in the Original section; the
   simulator page for panel brightness, sleep and network.

## Reference instance (the original FamilyFrame)

The original (pi-display-ui, branch `familyframe`) runs next to this app for comparison. It is never part of this
repo or the Pi, and its repository is only read.

- **Pinned:** `scripts/reference.py` builds commit `0700ccc` (`PINNED`) by default and warns if another commit is
  checked out. The integration plan refers to the same commit.
- **First time (needs Node 20+ to build):**
  `python scripts/reference.py prepare --source <path-or-git-url of pi-display-ui>`. This:
  - clones into `.reference/familyframe` (git-ignored);
  - installs its Python requirements into its own venv;
  - builds its frontend.
- **Product copy ("fixes"):** `python scripts/reference.py prepare-fixes`. It creates a worktree
  `.reference/familyframe-fixes`, applies `docs/proposals/patches/familyframe-product.patch` and builds it. The
  patch holds the proposed visual fixes and product work (phone preview, widget appearance, new widgets, touchscreen
  Wi-Fi forget). It changes a few backend files too, so this copy runs its own backend. After editing the copy,
  regenerate the patch: `git -C .reference/familyframe-fixes add -N . && git -C .reference/familyframe-fixes diff 0700ccc > docs/proposals/patches/familyframe-product.patch`.
- **Run:** `python scripts/dev.py --reference` starts both copies:
  - the original on 127.0.0.1:8100;
  - the fixes copy on 127.0.0.1:8101, if prepared.

  Either can also run alone: `python scripts/reference.py run [--fixes]`. Both use simulated hardware and generated
  demo content (landscapes, events, notes, lists; no real people or photos).
- **Sign in:** the studio signs the phone pane in automatically. Manual sign-in uses the local demo admin `demo` /
  `demo-frame-2026`.
- **Reset:** `python scripts/reference.py reset`, or `dev.py --reset-demo --reference`.
- **Framing:** `scripts/reference_serve.py` starts it like `python -m familyframe`, but allows loopback origins
  to frame it. Its code is not changed.
- **Cookies:** the dev server and both copies run on 127.0.0.1, and browsers ignore ports for cookies.
  The wrapper therefore renames each copy's cookies (`ff_session__8100`, `ff_session__8101`) and drops every
  other cookie on the way in, so no instance can read or overwrite another's session.
- **Bridge:** `app/dev/reference.py` is a loopback-only bridge for the studio's controls. Every call takes
  `?target=ref|fixes`.

## Product candidate: tests, soak, build

These run against the product copy (`.reference/familyframe-fixes`). Each starts its own throwaway instance on a
free 127.0.0.1 port, so the studio's instances are not touched. The network failures are simulated by the
instance's mock hardware.

- **Browser tests:** `python -m pytest tests/e2e/familyframe`. They cover:
  - two phones and the display sharing a list live;
  - a photo upload reaching the slideshow;
  - a calendar event showing on the frame;
  - building a dashboard with live preview;
  - the preview being read-only;
  - rotation, schedules and night mode;
  - Wi-Fi, internet and Tailscale failures with recovery;
  - the backend restarting with no browser error page;
  - backup and restore;
  - touchscreen Wi-Fi flows;
  - access restrictions.

  They are skipped if the copy isn't prepared.
- **Its own unit tests:** `cd .reference/familyframe-fixes/backend && ../../familyframe/.venv/Scripts/python -m pytest`
  (`bin/python` on Mac).
- **Soak:** `python scripts/soak_familyframe.py --minutes 30`. It rotates every screen at 1024×600 and keeps a
  simulated phone busy (list, notes, messages, uploads, network failures). It samples the display's JS heap, DOM
  nodes and listeners, the backend's memory and the data folder, then compares the first and last quarter. This is
  for finding leaks only: it says nothing about Pi performance.
- **Reproducible frontend build (decision I2):** `python -m integration.build_frontend --verify` builds twice from
  the lockfile and compares the two builds byte for byte. It writes `dist/MANIFEST.json`.
  `--check <dist>` verifies a copy without Node, for example on the Pi.

## Design directions (`/dev/directions`)

`python scripts/reference_shots.py` renders every reference screen in each direction at five sizes, plus phone
pages. It needs the dev server running with `--reference` and `requirements-e2e.txt`. The output goes to
`.devoutput/directions/` (git-ignored).

- `--curate` copies the 1024×600 and iPhone subset into `docs/screenshots/directions/`.
- `--quick` renders only 1024×600 and iPhone.

Findings: [proposals/VISUAL-REVIEW.md](proposals/VISUAL-REVIEW.md).

## Touchscreen simulator (`/dev/simulator`)

The real `/display` page in an iframe sized to the simulated screen.

- **Resolution:** 800×480, 1024×600, 1280×720, 1920×1080 or custom. **Orientation:** landscape or portrait.
- **Scale:** fit, 100%, 75% or 50%. Scaling is visual only.
- **Clean display mode** (`?clean=1`) and **Fullscreen**. **Show touches** draws a ring where you click.
- **Panel:** brightness and screen off or on. **Network:** Wi-Fi, internet and Tailscale toggles, plus a simulated
  join. **System:** temperature, memory, storage; simulated reboot, shutdown and power-on.

## Simulated hardware

`app/hardware.py` defines one interface with two implementations:

| | `DeviceHardware` (Pi) | `SimulatedHardware` (dev) |
|---|---|---|
| Reads | `/proc/meminfo`, `/proc/uptime`, `/sys/class/thermal`, `/proc/net/wireless`, disk usage | in-memory state |
| Unknown values | `None` (never guessed) | n/a |
| Changes anything? | No. Read-only, no subprocesses | Only its own memory |

API (dev only): `GET/PATCH /dev/api/hardware`, `POST /dev/api/hardware/reset`, `POST /dev/api/hardware/wifi/connect`,
`POST /dev/api/hardware/power/{reboot|shutdown|power_on}`. Nothing here changes real network settings or needs root.

## Tests

| What | Command (workstation) | Needs |
|---|---|---|
| Unit tests | `.venv/bin/python -m pytest tests --ignore=tests/e2e` (Windows: `.venv\Scripts\python -m pytest tests --ignore=tests/e2e`) | `requirements-dev.txt` |
| Everything incl. browser tests | `.venv/bin/python -m pytest` (Windows: `.venv\Scripts\python -m pytest`) | `requirements-e2e.txt` |
| Install browser-test extras | `.venv/bin/pip install -r requirements-e2e.txt` (Windows: `.venv\Scripts\pip install -r requirements-e2e.txt`) | |

- Browser tests start their own dev server on a free port with a throwaway database, so they don't clash with a
  running dev server.
- They use Playwright's Chromium if installed, otherwise Chrome, then Edge. `FF_BROWSER_CHANNEL=chrome` forces one.
- Without Playwright, the browser tests are skipped, not failed.
- The reference studio test runs only when the original is running on 8100.
- `tests/e2e/test_accessibility.py` runs axe-core (WCAG 2 A/AA) on every page.
- `tests/e2e/test_workflows.py`: phone and display side by side (reminder phone → display → ticked on the screen
  → phone; photo upload → wallpaper; restart keeps data). This is the parity baseline for any replacement UI.

### Integration and security checks (staged FamilyFrame work)

| What | Command (workstation) | Notes |
|---|---|---|
| Staged migrations, passwords, S1 rules | `.venv\Scripts\python -m pytest tests/integration` | Synthetic data; the S1 test also runs the pinned original in its own venv |
| Migration rehearsal | `.venv\Scripts\python -m integration.rehearsal` (synthetic) or `... --backup <copy of a backup>` | Opens the backup read-only and migrates a temp copy; refuses `/var/lib/family-dashboard/...` |
| Real Caddy in front of the app | `.venv\Scripts\python scripts/proxy_check.py [--s1-demo]` | Needs the official Caddy binary in `.devtools/caddy/bin/` (git-ignored; download from the Caddy GitHub releases and check the SHA-512 against `caddy_<ver>_checksums.txt`). Everything binds 127.0.0.1; the Pi is never contacted |

On Mac use `.venv/bin/python` instead of `.venv\Scripts\python`.

## Screenshots

With the dev server running:

- Mac: `.venv/bin/python scripts/screenshots.py --dev --out docs/screenshots/current`
- Windows: `.venv\Scripts\python scripts\screenshots.py --dev --out docs\screenshots\current`

| Folder | Contents |
|---|---|
| `docs/screenshots/baseline-28def3d/` | The interface as first received (commit `28def3d`) |
| `docs/screenshots/dev-tools/` | The development pages |
| `docs/screenshots/directions/` | Curated reference screens in the design directions (1024×600 + iPhone) |
| `docs/screenshots/visual-fixes/` | Before and after for the proposed fixes V1-V6 |
| `.devoutput/screenshots/` (not committed) | Studio "Screenshot" button output |
| `.devoutput/directions/` (not committed) | Full direction set at every size |

Fonts differ between macOS, Windows and the Pi, so compare screenshots from the same OS only. The Pi is the
reference for how text really looks.

## Playwright MCP (optional, for Claude Code)

The [Playwright MCP server](https://github.com/microsoft/playwright-mcp) lets Claude Code open pages and read them
during a session. Nothing in this repo depends on it.

- Enable: `claude mcp add playwright -- npx @playwright/mcp@latest --browser chrome`.
- Remove: `claude mcp remove playwright`.
- Keep it pointed at `127.0.0.1` dev URLs.

## Collaboration

Zach and Anton work on the same repo. The rules below keep the work from overlapping and keep `main` deployable.

| Area | Owner | Branch |
|---|---|---|
| Production app, Pi setup, kiosk, watchdog, Caddy, Tailscale, deploy, backups, reminders, weather, iCal | Anton | `main`, Anton's own branches |
| Integration of the original FamilyFrame (`integration/`, later `app/ff/`), dev tools (`app/dev`, `scripts/dev.py`, `scripts/reference*.py`, `scripts/proxy_check.py`), visual fixes | Zach | `familyframe-dev` |
| Decisions (`docs/DECISIONS.md`), merging to `main`, anything on the Pi | Anton approves | pull request |

- **Branches.**
  - `main` runs on the Pi.
  - `familyframe-dev` is the shared development and review branch: dev tools, staged integration
    code, proposals.
  - After a decision is approved, each integration step gets its own short-lived branch
    `ff/<milestone>-<topic>` (e.g. `ff/i1a-schema`), cut **from `main`**. It carries only that step
    (files moved from `integration/` into `app/`, plus tests) and goes to `main` by pull request.
    `familyframe-dev` then merges `main` back.
  - Fixes to production code found on `familyframe-dev` are separate commits that can be
    cherry-picked onto a `fix/<topic>` branch from `main`.
- **Sync.** Merge `main` into `familyframe-dev` whenever `main` moves: `git fetch` and
  `git merge origin/main` (workstation). Never rebase or force-push shared branches. Check
  `git log origin/main` before starting something Anton might also be doing.
- **Pull requests.**
  - One milestone step per PR.
  - The description says which decision it depends on, what changes on the Pi, and how to roll it back.
  - Anton merges.
- **Integration testing before every PR:**
  - the full suite (`pytest`, browser tests included);
  - `python scripts/proxy_check.py` if anything touches requests, auth or headers;
  - `python -m integration.rehearsal` if anything touches the schema.

  Hardware checks follow [proposals/PI-BENCHMARK.md](proposals/PI-BENCHMARK.md) and only run with
  Anton's go-ahead.
- **Decisions.** Anything structural is proposed in `docs/DECISIONS.md` first. Code waiting for
  approval lives in `integration/` on `familyframe-dev`, where the app doesn't load it.
- **Priorities, in order:**
  1. keep the Pi working;
  2. decisions I1-I6;
  3. milestone I-1 (schema, then accounts);
  4. the Pi benchmark;
  5. the Svelte display behind the I3 gate;
  6. the phone app after the parity checklist.

  See [proposals/INTEGRATION-PLAN.md](proposals/INTEGRATION-PLAN.md) §9-10.
- The original repository (`pi-display-ui`) is only read; the pinned clone lives under `.reference/`.