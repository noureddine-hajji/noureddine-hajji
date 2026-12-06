"""Audit 7 round 7 (2026-12-06): the formation continue fee is « indiqué plus loin, souvent plus élevé », L'essentiel's uncertain
zone points to « Pourquoi cette zone ? », the small-cohort badge says who finally entered, an uncertain badge's reason is said in
« Pourquoi cette zone ? », a shared list with zones has the zone legend, the home's guide card reuses the profile bar's reading."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_tour7 as R
    failed = [r for r in R.run() if not r["ok"]]
    assert not failed, failed
