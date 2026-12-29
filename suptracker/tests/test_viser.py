"""« Viser plus haut » in Mes vœux (owner, 29 December 2026)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]


def test_red_team():
    import redteam_viser as R
    failed = [r for r in R.run() if not r["ok"]]
    assert not failed, failed
