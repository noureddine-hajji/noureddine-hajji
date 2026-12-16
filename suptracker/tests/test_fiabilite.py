"""Zone reliability (owner, 2026-12-16): « fiabilité : forte / moyenne / faible » beside the zone's category; a « forte »
sécurité is exactly a « sécurité solide »."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_fiabilite as R
    failed = [r for r in R.run() if not r["ok"]]
    assert not failed, failed
