"""Red team of the anti-breakage tooling (lot 1, PR 9, owner 2026-11-26): scripts/nodefile.py and scripts/blast.py.

    python scripts/redteam_outillage.py

  OU1 nodefile.run = subprocess.run of `node -e` on the same program: stdout, stderr, return code, stdin, environment,
      process.argv; a 300 KiB program that `-e` refuses (« Argument list too long ») runs; the temporary file is removed,
      after a success, an error and a timeout
  OU2 every script runs Node through nodefile: no `subprocess.run([<node>, "-e", <program>]` left in scripts/ (AST scan),
      every caller imports it
  OU3 blast.py on a crafted git repository: a red team holding a line the diff removes is « certain », one naming a
      touched JS function or a called Python function is « possible », an unrelated one is absent, a Python name used only
      as a word of a sentence does not count; the test file importing a hit red team is listed
  OU4 blast.py replayed on audit PR 8's first commit (6486067 -> acb3e8b, red teams as they were): all ten red teams that
      broke in CI are named, at least seven « certain » (skipped when the history is not in the clone, as in CI)
  OU5 mutation test of OU1-OU4 and OU6 (mutants built in memory)
  OU6 wiring and docs: README section, CLAUDE.md rule, test file and its CI duration
  OU7 every camelCase function the page scripts call (app.js, stats.js) is declared in them (function, const/let/var,
      destructuring, a parameter) or is a browser global: PR 11 removed `moyRange` while « Où je me situe » still called it
      and the live page showed « moyRange is not defined » (owner, 2026-11-28); CI has no browser, so this is read
      statically; mutants: a removed declaration, a call to an unknown name in a template, a name left only as an object key
  OU8 every browser program a red team keeps as a module constant (`require('playwright')`) PARSES (`node --check`, its
      __PLACEHOLDERS__ set to 0): CI has no browser, so a syntax error there skipped silently until the nightly run (Codex,
      PR #137: a `//` comment swallowed VT6's `});`); mutants: that comment, an unclosed template, a stray brace
  OU9 no plain string of the page scripts holds a « ${…} »: between simple or double quotes it is never computed, so the
      student reads the code itself (Codex, PR #329: « un taux sous ${fmt(…)} % »); mutants: both sentences found that day
      put back between double quotes, and one between simple quotes
"""
from __future__ import annotations

import argparse
import copy
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
sys.path.insert(0, str(ROOT / "scripts"))
import jstext  # noqa: E402
import memoire  # noqa: E402  (A5.3: CLAUDE.md + .claude/rules)

CHECKS = []
BROKE_IN_PR8 = ("vitesse", "carte", "carterecherche", "masque", "reorientation", "admis", "securite_large", "ux", "multiples", "liste")


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self):
        self.src = {k: (ROOT / "scripts" / f"{k}.py").read_text() for k in ("nodefile", "blast")}
        self.readme = (ROOT / "README.md").read_text() if (ROOT / "README.md").exists() else ""
        self.claude = memoire.texte() if bool(memoire.fichiers()) else ""
        self.durations = (ROOT / "tests" / "durations.json").read_text()
        self.scripts = {p: Path(p).read_text() for p in glob.glob(str(ROOT / "scripts" / "*.py"))}
        self.page = {n: (ROOT / "suptracker" / "static" / n).read_text() for n in ("app.js", "stats.js")}

    def mod(self, k):
        m = types.ModuleType(f"{k}_ou")
        m.__file__ = str(ROOT / "scripts" / f"{k}.py")
        exec(compile(self.src[k], m.__file__, "exec"), m.__dict__)
        return m


def tmp_count(where: str) -> int:
    return len(glob.glob(os.path.join(where, "rt_node_*.js")))


# ------------------------------------------------------------------ OU1
PROG = """const fs = require('fs'); const d = JSON.parse(fs.readFileSync(0, 'utf8'));
process.stderr.write('E' + d.x); process.stdout.write(JSON.stringify([process.argv.slice(1), d.x, process.env.OU_VAR || null]));
process.exit(d.code);"""


