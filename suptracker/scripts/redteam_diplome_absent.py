#!/usr/bin/env python3
"""Red team: a diploma missing from the data no longer breaks a page (PR 17.1, 1 January 2027).

On 30 December 2026 the newest map was lost: data/apres/paires.csv named « Licence / Professorat des Ecoles », the data did not, and the whole page
« Quels métiers après chaque parcours ? » answered 500, while every check stayed green.

DA1 apres.py on a crafted warehouse: a diploma found nowhere is left out and named in the server's log; one that only the search page lists (an
    apprenticeship) keeps its line and its count; the others do not move; a healthy warehouse writes nothing; all of them lost, the page opens
DA2 (--real) the failure redone by SQL on two copies of the warehouse, without that licence, then without the newest map: both addresses answer 200
    through the site itself. What must be missing is written by hand, and read again between the reviewed table and the lines served
DA3 scripts/apercu.py, every address of chauffe.WARM in turn: an error 500 or more refuses the version, on any of them; a 404, a slow answer or no
    answer in time does not; the ones without an answer are named
DA4 the same from the files the production workflow keeps, alone in a folder, against a local server: an error 500, then an answer too slow
DA5 (--real) the failure replayed: with the old KeyError the check refuses the version and names both addresses; with the diploma missing it passes
DA6 wiring, and mutants, in memory
DA7 no answer of a broken copy stays in memory for the next test of the same process
Usage: python scripts/redteam_diplome_absent.py [--real]"""
from __future__ import annotations

import argparse
import ast
import contextlib
import csv
import http.client
import http.server
import json
import logging
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import types
import urllib.error
from itertools import accumulate
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
from redteam_apres import module  # noqa: E402

DB = ROOT / "data" / "suptracker.duckdb"
FILES = {"apres": ROOT / "suptracker" / "apres.py", "apercu": ROOT / "scripts" / "apercu.py", "chauffe": ROOT / "scripts" / "chauffe.py",
         "deploy": ROOT.parent / ".github" / "workflows" / "suptracker-deploiement.yml"}
LPE, LPS = ("Licence", "Professorat des Ecoles"), ("Licence Portail Santé (LPS)", None)      # without an accent, as the table writes it
APRES = ("/api/metiers-apres", "/api/metiers-apres/codes")


@contextlib.contextmanager
def journal():
    """What the server's log receives."""
    lignes, log = [], logging.getLogger("suptracker")
    h = logging.Handler()
    h.emit = lambda r: lignes.append((r.levelname, r.getMessage()))
    log.addHandler(h)
    try:
        yield lignes
    finally:
        log.removeHandler(h)


def nommes(lignes: list) -> list:
    return sorted(m.split(": ", 1)[1].split(" is not in the data")[0] for n, m in lignes if n == "ERROR" and m.startswith("jobs after a diploma: "))


# ------------------------------------------------------------------ DA1
DROIT, FROID, PIEGE, SEUL = ("Licence", "Droit"), ("BTS - BTSA - BTSM", "Froid"), ("Licence", "100 %s <b>"), ("DCG", None)


def fabrique(src: str, familles: dict, recherche: dict, table: list):
    """apres.py on a hand-made warehouse: `familles` (the routes' diplomas), `recherche` (the search page's) and the reviewed table."""
    ap = module(src)
    con = NS(execute=lambda sql: NS(fetchall=lambda: [(f"MET.{i}", 3) for i in range(1, 5)] if "niveau_rang" in sql else [("MET.4",)] if "'postbac'" in sql else []))
    ap.MT = NS(catalogue=lambda c: {"rows": [["MET.1", "", "bac + 3", 0, 0, [], "Juriste", ""], ["MET.2", "", "bac + 3", 0, 0, [], "Frigoriste", ""], ["MET.3", "", "bac + 3", 0, 0, [], "Sans parcours", ""],
                                           ["MET.4", "", "bac + 9", 0, 0, [], "Psychiatre", ""]]})
    ap.PA = NS(ON=NS(_has=lambda *a: True), carte_codes=lambda c: ({}, None))
    ap.IN = NS(_familles=lambda c: ({}, {f: {"n_formations": n} for f, n in familles.items()}, {}, {}), type_link=lambda d: f"/{d}")
    ap.D = NS(_cat=lambda c: {"pages": {}})
    ap.EM = NS(for_metier=lambda m: None, dates=dict)
    ap._formations = lambda c: recherche
    ap.paires, ap.acces = (lambda: {(*f, m): ("direct", "") for f, m in table}), dict
    return ap._build(con)


