"""Red team of the names on « Où je me situe » (31 December 2026): each row says WHICH formation it is, as its search card does.

    python scripts/redteam_situe_noms.py [--db data/suptracker.duckdb] [--real] [--browser]

SN1 the server names a row by the plain definition written again here: title, mention the title does not say, parcours, fee-charging kind
SN2 the page, run in Node on hostile rows: escaped everywhere, the parcours kept, the Parcoursup number exactly when two rows read the same,
    the card's own words for the fee, a button's accessible name that starts with its visible words
SN2b the whole row of the table, cut out of the page and run on the same rows: escaped, nothing hidden, the badge for a bac général only
SN3 the page: the same names in the table, the chart and both buttons; « bacheliers généraux » only for a bac général; the order of the list, the
    formations kept and the closed ones untouched
SN4 real: every served row is its search card (title, mention, parcours, fee) and the ministry's contract; no formation of the filière is missing,
    fee-charging or not (the list is read again in the warehouse); no two rows of a filière read the same; before and after, for six profiles
SN5 browser: the real page, bac général, techno and pro, wide and phone: no two rows alike, the fee marks, no page wider than its screen
SN6 mutants, in memory
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import nodefile  # noqa: E402
from jstext import app_js  # noqa: E402
from suptracker import carte as CA  # noqa: E402

CHECKS: list = []
PAYANTS = {"Privé hors contrat", "Privé enseignement supérieur"}      # the owner's rule of Plan B, written apart from the code
PROFILS = (("bg", "HGGSP+SES", "sansmention", "Lille"), ("bg", "MATHS+PC", "ab", "Lyon"), ("bg", "HLP+LLCER", "b", "Paris"),
           ("bg", "PC+SVT", "tb", "Toulouse"), ("bt", None, "ab", "Lille"), ("bp", None, "ab", "Rennes"))
FONCTIONS = ("situeMention", "situeTitre", "SITUE_MOTS", "situeMots", "situeCle", "situeMemes", "situeNumero", "situePayant", "situeFrais", "situeNomHtml", "situeBouton")
SOCLE = ("esc", "foldText", "titreCourt", "titreHtml", "carteMentionTail", "nomDe", "STATUT_LABEL", "PAID_HELP", "TITRE_PREFIXES", "TITRE_SIGLES",
         "TITRE_DOMAINES", "TITRE_VIDES", "titreMots")


def check(name):
    def deco(fn):
        CHECKS.append((name, fn))
        return fn
    return deco


class Ctx:
    def __init__(self, db=None, real=False, browser=False):
        self.db, self.real, self.browser = db, real, browser
        self.js, self.nom = app_js(), CA.nom_carte


def corps(js: str, nom: str) -> str:
    m = re.search(r"^(?:async )?function " + nom + r"\(|^const " + nom + r" = ", js, re.M)
    if not m:
        raise LookupError(nom)
    fin = re.search(r"^(?:async )?function |^const |^let |^// ", js[m.end():], re.M)
    return js[m.start():m.end() + (fin.start() if fin else 0)]


def node(js: str, rows: list, suite: str):
    """`suite` (an expression over `F`) on the page's own functions."""
    src = "\n".join(corps(js, n) for n in SOCLE + FONCTIONS)
    prog = 'const fraisBadge = (c) => `<i data-frais="${esc(c)}"></i>`;\n' + src + '\nconst F = JSON.parse(require("fs").readFileSync(process.argv[2], "utf8"));\nconsole.log(JSON.stringify((' + suite + ")));"
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "p.js").write_text(prog, encoding="utf-8")
        (Path(d) / "f.json").write_text(json.dumps(rows), encoding="utf-8")
        r = nodefile.run(["node", str(Path(d) / "p.js"), str(Path(d) / "f.json")], capture_output=True, text=True, timeout=120)
    if r.returncode:
        raise RuntimeError(r.stderr[-400:])
    return json.loads(r.stdout)


# ---------------------------------------------------------------- the server
def ligne(**k) -> dict:
    return {"cod_aff_form": "1", "etablissement": "Université X", "formation": "Licence - Droit", "filiere": "Droit", "complement": None, "detail_forma": None,
            "fili": "Licence", "form_lib_voe_acc": "Licence - Sciences juridiques", "contrat_etab": "Public", "apprentissage": False, "ville": "Lille", **k}


