"""30 December 2026: the formation page's route reads a few formations at a time; the others wait, and the rest of the site answers."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
DB = ROOT / "data" / "suptracker.duckdb"


@pytest.mark.skipif(not DB.is_file(), reason="real warehouse not present")
def test_red_team():
    import redteam_limite_fiche as R
    failed = [r for r in R.run(DB) if not r["ok"]]
    assert not failed, failed
