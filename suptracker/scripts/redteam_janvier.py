"""Red team of audit 10, PR 13 « Tenir en janvier »: a service beside the site never slows it, the heavy requests are bounded, and a
failure is said.

    python scripts/redteam_janvier.py [--db PATH] [--real] [--checks JA1,JA2]

  JA1 the statistics store that accepts and never answers: at most COMPTE_MAX counts on their way at once (one more dropped at once),
      none sent for COUPE_S seconds after COUPE_APRES failures in a row, then ONE tries again; a success closes the circuit. A real
      server that hangs: 60 counts at once cost under two store timeouts, and the app's /readyz stays fast meanwhile
  JA2 the dashboard and the monitor are never told « paused »: they ask the store itself, and get its error
  JA3 the health route: a store that does not answer is said (`magasin`), one switched off by choice is not; the monitor is red on the
      first, green on the second; right after a deployment neither the store nor the visitors' errors count
  JA4 errors: `erreurs` says yes only from ERR_MIN errors AND more than ERR_FOIS times the week before per page seen; no count leaves
      the server; the site's own « très demandé » (503 with Retry-After) is counted apart from real failures
  JA5 « Compléter ma liste » and « Où je me situe »: bounded together, 503 + Retry-After when every turn is taken, never kept (no
      student's list or average in memory), a wrong request still 422; the zones and the cards keep their own turns
  JA6 the cards' figures kept per formation: the direct computation's answer, for each bac, in another order, half known, unknown
      codes included; a second list sharing formations computes the missing ones only; another profile or warehouse never shares
  JA7 the load test asks what the search page asks (zones and figures), and the runbook names what can stop the site (402, the switch
      SUPTRACKER_ANALYTICS, the pause of the deployments after a rollback) with no sentence left on the free plan
  JA10 « Mes vœux » and « Plan B » under one bound of their own; DuckDB's memory limit = 503 to try again on every route, never 500
  JA11 no read of the database hides a full memory behind « an older warehouse »: every handler of the serving code lets it through, so
      a page with parts missing is never answered 200 and kept a day by the CDN
  JA12 a new server failure is named in the monitor's issue: type, function and route template only, about a week, no count
  JA9 one read for all the cards: 40 cards ask the base hardly more often than 5; the similar formations' pair read for many says what the
      one-formation block says; a formation read alone or among others gives the same report, series and group
  JA8 wiring (test file, CI duration, README) and mutation test: every seeded bug is caught by the check it targets
"""
from __future__ import annotations

import argparse
import ast
import importlib
import json
import os
import re
import socket
import sys
import tempfile
import threading
import time
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import apitext  # noqa: E402  (sprint 8.3: the server, whole)
CHECKS = []
PKG = ROOT / "suptracker"
PAQUET = ("analytics", "api", "carte", "rapports", "doublettes", "semblables")


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    """`py`: sources a mutant changes ("analytics", "api", "monitor", "charge", "incident"), loaded in memory only."""

    def __init__(self, db: Path, real: bool = False, py: dict | None = None):
        self.db, self.real, self.py = db, real, py or {}

    def src(self, nom: str) -> str:
        p = {**{x: PKG / f"{x}.py" for x in PAQUET}, "incident": ROOT / "docs" / "incident.md"}.get(nom, ROOT / "scripts" / f"{nom}.py")
        return self.py.get(nom) or apitext.chemin(p).read_text(encoding="utf-8")

    def mod(self, nom: str):
        """The module, or a private copy of it when a mutant changes its source."""
        pkg = nom in PAQUET
        full = f"suptracker.{nom}" if pkg else nom
        if nom not in self.py:
            return importlib.import_module(full)
        m = types.ModuleType(full + "_mutant")
        m.__file__, m.__package__ = str((PKG if pkg else ROOT / "scripts") / f"{nom}.py"), "suptracker" if pkg else ""
        sys.modules[m.__name__] = m                       # dataclasses and postponed annotations look the module up
        exec(compile(self.py[nom], m.__file__, "exec"), m.__dict__)  # noqa: S102
        return m


class Muet:
    """A TCP server that accepts every connection and never answers."""

    def __enter__(self):
        self.s = socket.socket()
        self.s.bind(("127.0.0.1", 0))
        self.s.listen(200)
        self.garde, self.n = [], 0
        threading.Thread(target=self._accepte, daemon=True).start()
        return self

    def _accepte(self):
        while True:
            try:
                self.garde.append(self.s.accept()[0])
                self.n += 1
            except OSError:
                return

    @property
    def url(self):
        return f"http://127.0.0.1:{self.s.getsockname()[1]}"

    def __exit__(self, *a):
        self.s.close()
        for x in self.garde:
            x.close()


@check("JA1 a statistics store that hangs: few counts at once, then none for a minute, then one trial; the pages stay fast")
def ja1(c: Ctx):
    A = c.mod("analytics")
    bad = []
    if not (2 <= A.COMPTE_MAX <= 12 and 1 <= A.COUPE_APRES <= 5 and 30 <= A.COUPE_S <= 300):
        bad.append(("constants", A.COMPTE_MAX, A.COUPE_APRES, A.COUPE_S))
    s = A.UpstashStore("http://127.0.0.1:9", "t")
    horloge, appels, mode, autres = [1000.0], [], ["echec"], []
    vrai, A.time = A.time, types.SimpleNamespace(monotonic=lambda: horloge[0])

    def _call(path, body):
        appels.append(horloge[0])
        if mode[0] == "essai":                             # others arrive while the trial is still on its way
            mode[0] = "echec"
            autres.extend(compte() for _ in range(3))
        if mode[0] == "echec":
            raise TimeoutError("hang")
        return [{"result": 1}, {"result": 1}]
    s._call = _call

    def compte():
        try:
            s.bump("k", "f")
            return "ok"
        except A.Coupe:
            return "coupe"
        except TimeoutError:
            return "echec"
    try:
        got = [compte() for _ in range(A.COUPE_APRES + 20)]
        if got != ["echec"] * A.COUPE_APRES + ["coupe"] * 20 or len(appels) != A.COUPE_APRES:
            bad.append(("the circuit does not open", got[:6], len(appels)))
        horloge[0] += A.COUPE_S - 1
        if compte() != "coupe":
            bad.append("asked again before the pause ends")
        horloge[0] += 2
        mode[0] = "essai"
        if (a := [compte() for _ in range(3)]) != ["echec", "coupe", "coupe"]:
            bad.append(("after the pause: one trial, no more", a))
        if autres != ["coupe"] * 3:
            bad.append(("others sent during the trial", autres))
        horloge[0] += A.COUPE_S + 1
        mode[0] = "ok"
        if (a := [compte() for _ in range(3)]) != ["ok"] * 3:
            bad.append(("a success does not close the circuit", a))
        mode[0] = "echec"
        if compte() != "echec" or compte() != "echec":
            bad.append("one failure after a success already pauses")
    finally:
        A.time = vrai
    # a real server that hangs
    with Muet() as m:
        s = A.UpstashStore(m.url, "t", timeout=1.0)
        out, t0 = [], time.perf_counter()

        def un():
            t = time.perf_counter()
            try:
                s.bump("k", "f")
            except Exception as e:  # noqa: BLE001
                out.append((type(e).__name__, time.perf_counter() - t))
        ths = [threading.Thread(target=un) for _ in range(60)]
        [t.start() for t in ths]
        [t.join(20) for t in ths]
        dt = time.perf_counter() - t0
        lents = [x for x in out if x[1] > 0.5]
        if len(out) != 60 or len(lents) > A.COMPTE_MAX or dt > 2.0:
            bad.append(("60 counts on a store that hangs", len(out), f"{len(lents)} waited", f"{dt:.1f}s"))
        if "analytics" not in c.py and "api" not in c.py:
            bad += _readyz(A, m)
    return not bad, f"circuit, trial and a real hanging store; problems {bad[:3]}"


