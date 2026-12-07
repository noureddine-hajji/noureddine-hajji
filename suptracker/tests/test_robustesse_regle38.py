"""Rule 3.8 of the specification in SHADOW (pre-registration v3, owner 2026-12-07): the three criteria, the frozen profiles, ELECTRE
Tri-B and the probabilised class, through its red team (crafted data; the stored real-data figures when the warehouse is present)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_regle38 as R
    real = (ROOT / "data" / "suptracker.duckdb").exists()
    failed = [(n, m) for n, ok, m in R.run(real) if not ok]
    assert not failed, failed
