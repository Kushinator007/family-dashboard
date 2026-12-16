# Development without the Pi

How to run, see and test the dashboard on a workstation (Mac or Windows) with no Raspberry Pi attached.
Everything here runs the **real app**; development pages only add frames and simulated hardware around it.

## Start and stop

Commands run on the **workstation** (Mac or Windows), from the repo root. Python 3.10+ is the only prerequisite.

| Action | Mac | Windows |
|---|---|---|
| Start (Ctrl+C stops) | `python3 scripts/dev.py` | `python scripts/dev.py` |
| Start and open the browser | `python3 scripts/dev.py --open` | `python scripts/dev.py --open` |
| Stop one started elsewhere | `python3 scripts/dev.py --stop` | `python scripts/dev.py --stop` |
| Other port | `python3 scripts/dev.py --port 8010` | `python scripts/dev.py --port 8010` |
| With the original FamilyFrame beside it | `python3 scripts/dev.py --reference` | `python scripts/dev.py --reference` |

The launcher checks the Python version, creates `./.venv` and installs `requirements-dev.txt` the first time (and
again when the requirements change). It then starts uvicorn with auto-reload and `FAMILY_DASHBOARD_DEV=1` on
**127.0.0.1 only**, waits for `/healthz`, and prints the URLs. If startup fails it prints the last log lines; the full log
is `.venv/dev-server.log`. Nothing is installed globally.

## URLs

| URL | What it is |
|---|---|
| http://127.0.0.1:8000/dev | Dev home: links and simulated hardware summary |
| http://127.0.0.1:8000/dev/studio | **Studio**: touchscreen + phone side by side; production, proposal or reference |
| http://127.0.0.1:8000/dev/directions | Design directions compared screen by screen |
| http://127.0.0.1:8000/dev/proposals/clock | Proposal: scalable version of the production clock |
| http://127.0.0.1:8000/display | The real kiosk page, exactly as on the Pi (press F11 for fullscreen) |
| http://127.0.0.1:8000/dev/simulator | Touchscreen simulator |
| http://127.0.0.1:8000/dev/phone | Phone preview next to the display |
| http://127.0.0.1:8000/dev/gallery | Every existing view at once |
| http://127.0.0.1:8000/ | Family (phone) view. Not built yet (Milestone 2); redirects to `/display` |
| http://127.0.0.1:8100/display, http://127.0.0.1:8100/app/ | Reference instance (with `--reference`): the original FamilyFrame's frame and phone app |

The dev pages live under `/dev/…` rather than `/simulator` and `/preview` so that they can never collide with
product routes and are easy to keep out of production.

## How dev mode is kept out of production

- `app/dev/` (routes, templates, static files) is imported only when `FAMILY_DASHBOARD_DEV=1`
  (`create_app()` in `app/main.py`). The systemd unit never sets it, so on the Pi every `/dev/…` URL is a 404.
  `tests/test_dev.py` checks both cases.
- `/display` never loads dev code. Simulator overlays (brightness, sleep, touch dots) sit *around* the iframe, in the
  simulator page. `tests/test_dev.py` and `tests/e2e/test_display.py` check this.
- Playwright and axe are in `requirements-e2e.txt`, which the Pi setup script never installs.

## Touchscreen simulator (`/dev/simulator`)

The real `/display` page in an iframe whose size is the simulated screen's viewport.

- **Resolution:** 800×480, 1024×600 (the current ROADOM panel), 1280×720, 1920×1080, or custom. These are
  development presets, not a decision about the final panel.
- **Orientation:** landscape or portrait (swaps width and height, as a rotated Pi output would).
- **Scale:** fit to window, 100%, 75% or 50%. Scaling is visual only; the page still lays out at the full viewport.
  Resize the browser window to check other aspect ratios in "fit" mode.
- **Clean display mode:** hides every control and shows only the screen (URL gets `?clean=1`, so it can be
  bookmarked). Esc, or the invisible button in the top-right corner, returns. **Fullscreen** fills the monitor.
- **Show touches:** a yellow ring wherever you click or tap on the screen. For real touch events, open Chrome
  DevTools → device toolbar (Ctrl+Shift+M / Cmd+Shift+M) and pick a touch device.
