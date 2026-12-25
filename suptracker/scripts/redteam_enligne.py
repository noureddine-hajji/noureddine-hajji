"""Red team, the live site after each release and every day (sprint « fiabilité et vitesse », PR B, parts C and D, owner
2026-11-30): scripts/chauffe.py, scripts/vitesse_live.py and .github/workflows/suptracker-enligne.yml.

    python scripts/redteam_enligne.py [--db data/suptracker.duckdb] [--real]

  EL1 the warm list: every path is a GET route of the app whose policy lets the CDN keep it (s-maxage), never a route that
      records an event or carries a list; it holds the heavy answers the first screens load (meta, the map's layer and its
      details, the absent list, reconnaissance, jobs, calendar)
  EL2 warming the app itself (real warehouse): every answer 200 and keepable, both browsers' encodings asked, the page's
      versioned assets found and asked; on a Vercel-like CDN a MISS then HIT passes, an answer never kept fails, a 500 fails
  EL3 the live phone check: red team VT6's own program and budgets (imported, never copied), its context made invisible to
      the audience (a user agent analytics.is_bot catches, DNT, navigator.doNotTrack, every /api/e aborted); only an https
      domain accepted; a page is slow only when every try missed its budget; a JavaScript error fails
  EL4 the workflow: production deployments, every day and by hand only; production only for Vercel's event; read + issues;
      the address from the repository variable through env, never in a shell line; warming only after a deployment and never
      failing the run; the issue « Site lent sur téléphone » opened / commented on failure, closed when fast again; the
      pinned Playwright and runner image
  EL5 the reports (French, for the owner): failures first, what to do on a failure, no tutoiement
  EL6 mutation test: every seeded bug is caught
  EL7 wiring: test file, CI duration, README section, CLAUDE.md rule
"""
from __future__ import annotations

import argparse
import contextlib
import copy
import json
import os
import re
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import memoire  # noqa: E402  (A5.3: CLAUDE.md + .claude/rules)
WORKFLOW = REPO / ".github" / "workflows" / "suptracker-enligne.yml"
PW_VERSION = "1.56.1"
CHECKS = []
# written here: what the first screens load and must find warm (home, search page, formation page, jobs, calendar)
MUST_WARM = {"/api/meta", "/api/carte/couche", "/api/carte/couche?partie=details", "/api/carte/absentes", "/api/reconnaissance",
             "/api/metiers", "/api/calendrier", "/api/journey/vocab"}
# written here: what Chrome / Android and Safari / iPhone send (the CDN keeps one copy per encoding)
OWN_ENCODINGS = ("gzip, deflate, br, zstd", "gzip, deflate, br")
HOSTILE = ["", "http://supcompass.fr", "https://supcompass.fr/x", "https://supcompass.fr?x=1", "https://u@supcompass.fr",
           "https://supcompass.fr:8443", "javascript:alert(1)", "https://localhost", "https://127.0.0.1", "ftp://supcompass.fr",
           "https://supcompass.fr#f", "https://-bad.fr", "https://supcompass.fr\\@evil.com"]


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


def load(name: str, src: str, extra: dict | None = None):
    m = types.ModuleType(f"{name}_el")
    m.__file__ = str(ROOT / "scripts" / f"{name}.py")
    m.__dict__.update(extra or {})
    exec(compile(src, m.__file__, "exec"), m.__dict__)
    return m


class Ctx:
    def __init__(self, db: Path | None, real: bool = False):
        self.db = db if db and Path(db).exists() else None
        self.real = real and self.db is not None
        self.chauffe = (ROOT / "scripts" / "chauffe.py").read_text()
        self.live = (ROOT / "scripts" / "vitesse_live.py").read_text()
        self.wf = WORKFLOW.read_text() if WORKFLOW.exists() else ""
        self.readme = (ROOT / "README.md").read_text()
        self.claude = memoire.texte() if bool(memoire.fichiers()) else ""

    def C(self):
        VL = self.VL()
        sys.modules["vitesse_live"] = VL
        try:
            return load("chauffe", self.chauffe)
        finally:
            sys.modules.pop("vitesse_live", None)

    def VL(self):
        return load("vitesse_live", self.live)


