"""Red team of audit 8's tenth pass (owner, 2026-12-18: « Lancer L et X avec tes recommandations »: lot L quality, lot X speed).

    python scripts/redteam_audit8j.py [--checks AJ1,AJ8]

  AJ1 a published zero: « aucune proposition » with the campaigns counted beside « rare » (« 0 sur 4 », « au moins une
      proposition lors de x des n », nothing for one campaign); the zone tile and « Pourquoi » say the published zero instead
      of « moins de 10 élèves »; Plan B's view carries the published zero to the formation page; journey counts the campaigns
  AJ2 bac techno / pro: a sécurité read on the student's own row that held the previous campaign says so beside the rate
      (never « stabilité non mesurée » beside « fiabilité : forte ») and in « Pourquoi »; a bac général keeps « non mesurée »
  AJ3 one admits' figure and the list: a wide published range is said once, in « Pourquoi »; the mention-or-less share says
      « fourchette large » from 20 points; the shared list prints a Nom / Classe line and its legend in the third person;
      « Compléter ma liste » shows each formation once (nearest distance, reliability on the badge)
  AJ4 adults: the comparison share and the estimate are folded on every row (the published share stays open); « Je me
      réoriente » counts the apprenticeship offers attached to no formation in the student's académie and links to the search
  AJ5 IFSI and the teacher: the Céreq card says why it does not compare with « Emploi stable »; a bac row names its two
      figures and its two counts (lycéens de terminale, candidats toutes phases)
  AJ6 small items: multi-day open days never print a backward range; the privacy page names the referring site; the kit says
      the average is never sent and its student sheet starts with the shared computer; no internal status on the source
      register; no « prévision » in the summary once it is over; an old campaign link opens the latest; no early Plan B for an
      impossible code; the past events' contrast; the example profile read in « ces » words; « sécurité large » as margin;
      the trust page's tense follows the date
  AJ7 speed: one lock per cache (two caches build at once), « Où je me situe » asks its answers together, the light zones
      start beside the map layer
  AJ8 mutation test: every seeded bug is caught by the check it targets
"""
from __future__ import annotations

import argparse
import re
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import json  # noqa: E402

import nodefile  # noqa: E402  (lot 1, PR 9: Node programs through a file)
from redteam_audit8g import top  # noqa: E402  (the same extraction)


def node(js: str, names, expr: str, pre: str = ""):
    """The page's own definitions (names) run in Node after `pre` (the values the page gets at run time)."""
    prog = pre + "\n" + "\n".join(top(js, n) for n in names) + "\nprocess.stdout.write(JSON.stringify(" + expr + "));"
    r = nodefile.run(["node", "-e", prog], capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise RuntimeError(r.stderr[-600:])
    return json.loads(r.stdout)

CHECKS = []
PKG = ROOT / "suptracker"
STATIC = PKG / "static"


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self, **over):
        self.js = over.get("js", (STATIC / "app.js").read_text())
        self.css = over.get("css", (STATIC / "style.css").read_text())
        self.journey = over.get("journey", (PKG / "journey.py").read_text())
        self.planb = over.get("planb", (PKG / "planb.py").read_text())
        self.reo = over.get("reo", (PKG / "reorientation.py").read_text())
        self.legal = over.get("legal", (PKG / "legal.py").read_text())
        self.chiffres = over.get("chiffres", (PKG / "chiffres.py").read_text())
        self.carte = over.get("carte", (PKG / "carte.py").read_text())

    def module(self, name: str, src: str):
        import importlib
        import types
        real = importlib.import_module(f"suptracker.{name}")
        if src == (PKG / f"{name}.py").read_text():
            return real
        m = types.ModuleType(f"suptracker._mut_{name}")
        m.__package__ = "suptracker"
        m.__file__ = str(PKG / f"{name}.py")
        sys.modules[m.__name__] = m
        try:
            exec(compile(src, f"<mutant {name}>", "exec"), m.__dict__)  # noqa: S102 - our own source, one edit seeded
        finally:
            sys.modules.pop(m.__name__, None)
        return m


