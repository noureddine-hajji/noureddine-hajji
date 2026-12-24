"""The place named in the search words (red team LN1-LN4)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_lieu_nomme as R
    failed = [r for r in R.run() if not r["ok"]]
    assert not failed, failed
