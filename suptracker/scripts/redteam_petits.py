"""Red team of sprint 10, four small defects of audit 14 (30 December 2026).

PT1 the comparator's answer: a code no longer published is named, the others are the bytes they were; only unknown codes: 404; an answer
    whose codes are all known has not one byte more; another refusal is never swallowed
PT2 a stored profile without a mention nor an average is no profile, and the form keeps the rest of it, without a mention made up
PT3 (--browser) a phone: the comparator shows the known formations, tells the other one by its title (its number when
    this browser never knew it) and removes it on request only; the title is kept where a formation is added, erased with it; words after the
    number of a formation or the name of a diploma change nothing; 200 letters without a space never widen a page; no JS error
PT5 the title kept by the comparator is short, cut at a word with « … », and its establishment whole, on every formation of the last campaign
PT4 mutants: each seeded bug is caught (those only a browser sees with --browser)
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import nodefile  # noqa: E402
from redteam_chiffres import top  # noqa: E402

APP = ROOT / "suptracker" / "static" / "app.js"
CSS = ROOT / "suptracker" / "static" / "style.css"
INCONNU = "999999999"
NOMS = {"9220": "Licence - Droit, Université Paris Panthéon Assas",
        "6888": "BUT - Informatique, Institut universitaire de technologie de Lille - Université de Lille"}
CHECKS = []


def check(name):
    return lambda fn: CHECKS.append((name, fn)) or fn


class Ctx:
    def __init__(self, browser: bool = False):
        self.browser, self.js, self.css = browser, APP.read_text(encoding="utf-8"), CSS.read_text(encoding="utf-8")


def compare(api, client) -> list:
    """The answer to a list, whatever its order, against the answer to each code alone."""
    bad, connus = [], [str(r[0]) for r in api._con().cursor().execute(
        "SELECT cod_aff_form FROM core.formation_year WHERE session = (SELECT max(session) FROM core.formation_year) ORDER BY cod_aff_form LIMIT 2").fetchall()]
    lit = lambda ids: client.get("/api/compare", params={"ids": ",".join(ids)})  # noqa: E731
    seuls = {c: lit([c]).content[len(b'{"formations":['):-2] for c in connus}
    if lit(connus).content != b'{"formations":[' + b",".join(seuls[c] for c in connus) + b"]}":
        bad.append("known codes only: another answer")
    for ids in ([connus[0], INCONNU, connus[1]], [INCONNU, connus[1], connus[0]], [connus[0], INCONNU, connus[1]]):
        r, bons = lit(ids), [c for c in ids if c != INCONNU]
        if r.status_code != 200 or r.content != b'{"formations":[' + b",".join(seuls[c] for c in bons) + b'],"absents":["' + INCONNU.encode() + b'"]}':
            bad.append(f"one unknown code: {r.status_code}")
    if lit([INCONNU]).status_code != 404 or lit([INCONNU, "999999998"]).status_code != 404:
        bad.append("unknown codes only: not a 404")
    vrai = api._compare_item

    def refus(c, session):
        raise api.HTTPException(503, "occupé")
    api._compare_item, garde = refus, api.COMPARE_GARDE.peek
    api.COMPARE_GARDE.peek = lambda *a: None
    try:
        if lit(connus[:1]).status_code != 503:
            bad.append("another refusal swallowed")
    finally:
        api._compare_item, api.COMPARE_GARDE.peek = vrai, garde
    return bad


@check("PT1 the comparator's answer: the unknown code named, the others as they were")
def pt1(c):
    from fastapi.testclient import TestClient
    from suptracker import api
    import suptracker.api_formations as AF

    class Vue:      # the module that holds the names the route reads
        def __getattr__(self, k):
            return getattr(AF, k)

        def __setattr__(self, k, v):
            setattr(AF, k, v)
    with TestClient(api.app) as client:
        bad = compare(Vue(), client)
    return not bad, bad


PROFILS = [({"serie": "bt"}, False, True), ({"serie": "bt", "mention": None}, False, True), ({"serie": "bg", "spe1": "MATHS", "spe2": "SES"}, False, True),
           ({"serie": "bt", "moyenne": 13.4}, True, False), ({"serie": "bt", "mention": "ab"}, True, False), ({"statut": "reorientation"}, True, False),
           ({"serie": "bg", "spe1": "MATHS"}, False, False), (None, False, False), ("bt", False, False)]


def profils(js: str) -> list:
    prog = "\n".join(["const MENTION_CODES = ['rattrapage', 'sansmention', 'ab', 'b', 'tb', 'tbf'];",
                      "const validMoyenne = (m) => (typeof m === 'number' && m >= 0 && m <= 20 ? m : null);",
                      "let S = {}; const lsStore = () => ({ getItem: () => S.v, setItem: () => { throw new Error('written'); } });",
                      top(js, "SPE_CODE"), top(js, "profileOk"), top(js, "profilSansMention"),
                      f"console.log(JSON.stringify({json.dumps([p for p, _, _ in PROFILS])}.map((p) => {{ S.v = JSON.stringify(p); return [profileOk(p), profilSansMention()]; }})));"])
    r = nodefile.run(["node", "-e", prog], capture_output=True, text=True, timeout=60)
    if r.returncode:
        return [r.stderr[-200:]]
    bad = []
    for (p, ok, garde), (o, d) in zip(PROFILS, json.loads(r.stdout)):
        if o is not ok or d != ({**p, "mention": "", "moyenne": None} if garde else None):
            bad.append((p, o, d))
    return bad


@check("PT2 no mention, no average: no profile; the form keeps the rest, without a mention made up")
def pt2(c):
    bad = profils(c.js)
    if "let draft = profilSansMention()," not in c.js:
        bad.append("the form does not start from it")
    return not bad, bad


def titres(js: str) -> list:
    """Every formation's title as the page writes it, cut or not, against the rule written again here."""
    import duckdb
    from suptracker import config
    with duckdb.connect(str(config.DB_PATH), read_only=True) as con:
        lignes = [list(r) for r in con.execute("SELECT DISTINCT lib_for_voe_ins, g_ea_lib_vx FROM core.formation_year WHERE session = "
                                              "(SELECT max(session) FROM core.formation_year) AND lib_for_voe_ins IS NOT NULL AND g_ea_lib_vx IS NOT NULL").fetchall()]
    prog = "\n".join([*(top(js, n) for n in ("foldText", "TITRE_PREFIXES", "TITRE_SIGLES", "TITRE_DOMAINES", "TITRE_VIDES", "titreMots", "titreCourt", "basketNom")),
                      "const L = JSON.parse(require('fs').readFileSync(0, 'utf8')); console.log(JSON.stringify(L.map(([f, e]) => [titreCourt(f), basketNom(f, e)])));"])
    r = nodefile.run(["node", "-e", prog], input=json.dumps(lignes), capture_output=True, text=True, timeout=60)
    if r.returncode:
        return ["crash " + " ".join(r.stderr.split())[:300]]
    bad, coupes = [], 0
    for (_, etab), (entier, dit) in zip(lignes, json.loads(r.stdout)):
        titre = dit[:-len(etab) - 2]
        if not dit.endswith(", " + etab) or len(dit) > 300:
            bad.append(("establishment", dit[-80:]))
        elif len(entier) <= 90 and titre != entier:
            bad.append(("a short title changed", titre[:80]))
        elif len(entier) > 90:
            coupes += 1
            debut = titre[:-1]
            if titre[-1:] != "…" or len(titre) > 91 or len(titre) < 30 or not entier.startswith(debut) or entier[len(debut)].isalnum():
                bad.append(("cut", titre))
    if not coupes:
        bad.append("no long title met")
    return bad


