"""Red team of sprint A2 « Tenir le pic » (audit of 2026-12-05): the site's heaviest answer is bounded, and silence is noticed.

    python scripts/redteam_tenir.py [--db PATH] [--real] [--checks TP1,TP2]

  TP1 /api/carte/zones refuses before any work: an unknown or repeated parameter, an unknown specialty, twice the same (422,
      never cached); an unknown type or mention gets the empty answer with nothing computed or kept; a valid request answers
      exactly what carte.zones answers (own call, every type at once, one type, a mention, bac techno, with the reading)
  TP2 one computation per coarse profile: the same request again, in another parameter order or letter case, is served from
      the kept bytes; an answer for an AVERAGE is never kept and never shared-cached; a new connection empties the memo
  TP3 garde.Memo alone: one build for many requests of one key, never more than `parallel` builds at once, Occupe after `wait`,
      never more bytes than the budget (least recently used out first), an oversized answer served and not kept, a failed build
      not kept and raised to every waiter, a new stamp empties it; the route answers 503 + Retry-After, never cached
  TP4 DuckDB: the server's connection carries the memory limit and a spill folder in the system's temporary folder;
      $SUPTRACKER_DUCKDB_MEMORY is read through a closed shape; the heaviest routes still answer under 256 MB (half the default)
  TP5 the data fingerprint counts only the code the build runs: scripts/build_inputs.py against an independent reading of the
      imports and against the modules a real import of the build loads; no module name computed at run time in the package; a
      module outside writes no warehouse table; the workflow uses the list and no longer every file
  TP6 a scheduled task that stopped is said: every workflow with a schedule is watched (or exempt with a reason), each limit
      above its own schedule and under four times it; late, on time, unread, the vœux peak and the daily months on crafted runs
  TP7 the Vercel function's size is added up (committed files .vercelignore keeps + serving libraries) and under the limit;
      a library that cannot be measured fails; the data workflow runs it before its commit
  TP8 the contact form's daily cap is per address: a sender changing browser name is still capped, an IPv6 /64 is one address,
      another address still writes; the counter key is not an audience pseudonym; nothing more is stored with a message
  TP9 the page asks the zones once more after a 503 (and only then), through the one helper
  TP10 docs and wiring: test file and CI duration, README section, CLAUDE.md rule
  TP11 mutation test: every seeded bug is caught by the check it targets
"""
from __future__ import annotations

import argparse
import datetime as dt_
import importlib
import json
import os
import re
import subprocess
import sys
import threading
import time
import types
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import apitext  # noqa: E402  (sprint 8.3: the server, whole)
import memoire  # noqa: E402  (A5.3: CLAUDE.md + .claude/rules)
import nodefile  # noqa: E402

CHECKS = []
PKG = ROOT / "suptracker"
STATIC = PKG / "static"
WORKFLOWS = REPO / ".github" / "workflows"
SCRIPTS = ("fraicheur", "bundle", "build_inputs")
MODULES = ("api", "carte", "garde", "contact")


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    """`py`: sources a mutant changes, by name (a package module of MODULES, a script of SCRIPTS, "workflow" = the data
    workflow's text); the checks load them in memory (never a source file written from a test)."""

    def __init__(self, db: Path, real: bool = False, js: str | None = None, py: dict | None = None):
        self.db, self.real = db, real
        self.js = js if js is not None else (STATIC / "app.js").read_text()
        self.py = py or {}
        self._api = None

    def src(self, name: str) -> str:
        if name in self.py:
            return self.py[name]
        if name == "workflow":
            return (WORKFLOWS / "suptracker-data.yml").read_text()
        return apitext.chemin((ROOT / "scripts" if name in SCRIPTS else PKG) / f"{name}.py").read_text()

    def module(self, name: str):
        real = importlib.import_module(name if name in SCRIPTS else f"suptracker.{name}")
        if name not in self.py:
            return real
        m = types.ModuleType(real.__name__)
        m.__package__ = real.__package__
        m.__file__ = real.__file__
        exec(compile(self.py[name], real.__file__, "exec"), m.__dict__)  # noqa: S102  a mutant, in memory
        return m

    def api(self):
        """The server module; with a mutant of the server, the layer, the memo or the form, a copy built on them."""
        if not set(self.py) & set(MODULES):
            return importlib.import_module("suptracker.api")
        if self._api is None:
            pkg = importlib.import_module("suptracker")
            importlib.import_module("suptracker.api")
            saved = {}
            for n in ("carte", "garde", "contact"):
                if n in self.py:
                    saved[n] = (sys.modules[f"suptracker.{n}"], getattr(pkg, n))
                    sys.modules[f"suptracker.{n}"] = m = self.module(n)
                    setattr(pkg, n, m)
            try:
                real = sys.modules["suptracker.api"]
                m = types.ModuleType("suptracker.api")
                m.__package__, m.__file__ = "suptracker", real.__file__
                exec(compile(self.src("api"), real.__file__, "exec"), m.__dict__)  # noqa: S102
                self._api = m
            finally:
                for n, (mod, attr) in saved.items():
                    sys.modules[f"suptracker.{n}"] = mod
                    setattr(pkg, n, attr)
        return self._api


@contextmanager
def client(c: Ctx):
    from fastapi.testclient import TestClient

    from suptracker import analytics as A
    api = c.api()
    saved_env = os.environ.get("SUPTRACKER_DB")
    os.environ["SUPTRACKER_DB"] = str(c.db)
    api._con.cache_clear()
    saved = A.record
    A.record = lambda *a, **k: "ok"
    try:
        yield TestClient(api.app), api
    finally:
        A.record = saved
        if saved_env is None:
            os.environ.pop("SUPTRACKER_DB", None)
        else:
            os.environ["SUPTRACKER_DB"] = saved_env
        api._con.cache_clear()


def profile(c: Ctx):
    """(a type of diploma with a few dozen formations, one of its mention labels, two specialties, the doublette key)."""
    import duckdb

    from suptracker import carte as CA
    from suptracker import journey as J
    con = duckdb.connect(str(c.db), read_only=True)
    try:
        dips = CA.facets(con)["diplomes"]
    finally:
        con.close()
    d = min((x for x in dips if x["n"] >= 20), key=lambda x: x["n"], default=dips[0])
    a, b = ("MATHS", "SES") if {"MATHS", "SES"} <= set(J.SPECIALTIES) else sorted(J.SPECIALTIES)[:2]
    return d["label"], d["mentions"][0]["label"], a, b, J.doublette_key(a, b)


def q(**kw) -> str:
    from urllib.parse import urlencode
    return "/api/carte/zones?" + urlencode(kw)


def counted(api):
    """Counts the calls of carte.zones made through the server module (put back by the caller)."""
    real, n = api.CA.zones, {"n": 0}

    def zones(*a, **k):
        n["n"] += 1
        return real(*a, **k)
    return real, zones, n


