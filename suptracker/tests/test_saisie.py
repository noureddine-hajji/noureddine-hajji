"""The answers typed in the lists of « Mon profil » (red team SA1-SA5; SA4 in the browser jobs)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_saisie as R
    failed = [r for r in R.run() if not r["ok"]]
    assert not failed, failed
