"""Wave 1 PR F — SC-06 & SC-16: disambiguate duplicate tracks in SEO titles and comparator."""
from __future__ import annotations

import json
from pathlib import Path
import re
import subprocess

from fastapi.testclient import TestClient

from suptracker import api, seo as SEO

ROOT = Path(__file__).resolve().parents[1]
APP_JS = (ROOT / "suptracker" / "static" / "app.js").read_text()


def test_seo_formation_title_disambiguates_toulouse_pass_options():
    con = api._con().cursor()
    r1 = SEO.formation(con, "29849")
    r2 = SEO.formation(con, "29852")
    assert r1 is not None and r2 is not None
    t1 = SEO.formation_title(r1)
    t2 = SEO.formation_title(r2)
    assert t1 != t2
    assert "Philosophie" in t1
    assert "Sociologie" in t2


def test_compare_api_exposes_carto_nom_and_complement():
    cl = TestClient(api.app)
    r = cl.get("/api/compare", params={"ids": "29849,29852"})
    assert r.status_code == 200
    fs = r.json()["formations"]
    assert len(fs) == 2
    assert "Philosophie" in (fs[0].get("carto_nom") or "")
    assert "Sociologie" in (fs[1].get("carto_nom") or "")


def test_view_compare_has_unique_aria_labels_and_option_tags():
    m = re.search(r"async function viewCompare\(\) \{.*?\n\}", APP_JS, re.S)
    assert m
    body = m.group(0)
    assert 'aria-label="Retirer ${esc(cmpBtnLabel(f))} du comparateur"' in body
    assert "cmpDetail" in body
    # Run cmpDetail logic in node on two Toulouse PASS items
    m_det = re.search(r"const cmpDetail = \(f\) => \{.*?\n  \};", body, re.S)
    assert m_det
    script = m_det.group(0) + r"""
const a = { record: { lib_for_voe_ins: "Licence - PASS", fil_lib_voe_acc: "PASS" }, carto_nom: "Licence - PASS - option Philosophie" };
const b = { record: { lib_for_voe_ins: "Licence - PASS", fil_lib_voe_acc: "PASS" }, carto_nom: "Licence - PASS - option Sociologie" };
console.log(JSON.stringify([cmpDetail(a), cmpDetail(b)]));
"""
    out = subprocess.check_output(["node", "-e", script], text=True).strip()
    assert json.loads(out) == ["option Philosophie", "option Sociologie"]
