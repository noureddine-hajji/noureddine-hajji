"""Red team of sprint 9.1 (January 2027): a shorter formation page. « Y entrer » opens on what decides, the rest is one tap away, and
nothing the page published has left it.

    python scripts/redteam_fiche_courte.py [--checks FC1,FC2,...] [--real [N]]

  FC1 wiring: the tab's order, every former card written once in the page, folded under its own title, opened for paper and by a link
  FC2 browser, real warehouse (a licence, a BTS, a BUT, a CPGE, an apprenticeship, a private school; no profile, a bac général, a student
      outside terminale): every figure of the API's answer (official rate, admits, places, quotas, last rank, open days) is still in the
      tab; no card stands in view beyond those that decide; at most 5.5 phone screens (6.5 outside terminale); no sideways scroll, no JS error
  FC3 browser: a tap on the rate's tile opens « Tous les taux d'accès », the open day's line opens its fold; print opens every fold and
      closes them afterwards; the plans B are one tap away on a phone, in view on a wide screen; the zone's pill shows once
  FC4 words: vouvoiement, no promise, sentences of at most 30 words, stored strings escaped
  FC5 mutation test: each seeded bug is caught by the check it targets
  FC6 node, the critic's points on made-up and hostile input: no word of the first card points at something that is not there; an online
      event is said online, the next date on site first, hours, how many others; the published rates of the three bacs with source and
      year, never an estimate; the caution beside a report's rate not cross-checked yet; a cap on other sectors in the fold's title
  FC7 browser, the same points on real pages, re-derived here from the API's answers; the first plan B in view for an « ambitieux » only;
      no figure cut from its unit; a tile lands on the card that holds its figure; the title names the blocks of the card. `--real 80` reads 80
      formations drawn at random, each with one of the five profiles in turn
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
# An IFSI keeps its official cards open (the compulsory test, and without a profile the route for working people): 6.4
ECRANS = {"sans": 5.5, "bg": 5.5, "stmg": 5.5, "moy": 5.5, "pro": 5.5, "reo": 6.5}
# A first plan B kept in view (« ambitieux ») takes half a screen
ECRANS_IFSI, ECRANS_PB = 6.6, 0.5
ECRANS_IFSI_REO = 7.6      # an IFSI outside terminale adds the student's own estimate to its official cards: 7.3 to 7.5 (10.2 before)
CODES = ("24114", "35740", "6668", "4825", "17433", "36211")      # licence, BTS, BUT, CPGE, apprenticeship, private school: measured before the change
PROFILS = {"sans": None, "bg": {"statut": "terminale", "serie": "bg", "spe1": "PC", "spe2": "SVT", "mention": "b", "academie": "Poitiers"},
           "stmg": {"statut": "terminale", "serie": "bt", "voie": "STMG", "mention": "ab", "academie": "Poitiers"},
           "moy": {"statut": "terminale", "serie": "bg", "spe1": "MATHS", "spe2": "SES", "mention": "ab", "moyenne": 13.5, "academie": "Lille"},
           "pro": {"statut": "terminale", "serie": "bp", "mention": "ab", "academie": "Poitiers"},
           "reo": {"statut": "reorientation", "academie": "Lyon"}}
# the pages the critic read: rates by bac far apart, « ambitieux », an IFSI, a jury report alone, fees in words, an equal grid, an online event first
CRITIQUE = [("9200", "sans"), ("24114", "stmg"), ("23282", "sans"), ("29571", "sans"), ("44310", "bg"), ("12055", "sans"), ("11155", "sans"), ("36211", "sans"), ("24114", "bg"),
            # the second review (88/100): no figure for the bac, so the all-candidates rate is the big one (with and without an official rate); the
            # ministry's zeros, alone and beside a fiche; estimates only and no fee; no open day; three equal criteria; an average and a wide range
            ("36401", "bg"), ("50423", "bg"), ("39949", "sans"), ("10872", "sans"), ("20736", "sans"), ("11985", "sans"), ("5908", "bg"), ("23265", "moy"),
            # the third review (92/100): the longest page (an IFSI outside terminale); the places kept for the student's own bac, in view
            ("23078", "reo"), ("2003", "pro"), ("2031", "stmg")]
RENVOI = re.compile(r"ci-dess[ou]+s|plus (?:loin|bas|haut)|\bvoici\b|repris ici", re.I)
PLIS = ["${appelCard(d.appel)}", "${jpoCard(d.jpo)}", "${decouvrirCard(d.immersion, d.handicap)}", "${offerCard(r, d.apprentissage)}"]

PROG = r"""
const { chromium } = require("playwright"); const { base, js, css, paires, profils, gestes } = JSON.parse(require("fs").readFileSync(0, "utf8"));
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
  for (const [cod, pr] of paires) { const [c, p] = await ouvre(cod, pr, 360);
    out.pages.push(await p.evaluate(async ([cod, pr]) => { const d = await (await fetch("/api/formation/" + cod)).json(), P = document.getElementById("panel-fiche-admission");
      const vus = [...P.querySelectorAll(".card")].filter((x) => !x.closest("details") && !x.parentElement.closest(".card")).map((x) => (x.querySelector("h2") || x).textContent.trim().slice(0, 60));
      const E = document.getElementById("en-bref"), S = document.querySelector("#taux-tous > summary"), PB = document.getElementById("planb"), brut = (x) => (x ? x.textContent : "");
      const visible = (x) => x.getClientRects().length > 0 && !x.closest("details:not([open])");
      const c = { bref: brut(E), h2: brut(E.querySelector("h2")), h3: [...E.querySelectorAll("h3")].map((x) => x.textContent), tuiles: [...document.querySelectorAll('.summary [data-goto="admission"]')].map((x) => [brut(x.querySelector(".sum-label")), x.dataset.gotoCard || ""]), jpo: brut(E.querySelector(".sum-jpo")), ligne: brut(document.querySelector("#taux-tous .pli-ligne")), haut: !!(PB.compareDocumentPosition(document.getElementById("taux-tous")) & 2),
        coupes: [E, S, PB, ...document.querySelectorAll(".sum-acces .sum-note")].flatMap((x) => brut(x).match(/\d [%€]/g) || []), acces: document.querySelector(".sum-acces").innerText, zone: brut(document.querySelector("#sum-zone-mini .szm-v")),
        pbVus: [...PB.querySelectorAll('a[href^="#/f/"]')].filter(visible).length, pbTous: PB.querySelectorAll('td a[href^="#/f/"]').length, pbPli: brut(PB.querySelector(".pb-more > summary")), jour: localIso(),
        dates: Object.fromEntries(((d.jpo || {}).dates || []).map((e) => [e.date, frDate(e.date)])) };
      return { cod, pr, c, d: { r: d.record, quotas: d.quotas, appel: d.appel, jpo: d.jpo, f26: d.fiche_suivante, c26: d.campagne_suivante, bacs: d.bacs, suivant: d.suivant, vie: d.vie, apprenti: d.apprenti, grille: d.grille, ifsi: (d.aides || {}).ifsi_test }, texte: P.textContent.replace(/[\s\u00a0\u202f]+/g, " "), vus, titres: [...P.querySelectorAll("details.pli > summary strong")].map((x) => x.textContent),
        ouverts: P.querySelectorAll("details.pli[open]").length, premier: (P.querySelector(":scope > :not(.warn)") || {}).id, ecrans: document.getElementById("view").getBoundingClientRect().height / 780, large: document.documentElement.scrollWidth }; }, [cod, pr]));
    await c.close(); }
  if (gestes) { const [c, p] = await ouvre(paires[0][0], "bg", 360), g = out.gestes = {};
    const tape = async (s) => { const x = p.locator(s).first(); if (!await x.count()) return null; await x.click(); await p.waitForTimeout(250); return true; };
    g.pastilles = await p.evaluate(() => [...document.querySelectorAll("#sum-zone .sum-value, #sum-zone-mini")].filter((x) => x.getClientRects().length && x.textContent.trim()).length);
    await tape('.sum-acces [data-goto="admission"]'); g.taux = await p.evaluate(() => { const x = document.getElementById("taux-tous"); return !!x && x.open; });
    await p.evaluate(() => { document.getElementById("taux-tous").open = false; }); await p.locator('.summary [data-goto="admission"]', { hasText: "Admis 20" }).first().click(); await p.waitForTimeout(250);
    g.admis = await p.evaluate(() => { const x = document.getElementById("taux-tous"); return !!x && x.open && /Admis \(toute la campagne\)/.test(x.textContent); });
    await tape("#en-bref .sum-jpo button"); g.jpo = await p.evaluate(() => { const x = document.getElementById("jpo"); return !!x && !x.closest("details:not([open])"); });
    await p.evaluate(() => document.querySelectorAll("details.pli").forEach((x) => { x.open = x.id === "taux-tous"; }));      // one fold is open: it must be open after the paper too
    g.papier = await p.evaluate(() => { const q = "details.pli, details.pb-more", f = () => [...document.querySelectorAll(q)].filter((x) => x.open).length, N = document.querySelectorAll(q).length; window.dispatchEvent(new Event("beforeprint")); const n = N - f(); window.dispatchEvent(new Event("afterprint")); return [n, f()]; });
    await p.evaluate(() => { document.getElementById("taux-tous").open = false; });
    // « Partager » (PR 401) hands the formation's public address to the phone; « Retour » finds the fold the student had opened, at the same height
    g.partage = await p.evaluate(async () => { const vu = []; Object.defineProperty(navigator, "share", { configurable: true, value: (x) => { vu.push(x.url); return Promise.resolve(); } }); const b = document.querySelector(".fh-partager"); if (b) b.click(); await new Promise((r) => setTimeout(r, 150)); return vu[0] || null; });
    await p.locator("#taux-tous > summary").click(); await p.evaluate(() => window.scrollTo(0, scrollY + document.getElementById("taux-tous").getBoundingClientRect().top - 120)); await p.waitForTimeout(500);
    const ou = () => p.evaluate(() => { const x = document.getElementById("taux-tous"); return x && x.open ? Math.round(x.getBoundingClientRect().top) : null; }), ici = await ou();
    await p.evaluate(() => { location.hash = "#/calendrier"; }); await p.waitForFunction(() => !document.getElementById("taux-tous")); await p.waitForTimeout(300); await p.goBack(); await p.waitForSelector("#taux-tous"); await p.waitForTimeout(1500); g.retour = [ici, await ou()];
    await p.evaluate(() => document.querySelectorAll("details.pli").forEach((x) => { x.open = false; }));
    g.pb = await p.evaluate(() => { const x = document.querySelector("#planb .pb-more"); return [!!x && !x.open, x ? x.querySelectorAll("tr").length : 0]; });
    g.petits = await p.evaluate(() => [...document.querySelectorAll("#en-bref button, details.pli > summary, .pb-more > summary")].filter((x) => x.getClientRects().length && Math.max(x.getBoundingClientRect().height, parseFloat(getComputedStyle(x, "::before").height) || 0) < 43.5).map((x) => x.textContent.trim().slice(0, 40)));
    await c.close(); const [c2, p2] = await ouvre(paires[0][0], "bg", 1280);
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
        self.mutant, self.browser, self.real, self.cas = False, browser, 0, None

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

    def hasard(self, n: int) -> list[str]:
        import duckdb
        con = duckdb.connect(str(DB), read_only=True)
        try:
            rows = con.execute("SELECT DISTINCT cod_aff_form FROM core.formation_year WHERE session = (SELECT max(session) FROM core.formation_year) ORDER BY hash(cod_aff_form || 'fc7') LIMIT ?", [n])
            return [str(x[0]) for x in rows.fetchall()]
        finally:
            con.close()

    def codes(self) -> list[str]:
        import duckdb
        con = duckdb.connect(str(DB), read_only=True)
        try:
            last = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
            return [c for c in CODES if con.execute("SELECT 1 FROM core.formation_year WHERE session = ? AND cod_aff_form = ?", [last, c]).fetchone()]
        finally:
            con.close()

    def navigue(self, gestes: bool, paires: list | None = None) -> dict:
        la = self.codes()
        paires = paires or ([(la[0], "bg")] if gestes or self.mutant else [(c, p) for c in la for p in ("sans", "bg", "reo")])
        data = {"base": self.serveur(), "js": self.js if self.mutant else None, "css": self.css if self.mutant else None, "paires": paires, "profils": PROFILS, "gestes": gestes}
        r = nodefile.run(["node", "-e", PROG], input=json.dumps(data), capture_output=True, text=True, timeout=900)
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
    ordre = ['${reoFirst ? "" : enBrefCard(r, d, ANS)}', '${prof ? "" : tauxTous}', "${ifsiTestCard(d.aides)}", "${reoFirst ? reoCard(", '${reoFirst ? enBrefCard(r, d, ANS) : ""}', '${plPlie ? "" : places}', '<div id="planb"></div>', '${prof ? tauxTous : ""}', '${plPlie ? pli(places, '] + PLIS + ["Plus de chiffres sur l'admission"]
    pos = [y.find(x) for x in ordre]
    if -1 in pos or pos != sorted(pos) or any(y.count(x) != 1 for x in ordre):
        bad.append(("order or number", [x for x, p in zip(ordre, pos) if p < 0 or y.count(x) != 1]))
    t = c.js[c.js.index("tauxTous = pli("):c.js.index("$view.innerHTML = `\n  <div class=\"card fhead\">")]
    dedans = [t.find(x) for x in ("${doubletteCard(", "Chiffres officiels du ministère", "${plie26(", '"taux-tous", prof ? "" : tauxBacsLigne(d))')]
    if -1 in dedans or dedans != sorted(dedans) or any(x in y for x in ("doubletteCard(", "Chiffres officiels du ministère")):
        bad.append(("the rates' fold", dedans))
    bad += [("not folded", x) for x in PLIS if f"${{pli(`{x}`" not in y]
    if 'profileLead(pr26) ? "" : `<p class="tab-answer">${ANS.admission}</p>`' not in t:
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


def borne(o: dict) -> float:
    ifsi = ECRANS_IFSI_REO if o["pr"] == "reo" else ECRANS_IFSI
    return (ifsi if o["d"]["ifsi"] else ECRANS[o["pr"]]) + (ECRANS_PB if o["c"]["pbVus"] else 0)


@check("FC2 browser: every published figure still in the tab, only what decides in view, 5.5 phone screens at most (half more with a plan B in view, 6.5 outside terminale)")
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
        if o["ecrans"] > borne(o) or o["large"] > 361:
            bad.append((ou, "size", round(o["ecrans"], 1), o["large"]))
    if v["errs"]:
        bad.append(("JS errors", v["errs"][:2]))
    e = [round(o["ecrans"], 1) for o in v["pages"]]
    return not bad and len(e) >= 12, f"{len(e)} pages, {n} figures, {min(e)} to {max(e)} screens; {bad[:4]}"


@check("FC3 browser: links open the folds, paper too, « Retour » and « Partager » work, plans B one tap away on a phone only, one zone pill, 44 px")
def fc3(c: Ctx):
    if not c.pret():
        return True, "skipped: no warehouse or no browser"
    v = c.navigue(True)
    g = v["gestes"]
    ok = (g["taux"] and g["admis"] and g["jpo"] and g["papier"] == [0, 1] and g["pb"][0] and g["pb"][1] >= 2 and g["pbLarge"][0] == 0 and g["pbLarge"][1] == g["pb"][1] and g["pastilles"] == 1
          and not g["petits"] and (g["partage"] or "").endswith(f"/formation/{v['pages'][0]['cod']}") and None not in g["retour"] and abs(g["retour"][0] - g["retour"][1]) <= 2 and not v["errs"])
    return bool(ok), f"{g} {v['errs'][:2]}"


@check("FC4 words: vouvoiement, no promise, sentences of at most 30 words, stored strings escaped")
def fc4(c: Ctx):
    y = onglet(c.js)
    mots = "".join(c.js[a:c.js.index("\n}\n", a)] for a in (c.js.index("function enBrefCard("), c.js.index("function jpoLine("), c.js.index("function tauxBacsLigne("))) + y[:y.index("Plus de chiffres sur l'admission")]
    textes = re.sub(r"\$\{[^{}`]*\}", " ", mots)
    bad = [m for m in re.findall(r"\b(?:tu|ton|ta|tes|probabilité|garanti\w*|vos chances)\b", textes)]
    long = [s for s in re.findall(r">([^<>`{}]+)<", textes) if len(s.split()) > 30]
    if "${esc(r.session)} et ${esc((c26 || {}).session || f26.annee)}" not in c.js or "offerList(r).map(([, t]) => esc(t.toLowerCase()))" not in y:
        bad.append("a stored string unescaped in a fold's title")
    doc = ("## The formation page opens on what decides (sprint 9.1" in (ROOT / "README.md").read_text(encoding="utf-8")) and (ROOT / "tests" / "test_fiche_courte.py").exists()
    return not bad and not long and doc, f"{bad[:3]} {long[:2]} documented {doc}"


NOMS = ("esc", "fmt", "pct", "isNum", "pct1", "nbspPct", "insec", "VOIES", "DBL_SEUIL", "isReo", "ficheTxt", "bacsRecents", "tauxBacsLigne", "rpNonRecoupe", "suivAttente", "quotaLimite", "fr1er", "frDate",
        "jpoNext", "jpoHeures", "jpoWhen", "jpoLine", "euros", "eurosRange", "FC_RE", "hasFc", "FC_TOTAL", "FC_TOTAL_REO", "prSrcShort", "ficheAnswers", "PR_SOURCE", "profileRate")
STUBS = """const localIso = () => "2027-01-02", estimTag = () => "<i>estimation</i>", bacProfile = () => null, profileRateAn = (d, p) => (p && isNum(d.record.taux_acces_ens) ? { kind: "publie", taux: d.record.taux_acces_ens, what: "tous les candidats", source: "officiel" } : null), rate = (d, p) => profileRate(d, p), ifsiFpcCard = () => ""; let PROFIL = null; const store = { get: () => PROFIL };
const ligne = (d) => tauxBacsLigne({ record: { session: 2025 }, ...d }), r = { session: 2025, taux_acces_ens: 40, acc_tot: 30, capa_fin: 30 }, bref = (d) => { const a = ficheAnswers(r, d); return [a.brefDossier, a.brefCout]; };
const E = (date, x) => ({ date, source: "onisep", ...x }), grille = (l) => ({ grille: true, session: 2027, champs: l.map((p, i) => ({ champ: "C" + i, poids: p })) }), vie = (x) => ({ mois: 9, mensuel: { min: 1620, max: 2120 }, annuel: { min: 15180, max: 19080 }, ...x });
"""
ESSAIS = """JSON.stringify({
  sejour: jpoLine({ dates: [E("2026-12-01"), E("2027-01-23", { virtuel: true, heures: "10h00 à 13h00" }), E("2027-02-17", { heures: "14h30 à 16h00" }), E("2027-03-13"), E("2027-04-15", { virtuel: true })] }),
  place: jpoLine({ dates: [E("2027-01-10", { source: "site" }), E("2027-01-11", { virtuel: true })] }), web: jpoLine({ dates: [E("2027-01-25", { fin: "2027-07-10", virtuel: true })] }),
  mal: jpoLine({ universite: { nom: "<img src=x>" }, dates: [E("2027-01-10", { heures: "<b>9h</b>", remarque: "<img>" })] }),
  neuf: ligne({ fiche_suivante: { annee: 2026, bacs: { bg: { candidats: 14644, propositions: 1896, taux: 12 }, bt: { candidats: 12, propositions: 1, taux: null }, bp: { candidats: 238, propositions: 0, taux: null } } }, bacs: { bg: { taux: 40, source: "fiche", n: 900 } } }),
  vieux: ligne({ bacs: { bg: { taux: 59, source: "fiche", n: 1164 }, bt: { taux: 31.5, source: "rapport", n: 80 }, bp: { taux: 77, source: "estimation", n: 90 } } }), estime: ligne({ bacs: { bg: { taux: 99, source: "estimation", n: 90 }, bt: { taux: null, source: "rapport", masque: true } } }),
  rien: ligne({ bacs: { bg: { taux: null, source: "estimation", n: 2 }, bt: { taux: null, source: "rapport", masque: true } } }),
  zeros: ligne({ bacs: { bg: { taux: 24.8, source: "estimation", n: 500 }, bt: { taux: null, source: "publie", n: 88, zero: true }, bp: { taux: null, source: "publie", n: 5, zero: true } } }),
  officiel: [{ recoupe: false }, { a_venir: true }, { recoupe: true }, { recoupe: false, peu: 7 }].map((x) => PR_SOURCE.officiel(rate({ record: { session: 2025, taux_acces_ens: 76 }, campagne_suivante: { session: 2026, taux: 90.8, ...x } }, { serie: "bg", spe1: "PC", spe2: "SVT" }))),
  attente: [suivAttente({ session: 2026, taux: 9, recoupe: false }), suivAttente({ session: 2026, taux: 9, recoupe: true }), suivAttente(null)],
  limite: [quotaLimite({ lignes: [{ taux: 13, sens: "minimum", texte: "lycéens boursiers du secteur" }] }), quotaLimite({ lignes: [{ taux: 3, sens: "maximum", texte: "hors du secteur géographique" }] }), quotaLimite({ lignes: [{ taux: 3, sens: "maximum", texte: "hors de l'académie" }] }), quotaLimite(null)],
  dossier: [[20, 20, 20, 20, 20], [30, 30, 30, 30, 5], [60, 20], [], [25, 25, 25, 10], [40, 40]].map((l) => bref({ grille: grille(l), jury_tab: { kind: "both", session: 2027, rapport: 2025 } })[0]),
  jurys: ["own", "both", "criteres", "semblables", "grille"].map((kind) => bref({ jury_tab: { kind, session: 2025 } })[0]),
  cout: [{}, { frais: { montant: 175, lignes: [{ rubrique: "formation continue", texte: "9 000 €" }] } }, { mensuel: null }].map((x) => bref({ vie: vie(x) })[1]), reo: (PROFIL = { statut: "reorientation" }, bref({ vie: vie({ frais: { montant: 175, lignes: [{ rubrique: "formation continue", texte: "9 000 €" }] } }) })[1]) })"""


@check("FC6 node: the first card's own words, the open days, the rates by bac, the caution and the cap, on made-up and hostile input")
def fc6(c: Ctx):
    import redteam_jpo as RJ
    if not shutil.which("node"):
        return True, "skipped: no node"
    prog = "\n".join(RJ.top(c.js, n) for n in NOMS) + "\n" + STUBS + f"process.stdout.write({ESSAIS});"
    p = nodefile.run(["node", "-e", prog], capture_output=True, text=True, timeout=60)
    if p.returncode:
        raise RuntimeError(p.stderr[-400:])
    o = json.loads(p.stdout)
    t = {k: ([net(y) for y in x] if isinstance(x, list) else net(x)) for k, x in o.items()}
    veut = [("online first", t["sejour"] == "Sur place : mercredi 17 février 2027, de 14h30 à 16h00 En ligne : samedi 23 janvier 2027, de 10h00 à 13h00 + 2 autres dates (dont 1 en ligne), et les sources →"),
            ("on site first", t["place"] == "Sur place : dimanche 10 janvier 2027 (site de l'établissement, à vérifier) + 1 autre date (1 en ligne), et les sources →"),
            ("online only", t["web"] == "En ligne : du lundi 25 janvier 2027 au samedi 10 juillet 2027 La source et les détails →"), ("escaping", "<img" not in o["mal"] and "<b>" not in o["mal"]),
            ("rates 2026", t["neuf"] == "Fiche Parcoursup 2026 : bac général 12 %, bac techno une seule proposition (peu de candidats), bac pro aucune proposition (rare)."),
            ("rates 2025", t["vieux"] == "Fiche Parcoursup 2025 : bac général 59 % ; Rapport du jury 2025 : bac techno 31,5 % ; bac pro : non publié."), ("no published rate", o["rien"] == ""),
            ("estimates only", t["estime"] == "Par bac : pas de taux publié, nos estimations sont à l'intérieur."),
            ("the ministry's zeros", t["zeros"] == "Chiffres du ministère 2025 : bac techno aucune proposition (rare), bac pro aucune proposition (peu de candidats) ; bac général : non publié."),
            ("caution in the profile's place", ["chiffre 2026 pas encore recoupé" in x for x in t["officiel"]] == [True, True, False, True] and all(x.startswith("officiel 2025 : 76 %, lu par votre zone · ") for x in t["officiel"]) and "7 candidats seulement" in t["officiel"][3]),
            ("two and three criteria", "« C0 », « C1 » et « C2 » (25 % chacun)" in t["dossier"][4] and "« C0 » et « C1 » (40 % chacun)" in t["dossier"][5]),
            ("the cost of living named", all(x.startswith("Pour vivre sur place, comptez") for x in t["cout"][:2])),
            ("caution", t["attente"] == ["· chiffre 2026 pas encore recoupé", "", ""]), ("cap", o["limite"] == ["", ", dont une limite hors secteur", ", dont une limite hors académie", ""]),
            ("equal grid", t["dossier"][0] == "Sur la fiche Parcoursup 2027, cinq critères comptent à parts égales (20 % chacun). La fiche fait foi." and "quatre critères pèsent le plus (30 % chacun)" in t["dossier"][1] and "« C0 » (60 %)" in t["dossier"][2]),
            ("no fact, no sentence", o["jurys"] == [""] * 5 and t["dossier"][3] == ""), ("back to studies", "La formation vous dira lequel s'applique." in t["reo"] and "lequel" not in t["cout"][1])]
    bad = [n for n, ok in veut if not ok]
    points = [x for l in (t["dossier"], t["cout"], [t["reo"]]) for x in l if RENVOI.search(x)]
    long = [p for l in (t["dossier"], t["cout"], [t["reo"]], [t["sejour"]]) for x in l for p in re.split(r"[.;] ", x) if len([m for m in p.split() if re.search(r"\w", m)]) > 30]
    return not bad and not points and not long, f"{len(veut)} cases; wrong {bad}; points at nothing {points[:2]}; too long {long[:1]}" + (f"; read {[t[k] for k in ('sejour', 'neuf', 'vieux')]}" if bad else "")


def net(x: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", x or "")).replace(" ,", ",").replace(" )", ")").replace(" :", " :").replace(" .", ".").strip()


