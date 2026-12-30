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
  TI8 rapide first and fail fast (owner, 2026-12-19), on the workflow: the job graph is SIMULATED (each `if` evaluated, each
      gate's step read) for a draft push, a ready push with a green or a red pre-check, a run without pre-check
      (ready_for_review, nightly main, manual), a red complet job and a failed plan: the pre-check runs on a ready push, no
      complet job starts after a red pre-check, `test` is never written by rapide and is FAILURE (never skipped, never
      green) whenever anything failed; the complet jobs start under !cancelled() (never always()); the shard and browser
      matrices are fail-fast (one red shard / browser part cancels its matrix); no job-level permission, no cancel step (the
      owner's rule: a workflow a pull request triggers cannot write)
  TI9 the ready push's plan (tiers.first_plan): a pre-check only for a `synchronize` push read by a test file beyond ALWAYS,
      not BROAD, under FIRST_MAX_SECONDS; its files are the draft selection's parallel ones (no timed, no browser); main()
      gives a ready push its own diff; a draft push is unchanged
  TI10 lighter pull requests (owner, 2026-12-27): a ready pull request leaves out only HEAVY files that reach no file the WHOLE pull
      request changed (crafted repository: the split part that reaches a touched file through another test file, a helper named by its
      file name, a listed folder or a renamed file stays, an untouched one goes, a light file is never left out), none on a BROAD
      path, a data path, an unreadable file, without a fork point, on a draft, on main or by hand; on the REAL tree, each changed file
      of REAL_KEPT keeps the heavy files that read it; the shards' real shell line with and without a list; main nightly; the alert
      workflow: scheduled runs of main only, no checkout, runs read and issues written alone, a cancelled night said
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
NUIT = REPO / ".github" / "workflows" / "suptracker-nuit.yml"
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
        if "plan" not in str(job.get("needs", "")) or "needs.plan.outputs.mode=='complet'" not in str(job.get("if", "")).replace(" ", ""):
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
    "scripts/redteam_change.py": 'P = "changeMe(1)"\nAPP = STATIC / "app.js"\n',
    "scripts/redteam_edited.py": 'X = 1\n',
    "scripts/redteam_other.py": 'X = "nothing"\n',
    # the split mutation tests (TI10): one part of a red team the pull request touches, one of a red team it does not
    # it does not name the red team itself, as the map's and the open days' real files (nu1)
    "tests/test_change_mutants_1.py": "import test_change as T\n",
    "tests/test_other_mutants_1.py": "import redteam_other as R\n",
    "tests/test_robustesse_x.py": "import redteam_other as R\n",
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
    # a part of the server (sprint 8.3): its readers name the front door or apitext, never the part
    "suptracker/api_part.py": "LIMIT = 1\n",
    "scripts/redteam_server.py": "from suptracker import api\n",
    "scripts/redteam_whole.py": "import apitext\nSRC = apitext.API.read_text()\n",
    "tests/test_server.py": "import redteam_server as R\n",
    "tests/test_whole.py": "import redteam_whole as R\n",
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
    (d / "suptracker" / "suptracker" / "api_part.py").write_text("LIMIT = 2\n")
    g("commit", "-qam", "push")
    return before, g("rev-parse", "HEAD").stdout.strip()


def selection_problems(T) -> list[str]:
    with tempfile.TemporaryDirectory() as t:
        d = Path(t)
        before, after = crafted(d)
        paths = T.changed(before, after, cwd=d)
        got = set(T.selection(before, after, paths, root=d / "suptracker", cwd=d))
    want = {"tests/test_change.py", "tests/test_edited.py", "tests/test_direct.py", "tests/test_release.py", "tests/test_shards.py",
            "tests/test_print.py", "tests/test_css.py", "tests/test_mod.py", "tests/test_server.py", "tests/test_whole.py"}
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
            T.plan = lambda event, draft, base, head, root=None, action="": {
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
    if set(kv) != {"mode", "first", "skip", "tests", "timed", "browser", "shards", "browser_parts"}:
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


@check("TI5 the GitHub outputs: eight keys, JSON matrices, file names only")
def ti5(c: Ctx):
    bad = output_problems(c.mod())
    return not bad, f"problems {bad}"


# ------------------------------------------------------------------ TI8
COMPLET = ("shard", "timed", "browser")


def gh_eval(expr: str, ctx: dict) -> bool:
    """A GitHub `if` expression over needs.<job>.result / needs.<job>.outputs.<key>, the status functions and string
    comparisons, evaluated in Python. A job without a status function gets GitHub's implicit success()."""
    e = expr.strip()
    if e.startswith("${{") and e.endswith("}}"):
        e = e[3:-2].strip()
    implicit = not re.search(r"\b(always|cancelled|failure|success)\(\)", e)
    e = re.sub(r"needs\.([\w-]+)\.outputs\.(\w+)", lambda m: repr(ctx["outputs"].get(m.group(2), "")) if m.group(1) == "plan" else "''", e)
    e = re.sub(r"needs\.([\w-]+)\.result", lambda m: repr(ctx["results"].get(m.group(1), "skipped")), e)
    e = e.replace("always()", "True").replace("!cancelled()", "(not cancelled)").replace("cancelled()", "cancelled")
    e = e.replace("success()", "ok").replace("failure()", "(not ok)")
    e = e.replace("&&", " and ").replace("||", " or ").replace("!=", "≠").replace("!", " not ").replace("≠", "!=")
    ok = all(ctx["results"].get(n) == "success" for n in ctx["needs"])
    val = bool(eval(e, {}, {"cancelled": ctx.get("cancelled", False), "ok": ok})) if e else True  # noqa: S307 (our own workflow)
    return val and (ok if implicit else True)


def simulate(d: dict, outputs: dict, fails: set = frozenset(), plan_ok: bool = True) -> dict:
    """Each job's result for one run: `plan` gives `outputs`; a job named in `fails` fails when it runs; `test` and the
    rapide gate pass or fail as their own step reads their needs."""
    jobs = d.get("jobs", {})
    res = {"plan": "success" if plan_ok else "failure"}
    outs = outputs if plan_ok else {}
    todo = [j for j in jobs if j != "plan"]
    while todo:
        for j in list(todo):
            needs = jobs[j].get("needs", [])
            needs = needs if isinstance(needs, list) else [needs]
            if any(n in todo for n in needs):
                continue
            todo.remove(j)
            ctx = {"outputs": outs, "results": res, "needs": needs}
            if not gh_eval(str(jobs[j].get("if", "")), ctx):
                res[j] = "skipped"
                continue
            steps = " ".join(str(s.get("run", "")) + " " + json.dumps(s.get("env", {})) for s in jobs[j].get("steps", []))
            if j == "test":
                read = re.findall(r'needs\.([\w-]+)\.result \}\}" = success', steps)
                res[j] = "success" if read and all(res.get(n) == "success" for n in read) else "failure"
            elif j == "rapide-gate":
                read = re.findall(r"needs\.([\w-]+)\.result", steps)
                lenient = "success|skipped)" in steps
                res[j] = "success" if read and all(res.get(n) == "success" or (lenient and res.get(n) == "skipped") for n in read) else "failure"
            else:
                res[j] = "failure" if j in fails else "success"
        else:
            continue
    return res


DRAFT = {"mode": "rapide", "first": ""}
FIRST = {"mode": "complet", "first": "true"}
PLAIN = {"mode": "complet", "first": ""}


def graph_problems(text: str) -> list[str]:
    try:
        d = yaml.safe_load(text)
    except yaml.YAMLError as e:
        return [f"yaml: {e}"]
    bad = []
    jobs = d.get("jobs", {})
    for name, out, fails, plan_ok, want in (
        ("draft push, green", DRAFT, set(), True, {"rapide": "success", "rapide-gate": "success", "test": "skipped", "shard": "skipped"}),
        ("draft push, red", DRAFT, {"rapide"}, True, {"rapide-gate": "failure", "test": "skipped", "shard": "skipped"}),
        ("ready push, green pre-check", FIRST, set(), True, {"rapide": "success", "rapide-gate": "success", "shard": "success",
                                                             "timed": "success", "browser": "success", "test": "success"}),
        ("ready push, red pre-check", FIRST, {"rapide"}, True, {"rapide-gate": "failure", "shard": "skipped", "timed": "skipped",
                                                              "browser": "skipped", "test": "failure"}),
        ("no pre-check (ready_for_review, nightly, manual)", PLAIN, set(), True, {"rapide": "skipped", "rapide-gate": "skipped",
                                                                                "shard": "success", "test": "success"}),
        ("no pre-check, a red shard", PLAIN, {"shard"}, True, {"test": "failure"}),
        ("pre-check green, a red browser part", FIRST, {"browser"}, True, {"test": "failure"}),
        ("pre-check green, a red timed job", FIRST, {"timed"}, True, {"test": "failure"}),
        ("a failed plan", {}, set(), False, {"test": "failure", "shard": "skipped", "rapide": "skipped"}),
    ):
        try:
            got = simulate(d, out, fails, plan_ok)
        except Exception as e:  # noqa: BLE001
            return [f"{name}: simulation crashed {type(e).__name__}: {e}"]
        diff = {k: (got.get(k), v) for k, v in want.items() if got.get(k) != v}
        if diff:
            bad.append(f"{name}: {diff}")
    for j in COMPLET:
        job = jobs.get(j, {})
        needs = job.get("needs", [])
        if "rapide-gate" not in (needs if isinstance(needs, list) else [needs]):
            bad.append(f"{j} does not wait for the pre-check")
        cond = str(job.get("if", ""))
        if "always()" in cond or "!cancelled()" not in cond:
            bad.append(f"{j} not started under !cancelled() ({cond})")
        # owner's rule « a workflow a pull request triggers cannot write »: no job-level permission, no cancel step (2026-12-19)
        if job.get("permissions"):
            bad.append(f"{j} permissions {job.get('permissions')}")
        if any("/cancel" in json.dumps(st) for st in job.get("steps", [])):
            bad.append(f"{j} cancels the run (needs a write permission)")
    for j in ("shard", "browser"):
        if (jobs.get(j, {}).get("strategy") or {}).get("fail-fast") is not True:
            bad.append(f"{j} matrix not fail-fast")
    if "secrets." in text:
        bad.append("a secret read")
    return bad


@check("TI8 rapide first and fail fast: simulated job graph per event, complet after a green pre-check only, `test` red (never skipped) on any failure, fail-fast matrices")
def ti8(c: Ctx):
    bad = graph_problems(c.ci)
    return not bad, f"problems {bad}"


# ------------------------------------------------------------------ TI9
def first_problems(T) -> list[str]:
    bad = []
    sel = {"x": list(T.ALWAYS) + ["tests/test_jury.py", "tests/test_search.py"] + [f"tests/test_{n}.py" for n in ("a11y",)]}
    old_c, old_s = T.changed, T.selection
    try:
        T.changed = lambda base, head, cwd=None: ["suptracker/suptracker/jury.py"]
        T.selection = lambda base, head, paths, root=None, cwd=None: sorted(sel["x"])
        p = T.plan("pull_request", False, "a", "b", action="synchronize")
        if not p.get("first") or p["mode"] != "complet":
            bad.append(f"ready push without pre-check {p.get('why')}")
        else:
            if set(p["tests"]) & set(T.TIMED) or p.get("timed") or p.get("browser"):
                bad.append(f"pre-check runs timed / browser {p['timed']} {p['browser']}")
            if "tests/test_jury.py" not in p["tests"] or not p["shards"] or p["shards"] != list(range(1, len(p["shards"]) + 1)):
                bad.append(f"pre-check files {p['tests']} shards {p['shards']}")
        for action in ("ready_for_review", "opened", "reopened"):
            if T.plan("pull_request", False, "a", "b", action=action).get("first"):
                bad.append(f"pre-check on {action}")
        if T.plan("pull_request", False, "", "b", action="synchronize").get("first"):
            bad.append("pre-check without a push diff")
        if T.plan("pull_request", True, "a", "b", action="synchronize").get("first"):
            bad.append("a draft push marked first")
        sel["x"] = list(T.ALWAYS)
        if T.plan("pull_request", False, "a", "b", action="synchronize").get("first"):
            bad.append("pre-check of ALWAYS alone")
        T.changed = lambda base, head, cwd=None: ["suptracker/tests/synthetic.py", "suptracker/suptracker/jury.py"]
        sel["x"] = list(T.ALWAYS) + ["tests/test_jury.py"]
        if T.plan("pull_request", False, "a", "b", action="synchronize").get("first"):
            bad.append("pre-check of a BROAD push")
        T.changed = lambda base, head, cwd=None: ["suptracker/suptracker/jury.py"]
        sel["x"] = list(T.ALWAYS) + [f"tests/test_fake{i}.py" for i in range(1 + T.FIRST_MAX_SECONDS // 60)]
        if T.plan("pull_request", False, "a", "b", action="synchronize").get("first"):
            bad.append("pre-check over FIRST_MAX_SECONDS")
    finally:
        T.changed, T.selection = old_c, old_s
    # main(): a ready push's base is resolved like a draft's (its own diff), ready_for_review gets none
    seen = []
    old_p, old_r = T.plan, T.resolve_base
    try:
        T.plan = lambda event, draft, base, head, root=None, action="": seen.append((draft, base, action)) or {"mode": "complet"}
        T.resolve_base = lambda base, head: f"resolved-{base}"
        T.fork_point = lambda head: ""
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()):
            T.main(["--head", "HEAD", "--action", "synchronize", "--base", "abc"])
            T.main(["--head", "HEAD", "--action", "ready_for_review"])
    finally:
        T.plan, T.resolve_base = old_p, old_r
    if seen != [(False, "resolved-abc", "synchronize"), (False, "", "ready_for_review")]:
        bad.append(f"main's bases {seen}")
    return bad


@check("TI9 the ready push's plan: pre-check only for a synchronize push read beyond ALWAYS, not BROAD, under FIRST_MAX_SECONDS; parallel files only; own diff")
def ti9(c: Ctx):
    bad = first_problems(c.mod())
    return not bad, f"problems {bad}"


# ------------------------------------------------------------------ TI10
# six heavy files, each reaching a changed file another way
LIGHT = {
    "tests/test_robustesse_a.py": "import redteam_a as R\n",
    "scripts/redteam_a.py": '"""Read with lonely.py."""\nimport helper\nX = 1\n',                    # a docstring reads nothing
    "scripts/helper.py": "from suptracker import deep\n",
    "suptracker/__init__.py": "",
    "suptracker/deep.py": "from . import deeper\n",
    "suptracker/deeper.py": "def nobody_names_me():\n    return 1\n",
    "suptracker/lonely.py": "X = 1\n",
    "tests/test_robustesse_b.py": 'SRC = ROOT / "scripts" / "t9_essai.py"\n',
    "scripts/t9_essai.py": "X = 1\n",
    "tests/test_robustesse_c.py": 'M = {n: SCRIPTS / f"{n}.txt" for n in ("t9_calcul",)}\nN = load("t9_calcul")\n',
    "scripts/t9_calcul.py": "X = 1\n",
    "tests/test_robustesse_d.py": 'FILES = [p.read_text() for p in (ROOT / "suptracker").rglob("*.css")]\n',
    "tests/test_robustesse_e.py": 'DOC = (ROOT / "README.md").read_text()\n',
    "README.md": "x\n",
    "suptracker/old.py": "X = 1\n",
    "tests/test_robustesse_f.py": 'PROG = "import sys; from suptracker import old"\n',
}
LIGHT_HEAVY = [k for k in LIGHT if k.startswith("tests/")]
LIGHT_KEPT = {"suptracker/deeper.py": "a", "scripts/helper.py": "a", "scripts/redteam_a.py": "a", "suptracker/__init__.py": "adf",      # d names the folder
              "suptracker/lonely.py": "", "scripts/t9_essai.py": "b", "scripts/t9_calcul.py": "c", "docs/note.txt": "c",
              "suptracker/static/style.css": "d", "README.md": "e", "suptracker/old.py": "f", "data/sources/x.json": "abcdef"}
# the real tree (findings nu1 and nu2 of the review): a changed file -> the heavy files that must run
CARTE, PORTES, FORMATIONS = [f"carte_mutants_{i}" for i in (1, 2, 3)], [f"portes_mutants_{i}" for i in (1, 2)], ["robustesse_formations", *(f"robustesse_mutants_{i}" for i in (1, 2, 3))]
REAL_KEPT = {
    "suptracker/carte.py": CARTE, "scripts/redteam_carte.py": CARTE, "scripts/carte_ref.py": CARTE, "tests/test_carte.py": CARTE,
    "suptracker/jpo.py": PORTES, "scripts/redteam_portes.py": PORTES, "tests/test_portes.py": PORTES,
    "suptracker/robustesse_formation.py": FORMATIONS, "scripts/redteam_robustesse.py": ["robustesse", *FORMATIONS],
    "suptracker/robustesse_socle.py": ["robustesse_socle"], "suptracker/robustesse_v8.py": ["robustesse_v8"],
    "suptracker/robustesse.py": ["robustesse", "robustesse_vue"], "suptracker/robustesse_v16.py": ["robustesse_v16"],
    "suptracker/robustesse_regle38.py": ["robustesse_regle38"],
    "scripts/redteam_echelle.py": ["robustesse_echelle", "robustesse_echelle13", "robustesse_echelle14", "robustesse_t4", "robustesse_v16"],
    "scripts/t1r_essai.py": ["robustesse_t1r"], "scripts/t4_essai.py": ["robustesse_t4"], "scripts/v16_chaine.py": ["robustesse_v16"],
    "README.md": ["robustesse", *FORMATIONS, *PORTES],
}


def real_problems(T) -> list[str]:
    """The rule on the real tree, one changed file at a time; and some heavy file is still left out for a file none reads."""
    heavy = T.reached()
    bad = []
    for rel, names in REAL_KEPT.items():
        if not (ROOT / rel).exists():
            bad.append(f"{rel} is gone")
        out = set(T.left_out([f"suptracker/{rel}"], heavy))
        if lost := [n for n in names if f"tests/test_{n}.py" in out or f"tests/test_{n}.py" not in heavy]:
            bad.append(f"{rel} leaves out {lost}")
    if not T.left_out([".github/dependabot.yml"], heavy):
        bad.append("nothing is ever left out")
    return bad


def light_problems(T) -> list[str]:
    bad = []
    with tempfile.TemporaryDirectory() as t:
        d = Path(t)
        crafted(d)
        rev = lambda r: subprocess.run(["git", "rev-parse", r], cwd=d, capture_output=True, text=True, check=True).stdout.strip()  # noqa: E731
        fork, last = rev("HEAD~2"), rev("HEAD")
        kw = {"root": d / "suptracker", "cwd": d}
        if (got := T.skipped(fork, last, **kw)) != ["tests/test_other_mutants_1.py", "tests/test_robustesse_x.py"]:
            bad.append(f"left out {got}")
        # nu2: one changed file at a time, whatever function changed -> what it keeps
        (d / "suptracker" / "docs").mkdir()
        app = d / "suptracker"
        for k, v in LIGHT.items():
            (app / k).write_text(v)
        (app / "docs" / "note.txt").write_text("1\n")
        g = lambda *a: subprocess.run(["git", *a], cwd=d, capture_output=True, text=True, check=True)  # noqa: E731
        g("add", "-A")
        g("commit", "-qm", "light")
        at = rev("HEAD")
        for rel, kept in LIGHT_KEPT.items():
            (app / rel).parent.mkdir(parents=True, exist_ok=True)
            if rel == "suptracker/old.py":
                g("mv", "suptracker/suptracker/old.py", "suptracker/suptracker/new_name.py")
            else:
                with (app / rel).open("a") as f:
                    f.write("\n")
            g("add", "-A")
            g("commit", "-qm", rel)
            got = set(LIGHT_HEAVY) - set(T.skipped(at, rev("HEAD"), **kw))
            if got != {f"tests/test_robustesse_{x}.py" for x in kept}:
                bad.append(f"{rel} keeps {sorted(got)}")
            g("reset", "-q", "--hard", at)
        (app / "tests" / "test_robustesse_a.py").write_text("def broken(:\n")
        g("commit", "-qam", "broken")
        if T.skipped(at, rev("HEAD"), **kw):
            bad.append("files left out with a file that cannot be read")
        g("reset", "-q", "--hard", last)
        if T.skipped("", last, **kw) or T.skipped(last, last, **kw):
            bad.append("files left out without a fork point or a change")
        (d / "suptracker" / "tests" / "conftest.py").write_text("X = 1\n")
        subprocess.run(["git", "add", "-A"], cwd=d, check=True)
        subprocess.run(["git", "commit", "-qm", "broad"], cwd=d, check=True)
        if T.skipped(fork, rev("HEAD"), **kw):
            bad.append("files left out of a BROAD pull request")
    # main(): only a ready pull request may leave files out
    import contextlib
    import io
    T.plan = lambda event, draft, base, head, root=None, action="": {"mode": "rapide" if draft else "complet"}
    T.resolve_base = lambda base, head: ""
    T.fork_point = lambda head: "fork"
    T.skipped = lambda base, head: ["tests/test_portes_mutants_1.py"]
    for args, want in ((["--action", "ready_for_review"], True), (["--draft"], False), (["--event", "schedule"], False), (["--event", "workflow_dispatch"], False)):
        with tempfile.TemporaryDirectory() as t, contextlib.redirect_stdout(io.StringIO()):
            T.main(["--head", "HEAD", "--github-output", f"{t}/o", *args])
            line = next(x for x in Path(f"{t}/o").read_text().splitlines() if x.startswith("skip="))
        if (line == "skip=tests/test_portes_mutants_1.py") is not want or (not want and line != "skip="):
            bad.append(f"{args}: {line}")
    return bad


def nuit_problems(ci: str, nuit: str) -> list[str]:
    bad = []
    d = yaml.safe_load(ci)
    if [x.get("cron", "").split()[2:] for x in (d.get(True) or {}).get("schedule") or []] != [["*", "*", "*"]]:
        bad.append("main not nightly")
    step = next((s for s in d["jobs"]["shard"]["steps"] if "--dist loadfile" in str(s.get("run", ""))), {})
    if step.get("env") != {"SKIP": "${{ needs.plan.outputs.skip }}"} or "skip" not in d["jobs"]["plan"]["outputs"]:
        bad.append(f"the list does not reach the shards {step.get('env')}")
    run = str(step.get("run", "")).replace("${{ matrix.shard }}", "3").replace("python -m pytest", "printf '%s\\n'")
    for skip in ("", "tests/test_a_mutants_1.py tests/test_robustesse.py"):
        r = subprocess.run(["bash", "-euo", "pipefail", "-c", run], env={"SKIP": skip, "PATH": "/usr/bin:/bin"}, capture_output=True, text=True)
        args = r.stdout.splitlines()[1:]
        want = [f"--ignore={x}" for x in skip.split()]
        if r.returncode or [a for a in args if a.startswith("--ignore=") and "test_analytics" not in a and "test_janvier" not in a and "test_planb" not in a
                            and "test_search" not in a] != want or args[-1:] != ["--shard=3/10"]:
            bad.append(f"shell line with {skip!r}: {args} {r.stderr[:80]}")
    n = yaml.safe_load(nuit)
    on = (n.get(True) or {})
    if set(on) != {"workflow_run"} or on["workflow_run"] != {"workflows": ["suptracker"], "types": ["completed"], "branches": ["main"]}:
        bad.append(f"alert trigger {on}")
    if n.get("permissions") != {"actions": "read", "issues": "write"} or any(j.get("permissions") for j in n["jobs"].values()):
        bad.append(f"alert permissions {n.get('permissions')}")
    job = n["jobs"]["alerte"]
    if str(job.get("if")) != "github.event.workflow_run.event == 'schedule'" or any(s.get("uses") for s in job["steps"]) or any("${{" in str(s.get("run", "")) for s in job["steps"]):
        bad.append("alert: not the nightly run alone, an action used, or an expression in a shell line")
    # the alert's own shell line, on a stand-in for `gh`: opens once, comments after, closes when green, silent when green and closed;
    # a cancelled night (run 50) speaks unless a later scheduled run is green, and speaks when the runs cannot be read (green None)
    for concl, num, green, want in (("failure", "", 99, "issue create"), ("failure", "7", 99, "issue comment 7"), ("timed_out", "", 0, "issue create"),
                                    ("success", "7", 0, "issue close 7"), ("success", "", 0, ""), ("cancelled", "", 49, "issue create"),
                                    ("cancelled", "7", 0, "issue comment 7"), ("cancelled", "", 51, ""), ("cancelled", "", None, "issue create")):
        with tempfile.TemporaryDirectory() as t:
            gh = Path(t) / "gh"
            runs = "exit 1" if green is None else f"""[[ "$*" == *"--workflow suptracker.yml --branch main --event schedule --status success"* ]] && echo {green}"""
            gh.write_text(f'#!/bin/bash\nif [ "$1" = run ]; then {runs}; elif [ "$2" = list ]; then printf "%s" "{num}"; else echo "$*" >> {t}/log; fi\n')
            gh.chmod(0o755)
            r = subprocess.run(["bash", "-ec", job["steps"][0]["run"]], env={"PATH": f"{t}:/usr/bin:/bin", "CONCLUSION": concl, "TITLE": "T", "RUN_URL": "u", "RUN_ID": "50"}, capture_output=True, text=True)
            log = (Path(t) / "log").read_text() if (Path(t) / "log").exists() else ""
        if r.returncode or not log.startswith(want) or bool(log) != bool(want) or (want and concl != "success" and ("arrêtée" in log) is not (concl == "cancelled")):
            bad.append(f"alert on {concl} with issue {num!r}, last green {green}: {log!r}")
    return bad


@check("TI10 lighter pull requests: only heavy files reaching no file the whole pull request changed, never on doubt; main nightly, a red or cancelled night opens an issue")
def ti10(c: Ctx):
    T = c.mod()
    heavy = [f.name for f in sorted((ROOT / "tests").glob("test_*.py")) if T.HEAVY.search(f"tests/{f.name}")]
    bad = real_problems(T) + light_problems(T) + nuit_problems(c.ci, NUIT.read_text())
    if len(heavy) < 10:
        bad.append(f"HEAVY names {heavy}")
    return not bad, f"{len(heavy)} heavy files; problems {bad}"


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


@check("TI6 mutation test: every seeded bug is caught by TI1-TI5, TI8-TI10")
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
        "a part of the server read by nobody": (_m(src, '*(("api", "apitext") if stem.startswith("api_") else ())', ""), selection_problems),
        "a part of the server read by its importers only": (_m(src, '("api", "apitext") if', '("api",) if'), selection_problems),
        "every module change selects its importers": (_m(src, ' and module_level(base, head, p, cwd):', ':'), selection_problems),
        "build.py not broad": (_m(src, "(build|harmonize|", "(harmonize|"), decision_problems),
        "draft ignored": (_m(src, '    if not draft:\n        return first_plan(', '    if False:\n        return first_plan('), decision_problems),
        "timed run in parallel": (_m(src, "    par = [t for t in tests if t not in TIMED]", "    par = list(tests)"), parts_problems),
        "shards unbounded": (_m(src, "max(1, min(MAX_SHARDS, max(heavy, math.ceil(total / SHARD_SECONDS))))", "max(1, max(heavy, math.ceil(total / SHARD_SECONDS)))"), parts_problems),
        "heavy files on one runner": (_m(src, "max(heavy, math.ceil(total / SHARD_SECONDS))", "math.ceil(total / SHARD_SECONDS)"), parts_problems),
        "output key missing": (_m(src, '            f.write(f"timed={\' \'.join(p.get(\'timed\', []))}\\n")\n', ""), output_problems),
        "first output missing": (_m(src, "            f.write(f\"first={'true' if p.get('first') else ''}\\n\")\n", ""), output_problems),
        "ready push without pre-check": (_m(src, '    return {"mode": "complet", "first": True,', '    return {"mode": "complet",'), first_problems),
        "pre-check on ready_for_review": (_m(src, '    if action != "synchronize" or not base:', '    if not base:'), first_problems),
        "pre-check of a BROAD push": (_m(src, "    if wide:\n        return {\"mode\": \"complet\", \"why\": f\"ready push", "    if False:\n        return {\"mode\": \"complet\", \"why\": f\"ready push"), first_problems),
        "pre-check runs the timed files": (_m(src, "    par = [t for t in selection(base, head, paths, root) if t not in TIMED]", "    par = selection(base, head, paths, root)"), first_problems),
        "pre-check of ALWAYS alone": (_m(src, "    if not set(par) - set(ALWAYS):", "    if not par:"), first_problems),
        "pre-check unbounded": (_m(src, "    if total > FIRST_MAX_SECONDS:", "    if False:"), first_problems),
        "ready push diff not resolved": (_m(src, '    pre = a.event == "pull_request" and (a.draft or (a.action == "synchronize" and bool(a.base)))',
                                            '    pre = a.event == "pull_request" and a.draft'), first_problems),
        "a touched heavy file left out": (_m(src, "if not any(p == g or r.reads(p) for g, r in got for p in paths)]", "]"), light_problems),
        "a light file left out": (_m(src, "for f in sorted(code) if HEAVY.search(f[len(pre):])}", "for f in sorted(code) if f.startswith(pre + 'tests/')}"), light_problems),
        "a broad pull request made lighter": (_m(src, "    if not paths or broad(paths) or any(", "    if not paths or any("), light_problems),
        "files left out without a fork point": (_m(src, "    if not paths or broad(paths) or any(", "    if broad(paths) or any("), light_problems),
        "chosen by the test file's own text again (nu1)": (_m(src, "        todo += sorted(new)\n", ""), light_problems),
        "chosen by function name again (nu2)": (_m(src, "        return left_out(paths, reached(root))\n",
                                                 "        kept = set(selection(base, head, paths, root, cwd))\n        return [t for t in reached(root) if t not in kept]\n"), light_problems),
        "a data change made lighter": (_m(src, ' or any(p.startswith("suptracker/data/") for p in paths)', ""), light_problems),
        "a file read by its name missed": (_m(src, '''                self.names |= {m.lstrip("./") for m in FILE_NAME.findall(n.value)}\n''', ""), light_problems),
        "a module named by a quoted word missed": (_m(src, "                        self.words.add(n.value)\n", "                        pass\n"), light_problems),
        "a listed folder missed": (_m(src, '                    self.patterns.add(str(arg.value).rsplit("/", 1)[-1])\n', "                    pass\n"), light_problems),
        "a name built on a pattern missed": (_m(src, "                    self.patterns.add(shape)\n", "                    pass\n"), light_problems),
        "code given to another Python missed": (_m(src, '                    self.words |= set(re.findall(r"\\w+", m.group(0)))\n', "                    pass\n"), light_problems),
        "a renamed file seen under its new name only": (_m(src, '"--no-renames", ', ""), light_problems),
        "an unreadable file crashes the plan": (_m(src, "    except (SyntaxError, UnicodeDecodeError):", "    except ZeroDivisionError:"), light_problems),
        "a draft or main made lighter": (_m(src, 'if a.event == "pull_request" and not a.draft and p["mode"] == "complet" else ""', 'if True else ""'), light_problems),
        "draft marked first": (_m(src, "    if not draft:\n        return first_plan(action, base, head, root)\n",
                                  "    if not draft:\n        return first_plan(action, base, head, root)\n    if action == 'synchronize':\n        return first_plan(action, base, head, root)\n"), first_problems),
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
        "shards run in rapide": _m(ci, "      ${{ !cancelled() && needs.plan.outputs.mode == 'complet' &&", "      ${{ !cancelled() &&"),
        "ready_for_review gone": _m(ci, "types: [opened, synchronize, reopened, ready_for_review]", "types: [opened, synchronize, reopened]"),
        "outputs in a shell line": _m(ci, 'run: python -m pytest -q $TIMED', 'run: python -m pytest -q ${{ needs.plan.outputs.timed }}'),
        "gate ignores the plan": _m(ci, 'test "${{ needs.plan.result }}" = success && ', ""),
        "plan on the merge commit": _m(ci, "          ref: ${{ github.event.pull_request.head.sha || github.sha }}\n", ""),
    }
    for name, text in wmut.items():
        if not workflow_problems(text):
            missed.append(name)
    nuit = NUIT.read_text()
    nmut = {
        "main weekly again": (_m(ci, 'cron: "53 2 * * *"', 'cron: "53 2 * * 0"'), nuit),
        "an empty list breaks the shell line": (_m(ci, "${SKIP:+$(printf -- '--ignore=%s ' $SKIP)}", "$(printf -- '--ignore=%s ' $SKIP)"), nuit),
        "the list never read": (_m(ci, "${SKIP:+$(printf -- '--ignore=%s ' $SKIP)} ", ""), nuit),
        "an alert on every pull request": (ci, _m(nuit, "    branches: [main]\n", "")),
        "an alert on a manual run": (ci, _m(nuit, "github.event.workflow_run.event == 'schedule'", "always()")),
        "a cancelled night silent": (ci, _m(nuit, "github.event.workflow_run.event == 'schedule'", "github.event.workflow_run.event == 'schedule' && github.event.workflow_run.conclusion != 'cancelled'")),
        "a cancelled night said after a later green one": (ci, _m(nuit, '-gt "$RUN_ID" ]', '-lt 0 ]')),
        "a cancelled night silent when the runs cannot be read": (ci, _m(nuit, " || echo 0)", ")")),
        "a second issue every night": (ci, _m(nuit, 'elif [ -n "$num" ]; then', "elif false; then")),
        "never closed": (ci, _m(nuit, 'gh issue close "$num"', 'true "$num"')),
        "the alert may write the code": (ci, _m(nuit, "  issues: write\n", "  issues: write\n  contents: write\n")),
    }
    for name, (a, b) in nmut.items():
        if not nuit_problems(a, b):
            missed.append(name)
    gate = ("      ((needs.plan.outputs.first == 'true' && needs.rapide-gate.result == 'success') ||\n"
            "      (needs.plan.outputs.first != 'true' && needs.rapide-gate.result == 'skipped')) }}\n")
    gmut = {
        "complet ignores the pre-check": ci.replace(" &&\n" + gate, " }}\n"),
        "complet waits for a pre-check that never runs": ci.replace(gate, "      (needs.rapide-gate.result == 'success') }}\n"),
        "complet runs beside a failed pre-check": ci.replace(gate, "      (needs.rapide-gate.result != 'success' || needs.plan.outputs.first == 'true') }}\n"),
        "complet started under always()": ci.replace("      ${{ !cancelled() && needs.plan.outputs.mode == 'complet'", "      ${{ always() && needs.plan.outputs.mode == 'complet'"),
        "pre-check not run on a ready push": _m(ci, "    if: needs.plan.outputs.mode == 'rapide' || needs.plan.outputs.first == 'true'\n", "    if: needs.plan.outputs.mode == 'rapide'\n"),
        "pre-check gate not run on a ready push": _m(ci, "    if: always() && (needs.plan.outputs.mode == 'rapide' || needs.plan.outputs.first == 'true')\n", "    if: always() && needs.plan.outputs.mode == 'rapide'\n"),
        "pre-check gate takes a red rapide": _m(ci, "            case \"$x\" in success|skipped) ;; *) echo", "            case \"$x\" in *) ;; esac; case x in y) echo"),
        "a complet job does not wait for the pre-check": _m(ci, "    needs: [plan, rapide-gate]\n    # complet, after", "    needs: [plan]\n    # complet, after"),
        "test skipped when the pre-check fails": _m(ci, "    if: always() && needs.plan.outputs.mode != 'rapide'\n", "    if: needs.plan.outputs.mode != 'rapide'\n"),
        "shards not fail-fast": _m(ci, "      fail-fast: true       # owner, 2026-12-19: one red shard", "      fail-fast: false       # owner, 2026-12-19: one red shard"),
        "browser not fail-fast": _m(ci, "      fail-fast: true       # owner, 2026-12-19: one red part", "      fail-fast: false       # owner, 2026-12-19: one red part"),
        "a complet job may write": ci.replace("    timeout-minutes: 45\n    strategy:\n      fail-fast: true       # owner, 2026-12-19: one red shard",
                                              "    timeout-minutes: 45\n    permissions:\n      actions: write\n    strategy:\n      fail-fast: true       # owner, 2026-12-19: one red shard", 1),
    }
    for name, text in gmut.items():
        if text == ci:
            missed.append(f"{name} (anchor lost)")
        elif not graph_problems(text):
            missed.append(name)
    if not docs_ok(c, readme="") or not docs_ok(c, claude=""):
        missed.append("docs")
    return not missed, f"{len(mutants) + len(wmut) + len(gmut) + 2} mutants; missed {missed}"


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
