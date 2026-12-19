"""The owner's rule 8 (2026-12-19): the IFSI three years quoted from Parcoursup's FAQ: red team R81-R85."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import redteam_regle8 as RT  # noqa: E402


def test_red_team():
    res = RT.run()
    bad = [r for r in res if not r["ok"]]
    assert not bad, bad
