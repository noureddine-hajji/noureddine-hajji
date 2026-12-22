"""Wave 1 PR B — Parcoursup outbound click tracking and audience dashboard labels/funnel."""
from __future__ import annotations

import json
from pathlib import Path
import re
import subprocess

from suptracker import analytics as A

ROOT = Path(__file__).resolve().parents[1]
APP_JS = (ROOT / "suptracker" / "static" / "app.js").read_text()
STATS_JS = (ROOT / "suptracker" / "static" / "stats.js").read_text()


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


def test_stats_js_labels_cover_all_analytics_routes_and_tabs():
    script = (
        STATS_JS[:STATS_JS.index("async function statsApi")]
        + "\nconsole.log(JSON.stringify({ routes: Object.keys(ROUTE_LABEL), tabs: Object.keys(TAB_LABEL) }));"
    )
    out = subprocess.check_output(["node", "-e", script], text=True).strip()
    data = json.loads(out)
    missing_routes = set(A.ROUTES) - set(data["routes"])
    missing_tabs = set(A.FICHE_TABS) - set(data["tabs"])
    assert not missing_routes, f"missing ROUTE_LABEL entries: {sorted(missing_routes)}"
    assert not missing_tabs, f"missing TAB_LABEL entries: {sorted(missing_tabs)}"


def test_funnel_view_handles_non_monotonic_independent_stages():
    m_pc = re.search(r"const pc = .*?;", STATS_JS)
    assert m_pc
    snippet = m_pc.group(0) + "\n" + _extract_fn(STATS_JS, "funnelView")
    script = snippet + r"""
const fmt = (n, d = 0) => Number(n).toFixed(d);
const esc = (s) => String(s);
const html = funnelView([
  { stage: "Visiteurs", visitors: 100 },
  { stage: "Ont cherché", visitors: 30 },
  { stage: "Ont ouvert une fiche", visitors: 75 },
  { stage: "Sont allés sur Parcoursup", visitors: 20 },
]);
const widths = [...html.matchAll(/width:([0-9.]+)%/g)].map((m) => parseFloat(m[1]));
console.log(JSON.stringify({
  html,
  hasStepRatio: html.includes("de l'étape"),
  maxWidth: Math.max(...widths),
}));
"""
    out = subprocess.check_output(["node", "-e", script], text=True).strip()
    res = json.loads(out)
    assert res["hasStepRatio"] is False
    assert res["maxWidth"] <= 100.0
    assert "75 % des visiteurs" in res["html"]


def test_out_click_tracks_parcoursup_fr_and_gouv_fr_only():
    m = re.search(
        r'document\.addEventListener\("click",\s*\(e\)\s*=>\s*\{\s*const a = e\.target\.closest\?\.\([^\n]+\n.*?\n\}\);',
        APP_JS,
        re.S,
    )
    assert m, "Parcoursup click handler not found"
    script = r"""
let handler = null;
const tracked = [];
global.document = { addEventListener: (ev, fn) => { if (ev === "click") handler = fn; } };
global.track = (t, p) => tracked.push({ t, p });
""" + m.group(0) + r"""
const fire = (href) => handler({ target: { closest: (sel) => {
  const ok = sel.split(",").some((part) => {
    const mm = /href\*="([^"]+)"/.exec(part);
    return mm && href.includes(mm[1]);
  });
  return ok ? { href } : null;
} } });
fire("https://dossierappel.parcoursup.fr/Candidats/public/fiches/afficherFicheFormation?g_ta_cod=12");
fire("https://www.parcoursup.gouv.fr/contenus/les-solutions");
fire("https://evil.example/parcoursup.fr/phish");
fire("https://onisep.fr/metier/1");
console.log(JSON.stringify(tracked));
"""
    out = subprocess.check_output(["node", "-e", script], text=True).strip()
    tracked = json.loads(out)
    assert len(tracked) == 2
    assert all(x == {"t": "out", "p": {}} for x in tracked)
