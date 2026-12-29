"""Red team of sprint 9.1 (January 2027): a shorter formation page. « Y entrer » opens on what decides, the rest is one tap away, and
nothing the page published has left it.

    python scripts/redteam_fiche_courte.py [--checks FC1,FC2,...]

  FC1 wiring: the tab's order, every former card written once in the page, folded under its own title, opened for paper and by a link
  FC2 browser, real warehouse (a licence, a BTS, a BUT, a CPGE, an apprenticeship, a private school; no profile, a bac général, a student
      outside terminale): every figure of the API's answer (official rate, admits, places, quotas, last rank, open days) is still in the
      tab; no card stands in view beyond those that decide; at most 5.5 phone screens (6.5 outside terminale); no sideways scroll, no JS error
  FC3 browser: a tap on the rate's tile opens « Tous les taux d'accès », the open day's line opens its fold; print opens every fold and
      closes them afterwards; the plans B are one tap away on a phone, in view on a wide screen; the zone's pill shows once
  FC4 words: vouvoiement, no promise, sentences of at most 30 words, stored strings escaped
  FC5 mutation test: each seeded bug is caught by the check it targets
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
import nodefile  # noqa: E402

APP, CSS, DB = ROOT / "suptracker" / "static" / "app.js", ROOT / "suptracker" / "static" / "style.css", ROOT / "data" / "suptracker.duckdb"
CHECKS: list = []
# phone screens of 780 px at 360 px wide, the page's own content (#view, without the site's header and footer: 1 screen more) as it opens.
# Measured before: 7 to 11. Measured now: 4.2 to 5.1; outside terminale the student's own estimate stays open: 5.8 to 6.1 (8.9 to 9.3 before)
ECRANS = {"sans": 5.5, "bg": 5.5, "reo": 6.5}
CODES = ("24114", "35740", "6668", "4825", "17433", "36211")      # licence, BTS, BUT, CPGE, apprenticeship, private school: measured before the change
PROFILS = {"sans": None, "bg": {"statut": "terminale", "serie": "bg", "spe1": "PC", "spe2": "SVT", "mention": "b", "academie": "Poitiers"},
           "reo": {"statut": "reorientation", "academie": "Lyon"}}
PLIS = ["${appelCard(d.appel)}", "${jpoCard(d.jpo)}", "${decouvrirCard(d.immersion, d.handicap)}", "${offerCard(r, d.apprentissage)}"]

PROG = r"""
const { chromium } = require("playwright"); const { base, js, css, codes, profils, gestes } = JSON.parse(require("fs").readFileSync(0, "utf8"));
(async () => { const b = await chromium.launch(), out = { pages: [], errs: [] };
  const ouvre = async (cod, pr, larg) => {
    const c = await b.newContext({ viewport: { width: larg, height: 780 }, isMobile: larg < 700, hasTouch: larg < 700, serviceWorkers: "block" }), p = await c.newPage();
    p.on("pageerror", (e) => out.errs.push(e.message)); await p.route((u) => !u.href.startsWith(base), (r) => r.abort());
    if (js) await p.route(/\/static\/app\.js/, (r) => r.fulfill({ contentType: "text/javascript; charset=utf-8", body: js }));
    if (css) await p.route(/\/static\/style\.css/, (r) => r.fulfill({ contentType: "text/css; charset=utf-8", body: css }));
    await p.goto(base + "/"); await p.evaluate((x) => { localStorage.clear(); if (x) localStorage.setItem("profile", JSON.stringify(x)); }, profils[pr]);
    await p.goto("about:blank"); await p.goto(base + "/#/f/" + cod); await p.waitForSelector("#panel-fiche-admission", { state: "attached" });
    await p.waitForFunction(() => { const x = document.getElementById("planb"); return x && x.textContent.trim() && !/chargement/i.test(x.textContent.slice(0, 60)); }, null, { timeout: 20000 }).catch(() => {});
    await p.waitForTimeout(400); return [c, p]; };
  for (const cod of codes) for (const pr of Object.keys(profils)) { const [c, p] = await ouvre(cod, pr, 360);
    out.pages.push(await p.evaluate(async ([cod, pr]) => { const d = await (await fetch("/api/formation/" + cod)).json(), P = document.getElementById("panel-fiche-admission");
      const vus = [...P.querySelectorAll(".card")].filter((x) => !x.closest("details") && !x.parentElement.closest(".card")).map((x) => (x.querySelector("h2") || x).textContent.trim().slice(0, 60));
      return { cod, pr, d: { r: d.record, quotas: d.quotas, appel: d.appel, jpo: d.jpo }, texte: P.textContent.replace(/[\s\u00a0\u202f]+/g, " "), vus, titres: [...P.querySelectorAll("details.pli > summary strong")].map((x) => x.textContent),
        ouverts: P.querySelectorAll("details.pli[open]").length, premier: (P.querySelector(":scope > :not(.warn)") || {}).id, ecrans: document.getElementById("view").getBoundingClientRect().height / 780, large: document.documentElement.scrollWidth }; }, [cod, pr]));
    await c.close(); }
  if (gestes) { const [c, p] = await ouvre(codes[0], "bg", 360), g = out.gestes = {};
    const tape = async (s) => { const x = p.locator(s).first(); if (!await x.count()) return null; await x.click(); await p.waitForTimeout(250); return true; };
    g.pastilles = await p.evaluate(() => [...document.querySelectorAll("#sum-zone .sum-value, #sum-zone-mini")].filter((x) => x.getClientRects().length && x.textContent.trim()).length);
    await tape('.sum-acces [data-goto="admission"]'); g.taux = await p.evaluate(() => { const x = document.getElementById("taux-tous"); return !!x && x.open; });
    await tape("#en-bref .sum-jpo button"); g.jpo = await p.evaluate(() => { const x = document.getElementById("jpo"); return !!x && !x.closest("details:not([open])"); });
    await p.evaluate(() => document.querySelectorAll("details.pli").forEach((x) => { x.open = false; }));
    g.papier = await p.evaluate(() => { window.dispatchEvent(new Event("beforeprint")); const n = document.querySelectorAll("details.pli:not([open])").length; window.dispatchEvent(new Event("afterprint")); return [n, document.querySelectorAll("details.pli[open]").length]; });
    g.pb = await p.evaluate(() => { const x = document.querySelector("#planb .pb-more"); return [!!x && !x.open, x ? x.querySelectorAll("tr").length : 0]; });
    g.petits = await p.evaluate(() => [...document.querySelectorAll("#en-bref button, details.pli > summary, .pb-more > summary")].filter((x) => x.getClientRects().length && Math.max(x.getBoundingClientRect().height, parseFloat(getComputedStyle(x, "::before").height) || 0) < 43.5).map((x) => x.textContent.trim().slice(0, 40)));
    await c.close(); const [c2, p2] = await ouvre(codes[0], "bg", 1280);
    g.pbLarge = await p2.evaluate(() => [document.querySelectorAll("#planb .pb-more").length, document.querySelectorAll("#planb table tr").length]); await c2.close(); }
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
    def __init__(self, browser: bool = True):
        self.js, self.css = APP.read_text(encoding="utf-8"), CSS.read_text(encoding="utf-8")
        self.base = self.srv = None
        self.mutant, self.browser = False, browser

    def pret(self) -> bool:
        return self.browser and DB.exists() and bool(shutil.which("node")) and nodefile.run(["node", "-e", "require('playwright')"], capture_output=True).returncode == 0

    def serveur(self) -> str:
        if not self.base:
            with socket.socket() as s:
                s.bind(("127.0.0.1", 0))
                port = s.getsockname()[1]
            self.srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "suptracker.api:app", "--port", str(port), "--log-level", "warning"], cwd=str(ROOT))
            self.base = f"http://127.0.0.1:{port}"
            for _ in range(90):
                try:
                    urllib.request.urlopen(self.base + "/readyz", timeout=2)
                    break
                except OSError:
                    time.sleep(0.5)
        return self.base

    def codes(self) -> list[str]:
        import duckdb
        con = duckdb.connect(str(DB), read_only=True)
        try:
            last = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
            return [c for c in CODES if con.execute("SELECT 1 FROM core.formation_year WHERE session = ? AND cod_aff_form = ?", [last, c]).fetchone()]
        finally:
            con.close()

    def navigue(self, gestes: bool) -> dict:
        codes = self.codes()[:1] if gestes or self.mutant else self.codes()
        data = {"base": self.serveur(), "js": self.js if self.mutant else None, "css": self.css if self.mutant else None, "codes": codes,
                "profils": PROFILS if not self.mutant and not gestes else {"bg": PROFILS["bg"]}, "gestes": gestes}
        r = nodefile.run(["node", "-e", PROG], input=json.dumps(data), capture_output=True, text=True, timeout=400)
        if r.returncode:
            raise RuntimeError(r.stderr[-400:])
        return json.loads(r.stdout)

    def ferme(self):
        if self.srv:
            self.srv.terminate()
            self.srv.wait(10)


