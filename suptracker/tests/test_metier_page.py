"""PR M1 (owner, 2026-12-01): the job pages say the same thing everywhere (links, titles, start counts, merged routes)."""
import sys
from pathlib import Path

import duckdb
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

from suptracker import metiers as MT  # noqa: E402
from synthetic import cached_build, make_onisep_zips, make_raw  # noqa: E402

REAL_DB = ROOT / "data" / "suptracker.duckdb"


@pytest.fixture(scope="module")
def syn(tmp_path_factory):
    d = tmp_path_factory.mktemp("metier_page")
    make_raw(d / "raw")
    src = make_onisep_zips(d / "sources")
    db = cached_build(d / "raw", d / "w.duckdb", success_source=None, poursuite_sources=None, cereq_source=None, onisep_sources=src)
    return db, src


def test_titre():
    assert MT.titre("infirmier/ère", "infirmier", "infirmière") == "Infirmier / Infirmière"
    assert MT.titre("x", "développeur informatique", "développeuse informatique") == "Développeur / Développeuse informatique"
    assert MT.titre("comptable", "comptable", "comptable") == "Comptable"
    assert MT.titre("x", "ingénieur d'exploitation", "ingénieur / ingénieure d'exploitation") == "Ingénieur / ingénieure d'exploitation"
    assert MT.titre("nom seul", None, None) == "Nom seul"


def test_catalogue_fields(syn):
    db, _ = syn
    c = duckdb.connect(str(db), read_only=True)
    cat = MT.catalogue(c)
    assert cat["fields"][6:9] == ["titre", "statut", "n_depart"]
    row = next(r for r in cat["rows"] if r[0] == "MET.1")
    assert row[6] == "Comptable" and row[7] == "postbac" and row[8] > 0


def test_red_team_on_synthetic(syn):
    import redteam_metier_page as R
    db, src = syn
    failed = [r for r in R.run(db, sources=src) if not r["ok"]]
    assert not failed, failed


def _has(path):
    try:
        con = duckdb.connect(str(path), read_only=True)
        n = con.execute("SELECT count(*) FROM core.onisep_metier_genre").fetchone()[0]
        con.close()
        return n > 0
    except Exception:  # noqa: BLE001
        return False


@pytest.mark.skipif(not (REAL_DB.exists() and _has(REAL_DB)), reason="real warehouse without the PR M1 table (run the data workflow)")
def test_red_team_on_real_data():
    import redteam_metier_page as R
    failed = [r for r in R.run(REAL_DB, real=True) if not r["ok"]]
    assert not failed, failed
