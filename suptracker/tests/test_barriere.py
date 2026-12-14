"""Table R, the regulatory barrier (pre-registration v27, section 8): red team RR1-RR6 on the frozen file and, when the
warehouse is present, on the real Métiers 2030 families."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import redteam_barriere as R  # noqa: E402
from suptracker import config  # noqa: E402


def test_red_team():
    failed = [(n, m) for n, ok, m in R.run(Path(config.DB_PATH).exists()) if not ok]
    assert not failed, failed
