"""Red team, the Vercel preview check (sprint « fiabilité et vitesse », PR A, owner 2026-11-30): scripts/apercu.py +
.github/workflows/suptracker-apercu.yml.

    python scripts/redteam_apercu.py [--db data/suptracker.duckdb] [--real] [--browser]

  AP1 the address guard: `deployment_url` keeps https://<name>.vercel.app (with or without the scheme, a trailing slash) and
      refuses every hostile form (another host, a look-alike, a user name, a port, a path, a query, a fragment, http)
  AP2 the bypass secret: sent as `x-vercel-protection-bypass` on the deployment's own requests only (monitor.EXTRA, cleared
      when no secret is given), never across a redirect to another host (Codex, PR #140: two local servers, the other one must
      receive nothing; a same-origin redirect still carries it); the browser never gets the secret, only Vercel's bypass cookie
      asked here and scoped to the deployment's host, and it reaches no other host
  AP3 the verdict on the app itself (real warehouse): the live monitor's checks pass, the deployed commit must be the pull
      request's (a wrong one fails), a 401 is « protected » (exit 3, never a failure of the pull request), a broken site fails
  AP4 the workflow: Vercel's `vercel.deployment.success` and by hand only (never a pull request, a push or pull_request_target),
      contents read + checks write only, main's own code (no checkout of the event's commit), the event's address and commit
      through the environment (never pasted into a shell line), the secret in the step's environment only, production
      skipped, exit 0 / 3 / other = success / neutral / failure, the check « Aperçu Vercel » posted on a 40-hex commit, the
      pinned Playwright and runner image
  AP5 browser (--browser, nightly): the script against the app served on 127.0.0.1: every page on a phone and a wide screen
      drawn, titled, no JavaScript error, no horizontal scroll
  AP6 the report (French, for the owner): failures first, « Ne fusionnez pas » on a failure, the protected case says where to
      add the secret (Vercel then GitHub, its exact name); vouvoiement
  AP7 mutation test: every seeded bug in the script or the workflow is caught
  AP8 wiring: test file and CI duration, nightly suite, README section, CLAUDE.md rule
"""
from __future__ import annotations

import argparse
import contextlib
import copy
import json
import os
import re
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import types
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import memoire  # noqa: E402  (A5.3: CLAUDE.md + .claude/rules)
SCRIPT = ROOT / "scripts" / "apercu.py"
WORKFLOW = REPO / ".github" / "workflows" / "suptracker-apercu.yml"
PW_VERSION = "1.56.1"
CHECKS = []

GOOD = ["https://noor-h-suptrack-git-claude-vigilan-40de6b-hajjin-6392s-projects.vercel.app",
        "noor-h-suptrack-abc123-hajjin-6392s-projects.vercel.app", "https://a1.vercel.app/", "HTTPS://Abc.Vercel.App"]
HOSTILE = ["", "https://vercel.app", "https://evil.com", "https://x.vercel.app.evil.com", "https://evil.com/x.vercel.app",
           "https://x.vercel.app@evil.com", "https://user:pw@x.vercel.app", "https://x.vercel.app:8443", "http://x.vercel.app",
           "https://x.vercel.app/admin", "https://x.vercel.app/?q=1", "https://x.vercel.app/#f", "javascript:alert(1)",
           "https://-x.vercel.app", "https://x..vercel.app", "https://x.vercel.app\\@evil.com", "https://x.vercel.app evil",
           "ftp://x.vercel.app", "https://x_y.vercel.app", "file:///etc/passwd"]


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self, db: Path | None, real: bool = False, browser: bool = False):
        self.db = db if db and Path(db).exists() else None
        self.real, self.browser = real and self.db is not None, browser
        self.src = SCRIPT.read_text()
        self.mon = (ROOT / "scripts" / "monitor.py").read_text()
        self.wf = WORKFLOW.read_text() if WORKFLOW.exists() else ""
        self.readme = (ROOT / "README.md").read_text()
        self.claude = memoire.texte() if bool(memoire.fichiers()) else ""

    def mon_mod(self):
        m = types.ModuleType("monitor_rt")
        m.__file__ = str(ROOT / "scripts" / "monitor.py")
        exec(compile(self.mon, m.__file__, "exec"), m.__dict__)
        return m

    def mod(self):
        m = types.ModuleType("apercu_rt")
        m.__file__ = str(SCRIPT)
        sys.modules[m.__name__] = m
        try:
            exec(compile(self.src, str(SCRIPT), "exec"), m.__dict__)
        finally:
            sys.modules.pop(m.__name__, None)
        return m