def _readyz(A, m) -> list:
    """The app itself, 40 beacons then /readyz while the store hangs: the page's answer does not wait for the counting."""
    from starlette.testclient import TestClient

    from suptracker import api
    A.reset_store(A.UpstashStore(m.url, "t"))
    env = os.environ.pop("SUPTRACKER_ANALYTICS", None)
    try:
        cl = TestClient(api.app)
        corps = json.dumps({"t": "pv", "route": "carte"})
        ths = [threading.Thread(target=lambda: cl.post("/api/e", content=corps, headers={"user-agent": "Mozilla/5.0 (Linux; Android 14)"})) for _ in range(40)]
        [t.start() for t in ths]
        t0 = time.perf_counter()
        r = cl.get("/readyz")
        dt = time.perf_counter() - t0
        [t.join(20) for t in ths]
        return [] if r.status_code == 200 and dt < 1.0 else [("/readyz while the store hangs", r.status_code, round(dt, 2))]
    finally:
        A.reset_store(None)
        if env is not None:
            os.environ["SUPTRACKER_ANALYTICS"] = env


@check("JA2 the dashboard and the monitor ask the store itself: they get its error, never a silent pause")
def ja2(c: Ctx):
    A = c.mod("analytics")
    s = A.UpstashStore("http://127.0.0.1:9", "t")
    n = [0]

    def _call(path, body):
        n[0] += 1
        raise TimeoutError("hang")
    s._call = _call
    bad = []
    for _ in range(A.COUPE_APRES + 2):
        try:
            s.bump("k", "f")
        except Exception:  # noqa: BLE001
            pass
    avant = n[0]
    try:
        s.hgetall_many(["a"])
        bad.append("the dashboard's read answers with a store that hangs")
    except A.Coupe:
        bad.append("the dashboard's read is paused too")
    except TimeoutError:
        pass
    if n[0] != avant + 1:
        bad.append(("the dashboard's read did not reach the store", n[0] - avant))
    if A.record("pv", {"route": "carte"}, {"user-agent": "Mozilla/5.0"}) not in ("ok", "error", "limited", "off"):
        bad.append("record raises")
    return not bad, f"problems {bad}"


def _refus_du_magasin(A) -> list:
    """A store at its quota may answer 200 with one error per command: read as a refusal, never as « nothing measured »."""
    st, bad = A.UpstashStore("https://store.test", "t"), []

    class Rep:
        def __init__(self, x):
            self.x = json.dumps(x).encode()

        def read(self):
            return self.x

        def __enter__(self):
            return self

        def __exit__(self, *_a):
            return False
    vrai = A.urllib.request.urlopen
    try:
        for nom, x, refuse in (("each command refused", [{"error": "ERR max requests limit exceeded"}], True), ("the script refused", {"error": "ERR quota"}, True),
                               ("read", [{"result": ["pv", "3"]}], False), ("empty", [{"result": []}], False)):
            A.urllib.request.urlopen = lambda *_a, _x=x, **_k: Rep(_x)
            try:
                got = st.hgetall_many(["k"]) if isinstance(x, list) else st._call("", [])
                if refuse:
                    bad.append((nom, "read as healthy", got))
            except RuntimeError as e:
                if not refuse or "store refused" not in str(e):
                    bad.append((nom, str(e)))
    finally:
        A.urllib.request.urlopen = vrai
    return bad


def _sante(api, A, faux):
    from starlette.testclient import TestClient
    real = api.A.vitals_health
    api.A.vitals_health = faux
    try:
        return TestClient(api.app).get("/api/sante/vitesse")
    finally:
        api.A.vitals_health = real


@check("JA3 a store that does not answer is said by the health route and turns the monitor red; one switched off by choice does not")
def ja3(c: Ctx):
    api, M = c.mod("api"), c.mod("monitor")
    bad = []

    def tombe(*_a, **_k):
        raise TimeoutError("store down")
    r = _sante(api, None, tombe)
    if r.status_code != 200 or r.json() != {"mesure": False, "magasin": "injoignable"}:
        bad.append(("a store that is down", r.status_code, r.text[:80]))
    r = _sante(api, None, lambda *a, **k: {"mesure": False})
    if r.json() != {"mesure": False}:
        bad.append(("a store switched off", r.text[:80]))

    fois = []

    def une_fois(*_a, **_k):
        fois.append(1)
        if len(fois) == 1:
            raise TimeoutError("one slow answer")
        return {"mesure": True}
    if (r := _sante(api, None, une_fois)).json() != {"mesure": True}:
        bad.append(("one slow answer raises the alarm", r.text[:80]))
    bad += _refus_du_magasin(c.mod("analytics"))

    def lit(payload):
        bons = {"/api/sante/vitesse": (200, {}, json.dumps(payload).encode(), 0.05)}
        res = M.checks("https://x.test", 8.0, fetch=lambda _b, p, _t, body=None: bons.get(p, (200, {}, b"{}", 0.05)))
        return {n: ok for n, ok, _d in res if n in M.VECU}
    calme = {"mesure": True, "degrade": False, "appareils": {}, "erreurs": {"serveur": False, "js": False}}
    cas = [("down", {"mesure": False, "magasin": "injoignable"}, "statistics and contact store"),
           ("server errors", {**calme, "erreurs": {"serveur": True, "js": False}}, "errors met by visitors"),
           ("page errors", {**calme, "erreurs": {"serveur": False, "js": True}}, "errors met by visitors"),
           ("a new failure", {**calme, "nouvelles": ["KeyError in journey.stage2, /api/journey/stage2"]}, "new server error"),
           ("an unreadable list", {**calme, "nouvelles": "oui"}, "new server error")]
    for nom, p, rouge in cas:
        got = lit(p)
        if len(got) != 4 or got.get(rouge) is not False or sum(not v for v in got.values()) != 1:
            bad.append((nom, got))
    for nom, p in (("off", {"mesure": False}), ("calm", calme), ("an older server", {"mesure": True, "degrade": False, "appareils": {}}),
                   ("odd errors", {**calme, "erreurs": "oui"})):
        if not all(lit(p).values()):
            bad.append((nom, lit(p)))
    if "x[0] not in VECU" not in c.src("monitor"):
        bad.append("right after a deployment, the visitors' two days still count")
    return not bad, f"{len(cas)} red cases, 4 green; problems {bad[:3]}"


