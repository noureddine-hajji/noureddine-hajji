"""Vercel's ignored build step (owner, 2026-12-07: consume less of the free plan): vercel_ignore.sh skips a build only when no
deployed file changed, a preview also when only data/ changed, and builds on any doubt; through its red team."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_vercel_ignore as R
    failed = [r for r in R.run() if not r["ok"]]
    assert not failed, failed