@contextlib.contextmanager
def app_fetch(db: Path, commit: str | None = None):
    """monitor.get's signature, answered by the app itself (TestClient) on the given warehouse, with a statistics store of its own:
    the monitor also reads the errors visitors met, and the crashes another test seeds in the shared one are not that (PR 323's CI)."""
    from fastapi.testclient import TestClient

    from suptracker import analytics as A
    from suptracker import api
    saved = {k: os.environ.get(k) for k in ("SUPTRACKER_DB", "SUPTRACKER_COMMIT")}
    os.environ["SUPTRACKER_DB"] = str(db)
    if commit:
        os.environ["SUPTRACKER_COMMIT"] = commit
    else:
        os.environ.pop("SUPTRACKER_COMMIT", None)
    api._con.cache_clear()
    rec, A.record = A.record, (lambda *a, **k: "ok")
    own = tempfile.TemporaryDirectory()
    A.reset_store(A.SqliteStore(Path(own.name) / "apercu.sqlite"))
    cl = TestClient(api.app)

    def fetch(base, path, timeout, body=None):
        hd = {"user-agent": "SupCompassMonitor/1.0 (+uptime check; bot)", "DNT": "1"}
        r = cl.post(path, json=body, headers=hd) if body is not None else cl.get(path, headers=hd)
        return r.status_code, {k.lower(): v for k, v in r.headers.items()}, r.content, 0.01
    try:
        yield fetch
    finally:
        A.record = rec
        A.reset_store()
        own.cleanup()
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        api._con.cache_clear()


# ------------------------------------------------------------------ AP1
@check("AP1 the address guard: https://<name>.vercel.app kept, every hostile form refused")
def ap1(c: Ctx):
    m = c.mod()
    kept = {u: m.deployment_url(u) for u in GOOD}
    bad_good = [u for u, v in kept.items() if not v or not re.fullmatch(r"https://[a-z0-9-]+\.vercel\.app", v)]
    let_in = [u for u in HOSTILE if m.deployment_url(u)]
    return not bad_good and not let_in, f"{len(GOOD)} good kept {not bad_good} {bad_good[:2]}; {len(HOSTILE)} hostile, let in {let_in[:3]}"


# ------------------------------------------------------------------ AP2
@contextlib.contextmanager
def two_sites():
    """Two HTTP servers on 127.0.0.1: the « preview » (A) and another host (B). A: /readyz -> 302 to B, /moved -> 302 to A's
    /here, /here and /cookie answer 200 (/cookie sets a cookie). Each records the headers it received."""
    import http.server
    import threading
    seen = {"A": [], "B": []}

    def handler(name, other):
        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                seen[name].append((self.path, {k.lower(): v for k, v in self.headers.items()}))
                if name == "A" and self.path == "/readyz":
                    self.send_response(302)
                    self.send_header("Location", other() + "/steal")
                elif name == "A" and self.path == "/moved":
                    self.send_response(302)
                    self.send_header("Location", "/here")
                else:
                    self.send_response(200)
                    if self.path == "/cookie":
                        self.send_header("Set-Cookie", "_vercel_jwt=tok; Path=/; HttpOnly")
                self.send_header("Content-Length", "2")
                self.end_headers()
                self.wfile.write(b"{}")
        return H
    urls = {}
    servers = {n: http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler(n, lambda o=("B" if n == "A" else "A"): urls[o]))
               for n in ("A", "B")}
    for n, sv in servers.items():
        urls[n] = f"http://127.0.0.1:{sv.server_address[1]}"
        threading.Thread(target=sv.serve_forever, daemon=True).start()
    try:
        yield urls, seen
    finally:
        for sv in servers.values():
            sv.shutdown()


