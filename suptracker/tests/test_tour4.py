"""Audit 7 round 4 (2026-12-04): Compléter prints Mes vœux's position figure, the small-cohort badge says what an admit is, one name
per formation in Mes vœux and an absence explained, the lift worded, the profile form invents nothing, the insertion tables stacked,
one official apprentice amount quoted, the formation continue fee quoted for an adult."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
DB = ROOT / "data" / "suptracker.duckdb"


def test_red_team():
    import redteam_tour4 as R
    failed = [r for r in R.run(DB, real=DB.exists()) if not r["ok"]]
    assert not failed, failed
