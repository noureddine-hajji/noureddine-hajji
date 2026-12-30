"""Three test tiers (sprint A5, owner 2026-12-06): what the CI runs for a push.

    python scripts/tiers.py --base <commit> --head <commit> [--draft] [--event pull_request] [--github-output FILE]

1. « rapide » — a push to a DRAFT pull request: only the test files that read what the push changed (blast.py's
   readers of the touched code, « certain » and « possible », the test files and red teams the push edited, the test
   files that import an edited script, the readers of an edited stylesheet, page shell or other asset: test files and red
   teams naming the file), the importers of a package module whose diff touches a line outside every function (a constant,
   Codex), plus ALWAYS (the release and shard tables, front/ = app.js). The diff is the push's own
   (`before..after`), so a fix round runs the few files it concerns.
2. « complet » — a pull request that is ready for review (opened ready, `ready_for_review`, any push after), main's
   nightly run and a manual run: every shard, the timed job and the browser checks. A PR is merged only on a green `test`
   check, which only this tier writes.
   « Lighter pull requests » (owner, 2026-12-27): on a pull request the HEAVY files (the split mutation tests and the
   Robustesse red teams, a fifth of the suite's minutes) run only when the WHOLE pull request changes a file they reach
   (`skipped`, the diff from the fork point with main): the test file, its red team, their helper scripts and the package
   modules, followed from import to import and from file name to file name (`reach`), whatever function changed. A path
   under suptracker/data/, a BROAD path or no fork point leaves nothing out. The rule is wide on purpose: it decides what a
   merge does not test, so it leaves out little (README, « Lighter pull requests »: measured). The plan names the files
   left out; main runs every file every night, and suptracker-nuit.yml opens an issue on a red or cancelled night.
   « Rapide first » (owner, 2026-12-19: a third of the PR minutes went to complet runs cancelled by the next push or a
   back-to-draft push): a push to a READY pull request (`synchronize`) first runs the parallel test files of its own
   diff, the same selection as a draft push (`first`); every complet job waits for that pre-check and is skipped when it
   fails, so the `test` check is written red after a few minutes instead of a full run. No pre-check, straight to
   complet: `ready_for_review`, `opened`, `reopened` (no push diff: the draft pushes before it already ran their own
   rapide), a push touching a BROAD path (its selection is not what the push reads), a selection with nothing but ALWAYS
   (nothing reads the change: the pre-check would only delay the run) or planned over FIRST_MAX_SECONDS (the pre-check
   would cost a sizeable part of the run it guards). The timed and browser red teams of the selection are left to complet
   (13-20 minutes each: a pre-check that long would delay every green run).
3. « nuit » — main, every night: the whole « complet » tier, nothing left out, and the browser checks (suptracker-browser.yml).

A draft push that touches what EVERY test reads (BROAD: the build, the synthetic fixture, the sharding, the
requirements, this workflow, the warehouses) runs « complet ». Red team redteam_paliers.py (TI1-TI10).
"""
from __future__ import annotations

import argparse
import ast
import fnmatch
import json
import math
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
sys.path.insert(0, str(ROOT / "scripts"))

import blast  # noqa: E402

# sprint 8.2: static/app.js edited without front/, or the other way round, is said on the first draft push, not after a complet run
ALWAYS = ("tests/test_release.py", "tests/test_shards.py", "tests/test_decoupe.py")
TIMED = ("tests/test_analytics.py", "tests/test_janvier.py", "tests/test_planb.py", "tests/test_search.py")
HEAVY = re.compile(r"^tests/test_(?:\w+_mutants_\d+|robustesse\w*)\.py$")
BROAD = (
    re.compile(r"^suptracker/suptracker/(build|harmonize|ingest|config|schema|crosswalk|staging|precomp)\.py$"),
    re.compile(r"^suptracker/tests/(conftest|synthetic)\.py$"),
    re.compile(r"^suptracker/tests/durations\.json$"),
    re.compile(r"^suptracker/scripts/(tiers|blast|nodefile|jstext|browser_nightly)\.py$"),
    re.compile(r"^suptracker/(requirements[^/]*\.(?:txt|lock)|pyproject\.toml)$"),
    re.compile(r"^suptracker/data/entrepot\.json$"),           # sprint A5.2 step 2: a new pointer = new databases
    re.compile(r"^\.github/actions/entrepot/"),                # how every job fetches them
    re.compile(r"^\.github/workflows/suptracker\.yml$"),
)
SHARD_SECONDS = 3000          # planned seconds per rapide runner (the complet shards plan ~3,000 each)
HEAVY_SECONDS = 400           # a file planned at least this long gets a rapide runner of its own (PR #179: four
                              # robustesse real-data files, 2,695 planned s but 474-1,425 s each on CI, timed out together)
