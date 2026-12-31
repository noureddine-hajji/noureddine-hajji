"""Red team of « allège aussi le comparateur avant le gel » (owner, 2026-12-23).

    python scripts/redteam_comparateur.py [--db data/suptracker.duckdb] [--real]

  CP1 the same answer: each column = the route's own readers called apart, whatever is already kept, in any order, with a code
      twice, by campaign; an unknown code is a 404 and is never kept
  CP2 the peak: what is known is answered while every turn is taken and the queue is full; the rest is refused (503, 5 s)
  CP3 what is kept: under the formation and its campaign only (a profile in the request changes nothing), within the budget,
      nothing left when the warehouse or its connection changes
  CP4 the lightened readers: the residences and restaurants around a place = every one measured by an own distance; the
      apprenticeship offers by formation = the offers read one by one
  CP5 wiring: README, test file, CI duration
  CP6 mutation test of CP1-CP4 (in memory)
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
import threading
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import apitext  # noqa: E402  (sprint 8.3: the server, whole)
NAMES = ("record", "complement", "carto_nom", "admis", "peers", "history", "warnings", "reconnaissance", "vie", "tension", "apprenti",
         "taux_suivant", "hors_carte")


def ask(tc, ids, extra=""):
    r = tc.post("/api/compare", json={"params": "ids=" + ",".join(ids) + extra})
    return r.status_code, r.json(), r.headers


def cp1(X) -> tuple[list, str]:
    api, tc, cods, bad = X.api, X.tc, X.cods, []
    api.COMPARE_GARDE.clear()
    want = {}
    for c in cods:
        f = api._compare_item(c, None)
        want[c] = json.loads(json.dumps(api.jsonable_encoder({k: f[k] for k in NAMES})))
    for ids in (cods[:3], cods[2:6], cods[5::-1], [cods[0], cods[0]], cods[:6]):
        for turn in ("first", "kept"):
            st, d, h = ask(tc, ids)
            if st != 200 or d != {"formations": [want[c] for c in ids]} or not h["content-type"].startswith("application/json"):
                bad.append(("another answer", ids, turn, st))
    for c, y in X.older:
        a, b = ask(tc, [c], f"&session={y}")[1], ask(tc, [c])[1]
        if a["formations"][0]["record"]["session"] != y or b["formations"][0]["record"]["session"] == y:
            bad.append(("the campaign asked is not the one answered", c, y))
    for _ in range(2):
        st, d, _ = ask(tc, [cods[0], "inconnu", cods[1]])      # sprint 10: named, and the others stay
        if st != 200 or d != {"formations": [want[cods[0]], want[cods[1]]], "absents": ["inconnu"]}:
            bad.append("an unknown code hides the others or is not named")
        if ask(tc, ["inconnu"])[0] != 404:
            bad.append("unknown codes only: not a 404")
    if ask(tc, [])[1] != {"formations": []}:
        bad.append("empty basket")
    return bad, f"{len(cods)} formations, {len(X.older)} read for an earlier campaign too"


def cp2(X) -> tuple[list, str]:
    api, tc, cods, bad = X.api, X.tc, X.cods, []
    g = api.COMPARE_GARDE
    waiting = api.ZONES_QUEUE + api.CHIFFRES_QUEUE + g.queue
    if waiting > 20 or not 1 <= g.wait <= 8 or not 1 <= g.parallel <= 8:
        bad.append(("too many of the 40 worker threads may wait", waiting, g.wait))
    g.clear()
    ask(tc, cods[:2])
    built = g.builds
    ask(tc, cods[:2])
    if g.builds != built:
        bad.append("a known comparison takes a turn")
    ask(tc, cods[2:6])
    if g.builds != built + 1:
        bad.append(("one comparison, several turns", g.builds - built))
    stop, held = threading.Event(), []
    saved, g.queue = g.queue, 0                       # the queue is full: a turn is free or the request is refused at once
    try:
        for _ in range(g.parallel):
            t = threading.Thread(target=lambda: g.run(lambda: stop.wait(20)))
            t.start()
            held.append(t)
        while g.running < g.parallel:
            stop.wait(0.01)
        if ask(tc, cods[:2])[0] != 200:
            bad.append("a known comparison is refused at the peak")
        st, d, h = ask(tc, [cods[0], cods[7]])
        if st != 503 or h.get("retry-after") != "5" or "Réessayez" not in d["detail"]:
            bad.append(("the unknown column is not refused politely", st))
    finally:
        g.queue = saved
        stop.set()
        for t in held:
            t.join()
    return bad, f"{g.parallel} turns held: known columns answered, the others asked to retry"


def cp3(X) -> tuple[list, str]:
    api, tc, cods, bad = X.api, X.tc, X.cods, []
    g = api.COMPARE_GARDE
    g.clear()
    ask(tc, cods[:2])
    n = g.builds
    ask(tc, cods[:2], "&serie=bg&moy=14.2&bg=MATHS|SES")
    if g.builds != n or {k for k in g._kept} != {(c, None) for c in cods[:2]}:
        bad.append(("kept under something else than the formation and its campaign", list(g._kept)[:3]))
    api._DUCK["epoch"] += 1
    ask(tc, cods[:1])
    if g.builds != n + 1 or len(g._kept) != 1:
        bad.append("an answer of the former warehouse is served")
    saved, g.max_bytes = g.max_bytes, 60_000
    try:
        for i in range(0, len(cods) - 3, 4):
            ask(tc, cods[i:i + 4])
        real = sum(len(v) for v in g._kept.values())
        if real > g.max_bytes or real != g._size or not g._kept:
            bad.append(("the budget is not held", real, g._size, g.max_bytes))
        k, v = next(iter(g._kept.items()))
        g.keep(g._stamp, k, v)
        if g._size != sum(len(x) for x in g._kept.values()):
            bad.append("the same answer counted twice")
    finally:
        g.max_bytes = saved
        g.clear()
    return bad, "formation + campaign only, budget held, emptied with the warehouse"


def own_km(a, b, c, d) -> float:
    p, q, w = math.radians(a), math.radians(c), math.radians(d - b)
    x = math.hypot(math.cos(q) * math.sin(w), math.cos(p) * math.sin(q) - math.sin(p) * math.cos(q) * math.cos(w))
    return 6371.0 * math.atan2(x, math.sin(p) * math.sin(q) + math.cos(p) * math.cos(q) * math.cos(w))


def cp4(X) -> tuple[list, str]:
    con, bad, n = X.con, [], 0
    crous = con.execute("SELECT lat, lon FROM core.vie_crous").fetchall()
    resto = con.execute("SELECT * FROM core.vie_resto").fetchall()
    # beside the ordinary places, those with a residence just inside the radius to the north or south
    for c in X.places:
        v = X.VIE.for_formation(con, c)
        if not v or v["lat"] is None:
            continue
        la, lo = con.execute("SELECT lat, lon FROM core.formation_year WHERE cod_aff_form = ? ORDER BY session DESC LIMIT 1", [c]).fetchone()
        n += 1
        a = sum(own_km(la, lo, x, y) <= 10 for x, y in crous)
        b = sum(own_km(la, lo, x, y) <= 2 for _n, x, y in resto)
        if (v["crous_n"], v["resto_n"]) != (a, b):
            bad.append((c, "residences, restaurants", v["crous_n"], v["resto_n"], "expected", a, b))
    want = {}
    for o in X.CA.apprentissage(con):
        for c in o["rattachee"]:
            want.setdefault(c, []).append(o["cod_aff_form"])
    got = {c: [o["cod_aff_form"] for o in L] for c, L in X.CA.offres_par_formation(con).items()}
    if got != want or {c: [o["cod_aff_form"] for o in L] for c, L in X.CA.offres_par_formation(con).items()} != want:
        bad.append(("offers by formation", len(got), len(want)))
    return bad, f"{n} places, {len(want)} formations with an apprenticeship offer"


def cp5() -> tuple[list, str]:
    bad = []
    if "redteam_comparateur.py" not in (ROOT / "README.md").read_text():
        bad.append("README")
    if "tests/test_comparateur.py" not in json.loads((ROOT / "tests" / "durations.json").read_text()):
        bad.append("CI duration")
    return bad, "documented and timed"


def cp7(X) -> tuple[list, str]:
    """A long list (audit 12): six codes are kept before any is resolved, and an address over the bound is refused."""
    api, tc, cods, bad = X.api, X.tc, X.cods, []
    api.COMPARE_GARDE.clear()
    real, seen = api.CSV.principal, []

    def counted(con, c):
        seen.append(c)
        return real(con, c)

    api.CSV.principal = counted
    try:
        want = ask(tc, cods[:6])[1]
        for label, ids in (("seven formations", cods[:7]), ("six formations then unknown codes", cods[:6] + ["9%05d" % i for i in range(20)])):
            del seen[:]
            st, d, _ = ask(tc, ids)
            if st != 200 or d != want:
                bad.append((label, "not the first six", st))
            if len(seen) > 6:
                bad.append((label, f"{len(seen)} codes resolved"))
        del seen[:]
        long = ",".join("9%05d" % i for i in range(60))                 # 419 characters: over the bound of every list route
        for how, r in (("GET", tc.get("/api/compare", params={"ids": long})), ("POST", tc.post("/api/compare", json={"params": "ids=" + long}))):
            if r.status_code != 422:
                bad.append((how, "an address over the bound is answered", r.status_code))
        if seen:
            bad.append(("a refused address resolved codes", len(seen)))
        if tc.get("/api/compare").status_code != 422:
            bad.append("no list at all is not refused")
    finally:
        api.CSV.principal = real
    return bad, "six codes kept before they are resolved; 60 codes in one address refused, none resolved"


class X:
    """What the checks read: the app on the warehouse, and some formations."""

    def __init__(self, real: bool):
        from fastapi.testclient import TestClient
        from suptracker import api, carte, vie
        self.api, self.CA, self.VIE, self.tc = api, carte, vie, TestClient(api.app)
        self.con = api._con().cursor()
        q = lambda s: [r[0] for r in self.con.execute(s).fetchall()]  # noqa: E731
        last = "session = (SELECT max(session) FROM core.formation_year)"
        self.cods = q(f"SELECT cod_aff_form FROM core.formation_year WHERE {last} ORDER BY hash(cod_aff_form) LIMIT {60 if real else 12}")
        self.older = self.con.execute(f"""SELECT cod_aff_form, min(session) FROM core.formation_year WHERE cod_aff_form IN
            (SELECT cod_aff_form FROM core.formation_year WHERE {last}) GROUP BY 1 HAVING count(*) > 1 ORDER BY hash(cod_aff_form) LIMIT 3""").fetchall()
        self.places = q(f"SELECT cod_aff_form FROM core.formation_year WHERE {last} ORDER BY hash(cod_aff_form) LIMIT {400 if real else 60}") + q(
            f"""SELECT DISTINCT f.cod_aff_form FROM core.formation_year f JOIN core.vie_crous c ON abs(f.lat - c.lat) BETWEEN 0.086 AND 0.0899
                AND abs(f.lon - c.lon) < 0.012 WHERE f.{last} ORDER BY 1 LIMIT 40""")


def patched(module, old: str, new: str):
    """The module's source with one edit, run apart (nothing written)."""
    src = Path(module.__file__).read_text()
    if src.count(old) != 1:
        raise LookupError(f"anchor found {src.count(old)} times: {old[:60]}")
    m = types.ModuleType(module.__name__)
    m.__file__, m.__package__ = module.__file__, "suptracker"
    exec(compile(src.replace(old, new), module.__file__, "exec"), m.__dict__)  # noqa: S102 - our own source
    return m


