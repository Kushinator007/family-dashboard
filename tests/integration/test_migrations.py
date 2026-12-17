"""Staged FamilyFrame migrations (integration/migrations, decision I1) against the real v0.10 schema.

Synthetic data only. Covers: clean install, upgrade from v0.10 with every value preserved,
repeated start, interrupted migration (exception and a killed process), backup + restore,
and running v0.10 itself on the migrated database (code rollback without restoring data).
"""
import shutil
import sqlite3
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import auth
from integration import rehearsal as R

ROOT = Path(__file__).resolve().parents[2]
TARGET = 14


@pytest.fixture
def v8(tmp_path):
    path = tmp_path / "dashboard.db"
    info = R.make_v8_fixture(path, tmp_path)
    return path, info


def test_clean_install_reaches_target(tmp_path):
    path = tmp_path / "dashboard.db"
    assert R.migrate(path) == TARGET
    h = R.health(path)
    assert h == {"version": TARGET, "integrity": "ok", "foreign_key_errors": 0}
    con = sqlite3.connect(path)
    tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"users", "tasks", "scenes", "schedules", "lists", "list_items", "notes", "albums",
            "pairing_codes", "calendars", "messages", "overrides"} <= tables
    assert con.execute("SELECT id, name, source FROM calendars").fetchall() == [(1, "Family", "local")]


def test_upgrade_preserves_every_existing_value(v8):
    path, _ = v8
    before = R.snapshot(path)
    assert R.migrate(path) == TARGET
    after = R.snapshot(path, columns={t: c for t, (c, _) in before.items()})
    for table in before:
        assert after[table][1] == before[table][1], table       # ids, timestamps, hashes, links: identical
    assert R.health(path) == {"version": TARGET, "integrity": "ok", "foreign_key_errors": 0}
    con = sqlite3.connect(path)
    assert con.execute("SELECT COUNT(*) FROM events WHERE calendar_id IS NOT 1").fetchone()[0] == 0
    cals = con.execute("SELECT name, color, source, source_ref, read_only FROM calendars ORDER BY id").fetchall()
    assert cals == [("Family", "#e0a340", "local", None, 0),
                    ("Work", "#0b8043", "ics", "GOOGLE_ICAL_URL_1", 1),
                    ("School", "#8e24aa", "ics", "GOOGLE_ICAL_URL_2", 1)]
    # repeating reminder chain still links the ticked copy to its successor
    done, nxt = con.execute("SELECT id, next_id FROM tasks WHERE title='Bins out' AND completed_at IS NOT NULL").fetchone()
    assert con.execute("SELECT due_date FROM tasks WHERE id=?", (nxt,)).fetchone()[0] is not None


def test_second_start_changes_nothing(v8):
    path, _ = v8
    R.migrate(path)
    snap = R.snapshot(path, tables=R.V8_TABLES + ("calendars",))
    assert R.migrate(path) == TARGET
    assert R.snapshot(path, tables=R.V8_TABLES + ("calendars",)) == snap


def _client(path, monkeypatch, host):
    monkeypatch.setenv("DASHBOARD_DB", str(path))
    from app.main import app
    return TestClient(app, client=(host, 50000), follow_redirects=False)


def test_v010_runs_on_migrated_database(v8, monkeypatch):
    """Rollback of the code alone: v0.10 (production migrations only) on a v13 database."""
    path, info = v8
    R.migrate(path)
    with _client(path, monkeypatch, "127.0.0.1") as kiosk:     # lifespan runs v0.10's migrate(): no-op
        page = kiosk.get("/display")
        assert page.status_code == 200 and "School concert" in page.text
        assert "Buy milk" in kiosk.get("/display/tasks").text
    assert R.health(path)["version"] == TARGET
    with _client(path, monkeypatch, "192.168.1.50") as phone:
        for name, pw in R.PASSWORDS.items():
            phone.cookies.clear()
            assert phone.post("/login", data={"name": name, "password": pw}).status_code == 303, name
        phone.cookies.clear()
        assert phone.post("/login", data={"name": "Parent A", "password": "wrong"}).status_code != 303
        phone.cookies.clear()
        phone.cookies.set(auth.COOKIE_NAME, info["tokens"]["Parent B"])   # session from before the migration
        tasks = phone.get("/tasks")
        assert tasks.status_code == 200 and "Dentist" in tasks.text
        photos = phone.get("/photos")
        assert photos.status_code == 200 and info["photos"][0] in photos.text
        assert phone.get(f"/media/photos/{info['photos'][0]}").status_code == 200


def test_backup_then_restore_returns_exact_previous_state(v8, tmp_path):
    path, _ = v8
    full = R.snapshot(path)
    saved = tmp_path / "pre-migration.db"
    R.backup(path, saved)
    R.migrate(path)
    # restore = put the backup back (docs/DEPLOYMENT.md "Restore"), then v0.10 starts on it
    for suffix in ("-wal", "-shm"):
        Path(str(path) + suffix).unlink(missing_ok=True)
    shutil.copy2(saved, path)
    assert R.health(path)["version"] == R.PRODUCTION_VERSION
    assert R.snapshot(path) == full


def test_failed_migration_leaves_previous_version(v8, tmp_path):
    path, _ = v8
    R.migrate(path)
    broken = tmp_path / "broken"
    broken.mkdir()
    (broken / "015_broken.sql").write_text("ALTER TABLE users ADD COLUMN half TEXT;\nTHIS IS NOT SQL;\n")
    from app import db
    with R.database(path), R.migrations_dir(db.MIGRATIONS_DIR, R.STAGED, broken):
        with pytest.raises(sqlite3.Error):
            db.migrate()
    cols = [r[1] for r in sqlite3.connect(path).execute("PRAGMA table_info(users)")]
    assert "half" not in cols and R.health(path)["version"] == TARGET
    assert R.migrate(path) == TARGET                              # next start is clean


def test_power_cut_during_migration_leaves_previous_version(v8):
    """The process dies in the middle of a migration (os._exit, no cleanup): nothing half-applied."""
    path, _ = v8
    script = textwrap.dedent(f"""
        import os, sys, tempfile
        from pathlib import Path
        sys.path.insert(0, {str(ROOT)!r})
        from app import db
        from integration import rehearsal as R
        real = db.connect
        def connect():
            c = real()
            c.create_function("power_cut", 0, lambda: os._exit(3))
            return c
        db.connect = connect
        extra = Path(tempfile.mkdtemp())
        (extra / "015_cut.sql").write_text("ALTER TABLE users ADD COLUMN half TEXT;\\nSELECT power_cut();\\n")
        with R.database({str(path)!r}), R.migrations_dir(db.MIGRATIONS_DIR, R.STAGED, extra):
            db.migrate()
    """)
    proc = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, timeout=60)
    assert proc.returncode == 3, proc.stderr
    con = sqlite3.connect(path)
    assert "half" not in [r[1] for r in con.execute("PRAGMA table_info(users)")]
    assert "lists" in {r[0] for r in con.execute("SELECT name FROM sqlite_master")}  # 009-013 committed one by one
    con.close()
    assert R.health(path) == {"version": TARGET, "integrity": "ok", "foreign_key_errors": 0}
    assert R.migrate(path) == TARGET


def test_rehearsal_command_passes_on_synthetic_data(capsys):
    assert R.main([]) == 0
    assert "RESULT PASS" in capsys.readouterr().out


def test_rehearsal_refuses_live_database_path():
    assert R.main(["--backup", "/var/lib/family-dashboard/dashboard.db"]) == 2
