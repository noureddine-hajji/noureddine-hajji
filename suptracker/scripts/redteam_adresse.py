"""Red team of « a shared answer has one address » (audit 12, lot 2): api._adresse_connue.

AD1 every public API route refuses an unknown, a repeated and an endless parameter: 422, never kept, and nothing is read
AD2 the addresses the site itself writes (app.js, the scripts that warm, watch and load the site) are all accepted
AD3 the pages keep links with utm_source or fbclid; the routes that are never shared keep their own rules
AD4 the route list is the server's own: each /api/ route of the app was looked at, and its shared or private side re-derived from its answer
AD5 mutation test: every seeded bug is caught by the check it targets

    python scripts/redteam_adresse.py [--checks AD1,AD3]
"""
from __future__ import annotations

import argparse
import logging
import os
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import apitext  # noqa: E402  (sprint 8.3: the server, whole)
os.environ.setdefault("SUPTRACKER_ANALYTICS_DIR", tempfile.mkdtemp())
from fastapi.routing import APIRoute  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from suptracker import api, cache  # noqa: E402

FILL = {"cod": "3", "lineage_id": "3", "t": "licence", "g": "droit", "slug": "aide", "met_id": "MET.1", "mid": "1"}


def routes(rs=None) -> list:
    """(path as asked, its GET parameters) of every /api/ route."""
    out = []
    for r in (api.app.routes if rs is None else rs):
        if isinstance(r, APIRoute):
            if r.path.startswith("/api/") and "GET" in r.methods:
                out.append((re.sub(r"\{(\w+)(?::\w+)?\}", lambda m: FILL[m[1]], r.path), [p.alias for p in r.dependant.query_params]))
        elif hasattr(r, "routes"):
            out += routes(r.routes)
    return out


def partagee(path: str) -> bool:
    """Shared, re-derived from the table's text: its own policy sets s-maxage, or the route sets one itself (None)."""
    for pat, pol, _ in cache.POLICY:
        if re.fullmatch(pat, path):
            return pol is None or "s-maxage" in pol
    return False


class Muet:
    """A warehouse that must not be asked."""
    def __init__(self):
        self.lu = 0

    def __call__(self, *a, **k):
        self.lu += 1
        raise RuntimeError("the warehouse was read")


def client() -> TestClient:
    return TestClient(api.app, raise_server_exceptions=False)


def ad1() -> list:
    c, bad, n = client(), [], 0
    garde, muet = api._con, Muet()
    api._con = muet
    try:
        for path, noms in routes():
            if not partagee(path):
                continue
            n += 1
            nom = noms[0] if noms else "x"
            for quoi, q in (("unknown", "x=1"), ("unknown beside a known one", f"{nom}=1&zz=2"), ("repeated", f"{nom}=1&{nom}=2"),
                            ("empty unknown", "x="), ("case", nom.upper() + "=1"), ("endless", f"{nom}=" + "a" * 5000)):
                if quoi == "endless" and not noms:
                    continue
                r = c.get(f"{path}?{q}")
                if r.status_code != 422 or r.headers.get("cache-control") != "no-store":
                    bad.append((path, quoi, r.status_code, r.headers.get("cache-control")))
    finally:
        api._con = garde
    if muet.lu:
        bad.append(("reads before the refusal", muet.lu))
    return bad + ([] if n >= 30 else [("too few public routes", n)])


def ecrites() -> dict:
    """{path pattern: names of parameters} of the literal addresses in the page and the scripts that ask the live site."""
    out = {}
    files = [ROOT / "suptracker/static/app.js", *(ROOT / "scripts" / f"{n}.py" for n in ("charge", "chauffe", "monitor"))]
    for f in files:
        for m in re.finditer(r"/api/[\w./-]*(?:\$?\{[^}]*\}[\w./-]*)*\?[^`\"'\s]*", f.read_text(encoding="utf-8")):
            path, q = m[0].split("?", 1)
            path = re.sub(r"\$?\{[^}]*\}", "3", path)
            out.setdefault(path, set()).update(re.findall(r"(?:^|&)([A-Za-z_]\w*)=", re.sub(r"\$?\{[^}]*\}", "v", q)))
    return out


def ad2() -> list:
    bad, vues = [], ecrites()
    connues = {p: set(n) for p, n in routes()}
    for path, noms in vues.items():
        if path in connues and partagee(path) and noms - connues[path]:
            bad.append((path, "the site writes a parameter the route refuses", sorted(noms - connues[path])))
    for need in ("/api/carte/couche", "/api/journey/stage1", "/api/journey/stage2", "/api/carte/zones"):
        if not vues.get(need):
            bad.append((need, "no address read"))
    c = client()
    for u in ("/api/meta", "/api/formation/3", "/api/formation/3?session=2025", "/api/carte/couche?partie=base", "/api/carte/couche?partie=details",
              "/api/journey/stage1?spe1=MATHS&spe2=SES", "/api/journey/stage1?serie=bt",
              "/api/journey/stage2?spe1=MATHS&spe2=SES&mention=ab&type=licence%20sciences%20juridiques&academie="):
        r = c.get(u)
        if r.status_code != 200:
            bad.append((u, r.status_code))
    return bad