# ------------------------------------------------------------------------------------------------------- TP1 refusals, oracle
@check("TP1 zones route: junk refused before any work, unknown type or mention empty at once, valid answers = carte.zones")
def tp1(c: Ctx):
    from suptracker import carte as CA0
    bad = []
    dip, men, a, b, dk = profile(c)
    ok = dict(diplome=dip, serie="bg", spe1=a, spe2=b, mention_bac="ab")
    with client(c) as (cl, api):
        real, zones, n = counted(api)
        mod = types.SimpleNamespace(**{k: getattr(api.CA, k) for k in dir(api.CA) if not k.startswith("__")})
        mod.zones = zones
        saved_ca, api.CA = api.CA, mod
        try:
            for name, url in (("unknown parameter", q(**ok, x="1")), ("cache buster", q(**ok, _="123")),
                              ("repeated parameter", q(**ok) + "&serie=bg"), ("unknown specialty", q(**{**ok, "spe1": "ZZZ"})),
                              ("twice the same specialty", q(**{**ok, "spe2": a})), ("no specialty", q(diplome=dip, mention_bac="ab")),
                              ("unknown band", q(**{**ok, "mention_bac": "zz"})), ("no type", q(serie="bg", spe1=a, spe2=b, mention_bac="ab")),
                              ("a type of 5,000 characters", q(**{**ok, "diplome": "x" * 5000}))):
                r = cl.get(url)
                if r.status_code != 422 or "no-store" not in (r.headers.get("cache-control") or ""):
                    bad.append((name, r.status_code, r.headers.get("cache-control")))
            if n["n"]:
                bad.append(("a refused request computed", n["n"]))
            api.ZONES_MEMO.clear()
            for name, url in (("unknown type", q(**{**ok, "diplome": "nope"})), ("unknown mention", q(**ok, mention="nope"))):
                r = cl.get(url)
                if r.status_code != 200 or r.json() != CA0.zones_vide():
                    bad.append((name, r.status_code, r.text[:60]))
            if n["n"] or api.ZONES_MEMO.stats()["gardes"]:
                bad.append(("an unknown type or mention was computed or kept", n["n"], api.ZONES_MEMO.stats()))
            # the oracle: the route's answer is carte.zones' own, for every shape the page asks
            con = api._con()
            cases = [(q(**ok), (dip, None, dk, "ab", "bg", None), {}),
                     (q(**ok, mention=men), (dip, men, dk, "ab", "bg", None), {}),
                     (q(**ok, lecture="true"), (dip, None, dk, "ab", "bg", None), {"lecture": True}),
                     (q(diplome=dip, serie="bt", mention_bac="b"), (dip, None, None, "b", "bt", None), {}),
                     (q(**{**ok, "mention_bac": "sm"}), (dip, None, dk, "sansmention", "bg", None), {}),
                     (q(**ok, moyenne="12.5"), (dip, None, dk, "ab", "bg", 12.5), {})]
            if c.real:
                cases.append((q(**{**ok, "diplome": CA0.TOUS}), (CA0.TOUS, None, dk, "ab", "bg", None), {}))
            # a mention narrows: only formations the neutral layer files under it (an independent reading of the layer)
            layer = cl.get("/api/carte/formations", params={"diplome": dip}).json()["formations"]
            under = {str(f["cod_aff_form"]) for f in layer if men in (f.get("mention"), f.get("groupe"), f.get("groupe2"))}
            got = {str(k) for k in cl.get(q(**ok, mention=men)).json()["zones"]}
            if not got or got - under:
                bad.append(("a mention's zones hold formations of another mention", len(got), len(got - under)))
            for url, args, kw in cases:
                r = cl.get(url)
                want = real(con.cursor(), *args, **kw)
                if r.status_code != 200 or r.json() != want or not want["zones"]:
                    bad.append(("differs from carte.zones", url[-60:], r.status_code, len(want["zones"])))
                if r.headers.get("content-type", "").split(";")[0] != "application/json":
                    bad.append(("content type", r.headers.get("content-type")))
        finally:
            api.CA = saved_ca
    return not bad, f"9 refusals, 2 empty answers, {len(cases)} answers compared with carte.zones; problems {bad[:3]}"


# ------------------------------------------------------------------------------------------------------- TP2 one computation
@check("TP2 one computation per coarse profile: order and case share it, an average is never kept, a new connection empties it")
def tp2(c: Ctx):
    bad = []
    dip, men, a, b, dk = profile(c)
    with client(c) as (cl, api):
        real, zones, n = counted(api)
        mod = types.SimpleNamespace(**{k: getattr(api.CA, k) for k in dir(api.CA) if not k.startswith("__")})
        mod.zones = zones
        saved_ca, api.CA = api.CA, mod
        try:
            api.ZONES_MEMO.clear()
            first = cl.get(q(diplome=dip, serie="bg", spe1=a, spe2=b, mention_bac="ab"))
            same = [cl.get(q(mention_bac="ab", spe2=a.lower(), spe1=b.lower(), diplome=dip)),       # other order, other case, swapped
                    cl.get(q(diplome=dip, serie="bg", spe1=a, spe2=b, mention_bac="ab")),
                    cl.get(q(diplome=dip, serie="bg", spe1=a, spe2=b, mention_bac="ab", lecture="false"))]
            if n["n"] != 1 or any(r.content != first.content or r.status_code != 200 for r in same):
                bad.append(("the same profile computed again or answered otherwise", n["n"]))
            if "public" not in (first.headers.get("cache-control") or ""):
                bad.append(("a coarse answer is not shared-cached", first.headers.get("cache-control")))
            cl.get(q(diplome=dip, serie="bg", spe1=a, spe2=b, mention_bac="ab", lecture="true"))
            cl.get(q(diplome=dip, serie="bg", spe1=a, spe2=b, mention_bac="b"))
            cl.get(q(diplome=dip, serie="bt", mention_bac="ab"))
            cl.get(q(diplome=dip, serie="bt", mention_bac="ab", spe1="x", spe2="y"))                # bac techno: specialties not read
            if n["n"] != 4:
                bad.append(("reading, band or series do not each have their own answer", n["n"]))
            kept = api.ZONES_MEMO.stats()["gardes"]
            for _ in range(2):
                r = cl.get(q(diplome=dip, serie="bg", spe1=a, spe2=b, mention_bac="ab", moyenne="12.5"))
                if "no-store" not in (r.headers.get("cache-control") or ""):
                    bad.append(("an answer for an average is shared-cached", r.headers.get("cache-control")))
            if n["n"] != 6 or api.ZONES_MEMO.stats()["gardes"] != kept:
                bad.append(("an answer for an average was kept", n["n"], api.ZONES_MEMO.stats()["gardes"], kept))
            api._con.cache_clear()                                   # what a test does between two warehouses or two seeded bugs
            cl.get(q(diplome=dip, serie="bg", spe1=a, spe2=b, mention_bac="ab"))
            if n["n"] != 7:
                bad.append(("a kept answer outlived its connection", n["n"]))
        finally:
            api.CA = saved_ca
    return not bad, f"7 computations for 12 requests; problems {bad[:3]}"