@check("OU1 nodefile.run = node -e: stdout, stderr, code, stdin, env, argv, require from the working directory; a 300 KiB program runs; the temp file is always removed")
def ou1(c: Ctx):
    nf = c.mod("nodefile")
    exe = shutil.which("node")
    if not exe:
        return True, "skipped (node not installed)"
    bad = []
    own = tempfile.mkdtemp(prefix="ou1_")                  # a private temp dir: red teams running beside this one write theirs in /tmp
    saved, tempfile.tempdir = tempfile.tempdir, own
    try:
        return _ou1(nf, exe, bad, own)
    finally:
        tempfile.tempdir = saved
        shutil.rmtree(own, ignore_errors=True)


def _ou1(nf, exe, bad, own):
    before = tmp_count(own)
    for code in (0, 3):
        kw = dict(input=json.dumps({"x": "é<b>", "code": code}), capture_output=True, text=True, timeout=60, env={**os.environ, "OU_VAR": "v"})
        a = subprocess.run([exe, "-e", PROG, "a1", "--b"], **kw)
        b = nf.run([exe, "-e", PROG, "a1", "--b"], **kw)
        if (a.stdout, a.stderr, a.returncode) != (b.stdout, b.stderr, b.returncode):
            bad.append(("differs", code, a.stdout, b.stdout, a.returncode, b.returncode))
    big = "// " + "x" * 300_000 + "\nprocess.stdout.write('ok')"
    try:
        subprocess.run([exe, "-e", big], capture_output=True, text=True, timeout=60)
        refused = False
    except OSError:
        refused = True
    r = nf.run([exe, "-e", big], capture_output=True, text=True, timeout=60)
    if r.stdout != "ok":
        bad.append(("big program", r.stdout[:40], r.stderr[-120:]))
    try:
        nf.run([exe, "-e", "while (true) {}"], capture_output=True, text=True, timeout=1)
        bad.append("no timeout raised")
    except subprocess.TimeoutExpired:
        pass
    with tempfile.TemporaryDirectory() as d:                # a package installed in the working directory's node_modules
        os.makedirs(os.path.join(d, "node_modules", "ou_local_pkg"))
        with open(os.path.join(d, "node_modules", "ou_local_pkg", "index.js"), "w") as f:
            f.write("module.exports = 'local';")
        req = "process.stdout.write(require('ou_local_pkg') + ' ' + require('path').sep)"
        env = {k: v for k, v in os.environ.items() if k != "NODE_PATH"}
        a = subprocess.run([exe, "-e", req], capture_output=True, text=True, timeout=60, cwd=d, env=env)
        b = nf.run([exe, "-e", req], capture_output=True, text=True, timeout=60, cwd=d, env=env)
        if a.stdout != b.stdout or not b.stdout.startswith("local"):
            bad.append(("require from the working directory", a.stdout, b.stdout, b.stderr[-160:]))
    r2 = nf.run([exe, "--version"], capture_output=True, text=True)
    if not r2.stdout.startswith("v"):
        bad.append("a plain command is not passed through")
    if tmp_count(own) != before:
        bad.append(("temporary files left", tmp_count(own) - before))
    return not bad, f"-e refuses 300 KiB: {refused}; problems {bad[:3]}"


# ------------------------------------------------------------------ OU2
def node_e_calls(src: str) -> list[int]:
    """Lines of `subprocess.run([...,"-e", ...])` (the forbidden form)."""
    import ast
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return [-1]
    out = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "run" \
                and isinstance(n.func.value, ast.Name) and n.func.value.id == "subprocess" and n.args \
                and isinstance(n.args[0], ast.List) and len(n.args[0].elts) >= 2 \
                and isinstance(n.args[0].elts[1], ast.Constant) and n.args[0].elts[1].value == "-e":
            out.append(n.lineno)
    return out


@check("OU2 every script runs Node through nodefile: no subprocess.run([node, \"-e\", …]) left, every caller imports it")
def ou2(c: Ctx):
    bad = []
    users = 0
    for p, src in sorted(c.scripts.items()):
        name = Path(p).name
        if name in ("nodefile.py", "redteam_outillage.py"):
            continue
        lines = node_e_calls(src)
        if lines:
            bad.append((name, lines[:3]))
        if "nodefile.run(" in src:
            users += 1
            if not re.search(r"^import nodefile\b", src, re.M):
                bad.append((name, "uses nodefile without importing it"))
    return not bad and users >= 50, f"{users} scripts run Node through nodefile; problems {bad[:5]}"


