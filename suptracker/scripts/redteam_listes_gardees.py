"""Red team of the kept lists (30 December 2026): /lps, /observatoire, their JSON twins and the sitemap read once per warehouse.

`lps.lignes` (about a second) and `observatoire.build` (half a second) take no parameter and were computed again at every request that
the CDN did not hold. They are kept by `tables.kept`, and each caller receives its own copy.

LG1 the same answers (--real): the kept lists equal the computed ones, the LPS are those of an own query, and the five routes send the
    same bytes with nothing kept, on the first call and on the next ones
LG2 once (--real): the five routes, called several times, compute each list once; a list already kept asks the
    warehouse MAX_LUS things at most, whatever the machine's load
LG3 one warehouse, one answer: another file, the same address rewritten, a database in memory; (--real) a smaller warehouse
LG4 what is received can be changed without changing what the next one receives
LG5 an error, a lack of memory included, is raised and never kept: the next request computes the answer
LG6 mutants: each seeded bug is caught by the check it targets
LG7 docs and wiring

    python scripts/redteam_listes_gardees.py [--real] [--checks LG1,LG3]
"""
from __future__ import annotations

import argparse
import contextlib
import copy
import json
import os
import re
import sys
import tempfile
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
os.environ.setdefault("SUPTRACKER_ANALYTICS_DIR", tempfile.mkdtemp())
from suptracker import lps as L, observatoire as O, tables as TB  # noqa: E402

DB = ROOT / "data" / "suptracker.duckdb"
ROUTES = ("/lps", "/api/lps", "/observatoire", "/api/observatoire", "/sitemap.xml")
MAX_LUS = 2          # the file's stamp and the database's name (6 ms measured with the copy); 1,015 reads and 0.9 s before for the LPS
MAX_PREMIERE = 60    # reads of the first LPS list, the rest of the map being kept
# (module, the kept function, the one that computes, where it is kept)
LISTES = ((L, "lignes", "_lignes", "_LIGNES"), (O, "build", "_build", "_BUILD"))
HOSTILE = '<img src=x onerror=alert(1)>'


def vider() -> None:
    TB.forget()
    L._LIGNES.clear()
    O._BUILD.clear()


@contextlib.contextmanager
def a_la_place(mod, nom, valeur):
    vrai = getattr(mod, nom)
    setattr(mod, nom, valeur)
    try:
        yield
    finally:
        setattr(mod, nom, vrai)


def client():
    from fastapi.testclient import TestClient
    from suptracker import api
    return TestClient(api.app), api


def lire(cl) -> dict:
    out = {}
    for u in ROUTES:
        r = cl.get(u)
        out[u] = (r.status_code, sorted((k, v) for k, v in r.headers.items()), r.content)
    return out


def lg1(real) -> list:
    if not real:
        return []
    bad, (cl, api) = [], client()
    con = api._con().cursor()
    vider()
    for mod, garde, calcul, _ in LISTES:
        want = getattr(mod, calcul)(con)
        for tour in (1, 2):
            if getattr(mod, garde)(con) != want or not want:
                bad.append((garde, "call", tour))
    a_eux = {c for (c,) in con.execute("""SELECT cod_aff_form FROM core.carto_nouvelle WHERE nom_long LIKE 'Licence Portail Santé%'
        AND NOT coalesce(apprentissage, false) AND carto_session = (SELECT max(carto_session) FROM core.carto_nouvelle)""").fetchall()}
    if {x["cod_aff_form"] for x in L.lignes(con)} != a_eux:
        bad.append(("the LPS of the map", len(L.lignes(con)), len(a_eux)))
    n = dict(con.execute("SELECT session, count(*) FROM core.formation_year GROUP BY 1").fetchall())
    if O.build(con)["sessions"] != sorted(n):
        bad.append("the campaigns")
    with a_la_place(L, "lignes", L._lignes), a_la_place(O, "build", O._build):          # the site before: every request computes
        want = lire(cl)
    vider()
    for tour in (1, 2, 3):
        got = lire(cl)
        bad += [(u, "call", tour) for u in ROUTES if got[u] != want[u] or got[u][0] != 200]
    return bad


def lg2(real) -> list:
    if not real:
        return []
    bad, (cl, api) = [], client()
    vider()
    vus = {}

    def compte(nom, vrai):
        def f(con):
            vus[nom] = vus.get(nom, 0) + 1
            return vrai(con)
        return f
    with a_la_place(L, "_lignes", compte("lps", L._lignes)), a_la_place(O, "_build", compte("observatoire", O._build)):
        for _ in range(3):
            lire(cl)
    if vus != {"lps": 1, "observatoire": 1}:
        bad.append(("computed", vus))
    lus: list = []

    class Compte:
        """A connection that counts what is asked."""
        def __init__(self, con):
            self._c = con

        def execute(self, *a):
            lus.append(a[0])
            return self._c.execute(*a)
    con = Compte(api._con().cursor())
    for mod, garde, _c, _d in LISTES:
        getattr(mod, garde)(con)
        lus.clear()
        getattr(mod, garde)(con)
        if not 0 < len(lus) <= MAX_LUS:
            bad.append((garde, "reads", len(lus)))
    L._LIGNES.clear()                                      # the first list too, the map's other facts being already kept: 1,015 reads without
    lus.clear()
    L.lignes(con)                                          # `reponse_unique`, 2 with it
    if not 0 < len(lus) <= MAX_PREMIERE:
        bad.append(("lignes", "reads of the first list", len(lus)))
    return bad


