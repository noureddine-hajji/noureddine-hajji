"""PR T7 (owner, 2026-12-02, decisions 3 and 4): « Comprendre les chiffres » holds the five analyst pages, Mes vœux folds its
secondary cards; through its red team (static checks and mutation test; the browser check runs nightly)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_pages_courtes as R
    failed = [r for r in R.run(checks={"PG1", "PG2", "PG3", "PG4", "PG5"}) if not r["ok"]]
    assert not failed, failed