MAX_SHARDS = 8
BROWSER_PER_PART = 15         # browser red teams per rapide runner (the complet tier runs 46 over 3)
MAX_BROWSER_PARTS = 3
FIRST_MAX_SECONDS = 12000     # a ready push's pre-check only below this planned total (~a quarter of the ~46,000 s suite)


def changed(base: str, head: str, cwd: Path = REPO) -> list[str]:
    """Every path the push changed (repository-relative), the old name of a renamed file too."""
    out = blast.git("diff", "--name-only", "--no-renames", base, head, cwd=cwd)
    return [f for f in out.splitlines() if f]


def broad(paths: list[str]) -> list[str]:
    return [p for p in paths if any(r.search(p) for r in BROAD)]


def selection(base: str, head: str, paths: list[str], root: Path = ROOT, cwd: Path = REPO) -> list[str]:
    """The test files of a « rapide » run (relative to suptracker/), ALWAYS included. The red teams and test files are
    read in the working tree: the plan job checks out the head commit."""
    pre = str(root.relative_to(cwd)) + "/"
    files = set(ALWAYS)
    found = blast.scan(base, cwd=cwd, head=head)
    hits = blast.readers(found, root)
    files |= set(blast.tests_for(hits, root))
    for p in paths:
        if not p.startswith(pre):
            continue
        rel = p[len(pre):]
        if re.fullmatch(r"tests/test_\w+\.py", rel):
            files.add(rel)
        elif re.fullmatch(r"scripts/\w+\.py", rel):
            files |= importers(Path(rel).stem, root)
        elif re.fullmatch(r"suptracker/\w+\.py", rel) and module_level(base, head, p, cwd):
            files |= module_readers(Path(rel).stem, root)
        elif not rel.endswith((".py", ".js")) and not rel.startswith(("tests/", "scripts/", "data/")):
            files |= asset_readers(Path(rel).name, root)
    return sorted(f for f in files if (root / f).exists())


def module_level(base: str, head: str, path: str, cwd: Path = REPO) -> bool:
    """True when the diff changes a line of a package module outside every function and class (a constant, an import, a
    module-level table): blast.py reads units only, so their readers cannot be found by name (Codex)."""
    olds, news, _ = blast.hunks(base, path, cwd, head)
    for text, ranges in ((blast.old_text(base, path, cwd), olds), (blast.new_text(path, cwd, head), news)):
        units = blast.py_units(text)
        for lo, hi in ranges:
            if any(not any(a <= ln <= b for _, a, b in units) for ln in range(lo, hi + 1)):
                return True
    return False


def module_readers(stem: str, root: Path) -> set[str]:
    """The test files importing a package module, and the test files of every red team importing it. A part of the server (`api_*.py`,
    sprint 8.3) is read through its front door `api` or, as text, through scripts/apitext.py: nobody names the part itself."""
    noms = "|".join(map(re.escape, [stem, *(("api", "apitext") if stem.startswith("api_") else ())]))
    pat = re.compile(rf"\bimport[^\n]*(?<![\w.])(?:{noms})\b|\bsuptracker\.(?:{noms})\b|(?<![\w.-])(?:{noms})\.py\b")
    lecteurs = [re.escape(sc.stem) for sc in sorted(root.glob("scripts/*.py")) if pat.search(sc.read_text(encoding="utf-8"))]
    nomme = re.compile(rf"\b(?:{'|'.join(lecteurs)})\b") if lecteurs else pat         # `importers` of every one of them, each test read once
    return {str(t.relative_to(root)) for t in sorted(root.glob("tests/test_*.py")) if pat.search(x := t.read_text(encoding="utf-8")) or nomme.search(x)}


