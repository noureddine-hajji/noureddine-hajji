"""Audit 8, tenth pass (owner, 2026-12-18: « Lancer L et X avec tes recommandations »): a published zero with its campaigns,
a solid bac techno / pro sécurité says its previous campaign, one admits' figure and the shared list, adults' comparisons folded
and the standalone apprenticeship offers counted, the Céreq card against « Emploi stable », a bac row's two figures named, the
small items, one lock per cache and the pages' answers asked together."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_audit8j as R
    failed = [r for r in R.run() if not r["ok"]]
    assert not failed, failed