def da1(s: dict) -> list:
    bad = []
    table = [(DROIT, "MET.1"), (LPE, "MET.1"), (FROID, "MET.2"), (PIEGE, "MET.2"), (SEUL, "MET.1")]
    tous = {DROIT: 7, LPE: 5, PIEGE: 2, SEUL: 3}
    for nom, familles, recherche, lignes, perdus in (
            ("healthy", tous, {FROID: {1, 2, 3, 4}}, {DROIT: 7, LPE: 5, FROID: 4, PIEGE: 2, SEUL: 3}, []),
            ("the licence lost", {k: n for k, n in tous.items() if k != LPE}, {FROID: {1, 2, 3, 4}}, {DROIT: 7, FROID: 4, PIEGE: 2, SEUL: 3}, ["Licence / Professorat des Ecoles"]),
            ("a name full of traps, and a whole type", {DROIT: 7, LPE: 5}, {FROID: {1, 2, 3, 4}}, {DROIT: 7, LPE: 5, FROID: 4}, ["DCG", "Licence / 100 %s <b>"]),
            ("everything lost", {}, {}, {}, ["BTS - BTSA - BTSM / Froid", "DCG", "Licence / 100 %s <b>", "Licence / Droit", "Licence / Professorat des Ecoles"])):
        with journal() as log:
            p = fabrique(s["apres"], familles, recherche, table)
        vus = {(f[0], g): f[3] for f in p["familles"] for g in f[1] or [None]}
        if vus != lignes or nommes(log) != perdus or sorted(p["metiers"]) != (["MET.1", "MET.2"] if lignes else []) + ["MET.3"]:          # MET.4: linked by Onisep, its route lost
            bad.append((nom, vus, nommes(log), sorted(p["metiers"])))
    return bad


# ------------------------------------------------------------------ DA2, DA5
def copies(d: Path) -> dict:
    """{name: (copy of the warehouse, the diplomas it must miss, by hand)}, made by SQL alone."""
    import duckdb
    out = {}
    for nom, ou, perdus in (("lpe", "WHERE regexp_matches(strip_accents(lower(nom_long)), '^licence - (.* - licence )?professorat des ecoles')", {LPE}), ("carte", "", {LPE, LPS})):
        out[nom] = (d / f"{nom}.duckdb", perdus)
        shutil.copy(DB, out[nom][0])
        with duckdb.connect(str(out[nom][0])) as con:
            n = con.execute(f"DELETE FROM core.carto_nouvelle {ou}").fetchone()[0]
            con.execute("DELETE FROM meta.build WHERE key = 'corps_stamp'")      # no longer the stamped warehouse: the caches are kept by stamp
        assert n > 50, f"{nom}: {n} formations deleted, the failure is not redone"
    return out


def relus() -> set:
    """The diplomas the reviewed table gives a job to, read here from the file."""
    with open(ROOT / "data" / "apres" / "paires.csv", encoding="utf-8", newline="") as f:
        return {(r["diplome"], r["groupe"] or None) for r in csv.DictReader(f) if r["etape"]}


def servi(db: Path) -> tuple[list, dict, list, set]:
    """(statuses, {diploma: [count, steps, precisions, formation codes]}, the log, the jobs said without any route) of the site itself on a warehouse."""
    from redteam_apercu import app_fetch
    with app_fetch(db) as f, journal() as log:
        r = [f("", p, 60) for p in APRES]
    st = [x[0] for x in r]
    if st != [200, 200]:
        return st, {}, log, set()
    p = json.loads(r[0][2])
    avec = {m for x in p["familles"] for _k, ms in x[4] for m in ms}
    lignes = zip(p["familles"], json.loads(r[1][2])["lignes"], strict=True)          # the same diplomas in both answers
    return st, {(x[0], g): [x[3], x[4], x[5], set(accumulate(c))] for x, c in lignes for g in x[1] or [None]}, log, {m for m, x in p["metiers"].items() if m not in avec and not x[6]}


