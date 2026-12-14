"""Tension level per family (pre-registration v40): red team TN1-TN8 on crafted data, the frozen files and, when the
warehouse is present, on the real families."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import redteam_tension_niveau as R  # noqa: E402
from suptracker import config  # noqa: E402


def test_red_team():
    failed = [(n, m) for n, ok, m in R.run(Path(config.DB_PATH).exists()) if not ok]
    assert not failed, failed