# ------------------------------------------------------------------------------------------------------- TP3 the memo alone
@check("TP3 garde.Memo: one build per key, bounded builds, Occupe after the wait, bytes budget, failures not kept; route 503")
def tp3(c: Ctx):
    G = c.module("garde")
    bad = []
    # one build for 20 requests of one key; never more than `parallel` at once over 12 keys
    m = G.Memo(1000, 2, 5.0, 50)
    built = []

    arrived = []

    def slow(k, n=0):
        def build():
            built.append(k)
            t0 = time.monotonic()        # the first build ends only once every request has asked (PR #210: on a slow
            while len(arrived) < n and time.monotonic() - t0 < 5:   # runner the threads ran one after the other, so a
                time.sleep(0.01)         # memo building once PER REQUEST went unseen)
            time.sleep(0.1 if n else 0.05)
            return k.encode() * 10
        return build
    got = []

    def ask_k():
        arrived.append(1)
        got.append(m.get("s", "k", slow("k", 20)))
    ths = [threading.Thread(target=ask_k) for _ in range(20)]
    [t.start() for t in ths]
    [t.join() for t in ths]
    if built != ["k"] or got != [b"k" * 10] * 20:
        bad.append(("one key built more than once", len(built)))
    ths = [threading.Thread(target=lambda i=i: m.get("s", f"k{i}", slow(f"k{i}"))) for i in range(12)]
    [t.start() for t in ths]
    [t.join() for t in ths]
    if m.stats()["pointe"] > 2 or m.stats()["calculs"] != 13:
        bad.append(("more builds at once than allowed", m.stats()))
    # the wait: a third request gives up
    m = G.Memo(1000, 1, 0.1)
    gate = threading.Event()
    t = threading.Thread(target=lambda: m.get("s", "a", lambda: (gate.wait(5), b"a")[1]))
    t.start()
    time.sleep(0.05)
    try:
        m.get("s", "b", lambda: b"b")
        bad.append("no Occupe after the wait")
    except G.Occupe:
        pass
    try:
        m.run(lambda: b"x")
        bad.append("run: no Occupe after the wait")
    except G.Occupe:
        pass
    gate.set()
    t.join()
    if m.get("s", "b", lambda: b"b") != b"b" or m.stats()["refus"] != 2:
        bad.append(("a refused request was kept or not counted", m.stats()))
    # the queue (red team of A2: 60 waiting requests held the server's 40 worker threads and stalled every route): no more
    # than `queue` requests wait, for a turn or for another's build; one more is refused AT ONCE; a free turn never queues
    for shared in (False, True):
        m = G.Memo(1000, 1, 5.0, 2)
        gate = threading.Event()
        res = []

        def ask(k, m=m, gate=gate, res=res):
            try:
                res.append(m.get("s", k, lambda: (gate.wait(5), b"v")[1]))
            except G.Occupe:
                res.append("occupe")
        ths = [threading.Thread(target=ask, args=("a",))]
        ths[0].start()
        time.sleep(0.05)
        ths += [threading.Thread(target=ask, args=("a" if shared else f"w{i}",)) for i in range(2)]
        [t.start() for t in ths[1:]]
        time.sleep(0.1)
        t0 = time.monotonic()
        try:
            m.get("s", "a" if shared else "z", lambda: b"z")
            bad.append(("a request over the queue waited", shared))
        except G.Occupe:
            pass
        try:
            m.run(lambda: b"z")
            bad.append(("run: a request over the queue waited", shared))
        except G.Occupe:
            pass
        if time.monotonic() - t0 > 2.5:                    # (the wait is 5 s: generous on a loaded runner)
            bad.append(("a request over the queue was not refused at once", shared, round(time.monotonic() - t0, 2)))
        gate.set()
        [t.join() for t in ths]
        if res.count(b"v") != 3 or m.stats()["attente"] != 2 or m.waiting != 0:
            bad.append(("the queue", shared, res, m.stats()))
    m = G.Memo(1000, 1, 5.0, 0)
    if m.get("s", "free", lambda: b"f") != b"f" or m.run(lambda: 1) != 1:
        bad.append("a free turn was refused by an empty queue")
    # a request for another's build waits `wait` seconds, no longer
    m = G.Memo(1000, 1, 0.2, 5)
    gate = threading.Event()
    t = threading.Thread(target=lambda: m.get("s", "a", lambda: (gate.wait(5), b"a")[1]))
    t.start()
    time.sleep(0.05)
    t0 = time.monotonic()
    try:
        m.get("s", "a", lambda: b"a")
        bad.append("a shared build waited for ever")
    except G.Occupe:
        pass
    if time.monotonic() - t0 > 3.0:
        bad.append(("a shared build held its waiter", round(time.monotonic() - t0, 2)))
    gate.set()
    t.join()
    # the budget
    m = G.Memo(100, 2, 1.0)
    for i in range(10):
        m.get("s", i, lambda: b"x" * 25)
    st = m.stats()
    if st["octets"] > 100 or st["gardes"] != 4:
        bad.append(("budget", st))
    m.get("s", 6, lambda: b"-")                                      # read again: 6 becomes the most recent
    m.get("s", 99, lambda: b"y" * 25)
    n0 = m.stats()["calculs"]
    m.get("s", 6, lambda: b"-")
    m.get("s", 7, lambda: b"-")                                      # 7 was the least recently used: gone
    if m.stats()["calculs"] != n0 + 1:
        bad.append("not the least recently used out first")
    if m.get("s", "big", lambda: b"z" * 26) != b"z" * 26 or m.stats()["octets"] > 100:
        bad.append("an oversized answer was kept")
    n0 = m.stats()["calculs"]
    m.get("s", "big", lambda: b"z" * 26)
    if m.stats()["calculs"] != n0 + 1:
        bad.append("an oversized answer was kept (not rebuilt)")
    m.get("s2", 1, lambda: b"n")
    if m.stats()["gardes"] != 1:
        bad.append(("a new stamp did not empty the memo", m.stats()))
    # failures
    m = G.Memo(100, 1, 1.0)
    try:
        m.get("s", "e", lambda: 1 / 0)
        bad.append("a failed build did not raise")
    except ZeroDivisionError:
        pass
    if m.get("s", "e", lambda: b"ok") != b"ok":
        bad.append("a failed build was kept")
    try:
        m.get("s", "t", lambda: "text")
        bad.append("something else than bytes was kept")
    except TypeError:
        pass
    try:
        m.run(lambda: 1 / 0)
    except ZeroDivisionError:
        pass
    if m.run(lambda: 5) != 5:
        bad.append("a failed run kept its turn")
    for args in ((0, 1, 1), (10, 0, 1), (10, 1, -1), (10, 1, 1, -1)):
        try:
            G.Memo(*args)
            bad.append(("Memo accepts", args))
        except ValueError:
            pass
    # the route: every turn taken -> 503, Retry-After, never cached, in French, for a kept key still 200
    dip, men, a, b, dk = profile(c)
    with client(c) as (cl, api):
        saved = api.ZONES_MEMO
        api.ZONES_MEMO = memo = api.GD.Memo(api.ZONES_BYTES, api.ZONES_PARALLEL, 0.05)
        savedc = api.CHIFFRES_GARDE
        api.CHIFFRES_GARDE = gc = api.GD.Memo(1, api.CHIFFRES_PARALLEL, 0.05)      # 1 byte: nothing kept, every ask is a turn
        try:
            # the cards' figures (same rows, any 40 codes a new address): bounded apart, 503 when busy, junk refused first
            import duckdb
            k = duckdb.connect(str(c.db), read_only=True)
            try:
                cod = k.execute("SELECT cod_aff_form FROM core.formation_year WHERE session = (SELECT max(session) FROM core.formation_year) ORDER BY 1 LIMIT 3").fetchall()
            finally:
                k.close()
            qc = f"/api/carte/chiffres?codes={','.join(str(x[0]) for x in cod)}&serie=bg&spe1={a}&spe2={b}&mention_bac=ab"
            free = cl.get(qc)
            heldc = [gc._turn.acquire(timeout=1) for _ in range(api.CHIFFRES_PARALLEL)]
            try:
                busy = cl.get(qc)
                junk = cl.get(qc.replace("codes=", "codes=abc,"))
                zok = cl.get(q(diplome=dip, serie="bg", spe1=a, spe2=b, mention_bac="ab"))
            finally:
                [gc._turn.release() for h in heldc if h]
            if free.status_code != 200 or gc.stats()["calculs"] != 1:
                bad.append(("chiffres not computed under its bound", free.status_code, gc.stats()))
            if busy.status_code != 503 or not busy.headers.get("retry-after", "").isdigit() or "no-store" not in (busy.headers.get("cache-control") or ""):
                bad.append(("chiffres busy answer", busy.status_code, busy.headers.get("cache-control")))
            if junk.status_code != 422:
                bad.append(("chiffres: junk codes not refused before the turn", junk.status_code))
            if zok.status_code != 200:
                bad.append("the figures' turns starve the zones")
            if cl.get(qc).content != free.content:
                bad.append("chiffres: a refusal was kept")
        finally:
            api.CHIFFRES_GARDE = savedc
        try:
            warm = cl.get(q(diplome=dip, serie="bg", spe1=a, spe2=b, mention_bac="ab"))
            held = [memo._turn.acquire(timeout=1) for _ in range(api.ZONES_PARALLEL)]
            try:
                r = cl.get(q(diplome=dip, serie="bg", spe1=a, spe2=b, mention_bac="tb"))
                r2 = cl.get(q(diplome=dip, serie="bg", spe1=a, spe2=b, mention_bac="ab", moyenne="13"))
                again = cl.get(q(diplome=dip, serie="bg", spe1=a, spe2=b, mention_bac="ab"))
            finally:
                [memo._turn.release() for h in held if h]
            for x in (r, r2):
                if x.status_code != 503 or not x.headers.get("retry-after", "").isdigit() or "no-store" not in (x.headers.get("cache-control") or "") \
                        or "Réessayez" not in x.json().get("detail", ""):
                    bad.append(("busy answer", x.status_code, dict(x.headers).get("retry-after"), x.headers.get("cache-control")))
            if again.status_code != 200 or again.content != warm.content:
                bad.append("a kept answer is refused while the builds are busy")
            if cl.get(q(diplome=dip, serie="bg", spe1=a, spe2=b, mention_bac="tb")).status_code != 200:
                bad.append("a refusal was kept")
        finally:
            api.ZONES_MEMO = saved
        # every waiter holds a worker thread (40 in all): the two queues and every turn together stay under half of them
        if not (0 < api.CHIFFRES_PARALLEL <= 4 and 1 <= api.CHIFFRES_WAIT <= 9 and api.ZONES_MEMO.queue == api.ZONES_QUEUE
                and api.CHIFFRES_GARDE.queue == api.CHIFFRES_QUEUE and api.CHIFFRES_GARDE.parallel == api.CHIFFRES_PARALLEL
                and 1 <= api.ZONES_QUEUE and 1 <= api.CHIFFRES_QUEUE
                and api.ZONES_QUEUE + api.CHIFFRES_QUEUE + api.ZONES_PARALLEL + api.CHIFFRES_PARALLEL <= 20):
            bad.append(("queues out of range", api.ZONES_QUEUE, api.CHIFFRES_QUEUE, api.CHIFFRES_PARALLEL, api.CHIFFRES_WAIT))
        if not (0 < api.ZONES_PARALLEL <= 4 and 1 <= api.ZONES_WAIT <= 9 and 4_000_000 <= api.ZONES_BYTES <= 64_000_000):
            bad.append(("limits out of range (a wait under Vercel's 10 s, a budget far under the function's memory)",
                        api.ZONES_PARALLEL, api.ZONES_WAIT, api.ZONES_BYTES))
    return not bad, f"memo and route; problems {bad[:3]}"