def da2(c: dict) -> list:
    bad, ecoles = [], "Écoles de commerce et de management"          # one entry of the table, three diplomas on the page
    _st, sain, log, _sans = servi(DB)
    table = {f for f in relus() if f[0] != ecoles}
    if table - set(sain) or nommes(log):
        bad.append(("the real warehouse", sorted(table - set(sain), key=str), nommes(log)))
    for nom, (db, perdus) in c.items():
        st, vus, log, sans = servi(db)
        if sans:                                         # every job without a route has its access sentence in the healthy warehouse: these lost theirs
            bad.append((nom, "« l'Onisep ne relie aucun parcours » said of a job it links", sorted(sans)))
        if st != [200, 200] or table - set(vus) != perdus or nommes(log) != sorted(" / ".join(x for x in f if x) for f in perdus):
            bad.append((nom, st, sorted(table - set(vus), key=str)[:4], nommes(log)))
        # no other line moved, but for the double diplomas deleted with the licence, which the search page files elsewhere (one, under CUPGE)
        bouge = [f for f, x in sain.items() if f != LPE and (f not in vus or vus[f][1:3] != x[1:3] or not x[0] - 3 <= vus[f][0] <= x[0] or not vus[f][3] <= x[3] or len(x[3] - vus[f][3]) > 3)]
        if nom == "lpe" and (bouge or len(vus) != len(sain) - 1):
            bad.append((nom, "another line moved", bouge[:4]))
    return bad


def da5(s: dict, c: dict) -> list:
    from redteam_apercu import app_fetch

    from suptracker import apres
    A, bad, vrai = charge(s), [], apres._build

    def casse(con):
        raise KeyError(LPE)
    for nom, build, code in (("the old failure", casse, 1), ("the diploma missing", vrai, 0)):
        apres._build = build
        apres._PAYLOAD.clear(), apres._CODES.clear()
        try:
            with app_fetch(c["lpe"][0], "abcdef0") as f:
                got, res = A.run("https://x.vercel.app", "abcdef0", "", False, fetch=f)
        finally:
            apres._build = vrai
            A.monitor.EXTRA.clear()
            A.monitor.ONLY_SAME_ORIGIN = False
        rouges = [(n, d) for n, ok, d in res if not ok]
        want = [("réponses préchauffées", ", ".join(f"erreur 500 sur {p}" for p in APRES))] if code else []
        if got != code or rouges != want:
            bad.append((nom, got, rouges[:3]))
    return bad


# ------------------------------------------------------------------ DA3
def charge(s: dict):
    """apercu.py as written in `s`, reading the addresses of chauffe.py as written in `s`."""
    mods = {}
    for n in ("chauffe", "apercu"):
        mods[n] = types.ModuleType(n)
        mods[n].__file__ = str(FILES[n])
        exec(compile(s[n], n, "exec"), mods[n].__dict__)
    mods["apercu"].chauffe = mods["chauffe"]
    return mods["apercu"]


def adresses(s: dict) -> list:
    return next(ast.literal_eval(n.value) for n in ast.parse(s["chauffe"]).body if isinstance(n, ast.Assign) and n.targets[0].id == "WARM")


def da3(s: dict) -> list:
    A, bad, url = charge(s), [], "https://x.vercel.app"
    warm, vrai = list(adresses(s)), A.monitor.checks
    if len(warm) < 15 or not set(APRES) <= set(warm):
        bad.append(("the addresses", warm))
    A.monitor.checks = lambda *a, **k: [("readyz", True, "")]

    def joue(p: str, rep, autres: dict | None = None):
        vus = []

        def fetch(base, path, timeout, body=None):
            vus.append((base, path, timeout))
            r = ({p: rep} | (autres or {})).get(path, (200, 0.1))
            if isinstance(r, Exception):
                raise r
            st, secondes = r
            return st, {}, b'{"commit": "abc"}', secondes
        code, res = A.run(url, None, "", False, fetch=fetch)
        return code, next((d for n, _ok, d in res if n == "réponses préchauffées"), ""), vus
    try:
        for p in warm:
            code, dit, vus = joue(p, (500, 0.1))
            if code != 1 or f"erreur 500 sur {p}" not in dit:
                bad.append(("an error 500 accepted", p, code, dit))
            if [v[1] for v in vus if v[1] in warm] != warm or {v[0] for v in vus} != {url} or not all(v[2] and 20 <= v[2] <= 60 for v in vus if v[1] in warm):
                bad.append(("not every address, once, on the version itself", vus[-3:]))
        for rep, code in (((502, 1), 1), ((503, 1), 1), ((504, 30), 1), ((200, 59), 0), ((404, 1), 0), ((429, 1), 0), ((304, 1), 0), (TimeoutError("timed out"), 0),
                          (urllib.error.URLError(TimeoutError("_ssl.c: the handshake timed out")), 0)):
            got, dit, _v = joue(APRES[0], rep)
            if got != code or (isinstance(rep, OSError) and APRES[0] not in dit) or (code == 0 and "aucune erreur 500" not in dit):
                bad.append((repr(rep), got, dit))
        # the two rules together: the slow address does not hide the error 500 met after it, on the last one
        code, dit, vus = joue(warm[0], TimeoutError("timed out"), {warm[-1]: (500, 0.1)})
        if code != 1 or f"erreur 500 sur {warm[-1]}" not in dit or not dit.endswith(f"ne bloque pas : {warm[0]}") or [v[1] for v in vus if v[1] in warm] != warm:
            bad.append(("a slow address, then an error 500", code, dit))
        for e in (ConnectionResetError("reset"), http.client.RemoteDisconnected("closed"), http.client.IncompleteRead(b""),
                  urllib.error.URLError(ConnectionRefusedError("refused"))):
            code, dit, vus = joue(APRES[0], e)
            if code != 1 or f"{type(e).__name__} sur {APRES[0]}" not in dit or "ne bloque pas" in dit or [v[1] for v in vus if v[1] in warm] != warm:
                bad.append(("a cut connection", code, dit))
    finally:
        A.monitor.checks = vrai
        A.monitor.EXTRA.clear()
        A.monitor.ONLY_SAME_ORIGIN = False
    return bad


