"""Red team of « one answer, one read » (audit 12, lot 2): inside tables.une_reponse() the formation page asks each thing once.

RE1 the same answer: for formations of every campaign, the page's answer (and the evolution page's) equals the one built with every shortcut off
RE2 fewer reads: no statement is sent more than twice for one answer (the few named here: four times), and at most MAX_READS in all
RE3 nothing leaks: a block sees neither another thread's nor the previous one's reads, an error closes it, a rewritten warehouse is
    read again, and outside a block every read is made
RE4 what is kept is never changed: the rows shared inside an answer are the same after it; the lists given out are copies
RE5 one warehouse: every connection that asks its stamp inside an answer has the same one
RE6 mutation test: every seeded bug is caught by the check it targets
RE7 docs and wiring

    python scripts/redteam_reponse.py [--checks RE1,RE3]
"""
from __future__ import annotations

import argparse
import collections
import copy
import json
import os
import sys
import tempfile
import threading
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import apitext  # noqa: E402  (sprint 8.3: the server, whole)
os.environ.setdefault("SUPTRACKER_ANALYTICS_DIR", tempfile.mkdtemp())
from suptracker import api, evolution, rapports, success, tables as TB, voies  # noqa: E402

MAX_READS = 150      # a licence, the longest answer; 250 before
# asked by modules that keep their own copy of the question: a third of a millisecond each
REPETES = ("SELECT path FROM duckdb_databases()", "SELECT max(session) FROM core.formation_year")


def codes(n: int) -> list:
    return [tuple(r) for r in api._con().cursor().execute(
        "SELECT cod_aff_form, session FROM core.formation_year ORDER BY hash(cod_aff_form || session) LIMIT ?", [n]).fetchall()]


def vider() -> None:
    TB.forget()
    evolution._QUANTILES.clear()
    voies._CLES.clear()


def texte(x) -> str:
    return json.dumps(x, sort_keys=True, default=str, ensure_ascii=False)


def reponse(c, s) -> str:
    """The formation page's answer, and the evolution page's (its filière's figures are kept from one call to the next)."""
    r = api.formation(c, s)
    return texte([r, api.lineage(r["record"]["lineage_id"])])


def sans_raccourci(c, s) -> str:
    """The oracle: every read made each time (no block, nothing kept from one call to the next)."""
    garde = TB._une_fois, TB.kept, evolution._quantiles
    evolution._quantiles = evolution._lus
    TB._une_fois = lambda key, compute: compute()
    TB.kept = lambda cache, con, key, compute, maxi=16: compute()
    try:
        return reponse(c, s)
    finally:
        TB._une_fois, TB.kept, evolution._quantiles = garde


def re1(n: int = 14) -> list:
    vider()
    todo = codes(n)
    bad = [k for k in todo if texte(api._annees(api._record(*k)["lineage_id"])) != texte(api.lineage(api._record(*k)["lineage_id"])["years"])]
    want = {k: sans_raccourci(*k) for k in todo}
    got = {k: reponse(*k) for k in todo}
    got2 = {k: reponse(*k) for k in reversed(todo)}          # warm, in another order
    return bad + [k for k in todo if got[k] != want[k] or got2[k] != want[k]] + ([] if len({s for _c, s in todo}) >= 3 else ["campaigns seen"])


class Compte:
    """A connection that counts what is asked."""
    def __init__(self, con, vu):
        self._c, self._vu = con, vu

    def cursor(self):
        return Compte(self._c.cursor(), self._vu)

    def execute(self, q, p=None):
        self._vu[(" ".join(q.split()), repr(p))] += 1
        self._r = self._c.execute(q, p) if p is not None else self._c.execute(q)
        return self._r

    def __getattr__(self, n):
        return getattr(self._c, n)


def compter(cod) -> collections.Counter:
    vu, vrai = collections.Counter(), api._con
    api._con = lambda: Compte(vrai(), vu)
    try:
        api.formation(*cod)
    finally:
        api._con = vrai
    return vu


