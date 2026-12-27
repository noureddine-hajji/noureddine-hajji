"""Three test tiers (sprint A5, owner 2026-12-06): what the CI runs for a push.

    python scripts/tiers.py --base <commit> --head <commit> [--draft] [--event pull_request] [--github-output FILE]

1. « rapide » — a push to a DRAFT pull request: only the test files that read what the push changed (blast.py's
   readers of the touched code, « certain » and « possible », the test files and red teams the push edited, the test
   files that import an edited script, the readers of an edited stylesheet, page shell or other asset: test files and red
   teams naming the file), the importers of a package module whose diff touches a line outside every function (a constant,
   Codex), plus ALWAYS (the release and shard tables). The diff is the push's own
   (`before..after`), so a fix round runs the few files it concerns.
2. « complet » — a pull request that is ready for review (opened ready, `ready_for_review`, any push after), main's
   nightly run and a manual run: every shard, the timed job and the browser checks. A PR is merged only on a green `test`
   check, which only this tier writes.
   « Lighter pull requests » (owner, 2026-12-27): on a pull request the HEAVY files (the split mutation tests and the
   Robustesse red teams, a fifth of the suite's minutes) run only when the WHOLE pull request changes what they read
   (`skipped`, the diff from the fork point with main). The plan names the files left out; main runs every file every
   night, and its workflow suptracker-nuit.yml opens an issue on a red night. Any doubt (no fork point, a BROAD path) runs
   everything.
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

ALWAYS = ("tests/test_release.py", "tests/test_shards.py")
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
    """Every path the push changed (repository-relative)."""
    out = blast.git("diff", "--name-only", base, head, cwd=cwd)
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
    """The test files importing a package module, and the test files of every red team importing it."""
    pat = re.compile(rf"\bimport[^\n]*(?<![\w.]){re.escape(stem)}\b|\bsuptracker\.{re.escape(stem)}\b|(?<![\w.-]){re.escape(stem)}\.py\b")
    out = {str(t.relative_to(root)) for t in sorted(root.glob("tests/test_*.py")) if pat.search(t.read_text(encoding="utf-8"))}
    for sc in sorted(root.glob("scripts/*.py")):
        if pat.search(sc.read_text(encoding="utf-8")):
            out |= importers(sc.stem, root)
    return out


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


def skipped(base: str, head: str, root: Path = ROOT, cwd: Path = REPO) -> list[str]:
    """The HEAVY test files a ready pull request may leave to main's nightly run: none when it touches a BROAD path, else
    those that read nothing the whole pull request changed (base: its fork point with main)."""
    paths = changed(base, head, cwd) if base else []
    if not paths or broad(paths):
        return []
    kept = set(selection(base, head, paths, root, cwd))
    return sorted(f for t in root.glob("tests/test_*.py") if HEAVY.search(f := str(t.relative_to(root))) and f not in kept)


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