def importers(stem: str, root: Path) -> set[str]:
    """The test files naming a script (they import it or run it)."""
    return {str(t.relative_to(root)) for t in sorted(root.glob("tests/test_*.py"))
            if re.search(rf"\b{re.escape(stem)}\b", t.read_text(encoding="utf-8"))}


def asset_readers(name: str, root: Path) -> set[str]:
    """A file blast.py does not read (a stylesheet, the page shell, a font; Codex): the test files naming it, and the test
    files of every red team naming it."""
    pat = re.compile(rf"(?<![\w.-]){re.escape(name)}(?![\w-])")
    out = {str(t.relative_to(root)) for t in sorted(root.glob("tests/test_*.py")) if pat.search(t.read_text(encoding="utf-8"))}
    for sc in sorted(root.glob("scripts/*.py")):
        if pat.search(sc.read_text(encoding="utf-8")):
            out |= importers(sc.stem, root)
    return out


def browser_names(tests: list[str], suite: dict) -> list[str]:
    """The nightly browser red teams whose test file the selection runs."""
    return sorted(n for n in suite if f"tests/test_{n}.py" in tests)


def shards(tests: list[str], weights: dict[str, float], default: float = 60.0) -> int:
    total = sum(weights.get(t, default) for t in tests)
    heavy = sum(1 for t in tests if weights.get(t, default) >= HEAVY_SECONDS)
    return max(1, min(MAX_SHARDS, max(heavy, math.ceil(total / SHARD_SECONDS))))


def plan(event: str, draft: bool, base: str, head: str, root: Path = ROOT, action: str = "") -> dict:
    if event != "pull_request":
        return {"mode": "complet", "why": f"event {event}"}
    if not draft:
        return first_plan(action, base, head, root)
    paths = changed(base, head)
    wide = broad(paths)
    if wide:
        return {"mode": "complet", "why": f"draft push touching what every test reads: {wide[:5]}"}
    tests = selection(base, head, paths, root)
    sys.path.insert(0, str(root / "tests"))
    import conftest  # noqa: E402
    from browser_nightly import SUITE  # noqa: E402
    par = [t for t in tests if t not in TIMED]
    n = shards(par, conftest.weights())
    names = browser_names(tests, SUITE)
    parts = max(1, min(MAX_BROWSER_PARTS, math.ceil(len(names) / BROWSER_PER_PART)))
    return {"mode": "rapide", "why": f"draft push: {len(paths)} changed paths", "tests": par,
            "timed": [t for t in tests if t in TIMED], "browser": names,
            "shards": list(range(1, n + 1)), "browser_parts": list(range(1, parts + 1))}


def first_plan(action: str, base: str, head: str, root: Path = ROOT) -> dict:
    """A ready pull request: complet, after the rapide pre-check of the push's own parallel test files when it has one."""
    if action != "synchronize" or not base:
        return {"mode": "complet", "why": f"pull request ready for review ({action or 'no action'}): no push diff, no pre-check"}
    paths = changed(base, head)
    wide = broad(paths)
    if wide:
        return {"mode": "complet", "why": f"ready push touching what every test reads: {wide[:5]}, no pre-check"}
    par = [t for t in selection(base, head, paths, root) if t not in TIMED]
    if not set(par) - set(ALWAYS):
        return {"mode": "complet", "why": "ready push read by no test file: no pre-check"}
    sys.path.insert(0, str(root / "tests"))
    import conftest  # noqa: E402
    w = conftest.weights()
    total = sum(w.get(t, 60.0) for t in par)
    if total > FIRST_MAX_SECONDS:
        return {"mode": "complet", "why": f"ready push: pre-check of {total:.0f} planned s over {FIRST_MAX_SECONDS}, no pre-check"}
    return {"mode": "complet", "first": True, "why": f"ready push: rapide pre-check of {len(par)} files, then complet",
            "tests": par, "timed": [], "browser": [], "shards": list(range(1, shards(par, w) + 1)), "browser_parts": [1]}