def re2() -> list:
    bad = []
    todo = codes(12)
    api.formation(*todo[0])
    for k in todo[1:]:
        compter(k)                                    # the filière's figures of this formation are kept from here on
        vu = compter(k)
        bad += [(k, q[:90], n) for (q, _p), n in vu.items() if n > (4 if q.startswith(REPETES) else 2)]
        if any("core.crosswalk_link" in q for q, _p in vu):
            bad.append((k, "the evolution page's work done for nothing"))
        if sum(vu.values()) > MAX_READS:
            bad.append((k, "reads", sum(vu.values())))
    return bad


def petite(path: str, valeur: int) -> None:
    Path(path).unlink(missing_ok=True)
    c = duckdb.connect(path)
    c.execute("CREATE TABLE t AS SELECT ? AS v", [valeur])
    c.close()


def re3() -> list:
    bad = []
    with tempfile.TemporaryDirectory() as d:
        f = f"{d}/a.duckdb"
        petite(f, 1)
        lire = lambda c: TB.lire(c, "SELECT v FROM t")[0][0]  # noqa: E731
        c = duckdb.connect(f)
        with TB.une_reponse():
            a = lire(c)
            c.execute("UPDATE t SET v = 2")
            if (a, lire(c)) != (1, 1):
                bad.append("asked twice inside one answer")
            autre: list = []
            th = threading.Thread(target=lambda: autre.append(lire(c.cursor())))
            th.start(); th.join()  # noqa: E702
            if autre != [2]:
                bad.append(("another thread sees this answer's reads", autre))
            if TB.lire(c, "SELECT v + ? FROM t", [5])[0][0] == TB.lire(c, "SELECT v + ? FROM t", [6])[0][0]:
                bad.append("the parameters are not part of the question")
        if lire(c) != 2 or TB._REPONSE.get() is not None:
            bad.append("the answer's reads outlive it")
        try:
            with TB.une_reponse():
                lire(c)
                raise ValueError
        except ValueError:
            pass
        if TB._REPONSE.get() is not None:
            bad.append("an error leaves the block open")
        c.execute("UPDATE t SET v = 3")
        if lire(c) != 3:
            bad.append("kept outside a block")
        c.close()
        cache: dict = {}
        vus = []
        for v in (7, 8):                              # a rewritten warehouse: kept() asks again
            petite(f, v)
            os.utime(f, ns=(v * 10**9, v * 10**9))
            c = duckdb.connect(f)
            with TB.une_reponse():
                vus.append(TB.kept(cache, c, "v", lambda: c.execute("SELECT v FROM t").fetchone()[0], maxi=5))
            c.close()
        if vus != [7, 8]:
            bad.append(("a rewritten warehouse read as the old one", vus))
        c = duckdb.connect(f)
        for i in range(30):
            TB.kept(cache, c, i, lambda: 0, maxi=5)
        if len(cache) > 7:
            bad.append(("kept without a limit", len(cache)))
        c.close()
    return bad


def re4() -> list:
    bad, vrai = [], TB.lire
    for k in codes(5):
        pris: list = []

        def lire(con, sql, params=()):
            r = vrai(con, sql, params)
            pris.append((r, copy.deepcopy(r)))
            return r
        TB.lire = lire
        try:
            api.formation(*k)
        finally:
            TB.lire = vrai
        bad += [(k, "rows changed")] if any(a != b for a, b in pris) else []
        bad += [] if pris else [(k, "no shared read")]
    con = api._con().cursor()
    a = voies.session_keys(con, 2025)
    ref = copy.deepcopy(a)
    for v in a.values():
        v.append("x")
    if voies.session_keys(con, 2025) != ref or not any(ref.values()):
        bad.append("the campaign's keys can be changed by who receives them")
    return bad


def re5() -> list:
    vus: set = set()
    vrai = TB.stamp

    def stamp(con):
        vus.add(TB._stamp(con))
        return vrai(con)
    TB.stamp = stamp
    try:
        for k in codes(5):
            api.formation(*k)
    finally:
        TB.stamp = vrai
    return [] if len(vus) == 1 and None not in vus else [vus]


def _sans_cle(con, sql, params=()):
    return TB._une_fois(("lire", sql), lambda: con.execute(sql, params).fetchall())


class _Global:
    def __init__(self):
        self.v = None

    def get(self):
        return self.v

    def set(self, v):
        self.v = v

    def reset(self, _t):
        self.v = None


