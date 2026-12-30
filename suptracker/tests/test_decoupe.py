"""The page script is written by domain and served in one file (sprint 8.2), through its red team."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]


def test_red_team():
    import redteam_decoupe as R
    failed = [r for r in R.run() if not r["ok"]]
    assert not failed, failed
