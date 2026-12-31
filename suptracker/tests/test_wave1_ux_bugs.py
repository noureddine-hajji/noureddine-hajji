"""Wave 1 PR D — SC-13 routeSeq guards, SC-15 hidden filter labels, SC-10 #/voeux print privacy."""
from __future__ import annotations

import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
APP_JS = (ROOT / "suptracker" / "static" / "app.js").read_text()
STYLE_CSS = (ROOT / "suptracker" / "static" / "style.css").read_text()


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


def test_async_views_guard_against_stale_routeseq():
    views = [
        "viewEvolution",
        "viewCompare",
        "viewSpecialites",
        "viewQualite",
        "viewComprendre",
        "viewObservatoire",
        "viewSelectivite",
        "viewInfo",
        "viewDiplome",
        "viewDiplomes",
        "viewAcademie",
    ]
    for name in views:
        fn = _extract_fn(APP_JS, name)
        assert 'const seq = typeof routeSeq === "number" ? routeSeq : 0;' in fn, f"{name} missing routeSeq capture"
        assert "seq !== routeSeq" in fn, f"{name} missing stale routeSeq guard"


def test_view_info_and_specialites_do_not_overwrite_view_when_stale():
    snippet = _extract_fn(APP_JS, "viewInfo") + "\n" + _extract_fn(APP_JS, "viewSpecialites")
    script = snippet + r"""
(async () => {
  global.INFO_SLUGS = ["aide"];
  global.META = { years: [2025] };
  global.routeSeq = 1;
  global.$view = {
    innerHTML: "CURRENT_PAGE",
    dataset: { rendered: "home" },
    querySelector: () => null,
    querySelectorAll: () => [],
  };
  global.esc = (s) => String(s);
  global.api = async () => {
    global.routeSeq = 2;
    return { html: "STALE_INFO", rows: [], formation_types: [], totals: { n_accepte: 0, n_proposition: 0 }, session: 2025 };
  };
  await viewInfo("aide", "");
  const afterInfo = global.$view.innerHTML;
  global.routeSeq = 3;
  await viewSpecialites("2025", "Licence");
  const afterSpe = global.$view.innerHTML;
  console.log(JSON.stringify({ afterInfo, afterSpe }));
})();
"""
    out = subprocess.check_output(["node", "-e", script], text=True).strip()
    res = json.loads(out)
    assert res["afterInfo"] == "CURRENT_PAGE"
    assert res["afterSpe"] == "CURRENT_PAGE"


def test_dd_panel_hidden_label_rule_overrides_flex():
    idx_flex = STYLE_CSS.index(".dd-panel label { display: flex;")
    idx_hidden = STYLE_CSS.index(".dd-panel label[hidden] { display: none; }")
    assert idx_hidden > idx_flex


def test_voeux_profile_summary_has_no_print_class():
    fn = _extract_fn(APP_JS, "viewVoeux")
    assert '<p class="small no-print">Lue pour votre profil actuel :' in fn
