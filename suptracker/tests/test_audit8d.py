"""Audit 8 fourth pass (owner, 2026-12-15, lots E and F): Plan B reads related filières, an official 100 % is 100 for every bac,
outside terminale a far estimate is folded, Robustesse says it is not a risk of losing one's job, and the lot E wording, adult and
print fixes."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_audit8d as R
    failed = [r for r in R.run() if not r["ok"]]
    assert not failed, failed
