"""Modules 3.3 and 3.4 in shadow (pre-registrations v27-v30): red team DO1-DO11 on crafted data and the published files and,
when the warehouse is present, the calculation redone on real data."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import redteam_demande_offre as R  # noqa: E402
from suptracker import config  # noqa: E402


def test_red_team():
    failed = [(n, m) for n, ok, m in R.run(Path(config.DB_PATH).exists()) if not ok]
    assert not failed, failed
