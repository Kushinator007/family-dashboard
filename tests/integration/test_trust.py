"""Finding S1: trust rules for the original's code, checked against production and the real original."""
import json
import os
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest
from starlette.requests import Request

from app import main as production
from integration import trust

ROOT = Path(__file__).resolve().parents[2]
REF = ROOT / ".reference" / "familyframe"
REF_PY = REF / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")

CASES = [  # (client host, headers, scheme)
    ("127.0.0.1", {}, "http"),
    ("::1", {}, "http"),
    ("127.0.0.1", {"x-dashboard-via": "lan"}, "http"),
    ("127.0.0.1", {"x-dashboard-via": "tailnet"}, "http"),
    ("127.0.0.1", {"x-dashboard-via": ""}, "http"),
    ("127.0.0.1", {"x-forwarded-proto": "https"}, "http"),
    ("127.0.0.1", {"host": "famdash.tail1234.ts.net"}, "http"),
    ("192.168.1.50", {}, "http"),
    ("192.168.1.50", {"x-dashboard-via": "lan"}, "https"),
    ("100.101.102.103", {"x-dashboard-via": "tailnet"}, "http"),
]


def make_request(host, headers, scheme="http"):
    return Request({"type": "http", "method": "GET", "path": "/", "scheme": scheme, "query_string": b"",
                    "client": (host, 50000), "server": ("127.0.0.1", 8000),
                    "headers": [(k.encode(), v.encode()) for k, v in headers.items()]})


@pytest.mark.parametrize("host,headers,scheme", CASES)
def test_staged_rules_equal_production(host, headers, scheme):
    r = make_request(host, headers, scheme)
    assert trust.client_is_device(r) == production.is_local(r)
    assert trust.request_is_secure(r) == production.via_https(r)


def test_proxied_and_forged_requests_are_never_the_device():
    assert trust.client_is_device(make_request("127.0.0.1", {}))
    for headers in ({"x-dashboard-via": "lan"}, {"x-dashboard-via": "tailnet"}, {"x-dashboard-via": ""}):
        assert not trust.client_is_device(make_request("127.0.0.1", headers))
    assert not trust.request_is_secure(make_request("127.0.0.1", {"x-forwarded-proto": "https"}))
    assert not trust.request_is_secure(make_request("127.0.0.1", {"host": "x.ts.net"}))


@pytest.mark.skipif(not REF_PY.exists(), reason="original not prepared (python scripts/reference.py prepare)")
def test_fix_applied_to_the_real_original(tmp_path):
    """Runs the pinned original in its own venv: before the fix a Caddy-proxied request gets the kiosk's
    display token; after rebinding its helpers it is refused, while the device itself still gets it."""
    script = textwrap.dedent(f"""
        import json, sys
        sys.path.insert(0, {str(ROOT)!r})
        from fastapi.testclient import TestClient
        from familyframe.main import create_app
        from familyframe import deps
        from starlette.requests import Request

        def req(host, headers):
            return Request({{"type": "http", "method": "GET", "path": "/", "scheme": "http", "query_string": b"",
                            "client": (host, 1), "server": ("127.0.0.1", 8000),
                            "headers": [(k.encode(), v.encode()) for k, v in headers.items()]}})

        def probe():
            out = {{}}
            app = create_app()
            with TestClient(app, client=("127.0.0.1", 50000)) as c:
                out["proxied_phone"] = c.get("/dev/display-token", headers={{"x-dashboard-via": "lan"}}).status_code
                out["device"] = c.get("/dev/display-token").status_code
            out["forged_proto_secure"] = deps.request_is_secure(req("127.0.0.1", {{"x-forwarded-proto": "https"}}))
            return out

        before = probe()
        from integration import trust
        patched = trust.apply_to_original()
        after = probe()
        print(json.dumps({{"before": before, "after": after, "patched": patched}}))
    """)
    env = dict(os.environ, FF_ENV="dev", FF_DEMO="0", FF_HARDWARE="mock", FF_DATA_DIR=str(tmp_path),
               PYTHONPATH=str(REF / "backend"))
    env.pop("DASHBOARD_DB", None)
    proc = subprocess.run([str(REF_PY), "-c", script], cwd=REF / "backend", env=env, capture_output=True,
                          text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr[-2000:]
    r = json.loads(proc.stdout.strip().splitlines()[-1])
    assert r["before"] == {"proxied_phone": 200, "device": 200, "forged_proto_secure": True}   # S1 reproduced
    assert r["after"] == {"proxied_phone": 403, "device": 200, "forged_proto_secure": False}   # S1 fixed
    assert len(r["patched"]) == len(trust.ORIGINAL_CALL_SITES)