@contextlib.contextmanager
def app_fetch(db: Path, vercel=None):
    """chauffe.get's signature, answered by the app (TestClient); `vercel(path, n, headers)` may play the CDN."""
    from fastapi.testclient import TestClient

    from suptracker import analytics as A
    from suptracker import api
    old = os.environ.get("SUPTRACKER_DB")
    os.environ["SUPTRACKER_DB"] = str(db)
    api._con.cache_clear()
    rec, A.record = A.record, (lambda *a, **k: "ok")
    cl, seen = TestClient(api.app), {}

    def fetch(base, path, enc, timeout=60):
        r = cl.get(path, headers={"user-agent": "SupCompassMonitor/1.0 (+cache warm-up; bot)", "DNT": "1", "accept-encoding": enc})
        h = {k.lower(): v for k, v in r.headers.items()}
        seen[(path, enc)] = seen.get((path, enc), 0) + 1
        if vercel:
            h = vercel(path, seen[(path, enc)], h)
        return r.status_code, h, r.content, 0.01
    try:
        yield fetch, seen
    finally:
        A.record = rec
        if old is None:
            os.environ.pop("SUPTRACKER_DB", None)
        else:
            os.environ["SUPTRACKER_DB"] = old
        api._con.cache_clear()


# ------------------------------------------------------------------ EL1
@check("EL1 the warm list: CDN-keepable GET routes only (never an event or a list route), the first screens' heavy answers included")
def el1(c: Ctx):
    from suptracker import api
    from suptracker import cache as CACHE
    C = c.C()
    routes = {r.path for r in api.app.routes if "GET" in getattr(r, "methods", set())}
    bad = []
    for p in C.WARM:
        path = p.split("?")[0]
        pol = CACHE.policy_for(path) if hasattr(CACHE, "policy_for") else next((x[1] for x in CACHE.POLICY if re.fullmatch(x[0], path)), None)
        if path not in routes:
            bad.append((p, "no such GET route"))
        elif not pol or "s-maxage" not in pol:
            bad.append((p, "not kept by the CDN", pol))
        if "?" in p and p != "/api/carte/couche?partie=details":
            bad.append((p, "a parameter"))
    missing = MUST_WARM - set(C.WARM)
    return not bad and not missing, f"{len(C.WARM)} paths; problems {bad[:3]}; missing {sorted(missing)}"


# ------------------------------------------------------------------ EL2
@check("EL2 warming the app itself: 200 and keepable, both encodings, the versioned assets; MISS then HIT passes, never kept or 500 fails")
def el2(c: Ctx):
    if not c.db:
        return True, "skipped (no warehouse)"
    C = c.C()
    C.PAUSE = 0
    bad = []
    with app_fetch(c.db) as (f, seen):
        res = C.warm("https://x.fr", fetch=f)
        asked = set(seen)
    failed = [(n, d) for n, ok, d in res if not ok]
    if failed:
        bad.append(("app", failed[:2]))
    for p in ["/", *C.WARM]:
        for enc in OWN_ENCODINGS:
            if (p, enc) not in asked:
                bad.append(("not asked", p, enc))
    assets = [p for p, _ in asked if p.startswith("/static/") and "?v=" in p]
    if not any("app.js" in p for p in assets) or not any("style.css" in p for p in assets):
        bad.append(("versioned assets not asked", assets[:3]))

    def cdn(path, n, h):          # Vercel-like: s-maxage consumed; MISS on the first two asks, then HIT
        keep = "s-maxage" in h.get("cache-control", "") or "immutable" in h.get("cache-control", "")
        return {**h, "x-vercel-cache": ("HIT" if n > 2 else "MISS") if keep else "BYPASS", "x-vercel-id": "cdg1::iad1::abc"}
    with app_fetch(c.db, cdn) as (f, _):
        on_cdn = C.warm("https://x.fr", fetch=f)
    if not all(ok for _, ok, _ in on_cdn) or "région cdg1" not in on_cdn[1][2]:
        bad.append(("a CDN that fills on the second ask fails", [x for x in on_cdn if not x[1]][:2]))
    never = lambda p, n, h: {**h, "x-vercel-cache": "MISS"} if p == "/api/carte/couche" else cdn(p, n, h)  # noqa: E731
    with app_fetch(c.db, never) as (f, _):
        r1 = C.warm("https://x.fr", fetch=f)
    if not any(not ok and n.startswith("/api/carte/couche (") for n, ok, _ in r1):
        bad.append("an answer never kept by the CDN passes")
    with app_fetch(c.db, lambda p, n, h: h) as (f, _):
        def broken(base, path, enc, timeout=60):
            st, h, b, dt = f(base, path, enc)
            return (500, h, b"", dt) if path == "/api/reconnaissance" else (st, h, b, dt)
        r2 = C.warm("https://x.fr", fetch=broken)
    if not any(not ok and n.startswith("/api/reconnaissance") for n, ok, _ in r2):
        bad.append("a 500 passes")
    return not bad, f"{len(res)} answers warmed; problems {bad[:3]}"


