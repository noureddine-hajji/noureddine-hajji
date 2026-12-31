"""Red team of the audit 8 fourth pass (owner, 2026-12-15: « Oui lance e et f »; lot E fixes, lot F decisions F1-F4).

    python scripts/redteam_audit8d.py [--checks AD1,AD8]

  AD1 a shared or transferred link keeps every route value up to SHARE_VAL_MAX characters, and that cap holds the longest
      bac pro specialty code the warehouse knows (98 characters on 2026-12-15; the old 60 dropped 14 of 62 codes)
  AD2 the formation page never draws over another page: the route sequence is read before its fetch and checked right after;
      text pasted after a page address (« #/parcours?x=1 ») is not part of it
  AD3 ONE reading of an impossible stored profile (one specialty, two identical ones, an old series, a mention that does not
      exist): store.get gives no profile (profileOk), on every page; vxQuery never makes up « MATHS » / « SES »
  AD4 wording: the call card says how far the list was called (a rank), never « ont reçu une proposition »; the demand caution
      defines the access rate as classed high enough; the zone legend says which badges are a « sécurité solide »; the
      profile figure's counts are « classés assez haut pour recevoir une proposition »; « Où je me situe » prints no « n=3 »,
      no « intervalle à 95 % », no « comparabilité limitée »; a published zero is no estimate in « Pourquoi cette zone ? »;
      the official rate is named so in Mes vœux and the one-page list; a bac techno report row starts with its series
  AD5 adults: an estimate more than 1.5 times the published share outside terminale is folded behind a question (reoFar) in
      the card, L'essentiel and the one-page list; L'essentiel leads with the published share; the apprenticeship page's
      « Âge maximum » sentence is quoted (aides.r_apprenti `age`) and in the summary outside terminale; an IFSI page names
      the route for working people in L'essentiel; adult wording where a lycéen's was printed; an L.AS says so in its title
  AD6 decisions: F1 Plan B reads the related filières (voeux.related_filieres) in each one's type; F2 an official 100 % gives
      every bac's estimate 100; F4 both Robustesse tiles say « pas un risque de perdre son emploi », Robustesse kept
  AD7 print and zoom: long cards flow over printed pages, the kit prints the student sheet alone, the profile's save bar
      scrolls on a very low screen
  AD9 small settings (owner, 2026-12-15): « Où je me situe » lists the student's académie first and numbers its steps 1-4;
      « Je ne sais pas quoi faire » says each diploma's share of jobs and why the order (interets.LISSAGE, red team IN3)
  AD8 mutation test: every seeded bug is caught by the check it targets
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import nodefile  # noqa: E402  (lot 1, PR 9: Node programs through a file)

CHECKS = []
PKG = ROOT / "suptracker"
STATIC = PKG / "static"
LONGEST_BP_CODE = 98          # measured on the warehouse of 2026-12-15 (voies.choices)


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
        self.tension = over.get("tension", (PKG / "tension.py").read_text())
        self.aides = over.get("aides", (PKG / "aides.py").read_text())

    def mod(self, name: str):
        """The package module, or (a mutant) the module built from the text held here."""
        import importlib
        import types
        real = importlib.import_module(f"suptracker.{name}")
        src = getattr(self, name)
        if src == (PKG / f"{name}.py").read_text():
            return real
        m = types.ModuleType(f"suptracker._mut_{name}")
        m.__package__ = "suptracker"
        sys.modules[m.__name__] = m
        try:
            exec(compile(src, f"<mutant {name}>", "exec"), m.__dict__)  # noqa: S102 - our own source, one edit seeded
        finally:
            sys.modules.pop(m.__name__, None)
        return m


def top(js: str, name: str) -> str:
    m = re.search(rf"^(?:async )?function {re.escape(name)}\(|^(?:const|let) {re.escape(name)}\b", js, re.M)
    if not m:
        return ""
    if re.match(r"(?:const|let) ", js[m.start():]):
        end = m.start()
        while True:
            end = js.index("\n", end) + 1
            part = js[m.start():end]
            if part.count("{") == part.count("}") and part.count("(") == part.count(")") and part.rstrip().endswith(";"):
                return part
    return js[m.start(): js.find("\n}", m.start()) + 2]


def node(js: str, names, expr: str, data=None):
    defs = "\n".join(top(js, n) for n in names)
    prog = ("const IN = " + json.dumps(data) + ";\n" if data is not None else "") + defs \
        + "\nprocess.stdout.write(JSON.stringify(" + expr + "));"
    r = nodefile.run(["node", "-e", prog], capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise RuntimeError(r.stderr[-600:])
    return json.loads(r.stdout)


def text(h: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h or "")).strip()


# ------------------------------------------------------------------ AD1
@check("AD1 a shared link keeps every route value up to SHARE_VAL_MAX, which holds the longest bac pro specialty code")
def ad1(c: Ctx):
    bad = []
    m = re.search(r"^const SHARE_VAL_MAX = (\d+);", c.js, re.M)
    cap = int(m.group(1)) if m else 0
    longest = LONGEST_BP_CODE
    try:
        import duckdb
        from suptracker import voies as VO
        db = ROOT / "data" / "suptracker.duckdb"
        if db.exists():
            con = duckdb.connect(str(db), read_only=True)
            longest = max([longest] + [len(x["code"]) for v in VO.choices(con.cursor()).values() for x in v])
    except Exception:  # noqa: BLE001 - the measured floor is kept
        pass
    if cap < longest:
        bad.append(f"SHARE_VAL_MAX {cap} < the longest route code {longest}")
    for fn in ("shareProfile", "transferRead"):
        if "v.length <= SHARE_VAL_MAX" not in top(c.js, fn):
            bad.append(f"{fn} does not read with SHARE_VAL_MAX")
    if re.search(r"v\.length <= 60\b", c.js):
        bad.append("a 60-character cap is back")
    return not bad, f"problems {bad}" if bad else f"cap {cap} >= longest code {longest}"


# ------------------------------------------------------------------ AD2
@check("AD2 the formation page never draws over another page; text after « ? » in a page address is dropped")
def ad2(c: Ctx):
    bad = []
    vf = top(c.js, "viewFormation")
    # audit 8 tenth pass: the fetch may retry once without its session (a link to a campaign no longer published);
    # both fetches sit in the one try/catch, before the single route check, and nothing else awaits
    i_seq, i_api = vf.find("const seq = routeSeq;"), vf.find("d = await api(`/api/formation/")
    i_chk = vf.find("if (seq !== routeSeq) return;")
    i_last = vf.rfind("await ", 0, i_chk) if i_chk >= 0 else -1
    if not (0 <= i_seq < i_api <= i_last < i_chk) or i_chk - i_last > 400:
        bad.append("viewFormation does not check the route right after its fetch")
    if vf.count("await ") != vf.count("d = await api(`/api/formation/") or vf.count("await ") > 2 or vf.find("await ", i_chk) >= 0:
        bad.append("viewFormation has another await: each needs the same check")
    if 'location.hash.slice(1).split("?")[0]' not in top(c.js, "route"):
        bad.append("the router keeps text pasted after « ? »")
    return not bad, f"problems {bad}"


# ------------------------------------------------------------------ AD3
PROFILES = [
    ({"serie": "bg", "spe1": "MATHS", "spe2": "SES", "mention": "ab"}, True),
    ({"serie": "bg", "spe1": "MATHS", "spe2": "", "mention": "ab"}, False),
    ({"serie": "bg", "spe1": "MATHS", "mention": "ab"}, False),
    ({"serie": "bg", "spe1": "SES", "spe2": "SES", "mention": "b"}, False),
    ({"serie": "S", "spe1": "MATHS", "mention": "zz"}, False),
    ({"serie": "bt", "mention": "zz"}, False),
    ({"serie": "bt", "mention": "zz", "moyenne": 13.5}, True),
    ({"serie": "bp", "mention": "sansmention", "voie": "x"}, True),
    ({"serie": "bt"}, False),      # sprint 10: no mention at all was read « assez bien »
    ({"statut": "reorientation"}, True),
    ({"serie": "bg", "spe1": "<img>", "spe2": "SES"}, False),
    (None, False), ([1, 2], False), ("bg", False),
]


@check("AD3 an impossible stored profile is no profile, on every page (store.get + profileOk); no made-up pair")
def ad3(c: Ctx):
    bad = []
    got = node(c.js, ("MENTION_CODES", "validMoyenne", "SPE_CODE", "profileOk"), "IN.map((p) => profileOk(p))", [p for p, _ in PROFILES])
    for (p, want), g in zip(PROFILES, got):
        if g is not want:
            bad.append((p, g, want))
    st = top(c.js, "store")
    if 'k === "profile" && v !== d && !profileOk(v) ? d : v' not in st:
        bad.append("store.get does not read the profile through profileOk")
    if re.search(r'\.spe1 \|\| "MATHS"|\.spe2 \|\| "SES"', c.js):
        bad.append("a request or a link makes up a pair")
    return not bad, f"problems {bad[:4]}" if bad else f"{len(PROFILES)} stored profiles read once"


# ------------------------------------------------------------------ AD4
FIAB_SENS = ("La fiabilité dit si nos chiffres suffisent pour lire la zone. Ce n'est pas une chance d'admission. "
             "Un vœu ambitieux avec une fiabilité forte est donc nettement ambitieux.")


@check("AD4 wording: call depth, access caution, « solide » badges, classed high enough, no statistics code, published zero, labels")
def ad4(c: Ctx):
    bad = []
    ap = top(c.js, "appelCard")
    if "candidats classés ont reçu une proposition" in ap or "la liste a été appelée jusqu'au rang" not in ap or "ni le taux d'accès" not in ap:
        bad.append("the call card calls a depth « received a proposal »")
    T = c.mod("tension")
    if "classée assez haut pour recevoir une proposition" not in T.PRUDENCE or "combien de candidats ont reçu" in T.PRUDENCE:
        bad.append("the demand caution misdefines the access rate")
    sb = top(c.js, "SOLIDE_BADGES")
    if "${esc(SOLIDE_BADGES)}" not in top(c.js, "zoneLegend") or "« Vœu de sécurité »" not in sb or "« fiabilité : forte »" not in sb or "ce n'est pas une sécurité solide" not in sb:
        bad.append("the zone legend does not say which badges are a sécurité solide")
    # owner, 28 December 2026, the exact three sentences: « ambitieux · fiabilité : forte » was read as good chances
    if FIAB_SENS not in top(c.js, "zoneLegend"):
        bad.append("the zone legend does not say what « fiabilité » means beside « ambitieux »")
    for where, frag in (("PR_SOURCE", "${fmt(pr.confirmes)} classés assez haut pour recevoir une proposition"),
                        ("dblParts", "${fmt(v.rapport.confirmes)} classés assez haut pour recevoir une proposition"),
                        ("voieFigure", "${fmt(r.confirmes)} classés assez haut pour recevoir une proposition")):
        if frag not in top(c.js, where):
            bad.append(f"{where}: « classés assez haut » without what for")
    for frag in ("n=${fmt(f.n_known)}", "(intervalle à 95 %)", ">comparabilité limitée<", '">marge ${fmt(100 * b.ci[0]'):
        if frag in c.js:
            bad.append(f"statistics code shown: {frag}")
    if '.replace(/\\bseries\\b/g, "séries")' not in c.js:
        bad.append("a raw call-group label (« toutes series »)")
    zw = top(c.js, "zoneWhyHtml")
    if "voie && x.zero && x.taux === 0 ?" not in zw or "chiffres publiés" not in zw:
        bad.append("a published zero is called an estimate in « Pourquoi cette zone ? »")
    if "zero: f.zero_publie || null" not in top(c.js, "zoneWhyData"):
        bad.append("zoneWhyData drops the published zero")
    # audit 8 twelfth pass: the column says « Pour votre profil »; sprint 1 of January 2027: the all-candidates rate is named with its year
    if '(dblParts({ ...v, an: d.session }) || {}).tete || "Pour votre profil"' not in c.js or "tete: `Taux d'accès officiel ${esc(session)}`" not in top(c.js, "dblParts"):
        bad.append("Mes vœux labels the official rate « Vos deux spécialités »")
    rows = [{"voie": "sti2d", "libelle": "Physique-Chimie et Mathématiques Ingénierie, innovation et développement durable"},
            {"voie": "stmg_merc", "libelle": "Msgn/ Mercatique"}, {"voie": None, "libelle": "Autres doublettes"},
            {"voie": "mcv_a", "libelle": "Métiers du commerce et de la vente"}]
    got = node(c.js, ("rpLabel", "BT_SERIES", "rpRowLabel"), "[IN.map((x) => rpRowLabel(x, 'bp')), IN.map((x) => rpRowLabel(x, 'bt'))]", rows)
    for g in got:
        if not g[0].startswith("STI2D, ") or g[1] != "STMG, Mercatique" or g[3] != "Métiers du commerce et de la vente":
            bad.append(("report rows", g))
            break
    return not bad, f"problems {bad[:4]}"


# ------------------------------------------------------------------ AD5
REO_CASES = [{"candidats": 47, "propositions": 23, "acces_estime": 51.4, "min_candidats": 20},
             {"candidats": 125, "propositions": 37, "acces_estime": 64.5, "min_candidats": 20},
             {"candidats": 100, "propositions": 20, "acces_estime": 30.0, "min_candidats": 20},
             {"candidats": 100, "propositions": 20, "acces_estime": 30.1, "min_candidats": 20},
             {"candidats": 7, "propositions": 3, "acces_estime": 90, "min_candidats": 20}]
REO_NAMES = ("esc", "fmt", "pct1", "ESTIM_DEF", "estimTag", "reoWhy", "reoShare", "REO_FAR", "reoFar", "REO_FAR_TXT", "reoParts")


@check("AD5 adults: a far estimate folded, the share leads, the age limit quoted, the IFSI route named, adult wording, L.AS")
def ad5(c: Ctx):
    bad = []
    far = node(c.js, REO_NAMES, "IN.map((b) => reoFar(b))", REO_CASES)
    if far != [False, True, False, True, False]:
        bad.append(("reoFar", far))
    out = node(c.js, REO_NAMES, "IN.map((b) => reoParts(b).src)", REO_CASES)
    import html as _h
    out = [_h.unescape(o) for o in out]
    if "reo-far" not in out[1] or "Lisez d'abord le chiffre publié" not in out[1] or "64,5 %" not in out[1] or "estim-tag" in out[1]:
        bad.append(("a far estimate not folded", text(out[1])[:160]))
    if "reo-far" in out[0] or "51,4 %" not in out[0]:
        bad.append(("a near estimate folded", text(out[0])[:160]))
    at = top(c.js, "accesTile")
    if "d.reorientation.acces_estime != null && !reoFar(d.reorientation)" not in at or "reo ? `${second}${off}`" not in at:
        bad.append("L'essentiel's tile: far estimate shown or the official rate first outside terminale")
    fa = top(c.js, "ficheAnswers")
    if 'if (reo && d.reorientation && reoShare(d.reorientation) !== "—") {' not in fa \
            or "propositions reçues : <strong>${reoShare(b)}</strong>" not in fa or "!reoFar(b)" not in fa:
        bad.append("L'essentiel's answer leads with the estimate")
    if "b.acces_estime != null && !reoFar(b) ? estimTag" not in top(c.js, "upFig"):
        bad.append("the one-page list prints a far estimate")
    # the age limit, quoted from the stored official page
    A = c.mod("aides")
    page = ROOT / "data" / "aides" / "www.service-public.gouv.fr_particuliers_vosdroits_F2918.txt"
    if page.exists():
        r = A.r_apprenti(page.read_text(), [])
        age = (r or {}).get("age") or {}
        if not re.fullmatch(r"L'apprenti doit être âgé au maximum de \d{2} ans révolus.*\.", age.get("maximum", "")) \
                or age.get("maximum", "") not in page.read_text():
            bad.append(("age limit not quoted", age))
        if not (age.get("sans_maximum") or {}).get("cas"):
            bad.append("the « pas d'âge maximum » cases are lost")
    ao = top(c.js, "appOfficiel")
    if "const agSum = adulte && ag ?" not in ao or "${ex}${agSum}" not in ao or "${agFold}" not in ao:
        bad.append("the age limit is not printed beside the pay")
    if 'data-goto-card="ifsi-fpc"' not in fa or 'id="ifsi-fpc"' not in top(c.js, "ifsiFpcCard") or 'if ((reo || !store.get("profile", null)) && ifsiFpcCard(d.aides))' not in fa:
        bad.append("the IFSI route is not named in L'essentiel")
    if "la personne qui vous accompagne" not in top(c.js, "viewUnePage"):
        bad.append("the one-page list names the professeur principal to an adult")
    if '!dkey && !isReo(store.get("profile", null))' not in c.js:
        bad.append("« Indiquez vos spécialités » shown to an adult")
    if 'f.diplome === "Licence Accès Santé (L.AS)" && !/\\bL\\.?AS\\b/i.test' not in top(c.js, "carteCard"):
        bad.append("an L.AS card's title does not say it")
    return not bad, f"problems {bad[:4]}"


# ------------------------------------------------------------------ AD6
@check("AD6 decisions: F1 Plan B reads related filières, F2 official 100 % = 100 for every bac, F4 Robustesse tiles say no job loss")
def ad6(c: Ctx):
    bad = []
    pb = c.planb
    if "rel = VX.related_filieres(con, latest, filiere)" not in pb or pb.count('c["filiere"] not in fils') != 2 or 'c["filiere"] != filiere' in pb:
        bad.append("Plan B does not read the related filières")
    if "VX.lues(con, sorted(rel), types, [cod], dkey, mention, academie, serie=serie, moyenne=moyenne, voie=voie)" not in pb \
            or "types = [type_key, *sorted({x or J.SANS_TYPE for tks in rel.values() for x in tks} - {type_key})]" not in pb:
        bad.append("a related filière is not read in its own type")
    import duckdb
    J = c.mod("journey")
    con = duckdb.connect()
    con.execute("""CREATE TABLE fy AS SELECT * FROM (VALUES (100.0, 10, 100, 30, 0, 200, 0), (80.0, 30, 100, 20, 0, 200, 0),
                   (100.0, NULL, 100, NULL, 0, 300, 0)) t(taux_acces_ens, prop_tot_bt, nb_voe_pp_bt, prop_tot, nb_voe_pc_bt, nb_voe_pp, nb_voe_pc)""")
    try:
        got = [r[0] for r in con.execute(f"SELECT {J.series_access_sql('bt', 'fy')} FROM fy").fetchall()]
    except Exception as exc:  # noqa: BLE001
        got = [str(exc)[:80]]
    if got[:1] != [100.0] or got[2:] != [None] or not (got[1] is not None and abs(got[1] - min(100.0, 80 * 0.3 / 0.1)) < 1e-9):
        bad.append(("F2 estimate", got))
    rt = top(c.js, "ROB_PAS_RISQUE")
    if "pas un risque de perdre son emploi" not in rt:
        bad.append("the Robustesse caution is missing")
    # the formation's L'essentiel says it in its closing line (a line under the tile pushed the tabs past MB5's 2.2 phone screens)
    # owner, 2026-12-18: the formation's tile left L'essentiel; the job page's tile keeps its caution
    if "pas un risque de perdre son emploi" not in top(c.js, "ROB_PAS_RISQUE") or "${ROB_PAS_RISQUE}" not in top(c.js, "robustesseTile"):
        bad.append("a Robustesse tile without its caution")
    if re.search(r"\brob[A-Z]\w*\(|formationRob", top(c.js, "summaryBand")):
        bad.append("Robustesse is back in L'essentiel")
    return not bad, f"problems {bad[:4]}"


# ------------------------------------------------------------------ AD7
@check("AD7 print and zoom: long cards flow, the student sheet prints alone, the save bar scrolls on a low screen")
def ad7(c: Ctx):
    bad = []
    if not re.search(r"\.card\.print-flow\s*\{\s*break-inside:\s*auto;", c.css):
        bad.append("no flowing card in print")
    if 'class="card print-flow"><h2>${fmt(d.voeux.length)} formation' not in top(c.js, "viewListe"):
        bad.append("the shared list's table card does not flow")
    vk = top(c.js, "viewKit")
    if vk.count("print-flow") < 3 or 'id="kit-print-sheet"' not in vk or 'classList.add("print-sheet-only")' not in vk:
        bad.append("the kit: cards do not flow or no student-sheet print")
    if not re.search(r"body\.print-sheet-only #view > :not\(\.kit-sheet\)\s*\{\s*display:\s*none", c.css):
        bad.append("the student-sheet print keeps the teacher's pages")
    m = re.search(r"@media \(max-height: 450px\) \{([^}]*\}[^}]*)\}", c.css)
    if not m or not re.search(r"\.pf-saved\s*\{\s*position:\s*static", m.group(1)):
        bad.append("the profile's save bar stays sticky on a very low screen")
    return not bad, f"problems {bad}"


# ------------------------------------------------------------------ AD9 (owner, 2026-12-15: « je te laisse évaluer »)
@check("AD9 small settings: « Où je me situe » lists the student's académie first and numbers its steps 1-4; a diploma says its share")
def ad9(c: Ctx):
    bad = []
    vp = top(c.js, "viewParcours")
    if "F.slice().sort((a, b) => (b.home_academie ? 1 : 0) - (a.home_academie ? 1 : 0) || kmPos(a) - kmPos(b) || " not in vp:
        bad.append("the position list does not start with the student's académie")
    if not re.search(r': s1 \? `<div class="card" id="stage3-vide"><h2>3 · Positionnement</h2><p class="muted">Choisissez une filière', vp):
        bad.append("step 3 missing until a filière is chosen (steps read 1, 2, 4)")
    if ", sur les ${fmt(fam[6])} auxquels ce diplôme mène" not in top(c.js, "interetsFamille"):
        bad.append("a diploma does not say how many of its jobs it is read on")
    if "un diplôme qui mène à peu de métiers ne passe pas devant pour un ou deux" not in top(c.js, "interetsResult"):
        bad.append("the diplomas' order is not explained")
    return not bad, f"problems {bad}"


# ------------------------------------------------------------------ AD8
def mutants(c: Ctx):
    js, css = c.js, c.css

    def m(src, old, new):
        assert src.count(old) >= 1, old
        return src.replace(old, new, 1)
    yield "AD1", "cap back to 60", {"js": m(js, "const SHARE_VAL_MAX = 120;", "const SHARE_VAL_MAX = 60;")}
    yield "AD1", "transfer keeps its own cap", {"js": m(js, "for (const [k, f] of Object.entries(TRANSFER_KEYS)) { const v = q.get(k); if (v && v.length <= SHARE_VAL_MAX)",
                                                         "for (const [k, f] of Object.entries(TRANSFER_KEYS)) { const v = q.get(k); if (v && v.length <= 60)")}
    yield "AD2", "no route check", {"js": m(js, "  if (seq !== routeSeq) return;                                       // loads", "  //")}
    yield "AD2", "« ? » kept", {"js": m(js, 'location.hash.slice(1).split("?")[0]', "location.hash.slice(1)")}
    yield "AD3", "one specialty accepted", {"js": m(js, 'SPE_CODE.test(p.spe1) && SPE_CODE.test(p.spe2) && p.spe1 !== p.spe2', 'SPE_CODE.test(p.spe1)')}
    yield "AD3", "any mention accepted", {"js": m(js, "!MENTION_CODES.includes(p.mention) && validMoyenne(p.moyenne) === null) return false;", "false) return false;")}
    yield "AD3", "store skips the check", {"js": m(js, 'k === "profile" && v !== d && !profileOk(v) ? d : v', "v")}
    yield "AD4", "depth called proposals", {"js": m(js, "la liste a été appelée jusqu'au rang", "ont reçu une proposition jusqu'au rang")}
    yield "AD4", "caution misdefined", {"tension": m(c.tension, "quelle part des candidats a été classée assez haut pour recevoir une proposition", "combien de candidats ont reçu une proposition")}
    yield "AD4", "« fiabilité » left unexplained", {"js": m(js, f'<p class="small">{FIAB_SENS}</p>', "")}
    yield "AD4", "legend without solide", {"js": m(js, '<p class="small">${esc(SOLIDE_BADGES)}</p>', "")}
    yield "AD4", "n= back", {"js": m(js, "`seulement ${fmt(f.n_known)} admis : chiffre fragile`", "`n=${fmt(f.n_known)}`")}
    yield "AD4", "published zero as estimate", {"js": m(js, "voie && x.zero && x.taux === 0 ?", "false ?")}
    yield "AD4", "STI2D unnamed", {"js": m(js, "c = BT_SERIES.includes(k) ?", "c = false ?")}
    yield "AD4", "classés assez haut for nothing", {"js": m(js, "${fmt(pr.confirmes)} classés assez haut pour recevoir une proposition", "${fmt(pr.confirmes)} classés assez haut")}
    yield "AD5", "far estimate shown", {"js": m(js, "return b.acces_estime >= 100 || b.acces_estime > REO_FAR * (100 * b.propositions / b.candidats);", "return false;")}
    yield "AD5", "ratio 2 instead of 1.5", {"js": m(js, "const REO_FAR = 1.5;", "const REO_FAR = 2;")}
    yield "AD5", "estimate leads L'essentiel", {"js": m(js, 'if (reo && d.reorientation && reoShare(d.reorientation) !== "—") {', "if (false) {")}
    yield "AD5", "age summary dropped", {"js": m(js, "${ex}${agSum}", "${ex}")}
    yield "AD5", "age sentence typed", {"aides": m(c.aides, 'age["maximum"] = _clean(L[k + 1])', 'age["maximum"] = "L\'apprenti doit être âgé au maximum de 29 ans révolus."')}
    yield "AD5", "IFSI link gone", {"js": m(js, 'if ((reo || !store.get("profile", null)) && ifsiFpcCard(d.aides)) A.admission +=', "if (false) A.admission +=")}
    yield "AD6", "Plan B same filière only", {"planb": c.planb.replace('c["filiere"] not in fils', 'c["filiere"] != filiere')}
    yield "AD6", "F2 dropped", {"journey": m(c.journey, 'WHEN {alias}.taux_acces_ens >= 100 THEN 100.0 ', "")}
    yield "AD6", "Robustesse caution gone", {"js": m(js, '${n ? `<span class="sum-note">${ROB_PAS_RISQUE}</span>` : ""}', "")}
    yield "AD6", "formation Robustesse tile back in L'essentiel", {"js": m(js, '${""/* owner, 2026-12-18 (« Lancer le lot N', '${robMetiers(d.robustesse)}${""/* owner, 2026-12-18 (« Lancer le lot N')}
    yield "AD7", "cards never flow", {"css": m(css, ".card.print-flow { break-inside: auto; }", ".card.print-flow { }")}
    yield "AD7", "save bar sticky", {"css": m(css, "  .pf-saved { position: static; }", "")}
    yield "AD9", "académie not first", {"js": m(js, "(b.home_academie ? 1 : 0) - (a.home_academie ? 1 : 0) || kmPos(a)", "kmPos(a)")}
    yield "AD9", "no step 3 placeholder", {"js": m(js, ': s1 ? `<div class="card" id="stage3-vide">', ': false ? `<div class="card" id="stage3-vide">')}
    yield "AD9", "share unsaid", {"js": m(js, "${!suite && fam[6] > n ? `, sur les ${fmt(fam[6])} auxquels ce diplôme mène` : \"\"}", "")}


@check("AD8 mutation test: every seeded bug is caught by the check it targets")
def ad8(c: Ctx):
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
