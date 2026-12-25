"""The search page with a keyboard and a screen reader, its taps on a phone (red team CK1-CK4; CK3 in the browser jobs)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_carte_clavier as R
    failed = [r for r in R.run() if not r["ok"]]
    assert not failed, failed
