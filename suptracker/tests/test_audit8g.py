"""Audit 8 seventh pass (owner, 2026-12-16, lot I and the owner's decisions): a bac techno / pro sécurité solid only on the
student's own series row, the card's uncertain hors-profil, the solid-only safety filter, lists on paper, adults' figures,
« Où je me situe » on a phone, the under-30 salaries."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_audit8g as R
    failed = [r for r in R.run() if not r["ok"]]
    assert not failed, failed