def body(js: str, name: str) -> str:
    m = re.search(rf"^(?:async )?function {re.escape(name)}\(", js, re.M)
    return js[m.start(): js.find("\n}\n", m.start()) + 2] if m else ""


def code(text: str) -> str:
    """The text without its comment lines (a rule quoted in a comment is not the rule)."""
    return "\n".join(x for x in text.splitlines() if not x.strip().startswith(("//", "#")))


# ------------------------------------------------------------------ AJ1
@check("AJ1 published zero: campaigns counted beside « rare », said instead of « moins de 10 », carried by Plan B")
def aj1(c: Ctx):
    bad = []
    o = node(c.js, ["esc", "fmt", "isNum", "ZERO_RARE", "SMALL_COHORT", "SMALL_COHORT_TXT", "zeroCampsTxt", "zeroPublieTxt", "smallCohortTxt"], """{
      four: zeroPublieTxt(63, 2025, { campagnes: 4, sans: 4 }), some: zeroPublieTxt(63, 2025, { campagnes: 4, sans: 1 }),
      one: zeroPublieTxt(63, 2025, { campagnes: 1, sans: 1 }), none: zeroPublieTxt(63, 2025),
      small: smallCohortTxt({ zero_publie: { candidats: 63, session: 2025, campagnes: 4, sans: 4 } }),
      plain: smallCohortTxt({ small_cohort: true }) }""")
    if "0 sur 4" not in o["four"] or "rare" not in o["four"] or "63" not in o["four"]:
        bad.append(("every campaign at zero", o["four"]))
    if "3 des 4 campagnes" not in o["some"] or "0 sur" in o["some"]:
        bad.append(("some campaigns with a proposal", o["some"]))
    if "campagne" in o["one"] or "campagne" in o["none"]:
        bad.append(("one campaign counted", o["one"], o["none"]))
    if "aucune proposition" not in o["small"] or "0 sur 4" not in o["small"] or "moins de" in o["small"]:
        bad.append(("tile says « moins de 10 » for a published zero", o["small"]))
    if "moins de" not in o["plain"]:
        bad.append(("a small cohort without zero lost its text", o["plain"]))
    js = code(c.js)
    if "${smallCohortTxt(target)} : lecture moins solide" not in js:
        bad.append("the zone tile does not say the published zero")
    if "x.zero ? smallCohortTxt({ zero_publie: x.zero })" not in js:
        bad.append("« Pourquoi » does not say the published zero")
    if js.count(".zero_publie)") < 2 or "zeroPublieTxt(f.zero_publie.candidats, f.zero_publie.session, f.zero_publie)" not in js:
        bad.append("the pages do not pass the campaigns to the zero text")
    if '"zero_publie", "plafond", "hors_secteur")' not in code(c.planb):
        bad.append("Plan B's view drops the published zero (the formation page then calls it an estimate)")
    j = code(c.journey)
    if '"campagnes": int(x["s_camps"] or 0), "sans": int(x["s_zero_camps"] or 0)' not in j \
            or "fy.prop_tot_{serie} = 0 THEN 1 END)\"} AS s_zero_camps" not in j:
        bad.append("journey does not count the published campaigns of the zero")
    return not bad, bad or "0 sur 4, x des n, the tile and « Pourquoi », Plan B, journey"


