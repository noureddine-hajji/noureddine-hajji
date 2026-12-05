"""Sprint A1 « Parcours débloqués » (audit of 2026-12-05): the bac techno / pro table of « Où je me situe » stacked on a phone,
no Plan B read for a default profile, « Compléter ma liste » honest when no filière has a solid sécurité, large fees said outside
« privé payant », a L.AS named as such, the indexable job page counting what the app counts."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
DB = ROOT / "data" / "suptracker.duckdb"


def test_red_team():
    import redteam_debloques as R
    failed = [r for r in R.run(DB, real=DB.exists()) if not r["ok"]]
    assert not failed, failed
