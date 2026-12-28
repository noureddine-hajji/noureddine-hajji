"""Around a town, the list holds every formation of the chosen radius (audit 14)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]


def test_red_team():
    import redteam_rayon as R
    failed = [r for r in R.run((ROOT / "data" / "suptracker.duckdb").is_file()) if not r["ok"]]
    assert not failed, failed
