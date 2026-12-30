"""Red team of sprint 2, PR 2.2 (owner, 2026-12-27): « Marseille » is a place of the search, a typed job leads to its page.

    python scripts/redteam_lieux_metiers.py [--checks LM1,LM2,...]

  LM1 crafted rows: a city filed by arrondissement only is a place at the middle of its formations; one with its own rows, or whose
      département has the name, is left as it is; « 13e » finds the arrondissement; nothing invented
  LM2 the warehouse: Marseille, Lyon, Paris and the arrondissements read as expected; every other town keeps its position
  LM3 the warehouse: jobs named by the words, re-derived in SQL (exact label), places out, never a near name; hostile words
  LM4 wiring: served by /api/search/codes, shown above the results, escaped, vouvoiement, no chance; README, test, journal
  LM6 the answer to whole searches as students type them (« dentiste à Marseille », « maçon »), through the route itself
  LM5 mutation test: every seeded bug is caught by the check it targets
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import types
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import apitext  # noqa: E402  (sprint 8.3: the server, whole)
import memoire  # noqa: E402
import nodefile  # noqa: E402
from redteam_robustesse import top  # noqa: E402

APP, MET, API = (ROOT / "suptracker" / x for x in ("static/app.js", "metiers.py", "api.py"))
API = apitext.API
DB = ROOT / "data" / "suptracker.duckdb"
NOMS = ("FR_COLL", "foldText", "REGION_NOM", "regionNom", "ANCIENNES_REGIONS", "ACAD_LABEL", "acadLabel", "acadLieu", "acadDe", "lieuKey", "villeLabel", "carteLieux", "carteLieu")
API_SRC = API.read_text(encoding="utf-8")
CHECKS = []


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self):
        self.js, self.met, self.api = (p.read_text(encoding="utf-8") for p in (APP, MET, API))

    def lieux(self, rows, mots):
        prog = "\n".join(top(self.js, n) for n in NOMS if top(self.js, n)) + """
