"""« Portes ouvertes et webinaires près de chez moi », the page redone (owner, 2026-12-18); through its red team."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    # the browser check (PU5) runs nightly (browser_nightly.SUITE) and on pull requests' browser job; here it skips without --browser
    import redteam_portes_ui as R
    failed = [r for r in R.run() if not r["ok"]]
    assert not failed, failed
