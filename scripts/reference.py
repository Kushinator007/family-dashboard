"""Run the original FamilyFrame implementation (pi-display-ui, branch `familyframe`) beside this
repo as a read-only **reference instance**, for comparison and visual review in /dev/studio.

Development only (workstation, never the Pi). Nothing from the reference is part of this repo:
it is cloned into ./.reference/ (git-ignored), built there, and run on 127.0.0.1 with simulated
hardware and generated demo content. The source repository is never modified.

    python scripts/reference.py prepare --source <path-or-git-url>   # clone + build the pinned commit (needs Node 20+)
    python scripts/reference.py prepare --commit <sha>                # build another commit (default: PINNED)
    python scripts/reference.py run                                   # 127.0.0.1:8100, Ctrl+C stops
    python scripts/reference.py reset                                 # delete its demo data

`scripts/dev.py --reference` runs it together with the dev server.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REF = ROOT / ".reference"
SRC = REF / "familyframe"
DATA = REF / "data"
CREDS = REF / "demo-admin.json"
BRANCH = "familyframe"
# The original FamilyFrame commit that the reference, the screenshots and docs/proposals/INTEGRATION-PLAN.md
# are based on. Change it deliberately (and re-run prepare) when the original moves on.
PINNED = "0700ccc032497e554f7903369c1ce158342f6b51"
HOST = "127.0.0.1"
PORT = int(os.environ.get("FF_REFERENCE_PORT", "8100"))
WINDOWS = os.name == "nt"
VPY = SRC / ".venv" / ("Scripts/python.exe" if WINDOWS else "bin/python")
# Local, throwaway demo login for the reference instance's generated data. Not a real account.
DEMO_ADMIN = {"username": "demo", "password": "demo-frame-2026", "display_name": "Demo Admin"}


def say(msg: str) -> None:
    print(f"[reference] {msg}", flush=True)


def fail(msg: str) -> None:
    print(f"[reference] ERROR: {msg}", file=sys.stderr, flush=True)
    sys.exit(1)


def run(cmd: list[str], cwd: Path | None = None) -> None:
    exe = shutil.which(cmd[0]) or cmd[0]  # resolves npm.cmd on Windows
    r = subprocess.run([exe, *cmd[1:]], cwd=cwd)
    if r.returncode:
        fail(f"command failed: {' '.join(cmd)}")


def head() -> str:
    out = subprocess.run(["git", "-C", str(SRC), "rev-parse", "HEAD"], capture_output=True, text=True)
    return out.stdout.strip()


def prepare(source: str, commit: str = PINNED) -> None:
    REF.mkdir(exist_ok=True)
    if (SRC / ".git").exists():
        say(f"Updating {SRC} from its origin ({source} at clone time)")
        run(["git", "-C", str(SRC), "fetch", "-q", "origin", BRANCH])
    else:
        say(f"Cloning {source} (branch {BRANCH}) into {SRC}")
        run(["git", "clone", "-q", "--branch", BRANCH, source, str(SRC)])
    run(["git", "-C", str(SRC), "checkout", "-q", "--detach", commit])
    say(f"Reference at commit {head()[:12]}" + (" (pinned)" if head() == PINNED else " (NOT the pinned commit)"))
    if not VPY.exists():
        run([sys.executable, "-m", "venv", str(SRC / ".venv")])
    say("Installing its backend requirements into its own venv")
    run([str(VPY), "-m", "pip", "install", "-q", "-r", str(SRC / "backend" / "requirements.txt")])
    if not shutil.which("npm"):
        fail("Node.js 20+ (npm) is needed to build the reference frontend on this workstation.")
    say("Building its frontend (npm ci + vite build)")
    run(["npm", "ci", "--no-audit", "--no-fund", "--silent"], cwd=SRC / "frontend")
    run(["npm", "run", "build", "--silent"], cwd=SRC / "frontend")
    say("Ready. Start it with: python scripts/reference.py run")


def _req(method: str, path: str, body: dict | None = None, headers: dict | None = None) -> dict:
    req = urllib.request.Request(f"http://{HOST}:{PORT}{path}", method=method,
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json", **(headers or {})})
    with urllib.request.urlopen(req, timeout=5) as r:
        return json.loads(r.read() or b"{}")


def ensure_demo_admin() -> None:
    """Complete first-time setup with a local demo admin so the phone app can sign in."""
    status = _req("GET", "/api/setup/status")
    if not status.get("has_admin"):
        code = _req("GET", "/dev/display-token")["setup_code"]
        _req("POST", "/api/setup/admin", {"setup_code": code, **DEMO_ADMIN})
        say("Created the demo admin for the reference instance")
    CREDS.write_text(json.dumps({"port": PORT, **DEMO_ADMIN}))


def start(quiet: bool = False) -> subprocess.Popen:
    if not VPY.exists() or not (SRC / "frontend" / "dist" / "display.html").exists():
        fail("Not prepared. Run: python scripts/reference.py prepare --source <path-or-git-url>")
    if head() != PINNED:
        say(f"WARNING: reference is at {head()[:12]}, not the pinned {PINNED[:12]}. "
            "Run: python scripts/reference.py prepare")
    DATA.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, FF_ENV="dev", FF_DEMO="1", FF_HARDWARE="mock", FF_HOST=HOST, FF_PORT=str(PORT),
               FF_DATA_DIR=str(DATA), PYTHONPATH=str(SRC / "backend"), PYTHONUNBUFFERED="1")
    log = open(REF / "reference.log", "w")
    # reference_serve.py = `python -m familyframe` + allow framing by the dev studio (see that file)
    proc = subprocess.Popen([str(VPY), str(ROOT / "scripts" / "reference_serve.py")], cwd=SRC / "backend", env=env,
                            stdout=log, stderr=subprocess.STDOUT, start_new_session=not WINDOWS)
    for _ in range(150):
        if proc.poll() is not None:
            fail(f"reference exited early; see {REF / 'reference.log'}")
        try:
            _req("GET", "/api/health")
            break
        except (urllib.error.URLError, OSError):
            time.sleep(0.2)
    else:
        proc.kill()
        fail("reference did not answer /api/health within 30 s")
    ensure_demo_admin()
    if not quiet:
        say(f"Running on http://{HOST}:{PORT}  (display: /display  phone: /app/)")
        say(f"Demo sign-in: {DEMO_ADMIN['username']} / {DEMO_ADMIN['password']}")
    return proc


def stop_proc(proc: subprocess.Popen) -> None:
    if proc.poll() is None:
        if WINDOWS:
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True)
        else:
            proc.terminate()
            proc.wait(10)


def reset() -> None:
    shutil.rmtree(DATA, ignore_errors=True)
    CREDS.unlink(missing_ok=True)
    say("Reference demo data deleted; it is regenerated on the next run.")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("--source", help="path or git URL of the original repository (needed for the first clone)")
    p.add_argument("--commit", default=PINNED, help=f"commit to build (default: the pinned {PINNED[:7]})")
    sub.add_parser("run")
    sub.add_parser("reset")
    args = ap.parse_args()
    if args.cmd == "prepare":
        if not args.source and not (SRC / ".git").exists():
            fail("First time: pass --source <path-or-git-url> of the original FamilyFrame repository.")
        prepare(args.source or "existing clone", args.commit)
    elif args.cmd == "reset":
        reset()
    else:
        proc = start()
        try:
            while proc.poll() is None:
                time.sleep(0.5)
        except KeyboardInterrupt:
            pass
        finally:
            stop_proc(proc)


if __name__ == "__main__":
    main()
