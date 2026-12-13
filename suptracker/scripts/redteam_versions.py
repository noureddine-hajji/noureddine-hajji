"""Red team: the serving libraries are pinned and tried weekly (owner, 2026-12-04).

    python scripts/redteam_versions.py [--db PATH] [--checks VS1,VS2]

On 2026-12-04 a floating opentelemetry-api (1.46.0, out that afternoon) made every request of a fresh Vercel build answer 500.
  VS1 requirements.txt and pyproject.toml pin every library exactly (`name==version`, own parsing), the SAME set and versions,
      no duplicate, duckdb 2.0.0 (the warehouse)
  VS2 the pinned set is closed: every requirement of a pinned library (its installed metadata; extras and markers false on
      Python 3.12 left out) is pinned too, and every pinned library is installed at its pin (the suite ran on the pins)
  VS3 scripts/versions.py --smoke finds no problem on the warehouse, and catches a seeded break (/api/version raising, a route
      answering 500, a MUST_200 route answering 404)
  VS4 the weekly workflow: weekly schedule + by hand, never on a pull request or a push, contents read and issues write only, no
      secret, never commits; installs `versions.py --names` (latest, duckdb exact) on Python 3.12, runs --smoke with a report;
      failure opens or comments « Bibliothèques : une mise à jour casserait le site », success closes it and lists the tested
      updates in « Bibliothèques : mises à jour testées »
  VS5 --names: every pin, unpinned, duckdb exact; the report says what breaks or what was tested, empty when nothing to say
  VS6 mutation test: every seeded bug is caught by the check it targets
  VS7 wiring and docs
"""
from __future__ import annotations

import argparse
import os
import re
import sys
import time
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import memoire  # noqa: E402  (A5.3: CLAUDE.md + .claude/rules)
CHECKS = []
WF = REPO / ".github" / "workflows" / "suptracker-versions.yml"
SRC = ROOT / "scripts" / "versions.py"
BREAK = "Bibliothèques : une mise à jour casserait le site"
UPDATES = "Bibliothèques : mises à jour testées"
OWN_PIN = re.compile(r"^([A-Za-z0-9][A-Za-z0-9._-]*)\s*==\s*(\d[\w.+-]*)$")


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


def load(src: str) -> types.ModuleType:
    m = types.ModuleType("versions_under_test")
    m.__file__ = str(SRC)
    exec(compile(src, str(SRC), "exec"), m.__dict__)
    return m


class Ctx:
    def __init__(self, db, **over):
        self.db = db
        self.req = over.get("req", (ROOT / "requirements.txt").read_text())
        self.pyproject = over.get("pyproject", (ROOT / "pyproject.toml").read_text())
        self.wf = over.get("wf", WF.read_text() if WF.exists() else "")
        self.src = over.get("src", SRC.read_text())
        self.readme = (ROOT / "README.md").read_text()
        self.claude = memoire.texte()
        self.durations = (ROOT / "tests" / "durations.json").read_text()
        self.mod = load(self.src)


def own_req(text: str) -> tuple[dict, list]:
    out, bad = {}, []
    for ln in text.splitlines():
        ln = ln.split("#", 1)[0].strip()
        if not ln:
            continue
        m = OWN_PIN.match(ln)
        if not m:
            bad.append(ln)
            continue
        n = re.sub(r"[-_.]+", "-", m.group(1)).lower()
        if n in out:
            bad.append(f"duplicate {n}")
        out[n] = m.group(2)
    return out, bad


def own_pyproject(text: str) -> tuple[dict, list]:
    import tomllib
    deps = tomllib.loads(text)["project"]["dependencies"]
    return own_req("\n".join(deps))