@check("AP2 the bypass secret: the deployment's own requests only, never across a redirect; the browser gets a host cookie, never the secret")
def ap2(c: Ctx):
    monitor = c.mon_mod()                  # monitor.py as written in this context (a mutant may change it)
    m = c.mod()
    m.monitor = monitor
    bad = []
    try:
        with two_sites() as (u, seen):
            monitor.EXTRA.clear()
            monitor.EXTRA["X-vercel-protection-bypass"] = "stale"
            m.run(u["A"], None, "", False, fetch=lambda *a, **k: (200, {}, b"{}", 0.0))
            if monitor.EXTRA:
                bad.append("a stale secret kept")
            m.run(u["A"], None, "s3cret", False, fetch=lambda *a, **k: (200, {}, b"{}", 0.0))
            st, _, _, _ = monitor.get(u["A"], "/readyz", 10)          # A redirects to B: never followed with the secret
            if seen["B"]:
                bad.append(("followed to another host", seen["B"][0][1].get(m.BYPASS_HEADER)))
            if st != 302:
                bad.append(("the redirect not answered as it came", st))
            st2, _, _, _ = monitor.get(u["A"], "/moved", 10)          # a same-origin redirect is followed, with the secret
            here = [h for p, h in seen["A"] if p == "/here"]
            if st2 != 200 or not here or here[0].get(m.BYPASS_HEADER) != "s3cret":
                bad.append(("same-origin redirect", st2, bool(here)))
            # the cookie: asked with the secret and the « set bypass cookie » header, scoped to the deployment's host
            seen["A"].clear()
            cookies = m.bypass_cookies(u["A"], "s3cret", path="/cookie")
            asked = [h for p, h in seen["A"] if p == "/cookie"]
            if cookies != [{"name": "_vercel_jwt", "value": "tok", "domain": "127.0.0.1", "path": "/", "secure": False, "httpOnly": True}]:
                bad.append(("cookie", cookies))
            if not asked or asked[0].get(m.BYPASS_HEADER) != "s3cret" or asked[0].get("x-vercel-set-bypass-cookie") != "true":
                bad.append("the cookie not asked with the secret")
            if m.bypass_cookies(u["A"], "", path="/cookie") != []:
                bad.append("a cookie without a secret")
            seen["B"].clear()
            m.bypass_cookies(u["A"], "s3cret")                     # /readyz redirects to B: never followed
            if seen["B"]:
                bad.append("the cookie request followed to another host")
    finally:
        monitor.EXTRA.clear()
        monitor.ONLY_SAME_ORIGIN = False
    b = m.BROWSER
    route = re.search(r"await ctx\.route\('\*\*/\*', \(r\) => (.*?)\);\n", b)
    own_only = bool(route) and route.group(1) == "(new URL(r.request().url()).origin === base ? r.continue() : r.abort())"
    no_secret = "x-vercel-protection-bypass" not in b and "extraHTTPHeaders" not in b and "setExtraHTTPHeaders" not in b \
        and "if (cookies.length) await ctx.addCookies(cookies);" in b and "bypass_cookies(url, bypass)" in c.src \
        and "json.dumps(cookies)" in c.src
    if "+ ' SupCompassMonitor/1.0 (+preview check; bot)' });" not in b or "defineProperty(navigator, 'doNotTrack', { get: () => '1' })" not in b:
        bad.append("the check counts as a visitor")
    if not own_only:
        bad.append("the browser reaches other hosts")
    if not no_secret:
        bad.append("the browser gets the secret")
    return not bad, f"problems {bad[:3]}"


