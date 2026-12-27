"""Red team of audit 10, PR 12 (« des chiffres mieux expliqués », owner, 2026-12-24).

    python scripts/redteam_explique.py [--real] [--checks EX1,EX2]

  EX1 a diploma made for one profession (closed list) has no Robustesse 2035 level of its own: its job's level; a licence keeps its own
  EX2 the page says it on the search card, the tile, « Mes vœux » and the formation's card, escaped
  EX3 « Emploi stable » is worked out from InserSup's rates: said as computed; who works abroad: InserSup counts them without a job,
      the Céreq survey counts their job; each figure says its own source's rule
  EX4 « Nos chiffres et ceux de Parcoursup » says which year the zones read, tied to journey.rates_next
  EX5 a re-coded licence lists the licences of the same mention, at the same establishment, that left the map (re-derived on real data)
  EX6 mutation test: every seeded defect is caught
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
import duckdb  # noqa: E402
import nodefile  # noqa: E402

JS, ROBF, AVANT, CHIFFRES = (ROOT / "suptracker" / x for x in ("static/app.js", "robustesse_formation.py", "avant.py", "chiffres.py"))
DB = ROOT / "data" / "suptracker.duckdb"
CHECKS = []
HOSTILE = '"><img src=x onerror=alert(1)>'


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self, src: dict | None = None, real: bool = False):
        self.src = {"js": JS.read_text(), "robf": ROBF.read_text(), "avant": AVANT.read_text(), "chiffres": CHIFFRES.read_text(), **(src or {})}
        self.js, self.real = self.src["js"], real

    def module(self, key: str, path: Path):
        spec = importlib.util.spec_from_loader(f"suptracker._ex_{key}", loader=None)
        m = importlib.util.module_from_spec(spec)
        m.__package__, m.__file__ = "suptracker", str(path)
        sys.modules[spec.name] = m
        exec(compile(self.src[key], str(path), "exec"), m.__dict__)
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


@check("EX1 a diploma that opens ONE job has no repère among formations: its job is named with its two answers (v62)")
def ex1(c: Ctx):
    R, bad = c.module("robf", ROBF), []
    one = {"score": {"median": 58}, "metiers": {"n": 1, "principaux": [["MET.765", 1.0]]}}
    # review of PR 322: one job LISTED is not one job OPENED (languages → « écrivain », Histoire → « animateur du patrimoine »)
    lone = {**one, "metiers": {"n": 1, "principaux": [["MET.463", 1.0]]}}
    cases = [(one, "MET.765"), ({**one, "score": None}, None), ({**one, "metiers": {"n": 2, "principaux": [["MET.765", .5], ["MET.2", .5]]}}, None),
             ({"score": {"median": 1}, "metiers": {"n": 1, "principaux": []}}, None), ({}, None), (lone, None), ({**one, "methode": "poursuite"}, None)]
    bad += [(d, R.metier_seul(d)) for d, w in cases if R.metier_seul(d) != w]
    con = duckdb.connect()
    con.execute("CREATE SCHEMA core")
    con.execute("CREATE TABLE core.r35_formation (cod_aff_form VARCHAR, data VARCHAR)")
    con.execute("CREATE TABLE core.onisep_metier (met_id VARCHAR, nom VARCHAR)")
    con.execute("INSERT INTO core.onisep_metier VALUES ('MET.765', 'orthophoniste'), ('MET.2', 'autre')")
    base = {"message": "regarder", "echelle": {"niveaux": ["plus_exposee"], "n_formations": 9}, "repere": {"niveau": "bas"}, "repere_national": {"niveau": "bas", "apres_etudes": "autres"}, "manque": None}
    two = {**base, "score": {"median": 58}, "metiers": {"n": 2, "principaux": [["MET.765", .5], ["MET.2", .5]]}}
    con.executemany("INSERT INTO core.r35_formation VALUES (?, ?)", [["1", json.dumps({**base, **one})], ["2", json.dumps(two)], ["3", json.dumps({**base, **lone})]])

    class Fake:
        @staticmethod
        def echelles(_c):
            return {"MET.765": {"central": "robuste"}, "MET.463": {"central": "tres_exposee"}}

        @staticmethod
        def _src(_c):
            return None, None
    R.RJ = Fake
    k = R.compact(con)
    # pre-registration v62: a message for every formation, the one-job diploma included; no level reaches the lists any more
    if "seul" in k or "echelle" in k or k["message"] != {"regarder": "1,2,3"} or k["national"] != {"bas": "2,3"} or k["filiere"] != {"bas": "2,3"}:
        bad.append(("lists", k))
    a, b = R.for_formation(con, "1"), R.for_formation(con, "2")
    if "echelle" in a or a["repere"] or a["repere_national"] or a["metier_seul"]["nom"] != "orthophoniste" or "niveau" in a["metier_seul"] \
            or "exposition_ia" not in a["metier_seul"] or "recrutement" not in a["metier_seul"]:
        bad.append(("page", a))
    if b.get("metier_seul") or "echelle" in b or b["message"] != "regarder" or not b["repere"]:
        bad.append(("two jobs", b))
    note = "one job: its two answers; two: the formation's repères"
    if DB.exists():
        db = duckdb.connect(str(DB), read_only=True)
        noms = dict(db.execute("SELECT met_id, nom FROM core.onisep_metier").fetchall())
        bad += [("another job under this id", k, noms.get(k)) for k, v in R.METIERS_DIPLOME.items() if (noms.get(k) or "").strip() != v]
        src, pre = _src_reel(db)
        if src is not None:
            fili = dict(db.execute("SELECT cod_aff_form, any_value(fili) FROM core.formation_year GROUP BY 1").fetchall())
            got = [c_ for c_, x in src.execute(f"SELECT cod_aff_form, data FROM {pre}r35_formation").fetchall() if R.metier_seul(json.loads(x))]
            bad += [("a licence", x) for x in got if str(fili.get(x) or "").startswith(("Licence", "PASS", "CPGE", "BUT"))][:4]
            if not 300 <= len(got) <= 1200:
                bad.append(("formations", len(got)))
            note += f"; {len(got)} formations"
    return not bad, bad or note


def _src_reel(con):
    from suptracker import robustesse_formation as RF
    return RF._src(con)


@check("EX2 the page says it in the four places, escaped, and never a formation level beside")
def ex2(c: Ctx):
    m = re.search(r"^const ECHELLE_M = \{.*?^\};", c.js, re.S | re.M).group(0)
    pre = m + "\nconst estimTag = () => '[estimation]', echelleWords = () => 'MOT', echelleJauge = () => '', echelleNote = () => '', ROBF_ABSENT = {}, robManque = () => null, metierNiveau = null;"
    o = node(c, ["robSeulMot", "robSeulTxt", "robCardLine", "formationRobTile"], f"""[robCardLine('1'), robCardLine('2'),
        formationRobTile({{score: {{}}, metier_seul: {{nom: {json.dumps(HOSTILE)}, niveau: 'robuste'}}, echelle: null}}), formationRobTile({{score: {{}}, metier_seul: {{nom: 'x', niveau: null}}}}),
        formationRobTile({{score: {{}}, echelle: {{niveaux: ['robuste']}}}}), robCardLine('3'), robCardLine('4')]""",
             pre + "\nconst RECO = {rob: {seul: {1: 'robuste', 2: 'inconnu', 3: 'robuste', 4: 'robuste'}, echelle: {}, manque: {}, herite: {3: 'diplome'}, voisine: {}, certification: {4: 'rncp'}}};")
    bad = []
    if "un seul métier, <strong>robuste</strong>" not in o[0] or "pas de niveau propre" not in o[1] or "MOT" in "".join(o[:4]) or "MOT" not in o[4]:
        bad.append(o)
    # the warnings on a borrowed or a less sure reading stay on the card of a one-job diploma (.claude/rules/robustesse.md)
    if "Repères du diplôme" not in o[5] or "lien moins sûr" not in o[6] or "un seul métier" not in o[5] or "un seul métier" not in o[6]:
        bad.append(("warning lost", o[5:]))
    if "<img" in o[2] or ">Robuste<" not in o[2] or "niveau du seul métier visé" not in o[2] or any("[estimation]" not in x for x in o[:4]):
        bad.append(("tile", o[2:4]))
    for w in ("Un seul métier visé : ${esc(ms.nom || \"\")}", "robSeulTxt(seul(cod))", "manque: {}, seul: {} };", '${ms ? "" : head}${nat}${score}'):
        if w not in c.js:
            bad.append(("not wired", w))
    return not bad, bad or "card, tile, list and formation's page"


@check("EX3 « Emploi stable » of a published source is said as computed, and who works abroad is counted")
def ex3(c: Ctx):
    pre = "const estimTag = () => '[calcul]', OBS_PORTEE = {}, obsSrc = () => 'src', obsWhen = () => '30 mois après la sortie';"
    e = {"kind": "publie", "promo": "2023", "valeur": 26}
    o = node(c, ["obsOrigin", "obsNote"], f"[true, false].flatMap((s) => {{ const e = {{...{json.dumps(e)}, stable: s}}; return [obsOrigin(e), obsNote(e)]; }})", pre)
    bad = []
    if not o[0].startswith("calculé par SupCompass à partir des taux publiés par InserSup, promotion 2023") or "[calcul]" not in o[1] or "calculé par" in o[1]:
        bad.append(o[:2])
    if o[2] != "publié, promotion 2023" or "[calcul]" in o[3]:
        bad.append(("a published rate relabelled", o[2:]))
    # review of PR 322: InserSup counts them without a job in France, the Céreq survey counts their job, a prépa (E with a
    # track) is computed from InserSup's rates alone, a BPJEPS (E without one) says nothing of it
    ab = node(c, ["obsAbroad"], "[['A', true], ['C', true], ['D', true], ['E', true], ['A', false], ['C', false], ['D', false], ['E', true, 'MPSI']].map(([niveau, stable, voie]) => obsAbroad({niveau, stable, voie}))")
    if [("sans emploi en France" in x, "Céreq comptent aussi" in x) for x in ab] != [(True, False), (True, False), (False, True), (False, False), (False, False), (False, False), (False, True), (True, False)]:
        bad.append(("abroad", ab))
    if "${obsAbroad(e)}" not in c.js or c.js.count("comptent comme sans emploi en France") != 1:
        bad.append("abroad not wired")
    if 'masters de la discipline)` : ""} ${estimTag("calculé à partir des taux publiés par InserSup"' not in c.js:
        bad.append("the masters' figure not said computed")
    v16 = (ROOT / "suptracker" / "robustesse_v16.py").read_text()
    if "return tx_sal * tx_stable / 100.0 + tx_ns" not in v16:
        bad.append("the figure is no longer a product of published rates: read this wording again")
    return not bad, bad or "computed, said so"


@check("EX4 the method page says which year the zones read, as journey.rates_next does")
def ex4(c: Ctx):
    m, bad = c.module("chiffres", CHIFFRES), []
    from suptracker import config
    fn = next((v for k, v in vars(m).items() if callable(v) and getattr(v, "__module__", "") == m.__name__ and "Les fiches de la campagne" in (inspect_src(c.src["chiffres"], k))), None)
    html = " ".join(re.sub(r"<[^>]+>", " ", c.src["chiffres"]).split())
    if fn is None or "s'arrêtent à {esc(latest)}. Ceux de" in html:
        bad.append("old sentence")
    for w in ("Nos zones lisent d'abord le taux d'accès de {esc(camp - 1)}", "Sinon, elles lisent celui de {esc(latest)}", "elles s'arrêtent à {esc(latest)}"):
        if w not in html:
            bad.append(w)
    j = (ROOT / "suptracker" / "journey.py").read_text()
    if "pub = {**orates, **prates, **rates_next(" not in j:
        bad.append("the zones no longer read the newer rate first: the page says they do")
    if not config.YEARS:
        bad.append("no campaign")
    return not bad, bad or "newer rate first, mentions of the last published year"


def inspect_src(src: str, name: str) -> str:
    m = re.search(rf"^def {re.escape(name)}\(.*?(?=^\S|\Z)", src, re.S | re.M)
    return m.group(0) if m else ""


@check("EX5 a re-coded licence lists the licences of the same mention there that left the map (re-derived), as a list to read")
def ex5(c: Ctx):
    A, bad = c.module("avant", AVANT), []
    for n, w in (("Licence - Histoire - Histoire", "histoire"), ("Licence - Histoire", "histoire"), ("Licence Portail Santé - Droit", ""), ("BUT - GEA", ""),
                 ("Licence", ""), (None, ""), ("Licence - Double diplôme - Droit", ""), ("Licence - Économie et gestion - x", "economie et gestion")):
        if A._mention(n) != w:
            bad.append((n, A._mention(n)))
    con = duckdb.connect(str(DB), read_only=True)
    L = A._liens(con)
    from suptracker import carte_suivie as CS
    gone, latest = set(CS.retirees(con, CS.etat(con))), CS._latest(con)
    old = {r[0]: r[1:] for r in con.execute("SELECT cod_aff_form, fili, lib_for_voe_ins, cod_uai FROM core.formation_year WHERE session = ?", [latest]).fetchall()}
    new = {r[0]: r[1:] for r in con.execute("SELECT cod_aff_form, nom_long, type_formation, etab_uai FROM core.carto_nouvelle").fetchall()}
    k = {n: o for n, (g, o) in L["avant"].items() if g == "mention"}
    for n, olds in k.items():
        ment = A.norm(re.split(r"\s+-\s+", new[n][0])[1])
        if "LPS" in new[n][1] or len(set(olds)) != len(olds):
            bad.append((n, "type"))
        bad += [(n, o) for o in olds if o not in gone or old[o][0] != "Licence" or A.norm(re.split(r"\s+-\s+", old[o][1])[1]) != ment or o in L["apres"]]
    if CS.etat(con)["actif"] and len(k) < 50:
        bad.append(("only", len(k)))
    if "sante" not in {g for g, _ in L["avant"].values()} and CS.etat(con)["actif"]:
        bad.append("the health licences lost their list")
    t, t1 = (re.search(rf'^  {x}: "(.*)",$', c.js, re.M) for x in ("mention", "mention1"))
    if not t or not t1 or re.search(r"c'est sans doute la même|chance", t.group(1) + t1.group(1), re.I) or "une licence" not in t1.group(1):
        bad.append("wording")
    if 'd.genre === "mention" && fs.length === 1 && !d.autres' not in c.js or 'une ? "mention1" : d.genre' not in c.js:
        bad.append("the singular is not wired")
    # the closest subject first, then the plainest name: re-derived, « et » and the mention's own words count for nothing
    lib = {r[0]: set(A.norm(f"{r[1] or ''} {r[2] or ''}").split()) for r in con.execute(
        "SELECT cod_aff_form, lib_for_voe_ins, detail_forma FROM core.formation_year WHERE session = ?", [latest]).fetchall()}
    vides = {"et", "de", "des", "la", "les", "licence", "portail", "parcours", "option"}
    for n, olds in k.items():
        sujet = set(A.norm(new[n][0]).split()) - set(A.norm(re.split(r"\s+-\s+", new[n][0])[1]).split()) - vides - A.VIDES
        cle = [(-len(sujet & lib[o]), len(lib[o] - sujet), o) for o in olds]
        if cle != sorted(cle):
            bad.append((n, "order", cle[:4]))
    return not bad, bad[:4] or f"{len(k)} licences"


MUTANTS = (
    ("robf", "a level for one job again", 'if d.get("score") and m.get("n") == 1 and', 'if False and m.get("n") == 1 and', "EX1"),
    ("robf", "every formation reads its first job", 'm.get("n") == 1 and', 'm.get("n") and', "EX1"),
    ("robf", "the formation's repères kept beside", 'out["repere"] = out["repere_national"] = None', "pass", "EX1"),
    ("robf", "the lists keep them", "q, n = {}, {}", "pass", "EX1"),
    ("robf", "the five levels sent again", 'out.pop("echelle", None)', "pass", "EX1"),
    ("js", "the job's name printed raw", 'niveau du seul métier visé, ${esc(ms.nom || "")}', 'niveau du seul métier visé, ${ms.nom || ""}', "EX2"),
    ("js", "the search card silent", "const seul = R && R.seul && R.seul[cod];", "const seul = null;", "EX2"),
    ("js", "« publié » again", '${e.stable ? "calculé par SupCompass à partir des taux publiés par InserSup" : "publié"}', "publié", "EX3"),
    ("js", "a published rate said computed", '${e.stable ? "calculé par SupCompass', '${true ? "calculé par SupCompass', "EX3"),
    ("js", "abroad not counted again", "comptent comme sans emploi en France", "ne comptent pas", "EX3"),
    ("js", "InserSup's rule said of the Céreq survey", '(e.niveau === "A" || e.niveau === "C" || (e.niveau === "E" && e.voie))', "true", "EX3"),
    ("js", "the prépas say nothing of who works abroad", ' || (e.niveau === "E" && e.voie)', "", "EX3"),
    ("js", "InserSup's rule said of a BPJEPS", '(e.niveau === "E" && e.voie)', 'e.niveau === "E"', "EX3"),
    ("js", "the masters' figure said published", 'masters de la discipline)` : ""} ${estimTag("calculé à partir des taux publiés par InserSup", false, true)}', 'masters de la discipline)` : ""}', "EX3"),
    ("robf", "one job listed read as one job opened", "un in METIERS_DIPLOME and", "un and", "EX1"),
    ("robf", "a job after other studies", ' and d.get("methode") != "poursuite"', "", "EX1"),
    ("js", "the warning lost on a one-job card", '${robSeulTxt(seul)}.${dip ? `<br>${esc(dip.trim())}` : ""}</p>`', "${robSeulTxt(seul)}.</p>`", "EX2"),
    ("avant", "sorted on « et »", " - set(_mention(nom).split()) - VIDES", "", "EX5"),
    ("js", "the plural for one licence", 'une ? "mention1" : d.genre', "d.genre", "EX5"),
    ("chiffres", "the zones stop at the last ministry year", "Nos zones lisent d'abord le taux d'accès de {esc(camp - 1)}", "Nos zones lisent le taux d'accès de {esc(latest)}", "EX4"),
    ("avant", "another mention listed", "lic.get((uai, _mention(nom)), [])", "[x for (u, _m), v in lic.items() if u == uai for x in v]", "EX5"),
    ("avant", "a L.AS listed", 'fili.get(cod) == "Licence" and', "True and", "EX5"),
    ("avant", "any diploma's second word read as a mention", 'and norm(p[0]) == "licence" else', "else", "EX5"),
    ("js", "said to be the same formation", "Cet établissement proposait des licences de la même mention, sous d'autres codes.", "C'est sans doute la même formation.", "EX5"),
)


def _ok(fn, c: Ctx) -> bool:
    try:
        return bool(fn(c)[0])
    except Exception:  # noqa: BLE001  (a mutant that breaks the page is caught too)
        return False


@check("EX6 mutation test: every seeded defect is caught")
def ex6(c: Ctx):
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
