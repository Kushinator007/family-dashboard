"""Proposal A3: phones on the home Wi-Fi (Caddy's LAN site, X-Dashboard-Via: lan) unlock the shared Household person
with one household password; Tailscale phones keep A1's automatic sign-in; admin stays tailnet + personal password."""
import pytest
from fastapi.testclient import TestClient

from app import auth, db
from app.main import app

PASSWORD = "correct horse battery"
LAN = {"X-Dashboard-Via": "lan"}
HOUSEHOLD_SITE = {"X-Dashboard-Via": "tailnet", "X-Dashboard-Site": "household"}
ADMIN_SITE = {"X-Dashboard-Via": "tailnet"}


def lan_phone(addr="127.0.0.1", port=50000):
    # On the Pi uvicorn sees the phone's real address via Caddy's X-Forwarded-For; here it is the client tuple.
    return TestClient(app, client=(addr, port), headers=LAN, base_url="https://famdash.local")


def tailnet(headers, addr="100.101.102.103"):
    return TestClient(app, client=(addr, 50001), headers=headers, base_url="https://famdash.test")


@pytest.fixture
def household_password(users):
    with db.get_conn() as conn:
        auth.set_household_password(conn, auth.household_user_id(conn), PASSWORD)


@pytest.fixture
def admin(users):
    with db.get_conn() as conn:
        conn.execute("INSERT INTO users (name, role, password_hash) VALUES ('Boss', 'admin', ?)",
                     (auth.hash_password("adminpass1"),))


def csrf(page: str) -> str:
    return page.split('name="csrf_token" value="')[1].split('"')[0]


def household_sessions() -> int:
    with db.get_conn() as conn:
        return conn.execute("SELECT COUNT(*) FROM sessions WHERE user_id = ?",
                            (auth.household_user_id(conn),)).fetchone()[0]


def test_lan_form_asks_only_for_the_household_password(household_password):
    page = lan_phone().get("/login").text
    assert "Household password" in page and 'name="name"' not in page
    assert "Mom" not in page and "Dad" not in page


def test_lan_household_login_shares_content_and_stays_signed_in(household_password):
    with lan_phone() as c:
        r = c.post("/login", data={"password": PASSWORD}, follow_redirects=False)
        assert r.status_code == 303 and r.headers["location"] == "/screen"
        cookie = r.headers["set-cookie"].lower()
        assert "httponly" in cookie and "secure" in cookie and f"max-age={auth.SESSION_DAYS * 86400}" in cookie
        page = c.get("/tasks").text
        assert "Household" in page
        c.post("/tasks", data={"title": "From the home Wi-Fi", "csrf_token": csrf(page)})
    # Same person as Tailscale phones: what one adds, the other sees.
    with tailnet(HOUSEHOLD_SITE) as t:
        t.get("/login")
        assert "From the home Wi-Fi" in t.get("/tasks").text
    with db.get_conn() as conn:
        row = conn.execute("SELECT action, source FROM audit_log WHERE action = 'household-login'").fetchone()
        assert row["source"] == "lan"


def test_household_phone_still_needs_csrf(household_password):
    with lan_phone() as c:
        c.post("/login", data={"password": PASSWORD})
        r = c.post("/tasks", data={"title": "No token", "csrf_token": "wrong"}, follow_redirects=False)
        assert r.status_code in (303, 403)   # the app answers a bad token with the login redirect
        assert "No token" not in c.get("/tasks").text


def test_wrong_household_password_is_refused_and_throttled(household_password):
    c = lan_phone(addr="192.0.2.10")
    for _ in range(auth.MAX_FAILURES):
        assert c.post("/login", data={"password": "nope nope nope"}).status_code == 401
    assert c.post("/login", data={"password": PASSWORD}, follow_redirects=False).status_code == 429
    # Another phone is not blocked by that one.
    assert lan_phone(addr="192.0.2.11").post("/login", data={"password": PASSWORD},
                                              follow_redirects=False).status_code == 303


def test_throttle_ignores_a_forged_forwarded_for(household_password):
    # Rotating X-Forwarded-For must not reset the limit: the throttle keys on the connection's address.
    c = lan_phone(addr="192.0.2.20")
    for i in range(auth.MAX_FAILURES):
        c.post("/login", data={"password": "nope nope nope"}, headers={"X-Forwarded-For": f"198.51.100.{i}"})
    r = c.post("/login", data={"password": PASSWORD}, headers={"X-Forwarded-For": "198.51.100.99"},
               follow_redirects=False)
    assert r.status_code == 429


def test_global_cap_stops_guessing_from_many_addresses(household_password):
    for i in range(auth.GLOBAL_MAX_FAILURES):
        lan_phone(addr=f"192.0.2.{100 + i}").post("/login", data={"password": "nope nope nope"})
    r = lan_phone(addr="192.0.2.250").post("/login", data={"password": PASSWORD}, follow_redirects=False)
    assert r.status_code == 429
    # Tailscale phones are not affected: they never use the password.
    assert tailnet(HOUSEHOLD_SITE).get("/login", follow_redirects=False).status_code == 303


def test_household_password_never_works_by_name_or_on_the_admin_site(household_password):
    c = lan_phone()
    assert c.post("/login", data={"name": "Household", "password": PASSWORD}).status_code == 401
    # The admin site (tailnet, no household marker) shows the personal form; the household password is no use there.
    a = tailnet(ADMIN_SITE)
    page = a.get("/login").text
    assert 'name="name"' in page and "Household password" not in page
    assert a.post("/login", data={"password": PASSWORD}).status_code in (401, 422)


