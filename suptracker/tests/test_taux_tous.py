"""Sprint 1 of January 2027: with no figure published for the profile, the big figure is the newest campaign's all-candidates rate,
with its year, on the formation page and in every list."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_taux_tous as R
    failed = [r for r in R.run(real=(ROOT / "data" / "suptracker.duckdb").exists()) if not r["ok"]]
    assert not failed, failed
