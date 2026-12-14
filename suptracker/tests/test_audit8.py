"""Audit 8 (2026-12-14): Plan B on the zone's rate, the search card's zone name, one zone summary for the shared and one-page
lists, « sécurité solide » in the kit, the profile's counts as candidates, the adults' routes, routing and wording, and the owner's
decisions (the no-mention note under the alert, « Compléter ma liste » over related filières)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_audit8 as R
    failed = [r for r in R.run() if not r["ok"]]
    assert not failed, failed