# ---------------------------------------------------------------- what a heavy test file reaches (nu1, nu2: never by function)
FILE_NAME = re.compile(r"[\w./-]*\w\.\w+")
LISTINGS = ("glob", "rglob", "iglob", "iterdir", "listdir", "scandir", "walk")


class Reads:
    """What one file's text reads: the words of its imports and its quoted words (a module name), the file names it quotes,
    the patterns it lists a folder with or builds a name on. Docstrings and comments read nothing."""

    def __init__(self, path: Path, package: bool):
        text = path.read_text(encoding="utf-8")
        self.package = package
        self.words: set[str] = set()
        self.patterns: set[str] = set()
        if path.suffix != ".py":
            self.names = {m.lstrip("./") for m in FILE_NAME.findall(text)}
            return
        tree = ast.parse(text)
        docs = {id(n.value) for n in ast.walk(tree) if isinstance(n, ast.Expr)}
        self.names: set[str] = set()
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                self.words |= {w for a in n.names for w in a.name.split(".")}
            elif isinstance(n, ast.ImportFrom):
                self.words |= {*(n.module or "").split("."), *(a.name for a in n.names)}
            elif isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs:
                self.names |= {m.lstrip("./") for m in FILE_NAME.findall(n.value)}
                for m in re.finditer(r"\b(?:import|from)\b[^\n]*", n.value):      # code given to another Python
                    self.words |= set(re.findall(r"\w+", m.group(0)))
                if not package:             # the package is served without the scripts and the tests: it loads none by name
                    if re.fullmatch(r"\w+", n.value):
                        self.words.add(n.value)
                    if "ls-files" in n.value:
                        self.patterns.add("*")
            elif isinstance(n, ast.JoinedStr):      # f"redteam_{x}.py": any file of that shape
                shape = "".join(str(v.value) if isinstance(v, ast.Constant) else "*" for v in n.values).rsplit("/", 1)[-1]
                if re.fullmatch(r"[\w*.-]*\.\w+", shape):
                    self.patterns.add(shape)
            elif isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in LISTINGS and ast.unparse(n.func.value) != "ast":
                arg = n.args[0] if n.args and "glob" in n.func.attr else None
                if isinstance(arg, ast.Constant):
                    self.patterns.add(str(arg.value).rsplit("/", 1)[-1])
                elif not package:           # a package module lists data/ only, and a data path leaves nothing out
                    self.patterns.add("*")

    def follows(self, path: str) -> bool:
        """Does this text import or name the file at `path` (repository-relative)?"""
        parts = path.split("/")
        stem, _, suffix = parts[-1].rpartition(".")
        if suffix == "py" and (parts[-2] if stem == "__init__" else stem) in self.words:
            return True
        return any("/".join(parts[i:]) in self.names for i in range(len(parts)))      # « app.js », « static/app.js », ...

    def reads(self, path: str) -> bool:
        """The same, or the file has the shape of a pattern."""
        return self.follows(path) or any(fnmatch.fnmatch(Path(path).name, g) for g in self.patterns)


def reach(test: str, code: dict[str, Path], cache: dict[str, Reads], package: str) -> set[str]:
    """The files of `code` a test file reaches, itself included: import after import, file name after file name (a pattern is
    not followed: it counts for the changed paths, in `left_out`). A module of the package leads to the package only."""
    seen, todo = {test}, [test]
    while todo:
        f = todo.pop()
        if f not in cache:
            cache[f] = Reads(code[f], f.startswith(package))
        new = {g for g in code if g not in seen and (g.startswith(package) or not cache[f].package) and cache[f].follows(g)}
        seen |= new
        todo += sorted(new)
    return seen


