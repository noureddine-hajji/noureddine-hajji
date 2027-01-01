"""A diploma missing from the data no longer breaks a page (PR 17.1, 1 January 2027), through its red team."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
REAL_DB = ROOT / "data" / "suptracker.duckdb"


@pytest.mark.parametrize("argv", [[], pytest.param(["--real"], marks=pytest.mark.skipif(not REAL_DB.is_file(), reason="real warehouse not present"))])
def test_red_team(argv, capsys):
    import redteam_diplome_absent as R
    assert R.main(argv) == 0, capsys.readouterr().out
