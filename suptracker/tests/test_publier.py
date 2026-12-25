"""Audit 10, PR 14: publish more safely (scripts/redteam_publier.py)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import redteam_publier as R  # noqa: E402


def test_publish_more_safely():
    bad = [r for r in R.run() if not r["ok"]]
    assert not bad, bad
