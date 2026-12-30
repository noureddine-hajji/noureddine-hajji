"""Red team of PR T3 (owner's answers to the red team of 2 Dec 2026): the site is ready for the 2026 SIES campaign.

    python scripts/redteam_annees.py [--rehearsal]

  AN1 no campaign span is typed in what a student reads: no « 2022–2025 », « 2022-2025 » or « 2022 à 2025 » (the span of
      config.YEARS) in a Python string that is not a docstring (ast), nor in a line of app.js, stats.js or index.html that is not
      a comment; the page reads its span from /api/meta (`yearsSpan`, `yearsA`)
  AN2 with 2026 added to config.YEARS (a fresh process, config patched before any import), the served texts say « 2022–2026 »
      and never « 2022–2025 »: the method texts, the trust pages, the home summary, the calendar note, the source register; the
      calibration reads hold-out 2026, transitions (2024, 2025), persistence = the two latest transitions inside one calculation
      of the access rate (sprint A3), the Prévision calibrates on 2025
  AN3 the page's helpers: META.years [2022..2026] gives « 2022–2026 » and « 2022 à 2026 », unsorted or with a foreign value
      the min and max of the integers, no META an empty string (never a typed fallback)
  AN4 rehearsal (--rehearsal; tests/test_rehearsal.py): a synthetic warehouse built with a 2026 campaign serves the years
      2022-2026, forecasts (mart.forecast, mart.prevision) for 2027 from 2026, the Prévision report's hold-out 2026, the
      calibration's hold-out 2026 and its serving rows for 2027
  AN5 decision 7 (no switch to the 2026 data during the freeze): until 11 March 2027 included, config.YEARS ends in 2025
  AN6 mutation test of AN1-AN3, AN5 and AN7 (mutants built in memory)
  AN7 the calibration and hold-out years of the method texts, the glossary and the repère note follow config.YEARS (Codex)
"""
from __future__ import annotations

import argparse
import ast
import contextlib
import datetime as dt_
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import apitext  # noqa: E402  (sprint 8.3: the server, whole)
STATIC = ROOT / "suptracker" / "static"
PKG = ROOT / "suptracker"
CHECKS = []

import nodefile  # noqa: E402  (lot 1, PR 9: Node programs through a file)
from suptracker import config as C  # noqa: E402

FREEZE_END = dt_.date(2027, 3, 11)


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


def span_patterns(years) -> re.Pattern:
    a, b = min(years), max(years)
    return re.compile(rf"\b{a}\s*[–-]\s*{b}\b|\b{a} à {b}\b")


class Ctx:
    def __init__(self, rehearsal: bool = False):
        self.rehearsal = rehearsal
        self.years = tuple(C.YEARS)
        self.reload()

    def reload(self):
        self.js = (STATIC / "app.js").read_text()
        self.others = {"stats.js": (STATIC / "stats.js").read_text(), "index.html": (STATIC / "index.html").read_text()}
        self.py = {p.name: p.read_text() for p in apitext.fichiers()}


# ------------------------------------------------------------------ AN1 no typed span
def docstring_ids(tree) -> set:
    out = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(getattr(first, "value", None), ast.Constant) and isinstance(first.value.value, str):
                out.add(id(first.value))
    return out


def typed_in_python(sources: dict, pat: re.Pattern) -> list:
    found = []
    for name, src in sources.items():
        tree = ast.parse(src)
        docs = docstring_ids(tree)
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docs and pat.search(node.value):
                found.append((name, node.lineno, pat.search(node.value).group(0)))
    return found


def typed_in_page(text: str, pat: re.Pattern, comment: str = "//") -> list:
    return [(i + 1, pat.search(line).group(0)) for i, line in enumerate(text.splitlines())
            if pat.search(line) and not line.lstrip().startswith((comment, "<!--", "*"))]


