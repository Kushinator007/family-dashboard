"""The real deploy/caddy/Caddyfile in front of the real app, on loopback (scripts/proxy_check.py)."""
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("proxy_check", ROOT / "scripts" / "proxy_check.py")
proxy_check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(proxy_check)


@pytest.mark.skipif(proxy_check.find_caddy() is None,
                    reason="Caddy not installed for dev (.devtools/caddy/bin/, see docs/DEVELOPMENT.md)")
def test_caddy_and_app_enforce_the_trust_model():
    res = proxy_check.run(proxy_check.find_caddy(), s1_demo=False)
    failed = [name for name, ok, _ in res.rows if not ok]
    assert not failed and len(res.rows) >= 20, failed


def test_loopback_copy_changes_only_addresses(tmp_path):
    src = (ROOT / "deploy" / "caddy" / "Caddyfile").read_text()
    ports = {"http": 1, "https": 2, "admin": 3, "app": 4}
    out = proxy_check.loopback_caddyfile(src, ports, tmp_path)
    for directive in ("header_up X-Dashboard-Via lan", "header_up X-Dashboard-Via tailnet",
                      "remote_ip 100.64.0.0/10 fd7a:115c:a1e0::/48", "not remote_ip 100.115.92.0/23", "tls internal",
                      'respond "Forbidden" 403'):
        assert out.count(directive) == src.count(directive) == 1, directive
    assert "default_bind 127.0.0.1" in out and "127.0.0.1:8000" not in out
