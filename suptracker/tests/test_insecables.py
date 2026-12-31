"""French spaces that never open or close a line (red team IN1-IN8; IN3 to IN6 in the browser jobs)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_insecables as R
    failed = [r for r in R.run() if not r["ok"]]
    assert not failed, failed
