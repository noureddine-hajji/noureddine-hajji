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
      académie a bac général is never told « none » of them: it is asked for the académie. With --real, eight profiles against a count in Python.
      How many of the formations to confirm count among the two to keep, and why the others do not (few pupils, a limit, one vœu twice);
      fewer than two near the town: how many count in the académie, by the task's own count, never a dead end
  AV5 « Compléter ma liste »: a licence that called everybody is never called too selective
  AV6 the wiring: the button counts before it opens, the page opens on the same boxes, the solid ones first, the paper opens the fold;
      what counts among the two is said only while the box asks for two; a box drawn in the place of another is read out once
  AV7 (--browser) 375 px light and dark: the box, the fold closed, the action's focus; the count beside the button = the count of the page it
      opens; no empty page from a town without a sécurité; the solid ones first; from Auch, where nothing near counts, the académie's button opens
      what the sentence counted; no horizontal scroll; 0 JS error
  AV8 mutation test: every seeded bug in AV1-AV6 and AV9 is caught by the check it targets; a mutant that only crashes is reported apart
  AV9 the task where the 50 km of the town and the académie together hold fewer than 5 solid sécurités and no solid suggestion stands near (to
      approved by the owner on 1 January 2027): two sécurités to confirm, for a bac général a very open licence that is a net counts too; nothing changes with 5,
      with a solid one in the list or near in the suggestions, without a count, without a place, or before the series is said. Two are never
      asked for where the area holds fewer: the académie first (bac général), the solid one, else a talk outside the site; fewer than five pupils
      of the bac do not count, nor a fiche that limits the other secteurs when it holds or may hold for the student; two sub-wishes of one vœu
      multiple are one; the courses at a distance are counted aloud; a vœu just added undoes nothing; the action is the one that can be done; the word « solide »
      is never given to a vœu kept that way; the guide, its closing sentence, the home card and the keyboard's focus are played in Node. With --real, the count of six towns against one in Python, and the cases of Clermont-Ferrand and Lyon
  AV10 (--browser) the same task on the guide, in Mes vœux, on the strip and the home: to do, then done; the focus stays on the action; the alert
      stays in Saint-Malo (114 solid ones in the académie) and where the card offers a solid one; the count is kept, not the profile; without any
      place the académie is asked for by the box, the guide and the home, and nothing is counted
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
BOX = ["esc", "fmt", "VX_MSG", "VX_VOIE_TXT", "VX_RAISON", "vxPeuTxt", "vxNoms", "vxRaisons", "vxPourquoi", "vxAgir", "vxAlerte", "filetTxt", "vxMessages", "tacheAireTxt", "tacheAireDit", "tacheAireGardes",
       "tacheAireQuoi", "tacheAireEcartes", "tacheAireInconnus", "tacheAireMeme", "tacheAirePli", "aireLoin", "tacheAireAgir", "TACHE_PARLER", "TACHE_DIT", "TACHE_AIDE", "CP_ACAD", "vxPeuCause", "AIRE_PEU", "vxFilet"]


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
let PROF = null, PEU = 0, vxTache = null;
const tacheAire = () => null;      // AV9 reads the task itself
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


AIRE = ["esc", "fmt", "CARTE_KM_DEFAULT", "cpSplit", "carteAcadDe", "cpAutour", "procheZones", "aireOu", "cpAutourNom", "aireTotal", "aireLoin", "aireTxt", "aireLues", "aireCompte", "acadCentre", "aireOffres", "haversineKm", "autresLieux", "lieuTient", "carteKm", "carteCommon",
        "carteInLieu", "cpAucunePourquoi", "carteSorte", "aireVide", "ouvertMuet", "CP_ACAD", "cpOuvertMuet"]
RESTE = ["vmKey", "vxCompte", "AIRE_MULTIPLE", "aireVoeu", "aireReste", "aireResteTxt", "aireResteCause", "aireResteMene", "aireResteOuverts", "aireResteIci", "aireResteLieux", "AIRE_PEU"]
AIRE_PRE = 'const KW_INTERNAT = [], SERIE_SHORT = { bg: "bac général", bt: "bac techno", bp: "bac pro" }, acadLieu = (a) => "Académie " + a, carteZonesLocal = (z) => z, ailleurs = (a, b) => !!a && !!b && b !== "Etranger" && a !== b, isNum = (x) => typeof x === "number" && Number.isFinite(x);\n'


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


def reste_dit(c: Ctx) -> list:
    """Beside the button: how many of the formations to confirm it counts are vœux that can be one of the two to keep, and why the others are not."""
    bad, (rows, z) = [], monde()
    bts = lambda i, g, **k: {"cod_aff_form": i, "academie": "E", "lat": 46.0, "lon": 9.0, "statut": "public", "diplome": "BTS - BTSA - BTSM", "groupe": g, **k}      # noqa: E731
    rows += [bts("e1", "MCO"), bts("e2", "MCO"), bts("e3", "NDRC"), bts("e4", "GPME", statut="prive"), bts("e5", "MCO")]
    z["zones"].update({f"e{i}": "securite" for i in range(1, 6)})
    z["incertaines"] += [f"e{i}" for i in range(1, 6)]
    z["petites"] += ["e5"]
    combos = [(n, p, s, d) for n in (0, 1, 2, 1900) for p in (0, 1, 30) for s in (0, 1, 30) for d in (0, 1, 30) if n or not d]
    o = node(c.js, AIRE + RESTE, f"""(() => {{ const rows = {json.dumps(rows)}, Z = {json.dumps(z)}, F = (v) => ({{ lieu: {{ t: "acad", v }} }}), R = (academie, lieux, payant) => aireReste(aireLues(rows, Z, {{ serie: "bt", academie }}), lieux, payant);
      return {{ lus: [R("A", [F("B")], false), R("A", [F("C")], false), R("", [F("C")], false), R("C", [F("C")], false), R("A", [F("E")], false), R("A", [F("E")], true), R("A", [{{ autour: {{ lat: 46, lon: 1.3, km: 50 }} }}], false), R("A", [F("B"), F("C")], false), R("A", [F("B"), {{}}], false)],
        dits: {json.dumps(combos)}.map(([n, petits, secteur, meme]) => [false, true].map((p) => aireResteTxt({{ m: n + petits + secteur + meme, n, o: 0, petits, secteur, meme, plusieurs: p }}))), rien: aireResteTxt(null) }}; }})()""", prelude=AIRE_PRE)
    lus = [[x[k] for k in ("m", "n", "petits", "secteur", "meme", "plusieurs")] for x in o["lus"]]
    want = [[2, 1, 1, 0, 0, False], [1, 0, 0, 1, 0, False], [0, 0, 0, 0, 0, False], [0, 0, 0, 0, 0, False], [4, 2, 1, 0, 1, False], [5, 3, 1, 0, 1, False], [2, 1, 1, 0, 0, False], [3, 1, 1, 1, 0, True], [7, 3, 2, 1, 1, True]]
    if lus != want:
        bad.append(("what counts beside the button", [(a, b) for a, b in zip(lus, want) if a != b]))
    if o["rien"]:
        bad.append("a sentence about no count")
    for (n, p, q, d), (un, des) in zip(combos, o["dits"]):
        m, x = n + p + q + d, p + q + d
        if (x > 0) != bool(un) or (x > 0) != bool(des):
            bad.append(("said when the two counts agree, or not said", (n, p, q, d), un))
        for t, lieux in ((un, False), (des, True)):
            t = t.replace("\u202f", "").replace("\xa0", "")
            if not t:
                continue
            if ("trop peu d'élèves de votre bac" in t, "les candidats d'autres académies" in t, "un autre vœu" in t) != (p > 0, q > 0, d > 0) or len([w for w in t.split() if w != ":"]) > 30 or len(phrases(t)) != 1 or CHANCE.search(t) or TU.search(t):
                bad.append(("the reasons", (n, p, q, d), t))
            # the numbers are the button's own and the task's; several places: none, each button has its own
            if [int(w) for w in re.findall(r"\d+", t)] != ([] if lieux or m == 1 else [n, m] if n else [m]):
                bad.append(("the numbers", (n, p, q, d), t))
            if ("nt trop" in t or "limitent" in t or "doublent" in t) != (x > 1) or ("comptent" in t) != (x > 1 if lieux else n > 1) or (lieux and not t.startswith("Certaines ne comptent pas parmi les deux à garder : elles " if x > 1 else "L'une d'elles ne compte pas parmi les deux à garder : elle ")):
                bad.append(("one or several", (n, p, q, d), t))
    return bad + mene_dit(c) + mene_lie(c)


def mene_dit(c: Ctx) -> list:
    """Fewer than two count near the town: the sentence says how many count in the académie, never a dead end; two or more: it stays as it was."""
    bad = []
    R = lambda n, o=0, petits=0, secteur=0, meme=0, **k: {"m": n + petits + secteur + meme, "n": n, "o": o, "petits": petits, "secteur": secteur, "meme": meme, **k}      # noqa: E731
    pres = [R(n, o, p, q, d) for n in (0, 1, 2) for o in (0, 1, 2) for p, q, d in ((0, 0, 0), (1, 0, 0), (2, 0, 0), (1, 1, 0), (1, 1, 1)) if (n or not d) and n + o + p + q + d]
    la = [None, R(0), R(0, 0, 3), R(1), R(0, 1), R(0, 16, 2), R(0, 16, 1), R(15), R(15, 16, 43), R(1, 1, 1), R(9, 2, 9, 9, 9), R(1900, 1900, 1900, 1900, 1900)]
    cas = [{**a, "ici": i, "proche": q, "plusieurs": False} for a in pres for i in la for q in (False, True)]
    for x, t in zip(cas, node(c.js, AIRE + RESTE, f"{json.dumps(cas)}.map((x) => aireResteTxt(x))", prelude=AIRE_PRE)):
        t = re.sub(r"[\u202f]", "", t).replace("\xa0", " ")
        i, ecart = x["ici"] or R(0), x["m"] - x["n"]
        doit = x["n"] + x["o"] < 2 and i["n"] + i["o"] > 0
        ou = "l'académie la plus proche" if x["proche"] else "votre académie"
        m = re.search(rf"(?:^Pour les deux à garder, (?P<a>.+?) compte(?:nt)? dans {ou}\.)|(?:(?:^|\. )Dans {ou}, (?P<b>.+?) compte(?:nt)?\.$)", t)
        if bool(m) != doit or (bool(t) != (ecart > 0 or doit)):
            bad.append(("the way to the académie", x, t))
            continue
        if m:
            dit, want = m["a"] or m["b"], [i["n"]] * (i["n"] > 0) + [i["m"]] * (i["n"] > 0 and i["m"] > i["n"]) + [i["o"]] * (i["o"] > 0)
            if [int(w) for w in re.findall(r"\d+", dit)] != want or ("accès très ouvert" in dit) != (i["o"] > 0) or ("à confirmer" in dit) != (i["n"] > 0) or ("sécurité à" in dit) != (i["n"] == i["m"] == 1) or ("comptent" in m[0]) != (i["n"] + i["o"] > 1) or bool(m["a"]) != (ecart < 1):
                bad.append(("what the académie holds", x, t))
            # nothing was said before: the reasons of the académie's own stand there
            reste = i["m"] - i["n"]
            if m["a"] and (("Les autres " in t, "L'autre " in t, "Celles à confirmer " in t, "Celle à confirmer " in t) != (i["n"] > 0 and reste > 1, i["n"] > 0 and reste == 1, not i["n"] and reste > 1, not i["n"] and reste == 1) or ("trop peu" in t) != (i["petits"] > 0)):
                bad.append(("the académie's own reasons", x, t))
        # the very open ones near make the two, or a part of them
        suite = x["o"] and ecart > 0 and not doit and x["n"] < 2 and f"{x['o']} accès très ouvert{'s comptent' if x['o'] > 1 else ' compte'}"
        if (" Mais " in t) != bool(suite and not x["n"]) or (suite and not t.endswith(f" {suite} aussi." if x["n"] else f" Mais {suite}.")) or (" aussi." in t) != bool(suite and x["n"]):
            bad.append(("the very open ones near", x, t))
        if any(len([w for w in y.split() if w != ":"]) > 30 for y in phrases(t)) or len(phrases(t)) > 2 or CHANCE.search(t) or TU.search(t):
            bad.append(("words", x, t))
    exact = [(R(0, 0, 2, ici=R(15, 16, 43)), "Pour les deux à garder, aucune des 2 à confirmer ne compte : elles ont trop peu d'élèves de votre bac. Dans votre académie, 15 des 58 sécurités à confirmer et 16 accès très ouverts comptent."),
             (R(1, ici=R(13)), "Pour les deux à garder, 13 sécurités à confirmer comptent dans votre académie."),
             # several places, the student's own académie among them: its own reasons first, the ones found only elsewhere apart
             (R(40, 0, 9, 7, 5, plusieurs=True, ici=R(13, 0, 6, 0, 2)), "Certaines ne comptent pas parmi les deux à garder : elles ont trop peu d'élèves de votre bac ou doublent un autre vœu. Dans votre académie, 13 des 21 sécurités à confirmer comptent. Hors de votre académie, certaines limitent les candidats d'autres académies."),
             (R(40, 0, 1, 1, 0, plusieurs=True, ici=R(13, 2, 1)), "L'une d'elles ne compte pas parmi les deux à garder : elle a trop peu d'élèves de votre bac. Dans votre académie, 13 des 14 sécurités à confirmer et 2 accès très ouverts comptent. Hors de votre académie, une autre limite les candidats d'autres académies."),
             (R(40, 0, 9, plusieurs=True, ici=R(13, 0, 6)), "Certaines ne comptent pas parmi les deux à garder : elles ont trop peu d'élèves de votre bac. Dans votre académie, 13 des 19 sécurités à confirmer comptent."),
             (R(40, 0, 9, 9, 9, plusieurs=True, ici=R(13)), "Hors de votre académie, certaines ne comptent pas parmi les deux à garder. Elles ont trop peu d'élèves de votre bac, limitent les candidats d'autres académies ou doublent un autre vœu."),
             (R(40, 0, 0, 1, plusieurs=True, ici=R(13)), "Hors de votre académie, l'une d'elles ne compte pas parmi les deux à garder. Elle limite les candidats d'autres académies."), (R(40, 0, plusieurs=True, ici=R(13)), "")]
    o = node(c.js, AIRE + RESTE, f"{json.dumps([x for x, _ in exact])}.map((x) => aireResteTxt(x))", prelude=AIRE_PRE)
    return bad + [("word for word", b, a) for a, (_, b) in zip(o, exact) if a.replace("\xa0", " ").replace("\u202f", " ") != b]


