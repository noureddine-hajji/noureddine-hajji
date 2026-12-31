"""Red team: the page of a formation back on Parcoursup after a year the ministry did not publish (sprint 12.4, 31 December 2026).

Its newest official rate is of 2024, its 2026 one stands in its jury report: the search card and « Mes vœux » printed 2026, its own page 2024.

  RV1 rapports.campagne_suivante and profil_officiel.suivante on crafted warehouses, re-derived in plain SQL: served on the page a student
      opens (the ministry's latest campaign, or the formation's own newest one when that campaign does not hold it), never on an older page;
      `absente` = the campaign it is missing from; the older official rate given to compare only when both are calculated alike
  RV2 the server page: the newest rate first, the official one below with its year, few candidates said, the two calculations told apart,
      hostile names escaped, no sentence over 30 words
  RV3 the app (Node): the same figure first, never « your zone reads… » where there is no zone, no comparison, the same sentence as the server
  RV4 --real: every such formation, found by query: title, description, body, /api/formation, comparator, « Mes vœux » and search card all
      print the rate of core.rapport read in plain SQL; the card withholds it under 20 candidates, the others say it is fragile; older
      pages keep to their campaign; no formation of the latest campaign is touched
  RV7 the screens as drawn: the whole app.js runs in Node on made-up answers (and, with --real, on the API's for every such formation, beside
      plain SQL), without a profile, with each bac and outside terminale: the newest rate first, the official one with its year, few candidates
      said, an estimate made on the older rate dated, no zone awaited; the comparator's two rows and its note
  RV5 mutation test: every seeded bug is caught
  RV6 docs: README section, rule, journal, test file and its duration
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
import types
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import apitext  # noqa: E402
import memoire  # noqa: E402
import nodefile  # noqa: E402
import redteam_campagne as CA  # noqa: E402
import redteam_fiche_courte as FC  # noqa: E402
import redteam_fiche_suivante as FS  # noqa: E402
from redteam_audit8g import top  # noqa: E402
from suptracker import config  # noqa: E402

FILES = {"rp": "rapports.py", "po": "profil_officiel.py", "seo": "seo.py", "js": "static/app.js"}
DB = ROOT / "data" / "suptracker.duckdb"
HOSTILE = '"><img src=x onerror=alert(1)>'
PEU = 20
CHECKS: list = []


def check(name):
    def deco(fn):
        CHECKS.append((name, fn))
        return fn
    return deco


class Ctx:
    def __init__(self, db=DB, real=False, **src):
        self.real, self.db = real, db
        self.src = {k: src.get(k) or (ROOT / "suptracker" / p).read_text(encoding="utf-8") for k, p in FILES.items()}
        self.js = self.src["js"]
        self.touche = set(src)
        self.con = duckdb.connect(str(db), read_only=True) if real else None
        self._m = {}

    def mod(self, k):
        if k not in self._m:
            m = types.ModuleType(f"rv_{k}")
            m.__dict__.update(__name__=f"suptracker.rv_{k}", __package__="suptracker", __file__=str(ROOT / "suptracker" / FILES[k]))
            exec(compile(self.src[k], FILES[k], "exec"), m.__dict__)  # noqa: S102
            if k == "po":
                m.RP = self.mod("rp")
            self._m[k] = m
        return self._m[k]


def plat(h):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", h))).strip()


def fr(x):
    return f"{x:.1f}".rstrip("0").rstrip(".").replace(".", ",") + " %"


def alike(a, b):
    """Re-derived: no change of calculation between two campaigns (config holds the years only)."""
    return not any(a < y <= b for y in config.RUPTURES["taux_acces_ens"])


# ------------------------------------------------------------------ crafted warehouses
def crafted(sies=(2022, 2024), latest=2025, rapport=2026, conf=67, pos=62):
    """`42`: its own campaigns and a later report; `7`: a formation the ministry's latest campaign holds, with a report too."""
    con = CA.crafted(sies_sessions=sies, report_sessions=(rapport,))
    con.execute("DELETE FROM core.formation_year WHERE cod_aff_form = '7'")
    con.execute("INSERT INTO core.formation_year VALUES ('7', ?, 51), ('7', ?, 52)", [latest - 1, latest])
    con.execute("UPDATE core.rapport SET confirmes = ?, en_position = ?", [conf, pos])
    con.execute("INSERT INTO core.rapport SELECT '7', * EXCLUDE (cod_aff_form) FROM core.rapport WHERE cod_aff_form = '42'")
    con.execute("""CREATE TABLE core.fiche_profil (cod_aff_form VARCHAR, annee INTEGER, bac VARCHAR, candidats INTEGER, classes INTEGER,
        propositions INTEGER, taux INTEGER, integres INTEGER, ministere INTEGER, concorde BOOLEAN)""")
    for c in ("42", "7"):
        con.execute("INSERT INTO core.fiche_profil VALUES (?, ?, 'bg', 45, 44, 44, 97, 5, NULL, NULL), (?, ?, 'bt', 3, 3, 3, 100, 1, NULL, NULL)", [c, rapport, c, rapport])
    return con


def attendu(con, cod, page):
    """What the page must hold, in plain SQL: None, or (campaign, rate, few, absente, the older official rate)."""
    q = lambda s, *p: con.execute(s, list(p)).fetchone()  # noqa: E731
    der = q("SELECT max(session) FROM core.formation_year")[0]
    sienne = q("SELECT max(session) FROM core.formation_year WHERE cod_aff_form = ?", cod)[0]
    if page is None or (page != der and not (sienne is not None and page == sienne)):
        return None
    r = q("SELECT session, confirmes, en_position FROM core.rapport WHERE cod_aff_form = ? AND session > ? ORDER BY session DESC LIMIT 1", cod, der)
    if not r:
        return None
    off = q("SELECT taux_acces_ens FROM core.formation_year WHERE cod_aff_form = ? AND session = ?", cod, page)
    return {"session": r[0], "taux": round(100 * r[2] / r[1], 1), "peu": r[1] if r[1] < PEU else None, "absente": der if page < der else None,
            "precedent": {"session": page, "taux": off[0] if off else None} if alike(page, r[0]) else None}


