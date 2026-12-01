"""PR S1 (owner, 2026-12-01): « Combien gagnent les diplômés ? » (InserSup's published salaries, the Céreq national median)."""
import sys
from pathlib import Path

import duckdb
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

REAL_DB = ROOT / "data" / "suptracker.duckdb"


def test_red_team_on_crafted_data():
    import redteam_salaires as R
    failed = [r for r in R.run() if not r["ok"]]
    assert not failed, failed


def _has(path):
    try:
        con = duckdb.connect(str(path), read_only=True)
        n = con.execute("SELECT count(*) FROM core.insersup WHERE salaire_q2_18 IS NOT NULL").fetchone()[0]
        con.close()
        return n > 0
    except Exception:  # noqa: BLE001
        return False


@pytest.mark.skipif(not (REAL_DB.exists() and _has(REAL_DB)), reason="real warehouse without InserSup salaries")
def test_red_team_on_real_data():
    import redteam_salaires as R
    failed = [r for r in R.run(REAL_DB, real=True) if not r["ok"]]
    assert not failed, failed
