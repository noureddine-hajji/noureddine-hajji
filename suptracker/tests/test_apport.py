"""What SupCompass adds, which years it holds, the official dates (red team AP1-AP6)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_apport as R
    failed = [r for r in R.run() if not r["ok"]]
    assert not failed, failed
