"""Audit 8, eleventh pass (owner, 2026-12-18: « Lancer M et Y »): search by the town a card prints and by arrondissement, the
one-page sheet's tagged share and copy button, the shared link's honest promise, a published zero on the search card, the
reserved places on the formation page, small wordings, Compléter's distance to every vœu, the owner's three decisions (the wide
published bracket as the figure, absent formations last, a medium sécurité drawn lighter), filters that stay on screen, and the
communes and open days sent as the build's brotli bodies."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_audit8k as R
    failed = [r for r in R.run() if not r["ok"]]
    assert not failed, failed


@pytest.mark.skipif(not (ROOT / "data" / "suptracker.duckdb").exists(), reason="no real warehouse")
def test_red_team_real():
    import redteam_audit8k as R
    failed = [r for r in R.run({"AK1"}, real=True) if not r["ok"]]
    assert not failed, failed
