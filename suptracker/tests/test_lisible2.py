"""Audit 7 round 2 (2026-12-04): what the four testers still found contradictory (the solid sécurités counted on the tile, Plan B's
table stacked and its estimate said, a card's sécurité beside a lower official rate explained, the masters' jobs line above the jobs,
one point per formation for the distance, another BUT specialty's open-day page dropped, the formation continue fee named)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
DB = ROOT / "data" / "suptracker.duckdb"


def test_red_team():
    import redteam_lisible2 as R
    failed = [r for r in R.run(DB, real=DB.exists()) if not r["ok"]]
    assert not failed, failed


def test_red_team_synthetic(tmp_path_factory):
    sys.path.insert(0, str(ROOT / "tests"))
    import redteam_lisible2 as R
    from synthetic import cached_build, make_raw
    d = tmp_path_factory.mktemp("lisible2")
    make_raw(d / "raw")
    db = cached_build(d / "raw", d / "w.duckdb", success_source=None, poursuite_sources=None, cereq_source=None, onisep_sources={})
    failed = [r for r in R.run(Path(db), real=False, checks={"RL5"}) if not r["ok"]]
    assert not failed, failed