# ------------------------------------------------------------------ DA4
def da4(s: dict) -> list:
    """The step of the production workflow: only the files it keeps, before it deletes scripts/."""
    garde = re.findall(r'cp scripts/(\w+\.py) "\$RUNNER_TEMP/\1"', s["deploy"][:s["deploy"].index("bundle.py --elaguer")])
    etat, bad = {}, []

    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            if self.path == APRES[0]:
                time.sleep(etat["dort"])
            with contextlib.suppress(OSError):                            # the slow answer: nobody waits for it any more
                self.send_response(etat["code"] if self.path == APRES[0] else 200)
                self.send_header("Content-Length", "2")
                self.end_headers()
                self.wfile.write(b"{}")
        do_POST = do_GET
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        with tempfile.TemporaryDirectory() as d:
            for f in garde:
                src = s.get(f[:-3]) or (ROOT / "scripts" / f).read_text(encoding="utf-8")
                (Path(d) / f).write_text(src.replace("WARM_TIMEOUT = 30", "WARM_TIMEOUT = 1"), encoding="utf-8")
            for code, dort, want in ((500, 0, "**ÉCHEC** réponses préchauffées : erreur 500 sur /api/metiers-apres"), (200, 2.5, "ok réponses préchauffées : aucune erreur 500"), (200, 0, "ok réponses préchauffées : aucune erreur 500")):
                etat.update(code=code, dort=dort)
                r = subprocess.run([sys.executable, str(Path(d) / "apercu.py"), f"http://127.0.0.1:{srv.server_address[1]}", "--local", "--no-browser"], cwd=d, capture_output=True, text=True, timeout=90)
                if f"- {want}" not in r.stdout or ("ne bloque pas : /api/metiers-apres" in r.stdout) != bool(dort):
                    bad.append((code, dort, (r.stderr or r.stdout)[-300:]))
    finally:
        srv.shutdown()
    return bad


