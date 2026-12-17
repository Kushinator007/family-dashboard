"""STAGED (proposal A1): household access through Tailscale with no login form.

Not used by the running app. At adoption this becomes a few lines in ``app.main.login_form``.

Rule: a phone whose request arrives through Caddy from a Tailscale address (``app.main.via_tailnet``)
and has no valid session is signed in automatically as the shared, non-login "Household" person.
It then gets a normal production session: the same cookie (HttpOnly, SameSite=Lax, Secure over
HTTPS), the same per-session CSRF token, the same expiry and revocation. Nothing else changes:

* the kiosk is still recognised only by ``is_local()`` (127.0.0.1 and no proxy header);
* the home-LAN site (``X-Dashboard-Via: lan``) still shows the password form;
* a forged ``X-Dashboard-Via`` from anywhere else is overwritten by Caddy, and ``via_tailnet``
  also requires the real client address to be a Tailscale address;
* ``/admin`` still requires Anton's password: an existing household session is never replaced
  automatically, so the login page shows the form instead.

Who may reach the Tailscale site is decided by the tailnet policy (sharing and ACLs), so removing a
person's access is done in Tailscale, not here.
"""
from __future__ import annotations

from starlette.requests import Request
from starlette.responses import RedirectResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from app import auth, db
from app.main import via_https, via_tailnet

HOUSEHOLD_NAME = "Household"
NO_LOGIN = "!"  # not a valid hash: auth.verify_password() returns False for it
LANDING = "/screen"


def household_user_id(conn) -> int:
    """The shared non-login person. Created on first use; can never sign in with a password."""
    row = conn.execute("SELECT id FROM users WHERE name = ?", (HOUSEHOLD_NAME,)).fetchone()
    if row is None:
        cur = conn.execute("INSERT INTO users (name, role, password_hash) VALUES (?, 'family', ?)",
                           (HOUSEHOLD_NAME, NO_LOGIN))
        uid = cur.lastrowid
    else:
        uid = row["id"]
    cols = {r["name"] for r in conn.execute("PRAGMA table_info(users)")}
    if "disabled" in cols:  # staged migration 010: hidden from people lists, no password login
        conn.execute("UPDATE users SET disabled = 1 WHERE id = ?", (uid,))
    return uid


def household_login(request: Request):
    """Response that signs this phone in as the household, or None to show the normal page."""
    if request.method != "GET" or not via_tailnet(request):
        return None
    with db.get_conn() as conn:
        if auth.load_session(conn, request.cookies.get(auth.COOKIE_NAME)) is not None:
            return None  # already signed in (household or Anton): show the form, e.g. for /admin
        token = auth.create_session(conn, household_user_id(conn))
    response = RedirectResponse(LANDING, status_code=303)
    response.set_cookie(auth.COOKIE_NAME, token, max_age=auth.SESSION_DAYS * 86400,
                        httponly=True, samesite="lax", secure=via_https(request))
    return response


class HouseholdEntry:
    """ASGI wrapper so the staged rule can be tested against the unchanged production app."""

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and scope["path"] == "/login":
            response = household_login(Request(scope, receive))
            if response is not None:
                await response(scope, receive, send)
                return
        await self.app(scope, receive, send)
