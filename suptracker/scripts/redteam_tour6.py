"""Red team of the audit 7 round 6 fixes (2026-12-05, score 88.7): what the four testers still found misleading or slow to reach.

    python scripts/redteam_tour6.py [--db PATH] [--checks SX1,SX2]

  SX1 « Explorer » opens the search page (#/carte), never the home: both menus, the guide's step, « Mon profil »'s link; after the
      first save « Mon profil » names the next step (Léa, Yanis)
  SX2 « Pourquoi cette zone ? » keeps the space between its words when the long part shows (Léa, Dubois: « Pourquoicette »)
  SX3 the open days' line, with a formation typed, names the formations it matches FIRST; the others keep their order, none is
      dropped (Yanis: « BTS MCO » folded behind « BTS Comptabilité »)
  SX4 outside terminale, L'essentiel's estimate opens ITS card (data-goto-card="reo-card"), never « en tête de l'onglet » (Sarah)
  SX5 « Et maintenant ? » never links the page the student is on (Sarah: « Garder vos formations dans Mes vœux » on Mes vœux)
  SX6 a search card's distance names the place it is measured from (« 12 km de Lyon », département number dropped) (Léa)
  SX7 « Où je me situe »'s filières table says a candidate is counted in each filière asked (Dubois: the sums exceed the people)
  SX8 among formations carrying as many typed words, the one whose title is mostly typed words comes first, before the distance;
      words only, never a figure (Dubois: « licence informatique » + Nantes put MIASHS first)
  SX9 Mes vœux names two BTS of one lycée by their speciality before ever printing a code (Yanis: « (code 6868) »)
  SX10 a sécurité read on the pair line whose OFFICIAL rate is under the sécurité threshold says, in the same note, that the official
      rate is not the one read (Léa: « Vœu de sécurité » beside « 34 % »)
  SX11 « Rechercher » on a wide screen scrolls to the results when the count sits below the screen's lower half (Sarah, 1366x768)
  SX12 a campus point nearer its own commune than the ministry's town prints its own commune (Dubois: Carquefou shown as Nantes);
      the rule itself is re-derived by red team coherence CO9: here only that the constant and its use are there
  SX13 mutation test: every seeded bug is caught by the check it targets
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
import nodefile  # noqa: E402

CHECKS = []
STATIC = ROOT / "suptracker" / "static"
PKG = ROOT / "suptracker"


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self, db: Path, real: bool = False, js: str | None = None, html: str | None = None, py: str | None = None):
        self.db, self.real = db, real
        self.js = js if js is not None else (STATIC / "app.js").read_text()
        self.html = html if html is not None else (STATIC / "index.html").read_text()
        self.py = py if py is not None else (PKG / "carte.py").read_text()


def top(js: str, name: str) -> str:
    import redteam_lecture as RL
    return RL.top(js, name)


def defs(js: str, names) -> str:
    return "\n".join(top(js, n) for n in names)


def node(prog: str, data=None):
    r = nodefile.run(["node", "-e", "const IN = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n" + prog],
                     input=json.dumps(data), capture_output=True, text=True, timeout=120)
    if r.returncode:
        raise RuntimeError(r.stderr[-600:])
    return json.loads(r.stdout)


# ------------------------------------------------------------------------------------------------------------- SX1 Explorer
RETOUR = '<a class="btnlink primary pf-retour" href="#/f/1">Revenir</a>'
SUITE = [[("#/parcours", "Voir où je me situe", "Les filières qui recrutent votre profil, puis leurs formations avec votre zone."),
          ("#/carte", "Chercher une formation", "Vous avez déjà une idée : un diplôme, une ville, une école."),
          ("#/interets", "Je ne sais pas quoi faire", "Partez de ce que vous aimez.")],
         [("#/reorientation", "Voir les formations", ""), ("#/interets", "Je ne sais pas quoi faire", "")]]


@check("SX1 Explorer opens the search page")
def sx1(c: Ctx):
    bad = []
    links = re.findall(r'<a [^>]*data-tab="home"[^>]*>', c.html)
    if len(links) < 2 or any('href="#/carte"' not in a for a in links):
        bad.append(("menus", links))
    try:
        steps = node(top(c.js, "GUIDE_STEPS") + "\nprocess.stdout.write(JSON.stringify(GUIDE_STEPS));")
    except Exception as e:  # noqa: BLE001
        return False, f"does not run: {str(e)[-300:]}"
    ex = [s for s in steps if s["key"] == "explorer"]
    if not ex or ex[0]["href"] != "#/carte":
        bad.append(("guide step", ex))
    vp = top(c.js, "viewProfil")
    if '<a class="btnlink" href="#/carte">Explorer les formations</a>' not in vp or 'href="#/">Explorer' in vp:
        bad.append("Mon profil's Explorer link")
    # owner, 2026-12-30: real buttons after the first save, in the approved words; the way back to the formation stays the first
    if '${justSaved ? pfSuite(p, retour) : ""}`' not in vp or "${retour && !justSaved ?" not in vp:
        bad.append("no next step after the first save")
    if """${justSaved ? "" : isReo(p) ? '<a class="btnlink" href="#/reorientation">""" not in vp:
        bad.append("the same buttons twice on the page")
    try:
        o = node(defs(c.js, ["isReo", "pfSuite"]) + "\nprocess.stdout.write(JSON.stringify(IN.map(([p, r]) => pfSuite(p, r))));",
                 [[p, r] for p in ({"statut": "terminale"}, {"statut": "reorientation"}) for r in ("", RETOUR)])
    except Exception as e:  # noqa: BLE001
        return False, f"does not run: {str(e)[-300:]}"
    for i, h in enumerate(o):
        liens = re.findall(r'<a class="btnlink( primary)?(?: pf-retour)?" href="([^"]+)"(?: aria-describedby="([^"]+)")?>([^<]+)</a>(?:<p class="small" id="([^"]+)">([^<]+)</p>)?', h)
        want = ([("#/f/1", "Revenir", "")] if i % 2 else []) + SUITE[i // 2]
        if [(x[1], x[3], x[5]) for x in liens] != want or any(x[2] != x[4] for x in liens) or h.count("<a ") != len(want):
            bad.append(("the steps", i, liens))
        if [bool(x[0]) for x in liens] != [True] + [False] * (len(want) - 1) or "<h2>Et maintenant ?</h2>" not in h:
            bad.append(("one yellow button, the first", i))
    pages = top(c.js, "TAB_OF")
    if any(f"{p[0][2:]}:" not in pages for s in SUITE for p in s):
        bad.append("a step leads to a page the site does not have")
    css = (STATIC / "style.css").read_text()
    if not re.search(r"^\.btnlink \{[^}]*min-height: 44px;", css, re.M) or re.search(r"\.pf-suite[^{]*\{[^}]*(min-)?height:", css):
        bad.append("a button under 44 px")
    return not bad, f"{len(bad)} problems {bad}"


# ------------------------------------------------------------------------------------------------------------- SX2 summary space
@check("SX2 « Pourquoi cette zone ? » keeps its space")
def sx2(c: Ctx):
    zw = top(c.js, "zoneWhyHtml")
    m = re.search(r'<summary><span>Pourquoi(<span class="zw-long">([^<]*)</span>)?(&nbsp;| )?\?</span></summary>|<summary><span>Pourquoi<span class="zw-long">([^<]*)</span>&nbsp;\?</span></summary>', zw)
    if not m:
        return False, "summary not found"
    inner = m.group(2) if m.group(2) is not None else m.group(4)
    ok = inner is not None and (inner.startswith("&nbsp;") or inner.startswith(" ")) and inner.strip().replace("&nbsp;", "") == "cette zone"
    return ok, f"long part {inner!r}"


# ------------------------------------------------------------------------------------------------------------- SX3 open days order
@check("SX3 the open days name the matched formations first")
def sx3(c: Ctx):
    prog = defs(c.js, ["foldText", "poHit", "poOrdered"]) + "\nprocess.stdout.write(JSON.stringify(IN.map(([x, A, F]) => { if (F.codes) F.codes = new Set(F.codes); return poOrdered(x, A, F); })));"
    A = {"formations": {"1": ["BTS Comptabilité et gestion", True], "2": ["BTS Management commercial opérationnel", True],
                        "3": ["BTS Support à l'action managériale", True], "4": ["BTS MCO en apprentissage", False],
                        "5": ["BTS Négociation et digitalisation", True]}}
    x = {"formations": ["1", "3", "2", "5", "4"]}
    cases = [[x, A, {"q": "management commercial"}],
             [x, A, {"q": "mco", "codes": ["2"], "terms": [["mco"]]}],
             [x, A, {"q": ""}],
             [x, A, {"q": "zzz"}]]
    try:
        o = node(prog, cases)
    except Exception as e:  # noqa: BLE001
        return False, f"does not run: {str(e)[-300:]}"
    want = [["2", "1", "3", "5", "4"], ["2", "4", "1", "3", "5"], ["1", "3", "2", "5", "4"], ["1", "3", "2", "5", "4"]]
    bad = [] if o == want else [("order", o)]
    row = top(c.js, "viewPortesOuvertes")
    if "const fs = poNames(poOrdered(x, A, poUI), A), cut = phone ? 1 : 2, shown = fs.slice(0, cut), rest = fs.slice(cut);" not in row:
        bad.append("the line does not use poOrdered")
    if "x.formations.some((c) => poHit(c, A, F, q))" not in top(c.js, "poKeep"):
        bad.append("poKeep and the order read different rules")
    return not bad, f"{len(bad)} problems {bad}"


# ------------------------------------------------------------------------------------------------------------- SX4 reo card goto
@check("SX4 the estimate outside terminale opens its own card")
def sx4(c: Ctx):
    bad = []
    at = top(c.js, "accesTile")
    if 'data-goto="admission" data-goto-card="reo-card"' not in at:
        bad.append("the tile does not name the card")
    if "en tête" in at:
        bad.append("« en tête de l'onglet » is still said")
    if '<div class="card" id="reo-card">' not in top(c.js, "reoCard"):
        bad.append("the card has no id")
    if len(re.findall(r'id="reo-card"', c.js)) != 1:
        bad.append("the id is not unique")
    return not bad, f"{len(bad)} problems {bad}"


# ------------------------------------------------------------------------------------------------------------- SX5 no self link
@check("SX5 « Et maintenant ? » never links the page the student is on")
def sx5(c: Ctx):
    pre = "const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/\"/g, '&quot;');\n"
    outs = []
    # both situations: outside terminale the « formation / parcours / voeux » pages take the adult's steps (« Garder vos formations
    # dans Mes vœux » on Mes vœux was Sarah's case)
    for reo in (False, True):
        stub = f"const store = {{ get: () => ({{}}) }}; const isReo = () => {'true' if reo else 'false'};\n"
        try:
            outs.append(node(pre + stub + defs(c.js, ["AIDE_STEP", "NEXT_STEPS", "NEXT_KINDS", "NEXT_SELF", "nextSteps"])
                             + "\nprocess.stdout.write(JSON.stringify({self: NEXT_SELF, kinds: NEXT_KINDS, out: Object.fromEntries(NEXT_KINDS.map((k) => [k, [...nextSteps(k).matchAll(/href=\"([^\"]+)\"/g)].map((m) => m[1])]))}));"))
        except Exception as e:  # noqa: BLE001
            return False, f"does not run: {str(e)[-300:]}"
    o = outs[0]
    bad = [(reo, k, x["self"][k]) for reo, x in zip((False, True), outs) for k in x["kinds"] if k in x["self"] and x["self"][k] in x["out"][k]]
    # a page whose own address sits in NEXT_STEPS without being in NEXT_SELF
    routes = {"voeux": "#/voeux", "parcours": "#/parcours", "chiffres": "#/chiffres", "observatoire": "#/observatoire",
              "premiere": "#/premiere", "apresjuin": "#/apres-juin"}
    for k, h in routes.items():
        if k in o["kinds"] and o["self"].get(k) != h:
            bad.append(("NEXT_SELF lost", k))
    for x in outs:
        for k in x["kinds"]:
            if not x["out"][k] or x["out"][k][-1] != "#/info/aide":
                bad.append(("help page not last", k))
    return not bad, f"{len(o['kinds'])} kinds, {len(bad)} problems {bad}"


# ------------------------------------------------------------------------------------------------------------- SX6 distance named
@check("SX6 a search card's distance names its place")
def sx6(c: Ctx):
    bad = []
    try:
        o = node(top(c.js, "carteLieuNom") + "\nconst a = {t: 'ville'}, b = {t: 'ville'}, d = {t: 'dep'};\n"
                 "const lieux = [['Lyon (69)', a], ['Saint-Étienne (42)', b], ['Corse-du-Sud (2A)', d]];\n"
                 "process.stdout.write(JSON.stringify([carteLieuNom(lieux, a), carteLieuNom(lieux, b), carteLieuNom(lieux, d), carteLieuNom(lieux, {})]));")
    except Exception as e:  # noqa: BLE001
        return False, f"does not run: {str(e)[-300:]}"
    if o != ["Lyon", "Saint-Étienne", "Corse-du-Sud", ""]:
        bad.append(("names", o))
    vc = top(c.js, "viewCarte")
    if "ville: carteLieuNom(lieux, L) || lt" not in vc:
        bad.append("the place's name is not kept")
    if 'f.distDe = f.dist != null ? F.autour.ville || "" : "";' not in vc:
        bad.append("the distance's place is not set")
    if '${fmt(f.dist)} km${f.distDe ? ` de ${esc(f.distDe)}` : ""}' not in top(c.js, "carteCard"):
        bad.append("the card prints a bare distance")
    return not bad, f"{len(bad)} problems {bad}"


# ------------------------------------------------------------------------------------------------------------- SX7 counted twice
@check("SX7 the filières table says a candidate counts in each filière")
def sx7(c: Ctx):
    bad = []
    try:
        s = node(top(c.js, "S1_PLUSIEURS") + "\nprocess.stdout.write(JSON.stringify(S1_PLUSIEURS));")
    except Exception as e:  # noqa: BLE001
        return False, f"does not run: {str(e)[-300:]}"
    if "compté dans chacune" not in s or "dépassent" not in s:
        bad.append(("text", s))
    sm = top(c.js, "stage1Matrix")
    i, j = sm.find("</table></div>"), sm.find("${S1_PLUSIEURS}")
    if j < 0 or j < i:
        bad.append("not printed under the table")
    import redteam_langage as LA
    for sent in re.split(r"(?<=[.:])\s+", s):
        if len(sent.split()) > 30:
            bad.append(("sentence > 30 words", sent))
    if LA.kandel_moles(s) < 70:
        bad.append(("readability", LA.kandel_moles(s)))
    return not bad, f"{len(bad)} problems {bad}"


# ------------------------------------------------------------------------------------------------------------- SX8 title fit
@check("SX8 a title mostly typed comes before the distance")
def sx8(c: Ctx):
    bad = []
    prog = defs(c.js, ["foldText", "kwWords", "DP_STOP", "dpWords", "kwFit"]) + \
        "\nprocess.stdout.write(JSON.stringify(IN.map(([t, q]) => kwFit({formation: t}, new Set(dpWords(q))))));"
    try:
        o = node(prog, [["Informatique", "licence informatique"],
                        ["Mathématiques et informatique appliquées aux sciences humaines et sociales (MIASHS)", "licence informatique"],
                        ["Licence - Informatique", "licence informatique"], ["Droit", "licence informatique"], ["", "x"],
                        ["Informatique", ""]])
    except Exception as e:  # noqa: BLE001
        return False, f"does not run: {str(e)[-300:]}"
    if not (o[0] == 1 and o[2] == 1 and 0 < o[1] < 0.5 and o[3] == 0 and o[4] == 0 and o[5] == 0):
        bad.append(("fit", o))
    vc = top(c.js, "viewCarte")
    m = re.search(r"\(kw \? \(kw\.mots\.get\(b\.cod_aff_form\).*?\n(?:\s*\|\| \(myAcad \? \(b\.academie === myAcad\) - \(a\.academie === myAcad\) : 0\)\n)?(\s*)\|\| \(kw \? kwFit\(b, typed\) - kwFit\(a, typed\) : 0\)\n\s*\|\| \(F\.autour \?", vc)
    if not m:
        bad.append("the fit is not between the typed words and the distance")
    if "const typed = new Set(dpWords(F.q || \"\"));" not in vc:
        bad.append("typed words not read from the query")
    if re.search(r"kwFit\([^)]*(taux|capa|acc_|nb_)", c.js):
        bad.append("kwFit reads a figure")
    return not bad, f"{len(bad)} problems {bad}"


# ------------------------------------------------------------------------------------------------------------- SX9 names
@check("SX9 Mes vœux names two BTS of one lycée by their speciality")
def sx9(c: Ctx):
    rows = [{"cod_aff_form": 6868, "etablissement": "Lycée X", "complement": "Services", "ville": "Lille", "filiere": "BTS NDRC"},
            {"cod_aff_form": 6869, "etablissement": "Lycée X", "complement": "Services", "ville": "Lille", "filiere": "BTS MCO"},
            {"cod_aff_form": 7000, "etablissement": "Lycée Y", "complement": "Services", "ville": "Lille", "filiere": "BTS MCO"},
            {"cod_aff_form": 7001, "etablissement": "Lycée Y", "complement": "Services", "ville": "Lille", "filiere": "BTS MCO"},
            {"cod_aff_form": 8000, "etablissement": "Lycée Z", "ville": "Douai", "filiere": "BTS SIO"}]
    try:
        o = node(top(c.js, "vxNoms") + "\nprocess.stdout.write(JSON.stringify(vxNoms(IN)));", rows)
    except Exception as e:  # noqa: BLE001
        return False, f"does not run: {str(e)[-300:]}"
    bad = []
    if "code" in o["6868"] or "BTS NDRC" not in o["6868"] or "BTS MCO" not in o["6869"] or o["6868"] == o["6869"]:
        bad.append(("speciality first", o["6868"], o["6869"]))
    if "(code 7000)" not in o["7000"] or "(code 7001)" not in o["7001"]:
        bad.append(("identical rows need the code", o["7000"], o["7001"]))
    if o["8000"] != "Lycée Z":
        bad.append(("a unique name is plain", o["8000"]))
    if len(set(o.values())) != len(o):
        bad.append("two rows share a name")
    return not bad, f"{len(bad)} problems {bad}"


# ------------------------------------------------------------------------------------------------------------- SX10 official clause
@check("SX10 a sécurité under the official threshold says what it was read on")
def sx10(c: Ctx):
    pre = ("const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;');\n"
           + defs(c.js, ["fmt", "isNum", "pct1", "ZONE_RULES", "zonePublie", "ZONE_BAC_NOM", "zonePublieTxt", "ficheTxt", "avantTxt", "zoneOffNote", "zoneAxisNote"]))
    src = {"taux": 82.5, "session": 2025, "source": "paire", "confirmes": 200, "en_position": 165}
    cases = [[{"zone": "securite", "taux_acces_ens": 34, "taux_zone_source": src}, None],
             [{"zone": "securite", "taux_acces_ens": 34, "taux_zone_source": src}, {"confirmes": 200, "en_position": 165, "session": 2025}],
             [{"zone": "securite", "taux_acces_ens": 75, "taux_zone_source": src}, None],
             [{"zone": "cible", "taux_acces_ens": 34, "taux_zone_source": src}, None],
             [{"zone": "securite", "taux_acces_ens": None, "taux_zone_source": src}, None],
             [{"zone": "securite", "taux_acces_ens": 34}, None]]
    try:
        o = node(pre + "\nprocess.stdout.write(JSON.stringify(IN.map(([f, b]) => zoneAxisNote(f, b))));", cases)
    except Exception as e:  # noqa: BLE001
        return False, f"does not run: {str(e)[-300:]}"
    bad = []
    clause = "pas sur le taux d'accès officiel (34 %)"
    for i in (0, 1):
        if clause not in o[i] or "(rapport public 2025)" not in o[i]:
            bad.append((i, o[i]))
    for i in (2, 3, 4):
        if "officiel" in o[i]:
            bad.append((i, o[i]))
    if o[5] != "":
        bad.append(("no pair source, no note", o[5]))
    return not bad, f"{len(bad)} problems {bad}"


# ------------------------------------------------------------------------------------------------------------- SX11 wide jump
@check("SX11 a wide screen scrolls to the results when they are below")
def sx11(c: Ctx):
    cj = top(c.js, "carteJump")
    ok = "if (el && (narrow() || el.getBoundingClientRect().top > window.innerHeight * 0.5)) el.scrollIntoView({ block: \"start\" });" in cj
    return ok, "condition present" if ok else "carteJump scrolls on a phone only"


# ------------------------------------------------------------------------------------------------------------- SX12 own commune
@check("SX12 a campus nearer its own commune prints that commune")
def sx12(c: Ctx):
    bad = []
    if not re.search(r"^LIEU_PROCHE_KM = 2\b", c.py, re.M):
        bad.append("LIEU_PROCHE_KM")
    vc = c.py[c.py.find("def ville_cours_of"):]
    vc = vc[: vc.find("\ndef ", 10)]
    if "km > LIEU_PROCHE_KM and near < km" not in vc:
        bad.append("the near rule is not used")
    if c.real and c.db.exists():
        from suptracker import carte
        import duckdb
        con = duckdb.connect(str(c.db), read_only=True)
        try:
            vc_map = carte.ville_cours(con)
        except Exception as e:  # noqa: BLE001
            return False, f"ville_cours fails: {e}"
        finally:
            con.close()
        if vc_map.get("5482") != "Nantes" and vc_map.get(5482) != "Nantes":
            bad.append(("Carquefou's campus", vc_map.get("5482", vc_map.get(5482))))
    return not bad, f"{len(bad)} problems {bad}"


# ------------------------------------------------------------------------------------------------------------- SX13 mutation test
def _mut(s: str, old: str, new: str) -> str:
    assert s.count(old) >= 1, old
    return s.replace(old, new, 1)


def mutants(js: str, html: str, py: str):
    yield "SX1", "menu to the home", dict(html=_mut(html, 'href="#/carte" data-tab="home"', 'href="#/" data-tab="home"'))
    yield "SX1", "guide to the home", dict(js=_mut(js, '{ key: "explorer", titre: "Explorer les formations", href: "#/carte" }', '{ key: "explorer", titre: "Explorer les formations", href: "#/" }'))
    yield "SX1", "no next step", dict(js=_mut(js, "${justSaved ? pfSuite(p, retour)", "${false ? pfSuite(p, retour)"))
    yield "SX1", "the bac's step offered to an adult", dict(js=_mut(js, 'const pas = isReo(p) ? [["#/reorientation"', 'const pas = false ? [["#/reorientation"'))
    yield "SX1", "the way back after the others", dict(js=_mut(js, "<h2>Et maintenant ?</h2>${retour}${pas.map(", "<h2>Et maintenant ?</h2>${pas.map("))
    yield "SX1", "two yellow buttons", dict(js=_mut(js, '${i || retour ? "" : " primary"}', '${i ? "" : " primary"}'))
    yield "SX1", "the search named, the empty list opened", dict(js=_mut(js, '["#/carte", "Chercher une formation"', '["#/voeux", "Chercher une formation"'))
    yield "SX1", "the same buttons twice", dict(js=_mut(js, """${justSaved ? "" : isReo(p) ? '<a class="btnlink\"""", """${isReo(p) ? '<a class="btnlink\""""))
    yield "SX1", "a help line lost", dict(js=_mut(js, '"Je ne sais pas quoi faire", "Partez de ce que vous aimez."', '"Je ne sais pas quoi faire"'))
    yield "SX2", "glued words", dict(js=_mut(js, '<span class="zw-long">&nbsp;cette zone</span>', '<span class="zw-long">cette zone</span>'))
    yield "SX3", "typed order ignored", dict(js=_mut(js, "return [...hits, ...x.formations.filter((c) => !hits.includes(c))];", "return x.formations;"))
    yield "SX3", "unmatched dropped", dict(js=_mut(js, "return [...hits, ...x.formations.filter((c) => !hits.includes(c))];", "return hits.length ? hits : x.formations;"))
    yield "SX3", "the line unordered", dict(js=_mut(js, "const fs = poNames(poOrdered(x, A, poUI), A), cut", "const fs = poNames(x.formations, A), cut"))
    yield "SX4", "tab top again", dict(js=_mut(js, 'data-goto="admission" data-goto-card="reo-card"', 'data-goto="admission"'))
    yield "SX4", "card without id", dict(js=_mut(js, '<div class="card" id="reo-card">', '<div class="card">'))
    yield "SX5", "self link back", dict(js=_mut(js, ".filter((x) => x.href !== NEXT_SELF[kind])", ""))
    yield "SX5", "Mes vœux forgotten", dict(js=_mut(js, 'const NEXT_SELF = { voeux: "#/voeux", ', "const NEXT_SELF = { "))
    yield "SX6", "bare km", dict(js=_mut(js, '${fmt(f.dist)} km${f.distDe ? ` de ${esc(f.distDe)}` : ""}', "${fmt(f.dist)} km"))
    yield "SX6", "département kept", dict(js=_mut(js, 'return label.replace(/ \\([0-9][0-9AB]?[0-9]?\\)$/, "");', "return label;"))
    yield "SX7", "note dropped", dict(js=_mut(js, '  <p class="muted small">${S1_PLUSIEURS}</p>\n', ""))
    yield "SX8", "fit after the distance", dict(js=_mut(js, "        || (kw ? kwFit(b, typed) - kwFit(a, typed) : 0)\n", ""))
    yield "SX8", "fit counts words, not the share", dict(js=_mut(js, "ws.filter((w) => typed.has(w)).length / ws.length", "ws.filter((w) => typed.has(w)).length"))
    yield "SX9", "code first", dict(js=_mut(js, "again.get(t) > 1 && v.filiere && !(v.complement || \"\").includes(v.filiere)", "false"))
    yield "SX10", "no clause", dict(js=_mut(js, "(rapport public ${esc(s.session)})${off}</div>`;\n}", "(rapport public ${esc(s.session)})</div>`;\n}"))
    yield "SX10", "clause on every zone", dict(js=_mut(js, '&& f.zone === "securite" && isNum(f.taux_acces_ens) && f.taux_acces_ens < ZONE_RULES.securite_access\n    ? `, pas sur', '&& isNum(f.taux_acces_ens) && f.taux_acces_ens < ZONE_RULES.securite_access\n    ? `, pas sur'))
    yield "SX11", "phone only", dict(js=_mut(js, "if (el && (narrow() || el.getBoundingClientRect().top > window.innerHeight * 0.5))", "if (el && narrow())"))
    yield "SX12", "near rule gone", dict(py=_mut(py, "km > LIEU_PROCHE_KM and near < km", "False"))


@check("SX13 mutation test")
def sx13(c: Ctx):
    missed, n = [], 0
    for target, name, kw in mutants(c.js, c.html, c.py):
        n += 1
        m = Ctx(c.db, False, js=kw.get("js", c.js), html=kw.get("html", c.html), py=kw.get("py", c.py))
        fn = next(f for f in CHECKS if f.check_name.split()[0] == target)
        try:
            ok, _ = fn(m)
        except Exception:  # noqa: BLE001
            ok = False
        if ok:
            missed.append(f"{target}: {name}")
    return not missed, f"{n - len(missed)}/{n} mutants caught; missed {missed}"


def run(db: Path | None = None, real: bool = False, checks: set | None = None) -> list[dict]:
    c = Ctx(db or ROOT / "data" / "suptracker.duckdb", real)
    out = []
    for fn in CHECKS:
        if checks and fn.check_name.split()[0] not in checks:
            continue
        t = time.time()
        try:
            ok, detail = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, detail = False, f"error {type(e).__name__}: {e}"
        out.append({"check": fn.check_name, "ok": ok, "detail": detail, "s": round(time.time() - t, 1)})
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--db", type=Path, default=ROOT / "data" / "suptracker.duckdb")
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--checks", default="")
    a = ap.parse_args(argv)
    res = run(a.db, a.real, set(filter(None, a.checks.split(","))) or None)
    for r in res:
        print(("PASS" if r["ok"] else "FAIL"), r["check"], "—", r["detail"], f"({r['s']} s)")
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    sys.exit(main())
