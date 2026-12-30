"""Sprint 8.3: the server in parts (`api_*.py`) behind its front door (`api.py`): same app, one definition per name, no cycle."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]


def test_red_team():
    import redteam_api_parties as R
    failed = [r for r in R.run(real=(ROOT / "data" / "suptracker.duckdb").is_file()) if not r["ok"]]
    assert not failed, failed
