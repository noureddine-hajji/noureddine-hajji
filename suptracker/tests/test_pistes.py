"""PR 6.2: « Je ne sais pas quoi faire » keeps the diplomas to talk about (PI1 to PI6; PI5 with a browser)."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))


def test_red_team():
    import redteam_pistes as R
    failed = [r for r in R.run(real=True) if not r["ok"]]
    assert not failed, failed