@check("PT5 the comparator's title: short, cut at a word, the establishment whole")
def pt5(c):
    bad = titres(c.js)
    if "String(n[c]).slice(0, 300)" not in c.js:
        bad.append("another bound for what is stored")
    return not bad, bad[:4]


TITRES = [
    ("a long title cut inside a word", '.replace(/[\\s,;:(/-]+\\S*$/, "")}…`', '}…`'),
    ("cut without saying so", '\\S*$/, "")}…` : t', '\\S*$/, "")}` : t'),
    ("the title never cut", "t.length > 90 ?", "t.length > 9000 ?"),
    ("the establishment left out", ": t, etab].filter", ": t].filter"),
]


PROG = r"""
const { chromium } = require("playwright");
(async () => {
  const [B, a, z, feuille, partie] = process.argv.slice(1), fait = (x) => !partie || partie === x, b = await chromium.launch(), errs = [], o = {};
  const c = await b.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true }), p = await c.newPage(); p.setDefaultTimeout(30000);
  p.on("pageerror", (e) => errs.push(String(e)));
  if (a) await p.route(feuille ? "**/style.css*" : "**/app.js*", async (r) => { const s = await (await r.fetch()).text(); if (!s.includes(a)) errs.push("anchor"); await r.fulfill({ contentType: feuille ? "text/css" : "text/javascript", body: s.replace(a, () => z) }); });
  const NOM = "Licence <b>Droit</b>, Université d'essai", X = "x".repeat(200), appels = []; p.on("request", (r) => appels.push(decodeURIComponent(r.url())));
  const va = async (h) => { await p.goto("about:blank"); appels.length = 0; await p.goto(B + "/#/" + h); };
  const large = () => p.evaluate(() => [innerWidth, document.documentElement.scrollWidth]);
  await p.goto(B + "/#/aide"); await p.waitForSelector("#view h1");
  if (fait("comparer")) {
    await p.evaluate(() => localStorage.setItem("basket", '["9220","999999999","6888"]')); await va("compare"); await p.waitForSelector("table.cmp"); o.numero = await p.textContent("#cmp-partis p").catch(() => ""); o.noms = await p.evaluate(() => localStorage.basketNoms || "");
    await p.evaluate((n) => localStorage.setItem("basketNoms", JSON.stringify({ ...JSON.parse(localStorage.basketNoms || "{}"), 999999999: n, 12: "partie" })), NOM); await va("compare"); await p.waitForSelector("table.cmp");
    o.comparer = await p.evaluate(() => { const w = document.getElementById("cmp-partis"), k = w && w.querySelector("button").getBoundingClientRect(); return { cols: document.querySelectorAll("table.cmp [data-rm]").length, texte: w && w.textContent.replace(/\s+/g, " ").trim(), haut: k && k.height, garde: localStorage.basket }; });
    if (o.comparer.texte) { await p.click("#cmp-retirer"); await p.waitForFunction(() => !document.getElementById("cmp-partis") && document.querySelector("#view h1"), null, { timeout: 5000 }).catch(() => 0); await p.waitForTimeout(400);
      o.apres = await p.evaluate(() => [localStorage.basket, Object.keys(JSON.parse(localStorage.basketNoms || "{}")).sort().join(), document.activeElement.tagName, document.getElementById("sr-status").textContent]); }
    await p.evaluate(() => localStorage.setItem("basket", '["999999999"]')); await va("compare"); await p.waitForSelector("#cmp-vider"); o.seul = await p.textContent("#view .warn");
    await p.evaluate(() => localStorage.setItem("basket", '["999999999","999999998"]')); await va("compare"); await p.waitForSelector("#cmp-vider"); o.aucune = await p.textContent("#view .warn");
    // the title is kept where the student adds the formation: on its page, on a card of the search
    await p.evaluate(() => { localStorage.setItem("basket", "[]"); localStorage.removeItem("basketNoms"); }); await va("f/6888"); await p.waitForSelector("#bask"); await p.click("#bask"); await p.waitForTimeout(900);
    await va("s/licence%20droit"); await p.waitForSelector("#carte-items [data-cmp]", { state: "attached" }); await p.waitForTimeout(900);
    o.carte = await p.evaluate(() => { const b = document.querySelector("#carte-items [data-cmp][data-nom]"), r = [b.dataset.cmp, b.dataset.nom]; b.click(); return r; }); await p.waitForTimeout(400);
    o.ajout = await p.evaluate(() => JSON.parse(localStorage.basketNoms || "{}"));
    await p.evaluate(() => { localStorage.setItem("basket", "[]"); localStorage.removeItem("basketNoms"); });
  }
  if (fait("profil")) {
    await p.evaluate(() => localStorage.setItem("profile", '{"serie":"bt","academie":"Lyon"}')); await va("profil"); await p.waitForSelector("#pf"); await p.waitForTimeout(500);
    o.profil = await p.evaluate(() => { const f = document.getElementById("pf"); return [f.elements.serie.value, f.elements.academie.value, f.elements.mention.value, localStorage.profile, /mention assez bien/.test(document.body.innerText)]; });
    await p.evaluate(() => localStorage.setItem("profile", '{"serie":"bg","spe1":"MATHS","spe2":"NSI","academie":"Lyon","statut":"reorientation"}')); await va("profil"); await p.waitForSelector("#pf"); await p.waitForTimeout(500);
    await p.evaluate(() => { const e = document.querySelector('#pf [name="statut"][value="terminale"]'), s = document.querySelector('#pf select[name="statut"]'); if (e) e.click(); else { s.value = "terminale"; s.dispatchEvent(new Event("change", { bubbles: true })); } }); await p.waitForTimeout(900);
    o.retour = await p.evaluate(() => { const f = document.getElementById("pf").elements; return ["spe1", "spe2", "academie", "mention"].map((k) => f[k] && f[k].value); });
    await p.evaluate(() => localStorage.setItem("profile", '{"serie":"bt","academie":"Lyon"}')); await va("parcours"); await p.waitForTimeout(1200); o.requetes = appels.filter((u) => /mention=ab/.test(u)).length;
    await p.evaluate(() => localStorage.removeItem("profile"));
  }
  if (fait("adresse")) {
    o.adresse = [];
    for (const mot of ["licence-droit", "un texte", "2024&x=1", X]) { await va("f/9220/" + encodeURIComponent(mot)); await p.waitForSelector(".sum-tile"); const f = appels.filter((u) => /\/api\/formation\/9220(\?|$)/.test(u));
      o.adresse.push([f.length, f.some((u) => /session/.test(u)), await p.locator(".fhead-old").count(), ...(await large())]); }
    await va("f/9220/2024"); await p.waitForSelector(".sum-tile"); o.annee = appels.some((u) => /\/api\/formation\/9220\?session=2024/.test(u));
    await va("f/9220/1999"); await p.waitForSelector(".sum-tile"); o.vieux = await p.locator(".fhead-old").count();
  }
  if (fait("diplome")) {
    o.diplome = [];
    for (const h of ["diplome/licence/droit", "diplome/licence/droit/abc", "diplome/licence/droit/", "diplomes/abc", "diplomes"]) { await va(h); await p.waitForSelector("[data-seo]", { timeout: 8000 }).catch(() => 0); o.diplome.push(await p.locator("[data-seo]").count()); }
    // the student leaves while the diploma is on its way, for a page whose address starts the same
    await p.route("**/api/diplome/licence/droit", async (r) => { await new Promise((k) => setTimeout(k, 1500)); await r.continue().catch(() => 0); });
    await va("diplome/licence/droit"); await p.waitForTimeout(400); await p.evaluate(() => { routeSeq = undefined; history.replaceState(null, "", "#/diplome/licence/droit-x"); }); await p.waitForTimeout(2200);
    o.parti = await p.locator('[data-seo="diplome"]').count(); await p.unroute("**/api/diplome/licence/droit");
  }
  if (fait("long")) {
    o.long = {};
    await va("carte"); await p.waitForSelector("#cs-lieu", { state: "attached" }); await p.evaluate(() => { for (let d = document.getElementById("cs-lieu").closest("details"); d; d = d.parentElement.closest("details")) d.open = true; });
    await p.fill("#cs-lieu", X); await p.press("#cs-lieu", "Enter"); await p.waitForFunction((x) => document.getElementById("view").textContent.includes(x), X, { timeout: 8000 }).catch(() => 0); await p.waitForTimeout(500); o.long.lieu = [...(await large()), await p.evaluate((x) => document.getElementById("view").textContent.includes(x), X)];
    await va("portes-ouvertes"); await p.waitForSelector("#po-q", { state: "attached" }); await p.evaluate(() => { for (let d = document.getElementById("po-q").closest("details"); d; d = d.parentElement.closest("details")) d.open = true; });
    await p.fill("#po-q", X); await p.waitForTimeout(1500); o.long.jpo = [...(await large()), await p.evaluate((x) => document.getElementById("view").textContent.includes(x), X)];
  }
  console.log(JSON.stringify({ o, errs })); await b.close(); process.exit(0);
})().catch((e) => { console.error(e); process.exit(1); });
"""
PHRASE = "Une formation de votre comparateur (Licence <b>Droit</b>, Université d'essai) n'est plus publiée : elle n'est pas dans ce tableau. La retirer du comparateur"