# ------------------------------------------------------------------ DA6
MUTANTS = [
    ("apres", "the loss told nowhere", '        logging.getLogger("suptracker").error("jobs after a diploma: %s is not in the data, left out of the page", " / ".join(x for x in f if x))\n', "", da1),
    ("apres", "a diploma the search page lists left out", "if f not in frows and f not in forms]", "if f not in frows]", da1),
    ("apres", "the diplomas with a mention left out", "if f not in frows and f not in forms]", "if f not in forms]", da1),
    ("apres", "a line for a diploma that does not exist", "        del fam[f]\n", "", da1),
    ("apres", "the page broken by an apprenticeship", ' for g in fs if g[0] in frows)', " for g in fs)", da1),
    ("apercu", "a slow page refuses the version", "slow.append(path)\n", "bad.append(path)\n", da3),
    ("apercu", "a slow page refused as a cut connection", "TimeoutError):", "KeyError):", da3),
    ("apercu", "a connection that times out refused", 'getattr(e, "reason", e)', "e", da3),
    ("apercu", "the check stopped at the first slow page", "                slow.append(path)\n", "                slow.append(path)\n                break\n", da3),
    ("apercu", "a slow page hides the error", '"réponses préchauffées", not bad,', '"réponses préchauffées", bool(slow) or not bad,', da3),
    ("apercu", "a cut connection called slow", "TimeoutError):", "Exception):", da3),
    ("apercu", "a wait of one second", "WARM_TIMEOUT = 30", "WARM_TIMEOUT = 1", da3),
    ("apres", "« aucun parcours » said of a job whose diploma is missing", "{m for f in absents for m in fam[f]} | ", "", da1),
    ("apres", "« aucun parcours » said of a job whose route is lost", " | {m for (m,) in con.execute(\"SELECT met_id FROM core.parcours_metier WHERE statut = 'postbac'\").fetchall()}", "", da1),
    ("apercu", "a slow page named nowhere", "ce qui ne bloque pas : {', '.join(slow)}", "ce qui ne bloque pas", da3),
    ("apercu", "an error 500 accepted", "if st >= 500:", "if st > 500:", da3),
    ("apercu", "a 504 accepted", "if st >= 500:", "if st == 500:", da3),
    ("apercu", "a 404 refused", "if st >= 500:", "if st >= 400:", da3),
    ("apercu", "the error read and passed over", '"réponses préchauffées", not bad,', '"réponses préchauffées", True,', da3),
    ("apercu", "the addresses never asked", "    res.append(warm_check(url, fetch))\n", "", da3),
    ("apercu", "the first address alone", "for path in chauffe.WARM:", "for path in chauffe.WARM[:1]:", da3),
    ("chauffe", "the page of 30 December asked no more", '        "/api/metiers-apres", "/api/metiers-apres/codes",\n', "", da3),
    ("chauffe", "a script the workflow does not keep", "import argparse\n", "import argparse\nimport vitesse_live\n", da4),
    ("deploy", "the addresses not kept: no version would go online", '          cp scripts/chauffe.py "$RUNNER_TEMP/chauffe.py"', "          true", da4),
]


def da6(s: dict) -> list:
    bad = []
    if '"tests/test_diplome_absent.py"' not in (ROOT / "tests" / "durations.json").read_text(encoding="utf-8") or "redteam_diplome_absent.py" not in (ROOT / "README.md").read_text(encoding="utf-8"):
        bad.append("README or the CI duration missing")
    for quoi, nom, a, b, garde in MUTANTS:
        if s[quoi].count(a) != 1:
            bad.append((nom, f"anchor ×{s[quoi].count(a)}"))
            continue
        try:
            pris = bool(garde({**s, quoi: s[quoi].replace(a, b)}))
        except Exception:  # noqa: BLE001 - a crash is a catch
            pris = True
        if not pris:
            bad.append((nom, "missed"))
    return bad


def run(real: bool = False) -> list[dict]:
    s, out = {k: f.read_text(encoding="utf-8") for k, f in FILES.items()}, []

    def add(name, bad, detail=""):
        out.append({"check": name, "ok": not bad, "detail": f"{detail} {bad[:3] if bad else ''}".strip()})
    add("DA1 a diploma found nowhere is left out and told", da1(s), "4 crafted warehouses")
    add("DA3 an error 500 on a warmed address refuses the version, a slow one does not", da3(s), f"{len(adresses(s))} addresses")
    add("DA4 the same with the files the workflow keeps", da4(s), "an error 500, a slow answer, a good one")
    if real:
        with tempfile.TemporaryDirectory() as d:
            c = copies(Path(d))
            add("DA2 the failure redone on two copies of the warehouse", da2(c), "without the licence, without the newest map")
            add("DA5 the failure replayed before a release", da5(s, c), "refused, then accepted")
    add("DA6 wiring and mutants", da6(s), f"{len(MUTANTS)} tried")
    return out


def main(argv=None) -> int:
    a = argparse.ArgumentParser()
    a.add_argument("--real", action="store_true")
    a = a.parse_args(argv)
    from suptracker import precomp as PC
    PC._CORPS.clear()
    if a.real and not DB.is_file():
        print("SKIP --real: no warehouse")
        a.real = False
    res = run(a.real)
    vides = [nom for (_st, nom), corps in PC._CORPS.items() if corps is None]
    res.append({"check": "DA7 nothing of a broken copy stays for the next test of the same process", "ok": not vides, "detail": str(vides)})
    for r in res:
        print("PASS" if r["ok"] else "FAIL", r["check"], "|", r["detail"][:1800])
    print(f"{sum(r['ok'] for r in res)}/{len(res)} checks passed")
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    sys.exit(main())