# ------------------------------------------------------------------------------------------------------- TP4 DuckDB limits
@check("TP4 DuckDB: memory limit and spill folder on the server's connection, closed shape for the variable, heavy routes under half the default")
def tp4(c: Ctx):
    import tempfile
    bad = []
    with client(c) as (cl, api):
        for v, want in (("2gb", "2GB"), ("1GB", "1GB"), ("64mb", "64MB"), ("63MB", "512MB"), ("0MB", "512MB"), ("x", "512MB"), (None, "512MB"),
                        ("", "512MB"), ("512MB'; DROP", "512MB"), ("100000MB", "512MB"), ("65GB", "512MB"), ("1.5GB", "512MB"), ("512", "512MB")):
            if api._duck_memory(v) != want:
                bad.append(("variable", v, api._duck_memory(v)))
        con = api._con()
        mem, tmp = con.execute("SELECT current_setting('memory_limit'), current_setting('temp_directory')").fetchone()
        import duckdb
        probe = duckdb.connect()
        probe.execute(f"SET memory_limit='{api.DUCK_MEMORY}'")
        shown = probe.execute("SELECT current_setting('memory_limit')").fetchone()[0]
        probe.close()
        if mem != shown:
            bad.append(("memory limit not set", mem, shown))
        if not tmp.startswith(tempfile.gettempdir()) or str(c.db.parent) in tmp:
            bad.append(("spill folder beside the database", tmp))
        # the server's instance may be one another test of this process left open, its folder already moved: a database of our own too
        own = duckdb.connect()
        api._duck_limits(own)
        mine = own.execute("SELECT current_setting('temp_directory')").fetchone()[0]
        own.close()
        if not mine.startswith(tempfile.gettempdir()):
            bad.append(("spill folder not moved on a new database", mine))
        if c.real:
            dip, men, a, b, dk = profile(c)
            saved = api.DUCK_MEMORY
            api.DUCK_MEMORY, api._DUCK["shown"] = "256MB", None
            del con
            api._con.cache_clear()
            try:
                con = api._con()
                low = con.execute("SELECT current_setting('memory_limit')").fetchone()[0]
                if not low.startswith("244"):
                    bad.append(("the limit of the test was not applied", low))
                code = con.execute("SELECT cod_aff_form FROM core.formation_year WHERE session = (SELECT max(session) FROM core.formation_year) LIMIT 1").fetchone()[0]
                from suptracker import observatoire
                observatoire._BUILD.clear()             # a kept Observatoire would answer 200 without computing anything
                for url in (q(diplome="*", serie="bg", spe1=a, spe2=b, mention_bac="ab", lecture="true"), "/api/carte/couche",
                            "/api/search/codes?q=droit", f"/api/formation/{code}", "/api/observatoire", "/api/reconnaissance",
                            f"/api/journey/stage1?spe1={a}&spe2={b}"):
                    r = cl.get(url)
                    if r.status_code != 200:
                        bad.append(("fails under 256 MB", url[:40], r.status_code))
                # two builds at once (the route's bound) share the one limit
                import threading
                got = []
                two = [q(diplome="*", serie="bg", spe1=a, spe2=b, mention_bac=m, lecture="true") for m in ("b", "tb")]
                ts = [threading.Thread(target=lambda u=u: got.append(cl.get(u).status_code)) for u in two]
                [t.start() for t in ts]
                [t.join() for t in ts]
                if got != [200, 200]:
                    bad.append(("two at once fail under 256 MB", got))
            finally:
                api.DUCK_MEMORY, api._DUCK["shown"] = saved, None
                del con
                api._con.cache_clear()
    return not bad, f"limit {shown}, spill folder {tmp}; problems {bad[:3]}"


# ------------------------------------------------------------------------------------------------------- TP5 fingerprint
def rx_imports(text: str) -> set[str]:
    """An independent reading of a module's imports of the package (regular expressions, not the syntax tree)."""
    out: set[str] = set()
    names = lambda s: {x.strip().split(" as ")[0].strip("() ") for x in s.split(",")}  # noqa: E731
    text = re.sub(r"\(([^)]*)\)", lambda m: m.group(1).replace("\n", " "), text)
    for m in re.finditer(r"^[ \t]*from[ \t]+(?:\.|suptracker\b\.?)(\w*)[ \t]+import[ \t]+([^\n#]+)", text, re.M):
        out |= {m.group(1)} if m.group(1) else names(m.group(2))
    out |= set(re.findall(r"^[ \t]*import[ \t]+suptracker\.(\w+)", text, re.M))
    return {x for x in out if x}


@check("TP5 data fingerprint: only the code the build runs, read two ways and checked against a real import; workflow uses it")
def tp5(c: Ctx):
    B = c.module("build_inputs")
    bad = []
    seen, todo = set(), ["ingest", "build"]            # the red team's own entry points: what the data workflow runs
    while todo:
        m = todo.pop()
        if m not in seen and (PKG / f"{m}.py").exists():
            seen.add(m)
            todo += sorted(rx_imports(apitext.chemin(PKG / f"{m}.py").read_text()))
    got = B.closure()
    if sorted(seen) != got:
        bad.append(("the two readings differ", sorted(seen ^ set(got))[:6]))
    r = subprocess.run([sys.executable, "-c", "import sys; import suptracker.build, suptracker.ingest; "
                        "print(' '.join(sorted(m.split('.')[1] for m in sys.modules if m.startswith('suptracker.'))))"],
                       cwd=ROOT, capture_output=True, text=True, timeout=300)
    loaded = set(r.stdout.split())
    if r.returncode or not {"build", "ingest", "harmonize"} <= loaded or loaded - set(got):
        bad.append(("a module the build loads is missing", sorted(loaded - set(got))[:6], r.stderr[-200:]))
    dyn = [p.name for p in PKG.glob("*.py") if re.search(r"import_module|__import__", p.read_text())]
    if dyn:
        bad.append(("a module name computed at run time", dyn))
    out = B.outside()
    STORES = {"analytics", "contact"}                    # their own SQLite / Redis stores, never the warehouse
    writers = [m for m in out if m not in STORES and re.search(r"CREATE (?:OR REPLACE )?(?:TABLE|SCHEMA)|INSERT INTO|COPY ", apitext.chemin(PKG / f"{m}.py").read_text())]
    if writers:
        bad.append(("a module outside the list writes tables", writers))
    must_in = {"build", "ingest", "harmonize", "carte", "search", "precomp", "journey", "staging", "vie"}
    must_out = {"api", "cache", "securite", "seo", "legal", "contact", "analytics"}
    if not must_in <= set(got) or not must_out <= set(out):
        bad.append(("list", sorted(must_in - set(got)), sorted(must_out - set(out))))
    files = B.files()
    tracked = set(subprocess.run(["git", "ls-files", "--", "suptracker"], cwd=ROOT, capture_output=True, text=True).stdout.split())
    if not files or set(files) - tracked or any(not f.startswith("suptracker/") or f.startswith("suptracker/static") for f in files):
        bad.append(("a listed file is not a committed module of the package", sorted(set(files) - tracked)[:4]))
    wf = c.src("workflow")
    line = next((x for x in wf.splitlines() if "git ls-files -s --" in x and "data/sources" in x), "")
    # the list is read first into $inputs and must not be empty (a failing script must stop the step); the verification
    # scripts, whose output is committed with the warehouse, count; no other script, no module outside the list
    if 'inputs=$(python scripts/build_inputs.py)\n          [ -n "$inputs" ]\n' not in wf or "-- $inputs " not in line \
            or "'suptracker/*.py'" in line or re.search(r"\sscripts\s", line) or "--outside" in wf \
            or "scripts/verify_ground_truth.py scripts/verify_persona.py" not in line \
            or "'requirements*' pyproject.toml" not in line or "data/rapports/harvest" not in line:
        bad.append(("the workflow's fingerprint", line[:120]))
    return not bad, f"{len(got)} modules of {len(got) + len(out)} are build inputs; problems {bad[:3]}"