SERVEUR = (
    (ligne(), {"formation": "Licence - Droit"}),
    (ligne(filiere="Sciences juridiques"), {"formation": "Licence - Droit", "mention": "Sciences juridiques"}),
    (ligne(filiere="DROIT"), {"formation": "Licence - Droit"}),
    (ligne(complement="Parcours franco-allemand"), {"formation": "Licence - Droit", "precision": "Parcours franco-allemand"}),
    (ligne(formation="Licence - Droit - Parcours franco-allemand", complement="Parcours franco-allemand"), {"formation": "Licence - Droit - Parcours franco-allemand"}),
    (ligne(contrat_etab="Privé hors contrat"), {"formation": "Licence - Droit", "statut": "prive"}),
    (ligne(contrat_etab="Privé enseignement supérieur"), {"formation": "Licence - Droit", "statut": "prive"}),
    (ligne(contrat_etab="Privé enseignement supérieur", apprentissage=True), {"formation": "Licence - Droit"}),
    (ligne(contrat_etab="Privé sous contrat d'association"), {"formation": "Licence - Droit"}),
    (ligne(contrat_etab=None), {"formation": "Licence - Droit"}),
    (ligne(formation=None), {"formation": "Droit"}),
    (ligne(formation="Licence - <img src=x>"), {"formation": "Licence - <img src=x>", "mention": "Droit"}),
)


@check("SN1 the server names each row by the plain definition, and sends only what would be printed")
def sn1(c):
    bad = []
    for f, attendu in SERVEUR:
        avant = dict(f)
        got = c.nom(f)
        if got != attendu or f != avant:
            bad.append((f["formation"], f["contrat_etab"], got))
    return not bad, bad


# ---------------------------------------------------------------- the page, in Node
MAL = '<img src=x onerror="alert(1)">'
PAGE_LIGNES = [
    {"cod_aff_form": "11", "etablissement": "Fac", "ville": "Lille", "formation": "Licence - Droit - Parcours A"},
    {"cod_aff_form": "12", "etablissement": "Fac", "ville": "Lille", "formation": "Licence - Droit - Parcours B", "statut": "prive"},
    {"cod_aff_form": "13", "etablissement": "Fac", "ville": "Lille", "formation": "Licence - Droit", "precision": "Site nord"},
    {"cod_aff_form": "14", "etablissement": "Fac", "ville": "Lille", "formation": "Licence - Droit", "precision": "Site sud"},
    {"cod_aff_form": "15", "etablissement": "Fac", "ville": "Lens", "formation": "Licence - Droit"},
    {"cod_aff_form": "16", "etablissement": "École", "ville": "Lens", "formation": "BTS - Services - Banque"},
    {"cod_aff_form": "17", "etablissement": "École", "ville": "Lens", "formation": "BTS - Services - Banque"},
    {"cod_aff_form": "18", "etablissement": "École", "ville": "Arras", "formation": "BTS - Services - Banque"},
    {"cod_aff_form": "19", "etablissement": "École", "ville": "Arras", "formation": "Licence - Portail", "mention": "Droit"},
    {"cod_aff_form": MAL, "etablissement": MAL, "ville": MAL, "formation": MAL, "mention": MAL + "m", "precision": MAL, "statut": "prive"},
    {"cod_aff_form": MAL + "2", "etablissement": MAL, "ville": MAL, "formation": MAL, "mention": MAL + "m", "precision": MAL, "statut": "prive"},
]
SUITE = """(() => { const m = situeMemes(F); return F.map((f) => ({ nom: situeNomHtml(f, m), frais: situeFrais(f), mots: situeMots(f), num: situeNumero(f, m), payant: situePayant(f),
  b: situeBouton(f, m, "ajouter à mes vœux") })); })()"""


def texte(html: str) -> str:
    import html as H
    return H.unescape(re.sub(r"<[^>]*>", " ", html))