@check("RV1 the figures of the next campaign: on the page a student opens, never on an older one")
def rv1(c: Ctx):
    RP, PO, bad, n = c.mod("rp"), c.mod("po"), [], 0
    for nom, con in (("back after 2025", crafted()), ("one candidate", crafted(conf=1, pos=1)),
                     ("alike", crafted(sies=(2025, 2026), latest=2027, rapport=2028)), ("only 2022", crafted(sies=(2022,)))):
        toutes = [y for (y,) in con.execute("SELECT DISTINCT session FROM core.formation_year").fetchall()]
        for cod in ("42", "7", "999", HOSTILE):
            for page in [None, 2019, *toutes, 2031]:
                n += 1
                got, want, f = RP.campagne_suivante(con, cod, page), attendu(con, cod, page), PO.suivante(con, cod, page)
                vu = got and {"session": got["session"], "taux": got["taux"], "peu": got.get("peu"), "absente": got.get("absente"), "precedent": got["precedent"]}
                if vu != want:
                    bad.append((nom, cod[:3], page, vu, want))
                if bool(f) != bool(want) or (f and (f.get("absente") != want["absente"] or f["bacs"]["bg"]["taux"] != 97)):
                    bad.append((nom, cod[:3], page, "the fiche", f))
                if want and (("absente" in got) != (want["absente"] is not None) or ("absente" in f) != (want["absente"] is not None)):
                    bad.append((nom, cod[:3], page, "a new key on the page of the latest campaign"))
    vide = duckdb.connect()
    if RP.campagne_suivante(vide, "42", 2024) is not None or PO.suivante(vide, "42", 2024) is not None:
        bad.append("a block without the tables")
    return not bad, f"{n} pages; {bad[:3]}"


# ------------------------------------------------------------------ the server page
def fiche_seo(session=2024, taux=76.0, suivant=None, nom="ACFA", absente=2025):
    x = {"session": session, "cod_aff_form": "42", "g_ea_lib_vx": nom, "lib_for_voe_ins": "BTS", "fil_lib_voe_acc": "BTS", "lib_comp_voe_ins": None, "detail_forma": None,
         "fili": "BTS", "ville_etab": nom, "acad_mies": "Lille", "contrat_etab": "Public", "select_form": "formation sélective", "taux_acces_ens": taux, "acc_tot": 6, "capa_fin": 12,
         "nb_voe_pp": 120, "nb_cla_pc": 0, "prop_tot": 20, "admis": {}, "rapport": None, "fiche_profil": None, "retiree": None, "metiers": [], "related": [], "nom_long": None,
         "suivant": suivant, "fiche_suivante": None}
    return x


@check("RV2 the server page: the newest rate first, the official one below with its year, few candidates said")
def rv2(c: Ctx):
    S, bad = c.mod("seo"), []
    r = fiche_seo(suivant={"session": 2026, "taux": 92.5})
    b, d, t = plat(S.formation_body(r)), S.formation_description(r), S.formation_title(r)
    if not re.search(r"L'essentiel Taux d'accès 2026 92,5 % tous les candidats, phase principale Taux d'accès 2024 76 % indicateur officiel", b):
        bad.append(("order", b[:300]))
    if "accès 2026" not in t or "2024" in t or "taux d'accès 2026 : 92,5 % ; taux d'accès 2024 de 76 % (indicateur officiel, ancien calcul)" not in d or "fragile" in d + b:
        bad.append(("title or description", t, d))
    dit = "À partir de 2025, le taux d'accès n'est plus calculé comme avant : ne comparez pas le taux de 2026 à celui de 2024."
    if b.count(dit) != 1 or b.count(S.CAVEAT) < 1:
        bad.append(("the two calculations not told apart, or no caveat", b[:500]))
    un = fiche_seo(suivant={"session": 2026, "taux": 100.0, "peu": 1})
    if "phase principale · 1 candidat seulement : chiffre fragile" not in plat(S.formation_body(un)) or "2026 : 100 % (1 candidat seulement : chiffre fragile) ; " not in S.formation_description(un):
        bad.append(("few candidates unsaid", S.formation_description(un)))
    for x in (fiche_seo(session=2025, suivant={"session": 2026, "taux": 92.5}), fiche_seo(), fiche_seo(taux=None, suivant={"session": 2026, "taux": 92.5})):
        if "calculé comme avant" in S.formation_body(x) or "ancien calcul" in S.formation_description(x):
            bad.append(("a note without two calculations", x["session"], x["suivant"]))
    parti = {**r, "retiree": 2027}
    if "Absente de la carte des formations Parcoursup 2027" not in plat(S.formation_body(parti)) or "absente de la carte Parcoursup 2027" not in S.formation_title(parti):
        bad.append("off the newest map, unsaid")
    if "accès 2024" not in S.formation_title(fiche_seo()) or "2026" in S.formation_description(fiche_seo()):
        bad.append("a formation without the newer figure changed")
    h = S.formation_body(fiche_seo(nom=HOSTILE, suivant={"session": 2026, "taux": 92.5}))
    if "<img" in h:
        bad.append("a hostile name unescaped")
    if len(dit.split()) > 30:
        bad.append("a sentence over 30 words")
    return not bad, f"{bad[:3]}"


# ------------------------------------------------------------------ the app
NOMS = tuple(dict.fromkeys(("RUPT_TAUX", "ruptureOf", "ruptureCut", "RUPT_WHAT", "ruptureNote", *CA.DEFS, *FS.DEFS, *FC.NOMS, "deuxCalculs", "estimLead", "ESTIM_SOURCES", "bacRetour")))
STUB = """let META = { ruptures: { taux_acces_ens: { depuis: 2025 } } }; const ruptureTxt = () => "", matchMedia = () => ({ matches: false }), store = { get: () => null }, bacProfile = () => null, localIso = () => "2027-01-02";
const profileRateAn = (d, p) => (isNum(d.record.taux_acces_ens) ? { kind: "publie", taux: d.record.taux_acces_ens, what: "tous les candidats", source: "officiel" } : { kind: "aucun" });
"""
ESSAIS = """((sv, r, P, X) => ({
  tuile: profileRate({ record: r, campagne_suivante: sv }, P), etaitLatest: profileRate({ record: { ...r, session: 2025 }, campagne_suivante: { ...sv, absente: undefined } }, P),
  mots: PR_SOURCE.officiel(profileRate({ record: r, campagne_suivante: sv }, P)), note: deuxCalculs(r, { campagne_suivante: sv }),
  pareil: deuxCalculs({ ...r, session: 2025 }, { campagne_suivante: sv }), rien: deuxCalculs(r, {}), sans: deuxCalculs({ ...r, taux_acces_ens: null }, { campagne_suivante: sv }),
  rapport: campagneCard(sv, r), fiche: ficheSuivanteCard(X, r), ligne: tauxBacsLigne({ record: r, bacs: null, fiche_suivante: X }),
  vieille: tauxBacsLigne({ record: r, bacs: null, fiche_suivante: { ...X, absente: undefined } }), mal: campagneCard({ ...sv, absente: IN.mal }, r) + ficheSuivanteCard({ ...X, absente: IN.mal }, r),
}))({ session: 2026, taux: 92.5, confirmes: 67, en_position: 62, bacs: {}, recoupe: false, source: "live", absente: 2025, precedent: null }, { session: 2024, taux_acces_ens: 76 },
  { serie: "bg", spe1: "PC", spe2: "SVT" }, { annee: 2026, absente: 2025, bacs: { bg: { candidats: 45, classes: 44, propositions: 44, taux: 97 }, bt: { candidats: 3, classes: 3, propositions: 3, taux: 100 } } })"""