# ------------------------------------------------------------------ AP3
@check("AP3 the verdict on the app itself: monitor checks pass, the commit must match, 401 = protected (exit 3), broken = failure")
def ap3(c: Ctx):
    if not c.db:
        return True, "skipped (no warehouse)"
    m = c.mod()
    sha = "0123456789abcdef0123456789abcdef01234567"
    with app_fetch(c.db, sha) as f:
        code, res = m.run("https://x.vercel.app", sha, "", False, fetch=f)
        wrong, res2 = m.run("https://x.vercel.app", "f" * 40, "", False, fetch=f)
    bad = [(n, d) for n, ok, d in res if not ok]
    commit_failed = [n for n, ok, _ in res2 if not ok] == ["commit déployé = commit de la PR"]
    prot_code, prot = m.run("https://x.vercel.app", sha, "", False, fetch=lambda b, p, t, body=None: (401, {}, b"Authentication Required", 0.0))
    sso_code, _ = m.run("https://x.vercel.app", sha, "", False,
                        fetch=lambda b, p, t, body=None: (307, {"location": "https://vercel.com/sso-api?url=x"}, b"", 0.0))
    down_code, down = m.run("https://x.vercel.app", sha, "", False, fetch=lambda b, p, t, body=None: (503, {}, b"", 0.0))
    ok = (code == 0 and not bad and len(res) >= 10 and wrong == 1 and commit_failed and prot_code == m.PROTECTED == 3
          and sso_code == 3 and down_code == 1 and not all(x[1] for x in down))
    return ok, (f"app: exit {code}, {len(res)} checks, failed {bad[:2]}; wrong commit exit {wrong} (only the commit check {commit_failed}); "
                f"401 exit {prot_code}, SSO redirect exit {sso_code}; down exit {down_code}")


# ------------------------------------------------------------------ AP4
@check("AP4 the workflow: Vercel's event and by hand only, read + checks write, main's code, outside data through env, verdict posted")
def ap4(c: Ctx):
    wf = c.wf
    if not wf:
        return False, "no workflow file"
    on = wf.split("\nconcurrency:", 1)[0]
    runs = "\n".join(re.findall(r"(?ms)^\s+run: \|\n(.*?)(?=^\s+- |\Z)", wf)) + "\n".join(re.findall(r"(?m)^\s+run: (?!\|)(.*)$", wf))
    perms = re.search(r"(?m)^permissions:\n((?:  .*\n)+)", wf)
    need = {
        "Vercel's success event": re.search(r"repository_dispatch:\s*\n\s+types: \[vercel\.deployment\.success\]", on) is not None,
        "by hand": "workflow_dispatch:" in on,
        "never a pull request or a push": not re.search(r"(?m)^\s*(pull_request|pull_request_target|push):", on) and "pull_request_target" not in wf,
        "read + checks write only": bool(perms) and sorted(x.strip() for x in perms.group(1).strip().splitlines()) == ["checks: write", "contents: read"],
        "main's own code": "ref:" not in wf and "client_payload.git.sha }}\n" not in re.sub(r"(?m)^\s+SHA: .*$", "", wf.split("actions/checkout@11d5960a326750d5838078e36cf38b85af677262 # v4", 1)[-1].split("- uses:", 1)[0]),
        "outside data never in a shell line": "${{" not in runs,
        "address and commit through env": re.search(r"(?m)^\s+URL: \$\{\{ github\.event\.client_payload\.url \|\| inputs\.url \}\}$", wf) is not None
                                          and wf.count("SHA: ${{ github.event.client_payload.git.sha || inputs.sha }}") == 2,
        "the script on the address": 'python suptracker/scripts/apercu.py "$URL" --sha "$SHA" --report' in wf,
        "the secret in the step's env only": wf.count("secrets.") == 1
                                             and "VERCEL_AUTOMATION_BYPASS_SECRET: ${{ secrets.VERCEL_AUTOMATION_BYPASS_SECRET }}" in wf,
        "production skipped": "github.event.client_payload.environment != 'production'" in wf,
        "exit codes mapped": 'case "$code" in 0) c=success ;; 3) c=neutral ;; *) c=failure ;; esac' in wf,
        "posted even on failure": re.search(r"- name: Post the check on the deployed commit\n\s+if: always\(\)", wf) is not None,
        "a 40-hex commit only": "grep -Eq '^[0-9a-f]{40}$'" in wf,
        "the check's name": 'name: "Aperçu Vercel"' in wf and 'gh api "repos/$GITHUB_REPOSITORY/check-runs" --input -' in wf,
        "pinned Playwright": f"npm install -g playwright@{PW_VERSION}" in wf and f"playwright@{PW_VERSION} install --with-deps chromium" in wf,
        "runner pinned": re.search(r"(?m)^\s+runs-on: ubuntu-(22|24)\.04\s*$", wf) is not None,
        "a time limit": re.search(r"timeout-minutes: \d+", wf) is not None,
    }
    bad = [k for k, v in need.items() if not v]
    return not bad, f"missing {bad}"


