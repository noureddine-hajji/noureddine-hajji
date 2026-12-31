"""Red team of the formation route's own limit (30 December 2026): with many pages opened at once, a few formations are read at a
time, the others wait their turn, and the rest of the site keeps answering.

    python scripts/redteam_limite_fiche.py [--db PATH] [--real] [--checks LF1,LF2]

  LF1 the same answers: for formations of several campaigns, a formation only the newest map has, unknown codes and refused addresses, the
      status, the type, the cache policy and the bytes equal those of a plain route written here as it was (--real: 200 formations)
  LF2 the bound: never more than FORMATION_PARALLEL readings at once; a request the queue cannot take is refused at once, one whose turn
      does not come is refused after the wait: 503, Retry-After, never cached, the site's own sentence; never a 500; then all is served again;
      each request gets the formation it asked, also when the codes look alike; every turn and every waiting place is given back
  LF3 one reading for the requests of one formation and campaign asked together, two for two campaigns; an error reaches each of them as
      itself (404; DuckDB's memory limit: 503) and is not remembered; a reading of the warehouse before is not shared after a change
  LF4 the rest of the site: with every place of the route taken, another route still answers at once; the JSON of a formation is written
      in the route's own threads, never in the server's one loop
  LF5 the page: the wait plus the reading stay under the time the page waits, the pause asked is one the page takes, it asks through its one
      helper, and its two pages that read this route do not ask it any other way
  LF6 nothing personal, nothing kept: an average or a profile in the address is refused before any reading; no byte stays after an answer; a
      refusal writes nothing in the log and is counted under the route's template, without the formation
  LF7 garde.Fils alone: its own threads, no more than its places and the few beside them, the request's context, errors passed on
  LF8 docs and wiring
  LF9 mutation test: every seeded bug is caught by the check it targets
"""
from __future__ import annotations

import argparse
import asyncio
import contextvars
import json
import logging
import re
import sys
import threading
import time
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import memoire  # noqa: E402  (CLAUDE.md, the rule files, the journal)
import redteam_tenir as RT  # noqa: E402  (its Ctx builds the server on a changed source, in memory)

CHECKS = []
URL = "/api/formation/"


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


def codes(db: Path, n: int) -> tuple[list, list]:
    """(formations with a campaign they have, drawn evenly over the campaigns; codes only the newest map knows)."""
    import duckdb
    con = duckdb.connect(str(db), read_only=True)
    try:
        vus = con.execute("""SELECT cod_aff_form, session FROM (SELECT *, row_number() OVER (PARTITION BY session ORDER BY hash(cod_aff_form || 'lf')) r
                             FROM core.formation_year) ORDER BY r, session LIMIT ?""", [n]).fetchall()
        news = con.execute("""SELECT DISTINCT cod_aff_form FROM core.cartographie WHERE cod_aff_form NOT IN (SELECT cod_aff_form FROM core.formation_year)
                              ORDER BY hash(cod_aff_form) LIMIT 3""").fetchall()
    finally:
        con.close()
    return vus, [c for (c,) in news]


def ensemble(app, *lots):
    """The requests of each lot sent together, in ONE event loop as on the server; the next lot leaves `s` seconds later:
    lots = (s, [paths]). -> [[(status, headers, body, seconds since the lot was due)] per lot]: a server that cannot even take a
    request in is late too."""
    import httpx

    async def tout():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app, raise_app_exceptions=False), base_url="http://t", timeout=60) as cl:
            debut = time.monotonic()

            async def un(p, s):
                r = await cl.get(p)
                return r.status_code, r.headers, r.content, time.monotonic() - debut - s

            async def lot(s, paths):
                await asyncio.sleep(s)
                return await asyncio.gather(*(un(p, s) for p in paths))
            return await asyncio.gather(*(lot(s, p) for s, p in lots))
    return asyncio.run(tout())


