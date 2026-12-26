"""« Nouvelle » said only of a formation the newest map lists first; a second place on its formation (owner, 2026-12-25)."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
REAL_DB = ROOT / "data" / "suptracker.duckdb"


@pytest.mark.parametrize("real", [False, pytest.param(True, marks=pytest.mark.skipif(not REAL_DB.is_file(), reason="real warehouse not present"))])
def test_redteam(real):
    import redteam_arrivee as R
    failed = [r for r in R.run(REAL_DB, real) if not r["ok"]]
    assert not failed, failed
