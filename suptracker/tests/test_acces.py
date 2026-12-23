"""Accessibility step (audit 9): focus, announcements, chart values, paper (red team AC1-AC5)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_acces as R
    failed = [r for r in R.run() if r["ok"] is False]
    assert not failed, failed
