"""Red team of PR T7 (owner, 2026-12-02, decisions 3 and 4): the five pages that read the national figures sit behind ONE menu
entry « Comprendre les chiffres », and Mes vœux folds its secondary cards so the phone page is shorter. Nothing is removed.

    python scripts/redteam_pages_courtes.py [--db PATH] [--real] [--checks PG1,PG2] [--browser]

  PG1 menus: « Comprendre » (wide screen) = Comparateur, Comprendre les chiffres, Glossaire; « Plus » (phone) = the same, then
      Parents et professeurs and Se faire aider; none of the five analyst pages is a menu entry any more, the hub is in both menus
  PG2 router: the hub is a route (routeView, ROUTE_NAME, a closed analytics route, its release guard, its « Et maintenant ? »);
      each of the five pages keeps its own route and analytics name and is marked under the hub's tab (TAB_OF = « chiffres »)
  PG3 the hub, drawn by Node: one h1 « Comprendre les chiffres », exactly the five pages in a fixed order (each a route the router
      has, a title and one sentence), the « Nos chiffres et ceux de Parcoursup » link, the campaign span read from META (never a
      typed year), no chance or probability word, vouvoiement, sentences of at most 30 words
  PG4 Mes vœux: the robustesse side-by-side card, the share card and the transfer card are folded (<details>, closed, the title
      in the summary, a 44 px summary) with their content unchanged; the list, its reading, « Compléter ma liste » and « Avant de
      confirmer » stay open
  PG5 mutation test: every seeded bug in PG1-PG4 is caught by the check it targets
  PG6 (--browser) on an emulated phone (Pixel 5): « Plus » -> « Comprendre les chiffres » -> « Observatoire » works and the hub's
      tab stays marked; on a wide screen « Comprendre » -> the hub; Mes vœux opens with its three cards folded, and unfolding them
      adds at least one screen (what the fold saves); 0 JS errors, no horizontal scroll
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
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import nodefile  # noqa: E402  (lot 1, PR 9: Node programs through a file)

CHECKS = []
STATIC = ROOT / "suptracker" / "static"
# the oracle's own copy of the owner's decision (2026-12-02): which pages, in which order, behind which entry
FIVE = ["#/comprendre", "#/selectivite", "#/observatoire", "#/specialites", "#/qualite"]
COMP = ["#/compare", "#/chiffres", "#/glossaire", "#/portes-ouvertes"]   # PR T7 + PR 18.7 (owner, 2027-01-02)
MORE = COMP + ["#/accompagner", "#/reorientation", "#/info/aide"]
FOLDED = {"robVoeuxCard": ("vx-robustesse", "Admission et avenir des métiers, côte à côte", "jamais réunis en une seule note"),
          "shareCard": ("vx-share", "Partager ou imprimer ma liste", "n'est jamais envoyé au serveur"),
          "transferCard": ("vx-transfer", "Transférer sur mon autre appareil", "Ce lien est pour vous seul")}
CHANCE = re.compile(r"(?i)\bchances? d'(?:être|etre) admis|probabilit|\bvos chances\b|garanti")
TU = re.compile(r"(?i)\b(?:tu|ton|ta|tes|toi)\b")


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self, db: Path, real: bool = False, browser: bool = False):
        self.db, self.real, self.browser = db, real, browser
        self.js = (STATIC / "app.js").read_text()
        self.html = (STATIC / "index.html").read_text()
        self.css = (STATIC / "style.css").read_text()
        self.analytics = (ROOT / "suptracker" / "analytics.py").read_text()
        self.release = (ROOT / "tests" / "test_release.py").read_text()


def top(js: str, name: str) -> str:
    import redteam_lecture as RL
    return RL.top(js, name)


def node(prog: str):
    r = nodefile.run(["node", "-e", prog], capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise RuntimeError(r.stderr[-500:])
    return json.loads(r.stdout)


def hrefs(html: str, opener: str) -> list[str]:
    i = html.find(opener)
    if i < 0:
        return []
    j = html.find("</nav>", i) if "<nav" in opener else html.find("</div>", i)
    return re.findall(r'href="(#/[^"]*)"', html[i:j])


def obj(js: str, name: str) -> dict:
    return node(top(js, name) + f"\nprocess.stdout.write(JSON.stringify({name}));")


@check("PG1 menus: Comprendre and Plus carry the hub, never the five analyst pages; the hub is in both menus")
def pg1(c: Ctx):
    bad = []
    comp, more = hrefs(c.html, '<div id="comp-menu"'), hrefs(c.html, '<nav id="more-menu"')
    if comp != COMP:
        bad.append(("Comprendre menu", comp))
    if more != MORE:
        bad.append(("Plus menu", more))
    every = re.findall(r'href="(#/[^"]*)"', c.html)
    if [h for h in every if h in FIVE]:
        bad.append(("an analyst page is still a menu entry", sorted({h for h in every if h in FIVE})))
    if c.html.count('<a href="#/chiffres" data-tab="chiffres">Comprendre les chiffres</a>') != 2:
        bad.append("the hub is not in both menus with its name")
    return not bad, f"{len(bad)} problems {bad[:4]}"


@check("PG2 router: the hub is routed, named, counted and guarded; the five pages keep their routes, marked under the hub")
def pg2(c: Ctx):
    bad = []
    tab, rn = obj(c.js, "TAB_OF"), obj(c.js, "ROUTE_NAME")
    comp_tabs = node(top(c.js, "COMP_TABS") + "\nprocess.stdout.write(JSON.stringify(COMP_TABS));")
    if 'if (a === "chiffres") return viewChiffres();' not in c.js:
        bad.append("the hub has no route")
    routes = c.analytics.split("ROUTES = (", 1)[1].split(")", 1)[0]
    if rn.get("chiffres") != "chiffres" or '"chiffres"' not in routes:
        bad.append("the hub's route name is not a closed analytics route")
    if tab.get("chiffres") != "chiffres" or "chiffres" not in comp_tabs:
        bad.append("the hub has no tab of its own in the menus")
    for h in FIVE:
        k = h[2:]
        if tab.get(k) != "chiffres":
            bad.append(("not marked under the hub", k, tab.get(k)))
        if not re.search(rf'if \(a === "{k}"\) return (?:await )?view\w+\(', c.js):
            bad.append(("route gone", k))
        if rn.get(k) not in (k,) or f'"{k}"' not in routes:
            bad.append(("its own analytics name changed (the counts would break)", k, rn.get(k)))
        if k in comp_tabs:
            bad.append(("still a menu tab", k))
    if '"comprendre_chiffres": ("app.js", "function viewChiffres(")' not in c.release:
        bad.append("no release guard for the hub")
    if "chiffres: [" not in top(c.js, "NEXT_STEPS"):
        bad.append("no « Et maintenant ? » for the hub")
    return not bad, f"{len(bad)} problems {bad[:4]}"


HUB_PROG = r"""
const $view = { innerHTML: "", dataset: {} };
let META = { years: [2022, 2023, 2024, 2025] };
function metaYears() { return (META && META.years) || []; }
const nextSteps = (k) => `<nav class="next" data-k="${k}"></nav>`;
"""


@check("PG3 the hub: one h1, the five pages in order (routable, titled, one sentence), the trust link, years from META, plain words")
def pg3(c: Ctx):
    bad = []
    names = ("yearsSpan", "CHIFFRES_PAGES", "viewChiffres")     # top("yearsSpan") also brings esc (the lines after it)
    prog = HUB_PROG + "\n".join(top(c.js, n) for n in names) + \
        "\nviewChiffres(); process.stdout.write(JSON.stringify({ h: $view.innerHTML, r: $view.dataset.rendered, p: CHIFFRES_PAGES }));"
    out = node(prog)
    h, pages = out["h"], out["p"]
    if re.findall(r"<h1>(.*?)</h1>", h) != ["Comprendre les chiffres"] or out["r"] != "chiffres":
        bad.append("not one h1 « Comprendre les chiffres », or the render is not marked")
    links = re.findall(r'<li><a href="(#/[^"]+)">', h)
    if links != FIVE:
        bad.append(("the five pages, in order", links))
    for p in pages:
        if not p.get("title") or not p.get("text") or len(p["text"].split()) > 30 or not p["text"].endswith("."):
            bad.append(("a page without a title or one short sentence", p.get("href")))
    if 'href="#/info/nos-chiffres"' not in h or '<nav class="next" data-k="chiffres">' not in h:
        bad.append("no link to « Nos chiffres et ceux de Parcoursup » or no next steps")
    if "2022–2025" not in h:
        bad.append("the campaign span is not read from META")
    src = top(c.js, "CHIFFRES_PAGES") + top(c.js, "viewChiffres")
    if re.search(r"\b20[12]\d\b", src):
        bad.append("a typed year")
    txt = re.sub(r"<[^>]+>", " ", h)
    if CHANCE.search(txt.replace("Aucune ne donne de chances d'admission", "")) or TU.search(txt):
        bad.append("chance wording or tutoiement")
    if "Aucune ne donne de chances d'admission." not in txt:
        bad.append("the hub does not say no page gives a chance")
    longest = max(len(s.split()) for s in re.split(r"[.:;!?]\s", txt) if s.strip())
    if longest > 30:
        bad.append(("a sentence over 30 words", longest))
    return not bad, f"{len(bad)} problems {bad[:4]}"


@check("PG4 Mes vœux: robustesse, share and transfer cards folded and unchanged; the list, its reading, Compléter, Avant de confirmer open")
def pg4(c: Ctx):
    bad = []
    for fn, (cid, title, keep) in FOLDED.items():
        body = top(c.js, fn)
        m = re.search(rf'<(\w+) class="card[^"]*\bvx-fold\b[^"]*" id="{cid}"([^>]*)><summary><h2>{re.escape(title)}</h2></summary>', body)
        if not m or m.group(1) != "details" or "open" in m.group(2):
            bad.append(("not folded, or open, or its title not in the summary", fn))
        if "</details>`" not in body or "</section>`" in body:
            bad.append(("the fold is not closed where the card ends", fn))
        if keep not in body.replace("&#39;", "'"):
            bad.append(("its content changed", fn, keep))
    if not re.search(r"\.vx-fold > summary \{[^}]*cursor: pointer;[^}]*min-height: 44px;", c.css):
        bad.append("the folded title is not a 44 px control")
    vx = top(c.js, "viewVoeux")
    if '<section class="card" id="vx-verifier">' not in vx \
            or 'return `<section class="card" id="vx-verifier"><h2>Avant de confirmer sur Parcoursup</h2>' not in top(c.js, "verifierCard"):
        bad.append("« Avant de confirmer » folded or gone")
    for fn in ("completerCard", "readList"):
        try:
            if re.search(r"^\s*return `<details class=\"card", top(c.js, fn), re.M):
                bad.append(("folded", fn))
        except KeyError:
            pass
    if "${robVoeuxCard(d.voeux" not in vx or "${shareCard(ids, " not in vx or "${transferCard()}" not in vx:
        bad.append("a folded card left Mes vœux")
    return not bad, f"{len(bad)} problems {bad[:4]}"


def mutants():
    return [
        ("an analyst page back in a menu", "html", '<a href="#/chiffres" data-tab="chiffres">Comprendre les chiffres</a>\n  <a href="#/glossaire"',
         '<a href="#/chiffres" data-tab="chiffres">Comprendre les chiffres</a>\n  <a href="#/observatoire" data-tab="observatoire">Observatoire</a>\n  <a href="#/glossaire"', "PG1"),
        ("hub missing from the wide menu", "html", '        <a href="#/chiffres" data-tab="chiffres">Comprendre les chiffres</a>\n', "", "PG1"),
        ("hub not routed", "js", 'if (a === "chiffres") return viewChiffres();', "", "PG2"),
        ("a page not marked under the hub", "js", "observatoire: \"chiffres\", reorientation", "observatoire: \"observatoire\", reorientation", "PG2"),
        ("a page renamed in analytics", "js", 'selectivite: "selectivite", observatoire: "observatoire", reorientation: "reorientation", chiffres:',
         'selectivite: "chiffres", observatoire: "observatoire", reorientation: "reorientation", chiffres:', "PG2"),
        ("hub not an analytics route", "analytics", '"apresjuin", "chiffres"', '"apresjuin"', "PG2"),
        ("a page dropped from the hub", "js",
         '  { href: "#/qualite", title: "Qualité des données",', '  { href: "#/qualite-x", title: "Qualité des données",', "PG3"),
        ("a typed year", "js", "pour toute la France, campagnes ${yearsSpan()}.", "pour toute la France, campagnes 2022–2025.", "PG3"),
        ("hub without its caveat", "js", " Aucune ne donne de chances d'admission.</p>", "</p>", "PG3"),
        ("hub without the trust link", "js", 'peut différer de la fiche Parcoursup : <a href="#/info/nos-chiffres">', "peut différer de la fiche Parcoursup : <a>", "PG3"),
        ("share card unfolded", "js", '<details class="card no-print vx-fold" id="vx-share"><summary><h2>Partager ou imprimer ma liste</h2></summary>',
         '<details class="card no-print vx-fold" id="vx-share" open><summary><h2>Partager ou imprimer ma liste</h2></summary>', "PG4"),
        ("transfer card a plain section", "js",
         '<details class="card no-print vx-fold" id="vx-transfer"><summary><h2>Transférer sur mon autre appareil</h2></summary>',
         '<section class="card no-print vx-fold" id="vx-transfer"><summary><h2>Transférer sur mon autre appareil</h2></summary>', "PG4"),
        ("robustesse caveat dropped", "js", '"Les deux ne sont jamais réunis en une seule note."', '""', "PG4"),
        ("summary too small", "css", ".vx-fold > summary { cursor: pointer; min-height: 44px;", ".vx-fold > summary { cursor: pointer;", "PG4"),
        ("Avant de confirmer folded", "js", 'return `<section class="card" id="vx-verifier"><h2>Avant de confirmer sur Parcoursup</h2>',
         'return `<details class="card" id="vx-verifier"><summary><h2>Avant de confirmer sur Parcoursup</h2></summary>', "PG4"),
    ]


@check("PG5 mutation test: every seeded bug in PG1-PG4 is caught by the check it targets")
def pg5(c: Ctx):
    by = {fn.check_name.split()[0]: fn for fn in CHECKS}
    missed, unused = [], []
    for name, where, old, new, target in mutants():
        src = getattr(c, where)
        if src.count(old) != 1:                      # one place only: a mutant must hit the code it targets
            unused.append(name)
            continue
        setattr(c, where, src.replace(old, new, 1))
        try:
            ok, _ = by[target](c)
        except Exception:  # noqa: BLE001 - a crash is a catch
            ok = False
        finally:
            setattr(c, where, src)
        if ok:
            missed.append(name)
    n = len(mutants())
    return not missed and not unused, f"{n - len(missed) - len(unused)}/{n} caught; missed {missed}; not applied {unused}"


# ------------------------------------------------------------------------------------------------------ PG6 browser
BROWSER = r"""
const { chromium, devices } = require('playwright');
(async () => {
  const [base, ids, prof] = process.argv.slice(2);
  const browser = await chromium.launch(); const errs = []; const out = {};
  const ctx = await browser.newContext({ ...devices['Pixel 5'] });
  const page = await ctx.newPage(); page.on('pageerror', (e) => errs.push(String(e)));
  await page.goto(base + '/#/');
  await page.evaluate(([i, p]) => { localStorage.setItem('voeux', i); localStorage.setItem('profile', p); }, [ids, prof]);
  await page.goto(base + '/#/glossaire'); await page.reload(); await page.waitForSelector('#view h1', { timeout: 60000 });
  await page.click('#more-btn'); await page.click('#more-menu a[href="#/chiffres"]');
  await page.waitForFunction(() => (document.querySelector('#view h1') || {}).textContent === 'Comprendre les chiffres', null, { timeout: 30000 });
  out.hubLinks = await page.$$eval('#view .chiffres-list a', (as) => as.map((a) => a.getAttribute('href')));
  await page.click('#view .chiffres-list a[href="#/observatoire"]');
  await page.waitForFunction(() => /Observatoire/.test((document.querySelector('#view h1') || {}).textContent || ''), null, { timeout: 60000 });
  out.marked = await page.$eval('#more-menu a[data-tab="chiffres"]', (a) => a.getAttribute('aria-current'));
  out.obsH1 = await page.$eval('#view h1', (h) => h.textContent);
  await page.goto(base + '/#/voeux');
  await page.waitForSelector('#vx-share', { state: 'attached', timeout: 90000 });
  await page.waitForSelector('#vx-robustesse', { state: 'attached', timeout: 60000 }).catch(() => {});
  await page.waitForTimeout(3000);
  out.folds = await page.evaluate(() => ['vx-robustesse', 'vx-share', 'vx-transfer'].map((id) => {
    const d = document.getElementById(id); return d ? [d.tagName, d.open, +(d.getBoundingClientRect().height / innerHeight).toFixed(2)] : null; }));
  out.shut = await page.evaluate(() => document.documentElement.scrollHeight / innerHeight);
  await page.evaluate(() => document.querySelectorAll('details.vx-fold').forEach((d) => { d.open = true; }));
  out.unfolded = await page.evaluate(() => document.documentElement.scrollHeight / innerHeight);
  out.hscroll = await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth);
  const wide = await browser.newContext({ viewport: { width: 1280, height: 900 } });
  const w = await wide.newPage(); w.on('pageerror', (e) => errs.push('wide ' + String(e)));
  await w.goto(base + '/#/glossaire'); await w.waitForSelector('#view h1', { timeout: 60000 });
  await w.click('#comp-btn'); await w.click('#comp-menu a[href="#/chiffres"]');
  await w.waitForFunction(() => (document.querySelector('#view h1') || {}).textContent === 'Comprendre les chiffres', null, { timeout: 30000 });
  out.wideMarked = await w.$eval('#comp-btn', (b) => b.classList.contains('active') || !!document.querySelector('#comp-menu a[aria-current="page"][data-tab="chiffres"]'));
  out.errs = errs; console.log(JSON.stringify(out)); await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });
"""


def sample_list(db: Path) -> list[str]:
    con = duckdb.connect(str(db), read_only=True)
    try:
        latest = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
        return [x for (x,) in con.execute("""SELECT cod_aff_form FROM core.formation_year WHERE session = ? AND taux_acces_ens IS NOT NULL
            AND acc_tot >= 20 ORDER BY hash(cod_aff_form), cod_aff_form LIMIT 5""", [latest]).fetchall()]
    finally:
        con.close()


@check("PG6 phone (--browser): Plus -> the hub -> Observatoire, tab marked; wide Comprendre -> the hub; Mes vœux folds save >= 1 screen")
def pg6(c: Ctx):
    node_ = shutil.which("node")
    if not c.browser or not node_:
        return True, "skipped (no --browser)"
    ids = sample_list(c.db)
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    env = {**os.environ, "SUPTRACKER_DB": str(c.db)}
    srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "suptracker.api:app", "--port", str(port), "--log-level", "warning"],
                           cwd=str(ROOT), env=env)
    try:
        for _ in range(120):
            try:
                socket.create_connection(("127.0.0.1", port), 0.5).close()
                break
            except OSError:
                time.sleep(0.5)
        prof = {"serie": "bg", "spe1": "MATHS", "spe2": "SES", "mention": "ab", "academie": "Lyon", "statut": "terminale"}
        tmp = Path(__file__).with_name(f".pg6_{port}.js")
        tmp.write_text(BROWSER)
        try:
            r = subprocess.run([node_, str(tmp), f"http://127.0.0.1:{port}", json.dumps(ids), json.dumps(prof)],
                               capture_output=True, text=True, timeout=300, cwd=str(ROOT))
        finally:
            tmp.unlink(missing_ok=True)
    finally:
        srv.terminate()
    if r.returncode:
        return False, r.stderr[-300:]
    m = json.loads(r.stdout.strip().splitlines()[-1])
    folds_ok = all(f and f[0] == "DETAILS" and f[1] is False and f[2] <= 0.2 for f in m["folds"])
    ok = (m["hubLinks"] == FIVE and m["marked"] == "page" and "Observatoire" in m["obsH1"] and m["wideMarked"] and folds_ok
          and m["unfolded"] - m["shut"] >= 1 and not m["errs"] and not m["hscroll"])
    return ok, (f"hub {m['hubLinks'] == FIVE}, tab marked {m['marked']}, wide {m['wideMarked']}; folds {m['folds']}; "
                f"Mes vœux {m['shut']:.2f} screens folded, {m['unfolded']:.2f} open; errors {m['errs'][:2]}")


def run(db: Path | None = None, real: bool = False, checks: set | None = None, browser: bool = False) -> list[dict]:
    c = Ctx(db or ROOT / "data" / "suptracker.duckdb", real, browser)
    out = []
    for fn in CHECKS:
        if checks and fn.check_name.split()[0] not in checks:
            continue
        t = time.time()
        try:
            ok, detail = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, detail = False, f"error {type(e).__name__}: {e}"
        out.append({"check": fn.check_name, "ok": ok, "detail": detail, "s": round(time.time() - t, 1)})
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--db", type=Path, default=ROOT / "data" / "suptracker.duckdb")
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--browser", action="store_true")
    ap.add_argument("--checks", default="")
    a = ap.parse_args(argv)
    res = run(a.db, a.real, set(filter(None, a.checks.split(","))) or None, a.browser)
    for r in res:
        print(("PASS" if r["ok"] else "FAIL"), r["check"], "—", r["detail"], f"({r['s']} s)")
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    sys.exit(main())
