"""Password hashes across the two codebases (STAGED for decision I1/I6; not used by app/).

Production (app/auth.py):        scrypt$<salt hex>$<digest hex>          n=2^14 r=8 p=1 dklen=32
Original (services/auth.py):     scrypt$16384$8$1$<salt b64>$<digest b64>

Same algorithm and parameters, different encoding. Recommended integration: keep production's
format in the database (no rewrite, so v0.10 can still log people in after a rollback) and have
the adapted original auth code call app.auth.hash_password / verify_password. `verify_any`
covers a database that ever holds both formats; `to_original` exists to prove the two are the
same secret (tests/integration/test_passwords.py checks it with each codebase's real verify).
"""
from __future__ import annotations

import base64
import hashlib
import hmac

from app import auth as production


def to_original(stored: str) -> str:
    scheme, salt_hex, digest_hex = stored.split("$")
    if scheme != "scrypt":
        raise ValueError("not a production scrypt hash")
    salt, digest = bytes.fromhex(salt_hex), bytes.fromhex(digest_hex)
    return "scrypt$16384$8$1$%s$%s" % (base64.b64encode(salt).decode(), base64.b64encode(digest).decode())


def verify_any(password: str, stored: str) -> bool:
    parts = stored.split("$")
    if len(parts) == 3:
        try:
            return production.verify_password(password, stored)
        except ValueError:                       # malformed hex: production raises instead of False
            return False
    if len(parts) == 6 and parts[0] == "scrypt":
        try:
            n, r, p = int(parts[1]), int(parts[2]), int(parts[3])
            salt = base64.b64decode(parts[4], validate=True)
            expected = base64.b64decode(parts[5], validate=True)
        except (ValueError, TypeError):
            return False
        if len(salt) < 16 or len(expected) != 32:
            return False
        if (n, r, p) != (2**14, 8, 1):          # refuse unexpected cost parameters
            return False
        dk = hashlib.scrypt(password.encode(), salt=salt, n=n, r=r, p=p, dklen=len(expected),
                            maxmem=64 * 1024 * 1024)
        return hmac.compare_digest(dk, expected)
    return False
