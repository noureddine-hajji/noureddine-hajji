"""The zone filter in eight boxes (red team FS1-FS5)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_filtre_zone as R
    failed = [r for r in R.run() if r["ok"] is False]
    assert not failed, failed
