"""Red team of what our GitHub workflows run (plan of 2026-12-22, step 8; external audit P1-Sec).

EP1 every action is pinned to a commit (40 hex digits) with its version beside it, one commit per action: a moved tag changes nothing
EP2 every library installed by name is pinned (==); a requirements file is read as written. suptracker-versions installs the newest on purpose
EP3 no outside value is written into a command's text: only the matrix and our own jobs' results; the rest goes through the environment
EP4 the harvest's « Read the request » step, run here as written: each trigger gives its mode, a hostile request stays a plain value
EP7 the deployment's tools: installed only from .github/outils, every file by its digest (pip --require-hashes, npm ci), from the public registry
EP8 the alerts update or close only an issue our own workflow opened: anyone may open an issue with the same title (public repository)
EP5 mutation test: every seeded bug is caught by the check it targets
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
PIN = re.compile(r"^[\w.-]+/[\w./-]+@[0-9a-f]{40}$")
NEWEST_ON_PURPOSE = {"suptracker-versions.yml"}
OUR_OWN = re.compile(r"^\$\{\{ *(matrix\.\w+|needs\.[\w-]+\.result) *\}\}$")


def files() -> dict:
    fs = sorted((REPO / ".github" / "workflows").glob("*.yml")) + sorted((REPO / ".github" / "actions").glob("*/action.yml"))
    return {str(f.relative_to(REPO / ".github")): f.read_text(encoding="utf-8") for f in fs}


def steps(text: str) -> list[dict]:
    import yaml
    d = yaml.safe_load(text)
    if "runs" in d:
        return d["runs"]["steps"]
    return [s for j in d["jobs"].values() for s in j.get("steps", [])]


def ep1(wf: dict) -> list:
    bad, seen, n = [], {}, 0
    for f, t in wf.items():
        for m in re.finditer(r"^\s*(?:- )?uses: *(\S+)(.*)$", t, re.M):
            use, rest = m[1], m[2]
            if use.startswith("./"):
                continue
            n += 1
            if not PIN.match(use) or not re.match(r"\s+# v\d", rest):
                bad.append((f, use, rest.strip()))
                continue
            name, sha = use.split("@")
            seen.setdefault("/".join(name.split("/")[:2]), set()).add(sha)
    bad += [(a, "several commits", sorted(s)) for a, s in seen.items() if len(s) > 1]
    return bad + ([] if n >= 40 else [("actions found", n)])


def ep2(wf: dict) -> list:
    bad, n = [], 0
    for f, t in wf.items():
        for s in steps(t):
            for line in re.findall(r"pip install (.*)", s.get("run", "")):
                n += 1
                if re.match(r"(--require-hashes )?-r ", line) or f.split("/")[-1] in NEWEST_ON_PURPOSE:
                    continue
                bad += [(f, w) for w in line.replace('"', "").split() if not w.startswith("-") and not re.match(r"^[\w.-]+==[\w.]+$", w)]
            bad += [(f, w) for w in re.findall(r"npm install -g (\S+)", s.get("run", "")) if not re.search(r"@\d+\.\d+\.\d+$", w)]
    return bad + ([] if n >= 15 else [("installs found", n)])


def ep3(wf: dict) -> list:
    return [(f, s.get("name"), x) for f, t in wf.items() for s in steps(t)
            for x in re.findall(r"\$\{\{.*?\}\}", s.get("run", ""), re.S) if not OUR_OWN.match(x)]


def ep4(wf: dict) -> list:
    st = next((s for s in steps(wf["workflows/suptracker-rapports.yml"]) if s.get("id") == "req"), None)
    if not st or set(st.get("env") or {}) != {"SCHEDULE", "DEMANDE", "EVENT"}:
        return ["the request step does not receive SCHEDULE, DEMANDE and EVENT"]
    evil = 'live"; import os; os.system("touch pwned") #$(touch pwned)`touch pwned`'
    cases = [({"EVENT": "schedule", "SCHEDULE": "17 5 * * *", "DEMANDE": ""}, "quotidien"),
             ({"EVENT": "schedule", "SCHEDULE": "47 0 * 12,1-3 *", "DEMANDE": ""}, "criteres"),
             ({"EVENT": "workflow_dispatch", "SCHEDULE": "", "DEMANDE": "profil"}, "profil"),
             ({"EVENT": "push", "SCHEDULE": "", "DEMANDE": ""}, "repair"),
             ({"EVENT": "workflow_dispatch", "SCHEDULE": "", "DEMANDE": evil}, evil)]
    bad = []
    for env, mode in cases:
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "data" / "rapports").mkdir(parents=True)
            (Path(d) / "data" / "rapports" / "request.json").write_text(json.dumps({"mode": "repair", "budget_min": 7}))
            out, genv = Path(d) / "out", Path(d) / "env"
            prog = Path(d) / "step.sh"
            prog.write_text(st["run"])
            r = subprocess.run(["bash", str(prog)], cwd=d, capture_output=True, text=True, timeout=60,
                               env={**os.environ, **env, "GITHUB_OUTPUT": str(out), "GITHUB_ENV": str(genv)})
            got = dict(x.split("=", 1) for x in out.read_text().splitlines()) if out.exists() else {}
            if r.returncode or got.get("mode") != mode or got.get("budget") != ("150" if mode == "quotidien" else "7"):
                bad.append((env["EVENT"], env["DEMANDE"][:12], got, r.stderr[-200:]))
            if (Path(d) / "pwned").exists():
                bad.append("a request was run as a command")
    return bad


OUTILS = REPO / ".github" / "outils"
DEP = "workflows/suptracker-deploiement.yml"


def ep7(wf: dict, lock: str | None = None, req: str | None = None) -> list:
    lock = (OUTILS / "package-lock.json").read_text() if lock is None else lock
    req = (OUTILS / "requirements.txt").read_text() if req is None else req
    bad = []
    for s in steps(wf[DEP]):
        run = s.get("run", "")
        for line in re.findall(r"(?m)^\s*((?:pip|npm|npx|uvx?|curl|wget)\b.*)$", run):
            if not re.match(r"pip install --require-hashes -r \.\./\.github/outils/requirements\.txt(\s+#|$)|npm ci --prefix \.github/outils( --no-audit| --no-fund)*$|uv --version$", line):
                bad.append(("installed another way", line))
    d = json.loads(lock)["packages"]
    want = json.loads((OUTILS / "package.json").read_text())["dependencies"]
    if set(want) != {"vercel"} or not re.fullmatch(r"\d+\.\d+\.\d+", want["vercel"]) or d["node_modules/vercel"]["version"] != want["vercel"] or d[""]["dependencies"] != want:
        bad.append(("vercel's version", want))
    for k, v in d.items():
        if k and (not re.match(r"sha512-[\w+/=]{80,}$", v.get("integrity", "")) or not v.get("resolved", "").startswith("https://registry.npmjs.org/")):
            bad.append(("npm package without its digest", k))
    noms = re.findall(r"(?m)^([\w.-]+)(\S*) *(\\\\?)$", req)
    if {n for n, _v, _c in noms} != {"uv", "brotli"} or any(not re.fullmatch(r"==[\d.]+", v) or not c for _n, v, c in noms) or len(re.findall(r"--hash=sha256:[0-9a-f]{64}", req)) < 2:
        bad.append(("python tools", noms))
    return bad


def ep8(wf: dict) -> list:
    bad, n = [], 0
    for f, t in wf.items():
        for q in re.findall(r"gh issue list (.*?)\)", t):
            n += 1
            if '--search "author:app/github-actions in:title ' not in q:
                bad.append((f, q[:90]))
        for num in re.findall(r"gh issue (?:comment|close|edit) (\S+)", t):
            if num not in ('"$num"', '"$upd"'):
                bad.append((f, "an issue named another way", num))
    return bad + ([] if n >= 12 else [("issue searches found", n)])


CHECKS = {"EP1": ep1, "EP2": ep2, "EP3": ep3, "EP4": ep4, "EP7": ep7, "EP8": ep8}
RAP = "workflows/suptracker-rapports.yml"
MUTANTS = [
    ("EP1", "a tag instead of a commit", RAP, re.compile(r"checkout@[0-9a-f]{40} # v4"), "checkout@v4"),
    ("EP1", "the version not written", RAP, re.compile(r"(checkout@[0-9a-f]{40}) # v4"), r"\1"),
    ("EP1", "one action at another commit", RAP, re.compile(r"(checkout@)[0-9a-f]"), r"\g<1>f"),
    ("EP2", "a library without its version", "workflows/suptracker-jpo.yml", re.compile(r"pip install --require-hashes -r requirements-pipeline.lock"), "pip install httpx"),
    ("EP2", "a tool without its version", "workflows/suptracker-browser.yml", re.compile(r"playwright@[\d.]+"), "playwright"),
    ("EP7", "the CLI by its name again", DEP, re.compile(r"npm ci --prefix \.github/outils"), "npm install -g vercel@66.5.0"),
    ("EP7", "the digests not asked", DEP, re.compile(r"pip install --require-hashes -r"), "pip install -r"),
    ("EP7", "one more library by its name", DEP, re.compile(r"( +)uv --version"), r"\1pip install brotli==1.2.1"),
    ("EP8", "anyone's issue updated", "workflows/suptracker-monitor.yml", re.compile(r"author:app/github-actions in:title"), "in:title"),
    ("EP8", "an issue number written by hand", "workflows/suptracker-monitor.yml", re.compile(r'gh issue close "\$num"'), "gh issue close 1"),
    ("EP3", "the mode written into the commit command", "workflows/suptracker-lecture.yml", re.compile(r"reports: \$MODE"), "reports: ${{ inputs.mode }}"),
    ("EP3", "the asked mode written into the program", RAP, re.compile(r'os\.environ\.get\("DEMANDE"\)'), '"${{ inputs.mode }}"'),
    ("EP4", "the daily run forgotten", RAP, re.compile(r'"quotidien" if os\.environ\.get\("EVENT"\) == "schedule"'), '"quotidien" if False'),
    ("EP4", "the asked mode ignored", RAP, re.compile(r'os\.environ\.get\("DEMANDE"\) or '), ""),
]


def ep5(wf: dict) -> list:
    missed = []
    for check, name, f, pat, new in MUTANTS:
        t, n = pat.subn(new, wf[f], count=1)
        if not n:
            missed.append(f"{name} (anchor missing)")
        elif not CHECKS[check]({**wf, f: t}):
            missed.append(name)
    lock, req = (OUTILS / "package-lock.json").read_text(), (OUTILS / "requirements.txt").read_text()
    for name, kw in (("a package without its digest", {"lock": re.sub(r'"integrity": "[^"]+"', '"integrity": ""', lock, count=1)}),
                     ("a package from elsewhere", {"lock": lock.replace("https://registry.npmjs.org/", "https://example.org/", 1)}),
                     ("another version of the CLI", {"lock": lock.replace('"vercel": "66.5.0"', '"vercel": "^66.5.0"', 1)}),
                     ("uv floating", {"req": req.replace("uv==0.13.10", "uv", 1)}),
                     ("no digest for uv", {"req": re.sub(r" \\\n    --hash=\S+", "", req, count=1)})):
        if (kw.get("lock", lock), kw.get("req", req)) == (lock, req):
            missed.append(f"{name} (anchor missing)")
        elif not ep7(wf, **kw):
            missed.append(name)
    return missed


def docs() -> list:
    dur = json.loads((ROOT / "tests" / "durations.json").read_text())
    need = {"README": "redteam_epingles.py" in (ROOT / "README.md").read_text(encoding="utf-8"), "CI duration": "tests/test_epingles.py" in dur}
    return [k for k, v in need.items() if not v]


def run() -> list[dict]:
    wf = files()
    todo = [("EP1 actions pinned to a commit", ep1), ("EP2 libraries and tools pinned", ep2), ("EP3 no outside value in a command's text", ep3),
            ("EP4 the harvest's request, run as written", ep4), ("EP7 the deployment's tools by their digests", ep7), ("EP8 only our own alerts are updated", ep8),
            (f"EP5 {len(MUTANTS) + 5} mutants", ep5), ("EP6 docs and wiring", lambda _w: docs())]
    out = []
    for name, fn in todo:
        try:
            bad = fn(wf)
        except Exception as e:  # noqa: BLE001
            bad = [f"crashed: {type(e).__name__}: {e}"]
        out.append({"check": name, "ok": not bad, "detail": str(bad[:5])})
    return out


def main() -> int:
    argparse.ArgumentParser(description=__doc__).parse_known_args()
    res = run()
    for r in res:
        print(("PASS " if r["ok"] else "FAIL ") + r["check"] + " | " + r["detail"])
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    sys.exit(main())