def mene_lie(c: Ctx) -> list:
    """What the card counts for the académie: the very count of the task (aireAutour), on the same answers, with the place the button opens."""
    rows, z = monde()
    rows += [{"cod_aff_form": f"e{i}", "academie": "E", "lat": 46.0, "lon": 9.0, "statut": s} for i, s in enumerate(("public", "public", "public", "prive", "public"))]
    z["zones"].update({"e0": "securite", "e1": "securite", "e3": "securite"})
    z["incertaines"] += ["e0", "e1", "e3"]
    z["petites"] += ["e1", "e4"]
    z["ouvertes"] += ["e2", "e4"]      # e4: very open, and fewer than five pupils of the bac: it does not count
    # the town, the académie, the bac, the fee-charging box -> near (m, n, o), the académie (m, n, o), its name and place
    cas = [(1.3, "E", "bg", False, [2, 1, 0], [2, 1, 1], ["Voir les sécurités et les accès très ouverts de mon académie", "E", False]), (1.3, "E", "bt", True, [2, 1, 0], [3, 2, 0], ["Voir les vœux de sécurité de mon académie", "E", True]),
           (1.3, "", "bt", False, [2, 1, 0], [2, 1, 0], ["Voir les vœux de sécurité de l'académie la plus proche", "B", False]), (None, "B", "bt", False, [2, 1, 0], None, None), (0.0, "E", "bt", False, None, [2, 1, 0], None), (0.0, "A", "bt", False, None, None, None)]
    o = joue(c.js, [*AIRE, *RESTE, "aireAcad", "aireLieu", "aireAutour", "bindAutour"], AIRE_PRE + f"""const navigator = {{}}, document = {{ activeElement: null }}, dire = () => {{}}, ROWS = {json.dumps(rows)}, Z = {json.dumps(z)}; let H = null, cpReste = null, LUS = 0; const DIT = [], ouvreProche = () => {{}}, villeDepart = () => H, cpResteDire = () => DIT.push(cpReste);
const aireLire = async (p) => {{ LUS++; return {{ rows: ROWS, lues: aireLues(ROWS, Z, p) }}; }};
""", f"""const out = [], el = () => ({{ textContent: "" }});
      for (const [lon, academie, serie, payant] of {json.dumps([x[:4] for x in cas])}) {{ H = lon === null ? null : {{ lat: 46, lon }}; DIT.length = 0; LUS = 0; const b = el(), k = el(), zone = {{ isConnected: true, contains: () => false, querySelectorAll: () => [], querySelector: (s) => (s === "#cp-compte" ? k : b) }};
        bindAutour({{ querySelector: (s) => (s === "#cp-autour" ? zone : null) }}, {{ serie, academie }}, payant, () => true); await new Promise((f) => setTimeout(f, 5));
        const R = DIT[0], t = (x) => x && [x.m, x.n, x.o], A = aireAutour(aireLues(ROWS, Z, {{ serie, academie }}), ROWS, null, aireAcad(ROWS, H, academie)); out.push([t(R), t(R.ici), R.ou && [R.ou.nom, R.ou.lieu.v, R.ou.payant], R.plusieurs, !!R.proche, LUS, DIT.length, [A.c, A.o]]); }}
      return out;""")
    bad = []
    for (lon, a, serie, pay, pres, ici, ou), (p, i, b, plus, proche, lus, dits, tache) in zip(cas, o):
        b = b and [b[0].replace("\xa0", " "), *b[1:]]
        if (pres and p != pres) or plus != (pres is None) or i != ici or b != ou or (ou and proche != (not a)) or (lus, dits) != (1, 1) or (ici and not pay and ici[1:] != tache):
            bad.append(("the académie beside the town", (lon, a, serie, pay), p, i, b, plus, proche, lus, tache))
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
        t: [aireTxt({{ securite: 1, confirmer: 22, ouvert: 3 }}, false), aireTxt({{ securite: 0, confirmer: 0, ouvert: 21 }}, true), aireTxt({{ securite: 2, confirmer: 1, ouvert: 1 }}, true), ...[[4, 4], [1, 1], [3, 2]].map(([securite, loin]) => aireTxt({{ securite, loin, confirmer: 1, ouvert: 0 }}, false))],
        loin: [false, true].map((payant) => aireCompte([["public", "totale", "securite"], ["public", "partielle", "securite"], ["public", "totale", "confirmer"], ["prive", "totale", "securite"]].map(([statut, distance, k]) => [{{ statut, distance }}, k]), {{}}, payant)),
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
    vide = {"securite": 0, "confirmer": 0, "ouvert": 0, "prive": 0, "loin": 0}
    if o["A"] != vide or o["Abg"] != {**vide, "ouvert": 1} or o["D"] != {**vide, "prive": 1} or o["Dp"] != {**vide, "securite": 1} or o["ville"] != {**vide, "confirmer": 2}:
        bad.append(("counts", o["A"], o["Abg"], o["D"], o["Dp"], o["ville"]))
    ou = lambda xs: [(x["lieu"] or {"v": "France"})["v"] for x in xs]      # noqa: E731
    if ou(o["off"]) != ["B", "C", "France"] or ou(o["offV"])[0] != "C" or o["rien"] or "B" not in ou(o["perdu"]):
        bad.append(("offers", ou(o["off"]), ou(o["offV"]), o["rien"]))
    # « Toute la France » counts no fee-charging school while their box is not ticked (d1 is one), and every one once it is
    if [x["n"] for k in ("off", "offP") for x in o[k] if not x["lieu"]] != [{**vide, "securite": 1, "confirmer": 3, "prive": 1}, {**vide, "securite": 2, "confirmer": 3}]:
        bad.append(("the whole of France", [x["n"] for k in ("off", "offP") for x in o[k] if not x["lieu"]]))
    if any(x["n"]["securite"] + x["n"]["confirmer"] + x["n"]["ouvert"] < 1 for k in ("off", "offP", "offV", "offA", "perdu") for x in o[k]):
        bad.append("an empty place offered")
    if o["t"] != ["1 solide, 22 à confirmer", "aucune solide, aucune à confirmer, 21 accès très ouverts", "2 solides, 1 à confirmer, 1 accès très ouvert",
                  "4 solides (toutes entièrement à distance), 1 à confirmer", "1 solide (entièrement à distance), 1 à confirmer", "3 solides (dont 2 entièrement à distance), 1 à confirmer"]:
        bad.append(("words", o["t"]))
    if [(x["securite"], x["loin"]) for x in o["loin"]] != [(2, 1), (3, 2)]:
        bad.append(("entirely at a distance", o["loin"]))
    if "accès très ouvert" in o["n"][0] or any("accès très ouvert" not in x for x in o["n"][1:3]) or "sécurité" in o["n"][2] or "accès" in o["n"][3]:
        bad.append(("the button's name", o["n"]))
    bad += vide_dit(c, o["off"]) + reste_dit(c)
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
      return {{ limoges, o, rows: C.rows.map((f) => [f.cod_aff_form, f.academie, f.statut, f.stats === false, autresLieux(f).map((p) => p[4]), f.distance]) }};""")
    (n0, sans), (n1, _) = out["limoges"]
    if n0 or n1 < 15 or "ni accès" in sans or "ni ailleurs" in sans or "Indiquer mon académie" not in sans:
        bad.append(("Limoges without an académie", n0, n1, nu(sans)))
    for k, (_, serie) in PROFILS.items():
        z = Z[k]
        doute, ouv = set(z["incertaines"]) | set(z["petites"]), set(z["ouvertes"]) if serie == "bg" else set()
        for a in ("Limoges", "Lille"):
            n = {"securite": 0, "confirmer": 0, "ouvert": 0, "prive": 0, "loin": 0}
            for code, acad, statut, sans, campus, distance in out["rows"]:
                if (acad != a and a not in campus) or sans:
                    continue
                sorte = "ouvert" if code in ouv and acad == a else ("confirmer" if code in doute else "securite") if z["zones"].get(code) == "securite" else None
                if sorte:
                    n["prive" if statut == "prive" else sorte] += 1
                    n["loin"] += statut != "prive" and sorte == "securite" and distance == "totale"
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
const aireLire = async () => ({ rows: [], lues: [] }), aireTotal = (n) => n.t, cpAutourNom = () => "COMPTE", aireTxt = () => "deux", aireOffres = () => [], aireAcad = () => "A", aireVide = () => ({ dit: "", html: "VIDE" }), procheZones = () => [], ouvertMuet = () => MUET;
const aireReste = (l, x, p) => ({ m: N, lieux: x.length, p }), DIT = [], cpResteDire = () => DIT.push([cpReste.lieux, cpReste.p]); let cpReste = null;
let N = 0, MUET = false; const aireCompte = () => ({ t: N, prive: 0 });
""", """const out = [];
      for (const [n, ici, tient] of [[2, true, true], [2, false, true], [2, true, false], [0, true, true], [0, false, true]]) {
        N = n; const b = { textContent: "AVANT" }, k = { textContent: "AVANT" };
        const zone = { isConnected: tient, innerHTML: "AVANT", contains: () => false, querySelectorAll: () => [], querySelector: (s) => (s === "#cp-compte" ? k : b) };
        DIT.length = 0; cpReste = "the card before"; bindAutour({ querySelector: (s) => (s === "#cp-autour" ? zone : null) }, { serie: "bt" }, false, () => ici); const neuf = cpReste === null; await new Promise((f) => setTimeout(f, 5)); out.push([b.textContent, k.textContent, zone.innerHTML, neuf, ...DIT]); }
      // nothing in the whole of France: the advice above stops sending to an empty search, unless the académie is still to say
      N = 0; for (const m of [false, true]) { MUET = m; const but = { textContent: "BUT" }, tri = { la: 1, remove() { this.la = 0; } }, zone = { isConnected: true, contains: () => false, querySelectorAll: () => [], querySelector: () => ({}) };
        bindAutour({ querySelector: (s) => (s === "#cp-autour" ? zone : s === "[data-cp-filtre]" ? tri : but) }, { serie: "bt" }, false, () => true); await new Promise((f) => setTimeout(f, 5)); out.push([but.textContent, tri.la]); }
      return out;""")
    a, conseil = "AVANT", o[5:]
    o = o[:5]
    if conseil != [["Regardez aussi d'autres filières.", 0], ["BUT", 1]] or "data-cp-but" not in top(c.js, "loadCompleter") or "data-cp-filtre" not in top(c.js, "loadCompleter") \
            or 'const avecOuvert = procheZones(vxProfile(prof)).includes("ouvert");' not in c.js or '${avecOuvert ? ` et « ${esc(carteLabel("ouvert"))} »`' not in c.js:
        return [("the advice towards an empty search", conseil)]
    return [] if o == [["COMPTE", "Deux, dans toutes les filières.", a, True, [1, False]], [a, a, a, True], [a, a, a, True], [a, a, "VIDE", True], [a, a, a, True]] else [("the count on a page already left", o)]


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
const aireLire = async () => ({ rows: [], lues: [1] }), aireTotal = (n) => n.t, cpAutourNom = () => "COMPTE", aireTxt = () => "deux", aireAcad = () => "A", aireOffres = () => [{ lieu: { t: "acad", v: "B" } }, { lieu: null }], aireVide = () => ({ dit: "", html: "" }), procheZones = () => [], ouvertMuet = () => false;
const aireReste = (l, x, p) => ({ x: x.length, p }), DIT = [], cpResteDire = () => DIT.push([cpReste.x, cpReste.p]); let cpReste = null;
let N = 2, carteUI = {}; const aireCompte = () => ({ t: N, prive: 1 });
""", """const out = [], clic = async (x) => { carteUI = {}; await x.onclick(); out.push([carteUI.pendingProche, carteUI.prochePayant, carteUI.procheOu && (carteUI.procheOu.v || carteUI.procheOu), location.hash]); };
      for (const payant of [false, true]) { N = 2; const b = { textContent: "", isConnected: true, setAttribute() {}, removeAttribute() {} }, z = { isConnected: true, querySelector: () => b };
        bindAutour({ querySelector: () => z }, {}, payant, () => true); await clic(b);
        N = 0; const ou = ["0", "1", "prive"].map((cpOu) => ({ dataset: { cpOu } })), v = { isConnected: true, contains: () => false, querySelector: () => b, querySelectorAll: () => ou };
        bindAutour({ querySelector: (s) => (s === "#cp-autour" ? v : null) }, {}, payant, () => true); await new Promise((f) => setTimeout(f, 5)); for (const x of ou) await clic(x); }
      return { out, DIT };""")
    dit, o = o["DIT"], o["out"]
    want = [[True, pay or ou == "prive", {"prive": None}.get(ou, ou), "#/carte"] for pay in (False, True) for ou in (None, "B", "france", "prive")]
    if dit != [[1, False], [2, False], [1, True], [2, True]]:      # the button alone, then the two places offered
        return [("what counts, asked for the places the buttons show", dit)]
    return [] if o == want else [("the box of the fee-charging schools", o)]


def reste_joue(c: Ctx) -> list:
    """The sentence stands beside the button only while the box asks for two; drawn twice it is one; it leaves with the task, and the académie's button with it."""
    o = joue(c.js, ["esc", "cpResteDire"], """let vxTache = null, cpReste = null, Z = null, ECRIT = 0; const aireResteTxt = (R) => (R.x ? R.x + (R.plusieurs ? " plusieurs" : "") : ""), aireResteMene = (R) => !!R.mene, OU = [], ouvreProche = (...a) => OU.push(a);
const document = { getElementById: () => Z, createElement: (tag) => ({ tag, set textContent(t) { ECRIT++; this.t = t; }, get textContent() { return this.t || ""; }, set innerHTML(h) { this.h = h; this.firstElementChild = {}; }, remove() { Z.la = Z.la.filter((x) => x !== this); } }) };
""", """const out = [], zone = (bouton = true) => ({ la: [], n: 0, lie: "cp-compte", querySelector(s) { return s === "[data-cp-autour]" ? (bouton ? { setAttribute: (k, v) => { if (k === "aria-describedby") this.lie = v; } } : null) : this.la.find((x) => "#" + x.id === s) || null; }, append(x) { this.la.push(x); this.n++; } });
      const va = (etat, R) => { vxTache = etat && { etat }; cpReste = R; cpResteDire(); const p = Z && Z.la.find((x) => x.id === "cp-reste"); out.push(p ? p.textContent : null); }, acad = () => [Z.la.map((x) => x.id), Z.lie, Z.n];
      Z = zone(); va("deux", null); va(null, { x: "A" }); for (const e of ["faite", "lieu", "academie", "solide", "peu", "rien"]) va(e, { x: "A" }); va("deux", { x: "A" }); va("deux", { x: "A" }); out.push(Z.n, ECRIT); va("deux", { x: "B", plusieurs: true }); va("deux", { x: "" }); va("deux", { x: "A" }); va("faite", { x: "A" }); Z = null; va("deux", { x: "A" });
      // the académie's button: one, after the sentence, tied to it, opening that place; none where the places have their own; gone with the task
      const ou = { nom: '<img src=x onerror="a">&', lieu: { t: "acad", v: "E" }, payant: true }, suite = []; Z = zone(); va("deux", { x: "A", mene: true, ou }); va("deux", { x: "A", mene: true, ou }); suite.push(acad()); const b = Z.la[1] || {}; if (b.firstElementChild && b.firstElementChild.onclick) b.firstElementChild.onclick(); suite.push(b.h, OU);
      va("deux", { x: "A", ou }); suite.push(acad()); va("deux", { x: "A", mene: true, ou }); va("faite", { x: "A", mene: true, ou }); suite.push(acad()); Z = zone(false); va("deux", { x: "A", mene: true }); suite.push(acad()[0]);
      return { out: out.slice(0, 17), suite };""")
    want = [None] * 8 + ["A", "A", 1, 1, "B plusieurs", None, "A", None, None]
    suite = [[["cp-reste", "cp-acad"], "cp-compte cp-reste", 2], '<button type="button" class="btn-sec" aria-describedby="cp-reste">&lt;img src=x onerror=&quot;a&quot;&gt;&amp;</button>', [[{"t": "acad", "v": "E"}, True]], [["cp-reste"], "cp-compte cp-reste", 2], [[], "cp-compte", 3], ["cp-reste"]]
    return ([] if o["out"] == want else [("the sentence beside the button", o["out"])]) + ([] if o["suite"] == suite else [("the académie's button", o["suite"])])


def dite_une_fois(c: Ctx) -> list:
    """The box drawn in the place of another one is read out once; the same words are not said again at the next drawing."""
    o = joue(c.js, ["vxBoiteDire"], "let vxDit = ''; const DIT = [], dire = (t) => DIT.push(t);\n", """const b = (t) => ({ querySelector: (s) => (s === "p, span" && t !== null ? { textContent: t } : null) });
      for (const t of ["un", "un", " un ", "deux", "deux", "", null, "un"]) vxBoiteDire(b(t)); return DIT;""")
    return [] if o == ["un", "deux", "un"] else [("the box read out", o)]


@check("AV6 the wiring: count, then open; the same boxes; the solid ones first; the fold on paper")
def av6(c: Ctx):
    bad, js = [], c.js
    b = top(js, "bindAutour")
    for t, why in (("if (!n || aireTotal(n)) ouvreProche(null, payant);", "an empty page can open"), ("if (!current() || !b.isConnected) return;", "the page left before the count"),
                   ("navigator.connection.saveData", "the line that spares data"), ("if (la) { zone.tabIndex = -1; zone.focus(", "the focus lost with the button")):
        if t not in b:
            bad.append(why)
    bad += compte_joue(c) + agir_joue(c) + payant_joue(c) + reste_joue(c) + dite_une_fois(c)
    if '"solides"; carteUI.page = 0;' not in js or '(tri === "solides" ? (carteSorte(b) === "securite") - (carteSorte(a) === "securite") : 0) || rang(b)' not in js:
        bad.append("the solid ones are not first")
    if 'zones: procheZones(VP), q: ""' not in js or "carteUI.pendingProche = false; carteUI.procheOu = null;" not in js:
        bad.append("the page's boxes")
    if 'if (k === "securite" && f.distance === "totale") counts.loin = (counts.loin || 0) + 1;' not in js:
        bad.append("the page that opens hides the courses at a distance")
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


