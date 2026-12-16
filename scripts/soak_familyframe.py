"""Workstation soak test for the FamilyFrame product candidate (development only; never the Pi).

Starts a throwaway instance (fresh data, demo content, simulated hardware, 127.0.0.1, free port), shows the real
display at 1024 x 600 in Chromium, rotates through every screen every few seconds, and keeps a simulated phone busy
(list items, notes, messages, photo uploads, screen changes, simulated network failures). Every sample records:

  display page: JS heap used, DOM nodes, event listeners, documents (Chrome DevTools Performance metrics)
  backend:      resident memory (working set on Windows), data folder size

and at the end compares the first and last quarter of the run. Growth here points at leaks or accumulation; it says
nothing about Raspberry Pi performance (see docs/proposals/PI-BENCHMARK.md for that).

    python scripts/soak_familyframe.py --minutes 30 --out .venv/soak
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import os
import random
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tests.e2e.familyframe.conftest import ADMIN, Api, Instance  # noqa: E402


def rss_mb(pid: int) -> float:
    if os.name == "nt":
        out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"], capture_output=True, text=True).stdout
        try:
            return int(out.strip().split('","')[-1].strip('"').replace(" K", "").replace(",", "").replace(".", "")) / 1024
        except ValueError:
            return float("nan")
    for line in Path(f"/proc/{pid}/status").read_text().splitlines():
        if line.startswith("VmRSS:"):
            return int(line.split()[1]) / 1024
    return float("nan")


def server_pid(inst) -> int:
    """The process that serves the port (on Windows a venv's python.exe is a launcher with the server as its child)."""
    if os.name != "nt":
        return inst.proc.pid
    out = subprocess.run(["netstat", "-ano", "-p", "TCP"], capture_output=True, text=True).stdout
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 5 and parts[1].endswith(f":{inst.port}") and parts[3] == "LISTENING":
            return int(parts[4])
    return inst.proc.pid


def dir_mb(p: Path) -> float:
    return sum(f.stat().st_size for f in p.rglob("*") if f.is_file()) / 1e6


def jpeg(seed: int) -> bytes:
    from PIL import Image, ImageDraw
    rnd = random.Random(seed)
    im = Image.new("RGB", (1600, 1067), tuple(rnd.randrange(40, 220) for _ in range(3)))
    d = ImageDraw.Draw(im)
    for _ in range(12):
        x, y = rnd.randrange(1600), rnd.randrange(1067)
        d.ellipse((x, y, x + 300, y + 300), fill=tuple(rnd.randrange(256) for _ in range(3)))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=85)
    return buf.getvalue()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--minutes", type=float, default=30)
    ap.add_argument("--sample", type=int, default=30, help="seconds between samples")
    ap.add_argument("--rotate", type=int, default=10, help="seconds per screen")
    ap.add_argument("--out", default=str(ROOT / ".venv" / "soak"))
    ap.add_argument("--channel", default=os.environ.get("FF_BROWSER_CHANNEL", "msedge"))
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)

    from playwright.sync_api import sync_playwright

    inst = Instance()
    inst.start()
    code = json.loads(urllib.request.urlopen(inst.url + "/dev/display-token").read())["setup_code"]
    Api(inst.url).call("POST", "/api/setup/admin", {"setup_code": code, **ADMIN}, csrf=False)
    api = Api(inst.url, ADMIN)
    scenes = [s for s in api.call("GET", "/api/scenes") if s["type"] != "sleep"]
    # every screen in rotation, including a dashboard with every widget type
    api.call("POST", "/api/scenes", {"name": "Soak: all widgets", "type": "dashboard", "config": {"layout": "multi", "widgets": {
        "a": {"type": "weather", "look": "tint"}, "b": {"type": "memories"}, "c": {"type": "countdown"},
        "d": {"type": "birthdays"}, "e": {"type": "message"}, "f": {"type": "date", "size": "l"}}}})
    scenes = [s for s in api.call("GET", "/api/scenes") if s["type"] != "sleep"]
    for s in api.call("GET", "/api/schedules"):
        api.call("DELETE", f"/api/schedules/{s['id']}")
    api.call("PUT", "/api/program/default", {"scenes": [{"scene_id": s["id"], "seconds": a.rotate} for s in scenes]})
    lid = api.call("POST", "/api/lists", {"name": "Soak list", "kind": "shopping"})["id"]

    rows, t0 = [], time.time()
    end = t0 + a.minutes * 60
    with sync_playwright() as p:
        b = p.chromium.launch(channel=a.channel or None)
        ctx = b.new_context(viewport={"width": 1024, "height": 600})
        page = ctx.new_page()
        errors: list[str] = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(inst.url + "/display")
        page.wait_for_selector(".scene-wrap", timeout=30000)
        cdp = ctx.new_cdp_session(page)
        cdp.send("Performance.enable")
        clock_id = next(s["id"] for s in scenes if s["type"] == "clock")

        def on_clock() -> dict:
            """Same screen, after garbage collection: comparable at the start and the end of the run."""
            api.call("POST", "/api/program/show", {"scene_id": clock_id, "minutes": 1})
            page.wait_for_timeout(6000)
            cdp.send("HeapProfiler.collectGarbage")
            m = {x["name"]: x["value"] for x in cdp.send("Performance.getMetrics")["metrics"]}
            api.call("DELETE", "/api/program/override")
            return {"js_heap_mb": round(m["JSHeapUsedSize"] / 1e6, 2), "dom_nodes": int(m["Nodes"]),
                    "listeners": int(m["JSEventListeners"]), "backend_mb": round(rss_mb(server_pid(inst)), 1)}

        page.wait_for_timeout(15000)        # warm-up: fonts, first photos, caches
        clock_start = on_clock()
        step, next_sample, uploaded = 0, time.time(), []
        while time.time() < end:
            step += 1
            # phone activity, a different action every few seconds
            kind = step % 6
            if kind == 0:
                it = api.call("POST", f"/api/lists/{lid}/items", {"text": f"Item {step}"})
                api.call("PATCH", f"/api/lists/{lid}/items/{it['id']}", {"done": True})
                api.call("DELETE", f"/api/lists/{lid}/items/{it['id']}")
            elif kind == 1:
                n = api.call("POST", "/api/notes", {"kind": "sticky", "body": f"Soak note {step}", "on_display": True})
                api.call("DELETE", f"/api/notes/{n['id']}")
            elif kind == 2:
                api.call("POST", "/api/messages", {"text": f"Hello {step}"})
            elif kind == 3 and step % 30 == 3:
                r = api.call("POST", f"/api/photos/upload?filename=soak{step}.jpg", raw=jpeg(step), ctype="application/octet-stream")
                uploaded.append(r["photo"]["id"])
                if len(uploaded) > 3:
                    api.call("DELETE", f"/api/photos/{uploaded.pop(0)}")
            elif kind == 4 and step % 40 == 4:
                for act in ("internet-down", "internet-up", "tailscale-down", "tailscale-up", "wifi-down", "wifi-up"):
                    urllib.request.urlopen(urllib.request.Request(f"{inst.url}/dev/mock/{act}", method="POST")).read()
                    page.wait_for_timeout(1500)
            elif kind == 5 and step % 20 == 5:
                api.call("POST", "/api/program/show", {"scene_id": random.choice(scenes)["id"], "minutes": 1})
            page.wait_for_timeout(3000)
            if time.time() >= next_sample:
                next_sample += a.sample
                cdp.send("HeapProfiler.collectGarbage")   # measure what is retained, not garbage waiting for collection
                m = {x["name"]: x["value"] for x in cdp.send("Performance.getMetrics")["metrics"]}
                m["Scene"] = page.evaluate("document.querySelector('.scene-wrap > *')?.className ?? ''")
                row = {"t_min": round((time.time() - t0) / 60, 2), "js_heap_mb": round(m["JSHeapUsedSize"] / 1e6, 2),
                       "dom_nodes": int(m["Nodes"]), "listeners": int(m["JSEventListeners"]), "documents": int(m["Documents"]),
                       "backend_mb": round(rss_mb(server_pid(inst)), 1), "data_mb": round(dir_mb(inst.data), 2),
                       "page_errors": len(errors), "scene": str(m["Scene"]).split(" ")[1:3]}
                rows.append(row)
                print(json.dumps(row), flush=True)
        clock_end = on_clock()
        b.close()
    inst.stop()

    with open(out / "soak.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))  # noqa: the scene column is a list, written as text
        w.writeheader()
        w.writerows(rows)
    q = max(1, len(rows) // 4)
    summary = {"minutes": a.minutes, "samples": len(rows), "page_errors": errors[:5],
               "same_screen_start": clock_start, "same_screen_end": clock_end}
    for k in ("js_heap_mb", "dom_nodes", "listeners", "documents", "backend_mb", "data_mb"):
        first = sum(r[k] for r in rows[:q]) / q
        last = sum(r[k] for r in rows[-q:]) / q
        summary[k] = {"first_quarter": round(first, 2), "last_quarter": round(last, 2), "max": max(r[k] for r in rows)}
    (out / "summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
