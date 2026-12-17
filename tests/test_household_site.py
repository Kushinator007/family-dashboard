"""A1 switched on (2026-12-17): phones on Caddy's household site over Tailscale get a session with no password."""
from fastapi.testclient import TestClient

from app import auth, db
from app.main import app

HOUSEHOLD = {"X-Dashboard-Via": "tailnet", "X-Dashboard-Site": "household"}


def client(addr="100.101.102.103", headers=HOUSEHOLD):
    return TestClient(app, client=(addr, 50000), headers=headers, base_url="https://famdash.test")


def test_household_phone_is_signed_in_and_can_add_reminder(users):
    with client() as c:
        r = c.get("/login", follow_redirects=False)
        assert r.status_code == 303 and r.headers["location"] == "/screen"
        assert "secure" in r.headers["set-cookie"].lower() and "httponly" in r.headers["set-cookie"].lower()
        page = c.get("/tasks").text
        assert "Household" in page
        tok = page.split('name="csrf_token" value="')[1].split('"')[0]
        c.post("/tasks", data={"title": "From the tailnet", "csrf_token": tok})
        assert "From the tailnet" in c.get("/tasks").text
        assert c.get("/login", follow_redirects=False).status_code == 200   # existing session: form, not a new one
    with db.get_conn() as conn:
        row = conn.execute("SELECT password_hash, disabled FROM users WHERE name = 'Household'").fetchone()
        assert row["password_hash"] == "!" and row["disabled"] == 1
        assert not auth.verify_password("!", row["password_hash"])


def test_household_hidden_from_login_list_and_cannot_password_login(users):
    with client() as c:
        c.get("/login")
    lan = TestClient(app, client=("127.0.0.1", 50001), headers={"X-Dashboard-Via": "lan"})
    assert "Household" not in lan.get("/login").text
    r = lan.post("/login", data={"name": "Household", "password": "!"}, follow_redirects=False)
    assert r.status_code == 401


def test_no_auto_login_without_household_site_or_tailscale_address(users):
    # Admin site (:8090): tailnet but no household marker -> password form.
    assert client(headers={"X-Dashboard-Via": "tailnet"}).get("/login", follow_redirects=False).status_code == 200
    # Forged markers from a non-Tailscale address -> password form.
    assert client(addr="192.168.1.50").get("/login", follow_redirects=False).status_code == 200
    # LAN site -> password form.
    lan = client(addr="127.0.0.1", headers={"X-Dashboard-Via": "lan", "X-Dashboard-Site": "household"})
    assert lan.get("/login", follow_redirects=False).status_code == 200


def test_household_cannot_open_admin(users):
    with client() as c:
        c.get("/login")
        r = c.get("/admin", follow_redirects=False)
        assert r.status_code in (303, 403)
