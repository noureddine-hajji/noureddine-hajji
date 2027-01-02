"""PR 18.7: « Portes ouvertes » is reachable from both menus with the right active tab."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]


def test_red_team():
    import redteam_menus as R
    failed = [r for r in R.run(browser=False) if not r["ok"]]
    assert not failed, failed
