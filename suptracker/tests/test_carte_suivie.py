"""The site follows the newest Parcoursup map (owner, 2026-12-22), through its red team (crafted exports and warehouses, the page)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_carte_suivie as R
    failed = [r for r in R.run() if not r["ok"]]
    assert not failed, failed
