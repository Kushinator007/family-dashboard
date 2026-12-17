"""Accounts, sessions, CSRF and login throttling.

Passwords are hashed with scrypt (Python standard library). Session tokens are
random; only their SHA-256 is stored. Each session carries its own CSRF token.
"""
import hashlib
import hmac
import secrets
import sqlite3
import time
from datetime import datetime, timedelta, timezone

SESSION_DAYS = 365          # parents log in once per phone
COOKIE_NAME = "fd_session"
_SCRYPT = {"n": 2**14, "r": 8, "p": 1}

# Login throttling: at most MAX_FAILURES failed attempts per client per window.
MAX_FAILURES = 5
FAILURE_WINDOW = 15 * 60
_failures: dict[str, list[float]] = {}


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, dklen=32, **_SCRYPT)
    return f"scrypt${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, salt_hex, digest_hex = stored.split("$")
    except ValueError:
        return False
    if scheme != "scrypt":
        return False
    try:
        digest = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt_hex), dklen=32, **_SCRYPT)
    except ValueError:      # damaged hash (Zach's review): refuse instead of crashing
        return False
    return hmac.compare_digest(digest.hex(), digest_hex)


def _utc(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create_session(conn: sqlite3.Connection, user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    expires = datetime.now(timezone.utc) + timedelta(days=SESSION_DAYS)
    conn.execute(
        "INSERT INTO sessions (token_hash, user_id, csrf_token, expires_at) VALUES (?, ?, ?, ?)",
        (_token_hash(token), user_id, secrets.token_urlsafe(24), _utc(expires)),
    )
    conn.execute("DELETE FROM sessions WHERE expires_at < ?", (_utc(datetime.now(timezone.utc)),))
    return token


def load_session(conn: sqlite3.Connection, token: str | None) -> sqlite3.Row | None:
    """Return the session joined with its user, or None."""
    if not token:
        return None
    return conn.execute(
        """SELECT s.token_hash, s.csrf_token, u.id AS user_id, u.name, u.role, u.color
           FROM sessions s JOIN users u ON u.id = s.user_id
           WHERE s.token_hash = ? AND s.expires_at > ?""",
        (_token_hash(token), _utc(datetime.now(timezone.utc))),
    ).fetchone()


def delete_session(conn: sqlite3.Connection, token: str | None) -> None:
    if token:
        conn.execute("DELETE FROM sessions WHERE token_hash = ?", (_token_hash(token),))


def csrf_ok(session: sqlite3.Row, supplied: str | None) -> bool:
    return bool(supplied) and hmac.compare_digest(session["csrf_token"], supplied)


def login_blocked(client: str) -> bool:
    now = time.monotonic()
    recent = [t for t in _failures.get(client, []) if now - t < FAILURE_WINDOW]
    _failures[client] = recent
    return len(recent) >= MAX_FAILURES


def record_failure(client: str) -> None:
    _failures.setdefault(client, []).append(time.monotonic())


def clear_failures(client: str) -> None:
    _failures.pop(client, None)
