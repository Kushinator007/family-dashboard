"""Finding S1: the original FamilyFrame's trust checks, rewritten to production's rules (STAGED, I6).

The original (pi-display-ui 0700ccc, familyframe/deps.py) trusts every client whose address is
loopback. Behind Caddy every phone arrives from 127.0.0.1, so a phone would count as the device
itself: it could fetch the kiosk's display token (dev mode), defeat "LAN access off", skip the
foreign-host check, and make the app believe a client-sent X-Forwarded-Proto. Shown against the
real Caddyfile by `python scripts/proxy_check.py --s1-demo`.

Production's rule (app/main.py) is kept: the device itself is a loopback client WITHOUT the
X-Dashboard-Via header, which Caddy always sets (and overwrites) on proxied requests. When the
original's code moves into app/, these functions replace its two helpers at every call site
(ORIGINAL_CALL_SITES); in app/ they will simply import is_local / via_https from app.main.
This module has no dependencies so it can also be applied to the pinned original for testing.
"""
from __future__ import annotations

import importlib

LOCAL_HOSTS = {"127.0.0.1", "::1"}          # = app.main.LOCAL_HOSTS
LAN_HEADER = "x-dashboard-via"              # = app.main.LAN_HEADER


def client_is_device(request) -> bool:
    """Replacement for the original's client_is_loopback (production's is_local)."""
    return (request.client is not None and request.client.host in LOCAL_HOSTS
            and LAN_HEADER not in request.headers)


def request_is_secure(request) -> bool:
    """Replacement for the original's request_is_secure (production's via_https).

    HTTPS is terminated by Caddy, which marks the request; a client-sent X-Forwarded-Proto
    or a *.ts.net Host header no longer counts."""
    return request.headers.get(LAN_HEADER) == "lan" or request.url.scheme == "https"


# (module, name) of every place the original binds the two helpers (grep of 0700ccc).
ORIGINAL_CALL_SITES = [
    ("familyframe.deps", "client_is_loopback", client_is_device),
    ("familyframe.main", "client_is_loopback", client_is_device),
    ("familyframe.deps", "request_is_secure", request_is_secure),
    ("familyframe.routers.auth", "request_is_secure", request_is_secure),
    ("familyframe.routers.system", "request_is_secure", request_is_secure),
]


def apply_to_original() -> list[str]:
    """Rebind the original's helpers (for tests against the pinned original only)."""
    done = []
    for module, name, fn in ORIGINAL_CALL_SITES:
        mod = importlib.import_module(module)
        if not hasattr(mod, name):
            raise RuntimeError(f"{module}.{name} not found: the original changed; re-check S1 call sites")
        setattr(mod, name, fn)
        done.append(f"{module}.{name}")
    return done
