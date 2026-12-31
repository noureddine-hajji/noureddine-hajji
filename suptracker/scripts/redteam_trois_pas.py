"""Red team of the three steps of « Où je me situe » on a phone (owner, 29 December 2026).

    python scripts/redteam_trois_pas.py [--browser]

TP1 the steps, for every length and every kept value, are those of a rule written again here (phone and computer); on a phone no
    press adds one lone row or none, the last press goes back to five rows, and a computer's page is the one of before
TP2 the two tables of filières drawn by the page's own code, hostile names included: the rows, the button, nothing raw
TP3 the words: no « top 5 » nor « meilleures », sentences of at most 30 words, the order unchanged (académie, distance, name); wiring
TP4 browser: 320, 360, 390 px and a computer, light and dark: each press, where the keyboard goes, the sentence against the points really
    drawn, small lists, older kept values, another filière, a filter, a phone turned between two presses, a late list of lycées
TP5 mutants, in memory and in the browser (--browser)
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import nodefile  # noqa: E402
from redteam_audit8g import node  # noqa: E402
from redteam_focus_page import Serveur  # noqa: E402
from redteam_liste import top  # noqa: E402

CHECKS: list = []
PAS = ("PAS_GARDE", "pasDeListe", "pasCompte", "pasBouton")
GARDES = [False, "suite", True, None, 1, 0, "", "autre", {"a": 1}, [True]]       # what a browser may hold, damaged values included


def check(name):
    def deco(fn):
        CHECKS.append((name, fn))
        return fn
    return deco


class Ctx:
    def __init__(self, browser=False):
        self.browser = browser
        self.js = (ROOT / "suptracker" / "static" / "app.js").read_text(encoding="utf-8")


def attendu(n: int, garde, tel: bool, filieres: bool) -> tuple:
    """(rows shown, words of the button or None): the rule in plain words, apart from the code."""
    nom, milieu, cap = ("filières", 15, n) if filieres else ("formations", 20, min(n, 80))
    tout = f"Afficher les {n} filières" if filieres else f"Afficher les {cap}{' premières' if n > 80 else ''} formations"
    if not tel:
        if n <= milieu:
            return n, None
        if garde is True:
            return cap, "Réduire" if filieres else "Afficher les 20 premières formations"
        return milieu, tout
    if n <= 6:                                                           # five rows, then one alone: all at once
        return n, None
    rang = {"suite": 1, True: 2}.get(garde, 0) if isinstance(garde, (bool, str)) else 0
    if rang == 0:
        ajout = n - 5 if n <= milieu + 1 else milieu - 5
        return 5, f"Afficher {ajout} {nom} de plus"
    if n <= milieu + 1:
        return n, "Réduire"
    return (milieu, tout) if rang == 1 else (cap, "Réduire")


@check("TP1 the steps: the rule written again, for every length and every kept value; never one lone row added")
def tp1(c):
    prog = """(() => { let tel = true; const narrow = () => tel, esc = (x) => String(x), fmt = (x) => String(x);
%s
const out = {};
for (const t of [true, false]) { tel = t; for (const [q, m] of [["f", 15], ["p", 20]]) for (let n = 0; n <= 130; n++) out[`${t ? "tel" : "ordi"} ${q} ${n}`] = IN.map((g) => { const x = q === "f" ? pasDeListe(n, g, m) : pasDeListe(n, g, m, 80); return [x.montre, x.bouton, x.un, x.suite, x.garde, x.ligne]; }); }
return out; })()""" % "\n".join(top(c.js, n) for n in PAS)
    d, bad = node(c.js, (), prog, GARDES), []
    for cle, res in d.items():
        ou, q, n = cle.split()
        n, tel = int(n), ou == "tel"
        for g, (montre, bouton, un, suite, garde, ligne) in zip(GARDES, res):
            att, mots = attendu(n, g, tel, q == "f")
            if montre != att or bouton is not (mots is not None):
                bad.append((cle, g, montre, att))
                continue
            if not bouton:
                continue
            plus, _ = attendu(n, garde, tel, q == "f")                    # the page once the button is pressed
            if tel and un != mots.endswith("de plus") or bool(suite) is (mots == "Réduire" or mots == "Afficher les 20 premières formations"):
                bad.append((cle, g, "words", mots))
            if suite and (plus != suite or plus <= montre or (tel and plus - montre < 2) or ligne != f"tr:nth-child({montre + 2})"):
                bad.append((cle, g, "adds", plus - montre, ligne))
            if tel and un and f"Afficher {plus - montre} " not in mots:
                bad.append((cle, g, "wrong number", mots))
            if not suite and (plus != (5 if tel else 15 if q == "f" else 20) or ligne != "tr:last-child"):
                bad.append((cle, g, "reduces to", plus, ligne))
    return not bad, bad[:5] or f"{len(d) * len(GARDES)} cases"


STUB = """
const GATES = {predilection:{label:'P',color:'a'},accessible:{label:'A',color:'b'},atypique:{label:'T',color:'c'},insuffisant:{label:'I',color:'d'}};
const DBL_SEUIL = 20, GATE_MIN = 100, SERIE_SHORT = {bt:'bacs technos', bp:'bacs pros'}, S1_PLUSIEURS = '';
const pct1 = (x) => x + ' %', pc1 = (x) => (x == null ? '—' : 100 * x + ' %'), rateBar = () => '', estimTag = (x) => x, typeName = (x) => x, isNum = (x) => typeof x === 'number';
const yearsSpan = () => '2022-2025', gateLabel = (k) => k, tip = () => '', lpsPhrase = () => '';
let tel = true; const narrow = () => tel;
"""
HOSTILE = '<img src=x onerror=alert(1)>"&'


@check("TP2 the two tables of filières: rows, button, focus row, order kept, nothing raw")
def tp2(c):
    fil = [{"type_key": HOSTILE, "label": f"{HOSTILE} n{i}.", "gate": "predilection" if i % 3 else "atypique", "n_formations": 3, "candidates": 500, "years": 4,
            "offer_rate": 0.5, "offer_rate_all": 0.4, "destination_share": 0.1, "share": 0.2, "lift": 1.5, "accepted": 90, "access_median": 60} for i in range(1, 67)]
    corps = "\n".join(top(c.js, n) for n in ("esc", "fmt", *PAS, "stage1Matrix", "stage1SeriesMatrix"))
    tailles = [0, 1, 5, 6, 7, 15, 16, 17, 40, 66]
    cas = [(t, n, g, i) for t in (True, False) for n in tailles for g in (False, "suite", True) for i in (0, 1)]
    out = node(c.js, (), f"(() => {{ {STUB}\n{corps}\nreturn IN.cas.map(([t, n, g, i]) => {{ tel = t; const s = {{ serie: 'bt', filieres: IN.fil.slice(0, n) }}, "
                       "S = new Set(['predilection', 'atypique']); return (i ? stage1SeriesMatrix : stage1Matrix)(s, S, g); }); })()", {"cas": cas, "fil": fil})
    bad = []
    for (t, n, g, i), h in zip(cas, out):
        montre, mots = attendu(n, g, t, True)
        noms = [int(x) for x in re.findall(r"<tr><td>.*? n(\d+)\.", h)]
        b = re.findall(r'<button type="button" id="allf" data-garde="([^"]*)" data-ligne="([^"]*)">([^<]*)</button>', h)
        if noms != list(range(1, montre + 1)) or [x[2] for x in b] != ([mots] if mots else []) or h.count("<button") != len(b) + sum(1 for k in noms if k % 3):
            bad.append((t, n, g, i, len(noms), b))
        if "<img" in h or "alert(1)>" in h:
            bad.append((t, n, g, i, "raw"))
        if b:
            json.loads(b[0][0].replace("&quot;", '"'))
    return not bad, bad[:4] or f"{len(cas)} tables"


@check("TP3 the words, the order and the wiring")
def tp3(c):
    bad, vp = [], top(c.js, "viewParcours")
    textes = "\n".join([vp, *(top(c.js, n) for n in (*PAS, "stage1Matrix", "stage1SeriesMatrix"))])
    vus = re.sub(r"(?m)//.*$", "", textes)
    if re.search(r"\btop\s*5\b|meilleure?s?\b|\bles 5 premi", vus, re.I):
        bad.append("the first five are told as the best")
    tri = 'F.slice().sort((a, b) => (b.home_academie ? 1 : 0) - (a.home_academie ? 1 : 0) || kmPos(a) - kmPos(b) || FR_COLL.compare(carteSortName(a), carteSortName(b))).slice(0, pas.montre)'
    if vp.count(tri) != 1:
        bad.append("the order of 25 December")
    phrase = re.search(r"\$\{narrow\(\) \? `(\$\{pas\.montre\} formations affichées.*?)`\n", vp, re.S)
    if not phrase:
        bad.append("the sentence of a phone")
    else:
        for fin in ("les montre toutes", "montre toutes celles dont nous avons les chiffres (${fmt(points)})"):
            if fin not in phrase.group(1):
                bad.append(("the sentence", fin))
            if len(f"Le nuage de points, à ouvrir plus haut, {fin}.".split()) > 30:
                bad.append("a long sentence")
        if "${points === F.length ? " not in phrase.group(1) or "Le nuage de points, à ouvrir plus haut, " not in phrase.group(1):
            bad.append("the cloud of points is said to show every formation without a count")
    for w in ('lierPas("allf", (v) => store.set("allFilieres", v), "table.stack", "h1");', 'lierPas("allpos", (v) => store.set("allPositions", v), "#stage3 table.stack", "#stage3 h2");',
              'pasDeListe(F.length, store.get("allPositions", false), 20, 80)', 'const allF = store.get("allFilieres", false);'):
        if vp.count(w) != 1:
            bad.append(("wiring", w[:50]))
    if vp.index("await lyP;") > vp.index("const nuage = "):
        bad.append("the points are drawn before the last wait: their clicks are lost")
    if vp.count('if (narrow() && !(drill && drill.type === el.dataset.type)) store.set("allPositions", false);') != 1:
        bad.append("another filière opens at the step of the one before")
    if c.js.count('if (narrow()) { store.set("allFilieres", false); store.set("allPositions", false); }') != 1:
        bad.append("another bac opens at the step of the lists before")
    return not bad, bad


BROWSER = r"""
const { chromium } = require("playwright");
(async () => {
  const [B, a, z, APP, seul] = [process.argv[1], process.argv[2], process.argv[3], process.argv[4], process.argv[5]];
  const b = await chromium.launch(), errs = [], out = {};
  let fini = false; process.on("unhandledRejection", (e) => { if (fini) return; console.error(e); process.exit(1); });
  const BT = { serie: "bt", spe1: "", spe2: "", mention: "b", academie: "Lille", statut: "terminale" }, BG = { serie: "bg", spe1: "MATHS", spe2: "PC", mention: "ab", academie: "Lyon", statut: "terminale" };
  const ouvre = async (large, sombre, garde, o = {}) => {
    const c = await b.newContext({ viewport: { width: large, height: 844 }, colorScheme: sombre ? "dark" : "light" }), p = await c.newPage();
    p.on("pageerror", (e) => errs.push(String(e))); p.setDefaultTimeout(60000);
    if (a) await p.route("**/app.js*", async (r) => { const s = require("fs").readFileSync(APP, "utf8"); if (!s.includes(a)) errs.push("anchor"); await r.fulfill({ contentType: "text/javascript", body: s.replace(a, () => z) }); });
    if (o.n) await p.route("**/api/journey/stage2?*", async (r) => { const x = await r.fetch({ timeout: 90000 }), d = x.ok() ? await x.json() : null; if (!d || !d.formations) return r.fulfill({ response: x }); d.formations = d.formations.filter((f) => f.zone !== "non_ouvert").slice(0, o.n); await r.fulfill({ json: d }); });
    if (o.lent) await p.route("**/api/lycees*", async (r) => { await new Promise((f) => setTimeout(f, 1500)); await r.continue(); });
    await c.addInitScript((x) => { if (sessionStorage.vu) return; sessionStorage.vu = "1"; for (const [k, v] of Object.entries(x)) localStorage.setItem(k, JSON.stringify(v)); },
      { profile: o.profil || BT, drill: o.type ? { type: o.type, label: o.type } : { type: "but service", label: "but service" }, ...garde });
    await p.goto(B + "/#/parcours"); await p.waitForSelector("#stage3 table.stack tr:nth-child(2)");
    return p;
  };
  const etat = (p) => p.evaluate(() => {
    const q = (s) => [...document.querySelectorAll(s)], t = q("table.stack"), x = document.activeElement, r = x.getBoundingClientRect(), dit = q("#stage3 p.muted.small").map((e) => e.textContent).find((s) => /affichées/.test(s)) || "";
    return { f: t[0].querySelectorAll("tr").length - 1, fb: document.getElementById("allf")?.textContent.replace(/\u00a0/g, " ") || null, p: q("#stage3 table.stack tr:not(.planb-row)").length - 1, pb: document.getElementById("allpos")?.textContent.replace(/\u00a0/g, " ") || null, dit,
      points: q("#stage3 svg.positioning [data-i]").length, cliquables: q("#stage3 svg.positioning [data-i]").filter((e) => e.onclick).length, noms: q("#stage3 table.stack tr:not(.stack-head) td:first-child > a").slice(0, 5).map((e) => e.getAttribute("href")),
      rang: x.tagName === "TR" ? [...x.parentNode.children].indexOf(x) + 1 : x.tagName, dans: x.closest?.("#stage3") ? "p" : "f", vu: r.bottom > 0 && r.top < innerHeight,
      compte: document.querySelector(".pas-compte")?.textContent || "", large: document.documentElement.scrollWidth - document.documentElement.clientWidth, bas: Math.min(99, ...q("#allf, #allpos").map((e) => e.getBoundingClientRect().height)), haut: document.documentElement.scrollHeight,
      serre: (() => { const e = document.getElementById("allf"), d = t[0].querySelector("tr:last-child td.acts button"); return e && d ? e.getBoundingClientRect().top - d.getBoundingClientRect().bottom : 99; })() };
  });
  const presse = async (p, id, touche = true) => {
    await p.evaluate((i) => { document.getElementById(i).avant = true; }, id);
    if (touche) { await p.focus("#" + id); await p.keyboard.press("Enter"); } else await p.tap?.("#" + id).catch(() => p.click("#" + id));
    await p.waitForFunction((i) => $view.dataset.rendered === "parcours" && !(document.getElementById(i) || {}).avant && document.activeElement !== document.body, id).catch(() => errs.push("press " + id));
    await p.waitForTimeout(150); return etat(p);
  };
  const scenes = {
    tours: async () => { for (const [l, s] of [[320, true], [360, false], [390, true], [390, false], [1280, false], [1280, true]]) {
      const p = await ouvre(l, s, {}), v = [await etat(p)]; for (const id of ["allf", "allpos"]) for (let i = 0; i < 3; i++) v.push(await presse(p, id));
      out[`tours ${l} ${s}`] = v; } },
    petits: async () => { for (const n of [3, 6, 7, 21, 22]) { const p = await ouvre(390, false, {}, { n }), v = [await etat(p)]; while (v.length < 4 && v[v.length - 1].pb) v.push(await presse(p, "allpos")); out[`petits ${n}`] = v; } },
    anciens: async () => { for (const l of [390, 1280]) { const p = await ouvre(l, false, { allFilieres: true, allPositions: true }), v = [await etat(p)]; v.push(await presse(p, "allf")); v.push(await presse(p, "allpos")); out[`anciens ${l}`] = v; } },
    change: async () => {
      const p = await ouvre(390, false, { allPositions: true }); const v = [await etat(p)];
      await p.evaluate(() => { const x = [...document.querySelectorAll("[data-type]")].find((e) => e.dataset.type !== "but service"); x.click(); });
      await p.waitForFunction(() => document.querySelector("#stage3 h2") && !/but service/i.test(document.querySelector("#stage3 h2").textContent) && document.querySelector("#stage3 table")); v.push(await etat(p));
      await presse(p, "allpos"); await p.locator("#oh").check(); await p.waitForTimeout(1200); v.push(await etat(p)); out.change = v; },
    tourne: async () => {
      const p = await ouvre(390, false, {}); await p.setViewportSize({ width: 844, height: 390 }); const v = [await presse(p, "allpos"), await presse(p, "allpos")];
      await p.setViewportSize({ width: 390, height: 844 }); v.push(await presse(p, "allpos")); v.push(await presse(p, "allf")); await p.setViewportSize({ width: 844, height: 390 }); v.push(await presse(p, "allf")); out.tourne = v; },
    sur: async () => { const p = await ouvre(390, false, {}, { profil: BG, type: "licence sciences juridiques" }), q = await ouvre(1280, false, {}, { profil: BG, type: "licence sciences juridiques" }); out.sur = [await etat(p), await etat(q)]; for (let i = 0; i < 3; i++) out.sur.push(await presse(p, "allf"));   // the table of the bac général has its own code
      },
    lent: async () => { const p = await ouvre(390, false, {}, { lent: true, profil: { ...BG, lycee: { uai: "0690026D", nom: "Lycée" } } }); await p.waitForTimeout(400); out.lent = [await etat(p)]; },
  };
  // two at a time: the server refuses a crowd of heavy lists (LISTE_GARDE), and this is not what is checked here
  const file = Object.entries(scenes).filter(([k]) => !seul || k === seul);
  await Promise.all([0, 1].map(async () => { for (let x; (x = file.shift());) await x[1]().catch((e) => { out[x[0] + " arrêt"] = String(e).slice(0, 300); }); }));
  console.log(JSON.stringify({ out, errs })); fini = true; await b.close();
})();
"""


def navigue(base, avant="", apres="", scene="") -> list:
    """The problems seen in the browser, empty when all is well."""
    r = nodefile.run(["node", "-e", BROWSER, base, avant, apres, str(ROOT / "suptracker/static/app.js"), scene], capture_output=True, text=True, timeout=300)
    if r.returncode:
        raise RuntimeError(r.stderr[:600])
    d = json.loads(r.stdout)
    o, bad = d["out"], [("page error", e) for e in d["errs"][:3]] + [(k, v) for k, v in d["out"].items() if k.endswith("arrêt")]

    def lit(cle, e, tel):
        """What is true of every state of the page, whatever the way there."""
        e = {**e, "dit": e["dit"].replace("\u00a0", " ")}                         # « 5 formations » never opens a line (redteam_insecables)
        total = re.fullmatch(r"(\d+) filières affichées sur (\d+)\.", e["compte"])
        if bool(e["compte"]) != bool(tel and e["fb"] and e["fb"] != "Réduire") or (e["compte"] and (not total or int(total[1]) != e["f"] or int(total[2]) <= e["f"])):
            bad.append((cle, "the number of filières", e["compte"], e["f"], e["fb"]))
        if e["large"] > 0 or e["bas"] < 44 or (tel and e["serre"] < 8):
            bad.append((cle, "layout", e["large"], e["bas"], e["serre"]))
        if e["cliquables"] != e["points"] or not e["points"]:
            bad.append((cle, "points that answer nothing", e["points"], e["cliquables"]))
        m = re.match(r"(\d+) formations affichées sur ([\d\s\u202f\u00a0]+)\. Le nuage de points, à ouvrir plus haut, (?:les montre toutes|montre toutes celles dont nous avons les chiffres \(([\d\s\u202f\u00a0]+)\))\.$", e["dit"])
        if tel and e["dit"]:
            n, trace = (int(re.sub(r"\D", "", m.group(3 if k and m.group(3) else 2))) for k in (0, 1)) if m else (0, 0)
            if not m or int(m.group(1)) != e["p"] or n <= e["p"] or e["points"] != trace or (m.group(3) and trace == n):
                bad.append((cle, "the sentence", e["dit"], e["p"], e["points"]))
        if tel and not e["dit"] and e["pb"] and e["pb"] != "Réduire":
            bad.append((cle, "no sentence"))
        if not tel and e["dit"] and e["dit"] != f"{e['p']} premières formations affichées ; le nuage de points les montre toutes.":
            bad.append((cle, "a computer's sentence", e["dit"]))

    def suite(cle, vus, veut):
        if vus != veut:
            bad.append((cle, "saw", vus, "expected", veut))

    noms = set()
    for k, v in o.items():
        if k.endswith("arrêt"):
            continue
        tel = "1280" not in k
        if k != "tourne":
            for i, e in enumerate(v):
                lit(k, e, tel and (k, i) != ("sur", 1))                      # the second state of « sur » is the computer's
        if k.startswith("tours"):
            noms.add(tuple(v[0]["noms"]))
            N, F = v[2 if tel else 1]["f"], int(re.search(r"(\d+)", v[0]["dit"].split("sur")[-1]).group(1)) if tel else 999
            suite(k, [e["f"] for e in v[:4]], [5, 15, N, 5] if tel else [15, N, 15, N])
            suite(k, [e["p"] for e in v[3:]], [5, 20, min(F, 80), 5] if tel else [20, 80, 20, 80])
            suite(k, [e["fb"] for e in v[:4]], ["Afficher 10 filières de plus", f"Afficher les {N} filières", "Réduire", "Afficher 10 filières de plus"] if tel else [f"Afficher les {N} filières", "Réduire"] * 2)
            suite(k, [e["pb"] for e in v[3:]], ["Afficher 15 formations de plus", "Afficher les 80 premières formations", "Réduire", "Afficher 15 formations de plus"] if tel
                  else ["Afficher les 80 premières formations", "Afficher les 20 premières formations"] * 2)
            suite(k, [e["rang"] for e in v[1:]], [7, 17, 6, 7, 22, 6] if tel else [17, 16, 17, 22, 21, 22])
            suite(k, [e["dans"] for e in v[1:]], list("fffppp"))
            if not all(e["vu"] for e in v[1:]):
                bad.append((k, "the row reached is out of the screen"))
        elif k.startswith("petits"):
            n = int(k.split()[1])
            suite(k, [(e["p"], e["pb"]) for e in v], {3: [(3, None)], 6: [(6, None)], 7: [(5, "Afficher 2 formations de plus"), (7, "Réduire"), (5, "Afficher 2 formations de plus"), (7, "Réduire")],
                  21: [(5, "Afficher 16 formations de plus"), (21, "Réduire")] * 2, 22: [(5, "Afficher 15 formations de plus"), (20, "Afficher les 22 formations"), (22, "Réduire"), (5, "Afficher 15 formations de plus")]}[n])
        elif k.startswith("anciens"):
            suite(k, [(e["f"] > 16, e["p"], e["fb"], e["pb"]) for e in v[:1]], [(True, 80, "Réduire", "Réduire" if tel else "Afficher les 20 premières formations")])
            suite(k, [v[1]["f"], v[2]["p"]], [5, 5] if tel else [15, 20])
        elif k == "change":
            suite(k, [v[0]["p"], v[1]["p"]], [80, 5])
            if v[2]["p"] > 20 or not (v[2]["pb"] or v[2]["p"] <= 6):
                bad.append((k, "a filter leaves a wrong step", v[2]["p"], v[2]["pb"]))
        elif k == "tourne":
            suite(k, [e["p"] for e in v[:3]] + [e["f"] for e in v[3:]], [20, 80, 5, 15, int(re.search(r"\d+", v[3]["fb"]).group())])
            # 844 px wide, the page slid sideways before this change too (142 px): not judged here, the upright phone is
            if any(not isinstance(e["rang"], int) or not e["vu"] for e in v) or v[2]["large"] > 0 or v[3]["large"] > 0:
                bad.append((k, "the place is lost", [(e["rang"], e["vu"], e["large"]) for e in v]))
        elif k == "sur":
            suite(k, v[0]["noms"], v[1]["noms"])
            N = v[3]["f"]
            suite(k, [e["f"] for e in (v[0], *v[2:])], [5, 15, N, 5])
            if N < 40:
                bad.append((k, "the whole list of the bac général", N))
            if v[0]["haut"] > 9000:                                       # 17,658 px before the three steps, 7,693 after (390 px wide, this profile)
                bad.append((k, "the page of a phone is long again", v[0]["haut"]))
    if len(noms) > 1:
        bad.append(("the first five are not the same on a phone and a computer", noms))
    if not scene and len(o) != 17:
        bad.append(("results", sorted(o)))
    return bad


@check("TP4 browser: three steps on a phone, two on a computer, the keyboard, the sentence, the odd cases")
def tp4(c):
    if not c.browser:
        return True, "skipped (run with --browser)"
    with Serveur() as base:
        bad = navigue(base)
    return not bad, bad[:6] or "17 results"


MUTANTS = (
    ("another bac keeps the whole lists", 'if (narrow()) { store.set("allFilieres", false); store.set("allPositions", false); }', ""),
    ("a phone opens on fifteen rows", "(phone ? [5, milieu] : [milieu])", "[milieu]"),
    ("a computer opens on five rows", "(phone ? [5, milieu] : [milieu])", "[5, milieu]"),
    ("one lone row is added", "n > x + (phone ? 1 : 0)", "n > x"),
    ("a computer loses its button at 16", "n > x + (phone ? 1 : 0)", "n > x + 1"),
    ("the values of before are forgotten", 'const PAS_GARDE = [false, "suite", true];', 'const PAS_GARDE = [false, "suite", "tout"];'),
    ("a phone's step read by a computer as all", "garde === true ? 1 : 0", "garde ? 1 : 0"),
    ("a damaged value breaks the list", "Math.max(0, PAS_GARDE.indexOf(garde))", "PAS_GARDE.indexOf(garde)"),
    ("a step past the end", ", paliers.length - 1);\n  const montre", ", 2);\n  const montre"),
    ("« Réduire » stays where it is", "PAS_GARDE[i + 1] : true) : false,", "PAS_GARDE[i + 1] : true) : true,"),
    ("the middle step skipped", "(phone ? PAS_GARDE[i + 1] : true) : false", "true : false"),
    ("the keyboard goes one row too far", "tr:nth-child(${montre + 2})", "tr:nth-child(${montre + 3})"),
    ("the number of the button is the total", "fmt(pas.suite - pas.montre)", "fmt(pas.suite)"),
    ("« les 5 premières »", 'pas.suite ? tout : moins}', 'pas.suite ? tout : "Afficher les 5 premières"}'),
    ("the button of small lists", "(pas.bouton ? `<button", "(true ? `<button"),
    ("more than eighty rows", "Math.min(n, max)", "n"),
    ("the names of the filières raw", "<br>${esc(typeName(f.label))}<div class=\"muted small\">${fmt(f.candidates)}", "<br>${typeName(f.label)}<div class=\"muted small\">${fmt(f.candidates)}"),
    ("the sentence always says « toutes »", '${points === F.length ? "les montre toutes"', '${true ? "les montre toutes"'),
    ("the best first", "|| kmPos(a) - kmPos(b) || FR_COLL", "|| b.taux_acces_ens - a.taux_acces_ens || FR_COLL"),
    ("the points drawn before the last wait", "  await lyP;\n", "  const nuage = 1;\n  await lyP;\n"),
    ("another filière keeps the step", 'if (narrow() && !(drill && drill.type === el.dataset.type)) store.set("allPositions", false); ', ""),
    ("« les 5 meilleures »", "formations affichées sur ${fmt(F.length)}", "meilleures formations affichées sur ${fmt(F.length)}"),
)
ATTENTE = "  await lyP;\n  if ($view.dataset.rendered !== mk) return;\n  $view.dataset.rendered = \"parcours\";\n  const nuage = s2 ? scatter(F, (f) => pin(f), memes) : \"\", points"
TROP_TOT = "  const trop = s2 ? scatter(F, (f) => pin(f), memes) : \"\";\n" + ATTENTE.replace("s2 ? scatter(F, (f) => pin(f), memes) : \"\"", "trop")
VIVANTS = (
    ("a bac général's button that does nothing", "stage1Matrix(s1, show, allF)", "stage1Matrix(s1, show, false)", "sur"),
    ("the number of filières said on a computer", "(narrow() && pas.montre < n", "(pas.montre < n", "sur"),
    ("the rows shown said to be all", "${fmt(pas.montre)} filières affichées sur ${fmt(n)}", "${fmt(n)} filières affichées sur ${fmt(n)}", "sur"),
                                                              # (name, anchor, replacement, scene)
    ("the points counted on the list", "points = nuage.split(' data-i=\"').length - 1;", "points = F.length;", "tours"),
    ("the clicks of the points lost while the lycées come", ATTENTE, TROP_TOT, "lent"),
    ("the focus on the button", "`${table} ${b.dataset.ligne}`", "`#${id}`", "tours"),
    ("the last row kept looked for by its number", ': "tr:last-child"', ': `tr:nth-child(${phone ? 6 : milieu + 1})`', "tourne"),
    ("the computer's sentence on a phone", "`<p class=\"muted small\">${narrow() ? ", "`<p class=\"muted small\">${false ? ", "tours"),
    ("another filière opens at eighty rows", 'store.set("allPositions", false); store', "store", "change"),
    ("one lone formation added", "n > x + (phone ? 1 : 0)", "n > x", "petits"),
    ("the values of before read as five", 'const PAS_GARDE = [false, "suite", true];', 'const PAS_GARDE = [false, "suite", "tout"];', "anciens"),
)


@check("TP5 mutants: every seeded bug is caught (--browser adds the page's own)")
def tp5(c):
    vrai, survivent = c.js, []
    for nom, a, z in MUTANTS:
        if vrai.count(a) != 1 or a == z:
            survivent.append(f"{nom} (anchor {vrai.count(a)})")
            continue
        c.js = vrai.replace(a, z)
        try:
            if tp1(c)[0] and tp2(c)[0] and tp3(c)[0]:
                survivent.append(nom)
        except Exception:  # noqa: BLE001 (a page that no longer runs is a bug seen)
            pass
    c.js = vrai
    n = len(MUTANTS)
    if c.browser:
        n += len(VIVANTS)
        with Serveur() as base:
            for nom, a, z, scene in VIVANTS:
                if vrai.count(a) != 1:
                    survivent.append(f"{nom} (anchor {vrai.count(a)})")
                    continue
                vus = navigue(base, a, z, scene)
                if all(x[0] == "page error" or str(x[0]).endswith("arrêt") for x in vus):      # a scene that only stopped has proved nothing
                    survivent.append(nom)
    return not survivent, f"{n - len(survivent)}/{n} caught; missed {survivent}{'' if c.browser else '; the browser' + chr(39) + 's own skipped'}"


def run(browser: bool = False) -> list[dict]:
    c, out = Ctx(browser), []
    for name, fn in CHECKS:
        try:
            ok, info = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, info = False, f"{type(e).__name__}: {e}"
        out.append({"check": name, "ok": bool(ok), "detail": str(info)})
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--browser", action="store_true")
    res = run(ap.parse_args().browser)
    for r in res:
        print("PASS" if r["ok"] else "FAIL", r["check"], "—", r["detail"][:1800])
    print(f"{sum(r['ok'] for r in res)}/{len(res)} checks passed")
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    sys.exit(main())