def fr(x, dec: int = 0) -> str:
    s = f"{x:,.{dec}f}".replace(",", " ").replace(".", ",")
    return s[:-2] if s.endswith(",0") else s


def onglet(js: str) -> str:
    vf = js[js.index("async function viewFormation("):js.index("// ---- Plan B: same programme elsewhere")]
    return vf[vf.index('["admission", "Y entrer", `'):vf.index('["jury", "Ce que regarde le jury"')]


@check("FC1 wiring: what decides first, every former card once and folded, opened for paper and by a link")
def fc1(c: Ctx):
    y, bad = onglet(c.js), []
    ordre = ['${reoFirst ? "" : enBrefCard(r, d, ANS)}', "${ifsiTestCard(d.aides)}", "${reoFirst ? reoCard(", '${reoFirst ? enBrefCard(r, d, ANS) : ""}', '${plPlie ? "" : places}', '<div id="planb"></div>', "${doubletteCard(",
             "Chiffres officiels du ministère", "${plie26(", '${plPlie ? pli(places, '] + PLIS + ["Plus de chiffres sur l'admission"]
    pos = [y.find(x) for x in ordre]
    if -1 in pos or pos != sorted(pos) or any(y.count(x) != 1 for x in ordre):
        bad.append(("order or number", [x for x, p in zip(ordre, pos) if p < 0 or y.count(x) != 1]))
    bad += [("not folded", x) for x in PLIS if f"${{pli(`{x}`" not in y]
    if 'profileLead(pr26) ? "" : `<p class="tab-answer">${ANS.admission}</p>`' not in y:
        bad.append("the tab's sentence is lost when the page has no figure for the profile")
    for x in ('addEventListener("beforeprint"', 'addEventListener("afterprint"', 'x.parentElement.closest("details")) x.open = true;', 'b.dataset.gotoCard = "taux-tous"',
              "${quotasCard(d.quotas) || placesPrioFiche(r)}"):
        if x not in c.js:
            bad.append(("gone", x))
    return not bad, f"{len(ordre)} blocks in order; {bad[:4]}"


