"""Wave 1 PR G — P0-2, SC-08, SC-09: taux_ci uncertainty in classify_zone, separate 'autres:' persistence_key, honest timing wording."""
from __future__ import annotations

from pathlib import Path

from suptracker import calibration as K, journey as J

ROOT = Path(__file__).resolve().parents[1]
APP_JS = (ROOT / "suptracker" / "static" / "app.js").read_text()


def test_classify_zone_respects_taux_ci_including_spe_shortcut():
    # Without taux_ci: spe shortcut above securite_access is certain
    assert J.classify_zone(75.0, None, None, None, spe=True) == {"zone": "securite", "uncertain": False}
    # With a wide Wilson CI crossing below securite_access (70%), spe shortcut becomes uncertain
    assert J.classify_zone(75.0, None, None, None, spe=True, taux_ci=(55.0, 89.0)) == {"zone": "securite", "uncertain": True}
    # With a tight Wilson CI fully above securite_access, stays certain
    assert J.classify_zone(85.0, None, None, None, spe=True, taux_ci=(78.0, 91.0)) == {"zone": "securite", "uncertain": False}
    # Non-spe case: CDF is solid, but taux_ci crosses the securite_access boundary -> uncertain
    z = J.classify_zone(72.0, 0.85, 0.80, 0.90, spe=False, taux_ci=(60.0, 82.0))
    assert z["zone"] == "securite" and z["uncertain"] is True


def test_persistence_key_separates_autres_bucket_from_named_pairs():
    assert K.persistence_key({"zone": "cible", "uncertain": False, "taux_zone_source": {"source": "paire"}}) == ("paire:cible", False)
    assert K.persistence_key({"zone": "cible", "uncertain": False, "taux_zone_source": {"source": "autres"}}) == ("autres:cible", False)
    assert K.persistence_key({"zone": "securite", "uncertain": False, "large": True, "taux_zone_source": {"source": "autres"}}) == ("autres:securite_large", False)
    assert K.persistence_key({"zone": "cible", "uncertain": False}) == ("cible", False)


def test_timing_wording_does_not_claim_waitlists_barely_move():
    assert "les listes d'attente bougent peu" not in APP_JS
    assert "peu d'admis sont venus de la suite de la phase principale" in APP_JS
