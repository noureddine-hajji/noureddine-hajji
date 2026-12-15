"""Audit 8 fifth pass (owner, 2026-12-15, lot G): Mes vœux never makes up a profile, names starting like a town are searched as
names, a typed town moves the circle, Plan B is private, « non ouvert » only when bac général candidates got nothing, pooled
campaigns said, adults' capped estimate folded, the kit's vigilance points on /kit."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_audit8e as R
    failed = [r for r in R.run() if not r["ok"]]
    assert not failed, failed
