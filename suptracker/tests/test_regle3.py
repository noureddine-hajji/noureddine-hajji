"""The owner's rule 3 (2026-12-18): a bac pro sécurité read on the specialty's own row, and its axis line (V6-01): red team R31-R36."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import redteam_regle3 as RT  # noqa: E402


def test_red_team():
    res = RT.run()
    bad = [r for r in res if not r["ok"]]
    assert not bad, bad
