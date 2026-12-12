"""Audit 7 round 8 (2026-12-12): no pair estimate on too few bac général candidates, a job's other scenario never a contradiction,
the « absente » badge's reason tap-readable, the apprenticeship offer's button outside the fold when the search asks for it, the
admits' position beside an ambitious zone, the search from the town first, an adult's note in the jury tab, plain words."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_tour8 as R
    failed = [r for r in R.run() if not r["ok"]]
    assert not failed, failed
