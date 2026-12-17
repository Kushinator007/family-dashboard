"""Migration rehearsal for the staged FamilyFrame migrations (integration/migrations, 009+).

Never touches a live database. Two uses:

    python -m integration.rehearsal                       # synthetic v0.10 database (made-up data)
    python -m integration.rehearsal --backup PATH.db      # a COPY of a backup Anton chose to provide

With --backup the file is opened read-only and copied into a temporary folder; only the copy is
migrated. The report lists row counts, whether every pre-existing value survived unchanged,
PRAGMA integrity_check / foreign_key_check, and whether v0.10 still starts on the result.
"""
from __future__ import annotations

import argparse
import contextlib
import os
import shutil
import sqlite3
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STAGED = Path(__file__).resolve().parent / "migrations"
PRODUCTION_VERSION = 8           # main @ df415a5 (v0.10.0)


# ------------------------------------------------------------------ running migrations
@contextlib.contextmanager
def database(path: Path | str):
    """Point app.db at `path` for the duration (the app reads DASHBOARD_DB on every connect)."""
    old = os.environ.get("DASHBOARD_DB")
    os.environ["DASHBOARD_DB"] = str(path)
    try:
        yield
    finally:
        if old is None:
            os.environ.pop("DASHBOARD_DB", None)
        else:
            os.environ["DASHBOARD_DB"] = old


@contextlib.contextmanager
def migrations_dir(*sources: Path, upto: int | None = None):
    """Run app.db.migrate() (the production runner, unchanged) over several migration folders."""
    from app import db
    tmp = Path(tempfile.mkdtemp(prefix="ff-migrations-"))
    for src in sources:
        for f in src.glob("[0-9][0-9][0-9]_*.sql"):
            if upto is None or int(f.name[:3]) <= upto:
                shutil.copy2(f, tmp / f.name)
    old = db.MIGRATIONS_DIR
    db.MIGRATIONS_DIR = tmp
    try:
        yield tmp
    finally:
        db.MIGRATIONS_DIR = old
        shutil.rmtree(tmp, ignore_errors=True)


def migrate(path: Path | str, staged: bool = True) -> int:
    from app import db
    # The FamilyFrame migrations now live in app/migrations (010-014, adopted 2026-12-17); "not staged" means
    # the v0.10 schema (PRODUCTION_VERSION), which the rehearsal starts from.
    sources = (db.MIGRATIONS_DIR, STAGED) if staged else (db.MIGRATIONS_DIR,)
    with database(path), migrations_dir(*sources, upto=None if staged else PRODUCTION_VERSION):
        return db.migrate()


# ------------------------------------------------------------------ synthetic v0.10 database
PASSWORDS = {"Parent A": "kitchen-table-42", "Parent B": "garden-gate-17", "Kid": "blue-bike-9",
             "Helper": "admin-only-7"}


