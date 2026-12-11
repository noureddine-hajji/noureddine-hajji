"""Pre-registration v13 in SHADOW (owner 2026-12-10, exploratory): the second ladder up to every formation (one-sided C test,
engineering and business schools pooled, Céreq D corrected by the median gap), through its red team (crafted data; the stored
real-data block when the warehouse is present)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_echelle13 as R
    real = (ROOT / "data" / "suptracker.duckdb").exists()
    failed = [(n, m) for n, ok, m in R.run(real) if not ok]
    assert not failed, failed
