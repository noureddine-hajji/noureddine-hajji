"""PR T3 (owner's answers to the red team of 2 Dec 2026): no campaign span typed, years read from config.YEARS, the page's
helpers, the freeze (decision 7), through the red team (AN1-AN3, AN5, AN6). The rehearsal build is tests/test_rehearsal.py."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_annees as R
    failed = [r for r in R.run(checks={"AN1", "AN2", "AN3", "AN5", "AN6"}) if not r["ok"]]
    assert not failed, failed
