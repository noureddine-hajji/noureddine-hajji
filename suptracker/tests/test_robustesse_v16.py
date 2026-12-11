"""Pre-registrations v16 and v17 (owner, 11 December 2026): the version 1 chain of the specification's revision 125 in shadow
(stable employment and salary, model 3.6 corrected, ELECTRE Tri-B per draw, T3, gate), through its red team (crafted data; the
published files reproduced when the warehouse is present)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_v16 as R
    real = (ROOT / "data" / "suptracker.duckdb").exists()
    failed = [(n, m) for n, ok, m in R.run(real) if not ok]
    assert not failed, failed