def servi(c: Ctx, prog: str, cas: list):
    """The browser program on a server of its own: its answer, or the error as a text."""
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
        r = nodefile.run([shutil.which("node"), "-e", prog, f"http://127.0.0.1:{port}", json.dumps(cas)], capture_output=True, text=True, timeout=600, cwd=str(ROOT))
    finally:
        srv.terminate()
        srv.wait()
    if r.returncode:
        return r.stderr[-400:]
    return json.loads(r.stdout.strip().splitlines()[-1])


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
    r.mene = await p.locator("#cp-acad button").waitFor({ timeout: /Auch/.test(nom) ? 30000 : 300 }).then(() => true, () => false);
    const btn = p.locator("[data-cp-autour], [data-cp-ou]").first();
    if (await btn.count()) {
      r.bouton = await btn.innerText(); await btn.focus(); await p.keyboard.press("Enter");
      await p.waitForFunction(() => location.hash === "#/carte" && document.querySelectorAll(".carte-rc").length && /\d/.test((document.querySelector("[data-zones-n]") || {}).textContent || ""), null, { timeout: 90000 }); await p.waitForTimeout(500);
      r.page = await p.evaluate(() => ({ n: document.querySelector("#carte-count").textContent, z: document.querySelector("[data-zones-n]").textContent, tri: document.querySelector("#cs-tri").value, large: document.scrollingElement.scrollWidth,
        cartes: [...document.querySelectorAll(".carte-rc")].map((x) => x.innerText) }));
    }
    // fewer than two count near the town: the sentence, and the button that opens the académie
    if (r.mene) {
      await p.goto(B + "/#/voeux"); await p.locator("#cp-acad button").waitFor({ timeout: 60000 }); r.large = Math.max(r.large, await p.evaluate(() => document.scrollingElement.scrollWidth));
      r.mene = await p.evaluate(() => { const x = document.querySelector("#cp-acad button"); return { dit: document.querySelector("#cp-reste").textContent, nom: x.textContent, haut: x.getBoundingClientRect().height, lies: [...document.querySelectorAll("#cp-autour button")].map((y) => y.getAttribute("aria-describedby")) }; });
      await p.locator("#cp-acad button").focus(); await p.keyboard.press("Enter");
      await p.waitForFunction(() => location.hash === "#/carte" && document.querySelectorAll(".carte-rc").length && /\d/.test((document.querySelector("[data-zones-n]") || {}).textContent || ""), null, { timeout: 90000 }); await p.waitForTimeout(500); r.mene.z = await p.evaluate(() => document.querySelector("[data-zones-n]").textContent);
    }
    out.o[nom] = r; await c.close();
  }
  console.log(JSON.stringify(out)); await b.close();
})().catch((e) => { console.error(e); process.exit(1); });
"""


@check("AV7 browser: the box at 375 px, the count = the page it opens, never an empty page, 0 JS error")
def av7(c: Ctx):
    if not c.browser or not shutil.which("node") or c.db is None:
        return True, "skipped (run with --browser, node and the warehouse)"
    ratt = {"serie": "bg", "spe1": "SES", "spe2": "HGGSP", "mention": "rattrapage", "moyenne": 9, "academie": "Limoges", "statut": "terminale"}
    cas = [["rattrapage", ratt, ["3162", "3167", "3168", "3169"], False], ["sans mention", {**ratt, "mention": "sansmention", "moyenne": 11, "academie": "Lille"}, ["6882", "6885", "6886", "6887"], True],
           ["bac pro, Aurillac", {"serie": "bp", "voie": COMMERCE, "mention": "sansmention", "academie": "Clermont-Ferrand", "statut": "terminale"}, ["3162", "3167"], False, {"nom": "Aurillac", "dep": "15", "lat": 44.93, "lon": 2.44}],
           ["bac pro, Lens", {"serie": "bp", "voie": COMMERCE, "mention": "sansmention", "academie": "Lille", "statut": "terminale"}, ["3162", "3167"], True, {"nom": "Lens", "dep": "62", "lat": 50.43, "lon": 2.83}],
           ["Limoges, sans académie", {**ratt, "academie": ""}, ["3162", "3167", "3168", "3169"], False, {"nom": "Limoges", "dep": "87", "lat": 45.83, "lon": 1.26}], ["ni ville ni académie", {**ratt, "academie": ""}, ["3162", "3167"], True],
           ["sans mention, Auch", {**{k: v for k, v in ratt.items() if k != "moyenne"}, "mention": "sansmention", "academie": "Toulouse"}, ["3162", "3167"], False, {"nom": "Auch", "dep": "32", "lat": 43.646, "lon": 0.586}],
           ["STMG, rattrapage", {"serie": "bt", "voie": "stmg_merc", "mention": "rattrapage", "academie": "Lille", "statut": "terminale"}, ["6882", "6885"], False]]
    m = servi(c, BROWSER, cas)
    if isinstance(m, str):
        return False, m
    bad = [("errors", m["errs"][:2])] if m["errs"] else []
    entiers = lambda t: [int(re.sub(r"\D", "", x)) for x in re.findall(r"\d[\d\s\u202f\u00a0]*", t)]      # noqa: E731
    for nom, x in m["o"].items():
        if x["boite"]["ouvert"] or x["boite"]["geste"] != 1 or x["boite"]["h"] > 370 or x["boite"]["haut"] < 44 or x.get("focus", x["vise"]) != x["vise"] or x["large"] > 375:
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
        if dit.strip().lower() != pg["z"].strip(" :\u00a0").lower() or sum(entiers(re.sub(r"\([^)]*\)", "", dit))) != entiers(pg["n"])[0]:
            bad.append((nom, "count", dit, pg["z"], pg["n"]))
    # Auch: none of the two near counts; the académie's button opens the very formations the sentence counted
    a = m["o"]["sans mention, Auch"]["mene"]
    vu = a and re.search(r"aucune des \d+ à confirmer ne compte : .* Dans votre académie, \d+ des (\d+) sécurités à confirmer et (\d+) accès très ouverts comptent\.$", re.sub(r"\s", " ", a["dit"]))
    if not vu or a["nom"].replace("\xa0", " ") != "Voir les sécurités et les accès très ouverts de mon académie" or a["haut"] < 44 or a["lies"] != ["cp-compte cp-reste", "cp-reste"] or f"{vu[1]} à confirmer, {vu[2]} accès très ouverts" not in re.sub(r"\s", " ", a["z"]):
        bad.append(("Auch, the way to the académie", a))
    if m["o"]["bac pro, Aurillac"]["offres"] < 1:
        bad.append("Aurillac: nothing offered")
    return not bad, f"{[(k, round(x['boite']['h']), x.get('bouton'), (x.get('page') or {}).get('n')) for k, x in m['o'].items()]}; problems {bad[:4]}"


TACHE = ["esc", "fmt", "CARTE_KM_DEFAULT", "AIRE_PEU", "aireCle", "aireCodes", "aireGardee", "aireGardes", "carteAcadDe", "vmKey", "vxCompte", "tacheAire", "aireLoin", "tacheAireDit", "tacheAireGardes", "tacheAireEcartes", "tacheAireInconnus", "tacheAireMeme", "tacheAireQuoi", "TACHE_PARLER", "TACHE_DIT",
         "tacheAireTxt", "tacheAireHors", "tacheAireProfil", "tacheAireTitre", "tacheAirePli", "vxPeuCause", "vfAireTxt", "GUIDE_STEPS", "guideState", "GUIDE_STATUT", "guideCount", "guideHtml", "CP_ACAD", "TACHE_AIDE"]


def aire_jouee(c: Ctx) -> list:
    """The count itself: the two places together, once each; the suggestions first; once a day; nothing kept for a list not looked at."""
    bad, (rows, z) = [], monde()
    rows += [{"cod_aff_form": f"e{i}", "academie": "E", "lat": 46.0, "lon": lon, "statut": "public"} for i, lon in enumerate((5.2, 5.2, 9.0))]      # E is wide: e2 is 290 km away
    z["zones"].update({f"e{i}": "securite" for i in range(3)})
    rows[-1]["distance"] = rows[2]["distance"] = "totale"      # e2, in E and far from its towns; a3, without figures
    pre = AIRE_PRE + """let VILLE = null, MEM = null, LUS = 0, VUS = 0, PRES = false, JOUR = "j1"; const navigator = {}, isReo = () => false;
const store = { get: (k, d) => (MEM === null ? d : MEM), set: (k, v) => { MEM = v; } }, villeDepart = () => VILLE, localIso = () => JOUR;
const cpSolidePres = async () => { VUS++; return PRES; }, lit = () => aireLues(ROWS, Z, P), aireLire = async () => { LUS++; return { rows: ROWS, lues: lit() }; };
""" + f"const ROWS = {json.dumps(rows)}, Z = {json.dumps(z)}, P = {{ serie: 'bt', voie: 'x', academie: 'E' }};\n"
    o = joue(c.js, [*AIRE, "vmKey", "vxCompte", "AIRE_MULTIPLE", "aireVoeu", "aireLieu", "aireAcad", "aireAutour", "aireCle", "aireCodes", "aireGardee", "aireSolides", "AIRE_PEU"], pre, """
      const V = (lon) => ({ lat: 46, lon }), A = (h, a) => aireAutour(lit(), ROWS, h, a), vx = (...c) => c.map((x) => ({ cod_aff_form: x })), pas = [];
      const nb = [A(null, "E"), A(V(5.2), "E"), A(V(2.6), "E"), A(V(9), ""), A(V(3.9), "D"), A(null, "")].map((x) => x.n);
      const mot = (x) => [x.n, x.a, x.d, x.e, x.c, x.o, x.f], bg = (a, h, l = null) => mot(aireAutour(l || aireLues(ROWS, Z, { serie: "bg", academie: a }), ROWS, h, a));
      // to confirm and very open: the ones read on fewer than five admits are not counted; the whole of France holds them all
      const autres = [mot(A(null, "E")), mot(A(V(2.6), "E")), mot(A(V(1.3), "")), mot(A(null, "B")), bg("A", null), bg("A", null, aireLues(ROWS, { ...Z, petites: ["a1", "b2"] }, { serie: "bg", academie: "A" }))];
      // a limit of the fiche for the other secteurs (c2, of C): not one that holds for a student of B or of no académie, one for a student of C, or abroad
      const limite = ["C", "B", "", "Etranger"].map((academie) => mot(aireAutour(aireLues(ROWS, { ...Z, incertaines: ["c2"] }, { serie: "bt", academie }), ROWS, null, "C")));
      // in Parcoursup vœux: three BTS of one speciality are one, two lycées of an ECG too; a licence of the same name elsewhere is another one
      const sorte = (diplome, ...g) => g.map((groupe, i) => [{ cod_aff_form: diplome + i, academie: "E", statut: "public", diplome, groupe }, "confirmer", false]);
      const voeux = [sorte("BTS - BTSA - BTSM", "MCO", "MCO", "MCO"), sorte("BTS - BTSA - BTSM", "MCO", "NDRC"), sorte("CPGE ECG", "Maths appliquées + ESH", "Maths approfondies + HGG"), sorte("Licence", "Droit", "Droit"), [...sorte("BUT", "TC"), ...sorte("BTS - BTSA - BTSM", "TC")]].map((l) => aireAutour(l, ROWS, null, "E").c);
      voeux.push(...[sorte("DCG", "DCG", "DCG"), sorte("Formations du travail social", "D.E", "D.E"), sorte("Formations d'art et de design", "DN MADE", "DN MADE"), sorte("BUT", "GEA", "GEA"), sorte("Formations Bac + 3", "X", "X")].map((l) => aireAutour(l, ROWS, null, "E").c));
      // a solid one at a distance near the town but outside the académie: counted around (d), never in the académie (e)
      const bord = mot(aireAutour(lit(), ROWS.map((f) => (f.cod_aff_form === "c1" ? Object.assign(f, { distance: "totale" }) : f)), V(2.6), "E")); delete ROWS.find((f) => f.cod_aff_form === "c1").distance;
      const aireDite = (p, l) => { const x = aireGardee(p); return x && aireCodes(l).every((c) => x.l.includes(c)) ? x.n : null; };
      const tour = async (l, q) => { await aireSolides(P, l, "q"); pas.push([q, aireDite(P, l), VUS, LUS]); };
      await tour(vx("1", "2"), "first"); await tour(vx("1", "2"), "again"); await tour(vx("1"), "one removed"); pas.push(["one added, not looked at", aireDite(P, vx("1", "3")), VUS, LUS]);
      await tour(vx("1", "3"), "one added"); PRES = true; await tour(vx("4"), "a solid one near"); PRES = false; await tour(vx("4"), "no more");
      JOUR = "j2"; await tour(vx("4"), "the next day"); const garde = MEM;
      MEM = null; PRES = true; await tour(vx("5"), "near, from nothing"); PRES = false; await tour(vx("5"), "then none");
      // five or more already counted today: another list asks for nothing
      const avant = MEM; MEM = { ...MEM, n: 5 }; await tour(vx("6", "7"), "five around, another list"); MEM = avant;
      // what was kept is read only whole, and only for the same profile in the same place
      const bon = MEM, lu = (x) => { MEM = x; return !!aireGardee(P); }, abimes = [lu(bon), ...["n", "a", "d", "e", "c", "o", "f", "l", "k"].flatMap((c) => [lu({ ...bon, [c]: undefined }), lu({ ...bon, [c]: "3" }), lu({ ...bon, [c]: -1 })]), lu("x"), lu([1])];
      const cle = (q, v) => { VILLE = v; return aireCle({ serie: "bg", spe1: "SES", spe2: "PC", voie: null, mention: "ab", moyenne: 12, academie: "E", ...q }); }, cles = [cle({}, null), cle({ moyenne: 13 }, null), cle({ academie: "B" }, null), cle({ mention: "b" }, null), cle({ spe1: "SVT" }, null),
        cle({ spe2: "SVT" }, null), cle({ serie: "bt" }, null), cle({ voie: "st2s" }, null), cle({}, V(1)), cle({}, V(2)), cle({}, { lat: 47, lon: 2 })];
      return { nb, bord, autres, limite, voeux, pas, garde, abimes, cles: [cles.length, new Set(cles).size, cle({}, null) === cles[0]] };""")
    if o["nb"] != [3, 3, 4, 3, 0, 0]:
        bad.append(("the places together", o["nb"]))
    if o["autres"] != [[3, 3, 1, 1, 0, 0, 7], [4, 3, 1, 1, 0, 0, 7], [0, 0, 0, 0, 1, 0, 7], [0, 0, 0, 0, 1, 0, 7], [0, 0, 0, 0, 0, 1, 8], [0, 0, 0, 0, 0, 0, 8]]:
        bad.append(("to confirm, very open, in France", o["autres"]))
    if [x[4] for x in o["limite"]] != [1, 0, 0, 1]:
        bad.append(("the limit of the fiche, in the area", o["limite"]))
    if o["bord"] != [4, 3, 2, 1, 0, 0, 7]:
        bad.append(("at a distance, in the académie and around", o["bord"]))
    if o["voeux"] != [1, 2, 1, 2, 2, 1, 1, 1, 1, 2]:
        bad.append(("the area in Parcoursup vœux", o["voeux"]))
    if o["abimes"] != [True] + [False] * 29:
        bad.append(("a damaged record is read", o["abimes"]))
    if o["cles"] != [11, 11, True]:
        bad.append(("another town, average or profile keeps the count", o["cles"]))
    want = [["first", 3, 1, 1], ["again", 3, 1, 1], ["one removed", 3, 1, 1], ["one added, not looked at", None, 1, 1], ["one added", 3, 2, 1], ["a solid one near", None, 3, 1], ["no more", 3, 4, 1],
            ["the next day", 3, 5, 2], ["near, from nothing", None, 6, 2], ["then none", 3, 7, 3], ["five around, another list", None, 7, 3]]
    if o["pas"] != want:
        bad.append(("when it is counted", [x for x, y in zip(o["pas"], want) if x != y]))
    if set(o["garde"]) != {"k", "n", "a", "d", "e", "c", "o", "f", "j", "l"} or o["garde"]["l"] != ["4"]:
        bad.append(("kept", o["garde"]))
    b = "const API = [], lectureOf = (p) => ({ g: p.g }), completerLocal = (d) => ({ ...d, lu: 1, filieres: d.filieres.map((g) => ({ ...g, formations: g.candidates })) }); let D = null; const apiKept = async (u) => { API.push(u); return D; };\n"
    o = joue(c.js, ["cpSplit", "cpSolidePres"], b, """const F = (...l) => ({ needed: true, filieres: l.map((x) => ({ formations: x.map((loin) => ({ loin })), candidates: [{ loin: false }] })) }), out = [];
      for (const [d, g] of [[F([true], []), null], [F([true], [true, false]), null], [{ needed: false, filieres: [] }, null], [F([true]), 12]]) { D = d; out.push(await cpSolidePres("ids=1", { g })); }
      return { out, API };""")
    if o["out"] != [False, True, True, True] or o["API"][0] != "/api/voeux/completer?ids=1&paid=0" or o["API"][3] != "/api/voeux/completer?ids=1&paid=0&pool=true":
        bad.append(("a solid suggestion near", o))
    return bad


def filet_dit(c: Ctx) -> list:
    """The box of the net and the fold of the task: what they say of a second one, of the very open licence, of the suggestions."""
    T = {"sec": 0, "ouv": 1, "petits": 0, "secteur": 0, "inconnus": 0, "meme": False, "n": 1, "gen": True, "aire": 3, "loin": 0, "acad": 3, "acadLoin": 0, "etat": "deux", "ou": "Dans votre académie", "faite": False}
    fait = {"etat": "faite", "faite": True, "n": 2, "ouv": 2}
    stubs = """let T = null, vxTache = null, P = { serie: "bg" }; const tacheAire = () => T, store = { get: (k, d) => (k === "profile" ? P : d) }, vxProfile = (p) => p, zoneWhyData = () => null, lpsListe = () => "", vxPeuPublie = () => 0;
