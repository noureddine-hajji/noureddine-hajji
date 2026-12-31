"""Red team of the search page with a keyboard and a screen reader, and of its taps on a phone (audit 10, PR 9, 24 December 2026).

Ticking a type of formation or « Suivantes » threw the focus back to the top of the page; a filter emptied the list without a word for
a blind student; each tap on « Ajouter à mes vœux » filtered, sorted and drew the whole map again (0.57 s on a mid-range phone).

  CK1 wiring: the box ticked is remembered, the count is said after a filter, an order and a type, a tap redraws the cards alone
  CK2 names: a help button inside a heading has a short name, its text is its description
  CK3 browser: focus and announcement after a type, a filter, an order, « Suivantes » and a search; a vœu tap keeps the map's markers;
      « Retirer » in Mes vœux leaves the focus on the screen; headings stay short
  CK4 mutation test: every seeded bug is caught (in the browser too when it is there)

    python scripts/redteam_carte_clavier.py [--browser --real]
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
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import nodefile  # noqa: E402  Node programs through a file
import redteam_robustesse as RB  # noqa: E402

APP = ROOT / "suptracker" / "static" / "app.js"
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
        self.js = APP.read_text()
        self.db, self.real, self.browser = db, real, browser


def ck1_bad(js: str) -> list:
    bad = []
    bind, cards = js[js.index("  function bindCarte() {"):][:900], js[js.index("  function drawCards() {"):][:2600]
    if "bindVoeuButton(drawCards)" not in bind or "basketAction(b.dataset.cmp, drawCards" not in bind:
        bad.append("a tap filters, sorts and draws the map again")
    if "drawCards(); figuresPage();" not in cards or "focusLa(top)" not in cards or "dire(`Page " not in cards:
        bad.append("a page change: figures, focus or announcement missing")
    for want, why in (('function save(repanel = true) { carteUI.dit = true;', "a filter is silent"),
                      ("const reselect = () => { carteUI.dit = true;", "a type of formation is silent"),
                      ('carteUI.page = 0; carteUI.dit = true; draw(); };', "an order is silent"),
                      ("if (carteUI.dit && !carteUI.jump) dire(resultatsTxt(kept.length));", "the count is never said"),
                      ("carteUI.dit = false;", "a late answer says the count again"),
                      ('carteUI.focus = `[data-dip="${CSS.escape(el.dataset.dip)}"]`;', "the type just ticked loses the focus"),
                      ('carteUI.focus = `[data-men="${CSS.escape(el.dataset.men)}"]', "the course just ticked loses the focus")):
        if want not in js:
            bad.append(why)
    return bad


@check("CK1 wiring: the box ticked is remembered; the count is said after a filter, an order and a type; a tap redraws the cards alone")
def ck1(c: Ctx):
    bad = ck1_bad(c.js)
    return not bad, bad or "taps, pages, filters, orders and types"


@check("CK2 every help button has a short name that starts with its visible « i »; its text is its description")
def ck2(c: Ctx):
    tags = re.findall(r'<button type="button" class="tip"[^>]*>', c.js)
    bad = [t[:120] for t in tags if 'aria-label="i : explication"' not in t or "aria-description=" not in t or "data-tip=" not in t]
    return len(tags) >= 5 and not bad, bad or f"{len(tags)} buttons"


BROWSER = r"""
const { chromium, devices } = require('playwright'); const fs = require('fs');
(async () => {
  const base = process.argv[1], apps = JSON.parse(fs.readFileSync(process.argv[2])), b = await chromium.launch(), out = {};
  const one = async (app) => {
    const r = {}, errs = [], ctx = await b.newContext({ viewport: { width: 1280, height: 800 } });
    await ctx.route(/openstreetmap/, (x) => x.abort());
    if (app) await ctx.route(/static\/app\.js/, (x) => x.fulfill({ contentType: 'text/javascript', body: app }));
    await ctx.addInitScript(() => { if (!localStorage.getItem('profile')) { localStorage.setItem('profile', JSON.stringify({ serie: 'bg', spe1: 'MATHS', spe2: 'SES', mention: 'ab', statut: 'terminale', academie: 'Lyon' })); localStorage.setItem('voeux', JSON.stringify(['8192', '6668', '4157', '10450', '26010', '7596'])); } });
    const p = await ctx.newPage(); p.on('pageerror', (e) => errs.push(e.message));
    const foc = () => p.evaluate(() => { const a = document.activeElement, q = a.getBoundingClientRect();
      return { t: a.tagName, id: a.id, dip: a.getAttribute('data-dip'), g: a.getAttribute('data-g'), vu: q.bottom > 0 && q.top < innerHeight }; });
    const dit = () => p.evaluate(() => document.getElementById('sr-status').textContent), vide = () => p.evaluate(() => { document.getElementById('sr-status').textContent = ''; });
    const ready = () => p.waitForFunction(() => document.querySelector('#carte-items [data-pick]') && !/chargement/.test(document.getElementById('carte-legend').textContent) && document.querySelector('.carte-pin'), null, { timeout: 60000 });
    const settle = async (t) => { await p.waitForTimeout(t || 900); };
    await p.goto(base + '/#/carte'); await ready(); await settle();
    // a type of formation, ticked with the space bar
    await p.evaluate(() => { const d = document.querySelector('#cfilters [data-dip]').closest('details.dd'); d.open = true; });
    await settle(200); await p.locator('#cfilters [data-dip]').nth(1).focus(); const dip = (await foc()).dip; await vide(); await p.keyboard.press('Space'); await settle(1800);
    let f = await foc(); r.type = [f.t, f.dip === dip, /^Résultats : [\d\s\u202f\u00a0]+ formations? /.test(await dit())];
    // another filter
    await p.evaluate(() => { const d = document.querySelector('#cfilters [data-g=statut]').closest('details.dd'); d.open = true; });
    await settle(200); await p.locator('#cfilters [data-g=statut]').first().focus(); await vide(); await p.keyboard.press('Space'); await settle();
    f = await foc(); r.filtre = [f.t, f.g, /^Résultats : /.test(await dit())]; await p.keyboard.press('Space'); await settle();
    // an order
    await vide(); await p.selectOption('#cs-tri', 'nom'); await settle(); r.ordre = /^Résultats : /.test(await dit());
    // the next page
    await vide(); await p.locator('[data-cpage="1"]').last().focus(); await p.keyboard.press('Enter'); await settle(1500);
    f = await foc(); r.page = [f.id, f.vu, /^Page 2 : formations 41 à \d+ sur /.test(await dit()),
      await p.waitForFunction(() => document.querySelectorAll('#carte-items [data-pick]').length > 0 && !/chargement/i.test(document.getElementById('carte-items').textContent), null, { timeout: 30000 }).then(() => true).catch(() => false)];
    await settle(1500);
    // a vœu, a comparator tap: the same markers on the map, the button changed, the focus kept
    const tap = async (k) => { await p.evaluate(() => { window.__pin = document.querySelector('.carte-pin'); }); const el = p.locator(`#carte-items [${k}]`).first(), v = await el.getAttribute(k), avant = await el.textContent();
      await el.focus(); await p.keyboard.press('Enter'); await settle(); return p.evaluate(([k, v, avant]) => { const x = document.querySelector(`#carte-items [${k}="${v}"]`); return [window.__pin.isConnected, x.textContent !== avant, document.activeElement === x]; }, [k, v, avant]); };
    r.voeu = await tap('data-voeu'); r.compare = await tap('data-cmp');
    // a search: the focus goes to the count
    await p.fill('#cs-q', 'droit'); await p.focus('#cs-q'); await p.keyboard.press('Enter'); await settle(2500); f = await foc(); r.cherche = [f.id, f.vu, /^Résultats : /.test(await dit())];
    // Mes vœux: « Retirer » leaves the focus on the screen
    await p.goto(base + '/#/voeux'); await p.waitForSelector('[data-vxdel]', { timeout: 60000 }); await settle(1200);
    const n = await p.locator('[data-vxdel]:visible').count(); await p.locator('[data-vxdel]:visible').nth(Math.min(4, n - 1)).focus(); await p.keyboard.press('Enter'); await settle(2500); f = await foc(); r.retirer = [f.t !== 'BODY', f.vu];
    // a formation page: no heading carries a whole method in its name
    await p.goto(base + '/#/f/8192'); await p.waitForSelector('#view h1', { timeout: 60000 }); await settle(1500);
    r.titres = await p.evaluate(() => { const nom = (h) => [...h.childNodes].map((x) => x.nodeType === 3 ? x.textContent : x.getAttribute && x.getAttribute('aria-label') || x.textContent).join(' '); return Math.max(...[...document.querySelectorAll('#view h1,#view h2,#view h3')].map((h) => nom(h).trim().length)) < 200; });
    // the zones that arrive after the student opened a menu draw the panel again: the box, then the menu's title, keep the keyboard
    r.tard = []; await p.evaluate(() => ['carteSel', 'carteFiltres2'].forEach((k) => localStorage.removeItem(k)));   // the filters the steps above kept match no formation
    for (const q of ['#cfilters [data-dip]', '#cfilters [data-dd=dips] > summary']) {
      const p2 = await ctx.newPage(); let lache; const attente = new Promise((f) => { lache = f; });
      await p2.route(/api\/carte\/zones/, async (x) => { await attente; await x.continue(); });
      await p2.goto(base + '/#/carte'); await p2.waitForSelector('#carte-items [data-pick]', { timeout: 60000 }); await p2.waitForSelector('#cfilters [data-dip]', { state: 'attached' });
      await p2.evaluate((q) => { const e = document.querySelector(q); e.closest('details.dd').open = true; }, q); await p2.waitForTimeout(200);
      await p2.focus(q); await p2.evaluate((q) => { window.__e = document.querySelector(q); }, q); lache();
      await p2.waitForFunction(() => !window.__e.isConnected, null, { timeout: 30000 }).catch(() => {}); await p2.waitForTimeout(300);
      r.tard.push(await p2.evaluate((q) => !window.__e.isConnected && document.activeElement === document.querySelector(q), q)); await p2.close();
    }
    // the browser says « toggle » a little after a menu opens or is drawn: two redraws at once, then a redraw before the event
    { const p3 = await ctx.newPage(), S = '#cfilters [data-g=statut]'; await p3.goto(base + '/#/carte'); await p3.waitForSelector('#carte-items [data-pick]', { timeout: 60000 }); await p3.waitForSelector(S, { state: 'attached' }); await p3.waitForTimeout(1500);
      const etat = async () => { await p3.waitForTimeout(400); return p3.evaluate((S) => { const x = document.querySelector(S); return x.closest('details.dd').open && document.activeElement === x; }, S); };
      const menus = (v) => p3.evaluate(([S, v]) => { if (v) document.querySelector(S).closest('details.dd').open = true; else document.querySelectorAll('#cfilters details.dd').forEach((d) => { d.open = false; }); }, [S, v]);
      await menus(true); await p3.waitForTimeout(300); await p3.evaluate((S) => { document.querySelector(S).focus(); document.querySelector(S).click(); document.querySelector(S).click(); }, S); r.ouvert = [await etat()];
      await menus(false); await p3.waitForTimeout(300); await p3.evaluate((S) => { const x = document.querySelector(S); x.closest('details.dd').open = true; x.focus(); x.click(); }, S); r.ouvert.push(await etat());
      await p3.close(); }
    r.errs = errs; await ctx.close(); return r;
  };
  const names = Object.keys(apps);
  for (let i = 0; i < names.length; i += 3) await Promise.all(names.slice(i, i + 3).map(async (k) => { try { out[k] = await one(apps[k]); } catch (e) { out[k] = { fail: e.message.slice(0, 200) }; } }));
  process.stdout.write(JSON.stringify(out)); await b.close();
})().catch((e) => { console.error(e.message); process.exit(1); });
"""
WANT = {"type": ["INPUT", True, True], "filtre": ["INPUT", "statut", True], "ordre": True, "page": ["carte-count", True, True, True], "voeu": [True, True, True],
        "compare": [True, True, True], "cherche": ["carte-count", True, True], "retirer": [True, True], "titres": True, "tard": [True, True], "ouvert": [True, True], "errs": []}


def browse(c: Ctx, apps: dict) -> dict:
    """{name: what the page did} for each version of app.js (None = the served one), on one local server."""
    import tempfile
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "suptracker.api:app", "--port", str(port)], cwd=ROOT,
                           env={**os.environ, "SUPTRACKER_DB": str(c.db), "SUPTRACKER_ANALYTICS": "off"}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(240):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/readyz", timeout=2)
                break
            except OSError:
                time.sleep(0.5)
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "apps.json"
            f.write_text(json.dumps(apps))
            r = nodefile.run([NODE, "-e", BROWSER, f"http://127.0.0.1:{port}", str(f)], capture_output=True, text=True, timeout=400)
        if r.returncode:
            raise RuntimeError(r.stderr[-400:])
        return json.loads(r.stdout)
    finally:
        srv.terminate()
        srv.wait(timeout=20)


def ecarts(r: dict) -> dict:
    return {k: r.get(k, "absent") for k, v in WANT.items() if r.get(k, "absent") != v} if "fail" not in r else r


@check("CK3 browser: focus and announcement after a type, a filter, an order, a page and a search; a tap keeps the map; « Retirer »; short headings; 0 JS errors")
def ck3(c: Ctx):
    if not (c.browser and c.real and NODE):
        return True, "browser check skipped (--browser with the real warehouse)"
    bad = ecarts(browse(c, {"page": None})["page"])
    return not bad, bad or "8 gestures on the search page, one in Mes vœux, one formation page"


MUTANTS = [
    ("a vœu tap draws the map again", "bindVoeuButton(drawCards);", "bindVoeuButton(draw);", "CK1"),
    ("the new page keeps last page's figures", "drawCards(); figuresPage();", "drawCards();", "CK1"),
    ("a filter is silent", "function save(repanel = true) { carteUI.dit = true;", "function save(repanel = true) {", "CK1"),
    ("a late answer says the count again", "    carteUI.dit = false;\n", "", "CK1"),
    ("the whole method back in the heading", 'aria-label="i : explication" aria-description="Méthodologie : ${esc(t)}"', 'aria-label="i : Méthodologie : ${esc(t)}"', "CK2"),
]
WEB = [
    ("a menu already replaced closes the one that replaced it", "      if (!d.isConnected) return; ", "      "),
    ("a redraw closes the menu whose event has not come yet", 'if (bar.querySelector("details.dd")) {', "if (false) {"),
    ("the type just ticked loses the keyboard", 'carteUI.focus = `[data-dip="${CSS.escape(el.dataset.dip)}"]`;', "carteUI.focus = null;"),
    ("the next page throws the keyboard to the top", "if (top) { focusLa(top);", "if (top) {"),
    ("a search leaves the focus half a screen above", "if (el) focusLa(el);", ""),
    ("« Retirer » leaves the focus above the screen", 'if (bouge && geste === gardeFocus.geste && (hors || coupe)) to.scrollIntoView({ block: !hors ? "nearest" : gardeFocus.clavier && r.height > window.innerHeight ? "start" : "center" });', ""),
    ("a comparator tap draws the map again", "basketAction(b.dataset.cmp, drawCards", "basketAction(b.dataset.cmp, draw"),
    ("the late zones throw the keyboard to the top", "    if (on && !carteUI.focus) carteUI.focus = [", "    if (false) carteUI.focus = ["),
    ("a type of formation is silent", "const reselect = () => { carteUI.dit = true;", "const reselect = () => {"),
]


@check("CK4 mutation test: every seeded bug is caught")
def ck4(c: Ctx):
    src, missed, n = c.js, [], len(MUTANTS)
    for lab, a, b, target in MUTANTS:
        if src.count(a) != 1:
            missed.append(f"{lab}: anchor found {src.count(a)} times")
            continue
        c.js = src.replace(a, b)
        try:
            if next(f for f in CHECKS if f.check_name.startswith(target))(c)[0]:
                missed.append(lab)
        finally:
            c.js = src
    if c.browser and c.real and NODE:
        n += len(WEB)
        missed += [f"{lab}: anchor found {src.count(a)} times" for lab, a, _ in WEB if src.count(a) != 1]
        # the page itself among them: a gesture that fails on the page proves nothing about a seeded bug
        res = browse(c, {"page": None, **{lab: src.replace(a, b) for lab, a, b in WEB if src.count(a) == 1}})
        page = res.pop("page")
        missed += [f"the page itself: {ecarts(page)}"] if ecarts(page) else []
        missed += [f"{lab} {r.get('fail', '')}" for lab, r in res.items() if "fail" in r or not ecarts(r)]
    return not missed, missed or f"{n} seeded bugs caught"


def run(db: Path | None = None, real: bool = False, browser: bool = False, checks: set | None = None) -> list[dict]:
    c, out = Ctx(db, real, browser), []
    for fn in CHECKS:
        if checks and fn.check_name.split()[0] not in checks:
            continue
        try:
            ok, detail = fn(c)
        except Exception as exc:  # noqa: BLE001
            ok, detail = False, f"{type(exc).__name__}: {exc}"
        out.append({"check": fn.check_name, "ok": bool(ok), "detail": detail})
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(ROOT / "data" / "suptracker.duckdb"))
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--browser", action="store_true")
    a = ap.parse_args()
    res = run(Path(a.db), a.real, a.browser)
    for r in res:
        print(("PASS " if r["ok"] else "FAIL ") + r["check"] + "\n       " + str(r["detail"]))
    print(f"\n{sum(r['ok'] for r in res)}/{len(res)} checks passed")
    sys.exit(0 if all(r["ok"] for r in res) else 1)


if __name__ == "__main__":
    main()
