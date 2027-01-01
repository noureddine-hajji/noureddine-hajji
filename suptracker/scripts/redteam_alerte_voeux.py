"""Red team of sprint 13.1 (31 December 2026): the alert « Aucun vœu de sécurité solide » of Mes vœux and the button that follows it.

    python scripts/redteam_alerte_voeux.py [--db PATH] [--real] [--checks AV1,AV2] [--browser]

  AV1 the box: three sentences at most, 30 words each, 60 in all; ONE action; who to talk to; « Pourquoi ? » closed under it. A bac techno or
      pro whose series is not said is sent to « Mon profil », everyone else to « Compléter ma liste ». No chance, no tutoiement
  AV2 the reasons: every sécurité of the list that is not solid is named with its own reason, a solid one never; no reason invented for a
      list without a sécurité; every stored name escaped. With --real, the reasons against the rows' own rates
  AV3 nothing lost: what the long box said stands under « Pourquoi ? » (the six general reasons with the thresholds of ZONE_RULES, the
      reserved places, the bac without a mention, the series, the « accès très ouvert » licence)
  AV4 the count beside the button: solid and to confirm never added up without a word, the paid private ones apart, « Accès très ouvert » for
      a bac général alone and in its own académie alone; no offer of an empty place. Without the
      académie a bac général is never told « none » of them: it is asked for the académie. With --real, eight profiles against a count in Python
  AV5 « Compléter ma liste »: a licence that called everybody is never called too selective
  AV6 the wiring: the button counts before it opens, the page opens on the same boxes, the solid ones first, the paper opens the fold
  AV7 (--browser) 375 px light and dark: the box, the fold closed, the action's focus; the count beside the button = the count of the page it
      opens; no empty page from a town without a sécurité; the solid ones first; no horizontal scroll; 0 JS error
  AV8 mutation test: every seeded bug in AV1-AV6 is caught by the check it targets; a mutant that only crashes is reported apart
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

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import nodefile  # noqa: E402
from redteam_zone_unique import node, top  # noqa: E402

STATIC = ROOT / "suptracker" / "static"
CHECKS = []
HOSTILE = '<img src=x onerror="alert(1)">&'
CHANCE = re.compile(r"(?i)\b(?:chances?|probabilit\w*)\b")
TU = re.compile(r"(?i)\b(?:tu|ton|ta|tes|toi)\b")
COMMERCE = "metiers du commerce et de la vente option a animation et gestion d espace commercial"
# typed here on purpose: the words of the page never prove themselves
R = {"securite_access": 70, "solide_access": 80, "mesure_access": 90, "securite_cdf": .5}
PRE = f"const ZONE_RULES = {json.dumps(R)}, VRAI = {{}}, SMALL_COHORT_TXT = 'PETIT EFFECTIF', isNum = (x) => typeof x === 'number' && Number.isFinite(x);\n"
BOX = ["esc", "fmt", "VX_MSG", "VX_VOIE_TXT", "VX_RAISON", "vxPeuTxt", "vxNoms", "vxRaisons", "vxPourquoi", "vxAgir", "vxAlerte", "filetTxt", "vxMessages"]


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self, db: Path | None = None, real: bool = False, browser: bool = False):
        self.db = db if db and Path(db).exists() else None
        self.real, self.browser = real, browser
        self.js = (STATIC / "app.js").read_text(encoding="utf-8")
        self.css = (STATIC / "style.css").read_text(encoding="utf-8")
        self._cl = None

    def get(self, url: str):
        if self._cl is None:
            os.environ["SUPTRACKER_DB"] = str(self.db)
            from fastapi.testclient import TestClient
            from suptracker import api
            self._cl = TestClient(api.app)
        r = self._cl.get(url)
        assert r.status_code == 200, (url, r.status_code)
        return r.json()


def boites(js: str, cas: list[dict]) -> list[str]:
    """The messages of Mes vœux, drawn by the page's own functions; what other red teams read (the notes) is a mark here."""
    stubs = """
let PROF = null, PEU = 0;
const store = { get: (k, d) => (k === "profile" ? PROF : d) }, vxProfile = (p) => p, zoneWhyData = (v) => (v.why ? { unc: v.why } : null), lpsListe = () => "";
const vxPeuPublie = () => PEU, ouvertPasFilet = () => " NOTE-OUVERT.", placesPrioNote = () => " NOTE-PLACES.", vxSansMentionNote = () => " NOTE-MENTION.";
const vxVoieNote = () => (PROF && PROF.serie !== "bg" && !PROF.voie ? " NOTE-SERIE." : "");
"""
    return node(js, BOX, f"{json.dumps(cas)}.map((c) => {{ PROF = c.prof; PEU = c.peu || 0; return vxMessages(c.L, !!c.phone, c.vx); }})", prelude=PRE + stubs)


def lecture(sec: int, code: str = "aucune_securite") -> dict:
    return {"zones": {"securite": sec}, "filets": 1, "filets_codes": ["1"], "messages": [{"code": code, "niveau": "warn" if code == "aucune_securite" else "info"}]}


def voeu(code, why=None, zone="securite", unc=True, **kw) -> dict:
    return {"cod_aff_form": str(code), "etablissement": f"Lycée {code}", "zone": zone, "uncertain": unc, "small_cohort": False, "status": "ok", "lec": {"x": 1}, "why": why, **kw}


def nu(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html).replace("&nbsp;", " ")).strip()


def phrases(txt: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.!?])\s+", txt) if s.strip()]


BG, BT, BP = {"serie": "bg"}, {"serie": "bt", "voie": "stmg_merc"}, {"serie": "bp", "voie": COMMERCE}


@check("AV1 the box: three sentences, 60 words, one action, who to talk to, « Pourquoi ? » closed")
def av1(c: Ctx):
    bad = []
    cas = [dict(prof=p, L=lecture(s), vx=[voeu(i, "proche") for i in range(s)], peu=n, phone=ph)
           for p in (BG, BT, BP, {"serie": "bt"}, {"serie": "bp"}, None) for s in (0, 1, 4) for n in (0, 1, 3) for ph in (False, True)]
    for k, h in zip(cas, boites(c.js, cas)):
        ici = (k["prof"], k["L"]["zones"], k["peu"])
        if h.count('<details class="vx-pourquoi"><summary>Pourquoi&nbsp;?</summary>') != 1 or re.search(r"<details[^>]*\bopen\b", h) or not h.startswith('<div class="warn vx-alert">'):
            bad.append(("fold", ici))
            continue
        tete = h[:h.index("<details")]
        dit, geste = nu(re.sub(r'<p class="vx-agir.*?</p>', "", tete)), re.findall(r"<(?:button|a)\b[^>]*>(.*?)</(?:button|a)>", tete)
        ph = phrases(dit)
        if len(ph) > 3 or any(len(x.split()) > 30 for x in ph) or len(nu(tete).split()) > 60:
            bad.append(("too long", len(ph), dit[:90]))
        if len(geste) != 1:
            bad.append(("one action", geste))
        sans = bool(k["prof"]) and k["prof"]["serie"] != "bg" and "voie" not in k["prof"]
        if sans != ('href="#/profil"' in tete) or sans == ("data-vx-agir" in tete):
            bad.append(("the action", ici))
        if "votre professeur principal" not in dit:
            bad.append(("who to talk to", dit[:90]))
        if CHANCE.search(nu(h)) or TU.search(nu(h)) or "fermé" in h:
            bad.append(("words", ici))
        if k["peu"] and ("Votre liste n'est pas en cause" not in dit.replace("&#39;", "'") or "nous n'avons pas assez de chiffres publiés" not in dit.replace("&#39;", "'")):
            bad.append(("few published figures", dit[:90]))
    return not bad, f"{len(cas)} boxes; problems {bad[:3]}"


