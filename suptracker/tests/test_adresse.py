"""Audit 12, lot 2: a public answer has one address; a made-up parameter is refused before any read."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]


@pytest.mark.skipif(not (ROOT / "data" / "suptracker.duckdb").is_file(), reason="real warehouse not present")
def test_red_team():
    import redteam_adresse as R
    failed = [r for r in R.run() if not r["ok"]]
    assert not failed, failed
