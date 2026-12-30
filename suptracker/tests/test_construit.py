"""Audit 14: the data build never holds the key that puts the site online: see scripts/redteam_construit.py."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import redteam_construit as R  # noqa: E402


def test_red_team():
    db = ROOT / "data" / "suptracker.duckdb"
    res = R.run(str(db) if db.exists() else None)
    assert len(res) == len(R.CHECKS) and not [r for r in res if not r["ok"]], [r for r in res if not r["ok"]]
