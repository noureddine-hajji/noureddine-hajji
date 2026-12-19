"""The owner's rule 5 (2026-12-19): the average travels in the shared link only when ticked: red team R51-R56."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import redteam_regle5 as RT  # noqa: E402


def test_red_team():
    res = RT.run()
    bad = [r for r in res if not r["ok"]]
    assert not bad, bad
