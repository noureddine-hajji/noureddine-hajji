"""The harvest of the Parcoursup fiches' « selon mon profil » block (owner, 2026-12-10: the access rate per type of bac, the
averages and the specialties of those who joined, read on the live fiche), through its red team."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_profil as R
    failed = [r for r in R.run() if not r["ok"]]
    assert not failed, failed


def test_red_team_on_real_data():
    """The stored harvest against the ministry's published counts (PR4 says so when no harvest or no warehouse is there)."""
    import redteam_profil as R
    failed = [r for r in R.run(real=True, checks={"PR4"}) if not r["ok"]]
    assert not failed, failed
