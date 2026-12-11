"""Pre-registration v14 in SHADOW (owner, December 2026, exploratory): prépas and BPJEPS through published figures chained (level E)
on top of version 13's stored ladder, through its red team (crafted data; the stored real-data block when the warehouse is
present)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_echelle14 as R
    real = (ROOT / "data" / "suptracker.duckdb").exists()
    failed = [(n, m) for n, ok, m in R.run(real) if not ok]
    assert not failed, failed
