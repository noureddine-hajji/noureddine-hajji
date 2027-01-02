"""Outside terminale, the four écoles nationales vétérinaires show Parcoursup's rule, never an estimate (PR 17.4), through its red team."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
DB = ROOT / "data" / "suptracker.duckdb"


def test_official_page_says_it():
    import redteam_veto_reorientation as R
    ok, detail = R.ve1(R.Ctx(DB))
    assert ok, detail


def test_known_by_the_official_fields_only():
    from suptracker import reorientation as RO
    ecole = {"form_lib_voe_acc": "Formations des écoles vétérinaires", "contrat_etab": "Public", "nb_voe_pp": 4060, "prop_tot": 206,
             "taux_acces_ens": 6.0, "nb_voe_pp_at": 21, "nb_voe_pc_at": 0, "prop_tot_at": 3}
    b = RO.block(ecole, 2025)
    assert b["ferme"] and b["acces_estime"] is None and (b["candidats"], b["propositions"]) == (21, 3)
    for autre in ({"contrat_etab": "Privé enseignement supérieur"}, {"form_lib_voe_acc": "BTS - Agricole"}, {"form_lib_voe_acc": None}):
        b = RO.block({**ecole, "g_ea_lib_vx": "École nationale vétérinaire", **autre}, 2025)
        assert "ferme" not in b and b["acces_estime"] == 16.9


@pytest.mark.skipif(not DB.exists(), reason="real warehouse not present")
def test_red_team():
    import redteam_veto_reorientation as R
    failed = [r for r in R.run(DB) if not r["ok"]]
    assert not failed, failed
