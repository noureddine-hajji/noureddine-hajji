"""PR 19.4: an old tab never restores a profile or draft erased in another tab."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]


def test_red_team():
    import redteam_deux_onglets as R
    failed = [r for r in R.run(browser=False) if not r["ok"]]
    assert not failed, failed
