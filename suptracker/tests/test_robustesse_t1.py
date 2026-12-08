"""Backtest T1-p, step 3a of pre-registration v3 section 7: the era sources (Métiers 2022 Tableau B, Frey and Osborne's appendix,
BMO 2015) read and re-read independently, and the guard that keeps the employment after 2015 shut, through their red team."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_t1 as R
    failed = [(n, m) for n, ok, m in R.run(True) if not ok]
    assert not failed, failed
