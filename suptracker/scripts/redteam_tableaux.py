"""Red team of the tables read by a screen reader (sprint 10, PR 10.1, 29 December 2026: RGAA 5.4, 5.6, 5.7 and 10.2).

Counted on the real site before the fix (31 pages, folds open): 356 to 457 of the headers did not say whether they head a column or a
row, 115 tables of 127 had no header on their rows, none had a name, and the frame around a table was called after the FIRST heading of
its card, not its own (« Combien gagnent les diplômés ? i (2) » for « Si vous vous arrêtez après la licence »). One rule in the shared
helper (`a11yTables`, called wherever a table is drawn) replaces hand edits in 75 templates: a table added later follows it.

  TB1 wiring: the helper runs wherever the frames are named, and the page's observer calls it for what is drawn later
  TB2 the signs drawn by the style sheet beside a fold's title or an alert (+, −, ▾, !) have an empty text for a screen reader
  TB3 browser, crafted tables: scope, row headers, names (nearest heading, not another fold's, without the « i », cut between two words,
      no two alike), what is already marked by hand kept, a row added later, hostile text
  TB4 browser, the real site (--real), phone and computer: the same rules re-derived on every table of 12 pages, in Chromium's
      accessibility tree too; no horizontal scroll, 0 JS errors
  TB5 mutation test: every seeded bug is caught (19 of the 24 need the browser)
  TB6 docs

    python scripts/redteam_tableaux.py [--browser] [--real] [--db data/suptracker.duckdb]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import memoire  # noqa: E402  CLAUDE.md + the rule files
import nodefile  # noqa: E402  Node programs through a file

STATIC = ROOT / "suptracker" / "static"
NODE = shutil.which("node")
CHECKS = []


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self, db: Path | None = None, real: bool = False, browser: bool = False):
        self.js, self.css = (STATIC / "app.js").read_text(), (STATIC / "style.css").read_text()
        self.db, self.real, self.browser = db, real, browser


def fn(js: str, name: str) -> str:
    i = js.index(f"\nfunction {name}(") + 1
    return js[i: js.index("\n}", i) + 2]


def helpers(js: str) -> str:
    return "\n".join(fn(js, n) for n in ("a11yNom", "a11yScrollRegions", "a11yTables"))


# ------------------------------------------------------------------ TB1, TB2 the code
def cable_bad(js: str) -> list:
    bad = []
    if not re.search(r"(?m)^  a11yTables\(root\);$", fn(js, "a11yScrollRegions")):
        bad.append("the frames are named, the tables are not read")
    if "new MutationObserver(() => a11yScrollRegions($view)).observe($view, { childList: true, subtree: true });" not in js:
        bad.append("a table drawn later is not read")
    return bad


@check("TB1 wiring: the tables are read wherever their frames are named, those drawn later too")
def tb1(c: Ctx):
    bad = cable_bad(c.js)
    return not bad, bad or "one helper, one observer"


SIGNE = re.compile(r'content:\s*"((?:[^"\\]|\\.)*)"(\s*/\s*"")?')


def signes_bad(css: str) -> list:
    """Every `summary::after` or `…alert::before` that draws a sign: its LAST rule (same selector) gives it an empty text."""
    last: dict = {}
    for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", re.sub(r"/\*.*?\*/", "", css, flags=re.S)):
        found = SIGNE.findall(body)
        if not found:
            continue
        txt = re.sub(r"\\([0-9A-Fa-f]{2,6}) ?", lambda m: chr(int(m.group(1), 16)), found[-1][0])
        for s in (" ".join(x.split()) for x in sel.split(",")):
            if (s.endswith("summary::after") or s.endswith("alert::before")) and txt.strip():
                last[s] = bool(found[-1][1])
    return [s for s, vide in last.items() if not vide] + ([] if len(last) >= 10 else [f"only {len(last)} signs found"])


@check("TB2 the signs drawn beside a fold's title or an alert say nothing to a screen reader")
def tb2(c: Ctx):
    bad = signes_bad(c.css)
    return not bad, bad or "every sign has an empty text"


# ------------------------------------------------------------------ TB3 crafted tables in Chromium, no server
FIXTURE = """<div class="card"><h1>Page</h1>
<h2>Combien gagnent les diplômés ? <button class="tip" aria-label="i : explication">i</button></h2>
<div class="scroll"><table id="t1"><tr><th>Diplôme</th><th class="num">Revenu</th></tr><tr><td>Licence &lt;b&gt;</td><td>1 500</td></tr>
  <tr><td>BUT</td><td>1 700</td></tr><tr><td colspan="2">Une note large</td><td>x</td></tr><tr><td></td><td>vide</td></tr><tr><td>Une note seule</td></tr></table></div>
