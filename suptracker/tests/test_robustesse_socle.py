"""Pre-registration v11 in SHADOW (owner 2026-12-10, CDC rev 109 step 1): the socle (E1 per cell, the three crosswalks, the
checks) and the coverage report, through their red team (crafted data; the stored real-data block when the warehouse is present)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_socle as R
    real = (ROOT / "data" / "suptracker.duckdb").exists()
    failed = [(n, m) for n, ok, m in R.run(real) if not ok]
    assert not failed, failed
