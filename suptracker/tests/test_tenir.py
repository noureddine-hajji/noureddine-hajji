"""Sprint A2 « Tenir le pic » (audit of 2026-12-05): the map's zones route validated, computed once per coarse profile and by
few requests at a time; DuckDB's memory bounded; the data fingerprint narrowed to the code the build runs; an alarm for a
scheduled task that stopped; the Vercel function's size added up; the contact form's cap per address."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
DB = ROOT / "data" / "suptracker.duckdb"


def test_red_team():
    import redteam_tenir as R
    failed = [r for r in R.run(DB, real=DB.exists()) if not r["ok"]]
    assert not failed, failed