<h3>Si vous vous arrêtez après la licence</h3>
<div class="scroll"><table id="t2"><tr><th>Diplôme</th><th>Revenu</th></tr><tr><th>Droit</th><td>1</td></tr></table></div>
<details><summary>Un autre pli</summary><h3>Titre du pli</h3></details>
<div class="scroll"><table id="t3"><tr><th>A</th><th>B</th></tr><tr><td>x</td><td>y</td></tr></table></div></div>
<section><h2>Filière un</h2><details open><summary>Voir les 2 autres</summary><div class="scroll"><table id="t4"><tr><th>F</th><th>Z</th></tr><tr><td>x</td><td>y</td></tr></table></div></details></section>
<section><h2>Filière deux</h2><details open><summary>Voir les 2 autres</summary><div class="scroll"><table id="t5"><tr><th>F</th><th>Z</th></tr><tr><td>x</td><td>y</td></tr></table></div>
  <div class="scroll"><table id="t6"><tr><th>F</th><th>Z</th></tr><tr><td>x</td><td>y</td></tr></table></div></details></section>
<div class="card"><h2>LONG</h2><div class="card"><table id="t7"><tr><th scope="colgroup">déjà</th></tr><tr><td role="cell">a</td><td>b</td></tr></table></div></div>
<div class="card"><h2>Une légende</h2><table id="t8"><caption>Sa propre légende</caption><tr><th>A</th></tr></table></div>
<div class="card"><h2>"] , * { " &lt;img src=x onerror=window.pris=1&gt;</h2><div class="scroll"><table id="t9"><tr><th>A</th><th>B</th></tr></table></div></div>""".replace(
    "LONG", "Des mots assez longs pour devoir couper la phrase quelque part, entre deux mots seulement (jamais au milieu)")
CADRE = {"t1": "Tableau : Combien gagnent les diplômés ?", "t2": "Tableau : Si vous vous arrêtez après la licence",
         "t3": "Tableau : Si vous vous arrêtez après la licence (2)", "t4": "Tableau : Voir les 2 autres",
         "t5": "Tableau : Voir les 2 autres : Filière deux", "t6": "Tableau : Voir les 2 autres : Filière deux (2)",
         "t9": 'Tableau : "] , * { " <img src=x onerror=window.pris=1>'}
WANT = {"cadres": CADRE,
        "noms": {**{k: v.replace("Tableau : ", "") for k, v in CADRE.items()},
                 "t7": "Des mots assez longs pour devoir couper la phrase quelque part, entre deux mots…", "t8": None},
        "t1": {"scope": ["col", "col"], "lignes": ["rowheader", "rowheader", None, None, None]}, "t2": {"scope": ["col", "col", "row"], "lignes": [None]},
        "t7": {"scope": ["colgroup"], "lignes": ["cell"]}, "ajout": "rowheader", "stable": True, "pris": False, "boutons": 1, "ax": ["Licence <b>", "BUT"]}

CRAFTED = r"""
const { chromium } = require('playwright'); const fs = require('fs');
(async () => {
  const [apps, html] = JSON.parse(fs.readFileSync(process.argv[1], 'utf8')); const b = await chromium.launch(); const out = {};
  for (const [nom, code] of Object.entries(apps)) {
    const p = await b.newPage();
    try {
      await p.setContent('<main id="view">' + html + '</main>');
      const r = await p.evaluate((code) => {
        const a11yScrollRegions = new Function(code + '; return a11yScrollRegions;')(), v = document.getElementById('view'), o = { cadres: {}, noms: {} };
        const lit = (t) => ({ scope: [...t.querySelectorAll('th')].map((x) => x.getAttribute('scope')), lignes: [...t.rows].slice(1).map((l) => l.cells[0].getAttribute('role')) });
        a11yScrollRegions(v);
        document.querySelectorAll('table').forEach((t) => { const s = t.closest('.scroll'); if (s) o.cadres[t.id] = s.getAttribute('aria-label'); o.noms[t.id] = t.getAttribute('aria-label'); });
        for (const k of ['t1', 't2', 't7']) o[k] = lit(document.getElementById(k));
        const avant = v.innerHTML; a11yScrollRegions(v); o.stable = avant === v.innerHTML;      // a second reading changes nothing
        document.querySelector('#t3 tbody').insertAdjacentHTML('beforeend', '<tr><td>ligne ajoutée</td><td>z</td></tr>'); a11yScrollRegions(v);
        o.ajout = document.querySelector('#t3 tr:last-child td').getAttribute('role'); o.pris = !!window.pris; o.boutons = document.querySelectorAll('.tip').length;
        return o;
      }, code);
      const ax = (await (await p.context().newCDPSession(p)).send('Accessibility.getFullAXTree')).nodes.filter((n) => !n.ignored && n.role && n.role.value === 'rowheader').map((n) => n.name.value);
      r.ax = ax.slice(0, 2); out[nom] = r;
    } catch (e) { out[nom] = { fail: String(e).slice(0, 200) }; }
    await p.close();
  }
  process.stdout.write(JSON.stringify(out)); await b.close();
})();
"""


def playwright() -> bool:
    return bool(NODE) and nodefile.run([NODE, "-e", "require('playwright')"], capture_output=True, text=True).returncode == 0


def crafted(apps: dict) -> dict:
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "apps.json"
        f.write_text(json.dumps([{k: helpers(v) for k, v in apps.items()}, FIXTURE]))
        r = nodefile.run([NODE, "-e", CRAFTED, str(f)], capture_output=True, text=True, timeout=200)
    if r.returncode:
        raise RuntimeError(r.stderr[-400:])
    return json.loads(r.stdout)


def ecarts(r: dict) -> dict:
    return {k: r.get(k) for k, v in WANT.items() if r.get(k) != v} if "fail" not in r else r


@check("TB3 browser, crafted tables: headers, row headers and names; marks written by hand kept; a row added later; hostile text")
def tb3(c: Ctx):
    if not (c.browser and playwright()):
        return True, "browser check skipped (--browser)"
    bad = ecarts(crafted({"page": c.js})["page"])
    return not bad, bad or f"{len(WANT['noms'])} tables"


# ------------------------------------------------------------------ TB4 the real site
SITE = r"""
const { chromium } = require('playwright');
const base = process.argv[1], cods = process.argv[2].split(',');
const PAGES = [...cods.map((c) => '#/f/' + c), '#/voeux', '#/compare', '#/evolution/' + cods[0], '#/liste/' + cods.join(','), '#/observatoire', '#/selectivite', '#/specialites', '#/qualite'];      // the glossary holds no table since 2026-12-30
(async () => {
  const b = await chromium.launch(), o = { bad: [], n: 0, th: 0, lignes: 0, ax: 0, errs: [] };
  for (const [mode, vp] of [['phone', { width: 360, height: 780 }], ['wide', { width: 1280, height: 900 }]]) {
    const ctx = await b.newContext({ viewport: vp, isMobile: mode === 'phone', locale: 'fr-FR' });
    await ctx.addInitScript((c) => { localStorage.setItem('profile', JSON.stringify({ serie: 'bg', spe1: 'MATHS', spe2: 'SES', mention: 'ab', moyenne: 12.6, statut: 'terminale', academie: 'Paris' })); localStorage.setItem('voeux', JSON.stringify(c)); localStorage.setItem('basket', JSON.stringify(c.slice(0, 3))); }, cods);
    const p = await ctx.newPage(); p.on('pageerror', (e) => o.errs.push(e.message)); const cdp = await ctx.newCDPSession(p);
    for (const h of PAGES) {
      await p.goto(base + '/' + h); await p.reload();
      await p.waitForSelector('#view table', { state: 'attached', timeout: 30000 }).catch(() => o.bad.push([mode, h, 'no table']));
      await p.waitForLoadState('networkidle').catch(() => {}); await p.waitForTimeout(700);
      await p.evaluate(() => { document.querySelectorAll('#view details').forEach((d) => (d.open = true)); document.querySelectorAll('.pb-bang').forEach((x) => x.remove()); });      // « ! aucun vœu de sécurité solide » is written in the button, not drawn
      await p.waitForTimeout(400);
      const r = await p.evaluate(() => {
        const bad = [], T = [...document.querySelectorAll('#view table')], propre = (x) => x.replace(/\s+/g, ' ').trim(); let th = 0, lignes = 0;
        const cadres = [...document.querySelectorAll('#view .scroll')].map((e) => e.getAttribute('aria-label') || '');
        if (new Set(cadres).size !== cadres.length || cadres.some((x) => !x)) bad.push('two frames with one name, or none');
        for (const t of T) {
          const nom = t.caption ? propre(t.caption.textContent) : t.getAttribute('aria-label') || '';
          if (!nom) bad.push('a table without a name: ' + propre(t.textContent).slice(0, 40));
          if (/ i( \(\d+\))?$/.test(nom)) bad.push('the « i » in a name: ' + nom);
          const vus = [...document.querySelectorAll('#view h1, #view h2, #view h3, #view h4, #view summary, #view caption')].map((e) => propre(e.textContent));
          const debut = nom.replace(/ \(\d+\)$/, '').split(' : ')[0].replace(/…$/, '');
          if (!vus.some((x) => x.startsWith(debut))) bad.push('a name that is no title of the page: ' + nom);
          for (const x of t.querySelectorAll('th')) { th++; const seule = ![...x.parentElement.cells].some((c) => c.tagName === 'TD');
            if (!(seule ? ['col', 'colgroup'] : ['row']).includes(x.getAttribute('scope'))) bad.push('a header without its direction: ' + propre(x.textContent).slice(0, 40)); }
          [...t.rows].forEach((l) => { const c = l.cells[0]; if (l.cells.length < 2 || c.tagName !== 'TD' || c.colSpan > 1 || !c.textContent.trim()) return; lignes++;
            if (c.getAttribute('role') !== 'rowheader') bad.push('a row without its header: ' + propre(c.textContent).slice(0, 40)); });
        }
        return { bad, n: T.length, th, lignes, w: document.documentElement.scrollWidth };
      });
      if (r.w > vp.width) o.bad.push([mode, h, 'horizontal scroll', r.w]);
      o.n += r.n; o.th += r.th; o.lignes += r.lignes; r.bad.forEach((x) => o.bad.push([mode, h, x]));
      const ns = (await cdp.send('Accessibility.getFullAXTree')).nodes.filter((n) => !n.ignored && n.role);
      const tb = ns.filter((n) => n.role.value === 'table'); o.ax += ns.filter((n) => n.role.value === 'rowheader').length;
      if (tb.some((n) => !(n.name && n.name.value))) o.bad.push([mode, h, 'a nameless table in the accessibility tree']);
      ns.filter((n) => n.role.value === 'StaticText' && /^\s*[+\u2212\u25BE\u25B4!]\s*$/.test(n.name.value)).forEach((n) => o.bad.push([mode, h, 'a drawn sign is read: ' + n.name.value]));
    }
    await ctx.close();
  }
  process.stdout.write(JSON.stringify(o)); await b.close();
})();
"""


def codes(db: Path) -> list[str]:
    import duckdb
    con = duckdb.connect(str(db), read_only=True)
    try:
        return [con.execute("""SELECT cod_aff_form FROM core.formation_year WHERE session = (SELECT max(session) FROM core.formation_year)
            AND fili = ? ORDER BY acc_tot DESC, cod_aff_form LIMIT 1""", [f]).fetchone()[0] for f in ("Licence", "BTS", "BUT", "CPGE")]
    finally:
        con.close()


def site(db: Path) -> dict:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "suptracker.api:app", "--port", str(port), "--log-level", "error"], cwd=str(ROOT),
                           env={**os.environ, "SUPTRACKER_DB": str(db)}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(120):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/api/meta", timeout=5).read()
                break
            except OSError:
                time.sleep(0.5)
        r = nodefile.run([NODE, "-e", SITE, f"http://127.0.0.1:{port}", ",".join(codes(db))], capture_output=True, text=True, timeout=600)
        if r.returncode:
            raise RuntimeError(r.stderr[-400:])
        return json.loads(r.stdout)
    finally:
        srv.terminate()
        srv.wait(timeout=20)


@check("TB4 browser, the real site on a phone and a computer: every table of 12 pages has a name, directed headers and named rows")
def tb4(c: Ctx):
    if not (c.browser and c.real and c.db and playwright()):
        return True, "browser check skipped (--browser with the real warehouse)"
    o = site(c.db)
    bad = o["bad"] + [("JS error", e) for e in o["errs"]]
    if o["n"] < 100 or o["lignes"] < 1000 or not o["ax"]:
        bad.append(("too few tables read to prove anything", o["n"], o["lignes"], o["ax"]))
    return not bad, bad[:6] or f"{o['n']} tables, {o['th']} headers, {o['lignes']} rows; {o['ax']} row headers in the accessibility tree"


# ------------------------------------------------------------------ TB5 mutants
CODE_MUTANTS = [
    ("js", "the tables are not read", "  a11yTables(root);\n", ""),
    ("js", "a table drawn later is not read", "new MutationObserver(() => a11yScrollRegions($view))", "new MutationObserver(() => {})"),
    ("css", "a fold's sign is read again", 'details.dip > summary::after, .zone-legend summary::after, .adm-more summary::after, .int-theme > summary::after { content: "+" / ""; }', ""),
    ("css", "an alert's sign is read again", '.profile-bar .pb-alert::before, .warn.vx-alert::before { content: "!" / ""; }', ""),
    ("css", "a new fold with a sign that is read", "/* sprint 10 (RGAA 10.2)", '.neuf > summary::after { content: "▸"; }\n/* sprint 10 (RGAA 10.2)'),
]
WEB_MUTANTS = [
    ("the first heading of the card again", ".contains(el))).pop();", ".contains(el))).shift();"),
    ("a heading of another fold", "\n      && (!x.closest(\"details\") || x.closest(\"details\").contains(el))", ""),
    ("a heading that comes after the table", "(el.compareDocumentPosition(x) & 2)", "(el.compareDocumentPosition(x) & 6)"),
    ("the letter of the « i » in the name", 'c.querySelectorAll("button").forEach((x) => x.remove());', ""),
    ("the « i » removed from the page itself", "const c = h.cloneNode(true);", "const c = h;"),
    ("a name cut in the middle of a word", '.replace(/[\\s,;:·(]+\\S*$/, "")', ""),
    ("only the nearest card is searched", "    if (!h) continue;", "    if (!h) return \"\";"),
    ("the second « Voir les 2 autres » says nothing more", 'if (sujet) base += ` : ${sujet}`;', ""),
    ("two frames with one name", "while (root.querySelector(", "while (false && root.querySelector("),
    ("a row's header said to head a column", 'th.parentElement.querySelector("td") ? "row" : "col"', '"col"'),
    ("a direction written by hand is lost", 'querySelectorAll("th:not([scope])")', 'querySelectorAll("th")'),
    ("a role written by hand is lost", ":first-child:not([role]):not(:only-child)", ":first-child:not(:only-child)"),
    ("a note across the row heads it", "if (td.colSpan === 1 && td.textContent.trim())", "if (td.textContent.trim())"),
    ("an empty cell heads its row", "if (td.colSpan === 1 && td.textContent.trim())", "if (td.colSpan === 1)"),
    ("rows without a header", 'td.setAttribute("role", "rowheader");', "void 0;"),
    ("a note alone on its row heads it", ":first-child:not([role]):not(:only-child)", ":first-child:not([role])"),
    ("a caption doubled by another name", "    if (t.caption) return;\n", ""),
    ("« Tableau » said twice", '.replace(/^Tableau( : )?/, "")', ""),
    ("a table outside a frame without a name", ' : a11yNom(t);', ' : "";'),
]


@check("TB5 mutation test: every seeded bug is caught (--browser for what only it sees)")
def tb5(c: Ctx):
    missed, n = [], len(CODE_MUTANTS)
    for kind, lab, a, b in CODE_MUTANTS:
        src = getattr(c, kind)
        if src.count(a) != 1:
            missed.append(f"{lab}: anchor found {src.count(a)} times")
        elif not (cable_bad if kind == "js" else signes_bad)(src.replace(a, b)):
            missed.append(lab)
    h = "\n" + helpers(c.js)                       # the three functions alone: the anchors are theirs
    missed += [f"{lab}: anchor found {h.count(a)} times" for lab, a, _ in WEB_MUTANTS if h.count(a) != 1]
    vus = f"; {len(WEB_MUTANTS)} more skipped (--browser)"
    if c.browser and playwright():
        n, vus = n + len(WEB_MUTANTS), ""
        res = crafted({lab: h.replace(a, b) for lab, a, b in WEB_MUTANTS})
        missed += [f"{lab} {r.get('fail', '')}" for lab, r in res.items() if "fail" in r or not ecarts(r)]
    return not missed, missed or f"{n} seeded bugs caught{vus}"


@check("TB6 docs: README section and the rule of the site")
def tb6(c: Ctx):
    lu = (ROOT / "README.md").read_text()
    ok = "redteam_tableaux.py" in lu and (not memoire.fichiers() or "redteam_tableaux" in memoire.texte())
    return ok, "README and rules"


def run(db: Path | None = None, real: bool = False, browser: bool = False, checks: set | None = None) -> list[dict]:
    c, out = Ctx(db, real, browser), []
    for f in CHECKS:
        if checks and f.check_name.split()[0] not in checks:
            continue
        try:
            ok, detail = f(c)
        except Exception as exc:  # noqa: BLE001
            ok, detail = False, f"{type(exc).__name__}: {exc}"
        out.append({"check": f.check_name, "ok": bool(ok), "detail": detail})
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(ROOT / "data" / "suptracker.duckdb"))
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--browser", action="store_true")
    a = ap.parse_args()
    res = run(Path(a.db), a.real, a.browser or a.real)
    for r in res:
        print(("PASS " if r["ok"] else "FAIL ") + r["check"] + "\n     " + str(r["detail"])[:1500])
    print(f"{sum(r['ok'] for r in res)}/{len(res)} checks passed")
    sys.exit(0 if all(r["ok"] for r in res) else 1)


if __name__ == "__main__":
    main()
