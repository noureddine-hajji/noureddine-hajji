"""Audit 8's twelfth pass (lot N part 1 and the owner's rule changes 1, 2, 4, 7): red team AL1-AL8."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import redteam_audit8l as RT  # noqa: E402


def test_red_team():
    res = RT.run()
    bad = [r for r in res if not r["ok"]]
    assert not bad, bad