@check("SN2 the page on hostile rows: escaped, told apart, the number only when two rows read the same, the card's words for the fee")
def sn2(c):
    bad = []
    R = node(c.js, PAGE_LIGNES, SUITE)
    label = json.loads(re.search(r'prive: ("[^"]+")', corps(c.js, "STATUT_LABEL")).group(1))
    carte = corps(c.js, "carteCard")
    if "STATUT_LABEL[f.statut]" not in carte or "titreHtml(f.formation)" not in carte or "carteMentionTail(f)" not in carte:
        bad.append("the search card no longer prints its title or its kind this way: the two pages must say the same")
    lu = Counter()
    for f, r in zip(PAGE_LIGNES, R):
        if any("<img" in x for x in (r["nom"], r["frais"], r["b"])) or r["b"].count('"') != 2:
            bad.append(("escaping", f["cod_aff_form"]))
        attendu = f"n° Parcoursup {f['cod_aff_form']}" if f["cod_aff_form"] in ("16", "17") or MAL in f["cod_aff_form"] else ""
        if r["num"] != attendu or (attendu and attendu not in texte(r["nom"])):
            bad.append(("number", f["cod_aff_form"], r["num"]))
        for k in ("precision", "mention"):
            if f.get(k) and (f[k] not in texte(r["nom"]) or f[k] not in r["mots"]):
                bad.append((k, f["cod_aff_form"]))
        if (label in texte(r["frais"])) != (f.get("statut") == "prive") or (r["payant"] == label) != (f.get("statut") == "prive"):
            bad.append(("fee", f["cod_aff_form"]))
        if f.get("statut") != "prive" and f'data-frais="{f["cod_aff_form"]}"' not in r["frais"]:
            bad.append(("the fee printed by the fiche", f["cod_aff_form"]))
        if not r["b"].startswith('aria-label="ajouter à mes vœux : ') or (f["etablissement"] == "Fac" and "Fac" not in r["b"]):
            bad.append(("button", r["b"]))
        lu[(f["etablissement"], f["ville"], texte(r["nom"]))] += 1
    bad += [("read the same", k) for k, n in lu.items() if n > 1]
    return not bad, bad


# ---------------------------------------------------------------- the whole row, as the page writes it
# what the row asks of the rest of the page, reduced to nothing: a tag or a « hidden » left in the row is then the row's own
AUTOUR = """const memes = situeMemes(F), p = { academie: "Lille", lycee: { uai: "U" } }, vp = { mention: "ab", moyenne: null }, s2 = { calibration: null }, W = [];
  const SERIE_SHORT = { bg: "bacs généraux", bt: "bacs technos" }, PLANB_ZONES = ["ambitieux"], RUPT_TAUX = "";
  const fmt = String, pc1 = String, vide = () => "", zoneBadgeOf = vide, zoneAxisNote = vide, situeTaux = vide, bgCell = vide, moyRange = vide, spark = vide, offerBadges = vide,
    repereCell = vide, yearsSpan = vide;"""


def rangee(js: str) -> str:
    """The template of one row of the table, cut out of viewParcours."""
    vue = corps(js, "viewParcours")
    i = vue.index('`<tr><td><a href="#/f/')
    return vue[i:vue.index("</td></tr>`", i) + len("</td></tr>`")]


@check("SN2b the whole row, run on the same hostile rows for a bac général and a bac techno: escaped, everything visible, the badge for one bac only")
def sn2b(c):
    bad, label = [], json.loads(re.search(r'prive: ("[^"]+")', corps(c.js, "STATUT_LABEL")).group(1))
    rows = [{**f, "zone": "ambitieux", "home_academie": True, "limited_comparability": True, "cod_uai": "V"} for f in PAGE_LIGNES]
    R = node(c.js, rows, "(() => { " + AUTOUR + ' return ["bg", "bt"].map((serie) => F.map((f) => ' + rangee(c.js) + ")); })()")
    for serie, lus in zip(("bg", "bt"), R):
        for f, h in zip(rows, lus):
            t = re.sub(r"\s+", " ", texte(h))
            if "<img" in h or re.search(r"<[^>]*(?:\bhidden\b|display\s*:\s*none)[^>]*>", h):
                bad.append(("escaping, or something hidden", serie, f["cod_aff_form"]))
            vus = [f["etablissement"], f["ville"], f.get("precision"), f" · {f['mention']}" if f.get("mention") else None, label if f.get("statut") == "prive" else None]
            bad += [("not printed", serie, f["cod_aff_form"], x) for x in vus if x and x not in t]
            if (label in t) != (f.get("statut") == "prive") or ("peu de bacheliers généraux" in t) != (serie == "bg"):
                bad.append(("fee or badge", serie, f["cod_aff_form"]))
    return not bad, bad[:6]


