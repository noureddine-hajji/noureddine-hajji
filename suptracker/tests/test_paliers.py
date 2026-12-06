"""Sprint A5 (owner, 2026-12-06): three test tiers (scripts/tiers.py, the CI workflow), through their red team."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_paliers as R
    failed = [r for r in R.run() if not r["ok"]]
    assert not failed, failed