@check("RV3 the app (Node): the same figure first, no zone read there, no comparison, the server's own sentence")
def rv3(c: Ctx):
    o, bad = jouer(c.js), []
    t = o["tuile"]
    if (t["taux"], t["session"], t.get("officiel")) != (92.5, 2026, {"taux": 76, "session": 2024}) or t["haut"]:
        bad.append(("the large figure", t))
    if not o["etaitLatest"]["haut"]:
        bad.append("the page of the latest campaign lost its sentence on the zone")
    if "zone" in o["mots"] or "2024" not in o["mots"]:
        bad.append(("a zone read where there is none", o["mots"]))
    want = plat(c.mod("seo").autre_calcul_html(fiche_seo(suivant={"session": 2026, "taux": 92.5})))
    if plat(o["note"]) != want or "2024" not in want:
        bad.append(("not the server's sentence", plat(o["note"]), want))
    if o["pareil"] or o["rien"] or o["sans"]:
        bad.append(("a note without two calculations", o["pareil"], o["rien"], o["sans"]))
    r, f = plat(o["rapport"]), plat(o["fiche"])
    if "Pour comparer" in r or "76" in r or "Cette formation n'est pas dans les chiffres 2025 du ministère : SupCompass ne lui donne pas de zone." not in r or "Les zones de SupCompass" in r + f:
        bad.append(("the report's card", r[:400]))
    if "Cette formation n'est pas dans ceux de 2025 : SupCompass ne lui donne pas de zone." not in f:
        bad.append(("the fiche's card", f[-400:]))
    li = plat(o["ligne"])
    if "97" not in li or "Fiche Parcoursup 2026" not in li or "peu de candidats" not in li or o["vieille"]:
        bad.append(("the line by bac", li, o["vieille"]))
    if "<img" in o["mal"]:
        bad.append("a hostile year unescaped")
    if "${deuxCalculs(r, d)}" not in top(c.js, "summaryBand"):
        bad.append("the sentence is not in L'essentiel")
    cmp_ = top(c.js, "viewCompare")
    if "Number(f.record.session) < cmpR.depuis" not in cmp_ or "if (cmpApres && !cmpSessions.includes(cmpR.depuis)) cmpSessions.push(cmpR.depuis);" not in cmp_:
        bad.append("the comparator sets the two calculations side by side unsaid")
    return not bad, f"{bad[:3]}"


