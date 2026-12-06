"""Robustesse remodel, phase 1 (owner, 2026-12-06): diagnostics 1.8 and stability T3 of the current model, shadow only,
through its red team (crafted data; the stored real-data block when the warehouse is present)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_diagnostics as R
    real = (ROOT / "data" / "suptracker.duckdb").exists()
    failed = [(n, m) for n, ok, m in R.run(real) if not ok]
    assert not failed, failed