@check("JA4 errors: an alarm only from enough of them and clearly more often than the week before; yes or no only; « très demandé » apart")
def ja4(c: Ctx):
    A = c.mod("analytics")
    bad = []
    j = lambda s, js, pv: {"err:server": s, "err:js": js, "pv": pv}  # noqa: E731
    cas = [("quiet", [j(0, 0, 100)] * 2, [j(0, 0, 100)] * 7, (False, False)),
           ("few, on a small site", [j(9, 0, 10), j(10, 0, 10)], [j(0, 0, 10)] * 7, (False, False)),
           ("a real failure", [j(15, 0, 1000), j(15, 0, 1000)], [j(1, 0, 1000)] * 7, (True, False)),
           ("one phone broken", [j(0, 40, 1000), j(0, 0, 0)], [j(0, 5, 1000)] * 7, (False, True)),
           ("ten times the visitors, the same rate", [j(100, 100, 10000)] * 2, [j(10, 10, 1000)] * 7, (False, False)),
           ("twice the rate only", [j(20, 0, 1000)] * 2, [j(10, 0, 1000)] * 7, (False, False)),
           ("nothing the week before", [j(12, 12, 100)] * 2, [{}] * 7, (True, True)),
           ("nothing at all", [{}] * 2, [{}] * 7, (False, False))]
    for nom, n, pv, want in (("turned away often", 40, 1000, True), ("turned away by a handful", 19, 10, False), ("rarely", 40, 5000, False)):
        if A._erreurs([{"err:occupe": n, "pv": pv}, {}], [{}] * 7) != {"serveur": False, "js": False, "occupe": want}:
            bad.append((nom, "saturation"))
    calme = {"err:occupe": 48, "pv": 9000}
    for nom, rec, want in (("one crowded hour of a busy fortnight", [{"err:occupe": 30, "occ:18": 30, "pv": 9000}, {}], True), ("the same, yesterday", [{}, {"err:occupe": 30, "occ:09": 30, "pv": 9000}], True),
                           ("spread over the day", [{**calme, **{f"occ:{h:02}": 2 for h in range(24)}}, {}], False), ("the same hour of two days", [{"err:occupe": 29, "occ:18": 29, "pv": 9000}] * 2, False)):
        if A._erreurs(rec, [{}] * 7)["occupe"] is not want:
            bad.append((nom, "worst hour"))
    for nom, rec, ref, want in cas:
        g = A._erreurs(rec, ref)
        if (g.get("serveur"), g.get("js")) != want or any(type(v) is not bool for v in g.values()):
            bad.append((nom, g))
    vus = []

    class S:
        def bump(self, k, *f):
            vus.extend(f)
    A.reset_store(S())
    env = os.environ.pop("SUPTRACKER_ANALYTICS", None)
    try:
        A.record_server_error()
        A.record_server_error(True)
    finally:
        A.reset_store(None)
        if env is not None:
            os.environ["SUPTRACKER_ANALYTICS"] = env
    if vus[:2] != ["err:server", "err:occupe"] or len(vus) != 3 or not re.fullmatch(r"occ:([01]\d|2[0-3])", vus[2]):
        bad.append(("counted as", vus))
    with tempfile.TemporaryDirectory() as tmp:                 # both stores keep the two counts of one call
        s = A.SqliteStore(str(Path(tmp) / "a.sqlite"))
        s.bump("k", "err:occupe", "occ:18")
        s.bump("k", "err:occupe", "occ:19")
        if s.hgetall_many(["k"]) != [{"err:occupe": 2, "occ:18": 1, "occ:19": 1}]:
            bad.append(("sqlite", s.hgetall_many(["k"])))
    u, envoi = object.__new__(A.UpstashStore), []
    u._compte = lambda chemin, corps: envoi.append(corps)
    u.bump("k", "err:occupe", "occ:18")
    if len(envoi) != 1 or [x[:3] for x in envoi[0]] != [["HINCRBY", "k", "err:occupe"], ["HINCRBY", "k", "occ:18"], ["EXPIRE", "k", str(A.RETENTION_DAYS * 86400)]]:
        bad.append(("upstash", envoi))
    if 'A.record_server_error, resp.status_code == 503 and "retry-after" in resp.headers' not in c.src("api"):
        bad.append("the site's own refusal counted as a failure")
    return not bad, f"{len(cas)} crafted fortnights; problems {bad[:3]}"


