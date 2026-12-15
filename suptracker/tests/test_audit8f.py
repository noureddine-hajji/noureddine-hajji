"""Audit 8 sixth pass (owner, 2026-12-15, lot H and its two decisions): reserved places quoted from the fiches, a bac techno / pro
sécurité on two campaigns, one name per figure, the lists' sans-mention note, the next map's check, the search order and fit,
Compléter's double licences, the outbound click without a code, adults' reading line."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_audit8f as R
    failed = [r for r in R.run() if not r["ok"]]
    assert not failed, failed