def route(api, old: str, new: str):
    """api._compare_answer with one edit, in the module's own namespace."""
    src = re.search(r"^def _compare_answer\(.*?(?=^\S)", apitext.API.read_text(), re.S | re.M).group(0)
    if src.count(old) != 1:
        raise LookupError(f"anchor found {src.count(old)} times: {old[:60]}")
    apitext.poser(api, src.replace(old, new))


MUTANTS = [
    ("the campaign not in the key", "route", "peek(stamp, (c, session))", "peek(stamp, c)", "keep(stamp, (c, session), known[c])", "keep(stamp, c, known[c])", cp1),
    ("the codes sorted", "route", "for c in cods:\n            if", "for c in sorted(cods):\n            if", None, None, cp1),
    ("nothing kept", "route", "if stamp[0]:\n", "if False:\n", None, None, cp2),
    ("a turn taken for what is known", "route", "_run() if all(known.get(c) for c in cods) else COMPARE_GARDE.run(_run)", "COMPARE_GARDE.run(_run)", None, None, cp2),
    ("every code resolved before six are kept", "route", "[c.strip() for c in ids.split(\",\") if c.strip()][:COMPARE_MAX]]", "[c.strip() for c in ids.split(\",\") if c.strip()]][:COMPARE_MAX]", None, None, cp7),
    ("seven formations kept", "route", "[:COMPARE_MAX]]", "[:COMPARE_MAX + 1]]", None, None, cp7),
    ("the former warehouse served", "route", '_DUCK["epoch"])', "0)", None, None, cp3),
    ("no budget", "garde", "            self._kept[key] = value\n            while self._size > self.max_bytes:", "            self._kept[key] = value\n            while False:", None, None, cp3),
    ("counted twice", "garde", 'len(value) - len(self._kept.pop(key, b""))', "len(value)", None, None, cp3),
    ("a window too narrow", "vie", "KM_PAR_DEGRE = 111.0", "KM_PAR_DEGRE = 118.0", None, None, cp4),
    ("offers lost", "carte", 'for a in apprentissage(con):\n        for cod in a["rattachee"]:', 'for a in apprentissage(con):\n        for cod in a["rattachee"][:1]:', None, None, cp4),
]