@check("JA12 a new failure is named: type, function and route template only; from 3 times in two days, about a week, no count")
def ja12(c: Ctx):
    from starlette.testclient import TestClient
    A, api, M, bad, vus = c.mod("analytics"), c.mod("api"), c.mod("monitor"), [], []
    k, x = "esg:KeyError in jury.weights, /api/x", "esg:500, /api/y"
    j = lambda **n: {"pv": 100, **{{"k": k, "x": x}[a]: v for a, v in n.items()}}  # noqa: E731
    calme = [j()] * 7
    for nom, rec, ref, want in (
            ("quiet", [j(), j()], calme, []), ("twice", [j(k=1), j(k=1)], calme, []), ("three times", [j(k=1), j(k=2)], calme, [k[4:]]),
            ("still there on the sixth day", [j(k=9), j(k=9)], [j(k=9)] * 4 + [j()] * 3, [k[4:]]),
            ("known for more than a week", [j(k=9), j(k=9)], [j(k=9)] * 7, []), ("known on the oldest day alone", [j(k=9), {}], [{}] * 6 + [j(k=1)], []),
            ("comes and goes", [j(k=4), {}], [{}, j(k=1), {}, j(k=1), {}, {}, {}], []),
            ("one hit, then a burst", [j(k=500), {}], [{}] * 6 + [j(k=1)], [k[4:]]),
            ("before the names existed", [j(k=20), j(k=20)], [{"err:server": 10}] * 7, []),
            ("the most frequent first", [j(k=3, x=8), {}], calme, [x[4:], k[4:]]),
            ("many", [{f"esg:E{i}, /a": 5 for i in range(30)}, {}], calme, [f"E{i}, /a" for i in (0, 1, 10, 11, 12)])):
        if (got := A._nouvelles(rec, ref)) != want:
            bad.append((nom, got))

    class S:
        def bump(self, _k, *f):
            vus.append(f)

        def hgetall_many(self, keys):
            return [{k: 5, "err:server": 5, "pv": 9}] + [{} for _ in keys[1:]]
    env, A0, F0 = os.environ.pop("SUPTRACKER_ANALYTICS", None), api.A, api.SEO.formation
    api.A = A
    A.reset_store(S())
    try:
        cl = TestClient(api.app, raise_server_exceptions=False)

        def casse(_con, cod):
            raise KeyError(f"moi@mail.fr {cod}")
        api.SEO.formation = casse
        if cl.get("/formation/1234567?q=secret").status_code != 500:
            bad.append("the broken page did not answer 500")
        api.SEO.formation = F0
        if (sante := A.vitals_health()).get("nouvelles") != [k[4:]] or "5" in json.dumps(sante["nouvelles"]):
            bad.append(("health", sante.get("nouvelles")))
    finally:
        api.SEO.formation, api.A = F0, A0
        A.reset_store(None)
        if env is not None:
            os.environ["SUPTRACKER_ANALYTICS"] = env
    if [f for f in vus if f[0].startswith("err:")] != [("err:server", "esg:KeyError in api_pages.formation_page, /formation/{cod}")]:
        bad.append(("signature", vus[:3]))
    faux: dict = {}                                              # the shared SQL helper is not the place, unless nothing else is
    exec(compile("def rows():\n    raise ValueError('x')\n\n\ndef page():\n    rows()\n", str(PKG / "carte.py"), "exec"), faux)
    for f, want in (("page", "ValueError in carte.page, /a"), ("rows", "ValueError in carte.rows, /a")):
        try:
            faux[f]()
        except ValueError as e:
            if A.signature_erreur(e, 500, "/a") != want:
                bad.append(("shared helper", A.signature_erreur(e, 500, "/a")))
    if A.signature_erreur(None, 503, None) != "503, unknown route" or re.search(r"[`@<\n]", A.signature_erreur(None, 500, "/a`@<b>\n")):
        bad.append(("an answer returned as a failure", A.signature_erreur(None, 500, "/a`@<b>\n")))
    res = M.checks("https://x.test", 8.0, fetch=lambda _b, p, _t, body=None: (200, {}, json.dumps({"mesure": True, "degrade": False, "appareils": {},
                   "nouvelles": ["E in a.b, /c`\n@owner"]} if p == "/api/sante/vitesse" else {}).encode(), 0.05))
    ok, d = next((ok, d) for n, ok, d in res if n == "new server error")
    if ok or d != "Erreur nouvelle du serveur : `E in a.b, /cowner`":
        bad.append(("issue", d))
    return not bad, f"11 crafted fortnights, one broken page; problems {bad[:3]}"


BG = "serie=bg&spe1=MATHS&spe2=PC"


@check("JA5 « Compléter ma liste » and « Où je me situe »: bounded together, 503 to try again, nothing of a student kept")
def ja5(c: Ctx):
    from starlette.testclient import TestClient
    api = c.mod("api")
    cl, bad = TestClient(api.app), []
    con = api._con().cursor()
    cods = [x for (x,) in con.execute("SELECT cod_aff_form FROM core.formation_year WHERE session = (SELECT max(session) FROM core.formation_year) ORDER BY 1 LIMIT 3").fetchall()]
    typ = con.execute("""SELECT r.spe_type_key FROM core.taxonomy_link t JOIN core.taxonomy_rule r USING (rule_id)
        WHERE r.spe_type_key IS NOT NULL ORDER BY 1 LIMIT 1""").fetchone()[0]
    urls = {"completer": f"/api/voeux/completer?ids={','.join(cods)}&{BG}&mention=ab&moyenne=13&plus=true",
            "stage2": f"/api/journey/stage2?{BG}&mention=ab&type={typ}"}
    g = api.LISTE_GARDE
    saved, api.LISTE_GARDE = g, api.GD.Memo(1, api.LISTE_PARALLEL, 0.05, api.LISTE_QUEUE)
    try:
        g = api.LISTE_GARDE
        libre = {n: cl.get(u) for n, u in urls.items()}
        if any(r.status_code != 200 for r in libre.values()) or g.stats()["calculs"] != 2:
            bad.append(("not computed under the bound", {n: r.status_code for n, r in libre.items()}, g.stats()))
        tenus = [g._turn.acquire(timeout=1) for _ in range(api.LISTE_PARALLEL)]
        try:
            for n, u in urls.items():
                r = cl.get(u)
                if r.status_code != 503 or not r.headers.get("retry-after", "").isdigit() or "no-store" not in (r.headers.get("cache-control") or "") \
                        or "Réessayez" not in r.json().get("detail", ""):
                    bad.append((n, "busy", r.status_code, r.headers.get("cache-control")))
            z = cl.get(f"/api/carte/chiffres?codes={cods[0]}&{BG}")
            if z.status_code != 200:
                bad.append(("the cards wait for the lists", z.status_code))
        finally:
            [g._turn.release() for x in tenus if x]
        for n, u in urls.items():
            if cl.get(u).content != libre[n].content:
                bad.append((n, "another answer after a refusal"))
        faux = [cl.get(u.replace("spe2=PC", "spe2=MATHS")).status_code for u in urls.values()]
        if faux != [422, 422]:
            bad.append(("a wrong request", faux))
        if g.stats()["gardes"]:
            bad.append("a student's list or average is kept")
    finally:
        api.LISTE_GARDE = saved
    attente = api.ZONES_QUEUE + api.CHIFFRES_QUEUE + api.COMPARE_QUEUE + api.LISTE_QUEUE + api.VOEUX_QUEUE
    # review of PR 13, one processor: « Compléter » costs 2 s, so N at once answer after 2 N s, plus the wait: under the page's 15 s
    patience = int(re.search(r"const API_WAIT_MS = (\d+)", (PKG / "static" / "app.js").read_text(encoding="utf-8")).group(1)) / 1000
    if api.LISTE_WAIT + 2.0 * api.LISTE_PARALLEL >= patience:
        bad.append(("answers after the page gave up", api.LISTE_PARALLEL, api.LISTE_WAIT, patience))
    if not (0 < api.LISTE_PARALLEL <= 8 and 1 <= api.LISTE_WAIT <= 9 and attente < 32):
        bad.append(("queues: threads that wait doing nothing, of 40", attente))
    return not bad, f"{len(urls)} routes; at most {attente} of 40 threads wait; problems {bad[:3]}"