def points(o: dict) -> list:
    """The critic's points on one page, derived again from the API's answer."""
    k, d, bad = o["c"], o["d"], []
    if RENVOI.search(k["bref"]):
        bad.append(("points at nothing", RENVOI.search(k["bref"])[0]))
    if "Dates" in k["h3"]:
        bad.append("« Dates » without a deadline")
    venir = [e for e in (d["jpo"] or {}).get("dates") or [] if (e.get("fin") or e["date"]) >= k["jour"]]
    place, web = next((e for e in venir if not e.get("virtuel")), None), next((e for e in venir if e.get("virtuel")), None)
    lu = net(k["jpo"])
    for nom, e in (("Sur place", place), ("En ligne", web)):
        dit = e is not None and (nom == "Sur place" or not place or web["date"] < place["date"])
        m = re.search(rf"{nom}(?: \([^)]*\))? : ([^:]*?{re.escape(net(k['dates'][e['date']]))}[^:]*)", lu) if dit else None
        if dit and (not m or (e.get("heures") and not e.get("fin") and e["heures"] not in m[1])):
            bad.append((nom, e["date"], e.get("heures"), lu[:90]))
        elif not dit and nom + " " in lu:
            bad.append((nom, "said for nothing"))
    dits = (place is not None) + (web is not None and (not place or web["date"] < place["date"]))
    if venir and (f"+ {len(venir) - dits} autre" in lu) != (len(venir) > dits):
        bad.append(("the other dates", len(venir) - dits, lu[-60:]))
    # without a profile: each published rate, its year, above Plan B
    li = net(k["ligne"])
    # the places kept for the student's own bac stand in view, everyone else's are folded
    mot = {"stmg": "technologiques", "pro": "professionnels"}.get(o["pr"])
    miennes = bool(mot) and any(mot in f"{q.get('qui')} {q.get('texte')}" for q in (d["quotas"] or {}).get("lignes") or [])
    if miennes and ("Places réservées" in o["titres"] or not any("Places réservées" in x for x in o["vus"])):
        bad.append(("the places of the student's own bac are folded", o["vus"], o["titres"]))
    if o["pr"] == "sans":
        f26, n = d["f26"] or {}, 0
        for b, nom in (("bg", "bac général"), ("bt", "bac techno"), ("bp", "bac pro")):
            x = (f26.get("bacs") or {}).get(b)
            if x and x.get("candidats") and x.get("taux") is not None and x.get("propositions") != 0 and x.get("propositions") != 1:
                n += 1
                if f"{nom} {fr(x['taux'], 1)} %" not in li or f"Fiche Parcoursup {f26['annee']}" not in li or (x["candidats"] < 20 and "peu de candidats" not in li):
                    bad.append(("rate by bac", b, x, li))
                if not x["taux"] and x["candidats"] >= 20 and f"{nom} 0 % (rare)" not in li:
                    bad.append(("a published 0 % without « rare »", b, li))
            elif not x and ((d["bacs"] or {}).get(b) or {}).get("source") == "fiche" and d["bacs"][b].get("taux") and not d["bacs"][b].get("propositions"):
                n += 1
                if f"{nom} {fr(d['bacs'][b]['taux'], 1)} %" not in li and f"{nom} " not in li:
                    bad.append(("rate by bac 2025", b, li))
                # the ministry's zero, when nothing newer is published for this bac: said, never « non publié »
            b25, neuf = (d["bacs"] or {}).get(b) or {}, d["suivant"] or {}
            b26, fi = (neuf.get("bacs") or {}).get(b) or {}, (neuf.get("fiche") or {}).get(b) or {}
            if not (x and x.get("candidats")) and b25.get("source") == "publie" and b25.get("zero") and b25.get("n") and fi.get("taux") is None and not (b26.get("taux") is not None and b26.get("n", 0) >= 20):
                n += 1
                if not re.search(rf"Chiffres du ministère {d['r']['session']} : [^;]*{nom} aucune proposition", li):
                    bad.append(("a published zero untold", b, li))
        if not n and "Par bac" in li and not any(((d["bacs"] or {}).get(b) or {}).get("source") == "estimation" for b in ("bg", "bt", "bp")):
            bad.append(("estimates announced, none there", li))
        if n and not k["haut"]:
            bad.append("the rates under Plan B")
    elif li:
        bad.append(("the line of a page without a profile", li))
    c26 = d["c26"] or {}
    if o["pr"] != "reo" and c26.get("taux") is not None and c26.get("recoupe") is False and "pas encore recoupé" not in k["acces"]:
        bad.append(("a report's rate without its caution", k["acces"][:80]))
    # the title names the blocks, the tiles land on the card of their figure, a fee nobody knows is said
    if k["h2"] != ", ".join(k["h3"]).capitalize():
        bad.append(("title", k["h2"], k["h3"]))
    if any(not c for _, c in k["tuiles"]) or any(t.startswith("Admis 20") and c != "taux-tous" for t, c in k["tuiles"]):
        bad.append(("a tile lands nowhere", k["tuiles"]))
    v = d["vie"] or {}
    if ("non connus ici" in k["bref"]) != (bool(v) and not v.get("frais") and not (d["apprenti"] or {}).get("sies_apprentissage")):
        bad.append(("the unknown fee", bool(v.get("frais")), k["bref"][:160]))
    if k["coupes"]:
        bad.append(("a figure cut from its unit", k["coupes"][:3]))
    if k["pbTous"]:
        haut = 1 if re.search("ambitieux|hors-profil", k["zone"], re.I) else 0
        reste = k["pbTous"] - haut
        if k["pbVus"] != haut or (reste and not re.search(rf"les {reste} (?:autres )?plans B|le plan B|l'autre plan B", net(k["pbPli"]))):
            bad.append(("plans B in view", k["zone"], k["pbVus"], k["pbTous"], k["pbPli"]))
    if ("auto-positionnement" in k["bref"]) != bool(d["ifsi"]):
        bad.append(("IFSI test", bool(d["ifsi"])))
    cap = any(q.get("sens") == "maximum" and "secteur" in f"{q.get('qui')} {q.get('texte')}" for q in (d["quotas"] or {}).get("lignes") or [])
    if cap != ("dont une limite hors secteur" in o["texte"]) and "Places réservées" in o["titres"]:
        bad.append(("cap on other sectors", cap))
    g = [x["poids"] for x in (d["grille"] or {}).get("champs") or [] if x.get("poids") is not None]
    if len(g) > 3 and len(set(g)) == 1 and "à parts égales" not in k["bref"]:
        bad.append("an equal grid listed one by one")
    return bad