def cp6(x) -> tuple[list, str]:
    from suptracker import garde
    missed, api = [], x.api
    for name, where, old, new, old2, new2, chk in MUTANTS:
        keep = (api._compare_answer, api.COMPARE_GARDE, x.VIE, x.CA)
        try:
            if where == "route":
                src = apitext.API.read_text()
                if old2:                               # two edits that go together
                    body = re.search(r"^def _compare_answer\(.*?(?=^\S)", src, re.S | re.M).group(0)
                    if body.count(old) != 1 or body.count(old2) != 1:
                        raise LookupError(old)
                    apitext.poser(api, body.replace(old, new).replace(old2, new2))
                else:
                    route(api, old, new)
            elif where == "garde":
                g = keep[1]
                api.COMPARE_GARDE = patched(garde, old, new).Memo(g.max_bytes, g.parallel, g.wait, g.queue)
            elif where == "vie":
                x.VIE = patched(x.VIE, old, new)
            else:
                x.CA = patched(x.CA, old, new)
            try:
                caught = bool(chk(x)[0])
            except LookupError:
                raise
            except Exception:  # noqa: BLE001 - a crash is a catch
                caught = True
            if not caught:
                missed.append(name)
        except LookupError as exc:
            missed.append(f"{name}: {exc}")
        finally:
            api._compare_answer, api.COMPARE_GARDE, x.VIE, x.CA = keep
            api.COMPARE_GARDE.clear()
    return missed, f"{len(MUTANTS) - len(missed)}/{len(MUTANTS)} seeded bugs caught"


