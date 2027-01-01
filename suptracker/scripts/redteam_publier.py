"""Red team of audit 10, PR 14 « Publier plus sûrement »: no version reaches a student before it is checked, and the installed tools are the
ones that were tested, without the key that writes to the repository.

    python scripts/redteam_publier.py [--checks PU1,PU2]

  PU1 the order of a production deployment: deployed without the site's address, checked on its own, put online, the live site checked
      for this commit, an issue when any of it fails; a preview is deployed as before; no step continues on error
  PU2 the check step replayed in bash with a false apercu.py: green goes on, a failure three times stops everything, a passing trouble
      does not, a protected address without its key goes on with a warning; the put-online step gets the address of THIS deployment
  PU3 the version that failed its check is never « the previous deployment »: the next run deploys again; promoted or unmarked ones count
  PU4 the check of a new version leaves out what the visitors lived these two days and the statistics store: they say nothing of it
  PU5 the lock file: one exact version and a SHA-256 for every package, every line of requirements-pipeline.txt satisfied, the serving
      libraries at the site's own versions; every workflow installs it with --require-hashes, none the floating list
  PU6 the installed packages never see the key: the build job checks out without keeping it, the key is given to the commit step alone;
      no deployment tool is installed in a step that holds a secret
  PU7 git_push_retry.sh replayed with a key: it pushes, git sees the key, .git/config and the output never hold it; without a key as before
  PU9 the put-online call replayed with a false Vercel: this commit's production version only, the right address asked, a refusal, a failure
      or a queue is red, an unread confirmation leaves the verdict to the check of the live site; the key is in the header, never printed
  PU8 wiring (test file, CI duration, README, runbook) and mutation test: every seeded bug is caught by the check it targets
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
WF = REPO / ".github" / "workflows"
CHECKS = []
PROD = "steps.cible.outputs.production == 'true'"


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    """`src`: texts a mutant changes: "deploy", "data" (workflows), "push" (git_push_retry.sh), "deploiement", "apercu", "lock"."""
    FILES = {"deploy": WF / "suptracker-deploiement.yml", "data": WF / "suptracker-data.yml", "push": ROOT / "scripts" / "git_push_retry.sh",
             "deploiement": ROOT / "scripts" / "deploiement.py", "apercu": ROOT / "scripts" / "apercu.py", "lock": ROOT / "requirements-pipeline.lock",
             "ci": WF / "suptracker.yml"}

    def __init__(self, src: dict | None = None):
        self.over = src or {}

    def src(self, k: str) -> str:
        return self.over.get(k) or self.FILES[k].read_text(encoding="utf-8")

    def mod(self, k: str):
        m = types.ModuleType(k + "_rt")
        m.__file__ = str(self.FILES[k])
        exec(compile(self.src(k), m.__file__, "exec"), m.__dict__)  # noqa: S102
        return m


def etapes(wf: str, job: str) -> list[dict]:
    import yaml
    return yaml.safe_load(wf)["jobs"][job]["steps"]


@check("PU1 a production version: deployed without the site's address, checked, put online, the live site checked, an issue on failure")
def pu1(c: Ctx):
    import yaml
    wf = c.src("deploy")
    ets, bad = etapes(wf, "deploy"), []
    i = {k: next((n for n, e in enumerate(ets) if cle in (e.get("run") or "")), None)
         for k, cle in (("deploy", "vercel deploy --prebuilt"), ("verif", "apercu.py\" \"$URL\""), ("ligne", 'deploiement.py" promouvoir'),
                        ("site", "--expected-commit"), ("ticket", "gh issue create"))}
    if None in i.values():
        return False, f"missing steps {[k for k, v in i.items() if v is None]}"
    if not i["deploy"] < i["verif"] < i["ligne"] < i["site"] < i["ticket"]:
        bad.append(("order", i))
    d = ets[i["deploy"]]["run"]
    if 'if [ "$PRODUCTION" = "true" ]; then attente=--skip-domain; else attente=; fi' not in d or "vercel deploy --prebuilt $flag $attente " not in d:
        bad.append("a production version takes the site's address at once")
    for k in ("verif", "ligne", "site"):
        if ets[i[k]].get("if") != f"steps.utile.outputs.deploy == 'true' && {PROD}":
            bad.append((k, "condition", ets[i[k]].get("if")))
    if ets[i["ticket"]].get("if") != f"failure() && steps.utile.outputs.deploy == 'true' && {PROD}":
        bad.append("the issue's condition")
    if any(e.get("continue-on-error") for e in ets) or "|| true" in "".join(ets[i[k]]["run"] for k in ("verif", "ligne", "site")):
        bad.append("a failure is passed over")
    if yaml.safe_load(wf)["permissions"].get("issues") != "write":
        bad.append("the issue cannot be opened")
    for k in ("verif", "ligne"):
        if ets[i[k]]["env"].get("URL") != "${{ steps.deploy.outputs.url }}":
            bad.append((k, "not this deployment's address"))
    if ets[i["verif"]]["env"].get("SHA") != "${{ steps.utile.outputs.sha }}" or '--sha "$SHA"' not in ets[i["verif"]]["run"]:
        bad.append("the checked version is not asked for its commit")
    if ets[i["ligne"]]["run"].strip() != 'python3 "$RUNNER_TEMP/deploiement.py" promouvoir --url "$URL" --sha "$SHA"' or \
            ets[i["ligne"]]["env"].get("SHA") != "${{ steps.utile.outputs.sha }}" or "VERCEL_TOKEN" not in ets[i["ligne"]]["env"]:
        bad.append("the put-online step takes another version, or has no key")
    # 2026-12-25: `vercel promote` asks who the user is; the key limited to the project is nobody (404), the first version stayed aside
    if any(re.search(r"^\s*vercel (promote|alias|rollback|whoami)\b", e.get("run") or "", re.M) for e in ets):
        bad.append("a Vercel command that needs a user")
    if 'cp scripts/apercu.py "$RUNNER_TEMP/apercu.py"' not in wf or wf.index("cp scripts/apercu.py") > wf.index("bundle.py --elaguer"):
        bad.append("the check's script is pruned before it is kept")
    # independent review: apercu.py imports nodefile.py, which was not kept: every check crashed, and no version would have gone online.
    # The REAL scripts, alone in a folder with exactly the files the workflow keeps, must start and refuse a foreign address by themselves
    garde = re.findall(r'cp scripts/(\w+\.py) "\$RUNNER_TEMP/\1"', wf[:wf.index("bundle.py --elaguer")])
    with tempfile.TemporaryDirectory() as d:
        for f in garde:
            (Path(d) / f).write_bytes((ROOT / "scripts" / f).read_bytes())
        env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
        for f, args in (("apercu.py", ["https://example.org", "--sha", "abc1234", "--no-browser"]), ("monitor.py", ["--help"]),
                        ("deploiement.py", ["promouvoir", "--url", "https://example.org", "--sha", "abc1234"])):
            r = subprocess.run([sys.executable, str(Path(d) / f), *args], cwd=d, env=env, capture_output=True, text=True, timeout=60)
            if f not in garde or "Traceback" in r.stderr or r.returncode not in (0, 1, 2) or (f == "apercu.py" and "example.org" not in r.stdout + r.stderr):
                bad.append((f, "does not start from the kept files", (r.stderr or r.stdout)[-160:]))
    return not bad, f"{len(ets)} steps; problems {bad[:3]}"


def _joue(run: str, codes: list[int], force: str = "") -> tuple[int, int, str]:
    """The step in bash (GitHub's own flags) with a false apercu.py that answers `codes` in turn: exit code, tries, output."""
    with tempfile.TemporaryDirectory() as d:
        p = Path(d)
        (p / "apercu.py").write_text("import sys,json\np=%r\nn=json.load(open(p))\ncodes=%r\njson.dump(n+1,open(p,'w'))\n"
                                     "assert sys.argv[1:]==['https://x.vercel.app','--sha','a'*40,'--no-browser'],sys.argv\nsys.exit(codes[min(n,len(codes)-1)])\n"
                                     % (str(p / "n"), codes))
        (p / "n").write_text("0")
        (p / "sleep").write_text("#!/bin/sh\nexit 0\n")
        (p / "sleep").chmod(0o755)
        r = subprocess.run(["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", run], capture_output=True, text=True, timeout=60,
                           env={**os.environ, "RUNNER_TEMP": d, "URL": "https://x.vercel.app", "SHA": "a" * 40, "FORCE": force, "PATH": f"{d}:{os.environ['PATH']}"})
        return r.returncode, int((p / "n").read_text()), r.stdout + r.stderr


@check("PU2 the check step replayed: green goes on, three failures stop, a passing trouble does not, a protected address stops, except on a run by hand")
def pu2(c: Ctx):
    run = next((e["run"] for e in etapes(c.src("deploy"), "deploy") if 'apercu.py" "$URL"' in (e.get("run") or "")), "")
    bad = []
    for nom, codes, rc, n, mot in (("green", [0], 0, 1, ""), ("broken", [1], 1, 3, "::error::"), ("a cold start", [1, 0], 0, 2, ""),
                                   ("an address refused", [2], 1, 3, "::error::"), ("protected", [3], 1, 1, "BYPASS_SECRET"), ("protected, by hand", [3], 0, 1, "::warning::"),
                                   ("broken, by hand", [1], 1, 3, "::error::")):
        g = _joue(run, codes, "true" if "by hand" in nom else "")
        if g[0] != rc or g[1] != n or mot not in g[2] or ("::error::" in g[2]) != bool(rc):
            bad.append((nom, g[0], g[1], g[2][-120:]))
    return not bad, f"7 situations; problems {bad[:3]}"


@check("PU3 a version refused by its check is never « the previous deployment »")
def pu3(c: Ctx):
    P = c.mod("deploiement").precedent
    d = lambda n, sha, **k: {"readyState": "READY", "target": "production", "created": n, "meta": {"commit": sha * 40, "branche": "main"}, **k}  # noqa: E731
    vieux, refuse = d(1, "a", readySubstate="PROMOTED"), d(2, "b", readySubstate="STAGED")
    cas = [("refused then nothing", [refuse, vieux], "production", "a" * 40), ("only a refused one", [refuse], "production", ""),
           ("promoted", [d(3, "c", readySubstate="PROMOTED"), refuse, vieux], "production", "c" * 40),
           ("no mark (older deployments)", [d(4, "d"), vieux], "production", "d" * 40),
           ("a preview has no such mark", [{**d(5, "e", readySubstate="STAGED"), "target": None}], "preview", "e" * 40)]
    bad = [(n, g[:4], w[:4]) for n, ds, t, w in cas if (g := P(ds, "main", t)) != w]
    return not bad, f"{len(cas)} histories; problems {bad}"


@check("PU4 a new version is not judged on the visitors' last two days, nor on the statistics store")
def pu4(c: Ctx):
    import monitor as M
    A = c.mod("apercu")
    vrai = A.monitor.checks
    A.monitor.checks = lambda *a, **k: [("readyz", True, "")] + [(n, False, "") for n in M.VECU]
    try:
        code, res = A.run("https://x.vercel.app", None, "", False, fetch=lambda *a, **k: (200, {}, b'{"commit": "abc"}', 0.1))
    finally:
        A.monitor.checks = vrai
    A.monitor.EXTRA.clear()
    A.monitor.ONLY_SAME_ORIGIN = False
    ok = code == 0 and [n for n, _, _ in res] == ["contrôle du site : readyz", "réponses préchauffées"] and len(M.VECU) == 4
    return ok, f"code {code}, {len(res)} check(s) kept of {2 + len(M.VECU)}"


@check("PU9 the put-online call: this commit's production version, a refusal is red, the key never printed")
def pu9(c: Ctx):
    D, bad = c.mod("deploiement"), []
    sha, url = "a" * 40, "https://site-abc-equipe.vercel.app"
    bonne = {"id": "dpl_X1", "target": "production", "readyState": "READY", "meta": {"commit": sha}}

    def joue(dep=(200, bonne), post=(201, {}), etats=("succeeded",), u=url, cible="dpl_X1"):
        vus, reste = [], list(etats)

        def demander(m, ch):
            vus.append((m, ch))
            if ch.startswith("/v13/"):
                return dep
            if m == "POST":
                if isinstance(post, Exception):
                    raise post
                return post
            if ch != "/v9/projects/prj_1?rollbackInfo=true":      # Vercel: null in every other answer
                return 200, {"lastAliasRequest": None}
            e = reste.pop(0) if len(reste) > 1 else reste[0]
            if e == "coupure":
                raise TimeoutError("lent")
            return (200, {"lastAliasRequest": {"toDeploymentId": cible, "jobStatus": e}}) if e else (403, {})
        try:
            ok, dit = D.promouvoir(u, sha, "prj_1", demander, attendre=lambda s: None)
        except OSError as e:
            ok, dit = None, repr(e)
        return ok, dit, vus
    ok, dit, vus = joue(etats=("pending", "coupure", "succeeded"))
    if not ok or "mise en ligne" not in dit or vus[:2] != [("GET", "/v13/deployments/site-abc-equipe.vercel.app"), ("POST", "/v10/projects/prj_1/promote/dpl_X1")] or len(vus) != 5:
        bad.append(("the good version", ok, dit, vus[:3]))
    for nom, kw, mot in (("another commit", {"dep": (200, {**bonne, "meta": {"commit": "b" * 40}})}, "ce commit"), ("a preview", {"dep": (200, {**bonne, "target": None})}, "production"),
                         ("not ready", {"dep": (200, {**bonne, "readyState": "ERROR"})}, "prête"), ("unreadable", {"dep": (404, {})}, "404"),
                         ("a strange id", {"dep": (200, {**bonne, "id": "../x"})}, "illisible"), ("a foreign address", {"u": "https://example.org"}, "inattendu"),
                         ("an address with a path", {"u": url + "/x"}, "inattendu")):
        ok, dit, vus = joue(**kw)
        if ok or mot not in dit or any(m == "POST" for m, _ in vus):
            bad.append((nom, ok, dit))
    for nom, kw, mot in (("refused", {"post": (403, {"error": {"code": "forbidden"}})}, "forbidden"), ("queued", {"post": (202, {})}, "attente"),
                         ("failed", {"etats": ("pending", "failed")}, "échoué")):
        ok, dit, _ = joue(**kw)
        if ok or mot not in dit:
            bad.append((nom, ok, dit))
    for nom, kw in (("another move read", {"cible": "dpl_Y"}), ("state unreadable", {"etats": (None,)}), ("network down", {"etats": ("coupure",)}),
                    ("the answer lost", {"post": TimeoutError("lent")}), ("nothing to move", {"etats": ("skipped",)})):
        ok, dit, vus = joue(**kw)
        if not ok or "contrôle du site" not in dit or len(vus) > 30:
            bad.append((nom, ok, dit, len(vus)))
    # the real call, on a false server: method, address, team, key in the header, an error answer returned
    import http.server
    import threading
    recu = []

    class H(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            recu.append((self.command, self.path, self.headers.get("Authorization"), self.rfile.read(int(self.headers.get("Content-Length") or 0))))
            self.send_response(403)
            self.end_headers()
            self.wfile.write(b'{"error":{"code":"forbidden"}}')

        def log_message(self, *a):
            pass
    srv = http.server.HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        if D.HOTE != "https://api.vercel.com":
            bad.append(("the key goes elsewhere", D.HOTE))
        D.HOTE = f"http://127.0.0.1:{srv.server_port}"
        try:
            r = D.appel("POST", "/v10/x", "cle-secrete", "team_1")
            D.appel("POST", "/v9/y?a=1", "cle-secrete", "team_1")
        except OSError as e:
            r = repr(e)
    finally:
        srv.shutdown()
        srv.server_close()
    if r != (403, {"error": {"code": "forbidden"}}) or recu != [("POST", "/v10/x?teamId=team_1", "Bearer cle-secrete", b"{}"), ("POST", "/v9/y?a=1&teamId=team_1", "Bearer cle-secrete", b"{}")]:
        bad.append(("the call", r, recu))
    # the command: a crash or a refusal is exit 1, and the key is never in the output
    env = {**os.environ, "VERCEL_TOKEN": "cle-secrete", "VERCEL_PROJECT_ID": "prj_1", "VERCEL_ORG_ID": "team_1", "PYTHONDONTWRITEBYTECODE": "1"}
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "deploiement.py"
        f.write_text(c.src("deploiement").replace("https://api.vercel.com", "http://127.0.0.1:9"), encoding="utf-8")
        p = subprocess.run([sys.executable, str(f), "promouvoir", "--url", url, "--sha", sha], env=env, capture_output=True, text=True, timeout=60)
    if p.returncode != 1 or "::error::Vercel ne répond pas" not in p.stdout or "cle-secrete" in p.stdout + p.stderr:
        bad.append(("no answer", p.returncode, (p.stdout + p.stderr)[-160:]))
    return not bad, f"18 situations; problems {bad[:3]}"


def _paquets(txt: str) -> dict:
    out = {}
    for bloc in re.split(r"\n(?=[A-Za-z0-9])", "\n" + "\n".join(x for x in txt.splitlines() if not x.lstrip().startswith("#"))):
        m = re.match(r"\s*([A-Za-z0-9._-]+)(\S*)", bloc)
        if m:
            out[m.group(1).lower().replace("_", "-").replace(".", "-")] = (m.group(2), re.findall(r"--hash=(\S+?):([0-9a-f]+)", bloc))
    return out


@check("PU5 the lock file: exact, digested, faithful to the list and to the site's own versions; every workflow installs it")
def pu5(c: Ctx):
    from packaging.requirements import Requirement
    from packaging.version import Version
    lock, bad = _paquets(c.src("lock")), []
    for n, (v, h) in lock.items():
        if not re.fullmatch(r"==[0-9][0-9A-Za-z.]*", v):
            bad.append((n, "not one version", v))
        if not h or any(a != "sha256" or len(x) != 64 for a, x in h):
            bad.append((n, "no digest"))
    demandes = [ln.split("#")[0].strip() for f in ("requirements.txt", "requirements-pipeline.txt") for ln in (ROOT / f).read_text().splitlines()]
    n = 0
    for ln in demandes:
        if ln and not ln.startswith("-r"):
            r, n = Requirement(ln), n + 1
            got = lock.get(r.name.lower().replace("_", "-").replace(".", "-"))
            if not got or Version(got[0][2:]) not in r.specifier:
                bad.append((r.name, "asked", str(r.specifier), "locked", got and got[0]))
    libres = [f.name for f in sorted(WF.glob("*.yml")) if re.search(r"pip install[^\n]*requirements-pipeline\.txt", c.src("ci") if f.name == "suptracker.yml" else
                                                                   c.src("data") if f.name == "suptracker-data.yml" else f.read_text())]
    poses = sum(f.read_text().count("pip install --require-hashes -r requirements-pipeline.lock") for f in WF.glob("*.yml"))
    if libres or poses < 9:
        bad.append(("workflows that still install the floating list", libres, poses))
    if "requirements*'" not in c.src("data"):
        bad.append("a new lock file does not rebuild the warehouse")
    return not bad, f"{len(lock)} packages, {n} asked, {poses} installs; problems {bad[:3]}"


@check("PU6 the installed packages never see the key that writes to the repository, nor the one that deploys")
def pu6(c: Ctx):
    bad = []
    ets = etapes(c.src("data"), "build-data")
    co = next(e for e in ets if str(e.get("uses", "")).startswith("actions/checkout"))
    if (co.get("with") or {}).get("persist-credentials") is not False:
        bad.append("the build job keeps the key in .git/config")
    porte = [e.get("name") for e in ets if "github.token" in json.dumps(e.get("env") or {}) or "secrets." in json.dumps(e.get("env") or {})]
    if porte:                       # audit 14: the job « publier » holds the key, and installs nothing (redteam_construit.py)
        bad.append(("steps holding the key", porte))
    for e in etapes(c.src("deploy"), "deploy"):
        if re.search(r"\b(pip|npm) install\b", e.get("run") or "") and "secrets." in json.dumps(e.get("env") or {}):
            bad.append(("installs with a secret at hand", e.get("name")))
    return not bad, f"problems {bad}"


@check("PU7 git_push_retry.sh with a key: pushed, seen by git, written nowhere; without a key as before")
def pu7(c: Ctx):
    bad, cle = [], "ghs_factice0123456789"
    with tempfile.TemporaryDirectory() as d:
        g = lambda *a, cwd: subprocess.run(["git", *a], cwd=cwd, capture_output=True, text=True, check=True, timeout=60).stdout.strip()  # noqa: E731
        p = Path(d)
        g("init", "-q", "--bare", "-b", "main", str(p / "origin.git"), cwd=d)
        g("clone", "-q", str(p / "origin.git"), str(p / "w"), cwd=d)
        w = p / "w"
        for k, v in (("user.name", "t"), ("user.email", "t@example.org"), ("commit.gpgsign", "false")):
            g("config", k, v, cwd=w)
        (p / "s.sh").write_text(c.src("push"))
        for tour, jeton in enumerate((None, cle, cle)):
            (w / f"f{tour}").write_text("x")
            g("add", ".", cwd=w)
            g("commit", "-qm", f"c{tour}", cwd=w)
            if tour == 0:
                g("push", "-q", "origin", "HEAD:main", cwd=w)
                (w / "f9").write_text("y")
                g("add", ".", cwd=w)
                g("commit", "-qm", "c9", cwd=w)
            env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")} | {"GIT_PUSH_WAIT": "0", "GIT_PUSH_ATTEMPTS": "2",
                   "GIT_PUSH_PRECHECK": f"git config --get http.https://github.com/.extraheader > {p}/vu{tour}; env > {p}/env{tour}; true"}
            if jeton:
                env["GIT_PUSH_TOKEN"] = jeton
            r = subprocess.run(["bash", str(p / "s.sh"), "main"], cwd=w, env=env, capture_output=True, text=True, timeout=60)
            if r.returncode or g("rev-parse", "main", cwd=p / "origin.git") != g("rev-parse", "HEAD", cwd=w):
                bad.append((tour, "not pushed", r.stdout[-200:] + r.stderr[-200:]))
                continue
            vu, want = (p / f"vu{tour}").read_text().strip(), f"AUTHORIZATION: basic {base64.b64encode(f'x-access-token:{cle}'.encode()).decode()}" if jeton else ""
            if vu != want:
                bad.append((tour, "git sees", vu[:30]))
            secret = base64.b64encode(f"x-access-token:{cle}".encode()).decode()
            if any(x in (w / ".git" / "config").read_text() + r.stdout + r.stderr for x in (cle, secret)):
                bad.append((tour, "the key is written"))
            if "GIT_PUSH_TOKEN" in (p / f"env{tour}").read_text():
                bad.append((tour, "the plain key is handed on"))
    return not bad, f"3 pushes; problems {bad[:3]}"


def _mut(src: str, a: str, b: str) -> str:
    assert src.count(a) >= 1, f"mutant anchor missing: {a[:70]!r}"
    return src.replace(a, b, 1)


def mutants(c: Ctx):
    d, da, p, de, ap, lo, ci = (c.src(x) for x in ("deploy", "data", "push", "deploiement", "apercu", "lock", "ci"))
    yield "PU1", "production online at once", {"deploy": _mut(d, "then attente=--skip-domain;", "then attente=;")}
    yield "PU1", "a preview without its address", {"deploy": _mut(d, "else attente=; fi", "else attente=--skip-domain; fi")}
    yield "PU1", "put online even when the check failed", {"deploy": _mut(d, "      - name: Put the version online\n        if: ", "      - name: Put the version online\n        if: always() && ")}
    yield "PU1", "a red check passed over", {"deploy": _mut(d, "      - name: Check the new version before students see it\n", "      - name: Check the new version before students see it\n        continue-on-error: true\n")}
    yield "PU1", "another commit accepted", {"deploy": _mut(d, 'apercu.py" "$URL" --sha "$SHA"', 'apercu.py" "$URL"')}
    yield "PU1", "no right to open the issue", {"deploy": _mut(d, "  issues: write ", "  issues: read ")}
    yield "PU1", "the script pruned", {"deploy": _mut(d, '          cp scripts/apercu.py "$RUNNER_TEMP/apercu.py"\n', "")}
    yield "PU1", "the promotion asks for a user", {"deploy": _mut(d, '        run: python3 "$RUNNER_TEMP/deploiement.py" promouvoir', '        run: vercel promote "$URL" # deploiement.py" promouvoir')}
    yield "PU1", "the promotion script pruned", {"deploy": _mut(d, '          cp scripts/deploiement.py "$RUNNER_TEMP/deploiement.py"\n', "")}
    yield "PU9", "another commit's version put online", {"deploiement": _mut(de, 'meta.get("commit") != sha or ', "")}
    yield "PU9", "a preview put online", {"deploiement": _mut(de, 'd.get("target") != "production" or ', "")}
    yield "PU9", "a refusal passed over", {"deploiement": _mut(de, "if not 200 <= code < 300:", "if False:")}
    yield "PU9", "a queued request called online", {"deploiement": _mut(de, "if code == 202:", "if code == 999:")}
    yield "PU9", "a failed move called online", {"deploiement": _mut(de, 'etat.get("jobStatus") == "failed"', "False")}
    yield "PU9", "Vercel's result never read", {"deploiement": _mut(de, "?rollbackInfo=true", "")}
    yield "PU9", "a passing trouble called a failure", {"deploiement": _mut(de, "        except OSError:                        # a", "        except KeyError:                       # a")}
    yield "PU9", "another version's move read", {"deploiement": _mut(de, 'etat.get("toDeploymentId") == ident', "True")}
    yield "PU9", "the wrong project call", {"deploiement": _mut(de, "/promote/{ident}", "/rollback/{ident}")}
    yield "PU9", "an error answer raised", {"deploiement": _mut(de, "code, brut = e.code, e.read()", "raise")}
    yield "PU9", "the team left out", {"deploiement": _mut(de, "urllib.parse.urlencode({'teamId': team})", "''")}
    yield "PU2", "a failure goes on", {"deploy": _mut(d, "le site garde la version précédente\"\n          exit 1", "le site garde la version précédente\"\n          exit 0")}
    yield "PU2", "one try only", {"deploy": _mut(d, "for i in 1 2 3; do\n            code=0;", "for i in 1; do\n            code=0;")}
    yield "PU2", "an unchecked version put online", {"deploy": _mut(d, 'if [ "$code" = 3 ] && [ "$FORCE" = "true" ]', 'if [ "$code" = 3 ]')}
    yield "PU2", "no way out by hand", {"deploy": _mut(d, 'if [ "$code" = 3 ] && [ "$FORCE" = "true" ]', 'if [ "$code" = 9 ]')}
    yield "PU3", "a refused version counts", {"deploiement": _mut(de, 'd.get("readySubstate") == "STAGED"', "False")}
    yield "PU3", "only marked versions count", {"deploiement": _mut(de, 'd.get("readySubstate") == "STAGED"', 'd.get("readySubstate") != "PROMOTED"')}
    yield "PU4", "the visitors' days judge the version", {"apercu": _mut(ap, " if n not in monitor.VECU", "")}
    yield "PU5", "a floating version", {"lock": re.sub(r"(?m)^pikepdf==\S+", "pikepdf>=9", lo, count=1)}
    yield "PU5", "a digest missing", {"lock": re.sub(r"(?ms)^(xlrd==\S+) \\\n.*?(?=^[a-z#]|\Z)", r"\1\n", lo, count=1)}
    yield "PU5", "another DuckDB than the site's", {"lock": _mut(lo, "duckdb==2.0.0", "duckdb==2.0.1")}
    yield "PU5", "a package of the list forgotten", {"lock": re.sub(r"(?ms)^qrcode==.*?(?=^[a-z#])", "", lo, count=1)}
    yield "PU5", "the tests on the floating list", {"ci": _mut(ci, "pip install --require-hashes -r requirements-pipeline.lock", "pip install -r requirements-pipeline.txt")}
    yield "PU1", "a file the check imports not kept", {"deploy": _mut(d, '          cp scripts/nodefile.py "$RUNNER_TEMP/nodefile.py"          # apercu.py imports it\n', "")}
    yield "PU6", "the key kept by the checkout", {"data": _mut(da, "persist-credentials: false          # audit 10 PR 14", "persist-credentials: true          # audit 10 PR 14")}
    yield "PU6", "the key given to the build", {"data": _mut(da, "      - name: Build warehouse\n", "      - name: Build warehouse\n        env:\n          GITHUB_TOKEN: ${{ github.token }}\n")}
    yield "PU6", "the tools installed beside the secret", {"deploy": _mut(d, '          if [ "$PRODUCTION" = "true" ]; then env=production;', '          npm install -g vercel@66.5.0\n          if [ "$PRODUCTION" = "true" ]; then env=production;')}
    yield "PU7", "the key written in the configuration", {"push": _mut(p, "  export GIT_CONFIG_VALUE_0\n", "  export GIT_CONFIG_VALUE_0\n  git config http.https://github.com/.extraheader \"$GIT_CONFIG_VALUE_0\"\n")}
    yield "PU7", "the key not given to git", {"push": _mut(p, "export GIT_CONFIG_COUNT=1", "export GIT_CONFIG_COUNT=0")}
    yield "PU7", "the key handed on", {"push": _mut(p, "  unset GIT_PUSH_TOKEN\n", "")}


@check("PU8 wiring, and every seeded bug is caught by the check it targets")
def pu8(c: Ctx):
    bad = []
    if not (ROOT / "tests" / "test_publier.py").exists() or "tests/test_publier.py" not in (ROOT / "tests" / "durations.json").read_text():
        bad.append("test file or CI duration missing")
    if "redteam_publier" not in (ROOT / "README.md").read_text(encoding="utf-8"):
        bad.append("README section missing")
    if "Mise en ligne en échec" not in (ROOT / "docs" / "incident.md").read_text(encoding="utf-8") or "Mise en ligne en échec" not in c.src("deploy"):
        bad.append("the runbook does not know the issue's title")
    par, n = {f.check_name.split()[0]: f for f in CHECKS}, 0
    for cible, nom, src in mutants(c):
        n += 1
        try:
            ok, _d = par[cible](Ctx(src))
        except Exception as e:  # noqa: BLE001
            ok = False
            bad.append((cible, nom, f"the mutant crashes: {type(e).__name__} {e}"))
        if ok:
            bad.append((cible, nom, "NOT caught"))
    return not bad, f"{n} seeded bugs; problems {bad[:4]}"


def run(checks: set[str] | None = None) -> list[dict]:
    out, c = [], Ctx()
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
    ap.add_argument("--checks", default=None)
    ap.add_argument("--real", action="store_true", help="accepted for the common command line; nothing here reads the warehouse")
    a = ap.parse_args()
    res = run(set(a.checks.split(",")) if a.checks else None)
    for r in res:
        print(("PASS " if r["ok"] else "FAIL ") + r["check"] + f" ({r['s']}s)\n     " + str(r["detail"])[:900])
    print(f"{sum(r['ok'] for r in res)}/{len(res)} checks passed")
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    sys.exit(main())
