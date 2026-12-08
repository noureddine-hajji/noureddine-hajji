"""Audit 7 (2026-12-03): what the four testers could not read, find or trust, made readable (report pair lines in short names,
places typed on a phone, Inserjeunes labels, « sans mention », the diploma type on list rows, contact retention, classed is not
admitted, the adjusted reorientation estimate, the masters' jobs line, the apprentice pay table first, the profile's save bar)."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
DB = ROOT / "data" / "suptracker.duckdb"


@pytest.fixture
def real_app(monkeypatch):
    """The app reads the committed warehouse whatever an earlier file of the same pytest worker left in SUPTRACKER_DB or in the
    cached connection (CI, 2026-12-08: both API tests read a synthetic warehouse)."""
    from suptracker import api
    monkeypatch.setenv("SUPTRACKER_DB", str(DB))
    api._con.cache_clear()
    yield api
    api._con.cache_clear()


def test_red_team():
    import redteam_lisible as R
    failed = [r for r in R.run(DB, real=DB.exists()) if not r["ok"]]
    assert not failed, failed


def test_insertion_title_served(real_app):
    """The BTS insertion block carries the formation's own title (the card prints Inserjeunes' lower-case label as that title)."""
    if not DB.exists():
        return
    import duckdb
    from fastapi.testclient import TestClient
    api = real_app
    con = duckdb.connect(str(DB), read_only=True)
    cod = con.execute("""SELECT f.cod_aff_form FROM core.formation_year f WHERE f.fili = 'BTS'
                         AND f.session = (SELECT max(session) FROM core.formation_year) ORDER BY f.cod_aff_form LIMIT 400""").fetchall()
    con.close()
    with TestClient(api.app) as tc:
        for (c,) in cod:
            d = tc.get(f"/api/formation/{c}").json()
            ins = d.get("insertion")
            if ins and ins.get("rows"):
                assert ins.get("titre") == d["record"]["fil_lib_voe_acc"]
                return
    raise AssertionError("no BTS with Inserjeunes rows among the first 400")


def test_voeux_rows_carry_the_type(real_app):
    """Mes vœux rows carry the published type (`fili`) the list prints before the filière."""
    if not DB.exists():
        return
    import duckdb
    from fastapi.testclient import TestClient
    api = real_app
    con = duckdb.connect(str(DB), read_only=True)
    cods = [r[0] for r in con.execute("""SELECT cod_aff_form FROM core.formation_year WHERE session = (SELECT max(session)
        FROM core.formation_year) AND fili IN ('BUT', 'BTS', 'Licence') ORDER BY cod_aff_form LIMIT 3""").fetchall()]
    want = dict(con.execute(f"""SELECT cod_aff_form, fili FROM core.formation_year WHERE session = (SELECT max(session)
        FROM core.formation_year) AND cod_aff_form IN ({",".join("?" * len(cods))})""", cods).fetchall())
    con.close()
    with TestClient(api.app) as tc:
        r = tc.post("/api/voeux", json={"params": f"ids={','.join(cods)}&serie=bg&mention=b&spe1=MATHS&spe2=SES"})
    assert r.status_code == 200
    assert {v["cod_aff_form"]: v.get("fili") for v in r.json()["voeux"]} == want