class Lent:
    """A reading that lasts until `ouvre` (or `duree`), and says what ran at once."""
    def __init__(self, duree: float = 5.0):
        self.duree, self.ouvre, self.verrou = duree, threading.Event(), threading.Lock()
        self.vus, self.en_cours, self.pointe = [], 0, 0

    def __call__(self, cod, session=None):
        with self.verrou:
            self.vus.append((cod, session))
            self.en_cours += 1
            self.pointe = max(self.pointe, self.en_cours)
        self.ouvre.wait(self.duree)
        with self.verrou:
            self.en_cours -= 1
        return {"cod": cod, "session": session}


class Pose:
    """The route on a slow reading and, when asked, on a guard with a shorter wait; everything put back after."""
    def __init__(self, api, lent, attente=None, file=None):
        self.api, self.lent = api, lent
        g = api.FORMATION_GARDE
        self.garde = api.GD.Memo(g.max_bytes, g.parallel, g.wait if attente is None else attente, g.queue if file is None else file)

    def __enter__(self):
        self.avant = self.api.formation, self.api.FORMATION_GARDE
        self.api.formation, self.api.FORMATION_GARDE = self.lent, self.garde
        return self.garde

    def __exit__(self, *_):
        self.api.formation, self.api.FORMATION_GARDE = self.avant


@contextmanager
def json_ecrit():
    """The names of the threads that write JSON meanwhile (json.dumps, whoever calls it: the route, FastAPI, Starlette)."""
    fils, vrai = [], json.JSONEncoder.encode

    def encode(self, o):
        fils.append(threading.current_thread().name)
        return vrai(self, o)
    json.JSONEncoder.encode = encode
    try:
        yield fils
    finally:
        json.JSONEncoder.encode = vrai


def refus(api, r) -> bool:
    return (r[0] == 503 and r[1].get("retry-after") == "5" and r[1].get("cache-control") == "no-store" and json.loads(r[2]) == {"detail": api.OCCUPE})


@check("LF1 the same answers as the plain route: status, type, cache policy and bytes")
def lf1(c):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    vus, news = codes(c.db, 200 if c.real else 6 if c.py else 16)
    bad = []
    with RT.client(c) as (cl, api):
        temoin = FastAPI()                            # the route as it was: FastAPI writes the answer itself

        def formation(cod, session=None):
            return api.formation(cod, session)
        formation.__annotations__ = {"cod": str, "session": api.Campagne}
        temoin.get("/api/formation/{cod}")(formation)
        t = TestClient(temoin, raise_server_exceptions=False)
        essais = [f"{URL}{k}" for k, _ in vus] + [f"{URL}{k}?session={s}" for k, s in vus] + [URL + k for k in news]
        essais += [URL + k for k in ("999999999", "abc", "0", "1'%20OR%201=1", "%C3%A9")] + [f"{URL}{vus[0][0]}?session={s}" for s in ("1999", "2100", "x", "")]
        n200 = 0
        for u in essais:
            a, b = t.get(u), cl.get(u)
            n200 += b.status_code == 200
            if (a.status_code, a.content, a.headers.get("content-type")) != (b.status_code, b.content, b.headers.get("content-type")):
                bad.append((u, a.status_code, b.status_code, len(a.content), len(b.content)))
            if b.headers.get("cache-control") != (api.CACHE.PUBLIC if b.status_code == 200 else "no-store"):
                bad.append((u, "cache", b.headers.get("cache-control")))
        if n200 < 2 * len(vus) - 2 or len({s for _, s in vus}) < 2:
            bad.append(("too little compared", n200, len(vus)))
    return not bad, f"{len(essais)} addresses, {n200} pages of formation; problems {bad[:3]}"