def reached(root: Path = ROOT, pre: str = "suptracker/") -> dict[str, list[tuple[str, Reads]]]:
    """Every HEAVY test file -> the files it reaches (repository-relative), with what each one reads."""
    code = {pre + str(p.relative_to(root)): p for d in ("tests", "scripts", "suptracker", "suptracker/static")
            for p in sorted((root / d).glob("*")) if p.suffix in (".py", ".sh", ".js", ".mjs", ".cjs", ".html", ".css")}
    cache: dict[str, Reads] = {}
    return {f[len(pre):]: [(g, cache[g]) for g in sorted(reach(f, code, cache, pre + "suptracker/"))]
            for f in sorted(code) if HEAVY.search(f[len(pre):])}


def left_out(paths: list[str], heavy: dict[str, list[tuple[str, Reads]]]) -> list[str]:
    """The HEAVY test files that reach none of the changed `paths` (repository-relative)."""
    return [t for t, got in heavy.items() if not any(p == g or r.reads(p) for g, r in got for p in paths)]


def skipped(base: str, head: str, root: Path = ROOT, cwd: Path = REPO) -> list[str]:
    """The HEAVY test files a ready pull request may leave to main's nightly run: none when it touches a BROAD path or any
    path under data/, else those that reach no file the whole pull request changed (base: its fork point with main)."""
    paths = changed(base, head, cwd) if base else []
    if not paths or broad(paths) or any(p.startswith("suptracker/data/") for p in paths):
        return []
    try:
        return left_out(paths, reached(root))
    except (SyntaxError, UnicodeDecodeError):        # a file that cannot be read: run everything, its own test says it
        return []


def fork_point(head: str) -> str:
    """The pull request's fork point with main, '' when git cannot tell (then nothing is left out)."""
    try:
        return blast.git("merge-base", "origin/main", head).strip()
    except Exception:  # noqa: BLE001
        return ""


def resolve_base(base: str, head: str) -> str:
    """The push's own diff when `before` is an ancestor of the head, else the fork point with main."""
    if base and set(base) != {"0"}:
        ok = subprocess.run(["git", "merge-base", "--is-ancestor", base, head], cwd=REPO, capture_output=True).returncode == 0
        if ok:
            return base
    return blast.git("merge-base", "origin/main", head).strip()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--base", default="")
    ap.add_argument("--head", default="HEAD")
    ap.add_argument("--event", default="pull_request")
    ap.add_argument("--draft", action="store_true")
    ap.add_argument("--action", default="", help="the pull_request event's action (synchronize, ready_for_review, ...)")
    ap.add_argument("--github-output", type=Path, default=None)
    a = ap.parse_args(argv)
    head = blast.git("rev-parse", a.head).strip()
    pre = a.event == "pull_request" and (a.draft or (a.action == "synchronize" and bool(a.base)))
    p = plan(a.event, a.draft, resolve_base(a.base, head) if pre else "", head, action=a.action)
    fork = fork_point(head) if a.event == "pull_request" and not a.draft and p["mode"] == "complet" else ""
    p["skip"] = skipped(fork, head) if fork else []
    print(json.dumps(p, ensure_ascii=False, indent=1))
    if a.github_output:
        with a.github_output.open("a") as f:
            f.write(f"mode={p['mode']}\n")
            f.write(f"first={'true' if p.get('first') else ''}\n")
            f.write(f"tests={' '.join(p.get('tests', []))}\n")
            f.write(f"skip={' '.join(p['skip'])}\n")
            f.write(f"timed={' '.join(p.get('timed', []))}\n")
            f.write(f"browser={','.join(p.get('browser', []))}\n")
            f.write(f"shards={json.dumps(p.get('shards', [1]))}\n")
            f.write(f"browser_parts={json.dumps(p.get('browser_parts', [1]))}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