# ------------------------------------------------------------------------------------------------------- TP6 missed runs
def cadence_hours(cron: str) -> int:
    """Hours between two runs of a cron line, by fixed rules on its five fields (the shapes this repository uses)."""
    mi, h, dom, mon, dow = cron.split()
    if dom.isdigit():
        return 31 * 24
    if dow != "*":
        days = sorted({int(x) % 7 for x in dow.split(",")}) if re.fullmatch(r"\d(,\d)*", dow) else []
        if len(days) < 2:
            return 7 * 24
        return 24 * max((b - a) % 7 or 7 for a, b in zip(days, days[1:] + days[:1]))
    if h.startswith("*/"):
        return int(h[2:])
    return 24 if h.isdigit() else 1


EXEMPT = {"suptracker-fraicheur.yml": "the watcher itself, on the same scheduler: nothing here sees it stop; only the external probe of docs/incident.md does",
          "suptracker-data.yml": "watched through its last result and the waiting inputs (fraicheur's first two checks)"}


@check("TP6 a scheduled task that stopped is said: every scheduled workflow watched, limits above the schedule, crafted runs")
def tp6(c: Ctx):
    F = c.module("fraicheur")
    bad = []
    crons = {}
    for p in sorted(WORKFLOWS.glob("*.yml")):
        found = re.findall(r'^\s*- cron: "([^"]+)"', p.read_text(), re.M)
        if found:
            crons[p.name] = found
    for wf, lines in crons.items():
        if wf in EXEMPT:
            continue
        if wf not in F.VEILLE:
            bad.append(("a scheduled workflow is not watched", wf))
            continue
        # its schedule of an ordinary day: the lines that run all year (the monitor's peak lines are apart), else its slowest
        year = [x for x in lines if x.split()[3] == "*"] or lines
        base = max(cadence_hours(x) for x in year)
        lim = F.VEILLE[wf][1]
        if wf == "suptracker-monitor.yml":                # delivery measured: every 11 h at the median, 27 h at worst
            if not 27 < lim <= 36:
                bad.append(("the monitor's limit is under what GitHub delivers, or over a day and a half", lim))
        elif not base < lim <= 4 * base:
            bad.append(("limit not between the schedule and four times it", wf, base, lim))
    if set(F.VEILLE) - set(crons):
        bad.append(("watched but not scheduled", sorted(set(F.VEILLE) - set(crons))))
    utc = dt_.timezone.utc
    now = dt_.datetime(2026, 12, 5, 14, 0, tzinfo=utc)
    fresh = {w: now - dt_.timedelta(hours=1) for w in F.VEILLE}
    late, unread = F.veille_late(fresh, now)
    if late or unread:
        bad.append(("on time read as late", late, unread))
    for wf, (label, _) in F.VEILLE.items():
        lim = F.veille_limit(wf, now)
        for delta, want in ((lim - 0.5, False), (lim + 0.5, True)):
            runs = {**fresh, wf: now - dt_.timedelta(hours=delta)}
            l, _u = F.veille_late(runs, now)
            if bool(l) != want or (l and (label not in l[0] or wf[:-4] not in l[0])):
                bad.append(("edge", wf, delta, l))
    peak, off = dt_.datetime(2027, 2, 1, 12, tzinfo=utc), dt_.datetime(2027, 6, 1, 12, tzinfo=utc)
    if F.veille_limit("suptracker-monitor.yml", peak) != F.veille_limit("suptracker-monitor.yml", off):
        bad.append("the monitor's limit tightens in the peak: it alarmed thirteen days in thirty on the measured delivery")
    if not (F.veille_limit("suptracker-rapports.yml", now) == 48 and F.veille_limit("suptracker-rapports.yml", off) > 7 * 24):
        bad.append("the report harvest's daily months")
    late, unread = F.veille_late({**fresh, "suptracker-jpo.yml": None}, now)
    if late or unread != ["suptracker-jpo"]:
        bad.append(("a workflow never run alarms or is not named", late, unread))
    res = dict((n, (ok, d)) for n, ok, d in F.verdicts({"veille": {**fresh, "suptracker-monitor.yml": now - dt_.timedelta(hours=40)}}, now))
    ok, d = res.get("tâches planifiées", (True, ""))
    if ok or "suptracker-monitor" not in d:
        bad.append(("verdict", ok, d[:80]))
    if not dict((n, ok) for n, ok, d in F.verdicts({"veille": None}, now)).get("tâches planifiées"):
        bad.append("an unreachable API alarms")
    if not dict((n, ok) for n, ok, d in F.verdicts({"veille": fresh}, now)).get("tâches planifiées"):
        bad.append("on time alarms")
    rep = F.report(F.verdicts({"veille": {**fresh, "suptracker-monitor.yml": now - dt_.timedelta(hours=40)}}, now), now)
    if "Run workflow" not in rep or "PROBLÈME" not in rep:
        bad.append("the report does not say what to do")
    # reading GitHub: one failed read leaves that workflow unread, the others read
    saved = F.gh

    def gh(path, token=None):
        if "suptracker-jpo.yml" in path:
            raise OSError("down")
        if "suptracker-miroir.yml" in path:
            return {"workflow_runs": []}
        if "branch=main" not in path or "per_page=1" not in path or "event=schedule" not in path:
            raise AssertionError(path)
        return {"workflow_runs": [{"run_started_at": "2026-12-05T10:00:00Z", "created_at": "2026-12-05T09:00:00Z"}]}
    F.gh = gh
    try:
        runs = F.last_runs("o/r", None)
    finally:
        F.gh = saved
    if runs.get("suptracker-jpo.yml") is not None or runs.get("suptracker-miroir.yml") is not None \
            or runs.get("suptracker-monitor.yml") != dt_.datetime(2026, 12, 5, 10, tzinfo=utc) or set(runs) != set(F.VEILLE):
        bad.append(("reading the runs", {k: str(v) for k, v in list(runs.items())[:3]}))
    # wiring: measure() reads the runs; the months of the daily harvest are the cron's own
    if not re.search(r'def measure\(.*?\n        m\["veille"\] = last_runs\(repo, token\)', c.src("fraicheur"), re.S):
        bad.append("measure() does not read the scheduled runs")
    months = re.search(r'cron: "\d+ \d+ \* ([\d,-]+) \*"', (WORKFLOWS / "suptracker-rapports.yml").read_text())
    want = set()
    for part in (months.group(1).split(",") if months else []):
        a, _, b = part.partition("-")
        want |= set(range(int(a), int(b or a) + 1))
    if set(F.VEILLE_RAPPORTS_DAILY) != want:
        bad.append(("the daily months of the report harvest differ from its cron", sorted(want)))
    wf = (WORKFLOWS / "suptracker-fraicheur.yml").read_text()
    if "actions: read" not in wf:
        bad.append("the watcher may not read the runs")
    return not bad, f"{len(F.VEILLE)} workflows watched, {len(EXEMPT)} exempt with a reason; problems {bad[:3]}"