@check("LF2 the bound: at most FORMATION_PARALLEL readings at once, a clean refusal when full or too late, never a 500")
def lf2(c):
    bad = []
    with RT.client(c) as (_, api):
        p = api.FORMATION_PARALLEL
        if not (2 <= p <= 4 and api.FORMATION_GARDE.parallel == p and api.FORMATION_GARDE.queue == api.FORMATION_QUEUE
                and api.FORMATION_GARDE.wait == api.FORMATION_WAIT):
            bad.append(("measured: two to four at once", p, api.FORMATION_GARDE.parallel))
        # forty opened together all have their page (measured: no refusal, 30 December 2026)
        lent = Lent(0.05)
        with Pose(api, lent) as g:
            # real codes look alike: twenty share their first three digits, and each has a twin that ends the same way
            demandes = [f"{d}41{i}" for d in (1, 3) for i in range(10, 30)]
            r, = ensemble(api.app, (0, [URL + k for k in demandes]))
            if [x[0] for x in r] != [200] * 40 or lent.pointe > p or len(lent.vus) != 40:
                bad.append(("forty together", {x[0] for x in r}, lent.pointe, len(lent.vus)))
            rendus = [json.loads(x[2]).get("cod") for x in r]
            if rendus != demandes:
                bad.append(("the page of another formation", [(a, b) for a, b in zip(demandes, rendus) if a != b][:3]))
            if g.stats()["calculs"] != 40:
                bad.append(("read outside the guard", g.stats()))
            if g.waiting or g.running:
                bad.append(("a place never given back", g.waiting, g.running))
        # full: the turns taken, two waiting, one more is refused at once; the others are served when the readings end
        lent = Lent(2.5)
        with Pose(api, lent, file=2):
            a, b = ensemble(api.app, (0, [f"{URL}{i}" for i in range(p + 2)]), (0.3, [f"{URL}99{i}" for i in range(6)]))
            if [x[0] for x in a] != [200] * (p + 2) or lent.pointe != p:
                bad.append(("those who came first", [x[0] for x in a], lent.pointe))
            if not all(refus(api, x) for x in b) or max(x[3] for x in b) > 1.5:
                bad.append(("full", [x[0] for x in b], round(max(x[3] for x in b), 2)))
        # the turn does not come: refused after the wait, then served
        lent = Lent(2.0)
        with Pose(api, lent, attente=0.2):
            a, b = ensemble(api.app, (0, [f"{URL}{i}" for i in range(p)]), (0.3, [URL + "99"]))
            if [x[0] for x in a] != [200] * p or not refus(api, b[0]) or not 0.15 < b[0][3] < 1.4:
                bad.append(("too late", [x[0] for x in a], b[0][0], round(b[0][3], 2)))
            (r,), = ensemble(api.app, (0, [URL + "99"]))
            if r[0] != 200 or json.loads(r[2]) != {"cod": "99", "session": None}:
                bad.append(("not served after a refusal", r[0]))
    return not bad, f"{p} at once, {api.FORMATION_QUEUE} waiting, {api.FORMATION_WAIT} s at most; problems {bad[:3]}"


