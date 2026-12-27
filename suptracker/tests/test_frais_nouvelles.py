"""Sprint 1 of January 2027: a formation new on the 2027 map says what it costs, in its fiche's own words."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_frais_nouvelles as R
    failed = [r for r in R.run() if not r["ok"]]
    assert not failed, failed
