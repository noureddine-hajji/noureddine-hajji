"""Red team of the lighter « Compléter ma liste » (load test of 26 December 2026).

    python scripts/redteam_liste_legere.py [--db data/suptracker.duckdb] [--real]

LL1 real: the filières read alone give the answer of the whole types, byte for byte (bacs, averages, paid, « plus », the page's pool)
LL2 real: one reading per request, and at most a third of the formations of the types for a list of licences and BTS
LL3 the rounding of « Où je me situe »: the value of its plain definition on hard numbers, written again here
LL4 mutants, in memory
LL5 real: Plan B reads its filières alone too (sprint 4), the answer of the whole types byte for byte, half of them at most for a licence de droit; its mutants
LL6 real: the home is kept by the CDN for one deployment, never without its warehouse; an absurd year is refused and never kept; its mutants
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import apitext  # noqa: E402  (sprint 8.3: the server, whole)
from suptracker import journey as J, planb as PB, voeux as VX  # noqa: E402

CHECKS: list = []


def check(name):
    def deco(fn):
        CHECKS.append((name, fn))
        return fn
    return deco


class Ctx:
    def __init__(self, db=None, real=False):
        self.real = real
        if real:
            import duckdb
            self.con = duckdb.connect(str(db), read_only=True)


def entiers(con, plan, listed, dkey, mention, academie, **kw):
    """The old reading: every formation of every type, and the untyped ones of the related filières, one query each."""
    out = {}
    for tk, fil, mine, rel, reads in plan:
        for t in reads:
            only = J.untyped_codes(con, sorted(rel)) if t == J.SANS_TYPE else None
            vus = {f["cod_aff_form"] for f in out.get(t, [])}
            out.setdefault(t, []).extend(f for f in J.stage2(con, dkey, mention, t, academie, only=only, **kw)["formations"] if f["cod_aff_form"] not in vus)
    return out


def listes(con, n, graine=11):
    r = random.Random(graine)
    par = con.execute("""SELECT acad_mies, list(cod_aff_form ORDER BY nb_voe_pp DESC, cod_aff_form)[1:60] FROM core.formation_year
        WHERE session = (SELECT max(session) FROM core.formation_year) AND acad_mies IS NOT NULL GROUP BY 1 ORDER BY 1""").fetchall()
    sans = J.untyped_codes(con)
    paires = [x for x, in con.execute("SELECT DISTINCT doublette_key FROM core.spe_doublette ORDER BY 1").fetchall()]
    for i in range(n):
        a, codes = r.choice(par)
        ids = r.sample(codes, min(len(codes), r.choice([1, 3, 6]))) + (r.sample(sans, 1) if sans and i % 3 == 0 else [])
        serie, moy = ("bg", "bt", "bp")[i % 3], (13.1 if i % 4 == 1 else None)
        yield ids, dict(serie=serie, dkey=r.choice(paires) if serie == "bg" else None, mention="ab" if moy else r.choice(["sansmention", "ab", "b"]),
                        moyenne=moy, academie=a if i % 2 else None, include_paid=i % 5 == 0, plus=True, pool=i % 4 == 2)


REFERENCE: dict = {}                                   # the old reading's answers, computed once: the mutants are compared with them


def pareil(con, n):
    neuf, bad = VX._lues, []
    try:
        for i, (ids, kw) in enumerate(listes(con, n)):
            if i not in REFERENCE:
                VX._lues = entiers
                REFERENCE[i] = json.dumps(VX.completer(con, ids, **kw), default=str)
            VX._lues = neuf
            if json.dumps(VX.completer(con, ids, **kw), default=str) != REFERENCE[i]:
                bad.append((kw["serie"], ids))
    finally:
        VX._lues = neuf
    return bad


@check("LL1 real: the filières read alone give the answer of the whole types, byte for byte")
def ll1(c, n=18):
    if not c.real:
        return True, "skipped: no real warehouse"
    bad = pareil(c.con, n)
    return not bad, {"lists": n, "bad": bad[:3]}


@check("LL2 real: one reading per request, of a third of the types' formations at most")
def ll2(c):
    if not c.real:
        return True, "skipped: no real warehouse"
    ids = [x for x, in c.con.execute("""SELECT min(cod_aff_form) FROM core.formation_year WHERE session = (SELECT max(session) FROM core.formation_year)
        AND fil_lib_voe_acc IN ('Droit', 'Psychologie', 'Management Commercial Opérationnel', 'Techniques de commercialisation') GROUP BY fil_lib_voe_acc""").fetchall()]
    vus, vrai = [], J.stage2

    def compte(con, dkey, mention, t, *a, **k):
        r = vrai(con, dkey, mention, t, *a, **k)
        vus.append((len(k["only"]) if k.get("only") is not None else None, k.get("types") or [t]))
        return r
    J.stage2 = compte
    try:
        VX.evaluate(c.con, ids, serie="bt", mention="ab")
        avant = len(vus)
        VX.completer(c.con, ids, serie="bt", mention="ab", plus=True)
    finally:
        J.stage2 = vrai
    lus = vus[2 * avant:]                                                  # after the list's own reading, done again by the card
    if len(ids) != 4 or len(lus) != 1 or lus[0][0] is None:
        return False, {"lists": len(ids), "readings": [x[0] for x in lus]}
    tous = c.con.execute("""SELECT count(*) FROM core.formation_year JOIN core.taxonomy_link USING (session, cod_aff_form)
        JOIN core.taxonomy_rule USING (rule_id) WHERE session = (SELECT max(session) FROM core.formation_year) AND list_contains(?, spe_type_key)""", [lus[0][1]]).fetchone()[0]
    return 3 * lus[0][0] <= tous, {"read": lus[0][0], "types hold": tous}


def simple(v):
    """The rule in plain words: six decimals, unless a printed form (0 or 1 decimal, of the value or of its percent) is near a half-step."""
    pres = any(abs(abs(v) * s - math.floor(abs(v) * s) - 0.5) < 1e-5 * s for s in (1, 10, 100, 1000))
    return v if pres else round(v, 6)


@check("LL3 the rounding: the value of its plain definition, and nothing else touched")
def ll3(c):
    r, bad = random.Random(5), []
    vals = [r.choice([r.random(), 100 * r.random(), -r.random(), r.randint(0, 4000) / 2000 + r.choice([0, 1e-6, -1e-6, 9.9e-6, 1.01e-5, 9.9e-5]), 1e6 * r.random()]) for _ in range(60000)]
    bad += [v for v in vals if J._round(v) != simple(v)][:4]
    o = {"a": [1, True, None, "0.1234567", (0.1234567, {"b": 0.74449994})], "c": 2.00000049}
    if J._round(o) != {"a": [1, True, None, "0.1234567", [0.123457, {"b": 0.74449994}]], "c": 2.0}:
        bad.append(J._round(o))
    f = {"zone": "securite", "cdf": 0.1234567, "bg": 1, "trend": [{"cdf": 0.7654321}]}
    if J.public_stage2({"x": 1, "formations": [f]}) != {"x": 1, "formations": [{"zone": "securite", "cdf": 0.123457, "trend": [{"cdf": 0.765432}]}]}:
        bad.append("public_stage2")
    return not bad, bad


VOEUX_MUTANTS = [("the list itself not read", ' OR list_contains($l, fy.cod_aff_form))', ")"), ("untyped formations lost", "coalesce(r.spe_type_key, '{J.SANS_TYPE}') FROM", "r.spe_type_key FROM"),
                 ("the answer cut", "limit=len(codes) + 1", "limit=40"), ("an average forgotten", "limit=len(codes) + 1, **kw)", "limit=len(codes) + 1, **{**kw, 'moyenne': None})"),
                 ("one filière only", "for x in p[3]}", "for x in list(p[3])[:1]}"), ("one type only", "types=types_, limit", "types=types_[:1], limit")]
JOURNEY_MUTANTS = [("tenths not guarded", "abs(v * 10 % 1.0 - 0.5) < 1e-5 * 10", "False"), ("thousandths not guarded", "abs(v * 1000 % 1.0 - 0.5) < 1e-5 * 1000", "False"),
                   ("units not guarded", "abs(v % 1.0 - 0.5) < 1e-5", "False"), ("integers rounded away", "o if r == o or _near_tie(o) else r ", "r ")]


def mutant(mod, a, b):
    import types
    src = apitext.chemin(mod.__file__).read_text(encoding="utf-8")
    if src.count(a) != 1:
        return None
    m = types.ModuleType(mod.__name__ + "_mutant")
    m.__package__, m.__file__ = "suptracker", mod.__file__
    sys.modules[m.__name__] = m
    exec(compile(src.replace(a, b), mod.__file__, "exec"), m.__dict__)
    return m


@check("LL4 mutants")
def ll4(c):
    global J, VX
    rate, vj, vv, n = [], J, VX, len(JOURNEY_MUTANTS)
    try:
        for nom, a, b in JOURNEY_MUTANTS:
            J = mutant(vj, a, b)
            if J is None or ll3(c)[0]:
                rate.append(nom)
        J = vj
        for nom, a, b in VOEUX_MUTANTS if c.real else []:
            n += 1
            VX = mutant(vv, a, b)
            try:
                if VX is None or not pareil(c.con, 12):
                    rate.append(nom)
            except Exception:
                pass
    finally:
        J, VX = vj, vv
    return not rate, {"mutants": n, "survive": rate}


def tout(con, labels, types_, listed, dkey, mention, academie, **kw):
    """The old reading of Plan B: every formation of each type, and the untyped ones of the related filières."""
    return {t: J.stage2(con, dkey, mention, t, academie, only=J.untyped_codes(con, labels) if t == J.SANS_TYPE else None, **kw)["formations"] for t in types_}


def cibles(con, n, graine=7):
    r = random.Random(graine)
    codes = [x for x, in con.execute("""SELECT cod_aff_form FROM core.formation_year WHERE session = (SELECT max(session) FROM core.formation_year)
        ORDER BY hash(cod_aff_form) LIMIT 200""").fetchall()]
    sans, paires = J.untyped_codes(con), [x for x, in con.execute("SELECT DISTINCT doublette_key FROM core.spe_doublette ORDER BY 1").fetchall()]
    # a filière with related ones, in more than one type of formation: what the reading must not lose
    latest, double = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0], []
    for cod, fil in con.execute("""SELECT min(cod_aff_form), fil_lib_voe_acc FROM core.formation_year WHERE session = ? AND fil_lib_voe_acc IS NOT NULL
        GROUP BY 2 ORDER BY hash(fil_lib_voe_acc) LIMIT 150""", [latest]).fetchall():
        rel = VX.related_filieres(con, latest, fil)
        if len(rel) > 1 and len(set().union(*rel.values())) > 1:
            double.append(cod)
        if len(double) == 6:
            break
    for i in range(n):
        serie, moy = ("bg", "bt", "bp")[i % 3], (13.1 if i % 4 == 1 else None)
        cod = r.choice(sans if sans and i % 5 == 0 else double if double and i % 4 == 2 else codes)
        yield cod, dict(serie=serie, dkey=r.choice(paires) if serie == "bg" else None, mention="ab" if moy else r.choice(["sansmention", "ab", "b"]),
                        moyenne=moy, academie=r.choice(["Lille", "Toulouse", None]), include_paid=i % 2 == 0, pool=i % 4 == 2)


PLAN_REF: dict = {}


def plan_pareil(con, n):
    neuf, bad = VX.lues, []
    try:
        for i, (cod, kw) in enumerate(cibles(con, n)):
            if i not in PLAN_REF:
                VX.lues = tout
                PLAN_REF[i] = json.dumps(PB.plan_b(con, cod, **kw), default=str)
            VX.lues = neuf
            if json.dumps(PB.plan_b(con, cod, **kw), default=str) != PLAN_REF[i]:
                bad.append((kw["serie"], cod))
    finally:
        VX.lues = neuf
    return bad


PLANB_MUTANTS = [("its own filière only", "VX.lues(con, sorted(rel), types", "VX.lues(con, [filiere], types"), ("its own type only", "sorted(rel), types, [cod]", "sorted(rel), types[:1], [cod]"),
                 ("an average forgotten", "moyenne=moyenne, voie=voie)\n    rows", "moyenne=None, voie=voie)\n    rows"), ("the académie forgotten", "[cod], dkey, mention, academie, ", "[cod], dkey, mention, None, "),
                 ("another order", "for f in par_type.get(t, [])]", "for f in reversed(par_type.get(t, []))]"), ("the pair forgotten", "[cod], dkey, mention", "[cod], None, mention")]


@check("LL5 real: Plan B reads its filières alone, the answer of the whole types byte for byte")
def ll5(c, n=20):
    if not c.real:
        return True, "skipped: no real warehouse"
    global PB
    bad, vus, vrai = plan_pareil(c.con, n), [], J.stage2

    def compte(con, dkey, mention, t, *a, **k):
        vus.append((len(k["only"]) if k.get("only") is not None else None, k.get("types") or [t]))
        return vrai(con, dkey, mention, t, *a, **k)
    droit = c.con.execute("""SELECT min(cod_aff_form) FROM core.formation_year WHERE session = (SELECT max(session) FROM core.formation_year)
        AND fil_lib_voe_acc = 'Droit'""").fetchone()[0]
    J.stage2 = compte
    try:
        PB.plan_b(c.con, droit, serie="bt", mention="ab")
    finally:
        J.stage2 = vrai
    tous = c.con.execute("""SELECT count(*) FROM core.formation_year JOIN core.taxonomy_link USING (session, cod_aff_form)
        JOIN core.taxonomy_rule USING (rule_id) WHERE session = (SELECT max(session) FROM core.formation_year) AND list_contains(?, spe_type_key)""", [vus[0][1]]).fetchone()[0]
    if len(vus) != 1 or vus[0][0] is None or 2 * vus[0][0] > tous:
        bad.append({"readings": [v[0] for v in vus], "types hold": tous})
    alive, vp = [], PB
    try:
        for nom, a, b in PLANB_MUTANTS:
            PB = mutant(vp, a, b)
            try:
                if PB is None or not plan_pareil(c.con, n):
                    alive.append(nom)
            except Exception:
                pass
    finally:
        PB = vp
    return not bad and not alive, {"answers": n, "bad": bad[:3], "read for a licence de droit": vus[0][0], "types hold": tous, "mutants": len(PLANB_MUTANTS), "survive": alive}


def routes(api, con) -> list:
    """What the four routes that read a year, and the home, answer; `con` gives them the real warehouse."""
    from fastapi.testclient import TestClient

    from suptracker import cache as CACHE
    api._con, bad = lambda: con, []
    cl = TestClient(api.app, raise_server_exceptions=False)
    cod = con.execute("SELECT min(cod_aff_form) FROM core.formation_year WHERE session = (SELECT max(session) FROM core.formation_year)").fetchone()[0]
    for u in (f"/api/formation/{cod}?", "/api/specialites?", "/api/filiere?fil=Droit&"):
        for an, code in (("", 200), ("session=2025", 200), ("session=1", 422), ("session=99999999999999", 422), ("session=2018", 422), ("session=2099", 422)):
            r = cl.get(u + an)
            if r.status_code != code or (code == 422) != (r.headers.get("cache-control") == "no-store"):
                bad.append((u + an, r.status_code, r.headers.get("cache-control")))
    if cl.post("/api/compare", json={"params": f"ids={cod}&session=1"}).status_code != 422 or cl.post("/api/compare", json={"params": f"ids={cod}"}).status_code != 200:
        bad.append("the comparator's year")
    if cl.get("/").headers.get("cache-control") != CACHE.PAGE:
        bad.append("the home is not kept")
    from suptracker import profil_officiel as POF

    def panne(_):
        raise RuntimeError("no warehouse")
    vraie = POF.recente
    try:
        for f, want, mot in ((panne, "no-cache", "a home without its warehouse is kept"), (lambda _: None, CACHE.PAGE, "the home is no longer kept once the ministry has caught up")):
            POF.recente = f
            if cl.get("/").headers.get("cache-control") != want:
                bad.append(mot)
    finally:
        POF.recente = vraie
    return bad


API_MUTANTS = [("any year", "Query(ge=config.YEARS[0], le=config.LATEST_YEAR + 1)", "Query()"), ("one route without the bound", "def filiere(fil: str, session: Campagne", "def filiere(fil: str, session: int | None"),
               ("the home never kept", '"no-cache" if lu == 0 else CACHE.PAGE', '"no-cache"'), ("a poor home kept", '"no-cache" if lu == 0 else CACHE.PAGE', "CACHE.PAGE"),
               ("not kept once the ministry has caught up", '"no-cache" if lu == 0', '"no-cache" if not lu')]


@check("LL6 real: the home kept for one deployment, never without its warehouse; an absurd year refused, never kept")
def ll6(c):
    if not c.real:
        return True, "skipped: no real warehouse"
    from suptracker import api
    src, vrai = apitext.API.read_text(encoding="utf-8"), api._con
    try:
        bad = routes(api, c.con)
    finally:
        api._con = vrai
    # one answer, one reading of what it asks twice (tables.une_reponse): Plan B, Mes vœux, « Compléter »
    bad += [w for w in ("PB.plan_b(", "VX.evaluate(", "VX.completer(") if f"_GARDE.run(TB.reponse_unique(lambda: {w}" not in src]
    alive = []
    for nom, a, b in API_MUTANTS:
        m = mutant(api, a, b)
        if m is None or not routes(m, c.con):
            alive.append(nom)
    return not bad and not alive, {"bad": bad[:4], "mutants": len(API_MUTANTS), "survive": alive}


def run(db=None, real=False):
    c, out = Ctx(db, real), []
    for name, fn in CHECKS:
        try:
            ok, detail = fn(c)
        except Exception as exc:
            ok, detail = False, f"{type(exc).__name__}: {exc}"
        out.append({"check": name, "ok": bool(ok), "detail": detail})
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(ROOT / "data" / "suptracker.duckdb"))
    ap.add_argument("--real", action="store_true")
    a = ap.parse_args()
    res = run(a.db, a.real)
    for r in res:
        print("PASS" if r["ok"] else "FAIL", r["check"], "" if r["detail"] in ([], "") else r["detail"])
    sys.exit(0 if all(r["ok"] for r in res) else 1)