def jouer(js):
    defs = "\n".join(top(js, n) for n in NOMS)
    r = nodefile.run(["node", "-e", f"const IN = {json.dumps({'mal': HOSTILE})};\n{STUB}{defs}\nprocess.stdout.write(JSON.stringify({ESSAIS}));"], capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise RuntimeError(r.stderr[-500:])
    return json.loads(r.stdout)


# the two screens as they are drawn: the WHOLE app.js runs in Node, a made-up page around it, the API's answers given; nothing here copies a rule
# of the app (an unknown name of the browser answers itself, its value is the empty text)
ECRANS = """const fs = require("fs"), IN = JSON.parse(fs.readFileSync(0, "utf8"));
const U = new Proxy(function () {}, { get: (t, k) => (k === Symbol.toPrimitive ? () => "" : k === Symbol.iterator ? function* () {} : k === "then" ? undefined : k === "length" ? 0 : U), set: () => true, apply: () => U, construct: () => U });
const els = {}, el = (id) => (els[id] = els[id] || new Proxy({ innerHTML: "", textContent: "", hidden: false, dataset: {} }, { get: (t, k) => (k in t ? t[k] : k === "querySelectorAll" ? () => [] : k === "isConnected" ? true : U), set: (t, k, v) => { t[k] = v; return true; } }));
const LS = {}, localStorage = { getItem: (k) => (k in LS ? LS[k] : null), setItem: (k, v) => { LS[k] = String(v); }, removeItem: (k) => { delete LS[k]; } };
const document = new Proxy({ getElementById: el, querySelector: () => null, querySelectorAll: () => [] }, { get: (t, k) => (k in t ? t[k] : U) });
const monde = { document, localStorage, sessionStorage: localStorage, location: { hash: "", pathname: "/", search: "", origin: "" }, matchMedia: () => ({ matches: IN.etroit, addEventListener() {} }), fetch: () => new Promise(() => {}), setTimeout: () => 0, setInterval: () => 0, requestAnimationFrame: () => 0, navigator: { onLine: true, userAgent: "" } };
monde.window = monde.self = new Proxy(monde, { get: (t, k) => (k in t ? t[k] : U), set: () => true });
const pont = new Proxy(monde, { has: (t, k) => typeof k === "string" && !["IN", "__app"].includes(k) && (k in t || !(k in globalThis)), get: (t, k) => (k === Symbol.unscopables ? undefined : k in t ? t[k] : U), set: () => true });
let sortie; const __app = (f) => { sortie = f; };
with (pont) { (function () { @APP@
  __app(async (c) => { META = IN.meta; localStorage.setItem("profile", JSON.stringify(c.profil || null)); localStorage.setItem("basket", JSON.stringify(c.panier || []));
    if (c.panier) { api = async (p) => (p.startsWith("/api/compare") ? c.data : new Promise(() => {})); await viewCompare(); return $view.innerHTML; }
    const pr = profileRate(c.data, bacProfile());
    return { resume: summaryBand(c.data.record, c.data), lead: profileLead(pr) }; }); })(); }
(async () => { const out = []; for (const c of IN.cas) out.push(await sortie(c)); process.stdout.write(JSON.stringify(out), () => process.exit(0)); })().catch((e) => { console.error(e.stack); process.exit(1); });
"""
META = {"years": [2022, 2023, 2024, 2025], "low_n_threshold": 10, "ruptures": {"taux_acces_ens": {"depuis": 2025}}}
PROFILS = {"sans": None, "bg": {"statut": "terminale", "serie": "bg", "spe1": "MATHS", "spe2": "PC", "mention": "b"},
           "bt": {"statut": "terminale", "serie": "bt", "mention": "b"}, "bp": {"statut": "terminale", "serie": "bp", "mention": "b"},
           "reo": {"statut": "reorientation"}}


def ecrans(js, cas, etroit=False):
    """[what the app draws]: a formation's « L'essentiel » and its « Selon votre bac » lead, or the comparator when `panier` is given."""
    prog = ECRANS.replace("@APP@", js)
    r = nodefile.run(["node", "-e", prog], input=json.dumps({"meta": META, "cas": cas, "etroit": etroit}), capture_output=True, text=True, timeout=90)
    if r.returncode or not r.stdout:
        raise RuntimeError(r.stderr[-600:] or "no answer")
    return json.loads(r.stdout)


def tuiles(h):
    """{label: the whole text of the tile that carries it}."""
    out = {}
    for x in re.split(r'(?=<(?:button|div|a)[^>]*class="sum-(?:part|tile)\b(?! sum-acces))', h)[1:]:
        m = re.search(r'<span class="sum-label">(.*?)</span>', x)
        if m:
            out[plat(m[1])] = plat(x)
    return out


def lignes_cmp(h):
    """{row: [cells]} of the comparator's table."""
    return {plat(re.sub(r"<button.*?</button>", "", m[1], flags=re.S)): [plat(x) for x in re.findall(r"<td>(.*?)</td>", m[2], re.S)]
            for m in re.finditer(r'<tr><th scope="row">(.*?)</th>(.*?)</tr>', h, re.S)}


def attendu_fiche(cod, s, off, y, taux, n, bacs, estim, der, profil, vu):
    """What « L'essentiel » must say of a formation back after a year, from plain figures: [what is wrong]."""
    h, t, bad = plat(vu["resume"]), tuiles(vu["resume"]), []
    peu = f"{n} candidat{'s' if n > 1 else ''} seulement : chiffre fragile"
    serie = profil if profil in ("bg", "bt", "bp") else None
    c, _, tx = bacs.get(serie, (0, 0, None)) if serie else (0, 0, None)
    publie = c >= PEU and tx is not None
    tete = next(iter(t))
    if publie:
        if tete != "Pour votre profil" or not t[tete].startswith(f"Pour votre profil {fr(tx)} ") or f"fiche Parcoursup {y}" not in t[tete]:
            bad.append(("the profile's own published rate first", t[tete][:120]))
        if f"{fr(taux)} en {y}, {fr(off)} en {s} (officiel)" not in t[tete]:
            bad.append(("all candidates below, both years", t[tete][:260]))
    elif profil == "reo":
        if f"effectifs des deux phases de {s}" not in h and "Propositions reçues hors terminale —" not in h:
            bad.append(("the counts of an older year, undated", h[:300]))
    elif not (serie in ("bt", "bp") and estim is None):
        if tete != f"Taux d'accès {y}" or not t[tete].startswith(f"Taux d'accès {y} {fr(taux)} ") or f"officiel {s} : {fr(off)}" not in t[tete]:
            bad.append(("the newest rate first, the official one with its year", tete, t[tete][:200]))
    if serie and not publie:
        dit = f"moins de {PEU} candidats de votre bac en {y}" if 0 < c < PEU else None
        if (dit and dit not in t[tete]) or "aucun chiffre publié pour Bac" in h or (0 < c and "ni pour le bac général" in h):
            bad.append(("what the newest fiche holds of the bac", t[tete][:300]))
    if (peu in h) != (n < PEU):
        bad.append(("few candidates", peu))
    if serie in ("bt", "bp") and not publie and estim is not None:
        for ou, x in (("L'essentiel", h), ("Selon votre bac", plat(vu["lead"]))):
            m = re.search(rf"{re.escape(fr(estim))}.{{0,60}}estimation.{{0,30}}officiel de cette formation en {s} \(ancien calcul\), ajusté", x)
            if not m:
                bad.append((ou, "an estimate of the old calculation, undated", x[:500]))
        if f"Estimation pour votre profil, d'après {s} {fr(estim)}" not in h or f"ne se compare pas au taux de {y}" not in h or "une fois sur" in h or f"Pour votre profil, en {s} {fr(estim)}" not in plat(vu["lead"]):
            bad.append(("the estimate's year in sight, no margin measured within one campaign", h[:600]))
    elif "Estimation pour votre profil" in h:
        bad.append("an estimate nobody made")
    if serie and (t.get("Votre zone") or "") != f"Votre zone — pas de zone : formation absente des chiffres {der} du ministère":
        bad.append(("the zone's tile", t.get("Votre zone")))
    if h.count(f"ne comparez pas le taux de {y} à celui de {s}") != 1:
        bad.append("the two calculations not told apart")
    return [(cod, profil, x) for x in bad]


def attendu_cmp(liste, h):
    """The comparator holding `liste` = [(code, official year, official rate, newer year, newer rate, few)]: [what is wrong]."""
    L, bad = lignes_cmp(h), []
    y = next((x[3] for x in liste if x[3]), None)
    neuf, off = L.get(f"Taux d'accès {y}, tous candidats"), next((v for k, v in L.items() if k.startswith("Taux d'accès officiel")), None)
    mixte = any(x[1] < 2025 for x in liste) and any(x[1] >= 2025 or x[3] for x in liste)
    want = [f"{fr(t)}{f' {p} candidat{chr(115) if p > 1 else str()} seulement : chiffre fragile' if p else ''}" if a else "—" for _, _, _, a, t, p in liste]
    if y and neuf != want:
        bad.append(("the newest campaign's row", neuf, want))
    want = [f"{fr(t)}{f' (ancien calcul, {s})' if mixte and s < 2025 else ''}" for _, s, t, *_ in liste]
    if off != want:
        bad.append(("the official row, its year", off, want))
    note = "un taux de 2025 ou plus récent ne se compare pas à celui d'une session d'avant" in plat(h)
    if note != any(x[3] and x[1] < 2025 for x in liste):
        bad.append(("the note under the table", note))
    return bad


def crafted_api(off=45, taux=36.8, conf=136, bacs=None, estim=70.6, s=2024, der=2025):
    """The parts of /api/formation the two screens read, for a formation back after a year."""
    n = {"bg": "bg", "bt": "bt", "bp": "bp"}
    fiche = {b: {"candidats": c, "classes": p, "propositions": p, "taux": t} for b, (c, p, t) in (bacs or {}).items() if c}
    series = {b: {"trend": [{"session": s, "taux": 65.0, "acces": estim if b != "bg" else 30.0, "candidats": 20}]} for b in n}
    sv = {"session": der + 1, "taux": taux, "confirmes": conf, "en_position": 1, "bacs": {}, "recoupe": False, "source": "live", "absente": der, "precedent": None, **({"peu": conf} if conf < PEU else {})}
    return {"record": {"session": s, "taux_acces_ens": off, "cod_aff_form": "42", "acc_tot": 17, "capa_fin": 16}, "campagne_suivante": sv,
            "fiche_suivante": {"annee": der + 1, "absente": der, "bacs": fiche} if fiche else None,
            "suivant": {"session": der + 1, "rapport": None, "bacs": {}, "fiche": {b: {"taux": x["taux"], "annee": der + 1, "candidats": x["candidats"]} for b, x in fiche.items() if x["candidats"] >= PEU}},
            "doublettes": {"status": "ok", "series": series}, "reorientation": {"status": "ok", "candidats": 29, "propositions": 5, "taux": 17.2, "acces_estime": 18.7}, "admis": None}


def crafted_cmp(cod, s, off, y=None, taux=None, peu=None):
    return {"record": {"session": s, "taux_acces_ens": off, "cod_aff_form": cod, "g_ea_lib_vx": HOSTILE, "fil_lib_voe_acc": "BTS", "lineage_id": cod}, "peers": [], "warnings": [],
            "history": [{"session": s, "taux_acces_ens": off}], "taux_suivant": {"session": y, "taux": taux, **({"peu": peu} if peu else {})} if y else None}


@check("RV7 the screens as drawn (the whole app.js in Node): the newest rate first, every older figure dated, the comparator's two rows")
def rv7(c: Ctx):
    bad, B = [], {"bg": (62, 26, 41), "bt": (32, 15, 46), "bp": (19, 7, 36)}
    fiches = [("36155", 45, 36.8, 136, B, 70.6), ("one candidate", 100, 100, 1, {"bp": (1, 1, None)}, None), ("no fiche", 76, 92.5, 67, {}, 62.5),
              ("thin bacs", 76, 92.5, 31, {"bg": (19, 19, 100), "bt": (3, 3, 100), "bp": (9, 8, 88)}, 41.7)]
    cas = [(f, p, {"profil": PROFILS[p], "data": crafted_api(f[1], f[2], f[3], f[4], f[5])}) for f in fiches for p in PROFILS]
    paniers = [[("1", 2024, 45, 2026, 36.8, None), ("2", 2024, 82, 2026, 85.2, None)], [("1", 2024, 100, 2026, 100, 1), ("2", 2025, 40, None, None, None)],
               [("1", 2024, 45, 2026, 36.8, None), ("2", 2023, 60, None, None, None)], [("1", 2025, 45, 2026, 36.8, None), ("2", 2025, 82, None, None, None)],
               [("1", 2024, 45, None, None, None), ("2", 2023, 82, None, None, None)], [("1", 2024, 45, None, None, None), ("2", 2025, 82, None, None, None)]]
    mal = crafted_api(bacs=B)
    mal["campagne_suivante"] = {**mal["campagne_suivante"], "absente": HOSTILE}
    mal["fiche_suivante"]["annee"] = HOSTILE
    out = ecrans(c.js, [x for *_, x in cas] + [{"panier": [x[0] for x in p], "data": {"formations": [crafted_cmp(*x) for x in p]}} for p in paniers] + [{"profil": PROFILS["bp"], "data": mal}])
    for (f, p, _), vu in zip(cas, out):
        bad += attendu_fiche(f[0], 2024, f[1], 2026, f[2], f[3], f[4], f[5], 2025, p, vu)
    for p, h in zip(paniers, out[len(cas):]):
        bad += [(tuple(x[1:4:2] for x in p), x) for x in attendu_cmp(p, h)]
        if "<img" in h:
            bad.append("the comparator: a hostile name unescaped")
    if not c.touche:
        for (f, p, _), vu in zip(cas, ecrans(c.js, [x for *_, x in cas], etroit=True)):      # on a phone
            bad += attendu_fiche(f[0], 2024, f[1], 2026, f[2], f[3], f[4], f[5], 2025, p, vu)
    if "<img" in out[-1]["resume"] + out[-1]["lead"]:
        bad.append("a hostile year unescaped")
    if c.real and not c.touche:
        reels, n = ecrans_reels(c)
        bad += reels
        return not bad, f"{len(cas)} crafted pages, {len(paniers)} tables, {n} real screens; {bad[:3]}"
    return not bad, f"{len(cas)} crafted pages, {len(paniers)} tables; {bad[:3]}"


def ecrans_reels(c):
    """The same expectations on every returning formation of the warehouse, the figures read in plain SQL, the pages fed by the served API."""
    from fastapi.testclient import TestClient
    from suptracker.api import app
    cl, der, bad = TestClient(app), c.con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0], []
    tous = revenues(c.con)
    codes, cas, quoi = list(tous), [], []
    for cod, (s, off, y, n, k) in tous.items():
        d = cl.get(f"/api/formation/{cod}").json()
        bacs = {b: (cand, p, t) for b, cand, p, t in c.con.execute("SELECT bac, candidats, propositions, taux FROM core.fiche_profil WHERE cod_aff_form = ? AND annee = ?", [cod, y]).fetchall()}
        for p in PROFILS:
            est = next((x["acces"] for x in ((d["doublettes"] or {}).get("series") or {}).get(p, {}).get("trend", []) if x["session"] == s), None) if p in ("bt", "bp") else None
            cas.append({"profil": PROFILS[p], "data": d})
            quoi.append((cod, s, off, y, round(100 * k / n, 1), n, bacs, est, der, p))
    paires = [[a, b] for a, b in zip(codes, codes[1:] + codes[:1])] + [[codes[0], c.con.execute("SELECT min(cod_aff_form) FROM core.formation_year WHERE session = ? AND taux_acces_ens IS NOT NULL", [der]).fetchone()[0]]]
    for p in paires:
        cas.append({"panier": p, "data": cl.get("/api/compare", params={"ids": ",".join(p)}).json()})
    out = ecrans(c.js, cas)
    for q, vu in zip(quoi, out):
        bad += attendu_fiche(*q, vu)
    for p, h in zip(paires, out[len(quoi):]):
        liste = []
        for cod in p:
            if cod in tous:
                s, off, y, n, k = tous[cod]
                liste.append((cod, s, off, y, round(100 * k / n, 1), n if n < PEU else None))
            else:
                r = c.con.execute("SELECT taux_acces_ens FROM core.formation_year WHERE cod_aff_form = ? AND session = ?", [cod, der]).fetchone()
                x = c.con.execute("SELECT session, confirmes, en_position FROM core.rapport WHERE cod_aff_form = ? AND session > ? AND confirmes > 0", [cod, der]).fetchone()
                liste.append((cod, der, r[0], x and x[0], x and round(100 * x[2] / x[1], 1), x[1] if x and x[1] < PEU else None))
        bad += [(p, x) for x in attendu_cmp(liste, h)]
        for cod, th in zip(p, re.findall(r"<th><a href=.*?</th>", h, re.S)):      # the page's own rule: off the newest map is said
            if cod in tous and ("Absente de la carte Parcoursup" in plat(th)) != bool(cl.get(f"/api/formation/{cod}").json()["carte"]["retiree"]):
                bad.append((cod, "the comparator and the page do not agree on the map"))
    return bad, len(cas)