# ------------------------------------------------------------------ EL3
@check("EL3 the live phone check: VT6's own program and budgets, invisible to the audience, https domain only, slow only when every try is")
def el3(c: Ctx):
    import redteam_vitesse as RV

    from suptracker import analytics as A
    VL = c.VL()
    bad = []
    if VL.RV.PHONE_BUDGET_MS is not RV.PHONE_BUDGET_MS and VL.RV.PHONE_BUDGET_MS != RV.PHONE_BUDGET_MS:
        bad.append("other budgets")
    prog = VL.program("https://x.fr", "123", ["123", "456"], "MET.1")
    rest = RV.PHONE_JS.replace(VL.CTX_ANCHOR, "")
    body_same = rest.replace("__BASE__", "https://x.fr").replace("__COD__", "123").replace("__IDS__", json.dumps(["123", "456"])).replace("__JOB__", "MET.1") \
        == prog.replace(VL.CTX_LIVE, "")
    if not body_same:
        bad.append("not VT6's program")
    ua = re.search(r"userAgent: devices\['Pixel 5'\]\.userAgent \+ ' ([^']+)'", prog)
    invisible = (ua is not None and A.is_bot(ua.group(1)) and "extraHTTPHeaders: { DNT: '1' }" in prog
                 and "Object.defineProperty(navigator, 'doNotTrack', { get: () => '1' })" in prog
                 and "await ctx.route('**/api/e', (r) => r.abort());" in prog and prog.count("b.newContext(") == 1)
    if not invisible:
        bad.append("counted in the audience")
    if "127.0.0.1" in prog or "__BASE__" in prog:
        bad.append("a local address left")
    let_in = [u for u in HOSTILE if VL.site_url(u)]
    if let_in or VL.site_url("https://SupCompass.fr/") != "https://supcompass.fr":
        bad.append(("address guard", let_in[:3]))
    budgets = RV.PHONE_BUDGET_MS
    fast = {k: v - 1 for k, v in budgets.items()}
    slow = {k: v + 1 for k, v in budgets.items()}
    v1 = VL.verdict([slow, fast])            # slow once, fast the second time: a cold start, not a slowdown
    v2 = VL.verdict([slow, slow])
    v3 = VL.verdict([{**fast, "errors": ["boom"]}])
    v4 = VL.verdict([{**fast, "list": None}])
    if not all(ok for _, ok, _ in v1) or any(ok for _, ok, _ in v2) or all(ok for _, ok, _ in v3) or all(ok for _, ok, _ in v4):
        bad.append(("verdict", [x[1] for x in v1][:2], [x[1] for x in v2][:2]))
    return not bad, f"problems {bad[:3]}"


