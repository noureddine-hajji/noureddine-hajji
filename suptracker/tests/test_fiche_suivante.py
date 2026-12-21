"""Rule 6 (owner, 2026-12-18): the next campaign's figures the Parcoursup fiche publishes, quoted with their year on the formation
page, through its red team (crafted warehouses and the card in Node)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_fiche_suivante as R
    failed = [r for r in R.run() if not r["ok"]]
    assert not failed, failed