# ------------------------------------------------------------------ the real warehouse
def revenues(con):
    """{code: (its newest official campaign, its official rate, the later campaign, confirmed, ranked high enough)}, in plain SQL."""
    return {r[0]: r[1:] for r in con.execute("""WITH d AS (SELECT max(session) y FROM core.formation_year),
        m AS (SELECT cod_aff_form c, max(session) s, arg_max(taux_acces_ens, session) t FROM core.formation_year GROUP BY 1)
        SELECT m.c, m.s, m.t, r.session, r.confirmes, r.en_position FROM m, d, core.rapport r WHERE r.cod_aff_form = m.c AND m.s < d.y AND r.session > d.y AND r.confirmes > 0
        QUALIFY row_number() OVER (PARTITION BY m.c ORDER BY r.session DESC) = 1 ORDER BY 1""").fetchall()}


@check("RV4 real data: every view of a returning formation prints the same rate of the same campaign")
def rv4(c: Ctx):
    if not c.real:
        return True, "skipped: needs --real"
    S, RP, PO, bad = c.mod("seo"), c.mod("rp"), c.mod("po"), []
    der = c.con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
    tous = revenues(c.con)
    from suptracker import carte as K
    cartes = {x["cod_aff_form"]: x for x in K.nouvelles(c.con)}
    cl = None
    if not c.touche:
        from fastapi.testclient import TestClient
        from suptracker.api import app
        cl = TestClient(app)
    from suptracker import carte_suivie as CSV
    carte27 = CSV.etat(c.con)["actif"]
    vus = sur_carte = peu_vus = 0
    for cod, (s, off, y, n, k) in tous.items():
        taux, peu = round(100 * k / n, 1), n if n < PEU else None
        want = {"session": y, "taux": taux, **({"peu": peu} if peu else {})}
        dit = f"{peu} candidat{'s' if peu and peu > 1 else ''} seulement : chiffre fragile"
        r = S.formation(c.con, cod)
        corps, desc, titre = plat(S.formation_body(r)), S.formation_description(r), S.formation_title(r)
        if cl:                                            # the page as served
            page = cl.get(f"/formation/{cod}").text
            corps, titre = plat(page[page.index('<article class="seo"'):page.index("</article>")]), html.unescape(re.search(r"<title>(.*?)</title>", page, re.S)[1])
            desc = html.unescape(re.search(r'<meta name="description" content="(.*?)"', page, re.S)[1])
        a, b = corps.find(f"Taux d'accès {y} {fr(taux)}"), corps.find(f"Taux d'accès {s} {fr(off)} indicateur officiel") if off is not None else 10 ** 9
        if a < 0 or b < a:
            bad.append((cod, "server body", corps[:260]))
        if (f"taux d'accès {y}" not in titre and "absente de la carte Parcoursup" not in titre) or f"accès {s}" in titre:
            bad.append((cod, "server title", titre))
        if f"taux d'accès {y} : {fr(taux)}" not in desc or (off is not None and f"taux d'accès {s} de {fr(off)} (indicateur officiel{'' if alike(s, y) else ', ancien calcul'})" not in desc):
            bad.append((cod, "server description", desc))
        if (dit in corps) != bool(peu) or (dit in desc) != bool(peu):
            bad.append((cod, "few candidates", peu))
        if ("calculé comme avant" in corps) != (off is not None and not alike(s, y)):
            bad.append((cod, "the change of calculation"))
        parti = carte27 and not c.con.execute("SELECT count(*) FROM core.carto_nouvelle WHERE cod_aff_form = ?", [cod]).fetchone()[0]
        if parti != ("Absente de la carte des formations Parcoursup" in corps) or parti != ("absente de la carte Parcoursup" in titre) or parti == bool(r["indexable"]):
            bad.append((cod, "off the newest map", parti, titre))
        cs, fs = RP.campagne_suivante(c.con, cod, s), PO.suivante(c.con, cod, s)
        if not cs or (cs["session"], cs["taux"], cs.get("peu"), cs.get("absente")) != (y, taux, peu, der) or (cs["precedent"] is None) == alike(s, y):
            bad.append((cod, "the page's block", cs and (cs["taux"], cs.get("absente"), cs["precedent"])))
        lignes = {x: (cand, p, t) for x, cand, p, t in c.con.execute("SELECT bac, candidats, propositions, taux FROM core.fiche_profil WHERE cod_aff_form = ? AND annee = ? AND candidats > 0", [cod, y]).fetchall()}
        if {x: (v["candidats"], v["propositions"], v["taux"]) for x, v in ((fs or {}).get("bacs") or {}).items()} != lignes:
            bad.append((cod, "the page's fiche", fs))
        for (vieux,) in c.con.execute("SELECT session FROM core.formation_year WHERE cod_aff_form = ? AND session < ?", [cod, s]).fetchall():
            if RP.campagne_suivante(c.con, cod, vieux) or PO.suivante(c.con, cod, vieux):
                bad.append((cod, vieux, "shown on an older page"))
        carte = cartes.get(cod)
        if carte is not None:
            sur_carte += 1
            if carte.get("taux_suivant") != (None if peu else {"taux": taux, "session": y}):
                bad.append((cod, "the search card", carte.get("taux_suivant")))
        if cl:
            d = cl.get(f"/api/formation/{cod}").json()
            if (d["campagne_suivante"] or {}).get("taux") != taux or (d["suivant"] or {}).get("session") != y or d["record"]["session"] != s:
                bad.append((cod, "/api/formation"))
            if cl.get("/api/compare", params={"ids": f"{cod},{next(x for x in tous if x != cod)}"}).json()["formations"][0]["taux_suivant"] != want:
                bad.append((cod, "the comparator"))
            v = next(x for x in cl.get("/api/voeux", params={"ids": cod, "serie": "bt", "mention": "ab", "voie": "STMG"}).json()["voeux"] if x["cod_aff_form"] == cod)
            if v["taux_suivant"] != want or v["zone"] is not None:
                bad.append((cod, "« Mes vœux »", v["taux_suivant"], v["zone"]))
        vus, peu_vus = vus + 1, peu_vus + bool(peu)
    n = 0
    for (cod,) in c.con.execute("SELECT cod_aff_form FROM core.formation_year WHERE session = ? ORDER BY hash(cod_aff_form) LIMIT 60", [der]).fetchall():
        cs, fs = RP.campagne_suivante(c.con, cod, der), PO.suivante(c.con, cod, der)
        n += 1
        if (cs and ("absente" in cs or (cs["precedent"] or {}).get("session") != der)) or (fs and "absente" in fs):
            bad.append((cod, "a formation of the latest campaign changed"))
    if not vus:
        return not bad, f"no returning formation in this warehouse; {bad[:3]}"
    return not bad, f"{vus} formations back ({sur_carte} on the newest map, {peu_vus} with few candidates), {n} of the latest campaign untouched; {bad[:3]}"