def make_v8_fixture(path: Path, media_dir: Path | None = None) -> dict:
    """A v0.10 database with every kind of row the Pi holds. Made-up names and values only."""
    from app import auth

    def day(n: int) -> str:
        return (date.today() + timedelta(days=n)).isoformat()

    assert migrate(path, staged=False) == PRODUCTION_VERSION
    con = sqlite3.connect(path)
    con.execute("PRAGMA foreign_keys = ON")
    ids = {}
    for name, role, color in (("Parent A", "family", "#4f8cc9"), ("Parent B", "family", "#c94f7c"),
                              ("Kid", "family", "#4fc98a"), ("Helper", "admin", "#888888")):
        cur = con.execute("INSERT INTO users (name, role, color, password_hash, created_at) VALUES (?,?,?,?,?)",
                          (name, role, color, auth.hash_password(PASSWORDS[name]), "2026-11-01T08:00:00Z"))
        ids[name] = cur.lastrowid
    tokens = {"Parent A": auth.create_session(con, ids["Parent A"]),
              "Parent B": auth.create_session(con, ids["Parent B"])}
    t = """INSERT INTO tasks (title, notes, due_date, due_time, assignee_user_id, created_by, completed_at,
           completed_by, created_at, updated_at, deleted_at, repeat, next_id, snooze_until, show_from, important)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)"""
    rows = [
        ("Buy milk", "", None, None, None, ids["Parent A"], None, None, "2026-12-01T09:00:00Z",
         "2026-12-01T09:00:00Z", None, "", None, None, None, 0),
        ("Dentist", "Bring the card", day(2), "15:30", ids["Kid"], ids["Parent B"], None, None,
         "2026-12-02T10:00:00Z", "2026-12-02T10:00:00Z", None, "", None, "2026-12-16T12:00:00Z", 2, 1),
        ("Old idea", "", None, None, None, ids["Parent A"], None, None, "2026-11-20T10:00:00Z",
         "2026-11-21T10:00:00Z", "2026-11-21T10:00:00Z", "", None, None, None, 0),
    ]
    for r in rows:
        con.execute(t, r)
    # A ticked weekly reminder and the next copy it created (next_id chain).
    nxt = con.execute(t, ("Bins out", "", day(5), "19:00", None, ids["Parent B"], None, None,
                          "2026-12-14T19:05:00Z", "2026-12-14T19:05:00Z", None, "weekly", None, None, 0, 0)).lastrowid
    con.execute(t, ("Bins out", "", day(-2), "19:00", None, ids["Parent B"], "2026-12-14T19:05:00Z",
                    ids["Parent A"], "2026-12-07T19:05:00Z", "2026-12-14T19:05:00Z", None, "weekly", nxt, None, 0, 0))
    e = """INSERT INTO events (title, notes, starts_at, ends_at, all_day, owner_user_id, created_by, created_at,
           updated_at, deleted_at) VALUES (?,?,?,?,?,?,?,?,?,?)"""
    con.execute(e, ("School concert", "Hall B", day(1) + "T18:00", day(1) + "T19:30", 0, ids["Kid"],
                    ids["Parent A"], "2026-12-01T08:00:00Z", "2026-12-01T08:00:00Z", None))
    con.execute(e, ("Grandma visits", "", day(3), None, 1, None, ids["Parent B"],
                    "2026-12-03T08:00:00Z", "2026-12-03T08:00:00Z", None))
    con.execute(e, ("Call plumber", "", day(2) + "T09:00", None, 0, ids["Parent A"], ids["Parent A"],
                    "2026-12-04T08:00:00Z", "2026-12-04T08:00:00Z", None))
    con.execute(e, ("Cancelled", "", day(4) + "T10:00", None, 0, None, ids["Parent A"],
                    "2026-12-04T08:00:00Z", "2026-12-05T08:00:00Z", "2026-12-05T08:00:00Z"))
    con.execute("INSERT INTO calendar_sync (source, label, color, last_ok_at, last_error) VALUES (?,?,?,?,?)",
                ("GOOGLE_ICAL_URL_1", "Work", "#0b8043", "2026-12-16T07:45:00Z", None))
    con.execute("INSERT INTO calendar_sync (source, label, color, last_ok_at, last_error) VALUES (?,?,?,?,?)",
                ("GOOGLE_ICAL_URL_2", "School", "#8e24aa", None, "timed out"))
    # Recurring Google events arrive expanded, one row per occurrence (calsync, 30 days ahead).
    for i, day in enumerate((day(0), day(7), day(14))):
        con.execute("INSERT INTO calendar_cache (source, uid, title, starts_at, ends_at, all_day) VALUES (?,?,?,?,?,?)",
                    ("GOOGLE_ICAL_URL_1", f"standup-{i}@example.invalid", "Weekly planning",
                     f"{day}T09:00", f"{day}T09:30", 0))
    files = []
    for i, (fit, w, h) in enumerate((("fit", 1280, 800), ("fill", 800, 1280))):
        name = f"{'ab' * 11}{i:02d}.jpg"                # production names: 24 hex + .jpg
        con.execute("INSERT INTO photos (filename, width, height, uploaded_by, created_at, fit) VALUES (?,?,?,?,?,?)",
                    (name, w, h, ids["Parent A"], f"2026-12-0{i + 1}T12:00:00Z", fit))
        files.append(name)
        if media_dir:
            for sub in ("photos", "thumbs"):
                (media_dir / sub).mkdir(parents=True, exist_ok=True)
                (media_dir / sub / name).write_bytes(b"\xff\xd8synthetic-" + name.encode() + sub.encode())
    for k, v in (("night_enabled", "1"), ("night_start", "21:30"), ("night_end", "06:45"),
                 ("weather_place", "Example Town"), ("weather_lat", "10.5"), ("weather_lon", "-20.25"),
                 ("units", "C"), ("photo_minutes", "15"), ("night_dim", "95")):
        con.execute("INSERT INTO settings (key, value) VALUES (?, ?)", (k, v))
    con.execute("INSERT INTO weather_cache (id, fetched_at, data, error) VALUES (1, ?, ?, NULL)",
                ("2026-12-16T07:30:00Z", '{"now": {"temp": 3.5, "code": 3}}'))
    for who, action, target in (("Parent A", "task.create", "1"), ("Kid", "task.complete", "4"),
                                (None, "photo.upload", "1")):
        con.execute("INSERT INTO audit_log (at, user_id, source, action, target) VALUES (?,?,?,?,?)",
                    ("2026-12-10T10:00:00Z", ids.get(who), "phone", action, target))
    con.commit()
    con.close()
    return {"user_ids": ids, "tokens": tokens, "photos": files}


