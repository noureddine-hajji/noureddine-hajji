"""Red team of sprint 2, PR 2.1 (owner, 2026-12-27): « Retour » shows the page of its address, and « Mon profil » leads back to the
formation the student was reading.

    python scripts/redteam_retour.py [--checks RB1,RB2,...]

  RB1 browser, real warehouse: from six pages with their own address (/formation/<code>, /metier/<id>, /kit, /observatoire, /diplomes,
      /calendrier), a link inside the app, then « Retour » shows the first page again, « Suivant » the second one; each step draws once
  RB2 browser: « Mon profil » opened from a formation offers the way back to THAT formation once the profile is saved; the page it
      opens reads the profile; opened from anywhere else, or after another page, nothing is offered; erasing the profile forgets it
  RB3 browser: nothing new is stored (local or session storage) and no request carries the formation left behind
  RB4 wiring: one popstate listener, no second drawing on hashchange, the code escaped, vouvoiement, README, test, journal
  RB6 the two events fired by one traversal draw once; a later tap to the same address still draws
  RB5 mutation test: seeded bugs, served to the browser in memory, are each caught by the check they target
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import memoire  # noqa: E402
import nodefile  # noqa: E402

APP = ROOT / "suptracker" / "static" / "app.js"
DB = ROOT / "data" / "suptracker.duckdb"
CHECKS = []

PROG = r"""
const { chromium } = require("playwright");
const IN = JSON.parse(require("fs").readFileSync(0, "utf8"));
(async () => {
  const b = await chromium.launch(), out = { retours: [], errors: [] };
  const page = async () => {
    const c = await b.newContext({ viewport: { width: 390, height: 844 }, serviceWorkers: "block" });
    const p = await c.newPage(); p.setDefaultTimeout(15000);
    p.on("pageerror", (e) => out.errors.push(String(e.message).slice(0, 160)));
    await p.route((u) => !u.href.startsWith(IN.base), (r) => r.abort());
    if (IN.js) await p.route(/\/static\/app\.js/, (r) => r.fulfill({ contentType: "text/javascript; charset=utf-8", body: IN.js }));
    return p;
  };
  const h1 = (p) => p.evaluate(() => (document.querySelector("#view h1") || {}).textContent || "");
  // a page shows a waiting title while it loads: the title is read once it has stopped changing (or is the one expected)
  const attend = async (p, avant, voulu) => { try { await p.waitForFunction(([x, y]) => { const h = document.querySelector("#view h1"), t = h ? h.textContent : ""; if (y !== null) return t === y; if (t !== window.__t) { window.__t = t; window.__d = Date.now(); } return t.trim() && t !== x && !/^(Fiche formation|Chargement)/.test(t) && Date.now() - window.__d > 400; }, [avant, voulu === undefined ? null : voulu], { timeout: IN.wait }); } catch (_) { /* told by the comparison */ } };
  const lien = (p, href) => p.evaluate((h) => { const a = document.createElement("a"); a.href = h; document.body.appendChild(a); a.click(); a.remove(); }, href);
  if (IN.quoi.includes("retours")) for (const [de, vers] of IN.trajets) {
    const p = await page(); let vues = 0;
    await p.goto(IN.base + de); await p.waitForFunction(() => typeof META !== "undefined" && META && document.querySelector("#view h1")); try { await p.waitForLoadState("networkidle", { timeout: 6000 }); } catch (_) { /* a slow page */ } await p.waitForTimeout(400);   // the server's title gives way to the page's own
    const un = await h1(p);
    await p.evaluate(() => { window.__n = 0; const r = window.trackView; window.trackView = (...a) => { window.__n++; return r(...a); }; });
    await lien(p, vers); await attend(p, un); const deux = await h1(p);
    await p.goBack(); await attend(p, deux, un); await p.waitForTimeout(150); const trois = await h1(p), adr = await p.evaluate(() => location.pathname + location.hash);
    await p.goForward(); await attend(p, trois, deux); await p.waitForTimeout(150); const quatre = await h1(p);
    out.retours.push({ de, un, deux, trois, quatre, adr, n: await p.evaluate(() => window.__n) });
    await p.context().close();
  }
  if (IN.quoi.includes("profil")) {
    const p = await page(), reqs = []; const f = IN.code;
    const bouton = () => p.evaluate(() => { const a = document.querySelector(".pf-retour"); return a ? [a.getAttribute("href"), a.textContent.trim(), Math.round(a.getBoundingClientRect().height)] : null; });
    const cles = () => p.evaluate(() => [Object.keys(localStorage), Object.keys(sessionStorage), JSON.stringify({ ...localStorage }) + JSON.stringify({ ...sessionStorage })]);
    const enregistrer = async () => { for (const [k, v] of [["spe1", "SVT"], ["spe2", "HGGSP"], ["mention", "b"]]) { await p.selectOption(`#pf [name="${k}"]`, v); await p.waitForTimeout(150); } await p.click(".pf-saved button.primary"); await p.waitForFunction(() => !!localStorage.getItem("profile")); await p.waitForTimeout(200); };
    await p.goto(IN.base + "/formation/" + f); await p.waitForSelector(".sum-profil");
    out.avant = await p.$eval(".sum-profil", (e) => e.textContent);
    p.on("request", (r) => reqs.push(r.url() + " " + (r.postData() || "")));
    await lien(p, "#/profil"); await p.waitForSelector("#pf"); out.sansProfil = await bouton();
    await enregistrer(); out.apres = await bouton(); out.cles = await cles(); out.reqs = reqs.filter((x) => x.includes(f));
    out.overflow = await p.evaluate(() => document.documentElement.scrollWidth - innerWidth);
    if (out.apres) { await p.click(".pf-retour"); try { await p.waitForSelector(".sum-profil"); await p.waitForTimeout(300); out.revenu = [await p.evaluate(() => location.hash), await p.$eval(".sum-profil", (e) => e.textContent)]; } catch (e) { out.revenu = null; } }
    await lien(p, "#/calendrier"); await p.waitForTimeout(400); await lien(p, "#/profil"); await p.waitForSelector("#pf"); out.ailleurs = await bouton();
    await lien(p, "#/f/" + f); await p.waitForSelector(".sum-profil"); await lien(p, "#/profil"); await p.waitForSelector("#pf-erase"); out.enPlace = await bouton();
    await p.click("#pf-erase"); await p.click("#pf-erase-yes"); await p.waitForTimeout(200); await enregistrer(); out.efface = await bouton();
    await p.evaluate(() => { location.hash = "#/f/999999999"; }); await p.waitForSelector("[data-introuvable]"); await lien(p, "#/profil"); await p.waitForSelector("#pf-erase"); out.absente = await bouton();
    await p.context().close();
  }
  await b.close(); process.stdout.write(JSON.stringify(out));
})().catch((e) => { console.error(e); process.exit(1); });
"""


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self):
        self.js, self.base, self.srv, self.mutant = APP.read_text(encoding="utf-8"), None, None, False

    def pret(self) -> bool:
        return DB.exists() and bool(shutil.which("node")) and nodefile.run(["node", "-e", "require('playwright')"], capture_output=True).returncode == 0

    def serveur(self) -> str:
        if self.base:
            return self.base
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        self.srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "suptracker.api:app", "--port", str(port), "--log-level", "warning"], cwd=str(ROOT))
        self.base = f"http://127.0.0.1:{port}"
        for _ in range(90):
            try:
                urllib.request.urlopen(self.base + "/readyz", timeout=2)
                return self.base
            except OSError:
                time.sleep(0.5)
        raise RuntimeError("the server did not start")

    def codes(self):
        import duckdb
        con = duckdb.connect(str(DB), read_only=True)
        last = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
        f = [r[0] for r in con.execute("SELECT cod_aff_form FROM core.formation_year WHERE session = ? AND taux_acces_ens > 0 AND voe_tot > 500 ORDER BY hash(cod_aff_form) LIMIT 2", [last]).fetchall()]
        con.close()
        return f

    def navigue(self, quoi: str) -> dict:
        f = self.codes()
        trajets = [[f"/formation/{f[0]}", "#/profil"], ["/metier/MET.1", "#/calendrier"], ["/kit", "#/voeux"], ["/observatoire", "#/profil"], ["/diplomes", f"#/f/{f[1]}"], ["/calendrier", "#/voeux"]]
        data = {"base": self.serveur(), "quoi": quoi, "trajets": trajets[:2] if self.mutant else trajets, "code": f[0], "wait": 2500 if self.mutant else 12000, "js": self.js if self.mutant else None}
        r = nodefile.run(["node", "-e", PROG], input=json.dumps(data), capture_output=True, text=True, timeout=240)
        if r.returncode:
            raise RuntimeError(r.stderr[-700:])
        return {**json.loads(r.stdout), "code": f[0]}

    def ferme(self):
        if self.srv:
            self.srv.terminate()
            self.srv.wait(10)


@check("RB1 « Retour » and « Suivant » from six pages with their own address: the page of the address, drawn once")
def rb1(c: Ctx):
    if not c.pret():
        return True, "skipped: no warehouse or no browser"
    o, bad = c.navigue("retours"), []
    for r in o["retours"]:
        if not r["un"] or r["deux"] == r["un"]:
            bad.append(f"{r['de']}: the journey did not start ({r['un'][:40]!r} / {r['deux'][:40]!r})")
        if r["trois"] != r["un"] or r["adr"] != r["de"]:
            bad.append(f"{r['de']}: « Retour » shows {r['trois'][:40]!r} at {r['adr']}, not {r['un'][:40]!r}")
        if r["quatre"] != r["deux"]:
            bad.append(f"{r['de']}: « Suivant » shows {r['quatre'][:40]!r}")
        if r["n"] != 3:
            bad.append(f"{r['de']}: {r['n']} drawings for 3 steps")
    return not bad and not o["errors"], f"{len(o['retours'])} journeys; errors {o['errors'][:2]}; problems {bad[:3]}"


@check("RB2 the profile opened from a formation leads back to it, read for the student; nothing offered from elsewhere or once erased")
def rb2(c: Ctx):
    if not c.pret():
        return True, "skipped: no warehouse or no browser"
    c.dernier = o = c.navigue("profil")
    bad, lien = [], f"#/f/{o['code']}"
    if o["sansProfil"]:
        bad.append("offered before the profile is saved")
    if not o["apres"] or o["apres"][0] != lien or "Revenir à la formation" not in o["apres"][1] or o["apres"][2] < 44:
        bad.append(f"after saving: {o['apres']}")
    if not o.get("revenu") or o["revenu"][0] != lien or o["revenu"][1] == o["avant"] or "créez votre profil" in o["revenu"][1]:
        bad.append(f"the formation is not read for the profile: {str(o.get('revenu'))[:160]}")
    if o["ailleurs"] or not o["enPlace"] or o["efface"]:
        bad.append(f"from elsewhere {o['ailleurs']}, with a profile {o['enPlace']}, after erasing {o['efface']}")
    if o["absente"]:
        bad.append(f"a formation that does not exist is offered: {o['absente']}")
    if o["overflow"] > 0 or o["errors"]:
        bad.append(f"overflow {o['overflow']}, errors {o['errors'][:2]}")
    return not bad, f"button {o['apres']}; problems {bad[:3]}"


@check("RB3 the formation left behind is neither stored nor sent")
def rb3(c: Ctx):
    if not c.pret():
        return True, "skipped: no warehouse or no browser"
    o = getattr(c, "dernier", None) or c.navigue("profil")
    vus = [r for r in o["reqs"] if "/api/e" not in r]                      # the page view of the formation itself, sent as before
    bad = ([f"stored in {o['cles'][:2]}"] if o["code"] in o["cles"][2] else []) + ([f"sent: {vus[0][:120]}"] if vus else [])
    return not bad, f"{len(o['cles'][0])} local keys, {len(o['cles'][1])} session keys; problems {bad}"


PAIRE = r"""
const vm = require("vm"), src = JSON.parse(require("fs").readFileSync(0, "utf8")), H = {}, T = []; let n = 0;
const location = { pathname: "/formation/1", href: "/formation/1" };
const ctx = { location, META: {}, route: () => { n++; vm.runInContext("routedPath = location.pathname", ctx); }, setTimeout: (f, ms) => T.push([f, ms]), window: { addEventListener: (e, f) => { H[e] = f; } } };
vm.createContext(ctx); vm.runInContext(src, ctx);
const va = (path, href) => { location.pathname = path; location.href = href; }, vu = () => { const x = n; n = 0; return x; }, out = {};
va("/", "/#/profil"); H.hashchange(); out.clic = vu();                                                     // « /#/… » opened by a link of the page
va("/formation/1", "/formation/1"); H.popstate(); H.hashchange(); out.paire = vu();                        // a browser may fire both
va("/", "/#/carte"); H.popstate(); out.suivant = vu();                                                     // Chromium: popstate alone
out.delais = T.map((t) => t[1]); T.splice(0).forEach(([f]) => f());
va("/", "/#/carte"); H.hashchange(); out.plusTard = vu();                                                  // a later tap to the same address
va("/", "/#/carte"); H.popstate(); out.ancre = vu();                                                       // popstate without a change of path
process.stdout.write(JSON.stringify(out));
"""


@check("RB6 one drawing when the browser fires both events, and a later tap to the same address still draws")
def rb6(c: Ctx):
    i = c.js.index("let routedPath = location.pathname")
    r = nodefile.run(["node", "-e", PAIRE], input=json.dumps(c.js[i:c.js.index("\n// audit 11, PR 10: entree.js hid", i)].replace("let routedPath", "var routedPath", 1)),
                     capture_output=True, text=True, timeout=30)
    if r.returncode:
        return False, r.stderr[-300:]
    o = json.loads(r.stdout)
    want = {"clic": 1, "paire": 1, "suivant": 1, "plusTard": 1, "ancre": 0}
    bad = [f"{k}: {o[k]} drawings, not {v}" for k, v in want.items() if o[k] != v]
    if any(not 50 <= d <= 400 for d in o["delais"]):
        bad.append(f"the marker's life {o['delais']}")
    return not bad, f"problems {bad}"


@check("RB4 wiring, wording, README, test, journal")
def rb4(c: Ctx):
    js, bad = c.js, []
    if js.count('addEventListener("popstate"') != 1 or js.count('addEventListener("hashchange"') != 1:
        bad.append("listeners")
    if 'href="#/f/${esc(pfOrigine)}">Revenir à la formation que vous regardiez</a>' not in js or r'/^\d{1,9}$/.test(routedF || "")' not in js:
        bad.append("the code is not checked and escaped")
    if re.search(r"(?:store|sessionStorage|localStorage)\.set(?:Item)?\([^)]*pfOrigine", js):
        bad.append("the origin is stored")
    if "redteam_retour.py" not in (ROOT / "README.md").read_text(encoding="utf-8") or not (ROOT / "tests" / "test_retour.py").exists() or "« Retour »" not in memoire.texte():
        bad.append("README, test or journal")
    return not bad, f"problems {bad}"


def mutants(js):
    def m(a, b):
        assert js.count(a) == 1, (a, js.count(a))
        return js.replace(a, b)
    yield "RB1", "no popstate", m('window.addEventListener("popstate"', 'window.addEventListener("popstate-off"')
    yield "RB1", "drawn at every popstate", m("if (location.pathname !== routedPath && META)", "if (META)")
    yield "RB2", "the origin never kept", m('(/^\\d{1,9}$/.test(routedF || "") && $view.dataset.rendered !== "introuvable" ? routedF : pfOrigine)', "null")
    yield "RB2", "offered from anywhere", m(": pfOrigine) : null;\n  routedF", ": pfOrigine) : pfOrigine;\n  routedF")
    yield "RB2", "kept once erased", m("justSaved = false; pfOrigine = null; store", "justSaved = false; store")
    yield "RB2", "a page that does not exist offered", m(' && $view.dataset.rendered !== "introuvable"', "")
    yield "RB6", "drawn twice", m("if (!seen) route();", "route();")
    yield "RB6", "a later tap swallowed", m("setTimeout(() => { if (popHref === h) popHref = null; }, 300); ", "")
    yield "RB3", "stored", m('  routedF = a === "f" ? b : null;\n', '  routedF = a === "f" ? b : null;\n  if (pfOrigine) sessionStorage.setItem("pfOrigine", pfOrigine);\n')
    yield "RB4", "unescaped", m('href="#/f/${esc(pfOrigine)}"', 'href="#/f/${pfOrigine}"')


@check("RB5 mutation test: every seeded bug is caught by the check it targets")
def rb5(c: Ctx):
    if not c.pret():
        return True, "skipped: no warehouse or no browser"
    by, missed, n, propre = {f.__name__.upper(): f for f in CHECKS}, [], 0, c.js
    try:
        for cible, nom, js in mutants(propre):
            n, c.js, c.mutant, c.dernier = n + 1, js, True, None
            try:
                ok = by[cible](c)[0]
            except Exception:  # noqa: BLE001
                ok = False
            if ok:
                missed.append(f"{cible} {nom}")
    finally:
        c.js, c.mutant, c.dernier = propre, False, None
    return not missed, f"{n - len(missed)}/{n} mutants caught; missed {missed}"


def run(only=None) -> list[dict]:
    c, out = Ctx(), []
    try:
        for fn in CHECKS:
            if only and fn.__name__.upper() not in only:
                continue
            t = time.time()
            try:
                ok, detail = fn(c)
            except Exception as e:  # noqa: BLE001
                ok, detail = False, f"error {type(e).__name__}: {str(e)[:500]}"
            out.append({"ok": bool(ok), "check": fn.check_name, "detail": f"{detail} ({time.time() - t:.1f} s)"})
    finally:
        c.ferme()
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--checks", default="")
    a = ap.parse_args()
    res = run({x.strip().upper() for x in a.checks.split(",") if x.strip()})
    for r in res:
        print("PASS" if r["ok"] else "FAIL", r["check"], "—", r["detail"])
    sys.exit(0 if all(r["ok"] for r in res) else 1)