def ad3() -> list:
    c, bad = client(), []
    for u in ("/?utm_source=lycee", "/formation/3?utm_source=a&fbclid=b", "/kit?x=1", "/diplomes?utm_medium=mail", "/static/app.js?v=1&x=2"):
        if c.get(u).status_code != 200:
            bad.append((u, c.get(u).status_code))
    for u in ("/api/version?x=1", "/api/compare?ids=3&x=1", "/healthz?x=1"):
        r = c.get(u)
        if r.status_code != 200:
            bad.append((u, r.status_code))
    if c.get("/api/nexiste?x=1").status_code != 404:
        bad.append("an unknown route is no longer a 404")
    return bad


def ad4() -> list:
    c, bad = client(), []
    for path, noms in routes():
        if noms:
            continue
        r = c.get(path)
        if r.status_code == 200 and ("public" in (r.headers.get("cache-control") or "")) != partagee(path):
            bad.append((path, r.headers.get("cache-control")))
    return bad


CHECKS = {"AD1": (ad1, "every public route refuses an address it does not know, before any read"),
          "AD2": (ad2, "the site's own addresses are accepted"),
          "AD3": (ad3, "pages and private routes unchanged"),
          "AD4": (ad4, "shared or private, as the answer says")}


def mutants():
    src = apitext.API.read_text(encoding="utf-8")
    deb = src.index("async def _adresse_connue"); corps = src[deb:src.index("\n\n\n", deb)]

    def m(a, b):
        assert corps.count(a) == 1, a
        return corps.replace(a, b)
    yield "AD1", "unknown accepted", m("set(noms) - connus or ", "")
    yield "AD1", "repeated accepted", m(" or len(noms) != len(set(noms))", "")
    yield "AD1", "endless accepted", m("len(v) > VALEUR_MAX", "len(v) > 10 ** 6")
    yield "AD1", "the first parameter only", m("set(noms) - connus", "set(noms[:1]) - connus")
    yield "AD1", "a route with its own policy forgotten", m("(CACHE.policy(path) or (CACHE.NO_STORE,))[0] == CACHE.NO_STORE",
                                                            "(CACHE.policy(path) or (CACHE.NO_STORE,))[0] != CACHE.PUBLIC")
    yield "AD1", "the refusal may be kept", m('"paramètre inconnu ou répété", headers={"Cache-Control": CACHE.NO_STORE}', '"paramètre inconnu ou répété"')
    yield "AD1", "an empty parameter let through", m("request.query_params.multi_items()", "[(k, v) for k, v in request.query_params.multi_items() if v]")
    yield "AD2", "a short bound", m("len(v) > VALEUR_MAX", "len(v) > 20")
    yield "AD3", "pages refused too", m('not path.startswith("/api/") or ', "")
    yield "AD3", "private routes refused too", m("(CACHE.policy(path) or (CACHE.NO_STORE,))[0] == CACHE.NO_STORE", "False")


def ad5() -> list:
    bad, garde = [], api._adresse_connue.__code__
    if any(CHECKS[k][0]() for k in ("AD1", "AD2", "AD3")):
        return ["the unmutated code fails: mutants not counted"]
    for cible, nom, code in mutants():
        ns = dict(vars(api))
        exec(compile(code, "mutant", "exec"), ns)      # noqa: S102 - our own source, one line changed
        api._adresse_connue.__code__ = ns["_adresse_connue"].__code__
        try:
            if not CHECKS[cible][0]():
                bad.append((cible, nom, "missed"))
        finally:
            api._adresse_connue.__code__ = garde
    return bad


CHECKS["AD5"] = (ad5, "every seeded bug is caught")


def run(only=None) -> list:
    out = []
    logging.disable(logging.CRITICAL)       # the mutants make the server fail on purpose
    for k, (fn, nom) in CHECKS.items():
        if only and k not in only:
            continue
        try:
            bad = fn()
        except Exception as e:  # noqa: BLE001
            bad = [f"error {type(e).__name__}: {e}"]
        out.append({"check": f"{k} {nom}", "ok": not bad, "detail": f"{len(bad)} problems {bad[:6]}"})
        print(("PASS " if not bad else "FAIL ") + out[-1]["check"] + " - " + out[-1]["detail"])
    logging.disable(logging.NOTSET)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--checks")
    a = ap.parse_args()
    sys.exit(0 if all(r["ok"] for r in run(set(a.checks.split(",")) if a.checks else None)) else 1)
