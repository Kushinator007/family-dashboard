"""axe-core accessibility checks (WCAG 2 A/AA rules)."""
import pytest

axe_mod = pytest.importorskip("axe_playwright_python.sync_playwright", reason="pip install -r requirements-e2e.txt")

PAGES = ["/display", "/dev", "/dev/simulator", "/dev/phone", "/dev/gallery", "/dev/studio"]


@pytest.mark.parametrize("path", PAGES)
def test_no_serious_axe_violations(page, base_url, path):
    page.goto(base_url + path)
    page.wait_for_load_state("networkidle")
    results = axe_mod.Axe().run(page)
    serious = [v for v in results.response["violations"] if v["impact"] in ("serious", "critical")]
    summary = "\n".join(f"{v['impact']}: {v['id']} ({len(v['nodes'])} nodes) {v['help']}" for v in serious)
    assert not serious, summary
