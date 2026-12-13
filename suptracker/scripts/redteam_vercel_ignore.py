"""Red team of Vercel's ignored build step (owner, 2026-12-07: « consommer moins, gratuit, et utile dans tous les cas »).

    python scripts/redteam_vercel_ignore.py

On 2026-12-07 the free Vercel account was blocked (every page answered 402): 168 pushes to main in 30 days each rebuilt the
whole site (about 200 MB), and every push to a work branch built a preview. `vercel_ignore.sh` (vercel.json `ignoreCommand`)
now skips a build when no file the function carries changed since the branch's last successful deployment, and a preview
when only data/ changed. A skipped build that was needed would leave the live site behind its code, so every doubt builds.

  VI1 the script's matcher = the repository's model of Vercel's reading (`redteam_metiers.vercel_ignored`), path by path,
      on every file the repository tracks under suptracker/ (a real git repository holding them all)
  VI2 behaviour on real git repositories: no previous deployment, a commit missing from the clone, a forced build -> build;
      a harvest-only push or a change outside suptracker/ -> skip; code, a deletion, a rename out of the bundle, a non-ASCII
      name -> build; the warehouse alone -> build on production, skip on a preview
  VI3 wiring: vercel.json calls the script, the script ships (not ignored), needs only bash and git, exits 0 only to skip
  VI4 replay of the branch's own history: every push the script skips changed no deployed file (independent re-derivation);
      the count of skipped pushes is printed
  VI5 mutation test: each seeded bug (always skip, a missing previous deployment skipped, ignored and deployed swapped,
      renames detected, previews built for data, production skipped for data) is caught
  VI6 docs: README section, CLAUDE.md rule, test file and its CI duration
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
SCRIPT = ROOT / "vercel_ignore.sh"
sys.path.insert(0, str(Path(__file__).resolve().parent))
import memoire  # noqa: E402  (A5.3: CLAUDE.md + .claude/rules)
CHECKS = []


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self):
        self.script = SCRIPT.read_text()
        self.ignore = (ROOT / ".vercelignore").read_text()
        self.vercel_json = (ROOT / "vercel.json").read_text() if (ROOT / "vercel.json").exists() else ""
        self.readme = (ROOT / "README.md").read_text() if (ROOT / "README.md").exists() else ""
        self.claude = memoire.texte() if bool(memoire.fichiers()) else ""
        self.durations = (ROOT / "tests" / "durations.json").read_text()


def git(cwd: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True).stdout.strip()


def world(tmp: Path, ignore: str, files: dict[str, str]) -> tuple[Path, str]:
    """A repository shaped like this one (suptracker/ + its .vercelignore + `files`), one commit; returns (repo, sha)."""
    repo = tmp / "repo"
    repo.mkdir()
    git(repo, "init", "-q", "-b", "main")
    git(repo, "config", "user.email", "t@example.invalid")
    git(repo, "config", "user.name", "t")
    git(repo, "config", "core.quotepath", "true")
    write(repo, {"suptracker/.vercelignore": ignore, **files})
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "base")
    return repo, git(repo, "rev-parse", "HEAD")


def write(repo: Path, files: dict[str, str | None]):
    for rel, text in files.items():
        p = repo / rel
        if text is None:
            p.unlink()
            continue
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)


def push(repo: Path, files: dict[str, str | None], msg: str = "change") -> str:
    write(repo, files)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "--allow-empty", "-m", msg)
    return git(repo, "rev-parse", "HEAD")


def run_script(script: Path, repo: Path, prev: str | None, env: dict | None = None,
               head: str | None = None) -> subprocess.CompletedProcess:
    e = {k: v for k, v in os.environ.items() if not k.startswith(("VERCEL_", "SUPTRACKER_FORCE"))}
    if prev is not None:
        e["VERCEL_GIT_PREVIOUS_SHA"] = prev
    if head is not None:
        e["VERCEL_IGNORE_HEAD"] = head
    e.update(env or {})
    return subprocess.run(["bash", str(script)], cwd=repo / "suptracker", capture_output=True, text=True, timeout=120, env=e,
                          check=False)


def tracked() -> list[str]:
    out = subprocess.run(["git", "ls-files", "-z", "suptracker"], cwd=REPO, capture_output=True, text=True, check=True).stdout
    return [f for f in out.split("\0") if f]


# ------------------------------------------------------------------ VI1 matcher = the repository's model of Vercel
def matcher_ok(script: Path, ignore: str) -> tuple[bool, str]:
    from redteam_metiers import vercel_ignored
    files = [f for f in tracked() if f != "suptracker/.vercelignore"]
    with tempfile.TemporaryDirectory() as d:
        repo, base = world(Path(d), ignore, {f: "" for f in files})
        push(repo, {f: "x" for f in files})
        r = run_script(script, repo, base, {"VERCEL_IGNORE_ALL": "1"})
    said = {ln.split("deployed file changed: ", 1)[1] for ln in r.stdout.splitlines() if "deployed file changed: " in ln}
    model = {f for f in files if not vercel_ignored(f, ignore)}
    only_script, only_model = sorted(said - model), sorted(model - said)
    ok = r.returncode == 1 and not only_script and not only_model and len(model) > 100
    return ok, (f"{len(files)} tracked files, {len(model)} deployed by the model, {len(said)} by the script; "
                f"script only {only_script[:3]}; model only {only_model[:3]}; exit {r.returncode}")


@check("VI1 the script's matcher = the repository's model of Vercel's reading, on every tracked file under suptracker/")
def vi1(c: Ctx):
    return matcher_ok(SCRIPT, c.ignore)


# ------------------------------------------------------------------ VI2 behaviour
BASE = {
    "suptracker/suptracker/api.py": "app\n",
    "suptracker/data/suptracker.duckdb": "w1\n",
    "suptracker/data/rapports/harvest/a.csv": "h1\n",
    "suptracker/data/jpo/e.csv": "j1\n",
    "suptracker/tests/test_x.py": "t\n",
    "suptracker/static/é l’été.js": "1\n",
    "suptracker/data/sources/é l’été.xlsx": "1\n",
    "CLAUDE.md": "c\n",
}
# (name, change, env, expected exit: 0 skip / 1 build)
CASES = [
    ("harvest only, production", {"suptracker/data/rapports/harvest/a.csv": "h2\n", "suptracker/data/jpo/e.csv": "j2\n"}, {}, 0),
    ("harvest only, preview", {"suptracker/data/rapports/harvest/a.csv": "h2\n"}, {"VERCEL_ENV": "preview"}, 0),
    ("outside suptracker/", {"CLAUDE.md": "c2\n"}, {}, 0),
    ("an ignored test file", {"suptracker/tests/test_x.py": "t2\n"}, {}, 0),
    ("an ignored non-ASCII name", {"suptracker/data/sources/é l’été.xlsx": "2\n"}, {}, 0),
    ("code, production", {"suptracker/suptracker/api.py": "app2\n"}, {}, 1),
    ("code, preview", {"suptracker/suptracker/api.py": "app2\n"}, {"VERCEL_ENV": "preview"}, 1),
    ("a deployed non-ASCII name", {"suptracker/static/é l’été.js": "2\n"}, {}, 1),
    ("a deployed file deleted", {"suptracker/suptracker/api.py": None}, {}, 1),
    ("the warehouse, production", {"suptracker/data/suptracker.duckdb": "w2\n"}, {"VERCEL_ENV": "production"}, 1),
    ("the warehouse, preview", {"suptracker/data/suptracker.duckdb": "w2\n"}, {"VERCEL_ENV": "preview"}, 0),
    ("warehouse + code, preview", {"suptracker/data/suptracker.duckdb": "w2\n", "suptracker/suptracker/api.py": "a3\n"},
     {"VERCEL_ENV": "preview"}, 1),
    ("the ignore file itself", {"suptracker/.vercelignore": "tests/\n"}, {}, 1),
    ("a forced build", {"CLAUDE.md": "c2\n"}, {"SUPTRACKER_FORCE_BUILD": "1"}, 1),
]


def behaviour_ok(script: Path, ignore: str) -> tuple[bool, str]:
    bad, seen = [], {}
    with tempfile.TemporaryDirectory() as d:
        repo, base = world(Path(d), ignore, BASE)
        for name, change, env, want in CASES:
            git(repo, "reset", "-q", "--hard", base)
            push(repo, change, name)
            r = run_script(script, repo, base, env)
            seen[name] = r.returncode
            if r.returncode != want:
                bad.append((name, r.returncode, r.stdout.strip()[-160:]))
        git(repo, "reset", "-q", "--hard", base)
        # a rename of a deployed file into an ignored folder removes it from the bundle: build
        (repo / "suptracker/tests").mkdir(exist_ok=True)
        git(repo, "mv", "suptracker/suptracker/api.py", "suptracker/tests/api.py")
        git(repo, "commit", "-q", "-m", "rename")
        r = run_script(script, repo, base)
        seen["rename out of the bundle"] = r.returncode
        if r.returncode != 1:
            bad.append(("rename out of the bundle", r.returncode, r.stdout.strip()[-160:]))
        for name, prev in (("no previous deployment", None), ("previous commit not in the clone", "0" * 40)):
            r = run_script(script, repo, prev)
            seen[name] = r.returncode
            if r.returncode != 1:
                bad.append((name, r.returncode, r.stdout.strip()[-160:]))
    return not bad, f"exit codes {seen}; problems {bad[:4]}"


@check("VI2 real repositories: doubt, code, deletions, renames and non-ASCII names build; harvest and outside skip; "
       "the warehouse builds production only")
def vi2(c: Ctx):
    return behaviour_ok(SCRIPT, c.ignore)


# ------------------------------------------------------------------ VI3 wiring
def wiring_ok(c: Ctx, vercel_json: str | None = None, script: str | None = None, ignore: str | None = None) -> tuple[bool, str]:
    from redteam_metiers import vercel_ignored
    vercel_json = c.vercel_json if vercel_json is None else vercel_json
    script = c.script if script is None else script
    ignore = c.ignore if ignore is None else ignore
    bad = []
    try:
        cfg = json.loads(vercel_json)
    except ValueError:
        cfg = None
    # sprint A5.2 step 2: Vercel's git deployments are off (the deploy workflow builds on a runner and runs the same script)
    if cfg != {"git": {"deploymentEnabled": False}, "ignoreCommand": "bash vercel_ignore.sh"}:
        bad.append(f"vercel.json {cfg!r}")
    for f in ("suptracker/vercel_ignore.sh", "suptracker/vercel.json"):
        if vercel_ignored(f, ignore):
            bad.append(f"{f} dropped by .vercelignore")
    if not script.startswith("#!/usr/bin/env bash") or "set -u" not in script:
        bad.append("bash header or set -u")
    if any(w in script for w in ("python", "node ", "curl", "wget")):
        bad.append("a tool other than bash and git")
    lines = [ln.strip() for ln in script.splitlines() if not ln.strip().startswith("#")]
    exits0 = [ln for ln in lines if "exit 0" in ln]
    if exits0 != ['skip() { echo "vercel_ignore: skip ($1)"; exit 0; }']:
        bad.append(f"exit 0 outside skip(): {exits0}")
    if not lines or not lines[-1].startswith("build "):
        bad.append("the last word is not build")
    return not bad, f"problems {bad}"


@check("VI3 wiring: vercel.json calls the script, both ship, bash and git only, exit 0 only in skip(), build by default")
def vi3(c: Ctx):
    return wiring_ok(c)


# ------------------------------------------------------------------ VI4 replay of this branch's history
def replay(script: Path, ignore_now: str, n: int = 80) -> tuple[bool, str]:
    from redteam_metiers import vercel_ignored
    try:
        log = git(REPO, "log", "--first-parent", f"-{n}", "--format=%H %P").splitlines()
    except subprocess.CalledProcessError as e:
        return True, f"skipped (git: {e})"
    has = lambda sha: subprocess.run(["git", "cat-file", "-e", f"{sha}^{{commit}}"], cwd=REPO, check=False).returncode == 0
    pairs = [ln.split()[:2] for ln in log if len(ln.split()) >= 2 and has(ln.split()[1])]
    if not pairs:
        return True, "skipped (a shallow clone with no parent to replay: CI checks out one commit)"
    wrong, skipped = [], 0
    for head, prev in pairs:
        r = subprocess.run(["bash", str(script)], cwd=ROOT, capture_output=True, text=True, timeout=120, check=False,
                           env={**{k: v for k, v in os.environ.items() if not k.startswith("VERCEL_")},
                                "VERCEL_GIT_PREVIOUS_SHA": prev, "VERCEL_IGNORE_HEAD": head})
        if r.returncode != 0:
            continue
        skipped += 1
        ignore = subprocess.run(["git", "show", f"{head}:suptracker/.vercelignore"], cwd=REPO, capture_output=True,
                                text=True, check=False).stdout or ignore_now
        changed = git(REPO, "diff", "--no-renames", "--name-only", prev, head, "--", "suptracker").splitlines()
        deployed = [f for f in changed if not vercel_ignored(f, ignore)]
        if deployed:
            wrong.append((head[:7], deployed[:3]))
    return not wrong, f"{len(pairs)} pushes replayed, {skipped} skipped; skipped with a deployed change {wrong[:3]}"


@check("VI4 replay of the branch's history: every skipped push changed no deployed file")
def vi4(c: Ctx):
    return replay(SCRIPT, c.ignore)


# ------------------------------------------------------------------ VI6 docs
def docs_ok(c: Ctx, readme: str | None = None, claude: str | None = None) -> tuple[bool, str]:
    readme = c.readme if readme is None else readme
    claude = c.claude if claude is None else claude
    bad = []
    if "## Fewer Vercel builds (owner, 2026-12-07)" not in readme:
        bad.append("README section")
    if "vercel_ignore.sh" not in claude or "redteam_vercel_ignore.py" not in claude:
        bad.append("CLAUDE.md rule")
    if not (ROOT / "tests" / "test_vercel_ignore.py").exists() or '"tests/test_vercel_ignore.py"' not in c.durations:
        bad.append("test file or its CI duration")
    return not bad, f"problems {bad}"


@check("VI6 docs: README section, CLAUDE.md rule, test file and its CI duration")
def vi6(c: Ctx):
    return docs_ok(c)


# ------------------------------------------------------------------ VI5 mutation test
MUTANTS = [
    ("always skip", 'build "$n deployed file(s) changed since ${prev:0:7}"', 'skip "mutant"', "behaviour"),
    ("no previous deployment skipped", '[ -n "$prev" ] || build "no previous deployment of this branch"',
     '[ -n "$prev" ] || skip "no previous deployment of this branch"', "behaviour"),
    ("ignored and deployed swapped", 'if [ -z "$src" ]; then', 'if [ -n "$src" ]; then', "matcher"),
    ("renames detected", "git diff --no-renames --name-only", "git diff --find-renames --name-only", "behaviour"),
    ("previews built for data", '[ "${VERCEL_ENV:-}" = "preview" ] && [ "$code" -eq 0 ]', "false", "behaviour"),
    ("production skipped for data", '[ "${VERCEL_ENV:-}" = "preview" ] && [ "$code" -eq 0 ]', '[ "$code" -eq 0 ]', "behaviour"),
    ("a missing commit skipped", "|| build \"previous deployment's commit not in the clone\"",
     "|| skip \"previous deployment's commit not in the clone\"", "behaviour"),
    ("data/ read as code", "case \"$path\" in suptracker/data/*) ;;", "case \"$path\" in suptracker/nodata/*) ;;", "behaviour"),
]


@check("VI5 mutation test: always skip, doubt skipped, ignored/deployed swapped, renames, data rules each caught")
def vi5(c: Ctx):
    caught, missed = 0, []
    for name, old, new, kind in MUTANTS:
        if old not in c.script:
            missed.append(f"{name} (anchor lost)")
            continue
        text = c.script.replace(old, new, 1)
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "vercel_ignore.sh"
            p.write_text(text)
            ok = (matcher_ok(p, c.ignore)[0] if kind == "matcher" else behaviour_ok(p, c.ignore)[0]) and wiring_ok(c, script=text)[0]
        if ok:
            missed.append(name)
        else:
            caught += 1
    for name, kw in (("vercel.json lost", {"vercel_json": ""}), ("the script ignored", {"ignore": c.ignore + "vercel_ignore.sh\n"}),
                     ("Vercel's git deployments back on", {"vercel_json": '{"ignoreCommand": "bash vercel_ignore.sh"}'})):
        if wiring_ok(c, **kw)[0]:
            missed.append(name)
        else:
            caught += 1
    for name, kw in (("README", {"readme": ""}), ("CLAUDE.md", {"claude": ""})):
        if docs_ok(c, **kw)[0]:
            missed.append(name)
        else:
            caught += 1
    return not missed, f"mutants caught {caught}/{caught + len(missed)}; missed {missed}"


def run(checks: set | None = None) -> list[dict]:
    if not shutil.which("git") or not shutil.which("bash"):
        return [{"check": "VI0 git and bash", "ok": False, "detail": "git or bash missing", "s": 0}]
    c = Ctx()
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
    ap.add_argument("--checks", default="")
    a = ap.parse_args(argv)
    res = run(set(a.checks.split(",")) - {""} or None)
    for r in res:
        print(("PASS " if r["ok"] else "FAIL ") + r["check"] + f" ({r['s']} s)\n       " + str(r["detail"])[:1500])
    print(f"\n{sum(r['ok'] for r in res)}/{len(res)} checks passed")
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    sys.exit(main())
