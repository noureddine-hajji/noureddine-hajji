"""The three steps of « Où je me situe » on a phone, through their red team; TP4 and the browser's mutants run in browser_nightly."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]


def test_red_team():
    import redteam_trois_pas as R
    failed = [r for r in R.run() if not r["ok"]]
    assert not failed, failed
