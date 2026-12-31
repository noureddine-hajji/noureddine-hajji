"""Red team of audit 10, PR 11 (« ne laisser aucun élève bloqué », owner, 2026-12-24).

    python scripts/redteam_bloque.py [--real] [--checks BL1,BL2]

  BL1 the IFSI's two official sentences (compulsory test, 5 vœux by type) are verbatim in the stored pages; a changed page = nothing
  BL2 the page quotes them with an official link only, escaped, on the IFSI page and in « Avant de confirmer » of a list with an IFSI
  BL3 « je ne sais pas (quoi faire) », and nothing longer, opens « Je ne sais pas quoi faire »
  BL4 the place the page gave way with comes back with the next words; the student's own choice (an emptied or typed place) never moves
  BL5 without a word or a town the paid private schools come after the others, and the order sentence says so; with one, unchanged
  BL6 a search without a result names the ways on, with the count of the same words in the whole country only when there is one
  BL7 no near suggestion in any filière = one button, by the town else the académie, to the two sécurité boxes; one near = no button
  BL8 the calendar prints the scholarship window of the official page, past or present by its last date, official links only
  BL9 mutation test: every seeded defect is caught
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import apitext  # noqa: E402  (sprint 8.3: the server, whole)
import nodefile  # noqa: E402

JS, AIDES, LISTE, API = (ROOT / "suptracker" / x for x in ("static/app.js", "aides.py", "liste.py", "api.py"))
API = apitext.API
CHECKS = []
HOSTILE = '"><img src=x onerror=alert(1)>'
PCS = "https://www.parcoursup.gouv.fr/x"


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self, src: dict | None = None, real: bool = False):
        self.src = {"js": JS.read_text(), "aides": AIDES.read_text(), "liste": LISTE.read_text(), "api": API.read_text(), **(src or {})}
        self.js, self.real = self.src["js"], real

    def aides(self):
        spec = importlib.util.spec_from_loader("suptracker._bl_aides", loader=None)
        m = importlib.util.module_from_spec(spec)
        m.__package__, m.__file__ = "suptracker", str(AIDES)
        exec(compile(self.src["aides"], str(AIDES), "exec"), m.__dict__)
        return m


def cut(js: str, name: str) -> str:
    """One top-level function or const of app.js: up to the next line that closes it at column 0, or its own line."""
    m = re.search(rf"^(?:async )?function {name}\(.*$|^const {name} = .*$", js, re.M)
    assert m, f"{name} not in app.js"
    line = m.group(0)
    if line.rstrip().endswith((";", "}")) and line.count("{") == line.count("}") and line.count("`") % 2 == 0:
        return line
    e = re.compile(r"^(?:\}|.*</ul>`;)$", re.M).search(js, m.end())
    return js[m.start():e.end()]


def node(c: Ctx, names, expr: str, pre: str = ""):
    prog = (pre + "\nconst isNum = (x) => typeof x === 'number' && Number.isFinite(x); const fmt = (n) => String(n);\n"
            "const esc = (s) => String(s ?? '').replace(/[&<>\"']/g, (x) => '&#' + x.charCodeAt(0) + ';');\n"
            + "\n".join(cut(c.js, n) for n in names) + f"\nconsole.log(JSON.stringify({expr}));")
    r = nodefile.run(["node", "-e", prog], capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise AssertionError(r.stderr.strip()[-300:])
    return json.loads(r.stdout)


@check("BL1 the IFSI's two official sentences are verbatim in the stored pages; a changed page = nothing")
def bl1(c: Ctx):
    A, bad = c.aides(), []
    d = ROOT / "data" / "aides"
    for key, must, change in (("ifsi_test", ("auto-positionnement", "obligatoirement", "IFSI"), ("obligatoirement effectuer", "pouvoir effectuer")),
                              ("ifsi_max", ("IFSI", "limité à 5 vœux"), None)):
        text = (d / A._file(A.PAGES[key])).read_text()
        flat, got = re.sub(r"\s+", " ", text), A.RULES[key](text, [])
        if not got or got["texte"] not in flat or any(w not in got["texte"] for w in must) or got["source"] != A.PAGES[key]:
            bad.append((key, got))
        if A.RULES[key]("", []) is not None or (change and A.RULES[key](text.replace(*change), []) is not None):
            bad.append((key, "a changed page still read"))
        if key not in A.EN_ATTENTE:
            bad.append((key, "its host refuses robots: a waiting item"))
    text = (d / A._file(A.PAGES["ifsi_max"])).read_text()
    if A.r_ifsi_max(text.replace("limité à 5 vœux par type", "limité à 6 vœux par type", 1), []) is not None:
        bad.append("two different limits, one printed")
    return not bad, bad or "two sentences, word for word"


@check("BL2 the page quotes them with an official link only, escaped, on the IFSI page and in « Avant de confirmer »")
def bl2(c: Ctx):
    bad = []
    ok, h = {"texte": "Test obligatoire.", "source": PCS}, {"texte": HOSTILE, "source": PCS}
    o = node(c, ["pcsLien", "ifsiRegles", "ifsiTestCard"], f"""[{json.dumps({'ifsi_test': ok, 'ifsi_max': ok})}, {json.dumps({'ifsi_test': h})},
        {{ifsi_test: {{texte: 'x', source: 'https://evil.example/www.parcoursup.gouv.fr/'}}}}, {{ifsi_test: null, ifsi_max: null}}, null].map(ifsiTestCard)""")
    if o[0].count("« Test obligatoire. »") != 2 or o[0].count(f'href="{PCS}"') != 2:
        bad.append(("card", o[0][:200]))
    if "<img" in o[1] or not o[1] or any(o[2:]):
        bad.append(("hostile, foreign or missing", o[1:]))
    for w in ("${ifsiTestCard(d.aides)}", "if (f.ifsi) ifsiRegles(f.ifsi.test, f.ifsi.max).forEach("):
        if w not in c.js:
            bad.append(("not wired", w))
    if 'for k in ("ifsi_test", "ifsi_max"):' not in c.src["aides"] or 'out[k] = A.get(k) if fili == "IFSI" else None' not in c.src["aides"]:
        bad.append("served to another filière")
    if '"ifsi": _ifsi(con, ids, para)' not in c.src["liste"] or "HAVING arg_max(fili, session) = 'IFSI'" not in c.src["liste"]:
        bad.append("the list does not say it holds an IFSI")
    return not bad, bad or "card and list line, nothing for the rest"


@check("BL3 « je ne sais pas (quoi faire) », and nothing longer, opens « Je ne sais pas quoi faire »")
def bl3(c: Ctx):
    yes = ["je ne sais pas", "Je sais pas", "JE NE SAIS PAS QUOI FAIRE", "je ne sais pas encore", "je n'ai aucune idée", "aucune idée", "jsp",
           "je ne sais vraiment pas quoi faire", "Je ne sais pas quoi choisir", "je ne sais pas quoi faire plus tard"]
    no = ["", "sais", "pas", "je ne sais pas si le droit me plaît", "sciences", "savoir faire", "BTS", "je sais pas droit", "idée", "faire"]
    o = node(c, ["mfold", "neSaitPas"], f"[{json.dumps(yes)}, {json.dumps(no)}].map((l) => l.map(neSaitPas))")
    bad = [y for y, r in zip(yes, o[0]) if not r] + [n for n, r in zip(no, o[1]) if r]
    if 'if (neSaitPas(q)) { location.hash = "#/interets"; return; }' not in c.js or 'if (neSaitPas(q)) { location.replace("#/interets"); return; }' not in c.js:
        bad.append("one of the two search boxes does not read it")
    return not bad, bad or f"{len(yes)} phrases, {len(no)} others left alone"


PLACE = """const CARTE_KM_DEFAULT = 50;
const L = {'Ma ville : Lille (59)': {t: 'ville', v: 'Lille'}, 'Académie de Lyon': {t: 'acad', v: 'Lyon'}, 'Lyon': {t: 'ville', v: 'Lyon'}};
const carteLieu = (l, s) => l[s] || null;
"""


@check("BL4 the place the page gave way with comes back with the next words; the student's own choice never moves")
def bl4(c: Ctx):
    o = node(c, ["lieuAvant", "lieuRendu", "autoTownStep"], """(() => {
      const run = (avant, auto, km, moved, next, q) => { const F = {}; lieuAvant(F, avant, auto, km);
        if (moved) { F.autoTown = moved; F.autoQ = 'gea'; } else F.autoVide = 'infirmiere toulouse';
        const drop = autoTownStep(F, next, q); return [drop, drop ? lieuRendu(F, L) : null]; };
      return { ville: run('Ma ville : Lille (59)', 'ville', 25, 'Lyon', 'Lyon', 'bts'), acad: run('Académie de Lyon', 'academie', 50, 'Lyon', 'Lyon', 'bts'),
        vide: run('', '', 50, 'Lyon', 'Lyon', 'bts'), meme: run('Académie de Lyon', 'academie', 50, 'Lyon', 'Lyon', 'gea'),
        tape: run('Académie de Lyon', 'academie', 50, 'Lyon', 'Lille', 'bts'), region: run('Académie de Lyon', 'academie', 50, '', '', 'droit'),
        regionMeme: run('Académie de Lyon', 'academie', 50, '', '', 'infirmiere toulouse'), regionTape: run('Académie de Lyon', 'academie', 50, '', 'Lyon', 'droit'),
        faux: (() => { const F = {autoAvant: {txt: '<b>', auto: 'x'}}; return lieuRendu(F, L); })() }; })()""", PLACE)
    want = {"ville": [True, {"txt": "Ma ville : Lille (59)", "auto": "ville", "km": 25}], "acad": [True, {"txt": "Académie de Lyon", "auto": "academie", "km": 0}],
            "vide": [True, None], "meme": [False, None], "tape": [False, None], "region": [True, {"txt": "Académie de Lyon", "auto": "academie", "km": 0}],
            "regionMeme": [False, None], "regionTape": [False, None], "faux": None}
    bad = [(k, o[k], want[k]) for k in want if o[k] != want[k]]
    if c.js.count("lieuAvant(F, lt, carteUI.lieuAuto, kmEl.value);") != 2 or "const V = lieuRendu(F, lieux);" not in c.js:
        bad.append("not wired in the search")
    return not bad, bad or f"{len(want)} searches in a row"


@check("BL5 without a word or a town the paid private schools come after the others, and the order sentence says so")
def bl5(c: Ctx):
    bad = []
    term = '(F.q || F.autour ? 0 : (a.statut === "prive") - (b.statut === "prive"))'
    if c.js.count(term) != 1 or not c.js.find("absLast(a) - absLast(b)") < c.js.find(term) < c.js.find("|| byName(a, b));"):
        bad.append("order")
    o = node(c, ["carteOrdreTxt"], "[{}, {lieu: {t: 'acad'}}, {q: 'droit'}, {autour: {}}].map((F) => carteOrdreTxt('pertinence', F))")
    if any("privés payants après les autres" not in x or "chances" not in x for x in o[:2]) or any("payants" in x for x in o[2:]):
        bad.append(("sentence", o))
    return not bad, bad or "order and sentence agree"


@check("BL6 a search without a result names the ways on, with the count of the same words in the whole country only when there is one")
def bl6(c: Ctx):
    o = node(c, ["carteSuite"], f"[carteSuite({{q: 'droit'}}, 12), carteSuite({{q: 'zz'}}, 0), carteSuite({{q: {json.dumps(HOSTILE)}}}, 3), carteSuite({{}}, 4)]")
    bad = []
    if "Chercher « droit » dans toute la France (12)" not in re.sub(r"&#\d+;", "'", o[0]) or "data-toute-france" in o[1] or "<img" in o[2]:
        bad.append(o[:3])
    if any(x.count('href="#/metiers"') != 1 or x.count('href="#/interets"') != 1 for x in o):
        bad.append("a way on is missing")
    if "carteFilter(shown(), { ...Fz(), lieu: null, autour: null }, undefined, kw).length" not in c.js:
        bad.append("the count is not the list's own filter without the place")
    if '["#cs-ordre", ".cs-tri", ".cs-lire", "#carte-legend", ".cs-share-card"].forEach((s) => { const e = $view.querySelector(s); if (e) e.hidden = !kept.length; });' not in c.js:
        bad.append("an empty list keeps its sort and its link")
    return not bad, bad or "ways on, true count"


@check("BL7 no near suggestion in any filière = one button, by the town else the académie, to the two sécurité boxes")
def bl7(c: Ctx):
    pre = "const CARTE_KM_DEFAULT = 50;"
    o = node(c, ["cpSplit", "carteAcadDe", "aireOu", "cpAutourNom", "procheZones", "ouvertMuet", "CP_ACAD", "cpOuvertMuet", "cpAutour"], """(() => { const near = [{formations: [{loin: true}]}, {formations: [{loin: false}]}],
      far = [{formations: [{loin: true}]}, {formations: []}], h = {lat: 1, lon: 2};
      return [cpAutour(near, h, 'Lyon'), cpAutour(far, h, 'Lyon'), cpAutour(far, null, carteAcadDe({academie: 'Lyon'})), cpAutour(far, null, carteAcadDe({academie: 'Etranger'})), cpAutour(far, null, carteAcadDe(null))]; })()""", pre)
    bad = []
    if o[0] or o[3] or o[4] or "à moins de 50 km de ma ville" not in o[1] or "de mon académie" not in o[2]:
        bad.append(o)
    # sprint 13.1: « Accès très ouvert » too for a bac général alone (its net), once its académie is given; a place chosen in Mes vœux wins over the first visit's
    z = node(c, ["procheZones"], "['bg', 'bt', 'bp'].map((serie) => procheZones({serie, academie: 'Lille'}))")
    if z != [["securite", "confirmer", "ouvert"], ["securite", "confirmer"], ["securite", "confirmer"]]:
        bad.append(z)
    if 'zones: procheZones(VP), q: ""' not in c.js or "if (!procheOu && (proche || (fresh && !share && !fromOldLink && !firstStore)) && !F.lieu && !F.autour) {" not in c.js \
            or "carteUI.pendingProche = false;" not in c.js:
        bad.append("the search does not open on it")
    if re.search(r"chance|probab", " ".join(o)):
        bad.append("a chance")
    return not bad, bad or "a button when nothing is near, never a school's name"


@check("BL8 the calendar prints the scholarship window of the official page, past or present by its last date, official links only")
def bl8(c: Ctx):
    m = re.search(r"^const MOIS_FR.*$|^const FR_MOIS.*$", c.js, re.M)
    names = ["frDerniereDate", "dseDemande", "calBourse"]
    b = {"annee": "2026-2027", "demande": "le 1er mars et le 31 mai 2026", "source": "https://www.service-public.gouv.fr/x", "dse": "https://messervices.etudiant.gouv.fr/"}
    o = node(c, names, f"""[calBourse({json.dumps(b)}, new Date(2026, 3, 1)), calBourse({json.dumps(b)}, new Date(2026, 11, 24)), calBourse(null, new Date()),
        calBourse({json.dumps({**b, 'annee': HOSTILE, 'dse': 'https://evil.example/', 'source': 'javascript:x'})}, new Date(2026, 3, 1))]""", m.group(0) if m else "")
    bad = []
    if "la demande se fait entre" not in o[0] or "la demande se faisait entre" not in o[1] or "ne sont pas encore publiées" not in o[1] or o[2]:
        bad.append(o[:3])
    if "<img" in o[3] or "evil" in o[3] or "javascript:" in o[3]:
        bad.append(("hostile", o[3]))
    if "${calBourse(d.bourse, new Date())}" not in c.js or 'if b.get("demande") else None}' not in c.src["api"]:
        bad.append("not wired")
    A = c.aides()
    real = A.r_bourse((ROOT / "data" / "aides" / A._file(A.PAGES["bourse"])).read_text(),
                      json.loads((ROOT / "data" / "aides" / A._file(A.PAGES["bourse"], ".links.json")).read_text()))
    if not real or not re.search(r"le 1er \w+ et le \d+ \w+ \d{4}", real["demande"] or ""):
        bad.append(("official page", real and real["demande"]))
    return not bad, bad or real["demande"]


MUTANTS = (
    ("js", "the paid schools first again", '(a.statut === "prive") - (b.statut === "prive")', '(b.statut === "prive") - (a.statut === "prive")', "BL5"),
    ("js", "the order sentence silent", "if (!(F && (F.q || F.autour))) return", "if (false) return", "BL5"),
    ("js", "the place lost at the second search", "return L ? { txt: x.txt,", "return false ? { txt: x.txt,", "BL4"),
    ("js", "a place typed by the student replaced", "if (place !== F.autoTown) {", "if (false) {", "BL4"),
    ("js", "the emptied field never given back", "const back = !place && q !== F.autoVide;", "const back = false;", "BL4"),
    ("js", "any sentence with « sais pas »", ")?)?|jsp|", ")?)?.*|jsp|", "BL3"),
    ("js", "the header's search reads it as words", 'if (neSaitPas(q)) { location.replace("#/interets"); return; }', "", "BL3"),
    ("js", "the words printed raw", "Chercher « ${esc(F.q)} »", "Chercher « ${F.q} »", "BL6"),
    ("js", "a count of nothing offered", "${partout ? `<li>", "${true ? `<li>", "BL6"),
    ("js", "the button beside a near suggestion", 'if (filieres.some((g) => cpSplit(g.formations).proches.length)) return "";', "", "BL7"),
    ("js", "solid ones only", 'zones: procheZones(VP), q: ""', 'zones: ["securite"], q: ""', "BL7"),
    ("js", "the test quoted from anywhere", "pcsLien(x.source)).map(q)", "true).map(q)", "BL2"),
    ("js", "the sentence printed raw", "const q = (x) => `« ${esc(x.texte)} »", "const q = (x) => `« ${x.texte} »", "BL2"),
    ("js", "a foreign link on the calendar", r"/^https:\/\/[a-z0-9.-]+\.gouv\.fr\//.test(u || \"\") ? `<a href=\"${esc(u)}\" target=\"_blank\" rel=\"noopener\">${t} ↗</a>` : \"\");\n  if (!b".replace('\\"', '"').replace("\\n", "\n"),
     'true ? `<a href="${u}">${t}</a>` : "");\n  if (!b', "BL8"),
    ("aides", "the test read when it is optional", r"\bobligatoirement effectuer ce test\b", r"\beffectuer ce test\b", "BL1"),
    ("aides", "two limits, the first printed", " or len({", " or 0 > len({", "BL1"),
    ("aides", "the sentence for every filière", 'out[k] = A.get(k) if fili == "IFSI" else None', "out[k] = A.get(k)", "BL2"),
    ("liste", "every list holds an IFSI", " HAVING arg_max(fili, session) = 'IFSI'", "", "BL2"),
)


def _ok(fn, c: Ctx) -> bool:
    try:
        return bool(fn(c)[0])
    except Exception:  # noqa: BLE001  (a mutant that breaks the page is caught too)
        return False


@check("BL9 mutation test: every seeded defect is caught")
def bl9(c: Ctx):
    fns = {f.check_name.split()[0]: f for f in CHECKS}
    # a mutant is caught by a check that passes without it: a check broken for another reason catches nothing
    missed = [f"{k} fails without a mutant" for k in sorted({m[4] for m in MUTANTS}) if not _ok(fns[k], c)]
    for key, name, old, new, chk in MUTANTS:
        if c.src[key].count(old) != 1:
            missed.append(f"{name}: anchor found {c.src[key].count(old)} times")
            continue
        if _ok(fns[chk], Ctx({**c.src, key: c.src[key].replace(old, new)})):
            missed.append(name)
    return not missed, missed or f"{len(MUTANTS)} / {len(MUTANTS)} caught"


def run(real: bool = False, checks: set | None = None) -> list[dict]:
    c, out = Ctx(real=real), []
    for fn in CHECKS:
        if checks and fn.check_name.split()[0] not in checks:
            continue
        try:
            ok, detail = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, detail = False, f"{type(e).__name__}: {e}"
        out.append({"check": fn.check_name, "ok": bool(ok), "detail": detail})
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--checks", default="")
    a = ap.parse_args()
    res = run(a.real, set(a.checks.split(",")) if a.checks else None)
    for r in res:
        print(f"{'PASS' if r['ok'] else 'FAIL'} {r['check']}\n     {str(r['detail'])[:900]}")
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    sys.exit(main())