# the reason's own words, typed from the owner's rules (site.md, donnees.md)
DIT = {"proche": "sous 80 %", "muet": "entre 80 et 90 %", "tenue": "ont peu tenu", "une": "l'année d'avant", "route": "votre propre", "intervalle": "hésitent",
       "moyenne": "votre moyenne", "secteur": "autre secteur"}


@check("AV2 the reasons: each sécurité held back is named with its own, a solid one never, names escaped")
def av2(c: Ctx):
    bad = []
    tous = [voeu(i, k) for i, k in enumerate(DIT)]
    cas = [dict(prof=BT, L=lecture(len(tous) + 1), vx=[*tous, voeu("solide", None, unc=False), voeu("cible", None, "cible", False)]),
           dict(prof=BG, L=lecture(2), vx=[voeu("p", None, unc=False, small_cohort=True), voeu("a", None, unc=False, absente_carte=True)]),
           dict(prof=BG, L=lecture(1), vx=[voeu("h", "proche", etablissement=HOSTILE)]),
           dict(prof=BG, L=lecture(1), vx=[voeu("i", "constructor")]),
           dict(prof=BG, L=lecture(0), vx=[voeu("c", None, "cible", False), None]),
           dict(prof=BG, L=lecture(3), vx=[voeu(1, "proche", small_cohort=True, etablissement="Université – Lettres, Limoges ·"), voeu(2, "proche", etablissement="Université – Droit, Limoges"), voeu(3, "une")]),
           dict(prof=BT, L=lecture(1), vx=[voeu(1, "une")]),
           dict(prof=BT, L=lecture(3), vx=[voeu(1, "proche", hors_secteur=True, plafond={"p": 1}), voeu(2, "proche", plafond={"p": 1}), voeu(3, "secteur", hors_secteur=True, plafond={"p": 1})])]
    o = [x.replace("&#39;", "'") for x in boites(c.js, cas)]
    li = [re.findall(r"<li><strong>(.*?)</strong> : (.*?)</li>", x) for x in o]
    for i, k in enumerate(DIT):
        got = [t for n, t in li[0] if n == f"Lycée {i}"]
        if len(got) != 1 or DIT[k] not in nu(got[0]):
            bad.append((k, got))
    if "Lycée solide" in o[0] or "Lycée cible" in o[0]:
        bad.append("a solid one, or a cible, explained")
    if [n for n, _ in li[1]] != ["Lycée p", "Lycée a"] or "PETIT EFFECTIF" not in li[1][0][1] or "dernière carte" not in li[1][1][1]:
        bad.append(("small or absent", li[1]))
    if "<img" in o[2] or "&lt;img" not in o[2]:
        bad.append("hostile name")
    if len(li[3]) != 1 or "native code" in o[3] or "ne suffisent pas" not in li[3][0][1]:
        bad.append(("unknown reason", li[3]))
    if li[4] or "Aucune formation de votre liste n'est un vœu de sécurité" not in o[4] or "fiabilité moyenne ou faible" in o[4]:
        bad.append(("no sécurité at all", li[4]))
    # one line a vœu, each once, its two reasons in it; a name that holds commas is never joined to another, nor left with a stray dot
    if [n for n, _ in li[5]] != ["Université – Lettres, Limoges", "Université – Droit, Limoges", "Lycée 3"] or "sous 80 %. PETIT EFFECTIF" not in nu(li[5][0][1]):
        bad.append(("one line a vœu", li[5]))
    # a bac techno or pro is never told the rate of the bac général, nor the other way round
    if "du bac général" not in li[5][2][1] or "de votre bac" in li[5][2][1] or "de votre bac" not in li[6][0][1] or "général" in li[6][0][1]:
        bad.append(("last year's rate, whose", li[5][2], li[6]))
    # the limit of the fiche for another sector is said beside the first reason, once, and only when it concerns the student
    if [t.count("autre secteur") for _, t in li[7]] != [1, 0, 1] or "sous 80 %. La fiche" not in nu(li[7][0][1]):
        bad.append(("the sector's limit", li[7]))
    n = 0
    if c.real and c.db is not None:
        cs = "7000,6714,6705,6706,6707,6761,2003,2004,2005,2006,8950,8951,8955,9357,3835,3888,5916,7084,3162,3167,9919,10304,13714,24740"
        for prof, q in (({"serie": "bt", "voie": "stmg_merc", "mention": "ab", "academie": "Lyon"}, "serie=bt&voie=stmg_merc&mention_bac=ab"),
                        ({"serie": "bp", "voie": COMMERCE, "mention": "ab", "academie": "Lille"}, f"serie=bp&voie={COMMERCE.replace(' ', '%20')}&mention_bac=ab"),
                        ({"serie": "bt", "mention": "ab", "academie": "Lyon"}, "serie=bt&mention_bac=ab")):
            vx = c.get(f"/api/voeux?ids={cs}&{q}")["voeux"]
            par = raisons_vraies(c, vx, f"const PROF = {json.dumps(prof)};\n")
            tx = {str(v["cod_aff_form"]): v.get("taux_zone") if v.get("taux_zone") is not None else v.get("taux_acces_ens") for v in vx}
            for v in vx:
                held = v.get("zone") == "securite" and bool(v.get("uncertain") or v.get("small_cohort") or v.get("absente_carte"))
                k = par.get(str(v["cod_aff_form"]), [])
                n += held
                if held != bool(k) or "autre" in k:
                    bad.append(("real", v["cod_aff_form"], held, k))
                t = tx[str(v["cod_aff_form"])]
                if ("proche" in k and not t < 80) or ("muet" in k and not 80 <= t < 90) or ("petit" in k) != (held and bool(v.get("small_cohort"))):
                    bad.append(("real rate", v["cod_aff_form"], k, t))
        if n < 5:
            bad.append(("too few real rows to prove anything", n))
    return not bad, f"{len(cas)} lists, {n} real sécurités held back; problems {bad[:3]}"


def raisons_vraies(c: Ctx, vx: list, pre: str) -> dict:
    """{code: [reasons]} by the whole script of the page, run in Node on the server's own rows."""
    prog = pre + "const F = vxRaisons(IN_VX.map((v) => ({ ...v, etablissement: String(v.cod_aff_form), complement: null, ville: null, filiere: null })), PROF), out = {};\n"
    return page_node(c, prog.replace("IN_VX", json.dumps(vx)) + "F.forEach(([x, ks]) => { out[x] = ks; }); return out;")


