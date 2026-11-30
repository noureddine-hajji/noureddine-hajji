"""Sprint « fiabilité et vitesse », PR B, parts C and D (owner, 2026-11-30): warming the live site after a production
deployment and its daily phone speed check, through their red team (the app itself on the committed warehouse when it is there)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_enligne as R
    db = ROOT / "data" / "suptracker.duckdb"
    failed = [r for r in R.run(db, real=db.exists()) if not r["ok"]]
    assert not failed, failed