const ouvertPasFilet = () => "", placesPrioNote = () => "", vxSansMentionNote = () => "", vxVoieNote = () => "";
"""
    L = lecture(0, "filet_ouvert")
    o = [nu(x).replace("&#39;", "'") for x in node(c.js, BOX, f"""(() => {{ const out = [], L = {json.dumps(L)}, D = {{ ...L, filets: 0, filets_codes: [] }}, vx = [{json.dumps(voeu(1, None, "ouvert", False))}];
      for (const t of [null, {json.dumps(T)}, {json.dumps({**T, **fait})}, {json.dumps({**T, "etat": "peu"})}]) {{ T = t; vxTache = "the one before"; out.push(vxFilet(L, vx) + (vxTache === t ? "" : " TASK-NOT-KEPT")); }}
      for (const [p, t] of [["bg", {{}}], ["bp", {{ gen: false }}], ["bp", {{ gen: false, aire: 0 }}]]) {{ P = {{ serie: p }}; T = {{ ...{json.dumps(T)}, ...t }}; vxTache = null; out.push(vxAlerte(D, vx, 0) + (vxTache === T ? "" : " TASK-NOT-KEPT")); }}
      return out; }})()""", prelude=PRE + stubs)]
    bad = [("the sentence beside the button knows no task", x[:60]) for x in o if "TASK-NOT-KEPT" in x]      # a bac général with one very open licence kept
    sec = o.pop(3)
    lim = nu(node(c.js, BOX, f"(() => {{ T = {json.dumps({**T, 'secteur': 1})}; return vxFilet({json.dumps(L)}, [{json.dumps(voeu(1, None, 'ouvert', False))}]); }})()", prelude=PRE + stubs)).replace("&#39;", "'")
    if "Un de vos vœux de sécurité ne compte pas ici : sa fiche limite" not in lim or "Gardez-en au moins un deuxième" not in lim or any(len(y.split()) > 30 for y in phrases(lim)):
        bad.append(("the net and a vœu that does not count", lim))
    if "deuxième" in sec:
        bad.append(("a second net asked for where there is none", sec))
    # one action a state, and the one that can be done; two kept: the solid ones of the académie, when it holds some
    etats = [("deux", {}, "data-vx-agir"), ("academie", {}, 'href="#/profil">Indiquer mon académie'), ("rien", {"aire": 0, "acad": 0}, 'href="#/info/aide">Trouver à qui en parler'), ("peu", {"aire": 0, "acad": 0}, "data-vx-agir"),
             ("solide", {}, "data-vx-solides>Voir les 3 vœux solides de mon académie"), ("solide", {"aire": 1, "acad": 1}, "data-vx-solides>Voir le vœu solide de mon académie"), ("solide", {"aire": 1, "acad": 0}, "data-vx-agir"),
             ("lieu", {"aire": 0, "acad": 0}, 'href="#/profil">Indiquer mon académie'), ("solide", {"loin": 3, "acadLoin": 3}, "Voir les 3 vœux solides de mon académie<"),      # the sentence above has just said it
             ("solide", {"acadLoin": 1, "loin": 1}, "Voir les 3 vœux solides de mon académie<"), ("solide", {"aire": 1, "loin": 1, "acad": 1, "acadLoin": 1}, "Voir le vœu solide de mon académie<"),
             # the 50 km of the town hold another one: what the académie's own are is said on the button
             ("solide", {"aire": 4, "loin": 3, "acadLoin": 3}, "Voir les 3 vœux solides de mon académie (tous entièrement à distance)<"), ("solide", {"aire": 4, "loin": 2, "acadLoin": 1}, "Voir les 3 vœux solides de mon académie (dont 1 entièrement à distance)<"),
             ("faite", fait, "data-vx-solides>Voir les 3 vœux solides de mon académie"), ("faite", {**fait, "aire": 1, "acad": 0}, None), ("deux", {"petits": 1}, "data-vx-agir"), ("faite", {**fait, "petits": 2}, "data-vx-solides")]
    for (e, t, geste), h in zip(etats, node(c.js, BOX, f"{json.dumps([{**T, 'gen': False, **t, 'etat': e} for e, t, _ in etats])}.map((t) => {{ T = t; P = {{ serie: 'bt' }}; return vxAlerte({json.dumps({**L, 'filets': 0, 'filets_codes': []})}, [], 0); }})", prelude=PRE + stubs)):
        tete, n = h[:h.index("<details")], len(re.findall(r"<(?:button|a)\b", h[:h.index("<details")]))
        if n != (geste is not None) or (geste and geste not in tete) or ("vx-garde" in h) != (e == "faite") or ("plus sûrs</button>" in tete and e == "rien"):
            bad.append(("the action", e, t, nu(tete)))
        if ("moins de 5" in nu(h).replace("\u202f", " ") and e == "rien") or (t.get("petits") and "PETIT EFFECTIF" not in nu(h)) or h.count("PETIT EFFECTIF") > 1 or len(nu(tete).split()) > 68:
            bad.append(("the small numbers, or the length", e, nu(h)))
    bad += pli_dit(c)
    if ["Gardez-en au moins un deuxième" in x for x in o[:3]] != [False, True, False]:
        bad.append(("the net alone", o[:3]))
    if "compte aussi parmi les deux quand elle sert de filet. « Pourquoi cette zone ? »" not in o[3] or "quand elle est dans votre académie" in "".join(o) or "très ouvert" in o[4]:
        bad.append(("the very open licence", o[3]))
    if any("« Compléter ma liste » n'en trouve aucune près de vous" not in x or "C'est trop peu" in x for x in o[3:]) or ["elle reste un choix plus sûr" in x for x in o[3:]] != [True, True, False]:
        bad.append(("the fold", o[3:]))
    if any(len(y.split()) > 30 for x in o for y in phrases(x)) or any(CHANCE.search(x) or TU.search(x) for x in o):
        bad.append(("words", o))
    return bad


def pli_dit(c: Ctx) -> list:
    """The first lines of « Pourquoi ? »: one, several or no solid one around; what does not count, and why; the entry is not the success."""
    T = {"petits": 0, "secteur": 0, "inconnus": 0, "meme": False, "gen": False, "aire": 3, "loin": 0, "etat": "deux", "faite": False}
    LIMITE, AILLEURS, ENTREE, UN_VOEU = "limite la part des candidats d'un autre secteur", "limite la part des candidats d'autres académies, dont la vôtre", "Ce repère décrit l'entrée, pas la réussite en première année.", "comptent pour un seul vœu"
    # the task -> what must be read, what must not
    cas = [({}, ["il y a moins de 5 sécurités solides, toutes", "Si l'une d'elles vous intéresse, elle reste"], ["à distance", ENTREE, UN_VOEU, LIMITE]),
           ({"aire": 1}, ["il n'y a qu'une sécurité solide, toutes filières réunies. Si elle vous intéresse, elle reste un choix plus sûr."], ["l'une d'elles", "moins de 5"]),
           ({"aire": 0}, ["il n'y a aucune sécurité solide, toutes"], ["choix plus sûr", "qu'une", "moins de 5"]),
           ({"aire": 4, "loin": 4}, ["solides (toutes entièrement à distance),"], []), ({"aire": 4, "loin": 1}, ["solides (dont 1 entièrement à distance),"], []), ({"aire": 1, "loin": 1}, ["solide (entièrement à distance),"], []),
           ({"gen": True}, [ENTREE], []), ({"gen": True, "etat": "faite", "faite": True}, [ENTREE], []), ({"gen": True, "etat": "peu"}, [], [ENTREE]),
           ({"etat": "lieu", "aire": 0}, ["« Compléter ma liste », sur la page « Mes vœux », en cherche déjà"], ["Autour de vous", "n'en trouve aucune"]), ({"etat": "rien", "aire": 0}, [], ["Autour de vous"]),
           ({"etat": "faite", "faite": True, "petits": 1}, ["Un de vos vœux de sécurité ne compte pas ici : PETIT EFFECTIF. C'est trop peu d'élèves pour s'y fier."], [AILLEURS]),
           ({"etat": "faite", "faite": True, "secteur": 1}, ["Un de vos vœux de sécurité ne compte pas ici : sa fiche " + AILLEURS + "."], ["trop peu"]),
           # a box that never asked for two never says what does not count « ici »
           *[({"etat": e, "aire": n, "petits": 1, "secteur": 1, "meme": True}, [], ["ne compte", UN_VOEU, "PETIT EFFECTIF"]) for e, n in (("lieu", 0), ("solide", 3), ("peu", 0), ("rien", 0), ("academie", 3))],
           ({"secteur": 2}, [], ["ne comptent pas ici"]), ({"etat": "faite", "inconnus": 1}, ["la fiche d'un de vos vœux " + LIMITE + ". Indiquez votre académie pour savoir si cette limite vous concerne."], ["ne compte"]),
           ({"etat": "academie", "inconnus": 1}, [], ["Pour l'instant"]), ({"meme": True}, [], [UN_VOEU]), ({"meme": True, "petits": 1}, [UN_VOEU], []), ({"meme": True, "etat": "faite", "faite": True}, [UN_VOEU], [])]
    bad = []
    for (t, oui, non), h in zip(cas, node(c.js, ["esc", "fmt", "AIRE_PEU", "aireLoin", "tacheAireEcartes", "tacheAireInconnus", "tacheAireMeme", "vxPeuCause", "tacheAirePli"], f"{json.dumps([{**T, **t} for t, *_ in cas])}.map((t) => tacheAirePli(t, 0))", prelude=PRE)):
        x = nu(h).replace("&#39;", "'")
        if any(y not in x for y in oui) or any(y in x for y in non) or any(len(y.split()) > 30 for p in h.split("</p>") for y in phrases(nu(p).replace("&#39;", "'"))) or CHANCE.search(x) or TU.search(x):
            bad.append(("the fold's first lines", t, x))
    return bad


def solides_joue(c: Ctx) -> list:
    """« Voir les 3 vœux solides de mon académie » opens the académie, the solid ones alone, without the fee-charging schools."""
    o = joue(c.js, ["carteAcadDe", "bindVxAgir"], """const OU = [], b = {}, ouvreProche = (...a) => OU.push(a), vxProfile = (p) => p, store = { get: () => ({ academie: "Guyane" }) }, $view = { querySelector: (s) => (s === "[data-vx-solides]" ? b : null) };
""", "bindVxAgir(); b.onclick(); return OU;")
    return [] if o == [[{"t": "acad", "v": "Guyane", "solides": True}, False]] else [("the button of the solid ones", o)]


def relire_jouee(c: Ctx) -> list:
    """The alert drawn again under the keyboard: the action keeps the focus, else the fold, which stays open; a page left is not touched."""
    o = joue(c.js, ["vxAireRelire"], """let T = null, VU = [], ACTIF = null, BOX = null; const tacheAire = () => T, vxProfile = (p) => p, vxPeuPublie = () => 0, vxFilet = () => "filet", vxAlerte = () => "alerte", bindVxAgir = () => VU.push("lie"), bandeauRelu = () => VU.push("bandeau"),
  guideCardRefresh = () => VU.push("guide"), vfAireTxt = () => "liste", cpResteDire = () => VU.push("reste"), vxBoiteDire = (x) => VU.push(x === NEUF ? "dite" : "?"), VF_AUCUNE = "d'usage", aireSolides = async () => { T = APRES; };
let APRES = { n: 1 }, LI = null, NEUF = null;
const $view = { dataset: {}, querySelector: (s) => (s.startsWith(".vx-read") ? BOX : s === "[data-vf-securite]" ? LI : null) };
""", """const out = [];
      for (const [ou, geste, filets, page] of [["agir", 1, 0, "m"], ["agir", 0, 0, "m"], ["pli", 1, 0, "m"], ["", 1, 0, "m"], ["pli", 0, 1, "m"], ["agir", 1, 0, "autre"]]) {
        T = null; VU = []; $view.dataset.rendered = page; const det = { open: false }, pli = { parentElement: det, focus: () => VU.push("pli") }, neuf = { querySelector: (s) => (s === "summary" ? pli : geste ? { focus: () => VU.push("geste") } : null) }; NEUF = neuf;
        globalThis.document = { activeElement: { closest: () => ou === "agir" }, createElement: () => ({ set innerHTML(x) { VU.push(x); }, content: { firstElementChild: neuf } }) };
        BOX = { querySelector: () => ({}), contains: () => !!ou, replaceWith: () => VU.push("redite") };
        await vxAireRelire({ filets }, [], {}, "m", "q"); out.push([...VU, det.open].join(" ")); }
      // the line of the checklist follows, both ways: the task, then the usual sentence when a solid suggestion came near; the net keeps its own
      BOX = null; $view.dataset.rendered = "m"; for (const [avant, apres, filets] of [[null, { n: 1 }, 0], [{ n: 1 }, null, 0], [null, { n: 1 }, 1], [null, null, 0]]) { T = avant; APRES = apres; VU = []; LI = { innerHTML: "avant" }; await vxAireRelire({ filets }, [], {}, "m", "q"); out.push([LI.innerHTML, ...VU].join(" ")); }
      return out;""")
    want = [*(f"{x} dite reste bandeau guide true" for x in ("alerte redite geste lie", "alerte redite pli lie", "alerte redite pli lie", "alerte redite lie", "filet redite pli lie")), "false",
            "liste reste bandeau guide", "d'usage reste bandeau guide", "avant reste bandeau guide", "avant"]
    return [] if o == want else [("the alert drawn again", o)]


def clavier_joue(c: Ctx) -> list:
    """The strip and the guide drawn again under the keyboard: the link it was on keeps it, or the nearest one left; nothing is taken from elsewhere."""
    bad = []
    o = joue(c.js, ["bandeauRelu"], """let L = [], APRES = [], VU = []; const el = (n) => ({ n, focus: () => VU.push(n) }), document = { activeElement: null, querySelectorAll: () => L }, profileBar = { render: () => { VU.push("dessin"); L = APRES; } };
""", """const out = [], va = (avant, i, apres) => { L = avant.map(el); document.activeElement = i < 0 ? {} : L[i]; APRES = apres.map(el); VU = []; bandeauRelu(); out.push(VU.join(" ")); };
      va(["profil", "liste", "alerte"], 1, ["profil", "liste"]); va(["profil", "liste", "alerte"], 2, ["profil", "liste"]); va(["profil", "liste"], 1, ["profil", "liste", "alerte"]); va(["profil"], -1, ["profil"]); return out;""")
    if o != ["dessin liste", "dessin liste", "dessin liste", "dessin"]:
        bad.append(("the strip's focus", o))
    o = joue(c.js, ["viewGuide"], """let guideSeq = 0, DOC = [], VU = [], T = null, APRES = { etat: "deux" }, PAGES = [], SUR = null, PAR = null; const el = (href, t) => ({ href, textContent: t, getAttribute: () => href, matches: (s) => s === "a[href]", focus: () => VU.push(href + " " + t) });
