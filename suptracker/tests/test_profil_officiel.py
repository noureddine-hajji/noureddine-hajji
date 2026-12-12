"""The fiches' figures per bac in the warehouse (owner, 2026-12-11: « au plus proche des chiffres officiels », step 1),
through their red team."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_profil_officiel as R
    failed = [r for r in R.run() if not r["ok"]]
    assert not failed, failed


def test_red_team_on_real_data():
    """The stored harvest read into the table, beside the real warehouse (crafted data only when either is absent)."""
    import redteam_profil_officiel as R
    failed = [r for r in R.run(real=True, checks={"FO1", "FO4", "FO8", "FO9"}) if not r["ok"]]
    assert not failed, failed