- **Panel:** brightness (a dimming overlay; the current HDMI panel has no software brightness, so the capability is
  off by default) and screen off/on. A tap on a sleeping screen wakes it.
- **Network:** Wi-Fi, internet and Tailscale toggles; join a simulated network (secured networks need any
  password; "make next join fail" forces one failure).
- **System:** CPU temperature, memory used, storage free; simulated reboot, shutdown and power-on.
- **Capabilities:** touch, software brightness, Wi-Fi adapter, Tailscale, motion sensor.

Screen size and scale are per browser window. Panel, network and system state live on the server and are
shared by every open window; restarting the server or pressing **Reset simulated hardware** restores the defaults.

## Studio (`/dev/studio`)

One page for reviewing everything side by side. Each pane is labelled:

| Label | Meaning |
|---|---|
| **PRODUCTION** | What runs on the Pi today (`/display`, `/`) |
| **PROPOSAL** | Dev-only design proposal in this repo, not deployed (e.g. `/dev/proposals/clock`) |
| **REFERENCE** | The original FamilyFrame implementation running beside this repo; not part of this repo, not approved |
| **SIMULATED** | Fake hardware or events |

Controls: what the touchscreen and phone show; resolution (800×480 to 1920×1080) and orientation; phone size; and
for the reference, design direction (A warm, B modern light/dark, C photography-first), which screen it shows,
"Back to usual", and simulated conditions (Wi-Fi down/back, a message, a reminder, clock unsynced). Changes made in
the phone pane show up live on the touchscreen pane, because both talk to the same reference backend.

## Reference instance

The original FamilyFrame (pi-display-ui, branch `familyframe`) can run next to this app for comparison and visual
review. It's never part of this repo or the Pi.

- **First time (workstation, needs Node 20+ to build it):**
  `python scripts/reference.py prepare --source <path-or-git-url of pi-display-ui>`.
  This clones the branch into `.reference/familyframe` (git-ignored), installs its Python requirements into its own
  venv, and builds its frontend. The source repository is only read.
- **Run:** `python scripts/dev.py --reference` (or `python scripts/reference.py run` alone). It listens on
  127.0.0.1:8100 with simulated hardware and generated demo content (landscapes, events, notes, lists; no real
  people or photos), in `.reference/data/`.
- **Sign in (phone pane):** local demo admin `demo` / `demo-frame-2026`, created automatically on first run. It only
  protects throwaway demo data on loopback.
- **Update / reset:** `python scripts/reference.py prepare` pulls the latest `familyframe` commit;
  `python scripts/reference.py reset` deletes its demo data.
- **How framing works:** the original sends `frame-ancestors 'self'`. `scripts/reference_serve.py` starts it exactly
  like `python -m familyframe`, but adds loopback origins to that header so the studio can frame it. Its code isn't
  changed.
- `app/dev/reference.py` is a loopback-only bridge the studio uses to switch the reference's direction and screen.

## Design directions (`/dev/directions`)

`python scripts/reference_shots.py` (dev server running with `--reference`; needs `requirements-e2e.txt`) renders
every reference screen in each direction at 800×480, 1024×600, 1280×720, 1920×1080 and portrait, plus the phone
pages at iPhone and Android sizes. That's about 184 images, written to `.devoutput/directions/` (git-ignored).
`--curate` copies the 1024×600 and iPhone subset into `docs/screenshots/directions/` for the repo; `--quick` does
1024×600 and iPhone only. The page shows one screen per row and one direction per column, filtered by size.
Findings: [proposals/VISUAL-REVIEW.md](proposals/VISUAL-REVIEW.md).

## Phone preview (`/dev/phone`)

The phone frame (iPhone 390×844, Android 412×915, tablet 820×1180, desktop 1280×800, or drag the corner to any
size) next to a live 1024×600 display. Type any path to load it in the phone frame. You can also simply open
`/` and `/display` in two separate browser windows.

## Simulated hardware

`app/hardware.py` defines one interface with two implementations:

| | `DeviceHardware` (Pi) | `SimulatedHardware` (dev) |
|---|---|---|
| Reads | `/proc/meminfo`, `/proc/uptime`, `/sys/class/thermal`, `/proc/net/wireless`, disk usage | in-memory state |
| Unknown values | `None` (never guessed) | n/a |
| Changes anything? | No. Read-only, no subprocesses | Only its own memory |
| Label | `"source": "device"` | `"source": "simulated"` |