def figures(o: dict) -> list[str]:
    r, d = o["d"]["r"], o["d"]
    out = [fr(r["acc_tot"]) if r.get("acc_tot") is not None else "", fr(r["capa_fin"]) if r.get("capa_fin") is not None else ""]
    out.append(fr(r["taux_acces_ens"], 1) if r.get("taux_acces_ens") is not None else "")
    out += [fr(q["taux"], 1) for q in (d.get("quotas") or {}).get("lignes") or [] if q.get("taux") is not None]
    if d.get("appel"):
        out += [fr(g["rang"]) for g in d["appel"][-1].get("groupes", []) if g.get("rang")]
    out += [str(int(e["date"][8:])) + " " for e in (d.get("jpo") or {}).get("dates") or [] if e.get("date")]
    return [x for x in out if x]


@check("FC2 browser: every published figure still in the tab, only what decides in view, 5.5 phone screens at most (6.5 outside terminale)")
def fc2(c: Ctx):
    if not c.pret():
        return True, "skipped: no warehouse or no browser"
    v, bad = c.navigue(False), []
    n = 0
    for o in v["pages"]:
        ou, f = f"{o['cod']} {o['pr']}", figures(o)
        n += len(f)
        manque = [x for x in f if not re.search(rf"(?<![\d,]){re.escape(x)}(?!\d)", o["texte"])]
        if manque:
            bad.append((ou, "figures lost", manque[:4]))
        # owner, 2026-11-26: outside terminale the tab opens on the student's own estimate
        if o["premier"] != ("reo-card" if o["pr"] == "reo" else "en-bref"):
            bad.append((ou, "opens on", o["premier"]))
        # in view: the card of the dates, the student's own estimate outside terminale, IFSI, the places kept for their bac, Plan B, the profile's invitation
        if len(o["vus"]) > 4 or any("Chiffres officiels" in x or "Selon votre bac" in x for x in o["vus"]):
            bad.append((ou, "in view", o["vus"]))
        if o["ouverts"] or "Tous les taux d'accès" not in o["titres"]:
            bad.append((ou, "folds", o["ouverts"], o["titres"]))
        if o["ecrans"] > ECRANS[o["pr"]] or o["large"] > 361:
            bad.append((ou, "size", round(o["ecrans"], 1), o["large"]))
    if v["errs"]:
        bad.append(("JS errors", v["errs"][:2]))
    e = [round(o["ecrans"], 1) for o in v["pages"]]
    return not bad and len(e) >= 12, f"{len(e)} pages, {n} figures, {min(e)} to {max(e)} screens; {bad[:4]}"