# ------------------------------------------------------------------------------------------------------------- VS1 exact pins
@check("VS1 requirements.txt and pyproject.toml pin every library exactly, the same set")
def vs1(c: Ctx):
    bad = []
    r, rb = own_req(c.req)
    p, pb = own_pyproject(c.pyproject)
    bad += [("requirements.txt not exact", rb)] if rb else []
    bad += [("pyproject.toml not exact", pb)] if pb else []
    if r != p:
        bad.append(("the two files differ", sorted(set(r.items()) ^ set(p.items()))))
    if r.get("duckdb") != "2.0.0":
        bad.append(("duckdb", r.get("duckdb")))
    if len(r) < 5:
        bad.append(("too few pins", r))
    return not bad, f"{len(r)} pins; {len(bad)} problems {bad}"


# ------------------------------------------------------------------------------------------------------------- VS2 closed set
def _req_names(dist) -> list[str]:
    from packaging.requirements import Requirement
    out = []
    for s in dist.requires or []:
        q = Requirement(s)
        if q.marker is not None and not q.marker.evaluate({"python_version": "3.12", "python_full_version": "3.12.0", "extra": ""}):
            continue
        out.append(re.sub(r"[-_.]+", "-", q.name).lower())
    return out


@check("VS2 the pinned set is closed and installed at its pins")
def vs2(c: Ctx):
    from importlib import metadata
    bad = []
    r, _ = own_req(c.req)
    for n, v in sorted(r.items()):
        try:
            d = metadata.distribution(n)
        except metadata.PackageNotFoundError:
            bad.append(("not installed", n))
            continue
        if d.version != v:
            bad.append(("installed at another version", n, d.version, v))
        miss = [x for x in _req_names(d) if x not in r]
        if miss:
            bad.append(("requires an unpinned library", n, miss))
    return not bad, f"{len(bad)} problems {bad}"


# ------------------------------------------------------------------------------------------------------------- VS3 smoke
@check("VS3 the smoke finds nothing on the warehouse and catches a seeded break")
def vs3(c: Ctx):
    from suptracker import api
    bad = []
    t = time.monotonic()   # shown only, never a budget (S6: perf_counter = a timed red team)
    found = c.mod.smoke(c.db)
    if found:
        bad.append(("problems on the warehouse", found[:5]))
    secs = time.monotonic() - t
    seeds = []
    real_commit = api._commit
    def boom():
        raise RuntimeError("seeded")
    api._commit = boom                                   # /api/version raises: a 500
    try:
        got = c.mod.smoke(c.db)
        seeds.append(("version raising", any(g.startswith("/api/version") for g in got)))
    finally:
        api._commit = real_commit
    from fastapi.responses import Response
    for path, status, label in (("/robots.txt", 500, "a route answering 500"), ("/aide", 404, "a MUST_200 route answering 404")):
        route = next(x for x in api.app.routes if getattr(x, "path", None) == path and "GET" in (x.methods or set()))
        ep, call = route.endpoint, route.app
        async def fake(scope, receive, send, _s=status):
            await Response(b"", status_code=_s)(scope, receive, send)
        route.app = fake
        try:
            got = c.mod.smoke(c.db)
            seeds.append((label, any(g.startswith(path) for g in got)))
        finally:
            route.app = call
    missed = [s for s, ok in seeds if not ok]
    if missed:
        bad.append(("seeded breaks not caught", missed))
    return not bad, f"{len(bad)} problems {bad}; smoke {secs:.1f} s"


