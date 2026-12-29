"""No « fiabilité forte » on a cible or ambitieux whose published rate changed band in one year (owner, 28 December 2026)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]


def test_red_team():
    import redteam_saut as R
    failed = [r for r in R.run((ROOT / "data" / "suptracker.duckdb").is_file()) if not r["ok"]]
    assert not failed, failed