# ------------------------------------------------------------------ AP5
@check("AP5 browser: the script against the app on 127.0.0.1, every page drawn on a phone and a wide screen, 0 JS errors")
def ap5(c: Ctx):
    if not c.browser:
        return True, "skipped (run with --browser)"
    node = shutil.which("node")
    if not node or not c.db or subprocess.run([node], input="require('playwright')", capture_output=True, text=True).returncode:
        return True, "skipped (node, playwright or the warehouse not installed)"
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    compte = tempfile.TemporaryDirectory()                     # what the server counts of this check: never a page view
    srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "suptracker.api:app", "--port", str(port)], cwd=str(ROOT),
                           env={**{k: v for k, v in os.environ.items() if k not in ("SUPTRACKER_ANALYTICS", "VERCEL_ENV")},
                                "SUPTRACKER_DB": str(c.db), "SUPTRACKER_COMMIT": "abcdef0123", "SUPTRACKER_ANALYTICS_DIR": compte.name},
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(120):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/readyz", timeout=2)
                break
            except Exception:  # noqa: BLE001
                time.sleep(1)
        r = subprocess.run([sys.executable, str(SCRIPT), f"http://127.0.0.1:{port}", "--local", "--sha", "abcdef0"],
                           capture_output=True, text=True, timeout=900, cwd=str(ROOT))
    finally:
        srv.terminate()
    pages = re.findall(r"(?m)^- (ok|\*\*ÉCHEC\*\*) page (.*)$", r.stdout)
    bad = [p for s_, p in pages if s_ != "ok"]
    base = Path(compte.name) / "counters.sqlite"
    vus = sorted(f for (f,) in sqlite3.connect(base).execute("SELECT DISTINCT f FROM h")) if base.exists() else []
    compte.cleanup()
    if not set(vus) <= {"q:bot", "q:optout"}:
        bad.append(f"counted as a visitor: {vus[:6]}")
    ok = r.returncode == 0 and len(pages) == 16 and not bad
    return ok, f"exit {r.returncode}; {len(pages)} pages, failed {bad[:3]}; {r.stdout.strip().splitlines()[0][:160] if r.stdout.strip() else r.stderr[-300:]}"


# ------------------------------------------------------------------ AP6
@check("AP6 the report: failures first, « Ne fusionnez pas » on a failure, the protected case names the secret and where; vouvoiement")
def ap6(c: Ctx):
    m = c.mod()
    res = [("a", True, "x"), ("b", False, "cassé"), ("c", True, "y")]
    fail = m.report(1, res, "https://x.vercel.app", "abcdef0123")
    lines = [ln for ln in fail.splitlines() if ln.startswith("- ")]
    first = bool(lines) and lines[0].startswith("- **ÉCHEC** b")
    green = m.report(0, [("a", True, "x")], "https://x.vercel.app", None)
    prot = m.report(m.PROTECTED, [], "https://x.vercel.app", None)
    names = all(x in prot for x in ("Deployment Protection", "Protection Bypass for Automation", "Secrets and variables > Actions",
                                    m.BYPASS_ENV))
    tu = re.compile(r"\b(tu|ton|ta|tes|toi|t')\b", re.I)
    ok = (first and "Ne fusionnez pas" in fail and "Ne fusionnez pas" not in green and "1 contrôle(s) en échec sur 3" in fail and names
          and not any(tu.search(t) for t in (fail, green, prot)))
    return ok, f"failures first {first}; merge warning only on failure {'Ne fusionnez pas' in fail and 'Ne fusionnez pas' not in green}; protected names the secret and the clicks {names}"


# ------------------------------------------------------------------ AP7
# ------------------------------------------------------------------ AP9
TOOLBAR_SEEN = ("Refused to load the script 'https://vercel.live/_next-live/feedback/feedback.js' because it violates the following "
                "Content Security Policy directive: \"script-src 'self'\". Note that 'script-src-elem' was not explicitly set, so "
                "'script-src' is used as a fallback.\n")
