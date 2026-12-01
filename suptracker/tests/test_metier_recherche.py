"""PR M2 (owner, 2026-12-01): the job search as cards, by Onisep interest and level, read in the browser."""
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
    d = tmp_path_factory.mktemp("metier_recherche")
    make_raw(d / "raw")
    src = make_onisep_zips(d / "sources")
    db = cached_build(d / "raw", d / "w.duckdb", success_source=None, poursuite_sources=None, cereq_source=None, onisep_sources=src)
    return db, src


def test_first_sentence():
    assert MT.first_sentence("Le ou la comptable tient les comptes. Il prépare le bilan.") == "Le ou la comptable tient les comptes."
    assert MT.first_sentence("Un seul « texte » sans fin") == "Un seul « texte » sans fin"
    assert MT.first_sentence(None) is None and MT.first_sentence("") is None


def test_catalogue_fields(syn):
    db, _ = syn
    c = duckdb.connect(str(db), read_only=True)
    cat = MT.catalogue(c)
    assert cat["fields"][9:] == ["accroche", "interets", "niveau_rang"]
    row = next(r for r in cat["rows"] if r[0] == "MET.1")
    assert row[9] == "Le ou la comptable tient les comptes d'une entreprise."
    assert [cat["interets"][i][1] for i in row[10]] == ["J'aime jongler avec les chiffres", "J'aime organiser, gérer"]
    d = MT.detail(c, "MET.1")
    assert d["associes"] == [{"id": "MET.2", "titre": MT.titre("expert / e-comptable", None, None)}]


def test_red_team_on_synthetic(syn):
    import redteam_metier_recherche as R
    db, src = syn
    failed = [r for r in R.run(db, sources=src) if not r["ok"]]
    assert not failed, failed


def _has(path):
    try:
        con = duckdb.connect(str(path), read_only=True)
        n = con.execute("SELECT count(*) FROM core.onisep_metier_fiche").fetchone()[0]
        con.close()
        return n > 0
    except Exception:  # noqa: BLE001
        return False


@pytest.mark.skipif(not (REAL_DB.exists() and _has(REAL_DB)), reason="real warehouse without the PR M2 tables (run the data workflow)")
def test_red_team_on_real_data():
    import redteam_metier_recherche as R
    failed = [r for r in R.run(REAL_DB, real=True) if not r["ok"]]
    assert not failed, failed