const [R, M] = JSON.parse(require('fs').readFileSync(0, 'utf8')), L = carteLieux(R, null);
console.log(JSON.stringify([M.map((x) => carteLieu(L, x)), [...L.keys()], [...L].filter(([, x]) => x.t === "ville").map(([k, x]) => [k, x.lat, x.lon])]));"""
        r = nodefile.run(["node", "-e", prog], input=json.dumps([rows, mots]), capture_output=True, text=True, timeout=60)
        if r.returncode:
            raise RuntimeError(r.stderr[-500:])
        return json.loads(r.stdout)

    def metiers(self):
        m = types.ModuleType("suptracker._mut_metiers")
        m.__package__, m.__file__ = "suptracker", str(MET)
        exec(compile(self.met, str(MET), "exec"), m.__dict__)  # noqa: S102  our own module, mutated in memory
        return m


def row(ville, lat, lon, dep="99", lib="Ailleurs"):
    return {"ville": ville, "lat": lat, "lon": lon, "dep": dep, "dep_lib": lib, "region": None, "academie": None}


@check("LM1 crafted rows: the city of arrondissements, its middle, nothing invented")
def lm1(c: Ctx):
    rows = [row("Marseille  1er Arrondissement", 43, 5), row("Marseille 13e  Arrondissement", 44, 6), row("Marseille 13e  Arrondissement", 44, 6), row("Marseille  2e  Arrondissement", None, None),
            row("Lyon", 45, 4), row("Lyon 8e  Arrondissement", 46, 5), row("Paris  5e  Arrondissement", 48, 2, "75", "Paris"), row("Dijon", 47, 5), row("Paris  6e  Arrondissement", 48.1, 2.1, "75", "Paris"), row("Paris 6e", 48.2, 2.2, "75", "Paris")]
    (mars, m13, lyon, paris, paris5, lille, paris6, p5), cles, _v = c.lieux(rows, ["marseille", "Marseille 13e", "Lyon", "Paris", "paris 5e arrondissement", "Lille", "paris 6e", "Paris 5e"])
    bad = []
    if not mars or mars["t"] != "ville" or abs(mars["lat"] - 131 / 3) > 1e-9 or abs(mars["lon"] - 17 / 3) > 1e-9:
        bad.append(f"Marseille {mars}")
    if not m13 or m13["lat"] != 44 or not paris5 or paris5["lat"] != 48:
        bad.append(f"an arrondissement {m13} {paris5}")
    if not paris6 or paris6["lat"] != 48.2 or not p5 or p5["lat"] != 48:
        bad.append(f"a town named « Paris 6e » passed over for its arrondissement: {paris6} {p5}")
    if not lyon or lyon["lat"] != 45 or not paris or paris["t"] != "dep" or lille is not None:
        bad.append(f"Lyon {lyon}, Paris {paris}, Lille {lille}")
    if len(cles) != len(set(cles)) or "Paris" in cles:
        bad.append("a name twice")
    return not bad, f"problems {bad}"


@check("LM2 the warehouse: the three cities and every other town")
def lm2(c: Ctx):
    if not DB.exists():
        return True, "skipped: no warehouse"
    import duckdb
    con = duckdb.connect(str(DB), read_only=True)
    q = con.execute("""SELECT ville_etab AS ville, lat, lon, dep, dep_lib, region_etab_aff AS region, acad_mies AS academie FROM core.formation_year
                       WHERE session = (SELECT max(session) FROM core.formation_year)""")
    cols = [d[0] for d in q.description]
    rows = [dict(zip(cols, r)) for r in q.fetchall()]
    con.close()
    (mars, lyon, paris), _cles, villes = c.lieux(rows, ["Marseille", "Lyon", "Paris"])
    first = {}
    for r in rows:
        if r["ville"] and r["lat"] is not None:
            first.setdefault(r["ville"], (r["lat"], r["lon"]))
    m = [(r["lat"], r["lon"]) for r in rows if (r["ville"] or "").startswith("Marseille") and r["lat"] is not None]
    ajout = [k for k, _a, _b in villes if k not in first]
    bad = [k for k, la, lo in villes if k in first and first[k] != (la, lo)][:3]
    if not mars or abs(mars["lat"] - sum(x[0] for x in m) / len(m)) > 1e-6 or not 43.2 < mars["lat"] < 43.4:
        bad.append(f"Marseille {mars}")
    if ajout != ["Marseille"] or not lyon or lyon["t"] != "ville" or not paris or paris["t"] != "dep":
        bad.append(f"added {ajout}, Lyon {lyon}, Paris {paris}")
    return not bad, f"{len(villes)} towns, added {ajout}; problems {bad}"


def plat(x):
    x = unicodedata.normalize("NFD", (x or "").lower().replace("œ", "oe"))
    return " ".join(re.sub(r"[^a-z0-9]+", " ", "".join(ch for ch in x if not unicodedata.combining(ch))).split())


@check("LM3 the warehouse: the job the words name, never a near one")
def lm3(c: Ctx):
    if not DB.exists():
        return True, "skipped: no warehouse"
    import duckdb
    con = duckdb.connect(str(DB), read_only=True)
    MT, noms = c.metiers(), {}
    propres = {}                                           # the jobs' own names; a synonym is another job (« écrivain » under « critique d'art »)
    for mid, nom, lab, kind in con.execute("SELECT met_id, nom, libelle, kind FROM core.onisep_metier LEFT JOIN core.onisep_metier_libelle USING (met_id)").fetchall():
        for x in (nom, lab):
            noms.setdefault(plat(x), set()).add(mid)
            if x == nom or kind == "metier":
                propres.setdefault(plat(x), set()).add(mid)
    bad = []
    for mots, veut in (("dentiste", "MET.870"), ("Chirurgien dentiste", "MET.870"), ("avocats", "MET.33"), ("NOTAIRE", "MET.558"), ("infirmière", "MET.38"), ("architecte", "MET.161"),
                       ("écrivain", "MET.463"), ("journaliste", "MET.45"), ("magistrat", "MET.769"), ("dentiste à", "MET.870"), ("le métier de notaire", "MET.558"), ("kinésithérapeute", "MASSEUR"), ("pompier", "SAPEUR"), ("policier", "GARDIEN"), ("juge", "MAGISTRAT"), ("enseignante", "PROFESSEUR")):
        got = MT.nommes(con, mots)
        if veut.startswith("MET.") and [g[0] for g in got] != [veut] or not veut.startswith("MET.") and not (got and veut.lower() in plat(got[0][1])):
            bad.append(f"{mots}: {got}")
    vides = [x for x in ("droit", "de", "à", "ingénieur", "professeur", "bts mco", "dentist", "av", "", "interprète", "interprètes", "analystes", "contrôleur", "analyste", "ingénieur d'affaires", "<b>avocat</b>", "%", "avocat' OR 1=1 --") if MT.nommes(con, x)]
    if vides:
        bad.append(f"a job invented for {vides}")
    ech = sorted(k for k in noms if len(k) > 3)[::37]
    for k in ech:
        got = MT.nommes(con, k)
        sing = re.sub(r"s\b", "", k)
        permis = propres.get(k, set()) | propres.get(sing, set()) or noms[k] | noms.get(sing, set())
        porte = set() if k in propres or sing in propres else {i for x, ids in propres.items() if f" {k} " in f" {x} " for i in ids}
        siens = noms[k] | noms.get(sing, set())
        muet = bool(porte) and not porte & siens and k not in MT._SURS
        permis = permis & porte if porte & siens else permis
        if muet and not got:
            continue                                       # a synonym that is a word of another job's own name: silent
        if muet or len(got) > 2 or not got or not {g[0] for g in got} <= permis:
            bad.append(f"{k}: {got} vs {sorted(noms[k])[:3]}")
    con.close()
    return not bad, f"16 jobs, 18 words that name none, {len(ech)} labels re-derived; problems {bad[:3]}"


@check("LM4 wiring and wording")
def lm4(c: Ctx):
    bad = []
    if '"metiers": MT.nommes(con, " ".join(w for w in q.split() if not (S.fold(w).split() and set(S.fold(w).split()) <= lieux)) or q)' not in c.api:
        bad.append("not served, or a town kept in the words")
    if 'Vous cherchez le métier « ${esc(nom)} » ? <a class="btnlink" href="#/metiers/${encodeURIComponent(id)}">Voir le métier et les études qui y mènent</a>' not in c.js or "metiers: Array.isArray(d.metiers) ? d.metiers : []" not in c.js:
        bad.append("not shown, or not escaped")
    if c.js.find("cs-metier") > c.js.find("Aucune formation ne correspond.$"):
        bad.append("below the empty result")
    if "redteam_lieux_metiers.py" not in (ROOT / "README.md").read_text(encoding="utf-8") or not (ROOT / "tests" / "test_lieux_metiers.py").exists() or "« Marseille »" not in memoire.texte():
        bad.append("README, test or journal")
    return not bad, f"problems {bad}"


@check("LM6 whole searches through the route: the town and « à » aside, « maçon » is not only Mâcon, no job without its words")
def lm6(c: Ctx):
    if not DB.exists():
        return True, "skipped: no warehouse"
    from fastapi.testclient import TestClient
    from suptracker import api as API
    MT = types.SimpleNamespace(**{k: v for k, v in vars(API.MT).items()})
    MT.nommes, bad = c.metiers().nommes, []
    src = c.api[c.api.index('            "metiers": MT.nommes('):].split("\n", 1)[0].split('"metiers": ', 1)[1].rstrip(",")
    vrai, API.MT = API.MT, MT
    cas = {"dentiste à Marseille": ["MET.870"], "avocat à Lyon": ["MET.33"], "infirmière Nantes": ["MET.38"], "maçon": ["MET.94"], "maçons à Lyon": ["MET.94"],
           "écrivain": ["MET.463"], "droit à Lyon": [], "BTS à Marseille": [], "Marseille": [], "licence informatique": [],
           "avocat Île-de-France": ["MET.33"], "infirmier Seine-Saint-Denis": ["MET.38"], "dentiste à Clermont-Ferrand": ["MET.870"], "notaire Hauts-de-France": ["MET.558"]}
    try:
        cl = TestClient(API.app)
        for q, veut in cas.items():
            d = cl.get("/api/search/codes", params={"q": q}).json()
            lieux = {w for i in d["interpretation"] if i.get("type") == "lieu" for w in API.S.fold(i.get("value")).split()}
            got = eval(src, {"MT": MT, "S": API.S, "con": API._con(), "q": q, "lieux": lieux})  # noqa: S307  the route's own expression, mutated in memory
            if [x[0] for x in got] != veut or (c.api == API_SRC and got != d["metiers"]):
                bad.append(f"{q}: {got} / {d['metiers']}")
    finally:
        API.MT = vrai
    return not bad, f"{len(cas)} searches; problems {bad[:3]}"


def mutants(c: Ctx):
    def m(s, a, b):
        assert s.count(a) == 1, (a, s.count(a))
        return s.replace(a, b)
    yield "LM1", "no city", {"js": m(c.js, "if (!towns.has(v) && !nomsDep.has(lieuKey(v)))", "if (false)")}
    yield "LM1", "Paris over its département", {"js": m(c.js, "if (!towns.has(v) && !nomsDep.has(lieuKey(v)))", "if (!towns.has(v))")}
    yield "LM1", "Lyon moved", {"js": m(c.js, "if (!towns.has(v) && !nomsDep", "if (!nomsDep")}
    yield "LM1", "the first arrondissement's place", {"js": m(c.js, "{ lat: c.lat / c.n, lon: c.lon / c.n }", "{ lat: c.lat, lon: c.lon }")}
    yield "LM1", "« 13e » unread", {"js": m(c.js, '  for (const [label, x] of lieux) if (x.t === "ville" && lieuKey(label).replace(/ arrondissement$/, "") === k) return x;\n', "")}
    yield "LM1", "the arrondissement before the town of that name", {"js": m(c.js, "if (lieuKey(label) === k || lieuKey(", 'if (lieuKey(label) === k || (x.t === "ville" && lieuKey(label).replace(/ arrondissement$/, "") === k) || lieuKey(')}
    yield "LM2", "Paris over its département, real", {"js": m(c.js, "&& !nomsDep.has(lieuKey(v))", "")}
    yield "LM3", "near names", {"met": m(c.met, "list(noms.get(k, ()))", "sorted({x for n in noms if n.startswith(k) for x in noms[n]})")}
    yield "LM3", "search labels unread", {"met": m(c.met, "(0 if kind == \"metier\" else 1, lab)):", "(0, nom)):")}
    yield "LM3", "synonyms beside the job itself", {"met": m(c.met, "if x[0] == trouves[0][0]]", "]")}
    yield "LM3", "its masculine read as a synonym", {"met": m(c.met, "(0 if kind == \"metier\" else 1, lab)", "(1, lab)")}
    yield "LM6", "« à » kept", {"met": m(c.met, "k = k if k in noms else _singulier(sans_liaison(mots))", "k = k")}
    yield "LM6", "« maçon » only a town", {"api": m(c.api, "<= lieux)) or q),", "<= lieux))),")}
    yield "LM6", "the town kept", {"api": m(c.api, "if not (S.fold(w).split() and set(S.fold(w).split()) <= lieux)", "")}
    yield "LM6", "a hyphenated region kept", {"api": m(c.api, "if not (S.fold(w).split() and set(S.fold(w).split()) <= lieux)", "if S.fold(w).strip() not in lieux")}
    yield "LM3", "an ambiguous synonym answered", {"met": m(c.met, "if porteurs and not siens and k not in _SURS:", "if False:")}
    yield "LM3", "plurals unread", {"met": m(c.met, "    k = _singulier(_cle(mots))\n", "    k = _cle(mots)\n").replace("else _singulier(sans_liaison(mots))", "else sans_liaison(mots)")}
    yield "LM3", "a plural past the ambiguity check (Codex, PR 366)", {"met": m(c.met, 'rf"\\b{re.escape(k)}\\b", cle)', 'rf"\\b{re.escape(_cle(mots))}\\b", cle)')}
    yield "LM4", "unescaped", {"js": m(c.js, "le métier « ${esc(nom)} »", "le métier « ${nom} »")}


@check("LM5 mutation test: every seeded bug is caught by the check it targets")
def lm5(c: Ctx):
    by, missed, n, propre = {f.__name__.upper(): f for f in CHECKS}, [], 0, dict(vars(c))
    for cible, nom, over in mutants(c):
        if cible in ("LM2", "LM3", "LM6") and not DB.exists():
            continue
        n += 1
        vars(c).update(over)
        try:
            ok = by[cible](c)[0]
        except Exception:  # noqa: BLE001
            ok = False
        finally:
            vars(c).update(propre)
        if ok:
            missed.append(f"{cible} {nom}")
    return not missed, f"{n - len(missed)}/{n} mutants caught; missed {missed}"


def run(only=None) -> list[dict]:
    c, out = Ctx(), []
    for fn in CHECKS:
        if only and fn.__name__.upper() not in only:
            continue
        try:
            ok, detail = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, detail = False, f"error {type(e).__name__}: {str(e)[:400]}"
        out.append({"ok": bool(ok), "check": fn.check_name, "detail": detail})
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--checks", default="")
    a = ap.parse_args()
    res = run({x.strip().upper() for x in a.checks.split(",") if x.strip()})
    for r in res:
        print("PASS" if r["ok"] else "FAIL", r["check"], "—", r["detail"])
    sys.exit(0 if all(r["ok"] for r in res) else 1)