TOOLBAR_KEPT = [
    "Refused to load the script 'https://evil.example/x.js' because it violates the following Content Security Policy directive: \"script-src 'self'\".",
    "Refused to load the script 'https://vercel.live.evil.example/_next-live/x.js' because it violates the following Content Security Policy directive",
    "Refused to execute inline script because it violates the following Content Security Policy directive: \"script-src 'self'\".",
    "Uncaught TypeError: cannot read 'https://vercel.live/_next-live/feedback/feedback.js'",
    "console: x Refused to load the script 'https://vercel.live/_next-live/a.js' because it violates the following Content Security Policy directive",
]


@check("AP9 Vercel's preview toolbar: its one CSP refusal (seen 2026-11-30) is not the site's error; any other refusal or error still fails")
def ap9(c: Ctx):
    m = re.search(r"const VERCEL_TOOLBAR = /(.+?)/;\n", c.src)
    if not m:
        return False, "VERCEL_TOOLBAR is gone"
    rx = re.compile(m.group(1).replace("\\/", "/"))       # a JS literal of this shape reads the same in Python
    wired = "!VERCEL_TOOLBAR.test(m.text())" in c.src
    seen = bool(rx.search(TOOLBAR_SEEN))
    kept = [t[:60] for t in TOOLBAR_KEPT if rx.search(t)]
    return wired and seen and not kept, f"wired {wired}; the toolbar refusal ignored {seen}; other messages ignored {kept}"


MUTANTS = [
    ("src", "any host accepted", "    if not HOST_RX.fullmatch(host) or host != u.netloc.lower():", "    if False:", "AP1"),
    ("src", "a look-alike host accepted", "if not HOST_RX.fullmatch(host)", "if not HOST_RX.search(host)", "AP1"),
    ("src", "a path accepted", " or u.path not in (\"\", \"/\")", "", "AP1"),
    ("src", "plain http accepted", "if u.scheme != \"https\" or", "if u.scheme not in (\"https\", \"http\") or", "AP1"),
    ("src", "other hosts reached by the browser", "(new URL(r.request().url()).origin === base ? r.continue() : r.abort())", "r.continue()", "AP2"),
    ("src", "the check counted as a visitor", " + ' SupCompassMonitor/1.0 (+preview check; bot)'", "", "AP2"),
    ("src", "the page's own counts sent", "defineProperty(navigator, 'doNotTrack', { get: () => '1' })", "keys({})", "AP2"),
    ("src", "the secret given to the browser", "bypass_cookies(url, bypass))", "bypass)", "AP2"),
    ("mon", "a redirect to another host followed with the secret", "            return None\n        return super().redirect_request(", "        return super().redirect_request(", "AP2"),
    ("mon", "the secret through the plain opener", "(SAME_ORIGIN.open if EXTRA or ONLY_SAME_ORIGIN else urllib.request.urlopen)", "urllib.request.urlopen", "AP2"),
    ("src", "a stale secret kept", "    monitor.EXTRA.clear()\n", "", "AP2"),
    ("src", "the secret never sent", "        monitor.EXTRA[BYPASS_HEADER] = bypass\n", "        pass\n", "AP2"),
    ("src", "a protected preview fails the pull request", "    if protected(st, h, body):", "    if False:", "AP3"),
    ("src", "the commit never compared", "sha.lower().startswith(str(ver.get(\"commit\")).lower())", "True", "AP3"),
    ("src", "a failure reads as success", "    return (0 if all(ok for _, ok, _ in res) else 1), res", "    return 0, res", "AP3"),
    ("src", "no merge warning", "Ne fusionnez pas", "Attention", "AP6"),
    ("src", "the protected case says nothing useful", "Protection Bypass for ", "", "AP6"),
    ("wf", "run by a pull request", "  workflow_dispatch:\n", "  workflow_dispatch:\n  pull_request:\n", "AP4"),
    ("wf", "can write the repository", "  contents: read\n", "  contents: write\n", "AP4"),
    ("wf", "the address pasted into the shell", 'apercu.py "$URL" --sha', 'apercu.py "${{ github.event.client_payload.url }}" --sha', "AP4"),
    ("wf", "the pull request's code checked out", "      - uses: actions/checkout@11d5960a326750d5838078e36cf38b85af677262 # v4\n        with:\n",
     "      - uses: actions/checkout@11d5960a326750d5838078e36cf38b85af677262 # v4\n        with:\n          ref: ${{ github.event.client_payload.git.sha }}\n", "AP4"),
    ("wf", "a protected preview fails", "3) c=neutral", "3) c=failure", "AP4"),
    ("wf", "production checked as a preview", " || github.event.client_payload.environment != 'production'", "", "AP4"),
    ("wf", "no verdict on a crash", "      - name: Post the check on the deployed commit\n        if: always()\n", "      - name: Post the check on the deployed commit\n", "AP4"),
    ("wf", "any commit string posted", "grep -Eq '^[0-9a-f]{40}$'", "grep -Eq '.'", "AP4"),
    ("wf", "Playwright floating", "npm install -g playwright@1.56.1", "npm install -g playwright", "AP4"),
    ("src", "every CSP refusal ignored", "/^Refused to load the script 'https:\\/\\/vercel\\.live\\/_next-live\\/[^']*'", "/Refused to load the script", "AP9"),
    ("src", "any vercel.live message ignored", "/^Refused to load the script 'https:\\/\\/vercel\\.live\\/_next-live\\/[^']*' because it violates the following Content Security Policy directive/", "/vercel\\.live/", "AP9"),
    ("src", "the toolbar fails the preview", " && !VERCEL_TOOLBAR.test(m.text())", "", "AP9"),
]


