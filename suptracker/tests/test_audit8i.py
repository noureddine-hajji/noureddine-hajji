"""Audit 8, ninth pass (owner, 2026-12-17: « Lancer K et W »): one name for a solid sécurité and its techno / pro definition,
the admits' share when the bac's interval is wide, adults' and the kit's words, nothing stale on paper, brotli copies of the
front-end files, the map layer warmed, table checks once per warehouse file."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_audit8i as R
    failed = [r for r in R.run() if not r["ok"]]
    assert not failed, failed
