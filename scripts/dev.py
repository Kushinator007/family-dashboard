"""Start the local development environment (Mac, Windows or Linux workstation).

    python scripts/dev.py            # start, Ctrl+C to stop
    python scripts/dev.py --open     # also open the dev landing page
    python scripts/dev.py --stop     # stop one started in another terminal
    python scripts/dev.py --reference  # also run the original FamilyFrame for comparison
    python scripts/dev.py --reset-demo # start from fresh demo data

What it does: checks Python, creates ./.venv and installs requirements-dev.txt
if needed (nothing global), starts the dev wrapper (app.dev.server: the production
app plus /dev tools) on 127.0.0.1 with auto-reload, using the demo database in
.devdata/ (seeded on first start), waits for /healthz, prints the URLs. Standard
library only. Never use this on the Pi.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import signal
import socket
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VENV = ROOT / ".venv"
WINDOWS = os.name == "nt"
VPY = VENV / ("Scripts/python.exe" if WINDOWS else "bin/python")
PIDFILE = VENV / "dev-server.pid"
LOGFILE = VENV / "dev-server.log"
HOST = "127.0.0.1"


def fail(msg: str) -> None:
    print(f"\n[dev] ERROR: {msg}", file=sys.stderr)
    sys.exit(1)


def ensure_venv() -> None:
    if sys.version_info < (3, 10):
        fail(f"Python 3.10+ needed, found {sys.version.split()[0]}.")
    if not VPY.exists():
        print("[dev] Creating .venv ...")
        subprocess.run([sys.executable, "-m", "venv", str(VENV)], check=True)
    reqs = b"".join((ROOT / f).read_bytes() for f in ("requirements.txt", "requirements-dev.txt"))
    digest = hashlib.sha256(reqs).hexdigest()
    stamp = VENV / ".dev-requirements.sha256"
    if not stamp.exists() or stamp.read_text().strip() != digest:
        print("[dev] Installing requirements-dev.txt into .venv ...")
        r = subprocess.run([str(VPY), "-m", "pip", "install", "-q", "-r", str(ROOT / "requirements-dev.txt")])
        if r.returncode:
            fail("pip install failed (see output above).")
        stamp.write_text(digest)


def port_in_use(port: int) -> bool:
    with socket.socket() as s:
        return s.connect_ex((HOST, port)) == 0


def wait_healthy(url: str, proc: subprocess.Popen, timeout: float = 30) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        if proc.poll() is not None:
            return False
        try:
            with urllib.request.urlopen(url + "/healthz", timeout=1) as r:
                if r.status == 200:
                    return True
        except OSError:
            time.sleep(0.3)
    return False


def kill_tree(pid: int) -> None:
    if WINDOWS:  # uvicorn --reload runs a child worker; take the whole tree
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(pid)], capture_output=True)
    else:
        try:
            os.killpg(pid, signal.SIGTERM)
        except ProcessLookupError:
            pass


def stop() -> None:
    if not PIDFILE.exists():
        print("[dev] No running dev server recorded.")
        return
    pids = [int(p) for p in PIDFILE.read_text().split()]
    for pid in pids:
        kill_tree(pid)
    PIDFILE.unlink(missing_ok=True)
    print(f"[dev] Stopped dev server (pids {', '.join(map(str, pids))}).")


def main() -> None:
    ap = argparse.ArgumentParser(description="Family Dashboard development environment")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--open", action="store_true", help="open the dev landing page in a browser")
    ap.add_argument("--no-reload", action="store_true", help="don't restart on code changes")
    ap.add_argument("--stop", action="store_true", help="stop a dev server started by this script")
    ap.add_argument("--reference", action="store_true",
                    help="also run the original FamilyFrame (scripts/reference.py) on 127.0.0.1:8100")
    ap.add_argument("--reset-demo", action="store_true", help="replace the dev database with fresh demo data")
    ap.add_argument("--lan", action="store_true", help=argparse.SUPPRESS)
    args = ap.parse_args()

    if args.stop:
        return stop()
    if args.lan:
        fail("LAN access is not available. CLAUDE.md forbids running a dev server on a network interface.\n"
             "Test on a real phone against the Pi (Caddy HTTPS); see docs/proposals/SECURITY-REVIEW.md.")

    ensure_venv()
    if port_in_use(args.port):
        fail(f"Port {args.port} on {HOST} is already in use. Stop that process, run "
             f"'python scripts/dev.py --stop', or pick another port with --port.")

    url = f"http://{HOST}:{args.port}"
    devdata = ROOT / ".devdata"
    if args.reset_demo:
        for f in devdata.glob("dashboard.db*"):
            f.unlink()
        for sub in ("photos", "thumbs"):
            for f in (devdata / sub).glob("*"):
                f.unlink()
        print("[dev] Demo data removed; it is re-created on start.")
    # The dev database, never the Pi's. app.dev.demo refuses to seed anything outside .devdata/.
    env = dict(os.environ, DASHBOARD_DB=str(devdata / "dashboard.db"), PYTHONUNBUFFERED="1")
    env.pop("DASHBOARD_PHOTOS", None)
    cmd = [str(VPY), "-m", "uvicorn", "app.dev.server:app", "--host", HOST, "--port", str(args.port)]
    if not args.no_reload:
        cmd += ["--reload", "--reload-dir", "app"]
    log = open(LOGFILE, "w")
    proc = subprocess.Popen(cmd, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT,
                            start_new_session=not WINDOWS)
    PIDFILE.write_text(str(proc.pid))

    if not wait_healthy(url, proc):
        kill_tree(proc.pid)
        PIDFILE.unlink(missing_ok=True)
        log.close()
        fail("The app did not start. Last log lines:\n" + "\n".join(LOGFILE.read_text().splitlines()[-20:]))

    ref_proc = fix_proc = None
    if args.reference:
        sys.path.insert(0, str(ROOT / "scripts"))
        import reference  # noqa: PLC0415 - dev-only helper next to this script

        if args.reset_demo:
            reference.reset()
        ref_proc = reference.start(quiet=True)
        if reference.fixes_prepared():
            fix_proc = reference.start(quiet=True, variant="fixes")
        PIDFILE.write_text(" ".join(str(p.pid) for p in (proc, ref_proc, fix_proc) if p))
    ref_lines = (f"      Original (ref)      http://{HOST}:{reference.PORT}/display  and  /app/"
                 f"  (sign in: {reference.DEMO_ADMIN['username']} / {reference.DEMO_ADMIN['password']})\n"
                 if ref_proc else "")
    if fix_proc:
        ref_lines += f"      Original + fixes    http://{HOST}:{reference.PORT + 1}/display  (proposed visual fixes)\n"
    from importlib import import_module  # noqa: PLC0415
    sys.path.insert(0, str(ROOT))
    try:
        demo_pw = import_module("app.dev.demo").DEMO_PASSWORD
    except Exception:  # noqa: BLE001 - only for the banner
        demo_pw = "(see docs/DEVELOPMENT.md)"
    print(f"""