# ------------------------------------------------------------------ comparing
V8_TABLES = ("users", "sessions", "tasks", "audit_log", "events", "calendar_cache", "calendar_sync",
             "photos", "settings", "weather_cache")


def snapshot(path: Path | str, tables=V8_TABLES, columns: dict[str, list[str]] | None = None) -> dict:
    """{table: (columns, sorted rows)}; with `columns`, only those columns (pre-migration set)."""
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    out = {}
    for tname in tables:
        cols = columns[tname] if columns else [r[1] for r in con.execute(f"PRAGMA table_info({tname})")]
        q = f"SELECT {', '.join(cols)} FROM {tname} ORDER BY rowid"
        out[tname] = (cols, con.execute(q).fetchall())
    con.close()
    return out


def health(path: Path | str) -> dict:
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        return {"version": con.execute("PRAGMA user_version").fetchone()[0],
                "integrity": con.execute("PRAGMA integrity_check").fetchone()[0],
                "foreign_key_errors": len(con.execute("PRAGMA foreign_key_check").fetchall())}
    finally:
        con.close()


def backup(src: Path | str, dst: Path | str) -> None:
    """Online-safe copy, as scripts/backup.sh does with sqlite3 .backup."""
    s = sqlite3.connect(f"file:{src}?mode=ro", uri=True)
    d = sqlite3.connect(dst)
    try:
        s.backup(d)
    finally:
        s.close()
        d.close()


def rehearse(source: Path | None) -> dict:
    work = Path(tempfile.mkdtemp(prefix="ff-rehearsal-"))
    db_path = work / "dashboard.db"
    if source:
        backup(source, db_path)            # source opened read-only; only the copy is migrated
    else:
        make_v8_fixture(db_path, work)
    before = health(db_path)
    if before["version"] != PRODUCTION_VERSION:
        return {"error": f"expected schema v{PRODUCTION_VERSION}, found v{before['version']}", "work": str(work)}
    snap = snapshot(db_path)
    pre_backup = work / "pre-migration.db"
    backup(db_path, pre_backup)
    version = migrate(db_path)
    again = migrate(db_path)               # a second start must change nothing
    after = snapshot(db_path, columns={t: c for t, (c, _) in snap.items()})
    changed = [t for t in snap if snap[t][1] != after[t][1]]
    con = sqlite3.connect(db_path)
    counts = {t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in V8_TABLES}
    calendars = con.execute("SELECT name, source, read_only FROM calendars ORDER BY id").fetchall()
    con.close()
    return {"work": str(work), "before": before, "after": health(db_path), "version": version,
            "second_start_version": again, "tables_with_changed_values": changed, "rows": counts,
            "calendars": calendars, "pre_migration_backup": str(pre_backup)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--backup", type=Path, help="a COPY of a production backup (never the live database)")
    args = ap.parse_args(argv)
    if args.backup and any("/var/lib/family-dashboard/" in p for p in (args.backup.as_posix(), args.backup.resolve().as_posix())):
        print("Refusing: give a copy of a backup, not the live database.", file=sys.stderr)
        return 2
    sys.path.insert(0, str(ROOT))
    r = rehearse(args.backup)
    for k, v in r.items():
        print(f"{k:28} {v}")
    ok = (not r.get("error") and r["after"]["integrity"] == "ok" and not r["after"]["foreign_key_errors"]
          and not r["tables_with_changed_values"] and r["version"] == r["second_start_version"])
    print("RESULT", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
