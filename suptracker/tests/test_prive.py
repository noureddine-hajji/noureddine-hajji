"""Sprint 1, PR 1.2 (owner, 2026-11-29): a student's personal list never travels in an address; through its red team
(the GET/POST comparison on the committed warehouse when it is there)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_prive as R
    db = ROOT / "data" / "suptracker.duckdb"
    failed = [r for r in R.run(db, real=db.exists()) if not r["ok"]]
    assert not failed, failed
