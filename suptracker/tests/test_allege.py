"""The phone-light version (owner, 2026-12-04): the header, the search card, the formation page, Mes vœux and the open days read
shorter on a phone, nothing removed, wide screens unchanged; through its red team (static checks, Node draws and mutation test;
the browser check AL8 runs with the browser suite)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_allege as R
    failed = [r for r in R.run(checks={"AL1", "AL2", "AL3", "AL4", "AL5", "AL6", "AL7"}) if not r["ok"]]
    assert not failed, failed
