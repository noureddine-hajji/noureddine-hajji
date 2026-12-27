"""PASS and L.AS lead to the Licence Portail Santé (owner, 2026-12-27): red team SP1-SP8, scripts/redteam_sante_lps.py."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_sante_lps as R
    failed = [r for r in R.run(real=True) if not r["ok"]]
    assert not failed, failed