@check("JA10 « Mes vœux » and « Plan B »: one bound of their own, and DuckDB's memory limit answers 503 to try again on every route, never 500")
def ja10(c: Ctx):
    from starlette.testclient import TestClient
    api = c.mod("api")
    cl, bad = TestClient(api.app, raise_server_exceptions=False), []
    cods = [x for (x,) in api._con().cursor().execute("""SELECT cod_aff_form FROM core.formation_year
        WHERE session = (SELECT max(session) FROM core.formation_year) ORDER BY 1 LIMIT 3""").fetchall()]
    corps = {"voeux": ("/api/voeux", f"ids={','.join(cods)}&{BG}&mention=ab&moyenne=13"), "planb": ("/api/planb", f"cod={cods[0]}&{BG}&mention=ab")}
    ask = lambda n: cl.post(corps[n][0], json={"params": corps[n][1]})  # noqa: E731
    again = lambda r: (r.status_code == 503 and r.headers.get("retry-after", "").isdigit() and "Réessayez" in r.json().get("detail", "")  # noqa: E731
                       and "no-store" in (r.headers.get("cache-control") or ""))
    saved = api.VOEUX_GARDE
    api.VOEUX_GARDE = g = api.GD.Memo(1, api.VOEUX_PARALLEL, 0.05, api.VOEUX_QUEUE)
    try:
        libre = {n: ask(n) for n in corps}
        if any(r.status_code != 200 for r in libre.values()) or g.stats()["calculs"] != 2:
            bad.append(("not computed under the bound", {n: r.status_code for n, r in libre.items()}, g.stats()["calculs"]))
        tenus = [g._turn.acquire(timeout=1) for _ in range(api.VOEUX_PARALLEL)]
        try:
            bad += [(n, "busy", r.status_code) for n in corps if not again(r := ask(n))]
        finally:
            [g._turn.release() for x in tenus if x]
        bad += [(n, "another answer after a refusal") for n in corps if ask(n).content != libre[n].content]
        if g.stats()["gardes"]:
            bad.append("a student's list is kept")
    finally:
        api.VOEUX_GARDE = saved
    # the memory limit, raised where each route reads: the clean refusal, on routes with and without a bound of their own
    pleine = lambda *a, **k: (_ for _ in ()).throw(api.duckdb.OutOfMemoryException("488.1 MiB/488.2 MiB used"))  # noqa: E731
    for n, mod, f, url in (("voeux", api.VX, "evaluate", None), ("planb", api.PB, "plan_b", None), ("calendar's aids", api.AID, "national", "/api/calendrier"),
                           ("completer", api.VX, "completer", f"/api/voeux/completer?ids={cods[0]}&{BG}&mention=ab&plus=true")):
        vrai = getattr(mod, f)
        setattr(mod, f, pleine)
        try:
            r = cl.get(url) if url else ask(n)
        finally:
            setattr(mod, f, vrai)
        if not again(r):
            bad.append((n, "memory full", r.status_code))
    vrai, api.SEO.formation = api.SEO.formation, pleine
    try:
        r = cl.get(f"/formation/{cods[0]}")
    finally:
        api.SEO.formation = vrai
    if (r.status_code != 503 or "text/html" not in r.headers.get("content-type", "") or api.OCCUPE not in r.text or "noindex" not in r.text
            or r.headers.get("retry-after") != "5" or "no-store" not in (r.headers.get("cache-control") or "")):
        bad.append(("a page opened from a search engine", r.status_code, r.headers.get("content-type"), r.text[:60]))
    if not 8 <= api.VOEUX_PARALLEL <= 16:            # measured 2026-12-25 on one processor: 25 at once pass the limit, 12 never did
        bad.append(("too many or too few at once", api.VOEUX_PARALLEL))
    return not bad, f"{api.VOEUX_PARALLEL} at once, {api.VOEUX_QUEUE} waiting; problems {bad[:3]}"


