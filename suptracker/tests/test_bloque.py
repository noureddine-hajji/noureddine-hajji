"""Audit 10, PR 11: no student left stuck (scripts/redteam_bloque.py)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import redteam_bloque as R  # noqa: E402


def test_no_student_left_stuck():
    bad = [r for r in R.run() if not r["ok"]]
    assert not bad, bad
