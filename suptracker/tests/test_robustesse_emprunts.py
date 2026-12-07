"""Pre-registration v4 in SHADOW (owner, 2026-12-07): schools read through their own InserSup row, a BTS borrowing from its
same-title peers, the job reading and their tests, through its red team (crafted data; the stored real-data figures when the
warehouse is present)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_emprunts as R
    real = (ROOT / "data" / "suptracker.duckdb").exists()
    failed = [(n, m) for n, ok, m in R.run(real) if not ok]
    assert not failed, failed