def page_node(c: Ctx, corps: str):
    """The whole app.js in Node without a page: enough for its pure functions. `corps` is a function body."""
    faux = """
const rien = () => {}, el = new Proxy(function () {}, { get: (t, k) => (k === Symbol.toPrimitive ? () => "" : k === "forEach" ? rien : el), apply: () => el, set: () => true, has: () => false });
globalThis.window = { addEventListener: rien, matchMedia: () => ({ matches: false, addEventListener: rien }), location: { hash: "", search: "", href: "http://x/", origin: "http://x" } };
globalThis.document = el; globalThis.location = window.location; globalThis.localStorage = { getItem: () => null, setItem: rien, removeItem: rien }; globalThis.sessionStorage = localStorage;
globalThis.matchMedia = window.matchMedia; globalThis.addEventListener = rien; globalThis.history = { replaceState: rien, pushState: rien, state: null };
globalThis.fetch = () => new Promise(rien); globalThis.MutationObserver = globalThis.IntersectionObserver = globalThis.ResizeObserver = class { observe() {} disconnect() {} };
"""
    prog = faux + "process.on('unhandledRejection', () => {});\n(async () => { const f = new Function(" + json.dumps(c.js + "\n;return (async () => { " + corps + " })();") + "); process.stdout.write(JSON.stringify(await f()), () => process.exit(0)); })().catch((e) => { console.error(e); process.exit(1); });"
    r = nodefile.run([shutil.which("node"), "-e", prog], capture_output=True, text=True, timeout=300)
    if r.returncode:
        raise RuntimeError(r.stderr[-500:])
    return json.loads(r.stdout)


@check("AV3 nothing lost: what the long box said stands under « Pourquoi ? »")
def av3(c: Ctx):
    bad = []
    a, f, z = (x.replace("&#39;", "'") for x in boites(c.js, [dict(prof={"serie": "bt"}, L=lecture(2), vx=[voeu(1, "proche"), voeu(2, "tenue")]),
                                                              dict(prof=BG, L=lecture(2, "filet_ouvert"), vx=[voeu(1, "proche"), voeu(2, "tenue")]),
                                                              dict(prof=BG, L=lecture(0, "filet_ouvert"), vx=[voeu(1, None, "ouvert", False)])]))
    pli = nu(a[a.index("<details"):])
    general = ("un taux sous 80 %", "entre 80 et 90 %", "comparables tiennent un an après", "des chiffres qui hésitent", "ont peu tenu", "peu d'admis de votre bac",
               "une seule campagne", "de votre propre série", "candidats d'un autre secteur")
    for t in (*general, "NOTE-OUVERT.", "NOTE-PLACES.", "NOTE-MENTION.", "NOTE-SERIE.", "les admis ressemblent à votre profil", "le taux d'accès est élevé", "fiabilité moyenne ou faible"):
        if t not in pli:
            bad.append(("lost", t))
    if any(t in nu(a[:a.index("<details")]) for t in ("NOTE-", "un taux sous")):
        bad.append("a note outside the fold")
    if any(t not in nu(f) for t in general) or "vx-alert" in f or "data-vx-agir" in f:
        bad.append("the net's message lost its reasons, or became an alert")
    if "<details" in z:
        bad.append("the net without a sécurité: an empty fold")
    lim = [s for h in (a, f) for s in phrases(nu(re.sub(r"</(?:li|p|ul|summary)>", ". ", h))) if len(s.split()) > 30]
    if lim:
        bad.append(("over 30 words", lim[0][:90]))
    return not bad, f"{bad[:4]}"


AIRE = ["esc", "fmt", "CARTE_KM_DEFAULT", "cpSplit", "carteAcadDe", "cpAutour", "procheZones", "aireOu", "cpAutourNom", "aireTotal", "aireTxt", "aireLues", "aireCompte", "acadCentre", "aireOffres", "haversineKm", "autresLieux", "lieuTient", "carteKm", "carteCommon",
        "carteInLieu", "cpAucunePourquoi", "carteSorte", "aireVide", "ouvertMuet", "CP_ACAD", "cpOuvertMuet"]
AIRE_PRE = 'const KW_INTERNAT = [], SERIE_SHORT = { bg: "bac général", bt: "bac techno", bp: "bac pro" }, acadLieu = (a) => "Académie " + a, carteZonesLocal = (z) => z, ailleurs = (a, b) => !!a && !!b && a !== b, isNum = (x) => typeof x === "number" && Number.isFinite(x);\n'


def monde() -> tuple[list, dict]:
    """Four académies on a line, 100 km apart: A holds nothing for the profile, B two to confirm, C a solid one and one to confirm, D a paid one."""
    rows, lon = [], {"A": 0.0, "B": 1.3, "C": 2.6, "D": 3.9}
    def r(code, a, statut="public", **kw):
        rows.append({"cod_aff_form": code, "academie": a, "lat": 46.0, "lon": lon[a], "statut": statut, **kw})
    r("a1", "A"); r("a2", "A", plafond=True); r("a3", "A", stats=False)
    r("b1", "B"); r("b2", "B"); r("c1", "C"); r("c2", "C", plafond=True); r("d1", "D", "prive")
    z = {"zones": {"a1": "cible", "a3": "securite", "b1": "securite", "b2": "securite", "c1": "securite", "c2": "securite", "d1": "securite"},
         "incertaines": ["b1"], "petites": ["b2"], "ouvertes": ["a1", "b1"]}
    return rows, z


def vide_dit(c: Ctx, off: list) -> list:
    """Nothing in the student's own place: the fee-charging schools near are neither denied nor called « ailleurs », and stay offered."""
    bad = []
    profs = {"bg": {"serie": "bg", "academie": "A"}, "bg?": {"serie": "bg"}, "bt": {"serie": "bt"}, "bp": {"serie": "bp", "academie": "A"}}
    cas = [(h, q, p, x, pay) for h in (True, False) for q in profs for p in (0, 1, 5) for x in (off, []) for pay in (False, True) if not (p and pay)]
    for (h, q, p, x, pay), g in zip(cas, node(c.js, AIRE, f"{json.dumps([(h, profs[q], *z) for h, q, *z in cas])}.map((a) => aireVide(...a))", prelude=AIRE_PRE)):
        t, ici, o = nu(g["html"]).replace("&#39;", "'"), (h, q, p, len(x), pay), q == "bg"
        if ("hors établissements privés payants" in g["dit"]) != (not pay and bool(p or not x)) or (o != ("accès très ouvert" in g["dit"])) or h != ("50 km" in g["dit"].replace("\u202f", " ").replace("\xa0", " ")):
            bad.append(("empty place, the fact", ici, g["dit"]))
        # a bac général without an académie: « unknown » is never printed « none »; what is missing is asked for
        if (q == "bg?") != ("dépend de votre académie" in t) or (q == "bg?") != ('href="#/profil">Indiquer mon académie' in g["html"]) or ("ni ailleurs en France" in t) != (not x and q != "bg?") or (q == "bg?" and "ni accès" in t):
            bad.append(("the académie not given", ici, t))
        ou, pv = g["html"].find("Il y en a ailleurs"), g["html"].find('data-cp-ou="prive"')
        if (ou >= 0) != bool(x) or (pv >= 0) != bool(p) or g["html"].count("data-cp-ou=") != len(x) + bool(p) or (p and "Il y en a aussi dans des établissements privés payants" not in t) or (p > 1 and "les 5" not in t):
            bad.append(("empty place, the offers", ici, t))
        if x and p and g["html"].rfind("</div>", ou, pv) < 0:
            bad.append(("fee-charging called « ailleurs »", ici))
        if any(len(s.split()) > 30 for s in phrases(nu(re.sub(r'<div.*?</div>', '', g["html"]).replace(" :</p>", ".</p>")))):
            bad.append(("over 30 words", t))
    return bad


