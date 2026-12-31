"""Sprint 10, four small defects: see scripts/redteam_petits.py."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import redteam_petits as R  # noqa: E402


def test_red_team():
    res = R.run()
    assert len(res) == len(R.CHECKS) and not [r for r in res if not r["ok"]], [r for r in res if not r["ok"]]
