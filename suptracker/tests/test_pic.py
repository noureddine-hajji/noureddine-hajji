"""Sprint 1, PR 1.3 (owner, 2026-11-29): holding the vœux peak (hourly monitor, issue, monthly mirror, procedure), through its
red team (the monitor's checks on the committed warehouse when it is there)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_pic as R
    db = ROOT / "data" / "suptracker.duckdb"
    failed = [r for r in R.run(db if db.exists() else None) if not r["ok"]]
    assert not failed, failed
