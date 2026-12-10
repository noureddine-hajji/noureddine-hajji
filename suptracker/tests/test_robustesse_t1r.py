"""Tests B and C of pre-registration v10 (the demand module with the BMO surveys 2016-2026): the BMO reading, the rolling
origins, the pooled measures, the minimum detectable effect, the frozen forecasts of C and the method page, each re-derived
through their red team."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_t1r as R
    failed = [(n, m) for n, ok, m in R.run(True) if not ok]
    assert not failed, failed