def petite(chemin: str, valeur, quand: int) -> duckdb.DuckDBPyConnection:
    Path(chemin).unlink(missing_ok=True)
    c = duckdb.connect(chemin)
    c.execute("CREATE TABLE t AS SELECT ? AS v", [valeur])
    c.close()
    os.utime(chemin, ns=(quand * 10**9, quand * 10**9))
    return duckdb.connect(chemin, read_only=True)


def _valeur(con) -> list:
    return [{"v": con.execute("SELECT v FROM t").fetchone()[0], "dedans": {"liste": [1, 2]}}]


def lg3(real) -> list:
    bad = []
    with tempfile.TemporaryDirectory() as d:
        for mod, garde, calcul, _ in LISTES:
            f = getattr(mod, garde)
            with a_la_place(mod, calcul, _valeur):
                vider()
                vus = []
                # another file, the first one again, then the first address with another file under it (a new deployment of the data)
                for nom, v, quand in (("a", 1, 5), ("b", 2, 5), ("a", 1, 5), ("a", 3, 6), ("c", HOSTILE, 5)):
                    c = petite(f"{d}/{nom}.duckdb", str(v), quand)
                    vus.append(f(c)[0]["v"])
                    c.close()
                if vus != ["1", "2", "1", "3", HOSTILE]:
                    bad.append((garde, "files", vus))
                m = duckdb.connect(":memory:")            # a database in memory has no stamp: asked again each time
                m.execute("CREATE TABLE t AS SELECT 'x' AS v")
                un = f(m)[0]["v"]
                m.execute("UPDATE t SET v = 'y'")
                if (un, f(m)[0]["v"]) != ("x", "y"):
                    bad.append((garde, "kept for a database in memory"))
                m.close()
        if real:                                           # the true lists of a warehouse with a fifth of the formations and no new map
            c = duckdb.connect(f"{d}/tiers.duckdb")
            c.execute(f"ATTACH '{DB}' AS vrai (READ_ONLY); CREATE SCHEMA core")
            c.execute("CREATE TABLE core.formation_year AS SELECT * FROM vrai.core.formation_year WHERE cod_aff_form LIKE '%1' OR cod_aff_form LIKE '%5'")
            c.execute("CREATE TABLE core.cartographie AS SELECT * FROM vrai.core.cartographie LIMIT 0; DETACH vrai")
            c.close()
            vider()
            grand, petit = duckdb.connect(str(DB), read_only=True), duckdb.connect(f"{d}/tiers.duckdb", read_only=True)
            a, b = O.build(grand), O.build(petit)
            if a == b or b != O._build(petit) or O.build(grand) != a or a != O._build(grand):
                bad.append("the Observatoire of another warehouse")
            if not L.lignes(grand) or L.lignes(petit) != []:
                bad.append("the LPS of a warehouse without the newest map")
            grand.close(); petit.close()  # noqa: E702
    return bad


def _gater(x) -> None:
    """Everything a caller could change, changed."""
    for v in list(x.values() if isinstance(x, dict) else x):
        if isinstance(v, (dict, list)):
            _gater(v)
    x.clear()


def lg4(real) -> list:
    bad = []
    with tempfile.TemporaryDirectory() as d:
        for mod, garde, calcul, _ in LISTES:
            f = getattr(mod, garde)
            with a_la_place(mod, calcul, _valeur):
                vider()
                c = petite(f"{d}/a.duckdb", "1", 5)
                want = _valeur(c)
                for _ in range(3):
                    recu = f(c)
                    if recu != want:
                        bad.append((garde, "changed by who received it"))
                    _gater(recu)
                c.close()
    if real:
        vider()
        con = duckdb.connect(str(DB), read_only=True)
        for mod, garde, _c, _d in LISTES:
            f = getattr(mod, garde)
            want = copy.deepcopy(f(con))
            _gater(f(con))
            if f(con) != want or not want:
                bad.append((garde, "the true list changed"))
        con.close()
    return bad


def lg5(real) -> list:
    bad = []
    with tempfile.TemporaryDirectory() as d:
        for mod, garde, calcul, magasin in LISTES:
            f = getattr(mod, garde)
            for erreur in (duckdb.OutOfMemoryException, MemoryError, duckdb.CatalogException):
                vider()
                c = petite(f"{d}/a.duckdb", "1", 5)

                def tombe(con, erreur=erreur):
                    raise erreur("plus de place")
                with a_la_place(mod, calcul, tombe):
                    try:
                        bad.append((garde, erreur.__name__, "hidden", f(c)))
                    except erreur:
                        pass
                if getattr(mod, magasin) or TB._REPONSE.get() is not None:
                    bad.append((garde, erreur.__name__, "something kept"))
                with a_la_place(mod, calcul, _valeur):
                    if f(c) != _valeur(c):
                        bad.append((garde, erreur.__name__, "the next answer"))
                c.close()
    return bad


