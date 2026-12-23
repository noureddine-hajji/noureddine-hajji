"""« Allège aussi le comparateur avant le gel » (owner, 2026-12-23), through its red team."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_comparateur as R
    failed = [r for r in R.run(ROOT / "data" / "suptracker.duckdb") if not r["ok"]]
    assert not failed, failed