# ------------------------------------------------------------------------------------------------------------- VS4 workflow
@check("VS4 the weekly workflow tries the latest versions and says it")
def vs4(c: Ctx):
    import yaml
    bad = []
    if not c.wf:
        return False, "no workflow"
    y = yaml.safe_load(c.wf)
    on = y.get(True) or y.get("on") or {}
    if set(on) != {"schedule", "workflow_dispatch"}:
        bad.append(("triggers", sorted(on)))
    crons = [s["cron"] for s in on.get("schedule") or []]
    if len(crons) != 1 or not re.fullmatch(r"\d+ \d+ \* \* [0-6]", crons[0]):
        bad.append(("not once a week", crons))
    if y.get("permissions") != {"contents": "read", "issues": "write"}:
        bad.append(("permissions", y.get("permissions")))
    if "secrets." in c.wf or re.search(r"git (commit|push)|git_push_retry", c.wf):
        bad.append("reads a secret or commits")
    job = next(iter(y["jobs"].values()))
    if not job.get("timeout-minutes"):
        bad.append("no timeout")
    runs = "\n".join(s.get("run", "") for s in job["steps"])
    if "python scripts/versions.py --names" not in runs or "pip install $(" not in runs:
        bad.append("does not install the latest versions of the pinned names")
    if not re.search(r"python scripts/versions\.py --smoke --report \"\$RUNNER_TEMP/report\.md\"", runs):
        bad.append("no smoke with a report")
    if not any((s.get("with") or {}).get("python-version") == "3.12" for s in job["steps"]):
        bad.append("not Python 3.12")
    fail = [s for s in job["steps"] if s.get("if") == "failure()"]
    ok = [s for s in job["steps"] if s.get("if") == "success()"]
    if not fail or BREAK not in fail[0].get("run", "") or "gh issue create" not in fail[0]["run"] or "gh issue comment" not in fail[0]["run"]:
        bad.append("failure does not open or comment the issue")
    if not ok or "gh issue close" not in ok[0].get("run", "") or BREAK not in ok[0]["run"] or UPDATES not in ok[0]["run"]:
        bad.append("success does not close it and list the tested updates")
    return not bad, f"{len(bad)} problems {bad}"


# ------------------------------------------------------------------------------------------------------------- VS5 names, report
@check("VS5 --names unpins every library but duckdb; the report says what breaks or what was tested")
def vs5(c: Ctx):
    import tempfile
    bad = []
    r, _ = own_req(c.req)
    got = c.mod.names(c.mod.req_pins(c.req))
    want = sorted(f"{n}==2.0.0" if n == "duckdb" else n for n in r)
    if sorted(got) != want:
        bad.append(("names", got))
    m = c.mod
    with tempfile.TemporaryDirectory() as d:
        rep = Path(d) / "r.md"
        cases = {}
        for label, problems, diff in (("break", ["/: 500"], [("fastapi", "1", "2")]), ("updates", [], [("fastapi", "1", "2")]),
                                      ("nothing", [], [])):
            saved = (m.smoke, m.compare)
            m.smoke = lambda db=None, _p=problems: list(_p)
            m.compare = lambda pins=None, _d=diff: list(_d)
            try:
                rc = m.main(["--smoke", "--report", str(rep)])
            finally:
                m.smoke, m.compare = saved
            cases[label] = (rc, rep.read_text() if rep.exists() else None)
        if cases["break"][0] != 1 or "ne répond plus" not in (cases["break"][1] or "") or "/: 500" not in cases["break"][1]:
            bad.append(("break", cases["break"]))
        if cases["updates"][0] != 0 or "fastapi" not in (cases["updates"][1] or "") or "demandez à Claude" not in cases["updates"][1]:
            bad.append(("updates", cases["updates"]))
        if cases["nothing"][0] != 0 or cases["nothing"][1] != "":
            bad.append(("nothing to say must be empty (no issue)", cases["nothing"]))
    return not bad, f"{len(bad)} problems {bad}"


# ------------------------------------------------------------------------------------------------------------- VS6 mutation test
def _mut(s: str, old: str, new: str) -> str:
    assert s.count(old) == 1, (old, s.count(old))
    return s.replace(old, new)


