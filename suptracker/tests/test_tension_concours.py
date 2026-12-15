"""Public-service families' tension read in the DGAFP concours (pre-registration v42): red team TC1-TC7 on crafted data, the
frozen files and the owner's DGAFP workbooks."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import redteam_tension_concours as R  # noqa: E402


def test_red_team():
    failed = [(n, m) for n, ok, m in R.run(True) if not ok]
    assert not failed, failed