@check("LF3 one reading for the same formation asked together; an error reaches each as itself and is not remembered")
def lf3(c):
    from fastapi import HTTPException
    bad = []
    with RT.client(c) as (_, api):
        lent = Lent(1.0)
        with Pose(api, lent) as g:
            r, = ensemble(api.app, (0, [URL + "7"] * 8 + [URL + "7?session=2024"] * 2))
            if sorted(lent.vus, key=str) != [("7", 2024), ("7", None)] or {x[0] for x in r} != {200} or len({x[2] for x in r}) != 2 \
                    or [json.loads(x[2])["session"] for x in r] != [None] * 8 + [2024] * 2:
                bad.append(("shared", lent.vus, {x[0] for x in r}))
            lent.ouvre.set()
            ensemble(api.app, (0, [URL + "7"]))
            if len(lent.vus) != 3 or g.stats()["gardes"] or g.stats()["octets"]:
                bad.append(("kept", len(lent.vus), g.stats()))
        # the warehouse changes while a formation is read: who asks after the change gets a reading of the new one
        lent = Lent(1.0)
        with Pose(api, lent):
            epoque = api._DUCK["epoch"]
            change = threading.Timer(0.3, api._DUCK.__setitem__, ("epoch", epoque + 1))
            change.start()
            ensemble(api.app, (0, [URL + "7"]), (0.6, [URL + "7"]))
            change.join()
            if len(lent.vus) != 2:
                bad.append(("shared across two warehouses", len(lent.vus)))
        for nom, erreur, juste in (("404", lambda: HTTPException(404, "formation 7 introuvable"), lambda x: x[0] == 404 and json.loads(x[2]) == {"detail": "formation 7 introuvable"}),
                                   ("memory", lambda: api.duckdb.OutOfMemoryException("full"), lambda x: refus(api, x))):
            lent = Lent(0.8)

            def casse(cod, session=None, lent=lent, erreur=erreur):
                lent(cod, session)
                raise erreur()
            with Pose(api, casse):
                logging.disable(logging.CRITICAL)     # the memory limit is written in the server's log, on purpose
                try:
                    r, = ensemble(api.app, (0, [URL + "7"] * 4))
                finally:
                    logging.disable(logging.NOTSET)
                if len(lent.vus) != 1 or not all(juste(x) for x in r):
                    bad.append((nom, len(lent.vus), [x[0] for x in r]))
                api.formation = Lent(0)
                (r,), = ensemble(api.app, (0, [URL + "7"]))
                if r[0] != 200:
                    bad.append((nom, "remembered", r[0]))
    return not bad, f"8 + 2 requests, 2 readings; problems {bad[:3]}"


@check("LF4 with every place of the route taken, the rest of the site still answers at once")
def lf4(c):
    with RT.client(c) as (cl, api):
        cl.get("/readyz")
        lent = Lent(9)
        threading.Timer(3.5, lent.ouvre.set).start()
        n = api.FORMATION_PARALLEL + api.FORMATION_QUEUE + 10
        with Pose(api, lent):
            (_fiches, autres) = ensemble(api.app, (0, [f"{URL}{i}" for i in range(n)]), (0.4, ["/readyz"] * 3))
        longs = [round(x[3], 2) for x in autres]
        ok = [x[0] for x in autres] == [200] * 3 and max(longs) < 2
        with Pose(api, Lent(0)), json_ecrit() as fils:
            r, = ensemble(api.app, (0, [f"{URL}{i}" for i in range(6)]))
        ailleurs = sorted({x for x in fils if not x.startswith("fiche")})
        ok = ok and [x[0] for x in r] == [200] * 6 and len(fils) == 6 and not ailleurs
    return ok, f"{n} formations asked, /readyz answers in {longs} s; JSON written {len(fils)} times for 6 formations, elsewhere {ailleurs}"


@check("LF5 the page waits longer than the route: the wait and the reading under its limit, its one second ask")
def lf5(c):
    bad = []
    js = c.js
    dit = lambda n: float(re.search(rf"\b{n} = (\d+)", js).group(1))  # noqa: E731
    with RT.client(c) as (_, api):
        # a reading takes 0.3 s alone, and with FORMATION_PARALLEL at once on ONE processor about 1 s: three times that as a margin
        if api.FORMATION_WAIT + 3.0 >= dit("API_WAIT_MS") / 1000 or api.FORMATION_WAIT < 5:
            bad.append(("the page gives up first", api.FORMATION_WAIT, dit("API_WAIT_MS")))
        if not 0 < int(api._occupe().headers["retry-after"]) <= dit("API_RETRY_MAX_S"):
            bad.append("a pause the page does not take")
        if URL + "{cod}" in api.PRIVE_ROUTES:
            bad.append("asked with POST: the CDN would keep nothing")
    appels = re.findall(r"([\w.]*)\(`/api/formation/", js)
    if len(appels) != 3 or set(appels) != {"api"}:
        bad.append(("asked another way", appels))
    return not bad, f"wait {api.FORMATION_WAIT} s of the page's {dit('API_WAIT_MS') / 1000:.0f}; {len(appels)} asks, all through api(); problems {bad[:3]}"