@check("AV4 the count beside the button, and the places offered when there is nothing")
def av4(c: Ctx):
    bad = []
    rows, z = monde()
    o = node(c.js, AIRE, f"""(() => {{ const rows = {json.dumps(rows)}, Z = {json.dumps(z)}, L = (serie, academie) => aireLues(rows, Z, {{ serie, academie }}), F = (v) => ({{ lieu: {{ t: "acad", v }} }});
      const bt = L("bt", "A"), bg = L("bg", "A");
      return {{ bt: bt.map(([f, k]) => [f.cod_aff_form, k]), bg: bg.map(([f, k]) => [f.cod_aff_form, k]), muet: L("bg", "").map(([f, k]) => [f.cod_aff_form, k]), chezC: L("bt", "C").map(([f, k]) => [f.cod_aff_form, k]),
        A: aireCompte(bt, F("A"), false), Abg: aireCompte(bg, F("A"), false), D: aireCompte(bt, F("D"), false), Dp: aireCompte(bt, F("D"), true),
        ville: aireCompte(bt, {{ autour: {{ lat: 46, lon: 1.3, km: 50 }} }}, false),
        off: aireOffres(bt, rows, null, "A", false), offP: aireOffres(bt, rows, null, "A", true), offV: aireOffres(bt, rows, {{ lat: 46, lon: 2.6 }}, "C", false), offA: aireOffres(bt, rows, {{ lat: 46, lon: 0 }}, "A", false), rien: aireOffres([], rows, null, "A", false), perdu: aireOffres(bt, [], null, "A", false),
        t: [aireTxt({{ securite: 1, confirmer: 22, ouvert: 3 }}, false), aireTxt({{ securite: 0, confirmer: 0, ouvert: 21 }}, true), aireTxt({{ securite: 2, confirmer: 1, ouvert: 1 }}, true)],
        n: [cpAutourNom("ICI", false, null), cpAutourNom("ICI", true, null), cpAutourNom("ICI", true, {{ securite: 0, confirmer: 0, ouvert: 21 }}), cpAutourNom("ICI", true, {{ securite: 3, confirmer: 0, ouvert: 0 }})],
        boites: [{{ serie: "bg", academie: "A" }}, {{ serie: "bg" }}, {{ serie: "bg", academie: "Etranger" }}, {{ serie: "bt" }}].map((p) => procheZones(p).length),
        carte: [["bg", "A"], ["bg", ""], ["bt", ""], ["bg", "Etranger"]].flatMap(([serie, academie]) => [null, {{ lat: 46, lon: 0 }}].map((h) => cpAutour([{{ formations: [] }}], h, carteAcadDe({{ academie }}), {{ serie, academie }}))) }}; }})()""", prelude=AIRE_PRE)
    if o["bt"] != [["b1", "confirmer"], ["b2", "confirmer"], ["c1", "securite"], ["c2", "confirmer"], ["d1", "securite"]]:
        bad.append(("bac techno", o["bt"]))
    if dict(o["bg"]) != {**dict(o["bt"]), "a1": "ouvert"}:
        bad.append(("bac général: its own académie's very open ones, no other", o["bg"]))
    if dict(o["chezC"]).get("c2") != "securite":
        bad.append("the fiche's cap applied to the student's own secteur")
    # no académie given: no very open one is read, its box is not ticked, the button does not name it, and the card asks for the académie
    if dict(o["muet"]) != {**dict(o["bt"]), "c2": "securite"} or o["boites"] != [3, 2, 3, 2]:
        bad.append(("no académie", o["muet"], o["boites"]))
    dits = [("accès très ouverts" in x, "dépend de votre académie" in x, "Indiquez votre académie" in x, x.count("data-cp-autour"), x.count('href="#/profil">Indiquer mon académie')) for x in o["carte"]]
    if dits != [(True, False, False, 1, 0)] * 2 + [(False, False, True, 0, 1), (False, True, False, 1, 1), (False, False, True, 0, 1), (False, False, False, 1, 0), (False, False, False, 0, 0), (True, False, False, 1, 0)]:
        bad.append(("the card, with and without a place", dits))
    vide = {"securite": 0, "confirmer": 0, "ouvert": 0, "prive": 0}
    if o["A"] != vide or o["Abg"] != {**vide, "ouvert": 1} or o["D"] != {**vide, "prive": 1} or o["Dp"] != {**vide, "securite": 1} or o["ville"] != {**vide, "confirmer": 2}:
        bad.append(("counts", o["A"], o["Abg"], o["D"], o["Dp"], o["ville"]))
    ou = lambda xs: [(x["lieu"] or {"v": "France"})["v"] for x in xs]      # noqa: E731
    if ou(o["off"]) != ["B", "C", "France"] or ou(o["offV"])[0] != "C" or o["rien"] or "B" not in ou(o["perdu"]):
        bad.append(("offers", ou(o["off"]), ou(o["offV"]), o["rien"]))
    if any(x["n"]["securite"] + x["n"]["confirmer"] + x["n"]["ouvert"] < 1 for k in ("off", "offP", "offV", "offA", "perdu") for x in o[k]):
        bad.append("an empty place offered")
    if o["t"] != ["1 solide, 22 à confirmer", "aucune solide, aucune à confirmer, 21 accès très ouverts", "2 solides, 1 à confirmer, 1 accès très ouvert"]:
        bad.append(("words", o["t"]))
    if "accès très ouvert" in o["n"][0] or any("accès très ouvert" not in x for x in o["n"][1:3]) or "sécurité" in o["n"][2] or "accès" in o["n"][3]:
        bad.append(("the button's name", o["n"]))
    bad += vide_dit(c, o["off"])
    vrais = []
    if c.real and c.db is not None:
        vrais, b = reel(c)
        bad += b
    return not bad, f"real solid/to confirm/open {vrais}; problems {bad[:3]}"


PROFILS = {"bg fort": ("spe1=MATHS&spe2=PC&mention_bac=tb", "bg"), "bg moyen": ("spe1=MATHS&spe2=SES&mention_bac=ab", "bg"), "bg sans mention": ("spe1=SES&spe2=HGGSP&mention_bac=sansmention", "bg"),
           "bg rattrapage": ("spe1=SES&spe2=HGGSP&mention_bac=rattrapage", "bg"), "bt STMG": ("serie=bt&voie=stmg_merc&mention_bac=sansmention", "bt"), "bt sans série": ("serie=bt&mention_bac=ab", "bt"),
           "bp commerce": (f"serie=bp&voie={COMMERCE.replace(' ', '%20')}&mention_bac=sansmention", "bp"), "bp commerce ab": (f"serie=bp&voie={COMMERCE.replace(' ', '%20')}&mention_bac=ab", "bp")}


