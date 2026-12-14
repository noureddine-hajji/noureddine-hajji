"""Audit 8 third pass (owner, 2026-12-14, lots C and D; D5 refused: Robustesse stays): the profile figure is the zone's rate on
every page, a rare bac général reads « rare », a finished campaign's forecast is hidden, outside terminale the published share of
proposals leads, and the lot C wording and layout fixes."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_audit8c as R
    failed = [r for r in R.run() if not r["ok"]]
    assert not failed, failed
