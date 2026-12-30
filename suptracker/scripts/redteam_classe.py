"""Red team of « a class opens the search page together » (load test of 26 December 2026).

    python scripts/redteam_classe.py [--db data/suptracker.duckdb] [--real]

CL1 the pieces: joined, they give back every answer byte for byte; a column that does not depend on what it is said to depend on
    stores nothing; an unknown pair or mention gets no answer
CL2 one type of diploma: the whole answer's rows of that type, re-derived apart
CL3 wiring: only bac général without an average, in the page's own form, takes the prepared answer; no turn is taken; the build stores it
    under the warehouse's stamp; without it the route computes, as before
CL4 real: the stored pieces cover the 78 pairs and the 5 mentions; joined answers = the route's own computation, byte for byte
CL5 a typed word with an accent, left as it is or written as an address, gets the same answer
CL6 the load test: words written as the page writes them, growing steps on one server that stop at an error, a visitor who reads
CL7 the compression level, the README, the test's duration
CL8 mutants, in memory
"""
from __future__ import annotations

import argparse
import gzip
import itertools
import json
import random
import re
import sys
import types
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import apitext  # noqa: E402  (sprint 8.3: the server, whole)
SRC = ROOT / "suptracker"
CHECKS: list = []
DEBUT, FIN = "ZONES_PRETES = ", "CHIFFRES_MAX = 40"


def check(name):
    def deco(fn):
        CHECKS.append((name, fn))
        return fn
    return deco


class Ctx:
    def __init__(self, db, real, **src):
        from suptracker import journey as J
        self.db, self.real, self.J = db, real, J
        for k, f in {"carte": SRC / "carte.py", "api": apitext.API, "build": SRC / "build.py", "precomp": SRC / "precomp.py",
                     "charge": ROOT / "scripts" / "charge.py"}.items():
            setattr(self, k, src.get(k) or f.read_text(encoding="utf-8"))
        self.mod = types.ModuleType("zones_lues")
        self.mod.__dict__.update(json=json, gzip=gzip, J=J, TOUS="*")
        i = self.carte.index(DEBUT)
        exec(re.search(r"^LEC_DRAPEAUX = .*?\)", self.carte, re.M).group(0), self.mod.__dict__)
        exec(compile("from __future__ import annotations\n" + self.carte[i:self.carte.index(FIN, i)], "carte.py", "exec"), self.mod.__dict__)


CODS = [7, 12, 40, 1009]
PAIRS, MENTIONS = ["A+B", "A+C", "B+C"], ("sansmention", "ab", "b", "tb", "tbf")


def faux(p, m, casse=None):
    """A made-up answer of the page's form; `casse`: a column that depends on the wrong thing."""
    i, j = PAIRS.index(p), MENTIONS.index(m)
    d = {"petites": ["12"], "sans_chiffres": [], "tous": ["40"] if i else [], "zeros": {"7": {"candidats": 3}},
         "col": {"c": [7, 5, 28, 969], "acces": [50.0, None, 7.5, 100.0], "tz": [50.0, 10.0 * i, 7.5, None], "n": [9, 0, 4, 8],
                 "kt": [j, 0, 1, 2], "kb": [j, 0, 0, 1], "s": [[[1, 2, j]], [], None, [[0, 0, 0]]], "o": [0, 32, 4, i]}}
    if casse == "tz":
        d["col"]["tz"][0] = 60.0 + j
    elif casse == "n":
        d["col"]["n"][0] = 9 + i
    elif casse == "kt":
        d["col"]["kt"][1] = i
    return d