# ------------------------------------------------------------------ OU3
APP_OLD = """function keepMe(a) {
  return a + 1;
}
function changeMe(x) {
  const label = "Formation visée : ancienne ligne";
  return label + x;
}
const SOME_CONST = 3;
function goneSoon(y) {
  return y * 2;
}
"""
APP_NEW = APP_OLD.replace('const label = "Formation visée : ancienne ligne";', 'const label = "Formation visée : nouvelle ligne";') \
    .replace("function goneSoon(y) {\n  return y * 2;\n}\n", "")
PY_OLD = '''def voeux(x):
    return x


def compute_total(a, b):
    return a + b
'''
PY_NEW = PY_OLD.replace("return a + b", "return a + b + 0")
RT = {
    "redteam_anchor.py": 'ANCHOR = "Formation visée : ancienne ligne"\n',
    "redteam_name.py": 'import subprocess\nPROG = "top(js, \\"changeMe\\")"\n',
    "redteam_call.py": "from suptracker import mod\nmod.compute_total(1, 2)\n",
    "redteam_word.py": 'TEXT = "the compute_total of the vœux shown"\n',
    "redteam_other.py": 'X = "keepMe is unrelated"\n',
    "redteam_gone.py": 'NAMES = ("goneSoon",)\n',
}
TESTS = {"test_anchor.py": "import redteam_anchor as R\n", "test_other.py": "import redteam_other as R\n"}


def crafted_repo(d: Path):
    g = lambda *a: subprocess.run(["git", *a], cwd=d, capture_output=True, text=True, check=True)  # noqa: E731
    g("init", "-q")
    g("config", "user.email", "rt@example.invalid")
    g("config", "user.name", "rt")
    (d / "suptracker" / "suptracker" / "static").mkdir(parents=True)
    (d / "suptracker" / "scripts").mkdir()
    (d / "suptracker" / "tests").mkdir()
    (d / "suptracker" / "suptracker" / "static" / "app.js").write_text(APP_OLD)
    (d / "suptracker" / "suptracker" / "mod.py").write_text(PY_OLD)
    for k, v in RT.items():
        (d / "suptracker" / "scripts" / k).write_text(v)
    for k, v in TESTS.items():
        (d / "suptracker" / "tests" / k).write_text(v)
    g("add", "-A")
    g("commit", "-q", "-m", "base")
    (d / "suptracker" / "suptracker" / "static" / "app.js").write_text(APP_NEW)
    (d / "suptracker" / "suptracker" / "mod.py").write_text(PY_NEW)
    return g("rev-parse", "HEAD").stdout.strip()


@check("OU3 blast on a crafted repo: removed anchor = certain, touched name = possible, a word in a sentence or an unrelated red team = absent")
def ou3(c: Ctx):
    bl = c.mod("blast")
    with tempfile.TemporaryDirectory() as t:
        d = Path(t)
        base = crafted_repo(d)
        found = bl.scan(base, cwd=d)
        hits = {h["file"]: h for h in bl.readers(found, root=d / "suptracker")}
        tests = bl.tests_for(list(hits.values()), root=d / "suptracker")
    bad = []
    want = {"scripts/redteam_anchor.py": "certain", "scripts/redteam_name.py": "possible", "scripts/redteam_call.py": "possible",
            "scripts/redteam_gone.py": "possible"}          # a function the diff deletes is read in the OLD file
    for f, tier in want.items():
        if f not in hits or hits[f]["tier"] != tier:
            bad.append((f, hits.get(f, {}).get("tier"), tier))
    for f in ("scripts/redteam_word.py", "scripts/redteam_other.py"):
        if f in hits:
            bad.append((f, "listed", hits[f]["why"]))
    # a deletion's hunk may start on the line before (git's choice): a neighbour may be listed, an untouched far one never
    if not {"changeMe", "goneSoon"} <= found["names"]["js"] or "keepMe" in found["names"]["js"] or "compute_total" not in found["names"]["py"] or "voeux" in found["names"]["py"]:
        bad.append(("names", sorted(found["names"]["js"]), sorted(found["names"]["py"])))
    if "tests/test_anchor.py" not in tests or "tests/test_other.py" in tests:
        bad.append(("tests", tests))
    return not bad, f"hits {sorted((f, h['tier']) for f, h in hits.items())}; problems {bad}"


