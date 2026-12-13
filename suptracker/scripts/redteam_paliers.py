"""Red team of the three test tiers (sprint A5, owner 2026-12-06): scripts/tiers.py and .github/workflows/suptracker.yml.

    python scripts/redteam_paliers.py

  TI1 the workflow: pull requests trigger on ready_for_review too; a `plan` job reads the head commit (partial clone,
      sparse checkout) and runs tiers.py; the shards, the timed job and the browser checks run only in « complet »; the
      `test` gate needs all of them AND the plan, and is never written by « rapide »; the « rapide » jobs read the plan's
      outputs through `env`, never `${{ }}` inside a shell line; the « rapide » verdict has its own name
  TI2 the decision: any event but a pull request, and a pull request ready for review = « complet »; a draft push touching
      a BROAD path (build, synthetic fixture, sharding, requirements, the workflow, a warehouse) = « complet »; every BROAD
      pattern matches a real file of the repository (no dead rule)
  TI3 the selection on a crafted git repository (two commits): a red team naming a JS function the push changes, the test
      file the push edits, the test file importing a red team the push edits, and ALWAYS are selected; an unrelated test
      file is not; the diff is the push's own (an earlier commit's change is not selected again)
  TI4 the plan's parts: timed files go to their own job (never next to workers), browser red teams are the nightly SUITE's
      whose test file is selected, runners bounded (1..8 for tests, 1..3 for the browser)
  TI5 the GitHub outputs: the six keys, JSON lists for the matrices, file names only (no space or shell character)
  TI6 mutation test of TI1-TI5 (mutants built in memory)
  TI7 docs: README section, CLAUDE.md rule, test file and its CI duration
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
import types
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
sys.path.insert(0, str(ROOT / "scripts"))
import memoire  # noqa: E402  (A5.3: CLAUDE.md + .claude/rules)

CI = REPO / ".github" / "workflows" / "suptracker.yml"
CHECKS = []


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self):
        self.src = (ROOT / "scripts" / "tiers.py").read_text()
        self.ci = CI.read_text()
        self.readme = (ROOT / "README.md").read_text() if (ROOT / "README.md").exists() else ""
        self.claude = memoire.texte() if bool(memoire.fichiers()) else ""
        self.durations = (ROOT / "tests" / "durations.json").read_text()

    def mod(self, src: str | None = None):
        m = types.ModuleType("tiers_ti")
        m.__file__ = str(ROOT / "scripts" / "tiers.py")
        exec(compile(self.src if src is None else src, m.__file__, "exec"), m.__dict__)
        return m


# ------------------------------------------------------------------ TI1
def workflow_problems(text: str) -> list[str]:
    bad = []
    try:
        d = yaml.safe_load(text)
    except yaml.YAMLError as e:
        return [f"yaml: {e}"]
    on = d.get(True) or d.get("on") or {}
    types_ = (on.get("pull_request") or {}).get("types") or []
    if "ready_for_review" not in types_ or "synchronize" not in types_:
        bad.append(f"pull_request types {types_}")
    jobs = d.get("jobs", {})
    plan = jobs.get("plan", {})
    co = next((s for s in plan.get("steps", []) if str(s.get("uses", "")).startswith("actions/checkout")), {})
    w = co.get("with", {}) or {}
    if "head.sha" not in str(w.get("ref", "")) or w.get("filter") != "blob:none" or w.get("fetch-depth") != 0 or "sparse-checkout" not in w:
        bad.append(f"plan checkout {w}")
    if not any("scripts/tiers.py" in str(s.get("run", "")) for s in plan.get("steps", [])):
        bad.append("plan does not run tiers.py")
    for k in ("mode", "tests", "timed", "browser", "browser_parts", "shards"):
        if k not in (plan.get("outputs") or {}):
            bad.append(f"plan output {k}")
    for j in ("shard", "timed", "browser"):
        job = jobs.get(j, {})
        if "plan" not in str(job.get("needs", "")) or str(job.get("if", "")).replace(" ", "") != "needs.plan.outputs.mode=='complet'":
            bad.append(f"{j} not complet-only ({job.get('if')})")
    t = jobs.get("test", {})
    needs = t.get("needs", [])
    if sorted(needs if isinstance(needs, list) else [needs]) != ["browser", "plan", "shard", "timed"]:
        bad.append(f"test needs {needs}")
    if str(t.get("if", "")).replace(" ", "") != "always()&&needs.plan.outputs.mode!='rapide'":
        bad.append(f"test if {t.get('if')}")
    runs = " ".join(str(s.get("run", "")) for s in t.get("steps", []))
    for j in ("plan", "shard", "timed", "browser"):
        if f'needs.{j}.result }}}}" = success' not in runs:
            bad.append(f"test gate ignores {j}")
    for j in ("rapide", "rapide-timed", "rapide-browser", "rapide-gate"):
        job = jobs.get(j)
        if not job or "needs.plan.outputs.mode == 'rapide'" not in str(job.get("if", "")):
            bad.append(f"{j} missing or not rapide-only")
            continue
        if str(job.get("name", "")) == "test":
            bad.append(f"{j} named test")
        for s in job.get("steps", []):
            if "${{" in str(s.get("run", "")):
                bad.append(f"{j} interpolates in a shell line")
    return bad


@check("TI1 the workflow: plan job, complet-only shards/timed/browser, `test` gate never written by rapide, env not ${{ }}")
def ti1(c: Ctx):
    bad = workflow_problems(c.ci)
    return not bad, f"problems {bad}"


# ------------------------------------------------------------------ TI2
BROAD_EXAMPLES = ("suptracker/suptracker/build.py", "suptracker/suptracker/harmonize.py", "suptracker/tests/synthetic.py",
                  "suptracker/tests/conftest.py", "suptracker/tests/durations.json", "suptracker/requirements-pipeline.txt",
                  "suptracker/requirements.txt", "suptracker/pyproject.toml", ".github/workflows/suptracker.yml",
                  "suptracker/data/entrepot.json", ".github/actions/entrepot/action.yml", "suptracker/scripts/tiers.py", "suptracker/scripts/blast.py")
NOT_BROAD = ("suptracker/suptracker/static/app.js", "suptracker/suptracker/jury.py", "suptracker/scripts/redteam_jury.py",
             "suptracker/tests/test_jury.py", "suptracker/README.md", "CLAUDE.md")


def decision_problems(T) -> list[str]:
    bad = []
    if T.plan("schedule", False, "", "")["mode"] != "complet" or T.plan("workflow_dispatch", True, "", "")["mode"] != "complet":
        bad.append("non-PR event not complet")
    if T.plan("pull_request", False, "", "")["mode"] != "complet":
        bad.append("ready PR not complet")
    for p in BROAD_EXAMPLES:
        if not T.broad([p]):
            bad.append(f"not broad {p}")
    for p in NOT_BROAD:
        if T.broad([p]):
            bad.append(f"broad {p}")
    old = T.changed
    try:
        T.changed = lambda base, head, cwd=None: ["suptracker/suptracker/build.py", "suptracker/suptracker/static/app.js"]
        if T.plan("pull_request", True, "a", "b")["mode"] != "complet":
            bad.append("draft + build.py not complet")
    finally:
        T.changed = old
    return bad


@check("TI2 the decision: non-PR and ready PR = complet; a draft push on a BROAD path = complet; no dead BROAD pattern")
def ti2(c: Ctx):
    T = c.mod()
    bad = decision_problems(T)
    files = subprocess.run(["git", "ls-files"], cwd=REPO, capture_output=True, text=True).stdout.splitlines()
    dead = [r.pattern for r in T.BROAD if not any(r.search(f) for f in files)]
    return not bad and not dead, f"problems {bad}; dead patterns {dead}"


# ------------------------------------------------------------------ TI3
APP_0 = "function keepMe(a) {\n  return a + 1;\n}\nfunction changeMe(x) {\n  return x * 2;\n}\nfunction laterOne(z) {\n  return z;\n}\n"
APP_1 = APP_0.replace("return a + 1;", "return a + 10;")                 # commit 1 changes keepMe
APP_2 = APP_1.replace("return x * 2;", "return x * 3;")                  # commit 2 (the push) changes changeMe
FILES = {
    "scripts/redteam_keep.py": 'P = "keepMe(1)"\n',
    "scripts/redteam_change.py": 'P = "changeMe(1)"\n',
    "scripts/redteam_edited.py": 'X = 1\n',
    "scripts/redteam_other.py": 'X = "nothing"\n',
    "tests/test_keep.py": "import redteam_keep as R\n",
    "tests/test_change.py": "import redteam_change as R\n",
    "tests/test_edited.py": "import redteam_edited as R\n",
    "tests/test_direct.py": "X = 1\n",
    "tests/test_other.py": "import redteam_other as R\n",
    "tests/test_release.py": "X = 1\n",
    "tests/test_shards.py": "X = 1\n",
    # an asset blast.py does not read (Codex): the red team naming the stylesheet and the test naming it directly are selected
    "scripts/redteam_print.py": 'CSS = STATIC / "style.css"\n',
    "scripts/redteam_font.py": 'CSS = "other.css"\n',
    "tests/test_print.py": "import redteam_print as R\n",
    "tests/test_font.py": "import redteam_font as R\n",
    "tests/test_css.py": 'P = "static/style.css"\n',
    "suptracker/static/style.css": "body { color: black; }\n",
    # a module-level constant (Codex): blast.py sees no unit, the module's importers are selected; a change inside a function
    # of another module selects only that function's readers, never every importer
    "suptracker/mod.py": "LIMIT = 1\n\n\ndef f():\n    return LIMIT\n",
    "suptracker/mod2.py": "LIMIT = 1\n\n\ndef g():\n    return 1\n",
    "scripts/redteam_mod.py": "from suptracker import config, mod as M\n",
    "scripts/redteam_mod2.py": "from suptracker import mod2 as M\n",
    "tests/test_mod.py": "import redteam_mod as R\n",
    "tests/test_mod2.py": "import redteam_mod2 as R\n",
}


def crafted(d: Path) -> tuple[str, str]:
    g = lambda *a: subprocess.run(["git", *a], cwd=d, capture_output=True, text=True, check=True)  # noqa: E731
    g("init", "-q")
    g("config", "user.email", "rt@example.invalid")
    g("config", "user.name", "rt")
    (d / "suptracker" / "suptracker" / "static").mkdir(parents=True)
    (d / "suptracker" / "scripts").mkdir()
    (d / "suptracker" / "tests").mkdir()
    for k, v in FILES.items():
        (d / "suptracker" / k).write_text(v)
    (d / "suptracker" / "suptracker" / "static" / "app.js").write_text(APP_0)
    g("add", "-A")
    g("commit", "-q", "-m", "base")
    (d / "suptracker" / "suptracker" / "static" / "app.js").write_text(APP_1)
    g("commit", "-qam", "one")
    before = g("rev-parse", "HEAD").stdout.strip()
    (d / "suptracker" / "suptracker" / "static" / "app.js").write_text(APP_2)
    (d / "suptracker" / "scripts" / "redteam_edited.py").write_text("X = 2\n")
    (d / "suptracker" / "tests" / "test_direct.py").write_text("X = 2\n")
    (d / "suptracker" / "suptracker" / "static" / "style.css").write_text("body { color: red; }\n")
    (d / "suptracker" / "suptracker" / "mod.py").write_text(FILES["suptracker/mod.py"].replace("LIMIT = 1", "LIMIT = 2"))
    (d / "suptracker" / "suptracker" / "mod2.py").write_text(FILES["suptracker/mod2.py"].replace("return 1", "return 2"))
    g("commit", "-qam", "push")
    return before, g("rev-parse", "HEAD").stdout.strip()


def selection_problems(T) -> list[str]:
    with tempfile.TemporaryDirectory() as t:
        d = Path(t)
        before, after = crafted(d)
        paths = T.changed(before, after, cwd=d)
        got = set(T.selection(before, after, paths, root=d / "suptracker", cwd=d))
    want = {"tests/test_change.py", "tests/test_edited.py", "tests/test_direct.py", "tests/test_release.py", "tests/test_shards.py",
            "tests/test_print.py", "tests/test_css.py", "tests/test_mod.py"}
    bad = []
    if want - got:
        bad.append(f"missing {sorted(want - got)}")
    for f in ("tests/test_other.py", "tests/test_keep.py", "tests/test_font.py", "tests/test_mod2.py"):
        if f in got:
            bad.append(f"selected {f}")
    return bad


@check("TI3 the selection on a crafted repository: the push's own readers, edited tests and red teams, a stylesheet's readers, a module constant's importers, ALWAYS; nothing else")
def ti3(c: Ctx):
    bad = selection_problems(c.mod())
    return not bad, f"problems {bad}"


# ------------------------------------------------------------------ TI4
def parts_problems(T, many: int = 60) -> list[str]:
    from browser_nightly import SUITE
    suite_tests = [f"tests/test_{n}.py" for n in sorted(SUITE)]
    pick = list(T.ALWAYS) + list(T.TIMED) + suite_tests + [f"tests/test_fake{i}.py" for i in range(many)]
    old_c, old_s = T.changed, T.selection
    bad = []
    try:
        T.changed = lambda base, head, cwd=None: ["suptracker/suptracker/static/app.js"]
        T.selection = lambda base, head, paths, root=None, cwd=None: sorted(pick)
        p = T.plan("pull_request", True, "a", "b")
    finally:
        T.changed, T.selection = old_c, old_s
    if p["mode"] != "rapide":
        return [f"mode {p['mode']}"]
    if set(p["timed"]) != set(T.TIMED) or set(p["tests"]) & set(T.TIMED):
        bad.append(f"timed {p['timed']} / in parallel {sorted(set(p['tests']) & set(T.TIMED))}")
    if sorted(p["browser"]) != sorted(SUITE):
        bad.append(f"browser {p['browser']}")
    if not (1 <= len(p["shards"]) <= 8) or p["shards"] != list(range(1, len(p["shards"]) + 1)):
        bad.append(f"shards {p['shards']}")
    if not (1 <= len(p["browser_parts"]) <= 3):
        bad.append(f"browser parts {p['browser_parts']}")
    if T.shards(["x"] * 1000, {}, default=10_000) != 8 or T.shards([], {}) != 1:
        bad.append("shards not bounded")
    # PR #179: four heavy files under SHARD_SECONDS together must still get one runner each (longest-first spreads them)
    w = {f"h{i}": T.HEAVY_SECONDS + 200 for i in range(4)} | {"light": 10}
    if T.shards(sorted(w), w) < 4:
        bad.append(f"heavy files share a runner: {T.shards(sorted(w), w)} runners for 4 heavy files")
    return bad


def plan_imports_problems(conftest_text: str | None = None) -> list[str]:
    """The plan runner installs no pytest (CI, 2026-12-08: conftest.py imported pytest and every draft plan failed): the
    modules plan() imports must load and give weights without it."""
    prog = ("import sys; sys.modules['pytest'] = None; sys.path[:0] = [sys.argv[1], sys.argv[2]]\n"
            "import conftest, browser_nightly\n"
            "w = conftest.weights(); assert isinstance(w, dict) and w, 'no weights'\n"
            "assert browser_nightly.SUITE, 'no suite'\n")
    with tempfile.TemporaryDirectory() as t:
        tests = Path(t)
        (tests / "conftest.py").write_text(conftest_text if conftest_text is not None else (ROOT / "tests" / "conftest.py").read_text())
        (tests / "durations.json").write_text((ROOT / "tests" / "durations.json").read_text())
        r = subprocess.run([sys.executable, "-c", prog, str(tests), str(ROOT / "scripts")], capture_output=True, text=True, cwd=str(ROOT))
    return [] if r.returncode == 0 else [f"plan imports need pytest: {(r.stderr or r.stdout).strip().splitlines()[-1:]}"]


@check("TI4 the plan's parts: timed apart, browser = SUITE ∩ selection, runners 1..8 and 1..3, one runner per heavy file, no pytest needed")
def ti4(c: Ctx):
    bad = parts_problems(c.mod()) + plan_imports_problems()
    return not bad, f"problems {bad}"


# ------------------------------------------------------------------ TI5
def output_problems(T) -> list[str]:
    old = T.plan
    bad = []
    with tempfile.TemporaryDirectory() as t:
        out = Path(t) / "o"
        try:
            T.plan = lambda event, draft, base, head, root=None: {
                "mode": "rapide", "why": "x", "tests": ["tests/test_a.py", "tests/test_b.py"], "timed": ["tests/test_search.py"],
                "browser": ["jury", "a11y"], "shards": [1, 2], "browser_parts": [1]}
            T.resolve_base = lambda base, head: "base"
            import contextlib
            import io
            with contextlib.redirect_stdout(io.StringIO()):
                T.main(["--draft", "--head", "HEAD", "--github-output", str(out)])
        finally:
            T.plan = old
        kv = dict(line.split("=", 1) for line in out.read_text().splitlines())
    if set(kv) != {"mode", "tests", "timed", "browser", "shards", "browser_parts"}:
        bad.append(f"keys {sorted(kv)}")
    try:
        if json.loads(kv.get("shards", "")) != [1, 2] or json.loads(kv.get("browser_parts", "")) != [1]:
            bad.append("matrices")
    except ValueError:
        bad.append("matrices not JSON")
    if kv.get("tests") != "tests/test_a.py tests/test_b.py" or kv.get("browser") != "jury,a11y":
        bad.append(f"lists {kv.get('tests')!r} {kv.get('browser')!r}")
    for v in (kv.get("tests", "") + " " + kv.get("timed", "")).split():
        if not re.fullmatch(r"tests/test_\w+\.py", v):
            bad.append(f"not a file name {v!r}")
    return bad


@check("TI5 the GitHub outputs: six keys, JSON matrices, file names only")
def ti5(c: Ctx):
    bad = output_problems(c.mod())
    return not bad, f"problems {bad}"


# ------------------------------------------------------------------ TI7
def docs_ok(c: Ctx, readme=None, claude=None, durations=None) -> list[str]:
    readme = c.readme if readme is None else readme
    claude = c.claude if claude is None else claude
    durations = c.durations if durations is None else durations
    bad = []
    if "## Three test tiers (sprint A5" not in readme:
        bad.append("README section")
    if "**Three test tiers (sprint A5" not in claude or "scripts/tiers.py" not in claude:
        bad.append("CLAUDE.md rule")
    if not (ROOT / "tests" / "test_paliers.py").exists() or '"tests/test_paliers.py"' not in durations:
        bad.append("test file or its CI duration")
    return bad


@check("TI7 docs: README section, CLAUDE.md rule, test file and its CI duration")
def ti7(c: Ctx):
    bad = docs_ok(c)
    return not bad, f"problems {bad}"


# ------------------------------------------------------------------ TI6
def _m(src: str, old: str, new: str) -> str:
    if old not in src:
        raise AssertionError(f"mutant anchor gone: {old[:60]!r}")
    return src.replace(old, new, 1)


@check("TI6 mutation test: every seeded bug is caught by TI1-TI5")
def ti6(c: Ctx):
    missed = []
    src = c.src
    mutants = {
        "ALWAYS dropped": (_m(src, "    files = set(ALWAYS)\n", "    files = set()\n"), selection_problems),
        "edited test file ignored": (_m(src, '        if re.fullmatch(r"tests/test_\\w+\\.py", rel):\n            files.add(rel)\n',
                                        '        if False:\n            files.add(rel)\n'), selection_problems),
        "edited red team ignored": (_m(src, '        elif re.fullmatch(r"scripts/\\w+\\.py", rel):', '        elif False:'), selection_problems),
        "stylesheet readers ignored": (_m(src, "            files |= asset_readers(Path(rel).name, root)\n", "            pass\n"), selection_problems),
        "readers ignored": (_m(src, "    files |= set(blast.tests_for(hits, root))\n", ""), selection_problems),
        "module-level change ignored": (_m(src, "            files |= module_readers(Path(rel).stem, root)\n", "            pass\n"), selection_problems),
        "every module change selects its importers": (_m(src, ' and module_level(base, head, p, cwd):', ':'), selection_problems),
        "build.py not broad": (_m(src, "(build|harmonize|", "(harmonize|"), decision_problems),
        "draft ignored": (_m(src, '    if event != "pull_request" or not draft:', '    if event != "pull_request":'), decision_problems),
        "timed run in parallel": (_m(src, "    par = [t for t in tests if t not in TIMED]", "    par = list(tests)"), parts_problems),
        "shards unbounded": (_m(src, "max(1, min(MAX_SHARDS, max(heavy, math.ceil(total / SHARD_SECONDS))))", "max(1, max(heavy, math.ceil(total / SHARD_SECONDS)))"), parts_problems),
        "heavy files on one runner": (_m(src, "max(heavy, math.ceil(total / SHARD_SECONDS))", "math.ceil(total / SHARD_SECONDS)"), parts_problems),
        "output key missing": (_m(src, '            f.write(f"timed={\' \'.join(p.get(\'timed\', []))}\\n")\n', ""), output_problems),
    }
    for name, (msrc, judge) in mutants.items():
        try:
            caught = bool(judge(c.mod(msrc)))
        except Exception:  # noqa: BLE001  a crash is a catch
            caught = True
        if not caught:
            missed.append(name)
    conf = (ROOT / "tests" / "conftest.py").read_text()
    if not plan_imports_problems(_m(conf, "try:\n    import pytest\nexcept ImportError:", "import pytest\nif False:")):
        missed.append("conftest needs pytest")
    ci = c.ci
    wmut = {
        "test written by rapide": _m(ci, "    if: always() && needs.plan.outputs.mode != 'rapide'\n", "    if: always()\n"),
        "shards run in rapide": _m(ci, "    needs: plan\n    if: needs.plan.outputs.mode == 'complet'\n    name: shard", "    needs: plan\n    name: shard"),
        "ready_for_review gone": _m(ci, "types: [opened, synchronize, reopened, ready_for_review]", "types: [opened, synchronize, reopened]"),
        "outputs in a shell line": _m(ci, 'run: python -m pytest -q $TIMED', 'run: python -m pytest -q ${{ needs.plan.outputs.timed }}'),
        "gate ignores the plan": _m(ci, 'test "${{ needs.plan.result }}" = success && ', ""),
        "plan on the merge commit": _m(ci, "          ref: ${{ github.event.pull_request.head.sha || github.sha }}\n", ""),
    }
    for name, text in wmut.items():
        if not workflow_problems(text):
            missed.append(name)
    if not docs_ok(c, readme="") or not docs_ok(c, claude=""):
        missed.append("docs")
    return not missed, f"{len(mutants) + len(wmut) + 2} mutants; missed {missed}"


def run(checks: set | None = None) -> list[dict]:
    c = Ctx()
    out = []
    for fn in CHECKS:
        if checks and fn.check_name.split()[0] not in checks:
            continue
        try:
            ok, detail = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, detail = False, f"crashed: {type(e).__name__}: {e}"
        out.append({"check": fn.check_name, "ok": bool(ok), "detail": detail})
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--checks", default="")
    a = ap.parse_args(argv)
    res = run(set(a.checks.split(",")) - {""} or None)
    for r in res:
        print(("PASS " if r["ok"] else "FAIL ") + r["check"] + "\n       " + str(r["detail"])[:1200])
    print(f"\n{sum(r['ok'] for r in res)}/{len(res)} checks passed")
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    sys.exit(main())