@check("AN1 no campaign span typed in a served string (Python, app.js, stats.js, index.html): the span is read from config.YEARS")
def an1(c: Ctx):
    pat = span_patterns(c.years)
    py = typed_in_python(c.py, pat)
    js = typed_in_page(c.js, pat)
    other = [(n, x) for n, t in c.others.items() for x in typed_in_page(t, pat)]
    helpers = all(f"function {f}(" in c.js for f in ("yearsSpan", "yearsA", "metaYears")) and "META.years" in c.js
    ok = not py and not js and not other and helpers
    return ok, f"span {min(c.years)}–{max(c.years)}; Python {py[:3]}; app.js {js[:3]}; others {other[:3]}; helpers {helpers}"


# ------------------------------------------------------------------ AN2 a fresh process with 2026 added
PATCHED = r"""
import json, sys
sys.path[:0] = [%(root)r]
import suptracker.config as C
C.YEARS = tuple(C.YEARS) + (C.NEXT_YEAR,); C.LATEST_YEAR = max(C.YEARS); C.NEXT_YEAR = C.LATEST_YEAR + 1
from suptracker import api, calendrier, chiffres, legal, seo, sources, calibration as CAL, prevision as PV
texts = {"methodology": json.dumps(api.METHODOLOGY, ensure_ascii=False), "pages": " ".join(legal.page(s)["html"] for s in legal.SLUGS),
         "chiffres": chiffres.page(), "home": seo.home_head("https://x.example"),
         "calendrier": json.dumps(calendrier.SUR_SUPCOMPASS, ensure_ascii=False),
         "sources": json.dumps([s["title"] for s in sources.SOURCES], ensure_ascii=False)}
from suptracker import glossary
calib = {"prevision": api.METHODOLOGY["prevision"], "repere": api.METHODOLOGY["repere"], "glossary": glossary.GLOSSARY["prevision"][1]}
print(json.dumps({"years": list(C.YEARS), "texts": texts, "calib_texts": calib, "holdout": CAL.HOLDOUT, "calib": list(CAL.CALIBRATION_TARGETS),
                  "persist": list(CAL.PERSISTENCE_TARGETS), "prev_calib": PV.CALIBRATION_TARGET, "prev_holdout": PV.HOLDOUT}))
"""


def taux_transitions(years) -> list[int]:
    """Sprint A3: the transitions inside ONE calculation of the access rate (config.RUPTURES names the first campaign of a new
    one). Zone stability and the rate's forecast errors are measured on these only: the red team's own reading of the rule."""
    breaks = C.RUPTURES.get("taux_acces_ens", ())
    return [t for t in sorted(years) if t - 1 in years and not any(t - 1 < b <= t for b in breaks)]


def patched_run(extra: str = "") -> dict:
    prog = PATCHED % {"root": str(ROOT)}
    if extra:
        prog = prog.replace("from suptracker import api,", extra + "\nfrom suptracker import api,")
    r = subprocess.run([sys.executable, "-c", prog], capture_output=True, text=True, timeout=600, cwd=str(ROOT))
    if r.returncode:
        raise RuntimeError(r.stderr[-800:])
    return json.loads(r.stdout.strip().splitlines()[-1])


@check("AN2 with 2026 added to config.YEARS, the texts say « 2022–2026 » and the forecasts' years move by one")
def an2(c: Ctx, extra: str = ""):
    d = patched_run(extra)
    y = d["years"]
    new, old = span_patterns(y), span_patterns(c.years)
    stale = {k: old.search(t).group(0) for k, t in d["texts"].items() if old.search(t)}
    fresh = {k: bool(new.search(t)) for k, t in d["texts"].items()}
    last = max(y)
    years_ok = (d["holdout"] == last and d["calib"] == [last - 2, last - 1] and d["persist"] == taux_transitions(y)[-2:]
                and d["prev_calib"] == last - 1 and d["prev_holdout"] == last)
    fresh.pop("calendrier", None)                         # audit 10, PR 10: the calendar's own text names no year any more (stale still read)
    ok = not stale and all(fresh.values()) and years_ok
    return ok, (f"years {y}; stale {stale}; new span present {fresh}; hold-out {d['holdout']}, calib {d['calib']}, "
                f"persistence {d['persist']}, prévision {d['prev_calib']}/{d['prev_holdout']}")