# ------------------------------------------------------------------ AJ2
@check("AJ2 bac techno / pro: the previous campaign said beside a solid sécurité, « non mesurée » otherwise")
def aj2(c: Ctx):
    bad = []
    o = node(c.js, ["fmt", "isNum", "FIAB_ZONES", "presSeuil", "sautDe", "fiabiliteOf", "TENUE_FAM", "TENUE_TAUX", "tenueOf", "routeSolide", "zoneStabTxt"], """[
      zoneStabTxt({ serie: "bt", zone: "securite", lec: { une: false } }),
      zoneStabTxt({ serie: "bp", zone: "securite", lec: { une: false }, uncertain: true }),
      zoneStabTxt({ serie: "bg", zone: "securite", lec: { une: false } }),
      zoneStabTxt({ serie: "bt", zone: "cible", lec: { une: false } }),
      zoneStabTxt({ serie: "bt", zone: "securite", lec: { une: false }, small_cohort: true })]""",
             pre="const ZONE_RULES = { securite_access: 70 };")
    if "campagne précédente" not in o[0] or "70 %" not in o[0]:
        bad.append(("solid techno sécurité", o[0]))
    for i, why in ((1, "uncertain"), (2, "bac général"), (3, "not a sécurité"), (4, "small cohort")):
        if o[i] != "stabilité non mesurée":
            bad.append((why, o[i]))
    js = code(c.js)
    if "const stab = zonePublie(s) ? zoneStabTxt(f, dit) : \"\";" not in js or "${stab && ` · ${stab}`}</div>" not in js:
        bad.append("the zone line does not read zoneStabTxt")
    if 'prevOk: (f.serie === "bt" || f.serie === "bp") && c.zone === "securite" && !unc && L.une === false' not in js \
            or "if (x.prevOk) more.push(`Tenue sur deux campagnes" not in js:
        bad.append("« Pourquoi » does not say the previous-campaign check")
    return not bad, bad or "techno / pro solid sécurité says its two campaigns; others unchanged"


# ------------------------------------------------------------------ AJ3
@check("AJ3 one admits' figure, the shared list, Compléter once per formation")
def aj3(c: Ctx):
    bad = []
    js = code(c.js)
    if "const SHARE_WIDE = 0.2;" not in js or 'title=\\"La mention seule ne permet pas de dire mieux.\\">(fourchette large)</span>' not in js:   # short: the bac techno sheet stays on one A4 page (UP6)
        bad.append("a wide mention-or-less range is not said")
    if "posWide(posW) ? ` Pour votre bac, les chiffres calculés disent seulement" not in js:
        bad.append("« Pourquoi » does not say the wide published range")
    if "Nom : ______________________ &nbsp; Classe : __________" not in js or "tiers(zoneLegend())" not in js:
        bad.append("the shared list lacks the Nom / Classe line or its legend is not in the third person")
    o = node(c.js, ["cpDedup"], """cpDedup([
      { filiere: "Economie", formations: [{ cod_aff_form: "1", km: 250, loin: true }, { cod_aff_form: "2", km: 30 }, { cod_aff_form: "4", km: 300, loin: true }] },
      { filiere: "Economie et gestion", formations: [{ cod_aff_form: "1", km: 68, loin: false }, { cod_aff_form: "3", km: 10 }, { cod_aff_form: "4", km: 200, loin: true }] }])""")
    codes = [f["cod_aff_form"] for g in o for f in g["formations"]]
    one = next((f for g in o for f in g["formations"] if f["cod_aff_form"] == "1"), None)
    four = next((f for g in o for f in g["formations"] if f["cod_aff_form"] == "4"), None)
    # Codex (PR 250): the merged suggestion is near when any of its filières is near, far only when all are
    if not one or one.get("loin") is not False or not four or four.get("loin") is not True or four.get("km") != 200:
        bad.append(("Compléter keeps a far flag beside the nearest distance", one, four))
    if sorted(codes) != ["1", "2", "3", "4"] or not one or one.get("km") != 68:
        bad.append(("Compléter shows a formation twice or not at its nearest distance", o))
    if 'fiabiliteOf({ ...f, zone: f.zone || "securite" })' not in js:
        bad.append("Compléter's badge has no reliability")
    return not bad, bad or "wide ranges said, shared list, Compléter once"