@check("FC7 browser: the critic's points on real pages, derived again from the API")
def fc7(c: Ctx):
    if not c.pret():
        return True, "skipped: no warehouse or no browser"
    sur = [(x, list(PROFILS)[i % len(PROFILS)]) for i, x in enumerate(c.hasard(c.real))] if c.real and not c.mutant else CRITIQUE
    v, bad, zones = c.navigue(False, c.cas or sur), [], set()
    for o in v["pages"]:
        zones.add((net(o["c"]["zone"]) or "?").split(" fiab")[0])
        bad += [(o["cod"], o["pr"], x) for x in points(o)]
        if not c.real and o["ecrans"] > borne(o):
            bad.append((o["cod"], o["pr"], "size", round(o["ecrans"], 1)))
    if not c.cas and not c.real and not any("ambitieux" in z.lower() for z in zones):
        bad.append(("no « ambitieux » page read", zones))
    e = sorted(round(o["ecrans"], 1) for o in v["pages"])
    return not bad and not v["errs"], f"{len(e)} pages, {e[0]} to {e[-1]} screens; {len(bad)} wrong {bad[:3]} {v['errs'][:2]}"


def mutants(js: str, css: str):
    def m(old, new, txt=js):
        assert txt.count(old) == 1, f"seeded bug not found once: {old[:70]!r} ({txt.count(old)})"
        return txt.replace(old, new)

    def seul(txt):
        """The page glues its own French spaces (redteam_insecables): switched off here, so that each guard is still tested on its own."""
        return m("  if (s !== v) n.nodeValue = s;", "", txt)
    yield "FC1", "the call's card dropped", {"js": m("${pli(`${appelCard(d.appel)}`", "${pli(``")}
    yield "FC1", "the open days unfolded", {"js": m("${pli(`${jpoCard(d.jpo)}`, ", "${jpoCard(d.jpo)}${pli(``, ")}
    yield "FC1", "the priority places dropped", {"js": m("${quotasCard(d.quotas) || placesPrioFiche(r)}", "${quotasCard(d.quotas)}")}
    yield "FC1", "the tab's sentence dropped", {"js": m('${profileLead(pr26) ? "" : `<p class="tab-answer">${ANS.admission}</p>`}', "")}
    yield "FC4", "a fold's title unescaped", {"js": m("offerList(r).map(([, t]) => esc(t.toLowerCase()))", "offerList(r).map(([, t]) => t.toLowerCase())")}
    yield "FC4", "a promise", {"js": m('["Dossier", dossier]]', '["Dossier et vos chances", dossier]]')}
    yield "FC2", "the quotas never drawn", {"js": m('${plPlie ? pli(places, ', '${false ? pli(places, ')}
    yield "FC2", "every fold open", {"js": m('<details class="more-card pli"${id', '<details open class="more-card pli"${id')}
    yield "FC2", "the official card dropped", {"js": m("r)}`)}`, \"Tous les taux d'accès\"", "r)}`)}`.replace(/<div class=\"card\"><h2>Chiffres officiels[^]*$/, \"\"), \"Tous les taux d'accès\"")}
    yield "FC3", "a link leaves the fold closed", {"js": m('x = x.parentElement.closest("details")) x.open = true;', 'x = x.parentElement.closest("details")) ;')}
    yield "FC3", "paper leaves the folds closed", {"js": m('window.addEventListener("beforeprint", () =>', 'window.addEventListener("beforeprintx", () =>')}
    yield "FC3", "paper leaves the plans B folded", {"js": m('details.pli:not([open]), details.pb-more:not([open])', 'details.pli:not([open])')}
    yield "FC3", "« Partager » gone", {"js": m('<button type="button" class="btn-sec fh-partager" data-partager=', '<button type="button" class="btn-sec fh-partager" data-x=')}
    yield "FC3", "plans B folded on a wide screen", {"js": m("body = !narrow() || opts.inline ||", "body = opts.inline ||")}
    yield "FC3", "the pill shown twice", {"css": m("#sum-zone .sum-value { display: none; }   /* the pill", "#sum-zone .sum-value { }   /* the pill", css)}
    # one bug or more for each point of the critic (30 December 2026)
    ce, ab = '<p>${ans.brefCout}</p>', '<p>${ans.brefDossier}</p>'
    yield "FC7", "1: the cost tab's sentence", {"js": m(ce, "<p>${ans.cout}</p>"), "cas": [("12055", "sans")]}
    yield "FC7", "1: the jury tab's sentence", {"js": m("${ans.brefDossier ? `" + ab + "` : \"\"}", "<p>${ans.jury}</p>"), "cas": [("29571", "sans")]}
    yield "FC7", "1: the fee's note", {"js": m("coutFraisNote(fr, true)", "coutFraisNote(fr)"), "cas": [("23282", "sans")]}
    yield "FC6", "2: online said on site", {"js": m('<p>${e.virtuel ? "En ligne" : "Sur place"}${who}', "<p>Sur place${who}")}
    yield "FC6", "2: the first date, wherever it is", {"js": m("place = venir.find((e) => !e.virtuel)", "place = venir[0]")}
    yield "FC6", "2: the other dates untold", {"js": m("${reste.length ? `+ ", "${false ? `+ ")}
    yield "FC7", "2: the hours dropped", {"js": m("${esc(jpoWhen(e))}</strong>${jpoHeures(e)}${e.remarque &&", "${esc(jpoWhen(e))}</strong>${e.remarque &&"), "cas": [("36211", "sans")]}
    yield "FC6", "3: an estimate among the published rates", {"js": m('publie: "Chiffres du ministère" }[x.source]', 'publie: "Chiffres du ministère", estimation: "Estimation" }[x.source]')}
    yield "FC6", "3: few candidates untold", {"js": m("(isNum(x.n) && x.n < DBL_SEUIL) ? \" (peu", "false ? \" (peu")}
    yield "FC7", "3: the line dropped", {"js": m('prof ? "" : tauxBacsLigne(d))', '"")'), "cas": [("9200", "sans")]}
    yield "FC7", "3: the rates under Plan B", {"js": m('  ${prof ? "" : tauxTous}\n', "").replace('  ${prof ? tauxTous : ""}\n', "  ${tauxTous}\n"), "cas": [("9200", "sans")]}
    yield "FC1", "4: the sentence kept beside the profile's figure", {"js": m('${profileLead(pr26) ? "" : `<p class="tab-answer">${ANS.admission}</p>`}', '<p class="tab-answer">${ANS.admission}</p>')}
    yield "FC7", "5: a figure cut from its unit", {"js": seul(m("</h2>${insec(blocs.map(", "</h2>${String(blocs.map(")), "cas": [("24114", "bg")]}
    yield "FC7", "5: the same in Plan B", {"js": seul(m("box.innerHTML = insec(`", "box.innerHTML = String(`")), "cas": [("24114", "stmg")]}
    yield "FC7", "6: the caution lost beside the all-candidates rate", {"js": m("${suivAttente(sv)}${suivPeu(sv)}</span></button>", "${suivPeu(sv)}</span></button>"), "cas": [("9200", "sans")]}
    yield "FC7", "6: the same with a profile", {"js": m("sv))}${suivAttente(sv)}`", "sv))}`"), "cas": [("24114", "stmg")]}
    yield "FC6", "6: the caution lost when the 2026 rate stands in the profile's place", {"js": m("${pr && pr.attente ? `chiffre ${esc(pr.session)} pas encore recoupé · ` : \"\"}", "")}
    yield "FC7", "6: the same, on the page", {"js": m("...(sv.recoupe === false || sv.a_venir === true ? { attente: true } : {}), ", ""), "cas": [("36401", "bg")]}
    yield "FC7", "7: every plan B folded for an « ambitieux »", {"js": m('["ambitieux", "hors_profil"].includes(d.target.zone) ? 1 : 0', "0"), "cas": [("24114", "stmg")]}
    yield "FC7", "7: a plan B in view for a « cible »", {"js": m('["ambitieux", "hors_profil"].includes(d.target.zone) ? 1 : 0', "1"), "cas": [("24114", "bg")]}
    yield "FC7", "8: « Dates » back", {"js": m('[["Portes ouvertes", dates]', '[["Dates", dates]'), "cas": [("24114", "bg")]}
    yield "FC7", "8: the IFSI test unnamed", {"js": m("${test ? '<p", "${false ? '<p"), "cas": [("23282", "sans")]}
    # the second review's small ones
    yield "FC7", "3: the ministry's zeros untold", {"js": m(', publie: "Chiffres du ministère" }', " }"), "cas": [("39949", "sans")]}
    yield "FC6", "3: estimates only, not a word", {"js": m("\"Par bac : pas de taux publié, nos estimations sont à l'intérieur.\"", '""')}
    yield "FC7", "small: the admits' tile leaves the fold closed", {"js": m("'.summary [data-goto=\"admission\"]:not(", "'.sum-acces [data-goto=\"admission\"]:not("), "cas": [("24114", "bg")]}
    yield "FC3", "small: the same tile, tapped", {"js": m("'.summary [data-goto=\"admission\"]:not(", "'.sum-acces [data-goto=\"admission\"]:not(")}
    yield "FC7", "small: an open day in the title, none in the card", {"js": m("${blocs.map(([t], i) => (i ? t.toLowerCase() : t)).join(\", \")}</h2>", "Portes ouvertes, coût, dossier</h2>"), "cas": [("11985", "sans")]}
    yield "FC7", "small: a fee nobody knows left unsaid", {"js": m("<p>Frais de la formation : non connus ici, à demander à l'établissement.</p>", ""), "cas": [("20736", "sans")]}
    yield "FC6", "small: « Sur place » twice in one card", {"js": m("Pour vivre sur place, comptez", "Sur place, comptez")}
    yield "FC6", "small: « A et B et C »", {"js": m('i === l.length - 1 ? " et " : ", "', '" et "')}
    yield "FC7", "small: the average's range cut from its unit", {"js": seul(m("${nbspPct(esc(posWhoTxt(pos, v.serie)))}", "${esc(posWhoTxt(pos, v.serie))}")), "cas": [("23265", "moy")]}
    yield "FC7", "small: the same outside terminale", {"js": seul(m("accès estimé ${nbspPct(pct1(d.reorientation.acces_estime))}", "accès estimé ${pct1(d.reorientation.acces_estime)}")), "cas": [("24114", "reo")]}
    yield "FC7", "small: a fee that arrives late cut from its €", {"js": seul(m("el.outerHTML = insec(fraisBadge(", "el.outerHTML = String(fraisBadge(")), "cas": [("36401", "bg")]}
    yield "FC6", "small: the cap untold", {"js": m('x.sens === "maximum" && isNum(x.taux)', 'x.sens === "plafond" && isNum(x.taux)')}
    yield "FC6", "small: five equal criteria listed", {"js": m("first.length < 4 ? A.jury", "first.length < 9 ? A.jury")}
    # the third review (30 December 2026)
    yield "FC7", "the student's own reserved places folded", {"js": m("!quotaMien(d.quotas)", "true"), "cas": [("2003", "pro")]}
    yield "FC7", "« rare » dropped beside a published 0 %", {"js": m('x.zero || x.taux === 0 ? " (rare)"', 'x.zero ? " (rare)"'), "cas": [("23282", "sans")]}
    yield "FC3", "paper closes the fold the student had opened", {"js": m("details.pli:not([open]), ", "details.pli, ")}


