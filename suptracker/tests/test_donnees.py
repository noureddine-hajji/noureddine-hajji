"""PR T2 (owner's answers to the red team of 2 Dec 2026): the 2027 map guard, the « Données pas à jour » alarm, decision 9 (three
data builds a week near 4 GB) and the daily build's gate, through the red team (DS1-DS7); DS6 on the committed warehouse."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

REAL_DB = ROOT / "data" / "suptracker.duckdb"


def test_red_team():
    import redteam_donnees as R
    failed = [r for r in R.run() if not r["ok"]]
    assert not failed, failed


@pytest.mark.skipif(not REAL_DB.exists(), reason="real warehouse not present")
def test_red_team_on_real_data():
    import redteam_donnees as R
    failed = [r for r in R.run(REAL_DB, real=True, checks={"DS6"}) if not r["ok"]]
    assert not failed, failed
