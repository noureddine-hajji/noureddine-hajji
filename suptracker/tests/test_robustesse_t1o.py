"""Backtest T1-p at the origin 2012 (pre-registration v8 section 4, v9; exploratory): the three-term module, its competitors,
the pooled 2012 + 2015 bootstrap, the minimum detectable effect and the method page, each re-derived through their red team."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_t1o as R
    failed = [(n, m) for n, ok, m in R.run(True) if not ok]
    assert not failed, failed