@check("FC3 browser: links open the folds, paper too, plans B one tap away on a phone only, one zone pill, 44 px")
def fc3(c: Ctx):
    if not c.pret():
        return True, "skipped: no warehouse or no browser"
    v = c.navigue(True)
    g = v["gestes"]
    ok = (g["taux"] and g["jpo"] and g["papier"] == [0, 0] and g["pb"][0] and g["pb"][1] >= 2 and g["pbLarge"][0] == 0 and g["pbLarge"][1] == g["pb"][1] and g["pastilles"] == 1
          and not g["petits"] and not v["errs"])
    return bool(ok), f"{g} {v['errs'][:2]}"


@check("FC4 words: vouvoiement, no promise, sentences of at most 30 words, stored strings escaped")
def fc4(c: Ctx):
    y = onglet(c.js)
    a = c.js.index("function enBrefCard(")
    mots = c.js[a:c.js.index("\n}\n", a)] + y[:y.index("Plus de chiffres sur l'admission")]
    textes = re.sub(r"\$\{[^{}`]*\}", " ", mots)
    bad = [m for m in re.findall(r"\b(?:tu|ton|ta|tes|probabilité|garanti\w*|vos chances)\b", textes)]
    long = [s for s in re.findall(r">([^<>`{}]+)<", textes) if len(s.split()) > 30]
    if "${esc(r.session)} et ${esc((c26 || {}).session || f26.annee)}" not in y or "offerList(r).map(([, t]) => esc(t.toLowerCase()))" not in y:
        bad.append("a stored string unescaped in a fold's title")
    doc = ("## The formation page opens on what decides (sprint 9.1" in (ROOT / "README.md").read_text(encoding="utf-8")) and (ROOT / "tests" / "test_fiche_courte.py").exists()
    return not bad and not long and doc, f"{bad[:3]} {long[:2]} documented {doc}"