@check("JA6 the cards' figures kept per formation: the direct computation's answer, the missing formations only computed, no profile shared")
def ja6(c: Ctx):
    from starlette.testclient import TestClient

    from suptracker import carte as CA
    api = c.mod("api")
    cl, bad = TestClient(api.app), []
    con = api._con().cursor()
    n = 40 if c.real else 12
    cods = [x for (x,) in con.execute("SELECT cod_aff_form FROM core.formation_year WHERE session = (SELECT max(session) FROM core.formation_year) ORDER BY hash(cod_aff_form) LIMIT ?", [n]).fetchall()]
    A, B = cods[: len(cods) * 2 // 3], cods[len(cods) // 3:] + ["999999999"]
    profils = [("bg", "MATHS", "PC", "b"), ("bg", "MATHS", "PC", "ab"), ("bg", "SES", "HGGSP", "b"), ("bt", None, None, "ab"), ("bp", None, None, None)]
    saved, api.CHIFFRES_GARDE = api.CHIFFRES_GARDE, api.GD.Memo(api.CHIFFRES_GARDE.max_bytes, api.CHIFFRES_PARALLEL, api.CHIFFRES_WAIT, api.CHIFFRES_QUEUE)
    vrai, demandes = api.CA.chiffres, []

    def espion(k, codes, *a, **kw):
        demandes.append(list(codes))
        return vrai(k, codes, *a, **kw)
    api.CA.chiffres = espion
    try:
        for serie, s1, s2, band in profils:
            dk = api._dkey(s1, s2) if s1 else None
            for i, codes in enumerate((A, B, B[::-1])):
                q = {"codes": ",".join(codes), "serie": serie} | ({"spe1": s1, "spe2": s2} if s1 else {}) | ({"mention_bac": band} if band else {})
                demandes.clear()
                r = cl.get("/api/carte/chiffres", params=q)
                want = json.loads(api._json_bytes(vrai(con, codes, serie, dk, band)))
                if r.status_code != 200 or r.json() != want:
                    bad.append((serie, band, i, r.status_code, r.content[:60]))
                vus = [x for d in demandes for x in d]
                if vus != ([A, [x for x in B if x not in A], ["999999999"]][i]):      # a made-up code is never kept
                    bad.append((serie, band, i, "computed", len(vus)))
        g = api.CHIFFRES_GARDE.stats()
        if g["gardes"] > len(cods) * len(profils):
            bad.append(("made-up codes kept", g["gardes"]))
        if g["octets"] > api.CHIFFRES_GARDE.max_bytes or not g["gardes"]:
            bad.append(("budget", g))
    finally:
        api.CA.chiffres, api.CHIFFRES_GARDE = vrai, saved
    return not bad, f"{len(profils)} profiles, {len(cods)} formations; problems {bad[:2]}"


class Compteur:
    """A connection that counts what it is asked."""

    def __init__(self, con):
        self._con, self.n = con, 0

    def execute(self, *a, **k):
        self.n += 1
        return self._con.execute(*a, **k)

    def __getattr__(self, x):
        return getattr(self._con, x)


@check("JA9 one read for all the cards, never one per card; read among others = read alone")
def ja9(c: Ctx):
    import duckdb
    CA, RP, DB, SB = (c.mod(x) for x in ("carte", "rapports", "doublettes", "semblables"))
    con, bad = duckdb.connect(str(c.db), read_only=True), []
    try:
        cods = [x for (x,) in con.execute("SELECT cod_aff_form FROM core.formation_year WHERE session = (SELECT max(session) FROM core.formation_year) ORDER BY hash(cod_aff_form) LIMIT ?", [200 if c.real else 40]).fetchall()]
        for serie, dk in (("bg", "MATHS+PC"), ("bt", None), ("bp", None)):
            n = {}
            for k in (5, 40):
                x = Compteur(con)
                CA.chiffres(x, cods[:k], serie, dk, "ab")
                n[k] = x.n
            if n[40] > n[5] + 15:
                bad.append((serie, "reads for 5 and 40 cards", n))
        for s in (None, 2023, 2025):
            lot, seul = RP.for_formations(con, cods, s), {k: RP.for_formation(con, k, s, textes=False) for k in cods}
            if lot != {k: v for k, v in seul.items() if v}:
                bad.append(("reports", s))
            if any(v["session"] != s for v in seul.values() if v and s in v["sessions"]):
                bad.append(("the asked session does not win", s))
            if DB.series_many(con, cods, s) != {k: DB.series(con, k, s) for k in cods}:
                bad.append(("series", s))
        vus = 0
        for dk in ("MATHS+PC", "HGGSP+SES"):
            lot = SB.pooled(con, cods, dk)
            for k in cods:
                a, b = SB.pick(lot.get(k), dk), SB.pick(SB.for_formation(con, k), dk)
                vus += bool(b)
                if a != b:
                    bad.append(("similar formations", dk, k))
        keys = [k for (k,) in con.execute("SELECT DISTINCT type_key FROM mart.spe_group ORDER BY 1 LIMIT 12").fetchall()]
        if not keys or DB.for_groups(con, keys) != {k: DB.for_group(con, k) for k in keys} or DB.for_groups(con, [None, "zzz"]):
            bad.append("groups")
    finally:
        con.close()
    return not bad, f"{len(cods)} formations, {vus} pairs read from similar ones; problems {bad[:3]}"


LECTURE = re.compile(r"\.(execute|executemany|sql|fetchall|fetchone|cursor)\b|\(con\b|\bcon,|, con\)")
# where a memory error may stay unsaid: one sentence of the home, a setting, the index read ahead (built again when asked), the build's
# insert. search.py is left out: its stored index is keyed on the file itself, to change with the next data build
MEMOIRE_HORS = {"api": {"_recente", "_duck_limits", "run"}, "rapports": {"_insert"}}


def _memoire_tue(nom: str, src: str) -> list:
    """The handlers « an older warehouse » (except Exception) around a read of the database that would also hide a full memory."""
    t, dans, out = ast.parse(src), {}, []
    for f in ast.walk(t):
        if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)):
            dans.update({x: f.name for x in ast.walk(f)})
    for n in ast.walk(t):
        if not isinstance(n, ast.Try) or not LECTURE.search("\n".join(ast.unparse(b) for b in n.body)):
            continue
        vus = [ast.unparse(h.type) if h.type else "" for h in n.handlers]
        for i, h in enumerate(n.handlers):
            large = vus[i] in ("", "Exception", "BaseException", "duckdb.Error", "duckdb.OperationalError")
            relance = any(isinstance(x, ast.Raise) and x.exc is None for b in h.body for x in ast.walk(b))
            if large and not relance and "duckdb.OutOfMemoryException" not in vus[:i] and dans.get(n) not in MEMOIRE_HORS.get(nom, ()):
                out.append(f"{nom}.py:{h.lineno} {dans.get(n)}")
    return out


@check("JA11 no read of the database hides a full memory: a page with parts missing is never answered 200 and kept a day by the CDN")
def ja11(c: Ctx):
    api, bad = c.mod("api"), []
    noms = sorted(m.split(".")[-1] for m in list(sys.modules) if m.startswith("suptracker.") and m.count(".") == 1)
    noms = [m for m in noms if m != "search" and not m.startswith("api_") and (not m.startswith("robustesse_") or m == "robustesse_formation") and (ROOT / "suptracker" / f"{m}.py").exists()]
    for m in noms:
        bad += _memoire_tue(m, c.py.get(m) or apitext.chemin(ROOT / "suptracker" / f"{m}.py").read_text())
    # behaviour: the grid's weights and the route's choices, on a connection whose memory is full
    from suptracker import jury, voies

    class Pleine:
        def execute(self, *_a, **_k):
            raise api.duckdb.OutOfMemoryException("488.1 MiB/488.2 MiB used")

        def cursor(self):
            return self
    for f in (jury.weights, voies.choices):
        try:
            bad.append((f.__module__, "memory full read as an older warehouse", str(f(Pleine()))[:40]))
        except api.duckdb.OutOfMemoryException:
            pass
    return not bad and len(noms) > 40, f"{len(noms)} modules read; problems {bad[:4]}"


