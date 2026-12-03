"""PR T8 (owner, 2026-12-02 decision 5 and 2026-12-03): the job page's « Salaire » tile (private and public), the countdown to the
next verified step of the official calendar, the teacher's kit by period; through its red team (the browser check runs nightly)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
DB = ROOT / "data" / "suptracker.duckdb"


def test_red_team():
    import redteam_reperes as R
    failed = [r for r in R.run(DB, real=DB.exists(), checks={"RC1", "RC2", "RC3", "RC4", "RC5"}) if not r["ok"]]
    assert not failed, failed