def octets(d) -> bytes:
    return json.dumps(d, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()


@check("CL1 the pieces give back every answer, and nothing is stored when they would not")
def cl1(c):
    z, bad = c.mod.zones_morceaux(None, PAIRS, MENTIONS, lire=faux), []
    if z is None:
        return False, "nothing stored"
    z = json.loads(json.dumps(z))                     # as read back from the store
    bad += [(p, m) for p, m in itertools.product(PAIRS, MENTIONS) if c.mod.zones_joindre(z, p, m) != octets(faux(p, m))]
    for casse in ("tz", "n", "kt"):
        if c.mod.zones_morceaux(None, PAIRS, MENTIONS, lire=lambda p, m: faux(p, m, casse)) is not None:
            bad.append(f"stored although {casse} depends on the other part")
    if c.mod.zones_joindre(z, "A+D", "b") is not None or c.mod.zones_joindre(z, "A+B", "rattrapage") is not None:
        bad.append("an unknown profile is answered")
    return not bad, bad[:5]


@check("CL2 one type of diploma: the rows of that type, nothing else")
def cl2(c):
    bad = []
    for r in range(len(CODS) + 1):
        for keep in itertools.combinations(CODS, r):
            d = faux("A+C", "b")
            got, ici = json.loads(c.mod.zones_filtrer(octets(d), {str(x) for x in keep} | {"999999"})), [CODS.index(x) for x in keep]
            want = {k: [v[i] for i in ici] for k, v in d["col"].items() if k != "c"}
            if list(itertools.accumulate(got["col"].pop("c"))) != list(keep) or got["col"] != want:
                bad.append((keep, "columns"))
            if any(got[k] != [x for x in d[k] if int(x) in keep] for k in ("petites", "sans_chiffres", "tous")) \
                    or got["zeros"] != {k: v for k, v in d["zeros"].items() if int(k) in keep}:
                bad.append((keep, "lists"))
    return not bad, bad[:5]


@check("CL3 wiring: who takes the prepared answer, and what stores it")
def cl3(c):
    bad = []
    route = c.api[c.api.index("def carte_zones("):c.api.index("def _chiffres_body(")]
    cond = 'if moy is None and serie == "bg" and lecture == "colonnes" and vk is None \\\n                and (pret := CA.zones_pretes(con.cursor(), key, dkey, band)) is not None:'
    if cond + "\n            return Response(b\"{}\" if prete else pret, " not in route or route.index(cond) > route.index("ZONES_MEMO.run(build)") or "ZONES_MEMO.get(" not in route:
        bad.append("the route's condition")
    b = c.build
    if not 0 < b.find("corps[carte.ZONES_PRETES] = z") < b.find("precomp.build_corps(con, ") or "zones_morceaux_json(con)) is not None" not in b:
        bad.append("the build")
    if f'"{c.mod.ZONES_PRETES}")' not in re.search(r"^CORPS_NAMES = .*$", c.precomp, re.M).group(0):
        bad.append("the stored names")
    k = duckdb.connect(":memory:")
    try:                                              # no stamp, no pair: the route computes
        if c.mod_pretes(k, ("*", None), "A+B", "b") is not None:
            bad.append("answered without a stamp")
        k.execute("CREATE SCHEMA meta; CREATE SCHEMA core; CREATE TABLE meta.build (key VARCHAR, value VARCHAR); INSERT INTO meta.build VALUES ('corps_stamp', 'x1')")
        if c.mod_pretes(k, ("*", None), "A+B", "b") is not None:
            bad.append("answered without pieces")
        z = json.dumps(c.mod.zones_morceaux(None, PAIRS, MENTIONS, lire=faux)).encode()
        k.execute("CREATE TABLE core.precomp_corps (stamp VARCHAR, name VARCHAR, etag VARCHAR, n_json BIGINT, gz BLOB, digest VARCHAR)")
        k.execute("INSERT INTO core.precomp_corps VALUES ('autre', ?, '', 0, ?, NULL)", [c.mod.ZONES_PRETES, gzip.compress(z)])
        if c.mod_pretes(k, ("*", None), "A+B", "b") is not None:
            bad.append("answered from another build's pieces")
        k.execute("UPDATE core.precomp_corps SET stamp = 'x1'")
        k.execute("UPDATE core.precomp_corps SET gz = ?", [gzip.compress(json.dumps({**json.loads(z), "drapeaux": ["ferme"]}).encode())])
        if c.mod_pretes(k, ("*", None), "A+B", "b") is not None:
            bad.append("pieces built before a flag of the reading was added")
        k.execute("UPDATE core.precomp_corps SET gz = ?", [gzip.compress(z)])
        if c.mod_pretes(k, ("*", None), "A+B", "b") != octets(faux("A+B", "b")) or c.mod_pretes(k, ("*", None), None, "b") is not None:
            bad.append("the stored pieces are not served")
    finally:
        k.close()
    return not bad, bad


def _pretes(self, k, key, dkey, band):
    """zones_pretes as the server runs it, on a small base, with nothing kept from one call to the next."""
    from suptracker import carte as CA
    from suptracker import precomp as PC
    PC._CORPS.clear()
    g = self.mod.__dict__
    g.update(once=CA.once, _ZONES_PRETES={}, __package__="suptracker")
    return g["zones_pretes"](k, key, dkey, band)


Ctx.mod_pretes = _pretes


@check("CL4 real: every pair and mention stored; joined = computed, byte for byte")
def cl4(c):
    if not c.real:
        return True, "skipped: no real warehouse"
    from suptracker import carte as CA
    from suptracker import precomp as PC
    J, con, bad = c.J, duckdb.connect(str(c.db), read_only=True), []
    s = PC.stored(con, CA.ZONES_PRETES)
    if s is None:
        return False, "this warehouse stores no prepared zones: rebuild it"
    z = json.loads(gzip.decompress(s["gzip"]))
    pairs = sorted({J.doublette_key(a, b) for a in J.SPECIALTIES for b in J.SPECIALTIES if a != b})
    if sorted(z["paires"]) != pairs or sorted(z["mentions"]) != sorted(J.MENTIONS):
        bad.append("a pair or a mention is missing")
    rnd = random.Random(20261226)
    par = sorted(CA.once(CA._LAYER, CA._fingerprint(con), lambda: CA._layer(con))[0])
    vus = [("*", rnd.choice(pairs), m) for m in J.MENTIONS] + [(d, rnd.choice(pairs), rnd.choice(J.MENTIONS)) for d in ["Licence", *rnd.sample(par, 4)]]
    for d, p, m in vus:
        key = CA.zone_key(con, d, None)
        if CA.zones_pretes(con, key, p, m) != octets(CA.colonnes(CA.zones(con, *key, p, m, "bg", None, lecture=True))):
            bad.append((d, p, m))
    con.close()
    return not bad, {"compared": len(vus), "pieces": len(z["textes"]), "KB": len(s["gzip"]) // 1024, "bad": bad}


@check("CL5 a typed word with an accent never cuts the connection")
def cl5(c):
    from urllib.parse import parse_qs, quote, urlencode
    bad, g = [], {}
    exec(re.search(r"^ADRESSE = .*$", c.api, re.M).group(0), g)
    ligne = re.search(r'request\.scope\["query_string"\] = (.*)$', c.api, re.M).group(1)
    for mot in ("médecine", "a&b=c", "100 % œuvre", "l'été"):
        ecrit = urlencode({"q": mot})
        for params in (ecrit, f"q={mot}") if "&" not in mot and "%" not in mot else (ecrit,):
            try:
                qs = eval(ligne, {"params": params, "quote": quote, **g}).decode("ascii")
            except UnicodeError:
                bad.append(("not an address", mot))
                continue
            if params == ecrit and qs != ecrit:
                bad.append(("written twice", mot))
            if parse_qs(qs) != {"q": [mot]}:
                bad.append((mot, qs))
    return not bad, bad


@check("CL6 the load test: the page's own writing, growing steps, a visitor who reads")
def cl6(c):
    ch, bad = c.charge, []
    if '{"params": urlencode({"q": rnd.choice(WORDS)})}' not in ch:
        bad.append("words not written as the page writes them")
    if not re.search(r"for k, n in enumerate\(paliers\):.*?errs = montre\(n, rep, wall, out\).*?if errs:\n +break\n", ch, re.S):
        bad.append("the steps go on after an error")
    m = types.ModuleType("charge_lue")
    m.__file__ = str(ROOT / "scripts" / "charge.py")
    exec(compile(ch, "charge.py", "exec"), m.__dict__)
    noms = {n for n, _p, _b in m.visit(random.Random(1), {"forms": [(str(i), "t") for i in range(9)], "mets": ["MET.1"]})}
    if not m.LECTURE or not m.LECTURE < noms:
        bad.append(("a pause before a page nobody opens", sorted(m.LECTURE - noms)))
    if "pause * (0.5 + rnd.random())" not in ch or "if pause and name in LECTURE:" not in ch:
        bad.append("the pause")
    return not bad, bad


@check("CL7 compression level, README, duration")
def cl7(c):
    bad = []
    if "GZipMiddleware, minimum_size=1024, compresslevel=6)" not in c.api:
        bad.append("compression level")
    if "scripts/redteam_classe.py" not in (ROOT / "README.md").read_text(encoding="utf-8"):
        bad.append("README")
    if "tests/test_classe.py" not in json.loads((ROOT / "tests" / "durations.json").read_text()):
        bad.append("durations")
    return not bad, bad


MUTANTS = [
    ("carte", 'z.get("drapeaux") != list(LEC_DRAPEAUX)', "False"),
    ("carte", '(out["commun"] or commun) != commun', "False"), ("carte", 'out["mentions"].get(m, ment) != ment', "False"),
    ("carte", 'out["paires"].get(p, refs) != refs', "False"), ("carte", 'ZP_MENTION = ("c", "acces", "n"), ("kt", "kb", "s")', 'ZP_MENTION = ("c", "acces", "n", "s"), ("kt", "kb")'),
    ("carte", '**z["mentions"][mention_bac]', '**z["mentions"]["b"]'), ("carte", 'if dkey not in z["paires"] or mention_bac not in z["mentions"]:', "if False:"),
    ("carte", "if c in keep]\n    col", "if c not in keep]\n    col"), ("carte", "- int(cods[p]) if p is not None", "- 0 if p is not None"),
    ("carte", "[c for c in v if c in keep]", "v"), ("carte", "{c: x for c, x in v.items() if c in keep}", "v"),
    ("carte", "z = once(_ZONES_PRETES, st, charge)", 'z = {"paires": {}}'),
    ("api", 'if moy is None and serie == "bg" and lecture == "colonnes"', 'if serie == "bg" and lecture == "colonnes"'),
    ("api", "quote(params, safe=ADRESSE).encode(\"ascii\")", 'params.encode("utf-8")'), ("api", "range(33, 127)", "range(48, 123)"),
    ("api", "compresslevel=6", "compresslevel=9"), ("build", "corps[carte.ZONES_PRETES] = z", "pass"),
    ("precomp", ', "carte_zones_bg")', ")"), ("charge", 'urlencode({"q": rnd.choice(WORDS)})', '"q=" + rnd.choice(WORDS)'),
    ("charge", "            if errs:\n                break\n", ""), ("charge", '"/api/metier/{id}"))\n\n\ndef free_port', '"/api/metier"))\n\n\ndef free_port'),
]


@check("CL8 mutants")
def cl8(c):
    rate = []
    for i, (ou, a, b) in enumerate(MUTANTS):
        src = getattr(c, ou)
        if src.count(a) != 1:
            rate.append((i, "anchor", src.count(a)))
            continue
        vu = False
        try:
            m = Ctx(None, False, **{ou: src.replace(a, b)})
        except Exception:
            vu = True
        for name, fn in CHECKS:
            if vu or name[:3] == "CL8":
                break
            try:
                vu = not fn(m)[0]
            except Exception:
                vu = True
        if not vu:
            rate.append((i, a))
    return not rate, {"mutants": len(MUTANTS), "survive": rate}


def run(db, real=False):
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
