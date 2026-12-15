"""The stock criterion read on the smoothed Dares employment (pre-registration v43) fed by « Les métiers en 2022 » (v44) and judged by A and D (v45), combined with the trend (v46), on the anchored bridge (v47): red team SL1-SL22 on crafted data, the frozen
files and, when the warehouse is here, the real families and Dares series."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import redteam_stock_lisse as R  # noqa: E402


def test_red_team():
    failed = [(n, m) for n, ok, m in R.run(True) if not ok]
    assert not failed, failed
