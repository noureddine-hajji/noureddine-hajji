"""The pages per académie (sprint 10), through their red team."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
REAL_DB = ROOT / "data" / "suptracker.duckdb"


@pytest.mark.parametrize("real", [False, pytest.param(True, marks=pytest.mark.skipif(not REAL_DB.is_file(), reason="real warehouse not present"))])
def test_red_team(real):
    import redteam_academies as R
    failed = [r for r in R.run(REAL_DB, real) if not r["ok"]]
    assert not failed, failed


@pytest.mark.skipif(not REAL_DB.is_file(), reason="real warehouse not present")
def test_routes(monkeypatch):
    from fastapi.testclient import TestClient

    from suptracker import api, seo
    monkeypatch.setenv("SUPTRACKER_DB", str(REAL_DB))
    api._con.cache_clear()
    try:
        cl = TestClient(api.app)
        for u in ("/academie/lille", "/academies"):
            r, a = cl.get(u), cl.get("/api" + u).json()
            assert r.status_code == 200 and "noindex" not in r.text.split("</head>")[0] and seo.insecables(a["html"]) in r.text, u   # the app applies the same spacing rule when it draws
            assert cl.head(u).status_code == 200 and f'<link rel="canonical" href="' in r.text, u
        for u in ("/academie/etranger", "/academie/nouvelle-caledonie", "/academie/zz", "/academie/%3Cb%3E"):
            r = cl.get(u)
            assert r.status_code == 404 and "Cette académie n'a pas de page sur SupCompass." in r.text.replace("&#x27;", "'"), u
            assert cl.get("/api" + u).status_code == 404, u
    finally:
        api._con.cache_clear()
