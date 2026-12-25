"""Audit 10, PR 13: hold in January (scripts/redteam_janvier.py)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import redteam_janvier as R  # noqa: E402


def test_hold_in_january():
    bad = [r for r in R.run(R.ROOT / "data" / "suptracker.duckdb") if not r["ok"]]
    assert not bad, bad
