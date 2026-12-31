"""The gestures that dropped the keyboard at the top of the page, and the lists that open a page (red team FL1-FL5; FL2-FL5 in the browser jobs)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]


def test_red_team():
    import redteam_focus_listes as R
    failed = [r for r in R.run() if not r["ok"]]
    assert not failed, failed
