"""Owner, 27 December 2026: search cards seen whole on a phone; nothing lost, what prevents a misreading in sight (--browser: heights)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_cartes_courtes as R
    failed = [r for r in R.run() if not r["ok"]]
    assert not failed, failed


def test_real_rows():
    import pytest
    import redteam_cartes_courtes as R
    db = ROOT / "data" / "suptracker.duckdb"
    if not db.exists():
        pytest.skip("no warehouse")
    failed = [r for r in R.run(db, real=True, only=("CC3",)) if not r["ok"]]
    assert not failed, failed