@check("AP7 mutation test: every seeded bug in the script or the workflow is caught")
def ap7(c: Ctx):
    caught, missed = 0, []
    for kind, name, old, new, target in MUTANTS:
        attr = {"src": "src", "wf": "wf", "mon": "mon"}[kind]
        src = getattr(c, attr)
        if old not in src:
            missed.append(f"{name} (anchor gone)")
            continue
        m = copy.copy(c)
        setattr(m, attr, src.replace(old, new, 1))
        fn = next(f for f in CHECKS if f.check_name.startswith(target + " "))
        try:
            ok = fn(m)[0]
        except Exception:  # noqa: BLE001
            ok = False
        caught += not ok
        if ok:
            missed.append(name)
    return not missed, f"{caught}/{len(MUTANTS)} caught; missed {missed}"


# ------------------------------------------------------------------ AP8
@check("AP8 wiring: test file, CI duration, nightly suite, README section, CLAUDE.md rule")
def ap8(c: Ctx):
    test = (ROOT / "tests" / "test_apercu.py")
    dur = json.loads((ROOT / "tests" / "durations.json").read_text())
    nightly = '"apercu": ("AP5",)' in (ROOT / "scripts" / "browser_nightly.py").read_text()
    need = {"test file": test.exists() and "redteam_apercu" in test.read_text(),
            "CI duration": any("test_apercu.py" in k for k in dur),
            "nightly": nightly,
            "README": "Aperçu Vercel" in c.readme and "VERCEL_AUTOMATION_BYPASS_SECRET" in c.readme,
            "CLAUDE.md": "apercu.py" in c.claude and "redteam_apercu" in c.claude}
    bad = [k for k, v in need.items() if not v]
    return not bad, f"missing {bad}"


def run(db: Path | None = None, real: bool = False, browser: bool = False, checks: set | None = None) -> list[dict]:
    c = Ctx(db, real, browser)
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
    ap.add_argument("--browser", action="store_true")
    a = ap.parse_args()
    res = run(Path(a.db), a.real, a.browser)
    for r in res:
        print(("PASS " if r["ok"] else "FAIL ") + r["check"] + "\n       " + str(r["detail"]))
    print(f"\n{sum(r['ok'] for r in res)}/{len(res)} checks passed")
    sys.exit(0 if all(r["ok"] for r in res) else 1)


if __name__ == "__main__":
    main()
