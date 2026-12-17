"""Capture screenshots of the running app at touchscreen and phone sizes.

Dev-only (needs requirements-e2e.txt). Runs on Mac or Windows against an app
that is already running, e.g. one started with `scripts/dev.py`.

    .venv/bin/python scripts/screenshots.py --out docs/screenshots/current

The clock is frozen at a fixed time so images are comparable between runs.
"""
from __future__ import annotations

import argparse
import datetime as dt
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

# (name, path, width, height, is_mobile)
DISPLAY_SIZES = [
    ("800x480", 800, 480),
    ("1024x600", 1024, 600),  # the ROADOM panel on the Pi
    ("1280x720", 1280, 720),
    ("1920x1080", 1920, 1080),
    ("600x1024-portrait", 600, 1024),
]
PHONE_SIZES = [
    ("iphone-390x844", 390, 844),
    ("android-412x915", 412, 915),
    ("tablet-820x1180", 820, 1180),
]
FROZEN_TIME = dt.datetime(2026, 12, 15, 9, 41, 0)


def launch(p, channel: str | None):
    """Prefer Playwright's own Chromium; fall back to an installed Chrome or Edge."""
    tried = [channel] if channel else [None, "chrome", "msedge"]
    last = None
    for ch in tried:
        try:
            return p.chromium.launch(channel=ch) if ch else p.chromium.launch()
        except Exception as exc:  # noqa: BLE001 - report the last failure only
            last = exc
    sys.exit(f"No usable Chromium found ({last}). Run: python -m playwright install chromium")


def shoot(browser, url: str, out: Path, w: int, h: int, mobile: bool = False) -> None:
    ctx = browser.new_context(viewport={"width": w, "height": h}, is_mobile=mobile,
                              has_touch=True, device_scale_factor=1)
    page = ctx.new_page()
    page.clock.install(time=FROZEN_TIME)
    page.goto(url, wait_until="networkidle")
    page.clock.run_for(1500)
    page.screenshot(path=str(out))
    ctx.close()
    print(f"  {out}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--base", default="http://127.0.0.1:8000")
    ap.add_argument("--out", default="docs/screenshots/current")
    ap.add_argument("--channel", help="chrome or msedge to use an installed browser")
    ap.add_argument("--dev", action="store_true", help="also capture the /dev pages")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as p:
        browser = launch(p, args.channel)
        print("Display (/display):")
        for name, w, h in DISPLAY_SIZES:
            shoot(browser, f"{args.base}/display", out / f"display-{name}.png", w, h)
        print("Phone (/):")
        for name, w, h in PHONE_SIZES:
            shoot(browser, f"{args.base}/", out / f"phone-{name}.png", w, h, mobile=True)
        if args.dev:
            print("Dev tools:")
            for page in ("dev", "dev/simulator", "dev/phone", "dev/gallery"):
                shoot(browser, f"{args.base}/{page}", out / f"{page.replace('/', '-')}.png", 1600, 1000)
        browser.close()


if __name__ == "__main__":
    main()
