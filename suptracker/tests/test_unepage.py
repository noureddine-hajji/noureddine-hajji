"""Sprint A6 (owner, 2026-12-06): « Ma liste en une page » for the professeur principal and « Ce que regardent les jurys de ma
liste »; through its red team (static, Node and mutation checks; the browser check UP6 runs nightly)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_unepage as R
    failed = [r for r in R.run(checks={"UP1", "UP2", "UP3", "UP4", "UP5"}) if not r["ok"]]
    assert not failed, failed
