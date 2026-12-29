"""The way to the map and back on a phone (VC1, and the anchors of the seeded bugs; the browser part runs every night)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))


def test_red_team():
    import redteam_vers_carte as R
    failed = [r for r in R.run() if not r["ok"]]
    assert not failed, failed