const store = { get: () => ({}) }, voeux = { get: () => ["1"] }, guideFlags = () => ({}), profileReady = () => true, isReo = () => false, vxProfile = () => ({ serie: "bp" }), profileLine = () => "", vxQuery = () => "q", voeuxLocal = (d) => d;
const profileBar = { key: "q", data: { lecture: { securite_sure: 0 }, voeux: [] } }, tacheAire = () => T, guideState = (r, i, l, f, t) => t, guideHtml = (t) => (t ? "task" : "usual"), bandeauRelu = () => VU.push("bandeau"), api = async () => null;
const document = { get activeElement() { return SUR; } }, $view = { dataset: {}, set innerHTML(x) { PAGES.push(x); DOC = PAR[x].map((a) => el(...a)); }, contains: (x) => DOC.includes(x), querySelectorAll: () => DOC }, aireSolides = async () => { SUR = ICI(); T = APRES; };
let ICI = null;
""", """const out = [], avant = [["#/voeux", "Voir mes vœux"], ["#/voeux", "Lire ma liste"], ["#/profil", "Modifier"]];
      // the same link; a new one of the same address came before it; the words changed: the first of that address; the focus elsewhere: left there
      for (const [i, apres] of [[1, avant], [1, [["#/voeux", "Continuer : Garder"], ...avant]], [1, [["#/profil", "Modifier"], ["#/voeux", "Voir mes vœux"]]], [2, [["#/profil", "Indiquer mon académie"], ...avant]], [-1, avant]]) {
        T = null; VU = []; PAGES = []; PAR = { usual: avant, task: apres }; ICI = () => (i < 0 ? { textContent: "ailleurs" } : DOC[i]); await viewGuide(); out.push([PAGES.length, ...VU].join("|")); }
      return out;""")
    if o != ["3|#/voeux Lire ma liste|bandeau", "3|#/voeux Lire ma liste|bandeau", "3|#/voeux Voir mes vœux|bandeau", "3|#/profil Modifier|bandeau", "3|bandeau"]:
        bad.append(("the guide's focus", o))
    return bad


def accueil_joue(c: Ctx) -> list:
    """The home card reads the task on the strip's own answer: the step's words and its state are the guide's."""
    T = {"sec": 2, "ouv": 0, "petits": 0, "secteur": 0, "inconnus": 0, "meme": False, "n": 2, "gen": False, "aire": 0}
    o = joue(c.js, ["esc", "tacheAireQuoi", "tacheAireHors", "tacheAireProfil", "tacheAireTitre", "GUIDE_STEPS", "GUIDE_STATUT", "profileReady", "guideState", "guideFlags", "guideBarLecture", "guideBarTache", "guideCount", "guideCard"], f"""const store = {{ get: (k, d) => (k === "profile" ? P : d) }}, voeux = {{ get: () => ["1"] }}, isReo = () => false, vxProfile = (p) => p, vxQuery = () => "q", voeuxLocal = (d, p) => d;
const P = {{ serie: "bp", voie: {json.dumps(COMMERCE)}, mention: "ab" }}, MENTION_CODES = ["ab"], BANDS = ["ab"], validMoyenne = () => false, isNum = Number.isFinite, fmt = String; let LU = null; const VU = [], tacheAire = (...a) => {{ VU.push(a); return LU; }};
const profileBar = {{ key: "q", data: {{ lecture: {{ securite_sure: 0, moi: 1 }}, voeux: ["v"] }} }};
""", f"""const pas = () => guideCard().split("<li").filter((x) => /s.curit|professeur|acad.mie/.test(x)).map((x) => x.replace(/^[^>]*>/, "").replace(/<[^>]+>/g, " ").replace(/\\s+/g, " ").trim()), out = [];
      for (const t of [null, {{ etat: "faite", faite: true }}, {{ etat: "peu", faite: false }}, {{ etat: "academie", faite: false }}]) {{ LU = t && {{ ...{json.dumps(T)}, ...t }}; out.push(pas()); }}
      return {{ out, lu: VU.length > 0 && VU.every(([L, vx, p]) => L.moi === 1 && vx[0] === "v" && p === P) }};""")
    dit = [x[0] if len(x) == 1 else x for x in o["out"]]
    want = [("solide", "À faire"), ("Garder au moins deux vœux de sécurité à confirmer", "Fait"), ("Parler de ma liste à mon professeur principal ou à un CIO", "Hors du site"), ("Indiquer mon académie", "À faire")]
    return [] if o["lu"] and all(isinstance(x, str) and a in x and x.endswith(b) for x, (a, b) in zip(dit, want)) else [("the home card", o)]


VILLES = {"Saint-Malo": (48.649, -2.026, "Rennes"), "Saint-Malo, no académie": (48.649, -2.026, ""), "Limoges": (45.83, 1.26, "Limoges"), "Aurillac": (44.93, 2.44, "Clermont-Ferrand"), "Niort": (46.32, -0.46, "Poitiers"),
          "Calais": (50.95, 1.86, "Lille")}


def aire_vraie(c: Ctx):
    """Six towns, three profiles: the page's count of the solid ones around against one in Python (town's 50 km or its académie, every campus)."""
    from math import asin, cos, radians, sin, sqrt
    km = lambda a, b, x, y: 2 * 6371.0088 * asin(sqrt(sin(radians(x - a) / 2) ** 2 + cos(radians(a)) * cos(radians(x)) * sin(radians(y - b) / 2) ** 2))      # noqa: E731
    ks = ("bg fort", "bt STMG", "bp commerce ab")
    Z = {k: c.get(f"/api/carte/zones?diplome=*&{PROFILS[k][0]}") for k in ks}
    o = page_node(c, f"""const C = await coucheDecode({json.dumps(c.get("/api/carte/couche"))}), Z = {json.dumps(Z)}, V = {json.dumps(VILLES)}, n = {{}};
      for (const k of Object.keys(Z)) for (const [v, [lat, lon, a]] of Object.entries(V)) n[k + "|" + v] = aireAutour(aireLues(C.rows, Z[k], {{ serie: k.slice(0, 2), academie: a, mention: null }}), C.rows, {{ lat, lon }}, a).n;
      return {{ n, rows: C.rows.map((f) => [f.cod_aff_form, f.academie, f.statut, f.stats === false, !!f.plafond, [[f.lat, f.lon, f.academie], ...autresLieux(f).map((p) => [p[0], p[1], p[4]])]]) }};""")
    bad, idf = [], {"Paris", "Créteil", "Versailles"}
    for k in ks:
        z, doute = Z[k], set(Z[k]["incertaines"]) | set(Z[k]["petites"])
        for v, (la, lo, a) in VILLES.items():
            vraie = a or "Rennes"
            n = 0
            for code, acad, statut, sans, plafond, pts in o["rows"]:
                if z["zones"].get(code) != "securite" or code in doute or sans or statut == "prive" or (k[:2] == "bg" and code in z["ouvertes"] and a and acad == a):
                    continue
                if plafond and a and acad and acad != a and not {acad, a} <= idf:
                    continue
                n += any(q == vraie or (x is not None and km(la, lo, x, y) <= 50) for x, y, q in pts)
            if o["n"][f"{k}|{v}"] != n:
                bad.append((k, v, o["n"][f"{k}|{v}"], n))
    if o["n"]["bg fort|Saint-Malo"] < 100:
        bad.append(("Saint-Malo", o["n"]["bg fort|Saint-Malo"]))
    return o["n"], bad


def clermont(c: Ctx) -> list:
    """The review's case on the server's own rows: two licences that limit the other secteurs (Nancy, Martinique) never lift the alert of Clermont-Ferrand, nor
    of a student who has not said their académie; and Lyon, bac pro at the rattrapage: what the count says of the courses at a distance."""
    bad, q = [], "ids=6359,39492&spe1=SES&spe2=HGGSP&mention=sansmention"
    lu = [c.get(f"/api/voeux?{q}{a}") for a in ("&academie=Clermont-Ferrand", "", "&academie=Nancy-Metz")]
    if any(d["lecture"]["securite_sure"] or any(not v["plafond"] or v["zone"] != "securite" for v in d["voeux"]) for d in lu):
        return [("the fiches changed: choose the case again", [(v["zone"], v["plafond"], v["uncertain"]) for d in lu for v in d["voeux"]])]
    r = f"/api/carte/zones?diplome=*&serie=bp&voie={COMMERCE.replace(' ', '%20')}&mention_bac=rattrapage"
    o = page_node(c, f"""const C = await coucheDecode({json.dumps(c.get("/api/carte/couche"))}), P = {{ serie: "bp", academie: "Lyon", mention: null }}, l = aireLues(C.rows, {json.dumps(c.get(r))}, P);
      return {{ g: {json.dumps([(d["lecture"], d["voeux"]) for d in lu])}.map(([L, vx], i) => aireGardes(L, vx, ["Clermont-Ferrand", "", "Nancy-Metz"][i])), lyon: aireAutour(l, C.rows, null, "Lyon"), rows: C.rows.filter((f) => f.academie === "Lyon" && f.distance === "totale").map((f) => f.cod_aff_form),
        vrais: l.filter(([f, k]) => k === "securite" && f.academie === "Lyon" && f.statut !== "prive").map(([f]) => f.cod_aff_form) }};""")
    if [(g["n"], g["secteur"], g["inconnus"]) for g in o["g"]] != [(0, 2, 0), (0, 0, 2), (1, 1, 0)]:
        bad.append(("Clermont-Ferrand, no académie, Nancy", o["g"]))
    if o["lyon"]["e"] != len(set(o["vrais"]) & set(o["rows"])) or o["lyon"]["a"] != len(o["vrais"]) or not o["lyon"]["e"]:
        bad.append(("Lyon, entirely at a distance", o["lyon"]))
    return bad


def reste_vrai(c: Ctx) -> list:
    """Beside the button, on the real figures: eight profiles in five académies against a count in Python (few pupils, a limit, one vœu), and the review's own 19 of 48."""
    bad, acads = [], ["Clermont-Ferrand", "Limoges", "Guyane", "Corse", "Créteil"]
    Z = {k: c.get(f"/api/carte/zones?diplome=*&{q}") for k, (q, _) in PROFILS.items()}
    o = page_node(c, f"""const C = await coucheDecode({json.dumps(c.get("/api/carte/couche"))}), Z = {json.dumps(Z)}, P = {json.dumps({k: s for k, (_, s) in PROFILS.items()})}, o = {{}};
      for (const k of Object.keys(P)) for (const a of {json.dumps(acads)}) {{ const r = aireReste(aireLues(C.rows, Z[k], {{ serie: P[k], academie: a, mention: null }}), [aireLieu(null, a)], false); o[k + "|" + a] = [r.m, r.n, r.petits, r.secteur, r.meme, aireResteTxt(r), r.o]; }}
      const auch = {{ lat: 43.646, lon: 0.586 }}, L = aireLues(C.rows, Z["bg sans mention"], {{ serie: "bg", academie: "Toulouse", mention: null }}), r = aireReste(L, [aireLieu(auch, "")], false), T = aireAutour(L, C.rows, auch, "Toulouse");
      r.ici = aireReste(L, [aireLieu(null, "Toulouse")], false);
      return {{ o, auch: [[r.m, r.n, r.o], [r.ici.n, r.ici.o], [T.c, T.o], aireResteTxt(r), r.ici.m], rows: C.rows.map((f) => [f.cod_aff_form, f.academie, f.statut, f.stats === false, !!f.plafond, f.diplome, f.groupe, autresLieux(f).map((p) => p[4])]) }};""")
    idf, seul = {"Paris", "Créteil", "Versailles"}, ("BTS", "BUT", "DCG", "CPGE", "Formations d'art", "Formations du travail")
    for k, (_, serie) in PROFILS.items():
        z = Z[k]
        petites, doute, ouv = set(z["petites"]), set(z["incertaines"]) | set(z["petites"]), set(z["ouvertes"]) if serie == "bg" else set()
        for a in acads:
            m = p = lim = 0
            vrais, ouverts = [], set()
            for code, acad, statut, sans, plafond, diplome, groupe, campus in o["rows"]:
                loin = plafond and acad and acad != a and acad != "Etranger" and not {acad, a} <= idf
                if code in ouv and acad == a and not sans and statut != "prive" and code not in petites:      # its own académie: no limit holds
                    ouverts.add(code)
                if sans or statut == "prive" or (acad != a and a not in campus) or z["zones"].get(code) != "securite" or (code in ouv and acad == a) or not (code in doute or loin):
                    continue
                m, p, lim = m + 1, p + (code in petites), lim + (code not in petites and bool(loin))
                if code not in petites and not loin:
                    vrais.append((diplome, "" if diplome == "CPGE ECG" else groupe) if str(diplome).startswith(seul) else code)
            n = len(set(vrais))
            if o["o"][f"{k}|{a}"][:5] != [m, n, p, lim, len(vrais) - n] or o["o"][f"{k}|{a}"][6] != len(ouverts):
                bad.append(("beside the button", k, a, o["o"][f"{k}|{a}"], [m, n, p, lim, len(vrais) - n]))
    if "19 des 48 à confirmer comptent : les autres ont trop peu d'élèves de votre bac." not in o["o"]["bg sans mention|Clermont-Ferrand"][5]:
        bad.append(("the review's own case moved: read it again", o["o"]["bg sans mention|Clermont-Ferrand"]))
    # Auch: none of the two near counts; the sentence leads to the académie, with the task's own numbers
    pres, ici, tache, txt, m = o["auch"]
    if pres != [2, 0, 0] or ici != tache or sum(ici) < 2 or f"Dans votre académie, {ici[0]} des {m} sécurités à confirmer et {ici[1]} accès très ouverts comptent." not in txt.replace("\xa0", " "):
        bad.append(("Auch moved, or its dead end is back", o["auch"]))
    return bad


