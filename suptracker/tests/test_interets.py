"""« Je ne sais pas quoi faire » (owner, 2026-12-11): interests -> jobs -> families of Parcoursup diplomas, and the page."""
import sys
from pathlib import Path

import duckdb
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

from suptracker import interets as IN  # noqa: E402
from suptracker import onisep as ON  # noqa: E402
from synthetic import cached_build, make_onisep_zips, make_raw  # noqa: E402

REAL_DB = ROOT / "data" / "suptracker.duckdb"


@pytest.fixture(scope="module")
def syn(tmp_path_factory):
    d = tmp_path_factory.mktemp("interets")
    make_raw(d / "raw")
    src = make_onisep_zips(d / "sources")
    return cached_build(d / "raw", d / "w.duckdb", success_source=None, poursuite_sources=None, cereq_source=None, onisep_sources=src)


def test_selection_is_validated():
    p = {"interets": [["A", 1], ["B", 1]], "metiers": [], "familles": [], "n_parcours": 0, "regles": IN.regles()}
    assert IN.choix_ok(p, [1, 0]) == [1, 0]
    for bad in ([], [0, 0], [2], [True], ["0"], [0, 1, 0], None, 0):
        assert IN.choix_ok(p, bad) is None and IN.lire(p, bad) is None
    assert IN.lire(p, [0]) == {"metiers": [], "familles": [], "generales": [], "n": 0, "n_parcours": 0, "par_niveau": {}, "peu": False,
                               "precis": [], "apres": [], "n_apres": 0, "n_sans": 0}


def test_owner_order_all_ticked_interests_first():
    job = lambda i, ints, fams=(): [f"MET.{i}", f"Métier {i}", "postbac", list(ints), list(fams), []]  # noqa: E731
    p = {"interets": [["A", 0], ["B", 0], ["C", 0]], "regles": IN.regles(), "n_parcours": 4,
         "metiers": [job(1, [0], [0]), job(2, [0, 1, 2], [1]), job(3, [1, 2], [0]), job(4, [2])],
         "familles": [["T", "X", "T · X", "/diplome/t/x", "/#/recherche/x", 3, 2, False, 0], ["T", "Y", "T · Y", "/diplome/t/y", "/#/recherche/y", 3, 1, False, 0]]}
    r = IN.lire(p, [0, 1, 2])
    assert r["metiers"] == [[1, 3], [2, 2], [0, 1], [3, 1]] and r["par_niveau"] == {3: 1, 2: 1, 1: 2}
    assert r["familles"] == [[1, 3, 1, 1], [0, 2, 1, 2]]          # the family of the three-interest job first


def test_staps_takes_all_its_parcours_sheets():
    staps = "Sciences et Techniques des Activités Physiques et Sportives"
    forms = [("F1", f"licence mention {staps.lower()} management du sport", "licence", None, None),
             ("F2", f"licence mention {staps.lower()} éducation et motricité", "licence", None, None),
             ("F3", f"licence pro mention {staps.lower()} animation", "licence pro", None, None)]
    idx = ON.index(forms)
    assert ON.match(idx, "Licence", staps) == (["F1", "F2"], "licence_parcours")
    assert ON.match(idx, "Licence", "Sciences et Techniques") == ([], "licence_sans_fiche")


def test_red_team_on_synthetic(syn):
    import redteam_interets as R
    failed = [r for r in R.run(syn) if not r["ok"]]
    assert not failed, failed


def _has(path):
    try:
        con = duckdb.connect(str(path), read_only=True)
        n = con.execute("SELECT count(*) FROM core.parcours_metier").fetchone()[0]
        con.close()
        return n > 0
    except Exception:  # noqa: BLE001
        return False


@pytest.mark.skipif(not (REAL_DB.exists() and _has(REAL_DB)), reason="real warehouse without the job routes (run the data workflow)")
def test_red_team_on_real_data():
    import redteam_interets as R
    failed = [r for r in R.run(REAL_DB, real=True) if not r["ok"]]
    assert not failed, failed