def test_household_session_cannot_open_admin_even_over_tailnet(household_password):
    with lan_phone() as c:
        c.post("/login", data={"password": PASSWORD})
        assert c.get("/admin", follow_redirects=False).status_code in (303, 403)
        token = c.cookies.get(auth.COOKIE_NAME)
    # Carry the household cookie to the admin site: still not an admin.
    with tailnet(ADMIN_SITE) as a:
        a.cookies.set(auth.COOKIE_NAME, token)
        assert a.get("/admin", follow_redirects=False).status_code in (303, 403)


def test_lan_cannot_pose_as_tailscale(household_password):
    # Forged headers from a home Wi-Fi address: no automatic sign-in, household password form instead.
    forged = {**HOUSEHOLD_SITE, "X-Forwarded-For": "100.101.102.103"}
    r = TestClient(app, client=("192.168.1.50", 50002), headers=forged).get("/login", follow_redirects=False)
    assert r.status_code == 200 and "Household password" in r.text
    # Through Caddy's LAN site the forged site marker is stripped and Via is 'lan'.
    r = TestClient(app, client=("192.168.1.50", 50002),
                   headers={"X-Dashboard-Via": "lan", "X-Dashboard-Site": "household"}).get("/login", follow_redirects=False)
    assert r.status_code == 200


def test_chromeos_range_is_never_trusted_as_tailscale(household_password):
    # Tailscale's firewall lets 100.115.92.0/23 in from other interfaces; it must not count as a Tailscale address.
    for addr in ("100.115.92.5", "100.115.93.254"):
        r = tailnet(HOUSEHOLD_SITE, addr=addr).get("/login", follow_redirects=False)
        assert r.status_code == 200, addr
    assert tailnet(HOUSEHOLD_SITE, addr="100.115.94.1").get("/login", follow_redirects=False).status_code == 303


def test_without_household_password_lan_keeps_the_personal_form(users):
    page = lan_phone().get("/login").text
    assert 'name="name"' in page and "Household password" not in page
    assert lan_phone().post("/login", data={"password": "anything at all"}).status_code in (401, 422)


def test_changing_the_household_password_signs_out_household_phones(household_password):
    with lan_phone() as c:
        c.post("/login", data={"password": PASSWORD})
        assert c.get("/tasks", follow_redirects=False).status_code == 200
        with db.get_conn() as conn:
            assert auth.set_household_password(conn, auth.household_user_id(conn), "a brand new password") == 1
        assert c.get("/tasks", follow_redirects=False).status_code == 303
    assert lan_phone().post("/login", data={"password": PASSWORD}).status_code == 401


def test_household_password_minimum_length(users):
    with db.get_conn() as conn, pytest.raises(ValueError):
        auth.set_household_password(conn, auth.household_user_id(conn), "short")


def test_personal_sessions_survive_household_revocation(household_password):
    with lan_phone(port=50010) as mom:
        # No household-password form for a named login: post the name directly (legacy, still accepted).
        assert mom.post("/login", data={"name": "Mom", "password": "secret123"},
                        follow_redirects=False).status_code == 303
        with db.get_conn() as conn:
            auth.revoke_user_sessions(conn, auth.household_user_id(conn))
        assert mom.get("/tasks", follow_redirects=False).status_code == 200


def test_admin_can_sign_out_every_household_phone(household_password, admin):
    with lan_phone() as phone:
        phone.post("/login", data={"password": PASSWORD})
    with tailnet(HOUSEHOLD_SITE) as t:
        t.get("/login")
    assert household_sessions() == 2
    with tailnet(ADMIN_SITE) as a:
        a.post("/login", data={"name": "Boss", "password": "adminpass1"})
        page = a.get("/admin").text
        assert "Signed-in household phones: 2" in page
        r = a.post("/admin/household/sign-out-all", data={"csrf_token": csrf(page)}, follow_redirects=False)
        assert r.status_code == 303 and r.headers["location"] == "/admin?done=household"
    assert household_sessions() == 0


def test_sign_out_all_requires_csrf_and_admin(household_password, admin):
    with lan_phone() as phone:
        phone.post("/login", data={"password": PASSWORD})
        page = phone.get("/tasks").text
        r = phone.post("/admin/household/sign-out-all", data={"csrf_token": csrf(page)}, follow_redirects=False)
        assert r.status_code in (303, 403)
    with tailnet(ADMIN_SITE) as a:
        a.post("/login", data={"name": "Boss", "password": "adminpass1"})
        r = a.post("/admin/household/sign-out-all", data={"csrf_token": "wrong"}, follow_redirects=False)
        assert r.status_code in (303, 403)
    assert household_sessions() == 1


def test_touchscreen_needs_no_login(household_password):
    kiosk = TestClient(app, client=("127.0.0.1", 50003))
    assert kiosk.get("/display", follow_redirects=False).status_code == 200
    # ...but a LAN phone (same loopback address, Caddy's marker) does not get the kiosk.
    assert lan_phone().get("/display", follow_redirects=False).status_code != 200


def test_cli_household_commands(household_password, monkeypatch, capsys):
    from app import manage
    with lan_phone() as c:
        c.post("/login", data={"password": PASSWORD})
    assert manage.main(["household-sign-out-all"]) == 0
    assert household_sessions() == 0
    answers = iter(["a new household pw", "a new household pw"])
    monkeypatch.setattr(manage.getpass, "getpass", lambda prompt="": next(answers))
    assert manage.main(["household-password"]) == 0
    assert lan_phone().post("/login", data={"password": "a new household pw"},
                            follow_redirects=False).status_code == 303
    assert manage.main(["household-password-off"]) == 0
    assert "Household password" not in lan_phone().get("/login").text
    assert manage.main(["set-password", "Household"]) == 1
    assert manage.main(["add-user", "Household"]) == 1
