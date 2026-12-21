"""Wave 1 PR H — SC-05 / P0-4: raise wish-list formation cap from 10 to 30 (sous-vœux), warn at 10 vœux, replace alert()."""
from __future__ import annotations

from pathlib import Path
import pytest

from suptracker import liste as LST, voeux as VX

ROOT = Path(__file__).resolve().parents[1]
APP_JS = (ROOT / "suptracker" / "static" / "app.js").read_text()


def test_voeux_and_liste_support_up_to_30_formations_for_sous_voeux():
    assert VX.MAX_VOEUX == 30
    assert LST.MAX_IDS == 30
    ids_20 = [str(1000 + i) for i in range(20)]
    assert len(VX.clean_ids(ids_20)) == 20
    ids_30 = [str(1000 + i) for i in range(30)]
    assert len(VX.clean_ids(ids_30)) == 30
    with pytest.raises(ValueError):
        VX.clean_ids([str(1000 + i) for i in range(31)])


def test_app_js_allows_30_formations_warns_above_10_and_avoids_blocking_alert():
    assert "const VOEUX_PARCOURSUP_MAX = 10;" in APP_JS
    assert "MAX: 30," in APP_JS
    assert "function announceLimit(" in APP_JS
    assert "alert(" not in APP_JS
    assert "ids.length > VOEUX_PARCOURSUP_MAX" in APP_JS


def test_long_lists_reach_drafts_and_june_but_apprenticeships_still_stop_at_ten(monkeypatch):
    from fastapi.testclient import TestClient
    from suptracker import api
    cl = TestClient(api.app)
    codes = [str(900000000 + i) for i in range(30)]
    monkeypatch.setattr(api.PRJ, "for_formation", lambda con, c: {"cod": c})
    drafts = cl.get("/api/projet/liste", params={"ids": ",".join(codes)})
    assert [f["cod"] for f in drafts.json()["formations"]] == codes
    june = cl.get("/api/apres-juin/voeux", params={"ids": ",".join(codes)})
    assert [f["cod_aff_form"] for f in june.json()["voeux"]] == codes
    assert cl.get("/api/apprentissage/voeux", params={"ids": ",".join(codes[:11])}).status_code == 422
    assert "${voeux.MAX} vœux" not in APP_JS
    assert "Parcoursup accepte ${fmt(voeux.MAX)}" not in APP_JS