@check("LF6 nothing personal and nothing kept: a profile refused before any reading, no byte left, no formation named in a refusal")
def lf6(c):
    from suptracker import analytics as A
    bad = []
    with RT.client(c) as (_, api):
        lent, lus, comptes = Lent(0), [], []

        class Oreille(logging.Handler):
            def emit(self, x):
                lus.append(x.getMessage())
        o, log, vrai = Oreille(), logging.getLogger("suptracker"), A.record_server_error
        log.addHandler(o)
        A.record_server_error = lambda occupe=False, sig=None: comptes.append((occupe, sig))
        try:
            with Pose(api, lent) as g:
                r, = ensemble(api.app, (0, [f"{URL}4242?{q}" for q in ("moyenne=14.5", "serie=bg&mention=b", "session=2024&moyenne=12", "session=2024&session=2023")]))
                if [x[0] for x in r] != [422] * 4 or lent.vus or any("no-store" not in x[1].get("cache-control", "") for x in r):
                    bad.append(("a profile is read", [x[0] for x in r], lent.vus))
                ensemble(api.app, (0, [f"{URL}{i}" for i in range(12)]))
                if g.stats()["gardes"] or g.stats()["octets"] or api.FORMATION_GARDE.max_bytes > 1:
                    bad.append(("bytes kept", g.stats(), g.max_bytes))
            lent = Lent(1.5)
            with Pose(api, lent, file=0):
                p = api.FORMATION_PARALLEL
                _, r = ensemble(api.app, (0, [f"{URL}{i}" for i in range(p)]), (0.3, [URL + "4242"]))
                if not refus(api, r[0]) or lus or len(comptes) != 1 or comptes[0][0] is not True or "4242" in str(comptes) or "{cod}" not in str(comptes):
                    bad.append(("a refusal", r[0][0], lus[:2], comptes))
        finally:
            log.removeHandler(o)
            A.record_server_error = vrai
    return not bad, f"4 addresses refused, refusal counted as {comptes}; problems {bad[:3]}"


@check("LF7 garde.Fils alone: threads of its own, a bounded number, the request's context, errors passed on")
def lf7(c):
    G = c.module("garde")
    bad, var = [], contextvars.ContextVar("lf", default=None)
    f = G.Fils("essai", 6)
    noms, pointe, n, v = set(), [0], [0], threading.Lock()

    def travail():
        with v:
            n[0] += 1
            pointe[0] = max(pointe[0], n[0])
            noms.add(threading.current_thread().name)
        time.sleep(0.05)
        with v:
            n[0] -= 1
        return var.get()

    async def tout():
        async def un(i):
            var.set(i)
            return await f.appeler(travail)
        r = await asyncio.gather(*(asyncio.create_task(un(i)) for i in range(40)))
        try:
            await f.appeler(lambda: 1 / 0)
            return r, "no error"
        except ZeroDivisionError:
            return r, None
    for _ in range(2):                                # a second event loop finds the same threads (the tests open one per request)
        r, e = asyncio.run(tout())
        if r != list(range(40)) or e:
            bad.append(("context or error", r[:5], e))
    if pointe[0] > 6 + G.Fils.EN_PLUS or not 1 <= G.Fils.EN_PLUS <= 8 or any(not x.startswith("essai") for x in noms):
        bad.append(("threads", pointe[0], sorted(noms)[:3]))
    f._threads.shutdown()
    with RT.client(c) as (_, api):
        if api.FORMATION_FILS.places != api.FORMATION_PARALLEL + api.FORMATION_QUEUE:
            bad.append(("a place for each one the guard lets in", api.FORMATION_FILS.places))
    return not bad, f"{pointe[0]} threads for 40 requests; problems {bad[:3]}"


