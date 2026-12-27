"""« Accès très ouvert » (owner, 2026-12-26): red team OU1-OU8, scripts/redteam_ouvert.py."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_ouvert as R
    failed = [r for r in R.run() if not r["ok"]]
    assert not failed, failed