# ------------------------------------------------------------------ OU4
@check("OU4 blast replayed on audit PR 8 (6486067 -> acb3e8b): every red team that broke in CI is named, >= 7 certain")
def ou4(c: Ctx):
    have = subprocess.run(["git", "cat-file", "-e", "6486067^{commit}"], cwd=REPO, capture_output=True).returncode == 0 \
        and subprocess.run(["git", "cat-file", "-e", "acb3e8b^{commit}"], cwd=REPO, capture_output=True).returncode == 0
    if not have:
        return True, "skipped (audit PR 8's commits are not in this clone)"
    bl = c.mod("blast")
    found = bl.scan("6486067", head="acb3e8b")
    hits = {h["file"]: h["tier"] for h in bl.readers(found, at="6486067")}
    missed = [b for b in BROKE_IN_PR8 if f"scripts/redteam_{b}.py" not in hits]
    certain = [b for b in BROKE_IN_PR8 if hits.get(f"scripts/redteam_{b}.py") == "certain"]
    return not missed and len(certain) >= 7, f"named {len(BROKE_IN_PR8) - len(missed)}/10, certain {certain}; missed {missed}; {len(hits)} files listed"


# ------------------------------------------------------------------ OU6
def docs_ok(c: Ctx, readme=None, claude=None, durations=None) -> list[str]:
    readme = c.readme if readme is None else readme
    claude = c.claude if claude is None else claude
    durations = c.durations if durations is None else durations
    bad = []
    if "## Anti-breakage tooling (lot 1, PR 9" not in readme:
        bad.append("README section")
    if "**Anti-breakage tooling (lot 1, PR 9" not in claude or "scripts/blast.py" not in claude or "nodefile" not in claude:
        bad.append("CLAUDE.md rule")
    if not (ROOT / "tests" / "test_outillage.py").exists() or '"tests/test_outillage.py"' not in durations:
        bad.append("test file or its CI duration")
    return bad


@check("OU6 wiring and docs: README section, CLAUDE.md rule, test file and its CI duration")
def ou6(c: Ctx):
    bad = docs_ok(c)
    return not bad, f"problems {bad}"


# ------------------------------------------------------------------ OU5
MUTANTS = [
    ("nodefile", "OU1", "argv keeps the file path", "PRELUDE = \"process.argv.splice(1, 1); require", "PRELUDE = \"0; require"),
    ("nodefile", "OU1", "require resolved from the temporary file", "require = require('module').createRequire(process.cwd() + '/'); \"", "\""),
    ("nodefile", "OU1", "the program still passed by -e", "return subprocess.run([args[0], path, *args[3:]], *a, **kw)",
     "return subprocess.run(args, *a, **kw)"),
    ("nodefile", "OU1", "the temporary file left behind", "                os.unlink(path)", "                pass"),
    ("blast", "OU3", "anchors never certain", "                    sure = True", "                    sure = False"),
    ("blast", "OU3", "a Python word counts as a use", '(word(n, src) if kind == "js" else py_use(n, src))', "word(n, src)"),
    ("blast", "OU3", "the old file's functions ignored", "names[kind] |= touched(units(old), olds) | touched(units(new), news)",
     "names[kind] |= touched(units(new), news)"),
    ("blast", "OU3", "a removed anchor ignored", "if len(frag) >= MIN_FRAG and frag in old and frag not in new:",
     "if len(frag) >= MIN_FRAG and frag in old and frag in new:"),
    ("blast", "OU3", "test files of a hit red team not listed", "        if any(re.search(", "        if False and any(re.search("),
    ("blast", "OU4", "long anchors only", "MIN_FRAG = 16", "MIN_FRAG = 60"),
]