def reel(c: Ctx):
    """Eight profiles, two académies: the page's count against one in Python, on the server's own answers."""
    bad, dit = [], []
    couche = c.get("/api/carte/couche")
    Z = {k: c.get(f"/api/carte/zones?diplome=*&{q}") for k, (q, _) in PROFILS.items()}
    out = page_node(c, f"""const C = await coucheDecode({json.dumps(couche)}), Z = {json.dumps(Z)}, P = {json.dumps({k: s for k, (_, s) in PROFILS.items()})}, o = {{}};
      for (const k of Object.keys(P)) for (const a of ["Limoges", "Lille"]) o[k + "|" + a] = aireCompte(aireLues(C.rows, Z[k], {{ serie: P[k], academie: a, mention: null }}), {{ lieu: {{ t: "acad", v: a }} }}, false);
      // the review's own case: a bac général at the rattrapage, the town of Limoges, no académie; then the same student with it
      const V = {{ lat: 45.83, lon: 1.26 }}, W = {{ autour: {{ ...V, km: CARTE_KM_DEFAULT }} }}, limoges = ["", "Limoges"].map((academie) => {{ const p = {{ serie: "bg", academie, mention: null }}, l = aireLues(C.rows, Z["bg rattrapage"], p); return [aireCompte(l, W, false).ouvert, aireVide(true, p, 0, [], false).html]; }});
      return {{ limoges, o, rows: C.rows.map((f) => [f.cod_aff_form, f.academie, f.statut, f.stats === false, autresLieux(f).map((p) => p[4])]) }};""")
    (n0, sans), (n1, _) = out["limoges"]
    if n0 or n1 < 15 or "ni accès" in sans or "ni ailleurs" in sans or "Indiquer mon académie" not in sans:
        bad.append(("Limoges without an académie", n0, n1, nu(sans)))
    for k, (_, serie) in PROFILS.items():
        z = Z[k]
        doute, ouv = set(z["incertaines"]) | set(z["petites"]), set(z["ouvertes"]) if serie == "bg" else set()
        for a in ("Limoges", "Lille"):
            n = {"securite": 0, "confirmer": 0, "ouvert": 0, "prive": 0}
            for code, acad, statut, sans, campus in out["rows"]:
                if (acad != a and a not in campus) or sans:
                    continue
                sorte = "ouvert" if code in ouv and acad == a else ("confirmer" if code in doute else "securite") if z["zones"].get(code) == "securite" else None
                if sorte:
                    n["prive" if statut == "prive" else sorte] += 1
            if out["o"][f"{k}|{a}"] != n:
                bad.append((k, a, out["o"][f"{k}|{a}"], n))
            dit.append(f"{k} {a} {n['securite']}/{n['confirmer']}/{n['ouvert']}")
    return dit, bad


@check("AV5 « Compléter ma liste »: a licence that called everybody is never « trop sélective »")
def av5(c: Ctx):
    g = lambda *pour, att=(): {"pour": list(pour), "atteignables": [{"zone": z} for z in att]}      # noqa: E731
    vx = [{"cod_aff_form": 1, "zone": "ouvert"}, {"cod_aff_form": "2", "zone": "ambitieux"}, None]
    cas = [([g("1")], "bg"), ([g("2")], "bg"), ([g("1"), g("2")], "bg"), ([g(att=["ouvert"])], "bg"), ([g("2")], "bt"), ([{}], "bp")]
    o = node(c.js, AIRE, f"{json.dumps(cas)}.map(([f, s]) => cpAucunePourquoi(f, {json.dumps(vx)}, s))", prelude=AIRE_PRE)
    bad = []
    sel = ["l'accès y est trop sélectif" in x for x in o]
    ouv = ["n'est pas trop sélective" in x for x in o]
    if sel != [False, True, True, False, True, True] or ouv != [True, False, True, True, False, False]:
        bad.append((sel, ouv))
    if any(len(s.split()) > 30 for x in o for s in phrases(x)) or any(CHANCE.search(x) or TU.search(x) or re.search(r"\d", x) for x in o):
        bad.append("words")
    if any("Ce n'est pas un jugement sur votre dossier" not in x for x in o):
        bad.append("the judgement sentence")
    if "${cpAucunePourquoi(d.filieres, vxLastRows, serie)}" not in top(c.js, "loadCompleter"):
        bad.append("not wired")
    return not bad, f"{bad}"


