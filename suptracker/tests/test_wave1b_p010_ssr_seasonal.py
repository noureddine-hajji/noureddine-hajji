"""Wave 1b PR 3 (P0-10): SSR seasonal Parcoursup guide pages, sitemap entries, cache policy, and pathRoute."""
import json
import subprocess
from pathlib import Path

from fastapi.testclient import TestClient

from suptracker import api, cache as CACHE, seo as SEO

ROOT = Path(__file__).resolve().parents[1]
APP_JS = ROOT / "suptracker" / "static" / "app.js"
SLUGS = ("calendrier", "portes-ouvertes", "accompagner", "premiere", "apres-juin")


def test_seasonal_pages_serve_ssr_html_canonical_and_cache():
    cl = TestClient(api.app)
    for slug in SLUGS:
        r = cl.get(f"/{slug}")
        assert r.status_code == 200, slug
        assert f'data-page="{slug}"' in r.text
        assert SEO.insecables(f"<h1>{SEO.esc(SEO.SEASONAL_PAGES[slug]['h1'])}</h1>") in r.text
        assert '<link rel="canonical" href="' in r.text and f'/{slug}">' in r.text
        assert SEO.insecables(SEO.esc(SEO.CAVEAT)) in r.text
        assert r.headers.get("cache-control") == CACHE.PAGE
        h = cl.head(f"/{slug}")
        assert h.status_code == 200


def test_seasonal_pages_listed_in_sitemap_and_home_body():
    cl = TestClient(api.app)
    home = cl.get("/").text
    sm = cl.get("/sitemap.xml").text
    for slug in SLUGS:
        assert f'href="/{slug}"' in home
        assert f"/{slug}</loc>" in sm


def test_path_route_maps_all_seasonal_pages():
    js = APP_JS.read_text(encoding="utf-8")
    a = js.index("function pathRoute(")
    b = js.index("\n}\n", a) + 2
    script = (
        js[a:b]
        + "\nconst cases = [['/calendrier',''],['/portes-ouvertes/',''],['/accompagner',''],['/premiere',''],['/apres-juin',''],['/calendrier','#/voeux']];"
        + "\nprocess.stdout.write(JSON.stringify(cases.map(([p, h]) => pathRoute(p, h))));"
    )
    out = subprocess.check_output(["node", "-e", script], text=True)
    assert json.loads(out) == ["/calendrier", "/portes-ouvertes", "/accompagner", "/premiere", "/apres-juin", None]
