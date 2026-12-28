"""Sprint 2, PR 2.1 (owner, 2026-12-27): « Retour » and the way back from the profile to the formation, through their red team."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]


def test_red_team():
    import redteam_retour as R
    failed = [r for r in R.run() if not r["ok"]]
    assert not failed, failed