# ---------------------------------------------------------------- where the page prints them
TRI = "F.slice().sort((a, b) => (b.home_academie ? 1 : 0) - (a.home_academie ? 1 : 0) || kmPos(a) - kmPos(b) || FR_COLL.compare(carteSortName(a), carteSortName(b))).slice(0, pas.montre)"


@check("SN3 the table, the chart and both buttons print them; the badge for a bac général only; the order and the list untouched")
def sn3(c):
    vue, nuage, bad = corps(c.js, "viewParcours"), corps(c.js, "scatter"), []
    for quoi, ou, attendu in (
            ("table: the name", vue, "</a>${situeNomHtml(f, memes)}"), ("table: the link", vue, '<span class="sr-only">, ${esc(situeMots(f))}</span></a>'),
            ("table: the fee", vue, "${situeFrais(f)}"), ("button: vœux", vue, 'situeBouton(f, memes, W.includes(f.cod_aff_form) ? "dans mes vœux" : "ajouter à mes vœux")'),
            ("button: plan B", vue, 'situeBouton(f, memes, "Voir un plan B")'), ("chart: called with the names", vue, "scatter(F, (f) => pin(f), memes)"),
            ("chart: the label", nuage, '${esc([situeMots(f), f.ville, situeNumero(f, memes), situePayant(f)].filter(Boolean).join(" · "))}'),
            ("the names said twice are those of the list shown", vue, "memes = situeMemes(F)"), ("the order", vue, TRI),
            ("the badge", vue, '${serie === "bg" && f.limited_comparability && !f.spos ? '),
            ("the formations kept", vue, 's2.formations.filter((f) => f.zone !== "non_ouvert" && (!onlyHome || f.home_academie))')):
        if ou.count(attendu) != 1:
            bad.append((quoi, ou.count(attendu)))
    if c.js.count("peu de bacheliers généraux parmi les admis") != 1:
        bad.append("the badge is printed somewhere else")
    return not bad, bad


# ---------------------------------------------------------------- the real data
def filieres(con, serie, dkey):
    from suptracker import journey as J
    return sorted(((f["n_formations"] or 0, f["type_key"]) for f in (J.stage1(con, dkey) if serie == "bg" else J.stage1_series(con, serie))["filieres"]), reverse=True)


@check("SN4 real: every served row is its search card and its contract; no two rows of a filière read the same")
def sn4(c):
    if not c.real:
        return True, "skipped (run with --real)"
    from suptracker import api as A
    con, bad, bilan, vues = A._con().cursor(), [], [], set()
    cartes = {f["cod_aff_form"]: f for xs in CA._layer(con)[0].values() for f in xs}
    brut = {r[0]: r[1:] for r in con.execute("""SELECT cod_aff_form, contrat_etab, apprentissage, fil_lib_voe_acc, lib_for_voe_ins
        FROM core.formation_year WHERE session = (SELECT max(session) FROM core.formation_year)""").fetchall()}
    # a fee-charging row prints one mark, as its search card does: no such school is in the list of the fees the fiches print
    if doubles := {cod for cod, (contrat, app, *_) in brut.items() if contrat in PAYANTS and not app} & set(A.VIE.signal(con)["frais"]):
        bad.append(("two fee marks on the card, one here", sorted(doubles)[:5]))
    # the formations of each filière, by the warehouse alone: a school taken out of the answer would be seen
    from suptracker import carte_suivie as CSV
    partis, attendus = set(CSV.retirees(con)), {}
    for cod, t in con.execute("""SELECT f.cod_aff_form, r.spe_type_key FROM core.formation_year f JOIN core.taxonomy_link USING (session, cod_aff_form)
        JOIN core.taxonomy_rule r USING (rule_id) WHERE f.session = (SELECT max(session) FROM core.formation_year)""").fetchall():
        if cod not in partis:
            attendus.setdefault(t, set()).add(cod)
    for serie, dkey, mention, acad in PROFILS:
        n = avant = apres = payants = marques = 0
        lots = []
        for _, t in filieres(con, serie, dkey)[:20]:
            servies = json.loads(A._stage2(dkey, mention, t, acad, None, serie, None, None, None).body)["formations"]
            if {f["cod_aff_form"] for f in servies} != attendus.get(t, set()):
                bad.append(("missing or added", t, sorted({f["cod_aff_form"] for f in servies} ^ attendus.get(t, set()))[:5]))
            rows = [f for f in servies if f["zone"] != "non_ouvert"]
            for f in rows:
                x, (contrat, app, _, titre) = cartes[f["cod_aff_form"]], brut[f["cod_aff_form"]]
                tail = x["mention"] if x["mention"] and x["mention"].lower() not in x["formation"].lower() else None
                if (f["formation"], f.get("mention"), f.get("precision")) != (x["formation"], tail, x.get("precision")) or f["formation"] != titre or "filiere" in f:
                    bad.append(("name", f["cod_aff_form"]))
                if (f.get("statut") == "prive") != (contrat in PAYANTS and not app) or (f.get("statut") == "prive") != bool(x["payant"]):
                    bad.append(("fee", f["cod_aff_form"]))
            lots.append([{k: f.get(k) for k in ("cod_aff_form", "etablissement", "ville", "formation", "mention", "precision", "statut")} for f in rows])
        # what a student reads, by the page's own functions
        lus = node(c.js, lots, """F.map((F) => { const m = situeMemes(F); return F.map((f) => [f.etablissement + "|" + f.ville + "|" + situeNomHtml(f, m).replace(/<[^>]*>/g, " "), situeNumero(f, m), situeFrais(f)]); })""")
        for rows, lu in zip(lots, lus):
            vieux = Counter((f["etablissement"], brut[f["cod_aff_form"]][2], f["ville"]) for f in rows)
            neuf = Counter(x[0].lower() for x in lu)
            n, avant, apres = n + len(rows), avant + sum(v for v in vieux.values() if v > 1), apres + sum(v for v in neuf.values() if v > 1)
            payants += sum(f.get("statut") == "prive" for f in rows)
            marques += sum("(payant)" in x[2] for x in lu)
            vues.update(f["cod_aff_form"] for f, x in zip(rows, lu) if x[1])
        bilan.append({"profil": f"{serie} {dkey or ''} {mention} {acad}", "lignes": n, "memes_avant": avant, "memes_apres": apres, "payants": payants, "marques": marques})
        if apres or payants != marques or n < 5000:
            bad.append(bilan[-1])
    return not bad, bad[:8] or {"par profil": bilan, "avec numéro": len(vues)}