@check("LF8 docs and wiring")
def lf8(c):
    bad = [] if (ROOT / "tests" / "test_limite_fiche.py").exists() else ["tests/test_limite_fiche.py"]
    if "tests/test_limite_fiche.py" not in json.loads((ROOT / "tests" / "durations.json").read_text()):
        bad.append("durations.json")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    if "## The formation page's own limit (30 December 2026)" not in readme or "redteam_limite_fiche.py" not in readme:
        bad.append("README section")
    if "FORMATION_GARDE" not in memoire.texte():
        bad.append("the rule file")
    return not bad, f"problems {bad}"


def mutants(c):
    api, garde, js = c.src("api"), c.src("garde"), c.js
    m = lambda s, a, b: {"py": {"api": RT._mut(api, a, b)}} if s == "api" else {"py": {"garde": RT._mut(garde, a, b)}} if s == "garde" else {"js": RT._mut(js, a, b)}  # noqa: E731
    lu = 'FORMATION_GARDE.get(_DUCK["epoch"], (cod, session), lambda: _direct(formation(cod, session)).body)'
    yield "LF1", "ASCII escapes", m("api", lu, 'FORMATION_GARDE.get(_DUCK["epoch"], (cod, session), lambda: json.dumps(formation(cod, session), separators=(",", ":"), default=str).encode())')
    yield "LF1", "the campaign asked is forgotten", m("api", lu, lu.replace("formation(cod, session)", "formation(cod)"))
    yield "LF1", "another type of answer", m("api", 'await FORMATION_FILS.appeler(lire), media_type="application/json"', 'await FORMATION_FILS.appeler(lire), media_type="text/plain"')
    yield "LF1", "never kept by the CDN", m("api", 'return Response(await FORMATION_FILS.appeler(lire), media_type="application/json")', 'return Response(await FORMATION_FILS.appeler(lire), media_type="application/json", status_code=203)')
    yield "LF2", "no bound", m("api", lu, "_direct(formation(cod, session)).body")
    yield "LF2", "thirty at once", m("api", "FORMATION_QUEUE = 3, 10.0, 40", "FORMATION_QUEUE = 30, 10.0, 40")
    yield "LF2", "one at a time", m("api", "FORMATION_QUEUE = 3, 10.0, 40", "FORMATION_QUEUE = 1, 10.0, 40")
    yield "LF2", "a short queue: twenty pages in forty refused", m("api", "FORMATION_QUEUE = 3, 10.0, 40", "FORMATION_QUEUE = 3, 10.0, 8")
    fin = "    except GD.Occupe:                                     # no turn in time: ask again (DuckDB's own limit: api_serveur, the same answer)\n        return _occupe()\n"
    yield "LF2", "a refusal answers 500", m("api", fin, "    except KeyError:\n        return _occupe()\n")
    yield "LF2", "a refusal without a pause to take", m("api", fin, fin.replace("return _occupe()", "raise HTTPException(503, OCCUPE)"))
    yield "LF2", "a queue without an end", m("garde", "            if self.waiting >= self.queue:", "            if False:")
    yield "LF2", "too few threads: a full site is not said at once", m("garde", "ThreadPoolExecutor(places + self.EN_PLUS,", "ThreadPoolExecutor(5,")
    yield "LF2", "a turn never given back", m("garde", "            self._turn.release()", "            pass")
    yield "LF2", "two formations with the same first digits taken for one", m("api", lu, lu.replace("(cod, session), lambda", "(cod[:4], session), lambda"))
    yield "LF2", "two formations with the same last digits taken for one", m("api", lu, lu.replace("(cod, session), lambda", "(cod[-4:], session), lambda"))
    yield "LF2", "a waiting place never given back", m("garde", "            self.waiting -= 1", "            pass")
    yield "LF3", "one reading for two warehouses", m("api", lu, lu.replace('_DUCK["epoch"]', "0"))
    yield "LF3", "one reading each", m("api", lu, "FORMATION_GARDE.run(lambda: _direct(formation(cod, session)).body)")
    yield "LF3", "one campaign answered for another", m("api", lu, lu.replace("(cod, session), lambda", "cod, lambda"))
    yield "LF3", "kept without the owner's word", m("api", "FORMATION_GARDE = GD.Memo(1, ", "FORMATION_GARDE = GD.Memo(8_000_000, ")
    yield "LF3", "an error read as a full site", m("api", "    except GD.Occupe:                                     # no turn in time", "    except Exception:                                     # no turn in time")
    yield "LF4", "waiting in the site's own threads", m("api", "async def formation_route(", "def formation_route(") | {"py": {"api": RT._mut(
        RT._mut(api, "async def formation_route(", "def formation_route("), "await FORMATION_FILS.appeler(lire)", "lire()")}}
    yield "LF4", "waiting in the server's one loop", m("api", "await FORMATION_FILS.appeler(lire)", "lire()")
    yield "LF4", "the JSON written again in the server's one loop", m("api", 'Response(await FORMATION_FILS.appeler(lire),', 'Response(_json_bytes(json.loads(await FORMATION_FILS.appeler(lire))),')
    yield "LF5", "a wait longer than the page's", m("api", "FORMATION_QUEUE = 3, 10.0, 40", "FORMATION_QUEUE = 3, 14.0, 40")
    yield "LF5", "the page gives up sooner", m("js", "const API_WAIT_MS = 15000", "const API_WAIT_MS = 9000")
    yield "LF5", "the page takes no pause", m("js", "const API_RETRY_MAX_S = 10", "const API_RETRY_MAX_S = 3")
    yield "LF5", "the page asks without its helper", m("js", "d = await api(`/api/formation/", "d = await fetch(`/api/formation/")
    yield "LF6", "a profile accepted in the address", m("api", "    if set(noms) - connus or len(noms) != len(set(noms)):", "    if len(noms) != len(set(noms)):")
    yield "LF6", "the formation written in the log", m("api", fin, fin.replace("return _occupe()", 'logging.getLogger("suptracker").warning("full: %s", cod)\n        return _occupe()'))
    yield "LF7", "threads without a bound", m("garde", "ThreadPoolExecutor(places + self.EN_PLUS,", "ThreadPoolExecutor(places * 9,")
    yield "LF7", "the request's context lost", m("garde", "copy_context().run, travail)", "travail)")
    yield "LF7", "more waiting than places", m("api", 'GD.Fils("fiche", FORMATION_PARALLEL + FORMATION_QUEUE)', 'GD.Fils("fiche", FORMATION_PARALLEL)')


