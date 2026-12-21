"""Wave 0 PR 2: Vercel bundle headroom under 230 MB via .vercelignore and verified robustesse summaries (P0-5)."""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import bundle  # noqa: E402
from suptracker import robustesse_v16 as V16  # noqa: E402


PAIRS = (
    (V16.CLASSES_JSON, V16.CLASSES_RESUME_JSON, V16.EMPREINTE_CLASSES_RESUME),
    (V16.PORTE_V50_JSON, V16.PORTE_V50_RESUME_JSON, V16.EMPREINTE_PORTE_V50_RESUME),
    (V16.PORTE_V61_JSON, V16.PORTE_V61_RESUME_JSON, V16.EMPREINTE_PORTE_V61_RESUME),
)


def test_vercel_bundle_stays_below_alert_threshold():
    """Unpacked Vercel bundle must stay below bundle.ALERT (230 MB) after PR 2."""
    served = {path for path, _ in bundle.served(ROOT)}
    assert "data/aides/fetch_log.json" in served
    assert not any(path.startswith("data/aides/") and path.endswith((".txt", ".links.json")) for path in served)
    m = bundle.measure(ROOT)
    ok, txt = bundle.verdict(m)
    assert ok, txt
    assert m["total"] < bundle.ALERT, f"expected < {bundle.ALERT}, got {m['total']} ({txt})"


def test_summary_jsons_match_full_files_and_frozen_digests():
    """Each *-resume.json matches its full file minus 'formations' and its frozen SHA-256."""
    for full_rel, res_rel, digest in PAIRS:
        full_p, res_p = ROOT / full_rel, ROOT / res_rel
        assert full_p.is_file() and res_p.is_file()
        body = res_p.read_bytes()
        assert hashlib.sha256(body).hexdigest() == digest
        full = json.loads(full_p.read_text(encoding="utf-8"))
        res = json.loads(body.decode("utf-8"))
        assert "formations" not in res
        assert res == {k: v for k, v in full.items() if k != "formations"}


def test_robustesse_pages_and_readers_identical_when_pruned(tmp_path, monkeypatch):
    """When .vercelignore drops non-runtime files, /robustesse, /robustesse-technique, and runtime readers stay identical."""
    db = ROOT / "data" / "suptracker.duckdb"
    if not db.is_file():
        return
    # Copy ONLY deployed docs/robustesse files into tmp_path
    dst = tmp_path / "docs" / "robustesse"
    dst.mkdir(parents=True)
    for rel, _ in bundle.served(ROOT):
        if rel.startswith("docs/robustesse/"):
            target = tmp_path / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / rel, target)
    assert not (tmp_path / V16.CLASSES_JSON).exists()
    assert not (tmp_path / V16.PORTE_V50_JSON).exists()
    assert not (tmp_path / V16.PORTE_V61_JSON).exists()
    # Runtime-required files must remain in the deployed bundle
    for must_keep in (
        "docs/robustesse/table-R.csv",
        "docs/robustesse/licence-sortants-v49.json",
        "docs/robustesse/tension-concours.json",
        "docs/robustesse/facteur-resultat.json",
    ):
        assert (tmp_path / must_keep).is_file(), f"{must_keep} missing from Vercel bundle"

    from fastapi.testclient import TestClient
    from suptracker import (
        api,
        observee as OBV,
        robustesse_barriere as RBA,
        robustesse_concours as RCO,
        robustesse_facteur as RFA,
        robustesse_projection_gel as PJ,
    )

    c = TestClient(api.app)
    r_full = c.get("/robustesse")
    rt_full = c.get("/robustesse-technique")
    assert r_full.status_code == 200
    assert rt_full.status_code == 200
    lic_full = OBV.licence_resultat()
    con_full = RCO.stored()
    fam_full = RBA.familles()
    fac_full = RFA.stored()
    assert lic_full and con_full and fam_full and fac_full

    orig_stored = V16.stored
    monkeypatch.setattr(V16, "stored", lambda root=None: orig_stored(root or tmp_path))
    monkeypatch.setattr(RBA, "TABLE", tmp_path / "docs" / "robustesse" / "table-R.csv")
    monkeypatch.setattr(RCO, "RESULTAT", tmp_path / "docs" / "robustesse" / "tension-concours.json")
    monkeypatch.setattr(RFA, "RESULTAT", tmp_path / "docs" / "robustesse" / "facteur-resultat.json")
    monkeypatch.setattr(OBV, "ROOT", tmp_path)
    monkeypatch.setattr(OBV, "_LIC", {})
    for attr in ("PROJECTION", "PROJECTION_V54", "PROJECTION_V55", "PROJECTION_V56", "PROJECTION_V58"):
        monkeypatch.setattr(PJ, attr, tmp_path / "docs" / "robustesse" / getattr(PJ, attr).name)
    if hasattr(RBA.familles, "cache_clear"):
        RBA.familles.cache_clear()

    r_pruned = c.get("/robustesse")
    rt_pruned = c.get("/robustesse-technique")
    assert r_pruned.status_code == 200
    assert rt_pruned.status_code == 200
    assert r_pruned.text == r_full.text
    assert rt_pruned.text == rt_full.text
    assert OBV.licence_resultat() == lic_full
    assert RCO.stored() == con_full
    assert RBA.familles() == fam_full
    assert RFA.stored() == fac_full
