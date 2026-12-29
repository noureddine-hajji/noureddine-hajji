"""« Oui, si » explained by SupCompass (owner, 29 December 2026), through its red team; OS6 and OS8 (browser) run in browser_nightly."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
REAL_DB = ROOT / "data" / "suptracker.duckdb"


def test_red_team():
    import redteam_ouisi as R
    failed = [r for r in R.run() if not r["ok"]]
    assert not failed, failed


@pytest.mark.skipif(not REAL_DB.exists(), reason="real warehouse not available")
def test_red_team_real():
    import redteam_ouisi as R
    failed = [r for r in R.run(REAL_DB, real=True, checks={"OS2", "OS3"}) if not r["ok"]]
    assert not failed, failed
