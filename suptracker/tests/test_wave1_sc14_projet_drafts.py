"""Wave 1 PR E — P0-3 & SC-14: projet draft storage error feedback, copy/download export, undo delete, transfer warning."""
from __future__ import annotations

import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
APP_JS = (ROOT / "suptracker" / "static" / "app.js").read_text()


def _extract_fn(src: str, name: str) -> str:
    m = re.search(rf"(?:async\s+)?function\s+{re.escape(name)}\s*\(", src)
    assert m, f"function {name} not found"
    i = src.index("{", m.start())
    depth = 0
    for j in range(i, len(src)):
        if src[j] == "{":
            depth += 1
        elif src[j] == "}":
            depth -= 1
            if depth == 0:
                return src[m.start():j + 1]
    raise AssertionError(f"unclosed {name}")


def test_store_set_returns_boolean_and_projet_save_propagates_failure():
    m_max = re.search(r"const PROJET_MAX = \d+;", APP_JS)
    assert m_max
    snippet = (
        m_max.group(0)
        + "\n"
        + _extract_fn(APP_JS, "projetLoad")
        + "\n"
        + _extract_fn(APP_JS, "projetSave")
    )
    script = snippet + r"""
let failWrite = false;
const fusion = (c) => String(c);
const mem = {};
global.store = {
  get: (k, d) => (k in mem ? mem[k] : d),
  set: (k, v) => { if (failWrite) return false; mem[k] = v; return true; },
};
const ok1 = projetSave("123", { coches: [0], brouillon: "Bonjour" });
failWrite = true;
const ok2 = projetSave("123", { coches: [0], brouillon: "Bonjour 2" });
console.log(JSON.stringify({ ok1, ok2, saved: projetLoad() }));
"""
    out = subprocess.check_output(["node", "-e", script], text=True).strip()
    res = json.loads(out)
    assert res["ok1"] is True
    assert res["ok2"] is False
    assert res["saved"]["123"]["brouillon"] == "Bonjour"


def test_projet_card_discloses_limit_and_has_export_and_error_alert():
    card_fn = _extract_fn(APP_JS, "projetCard")
    assert 'maxlength="${PROJET_MAX}"' in card_fn
    assert 'id="pj-save-err-${esc(cod)}" role="alert"' in card_fn
    assert 'data-pjcopy="${esc(cod)}"' in card_fn
    assert 'data-pjdl="${esc(cod)}"' in card_fn
    assert "ce brouillon local accepte jusqu'à ${fmt(PROJET_MAX)} caractères" in card_fn


def test_view_projet_has_undo_and_download_all_and_shared_beforeunload():
    vp = _extract_fn(APP_JS, "viewProjet")
    assert 'id="pj-dl-all"' in vp
    assert 'data-pjundo=' in vp
    assert "Enregistrement impossible dans ce navigateur" in vp
    assert 'window.addEventListener("beforeunload"' in APP_JS
    assert "partageOn() && Object.keys(projetLoad()).length" in APP_JS


def test_view_transfert_warns_that_projet_drafts_do_not_travel():
    vt = _extract_fn(APP_JS, "viewTransfert")
    assert "brouillons de projets de formation motivés ne voyagent pas" in vt


def test_export_reads_visible_text_after_storage_failure():
    view = _extract_fn(APP_JS, "viewProjet")
    entry = view[view.index("  const entry ="):view.index("  const setSaveErr")]
    export = view[view.index("  const allBtn"):view.rindex("}")]
    script = r"""
const button = {}, byCode = {"42": {formation: "PASS", etablissement: "UT"}};
const projetLoad = () => ({"42": {brouillon: "ancienne version"}});
const document = {getElementById: id => id === "pj-dl-all" ? button :
    id === "pj-42" ? {querySelectorAll: () => []} : {value: "nouveau texte"}};
const PROJET_MAX = 20000;
const dlTxt = (name, text) => console.log(text);
""" + entry + export + "\nbutton.onclick();"
    text = subprocess.check_output(["node", "-e", script], text=True)
    assert "nouveau texte" in text and "ancienne version" not in text
