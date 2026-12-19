"""Short formation titles (owner, 2026-12-19); through its red team (synthetic fixture: the built-in list; real warehouse if present)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_titres as R
    failed = [r for r in R.run() if not r["ok"]]
    assert not failed, failed
