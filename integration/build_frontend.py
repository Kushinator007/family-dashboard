"""Reproducible build of the FamilyFrame Svelte frontend (decision I2: built on a workstation, Node never on the Pi).

Builds from the lockfile (`npm ci`), then writes `dist/MANIFEST.json`: every file with its size and SHA-256, plus the
source commit and the Node and npm versions. `--verify` rebuilds into a temporary copy and fails if any byte differs,
which shows that the committed or released `dist/` can be recreated from source. `--check DIST` compares an existing
`dist/` (e.g. one unpacked on the Pi) with its manifest, no Node needed.

Workstation (Mac or Windows):
    python -m integration.build_frontend                  # build .reference/familyframe-fixes/frontend
    python -m integration.build_frontend --verify         # build twice, compare
    python -m integration.build_frontend --pack out.tar.gz
Pi (no Node): python3 -m integration.build_frontend --check /opt/family-dashboard/frontend/dist
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SRC = ROOT / ".reference" / "familyframe-fixes" / "frontend"
SKIP = {"MANIFEST.json"}


def sh(cmd: list[str], cwd: Path) -> str:
    exe = shutil.which(cmd[0]) or cmd[0]
    r = subprocess.run([exe, *cmd[1:]], cwd=cwd, capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"{' '.join(cmd)} failed in {cwd}:\n{r.stdout[-2000:]}\n{r.stderr[-2000:]}")
    return r.stdout.strip()


def files_of(dist: Path) -> dict[str, dict]:
    out = {}
    for f in sorted(p for p in dist.rglob("*") if p.is_file() and p.name not in SKIP):
        data = f.read_bytes()
        out[f.relative_to(dist).as_posix()] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    return out


def build(src: Path) -> dict:
    sh(["npm", "ci", "--no-audit", "--no-fund", "--silent"], src)
    sh(["npm", "run", "build", "--silent"], src)
    commit = subprocess.run(["git", "-C", str(src), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    dirty = bool(subprocess.run(["git", "-C", str(src), "status", "--porcelain", "--", "."], capture_output=True,
                                text=True).stdout.strip())
    manifest = {"source_commit": commit, "source_has_uncommitted_changes": dirty,
                "node": sh(["node", "--version"], src), "npm": sh(["npm", "--version"], src),
                "files": files_of(src / "dist")}
    (src / "dist" / "MANIFEST.json").write_text(json.dumps(manifest, indent=1, sort_keys=True) + "\n")
    return manifest


def check(dist: Path) -> list[str]:
    """Differences between a dist folder and its MANIFEST.json (empty = identical)."""
    m = json.loads((dist / "MANIFEST.json").read_text())["files"]
    have = files_of(dist)
    problems = [f"missing {k}" for k in m if k not in have]
    problems += [f"unexpected {k}" for k in have if k not in m]
    problems += [f"changed {k}" for k in m if k in have and have[k] != m[k]]
    return problems


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--src", type=Path, default=DEFAULT_SRC, help="frontend folder (has package-lock.json)")
    ap.add_argument("--verify", action="store_true", help="build a second time in a temporary copy and compare")
    ap.add_argument("--pack", type=Path, help="also write dist/ as a .tar.gz with fixed timestamps")
    ap.add_argument("--check", type=Path, metavar="DIST", help="only compare DIST with its MANIFEST.json")
    a = ap.parse_args()
    if a.check:
        problems = check(a.check)
        print("\n".join(problems) or f"{a.check}: matches its manifest")
        sys.exit(1 if problems else 0)

    first = build(a.src)
    print(f"built {len(first['files'])} files, node {first['node']}, source {first['source_commit'][:12]}"
          f"{' (+ uncommitted changes)' if first['source_has_uncommitted_changes'] else ''}")
    if a.verify:
        with tempfile.TemporaryDirectory(prefix="ff-build-") as tmp:
            copy = Path(tmp) / "frontend"
            shutil.copytree(a.src, copy, ignore=shutil.ignore_patterns("node_modules", "dist"))
            second = build(copy)
        diff = sorted(k for k in set(first["files"]) | set(second["files"]) if first["files"].get(k) != second["files"].get(k))
        if diff:
            sys.exit("NOT reproducible, differing files:\n  " + "\n  ".join(diff))
        print("reproducible: a clean second build is byte-identical")
    if a.pack:
        dist = a.src / "dist"
        with tarfile.open(a.pack, "w:gz") as t:
            for f in sorted(p for p in dist.rglob("*") if p.is_file()):
                info = t.gettarinfo(str(f), arcname=f"dist/{f.relative_to(dist).as_posix()}")
                info.mtime, info.uid, info.gid, info.uname, info.gname, info.mode = 0, 0, 0, "", "", 0o644
                with open(f, "rb") as fh:
                    t.addfile(info, fh)
        print(f"packed {a.pack}")


if __name__ == "__main__":
    main()
