"""Harvests that cannot write in the repository (audit 11, PR 9), through their red team."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]


def test_red_team():
    import redteam_moisson as R
    failed = [r for r in R.run() if not r["ok"]]
    assert not failed, failed
