"""Plan step 8: what our GitHub workflows run is pinned, and no outside value is written into a command."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))


def test_red_team():
    import redteam_epingles as R
    failed = [r for r in R.run() if not r["ok"]]
    assert not failed, failed
