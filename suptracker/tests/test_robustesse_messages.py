"""Pre-registration v62: three messages or a silence for a formation (scripts/redteam_robustesse_messages.py). On the warehouse when
it is there, as the other robustesse tests: one built before v62 fails and says to rebuild it."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]


def test_red_team():
    import redteam_robustesse_messages as R
    bad = [r for r in R.run(real=(ROOT / "data" / "suptracker.duckdb").exists()) if not r["ok"]]
    assert not bad, bad
