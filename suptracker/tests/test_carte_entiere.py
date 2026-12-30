"""30 December 2026: a source file read half never becomes the site's data: see scripts/redteam_carte_entiere.py."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import redteam_carte_entiere as R  # noqa: E402


def test_red_team():
    db = ROOT / "data" / "suptracker.duckdb"
    res = R.run(db, real=db.exists())
    assert len(res) == len(R.CHECKS) and not [r for r in res if not r["ok"]], [r for r in res if not r["ok"]]