@check("AV9 the task where the area holds almost no solid sécurité: two to confirm, done then, never called solid")
def av9(c: Ctx):
    bad = aire_jouee(c) + filet_dit(c) + relire_jouee(c) + solides_joue(c) + clavier_joue(c) + accueil_joue(c)
    pre = """const SMALL_COHORT_TXT = "moins de 5 élèves de votre bac y sont finalement entrés", isNum = Number.isFinite, isReo = (p) => p.statut === "reorientation", profileReady = () => true;
const ICONS = { check: "" }, VOEUX_PARCOURSUP_MAX = 10, yearsSpan = () => "", solideDef = () => "";
let MEM = null, VILLE = null; const store = { get: (k, d) => (k === "aireSolides" && MEM ? MEM : d) }, villeDepart = () => VILLE;
"""
    s = lambda i, **k: {"cod_aff_form": str(i), "zone": "securite", "uncertain": True, "small_cohort": False, **k}      # noqa: E731
    p1, o1 = s(3, uncertain=False, small_cohort=True), {"cod_aff_form": "o1", "zone": "ouvert"}
    bp, bg, sans = {"serie": "bp", "voie": COMMERCE, "academie": "Lille"}, {"serie": "bg", "academie": "Lille"}, {"serie": "bg", "academie": ""}
    L = lambda sure=0, nets=(): {"securite_sure": sure, "filets_codes": list(nets)}      # noqa: E731
    aire = lambda n=0, c=9, o=0, f=99, a=0, d=0, e=0: {"n": n, "c": c, "o": o, "f": f, "a": a, "d": d, "e": e}      # noqa: E731
    # Limoges is not in Île-de-France: `hors` is a licence whose fiche limits the candidates of another secteur, for a student of another one; `lim` the same fiche
    hors, lim = (lambda i, **k: s(i, hors_secteur=True, plafond={"taux": 30}, **k)), (lambda i, **k: s(i, hors_secteur=False, plafond={"taux": 30}, **k))
    bts = lambda i, nom="BTS - MCO": s(i, voeu_multiple={"nom": nom, "formation": nom, "session": 2026})      # noqa: E731
    bpsans, loin = {"serie": "bp", "voie": COMMERCE, "academie": ""}, {"serie": "bp", "voie": COMMERCE, "academie": "Etranger"}
    # profile, list's reading, list, counts kept (a number: the solid ones, and enough to confirm), right key?, town[, vœux looked at] -> None or (kept, state)
    cas = [(bp, L(), [], 0, 1, 0, (0, "deux")), (bp, L(), [s(1)], 4, 1, 0, (1, "deux")), (bp, L(), [s(1), s(3)], 4, 1, 1, (2, "faite")), (bp, L(), [s(1), s(2)], 5, 1, 0, None),
           (bp, L(1), [s(1), s(2)], 0, 1, 0, None), (bp, L(), [s(1), s(2)], None, 1, 0, None), (bp, L(), [s(1), s(2)], 0, 0, 0, None), (bp, L(), [s(1), s(2, absente_carte=True), None], 0, 1, 0, (1, "deux")),
           ({"serie": "bp"}, L(), [s(1), s(2)], 0, 1, 0, None), ({"serie": "bt"}, L(), [s(1), s(2)], 0, 1, 0, None), ({"statut": "reorientation", "serie": "bg"}, L(), [s(1), s(2)], 0, 1, 0, None),
           (bg, L(0, ["o1"]), [s(1), o1], 0, 1, 0, (2, "faite")), (bg, L(), [s(1), o1], 0, 1, 0, (1, "deux")), (bg, L(), [{"cod_aff_form": "c", "zone": "cible", "uncertain": True}, {"cod_aff_form": "a", "zone": "ambitieux"}], 0, 1, 0, (0, "deux")),
           (bp, L(), [s(1), s(2)], "0", 1, 0, None), (bp, L(), [s(1), s(2)], -1, 1, 0, None),
           (bp, L(), [s(1), s(2)], 0, 1, 2, None), (bp, L(), [s(1), s(2)], 0, 1, 3, None),      # 2: a vœu no suggestion was looked for; 3: an older record, without the list
           # never two where the area holds fewer: the solid one, else a talk; none in France
           (bp, L(), [s(1)], aire(0, 1), 1, 0, (1, "peu")), (bp, L(), [], aire(0, 1, 1), 1, 1, (0, "deux")), (bp, L(), [], aire(4, 1, a=4), 1, 0, (0, "solide")), (bp, L(), [], aire(1, 0), 1, 1, (0, "solide")), (bp, L(), [], aire(0, 0, 0, 0), 1, 0, (0, "rien")),
           (bp, L(), [s(1), s(2)], aire(0, 0, 0, 0), 1, 0, (2, "faite")), (bg, L(), [], aire(0, 0, 21), 1, 0, (0, "deux")), (bg, L(0, ["o1"]), [o1], aire(0, 0, 1, 1), 1, 0, (1, "peu")),
           # a bac général without an académie is asked for it first, unless two are kept
           (sans, L(), [s(1), o1], aire(2, 30), 1, 1, (1, "academie")), (sans, L(), [], aire(0, 0, 0, 0), 1, 1, (0, "academie")), (sans, L(), [s(1), s(2)], aire(2, 30), 1, 1, (2, "faite")),
           # fewer than five pupils of the bac went there in the end: it does not count
           (bp, L(), [s(1), p1], 4, 1, 0, (1, "deux")), (bp, L(), [p1, s(4, small_cohort=True)], 4, 1, 1, (0, "deux")), (bp, L(), [s(1), s(2), p1], 4, 1, 0, (2, "faite")),
           # a vœu just added (5 was never looked at) leaves what was done as it is, and does no step by itself
           (bp, L(), [s(1), s(2), s(5)], 0, 1, 0, (3, "faite")), (bp, L(), [s(1), s(5)], 0, 1, 0, None), (bp, L(), [s(1), s(2), {"cod_aff_form": "5", "zone": "cible"}], 0, 1, 0, (2, "faite")),
           # a limit of the fiche that holds for the student: it does not count (the review's own case, two licences far from Clermont-Ferrand); in their own secteur it does
           (bg, L(), [hors(1), hors(2)], 0, 1, 0, (0, "deux")), (bp, L(), [s(1), hors(2)], 0, 1, 0, (1, "deux")), (bg, L(), [lim(1), lim(2)], 0, 1, 0, (2, "faite")), (bp, L(), [hors(1), s(3, small_cohort=True)], 0, 1, 1, (0, "deux")),
           (bp, L(), [hors(1, small_cohort=True), s(2)], 0, 1, 1, (1, "deux")), (bp, L(), [s(1), s(2), hors(3)], 0, 1, 0, (2, "faite")), (loin, L(), [lim(1), lim(2)], 0, 1, 1, (2, "faite")),
           # the académie is not given: nobody knows whether the limit holds, so it does not count and the académie is asked for, of any bac
           (sans, L(), [lim(1), lim(2)], aire(2, 30), 1, 1, (0, "academie")), (bpsans, L(), [lim(1), s(2)], 0, 1, 1, (1, "academie")), (bpsans, L(), [lim(1), s(2), s(3)], 0, 1, 1, (2, "faite")), (bpsans, L(), [s(1)], 0, 1, 1, (1, "deux")),
           # in Parcoursup vœux: two BTS of one vœu multiple are one vœu, two specialities are two
           (bp, L(), [bts(1), bts(2)], 0, 1, 0, (1, "deux")), (bp, L(), [bts(1), bts(2, "BTS - NDRC")], 0, 1, 0, (2, "faite")), (bp, L(), [bts(1), bts(2), s(3)], 0, 1, 0, (2, "faite")),
           # neither a town nor an académie: nothing can be counted, whatever the browser kept, and even two kept lift nothing
           (sans, L(), [s(1)], 0, 1, 0, (1, "lieu")), (bpsans, L(), [], None, 1, 0, (0, "lieu")), (bpsans, L(), [s(1), s(2)], 0, 0, 0, (2, "lieu")), (bpsans, L(1), [s(1)], 0, 1, 0, None), ({"serie": "bp", "academie": ""}, L(), [s(1)], 0, 1, 0, None),
           # abroad is an answer: without a town nothing is counted and nothing is asked for
           (loin, L(), [s(1)], None, 1, 0, None), (loin, L(), [s(1), s(2)], None, 1, 0, None),
           # the count says how many are taught entirely at a distance, around and in the académie
           (bp, L(), [], aire(4, 1, a=2, d=3, e=1), 1, 1, (0, "solide")), (bp, L(), [], aire(4, 1, a=4, d=4, e=4), 1, 0, (0, "solide")), (bp, L(), [], aire(1, 9, d=1), 1, 0, (0, "deux")), (bp, L(), [], aire(3, 9, d=2), 1, 0, (0, "deux"))]
    lus = [[*x[:3], {**aire(x[3]), "n": x[3]} if not isinstance(x[3], dict) else x[3], *x[4:6]] for x in cas]
    o = node(c.js, TACHE, f"""{json.dumps(lus)}.map(([p, L, vx, n, juste, ville]) => {{ VILLE = ville === 1 ? {{ lat: 50, lon: 3 }} : null; MEM = {{ ...n, k: aireCle(p) + (juste ? 0 : 1), j: "", ...(ville === 3 ? {{}} : {{ l: ville === 2 ? ["1"] : ["1", "2", "3", "4", "o1", "c", "a"] }}) }};
      const T = tacheAire(L, vx, p), G = (t) => guideState(p, ["1"], {{ securite_sure: L.securite_sure }}, {{}}, t), st = (t) => G(t).steps[3];
      return T && {{ n: T.n, etat: T.etat, petits: T.petits, secteur: T.secteur, inconnus: T.inconnus, meme: T.meme, aire: T.aire, loin: T.loin, acad: T.acad, acadLoin: T.acadLoin, guide: guideHtml(guideState(p, ["1"], {{ securite_sure: 0 }}, {{ vu: true, partage: true }}, T), {{ n: 1, serie: p.serie, sure: 0, tache: T }}), txt: tacheAireTxt(T), vf: vfAireTxt(T), pas: st(T), next: G(T).next, sans: st(null) }}; }})""", prelude=pre)
    for i, (x, g) in enumerate(zip(cas, o)):
        if (None if g is None else (g["n"], g["etat"])) != x[6]:
            bad.append((i, "task", g and (g["n"], g["etat"]), x[6]))
        if g is None:
            continue
        e, t2, pas = g["etat"], g["txt"].replace("\u202f", " ").replace("\xa0", " "), g["pas"]
        hors = e in ("peu", "rien")
        if pas["statut"] != ("fait" if e == "faite" else "hors_site" if hors else "a_faire") or (g["next"] == "securite") != (pas["statut"] == "a_faire"):
            bad.append((i, "guide", pas, g["next"]))
        if ("professeur principal ou à un CIO" in pas["titre"]) != hors or ("deux vœux" in pas["titre"]) != (e in ("deux", "faite")) or ("solide" in pas["titre"]) != (e == "solide" or (e == "lieu" and x[0]["serie"] != "bg")) \
                or ("Indiquer mon académie" in pas["titre"]) != (e == "academie" or (e == "lieu" and x[0]["serie"] == "bg")) or (pas["href"] == "#/profil") != ("Indiquer mon académie" in pas["titre"]):
            bad.append((i, "guide's title", e, pas["titre"]))
        # what the page knows of the académie's own; the guide's words on the two kinds; its closing sentence when a talk is all that is left
        m = x[3] if isinstance(x[3], dict) else aire()
        if e != "lieu" and (g["acad"], g["acadLoin"]) != (m["a"], m["e"]):
            bad.append((i, "the académie's own", g["acad"], g["acadLoin"]))
        page = nu(g["guide"]).replace("&#39;", "'")
        if "Une sécurité solide a une fiabilité forte. Une sécurité à confirmer a une fiabilité moyenne ou faible : elle est moins sûre." not in page or t2 not in page.replace("\u202f", " ").replace("\xa0", " "):
            bad.append((i, "the guide's own words", page[-900:-300]))
        if ("Il vous reste à parler de votre liste à votre professeur principal ou à un CIO. Cette étape se fait hors du site." in page) != hors or ("Continuer :" in page) != (pas["statut"] == "a_faire") or "Lecture de votre liste" in page:
            bad.append((i, "the guide's closing sentence", page[:400]))
        # two are asked for only where the area holds two; « à confirmer » is said in the words of the rows
        if ("au moins deux" in t2) != (e == "deux") or ("fiabilité moyenne ou faible" in t2) != (e == "deux") or ("Dans toute la France, nous ne trouvons aucune" in t2) != (e == "rien") or ("Indiquez d'abord votre académie" in t2) != (e in ("academie", "lieu")) or ("ou à un CIO" in t2) != hors:
            bad.append((i, "what is asked", e, t2))
        if (e == "deux" and bool(g["petits"] + g["secteur"])) != ("ne compte" in t2) or ("moins de 5 élèves" in t2) != (e == "deux" and g["petits"] > 0) or ("candidats d'autres académies" in t2 or "autre secteur" in t2) != ((e == "deux" and g["secteur"] > 0) or (e == "academie" and g["inconnus"] > 0)) or (e == "solide") != ("ajoutez-le" in t2):
            bad.append((i, "small numbers, or the solid one", t2))
        noms = [v["voeu_multiple"]["nom"] for v in x[2] if v and v.get("voeu_multiple")]
        if g["meme"] != (len(set(noms)) < len(noms)):
            bad.append((i, "two that count for one", g["meme"]))
        # the number the area holds, in words: none, only one, only N; and how many of them are entirely at a distance
        nb = re.search(r"nous n'en trouvons (?:que (\d+)|(qu'un seul)|(aucun)) pour vous(?: \((?:(tous)|dont (\d+)|)\s?entièrement à distance\))?, hors", t2)
        if (nb is not None) != (e in ("faite", "solide") or (e == "deux" and "ne compte" not in t2 and "comptent pour un seul vœu" not in t2)) or (nb and (int(nb[1]) if nb[1] else 1 if nb[2] else 0) != g["aire"]) \
                or (nb and (("distance" in t2) != (g["loin"] > 0) or (g["aire"] > 1 and g["loin"] and (g["aire"] if nb[4] else int(nb[5] or 0)) != g["loin"]))):
            bad.append((i, "the number of the area", g["aire"], g["loin"], t2))
        if g["sans"]["statut"] != "a_faire" or "solide" not in g["sans"]["titre"]:
            bad.append((i, "the usual step moved", g["sans"]))
        un = "comptent pour un seul vœu" in t2
        if un != (e == "deux" and g["meme"] and not g["petits"] + g["secteur"]):
            bad.append((i, "one vœu, unexplained", t2))
        ph = phrases(t2)
        # « solide » only where the sentence says there is none
        if len(ph) != 3 or any(len(y.split()) > 30 for y in ph) or "votre professeur principal" not in ph[-1] or "aucun vœu de sécurité solide" not in ph[0].lower() or any("solide" in y for y in ph[1:]) or (e not in ("academie", "lieu") and "ne compte" not in t2 and not un and "hors établissements privés payants." not in ph[1]):
            bad.append((i, "words", t2))
        lieu = e not in ("academie", "lieu", "rien") and "ne compte" not in t2 and not un
        if CHANCE.search(t2) or TU.search(t2) or (e == "deux" and ("accès très ouvert" in t2) != (x[0]["serie"] == "bg")) or ("50 km" in t2) != (lieu and x[5] == 1) or (lieu and ("votre académie" in ph[1]) != (x[0].get("academie", "") not in ("", "Etranger"))) or ("ou dans l'académie la plus proche" in t2) != (lieu and x[0].get("academie", "") in ("", "Etranger")):
            bad.append((i, "words", t2))
        if re.search(r"(?<![Aa]ucun vœu de )(?<!n'est une )(?<!n&#39;est une )(?<!sans )sécurité solide", g["vf"]):
            bad.append((i, "checklist", g["vf"]))
    js = c.js
    for a, why in (("vxAireRelire(L, d.voeux, prof, marker, qs);", "Mes vœux does not count"), ('if (procheOu && procheOu.solides) F.zones = ["securite"];', "the solid ones of the académie open with others"),
                   ('hors_site: "Hors du site" };', "the step without a name"), ("await aireSolides(prof, d.voeux, k);", "the guide does not count"),
                   ('&& !(garde && garde.faite)', "the strip keeps its alert"), ('"allPositions", "aireSolides"];', "left on a shared computer")):
        if a not in js:
            bad.append(why)
    if ".trajet .tj-dot { flex: none; }" not in c.css or c.css.index(".trajet .tj-dot { flex: none; }") > c.css.index("audit 12, lot 3 [f]"):
        bad.append("the home's stop squeezed by a long name")
    villes = []
    if c.real and c.db is not None:
        bad += clermont(c) + reste_vrai(c)
        villes, b = aire_vraie(c)
        bad += b
    return not bad, f"{len(cas)} cases; real towns {villes}; problems {bad[:3]}"


