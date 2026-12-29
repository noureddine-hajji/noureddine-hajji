"""The 44 px targets on a phone (PO1, and the anchors of the seeded bugs; the browser part runs every night)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))


def test_red_team():
    import redteam_pouce as R
    failed = [r for r in R.run() if not r["ok"]]
    assert not failed, failed
