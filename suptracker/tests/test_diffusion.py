"""PR 7.1: titles for Google, the agenda file and « Partager » (DF1 to DF4)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))


def test_red_team():
    import redteam_diffusion as R
    failed = [r for r in R.run(real=True) if not r["ok"]]
    assert not failed, failed
