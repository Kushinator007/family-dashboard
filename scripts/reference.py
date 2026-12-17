"""Run the original FamilyFrame implementation (pi-display-ui, branch `familyframe`) beside this
repo as a read-only **reference instance**, for comparison and visual review in /dev/studio.

Development only (workstation, never the Pi). Nothing from the reference is part of this repo:
it is cloned into ./.reference/ (git-ignored), built there, and run on 127.0.0.1 with simulated
hardware and generated demo content. The source repository is never modified.

    python scripts/reference.py prepare --source <path-or-git-url>   # clone + build the pinned commit (needs Node 20+)
    python scripts/reference.py prepare --commit <sha>                # build another commit (default: PINNED)
    python scripts/reference.py run                                   # 127.0.0.1:8100, Ctrl+C stops
    python scripts/reference.py reset                                 # delete its demo data
    python scripts/reference.py prepare-fixes                         # + a copy with the proposed visual fixes
    python scripts/reference.py run --fixes                           # that copy, on 127.0.0.1:8101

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
# A second, isolated copy of the same commit with the proposed visual fixes applied
# (docs/proposals/patches/familyframe-product.patch). Own backend copy and demo data.
FIXES_SRC = REF / "familyframe-fixes"
PATCH = ROOT / "docs" / "proposals" / "patches" / "familyframe-product.patch"
VARIANTS = {
    "ref": {"src": SRC, "port": PORT, "data": DATA, "creds": CREDS, "log": REF / "reference.log"},
    "fixes": {"src": FIXES_SRC, "port": PORT + 1, "data": REF / "data-fixes", "creds": REF / "demo-admin-fixes.json",
              "log": REF / "reference-fixes.log"},
}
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
    # dev-only: lets its own test suite and tests/integration/test_trust.py run against this pinned clone
    run([str(VPY), "-m", "pip", "install", "-q", "pytest", "httpx2"])
    if not shutil.which("npm"):
        fail("Node.js 20+ (npm) is needed to build the reference frontend on this workstation.")
    say("Building its frontend (npm ci + vite build)")
    run(["npm", "ci", "--no-audit", "--no-fund", "--silent"], cwd=SRC / "frontend")
    run(["npm", "run", "build", "--silent"], cwd=SRC / "frontend")
    say("Ready. Start it with: python scripts/reference.py run")


def _req(method: str, path: str, body: dict | None = None, headers: dict | None = None, port: int = PORT) -> dict:
    req = urllib.request.Request(f"http://{HOST}:{port}{path}", method=method,
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json", **(headers or {})})
    with urllib.request.urlopen(req, timeout=5) as r:
        return json.loads(r.read() or b"{}")


def ensure_demo_admin(v: dict = VARIANTS["ref"]) -> None:
    """Complete first-time setup with a local demo admin so the phone app can sign in."""
    status = _req("GET", "/api/setup/status", port=v["port"])
    if not status.get("has_admin"):
        code = _req("GET", "/dev/display-token", port=v["port"])["setup_code"]
        _req("POST", "/api/setup/admin", {"setup_code": code, **DEMO_ADMIN}, port=v["port"])
        say("Created the demo admin for the reference instance")
    v["creds"].write_text(json.dumps({"port": v["port"], **DEMO_ADMIN}))


def fixes_prepared() -> bool:
    return (FIXES_SRC / "frontend" / "dist" / "display.html").exists()


def prepare_fixes() -> None:
    """Second worktree of the clone at the pinned commit, with the visual-fixes patch applied and built."""
    if not (SRC / ".git").exists():
        fail("Prepare the reference first: python scripts/reference.py prepare --source <path-or-git-url>")
    if not FIXES_SRC.exists():
        run(["git", "-C", str(SRC), "worktree", "add", "-q", "--detach", str(FIXES_SRC), PINNED])
    else:
        run(["git", "-C", str(FIXES_SRC), "checkout", "-q", "--force", "--detach", PINNED])
    # Normalise line endings (a Windows checkout may have turned the patch into CRLF).
    lf_patch = REF / "familyframe-visual-fixes.lf.patch"
    lf_patch.write_bytes(PATCH.read_bytes().replace(b"\r\n", b"\n"))
    run(["git", "-C", str(FIXES_SRC), "apply", str(lf_patch)])
    say("Building the patched frontend (npm ci + vite build)")
    run(["npm", "ci", "--no-audit", "--no-fund", "--silent"], cwd=FIXES_SRC / "frontend")
    run(["npm", "run", "build", "--silent"], cwd=FIXES_SRC / "frontend")
    say("Ready. python scripts/dev.py --reference now also runs it on port " + str(VARIANTS["fixes"]["port"]))


def start(quiet: bool = False, variant: str = "ref") -> subprocess.Popen:
    v = VARIANTS[variant]
    if not VPY.exists() or not (v["src"] / "frontend" / "dist" / "display.html").exists():
        fail("Not prepared. Run: python scripts/reference.py prepare --source <path-or-git-url>"
             + (" then: python scripts/reference.py prepare-fixes" if variant == "fixes" else ""))
    if head() != PINNED:
        say(f"WARNING: reference is at {head()[:12]}, not the pinned {PINNED[:12]}. "
            "Run: python scripts/reference.py prepare")
    v["data"].mkdir(parents=True, exist_ok=True)
    # Each variant runs its own backend: the fixes copy also changes a few backend files (preview session, memories,
    # weather contract, widget validation). Both use the pinned clone's venv.
    env = dict(os.environ, FF_ENV="dev", FF_DEMO="1", FF_HARDWARE="mock", FF_HOST=HOST, FF_PORT=str(v["port"]),
               FF_DATA_DIR=str(v["data"]), FF_FRONTEND_DIR=str(v["src"] / "frontend" / "dist"),
               PYTHONPATH=str(v["src"] / "backend"), PYTHONUNBUFFERED="1")
    log = open(v["log"], "w")
    # reference_serve.py = `python -m familyframe` + allow framing by the dev studio (see that file)
    proc = subprocess.Popen([str(VPY), str(ROOT / "scripts" / "reference_serve.py")], cwd=v["src"] / "backend", env=env,
                            stdout=log, stderr=subprocess.STDOUT, start_new_session=not WINDOWS)
    for _ in range(150):
        if proc.poll() is not None:
            fail(f"reference exited early; see {v['log']}")
        try:
            _req("GET", "/api/health", port=v["port"])
            break
        except (urllib.error.URLError, OSError):
            time.sleep(0.2)
    else:
        proc.kill()
        fail("reference did not answer /api/health within 30 s")
    ensure_demo_admin(v)
    if not quiet:
        say(f"Running on http://{HOST}:{v['port']}  (display: /display  phone: /app/)")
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
    for v in VARIANTS.values():
        shutil.rmtree(v["data"], ignore_errors=True)
        v["creds"].unlink(missing_ok=True)
    say("Reference demo data deleted; it is regenerated on the next run.")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("--source", help="path or git URL of the original repository (needed for the first clone)")
    p.add_argument("--commit", default=PINNED, help=f"commit to build (default: the pinned {PINNED[:7]})")
    r = sub.add_parser("run")
    r.add_argument("--fixes", action="store_true", help="run the copy with the proposed visual fixes (port 8101)")
    sub.add_parser("reset")
    sub.add_parser("prepare-fixes")
    args = ap.parse_args()
    if args.cmd == "prepare":
        if not args.source and not (SRC / ".git").exists():
            fail("First time: pass --source <path-or-git-url> of the original FamilyFrame repository.")
        prepare(args.source or "existing clone", args.commit)
    elif args.cmd == "reset":
        reset()
    elif args.cmd == "prepare-fixes":
        prepare_fixes()
    else:
        proc = start(variant="fixes" if args.fixes else "ref")
        try:
            while proc.poll() is None:
                time.sleep(0.5)
        except KeyboardInterrupt:
            pass
        finally:
            stop_proc(proc)


if __name__ == "__main__":
    main()
