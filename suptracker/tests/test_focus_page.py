"""The keyboard focus after a redraw and the long help texts on a phone (audit 12, lot 3); FP3 (browser) runs in browser_nightly."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]


def test_red_team():
    import redteam_focus_page as R
    failed = [r for r in R.run() if not r["ok"]]
    assert not failed, failed
