"""Lot N part 2 (owner 2026-12-18): the fiche's « égalité d'accès » rates and the search list's sort: red team Q1-Q6."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import redteam_lotn2 as RT  # noqa: E402


def test_red_team():
    res = RT.run()
    bad = [r for r in res if not r["ok"]]
    assert not bad, bad
