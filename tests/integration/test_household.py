"""STAGED proposal A1: household access over Tailscale without a login form.

Runs the unchanged production app behind integration.access.HouseholdEntry and checks that the
simplification adds no new way in: only real Tailscale traffic through Caddy is signed in
automatically, CSRF still applies, and the admin page still needs Anton's password.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import sqlite3
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import auth, db
from app.main import app
from integration.access.household import HOUSEHOLD_NAME, HouseholdEntry, household_user_id

ROOT = Path(__file__).resolve().parents[2]
TAILNET_PHONE = ("100.101.102.103", 50000)  # request.client after uvicorn reads Caddy's X-Forwarded-For
TAILNET = {"X-Dashboard-Via": "tailnet"}


def client(addr, headers=None):
    return TestClient(HouseholdEntry(app), client=addr, headers=headers or {}, base_url="https://famdash.test")


def tasks_count(title):
    with db.get_conn() as conn:
        return conn.execute("SELECT COUNT(*) FROM tasks WHERE title = ?", (title,)).fetchone()[0]


def csrf_of(c):
    return re.search(r'name="csrf_token" value="([^"]+)"', c.get("/tasks").text).group(1)


def test_tailnet_phone_is_signed_in_without_a_form(users):
    with client(TAILNET_PHONE, TAILNET) as c:
        r = c.get("/tasks", follow_redirects=False)
        assert r.status_code == 303 and r.headers["location"] == "/login"
        r = c.get("/login", follow_redirects=False)
        assert r.status_code == 303 and r.headers["location"] == "/screen"
        cookie = r.headers["set-cookie"].lower()
        assert "httponly" in cookie and "samesite=lax" in cookie and "secure" in cookie
        page = c.get("/tasks")
        assert page.status_code == 200 and 'name="csrf_token"' in page.text
        # one shared non-login person, reused by every phone
    with client(("100.64.0.9", 50001), TAILNET) as c2:
        assert c2.get("/tasks").status_code == 200
    with db.get_conn() as conn:
        rows = conn.execute("SELECT id, password_hash FROM users WHERE name = ?", (HOUSEHOLD_NAME,)).fetchall()
        assert len(rows) == 1 and not auth.verify_password("", rows[0]["password_hash"])
        assert conn.execute("SELECT COUNT(*) FROM sessions WHERE user_id = ?", (rows[0]["id"],)).fetchone()[0] == 2


def test_household_changes_still_need_the_csrf_token(users):
    with client(TAILNET_PHONE, TAILNET) as c:
        c.get("/login")
        r = c.post("/tasks", data={"title": "Forged"}, follow_redirects=False)
        assert r.status_code == 303 and r.headers["location"] == "/login" and tasks_count("Forged") == 0
        r = c.post("/tasks", data={"title": "Milk", "csrf_token": csrf_of(c)}, follow_redirects=False)
        assert r.status_code == 303 and tasks_count("Milk") == 1


@pytest.mark.parametrize("addr,headers,why", [
    (("192.168.1.50", 50000), {"X-Dashboard-Via": "lan"}, "home-LAN site keeps the password form"),
    (("192.168.1.50", 50000), TAILNET, "forged tailnet marker from a LAN address"),
    (("203.0.113.7", 50000), TAILNET, "forged tailnet marker from the internet"),
    (TAILNET_PHONE, {}, "Tailscale address without Caddy's marker (not through Caddy)"),
    (TAILNET_PHONE, {"X-Dashboard-Via": "lan"}, "wrong site"),
])
def test_no_automatic_sign_in_outside_the_tailscale_site(users, addr, headers, why):
    with client(addr, headers) as c:
        r = c.get("/login", follow_redirects=False)
        assert r.status_code == 200 and 'type="password"' in r.text, why
        assert "set-cookie" not in r.headers, why
        assert c.get("/tasks", follow_redirects=False).status_code == 303, why


def test_kiosk_is_unchanged():
    with client(("127.0.0.1", 50000)) as c:
        assert c.get("/display").status_code == 200
        r = c.get("/login", follow_redirects=False)
        assert r.status_code == 200 and "set-cookie" not in r.headers


def test_admin_page_still_needs_antons_password(users):
    with db.get_conn() as conn:
        conn.execute("INSERT INTO users (name, role, password_hash) VALUES ('Anton', 'admin', ?)",
                     (auth.hash_password("adminpass1"),))
    with client(TAILNET_PHONE, TAILNET) as c:
        c.get("/login")                                    # household session
        r = c.get("/admin", follow_redirects=False)
        assert r.status_code == 303 and r.headers["location"] == "/login"
        r = c.get("/login", follow_redirects=False)        # existing session: show the form, no loop
        assert r.status_code == 200 and 'type="password"' in r.text
        r = c.post("/login", data={"name": HOUSEHOLD_NAME, "password": ""}, follow_redirects=False)
        assert r.status_code in (401, 422)                 # the household person has no password
        r = c.post("/login", data={"name": "Anton", "password": "adminpass1"}, follow_redirects=False)
        assert r.status_code == 303 and r.headers["location"] == "/admin"
        assert c.get("/admin").status_code == 200


def test_signing_out_on_the_tailnet_just_signs_back_in(users):
    """Removing a person's access is done in Tailscale (unshare the machine), not in the app."""
    with client(TAILNET_PHONE, TAILNET) as c:
        c.get("/login")
        c.post("/logout", data={"csrf_token": csrf_of(c)})
        assert c.get("/tasks").status_code == 200


