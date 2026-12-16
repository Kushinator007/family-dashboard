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

The launcher checks the Python version, creates `./.venv` and installs `requirements-dev.txt` the first time (and
again when the requirements change). It then starts uvicorn with auto-reload and `FAMILY_DASHBOARD_DEV=1` on
**127.0.0.1 only**, waits for `/healthz`, and prints the URLs. If startup fails it prints the last log lines; the full log
is `.venv/dev-server.log`. Nothing is installed globally.

## URLs

| URL | What it is |
|---|---|
| http://127.0.0.1:8000/dev | Dev home: links and simulated hardware summary |
| http://127.0.0.1:8000/display | The real kiosk page, exactly as on the Pi (press F11 for fullscreen) |
| http://127.0.0.1:8000/dev/simulator | Touchscreen simulator |
| http://127.0.0.1:8000/dev/phone | Phone preview next to the display |
| http://127.0.0.1:8000/dev/gallery | Every existing view at once |
| http://127.0.0.1:8000/ | Family (phone) view. Not built yet (Milestone 2); redirects to `/display` |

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
| `docs/screenshots/dev-tools/` | The development pages |

Fonts differ between macOS, Windows and the Pi (`system-ui` resolves differently on each), so compare screenshots
from the same OS only. The Pi is the reference for how text really looks.

## Branches and collaboration

- `main` is what runs on the Pi. Nobody pushes to it directly.
- `familyframe-dev` (based on `28def3d`) holds the simulator, tests and docs. Small, incremental commits.
- Merge to `main` only through a reviewed pull request, after tests pass and Anton approves any
  `docs/DECISIONS.md` entries it depends on. No force-pushes or history rewrites on shared branches.
