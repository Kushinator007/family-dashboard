from fastapi.testclient import TestClient

from app import admin, auth, db
from app.main import app
from tests.test_app import csrf, login, phone_client

TAILNET = {"X-Dashboard-Via": "tailnet"}


def admin_client():
    # Caddy's admin site proxies from localhost and sets the tailnet header.
    return TestClient(app, client=("127.0.0.1", 50000), headers=TAILNET)


def add_admin():
    with db.get_conn() as conn:
        conn.execute("INSERT INTO users (name, role, password_hash) VALUES ('Anton', 'admin', ?)",
                     (auth.hash_password("adminpass1"),))


def fake_summary():
    return {"services": [("family-dashboard", "active"), ("caddy", "inactive")], "throttled": "0x50000",
            "power_ok": False, "temp": 51.2, "memory": {"total": 904, "available": 400, "swap_used": 90},
            "disk": {"used_gb": 6.0, "total_gb": 117.0, "percent": 5}, "uptime": "2h 3m",
            "last_backup": "dashboard-2026-12-16.db", "wifi": "HomeNet", "code": "abc123 2026-12-16 x",
            "hostname": "famdash"}


def test_admin_page_for_admin_over_tailnet(users, monkeypatch):
    add_admin()
    monkeypatch.setattr(admin, "summary", fake_summary)
    with admin_client() as c:
        r = login(c, "Anton", "adminpass1")
        assert r.headers["location"] == "/admin"
        page = c.get("/admin").text
        assert "caddy inactive" in page and "0x50000" in page and "HomeNet" in page
        assert "Restart screen browser" in page


def test_admin_refuses_family_user(users, monkeypatch):
    monkeypatch.setattr(admin, "summary", fake_summary)
    with admin_client() as c:
        login(c)  # Mom
        r = c.get("/admin", follow_redirects=False)
        assert r.status_code == 303 and r.headers["location"] == "/login"


def test_admin_refuses_lan_and_kiosk(users, monkeypatch):
    add_admin()
    monkeypatch.setattr(admin, "summary", fake_summary)
    with phone_client() as c:          # home Wi-Fi via Caddy's LAN site
        login(c, "Anton", "adminpass1")
        assert c.get("/admin", follow_redirects=False).status_code == 303
    with TestClient(app, client=("127.0.0.1", 50000)) as k:   # kiosk: localhost, no header
        assert k.get("/admin", follow_redirects=False).status_code == 303
    with TestClient(app, client=("192.168.1.9", 5), headers=TAILNET) as spoof:  # header from elsewhere
        login(spoof, "Anton", "adminpass1")
        assert spoof.get("/admin", follow_redirects=False).status_code == 303


def test_restart_screen_bumps_counter(users, monkeypatch):
    add_admin()
    monkeypatch.setattr(admin, "summary", fake_summary)
    with admin_client() as c:
        login(c, "Anton", "adminpass1")
        before = c.get("/healthz").json()["screen_restarts"]
        token = c.get("/admin").text.split('name="csrf_token" value="')[1].split('"')[0]
        assert c.post("/admin/restart-screen", data={"csrf_token": "bad"}, follow_redirects=False).headers["location"] == "/login"
        r = c.post("/admin/restart-screen", data={"csrf_token": token}, follow_redirects=False)
        assert r.headers["location"] == "/admin?done=screen"
        assert c.get("/healthz").json()["screen_restarts"] == before + 1


def test_logs_whitelist(users, monkeypatch):
    add_admin()
    monkeypatch.setattr(admin, "log", lambda name: f"lines for {name} <b>")
    with admin_client() as c:
        login(c, "Anton", "adminpass1")
        r = c.get("/admin/logs/kiosk")
        assert "lines for kiosk &lt;b&gt;" in r.text
        assert c.get("/admin/logs/passwd").status_code == 404


def test_summary_runs_without_pi_tools():
    s = admin.summary()   # on a dev machine most commands are missing; must not crash
    assert "disk" in s and isinstance(s["services"], list)


def test_set_role_cli(users, capsys):
    from app import manage
    assert manage.main(["set-role", "Mom", "admin"]) == 0
    with db.get_conn() as conn:
        assert conn.execute("SELECT role FROM users WHERE name = 'Mom'").fetchone()[0] == "admin"


def test_admin_works_with_forwarded_tailscale_address(users, monkeypatch):
    # In production uvicorn rewrites the client to Caddy's X-Forwarded-For (the phone's 100.x address).
    add_admin()
    monkeypatch.setattr(admin, "summary", fake_summary)
    with TestClient(app, client=("100.101.102.103", 5), headers=TAILNET) as c:
        login(c, "Anton", "adminpass1")
        assert "Restart screen browser" in c.get("/admin").text


def test_power_state_reads_current_and_past_flags():
    from app.admin import power_state
    assert power_state("0x0") == "ok"
    assert power_state("0x50000") == "earlier"   # dip since boot, fine now (seen on the Pi at power-on)
    assert power_state("0x50005") == "now"
    assert power_state(None) is None and power_state("junk") is None