[dev] Family Dashboard is running (development mode, demo data, simulated hardware)
      Studio              {url}/dev/studio      <- start here
      Dev home            {url}/dev
      Design directions   {url}/dev/directions
      Interface gallery   {url}/dev/gallery
      Touchscreen sim     {url}/dev/simulator
      Kiosk display       {url}/display
      Phone pages         {url}/dev/login/Alex?next=/tasks   (demo users Alex, Sam, Robin, Admin; password {demo_pw})
{ref_lines}      Log file            {LOGFILE}
      Demo database       {devdata / "dashboard.db"}
[dev] Bound to {HOST} only. Press Ctrl+C to stop.
""", flush=True)
    if args.open:
        webbrowser.open(url + "/dev")
    try:
        while proc.poll() is None:
            time.sleep(0.5)
        if not PIDFILE.exists():
            print("[dev] Stopped from another terminal (--stop).")
            return
        fail(f"The app exited with code {proc.returncode}. See {LOGFILE}.")
    except KeyboardInterrupt:
        print("\n[dev] Stopping ...")
    finally:
        if proc.poll() is None:
            kill_tree(proc.pid)
        for p in (ref_proc, fix_proc):
            if p and p.poll() is None:
                kill_tree(p.pid)
        PIDFILE.unlink(missing_ok=True)
        log.close()


if __name__ == "__main__":
    main()