def mutants(c: Ctx):
    req, pp, wf, src = c.req, c.pyproject, c.wf, c.src
    yield "VS1", "fastapi floating again", dict(req=_mut(req, "\nfastapi==", "\nfastapi>="), pyproject=_mut(pp, '"fastapi==', '"fastapi>='))
    yield "VS1", "the two files differ", dict(pyproject=_mut(pp, '    "uvicorn==', '    "uvicorn>='))
    yield "VS1", "duckdb moved", dict(req=_mut(req, "duckdb==2.0.0", "duckdb==2.0.1"), pyproject=_mut(pp, "duckdb==2.0.0", "duckdb==2.0.1"))
    otel = re.search(r"\nopentelemetry-api==[^\n]+", req).group(0)
    yield "VS2", "a dependency left floating", dict(req=_mut(req, otel, ""), pyproject=_mut(pp, '    "' + otel.strip() + '",\n', ""))
    yield "VS3", "500 not a problem", dict(src=_mut(src, "if r.status_code >= 500:", "if r.status_code >= 600:"))
    yield "VS3", "MUST_200 not read", dict(src=_mut(src, "if r.status_code != 200 or not r.content:", "if False:"))
    yield "VS3", "seeded routes not asked", dict(src=_mut(src, 'and "{" not in r.path})', 'and r.path.startswith("/api/meta")})'))
    yield "VS4", "runs on pull requests", dict(wf=_mut(wf, "  workflow_dispatch:\n", "  workflow_dispatch:\n  pull_request:\n"))
    yield "VS4", "daily", dict(wf=_mut(wf, '"17 5 * * 1"', '"17 5 * * *"'))
    yield "VS4", "may write the code", dict(wf=_mut(wf, "  contents: read\n", "  contents: write\n"))
    yield "VS4", "pinned install", dict(wf=_mut(wf, "pip install $(python scripts/versions.py --names) httpx", "pip install -r requirements.txt httpx"))
    yield "VS4", "no issue on failure", dict(wf=_mut(wf, 'else gh issue create --repo "$GITHUB_REPOSITORY" --title "$title" --body-file "$body"; fi\n      - name: Close',
                                                 'fi\n      - name: Close'))
    yield "VS5", "duckdb unpinned", dict(src=_mut(src, 'EXACT = ("duckdb",)', "EXACT = ()"))
    yield "VS5", "a report with nothing to say", dict(src=_mut(src, 'vérifie avant la fusion.\\n") if diff else "")', 'vérifie avant la fusion.\\n"))'))
    yield "VS5", "a break exits 0", dict(src=_mut(src, "rc = 1 if bad else 0", "rc = 0"))


@check("VS6 mutation test: every seeded bug is caught by the check it targets")
def vs6(c: Ctx):
    by = {fn.check_name.split()[0]: fn for fn in CHECKS}
    caught, missed = 0, []
    for cid, label, over in mutants(c):
        try:
            m = Ctx(c.db, **over)
            ok, _ = by[cid](m)
        except Exception:  # noqa: BLE001
            ok = False
        if ok:
            missed.append(f"{cid} {label}")
        else:
            caught += 1
    return not missed, f"{caught}/{caught + len(missed)} mutants caught; missed {missed}"


# ------------------------------------------------------------------------------------------------------------- VS7 wiring, docs
@check("VS7 wiring and docs")
def vs7(c: Ctx):
    bad = []
    if '"tests/test_versions.py"' not in c.durations:
        bad.append("test not in durations.json")
    if "suptracker-versions" not in c.readme or "scripts/versions.py" not in c.readme:
        bad.append("README")
    if "suptracker-versions" not in c.claude or "redteam_versions" not in c.claude:
        bad.append("CLAUDE.md")
    return not bad, f"{bad}"


def run(db, checks: set | None = None) -> list[dict]:
    c = Ctx(db)
    out = []
    for fn in CHECKS:
        if checks and fn.check_name.split()[0] not in checks:
            continue
        t0 = time.time()
        try:
            ok, detail = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, detail = False, f"crashed: {type(e).__name__}: {e}"
        out.append({"check": fn.check_name, "ok": bool(ok), "detail": detail, "s": round(time.time() - t0, 1)})
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(ROOT / "data" / "suptracker.duckdb"))
    ap.add_argument("--checks", default="")
    a = ap.parse_args(argv)
    res = run(a.db, set(a.checks.split(",")) - {""} or None)
    for r in res:
        print(("PASS " if r["ok"] else "FAIL ") + r["check"] + f" — {str(r['detail'])[:1500]} ({r['s']} s)")
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    sys.exit(main())