GATE = 'if int(session) < int(latest) and TB.lire(con, "SELECT max(session) FROM core.formation_year WHERE cod_aff_form = ?", [str(cod)])[0][0] != int(session):'
# (the check that must catch it, what is broken, the file, before, after)
MUTANTS = [
    ("RV1", "the old rule: the ministry's latest campaign only", "rp", GATE, "if int(session) != int(latest):"),
    ("RV1", "shown on every older page", "rp", GATE, "if False:"),
    ("RV1", "compared across the change of calculation", "rp", 'if config.meme_calcul("taux_acces_ens", session, b["session"]) else None}', "if True else None}"),
    ("RV1", "never compared", "rp", 'if config.meme_calcul("taux_acces_ens", session, b["session"]) else None}', "if False else None}"),
    ("RV1", "the older rate from another campaign", "rp", "[cod, session]).fetchone()\n    return", "[cod, latest]).fetchone()\n    return"),
    ("RV1", "« absente » on every page", "rp", 'return {"absente": latest} if int(session) < latest else {}', 'return {"absente": latest}'),
    ("RV1", "« absente » never said", "rp", 'return {"absente": latest} if int(session) < latest else {}', "return {}"),
    ("RV1", "the fiche without « absente »", "po", '"bacs": bacs, **RP.absente(session, latest)}', '"bacs": bacs}'),
    ("RV1", "the fiche on the page of the latest campaign only", "po", "RP.page_courante(con, cod, session)", 'RP.page_courante(con, "", session)'),
    ("RV2", "the calculations not told apart", "seo", "{autre_calcul_html(r)}", ""),
    ("RV2", "the note on every page", "seo", "if r[\"session\"] < y <= annee_taux(r)), None)", "), None)"),
    ("RV2", "few candidates unsaid in the description", "seo", "{f' ({peu})' if peu else ''}", ""),
    ("RV2", "the title keeps the older year", "seo", "taux d'accès {annee_taux(r)}\"", "taux d'accès {r['session']}\""),
    ("RV3", "« your zone reads the official rate »", "js", "&& !sv.absente,", ","),
    ("RV3", "the zones' sentence in the report's card", "js", "const hors = r.nouvelle ? r.session : c.absente;", "const hors = r.nouvelle ? r.session : null;"),
    ("RV3", "the zones' sentence in the fiche's card", "js", "const hors = r.nouvelle ? r.session : f.absente;", "const hors = r.nouvelle ? r.session : null;"),
    ("RV3", "an unescaped year", "js", "dans les chiffres ${esc(hors)} du ministère", "dans les chiffres ${hors} du ministère"),
    ("RV3", "an unescaped year in the fiche's card", "js", "dans ceux de ${esc(hors)} :", "dans ceux de ${hors} :"),
    ("RV3", "the note dropped from L'essentiel", "js", "</div>${deuxCalculs(r, d)}", "</div>"),
    ("RV3", "another sentence than the server's", "js", "`ne comparez pas le taux de ${sv.session} à celui de ${r.session}`", "`ne comparez pas ces deux taux`"),
    ("RV3", "the line by bac dropped", "js", "if (!d.bacs && !(neuf && neuf.absente)) return \"\";", "if (!d.bacs) return \"\";"),
    ("RV3", "the comparator says nothing", "js", "if (cmpApres && !cmpSessions.includes(cmpR.depuis))", "if (false)"),
    ("RV2", "the description without the change of calculation", "seo", "{', ancien calcul' if calcul_change(r) else ''}", ""),
    ("RV7", "the 2024 rate back alone on the page", "js", "const c26 = d.campagne_suivante, sv = c26 && isNum(c26.taux) ? c26 : null;", "const c26 = d.campagne_suivante, sv = c26 && isNum(c26.taux) && !c26.absente ? c26 : null;"),
    ("RV7", "the official rate without its year", "js", "tous candidats · officiel ${esc(r.session)} : ", "tous candidats · officiel : "),
    ("RV7", "the official rate without its year beside an estimate", "js", "${sv ? `officiel ${esc(r.session)} : ${nbspPct(", "${sv ? `officiel : ${nbspPct("),
    ("RV7", "few candidates unsaid on the page", "js", "${nbspPct(pct(r.taux_acces_ens))}${suivAttente(sv)}${suivPeu(sv)}</span></button>`", "${nbspPct(pct(r.taux_acces_ens))}${suivAttente(sv)}</span></button>`"),
    ("RV7", "few candidates unsaid with a bac général profile", "js", "...(isNum(sv.peu) ? { peu: sv.peu } : {}) }\n      : !off0", "}\n      : !off0"),
    ("RV7", "an estimate of 2024 without its year", "js", "{ base: { session: d.record.session, ancien:", "{ base0: { session: d.record.session, ancien:"),
    ("RV7", "the old calculation unsaid", "js", '${pr.base.ancien ? " (ancien calcul)" : ""}', ""),
    ("RV7", "the estimate's year out of sight", "js", "${pr.base ? `, d'après ${esc(pr.base.session)}` : \"\"}</summary>", "</summary>"),
    ("RV7", "the estimate's year dropped from « Selon votre bac »", "js", "`Pour votre profil${pr.base ? `, en ${esc(pr.base.session)}` : \"\"}`", '"Pour votre profil"'),
    ("RV7", "a margin measured on another calculation", "js", "  if (pr.base) return \"\";", ""),
    ("RV7", "« aucun chiffre publié » over a published one", "js", "${pr.bac_retour ? ` · ${esc(pr.bac_retour)}` : ` : aucun", "${false ? ` · ${esc(pr.bac_retour)}` : ` : aucun"),
    ("RV7", "the bac général's thin figure denied", "js", "${pr && pr.bac_peu ? esc(pr.bac_retour) : ", "${false ? esc(pr.bac_retour) : "),
    ("RV7", "a year unescaped", "js", "phase principale${pr.bac_retour ? ` · ${esc(pr.bac_retour)}`", "phase principale${pr.bac_retour ? ` · ${pr.bac_retour}`"),
    ("RV7", "a zone still awaited", "js", "absente ? `pas de zone : formation absente", "false ? `pas de zone : formation absente"),
    ("RV7", "the counts outside terminale undated", "js", "${sv && sv.absente ? ` de ${esc(r.session)}` : \"\"}", ""),
    ("RV7", "the comparator's newest row removed", "js", "...(cmpSv ? [[`Taux d'accès ${esc(cmpSv.session)}, tous candidats`", "...(false ? [[`Taux d'accès ${esc(cmpSv.session)}, tous candidats`"),
    ("RV7", "few candidates unsaid in the comparator", "js", "${suivPeu(f.taux_suivant) ? `<div", "${false ? `<div"),
    ("RV7", "the comparator's note not inserted", "js", "</button></p>${cmpNote}${tousNote(F)}", "</button></p>${tousNote(F)}"),
    ("RV7", "the comparator's official rate undated", "js", "[f.record, f.taux_suivant].filter(Boolean)", "[f.record]"),
    ("RV7", "the former calculation tagged with nothing to compare", "js", "return !!r && ss.some((s) => s >= r.depuis) &&", "return !!r &&"),
]
REELS = [
    ("RV4", "the old rule", "rp", GATE, "if int(session) != int(latest):"),
    ("RV4", "the server page keeps the 2024 rate alone", "seo", 'rec["suivant"] = RP.taux_suivants(con, [cod]).get(cod)', 'rec["suivant"] = RP.taux_suivants(con, [cod]).get(cod) if rec["session"] == last else None'),
    ("RV4", "off the newest map, unsaid", "seo", 'suivi["actif"] and (parti or cod in', 'suivi["actif"] and (cod in'),
    ("RV4", "the official rate first", "seo", "{tile(f\"Taux d'accès {esc(r['suivant']['session'])}\"", "{tile(f\"Taux d'accès {esc(r['session'])}\", esc(pct(r['taux_acces_ens'])), \"indicateur officiel\")}{tile(f\"Taux d'accès {esc(r['suivant']['session'])}\""),
]


