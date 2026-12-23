"""Wave 0 PR 3 (SC-02): require active-cycle map presence to count a safety wish or suggest Plan B / Compléter."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import duckdb
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from suptracker import liste as LI  # noqa: E402
from suptracker import planb as PB  # noqa: E402
from suptracker import voeux as VX  # noqa: E402

REAL_DB = ROOT / "data" / "suptracker.duckdb"
APP_JS = ROOT / "suptracker" / "static" / "app.js"


def test_read_list_excludes_absente_carte_from_sure_and_large():
    """Unit check: a historical securite formation absent from the active map stays readable but never counts as sure/large."""
    v_absent = {"status": "ok", "zone": "securite", "uncertain": False, "small_cohort": False,
                "absente_carte": True, "large": True, "serie": "bg"}
    r = VX.read_list([v_absent])
    assert r["zones"]["securite"] == 1
    assert r["securite_sure"] == 0
    assert r["securite_large"] == 0
    assert any(m["code"] == "aucune_securite" for m in r["messages"])

    v_present = {**v_absent, "absente_carte": False}
    r2 = VX.read_list([v_absent, v_present])
    assert r2["securite_sure"] == 1
    assert r2["securite_large"] == 1
    assert not any(m["code"] == "aucune_securite" for m in r2["messages"])


def test_planb_usable_rejects_absente_carte():
    """planb.usable rejects formations marked absente_carte."""
    row = {"zone": "securite", "rate_fragile": False, "small_cohort": False, "absente_carte": True,
           "taux_acces_ens": 80.0, "cdf": 0.7}
    assert PB.usable(row) is False
    assert PB.usable({**row, "absente_carte": False}) is True


def test_browser_twins_match_python_for_absente_carte():
    """app.js readList() and pbUsable() enforce the same absente_carte rule as voeux.read_list() and planb.usable()."""
    node = shutil.which("node")
    assert node, "node required"
    js = APP_JS.read_text(encoding="utf-8")
    i = js.index("function readList(vx)")
    j = js.index("function whyBetter(", i)
    snippet = js[i:j]
    prog = f"""
const VX_SITUATED = ["securite", "cible", "ambitieux", "hors_profil"];
const ZONE_RANK = {{ hors_profil: 0, ambitieux: 1, cible: 2, securite: 3 }};
const isNum = (x) => typeof x === "number" && Number.isFinite(x);
{snippet}
const absent = {{ status: "ok", zone: "securite", uncertain: false, small_cohort: false, absente_carte: true, large: true, serie: "bg", taux_acces_ens: 85, position: 0.8, rate_fragile: false }};
const present = {{ ...absent, absente_carte: false }};
console.log(JSON.stringify({{
  r_absent: readList([absent]),
  r_both: readList([absent, present]),
  u_absent: pbUsable(absent),
  u_present: pbUsable(present),
}}));
"""
    out = json.loads(subprocess.run([node, "-e", prog], capture_output=True, text=True, check=True).stdout)
    assert out["r_absent"]["securite_sure"] == 0
    assert out["r_absent"]["securite_large"] == 0
    assert any(m["code"] == "aucune_securite" for m in out["r_absent"]["messages"])
    assert out["r_both"]["securite_sure"] == 1
    assert out["r_both"]["securite_large"] == 1
    assert out["u_absent"] is False
    assert out["u_present"] is True


@pytest.mark.skipif(not REAL_DB.is_file(), reason="real warehouse not present")
def test_sc02_real_warehouse_4157_and_17857():
    """SC-02 acceptance test on the real warehouse: 4157 stays readable without completing safety; 17857 never suggested."""
    con = duckdb.connect(str(REAL_DB), read_only=True)
    try:
        absent = set(LI.absentes(con)["codes"])
        assert "4157" in absent

        ev = VX.evaluate(con, ["4157"], serie="bg", dkey="MATHS|SES", mention="ab")
        v = ev["voeux"][0]
        assert v["status"] == "ok"
        # owner, 2026-12-22: once the newest map leads the lists, a formation off it has no zone at all
        assert v["zone"] is None if LI.absentes(con).get("retirees") else v["zone"] == "securite"
        assert v["absente_carte"] is True
        assert ev["lecture"]["securite_sure"] == 0
        assert ev["lecture"]["securite_large"] == 0
        assert any(m["code"] == "aucune_securite" for m in ev["lecture"]["messages"])

        # A verified current safety option qualifies
        ev_ok = VX.evaluate(con, ["4157", "10450"], serie="bg", dkey="MATHS|SES", mention="ab")
        assert "10450" not in absent
        assert ev_ok["lecture"]["securite_sure"] >= 1

        # Neither Plan B nor Completer suggests any absent code (including 17857 for 28456)
        for pool in (False, True):
            pb = PB.plan_b(con, "28456", serie="bg", dkey="MATHS|SES", mention="ab", academie="Toulouse", pool=pool)
            items = pb["candidates"] if pool else pb["alternatives"]
            suggested = {x["cod_aff_form"] for x in items}
            assert "17857" not in suggested
            assert not (suggested & absent)

            comp = VX.completer(con, ["28456"], serie="bg", dkey="MATHS|SES", mention="ab", academie="Toulouse", pool=pool)
            comp_codes = {x["cod_aff_form"] for fl in comp["filieres"] for x in (fl["candidates"] if pool else fl["formations"])}
            assert "17857" not in comp_codes
            assert not (comp_codes & absent)
    finally:
        con.close()
