"""Pre-registration v12 in SHADOW (owner 2026-12-10): one figure for every formation (ladder A, B, C, D with its confidence,
CPGE included), through its red team (crafted data; the stored real-data block when the warehouse is present)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_echelle as R
    real = (ROOT / "data" / "suptracker.duckdb").exists()
    failed = [(n, m) for n, ok, m in R.run(real) if not ok]
    assert not failed, failed
