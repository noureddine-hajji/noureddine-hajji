"""The Licences Portail Santé and the Observatoire: read once per warehouse, and the same answers."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]


def test_red_team():
    import redteam_listes_gardees as R
    failed = [r for r in R.run() if not r["ok"]]
    assert not failed, failed


@pytest.mark.skipif(not (ROOT / "data" / "suptracker.duckdb").is_file(), reason="real warehouse not present")
def test_red_team_on_real_data():
    import redteam_listes_gardees as R
    failed = [r for r in R.run(real=True, only=["LG1", "LG2", "LG3", "LG4", "LG6"]) if not r["ok"]]
    assert not failed, failed