def navigateur(base: str, a: str = "", z: str = "", feuille: str = "", partie: str = "") -> list:
    r = nodefile.run(["node", "-e", PROG, base, a, z, feuille, partie], capture_output=True, text=True, timeout=200)
    if r.returncode:
        return [("crash", r.stderr[-300:])]
    d = json.loads(r.stdout)
    o, bad = d["o"], [("JS", e) for e in d["errs"][:2]]
    if "comparer" in o:
        k = o["comparer"]
        if k["cols"] != 2 or k["texte"] != PHRASE or (k["haut"] or 0) < 44 or k["garde"] != f'["9220","{INCONNU}","6888"]':
            bad.append(("comparer", k))
        if o.get("apres") != ['["9220","6888"]', "6888,9220", "H1", "Formation retirée de votre comparateur"]:
            bad.append(("retirer", o.get("apres")))
        if f"(n°\u00a0{INCONNU})" not in o["numero"]:
            bad.append(("no title: its number", o["numero"]))
        if json.loads(o["noms"] or "{}") != NOMS:
            bad.append(("the titles of the others", o["noms"]))
        o["aucune"], o["seul"] = (o[k].replace("\u00a0", " ") for k in ("aucune", "seul"))      # the page glues its French spaces (redteam_insecables)
        if o["aucune"] != "Les formations de votre comparateur ne sont plus publiées : il n'y a rien à afficher.":
            bad.append(("aucune", o["aucune"]))
        if o["ajout"] != {"6888": NOMS["6888"], o["carte"][0]: o["carte"][1]}:
            bad.append(("the title kept when added", o["ajout"], o["carte"]))
        if o["seul"] != "La formation de votre comparateur n'est plus publiée : il n'y a rien à afficher.":
            bad.append(("seul", o["seul"]))
    if "profil" in o and (o["profil"] != ["bt", "Lyon", "", '{"serie":"bt","academie":"Lyon"}', False] or o["requetes"]):
        bad.append(("profil", o["profil"], o["requetes"]))
    if "retour" in o and o["retour"] != ["MATHS", "NSI", "Lyon", ""]:
        bad.append(("back to terminale", o["retour"]))
    if "adresse" in o:
        if any(x != [1, False, 0, 390, 390] for x in o["adresse"]):
            bad.append(("adresse", o["adresse"]))
        if not o["annee"] or not o["vieux"]:
            bad.append(("campagne", o["annee"], o["vieux"]))
    if "diplome" in o and (o["diplome"] != [1] * 5 or o["parti"]):
        bad.append(("diplome", o["diplome"], o["parti"]))
    if "long" in o and any(x != [390, 390, True] for x in o["long"].values()):
        bad.append(("long", o["long"]))
    if not partie and set(o) != {"comparer", "apres", "seul", "numero", "noms", "aucune", "carte", "ajout", "profil", "retour", "requetes", "adresse", "annee", "vieux", "diplome", "parti", "long"}:
        bad.append(("a part not read", sorted(o)))
    return bad


