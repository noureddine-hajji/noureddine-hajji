"""The tables read by a screen reader (red team TB1-TB6; TB3 and TB4 in the browser jobs)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_tableaux as R
    failed = [r for r in R.run() if not r["ok"]]
    assert not failed, failed
