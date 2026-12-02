"""PR T1 (owner's answers to the red team of 2 Dec 2026): no API documentation in production, a privacy page that says what
the analytics code does, the Prévision card's wording and DATA-LICENSE.md, through the red team (CF1-CF5)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_confiance as R
    failed = [r for r in R.run() if not r["ok"]]
    assert not failed, failed