def test_household_person_is_hidden_after_staged_migrations(tmp_path):
    """With staged migration 010 the household row is marked disabled (hidden from people lists)."""
    from integration import rehearsal
    path = tmp_path / "db.sqlite"
    assert rehearsal.migrate(path, staged=True) == 14
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    try:
        uid = household_user_id(conn)
        assert household_user_id(conn) == uid
        assert conn.execute("SELECT disabled FROM users WHERE id = ?", (uid,)).fetchone()[0] == 1
    finally:
        conn.close()


# ---------------------------------------------------------------- Caddy site (staged)
def caddy():
    for p in (ROOT / ".devtools/caddy/bin/caddy.exe", ROOT / ".devtools/caddy/bin/caddy"):
        if p.exists():
            return str(p)
    return shutil.which("caddy")


@pytest.mark.skipif(caddy() is None, reason="Caddy not installed (python scripts/proxy_check.py --help)")
def test_staged_caddy_site_only_answers_tailscale_and_sets_the_marker(tmp_path):
    src = (ROOT / "deploy/caddy/Caddyfile").read_text() + "\n" + \
        (ROOT / "integration/access/household-site.caddy").read_text()
    f = tmp_path / "Caddyfile"
    f.write_text(src)
    env = {**os.environ, "FD_TAILNET": "tail0000"}
    r = subprocess.run([caddy(), "adapt", "--config", str(f), "--adapter", "caddyfile"],
                       capture_output=True, text=True, env=env, timeout=60)
    assert r.returncode == 0, r.stderr
    cfg = json.loads(r.stdout)
    servers = cfg["apps"]["http"]["servers"]
    routes = [rt for s in servers.values() for rt in s.get("routes", [])
              if "famdash.tail0000.ts.net" in json.dumps(rt.get("match", []))]
    assert len(routes) == 1, "exactly one site for the Tailscale name"
    text = json.dumps(routes[0])
    assert '"100.64.0.0/10"' in text and '"fd7a:115c:a1e0::/48"' in text
    assert '"X-Dashboard-Via": ["tailnet"]' in text and '"status_code": 403' in text
    # certificate from tailscaled, not the local CA, for this name only
    policies = json.dumps(cfg["apps"]["tls"]["automation"]["policies"])
    assert "tailscale" in policies and "famdash.tail0000.ts.net" in policies
    # the existing sites are unchanged
    assert '"lan"' in r.stdout and "famdash.local" in r.stdout