class _Ouvert(_Global):
    def reset(self, _t):
        pass


def _tout_le_travail(i, _vrai=api._annees):
    api.rows("SELECT count(*) AS n FROM core.crosswalk_link")
    return _vrai(i)


def _kept_sans_cle(cache, con, key, compute, maxi=16):
    if "x" not in cache:
        cache["x"] = compute()
    return cache["x"]


def _kept_sans_limite(cache, con, key, compute, maxi=16):
    k = (TB.stamp(con), key)
    if k not in cache:
        cache[k] = compute()
    return cache[k]


MUTANTS = [
    ("RE1", "the parameters forgotten", TB, "lire", _sans_cle),
    ("RE1", "one filière's figures for all", evolution, "_quantiles", lambda con, s, col, where, p, _g={}: _g.setdefault(col, evolution._lus(con, s, col, where, p))),
    ("RE2", "no block", TB, "_une_fois", lambda key, compute: compute()),
    ("RE2", "the licence's university asked five times", success, "lien", lambda con, c: con.execute("SELECT etab, discipline, lien FROM "
     "core.licence_success_link WHERE cod_aff_form = ? ORDER BY session DESC LIMIT 1", [c]).fetchone()),
    ("RE2", "the evolution page's work done, then dropped", api, "_annees", _tout_le_travail),
    ("RE2", "the report read three times", TB, "lire", lambda con, sql, params=(): con.execute(sql, params).fetchall()),
    ("RE3", "shared by every thread", TB, "_REPONSE", _Global()),
    ("RE3", "never closed", TB, "_REPONSE", _Ouvert()),
    ("RE3", "kept whatever the warehouse", TB, "kept", _kept_sans_cle),
    ("RE3", "kept without a limit", TB, "kept", _kept_sans_limite),
    ("RE4", "the kept lists given out", voies, "session_keys", lambda con, s: TB.kept(voies._CLES, con, s, lambda: voies._cles(con, s))),
]


def re6() -> list:
    missed = []
    for check, nom, mod, attr, faux in MUTANTS:
        vrai = getattr(mod, attr)
        vider()
        setattr(mod, attr, faux)
        try:
            pris = bool(CHECKS[check][1]())
        except Exception:  # noqa: BLE001 - a crash is a catch
            pris = True
        finally:
            setattr(mod, attr, vrai)
            vider()
        if not pris:
            missed.append(nom)
    return missed


def re7() -> list:
    lu = (ROOT / "README.md").read_text(encoding="utf-8")
    src = apitext.API.read_text(encoding="utf-8")
    need = {"README": "redteam_reponse.py" in lu, "CI duration": "tests/test_reponse.py" in json.loads((ROOT / "tests" / "durations.json").read_text()),
            "the page's block": "with TB.une_reponse():" in src and rapports.TB is TB}
    return [k for k, v in need.items() if not v]


CHECKS = {"RE1": ("the same answer, shortcuts on or off", re1), "RE2": (f"nothing asked over and over, at most {MAX_READS} reads", re2),
          "RE3": ("nothing leaks out of an answer", re3), "RE4": ("what is shared is never changed", re4),
          "RE5": ("one warehouse per answer", re5), "RE6": (f"{len(MUTANTS)} mutants", re6), "RE7": ("docs and wiring", re7)}


def run(only: list | None = None) -> list[dict]:
    out = []
    for k, (nom, fn) in CHECKS.items():
        if only and k not in only:
            continue
        try:
            bad = fn()
        except Exception as e:  # noqa: BLE001
            bad = [f"crashed: {type(e).__name__}: {e}"]
        out.append({"check": f"{k} {nom}", "ok": not bad, "detail": str(bad[:4])[:900]})
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--checks")
    ap.add_argument("--real", action="store_true", help="the real warehouse is always the one read")
    a = ap.parse_args()
    rs = run(a.checks.split(",") if a.checks else None)
    for r in rs:
        print("PASS" if r["ok"] else "FAIL", r["check"], "|", r["detail"])
    print(f"{sum(r['ok'] for r in rs)}/{len(rs)} checks passed")
    return 0 if all(r["ok"] for r in rs) else 1


if __name__ == "__main__":
    sys.exit(main())
