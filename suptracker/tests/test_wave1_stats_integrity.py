"""Wave 1 PR G — P0-2, SC-08, SC-09: classify_zone's signature, separate 'autres:' persistence_key, honest timing wording."""
from __future__ import annotations

from pathlib import Path

from suptracker import calibration as K, journey as J

ROOT = Path(__file__).resolve().parents[1]
APP_JS = (ROOT / "suptracker" / "static" / "app.js").read_text()


def test_classify_zone_has_no_interval_of_the_rate():
    """Sprint 12: `taux_ci`, tested here since wave 1, was never passed by the application: removed. A published rate is exact, only the share has an
    interval; how near the rate is to a limit is read by `solide_access` and `pres_seuil`."""
    import inspect
    assert list(inspect.signature(J.classify_zone).parameters) == ["taux", "cdf", "lo", "hi", "spe"]
    assert J.classify_zone(75.0, None, None, None, spe=True) == {"zone": "securite", "uncertain": False}
    assert J.classify_zone(72.0, 0.85, 0.80, 0.90) == {"zone": "securite", "uncertain": False}
    assert J.classify_zone(72.0, 0.55, 0.45, 0.65) == {"zone": "securite", "uncertain": True}


def test_persistence_key_separates_autres_bucket_from_named_pairs():
    assert K.persistence_key({"zone": "cible", "uncertain": False, "taux_zone_source": {"source": "paire"}}) == ("paire:cible", False)
    assert K.persistence_key({"zone": "cible", "uncertain": False, "taux_zone_source": {"source": "autres"}}) == ("autres:cible", False)
    assert K.persistence_key({"zone": "securite", "uncertain": False, "large": True, "taux_zone_source": {"source": "autres"}}) == ("autres:securite_large", False)
    assert K.persistence_key({"zone": "cible", "uncertain": False}) == ("cible", False)


def test_timing_wording_does_not_claim_waitlists_barely_move():
    assert "les listes d'attente bougent peu" not in APP_JS
    assert "peu d'admis sont venus de la suite de la phase principale" in APP_JS
