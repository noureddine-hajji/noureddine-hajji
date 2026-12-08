"""Backtest T1-p, pre-registration v5: the demand module, the competitors' isotonic laws, the CRPS, the domain bootstrap and the
minimum-detectable-effect simulation, each re-derived independently, through their red team."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_t1p as R
    failed = [(n, m) for n, ok, m in R.run(True) if not ok]
    assert not failed, failed