# ------------------------------------------------------------------ EL4
@check("EL4 the workflow: production and daily; read + issues; the address through env; warming after a deployment only; issue open / close")
def el4(c: Ctx):
    wf = c.wf
    if not wf:
        return False, "no workflow file"
    on = wf.split("\nconcurrency:", 1)[0]
    perms = re.search(r"(?m)^permissions:\n((?:  .*\n)+)", wf)
    runs = "\n".join(re.findall(r"(?ms)^\s+run: \|\n(.*?)(?=^\s+- |\Z)", wf)) + "\n".join(re.findall(r"(?m)^\s+run: (?!\|)(.*)$", wf))
    warm = re.search(r"(?ms)- name: Warm the caches after a production deployment\n(.*?)(?=\n      - name:)", wf)
    need = {
        "Vercel's success event": re.search(r"repository_dispatch:\s*\n\s+types: \[vercel\.deployment\.success\]", on) is not None,
        "every day": re.search(r'(?m)^\s+- cron: "\d+ \d+ \* \* \*"', on) is not None,
        "by hand": "workflow_dispatch:" in on,
        "never a pull request or a push": not re.search(r"(?m)^\s*(pull_request|pull_request_target|push):", on),
        "production only": "github.event.client_payload.environment == 'production'" in wf,
        "read + issues only": bool(perms) and sorted(x.strip() for x in perms.group(1).strip().splitlines()) == ["contents: read", "issues: write"],
        "no secret": "secrets." not in wf,
        "the address through env": wf.count("SUPTRACKER_URL: ${{ vars.SUPTRACKER_URL }}") >= 3 and "${{" not in runs,
        # sprint A5.2 step 2: the deploy workflow dispatches this one with chauffe after a production deployment (Vercel's
        # success event came only from its git deployments); by hand the box is unticked by default: speed check only
        "warming after a deployment only": bool(warm) and "if: (github.event_name == 'repository_dispatch' || inputs.chauffe)" in warm.group(1)
                                           and re.search(r"(?m)^      chauffe:\n(?:        .*\n)*?        type: boolean\n        default: false$", on) is not None
                                           and "python scripts/chauffe.py \"$SUPTRACKER_URL\"" in warm.group(1),
        "a warm failure never fails the run": bool(warm) and "continue-on-error: true" in warm.group(1),
        "the speed check": 'python scripts/vitesse_live.py "$SUPTRACKER_URL" --report' in wf,
        "issue on failure": re.search(r"if: failure\(\)[^\n]*\n[\s\S]*gh issue (create|comment)", wf) is not None
                            and "gh issue create" in wf and "gh issue comment" in wf,
        "closed when fast": re.search(r"if: success\(\)[^\n]*\n[\s\S]*gh issue close", wf) is not None,
        "same title both ways": wf.count("Site lent sur téléphone") >= 2,
        "no address = nothing opened or closed": wf.count("steps.url.outputs.skipped != 'true'") >= 4,
        "pinned Playwright": f"npm install -g playwright@{PW_VERSION}" in wf and f"playwright@{PW_VERSION} install --with-deps chromium" in wf,
        "runner pinned": re.search(r"(?m)^\s+runs-on: ubuntu-(22|24)\.04\s*$", wf) is not None,
        "the pipeline's packages": "pip install --require-hashes -r requirements-pipeline.lock" in wf,
    }
    bad = [k for k, v in need.items() if not v]
    return not bad, f"missing {bad}"


# ------------------------------------------------------------------ EL5
@check("EL5 the reports: failures first, what to do on a failure, French, no tutoiement")
def el5(c: Ctx):
    C, VL = c.C(), c.VL()
    res = [("a", True, "x"), ("b", False, "lent"), ("c", True, "y")]
    t1, t2 = C.report(res, "https://x.fr"), VL.report(res, "https://x.fr")
    g1, g2 = C.report([("a", True, "x")], "https://x.fr"), VL.report([("a", True, "x")], "https://x.fr")
    first = all([ln for ln in t.splitlines() if ln.startswith("- ")][0].startswith(("- **ÉCHEC** b", "- **LENT** b")) for t in (t1, t2))
    advice = all("demandez à claude" in t.lower() for t in (t1, t2)) and "demandez à claude" not in (g1 + g2).lower()
    tu = re.compile(r"\b(tu|ton|ta|tes|toi)\b", re.I)
    ok = first and advice and not any(tu.search(t) for t in (t1, t2, g1, g2))
    return ok, f"failures first {first}; advice only on a failure {advice}"


