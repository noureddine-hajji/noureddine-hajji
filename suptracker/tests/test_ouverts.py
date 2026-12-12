"""The defects the A1 red team left open (2026-12-05), fixed on 2026-12-12: tap-readable fee / paid / L.AS badges, the phone tab
bar on one row at 320 px, « Compléter ma liste » when only some filières lack a solid sécurité, a L.AS named in the reorientation
list of Mes vœux, the estimate's « i » kept in the stacked bac techno / pro table."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
DB = ROOT / "data" / "suptracker.duckdb"


def test_red_team():
    import redteam_ouverts as R
    failed = [r for r in R.run(DB, real=DB.exists()) if not r["ok"]]
    assert not failed, failed