@check("FC5 mutation test, in the browser: every seeded bug is caught by the check it targets")
def fc5(c: Ctx):
    by, js, css, missed, n = {f.__name__.upper(): f for f in CHECKS}, c.js, c.css, [], 0
    try:
        for cible, nom, d in mutants(js, css):
            if cible in ("FC2", "FC3", "FC7") and not c.pret():
                continue
            n, c.js, c.css, c.mutant, c.cas = n + 1, d.get("js", js), d.get("css", css), True, d.get("cas")
            try:
                ok = by[cible](c)[0]
            except Exception as e:  # noqa: BLE001  (a page that never opens proves nothing: it is reported, not counted as caught)
                missed.append(f"{cible} {nom}: crashed {type(e).__name__}")
                continue
            if ok:
                missed.append(f"{cible} {nom}")
    finally:
        c.js, c.css, c.mutant, c.cas = js, css, False, None
    return not missed, f"{n - len(missed)}/{n} mutants caught; missed {missed}" + ("" if c.pret() else "; the others skipped: no warehouse or no browser")


def run(checks: set | None = None, browser: bool = True, real: int = 0) -> list[dict]:
    c, out = Ctx(browser), []
    c.real = real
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
    ap.add_argument("--real", type=int, nargs="?", const=80, default=0, help="FC7 on N formations drawn at random")
    a = ap.parse_args()
    res = run({x.strip().upper() for x in a.checks.split(",") if x.strip()} or ({"FC7"} if a.real else None), real=a.real)
    for r in res:
        print("PASS" if r["ok"] else "FAIL", r["check"], "—", r["detail"])
    sys.exit(0 if all(r["ok"] for r in res) else 1)
