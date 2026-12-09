"""Module 3.1 in SHADOW (pre-registration v7, owner 2026-12-09): the common AI-exposure factor of the five measures, through its
red team (simulated data; the stored real-data block when the warehouse is present)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_facteur as R
    real = (ROOT / "data" / "suptracker.duckdb").exists()
    failed = [(n, m) for n, ok, m in R.run(real) if not ok]
    assert not failed, failed