# ------------------------------------------------------------------ AJ4
@check("AJ4 adults: comparison folded on every row; standalone apprenticeship offers counted and linked")
def aj4(c: Ctx):
    bad = []
    names = ["esc", "fmt", "pct1", "ESTIM_DEF", "estimTag", "reoWhy", "reoShare", "REO_FAR", "reoFar", "REO_FAR_TXT", "reoParts"]
    o = node(c.js, names, """[
      reoParts({ candidats: 860, propositions: 478, acces_estime: 74.5, taux_proposition_tous: 58.2, min_candidats: 20 }),
      reoParts({ candidats: 100, propositions: 20, acces_estime: 64.5, taux_proposition_tous: 40, min_candidats: 20 })]""",
             pre="const REO_NO_ZONE = ''; const REO_METHOD = '';")
    for p in o:
        src = p["src"]
        cut = src.find('<details class="reo-cmp')
        if cut < 0 or "à comparer" in src[:cut] or "accès estimé" in src[:cut] or "publié :" not in src[:cut]:
            bad.append(("comparison or estimate open, or the published share folded", src[:300]))
        if "à comparer" not in src[cut:] or "estim" not in src[cut:]:
            bad.append(("fold empty", src[cut:cut + 200]))
    if o[0]["v"] != "55,6 %" and o[0]["v"].replace("\u00a0", " ") != "55,6 %":
        bad.append(("the published share is not the row's figure", o[0]["v"]))
    o2 = node(c.js, ["esc", "fmt", "acadDe", "reoAppSeules"], """[
      reoAppSeules({ app_seules: { Toulouse: 37, Lyon: 4 } }, { label: "BTS - BTSA - BTSM" }, "Management Commercial Opérationnel", "Toulouse"),
      reoAppSeules({ app_seules: { Lyon: 4 } }, { label: "BTS - BTSA - BTSM" }, "", "Toulouse"),
      reoAppSeules({ app_seules: { Toulouse: 37, Lyon: 4 } }, { label: "BTS - BTSA - BTSM" }, "", ""),
      reoAppSeules({}, { label: "BTS" }, "", "")]""", pre="const acadLabel = (a) => a;")
    from urllib.parse import parse_qs, unquote
    m = re.search(r'href="#/recherche/([^"]+)"', o2[0])
    qs = parse_qs(unquote(m.group(1))) if m else {}
    if not o2[0].startswith('<p class="small reo-app-seules">37 autres offres') or "Toulouse" not in o2[0] or "sans chiffres" not in o2[0] \
            or qs.get("f_app") != ["oui"] or qs.get("f_acad") != ["Toulouse"] or qs.get("d") != ["BTS - BTSA - BTSM"] \
            or qs.get("m") != ["BTS - BTSA - BTSM::Management Commercial Opérationnel"]:
        bad.append(("home académie line or its link", o2[0][:300], qs))
    if o2[1] != "" or "41 autres" not in o2[2] or "en France" not in o2[2] or o2[3] != "":
        bad.append(("other académie / no académie / none", o2[1:]))
    if "${reoAppSeules(d, D, mention, home)}" not in code(c.js):
        bad.append("the reorientation page does not print the line")
    r = code(c.reo)
    if 'if f.get("stats") is False and f.get("apprentissage") and f.get("academie"):' not in r or '"app_seules": seules' not in r:
        bad.append("the server does not count the standalone offers per académie")
    return not bad, bad or "fold on every row, counted line with its search link"


# ------------------------------------------------------------------ AJ5
@check("AJ5 IFSI and the teacher: Céreq vs « Emploi stable », a bac row's two figures and counts named")
def aj5(c: Ctx):
    bad = []
    o = node(c.js, ["esc", "CQ_VS_WHO", "cqVsObs"], "[cqVsObs({ stable: true, h: 18 }), cqVsObs({ stable: false }), cqVsObs(null)]",
             pre="function obsWhen() { return '18 mois après la sortie'; }")
    if "ne se compare pas" not in o[0] or "CDI" not in o[0] or "6 ans après" not in o[0] or "18 mois" not in o[0] or o[1] or o[2]:
        bad.append(("Céreq comparison sentence", o))
    js = code(c.js)
    if "${cereqCard(d.cereq, ownInsertion(d), d.observee && d.observee.emploi)}" not in js:
        bad.append("the formation page does not pass the employment figure to the Céreq card")
    if '${acc[s].n > 1 ? "lycéens" : "lycéen"} de terminale' not in js or '"Candidats, toutes phases"' not in js:
        bad.append("a bac row's two counts are not named")
    if 'class="small acc-two">Les deux chiffres sont justes, mais ne comptent pas les mêmes candidats.' not in js:
        bad.append("a bac row's two figures are not explained")
    return not bad, bad or "Céreq sentence, counts and figures named"