TACHE_JS = r"""
const { chromium } = require("playwright");
(async () => {
  const [B, cas] = [process.argv[1], JSON.parse(process.argv[2])], b = await chromium.launch(), out = { errs: [], o: [] };
  for (const [prof, voeux, ville, geste] of cas) {
    const c = await b.newContext({ viewport: { width: 375, height: 812 }, isMobile: true, hasTouch: true }), p = await c.newPage(), r = { completer: [], couche: 0 };
    p.on("pageerror", (e) => out.errs.push(String(e)));
    await c.addInitScript(([a, v, d]) => { if (sessionStorage.vu) return; sessionStorage.vu = "1"; localStorage.setItem("profile", JSON.stringify(a)); localStorage.setItem("voeux", JSON.stringify(v)); if (d) localStorage.setItem("villeDepart", JSON.stringify(d)); }, [prof, voeux, ville || null]);
    const garde = () => (ville || prof.academie ? p.waitForFunction(() => localStorage.getItem("aireSolides"), null, { timeout: 90000 }).then(() => p.waitForTimeout(400)) : p.waitForTimeout(2500));      // no place: nothing is ever counted
    p.on("request", (q) => { const u = q.url().replace(B, ""); if (u.startsWith("/api/voeux/completer")) r.completer.push(u); if (u.startsWith("/api/carte/couche")) r.couche++; });
    await p.goto(B + "/#/guide"); await garde(); r.guide = await p.evaluate(() => { const x = document.querySelectorAll(".guide-step")[3]; return x.querySelector("h2").textContent + "|" + x.querySelector(".badge").textContent; });
    r.suite = await p.evaluate(() => document.querySelector(".guide-progress").parentElement.innerText); r.ou = await p.evaluate(() => [...document.querySelectorAll(".guide-step")[3].querySelectorAll("a")].map((x) => x.getAttribute("href"))); r.bandeau = await p.evaluate(() => !!document.querySelector(".pb-alert")); r.guideCouche = r.couche;
    r.mem = await p.evaluate(() => localStorage.getItem("aireSolides")); await p.evaluate(() => localStorage.removeItem("aireSolides")); r.completer = [];
    // the count is held until the keyboard is where it must be found again
    let lache; const attend = new Promise((f) => { lache = f; }); await p.route("**/api/voeux/completer?*", async (x) => { await attend; await x.continue(); });
    await p.goto(B + "/#/calendrier"); await p.reload(); await p.goto(B + "/#/voeux"); await p.locator(".vx-pourquoi summary").first().waitFor();
    await p.locator(".vx-pourquoi summary").first().focus(); await p.keyboard.press("Enter"); if (geste) await p.locator(".vx-agir > *").focus();
    lache(); await garde(); await p.locator("#vx-completer h2").waitFor({ timeout: 60000 }); await p.waitForTimeout(600);
    r.voeux = await p.evaluate(() => ({ alerte: !!document.querySelector(".vx-alert"), garde: !!document.querySelector(".vx-garde"), bandeau: !!document.querySelector(".pb-alert"), pli: !!document.querySelector(".vx-pourquoi[open]"),
      focus: document.activeElement.closest(".vx-agir") ? "geste" : document.activeElement.closest(".vx-pourquoi") ? "pli" : "", mots: (document.querySelector(".vx-al > p, .vx-garde > p") || {}).textContent, dit: (document.querySelector("#sr-status") || {}).textContent, reste: (document.querySelector("#cp-reste") || {}).textContent || "", compte: (document.querySelector("#cp-compte") || {}).textContent || "", plis: (document.querySelector(".vx-pourquoi") || {}).textContent || "", agir: (document.querySelector(".vx-agir") || {}).textContent || "", haut: (document.querySelector(".vx-agir > *") || { getBoundingClientRect: () => ({ height: 44 }) }).getBoundingClientRect().height, large: document.scrollingElement.scrollWidth }));
    await p.goto(B + "/#/"); await p.locator(".trajet li").nth(3).waitFor(); await p.waitForTimeout(1200); r.accueil = await p.locator(".trajet li").nth(3).innerText(); r.carre = await p.evaluate(() => [...document.querySelectorAll(".tj-dot")].map((x) => Math.round(x.getBoundingClientRect().width)));
    r.lus = r.completer.length;
    // a vœu more, never looked at: the home and the strip say the same as before it
    await p.evaluate(() => localStorage.setItem("voeux", JSON.stringify([...JSON.parse(localStorage.getItem("voeux")), "3162"]))); await p.reload(); await p.locator(".trajet li").nth(3).waitFor(); await p.waitForTimeout(1500);
    r.ajout = [await p.locator(".trajet li").nth(3).innerText(), await p.evaluate(() => !!document.querySelector(".pb-alert"))];
    await p.evaluate((v) => localStorage.setItem("voeux", JSON.stringify(v)), voeux); await p.goto(B + "/#/voeux"); await p.reload(); await p.locator("#vx-completer h2").waitFor({ timeout: 60000 }); await p.waitForTimeout(600);
    const sol = p.locator("[data-vx-solides]"); if (await sol.count()) { r.solides = [await sol.innerText()]; await sol.click();
      await p.waitForFunction(() => location.hash === "#/carte" && document.querySelectorAll(".carte-rc").length, null, { timeout: 90000 }); await p.waitForTimeout(800); r.solides.push(await p.locator("#carte-count").innerText(), await p.locator(".carte-rc").count()); }
    out.o.push(r); await c.close();
  }
  console.log(JSON.stringify(out)); await b.close();
})().catch((e) => { console.error(e); process.exit(1); });
"""


