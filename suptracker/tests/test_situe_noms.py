"""The names on « Où je me situe », through their red team; SN5 (browser) runs in browser_nightly."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
REAL_DB = ROOT / "data" / "suptracker.duckdb"


@pytest.mark.parametrize("real", [False, pytest.param(True, marks=pytest.mark.skipif(not REAL_DB.is_file(), reason="real warehouse not present"))])
def test_red_team(real):
    import redteam_situe_noms as R
    failed = [r for r in R.run(REAL_DB, real) if not r["ok"]]
    assert not failed, failed
