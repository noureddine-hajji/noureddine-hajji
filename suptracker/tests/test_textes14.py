"""Audit 14, false or outdated texts: see scripts/redteam_textes14.py."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import redteam_textes14 as R  # noqa: E402


def test_red_team():
    db = ROOT / "data" / "suptracker.duckdb"
    res = R.run(str(db) if db.exists() else None)
    assert len(res) == len(R.CHECKS) and not [r for r in res if not r["ok"]], [r for r in res if not r["ok"]]
