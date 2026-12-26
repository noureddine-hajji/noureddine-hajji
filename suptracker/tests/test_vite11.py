"""The first screen comes sooner, and it is the page asked for (audit 11, PR 10), through its red team."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]


def test_red_team():
    import redteam_vite11 as R
    failed = [r for r in R.run() if not r["ok"]]
    assert not failed, failed