def joue(js: str, names: list[str], prelude: str, corps: str):
    """Page functions played in Node on a toy page; `corps` is an async body."""
    prog = prelude + "\n".join(top(js, n) for n in names) + "\n(async () => { " + corps + " })().then((o) => process.stdout.write(JSON.stringify(o)), (e) => { console.error(e); process.exit(1); });"
    r = nodefile.run([shutil.which("node"), "-e", prog], capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise RuntimeError(r.stderr[-500:])
    return json.loads(r.stdout)


def compte_joue(c: Ctx) -> list:
    """The count arrives after the page was left, or the card drawn again: nothing is written on it. Still there: it is."""
    o = joue(c.js, ["bindAutour"], """const navigator = {}, document = { activeElement: null }, CARTE_KM_DEFAULT = 50, villeDepart = () => null, carteAcadDe = () => "A", aireOu = () => "ICI", aireLieu = () => ({}), ouvreProche = () => {}, dire = () => {};
const aireLire = async () => ({ rows: [], lues: [] }), aireTotal = (n) => n.t, cpAutourNom = () => "COMPTE", aireTxt = () => "deux", aireOffres = () => [], aireVide = () => ({ dit: "", html: "VIDE" }), procheZones = () => [], ouvertMuet = () => MUET;
let N = 0, MUET = false; const aireCompte = () => ({ t: N, prive: 0 });
""", """const out = [];
      for (const [n, ici, tient] of [[2, true, true], [2, false, true], [2, true, false], [0, true, true], [0, false, true]]) {
        N = n; const b = { textContent: "AVANT" }, k = { textContent: "AVANT" };
        const zone = { isConnected: tient, innerHTML: "AVANT", contains: () => false, querySelectorAll: () => [], querySelector: (s) => (s === "#cp-compte" ? k : b) };
        bindAutour({ querySelector: (s) => (s === "#cp-autour" ? zone : null) }, { serie: "bt" }, false, () => ici); await new Promise((f) => setTimeout(f, 5)); out.push([b.textContent, k.textContent, zone.innerHTML]); }
      // nothing in the whole of France: the advice above stops sending to an empty search, unless the académie is still to say
      N = 0; for (const m of [false, true]) { MUET = m; const but = { textContent: "BUT" }, tri = { la: 1, remove() { this.la = 0; } }, zone = { isConnected: true, contains: () => false, querySelectorAll: () => [], querySelector: () => ({}) };
        bindAutour({ querySelector: (s) => (s === "#cp-autour" ? zone : s === "[data-cp-filtre]" ? tri : but) }, { serie: "bt" }, false, () => true); await new Promise((f) => setTimeout(f, 5)); out.push([but.textContent, tri.la]); }
      return out;""")
    a, conseil = "AVANT", o[5:]
    o = o[:5]
    if conseil != [["Regardez aussi d'autres filières.", 0], ["BUT", 1]] or "data-cp-but" not in top(c.js, "loadCompleter") or "data-cp-filtre" not in top(c.js, "loadCompleter") \
            or 'const avecOuvert = procheZones(vxProfile(prof)).includes("ouvert");' not in c.js or '${avecOuvert ? ` et « ${esc(carteLabel("ouvert"))} »`' not in c.js:
        return [("the advice towards an empty search", conseil)]
    return [] if o == [["COMPTE", "Deux, dans toutes les filières.", a], [a, a, a], [a, a, a], [a, a, "VIDE"], [a, a, a]] else [("the count on a page already left", o)]


def agir_joue(c: Ctx) -> list:
    """« Voir des vœux plus sûrs »: the card; the counted button when the card says it has nothing solid."""
    o = joue(c.js, ["bindVxAgir"], "", """const out = [];
      for (const [aucune, bouton] of [[1, 1], [1, 0], [0, 1], [0, 0]]) { const vu = [], el = (n) => ({ focus: () => vu.push(n), scrollIntoView: () => vu.push(n) }), card = { ...el("carte"), querySelector: (s) => (s === "#cp-aucune" ? (aucune ? {} : null) : s === "#cp-autour button, #cp-autour a" ? (bouton ? el("bouton") : null) : null) }, b = {};
        globalThis.$view = { querySelector: () => b }; globalThis.document = { getElementById: () => card }; bindVxAgir(); b.onclick(); out.push(vu); }
      return out;""")
    return [] if o == [["bouton"] * 2, *[["carte"] * 2] * 3] else [("where the action goes", o)]


def payant_joue(c: Ctx) -> list:
    """The box « établissements privés payants » goes with every button that opens the search, and the list starts from nothing else."""
    o = joue(c.js, ["bindAutour", "ouvreProche"], """const navigator = {}, document = { activeElement: null }, CARTE_KM_DEFAULT = 50, villeDepart = () => null, carteAcadDe = () => "A", aireOu = () => "ICI", aireLieu = () => ({}), dire = () => {}, location = {}, store = { set: () => {} };
const aireLire = async () => ({ rows: [], lues: [1] }), aireTotal = (n) => n.t, cpAutourNom = () => "COMPTE", aireTxt = () => "deux", aireOffres = () => [{ lieu: { t: "acad", v: "B" } }, { lieu: null }], aireVide = () => ({ dit: "", html: "" }), procheZones = () => [], ouvertMuet = () => false;
let N = 2, carteUI = {}; const aireCompte = () => ({ t: N, prive: 1 });
""", """const out = [], clic = async (x) => { carteUI = {}; await x.onclick(); out.push([carteUI.pendingProche, carteUI.prochePayant, carteUI.procheOu && (carteUI.procheOu.v || carteUI.procheOu), location.hash]); };
      for (const payant of [false, true]) { N = 2; const b = { textContent: "", isConnected: true, setAttribute() {}, removeAttribute() {} }, z = { isConnected: true, querySelector: () => b };
        bindAutour({ querySelector: () => z }, {}, payant, () => true); await clic(b);
        N = 0; const ou = ["0", "1", "prive"].map((cpOu) => ({ dataset: { cpOu } })), v = { isConnected: true, contains: () => false, querySelector: () => b, querySelectorAll: () => ou };
        bindAutour({ querySelector: (s) => (s === "#cp-autour" ? v : null) }, {}, payant, () => true); await new Promise((f) => setTimeout(f, 5)); for (const x of ou) await clic(x); }
      return out;""")
    want = [[True, pay or ou == "prive", {"prive": None}.get(ou, ou), "#/carte"] for pay in (False, True) for ou in (None, "B", "france", "prive")]
    return [] if o == want else [("the box of the fee-charging schools", o)]


@check("AV6 the wiring: count, then open; the same boxes; the solid ones first; the fold on paper")
def av6(c: Ctx):
    bad, js = [], c.js
    b = top(js, "bindAutour")
    for t, why in (("if (!n || aireTotal(n)) ouvreProche(null, payant);", "an empty page can open"), ("if (!current() || !b.isConnected) return;", "the page left before the count"),
                   ("navigator.connection.saveData", "the line that spares data"), ("if (la) { zone.tabIndex = -1; zone.focus(", "the focus lost with the button")):
        if t not in b:
            bad.append(why)
    bad += compte_joue(c) + agir_joue(c) + payant_joue(c)
    if '"solides"; carteUI.page = 0;' not in js or '(tri === "solides" ? (carteSorte(b) === "securite") - (carteSorte(a) === "securite") : 0) || rang(b)' not in js:
        bad.append("the solid ones are not first")
    if 'zones: procheZones(VP), q: ""' not in js or "carteUI.pendingProche = false; carteUI.procheOu = null;" not in js:
        bad.append("the page's boxes")
    if "details.vx-pourquoi:not([open])" not in js[js.index('window.addEventListener("beforeprint"'):][:400]:
        bad.append("folded on paper")
    if not re.search(r"\.vx-pourquoi > summary \{[^}]*min-height: 44px", c.css) or c.css.index(".vx-pourquoi > summary {") > c.css.index("audit 12, lot 3 [f]"):
        bad.append("the fold's 44 px, or its place in the sheet")
    if '.vx-pourquoi > summary::after { content: "+";' not in c.css or '.vx-pourquoi[open] > summary::after { content: "\\2212";' not in c.css:
        bad.append("the fold's sign")
    if "bindVxAgir();" not in top(js, "viewVoeux") or "c.tabIndex = -1;" not in top(js, "bindVxAgir"):
        bad.append("the action does nothing")
    # the shared and the one-page lists have their own short words, printed: no fold, no button there
    if "vxAlerte(" in top(js, "upZonesHtml") or "Aucun vœu de sécurité solide dans cette liste" not in top(js, "upZonesHtml"):
        bad.append("the shared list")
    return not bad, f"{bad}"


BROWSER = r"""
const { chromium } = require("playwright");
(async () => {
  const [B, cas] = [process.argv[1], JSON.parse(process.argv[2])], b = await chromium.launch(), out = { errs: [], o: {} };
  for (const [nom, prof, voeux, dark, ville] of cas) {
    const c = await b.newContext({ viewport: { width: 375, height: 812 }, isMobile: true, hasTouch: true, colorScheme: dark ? "dark" : "light" }), p = await c.newPage(), r = {};
    p.on("pageerror", (e) => out.errs.push(nom + " " + e)); await p.route(/openstreetmap/, (x) => x.abort());
    await c.addInitScript(([a, v, d]) => { if (sessionStorage.vu) return; sessionStorage.vu = "1"; localStorage.setItem("profile", JSON.stringify(a)); localStorage.setItem("voeux", JSON.stringify(v)); if (d) localStorage.setItem("villeDepart", JSON.stringify(d)); }, [prof, voeux, ville || null]);
    await p.goto(B + "/#/voeux"); await p.locator("#vx-completer h2").waitFor({ timeout: 90000 });
    await p.waitForFunction(() => { const z = document.querySelector("#cp-autour"); return !z || z.querySelector(".cp-ou") || /\d|ucune/.test((z.querySelector("#cp-compte") || z).textContent); }, null, { timeout: 60000 });
    r.boite = await p.evaluate(() => { const x = document.querySelector(".vx-alert"), d = x.querySelector("details"); return { h: x.getBoundingClientRect().height, ouvert: d.open, geste: x.querySelectorAll("button, .vx-agir a").length, haut: x.querySelector(".vx-agir > *").getBoundingClientRect().height }; });
    r.vise = await p.evaluate(() => (document.querySelector("#cp-aucune") && document.querySelector("#cp-autour button, #cp-autour a") ? "bouton" : "vx-completer"));
    const g = p.locator("[data-vx-agir]"); if (await g.count()) { await g.focus(); await p.keyboard.press("Enter"); r.focus = await p.evaluate(() => (document.activeElement.matches("#cp-autour button, #cp-autour a") ? "bouton" : document.activeElement.id)); }
    r.large = await p.evaluate(() => document.scrollingElement.scrollWidth);
    r.carte = await p.evaluate(() => { const z = document.querySelector("#cp-autour"), a = z && z.querySelector('a[href="#/profil"]'); return { dit: z ? z.innerText : "", acad: a ? [a.innerText, a.getBoundingClientRect().height] : null, conseil: document.querySelector("#cp-aucune").innerText }; });
    r.offres = await p.locator("[data-cp-ou]").count(); r.mots = await p.evaluate(() => (document.querySelector("#cp-compte") || document.querySelector("#cp-autour > p") || {}).textContent || "");
    const btn = p.locator("[data-cp-autour], [data-cp-ou]").first();
    if (await btn.count()) {
      r.bouton = await btn.innerText(); await btn.focus(); await p.keyboard.press("Enter");
      await p.waitForFunction(() => location.hash === "#/carte" && document.querySelectorAll(".carte-rc").length && /\d/.test((document.querySelector("[data-zones-n]") || {}).textContent || ""), null, { timeout: 90000 }); await p.waitForTimeout(500);
      r.page = await p.evaluate(() => ({ n: document.querySelector("#carte-count").textContent, z: document.querySelector("[data-zones-n]").textContent, tri: document.querySelector("#cs-tri").value, large: document.scrollingElement.scrollWidth,
        cartes: [...document.querySelectorAll(".carte-rc")].map((x) => x.innerText) }));
    }
    out.o[nom] = r; await c.close();
  }
  console.log(JSON.stringify(out)); await b.close();
})().catch((e) => { console.error(e); process.exit(1); });
"""


@check("AV7 browser: the box at 375 px, the count = the page it opens, never an empty page, 0 JS error")
def av7(c: Ctx):
    node_ = shutil.which("node")
    if not c.browser or not node_ or c.db is None:
        return True, "skipped (run with --browser, node and the warehouse)"
    ratt = {"serie": "bg", "spe1": "SES", "spe2": "HGGSP", "mention": "rattrapage", "moyenne": 9, "academie": "Limoges", "statut": "terminale"}
    cas = [["rattrapage", ratt, ["3162", "3167", "3168", "3169"], False], ["sans mention", {**ratt, "mention": "sansmention", "moyenne": 11, "academie": "Lille"}, ["6882", "6885", "6886", "6887"], True],
           ["bac pro, Aurillac", {"serie": "bp", "voie": COMMERCE, "mention": "sansmention", "academie": "Clermont-Ferrand", "statut": "terminale"}, ["3162", "3167"], False, {"nom": "Aurillac", "dep": "15", "lat": 44.93, "lon": 2.44}],
           ["bac pro, Lens", {"serie": "bp", "voie": COMMERCE, "mention": "sansmention", "academie": "Lille", "statut": "terminale"}, ["3162", "3167"], True, {"nom": "Lens", "dep": "62", "lat": 50.43, "lon": 2.83}],
           ["Limoges, sans académie", {**ratt, "academie": ""}, ["3162", "3167", "3168", "3169"], False, {"nom": "Limoges", "dep": "87", "lat": 45.83, "lon": 1.26}], ["ni ville ni académie", {**ratt, "academie": ""}, ["3162", "3167"], True],
           ["STMG, rattrapage", {"serie": "bt", "voie": "stmg_merc", "mention": "rattrapage", "academie": "Lille", "statut": "terminale"}, ["6882", "6885"], False]]
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "suptracker.api:app", "--port", str(port), "--log-level", "warning"], cwd=str(ROOT), env={**os.environ, "SUPTRACKER_DB": str(c.db)})
    try:
        for _ in range(120):
            try:
                socket.create_connection(("127.0.0.1", port), 0.5).close()
                break
            except OSError:
                time.sleep(0.5)
        r = nodefile.run([node_, "-e", BROWSER, f"http://127.0.0.1:{port}", json.dumps(cas)], capture_output=True, text=True, timeout=600, cwd=str(ROOT))
    finally:
        srv.terminate()
        srv.wait()
    if r.returncode:
        return False, r.stderr[-400:]
    m = json.loads(r.stdout.strip().splitlines()[-1])
    bad = [("errors", m["errs"][:2])] if m["errs"] else []
    entiers = lambda t: [int(re.sub(r"\D", "", x)) for x in re.findall(r"\d[\d\s\u202f\u00a0]*", t)]      # noqa: E731
    for nom, x in m["o"].items():
        if x["boite"]["ouvert"] or x["boite"]["geste"] != 1 or x["boite"]["h"] > 340 or x["boite"]["haut"] < 44 or x.get("focus") != x["vise"] or x["large"] > 375:
            bad.append((nom, "box", x["boite"], x.get("focus"), x["large"]))
        sans = "académie" in nom
        if sans != bool(x["carte"]["acad"]) or (sans and (x["carte"]["acad"][1] < 44 or "Accès très ouvert" in x["carte"]["conseil"] or "ni accès" in x["carte"]["dit"] or "ni ailleurs" in x["carte"]["dit"])):
            bad.append((nom, "the académie asked for", x["carte"]))
        if nom == "STMG, rattrapage" and ("ni ailleurs en France" not in x["carte"]["dit"] or "Filtrer" in x["carte"]["conseil"] or "Pour trouver une sécurité" in x["carte"]["conseil"]):
            bad.append((nom, "an empty search advised", x["carte"]))
        if sans or nom == "STMG, rattrapage":
            if x.get("page"):
                bad.append((nom, "a button to an empty search"))
            continue
        pg = x.get("page")
        if not pg or not pg["cartes"] or pg["large"] > 375 or pg["tri"] != "solides":
            bad.append((nom, "page", pg and (pg["n"], pg["tri"], pg["large"])))
            continue
        dit = re.split(r"\s:\s", x["bouton"])[-1] if x["offres"] else x["mots"].split(", dans toutes")[0]
        if dit.strip().lower() != pg["z"].strip(" :\u00a0").lower() or sum(entiers(dit)) != entiers(pg["n"])[0]:
            bad.append((nom, "count", dit, pg["z"], pg["n"]))
    if m["o"]["bac pro, Aurillac"]["offres"] < 1:
        bad.append("Aurillac: nothing offered")
    return not bad, f"{[(k, round(x['boite']['h']), x.get('bouton'), (x.get('page') or {}).get('n')) for k, x in m['o'].items()]}; problems {bad[:4]}"


