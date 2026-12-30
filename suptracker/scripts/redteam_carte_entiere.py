"""Red team of the cut map (30 December 2026): a source file read half never becomes the site's data.

That day the ministry's portal answered « 200 » with the first 40,000 rows of the Parcoursup map (178,556 in all): the sessions 2020 to
2022. Every check of the data build passed, and the site lost the new formations of the 2027 map.

CE1 the export's address asks for every row; the portal's own count is read at the dataset's address
CE2 ingest: a file shorter than the portal's count is refused, removed, never replaced by another id, and stops a mandatory source;
    an optional one is left out; a whole or longer file is kept; no count = kept, and said
CE3 the publication gate runs this file on the new warehouse, before the commit step
CE4 (--real) the warehouse holds the newest map: its session, its number of formations, its follow-up of the session before
CE6 a file that arrives cut is read again, after a wait, before it is refused; the last answer counts
CE7 scripts/comptes.py: a table that comes out empty, or under half of its rows, a database that is gone: refused; a table the code
    dropped, a small one that shrinks, a fall somebody wrote down: let through
CE8 the workflow counts before the build and compares after it, in the job that builds, before anything is handed over
CE5 mutants: each seeded bug is caught by the check it targets
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import re
import sys
import tempfile
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
# the newest map known on 30 December 2026: session 2027, 21,059 rows. A floor, moved up by hand with a new map, never down
SESSION, LIGNES = 2027, 18_000
CHECKS = []


def check(name):
    return lambda fn: CHECKS.append((name, fn)) or fn


class Ctx:
    def __init__(self, src: dict | None = None, db: str | None = None):
        self.over, self.db = src or {}, db

    def src(self, k):
        return self.over.get(k) or {"config": ROOT / "suptracker" / "config.py", "ingest": ROOT / "suptracker" / "ingest.py",
                                    "gate": ROOT / "scripts" / "data_gate.py", "comptes": ROOT / "scripts" / "comptes.py",
                                    "wf": ROOT.parent / ".github" / "workflows" / "suptracker-data.yml"}[k].read_text(encoding="utf-8")

    def modules(self):
        """config and ingest of these texts, alone in a package of their own: nothing of the real one is touched."""
        pk = types.ModuleType("carte_entiere_essai")
        pk.__path__ = []
        saved = {n: sys.modules.get(n) for n in (pk.__name__, pk.__name__ + ".config", pk.__name__ + ".ingest")}
        sys.modules[pk.__name__] = pk
        try:
            for k in ("config", "ingest"):
                m = types.ModuleType(f"{pk.__name__}.{k}")
                m.__package__, m.__file__ = pk.__name__, str(ROOT / "suptracker" / f"{k}.py")
                sys.modules[m.__name__] = m
                exec(compile(self.src(k), f"{k}.py", "exec"), m.__dict__)  # noqa: S102 (our own file, or a seeded bug of it)
                setattr(pk, k, m)
        finally:
            for n, m in saved.items():
                sys.modules.pop(n, None) if m is None else sys.modules.__setitem__(n, m)
        return pk.config, pk.ingest


@check("CE1 the address asks for every row; the portal's count is read at the dataset's own address")
def ce1(c):
    C, IN = c.modules()
    bad = []
    for base in (None, C.EDU_ODS_BASE):
        u = C.parquet_export_url("jeu-x", base)
        if not re.fullmatch(re.escape(base or C.ODS_BASE) + r"/catalog/datasets/jeu-x/exports/parquet\?limit=-1", u):
            bad.append(u)
        if C.dataset_url("jeu-x", base) != f"{base or C.ODS_BASE}/catalog/datasets/jeu-x":
            bad.append(C.dataset_url("jeu-x", base))
    seen, rep = [], {}

    class R:
        def raise_for_status(self):
            if rep.get("err"):
                raise IN.httpx.ReadTimeout("no answer")

        def json(self):
            return rep["json"]
    real, IN.httpx = IN.httpx, types.SimpleNamespace(get=lambda u, **k: seen.append(u) or R(), HTTPError=IN.httpx.HTTPError, ReadTimeout=IN.httpx.ReadTimeout)
    IN.time = types.SimpleNamespace(sleep=lambda s: None)
    try:
        for js, want in (({"metas": {"default": {"records_count": 178556}}}, 178556), ({"metas": {"default": {"records_count": 0}}}, 0),
                         ({"metas": {"default": {}}}, None), ({"metas": {"default": {"records_count": "12"}}}, None), ({}, None), ([], None)):
            rep.update(json=js, err=False)
            if IN.official_rows("jeu-x", C.EDU_ODS_BASE) != want:
                bad.append((js, want))
        if set(seen) != {f"{C.EDU_ODS_BASE}/catalog/datasets/jeu-x"}:
            bad.append(("asked", set(seen)))
        rep.update(json={"metas": {"default": {"records_count": 5}}}, err=True)   # an error page is never read as a count
        n = len(seen)
        if IN.official_rows("jeu-x") is not None or len(seen) - n < 2:
            bad.append("a portal that does not answer")
    finally:
        IN.httpx = real
    return not bad, bad or "asked with limit=-1; count read, or None when the portal does not say"


def _recolte(c, servis: dict, compte: dict, jeux, attentes: list | None = None) -> tuple:
    """One ingest() of `jeux` against a pretend portal: (manifest or the error, files kept, what was said, ids asked). A list of
    row counts = one per download, the last one served again."""
    import pyarrow as pa
    import pyarrow.parquet as pq
    C, IN = c.modules()
    C.DATASETS, asked = jeux(C), []

    def tel(url, dest, retries=4):
        i = re.search(r"/datasets/([^/]+)/exports", url).group(1)
        asked.append(i)
        n = servis[i] if isinstance(servis[i], int) else servis[i][min(asked.count(i), len(servis[i])) - 1]
        pq.write_table(pa.table({"x": list(range(n))}), dest)
    IN.time = types.SimpleNamespace(sleep=(attentes if attentes is not None else []).append)
    IN._download, IN.official_rows = tel, lambda i, base=None, tries=3: compte.get(i)
    said = io.StringIO()
    with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(said), contextlib.redirect_stderr(said):
        try:
            r = IN.ingest(Path(d), force=True)
        except RuntimeError as e:
            r = str(e)
        files = sorted(p.stem for p in Path(d).glob("*.parquet"))
    return r, files, said.getvalue(), asked


@check("CE2 a file shorter than the portal's count is refused and removed; a mandatory source stops, an optional one is left out")
def ce2(c):
    bad = []
    un = lambda opt: (lambda C: (C.Dataset("carto", ("a", "b"), "cartographie", optional=opt),))  # noqa: E731
    for n, want in ((40, 178), (177, 178), (0, 1)):
        r, files, _, asked = _recolte(c, {"a": n, "b": 500}, {"a": want, "b": 500}, un(False))
        if not (isinstance(r, str) and f"{n} rows read, {want} counted" in r) or files or set(asked) != {"a"}:
            bad.append(("cut file kept", n, want, r, files, asked))
        r, files, _, _ = _recolte(c, {"a": n, "b": 500}, {"a": want, "b": 500}, un(True))
        if r != {} or files:
            bad.append(("optional cut file kept", r, files))
    for n, want in ((178, 178), (180, 178), (178, None)):
        r, files, said, _ = _recolte(c, {"a": n}, {"a": want}, un(False))
        if not isinstance(r, dict) or r.get("carto", {}).get("rows") != n or files != ["carto"]:
            bad.append(("whole file refused", n, want, r))
        if ("::warning" in said) != (want is None):
            bad.append(("the missing count is not said", want, said[-200:]))
    return not bad, bad[:4] or "cut files refused; whole and longer ones kept"


@check("CE3 the publication gate runs this file on the new warehouse")
def ce3(c):
    g = c.src("gate")
    listed = re.findall(r'^    \("(redteam_\w+)",', g, re.M)
    ok = "redteam_carte_entiere" in listed and 'kw = {"real": True}' in g
    return ok, listed


@check("CE4 (--real) the warehouse holds the newest map, whole")
def ce4(c):
    if not c.db:
        return True, "skipped: no warehouse"
    import duckdb
    con = duckdb.connect(c.db, read_only=True)
    try:
        n, s = con.execute("SELECT count(*), min(carto_session) FROM core.carto_nouvelle").fetchone()
        suivi = con.execute("SELECT session_nouvelle, initiales_connues, initiales_retrouvees FROM meta.carto_suivi").fetchall()
        garde = con.execute("SELECT session_nouvelle, connues, retrouvees FROM meta.carto_garde").fetchall()
        orig = con.execute("SELECT count(*) FROM core.carto_origine").fetchone()[0]
    finally:
        con.close()
    bad = []
    if n < LIGNES or (s or 0) < SESSION:
        bad.append(f"newest map: {n} formations, session {s} (at least {LIGNES}, {SESSION})")
    if orig != n:
        bad.append(f"origins: {orig} for {n} formations")
    # a new map lists most of the one before: 13,001 of 14,542 initial formations on 30 December 2026. Under two thirds, a file is cut
    if len(suivi) != 1 or suivi[0][0] != s or not suivi[0][1] or suivi[0][2] < suivi[0][1] * 2 / 3:
        bad.append(f"follow-up {suivi}")
    if len(garde) != 1 or garde[0][0] != s:
        bad.append(f"guard {garde}")
    return not bad, bad or f"{n} formations of session {s}; follow-up {suivi[0]}"


MUTANTS = [
    ("config", "/exports/parquet?limit=-1\"", "/exports/parquet\"", "CE1", "the export without limit"),
    ("ingest", 'timeout=30.0, follow_redirects=True)\n            r.raise_for_status()', 'timeout=30.0, follow_redirects=True)', "CE1", "an error read as a count"),
    ("ingest", "return n if isinstance(n, int) and n >= 0 else None", "return n", "CE1", "a count that is not a number"),
    ("ingest", "httpx.get(config.dataset_url(ods_id, base)", "httpx.get(config.dataset_url(ods_id)", "CE1", "the other portal's count"),
    ("ingest", "return None if got >= expected", "return None if got >= expected // 2 or got", "CE2", "a cut file accepted"),
    ("ingest", "got >= expected else", "got == expected else", "CE2", "a file that grew meanwhile refused"),
    ("ingest", "            if cut:  ", "            if cut and False:  ", "CE2", "the refusal without effect"),
    ("ingest", '                dest.unlink(missing_ok=True)\n                last_err = RuntimeError(f"{ods_id} {cut}")', '                last_err = RuntimeError(f"{ods_id} {cut}")', "CE2", "the cut file left on disk"),
    ("ingest", 'counted by the portal"', 'announced"', "CE2", "the reason without the count"),
    ("ingest", "        if expected is None:\n            print(", "        if False:\n            print(", "CE2", "a missing count not said"),
    ("ingest", "for wait in (*REPRISES, None):", "for wait in (None,):", "CE6", "a cut file never read again"),
    ("ingest", "        time.sleep(wait)\n\n\ndef _sha256", "\n\ndef _sha256", "CE6", "read again without a wait"),
    ("ingest", "REPRISES = (60, 180) ", "REPRISES = (60,) * 30 ", "CE6", "read again for half an hour"),
    ("comptes", "if m == 0 or", "if", "CE7", "an emptied small table let through"),
    ("comptes", "m < n * PART", "m < 0", "CE7", "a halved table let through"),
    ("comptes", "if m is None or t in voulues or n <= 0:", "if m is None or n <= 0:", "CE7", "a wanted fall refused"),
    ("comptes", "BAISSES_VOULUES: dict[str, str] = {}", 'BAISSES_VOULUES: dict[str, str] = {"x": "y"}', "CE7", "a fall let through for good"),
    ("comptes", "    if p:\n", "    if p and False:\n", "CE7", "a loss that stops nothing"),
    ("comptes", '        out.append(f"{b}: no table left")', "        pass", "CE7", "a database gone let through"),
    ("wf", '        run: python scripts/comptes.py comparer "$RUNNER_TEMP/comptes.json"', '        continue-on-error: true\n        run: python scripts/comptes.py comparer "$RUNNER_TEMP/comptes.json"', "CE8", "the comparison may fail"),
    ("wf", "comptes.py relever", "comptes.py lire", "CE8", "nothing counted before"),
    ("gate", '    ("redteam_carte_entiere",', '    # ("redteam_carte_entiere",', "CE3", "the gate without the map"),
]


@check("CE6 a cut file is read again before it is refused, after a real wait")
def ce6(c):
    un = lambda C: (C.Dataset("carto", ("a", "b"), "cartographie"),)  # noqa: E731
    bad = []
    for servis, garde, lus in (([40, 178], True, 2), ([40, 40, 178], True, 3), ([178], True, 1), ([40, 41, 42, 178], False, 3), ([40], False, 3)):
        att = []
        r, files, _, asked = _recolte(c, {"a": servis, "b": 500}, {"a": 178, "b": 500}, un, att)
        if (isinstance(r, dict) and files == ["carto"]) != garde or asked != ["a"] * lus or len(att) != lus - 1 or any(s < 30 for s in att) or sum(att) > 600:
            bad.append((servis, garde, r if isinstance(r, str) else "kept", asked, att))
    return not bad, bad or "read again twice at most, 60 then 180 s"


@check("CE7 comptes.py: an emptied or halved table is refused, a wanted fall and a dropped table are not")
def ce7(c):
    import duckdb
    M = types.ModuleType("comptes_essai")
    M.__file__ = str(ROOT / "scripts" / "comptes.py")
    exec(compile(c.src("comptes"), "comptes.py", "exec"), M.__dict__)  # noqa: S102 (our own file, or a seeded bug of it)
    bad, a = [], {"s.duckdb:c.t": 1000, "s.duckdb:c.p": 10, "r.duckdb:c.u": 500}
    for nom, apres, perd in (("same", {}, 0), ("empty", {"s.duckdb:c.t": 0}, 1), ("under half", {"s.duckdb:c.t": 499}, 1), ("half", {"s.duckdb:c.t": 500}, 0),
                             ("small one shrinks", {"s.duckdb:c.p": 2}, 0), ("small one empty", {"s.duckdb:c.p": 0}, 1), ("two", {"s.duckdb:c.t": 0, "r.duckdb:c.u": 1}, 2),
                             ("dropped by the code", {"s.duckdb:c.t": None}, 0), ("grown", {"s.duckdb:c.t": 9000}, 0), ("a database gone", {"r.duckdb:c.u": None}, 1)):
        d = {k: v for k, v in {**a, **apres}.items() if v is not None}
        if len(M.pertes(a, d, {})) != perd:
            bad.append((nom, M.pertes(a, d, {})))
    if M.pertes(a, {**a, "s.duckdb:c.t": 0}, {"s.duckdb:c.t": "wanted"}) or M.pertes({"s.duckdb:c.t": 0}, {"s.duckdb:c.t": 0}, {}):
        bad.append("a wanted fall, or a table already empty, refused")
    if M.BAISSES_VOULUES:
        bad.append(("a fall let through for good", M.BAISSES_VOULUES))
    with tempfile.TemporaryDirectory() as t, contextlib.redirect_stdout(io.StringIO()):
        t, f = Path(t), str(Path(t) / "c.json")

        def base(n):
            con = duckdb.connect(str(t / "suptracker.duckdb"))
            con.execute(f'CREATE SCHEMA IF NOT EXISTS core; CREATE OR REPLACE TABLE core."a ""b" AS SELECT * FROM range({n}) t(i); CREATE OR REPLACE VIEW core.v AS SELECT 1 LIMIT 0')
            con.close()
        base(100)
        got = [M.main(["relever", f, str(t)])]
        base(90)
        got.append(M.main(["comparer", f, str(t)]))
        base(0)
        got += [M.main(["comparer", f, str(t)]), M.main(["autre", f])]
        if got != [0, 0, 1, 2]:
            bad.append(("exit codes", got))
    return not bad, bad or "10 cases, and the command on a small warehouse"


@check("CE8 the workflow counts before the build and compares after it, before the hand-over")
def ce8(c):
    import yaml
    job = yaml.safe_load(c.src("wf"))["jobs"]["build-data"]
    pas = [(i, s.get("run") or "", s) for i, s in enumerate(job["steps"])]

    def ou(txt):
        return [i for i, r, s in pas if txt in r and not s.get("if") and not s.get("continue-on-error") and "||" not in r]
    base = [i for i, _, s in pas if str(s.get("uses", "")).endswith("actions/entrepot")]
    rang = [base, ou('comptes.py relever "$RUNNER_TEMP/comptes.json"'), ou("suptracker.ingest"), ou("suptracker.build"),
            ou('comptes.py comparer "$RUNNER_TEMP/comptes.json"'), ou("construit.py emballer")]
    ok = all(len(r) == 1 for r in rang) and [r[0] for r in rang] == sorted(r[0] for r in rang)
    return ok, rang


@check("CE5 mutants: each seeded bug is caught by the check it targets")
def ce5(c):
    fns = {n.split()[0]: f for n, f in CHECKS}
    missed = []
    for k, a, b, cible, nom in MUTANTS:
        txt = Ctx().src(k)
        if txt.count(a) != 1:
            missed.append(f"{nom}: anchor found {txt.count(a)} times")
            continue
        try:
            ok, _ = fns[cible](Ctx({k: txt.replace(a, b)}))
        except Exception:  # noqa: BLE001 - a seeded bug that crashes the check is caught
            ok = False
        if ok:
            missed.append(nom)
    n = len(MUTANTS)
    if c.db:                                   # the warehouse of 30 December, in small: the map's newest session missing
        import duckdb
        with tempfile.TemporaryDirectory() as d:
            for i, (nom, sess, lig, connues, vues) in enumerate((("no newest map", None, 0, 0, 0), ("half of it", 2027, 9_000, 100, 95),
                                                                 ("an old session", 2026, 25_000, 100, 95), ("few of the ones before", 2027, 21_000, 100, 20))):
                p = str(Path(d) / f"{i}.duckdb")
                con = duckdb.connect(p)
                con.execute("CREATE SCHEMA core; CREATE SCHEMA meta")
                con.execute(f"CREATE TABLE core.carto_nouvelle AS SELECT i AS cod, {sess or 0} AS carto_session FROM range({lig}) t(i)")
                con.execute(f"CREATE TABLE core.carto_origine AS SELECT i AS cod FROM range({lig}) t(i)")
                con.execute("CREATE TABLE meta.carto_suivi (session_nouvelle BIGINT, initiales_connues BIGINT, initiales_retrouvees BIGINT)")
                con.execute("CREATE TABLE meta.carto_garde (session_nouvelle BIGINT, connues BIGINT, retrouvees BIGINT)")
                if sess:
                    con.execute(f"INSERT INTO meta.carto_suivi VALUES ({sess}, {connues}, {vues}); INSERT INTO meta.carto_garde VALUES ({sess}, {connues}, {vues})")
                con.close()
                n += 1
                if fns["CE4"](Ctx(db=p))[0]:
                    missed.append(f"warehouse: {nom}")
    return not missed, missed or f"{n}/{n} caught"


def run(db: str | None = None, real: bool = False, checks: set | None = None) -> list[dict]:
    out = []
    for name, fn in CHECKS:
        if checks and name.split()[0] not in checks:
            continue
        try:
            ok, d = fn(Ctx(db=str(db) if real and db else None))
        except Exception as e:  # noqa: BLE001
            ok, d = False, f"{type(e).__name__}: {e}"
        out.append({"check": name, "ok": bool(ok), "detail": d if isinstance(d, str) else json.dumps(d, ensure_ascii=False, default=str)})
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--db", default=str(ROOT / "data" / "suptracker.duckdb"))
    a = ap.parse_args()
    res = run(a.db, a.real)
    for r in res:
        print("PASS" if r["ok"] else "FAIL", r["check"], "\n      ", r["detail"][:900])
    sys.exit(0 if all(r["ok"] for r in res) else 1)
