"""A « sécurité solide » starts at 80 % (owner, 2026-12-24): red team SO1-SO7, docs/methode-securite-solide.md."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_solide80 as R
    failed = [r for r in R.run() if not r["ok"]]
    assert not failed, failed
