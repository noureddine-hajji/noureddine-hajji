"""Wave 1 PR I — P0-9 & P0-10: server-rendered home body with crawlable internal links."""
from __future__ import annotations

from fastapi.testclient import TestClient

from suptracker import api, cache as CACHE, seo as SEO


def test_root_renders_ssr_home_body_with_crawlable_links():
    cl = TestClient(api.app)
    r = cl.get("/")
    assert r.status_code == 200
    assert r.headers.get("cache-control", "") in ("no-cache", CACHE.PAGE)      # sprint 4: the CDN keeps it for one deployment
    html = r.text
    assert 'data-seo="home"' in html
    assert 'role="heading" aria-level="1">Trouvez votre voie après le bac<' in html
    assert SEO.esc(SEO.CAVEAT) in html
    for href in ("/diplomes", "/observatoire", "/kit", "/nos-chiffres", "/aide", "/a-propos"):
        assert f'href="{href}"' in html
