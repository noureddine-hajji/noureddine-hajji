import sys
from pathlib import Path

import duckdb
import pytest

from suptracker import api  # noqa: F401 - first: it loads the parts in the order of PARTIES, which fixes the order of the routes
from suptracker import api_zones
from suptracker.api_socle import _con

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
DB = Path(__file__).resolve().parents[1] / "data" / "suptracker.duckdb"


@pytest.mark.skipif(not DB.exists(), reason="real warehouse not present")
def test_shared_list_can_identify_absence_without_profile(monkeypatch):
    codes = ["24013", "23034", "9320", "26631", "26660", "8318"]
    with duckdb.connect(str(DB), read_only=True) as db:
        present = {code for code, in db.execute("""
            SELECT cod_aff_form FROM core.carto_nouvelle
            WHERE carto_session = 2027 AND list_contains(?, cod_aff_form)
        """, [codes]).fetchall()}
    assert present == {"8318"}
    monkeypatch.setenv("SUPTRACKER_DB", str(DB))
    _con.cache_clear()
    try:
        rows = api_zones.reorientation_voeux(",".join(codes))["voeux"]
        assert {v["cod_aff_form"] for v in rows if v.get("hors_carte") == 2027} == set(codes) - present
        assert {v["cod_aff_form"] for v in rows if v.get("lps")} == {"26631", "26660"}
        assert all(v["status"] == "ok" for v in rows)
    finally:
        _con.cache_clear()


def test_no_warning_from_an_inactive_map(monkeypatch):
    class Empty:
        def cursor(self):
            return self

    monkeypatch.setattr(api_zones, "_con", Empty)
    monkeypatch.setattr(api_zones.CSV, "principaux", lambda con, codes: codes)
    monkeypatch.setattr(api_zones.RO, "for_codes", lambda con, codes: {})
    monkeypatch.setattr(api_zones, "_with_groups", lambda codes: codes)
    monkeypatch.setattr(api_zones.VX, "dater", lambda con, rows: None)
    monkeypatch.setattr(api_zones.PB, "paid", lambda row: False)
    monkeypatch.setattr(api_zones.PB, "complement_of", lambda row: None)
    monkeypatch.setattr(api_zones.MU, "compte", len)
    record = dict(cod_aff_form="24013", contrat_etab="Public", form_lib_voe_acc="", detail_forma="")
    monkeypatch.setattr(api_zones, "rows", lambda sql, params=None: [record.copy()] if params else [{"s": 2025}])
    monkeypatch.setattr(api_zones.LST, "absentes", lambda con: {"codes": ["24013"], "carte_session": 2025})
    assert "hors_carte" not in api_zones.reorientation_voeux("24013")["voeux"][0]


@pytest.mark.skipif(not DB.exists(), reason="real warehouse not present")
def test_red_team():
    import redteam_liste_carte2027 as R
    failed = [r for r in R.run(DB) if not r["ok"]]
    assert not failed, failed
    assert len(list(R.mutants(R.APP.read_text(encoding="utf-8")))) == 7      # every anchor of the browser part is still in the page