BROWSER = r"""
const { chromium } = require("playwright");
(async () => {
  const base = process.argv[1], b = await chromium.launch(), out = [], errs = [];
  const cas = [
    [{ serie: "bg", spe1: "SES", spe2: "HGGSP", mention: "sansmention", academie: "Lille" }, "licence sciences juridiques", 390, 1],
    [{ serie: "bg", spe1: "SES", spe2: "HGGSP", mention: "sansmention", academie: "Lille" }, "ecoles d ingenieurs", 820, 1],
    [{ serie: "bp", spe1: "", spe2: "", mention: "ab", academie: "Lille" }, "bts service", 390, 1],
    [{ serie: "bt", spe1: "", spe2: "", mention: "ab", academie: "Lyon" }, "bts service", 1280, 1]];
  for (const [profil, type, large] of cas) {
    const p = await (await b.newContext({ viewport: { width: large, height: 844 } })).newPage();
    p.on("pageerror", (e) => errs.push(String(e)));
    await p.goto(`${base}/#/aide`, { waitUntil: "domcontentloaded" });
    await p.waitForSelector("h1");
    await p.evaluate(({ profil, type }) => { store.set("profile", profil); store.set("drill", { type, label: type }); store.set("allPositions", true); location.hash = "#/parcours"; }, { profil, type });
    await p.waitForSelector("#stage3 table.stack tr:nth-child(6)", { timeout: 60000 });
    await p.waitForTimeout(1000);
    out.push(await p.evaluate(({ type, large }) => {
      const tr = [...document.querySelectorAll("#stage3 table.stack tr")].slice(1), nom = (t) => t.children[0].innerText.replace(/\s+/g, " ");
      const noms = tr.map(nom), pts = [...document.querySelectorAll("svg.positioning [data-i] title")].map((t) => t.textContent.split("\n")[0]);
      return { type, large, lignes: tr.length, uniques: new Set(noms).size, points: pts.length, pointsUniques: new Set(pts).size,
        payants: noms.filter((x) => /payant/i.test(x)).length, boutons: new Set([...document.querySelectorAll("#stage3 [data-pin]")].map((x) => x.getAttribute("aria-label"))).size,
        generaux: /peu de bacheliers généraux/.test(document.getElementById("stage3").textContent), deborde: document.documentElement.scrollWidth - document.documentElement.clientWidth };
    }, { type, large }));
    if (large === 1280 && await p.$("[data-planb]")) {
      await p.click("[data-planb]");
      out[out.length - 1].planb = await p.evaluate(() => { const e = document.querySelector('[data-planb][aria-expanded="true"]'); return [e.textContent, e.getAttribute("aria-label")]; });
    }
  }
  console.log(JSON.stringify({ out, errs }));
  await b.close();
})();
"""


