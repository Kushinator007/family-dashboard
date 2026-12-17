"""Screenshot the reference instance (original FamilyFrame) in each design direction.

Dev-only. Needs the dev server with the reference running (`python scripts/dev.py --reference`)
and requirements-e2e.txt. Full set goes to .devoutput/directions/ (git-ignored, browsable at
/dev/directions); --curate also copies a small 1024x600 + phone subset into
docs/screenshots/directions/ for the repository.

    python scripts/reference_shots.py [--curate] [--quick]
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / ".devoutput" / "directions"
CURATED = ROOT / "docs" / "screenshots" / "directions"
DEV = "http://127.0.0.1:8000"

DIRECTIONS = {"a-warm": "a", "b-modern-light": "b", "b-modern-dark": "b-dark", "c-photo-first": "c"}
# slug -> reference scene name (from its demo content)
SCREENS = {
    "photo-fullscreen": "Photos", "clock-digital": "Clock", "clock-analog": "Analog clock",
    "upcoming-events": "Clock & agenda", "calendar-month": "Month calendar", "calendar-week": "This week",
    "notes-checklists": "Noticeboard", "photo-clock": "Photo with clock", "photo-household": "Photo & household",
    "calendar-focus": "Calendar focus", "household-dashboard": "Family dashboard", "clock-events": "Clock & events",
    "night-clock": "Night clock",
}
ALL_SIZES = [(1024, 600), (800, 480), (1280, 720), (1920, 1080), (600, 1024)]
KEY_SCREENS = {"household-dashboard", "photo-fullscreen", "calendar-month", "clock-digital", "message"}
PHONE_PAGES = {"home": "", "photos": "photos", "calendar": "calendar", "lists": "lists", "display": "frame",
               "settings": "settings"}
PHONES = [(390, 844, "iphone"), (412, 915, "android")]
CURATE_SCREENS = {"household-dashboard", "photo-fullscreen", "photo-clock", "calendar-month", "notes-checklists",
                  "clock-analog", "night-clock", "message"}


def dev(method: str, path: str) -> dict:
    req = urllib.request.Request(DEV + "/dev/api/reference" + path, method=method)
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.loads(r.read() or b"null")


def shoot_display(browser, base: str, out: Path, w: int, h: int, message: bool = False) -> None:
    ctx = browser.new_context(viewport={"width": w, "height": h}, locale="en-US", timezone_id="America/New_York")
    page = ctx.new_page()
    page.goto(base + "/display")
    page.wait_for_selector(".scene", timeout=15000)
    if message:
        dev("POST", "/mock/message")
        page.wait_for_selector(".banner", timeout=5000)
    page.wait_for_timeout(2200)  # photo decode + 900 ms crossfade
    page.screenshot(path=str(out), type="jpeg", quality=72)
    ctx.close()


def shoot_phone(browser, base: str, creds: dict, out_dir: Path, w: int, h: int, tag: str) -> None:
    ctx = browser.new_context(viewport={"width": w, "height": h}, is_mobile=True, has_touch=True,
                              device_scale_factor=1, locale="en-US", timezone_id="America/New_York")
    ctx.request.post(base + "/api/auth/login", data={"username": creds["username"], "password": creds["password"]})
    page = ctx.new_page()
    for name, route in PHONE_PAGES.items():
        page.goto(f"{base}/app/#/{route}")
        page.wait_for_selector("nav", timeout=15000)
        page.wait_for_timeout(1200)
        page.screenshot(path=str(out_dir / f"phone-{w}x{h}-{tag}-{name}.jpg"), type="jpeg", quality=72)
    ctx.close()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--curate", action="store_true", help="copy the curated subset into docs/screenshots/directions")
    ap.add_argument("--quick", action="store_true", help="1024x600 and iPhone only")
    ap.add_argument("--channel", default="chrome")
    args = ap.parse_args()
    status = dev("GET", "")
    if not status.get("running"):
        sys.exit("Reference not running: python scripts/dev.py --reference")
    base = status["base"]
    ids = {s["name"]: s["id"] for s in status["scenes"]}
    with sync_playwright() as p:
        browser = p.chromium.launch(channel=args.channel)
        for folder, key in DIRECTIONS.items():
            out = OUT / folder
            shutil.rmtree(out, ignore_errors=True)
            out.mkdir(parents=True)
            dev("POST", f"/direction/{key}")
            dev("POST", "/messages/clear")
            print(f"{folder}:", flush=True)
            for slug, name in [*SCREENS.items(), ("message", "Family dashboard")]:
                dev("POST", f"/show/{ids[name]}")
                time.sleep(0.4)
                sizes = ALL_SIZES[:1] if args.quick or slug not in KEY_SCREENS else ALL_SIZES
                for w, h in sizes:
                    shoot_display(browser, base, out / f"display-{w}x{h}-{slug}.jpg", w, h, message=slug == "message")
                    dev("POST", "/messages/clear")
                print(f"  {slug}", flush=True)
            phones = PHONES[:1] if args.quick else PHONES
            for w, h, tag in phones:
                shoot_phone(browser, base, status, out, w, h, tag)
        browser.close()
    dev("POST", "/direction/a")  # leave the reference in its default look
    dev("POST", "/back")
    dev("POST", "/messages/clear")
    if args.curate:
        shutil.rmtree(CURATED, ignore_errors=True)
        for folder in DIRECTIONS:
            dst = CURATED / folder
            dst.mkdir(parents=True)
            for f in (OUT / folder).iterdir():
                screen = f.stem.split("-", 2)[2]
                keep = (f.name.startswith("display-1024x600-") and screen in CURATE_SCREENS) or \
                       (f.name.startswith("phone-390x844-iphone-"))
                if keep:
                    shutil.copy2(f, dst / f.name)
        print(f"Curated set copied to {CURATED}")
    print(f"Full set in {OUT} (browse at {DEV}/dev/directions)")


if __name__ == "__main__":
    main()