def mutants(js: str, css: str):
    def m(old, new, txt=js):
        assert txt.count(old) == 1, f"seeded bug not found once: {old[:70]!r} ({txt.count(old)})"
        return txt.replace(old, new)
    yield "FC1", "the call's card dropped", {"js": m("${pli(`${appelCard(d.appel)}`", "${pli(``")}
    yield "FC1", "the open days unfolded", {"js": m("${pli(`${jpoCard(d.jpo)}`, ", "${jpoCard(d.jpo)}${pli(``, ")}
    yield "FC1", "the priority places dropped", {"js": m("${quotasCard(d.quotas) || placesPrioFiche(r)}", "${quotasCard(d.quotas)}")}
    yield "FC1", "the tab's sentence dropped", {"js": m('${profileLead(pr26) ? "" : `<p class="tab-answer">${ANS.admission}</p>`}', "")}
    yield "FC4", "a fold's title unescaped", {"js": m("offerList(r).map(([, t]) => esc(t.toLowerCase()))", "offerList(r).map(([, t]) => t.toLowerCase())")}
    yield "FC4", "a promise", {"js": m("<h2>Dates, coût, dossier</h2>", "<h2>Dates, coût, vos chances</h2>")}
    yield "FC2", "the quotas never drawn", {"js": m('${plPlie ? pli(places, ', '${false ? pli(places, ')}
    yield "FC2", "every fold open", {"js": m('<details class="more-card pli"${id', '<details open class="more-card pli"${id')}
    yield "FC2", "the official card dropped", {"js": m("r)}`)}`, \"Tous les taux d'accès\"", "r)}`)}`.replace(/<div class=\"card\"><h2>Chiffres officiels[^]*$/, \"\"), \"Tous les taux d'accès\"")}
    yield "FC3", "a link leaves the fold closed", {"js": m('x = x.parentElement.closest("details")) x.open = true;', 'x = x.parentElement.closest("details")) ;')}
    yield "FC3", "paper leaves the folds closed", {"js": m('window.addEventListener("beforeprint", () => document.querySelectorAll("details.pli:not([open])")', 'window.addEventListener("beforeprintx", () => document.querySelectorAll("details.pli:not([open])")')}
    yield "FC3", "plans B folded on a wide screen", {"js": m("if (narrow() && !opts.inline) body =", "if (!opts.inline) body =")}
    yield "FC3", "the pill shown twice", {"css": m("#sum-zone .sum-value { display: none; }   /* the pill", "#sum-zone .sum-value { }   /* the pill", css)}


@check("FC5 mutation test, in the browser: every seeded bug is caught by the check it targets")
def fc5(c: Ctx):
    by, js, css, missed, n = {f.__name__.upper(): f for f in CHECKS}, c.js, c.css, [], 0
    try:
        for cible, nom, d in mutants(js, css):
            if cible in ("FC2", "FC3") and not c.pret():
                continue
            n, c.js, c.css, c.mutant = n + 1, d.get("js", js), d.get("css", css), True
            try:
                ok = by[cible](c)[0]
            except Exception as e:  # noqa: BLE001  (a page that never opens proves nothing: it is reported, not counted as caught)
                missed.append(f"{cible} {nom}: crashed {type(e).__name__}")
                continue
            if ok:
                missed.append(f"{cible} {nom}")
    finally:
        c.js, c.css, c.mutant = js, css, False
    return not missed, f"{n - len(missed)}/{n} mutants caught; missed {missed}" + ("" if c.pret() else "; the others skipped: no warehouse or no browser")


def run(checks: set | None = None, browser: bool = True) -> list[dict]:
    c, out = Ctx(browser), []
    try:
        for fn in CHECKS:
            if checks and fn.__name__.upper() not in checks:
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