# ------------------------------------------------------------------ EL6
MUTANTS = [
    ("chauffe", "a route that records an event warmed", '"/api/meta", "/api/carte",', '"/api/meta", "/api/search?q=x", "/api/carte",', "EL1"),
    ("chauffe", "the layer not warmed", '"/api/carte/couche", "/api/carte/couche?partie=details", ', '"/api/carte/couche?partie=details", ', "EL1"),
    ("chauffe", "Safari's encoding never asked", 'ENCODINGS = ("gzip, deflate, br, zstd", "gzip, deflate, br")', 'ENCODINGS = ("gzip, deflate, br, zstd",)', "EL2"),
    ("chauffe", "the second ask never compared", "            cached = path == \"/\" or (", "            cached = True or (", "EL2"),
    ("chauffe", "a 500 passes", "st1 == 200 and st2 == 200 and cached", "cached", "EL2"),
    ("chauffe", "the assets forgotten", "    for path in [\"/\", *WARM, *assets]:", "    for path in [\"/\", *WARM]:", "EL2"),
    ("live", "counted in the audience", " + ' \" + UA_TAG + \"', \"", " + '', \"", "EL3"),
    ("live", "beacons sent", "\"    await ctx.route('**/api/e', (r) => r.abort());\"", "\"\"", "EL3"),
    ("live", "slow once = slow", "ok = any(v is not None and v <= budget for v in vals)", "ok = all(v is not None and v <= budget for v in vals)", "EL3"),
    ("live", "plain http accepted", 'if u.scheme != "https" or', 'if u.scheme not in ("https", "http") or', "EL3"),
    ("live", "JS errors ignored", '        res.append(("erreurs JavaScript", False, "; ".join(errs[:3])))\n', "", "EL3"),
    ("wf", "previews measured as production", " || github.event.client_payload.environment == 'production'", "", "EL4"),
    ("wf", "warming fails the run", "        continue-on-error: true\n", "", "EL4"),
    ("wf", "the address in a shell line", 'python scripts/vitesse_live.py "$SUPTRACKER_URL"', 'python scripts/vitesse_live.py "${{ vars.SUPTRACKER_URL }}"', "EL4"),
    ("wf", "never closed", "gh issue close", "echo close", "EL4"),
    ("wf", "can write the repository", "  contents: read\n", "  contents: write\n", "EL4"),
    ("wf", "runner floating", "runs-on: ubuntu-24.04", "runs-on: ubuntu-latest", "EL4"),
    ("wf", "every daily run warms", "        type: boolean\n        default: false\n", "        type: boolean\n        default: true\n", "EL4"),
    ("wf", "warming on every run", "if: (github.event_name == 'repository_dispatch' || inputs.chauffe)", "if: always()", "EL4"),
    ("chauffe", "no advice on a failure", "Demandez à Claude de regarder la règle", "Voir la règle", "EL5"),
]
ATTR = {"chauffe": "chauffe", "live": "live", "wf": "wf"}


@check("EL6 mutation test: every seeded bug is caught")
def el6(c: Ctx):
    caught, missed = 0, []
    for kind, name, old, new, target in MUTANTS:
        src = getattr(c, ATTR[kind])
        if old not in src:
            missed.append(f"{name} (anchor gone)")
            continue
        m = copy.copy(c)
        setattr(m, ATTR[kind], src.replace(old, new, 1))
        fn = next(f for f in CHECKS if f.check_name.startswith(target + " "))
        try:
            ok = fn(m)[0]
        except Exception:  # noqa: BLE001
            ok = False
        caught += not ok
        if ok:
            missed.append(name)
    return not missed, f"{caught}/{len(MUTANTS)} caught; missed {missed}"


# ------------------------------------------------------------------ EL7
@check("EL7 wiring: test file, CI duration, README section, CLAUDE.md rule")
def el7(c: Ctx):
    test = ROOT / "tests" / "test_enligne.py"
    dur = json.loads((ROOT / "tests" / "durations.json").read_text())
    need = {"test file": test.exists() and "redteam_enligne" in test.read_text(),
            "CI duration": "tests/test_enligne.py" in dur,
            "README": "chauffe.py" in c.readme and "vitesse_live.py" in c.readme and "Site lent sur téléphone" in c.readme,
            "CLAUDE.md": "redteam_enligne" in c.claude and "chauffe.py" in c.claude}
    bad = [k for k, v in need.items() if not v]
    return not bad, f"missing {bad}"


def run(db: Path | None = None, real: bool = False, checks: set | None = None) -> list[dict]:
    c = Ctx(db, real)
    out = []
    for fn in CHECKS:
        if checks and fn.check_name.split()[0] not in checks:
            continue
        try:
            ok, detail = fn(c)
        except Exception as exc:  # noqa: BLE001
            ok, detail = False, f"{type(exc).__name__}: {exc}"
        out.append({"check": fn.check_name, "ok": bool(ok), "detail": detail})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(ROOT / "data" / "suptracker.duckdb"))
    ap.add_argument("--real", action="store_true")
    a = ap.parse_args()
    res = run(Path(a.db), a.real)
    for r in res:
        print(("PASS " if r["ok"] else "FAIL ") + r["check"] + "\n       " + str(r["detail"]))
    print(f"\n{sum(r['ok'] for r in res)}/{len(res)} checks passed")
    sys.exit(0 if all(r["ok"] for r in res) else 1)


if __name__ == "__main__":
    main()
