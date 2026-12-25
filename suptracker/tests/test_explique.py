"""Audit 10, PR 12: figures better explained (scripts/redteam_explique.py)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import redteam_explique as R  # noqa: E402


def test_figures_better_explained():
    bad = [r for r in R.run() if not r["ok"]]
    assert not bad, bad
