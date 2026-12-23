"""Open days in three states (audit SC-18): dated, site read without a date, site not checked (red team JE1-JE3)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_jpo_etats as R
    failed = [r for r in R.run(real=True) if r["ok"] is False]
    assert not failed, failed