@check("OU5 mutation test: nodefile and blast bugs are each caught")
def ou5(c: Ctx):
    base = [fn.check_name.split()[0] for fn in CHECKS if fn.check_name[:3] in ("OU1", "OU3", "OU4", "OU6") and not fn(c)[0]]
    if base:
        return False, f"the unmutated code fails {base}: mutants not counted"
    by = {fn.check_name.split()[0]: fn for fn in CHECKS}
    history = "skipped" not in by["OU4"](c)[1]        # without audit PR 8's commits the OU4 mutant cannot be judged
    caught, missed, total = 0, [], 0
    for kind, target, name, old, new in MUTANTS:
        if target == "OU4" and not history:
            continue
        total += 1
        if c.src[kind].count(old) != 1:
            missed.append(f"{name} (anchor found {c.src[kind].count(old)} times)")
            continue
        m = copy.copy(c)
        m.src = dict(c.src, **{kind: c.src[kind].replace(old, new, 1)})
        try:
            ok = by[target](m)[0]
        except Exception:  # noqa: BLE001  a crash is a catch
            ok = False
        caught += not ok
        if ok:
            missed.append(name)
    for name, kw in (("README", {"readme": ""}), ("CLAUDE.md", {"claude": ""}), ("CI duration", {"durations": "{}"})):
        total += 1
        caught += bool(docs_ok(c, **kw))
        if not docs_ok(c, **kw):
            missed.append(name)
    return not missed, f"{caught}/{total} caught; missed {missed}"


# ------------------------------------------------------------------ OU7
# Browser globals the page scripts call; anything else must be declared in app.js or stats.js.
JS_GLOBALS = {"fetch", "setTimeout", "clearTimeout", "setInterval", "clearInterval", "encodeURIComponent",
              "decodeURIComponent", "parseInt", "parseFloat", "isNaN", "isFinite", "requestAnimationFrame",
              "cancelAnimationFrame", "matchMedia", "structuredClone", "queueMicrotask", "getComputedStyle", "encodeURI",
              "decodeURI"}
CAMEL = re.compile(r"[a-z][a-z0-9]*[A-Z][A-Za-z0-9]*")   # camelCase only: the French words of the page strings never are


def js_strip(src: str) -> str:
    src = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
    return re.sub(r"(?m)^\s*//.*$", "", src)


def js_declared(src: str) -> set:
    d = set(re.findall(r"\bfunction\*?\s+([A-Za-z_$][\w$]*)", src))
    d |= set(re.findall(r"\b(?:const|let|var|class)\s+([A-Za-z_$][\w$]*)", src))
    for m in re.findall(r"\b(?:const|let|var)\s*[{\[]([^=;]*?)[}\]]\s*=", src):
        d |= set(re.findall(r"(?:^|[,{\s:])\s*\.{0,3}([A-Za-z_$][\w$]*)\s*(?=[,}\]=]|$)", m))
    for m in re.findall(r"\(([^()]*)\)\s*=>", src) + re.findall(r"function\s*[\w$]*\s*\(([^()]*)\)", src):
        d |= set(re.findall(r"([A-Za-z_$][\w$]*)", m))
    d |= set(re.findall(r"([A-Za-z_$][\w$]*)\s*=>", src))
    return d


def js_undefined_calls(page: dict) -> dict:
    srcs = {n: js_strip(s) for n, s in page.items()}
    known = set().union(*(js_declared(s) for s in srcs.values())) | JS_GLOBALS
    bad = {}
    for n, s in srcs.items():
        for m in re.finditer(r"(?<![\w$.])([A-Za-z_$][\w$]*)\s*\(", s):
            name = m.group(1)
            if CAMEL.fullmatch(name) and name not in known:
                bad.setdefault(f"{n}:{name}", s[:m.start()].count("\n") + 1)
    return bad


@check("OU7 every camelCase function app.js and stats.js call is declared in them or is a browser global (« moyRange is not defined », 2026-11-28)")
def ou7(c: Ctx):
    bad = js_undefined_calls(c.page)
    if bad:
        return False, f"called but never declared: {bad}"
    app = c.page["app.js"]
    mutants = [
        ("a removed declaration (PR 11's moyRange)", app.replace("function moyRange(pos) {", "function moyRangeOld(pos) {", 1)),
        ("a call to an unknown name in a template", app.replace("function bgCell(f) {", "function bgCell(f) {\n  const zz = `${noSuchHelper(f)}`;", 1)),
        ("a name left only as an object key", app.replace("function moyRange(pos) {", "const moyKeys = { moyRange: (pos) => {", 1)),
    ]
    missed = [n for n, src in mutants if src == app or not js_undefined_calls(dict(c.page, **{"app.js": src}))]
    sane = js_undefined_calls({"x.js": "function outer(cb, { pinIt }) { const [aB, ...restOf] = [1]; cb(); pinIt(); return ((sortBy) => sortBy())(); }"})
    if sane:
        return False, f"false alarm on parameters / destructuring: {sane}"
    return not missed, f"0 undefined call; mutants missed {missed}"