@check("JA7 the load test asks the search page's heavy requests; the runbook names what can stop the site")
def ja7(c: Ctx):
    import random
    M = c.mod("charge")
    s = {"forms": [(str(i), "t") for i in range(60)], "mets": []}
    v = M.visit(random.Random(1), s)
    noms = [x[0] for x in v]
    bad = [n for n in ("/api/carte/zones", "/api/carte/chiffres", "/api/voeux/completer", "/api/journey/stage2") if n not in noms]
    ch = next((x for x in v if x[0] == "/api/carte/chiffres"), None)
    if ch and (not ch[2] or len(re.search(r"codes=([\d,]+)", ch[2]["params"]).group(1).split(",")) != 40):
        bad.append("the figures are not asked as the page asks them (POST, 40 cards)")
    txt = c.src("incident")
    for must in ("402", "SUPTRACKER_ANALYTICS", "Spend Management", "Disable workflow", "UptimeRobot"):
        if must not in txt:
            bad.append(f"runbook without « {must} »")
    if re.search(r"offre gratuite|\(Hobby\)|contrôlé toutes les heures", txt):
        bad.append("the runbook still speaks of the free plan, or of an hourly check GitHub does not keep")
    return not bad, f"{len(v)} requests per visit; problems {bad}"


def _mut(src: str, a: str, b: str) -> str:
    assert src.count(a) >= 1, f"mutant anchor missing: {a[:70]!r}"
    return src.replace(a, b, 1)


def mutants(c: Ctx):
    an, api, mo, ch, inc = (c.src(x) for x in ("analytics", "api", "monitor", "charge", "incident"))
    yield "JA1", "no pause", {"analytics": _mut(an, "            if self._echecs >= COUPE_APRES:", "            if False:")}
    yield "JA1", "no limit at once", {"analytics": _mut(an, "        if not self._places.acquire(blocking=False):", "        if not self._places.acquire(blocking=True):")}
    yield "JA1", "every count is a trial after the pause", {"analytics": _mut(an, "                self._reprise = now + COUPE_S  ", "                pass  ")}
    yield "JA1", "a success forgotten", {"analytics": _mut(an, "        with self._lock:\n            self._echecs = 0\n        return res", "        return res")}
    yield "JA1", "the counts sent by the plain call", {"analytics": _mut(an, 'self._compte("/pipeline", [*(["HINCRBY", key, f, "1"]', 'self._call("/pipeline", [*(["HINCRBY", key, f, "1"]')}
    yield "JA2", "the dashboard paused too", {"analytics": _mut(an, 'self._call("/pipeline", [["HGETALL", k]', 'self._compte("/pipeline", [["HGETALL", k]')}
    yield "JA3", "a store down reads as off", {"api": _mut(api, '{"mesure": False, "magasin": "injoignable"}', '{"mesure": False}')}
    yield "JA3", "the monitor green on a store down", {"monitor": _mut(mo, 'v.get("magasin") == "injoignable"', "False")}
    yield "JA3", "the monitor green on errors", {"monitor": _mut(mo, "if x is True] if", "if False] if")}
    yield "JA3", "a deployment blamed for the week", {"monitor": _mut(mo, "x[0] not in VECU", 'x[0] != "speed lived by visitors"')}
    yield "JA4", "an alarm on a handful", {"analytics": _mut(an, "a >= ERR_MIN and ", "a >= 5 and ")}
    yield "JA4", "visitors not taken into account", {"analytics": _mut(an, "a * max(vb, 1) > ERR_FOIS * b * max(va, 1)", "a > ERR_FOIS * b * 2 / 7")}
    yield "JA4", "a count leaves the server", {"analytics": _mut(an, "        out[nom] = a >= ERR_MIN and a * max(vb, 1) > ERR_FOIS * b * max(va, 1)", "        out[nom] = a")}
    yield "JA4", "a full site never said", {"analytics": _mut(an, "refus > OCCUPE_PART * vues", "False")}
    yield "JA4", "one crowded hour drowned in two days", {"analytics": _mut(an, "pire >= OCCUPE_HEURE or ", "")}
    yield "JA4", "the hour not counted", {"analytics": _mut(an, ', f"occ:{datetime.now(_TZ):%H}"', "")}
    yield "JA4", "a full site said for a handful", {"analytics": _mut(an, "refus >= ERR_MIN and ", "")}
    yield "JA4", "a refusal counted as a failure", {"analytics": _mut(an, '*(["err:occupe", ', '*(["err:server", ')}
    yield "JA4", "one count of the call lost (Upstash)", {"analytics": _mut(an, '*(["HINCRBY", key, f, "1"] for f in fields)', '*(["HINCRBY", key, f, "1"] for f in fields[:1])')}
    yield "JA12", "named at the first time", {"analytics": _mut(an, "if v >= NOUV_MIN and ", "if ")}
    yield "JA12", "silent after two days", {"analytics": _mut(an, "(any(jours[-2:]) or any(jours[suite:]))", "any(jours)")}
    yield "JA12", "an old failure named for ever", {"analytics": _mut(an, " and not connue(k))", ")")}
    yield "JA12", "one that comes and goes named each time", {"analytics": _mut(an, " or any(jours[suite:]))", ")")}
    yield "JA12", "a burst hidden by one old hit", {"analytics": _mut(an, " and n[k] < NOUV_FOIS * sum(h.get(k, 0) for h in ref)", "")}
    yield "JA12", "every failure new on the first week", {"analytics": _mut(an, 'if any(h.get("err:server") and not', 'if any(False and not')}
    yield "JA12", "the shared helper named", {"analytics": _mut(an, "ou = ou if nom in _AIDES else aide", "ou = aide")}
    yield "JA12", "no place when only a helper failed", {"analytics": _mut(an, "    ou = ou or aide\n", "")}
    yield "JA12", "the message kept", {"analytics": _mut(an, "type(exc).__name__ if exc else statut}", "type(exc).__name__ + str(exc) if exc else statut}")}
    yield "JA12", "the address asked kept", {"api": _mut(api, 'getattr(request.scope.get("route"), "path", None))', "request.url.path)")}
    yield "JA12", "a library's function named", {"analytics": _mut(an, "if f.parent == Path(__file__).parent:", "if True:")}
    yield "JA12", "the names not cleaned in the issue", {"monitor": _mut(mo, 're.sub(r"[^A-Za-z0-9_.,/{} -]", "", str(x))[:120] for x', "str(x) for x")}
    yield "JA12", "the monitor green on a new failure", {"monitor": _mut(mo, 'add("new server error", not neuves', 'add("new server error", True')}
    yield "JA5", "« Compléter » unbounded", {"api": _mut(api, "LISTE_GARDE.run(TB.reponse_unique(lambda: VX.completer(", "(lambda f: f())(TB.reponse_unique(lambda: VX.completer(")}
    yield "JA5", "« Où je me situe » unbounded", {"api": _mut(api, "        return LISTE_GARDE.run(lambda: _stage2(", "        return (lambda f: f())(lambda: _stage2(")}
    yield "JA5", "the lists on the cards' turns", {"api": _mut(api, "        got = CHIFFRES_GARDE.run(calcule)", "        got = LISTE_GARDE.run(calcule)")}
    yield "JA10", "« Mes vœux » unbounded", {"api": _mut(api, "        res = VOEUX_GARDE.run(TB.reponse_unique(lambda: VX.evaluate(", "        res = (lambda f: f())(TB.reponse_unique(lambda: VX.evaluate(")}
    yield "JA10", "« Plan B » unbounded", {"api": _mut(api, "        return {**VOEUX_GARDE.run(TB.reponse_unique(lambda: PB.plan_b(", "        return {**(lambda f: f())(TB.reponse_unique(lambda: PB.plan_b(")}
    yield "JA10", "the memory limit answers 500", {"api": _mut(api, "@app.exception_handler(duckdb.OutOfMemoryException)\n", "")}
    yield "JA10", "forty lists at once", {"api": _mut(api, "VOEUX_QUEUE = 12, 8.0, 5", "VOEUX_QUEUE = 40, 8.0, 5")}
    yield "JA5", "too many threads waiting", {"api": _mut(api, "VOEUX_QUEUE = 12, 8.0, 5", "VOEUX_QUEUE = 12, 8.0, 20")}
    yield "JA6", "the mention band left out of the key", {"api": api.replace("(c, serie, dkey, band)", "(c, serie, dkey)")}
    yield "JA6", "the specialties left out of the key", {"api": api.replace("(c, serie, dkey, band)", "(c, serie, band)")}
    yield "JA6", "everything computed again", {"api": _mut(api, "if manque := [c for c in cods if got[c] is None]:", "if manque := list(cods):")}
    yield "JA6", "the reading ingredients lost", {"api": _mut(api, "(b',\"lectures\":' + bloc(1) if band else b\"\")", 'b""')}
    ca, rp, sb = (c.src(x) for x in ("carte", "rapports", "semblables"))
    yield "JA9", "the lines read card by card again", {"carte": _mut(ca, "            b = propres.get(c) ", "            b = RP.for_formation(con, c, latest, textes=False) ")}
    yield "JA9", "the asked session no longer wins", {"rapports": _mut(rp, "        if c not in chef or chef[c][0] != session:", "        if True:")}
    yield "JA9", "a pair read on too few reports", {"semblables": _mut(sb, "AND d.n_rapports >= ? AND d.confirmes >= ?", "AND d.n_rapports >= 0 * ? AND d.confirmes >= 0 * ?")}
    yield "JA3", "one slow answer is an outage", {"api": _mut(api, "            return A.vitals_health()\n    except Exception:", "            raise\n    except Exception:")}
    yield "JA3", "a refusal inside a 200 read as calm", {"analytics": _mut(an, "        if faux:\n", "        if False:\n")}
    yield "JA5", "answers after the page gave up", {"api": _mut(api, "LISTE_QUEUE = 2, 8.0, 6", "LISTE_QUEUE = 6, 8.0, 6")}
    yield "JA6", "made-up codes kept", {"api": _mut(api, 'if got[c] != b"\\0":', "if True:")}
    yield "JA10", "a raw answer for a page", {"api": _mut(api, 'request.url.path.startswith(("/api/", "/static/", "/readyz"))', "True")}
    su = (PKG / "success.py").read_text(encoding="utf-8")
    yield "JA11", "a full memory read as an older warehouse", {"success": _mut(su, "    except duckdb.OutOfMemoryException:\n        raise\n", "")}
    yield "JA7", "the figures not in the load test", {"charge": _mut(ch, '("/api/carte/chiffres", "/api/carte/chiffres", {', '("/api/autre", "/api/carte/chiffres", {')}
    yield "JA7", "no 402 in the runbook", {"incident": inc.replace("402", "4xx")}