# ------------------------------------------------------------------------------------------------------- TP7 bundle size
@check("TP7 the Vercel function's size is added up and under the limit; an unmeasured library fails; the data workflow runs it")
def tp7(c: Ctx):
    BU = c.module("bundle")
    bad = []
    m = BU.measure()
    ok, txt = BU.verdict(m)
    if not ok or m["manquantes"]:
        bad.append(("the function is too large or unmeasured", txt))
    names = {f for f, _ in BU.served()}       # sprint A5.2 step 2: the databases come from their release, not from git
    if not {"data/suptracker.duckdb", "data/rapport_textes.duckdb", "suptracker/api.py", "requirements.txt"} <= names:
        bad.append("a served file is not counted")
    out = [f for f in names if f.startswith(("data/sources/", "data/fiches/", "data/rapports/", "tests/", "scripts/")) or f == "data/sources_brutes.duckdb"]
    if out:
        bad.append(("a file Vercel drops is counted", out[:3]))
    disk = (ROOT / "data" / "suptracker.duckdb").stat().st_size + (ROOT / "data" / "rapport_textes.duckdb").stat().st_size
    if m["fichiers"] < disk or m["bibliotheques"] < 40_000_000:
        bad.append(("under-count", m["fichiers"], disk, m["bibliotheques"]))
    # the databases the deploy fetches: the pointer's size when absent, the file's own size once fetched
    import json as _json
    import tempfile
    with tempfile.TemporaryDirectory() as t:
        (Path(t) / "data").mkdir()
        (Path(t) / "data" / "entrepot.json").write_text(_json.dumps({"fichiers": {"a.duckdb": {"taille": 7}, "b.duckdb": {"taille": 9}}}))
        (Path(t) / "data" / "b.duckdb").write_bytes(b"x" * 3)
        if BU.databases(Path(t)) != {"data/a.duckdb": 7, "data/b.duckdb": 3}:
            bad.append(("fetched databases", BU.databases(Path(t))))
        (Path(t) / "data" / "entrepot.json").write_text("{")
        if BU.databases(Path(t)) != {}:
            bad.append("an unreadable pointer counts something")
    libs, missing = BU.libraries("duckdb==2.0.0\n# comment\nnot-a-library-xyz==1.0\nfastapi==0.165.1\n")
    if missing != ["not-a-library-xyz"] or [n for n, _ in libs] != ["duckdb", "fastapi"] or any(s <= 0 for _, s in libs):
        bad.append(("libraries", libs, missing))
    base = {"fichiers": 1, "bibliotheques": 1, "manquantes": [], "plus_gros": [], "libs": []}
    if BU.verdict({**base, "total": BU.LIMIT})[0] or not BU.verdict({**base, "total": BU.LIMIT - 1})[0] \
            or BU.verdict({**base, "total": 10, "manquantes": ["duckdb"]})[0]:
        bad.append("verdict")
    if not BU.ALERT < BU.LIMIT < BU.VERCEL_MAX == 250_000_000:
        bad.append("limits")
    wf = c.src("workflow")
    i, j = wf.find("python scripts/bundle.py"), wf.find("- name: Commit warehouse")
    if not 0 < i < j or not re.search(r"^\s*python scripts/bundle\.py\s*$", wf, re.M):
        bad.append("the data workflow does not measure the function before its commit")
    return not bad, f"{txt}; problems {bad[:3]}"


# ------------------------------------------------------------------------------------------------------- TP8 contact cap
@check("TP8 contact form: the daily cap is per address (a changed browser name, an IPv6 /64), others still write, nothing more stored")
def tp8(c: Ctx):
    import tempfile

    from suptracker import analytics as A
    CT = c.module("contact")
    bad = []
    day = dt_.date(2026, 12, 5)
    ok = {"type": next(iter(CT.TYPES)), "message": "Une erreur dans un chiffre de la page.", "page": "/contact"}
    with tempfile.TemporaryDirectory() as tmp:
        CT.reset_store(CT.SqliteStore(Path(tmp) / "c.sqlite"))
        try:
            def send(ip, ua):
                try:
                    CT.submit(dict(ok), {"x-real-ip": ip, "user-agent": ua}, day=day)
                    return True
                except CT.Limited:
                    return False
            got = [send("198.51.100.7", f"Browser {i}") for i in range(CT.PER_VISITOR_DAY + 3)]
            if got != [True] * CT.PER_VISITOR_DAY + [False] * 3:
                bad.append(("a changed browser name is a new visitor", got))
            got6 = [send(f"2001:db8:1:2:{i:x}::1", "B") for i in range(1, CT.PER_VISITOR_DAY + 3)]
            if got6 != [True] * CT.PER_VISITOR_DAY + [False] * 2:
                bad.append(("an IPv6 /64 is not one address", got6))
            if not send("198.51.100.8", "Browser 0") or not send("2001:db8:1:3::1", "B") or not send("::ffff:198.51.100.9", "B"):
                bad.append("another address is refused")
            if send("::ffff:198.51.100.7", "B"):
                bad.append("the IPv4 address written as IPv6 is another visitor")
            rows = [json.loads(v) for v in CT.store().all()]
            if any(set(r) - set(CT.STORED) for r in rows) or any("198.51" in json.dumps(r) or "Browser" in json.dumps(r) for r in rows):
                bad.append(("something more is stored with a message", sorted({k for r in rows for k in r})))
        finally:
            CT.reset_store(None)
    if A.visitor_id(CT.cap_address("198.51.100.7"), CT.CAP_KEY, day) in {A.visitor_id("198.51.100.7", ua, day) for ua in ("", "Mozilla/5.0", "B")}:
        bad.append("the counter key is an audience pseudonym")
    if [CT.cap_address(x) for x in ("", "x", " 198.51.100.7 ")] != ["", "x", "198.51.100.7"]:
        bad.append("cap_address on junk")
    return not bad, f"cap {CT.PER_VISITOR_DAY} per address and day; problems {bad[:3]}"


# ------------------------------------------------------------------------------------------------------- TP9 the page retries
@check("TP9 the page asks the zones once more after a 503, and only then, through the page's one retry")
def tp9(c: Ctx):
    import redteam_lecture as RL
    bad = []
    prog = """
const IN = JSON.parse(require('fs').readFileSync(0, 'utf8'));
let calls = 0, waited = [];
const setTimeout = (fn, ms) => { waited.push(ms); fn(); };
Math.random = () => 0.5;
const apiErrorText = (m) => String(m);
const API_PRIVE = [];
const AbortController = undefined, API_WAIT_MS = 0, API_BODY_MS = 0;      // the time limits are redteam_pannes's subject
let script = [];
const fetch = async () => { const s = script[calls++]; return { ok: s === 200, status: s, statusText: "x", headers: { get: (h) => (s === 503 && h === "Retry-After" ? "5" : null) }, json: async () => (s === 200 ? { ok: 1 } : { detail: "d" + s }) }; };
""" + "\n".join(RL.top(c.js, n) for n in ("API_RETRY_MAX_S", "apiPause", "apiError", "apiFetch", "api")) + """
(async () => {
  const out = [];
  for (const sc of IN) {
    calls = 0; waited = []; script = sc;
    let res;
    try { res = await api("/x"); } catch (e) { res = "err:" + e.message; }
    out.push([calls, waited, res]);
  }
  process.stdout.write(JSON.stringify(out));
})();"""
    r = nodefile.run(["node", "-e", prog], input=json.dumps([[200], [503, 200], [503] * 6, [500, 500], [422, 422]]),
                     capture_output=True, text=True, timeout=60)
    if r.returncode:
        return False, r.stderr[-300:]
    o = json.loads(r.stdout)
    wait = 6000                     # the server's « Retry-After: 5 » (api._busy) and the middle of the 0-2 s draw
    want = [[1, [], {"ok": 1}], [2, [wait], {"ok": 1}], [2, [wait], "err:d503"], [1, [], "err:d500"], [1, [], "err:d422"]]
    if o != want:
        bad.append(("retry", o))
    # both routes through api() itself: a helper that retries on top of it asked four times (Codex, PR 300)
    for route, what in (("zones", "the zones"), ("chiffres", "the cards' figures")):
        # audit 10, PR 9: one more address for the zones, the empty answer that makes the server read them early: a plain fetch,
        # so that a busy server is never asked twice for it
        asks = 2 if route == "zones" else 1             # the search page, and « filières proches » in Mes vœux (26 December 2026)
        prete = len(re.findall(r"(?<![\w.])fetch\(`/api/carte/zones\?[^\n]*&lecture=prete`\)\.catch\(\(\) => null\);", c.js)) if route == "zones" else 0
        if len(re.findall(r"(?<![\w.])api\(`/api/carte/%s\?" % route, c.js)) != asks or c.js.count("(`/api/carte/%s?" % route) != asks + prete:
            bad.append(f"{what} are not asked through api()")
        if prete > 1 or (route == "zones" and "lecture=prete" in c.js and prete != 1):
            bad.append("the early reading of the zones is asked with a retry")
    if len(re.findall(r"=== 503|!== 503", c.js)) != 1:
        bad.append("a second place of the page retries after a 503")
    return not bad, f"second ask after {wait} ms on a 503 only; problems {bad[:3]}"


