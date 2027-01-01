"""Zone reliability (owner, 2026-12-16): « fiabilité : forte / moyenne / faible » beside the zone's category; a « forte »
sécurité is exactly a « sécurité solide »."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_fiabilite as R
    failed = [r for r in R.run() if not r["ok"]]
    assert not failed, failed


def test_near_a_limit_only_where_the_rate_decides():
    """Sprint 12: a zone held by the share of admits is not lowered because its rate is near a limit; the published rate of the campaign before comes first."""
    from suptracker import journey as J
    assert J.pres_seuil("cible", 68.0, 0.6) and not J.pres_seuil("cible", 68.0, 0.4) and J.pres_seuil("cible", 32.0, 0.4)
    assert J.pres_seuil("ambitieux", 28.0, 0.3) and not J.pres_seuil("ambitieux", 28.0, 0.1) and not J.pres_seuil("cible", 68.0, None)
    est = [{"session": 2025, "taux_acces_ens": 59.0}]                    # 27820: 59 % estimated, 100 % on the fiche
    assert J._prev_route_ok(est, 2026, 100.0) and not J._prev_route_ok(est, 2026) and not J._prev_route_ok([{"session": 2025, "taux_acces_ens": 98.0}], 2026, 60.0)