@check("AV10 browser: the same task on the guide, in Mes vœux, on the strip and the home, to do then done; the alert stays where a solid one can be had")
def av10(c: Ctx):
    if not c.browser or not shutil.which("node") or c.db is None:
        return True, "skipped (run with --browser, node and the warehouse)"
    bp = {"serie": "bp", "voie": COMMERCE, "mention": "sansmention", "academie": "Limoges", "statut": "terminale"}
    bg = {"serie": "bg", "spe1": "MATHS", "spe2": "PC", "mention": "tb", "academie": "Rennes", "statut": "terminale"}

    def listes(profil: str, acad: str, combien: int) -> tuple[list, list | None]:
        """Sécurités to confirm of the académie: `combien` with no solid suggestion near, then a list with one (the server's own answer)."""
        q = f"{PROFILS[profil][0].replace('mention_bac=', 'mention=')}&academie={acad}"
        z = c.get(f"/api/carte/zones?diplome=*&{PROFILS[profil][0]}")
        doute = set(z["incertaines"]) | set(z["petites"])
        ids = sorted((k for k, v in z["zones"].items() if v == "securite" and k in doute), key=int)
        pres = lambda xs: any(not f["loin"] for g in c.get(f"/api/voeux/completer?ids={','.join(xs)}&{q}&paid=0")["filieres"] for f in g["formations"])      # noqa: E731
        seuls, avec = [], None
        for i in range(0, len(ids), 10):
            for v in c.get(f"/api/voeux?ids={','.join(ids[i:i + 10])}&{q}")["voeux"]:
                if v["academie"] != acad or v["zone"] != "securite":
                    continue
                k = str(v["cod_aff_form"])
                if not pres([*seuls, k]):
                    seuls += [k] if k not in z["petites"] else []      # fewer than five pupils of the bac: it would not count
                else:
                    avec = avec or [*seuls[:2], k]
                if len(seuls) >= combien and avec:
                    return seuls[:combien], avec
        return seuls[:combien], avec
    sans, avec = listes("bp commerce", "Limoges", 3)
    malo, _ = listes("bg fort", "Rennes", 2)
    stmg = {"serie": "bt", "voie": "stmg_merc", "mention": "sansmention", "academie": "Guyane", "statut": "terminale"}
    guyane, _ = listes("bt STMG", "Guyane", 2)
    ratt = {"serie": "bg", "spe1": "SES", "spe2": "HGGSP", "mention": "rattrapage", "academie": "", "statut": "terminale"}
    limoges = {"nom": "Limoges", "dep": "87", "lat": 45.83, "lon": 1.26}
    bprat, sesh = {**bp, "mention": "rattrapage", "academie": "Lyon"}, {**ratt, "mention": "sansmention", "academie": "Clermont-Ferrand"}
    ACAD, DEUX, PARLER = "Indiquer mon académie", "deux vœux de sécurité à confirmer", "Parler de ma liste à mon professeur principal"
    # profile, list, town, focus on the action -> the state (None: the usual alert stays), the step's words, its status, the action
    cas = [([bp, sans[:1], None, True], "deux", DEUX, "À faire", "Voir des vœux plus sûrs"), ([bp, sans, None, False], "faite", DEUX, "Fait", "Voir le vœu solide de mon académie"), ([bp, avec, None, True], None, "solide", "À faire", "Voir des vœux plus sûrs"),
           ([bg, malo, {"nom": "Saint-Malo", "dep": "35", "lat": 48.649, "lon": -2.026}, True], None, "solide", "À faire", "Voir des vœux plus sûrs"),
           ([{**stmg, "mention": "rattrapage", "academie": "Lille"}, ["6882", "6885"], None, True], "rien", PARLER, "Hors du site", "Trouver à qui en parler"), ([stmg, guyane, None, False], "faite", DEUX, "Fait", "vœux solides de mon académie"),
           ([ratt, ["3162", "3167"], limoges, True], "academie", ACAD, "À faire", ACAD),
           # the second review: two licences whose fiche limits the other secteurs; two BTS of one vœu multiple; solid ones all at a distance; no place at all
           ([sesh, ["6359", "39492"], None, True], "deux", DEUX, "À faire", "Voir des vœux plus sûrs"), ([{**bp, "academie": "Clermont-Ferrand"}, ["7615", "5402"], None, True], "deux", DEUX, "À faire", "Voir des vœux plus sûrs"),
           ([bprat, ["3162", "3167"], None, False], "solide", "solide", "À faire", "Voir les 4 vœux solides de mon académie"), ([ratt, ["3162", "3167"], None, True], "lieu", ACAD, "À faire", ACAD)]
    lisse = lambda t: re.sub(r"\s+", " ", t or "").strip()      # noqa: E731  (the page keeps some spaces unbreakable)
    DIT = {7: ("2 de vos vœux de sécurité ne comptent pas ici : leurs fiches limitent", ""), 8: ("Vos formations de sécurité comptent pour un seul vœu", "il n'y a aucune sécurité solide"), 9: ("entièrement à distance), hors", "entièrement à distance), toutes"), 10: ("Indiquez d'abord votre académie", "en cherche déjà")}
    r = servi(c, TACHE_JS, [x[0] for x in cas])
    if isinstance(r, str):
        return False, r
    bad = [("errors", r["errs"][:2])] if r["errs"] else []
    for i, (((prof, ids, ville, geste), etat, pas, mot, agir), x) in enumerate(zip(cas, r["o"])):
        v, faite, ouvre = x["voeux"], etat == "faite", etat in ("faite", "solide")
        if any(a not in b for a, b in zip(DIT.get(i, ()), (v["mots"].replace("\xa0", " "), v["plis"].replace("\xa0", " ")))):
            bad.append((ids, "what the box says", v["mots"], v["plis"][:300]))
        # the new box is read out, in its own words; the usual one that did not move is not
        if ("professeur principal" in (v["dit"] or "")) != (etat not in (None, "lieu")) or (etat not in (None, "lieu") and lisse(v["dit"]) != lisse(v["mots"])):
            bad.append((ids, "read out", v["dit"], v["mots"]))
        # beside the button: the number it shows, the number that counts, while the box asks for two
        n = re.search(r"(\d+) à confirmer", lisse(v["compte"]))
        vu = re.match(r"Pour les deux à garder, (\d+) des (\d+) à confirmer comptent? : ", lisse(v["reste"]))
        if bool(v["reste"]) != (etat == "deux") or (v["reste"] and (not vu or vu[2] != n[1] or not int(vu[1]) < int(vu[2]))):
            bad.append((ids, "beside the button", v["compte"], v["reste"]))
        # the académie first: the step, « Continuer » and the home all send to the profile
        if (pas == ACAD) != (f"Continuer : {ACAD}" in x["suite"].replace("\xa0", " ")) or (pas == ACAD) != ("#/profil" in x["ou"]):
            bad.append((ids, "the first thing to do", x["suite"], x["ou"]))
        if not x["guide"].endswith("|" + mot) or pas not in x["guide"] or not x["accueil"].endswith(mot) or pas.split(" de ")[0] not in x["accueil"] or x["bandeau"] == faite:
            bad.append((ids, mot, x["guide"], x["accueil"]))
        if v["alerte"] == faite or v["garde"] != faite or v["bandeau"] == faite or not v["pli"] or v["large"] > 375 or v["focus"] != ("geste" if geste else "pli") or agir not in lisse(v["agir"]) or v["haut"] < 44:
            bad.append((ids, mot, v))
        if etat is None and ("nous n'en trouvons" in v["mots"] or "Ajoutez au moins une formation plus sûre" not in lisse(v["mots"])):
            bad.append((ids, "the usual alert", v["mots"]))
        if set(x["carre"]) != {30}:
            bad.append((ids, "the home's stops", x["carre"]))
        # a vœu just added: what was done stays done
        if faite and (not x["ajout"][0].endswith(mot) or x["ajout"][1]):
            bad.append((ids, "undone by a vœu added", x["ajout"]))
        # the button of the solid ones opens that very number
        if ("solides" in x) != ouvre or (ouvre and (re.sub(r"\D", "", x["solides"][0].split("(")[0]) or "1") != re.match(r"\d+", x["solides"][1])[0]):
            bad.append((ids, "the solid ones", x.get("solides")))
        if etat == "lieu":
            if x["mem"] is not None or x["lus"] != 1 or x["guideCouche"]:
                bad.append((ids, "counted without a place", x["mem"], x["lus"], x["guideCouche"]))
            continue
        m = json.loads(x["mem"])
        if set(m) != {"k", "n", "a", "d", "e", "c", "o", "f", "j", "l"} and not (m["n"] == -1 and set(m) == {"k", "n", "j", "l"}) or not isinstance(m["k"], int) or not set(m["l"]) <= set(ids):
            bad.append(("kept", x["mem"]))
        # one request for the card and the count; the 600 KB are not read where a solid one is near
        if x["lus"] != 1 or (x["guideCouche"] > 0) != (ids != avec):
            bad.append((ids, "requests", x["lus"], x["guideCouche"]))
    cas = [x[0] for x in cas]
    return not bad, f"{[(','.join(k[1]), x['guide']) for k, x in zip(cas, r['o'])]}; problems {bad[:3]}"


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
    ("AV4", "the paid ones mixed in", "js", 'const k = f.statut === "prive" && !payant ? "prive" : sorte;', "const k = sorte;"),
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
    ("AV9", "one is enough", "js", "AIRE_GARDE = 2", "AIRE_GARDE = 1"),
    ("AV9", "five still « almost none »", "js", "n >= AIRE_PEU", "n > AIRE_PEU"),
    ("AV9", "another profile's count", "js", "Array.isArray(x.l) && x.k === aireCle(prof)", "Array.isArray(x.l)"),
    ("AV9", "done with a solid one said missing", "js", "if (!L || L.securite_sure || isReo(prof)", "if (!L || isReo(prof)"),
    ("AV9", "a formation off the map kept", "js", "(vx || []).filter((v) => v && !v.absente_carte)", "(vx || []).filter((v) => v)"),
    ("AV9", "every very open one a net", "js", 'v.zone === "ouvert" && nets.has(String(v.cod_aff_form))', 'v.zone === "ouvert"'),
    ("AV9", "the series never said", "js", ' || (prof.serie !== "bg" && !prof.voie)) return null;', ") return null;"),
    ("AV9", "kept and called solid", "js", "de sécurité à confirmer` : \"\", T.ouv", "de sécurité solide à confirmer` : \"\", T.ouv"),
    ("AV9", "the guide never done", "js", 'tache && tache.faite ? "fait" : ', ""),
    ("AV9", "the paid ones counted", "js", 'lues.filter(([f]) => f.statut !== "prive"), dans', "lues, dans"),
    ("AV9", "the 50 km alone", "js", "a && aireLieu(null, a)].filter", "!home && a && aireLieu(null, a)].filter"),
    ("AV9", "the académie alone", "js", 'const lieux = [home && aireLieu(home, ""), ', "const lieux = ["),
    ("AV9", "a town without an académie", "js", "if (!a && home) for (const f of rows)", "if (false) for (const f of rows)"),
    ("AV9", "a solid suggestion near, lifted all the same", "js", "if (await cpSolidePres(qs, prof)) {", "if (false) {"),
    ("AV9", "a far suggestion taken for a near one", "js", "return !d.needed || d.filieres.some((g) => cpSplit(g.formations).proches.length);", "return !d.needed || d.filieres.some((g) => g.formations.length);"),
    ("AV9", "the focus lost with the alert drawn again", "js", "if (la) la.focus({ preventScroll: true });\n    bindVxAgir();", "bindVxAgir();"),
    ("AV9", "the focus taken from the action to the fold", "js", '((agir && neuf.querySelector(".vx-agir > *")) || pli)', "pli"),
    ("AV9", "the fold closed again", "js", "if (ouvert && pli) pli.parentElement.open = true;", ""),
    ("AV9", "a list never looked at", "js", "if (lus.length < aireCodes(vx).length && aireGardes(L, lus, prof.academie).n < AIRE_GARDE) return null;", ""),
    ("AV9", "a vœu just added undoes the step", "js", "if (lus.length < aireCodes(vx).length && aireGardes(L, lus, prof.academie).n < AIRE_GARDE) return null;", "if (lus.length < aireCodes(vx).length) return null;"),
    ("AV9", "two asked for where the area holds one", "js", 'x.c + x.o >= AIRE_GARDE ? "deux"', 'true ? "deux"'),
    ("AV9", "a search promised where France holds none", "js", '!x.f ? "rien" : ', ""),
    ("AV9", "the solid one forgotten", "js", ': x.n ? "solide" : "peu"', ': "peu"'),
    ("AV9", "the académie not asked for", "js", '!prof.academie && (bg || g.inconnus) ? "academie" : ', ""),
    ("AV9", "small numbers lift the alert", "js", '(v.small_cohort ? "petits" : v.plafond', "(v.plafond"),
    ("AV9", "small numbers in the area", "js", "z === k && !ecarte)", "z === k)"),
    ("AV9", "the small numbers unsaid", "js", "T.petits + T.secteur ? tacheAireEcartes(T) : tacheAireMeme(T)", "tacheAireMeme(T)"),
    ("AV9", "« à confirmer » never explained", "js", '" (fiabilité moyenne ou faible)"', '""'),
    ("AV9", "another town keeps the count", "js", "prof.academie, h && [h.lat, h.lon]]", "prof.academie]"),
    ("AV9", "another average keeps the count", "js", "prof.mention, prof.moyenne, prof.academie, h", "prof.mention, prof.academie, h"),
    ("AV9", "a damaged record read", "js", '["n", "a", "d", "e", "c", "o", "f"].every((c) => Number.isInteger(x[c]) && x[c] >= 0) && ', ""),
    ("AV9", "the checklist not drawn again", "js", "if (li && !L.filets) li.innerHTML = T ? vfAireTxt(T) : VF_AUCUNE;", ""),
    ("AV9", "the checklist left on the former task", "js", "if (li && !L.filets) li.innerHTML = T ?", "if (li && T && !L.filets) li.innerHTML = T ?"),
    ("AV9", "the guide's card not refreshed", "js", "bandeauRelu(); guideCardRefresh();\n}", "bandeauRelu();\n}"),
    ("AV9", "the solid ones without a way to them", "js", 'T.acad && (T.faite || T.etat === "solide") ?', "false ?"),
    ("AV9", "the solid ones opened with others", "js", 'if (procheOu && procheOu.solides) F.zones = ["securite"];', ""),
    ("AV9", "a talk outside the site, « à faire » for ever", "js", 'tache && tacheAireHors(tache) ? "hors_site" : ', ""),
    ("AV9", "yesterday's count for ever", "js", "x && x.j === j ? x : null;", "x;"),
    ("AV9", "the fee-charging schools unsaid", "js", "\"tous\")}, hors établissements privés payants.`;", "\"tous\")}.`;"),
    ("AV9", "the very open licence of the académie, always counted", "js", "quand elle sert de filet. « Pourquoi", "quand elle est dans votre académie. « Pourquoi"),
    ("AV9", "the net alone, nothing said of the second", "js", "T && T.etat === \"deux\" ? `${T.petits", "false ? `${T.petits"),
    ("AV9", "the net alone, silent on the vœu that does not count", "js", '${T.petits + T.secteur ? ` ${esc(tacheAireEcartes(T))}` : ""} Gardez-en', " Gardez-en"),
    ("AV9", "the other secteurs' limit counted", "js", 'v.plafond && v.hors_secteur ? "secteur" : ', ""),
    ("AV9", "the other secteurs' limit held against a student of that secteur", "js", 'v.plafond && v.hors_secteur ? "secteur"', 'v.plafond ? "secteur"'),
    ("AV9", "the limit supposed not to hold while the académie is unknown", "js", 'v.plafond && !acad ? "inconnus" : ""', '""'),
    ("AV9", "a student without an académie never asked for it, the fiche's limit in hand", "js", "!prof.academie && (bg || g.inconnus) ?", "!prof.academie && bg ?"),
    ("AV9", "the limit unsaid in the box", "js", "deux: (T) => [T.petits + T.secteur ?", "deux: (T) => [T.petits ?"),
    ("AV9", "the limit unsaid in the fold", "js", 'T.petits + T.secteur && T.faite', 'T.petits && T.faite'),
    ("AV9", "the limit given the reason of the small numbers", "js", "pas ici : ${!T.secteur ? SMALL", "pas ici : ${T.secteur ? SMALL"),
    ("AV9", "the limit forgotten around the student", "js", 'f.plafond && (!prof.academie || ailleurs(f.academie, prof.academie)) ? "secteur"', 'false ? "secteur"'),
    ("AV9", "the limit around supposed not to hold without the académie", "js", '(!prof.academie || ailleurs(f.academie, prof.academie)) ? "secteur"', 'ailleurs(f.academie, prof.academie) ? "secteur"'),
    ("AV9", "two BTS of one vœu multiple counted for two", "js", 'const n = vxCompte(lus), garde = vxCompte(de(""))', 'const n = lus.length, garde = de("").length'),
    ("AV9", "two kept that count for one, unexplained", "js", "meme: lus.length > n", "meme: false"),
    ("AV9", "two kept that count for one, unexplained in the box", "js", 'const tacheAireMeme = (T) => T.etat === "deux" && T.meme &&', 'const tacheAireMeme = (T) => false &&'),
    ("AV9", "the area counted in formations", "js", "z === k && !ecarte).map(([f]) => aireVoeu(f))", "z === k && !ecarte).map(() => ({}))"),
    ("AV9", "an ECG asked for twice in the area", "js", 'f.diplome === "CPGE ECG" ? "" : ', ""),
    ("AV9", "two licences of one name taken for one vœu", "js", "(AIRE_MULTIPLE.test(f.diplome || \"\") ?", "(true ?"),
    ("AV9", "« only one » where the area holds none", "js", "T.aire ? \"qu'un seul\" : \"aucun\"", "T.aire ? \"qu'un seul\" : \"qu'un seul\""),
    ("AV9", "the distance hidden", "js", 'pour vous${aireLoin(T.aire, T.loin, "tous")}', "pour vous"),
    ("AV9", "the distance hidden on the button", "js", 'de mon académie${T.acad === T.aire ? "" : aireLoin(T.acad, T.acadLoin, "tous")}', "de mon académie"),
    ("AV9", "partly at a distance called entirely", "js", 'loin = (l) => l.filter(([f]) => f.distance === "totale").length', 'loin = (l) => l.filter(([f]) => f.distance !== "aucune").length'),
    ("AV9", "one of several at a distance, said of all", "js", "loin >= n ? `${tous} `", "loin ? `${tous} `"),
    ("AV9", "the fee-charging schools in « toute la France »", "js", "o: de(\"ouvert\"), f: publics.length }", "o: de(\"ouvert\"), f: lues.length }"),
    ("AV4", "the fee-charging schools in the count of « Toute la France »", "js", "const tout = { lieu: null, n: n({}) }", "const tout = { lieu: null, n: aireCompte(lues, {}, true) }"),
    ("AV4", "the distance hidden beside the button", "js", 'aireLoin(n.securite, n.loin, "toutes")', '""'),
    ("AV4", "the fee-charging ones at a distance counted too", "js", 'if (k === "securite" && f.distance === "totale") n.loin++;', 'if (sorte === "securite" && f.distance === "totale") n.loin++;'),
    ("AV6", "the distance hidden on the page that opens", "js", 'if (k === "securite" && f.distance === "totale") counts.loin =', 'if (false) counts.loin ='),
    ("AV9", "the guide asks for two before the académie", "js", 'tacheAireProfil(T) ? "Indiquer mon académie pour trouver des vœux plus sûrs" : ', ""),
    ("AV9", "the step sends to the list, not to the profile", "js", '...(tacheAireProfil(tache) ? { href: "#/profil" } : {})', ""),
    ("AV9", "neither a town nor an académie: nothing said", "js", 'if (!prof.academie && !villeDepart()) return {', "if (false) return {"),
    ("AV9", "neither a town nor an académie, but done", "js", 'etat: "lieu", faite: false }', 'etat: "lieu", faite: true }'),
    ("AV9", "neither: the action stays below", "js", 'T.etat === "academie" || T.etat === "lieu" ? CP_ACAD : T.etat === "rien"', 'T.etat === "academie" ? CP_ACAD : T.etat === "rien"'),
    ("AV9", "only one, spoken of as several", "js", "const mien = T.aire > 1 ?", "const mien = T.aire ?"),
    ("AV9", "only one, « moins de 5 »", "js", "il ${T.aire > 1 ? `y a moins", "il ${T.aire ? `y a moins"),
    ("AV9", "the very open licence taken for a success", "js", " Ce repère décrit l'entrée, pas la réussite en première année.", ""),
    ("AV9", "a stop of the home squeezed", "css", ".trajet .tj-dot { flex: none; }", ""),
    # what was only seen in a browser, and what a student reads beside the button (third review, 1 January 2027)
    ("AV9", "the whole area's distance given to the académie", "js", "e: loin(ici)", "e: loin(n)"),
    ("AV9", "the area's distance on the académie's button", "js", "acadLoin: x.e", "acadLoin: x.d"),
    ("AV9", "two schools of social work counted for two vœux", "js", "|Formations (?:d'art et de design|du travail social)$)", "|Formations d'art et de design$)"),
    ("AV9", "two DCG counted for two vœux", "js", "BTS|BUT|DCG|CPGE", "BTS|BUT|CPGE"),
    ("AV9", "the nearest académie unsaid", "js", " ou dans l'académie la plus proche`", "`"),
    ("AV9", "the guide that ends on « Lecture de votre liste »", "js", 'st.securite === "hors_site" ?', "false ?"),
    ("AV9", "the strip's focus lost", "js", "if (i >= 0) { const l = liens();", "if (false) { const l = liens();"),
    ("AV9", "the strip's focus taken from elsewhere", "js", "if (i >= 0) { const l = liens();", "if (true) { const l = liens();"),
    ("AV9", "the guide's focus lost", "js", "if (liens.length) (liens.find(", "if (false) (liens.find("),
    ("AV9", "the guide's focus on the link before", "js", "(liens.find((x) => x.textContent === la[1]) || liens[0])", "liens[0]"),
    ("AV9", "a student abroad asked for an académie", "js", "if (!prof.academie && !villeDepart()) return {", "if (!carteAcadDe(prof) && !villeDepart()) return {"),
    ("AV9", "the home card deaf to the task", "js", "guideBarLecture(raw, ids), guideFlags(), guideBarTache(raw, ids));", "guideBarLecture(raw, ids), guideFlags());"),
    ("AV9", "the home card that finds no task", "js", "return lu ? tacheAire(", "return false ? tacheAire("),
    ("AV9", "counted again where five were found", "js", "lu.n >= AIRE_PEU || ", ""),
    ("AV9", "« à confirmer » called strong in the guide", "js", "Une sécurité à confirmer a une fiabilité moyenne ou faible : elle est moins sûre.", "Une sécurité à confirmer a une fiabilité forte."),
    ("AV9", "« ne compte pas ici » under a box that asked for no two", "js", "T.petits + T.secteur && T.faite ?", 'T.petits + T.secteur && T.etat !== "deux" ?'),
    ("AV9", "« un seul vœu » under a box that asked for no two", "js", 'T.meme && (T.faite || T.etat === "deux") && !tacheAireMeme(T)', "T.meme && !tacheAireMeme(T)"),
    ("AV9", "the distance said twice, in the sentence and on the button", "js", 'T.acad === T.aire ? "" : aireLoin(T.acad', "aireLoin(T.acad"),
    ("AV9", "the new box never read out", "js", "bindVxAgir(); vxBoiteDire(neuf);", "bindVxAgir();"),
    ("AV6", "the box read out at each drawing", "js", "if (t && t !== vxDit) {", "if (t) {"),
    ("AV6", "the sentence beside the button where two are not asked for", "js", 'vxTache && vxTache.etat === "deux" && cpReste', "vxTache && cpReste"),
    ("AV6", "the sentence left when the task is done", "js", "if (!t) { if (p) p.remove(); return; }", "if (!t) return;"),
    ("AV6", "the count that never says what counts", "js", "aireCompte(lues, la, payant)) } } : {}) };\n      cpResteDire();", "aireCompte(lues, la, payant)) } } : {}) };"),
    ("AV6", "the places around, silent on what counts", "js", "if (offres.length) { cpReste =", "if (false) { cpReste ="),
    ("AV9", "the task come after the count: the sentence missing", "js", "cpResteDire(); bandeauRelu();", "bandeauRelu();"),
    ("AV4", "few pupils of the bac, unsaid beside the button", "js", "R.petits ? `", "false ? `"),
    ("AV4", "another secteur, unsaid beside the button", "js", "R.secteur ? `limite", "false ? `limite"),
    ("AV4", "the same vœu, unsaid beside the button", "js", "R.meme ? `double", "false ? `double"),
    ("AV4", "what counts, in formations", "js", "compte = (l) => vxCompte(l.map(([f]) => aireVoeu(f))), n = compte(bons);", "compte = (l) => l.length, n = compte(bons);"),
    ("AV4", "the fee-charging ones in what counts", "js", 'lues.filter(([f]) => (payant || f.statut !== "prive") && lieux', "lues.filter(([f]) => lieux"),
    ("AV9", "the net's box that keeps no task: the sentence beside the button gone", "js", 'vxTache = T;\n  return `<div class="info vx-filet">', 'return `<div class="info vx-filet">'),
    ("AV9", "the alert that keeps no task", "js", "vxTache = T;\n  if (T) {", "if (T) {"),
    ("AV4", "the dead end: nothing near counts, and no word of the académie", "js", "(R.plusieurs || R.n + R.o < AIRE_GARDE)", "R.plusieurs"),
    ("AV4", "the académie named where two count near", "js", "(R.plusieurs || R.n + R.o < AIRE_GARDE)", "true"),
    ("AV4", "the very open ones near forgotten", "js", "(R.plusieurs || R.n + R.o < AIRE_GARDE)", "(R.plusieurs || R.n < AIRE_GARDE)"),
    ("AV4", "an académie that holds none named", "js", "R.ici && R.ici.n + R.ici.o && (", "R.ici && ("),
    ("AV4", "the académie's count without the ones that do not count", "js", "m > n ? `des ${fmt(m)} sécurités`", "false ? `des ${fmt(m)} sécurités`"),
    ("AV4", "the académie's own reasons unsaid", "js", 'dans ${ou}.${m > n ?', 'dans ${ou}.${false ?'),
    ("AV4", "« Mais 2 accès très ouverts » unsaid", "js", ": R.n < AIRE_GARDE && R.o ? ` ${R.n", ": false ? ` ${R.n"),
    ("AV4", "« Mais » when one to confirm counts already", "js", '${R.n ? "" : "Mais "}', "Mais "),
    ("AV4", "« aussi » when none to confirm counts", "js", '${R.n ? " aussi" : ""}.', " aussi."),
    ("AV4", "a reason of elsewhere given to the student's own académie", "js", "const S = I || R, un", "const S = R, un"),
    ("AV4", "a reason found only elsewhere unsaid", "js", ", e ? `${hors}", ", false ? `${hors}"),
    ("AV4", "« Toutes ne comptent pas », read as none", "js", '"L\'une d\'elles" : "Certaines"}', '"L\'une d\'elles" : "Toutes"}'),
    ("AV4", "the very open ones that cannot count, counted", "js", 'sorte === "ouvert" && !ecarte', 'sorte === "ouvert"'),
    ("AV4", "the nearest académie called the student's own", "js", "proche: !acad, ou:", "proche: false, ou:"),
    ("AV4", "no académie beside the town", "js", 'const a = home ? aireAcad(rows, home, acad) : ""', 'const a = ""'),
    ("AV4", "the académie's button without the fee-charging box", "js", "ou: { lieu: la.lieu, payant,", "ou: { lieu: la.lieu, payant: false,"),
    ("AV4", "the own académie unknown among the places", "js", "offres[0].lieu.v === acad ?", "false ?"),
    ("AV6", "the académie said, no way to open it", "js", "  z.append(a);\n", ""),
    ("AV6", "two buttons for the académie", "js", "if (!ou || a) return;", "if (!ou) return;"),
    ("AV6", "the académie's button left behind", "js", "if (!ou && a) a.remove();", ""),
    ("AV6", "the académie's button that opens nothing", "js", "a.firstElementChild.onclick = () => ouvreProche(ou.lieu, ou.payant);", ""),
    ("AV6", "a hostile name on the académie's button", "js", "${esc(ou.nom)}", "${ou.nom}"),
    ("AV6", "the sentence not read with the button", "js", 't ? "cp-compte cp-reste" : "cp-compte"', '"cp-compte"'),
    ("AV6", "the button tied to a sentence that is gone", "js", 't ? "cp-compte cp-reste" : "cp-compte"', '"cp-compte cp-reste"'),
    ("AV4", "the limit given as few pupils", "js", 'ailleurs(f.academie, prof.academie)) ? "secteur" : "");', 'ailleurs(f.academie, prof.academie)) ? "petits" : "");'),
    ("AV4", "said when the two counts agree", "js", 'if (x < 1) return "";', 'if (!R) return "";'),
    ("AV9", "left on a shared computer", "js", '"allPositions", "aireSolides"];', '"allPositions"];'),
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
    propre = [k for k in ("AV1", "AV2", "AV3", "AV4", "AV5", "AV6", "AV9") if not par[k](Ctx())[0]]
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
