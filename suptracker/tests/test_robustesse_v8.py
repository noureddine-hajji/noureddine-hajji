"""Pre-registration v8 in SHADOW (owner 2026-12-10): passerelles between jobs, inflow of graduates per family and the Sobol
simulations by groups of hypotheses, through their red team (crafted data; the stored real-data block when the warehouse is
present)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_v8 as R
    real = (ROOT / "data" / "suptracker.duckdb").exists()
    failed = [(n, m) for n, ok, m in R.run(real) if not ok]
    assert not failed, failed