# ------------------------------------------------------------------ AJ6
@check("AJ6 small items: hours, privacy, kit, register, summary, old link, Plan B code, contrast, example, large, tense")
def aj6(c: Ctx):
    bad = []
    o = node(c.js, ["esc", "jpoHeures"], """[
      jpoHeures({ date: "2027-02-12", fin: "2027-02-13", heures: "14h00 à 12h00" }),
      jpoHeures({ date: "2027-02-12", fin: "2027-02-13", heures: "9h00 à 17h00", remarque: "le vendredi de 14h à 16h30" }),
      jpoHeures({ date: "2027-02-12", fin: "2027-02-13", heures: "9h00 à 17h00" }),
      jpoHeures({ date: "2027-02-12", heures: "9h00 à 12h00" }), jpoHeures({ date: "2027-02-12" })]""")
    if o != ["", "", ", de 9h00 à 17h00", ", de 9h00 à 12h00", ""]:
        bad.append(("open-day hours", o))
    js = code(c.js)
    if js.count("${jpoHeures(") != 3 or ", de ${esc(e.heures)}` : \"\"}" in js:
        bad.append("an open-day line prints the raw hours")
    if "le site note aussi d'où vous arrivez" not in c.legal:
        bad.append("the privacy page does not name the referring site")
    if "n'est jamais envoyée au site" not in js or "ne quitte jamais le navigateur de l'élève" in js:
        bad.append("the kit still promises the average never leaves the browser")
    if "(ou la série technologique, la spécialité de bac pro)" not in js:
        bad.append("the parents' page omits the techno / pro route among what is sent")
    if 'actions: ["Remplir « Mon profil » (sur un ordinateur de la salle, ouvrir d\'abord le lien de classe)"' not in js:
        bad.append("the student sheet does not start with the shared computer")
    if "pas encore intégrée" in js or "· étape ${esc(s.sprint)}" in js:
        bad.append("the source register prints internal statuses")
    if '${d.prevision && !d.prevision.passee ? "prévision, " : ""}' not in js:
        bad.append("the summary advertises a forecast that is over")
    vf = body(c.js, "viewFormation")
    if "if (!session || (e.status !== 404 && e.status !== 422)) throw e;" not in vf or "qui n'est plus publiée : voici la dernière campagne" not in vf:
        bad.append("an old campaign link opens « Page introuvable »")
    if "if (META.years.some((y) => String(y) === String(session))) sq.set(" not in body(c.js, "viewSpecialites"):
        bad.append("a year the site does not hold is asked again and refused again")
    if "/^\\d{1,6}$/.test(String(cod))) loadPlanB(cod, { early: true })" not in vf:
        bad.append("Plan B asked early for an impossible code")
    m = re.search(r"\.cal-item\.cal-passe \{ opacity: ([0-9.]+); \}", c.css)
    if not m or float(m.group(1)) < 0.8:
        bad.append(("past events' contrast under 4.5:1", m.group(0) if m else None))
    if '(hasProfile ? "vos deux spécialités" : "ces deux spécialités")' not in js or "exampleWords(stage1Matrix(s1, show, allF), hasProfile)" not in js:
        bad.append("the example profile is read in « vos » words")
    ex = node(c.js, ["exampleWords"], "[exampleWords('les admis qui avaient vos deux spécialités', false), exampleWords('vos deux spécialités', true)]")
    if ex != ["les admis qui avaient ces deux spécialités", "vos deux spécialités"]:
        bad.append(("example words", ex))
    if "encore plus de marge : « sécurité large »" not in js or '"toutes en "' in js:
        bad.append("« sécurité large » still reads as a second category")
    C = c.module("chiffres", c.chiffres)
    past = C.nouvelle_campagne({"campagne": 2027, "evenements": [{"key": "carte", "debut": "2026-12-17", "verifie": True}]})
    fut = C.nouvelle_campagne({"campagne": 2099, "evenements": [{"key": "carte", "debut": "2098-12-17", "verifie": True}]})
    if "Depuis le 17 décembre 2026" not in past or "ouvre la carte" in past or "ouvre la carte" not in fut or "Depuis" in fut:
        bad.append(("the trust page's tense", past[:160], fut[:160]))
    return not bad, bad or "hours, privacy, kit, register, summary, link, code, contrast, example, large, tense"


