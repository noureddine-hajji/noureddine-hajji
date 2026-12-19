"""The next campaign's report on the formation page (owner, 2026-12-19), its rates computed as the official ones, through its red
team (crafted warehouses always; the method measured on the real warehouse when present)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_campagne as R
    failed = [r for r in R.run() if not r["ok"]]
    assert not failed, failed