def run(db: Path, real: bool = False) -> list[dict]:
    if not Path(db).exists():
        return [{"check": "CP warehouse", "ok": True, "detail": "no warehouse here: nothing to read"}]
    saved = os.environ.get("SUPTRACKER_DB")
    os.environ["SUPTRACKER_DB"] = str(db)
    out = []
    try:
        x = X(real)
        for name, fn in (("CP1 the same answer", lambda: cp1(x)), ("CP2 the peak", lambda: cp2(x)), ("CP3 what is kept", lambda: cp3(x)),
                         ("CP4 the lightened readers", lambda: cp4(x)), ("CP5 wiring", cp5), ("CP7 a long list", lambda: cp7(x)),
                         ("CP6 mutation test", lambda: cp6(x))):
            try:
                bad, detail = fn()
            except Exception as exc:  # noqa: BLE001
                bad, detail = [f"{type(exc).__name__}: {exc}"], ""
            out.append({"check": name, "ok": not bad, "detail": bad[:4] or detail})
    finally:
        os.environ.pop("SUPTRACKER_DB", None) if saved is None else os.environ.__setitem__("SUPTRACKER_DB", saved)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(ROOT / "data" / "suptracker.duckdb"))
    ap.add_argument("--real", action="store_true")
    a = ap.parse_args()
    res = run(Path(a.db), a.real)
    for r in res:
        print(("PASS " if r["ok"] else "FAIL ") + r["check"] + "\n       " + str(r["detail"])[:900])
    print(f"\n{sum(r['ok'] for r in res)}/{len(res)} checks passed")
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    sys.exit(main())
