"""PR 6.1: the class kit (KC1 to KC6)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))


def test_red_team():
    import redteam_kit as R
    failed = [r for r in R.run(real=True) if not r["ok"]]
    assert not failed, failed