@check("RV5 mutation test: every seeded bug is caught by the check it targets")
def rv5(c: Ctx):
    fns, rates, perdus, casses = {n.split()[0]: f for n, f in CHECKS}, [], [], []
    liste = MUTANTS + (REELS if c.real else [])
    for cible, nom, k, a, b in liste:
        if c.src[k].count(a) != 1:
            perdus.append(nom)
            continue
        try:
            ok = fns[cible](Ctx(c.db, c.real and cible == "RV4", **{k: c.src[k].replace(a, b)}))[0]
        except Exception:  # noqa: BLE001  (a mutant that breaks the code is caught)
            ok = False
            casses.append(nom)
        if ok:
            rates.append(nom)
    # the comparator's gate is the page's own (the route itself is run by RV4)
    api = apitext.chemin(ROOT / "suptracker" / "api.py").read_text(encoding="utf-8")
    porte = 'if RP.page_courante(con, rec["cod_aff_form"], rec["session"]) else None' in api
    return not rates and not perdus and porte, f"{len(liste)} mutants ({len(casses)} stop the code: {casses}); survivors {rates}; anchors not found {perdus}; comparator gate {porte}"


@check("RV6 docs: README section, rule, journal, test file and its duration")
def rv6(c: Ctx):
    m, bad = memoire.texte(), []
    if "redteam_revenues.py" not in (ROOT / "README.md").read_text(encoding="utf-8"):
        bad.append("README")
    if "redteam_revenues.py" not in m or "sprint 12.4" not in m:
        bad.append("rule or journal")
    if not (ROOT / "tests" / "test_revenues.py").is_file() or '"tests/test_revenues.py"' not in (ROOT / "tests" / "durations.json").read_text(encoding="utf-8"):
        bad.append("test or duration")
    return not bad, f"{bad}"


def run(db=DB, real=False):
    c, out = Ctx(db, real), []
    for name, fn in CHECKS:
        try:
            ok, d = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, d = False, f"{type(e).__name__}: {e}"
        out.append({"check": name, "ok": bool(ok), "detail": str(d)})
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", type=Path, default=DB)
    ap.add_argument("--real", action="store_true")
    a = ap.parse_args()
    res = run(a.db, a.real)
    for r in res:
        print("PASS" if r["ok"] else "FAIL", r["check"], "|", r["detail"][:1200])
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    raise SystemExit(main())
