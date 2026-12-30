"""Sprint 9.1 (January 2027): the shorter formation page, through its red team. The browser checks run in browser_nightly."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]


def test_red_team():
    import redteam_fiche_courte as R
    failed = [r for r in R.run(browser=False) if not r["ok"]]
    assert not failed, failed


def test_mutant_anchors():
    import redteam_fiche_courte as R
    c = R.Ctx(browser=False)
    assert len(list(R.mutants(c.js, c.css))) == 37
