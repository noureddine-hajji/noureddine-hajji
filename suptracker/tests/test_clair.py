"""Sprint A4 « Moins de chiffres, plus clair » (owner, 2026-12-06): one figure per search card, tabs that open on an answer,
the search starting from the profile's place, a shorter profile form, « Page introuvable », the link preview image, « D'où viennent
ces chiffres ? », search words kept 62 days and the comparator / projets lists out of addresses."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
DB = ROOT / "data" / "suptracker.duckdb"


def test_red_team():
    import redteam_clair as R
    failed = [r for r in R.run(DB, real=DB.exists()) if not r["ok"]]
    assert not failed, failed
