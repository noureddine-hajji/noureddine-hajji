"""The serving libraries, pinned and checked (owner, 2026-12-04).

    python scripts/versions.py --names                 # the pinned names, unpinned (duckdb stays exact): what a fresh install would take
    python scripts/versions.py --smoke [--db PATH]     # the app answers: every parameter-less GET route below 500, the key ones 200
    python scripts/versions.py --compare               # pinned vs installed versions (the weekly check's summary)

On 2026-12-04 opentelemetry-api 1.46.0 came out at 17:20 UTC and a fresh Vercel build answered every request with a 500 (FastAPI
0.165's telemetry calls its changed get_logger()): requirements.txt only bounded FastAPI from below. Since then requirements.txt and
pyproject.toml pin EVERY library the server installs, exactly, the same in both files (red team VS1-VS2), so a build installs what the
test suite ran. The weekly workflow suptracker-versions.yml installs the LATEST versions in a fresh environment and runs --smoke on the
committed warehouse: a library that would break the site opens the issue « Bibliothèques : une mise à jour casserait le site » before
anyone bumps a pin; when it is green and newer versions exist, the issue « Bibliothèques : mises à jour testées » lists them (a pin is
changed only by a pull request, whose full suite then runs on the new versions).
"""
from __future__ import annotations

import argparse
import re
import sys
import time
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

REQ = ROOT / "requirements.txt"
PYPROJECT = ROOT / "pyproject.toml"
EXACT = ("duckdb",)                       # the warehouse file must be read by the version that wrote it: never unpinned
PIN = re.compile(r"^([A-Za-z0-9][A-Za-z0-9._-]*)==([0-9][A-Za-z0-9.+-]*)$")
# routes that must answer 200 with a body, on any warehouse (the Vercel preview check's own list, apercu.py, reads the same)
MUST_200 = ("/readyz", "/api/version", "/api/meta", "/", "/api/search?q=licence", "/api/carte/couche", "/api/calendrier",
            "/aide", "/sitemap.xml")


def norm(name: str) -> str:
    """PEP 503 name: lower case, runs of - _ . as one -."""
    return re.sub(r"[-_.]+", "-", name).lower()


def lines(text: str) -> list[str]:
    return [ln.split("#", 1)[0].strip() for ln in text.splitlines() if ln.split("#", 1)[0].strip()]


def req_pins(text: str | None = None) -> dict[str, str]:
    """requirements.txt as {name: version}; a line that is not `name==version` raises (VS1)."""
    out = {}
    for ln in lines(REQ.read_text() if text is None else text):
        m = PIN.match(ln)
        if not m:
            raise ValueError(f"not an exact pin: {ln!r}")
        out[norm(m.group(1))] = m.group(2)
    return out


def pyproject_pins(text: str | None = None) -> dict[str, str]:
    """pyproject.toml's [project] dependencies as {name: version}; a non-exact entry raises."""
    import tomllib
    deps = tomllib.loads(PYPROJECT.read_text() if text is None else text)["project"]["dependencies"]
    out = {}
    for d in deps:
        m = PIN.match(d.replace(" ", ""))
        if not m:
            raise ValueError(f"not an exact pin: {d!r}")
        out[norm(m.group(1))] = m.group(2)
    return out


def names(pins: dict[str, str] | None = None) -> list[str]:
    """What the weekly check installs: every pinned library at its LATEST version, duckdb exact."""
    pins = req_pins() if pins is None else pins
    return [f"{n}=={v}" if n in EXACT else n for n, v in sorted(pins.items())]


def installed() -> dict[str, str]:
    return {norm(d.metadata["Name"]): d.version for d in metadata.distributions()}


def compare(pins: dict[str, str] | None = None) -> list[tuple[str, str, str | None]]:
    """(name, pinned, installed) for every pin whose installed version differs."""
    pins = req_pins() if pins is None else pins
    inst = installed()
    return [(n, v, inst.get(n)) for n, v in sorted(pins.items()) if inst.get(n) != v]


def smoke(db: str | None = None) -> list[str]:
    """Problems found by asking the app every parameter-less GET route (none may answer >= 500) and MUST_200 (200, a body)."""
    import os
    if db:
        os.environ["SUPTRACKER_DB"] = str(db)
    # the dashboard routes answer 503 « désactivé » without a token (by design): a dummy token makes them answer 401 instead
    os.environ.setdefault("SUPTRACKER_STATS_TOKEN", "demo-smoke-token-0000")
    from fastapi.testclient import TestClient
    from suptracker import api
    bad = []
    with TestClient(api.app, raise_server_exceptions=False) as c:
        paths = sorted({r.path for r in api.app.routes if "GET" in (getattr(r, "methods", None) or set()) and "{" not in r.path})
        for p in paths:
            t = time.perf_counter()
            try:
                r = c.get(p, headers={"DNT": "1"})
            except Exception as e:  # noqa: BLE001
                bad.append(f"{p}: {type(e).__name__}: {str(e)[:200]}")
                continue
            if r.status_code >= 500:
                bad.append(f"{p}: {r.status_code} ({time.perf_counter() - t:.1f} s) {r.text[:200]!r}")
        for p in MUST_200:
            r = c.get(p, headers={"DNT": "1"})
            if r.status_code != 200 or not r.content:
                bad.append(f"{p}: {r.status_code}, {len(r.content)} bytes (200 with a body expected)")
    return bad


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--names", action="store_true")
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--compare", action="store_true")
    ap.add_argument("--db")
    ap.add_argument("--report", help="write the problems (French, markdown) here")
    ap.add_argument("--summary", help="append the versions table here (GITHUB_STEP_SUMMARY)")
    a = ap.parse_args(argv)
    if a.names:
        print(" ".join(names()))
        return 0
    rc = 0
    diff = compare()
    table = ["| Bibliothèque | Version figée | Version testée |", "|---|---|---|"] + [f"| {n} | {v} | {i or 'absente'} |" for n, v, i in diff]
    if a.compare or a.summary:
        text = "\n".join(table) if diff else "Aucune version plus récente : les versions figées sont les dernières."
        print(text)
        if a.summary:
            with open(a.summary, "a") as f:
                f.write("## Versions\n\n" + text + "\n")
    if a.smoke:
        bad = smoke(a.db)
        for b in bad:
            print("PROBLEM", b)
        if a.report:
            Path(a.report).write_text(
                ("Avec les dernières versions des bibliothèques, le site ne répond plus correctement :\n\n"
                 + "\n".join(f"- {b}" for b in bad) + "\n\n" + "\n".join(table) + "\n\nNe changez pas les versions figées "
                 "(requirements.txt et pyproject.toml) tant que ce problème n'est pas corrigé.\n") if bad else
                ("Les dernières versions des bibliothèques ont été testées : le site répond.\n\n" + "\n".join(table) + "\n\n"
                 "Pour les adopter, demandez à Claude de mettre à jour les versions figées : la suite complète des tests les "
                 "vérifie avant la fusion.\n") if diff else "")
        rc = 1 if bad else 0
        print("smoke", "FAILED" if bad else "ok", f"({len(bad)} problems)")
    return rc


if __name__ == "__main__":
    sys.exit(main())
