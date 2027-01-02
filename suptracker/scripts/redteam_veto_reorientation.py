#!/usr/bin/env python3
"""Red team: outside terminale, the four écoles nationales vétérinaires show Parcoursup's rule, never an estimate (PR 17.4, 2 January 2027).

    python scripts/redteam_veto_reorientation.py [--real] [--browser] [--shots folder] [--db data/suptracker.duckdb]

VE1 the official page kept in data/aides (never our own sentence): the refusal under the question of these schools, for who already has the bac;
    the foreign diploma and nationality conditions; the two sites; the page's address and the day it was read, from fetch_log.json
VE2 exactly four formations, found another way (the name of their common competition), in every campaign; every other formation as before,
    its estimate re-derived here
VE3 the routes: the rule and no estimate in Mes vœux, the type's list, the search cards' layer and the formation page; the published counts stay
VE4 the whole page script in Node: the rule, its exception and its links in every place, no figure; in terminale nothing changes, to the byte;
    hostile strings and addresses
VE5 every seeded bug is caught by VE1-VE4
VE6 (--browser) the same on the pages themselves, 320 to 1280 px, light and dark, no script error nor horizontal scroll
VE7 (--browser) the seeded bugs a page shows are caught by VE6
The cards' layer is the one the code builds: a stored one older than the code is the business of redteam_vitesse VT10 (run the data workflow).
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import duckdb  # noqa: E402

import nodefile  # noqa: E402,F401
from redteam_clavier_tel import m_, server  # noqa: E402

DB = ROOT / "data" / "suptracker.duckdb"
AIDES = ROOT / "data" / "aides"
APP = ROOT / "suptracker" / "static" / "app.js"
SRC = ROOT / "suptracker" / "reorientation.py"
# this file's own copy of the owner's sentences (sheet 17.4) and of the addresses
REGLE = "Si vous avez déjà passé le bac, Parcoursup refuse une candidature dans cette école."
AUTRES = "D'autres concours existent après des études supérieures : voir le site des concours agro-véto."
EXCEPTION = "Diplôme préparé à l'étranger, nationalité : lisez les conditions officielles."
FAQ = "https://www.parcoursup.gouv.fr/faq/thematiques/fonctionnement-de-parcoursup/formuler-ses-voeux"
AGRO, POSTBAC = "https://www.concours-agro-veto.net", "https://concours-veto-postbac.fr"
MOIS = "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split()
ALFORT, AUTRE = "30876", "9200"                     # 21 candidates and 3 proposals in 2025; a formation that keeps its estimate
TYPE = "Formations des écoles vétérinaires"


def module(src: str):
    m = types.ModuleType("suptracker.reorientation_essai")
    m.__package__ = "suptracker"
    exec(compile(src, "reorientation.py", "exec"), m.__dict__)
    return m


class Ctx:
    def __init__(self, db: Path, src: str | None = None, js: str | None = None):
        self.db = db
        self.R = module(src if src is not None else SRC.read_text(encoding="utf-8"))
        self.js = js if js is not None else APP.read_text(encoding="utf-8")

    def con(self):
        return duckdb.connect(str(self.db), read_only=True)


def plat(s: str) -> str:
    return re.sub(r"\s+", " ", s.replace("’", "'").replace("\u00a0", " ").replace("\u202f", " "))


CHECKS = []


def check(name: str):
    def deco(fn):
        CHECKS.append((name, fn))
        return fn
    return deco


@check("VE1 the official page says it: the refusal, its exception, the two sites, its address and the day it was read")
def ve1(c: Ctx):
    bad, V = [], c.R.VETO
    log = [x for x in json.loads((AIDES / "fetch_log.json").read_text(encoding="utf-8")) if x.get("url") == FAQ]
    if len(log) != 1 or log[0]["status"] != 200:
        return False, "the page is not in fetch_log.json"
    page = plat((AIDES / log[0]["file"]).read_text(encoding="utf-8"))
    i = page.find("Je souhaite candidater pour une École Nationale Vétérinaire")
    j = page.find("Comment formuler des vœux pour les instituts d'études politiques", i)
    q, avant = page[i:j], page[page.find("Comment formuler un vœu pour une école nationale vétérinaire ?"):i]
    if not 0 < i < j:
        return False, "the question is not in the page"
    k = q.find("si vous êtes déjà dans l'enseignement supérieur ou en réorientation : vous ne pouvez pas candidater")
    if k < 0 or "L'accès via Parcoursup est refusé à tous les candidats ayant passé le baccalauréat antérieurement." not in q[k:]:
        bad.append("the refusal is not in the official page")
    if AGRO not in q[k:] or POSTBAC not in q or "proposent 4 écoles" not in avant:
        bad.append("the sites or the number of schools")
    if "qui préparent à l'étranger un diplôme de fin d'études secondaires équivalant au baccalauréat" not in avant or "nationalité" not in q:
        bad.append("the exception is not in the official page")
    an, mois, jour = (int(x) for x in log[0]["fetched"][:10].split("-"))
    if V["source"].get("lu_le") != f"{jour} {MOIS[mois - 1]} {an}":
        bad.append(("date", V["source"].get("lu_le"), log[0]["fetched"]))
    if (V["source"]["url"], V["exception"]["url"], V["autres"]["url"], V["concours"]["url"]) != (FAQ, FAQ, AGRO, POSTBAC):
        bad.append("addresses")
    if (V["regle"], V["autres"]["texte"], V["exception"]["texte"]) != (REGLE, AUTRES, EXCEPTION):
        bad.append("the owner's sentences")
    if any(len(x.split()) > 30 for x in (REGLE, AUTRES, EXCEPTION)) or any(V[k]["ancre"] not in V[k]["texte"] for k in ("autres", "exception")):
        bad.append("length, or a link outside its sentence")
    return not bad, bad or f"read on {log[0]['fetched'][:10]}"


def estime(r: dict):
    """The estimate, re-derived: the official rate x the group's share of proposals / everybody's, 20 candidates at least."""
    n, N = (r["nb_voe_pp_at"] or 0) + (r["nb_voe_pc_at"] or 0), (r["nb_voe_pp"] or 0) + (r["nb_voe_pc"] or 0)
    p, P, t = r["prop_tot_at"], r["prop_tot"], r["taux_acces_ens"]
    if None in (r["nb_voe_pp_at"], p, P, t) or n < 20 or not P or not N or not 0 <= p <= n <= N or p > P:
        return None
    return min(100.0, t * p * N / (n * P))


@check("VE2 exactly four formations in every campaign, every other one as before")
def ve2(c: Ctx):
    bad = []
    with c.con() as con:
        cols = ["cod_aff_form", "session", "lib_comp_voe_ins", *c.R.FIELDS]
        lignes = [dict(zip(cols, x)) for x in con.execute(f"SELECT {', '.join(cols)} FROM core.formation_year").fetchall()]
    par: dict = {}
    for r in lignes:
        b = c.R.block(r, r["session"])
        concours = str(r["lib_comp_voe_ins"] or "").startswith("Concours des écoles nationales vétérinaires publiques")
        if bool(b.get("ferme")) != concours:
            bad.append((r["cod_aff_form"], r["session"], "rule", bool(b.get("ferme"))))
        if concours:
            par.setdefault(r["session"], []).append(r["cod_aff_form"])
            if b["acces_estime"] is not None or b["plafonne"] or b["candidats"] is None:
                bad.append((r["cod_aff_form"], r["session"], "estimate or counts"))
            continue
        e = estime(r)
        if (e is None) != (b["acces_estime"] is None) or (e is not None and abs(e - b["acces_estime"]) > 0.051):
            bad.append((r["cod_aff_form"], r["session"], b["acces_estime"], e))
    if not par or any(sorted(v) != ["30876", "30877", "30878", "30890"] for v in par.values()):
        bad.append(par)
    return not bad, bad[:5] or f"{len(lignes)} rows, {sorted(par)}: {par[max(par)]}"


def servi(c: Ctx) -> dict:
    with c.con() as con:
        s = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
        cods = [ALFORT, AUTRE]
        fiche = {k: c.R.for_formation(con, k, s) for k in cods}
        fiche["ancien"] = c.R.for_formation(con, ALFORT, s - 1)
        voeux, carte = c.R.for_codes(con, cods), c.R.latest(con)
        liste = {f["cod_aff_form"]: f["reorientation"] for f in c.R.listing(con, TYPE)["formations"]}
        brut = {k: dict(zip(("taux", "cand", "prop"), con.execute("SELECT taux_acces_ens, nb_voe_pp_at + coalesce(nb_voe_pc_at, 0), prop_tot_at "
                "FROM core.formation_year WHERE cod_aff_form = ? AND session = ?", [k, s]).fetchone())) for k in cods}
    return {"fiche": fiche, "voeux": voeux, "carte": {k: carte[k] for k in cods}, "liste": liste, "brut": brut,
            "n": sum(1 for b in carte.values() if b.get("ferme"))}


@check("VE3 the routes: the rule and no estimate everywhere, the published counts kept")
def ve3(c: Ctx):
    d, bad = servi(c), []
    for ou, b in (("formation page", d["fiche"][ALFORT]), ("older campaign", d["fiche"]["ancien"]), ("Mes vœux", d["voeux"][ALFORT]),
                  ("cards", d["carte"][ALFORT]), ("list of the type", d["liste"][ALFORT])):
        if not b.get("ferme") or b["ferme"]["regle"] != REGLE or b["acces_estime"] is not None or not b["candidats"]:
            bad.append((ou, b))
        if "en_terminale" in b and not ou.startswith(("formation", "older")):
            bad.append((ou, "the estimate under another name"))
    if (d["voeux"][ALFORT]["candidats"], d["voeux"][ALFORT]["propositions"]) != (d["brut"][ALFORT]["cand"], d["brut"][ALFORT]["prop"]):
        bad.append("published counts")
    for ou in ("fiche", "voeux", "carte"):
        if d[ou][AUTRE].get("ferme") or d[ou][AUTRE]["acces_estime"] is None:
            bad.append((ou, AUTRE, "must keep its estimate"))
    if d["n"] != 4 or sum(1 for b in d["liste"].values() if b.get("ferme")) != 4:
        bad.append(("schools with the rule", d["n"]))
    if (d["fiche"][ALFORT].get("en_terminale") or {}).get("acces_estime") is None:
        bad.append("the page in terminale lost its figure")
    return not bad, bad[:5] or f"{d['n']} schools; {AUTRE} keeps {d['voeux'][AUTRE]['acces_estime']} %"


# the whole app.js, in a page where nothing exists: its functions are then called on the served blocks
NODE = r"""
const vm = require('vm'), fs = require('fs'), D = JSON.parse(fs.readFileSync(0, 'utf8'));
const rien = () => { const p = new Proxy(function () {}, { get: (t, k) => (k === Symbol.toPrimitive ? () => '' : k === Symbol.iterator ? function* () {} : k === 'length' ? 0 : k === 'then' ? undefined : p),
  apply: () => p, construct: () => p, set: () => true }); return p; };