@check("SN5 browser: no two rows nor points alike, the fee marks, no « bacheliers généraux » for the other bacs, no page wider than its screen")
def sn5(c):
    if not c.browser:
        return True, "skipped (run with --browser)"
    import os
    import socket
    import subprocess
    import time
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "suptracker.api:app", "--port", str(port), "--log-level", "warning"], cwd=str(ROOT), env=dict(os.environ))
    try:
        for _ in range(120):
            try:
                socket.create_connection(("127.0.0.1", port), 0.5).close()
                break
            except OSError:
                time.sleep(0.5)
        r = nodefile.run(["node", "-e", BROWSER, f"http://127.0.0.1:{port}"], capture_output=True, text=True, timeout=300)
    finally:
        srv.terminate()
    if r.returncode:
        return False, r.stderr[-400:]
    d = json.loads(r.stdout)
    bad = [x for x in d["out"] if x["lignes"] < 5 or x["uniques"] != x["lignes"] or x["points"] != x["pointsUniques"] or x["boutons"] != x["lignes"] or x["deborde"] > 0 or x["generaux"] or not x["payants"]]
    bad += [x["planb"] for x in d["out"] if x.get("planb") and not (x["planb"][0] == "Masquer le plan B" and x["planb"][1].startswith("Masquer le plan B : "))]
    return not bad and not d["errs"], bad or d["errs"][:3] or d["out"]


PY_MUTANTS = (
    ("the mention said again though the title has it", "if mention and mention.lower() not in titre.lower():", "if mention:"),
    ("the mention forgotten", 'out["mention"] = mention', "pass"),
    ("the parcours forgotten", 'out["precision"] = prec', "pass"),
    ("the ministry's filière in place of the title", 'titre = f.get("formation") or f.get("filiere") or ""', 'titre = f.get("filiere") or ""'),
    ("an apprentice told that the school charges", 'return "prive_app" if apprentissage and s == "prive" else s', "return s"),
    ("a school under contract said fee-charging", '== "prive":\n        out["statut"]', '!= "public":\n        out["statut"]'),
    ("the fee mark not sent", '        out["statut"] = "prive"\n    return out', "        pass\n    return out"),
)
JS_MUTANTS = (
    ("the row prints the ministry's filière again", "</a>${situeNomHtml(f, memes)}", '</a><div class="muted small">${esc(f.filiere)}</div>'),
    ("the parcours leaves the row", "${f.precision || situeNumero(f, memes) ?", "${situeNumero(f, memes) ?"),
    ("the second line unescaped", '<div class="small sit-prec">${esc([f.precision, situeNumero(f, memes)].filter(Boolean).join(" · "))}</div>', '<div class="small sit-prec">${[f.precision, situeNumero(f, memes)].filter(Boolean).join(" · ")}</div>'),
    ("the mention unescaped", "${esc(situeMention(f))}</div>", "${situeMention(f)}</div>"),
    ("a number on every row", "(memes && memes.has(situeCle(f)) ? `n° Parcoursup", "(memes ? `n° Parcoursup"),
    ("no number", "(vus.has(k) ? memes : vus).add(k)", "vus.add(k)"),
    ("the town ignored: a number where the town already tells", "[f.etablissement, f.ville, situeMots(f)]", "[f.etablissement, situeMots(f)]"),
    ("the parcours ignored in the comparison", "const situeCle = (f) => [f.etablissement, f.ville, situeMots(f)]", "const situeCle = (f) => [f.etablissement, f.ville, situeTitre(f)]"),
    ("the fee mark gone", '(f.statut === "prive" ? STATUT_LABEL.prive : "")', '""'),
    ("everyone fee-charging", '(f.statut === "prive" ? STATUT_LABEL.prive : "")', "STATUT_LABEL.prive"),
    ("other words than the card's", '(f.statut === "prive" ? STATUT_LABEL.prive : "")', '(f.statut === "prive" ? "école privée" : "")'),
    ("the fee the fiche prints is dropped", ": fraisBadge(f.cod_aff_form));\nconst situeNomHtml", ': "");\nconst situeNomHtml'),
    ("the fee mark hidden", '<span class="badge warnb" title="${esc(PAID_HELP)}">${esc(situePayant(f))}', '<span hidden class="badge warnb" title="${esc(PAID_HELP)}">${esc(situePayant(f))}'),
    ("the mention glued to the title", "(carteMentionTail(f) ? ` · ${f.mention}`", "(carteMentionTail(f) ? `${f.mention}`"),
    ("the town of the row unescaped", '<div class="muted small">${esc(f.ville)}${f.home_academie', '<div class="muted small">${f.ville}${f.home_academie'),
    ("the school of the row unescaped", '">${esc(f.etablissement)}<span class="sr-only">, ${esc(situeMots(f))}', '">${f.etablissement}<span class="sr-only">, ${esc(situeMots(f))}'),
    ("the link's code unescaped", '<tr><td><a href="#/f/${esc(f.cod_aff_form)}">${esc(f.etablissement)}<span', '<tr><td><a href="#/f/${f.cod_aff_form}">${esc(f.etablissement)}<span'),
    ("the badge on the other bacs", '${serie === "bg" && f.limited_comparability', "${f.limited_comparability"),
    ("the fee-charging schools go last", "(b.home_academie ? 1 : 0) - (a.home_academie ? 1 : 0) || kmPos(a)", '(a.statut === "prive" ? 1 : 0) - (b.statut === "prive" ? 1 : 0) || (b.home_academie ? 1 : 0) - (a.home_academie ? 1 : 0) || kmPos(a)'),
    ("the fee-charging schools hidden", 'f.zone !== "non_ouvert" && (!onlyHome', 'f.zone !== "non_ouvert" && f.statut !== "prive" && (!onlyHome'),
    ("the chart keeps the old label", "situeMots(f), f.ville, situeNumero(f, memes), situePayant(f)]", "f.ville]"),
    ("the vœux button names nothing", ' ${situeBouton(f, memes, W.includes(f.cod_aff_form) ? "dans mes vœux" : "ajouter à mes vœux")}>', ">"),
    ("the search card changes its words alone", "STATUT_LABEL[f.statut] || f.contrat_etab", '({ prive: "Privé" })[f.statut] || f.contrat_etab'),
)


