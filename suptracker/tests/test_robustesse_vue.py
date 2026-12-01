"""PR R1 (owner, 2026-12-01, option B): a job's robustesse read like a formation's (five levels, the central scenario first)."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

REAL_DB = ROOT / "data" / "suptracker.duckdb"


def test_red_team_crafted():
    """The crafted levels, the page's reading and the mutants, on any warehouse (the real checks skip without r35 tables)."""
    import redteam_robustesse_vue as R
    db = REAL_DB if REAL_DB.exists() else None
    if db is None:
        pytest.skip("no warehouse")
    failed = [r for r in R.run(db, real=False) if not r["ok"]]
    assert not failed, failed


def _has(path):
    try:
        from suptracker import robustesse as RB
        import duckdb
        con = duckdb.connect(str(path), read_only=True)
        ok = bool(RB.echelles(con))
        con.close()
        return ok
    except Exception:  # noqa: BLE001
        return False


@pytest.mark.skipif(not (REAL_DB.exists() and _has(REAL_DB)), reason="real warehouse without the robustesse tables")
def test_red_team_on_real_data():
    import redteam_robustesse_vue as R
    failed = [r for r in R.run(REAL_DB, real=True) if not r["ok"]]
    assert not failed, failed