# ------------------------------------------------------------------ OU8
def browser_programs(scripts: dict) -> dict:
    """{(script, constant): program} for every module-level string constant that drives a browser."""
    import ast
    out = {}
    for p, src in sorted(scripts.items()):
        try:
            tree = ast.parse(src)
        except SyntaxError:
            continue
        for node in tree.body:
            if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
                v = node.value.value
                if "require('playwright')" in v or 'require("playwright")' in v:
                    for t in node.targets:
                        if isinstance(t, ast.Name):
                            out[(Path(p).name, t.id)] = v
    return out


def unparsed(programs: dict) -> dict:
    node = shutil.which("node")
    bad = {}
    for key, prog in programs.items():
        fd, path = tempfile.mkstemp(suffix=".js", prefix="rt_check_")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(re.sub(r"__[A-Z0-9_]+__", "0", prog))
            r = subprocess.run([node, "--check", path], capture_output=True, text=True, timeout=60)
            if r.returncode:
                bad[key] = next((x for x in r.stderr.splitlines() if "Error" in x), r.stderr[-120:])
        finally:
            os.unlink(path)
    return bad


@check("OU8 every browser program of the red teams parses (node --check): a syntax error never waits for the nightly run")
def ou8(c: Ctx):
    if not shutil.which("node"):
        return True, "node absent: not run"
    progs = browser_programs(c.scripts)
    bad = unparsed(progs)
    if bad or len(progs) < 20:
        return False, f"{len(progs)} programs; not parsed {bad}"
    # the PR #137 bug: a one-line callback whose closing « }); » a trailing « // » comment swallows
    key, line = next(((k, ln) for k, v in progs.items() for ln in v.splitlines()
                      if "=> {" in ln and ln.rstrip().endswith("});") and "//" not in ln), (next(iter(progs)), ""))
    src = progs[key]
    swallowed = line[:line.rstrip().rfind("});")] + "// a comment });" if line else line
    mutants = [("a // comment swallowing the closing });", src.replace(line, swallowed, 1) if line else src),
               ("an unclosed template", src + "\nconst t = `${1};"),
               ("a stray brace", src + "\n}")]
    missed = [n for n, m in mutants if m == src or not unparsed({key: m})]
    return not missed, f"{len(progs)} browser programs parse; mutants missed {missed}"


# ------------------------------------------------------------------ OU9
def raw_placeholders(page: dict) -> list:
    """[(file, line, text)] for every string literal whose « ${ » a student would read as such."""
    return [(n, src.count("\n", 0, i) + 1, t[:90]) for n, src in sorted(page.items())
            for i, t in jstext.strings(src) if "${" in t]


@check("OU9 no plain string of the page scripts holds a « ${…} »: a student never reads the code instead of the figure")
def ou9(c: Ctx):
    bad = raw_placeholders(c.page)
    if bad:
        return False, f"never computed: {bad}"
    app = c.page["app.js"]
    mutants = []
    for start in (" Vos vœux de sécurité ont une fiabilité moyenne ou faible", " ou parce que les bacheliers généraux y représentent"):
        i = app.find("`" + start)
        j = app.find("`", i + 1)
        mutants.append((start[:40], app[:i] + '"' + app[i + 1:j] + '"' + app[j + 1:] if i > 0 else app))
    mutants.append(("simple quotes", app + "\nconst zz9 = 'sous ${1 + 1} %';\n"))
    missed = [n for n, m in mutants if m == app or not raw_placeholders({"app.js": m})]
    return not missed, f"0 raw placeholder in {len(c.page)} scripts; mutants missed {missed}"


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
