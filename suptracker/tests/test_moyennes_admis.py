"""The terminale averages of those who joined a formation, as its Parcoursup fiche prints them (owner, 2026-12-12: display
only), through their red team (MA1-MA7)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_moyennes_admis as R
    failed = [r for r in R.run() if not r["ok"]]
    assert not failed, failed


def test_red_team_on_real_data():
    """The stored harvest read beside the real warehouse (crafted data only when either is absent)."""
    import redteam_moyennes_admis as R
    failed = [r for r in R.run(real=True, checks={"MA1", "MA3"}) if not r["ok"]]
    assert not failed, failed
