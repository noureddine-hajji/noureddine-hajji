"""Audit 8, eighth pass (owner, 2026-12-16: « Lancer J et V »): wording, adults, the indexable page's per-bac rates, the search's
names, the page's and the server's speed, the layer served under the warehouse's own stamp (decision 4)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_audit8h as R
    failed = [r for r in R.run() if not r["ok"]]
    assert not failed, failed
