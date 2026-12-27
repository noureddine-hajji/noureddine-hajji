"""Sprint 1 of January 2027: four sentences that were false or contradicted another page stay right."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_phrases as R
    failed = [r for r in R.run() if not r["ok"]]
    assert not failed, failed
