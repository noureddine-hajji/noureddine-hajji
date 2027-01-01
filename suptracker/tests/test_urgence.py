"""The 3114, first on the help page (red team UR1-UR7; UR6 in the browser jobs)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]


def test_red_team():
    import redteam_urgence as R
    failed = [r for r in R.run() if not r["ok"]]
    assert not failed, failed


def test_without_a_browser_the_skip_is_said():
    import browser_nightly as B
    import redteam_urgence as R
    assert B.judge("urgence", R.run(checks={"UR6"}), ("UR6",)), "a skipped browser check must be a problem for the nightly run"
