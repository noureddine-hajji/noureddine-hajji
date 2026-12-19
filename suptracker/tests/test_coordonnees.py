"""The contacts rule (owner, 2026-12-18): kept as printed, a removed one masked, clickable on the page."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import redteam_coordonnees as R  # noqa: E402


def test_coordonnees():
    res = R.run()
    bad = [r for r in res if not r["ok"]]
    assert not bad, bad