# ------------------------------------------------------------------------------------------------------------ the seeded bugs
def _kept_par_nom(cache, con, key, compute, maxi=16):
    """Kept by the file's address alone: a rewritten warehouse is never read again."""
    k = (con.execute("PRAGMA database_list").fetchall()[0][2], key)
    if k not in cache:
        cache[k] = compute()
    return cache[k]


def _kept_partout(cache, con, key, compute, maxi=16):
    if key not in cache:
        cache[key] = compute()
    return cache[key]


def _kept_vide(cache, con, key, compute, maxi=16, vrai=TB.kept):
    def sans_erreur():
        try:
            return compute()
        except Exception:  # noqa: BLE001 - the bug
            return []
    return vrai(cache, con, key, sans_erreur, maxi)


MUTANTS = [
    ("LG1", "a line lost once kept", L, "lignes", lambda con: TB.kept(L._LIGNES, con, "lps", lambda: L._lignes(con))[:-1]),
    ("LG1", "another order once kept", L, "lignes", lambda con: sorted(L._lignes(con), key=lambda x: x["cod_aff_form"])),
    ("LG1", "the Observatoire's keys sorted", O, "build", lambda con: dict(sorted(O._build(con).items()))),
    ("LG2", "the LPS read at every request again", L, "lignes", lambda con: L._lignes(con)),
    ("LG2", "the first list asks the file's stamp a thousand times", L, "lignes", lambda con: copy.deepcopy(TB.kept(L._LIGNES, con, "lps", lambda: L._lignes(con)))),
    ("LG2", "the Observatoire computed at every request again", O, "build", lambda con: O._build(con)),
    ("LG3", "kept whatever the warehouse", TB, "kept", _kept_partout),
    ("LG3", "a rewritten file never read again", TB, "kept", _kept_par_nom),
    ("LG4", "the kept list itself given out", L, "lignes", lambda con: TB.kept(L._LIGNES, con, "lps", lambda: L._lignes(con))),
    ("LG4", "the inside of the kept answer given out", O, "build", lambda con: copy.copy(TB.kept(O._BUILD, con, "o", lambda: O._build(con)))),
    ("LG5", "an empty list kept after an error", TB, "kept", _kept_vide),
]


def lg6(real) -> list:
    manques = []
    for cible, nom, mod, attr, faux in MUTANTS:
        if cible in ("LG1", "LG2") and not real:
            continue                                       # these two read the real warehouse
        with a_la_place(mod, attr, faux):
            vider()
            try:
                pris = bool(CHECKS[cible][1](real if cible in ("LG1", "LG2") else False))
            except Exception:  # noqa: BLE001 - a crash is a catch
                pris = True
        vider()
        if not pris:
            manques.append(nom)
    return manques


def lg7(real) -> list:
    import apitext
    lu, api = (ROOT / "README.md").read_text(encoding="utf-8"), apitext.API.read_text(encoding="utf-8")
    code = api + "".join(p.read_text(encoding="utf-8") for p in sorted((ROOT / "suptracker").glob("*.py")) if p.name not in ("lps.py", "observatoire.py"))
    need = {"README": "redteam_listes_gardees.py" in lu,
            "CI duration": "tests/test_listes_gardees.py" in json.loads((ROOT / "tests" / "durations.json").read_text()),
            "no way round what is kept": not re.search(r"\b(?:lps|LPSP|L)\._lignes\(|\b(?:OBS|observatoire)\._build\(", code)}
    return [k for k, v in need.items() if not v]


CHECKS = {"LG1": ("the same answers and the same bytes (--real)", lg1), "LG2": (f"computed once, then {MAX_LUS} reads at most (--real)", lg2),
          "LG3": ("one warehouse, one answer", lg3), "LG4": ("each caller has its own copy", lg4), "LG5": ("an error is never kept", lg5),
          "LG6": (f"{len(MUTANTS)} mutants", lg6), "LG7": ("docs and wiring", lg7)}


def run(real: bool = False, only: list | None = None) -> list[dict]:
    out = []
    for k, (nom, fn) in CHECKS.items():
        if only and k not in only:
            continue
        try:
            bad = fn(real)
        except Exception as e:  # noqa: BLE001
            bad = [f"crashed: {type(e).__name__}: {e}"]
        finally:
            vider()
        out.append({"check": f"{k} {nom}", "ok": not bad, "detail": str(bad[:4])[:900]})
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--real", action="store_true", help="read the real warehouse and the site's routes too")
    ap.add_argument("--checks")
    a = ap.parse_args()
    rs = run(a.real, a.checks.split(",") if a.checks else None)
    for r in rs:
        print("PASS" if r["ok"] else "FAIL", r["check"], "|", r["detail"])
    print(f"{sum(r['ok'] for r in rs)}/{len(rs)} checks passed")
    return 0 if all(r["ok"] for r in rs) else 1


if __name__ == "__main__":
    sys.exit(main())