# ------------------------------------------------------------------ AN3 the page's helpers
def node_eval(js: str, meta) -> dict:
    start = js.index("function metaYears(")
    end = js.index("\n", js.index("function yearsA(")) + 1
    prog = "let META = " + json.dumps(meta) + ";\n" + js[start:end] + \
        "process.stdout.write(JSON.stringify({span: yearsSpan(), a: yearsA()}));"
    r = nodefile.run(["node", "-e", prog], capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise RuntimeError(r.stderr[-400:])
    return json.loads(r.stdout)


@check("AN3 the page's helpers read META.years: min–max of the integers, an empty string without META (never a typed fallback)")
def an3(c: Ctx):
    cases = [({"years": [2022, 2023, 2024, 2025, 2026]}, ("2022–2026", "2022 à 2026")),
             ({"years": [2025, 2022, 2024]}, ("2022–2025", "2022 à 2025")),
             ({"years": [2023, "x", None, 2027]}, ("2023–2027", "2023 à 2027")),
             (None, ("", "")), ({"years": []}, ("", ""))]
    bad = []
    for meta, want in cases:
        got = node_eval(c.js, meta)
        if (got["span"], got["a"]) != want:
            bad.append((meta, got, want))
    return not bad, f"{len(cases)} cases; problems {bad[:3]}"


# ------------------------------------------------------------------ AN4 the rehearsal build
REHEARSAL = r"""
import json, sys
from pathlib import Path
sys.path[:0] = [%(root)r, %(tests)r]
import suptracker.config as C
C.YEARS = tuple(C.YEARS) + (C.NEXT_YEAR,); C.LATEST_YEAR = max(C.YEARS); C.NEXT_YEAR = C.LATEST_YEAR + 1
import synthetic
synthetic.YEARS = C.YEARS
import duckdb
d = Path(%(dir)r)
synthetic.make_raw(d / "raw")
db = synthetic.cached_build(d / "raw", d / "w.duckdb", success_source=None, poursuite_sources=None, cereq_source=None, onisep_sources={})
con = duckdb.connect(str(db), read_only=True)
q = lambda s: [list(r) for r in con.execute(s).fetchall()]
print(json.dumps({"years": json.loads(con.execute("SELECT value FROM meta.build WHERE key = 'years'").fetchone()[0]),
    "sessions": q("SELECT DISTINCT session FROM core.formation_year ORDER BY 1"),
    "forecast": q("SELECT DISTINCT target FROM mart.forecast"),
    "prevision": q("SELECT DISTINCT target, last_session FROM mart.prevision"),
    "report": q("SELECT DISTINCT target, holdout FROM mart.prevision_report"),
    "calib": q("SELECT DISTINCT phase, target FROM mart.calibration_report ORDER BY 1, 2")}))
"""


@check("AN4 rehearsal: a synthetic warehouse with a 2026 campaign forecasts 2027 from 2026 (hold-out 2026) everywhere")
def an4(c: Ctx):
    if not c.rehearsal:
        return True, "skipped (--rehearsal; tests/test_rehearsal.py runs it)"
    with tempfile.TemporaryDirectory() as t:
        prog = REHEARSAL % {"root": str(ROOT), "tests": str(ROOT / "tests"), "dir": t}
        r = subprocess.run([sys.executable, "-c", prog], capture_output=True, text=True, timeout=1500, cwd=str(ROOT))
        if r.returncode:
            return False, r.stderr[-800:]
        d = json.loads(r.stdout.strip().splitlines()[-1])
    nxt = C.NEXT_YEAR
    want = {"years": list(C.YEARS) + [nxt], "sessions": [[y] for y in list(C.YEARS) + [nxt]], "forecast": [[nxt + 1]],
            "prevision": [[nxt + 1, nxt]], "report": [[nxt + 1, nxt]],
            # sprint A3: the rate's predictor is chosen on the transition before its hold-out, inside one calculation
            "calib": [["holdout", nxt], ["predictor", taux_transitions(list(C.YEARS) + [nxt])[-2]], ["serving", nxt + 1]]}
    diff = {k: (d.get(k), v) for k, v in want.items() if d.get(k) != v}
    return not diff, f"rehearsal {d['years']}: forecasts {d['forecast']}, prévision {d['prevision']}; differences {diff}"


# ------------------------------------------------------------------ AN5 the freeze
@check("AN5 decision 7: no switch to the 2026 data during the freeze (until 11 March 2027, config.YEARS ends in 2025)")
def an5(c: Ctx, today: dt_.date | None = None):
    today = today or dt_.date.today()
    if today > FREEZE_END:
        return True, f"after the freeze ({FREEZE_END}): YEARS {c.years} free to move"
    return max(c.years) == 2025, f"today {today}, YEARS {c.years}: the 2026 campaign waits for the end of the freeze"


# ------------------------------------------------------------------ AN7 the calibration years of the method texts (Codex)
CALIB_TYPED = re.compile(r"(?:réglée?s? sur|testée?s? sur(?: l'année)?|trompée en|vraies valeurs)\s+(?:les campagnes\s+)?\d{4}")


def calib_expected(last: int) -> dict:
    return {"prevision": [f"trompée en {last - 1}", f"réglée sur {last - 1}, puis testée sur {last}", f"vraies valeurs {last}"],
            "repere": [f"réglée sur {last - 2} et {last - 1}, puis testée sur {last}", f"valeurs {last} tombées"],
            "glossary": [f"testée sur l'année {last}"]}


def repere_note(js: str, cal) -> str:
    start = js.index("function repereNote(")
    end = js.index("\n}\n", start) + 3
    prog = ("const esc = (x) => String(x); const tip = () => '';\n" + js[start:end] +
            "process.stdout.write(JSON.stringify(repereNote(" + json.dumps(cal) + ")));")
    r = nodefile.run(["node", "-e", prog], capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise RuntimeError(r.stderr[-400:])
    return json.loads(r.stdout)


@check("AN7 the calibration and hold-out years of the method texts, the glossary and the repère note move with config.YEARS (Codex)")
def an7(c: Ctx, extra: str = ""):
    typed = [(n, m.group(0)) for n, t in c.py.items() for m in CALIB_TYPED.finditer(t)]
    typed += [("app.js", m.group(0)) for m in CALIB_TYPED.finditer(c.js)]
    served = '"calibration": list(CALIBRATION_TARGETS)' in c.py.get("calibration.py", "")
    d = patched_run(extra)
    last = max(d["years"])
    missing = {k: [w for w in want if w not in d["calib_texts"][k]] for k, want in calib_expected(last).items()}
    missing = {k: v for k, v in missing.items() if v}
    cal = {"target": last + 1, "level": 0.8, "holdout": last, "calibration": [last - 2, last - 1], "coverage": {}}
    note = repere_note(c.js, cal)
    bare = repere_note(c.js, {**cal, "calibration": None})
    note_ok = (f"réglées sur {last - 2}-{last - 1} et testées sur {last}" in note
               and "réglées" not in bare and f"testées sur {last}" in bare and not re.search(r"\b20\d\d\b", bare.replace(str(last), "").replace(str(last + 1), "")))
    ok = not typed and served and not missing and note_ok
    return ok, (f"years {d['years']}; typed {typed[:3]}; summary serves the calibration years {served}; "
                f"stale texts {missing}; repère note {note_ok}")


# ------------------------------------------------------------------ AN6 mutation test
def mutants():
    out = []

    def text(name, field, old, new, checks, key=None):
        def apply(c):
            if key:
                src = getattr(c, field)[key]
                assert old in src, f"anchor not found: {old[:40]}"
                getattr(c, field)[key] = src.replace(old, new, 1)
            else:
                src = getattr(c, field)
                assert old in src, f"anchor not found: {old[:40]}"
                setattr(c, field, src.replace(old, new, 1))
        out.append((name, apply, lambda c: c.reload(), checks))

    text("a typed span back in the page", "js", "${yearsSpan()}", "2022–2025", {"AN1"})
    text("a typed span back in a method text", "py", "{config.years_span()}", "2022–2025", {"AN1"}, key="api.py")
    text("« 2022 à 2025 » typed in the trust page", "py", "{config.years_a()}", "2022 à 2025", {"AN1"}, key="chiffres.py")
    text("a typed fallback in the helper", "js", 'return y.length ? `${Math.min(...y)}–${Math.max(...y)}` : "";',
         'return y.length ? `${Math.min(...y)}–${Math.max(...y)}` : "2022–2025";', {"AN3"})
    text("the helper keeps foreign values", "js", ".filter((y) => Number.isInteger(y))", "", {"AN3"})
    text("min and max swapped", "js", "`${Math.min(...y)} à ${Math.max(...y)}`", "`${y[0]} à ${y[y.length - 1]}`", {"AN3"})

    def patched(name, extra, checks):
        state = {}

        def apply(c):
            state["fn"] = an2
            c._extra = extra

        def restore(c):
            c.__dict__.pop("_extra", None)
        out.append((name, apply, restore, checks))

    patched("hold-out typed 2025", "import suptracker.calibration as _K; _K.HOLDOUT = 2025", {"AN2"})
    patched("the prévision method text reads a typed hold-out", "import suptracker.prevision as _P; _P.HOLDOUT = 2025", {"AN7"})
    patched("the repère text reads typed calibration years", "import suptracker.calibration as _K; _K.CALIBRATION_TARGETS = (2023, 2024)", {"AN2", "AN7"})
    text("the repère text typed again (Codex)", "py", "puis testée sur {CAL.HOLDOUT}", "puis testée sur 2025", {"AN7"}, key="api.py")
    text("the glossary hold-out typed", "py", "testée sur l'année {PV.HOLDOUT}", "testée sur l'année 2025", {"AN7"}, key="glossary.py")
    text("the repère note typed again (Codex)", "js", "${calYears.length ? `réglées sur ${calYears.join(\"-\")} et ` : \"\"}",
         "réglées sur 2023-2024 et ", {"AN7"})
    text("the summary no longer serves the calibration years", "py", '"calibration": list(CALIBRATION_TARGETS), ', "", {"AN7"},
         key="calibration.py")
    patched("prévision calibration typed 2024", "import suptracker.prevision as _P; _P.CALIBRATION_TARGET = 2024", {"AN2"})
    patched("a typed source title", "import suptracker.config as _C2; _C2.years_span = lambda sep='–': '2022' + sep + '2025'", {"AN2"})

    def freeze_broken(c):
        c._years = c.years
        c.years = tuple(c.years) + (2026,)
    out.append(("2026 switched on during the freeze", freeze_broken, lambda c: setattr(c, "years", c._years), {"AN5"}))
    return out


@check("AN6 mutation test: every seeded bug in AN1-AN3, AN5 and AN7 is caught by the check it targets")
def an6(c: Ctx):
    missed, n = [], 0
    for name, apply, restore, targets in mutants():
        n += 1
        try:
            apply(c)
            caught = set()
            for fn in CHECKS:
                key = fn.check_name.split()[0]
                if key in targets:
                    try:
                        if key in ("AN2", "AN7"):
                            ok, _ = fn(c, getattr(c, "_extra", ""))
                        elif key == "AN5":
                            ok, _ = fn(c, dt_.date(2027, 1, 20))
                        else:
                            ok, _ = fn(c)
                    except Exception:  # noqa: BLE001 - a crash under a mutant counts as caught
                        ok = False
                    if not ok:
                        caught.add(key)
            if caught != targets:
                missed.append((name, sorted(targets - caught)))
        finally:
            restore(c)
    return not missed, f"{n} mutants; missed {missed}"


def run(db: Path | None = None, real: bool = False, browser: bool = False, checks: set | None = None,
        rehearsal: bool = False) -> list[dict]:
    c = Ctx(rehearsal)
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
    ap.add_argument("--rehearsal", action="store_true")
    ap.add_argument("--db", default=None)
    ap.add_argument("--real", action="store_true")
    a = ap.parse_args()
    res = run(rehearsal=a.rehearsal)
    for r in res:
        print(("PASS " if r["ok"] else "FAIL ") + r["check"] + "\n       " + str(r["detail"]))
    print(f"\n{sum(r['ok'] for r in res)}/{len(res)} checks passed")
    sys.exit(0 if all(r["ok"] for r in res) else 1)


if __name__ == "__main__":
    with contextlib.suppress(KeyboardInterrupt):
        main()