@check("SN6 mutants")
def sn6(c):
    import types
    survivent, js, nom = [], c.js, c.nom
    src = Path(CA.__file__).read_text(encoding="utf-8")
    try:
        for titre, a, b in PY_MUTANTS:
            if src.count(a) != 1:
                survivent.append((titre, "anchor"))
                continue
            m = types.ModuleType("suptracker.carte")
            m.__dict__.update({"__file__": CA.__file__, "__package__": "suptracker"})
            exec(compile(src.replace(a, b), "carte_mutant", "exec"), m.__dict__)
            c.nom = m.nom_carte
            if sn1(c)[0]:
                survivent.append(titre)
        c.nom = nom
        for titre, a, b in JS_MUTANTS:
            if js.count(a) != 1:
                survivent.append((titre, "anchor", js.count(a)))
                continue
            c.js = js.replace(a, b)
            if sn2(c)[0] and sn2b(c)[0] and sn3(c)[0]:
                survivent.append(titre)
    finally:
        c.js, c.nom = js, nom
    return not survivent, {"mutants": len(PY_MUTANTS) + len(JS_MUTANTS), "survive": survivent}


def run(db=None, real=False, browser=False):
    c, out = Ctx(db, real, browser), []
    for name, fn in CHECKS:
        try:
            ok, detail = fn(c)
        except Exception as exc:
            ok, detail = False, f"{type(exc).__name__}: {exc}"
        out.append({"check": name, "ok": bool(ok), "detail": detail})
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(ROOT / "data" / "suptracker.duckdb"))
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--browser", action="store_true")
    a = ap.parse_args()
    res = run(a.db, a.real, a.browser)
    for r in res:
        print("PASS" if r["ok"] else "FAIL", r["check"], "" if r["detail"] in ([], "") else r["detail"])
    print(f"{sum(r['ok'] for r in res)}/{len(res)} checks passed")
    sys.exit(0 if all(r["ok"] for r in res) else 1)
