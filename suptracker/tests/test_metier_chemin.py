"""PR M3 (owner, 2026-12-01): the job page lists each formation once, under its route, nearest first."""
import sys
from pathlib import Path

import duckdb
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

from suptracker import parcours as PA  # noqa: E402
from synthetic import cached_build, make_onisep_zips, make_raw  # noqa: E402

REAL_DB = ROOT / "data" / "suptracker.duckdb"


@pytest.fixture(scope="module")
def syn(tmp_path_factory):
    d = tmp_path_factory.mktemp("metier_chemin")
    make_raw(d / "raw")
    src = make_onisep_zips(d / "sources")
    db = cached_build(d / "raw", d / "w.duckdb", success_source=None, poursuite_sources=None, cereq_source=None, onisep_sources=src)
    return db, src


def test_rows_carry_rate_and_position(syn):
    db, _ = syn
    c = duckdb.connect(str(db), read_only=True)
    p = PA.for_metier(c, "MET.1")
    # PR T5: a 10th value, the paid flag (planb.paid)
    assert p and p["routes"] and all(len(f) == 10 and isinstance(f[9], bool) for r in p["routes"] for f in r["formations"])


def test_red_team_on_synthetic(syn):
    import redteam_metier_chemin as R
    db, src = syn
    failed = [r for r in R.run(db, sources=src) if not r["ok"]]
    assert not failed, failed


def _has(path):
    try:
        con = duckdb.connect(str(path), read_only=True)
        n = con.execute("SELECT count(*) FROM core.onisep_metier_associe").fetchone()[0]
        con.close()
        return n > 0
    except Exception:  # noqa: BLE001
        return False


@pytest.mark.skipif(not (REAL_DB.exists() and _has(REAL_DB)), reason="real warehouse without the PR M2 tables (run the data workflow)")
def test_red_team_on_real_data():
    import redteam_metier_chemin as R
    failed = [r for r in R.run(REAL_DB, real=True) if not r["ok"]]
    assert not failed, failed
