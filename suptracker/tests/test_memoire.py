"""A5.3 (owner, 2026-12-13): the project memory split into CLAUDE.md and .claude/rules/, through its red team."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_memoire as R
    failed = [r for r in R.run() if not r["ok"]]
    assert not failed, failed