const mem = {}, ctx = { console, document: rien(), URL, URLSearchParams, TextDecoder, TextEncoder, Intl, setTimeout: () => 0, clearTimeout() {}, setInterval: () => 0, clearInterval() {},
  localStorage: { getItem: (k) => mem[k] ?? null, setItem: (k, v) => { mem[k] = v; }, removeItem: (k) => { delete mem[k]; } }, sessionStorage: { getItem: () => null, setItem() {}, removeItem() {} },
  location: { hash: '', search: '', pathname: '/', href: 'http://x/' }, history: { state: null, replaceState() {}, pushState() {} }, navigator: { language: 'fr' }, fetch: () => new Promise(() => {}),
  matchMedia: () => ({ matches: false, addEventListener() {} }), addEventListener() {}, performance: { now: () => 0 }, requestAnimationFrame() {}, IntersectionObserver: rien(), MutationObserver: rien(),
  ResizeObserver: rien(), innerWidth: 1000, crypto: {} };
ctx.window = ctx.self = ctx.globalThis = ctx; vm.createContext(ctx);
vm.runInContext(D.js + '\n;globalThis.T = { reoCell, reoCard, reoShare, reoListLine, upFig, accesTile, ficheAnswers, carteProfil, carteFigures, carteDetail };', ctx);
const T = ctx.T, out = {}, R = { statut: 'reorientation' }, B = { statut: 'terminale', serie: 'bg', spe1: 'MATHS', spe2: 'PC', mention: 'b' };
const r = { session: 2025, taux_acces_ens: 6, acc_tot: 70, capa_fin: 70 }, tctx = { reo: true, ok: false, session: 2025 };
for (const [nom, b] of Object.entries(D.blocs)) {
  const o = out[nom] = {}, d = { record: r, reorientation: b }, f = { cod_aff_form: '1', taux_acces_ens: 6, reo: b };
  mem.profile = JSON.stringify(R);
  o.cellule = T.reoCell(b); o.carton = T.reoCard(b); o.part = T.reoShare(b); o.ligne = T.reoListLine([{ reorientation: b }], 2025);
  o.une_page = T.upFig({ status: 'ok', reorientation: b }, R, true, true); o.essentiel = T.accesTile(r, d, R, null); o.reponse = T.ficheAnswers(r, d).admission;
  o.recherche = T.carteFigures(f, tctx); o.detail = T.carteDetail(f, tctx);
  mem.profile = JSON.stringify(B);
  o.terminale = T.reoCard(b); o.terminale_essentiel = T.accesTile(r, d, B, null); o.terminale_reponse = T.ficheAnswers(r, d).admission || '';
}
// an ordinary card in terminale, no figure published for the profile: the newest campaign's rate stays its big figure (Codex, PR 463)
out.ordinaire = { recherche: T.carteFigures({ cod_aff_form: '2', taux_acces_ens: 90, taux_suivant: { taux: 85.3, session: 2026 }, bacs: {} }, { ok: true, serie: 'bg', session: 2025, chiffres: new Map([['2', {}]]), lec: {} }) };
console.log(JSON.stringify(out)); process.exit(0);
"""


def rendu(js: str, blocs: dict) -> dict:
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "p.js"
        p.write_text(NODE, encoding="utf-8")
        r = subprocess.run([shutil.which("node"), str(p)], input=json.dumps({"js": js, "blocs": blocs}), capture_output=True, text=True, timeout=120)
    if r.returncode:
        raise RuntimeError(r.stderr[-500:])
    return json.loads(r.stdout.strip().splitlines()[-1])


def texte(h: str) -> str:
    return plat(html.unescape(re.sub(r"<[^>]*>", "", h)))


LONGS, COURTS = ("cellule", "carton", "detail"), ("une_page", "essentiel", "recherche")
HOSTILE = '"><img src=x onerror=alert(1)>'


@check("VE4 the page: the rule, its exception and its links in every place, no figure; terminale unchanged; hostile strings")
def ve4(c: Ctx):
    if not shutil.which("node"):
        return True, "skipped (no node)"
    d, bad = servi(c), []
    b, autre = d["voeux"][ALFORT], d["voeux"][AUTRE]
    fiche = d["fiche"][ALFORT]
    ouvert = {k: v for k, v in {**fiche, **(fiche.get("en_terminale") or {})}.items() if k not in ("ferme", "en_terminale")}      # the block before this PR
    V = json.loads(json.dumps(c.R.VETO))
    mauvais = {**b, "ferme": {"regle": HOSTILE, "autres": {"texte": "voir " + HOSTILE, "ancre": HOSTILE, "url": "https://x/" + HOSTILE},
                              "exception": {**V["exception"], "url": "javascript:alert(1)"}, "source": {**V["source"], "url": "http://x", "lu_le": HOSTILE},
                              "concours": {"texte": HOSTILE, "url": "https://x/" + HOSTILE}}}
    o = rendu(c.js, {"ecole": b, "fiche": fiche, "carte": d["carte"][ALFORT], "avant": ouvert, "autre": autre, "vide": None, "hostile": mauvais})
    chiffre = re.compile(r"16,9|14,3|\b21 candidats|\b3 propositions|estim|aucun candidat|personne", re.I)
    for qui in ("ecole", "fiche", "carte"):
        for ou in LONGS + COURTS:
            h, t = o[qui][ou], texte(o[qui][ou])
            if t.count(REGLE) != 1 or t.count(EXCEPTION) != 1 or f'href="{FAQ}"' not in h or chiffre.search(t):
                bad.append((qui, ou, t[:300]))
            if ou in LONGS and (AUTRES not in t or f'href="{AGRO}"' not in h or f'href="{POSTBAC}"' not in h or f"page lue le {V['source']['lu_le']}" not in t):
                bad.append((qui, ou, "the other way in, a site or the date"))
            if re.search(r"<button(?:(?!</button>).)*<a ", h, re.S):
                bad.append((qui, ou, "a link inside a button"))
        t = texte(o[qui]["reponse"])
        if not t.startswith(REGLE) or chiffre.search(t) or o[qui]["part"] != "—" or o[qui]["ligne"]:
            bad.append((qui, "first answer, share or the list's reading", t[:200], o[qui]["part"], o[qui]["ligne"]))
        if texte(o[qui]["essentiel"]).find(REGLE) > texte(o[qui]["essentiel"]).find("Taux d'accès") >= 0:
            bad.append((qui, "the rule is not first"))
    for k in ("terminale", "terminale_essentiel", "terminale_reponse"):
        if o["fiche"][k] != o["avant"][k] or "refuse" in o["fiche"][k]:
            bad.append(("terminale changed", k, texte(o["fiche"][k])[:200]))
    if "16,9" not in texte(o["fiche"]["terminale"]):
        bad.append("terminale: the folded card lost its figure")
    if any("refuse" in h for h in o["autre"].values() if h) or "estimation" not in texte(o["autre"]["cellule"]) or o["autre"]["part"] == "—":
        bad.append("another formation changed")
    if not re.search(r'<strong class="cf-big">85,3\s?%</strong>', o["ordinaire"]["recherche"]) or "Taux d'accès 2026" not in texte(o["ordinaire"]["recherche"]):
        bad.append(("an ordinary card lost its rate", texte(o["ordinaire"]["recherche"])[:200]))
    for ou, h in o["hostile"].items():
        if h and ("<img" in h or "javascript:" in h or 'href="http:' in h):
            bad.append(("hostile", ou))
    return not bad, bad[:6] or f"{len(LONGS + COURTS)} places, terminale the same to the byte"


def mutants():
    py, js = SRC.read_text(encoding="utf-8"), APP.read_text(encoding="utf-8")
    yield "the rule in terminale", None, m_(js, "if (b.ferme && !isReo(store.get(\"profile\", null))) b = reoTerminale(b);", ""), True
    yield "the rule in terminale (L'essentiel)", None, m_(js, "const ferme = reo && d.reorientation", "const ferme = d.reorientation"), True
    yield "the rule in terminale (first answer)", None, m_(js, "if (reo && d.reorientation && d.reorientation.ferme)", "if (d.reorientation && d.reorientation.ferme)"), False      # (the page keeps this answer for another profile)
    yield "the folded card loses its figure", None, m_(js, "{ ...b, ...b.en_terminale, ferme: null }", "{ ...b, ferme: null }"), False
    yield "the figure still on the search card", None, m_(js, "if (f.reo && f.reo.ferme) return", "if (false) return"), True
    yield "an ordinary card loses its rate (Codex, PR 463)", None, m_(js, '${D.ferme ? "" : ` <strong', '${D.ferme || D.court ? "" : ` <strong'), False
    yield "the estimate still served", m_(py, '"acces_estime": None, "plafonne": False, "ferme": VETO}', '"ferme": VETO}'), None, False
    yield "the cards' layer without the rule", m_(py, '**({"ferme": b["ferme"]} if b.get("ferme") else {})', ""), None, False
    yield "the exception forgotten", None, m_(js, "${phrase(f.exception)}", ""), True
    yield "the other way in forgotten", None, m_(js, 'court ? "" : phrase(f.autres)', '""'), True
    yield "a broken link (agro-véto)", m_(py, AGRO, "https://www.concours-agroveto.net"), None, False
    yield "a broken link (FAQ)", m_(py, "parcoursup/formuler-ses-voeux", "parcoursup/formuler-un-voeu"), None, False
    yield "a link not drawn", None, m_(js, "x.ancre ? t.indexOf(x.ancre) : -1", "-1"), True
    yield "a wrong date", m_(py, "29 décembre 2026", "29 décembre 2025"), None, False
    yield "the private school too", m_(py, " and r.get(\"contrat_etab\") == VETO_STATUT", ""), None, False
    yield "found by a word of the name", m_(py, 'r.get("form_lib_voe_acc") == VETO_TYPE', '"nitaires" in str(r.get("form_lib_voe_acc"))'), None, False
    yield "the one-page list keeps its figure", None, m_(js, "if (b && b.ferme) return reoFermeHtml(b, true);", ""), True
    yield "the share of a closed school read", None, m_(js, 'if (b && b.ferme) return "—";', ""), False
    yield "Mes vœux without the rule", None, m_(js, 'if (b && b.ferme) return { v: "", src: reoFermeHtml(b), ferme: true };', ""), True
    yield "the rule not escaped", None, m_(js, "<strong>${esc(f.regle)}</strong>", "<strong>${f.regle}</strong>"), False
    yield "any address accepted", None, m_(js, "ok = (x) => x && /^https:\\/\\//.test(String(x.url || \"\"))", "ok = (x) => x && x.url"), False


SANS = (ve1, ve2, ve3, ve4)


def attrape(c: Ctx) -> bool:
    for fn in SANS:
        try:
            if not fn(c)[0]:
                return True
        except Exception:                          # a page or a module that breaks is caught too
            return True
    return False


@check("VE5 every seeded bug is caught")
def ve5(c: Ctx):
    rates, n = [], 0
    for nom, py, js, _ in mutants():
        n += 1
        if not attrape(Ctx(c.db, py, js)):
            rates.append(nom)
    return not rates, f"{n} mutants; survivors {rates}"


REO = {"statut": "reorientation"}
TERM = {"statut": "terminale", "serie": "bg", "spe1": "MATHS", "spe2": "PC", "mention": "b"}
RECH = "#/recherche/d=" + "Formations%2520des%2520%25C3%25A9coles%2520v%25C3%25A9t%25C3%25A9rinaires"
CAS = [dict(nom="formation page", hash=f"#/f/{ALFORT}", profil=REO, w=390, n=3, sel="#reo-card"),
       dict(nom="formation page, terminale", hash=f"#/f/{ALFORT}", profil=TERM, w=390, n=0, garde="16,9", sel="#reo-card"),
       dict(nom="search cards", hash=RECH, profil=REO, w=320, sombre=True, n=8, sel=".carte-rc .reo-ferme, .carte-rc .cf-big"),
       dict(nom="search cards, terminale", hash=RECH, profil=TERM, w=390, n=0, sel=".carte-rc"),
       dict(nom="Mes vœux", hash="#/voeux", profil=REO, w=320, sombre=True, n=1, sel="td a[href^='#/f/']"),
       dict(nom="Mes vœux, wide", hash="#/voeux", profil=REO, w=1280, n=1, sel="td a[href^='#/f/']"),
       dict(nom="shared list", hash=f"#/liste/{ALFORT},{AUTRE}/t=r", w=390, n=1, sel="td a[href^='#/f/']"),
       dict(nom="one-page list", hash="#/une-page", profil=REO, w=390, n=1, sel="td a[href^='#/f/']")]
BROWSER = r"""
const { chromium } = require('playwright'), fs = require('fs');
(async () => {
  const [base, js, cas, codes, shots] = process.argv.slice(2), b = await chromium.launch(), out = [], L = JSON.parse(cas);
  for (let i = 0; i < L.length; i += 2) await Promise.all(L.slice(i, i + 2).map(async (m, k) => {
    const ctx = await b.newContext({ viewport: { width: m.w, height: 800 }, colorScheme: m.sombre ? 'dark' : 'light', isMobile: m.w < 700, hasTouch: m.w < 700 });
    await ctx.addInitScript(([c, p]) => { localStorage.setItem('voeux', c); if (p) localStorage.setItem('profile', JSON.stringify(p)); }, [codes, m.profil || null]);
    const page = await ctx.newPage(), errs = [];
    page.on('pageerror', (e) => errs.push(String(e)));
    await page.route('**/static/app.js*', (q) => q.fulfill({ contentType: 'text/javascript', body: fs.readFileSync(js, 'utf8') }));
    await page.goto(base + '/' + m.hash);
    await page.waitForSelector(m.sel, { state: 'attached', timeout: 60000 }).catch(() => errs.push('nothing on the page: ' + m.sel));
    await page.waitForTimeout(800);
    out[i + k] = { errs, ...(await page.evaluate(() => ({ large: document.documentElement.scrollWidth - innerWidth, texte: document.querySelector('main').textContent,
      liens: [...document.querySelectorAll('.reo-ferme a')].map((a) => a.href) }))) };
    if (shots) await page.screenshot({ path: shots + '/ve-' + (i + k) + '.png', fullPage: true });
    await ctx.close();
  }));
  console.log(JSON.stringify(out)); await b.close();
})().catch((e) => { console.error(e); process.exit(1); });
"""


def lire(base: str, js: str, cas: list, shots: str = "") -> list[dict]:
    with tempfile.TemporaryDirectory() as d:
        p, a = Path(d) / "p.js", Path(d) / "app.js"
        p.write_text(BROWSER, encoding="utf-8")
        a.write_text(js, encoding="utf-8")
        r = subprocess.run([shutil.which("node"), str(p), base, str(a), json.dumps(cas), json.dumps([ALFORT, AUTRE]), shots], capture_output=True,
                           text=True, timeout=400, cwd=str(ROOT))
    if r.returncode:
        raise RuntimeError(r.stderr[-400:])
    return json.loads(r.stdout.strip().splitlines()[-1])


def fautes(cas: list, pages: list) -> list:
    bad = []
    for m, r in zip(cas, pages):
        t = plat(r["texte"])
        if r["errs"] or r["large"] > 0:
            bad.append((m["nom"], "script error or horizontal scroll", r["errs"], r["large"]))
        if t.count(REGLE) != m["n"] or t.count(EXCEPTION) != (m["n"] if m["nom"] != "formation page" else 2):     # the tab's answer is the rule alone
            bad.append((m["nom"], "the rule or its exception", t.count(REGLE), t.count(EXCEPTION)))
        if m["n"] and (re.search(r"16,9|14,3", t) or FAQ not in r["liens"]):
            bad.append((m["nom"], "a figure, or no official link"))
        if m["n"] and m["nom"] != "one-page list" and (AUTRES not in t or AGRO + "/" not in r["liens"] or POSTBAC + "/" not in r["liens"]):
            bad.append((m["nom"], "the other way in"))
        if m.get("garde") and m["garde"] not in t:
            bad.append((m["nom"], "terminale lost", m["garde"]))
    return bad


class Site:
    """The site on a copy of the warehouse without its stamp: the cards' layer is built by today's code, as the next data run will store it."""
    def __init__(self, db: Path):
        self.tmp = tempfile.TemporaryDirectory()
        d = Path(self.tmp.name)
        shutil.copy(db, d / db.name)
        for f in db.parent.iterdir():
            if f.name != db.name:
                (d / f.name).symlink_to(f.resolve())
        with duckdb.connect(str(d / db.name)) as con:
            con.execute("DELETE FROM meta.build WHERE key = 'corps_stamp'")
        self.srv, self.base = server(d / db.name)

    def fin(self):
        self.srv.terminate()
        self.srv.wait(20)
        self.tmp.cleanup()


SITE: list = []
SHOTS = [""]


@check("VE6 browser: the rule on every page outside terminale, nothing in terminale, 320 to 1280 px")
def ve6(c: Ctx):
    if not SITE:
        return True, "skipped (run with --browser)"
    bad = fautes(CAS, lire(SITE[0].base, c.js, CAS, SHOTS[0]))
    return not bad, bad[:6] or f"{len(CAS)} pages"


@check("VE7 browser: every seeded bug a page shows is caught by VE6")
def ve7(c: Ctx):
    if not SITE:
        return True, "skipped (run with --browser)"
    rates, n = [], 0
    for nom, _, js, visible in mutants():
        if visible:
            n += 1
            if not fautes(CAS, lire(SITE[0].base, js, CAS)):
                rates.append(nom)
    return n > 0 and not rates, f"{n} mutants; survivors {rates}"


def run(db: Path = DB, browser: bool = False, shots: str = "") -> list[dict]:
    c, out = Ctx(Path(db)), []
    SHOTS[0] = shots
    if browser:
        SITE.append(Site(Path(db)))
    try:
        for nom, fn in CHECKS:
            try:
                ok, detail = fn(c)
            except Exception as e:                 # a check that breaks is a failed check, the others still run
                ok, detail = False, f"{type(e).__name__}: {e}"
            out.append({"check": nom, "ok": bool(ok), "detail": detail})
    finally:
        while SITE:
            SITE.pop().fin()
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--browser", action="store_true")
    ap.add_argument("--shots", default="")
    ap.add_argument("--db", default=os.environ.get("SUPTRACKER_DB", str(DB)))
    ap.add_argument("--real", action="store_true", help="the real warehouse is always the one read")
    a = ap.parse_args()
    res = run(Path(a.db), a.browser, a.shots)
    for r in res:
        print("PASS" if r["ok"] else "FAIL", r["check"], "|", str(r["detail"])[:1500])
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    sys.exit(main())