@check("PT3 (--browser): comparator, profile, addresses and long words on a phone")
def pt3(c):
    if not c.browser:
        return True, "skipped: --browser"
    from redteam_focus_page import Serveur
    with Serveur() as base:
        bad = navigateur(base)
    return not bad, bad[:5]


MUTANTS = [
    ("no mention accepted again", "if (!MENTION_CODES.includes(p.mention) && validMoyenne", "if (p.mention !== undefined && !MENTION_CODES.includes(p.mention) && validMoyenne"),
    ("the average ignored", "if (!MENTION_CODES.includes(p.mention) && validMoyenne(p.moyenne) === null) return false;", "if (!MENTION_CODES.includes(p.mention)) return false;"),
    ("a mention made up in the form", '{ ...p, mention: "", moyenne: null }', '{ ...p, mention: "ab", moyenne: null }'),
    ("the form opened from a broken profile", 'profileOk({ ...p, mention: "ab" }) ?', "true ?"),
]
CSS_REGLE = ".warn, .info, .po-fsum, .po-empty { overflow-wrap: anywhere; }"
VIVANTS = [
    ("the title as raw HTML", "esc(noms[c] || `n°\\u00a0${c}`)", "(noms[c] || `n°\\u00a0${c}`)", "", "comparer"),
    ("the number instead of the title", "esc(noms[c] || `n°", "esc(`n°", "", "comparer"),
    ("the titles never kept on the page", "  basket.nomme(Object.fromEntries(F.map(", "  void (Object.fromEntries(F.map(", "", "comparer"),
    ("the title of a formation taken out stays", "this.get().filter((c) => n[c])", "Object.keys(n).filter((c) => n[c])", "", "comparer"),
    ("not kept from the formation's page", " basket.nomme({ [r.cod_aff_form]: basketNom(r.lib_for_voe_ins, r.g_ea_lib_vx) });", "", "", "comparer"),
    ("not kept from a card", "  if (nom) basket.nomme({ [cod]: nom });\n", "", "", "comparer"),
    ("the button empties the comparator", "basket.set(basket.get().filter((c) => !partis.includes(c)));", "basket.set([]);", "", "comparer"),
    ("removed without asking", "  const ret = document.getElementById(\"cmp-retirer\");\n", "  basket.set(basket.get().filter((c) => !partis.includes(c)));\n  const ret = document.getElementById(\"cmp-retirer\");\n", "", "comparer"),
    ("the unknown code not said", "const avis = !partis.length ?", "const avis = true ?", "", "comparer"),
    ("the words after the number read as a campaign", '  if (!/^\\d{4}$/.test(session || "")) session = "";', "", "", "adresse"),
    ("a campaign not anchored", '/^\\d{4}$/.test(session || "")', '/\\d{4}/.test(session || "")', "", "adresse"),
    ("every campaign dropped", 'if (!/^\\d{4}$/.test(session || "")) session = "";', 'session = "";', "", "adresse"),
    ("the diploma's exact address again", "!`${location.hash.slice(1)}/`.startsWith(`/diplome/${key}/`)", "location.hash !== `#/diplome/${key}`", "", "diplome"),
    ("another diploma that starts the same", ".startsWith(`/diplome/${key}/`)", ".startsWith(`/diplome/${key}`)", "", "diplome"),
    ("the list of diplomas' exact address again", "/^#\\/diplomes(\\/|$)/", "/^#\\/diplomes\\/?$/", "", "diplome"),
    ("the profile's form starts empty", "let draft = profilSansMention(),", "let draft = null,", "", "profil"),
    ("back to terminale empties the form", " draft = profilSansMention(); }", " }", "", "profil"),
    ("long words: no rule", CSS_REGLE, "", "css", "long"),
    ("long words: a warning left out", CSS_REGLE, CSS_REGLE.replace(".warn, ", ""), "css", "long"),
    ("long words: the open days left out", CSS_REGLE, CSS_REGLE.replace(", .po-fsum, .po-empty", ""), "css", "long"),
    ("long words: break-word", CSS_REGLE, CSS_REGLE.replace("anywhere", "break-word"), "css", "long"),
]


