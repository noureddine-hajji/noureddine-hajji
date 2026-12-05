"""Audit 7 round 6 (2026-12-05): Explorer opens the search, « Pourquoi cette zone ? » spaced, open days name the typed formation first,
the estimate outside terminale opens its card, no self link in « Et maintenant ? », the distance names its place, a candidate counted
in each filière said, a title mostly typed first, BTS of one lycée named by speciality, a sécurité under the official threshold says
what it was read on, the wide screen scrolls to the results, a campus prints its own commune."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
DB = ROOT / "data" / "suptracker.duckdb"


def test_red_team():
    import redteam_tour6 as R
    failed = [r for r in R.run(DB, real=DB.exists()) if not r["ok"]]
    assert not failed, failed
