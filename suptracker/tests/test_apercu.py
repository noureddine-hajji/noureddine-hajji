"""Sprint « fiabilité et vitesse », PR A (owner, 2026-11-30): the Vercel preview check (scripts/apercu.py and its workflow),
through its red team (the app itself on the committed warehouse when it is there)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_apercu as R
    db = ROOT / "data" / "suptracker.duckdb"
    failed = [r for r in R.run(db, real=db.exists()) if not r["ok"]]
    assert not failed, failed