def serveur_mutants() -> tuple[int, list]:
    """The same answer with a bug in it: the function compiled again in memory, on the application that serves."""
    from fastapi.testclient import TestClient
    from suptracker import api
    import suptracker.api_formations as AF
    import inspect
    src, vrai, manque = inspect.getsource(AF._compare_answer), AF._compare_answer, []
    bugs = [("the first unknown code hides the rest", "                    absents.append(c)\n                    continue\n", "                    raise\n"),
            ("not named", "                    absents.append(c)\n", ""),
            ("always one key more", ' if absents else b""', ""),
            ("every refusal swallowed", "                    if e.status_code != 404:\n                        raise\n", ""),
            ("an empty table instead of a 404", "        if absents and not out:\n", "        if False:\n")]
    with TestClient(api.app) as client:
        for nom, a, z in bugs:
            if src.count(a) != 1:
                manque.append(f"{nom} ({src.count(a)})")
                continue
            exec(compile(src.replace(a, z), "mutant", "exec"), AF.__dict__)      # noqa: S102  in memory only
            try:
                if not compare(AF, client):
                    manque.append(nom)
            finally:
                AF._compare_answer = vrai
    return len(bugs), manque


@check("PT4 mutants: each seeded bug is caught (--browser for what only it sees)")
def pt4(c):
    n, manque = serveur_mutants()
    n += len(MUTANTS) + len(TITRES)
    for nom, a, z in TITRES:
        vu = titres(c.js.replace(a, z)) if c.js.count(a) == 1 else []
        if not vu or isinstance(vu[0], str):
            manque.append(f"{nom} ({c.js.count(a)}) {vu[:1]}")
    manque += [f"{nom} ({c.js.count(a)})" for nom, a, z in MUTANTS if c.js.count(a) != 1 or not profils(c.js.replace(a, z))]
    manque += [f"{nom} (anchor)" for nom, a, _, f, _ in VIVANTS if (c.css if f else c.js).count(a) != 1]
    if c.browser:
        from redteam_focus_page import Serveur
        n += len(VIVANTS)
        with Serveur() as base:
            for nom, a, z, feuille, partie in VIVANTS:
                bad = navigateur(base, a, z, feuille, partie)
                if not bad or any(x[0] in ("crash", "JS") for x in bad):
                    manque.append(f"{nom} {bad[:1]}")
    vus = "" if c.browser else f"; {len(VIVANTS)} more skipped: --browser"
    return not manque, f"{n - len(manque)}/{n} caught{vus}; missed {manque}"


def run(real: bool = False, browser: bool = False, checks: set | None = None) -> list[dict]:
    c, out = Ctx(browser), []
    for name, fn in CHECKS:
        if checks and name.split()[0] not in checks:
            continue
        try:
            ok, d = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, d = False, f"{type(e).__name__}: {e}"
        out.append({"check": name, "ok": bool(ok), "detail": str(d)})
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--browser", action="store_true")
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--checks", default="")
    a = ap.parse_args()
    res = run(browser=a.browser, checks=set(filter(None, a.checks.split(","))) or None)
    for r in res:
        print("PASS" if r["ok"] else "FAIL", r["check"], "\n      ", r["detail"][:1500])
    sys.exit(0 if all(r["ok"] for r in res) else 1)