@check("LF9 mutation test: every seeded bug is caught by the check it targets")
def lf9(c):
    par = {fn.check_name.split()[0]: fn for fn in CHECKS}
    rates, n = [], 0
    journal = logging.getLogger("asyncio"), logging.getLogger("suptracker")      # the errors the seeded bugs provoke: read here, not printed
    avant = [(x.propagate, list(x.handlers)) for x in journal]
    for x in journal:
        x.propagate, x.handlers = False, [logging.NullHandler()]
    try:
        for cible, nom, kw in mutants(c):
            n += 1
            try:
                ok, _ = par[cible](RT.Ctx(c.db, False, **kw))
            except Exception:  # noqa: BLE001 - a seeded bug that breaks the check is a caught bug
                ok = False
            if ok:
                rates.append(f"{cible} {nom}")
    finally:
        for x, (p, h) in zip(journal, avant):
            x.propagate, x.handlers = p, h
    return not rates, f"{n - len(rates)}/{n} caught" + (f"; missed {rates}" if rates else "")


def run(db: Path | None = None, real: bool = False, checks: set | None = None) -> list[dict]:
    c, out = RT.Ctx(db or ROOT / "data" / "suptracker.duckdb", real), []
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
        print("PASS" if r["ok"] else "FAIL", r["check"], "-", r["detail"], f"({r['s']} s)")
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    sys.exit(main())
