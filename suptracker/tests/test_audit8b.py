"""Audit 8 second pass, lot B (owner, 2026-12-14): a bac techno / pro zone on the student's own series row, « Compléter ma
liste » keeps far suggestions behind « Voir quand même », adults (IFSI resumption sentence, VAE and CPF, apprenticeship on « Je
me réoriente »), apprentice pay quoting the 18-20 and 26+ columns."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_audit8b as R
    failed = [r for r in R.run() if not r["ok"]]
    assert not failed, failed