The simulated API is `GET/PATCH /dev/api/hardware`, `POST /dev/api/hardware/reset`,
`POST /dev/api/hardware/wifi/connect`, `POST /dev/api/hardware/power/{reboot|shutdown|power_on}`.
No product page uses hardware readings yet; the seam is there for the health page (M4) and any future
Wi-Fi or night-mode feature.

## Tests

| What | Command (workstation) | Needs |
|---|---|---|
| Unit tests | `.venv/bin/python -m pytest tests --ignore=tests/e2e` (Windows: `.venv\Scripts\python -m pytest tests --ignore=tests/e2e`) | `requirements-dev.txt` |
| Everything incl. browser tests | `.venv/bin/python -m pytest` (Windows: `.venv\Scripts\python -m pytest`) | `requirements-e2e.txt` |
| Install browser-test extras | `.venv/bin/pip install -r requirements-e2e.txt` (Windows: `.venv\Scripts\pip install -r requirements-e2e.txt`) | |

Browser tests start their own server on a free port, so they don't clash with a running dev server. They use
Playwright's Chromium if installed (`.venv/bin/python -m playwright install chromium`, ~150 MB in your user cache);
otherwise an installed Chrome, then Edge. Force one with `FF_BROWSER_CHANNEL=chrome`. Without Playwright,
the browser tests are skipped, not failed.

Accessibility: `tests/e2e/test_accessibility.py` runs axe-core (WCAG 2 A/AA) on every page and fails on serious or
critical violations.

## Screenshots

With the dev server running:

- Mac: `.venv/bin/python scripts/screenshots.py --dev --out docs/screenshots/current`
- Windows: `.venv\Scripts\python scripts\screenshots.py --dev --out docs\screenshots\current`

It captures `/display` at five touchscreen sizes and `/` at three phone sizes (plus the dev pages with `--dev`),
with the clock frozen at 09:41 so runs are comparable. Saved sets:

| Folder | Contents |
|---|---|
| `docs/screenshots/baseline-28def3d/` | The interface as received (commit `28def3d`), before any change |
| `docs/screenshots/dev-tools/` | The development pages (incl. studio and directions) |
| `docs/screenshots/directions/` | Curated reference screens in four design directions (1024×600 + iPhone) |
| `docs/screenshots/proposal-clock/` | The scalable clock proposal at seven sizes |
| `.devoutput/directions/` (not committed) | Full direction set at every size |

Fonts differ between macOS, Windows and the Pi (`system-ui` resolves differently on each), so compare screenshots
from the same OS only. The Pi is the reference for how text really looks.

## Playwright MCP (optional, for Claude Code)

The [Playwright MCP server](https://github.com/microsoft/playwright-mcp) lets Claude Code open pages, click and read
the accessibility tree itself during a session, which speeds up visual work. It isn't needed for the tests or
screenshot scripts above, and nothing in this repo depends on it.

- Enable (per user, any OS with Node 18+): `claude mcp add playwright -- npx @playwright/mcp@latest --browser chrome`
  (use `--browser msedge` for Edge). Then restart Claude Code and check `/mcp`.
- Remove: `claude mcp remove playwright`.
- It runs a real browser on your machine; keep it pointed at `127.0.0.1` dev URLs.
- Not added to the repo (`.mcp.json`) on purpose: it's a personal tool choice, not a project dependency.

## Branches and collaboration

- `main` is what runs on the Pi. Nobody pushes to it directly.
- `familyframe-dev` (based on `28def3d`, pushed to `origin`) holds the simulator, studio, tests, proposals and docs.
  Small, incremental commits.
- The original FamilyFrame stays in its own repository (pi-display-ui, branch `familyframe`) and is only read.
  Code moves into this repo phase by phase, after the matching decisions in `docs/DECISIONS.md` are approved
  ([proposals/CODE-REUSE.md](proposals/CODE-REUSE.md)).
- Merge to `main` only through a reviewed pull request, after tests pass and Anton approves any
  `docs/DECISIONS.md` entries it depends on. No force-pushes or history rewrites on shared branches.
