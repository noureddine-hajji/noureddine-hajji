"""The alert « Aucun vœu de sécurité solide » and the button that counts (red team AV1-AV8; AV7 in the browser jobs)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]


def test_red_team():
    import redteam_alerte_voeux as R
    failed = [r for r in R.run() if not r["ok"]]
    assert not failed, failed


def test_without_a_browser_the_skip_is_said():
    import browser_nightly as B
    import redteam_alerte_voeux as R
    r = R.run(checks={"AV7"})
    assert B.judge("alerte_voeux", r, ("AV7",)), "a skipped browser check must be a problem for the nightly run"
