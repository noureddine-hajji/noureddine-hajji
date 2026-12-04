"""Audit 7 round 5 (2026-12-04): one zone on L'essentiel, one pair figure per vœu, bac général pairs folded for a bac techno, a named
count, no « anonyme », the fiche's CVEC amount and formation continue tariff said, a keyword's town orders by distance, no car time in
town, « pas vos chances » in sight on a phone."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
DB = ROOT / "data" / "suptracker.duckdb"


def test_red_team():
    import redteam_tour5 as R
    failed = [r for r in R.run(DB, real=DB.exists()) if not r["ok"]]
    assert not failed, failed
