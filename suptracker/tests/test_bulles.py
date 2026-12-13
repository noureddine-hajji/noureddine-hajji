"""Option A (owner, 2026-12-13): two key figures side by side on the search card and in L'essentiel (the profile's figure with
the official rate in small type, the admits at or below the student's level), the card's facts as one line of small text."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_bulles as R
    failed = [r for r in R.run() if not r["ok"]]
    assert not failed, failed