# ------------------------------------------------------------------ AJ7
@check("AJ7 speed: one lock per cache, « Où je me situe » in parallel, light zones beside the layer")
def aj7(c: Ctx):
    bad = []
    CA = c.module("carte", c.carte)
    slow_in, order = threading.Event(), []
    a, b = {}, {}

    def slow():
        slow_in.set()
        time.sleep(0.6)
        order.append("slow")
        return 1

    t = threading.Thread(target=lambda: CA.once(a, "k", slow))
    t.start()
    slow_in.wait(2)
    CA.once(b, "k", lambda: order.append("fast") or 2)
    t.join()
    if order != ["fast", "slow"]:
        bad.append(("two caches wait for each other", order))
    if CA.once(a, "k", lambda: 9) != 1:
        bad.append("a cached value is built again")
    vp = body(c.js, "viewParcours")
    if "Promise.all" not in vp or "await lyP" not in vp:
        bad.append("« Où je me situe » asks its answers one after the other")
    if "const zonesP = avg ? coucheP.then(askZ, askZ) : askZ();" not in body(c.js, "viewCarte"):
        bad.append("the light zones wait for the map layer")
    return not bad, bad or "locks per cache, parallel answers, zones beside the layer"


def mutants(c: Ctx):
    def m(text, a, b):
        assert a in text, a
        return text.replace(a, b, 1)
    js = c.js
    yield "AJ1", "campaigns never counted", {"js": m(js, "  return !z || !isNum(z.campagnes) || z.campagnes < 2 ? \"\"", "  return true ? \"\"")}
    yield "AJ1", "one campaign counted", {"js": m(js, "z.campagnes < 2 ? \"\"", "z.campagnes < 1 ? \"\"")}
    yield "AJ1", "tile says moins de 10", {"js": m(js, "${smallCohortTxt(target)} : lecture moins solide", "${SMALL_COHORT_TXT} : lecture moins solide")}
    yield "AJ1", "Plan B drops the zero", {"planb": m(c.planb, '            "zero_publie", "plafond", "hors_secteur")', '            )')}
    yield "AJ1", "journey counts every campaign", {"journey": m(c.journey, 'AND fy.prop_tot_{serie} = 0 THEN 1 END)"} AS s_zero_camps', 'THEN 1 END)"} AS s_zero_camps')}
    yield "AJ2", "bac général said stable", {"js": m(js, '  return (f.serie === "bt" || f.serie === "bp") && f.zone === "securite" && L && L.une === false', '  return f.zone === "securite" && L && L.une === false')}
    yield "AJ2", "an uncertain one said stable", {"js": m(js, "L.une === false && !f.uncertain && !f.small_cohort", "L.une === false && !f.small_cohort")}
    yield "AJ2", "Pourquoi silent", {"js": m(js, "if (x.prevOk) more.push(`Tenue", "if (false) more.push(`Tenue")}
    yield "AJ3", "wide range unsaid", {"js": m(js, "const SHARE_WIDE = 0.2;", "const SHARE_WIDE = 2;")}
    yield "AJ3", "no Nom / Classe", {"js": m(js, "Nom : ______________________ &nbsp; Classe : __________", "")}
    yield "AJ3", "Compléter twice", {"js": m(js, "function cpDedup(filieres) {", "function cpDedup(filieres) { return filieres;")}
    yield "AJ3", "far flag of the first filière kept (Codex)", {"js": m(js, "loin: loin.get(f.cod_aff_form) }))", "}))")}
    yield "AJ4", "estimate open again", {"js": m(js, '<details class="reo-cmp small"><summary>Pour comparer avec tous les candidats</summary>${tous}${est}</details>', "${tous}${est}")}
    yield "AJ4", "every académie counted", {"js": m(js, "const n = home ? by[home] || 0 :", "const n = home ? Object.values(by).reduce((a, x) => a + x, 0) :")}
    yield "AJ4", "link without apprenticeship", {"js": m(js, '  qs.set("f_app", "oui");\n', "")}
    yield "AJ4", "server counts formations with figures", {"reo": m(c.reo, 'if f.get("stats") is False and f.get("apprentissage")', 'if f.get("apprentissage")')}
    yield "AJ5", "Céreq sentence for a salaried figure", {"js": m(js, '  if (!e || !e.stable) return "";', '  if (!e) return "";')}
    yield "AJ5", "counts unnamed", {"js": m(js, '${acc[s].n > 1 ? "lycéens" : "lycéen"} de terminale', 'candidat${acc[s].n > 1 ? "s" : ""}')}
    yield "AJ6", "backward hours printed", {"js": m(js, "  return days && (e.remarque || back) ? \"\" :", "  return days && e.remarque ? \"\" :")}
    yield "AJ6", "referrer unsaid", {"legal": m(c.legal, "le site note aussi d'où vous arrivez", "le site note")}
    yield "AJ6", "status back", {"js": m(js, "'<span class=\"badge\">prévue</span>'", "'<span class=\"badge\">déposée, pas encore intégrée</span>'")}
    yield "AJ6", "specialties of an unknown year", {"js": m(js, "if (META.years.some((y) => String(y) === String(session))) sq", "if (session) sq")}
    yield "AJ6", "old link 404", {"js": m(js, "    if (!session || (e.status !== 404 && e.status !== 422)) throw e;", "    throw e;")}
    yield "AJ6", "early Plan B for any code", {"js": m(js, "if (!refresh && /^\\d{1,6}$/.test(String(cod))) loadPlanB", "if (!refresh) loadPlanB")}
    yield "AJ6", "dim past events", {"css": m(c.css, ".cal-item.cal-passe { opacity: .8; }", ".cal-item.cal-passe { opacity: .7; }")}
    yield "AJ6", "future tense after the date", {"chiffres": m(c.chiffres, 'str(ev["debut"])[:10] <= date.today().isoformat()', "False")}
    yield "AJ6", "example in vos words", {"js": m(js, "const exampleWords = (html, mine) => (mine ? html :", "const exampleWords = (html, mine) => (true ? html :")}
    yield "AJ7", "one lock for every cache", {"carte": m(c.carte, "return _LOCKS.setdefault(id(cache), threading.RLock())", "return _LOCKS.setdefault(0, threading.RLock())")}
    yield "AJ7", "zones wait for the layer", {"js": m(js, "const zonesP = avg ? coucheP.then(askZ, askZ) : askZ();", "const zonesP = coucheP.then(askZ, askZ);")}