MUTANTS = [
    ("AV1", "a fourth sentence", "js", "plus sûre, et parlez-en à votre professeur principal.\",", "plus sûre, et parlez-en à votre professeur principal. Vérifiez chaque fiche. Comparez les zones.\","),
    ("AV1", "the fold open", "js", '<details class="vx-pourquoi"><summary>', '<details class="vx-pourquoi" open><summary>'),
    ("AV1", "nobody to talk to", "js", "nous pourrons en reconnaître plus. Parlez-en aussi à votre professeur principal.", "nous pourrons en reconnaître plus."),
    ("AV1", "the series never asked", "js", "return vxVoieNote() ? `<a", "return false ? `<a"),
    ("AV1", "a second action", "js", '<button type="button" class="btn-sec" data-vx-agir>', '<a href="#/carte">Chercher</a><button type="button" class="btn-sec" data-vx-agir>'),
    ("AV2", "a solid one explained", "js", 'v.zone !== "securite" || !(v.uncertain || v.small_cohort || v.absente_carte)', 'v.zone !== "securite"'),
    ("AV2", "small numbers forgotten", "js", 'v.small_cohort && "petit", ', ""),
    ("AV2", "the sector's limit unsaid", "js", 'v.hors_secteur && v.plafond && "secteur", ', ""),
    ("AV2", "the sector's limit said to everyone", "js", 'v.hors_secteur && v.plafond && "secteur"', 'v.plafond && "secteur"'),
    ("AV2", "a hostile name", "js", "<li><strong>${esc(nom)}", "<li><strong>${nom}"),
    ("AV2", "two reasons swapped", "js", 'proche: () => `le taux est sous ${fmt(ZONE_RULES.solide_access)} %`', 'proche: () => "des taux comparables ont peu tenu"'),
    ("AV2", "the held back without a reason dropped", "js", 'cles.length ? cles : ["autre"]', "cles"),
    ("AV2", "the bac général and the others swapped", "js", 'une: (s) => (s === "bg" ?', 'une: (s) => (s !== "bg" ?'),
    ("AV2", "one reason of two", "js", "esc(ks.map((k, i)", "esc(ks.slice(0, 1).map((k, i)"),
    ("AV2", "a stray dot after a name", "js", '.replace(/[\\s·]+$/, ""), cles.length', ", cles.length"),
    ("AV3", "the reserved places lost", "js", "placesPrioNote(vx), vxSansMentionNote()", "vxSansMentionNote()"),
    ("AV3", "the general list lost", "js", "vxVoieNote()].map((t) => (t.trim() ? `<p>${t.trim()}</p>` : \"\")) : []), general]", "vxVoieNote()].map((t) => (t.trim() ? `<p>${t.trim()}</p>` : \"\")) : [])]"),
    ("AV3", "a reason of the list lost", "js", "<li>peu d'admis de votre bac, ou une seule campagne ;</li>", ""),
    ("AV4", "to confirm counted solid", "js", '(f.plafond && ailleurs(f.academie, prof.academie)) ? "confirmer" : "securite"', '(f.plafond && ailleurs(f.academie, prof.academie)) ? "securite" : "securite"'),
    ("AV4", "the fiche's cap forgotten", "js", "douteuses.has(f.cod_aff_form) || (f.plafond && ailleurs(f.academie, prof.academie))", "douteuses.has(f.cod_aff_form)"),
    ("AV4", "very open in another académie", "js", "f.academie && prof.academie && !ailleurs(f.academie, prof.academie)) out.push", "f.academie) out.push"),
    ("AV4", "« unknown » printed « none »", "js", 'prof.serie === "bg" && prof.academie ? ["securite", "confirmer", "ouvert"]', 'prof.serie === "bg" ? ["securite", "confirmer", "ouvert"]'),
    ("AV4", "« nor elsewhere in France » without the académie", "js", '${muet ? "" : ", ni ailleurs en France"}', ", ni ailleurs en France"),
    ("AV4", "the académie not asked for where there is nothing", "js", "html: ailleurs + payants + cpOuvertMuet(prof) };", "html: ailleurs + payants };"),
    ("AV4", "the académie not asked for beside the count", "js", "d'abord.</span>${cpOuvertMuet(prof)}</div>`;", "d'abord.</span></div>`;"),
    ("AV4", "neither a town nor an académie: nothing offered", "js", "if (!ou) return prof && !prof.academie ?", "if (!ou) return false ?"),
    ("AV4", "very open for a bac techno", "js", 'new Set(prof.serie === "bg" ? Z.ouvertes || [] : [])', "new Set(Z.ouvertes || [])"),
    ("AV4", "the paid ones mixed in", "js", 'n[f.statut === "prive" && !payant ? "prive" : k]++', "n[k]++"),
    ("AV4", "an empty place offered", "js", "].filter((x) => aireTotal(x.n));", "];"),
    ("AV4", "the farthest first", "js", ".sort((x, y) => x[0] - y[0] ||", ".sort((x, y) => y[0] - x[0] ||"),
    ("AV4", "the two added up", "js", '`${n.confirmer ? fmt(n.confirmer) : "aucune"} à confirmer`', '`${fmt(n.securite + n.confirmer)} en tout`'),
    ("AV4", "the button silent on the very open", "js", "Voir les sécurités et les accès très ouverts ${ou}", "Voir les vœux de sécurité ${ou}"),
    ("AV4", "the fee-charging offer dropped", "js", "html: ailleurs + payants + cpOuvertMuet(prof) };", "html: ailleurs + cpOuvertMuet(prof) };"),
    ("AV4", "the fee-charging schools denied", "js", '!payant && (prive || !offres.length) ? ", hors', 'false ? ", hors'),
    ("AV4", "the fee-charging schools « ailleurs »", "js", "html: ailleurs + payants + cpOuvertMuet(prof) };", 'html: ailleurs.replace(/<\\/div>$/, "") + payants + cpOuvertMuet(prof) };'),
    ("AV5", "too selective whatever the licence", "js", "return `Ce n'est pas un jugement sur votre dossier. ${n === filieres.length ? ouv :", "return `Ce n'est pas un jugement sur votre dossier. ${false ? ouv :"),
    ("AV5", "the very open vœu not read", "js", '=== "ouvert") || (g.atteignables', '=== "ouverte") || (g.atteignables'),
    ("AV6", "the empty page back", "js", "if (!n || aireTotal(n)) ouvreProche(null, payant);", "ouvreProche(null, payant);"),
    ("AV6", "the solid ones anywhere", "js", '(tri === "solides" ? (carteSorte(b) === "securite")', '(false ? (carteSorte(b) === "securite")'),
    ("AV6", "folded on paper", "js", ", details.vx-pourquoi:not([open])", ""),
    ("AV6", "the count written on a page already left", "js", "if (!current() || !zone.isConnected) return n;", ""),
    ("AV6", "the action on a card with nothing", "js", 'c.querySelector("#cp-aucune") && c.querySelector("#cp-autour button, #cp-autour a")', "null"),
    ("AV6", "the fee-charging box lost when the page opens", "js", "if (!n || aireTotal(n)) ouvreProche(null, payant);", "if (!n || aireTotal(n)) ouvreProche(null);"),
    ("AV6", "the fee-charging box lost on the way", "js", "carteUI.prochePayant = !!payant;", "carteUI.prochePayant = false;"),
    ("AV6", "the fee-charging box lost for another place", "js", '.lieu || "france", payant)', '.lieu || "france")'),
    ("AV6", "an empty search still advised", "js", "if (!lues.length && !ouvertMuet(prof) && tri && but)", "if (false)"),
    ("AV6", "the very open box advised without the académie", "js", '${avecOuvert ? ` et « ', '${serie === "bg" ? ` et « '),
    ("AV6", "no open or closed sign", "css", ".vx-pourquoi > summary::after {", ".vx-pourquoi > summary::autre {"),
    ("AV6", "a thin fold", "css", ".vx-pourquoi > summary { cursor: pointer; min-height: 44px;", ".vx-pourquoi > summary { cursor: pointer;"),
]


@check("AV8 mutation test: every seeded bug is caught by the check it targets")
def av8(c: Ctx):
    par = {fn.check_name.split()[0]: fn for fn in CHECKS}
    missed, casses = [], []
    for cid, nom, ou, a, b in MUTANTS:
        src = getattr(c, ou)
        if src.count(a) < 1:
            missed.append((nom, "anchor not found"))
            continue
        m = Ctx()
        setattr(m, ou, src.replace(a, b))
        # a mutant that only breaks the harness proves nothing: a crash is reported apart, and the mutant is written again
        try:
            if par[cid](m)[0]:
                missed.append((cid, nom))
        except Exception as e:  # noqa: BLE001
            casses.append((cid, nom, str(e)[-120:]))
    propre = [k for k in ("AV1", "AV2", "AV3", "AV4", "AV5", "AV6") if not par[k](Ctx())[0]]
    return not missed and not casses and not propre, f"{len(MUTANTS)} mutants; missed {missed}; crashed {casses}; red without a mutant {propre}"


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
            ok, detail = False, f"error {type(e).__name__}: {str(e)[-500:]}"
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