@check("JA8 wiring, and every seeded bug is caught by the check it targets")
def ja8(c: Ctx):
    bad = []
    ci = (ROOT.parent / ".github" / "workflows" / "suptracker.yml").read_text()       # a timed file: run alone, so no shard duration
    if not (ROOT / "tests" / "test_janvier.py").exists() or not re.search(r"pytest -q (?=[^\n]*tests/test_janvier\.py)(?![^\n]*--ignore)", ci):
        bad.append("test file or CI step missing")
    if "redteam_janvier" not in (ROOT / "README.md").read_text(encoding="utf-8"):
        bad.append("README section missing")
    par = {f.check_name.split()[0]: f for f in CHECKS}
    n = 0
    for cible, nom, py in mutants(c):
        n += 1
        try:
            ok, _d = par[cible](Ctx(c.db, False, py))
        except Exception as e:  # noqa: BLE001
            ok = False
            if isinstance(e, (SyntaxError, NameError, AttributeError)):
                bad.append((cible, nom, f"the mutant crashes: {e}"))
        if ok:
            bad.append((cible, nom, "NOT caught"))
    return not bad, f"{n} seeded bugs; problems {bad[:4]}"


def run(db: Path, real: bool = False, checks: set[str] | None = None) -> list[dict]:
    out, c = [], Ctx(db, real)
    for fn in CHECKS:
        if checks and fn.check_name.split()[0] not in checks:
            continue
        t = time.time()
        try:
            ok, detail = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, detail = False, f"{type(e).__name__}: {e}"
        out.append({"check": fn.check_name, "ok": bool(ok), "detail": detail, "s": round(time.time() - t, 1)})
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--db", default=str(ROOT / "data" / "suptracker.duckdb"))
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--checks", default=None)
    a = ap.parse_args()
    res = run(Path(a.db), a.real, set(a.checks.split(",")) if a.checks else None)
    for r in res:
        print(("PASS " if r["ok"] else "FAIL ") + r["check"] + f" ({r['s']}s)\n     " + str(r["detail"])[:900])
    print(f"{sum(r['ok'] for r in res)}/{len(res)} checks passed")
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    sys.exit(main())