@check("AJ8 mutation test: every seeded bug is caught by the check it targets")
def aj8(c: Ctx):
    missed, n = [], 0
    for target, name, over in mutants(c):
        n += 1
        fn = next(f for f in CHECKS if f.check_name.split()[0] == target)
        try:
            ok, _ = fn(Ctx(**over))
        except Exception:  # noqa: BLE001
            ok = False
        if ok:
            missed.append(f"{target}: {name}")
    return not missed, f"{n - len(missed)}/{n} mutants caught; missed {missed}"


def run(checks: set | None = None) -> list[dict]:
    c = Ctx()
    out = []
    for fn in CHECKS:
        if checks and fn.check_name.split()[0] not in checks:
            continue
        t0 = time.time()
        try:
            ok, detail = fn(c)
        except Exception as exc:  # noqa: BLE001
            ok, detail = False, f"error {type(exc).__name__}: {exc}"
        out.append({"check": fn.check_name, "ok": ok, "detail": detail, "s": round(time.time() - t0, 1)})
        print(f"{'PASS' if ok else 'FAIL'} {fn.check_name} — {detail} ({out[-1]['s']} s)", flush=True)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--checks", default="")
    a = ap.parse_args()
    res = run({x for x in a.checks.split(",") if x} or None)
    sys.exit(0 if all(r["ok"] for r in res) else 1)