# ------------------------------------------------------------------------------------------------------- TP10 docs, wiring
@check("TP10 docs and wiring: test file, CI duration, README section, CLAUDE.md rule, incident guide")
def tp10(c: Ctx):
    bad = []
    if not (ROOT / "tests" / "test_tenir.py").exists():
        bad.append("tests/test_tenir.py")
    if "tests/test_tenir.py" not in json.loads((ROOT / "tests" / "durations.json").read_text()):
        bad.append("durations.json")
    if "Tenir le pic (sprint A2" not in (ROOT / "README.md").read_text():
        bad.append("README section")
    cl = memoire.texte()
    if "Tenir le pic (sprint A2" not in cl or "redteam_tenir.py" not in cl:
        bad.append("CLAUDE.md rule")
    if "/readyz" not in (ROOT / "docs" / "incident.md").read_text():
        bad.append("the incident guide's external probe")
    return not bad, f"problems {bad}"


# ------------------------------------------------------------------------------------------------------- TP11 mutation test
def _mut(text: str, old: str, new: str) -> str:
    if old not in text:
        raise RuntimeError(f"anchor gone: {old[:60]}")
    return text.replace(old, new, 1)


def mutants(c: Ctx):
    api, carte, garde, contact = (c.src(n) for n in ("api", "carte", "garde", "contact"))
    fr, bu, bi, wf, js = c.src("fraicheur"), c.src("bundle"), c.src("build_inputs"), c.src("workflow"), c.js
    yield "TP1", "unknown parameters accepted", dict(py={"api": _mut(api, "    if set(noms) - connus or len(noms) != len(set(noms)):", "    if len(noms) != len(set(noms)):")})
    yield "TP1", "repeated parameters accepted", dict(py={"api": _mut(api, "    if set(noms) - connus or len(noms) != len(set(noms)):", "    if set(noms) - connus:")})
    yield "TP1", "specialties not validated", dict(py={"api": _mut(api, "        dkey = _dkey(spe1, spe2)\n    # R5: \"sm\"", "        dkey = J.doublette_key(spe1, spe2)\n    # R5: \"sm\"")})
    yield "TP1", "an unknown type computed and kept", dict(py={"carte": _mut(carte, "    if diplome not in known or (mention and mention not in known[diplome]):\n        return None\n", "")})
    yield "TP1", "the mention dropped from the key", dict(py={"carte": _mut(carte, "    return (diplome, mention or None)\n\n\ndef zones_vide", "    return (diplome, None)\n\n\ndef zones_vide")})
    yield "TP1", "the layer's rows of another type", dict(py={"carte": _mut(carte, "        items = [x for x in by_dip.get(diplome, []) if not mention or mention in (x[\"mention\"], x[\"groupe\"], x.get(\"groupe2\"))]\n        if not items:", "        items = [x for x in by_dip.get(diplome, [])]\n        if not items:")})
    yield "TP2", "the band out of the key", dict(py={"api": _mut(api, "(*key, dkey, band, serie, lecture, vk), build)", "(*key, dkey, serie, lecture, vk), build)")})
    yield "TP2", "the reading out of the key", dict(py={"api": _mut(api, "(*key, dkey, band, serie, lecture, vk), build)", "(*key, dkey, band, serie, vk), build)")})
    yield "TP2", "an average kept", dict(py={"api": _mut(api, "        if moy is not None:\n            body = ZONES_MEMO.run(build)\n        else:\n", "        if False:\n            body = ZONES_MEMO.run(build)\n        else:\n")})
    yield "TP2", "no memo", dict(py={"api": _mut(api, "            body = ZONES_MEMO.get((CA._fingerprint(con.cursor()), _DUCK[\"epoch\"]), (*key, dkey, band, serie, lecture, vk), build)", "            body = ZONES_MEMO.run(build)")})
    yield "TP2", "kept across connections", dict(py={"api": _mut(api, "ZONES_MEMO.get((CA._fingerprint(con.cursor()), _DUCK[\"epoch\"]),", "ZONES_MEMO.get((CA._fingerprint(con.cursor()), 0),")})
    yield "TP3", "no bound on the builds", dict(py={"garde": _mut(garde, "        if not self._turn.acquire(blocking=False):         # a free turn is taken without queueing", "        if False:")})
    yield "TP3", "one build per request", dict(py={"garde": _mut(garde, "            mine = flight is None\n", "            mine = True\n")})
    yield "TP3", "no budget", dict(py={"garde": _mut(garde, "                    while self._size > self.max_bytes:", "                    while False:")})
    yield "TP3", "first in, first out", dict(py={"garde": _mut(garde, "                self._kept.move_to_end(key)\n", "")})
    yield "TP3", "an oversized answer kept", dict(py={"garde": _mut(garde, "and len(value) <= self.max_bytes // 4:", "and True:")})
    yield "TP3", "a new stamp keeps the old answers", dict(py={"garde": _mut(garde, "            if stamp != self._stamp:                       # another warehouse", "            if False:                       # another warehouse")})
    yield "TP3", "a failed run keeps its turn", dict(py={"garde": _mut(garde, "            with self._lock:\n                self.running -= 1\n            self._turn.release()", "            with self._lock:\n                self.running -= 1")})
    yield "TP3", "busy answered 500", dict(py={"api": _mut(api, "    return JSONResponse({\"detail\": OCCUPE}, status_code=503, headers={\"Retry-After\": \"5\"})", "    return JSONResponse({\"detail\": OCCUPE}, status_code=500)")})
    yield "TP3", "no Retry-After", dict(py={"api": _mut(api, "status_code=503, headers={\"Retry-After\": \"5\"})", "status_code=503)")})
    yield "TP3", "a wait longer than the function lives", dict(py={"api": _mut(api, "ZONES_BYTES, ZONES_PARALLEL, ZONES_WAIT = 24_000_000, 2, 8.0", "ZONES_BYTES, ZONES_PARALLEL, ZONES_WAIT = 24_000_000, 2, 60.0")})
    yield "TP4", "no memory limit", dict(py={"api": _mut(api, "    if mem != _DUCK[\"shown\"]:\n        con.execute(f\"SET memory_limit='{DUCK_MEMORY}'\")", "    if False:\n        con.execute(f\"SET memory_limit='{DUCK_MEMORY}'\")")})
    yield "TP4", "spill folder beside the database", dict(py={"api": _mut(api, "    if tmp != want:\n", "    if False:\n")})
    yield "TP4", "the variable read as it comes", dict(py={"api": _mut(api, "    if not re.fullmatch(r\"[1-9]\\d{0,4}(MB|GB)\", v):\n        return default\n", "    if not v:\n        return default\n    if not re.fullmatch(r\"[1-9]\\d{0,4}(MB|GB)\", v):\n        return v\n")})
    yield "TP4", "a limit under the site's needs accepted", dict(py={"api": _mut(api, "    return v if 64 <= mb <= 64 * 1024 else default", "    return v")})
    yield "TP5", "function-level imports missed", dict(py={"build_inputs": _mut(bi, "    for node in ast.walk(ast.parse(path.read_text(encoding=\"utf-8\"))):", "    for node in ast.parse(path.read_text(encoding=\"utf-8\")).body:")})
    # (the build imports the ingestion: dropping "ingest" from ENTRY changes nothing, so the seeded bug drops the build)
    yield "TP5", "the build forgotten", dict(py={"build_inputs": _mut(bi, 'ENTRY = ("ingest", "build")', 'ENTRY = ("ingest",)')})
    yield "TP5", "every file again", dict(py={"workflow": _mut(wf, "git ls-files -s -- $inputs scripts/verify_ground_truth.py scripts/verify_persona.py 'requirements*'", "git ls-files -s -- 'suptracker/*.py' scripts 'requirements*'")})
    yield "TP5", "the requirements out of the fingerprint", dict(py={"workflow": _mut(wf, "scripts/verify_persona.py 'requirements*' pyproject.toml data/sources", "scripts/verify_persona.py data/sources")})
    yield "TP6", "the monitor not watched", dict(py={"fraicheur": _mut(fr, '    "suptracker-monitor.yml": ("surveillance du site", 30 * H),\n', "")})
    yield "TP6", "the nightly suite not watched", dict(py={"fraicheur": _mut(fr, '    "suptracker.yml": ("suite complète des tests de la nuit", 2 * D),\n', "")})
    yield "TP6", "a limit under the schedule", dict(py={"fraicheur": _mut(fr, '("récolte des portes ouvertes", 4 * D)', '("récolte des portes ouvertes", 2 * D)')})
    yield "TP6", "a limit of a year", dict(py={"fraicheur": _mut(fr, '("récolte des aides officielles", 9 * D)', '("récolte des aides officielles", 365 * D)')})
    yield "TP6", "late never said", dict(py={"fraicheur": _mut(fr, "        if hours > lim:\n", "        if False:\n")})
    yield "TP6", "a workflow never run alarms", dict(py={"fraicheur": _mut(fr, "        if last is None:\n            unread.append(wf.removesuffix(\".yml\"))\n            continue\n", "        if last is None:\n            last = now - dt_.timedelta(days=999)\n")})
    yield "TP6", "a run of any event counts", dict(py={"fraicheur": _mut(fr, "&event=schedule", "")})
    yield "TP6", "the runs never read", dict(py={"fraicheur": _mut(fr, 'm["veille"] = last_runs(', 'm["veille_"] = last_runs(')})
    yield "TP6", "the daily months typed wrong", dict(py={"fraicheur": _mut(fr, "VEILLE_RAPPORTS_DAILY = (12, 1, 2, 3)", "VEILLE_RAPPORTS_DAILY = (12,)")})
    yield "TP6", "a 6-hour monitor limit", dict(py={"fraicheur": _mut(fr, '("surveillance du site", 30 * H)', '("surveillance du site", 6 * H)')})
    yield "TP7", "the bundle check never blocks", dict(py={"workflow": _mut(wf, "          python scripts/bundle.py\n", "          python scripts/bundle.py || true\n")})
    yield "TP5", "the verification scripts out of the fingerprint", dict(py={"workflow": _mut(wf, " scripts/verify_ground_truth.py scripts/verify_persona.py", "")})
    yield "TP5", "a failing list hashes no code", dict(py={"workflow": _mut(wf, '          [ -n "$inputs" ]\n', "")})
    yield "TP6", "the verdict always green", dict(py={"fraicheur": _mut(fr, '        out.append(("tâches planifiées", not late,', '        out.append(("tâches planifiées", True,')})
    yield "TP6", "any branch's run counts", dict(py={"fraicheur": _mut(fr, "/runs?branch=main&event=schedule&per_page=1", "/runs?event=schedule&per_page=1")})
    yield "TP6", "one failed read loses them all", dict(py={"fraicheur": _mut(fr, "        except Exception as e:  # noqa: BLE001\n            print(f\"GitHub API ({wf})", "        except ZeroDivisionError as e:  # noqa: BLE001\n            print(f\"GitHub API ({wf})")})
    yield "TP7", "the limit at Vercel's own", dict(py={"bundle": _mut(bu, "LIMIT = 240_000_000", "LIMIT = 250_000_000")})
    yield "TP7", "an unmeasured library counts for nothing", dict(py={"bundle": _mut(bu, '    if m["manquantes"]:\n', "    if False:\n")})
    yield "TP7", "libraries not counted", dict(py={"bundle": _mut(bu, "    n_files, n_libs = sum(s for _, s in files), sum(s for _, s in libs)", "    n_files, n_libs = sum(s for _, s in files), 0")})
    yield "TP7", "ignored files counted", dict(py={"bundle": _mut(bu, "            if (root / f).is_file() and not vercel_ignored(f\"{base}/{f}\", ignore_text)]", "            if (root / f).is_file()]")})
    yield "TP7", "the fetched databases not counted", dict(py={"bundle": _mut(bu, "    return kept(tr, ignore, root) + [(f, n) for f, n in databases(root).items()", "    return kept(tr, ignore, root) + [(f, n) for f, n in {}.items()")})
    yield "TP7", "a fetched database counted at the pointer's size", dict(py={"bundle": _mut(bu, 'q.stat().st_size if q.is_file() else int(f["taille"])', 'int(f["taille"])')})
    yield "TP7", "never fails", dict(py={"bundle": _mut(bu, '    return m["total"] < LIMIT, txt', "    return True, txt")})
    yield "TP7", "not run by the data workflow", dict(py={"workflow": _mut(wf, "          python scripts/bundle.py\n", "")})
    yield "TP8", "the browser name back in the key", dict(py={"contact": _mut(contact, "    vid = A.visitor_id(cap_address(A.client_ip(headers)), CAP_KEY, day)", '    vid = A.visitor_id(A.client_ip(headers), headers.get("user-agent", ""), day)')})
    yield "TP8", "each IPv6 address its own", dict(py={"contact": _mut(contact, "    vid = A.visitor_id(cap_address(A.client_ip(headers)), CAP_KEY, day)", "    vid = A.visitor_id(A.client_ip(headers), CAP_KEY, day)")})
    yield "TP8", "the audience pseudonym's key space", dict(py={"contact": _mut(contact, 'CAP_KEY = "\\x00contact"', 'CAP_KEY = ""')})
    yield "TP8", "mapped IPv4 another visitor", dict(py={"contact": _mut(contact, "        if a.ipv4_mapped is not None:\n            return str(a.ipv4_mapped)\n", "")})
    yield "TP9", "no second ask", dict(js=_mut(js, "    if (!s) return r;\n", "    return r;\n"))
    yield "TP9", "every failure asked twice", dict(js=_mut(js, "const s = r && r.status === 503 && r.headers && r.headers.get ? Number(r.headers.get(\"Retry-After\")) : 0;", "const s = r && !r.ok ? 5 : 0;"))
    yield "TP9", "the figures asked without the helper", dict(js=_mut(js, "    api(`/api/carte/chiffres?", "    fetch(`/api/carte/chiffres?"))
    yield "TP3", "no queue", dict(py={"garde": _mut(garde, "            if self.waiting >= self.queue:", "            if False:")})
    yield "TP3", "a shared build holds its waiters", dict(py={"garde": _mut(garde, "                done = flight.done.wait(self.wait)", "                done = flight.done.wait(self.wait + 30)")})
    yield "TP3", "waiters never leave the queue", dict(py={"garde": _mut(garde, "    def _unqueue(self) -> None:\n        with self._lock:\n            self.waiting -= 1", "    def _unqueue(self) -> None:\n        with self._lock:\n            self.waiting -= 0")})
    yield "TP3", "the figures unbounded", dict(py={"api": _mut(api, "        got = CHIFFRES_GARDE.run(calcule)", "        got = calcule()")})
    yield "TP3", "the figures on the zones' turns", dict(py={"api": _mut(api, "        got = CHIFFRES_GARDE.run(calcule)", "        got = ZONES_MEMO.run(calcule)")})
    yield "TP3", "junk codes take a turn", dict(py={"api": _mut(api, "        cods = CA.chiffres_codes(codes.split(\",\"))        # refused before any turn is taken\n", "        cods = codes.split(\",\")\n")})
    yield "TP3", "a queue as long as the thread pool", dict(py={"api": _mut(api, "ZONES_QUEUE = 8 ", "ZONES_QUEUE = 40 ")})
    yield "TP9", "the early reading asked again by a busy server", dict(js=_mut(js, "else if (rienCoche) fetch(", "else if (rienCoche) api("))
    yield "TP9", "the zones asked without the helper", dict(js=_mut(js, "() => api(`/api/carte/zones?", "() => fetch(`/api/carte/zones?"))
    yield "TP9", "a second retry on top of the first (Codex, PR 300)", dict(js=_mut(js, "async function api(path) {\n  const r = await apiFetch(path);", "async function api(path) {\n  let r = await apiFetch(path);\n  if (!r.ok && r.status > 502) r = await apiFetch(path);"))
    yield "TP9", "a second ask after a minute", dict(js=_mut(js, "setTimeout(ok, s * 1000 +", "setTimeout(ok, s * 12000 +"))


@check("TP11 mutation test: every seeded bug is caught by the check it targets")
def tp11(c: Ctx):
    by = {fn.check_name.split()[0]: fn for fn in CHECKS}
    missed, n = [], 0
    for target, name, kw in mutants(c):
        n += 1
        m = Ctx(c.db, c.real, **kw)
        try:
            ok, _ = by[target](m)
        except Exception:  # noqa: BLE001  a crash of the seeded bug is a caught bug
            ok = False
        if ok:
            missed.append(f"{target} {name}")
    return not missed, f"{n - len(missed)}/{n} mutants caught" + (f"; missed {missed}" if missed else "")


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
