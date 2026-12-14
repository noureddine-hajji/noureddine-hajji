"""Red team of table R, the regulatory barrier (pre-registration v27, section 8; `suptracker/robustesse_barriere.py`).

  RR1 the owner's workbook read by an OWN parser (no shared code): « Oui » keeps the proposed scores, « Non » the comment's first
      line; the frozen CSV equals it family by family (scores, R, verdict, reason).
  RR2 the frozen file: its SHA-256 is `EMPREINTE_R`, the module refuses another digest; every score in {0, 0.5, 1}; R = the
      maximum of the three; one row per family, sorted, the header as written.
  RR3 hostile workbooks are refused: an unknown verdict, a « Non » without its four scores or its reason, an R that is not the
      maximum, a score of 0.7, a family twice, another header.
  RR4 the pre-registration names the table and the rule (section 8), and the source register lists the workbook.
  RR5 real data: the families are exactly the Métiers 2030 families of the warehouse (`core.m2030_famille`).
  RR6 mutation test: every seeded bug is caught.

Run: python scripts/redteam_barriere.py [--real]
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import re
import sys
import tempfile
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
SRC = {"b": ROOT / "suptracker" / "robustesse_barriere.py"}
DOC = ROOT / "docs" / "robustesse" / "preenregistrement-v27.md"
CHECKS = []


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


def load(src: str):
    m = types.ModuleType("suptracker.robustesse_barriere_rt")
    m.__file__, m.__package__ = str(SRC["b"]), "suptracker"
    exec(compile(src, str(SRC["b"]), "exec"), m.__dict__)
    return m


class Ctx:
    def __init__(self, real: bool, src: dict | None = None):
        self.real = real
        self.src = src or {k: p.read_text(encoding="utf-8") for k, p in SRC.items()}
        self.B = load(self.src["b"])


def own_rows(path: Path) -> dict:
    """An own reading of the owner's workbook: cells by column letter, the comment's first line by its own pattern."""
    from openpyxl import load_workbook
    ws = load_workbook(path, data_only=True).worksheets[0]
    out = {}
    num = lambda s: float(str(s).strip().replace(",", "."))   # noqa: E731
    for row in ws.iter_rows(min_row=2):
        cell = {c.column_letter: c.value for c in row}
        if cell.get("A") is None:
            continue
        code = str(cell["A"]).strip()
        if str(cell.get("K") or "").strip() == "Oui":
            sc = tuple(num(cell[k]) for k in ("D", "F", "H"))
            why = "; ".join(str(cell[k]) for k in ("E", "G", "I") if cell.get(k) and str(cell[k]) not in ("aucun", "aucune"))
        else:
            first, _, rest = str(cell["L"]).strip().partition("\n")
            vals = re.findall(r"(?:Monopole|Quota|Responsabilit\S+|R\s*=)\s*([0-9],?[0-9]?)", first)
            sc = tuple(num(v) for v in vals[:3])
            why = re.sub(r"\s+", " ", rest).strip()
        out[code] = (sc, max(sc), str(cell.get("K")).strip(), why)
    return out


def frozen(c: Ctx) -> dict:
    rows = list(csv.DictReader(io.StringIO(c.B.TABLE.read_text(encoding="utf-8"))))
    return {r["fap87"]: ((float(r["monopole"]), float(r["quota"]), float(r["responsabilite"])), float(r["R"]),
                         r["verdict"], r["raison"]) for r in rows}


@check("RR1 the owner's workbook read by an own parser equals the frozen table, family by family")
def rr1(c: Ctx):
    own, got = own_rows(c.B.CLASSEUR), frozen(c)
    diff = [k for k in sorted(set(own) | set(got)) if own.get(k) != got.get(k)]
    mod = {r["fap87"]: ((r["monopole"], r["quota"], r["responsabilite"]), r["R"], r["verdict"], r["raison"])
           for r in c.B.lire_classeur(c.B.CLASSEUR)}
    diff2 = [k for k in sorted(set(own) | set(mod)) if own.get(k) != mod.get(k)]
    bad = diff[:5] + [f"module {k}" for k in diff2[:5]]
    # each score can be the maximum: a crafted « Oui » row per position, read by the module
    from openpyxl import load_workbook
    with tempfile.TemporaryDirectory() as d:
        for pos, col in ((0, 4), (1, 6), (2, 8)):
            wb = load_workbook(c.B.CLASSEUR)
            ws = wb.worksheets[0]
            for k in (4, 6, 8):
                ws.cell(2, k, 1 if k == col else 0)
            ws.cell(2, 10, 1)
            ws.cell(2, 11, "Oui")
            p = Path(d) / "m.xlsx"
            wb.save(p)
            r0 = next(r for r in c.B.lire_classeur(p) if r["fap87"] == str(ws.cell(2, 1).value).strip())
            got = (r0["monopole"], r0["quota"], r0["responsabilite"], r0["R"])
            if got != tuple(1.0 if i == pos else 0.0 for i in range(3)) + (1.0,):
                bad.append(f"crafted row, score {pos} the maximum: read {got}")
    n = sum(1 for v in own.values() if v[2] == "Non")
    return not bad, f"{len(own)} families, {n} corrected by the owner; differences {bad}"


@check("RR2 the frozen file: digest published and enforced, scores in {0, 0.5, 1}, R = maximum, sorted, header")
def rr2(c: Ctx):
    bad = []
    body = c.B.TABLE.read_bytes()
    if hashlib.sha256(body).hexdigest() != c.B.EMPREINTE_R:
        bad.append("digest differs from EMPREINTE_R")
    if body.decode("utf-8") != c.B.csv_texte(c.B.lire_classeur(c.B.CLASSEUR)):
        bad.append("the frozen file is not the workbook's writing")
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "t.csv"
        p.write_bytes(body.replace(b",0.5,", b",1,", 1))
        try:
            c.B.table(p)
            bad.append("a changed file was read")
        except ValueError:
            pass
    head = body.decode("utf-8").split("\n", 1)[0]
    if head != ",".join(c.B.COLONNES):
        bad.append("header")
    rows = frozen(c)
    if list(rows) != sorted(rows):
        bad.append("not sorted")
    for k, (sc, r, _v, why) in rows.items():
        if any(x not in (0.0, 0.5, 1.0) for x in sc) or r != max(sc):
            bad.append(f"{k} scores {sc} R {r}")
        if r and not why:
            bad.append(f"{k}: a barrier without its reason")
    try:
        t = c.B.table()
        if len(t) != len(rows):
            bad.append("table() lost rows")
    except ValueError as e:
        bad.append(f"table() refused the frozen file: {e}")
    return not bad, f"{len(rows)} rows; R = 1 for {sum(1 for v in rows.values() if v[1] == 1)}; problems {bad[:4]}"


HOSTILE = [
    ("unknown verdict", lambda ws: ws.cell(2, 11, "Peut-être")),
    ("Non without scores", lambda ws: (ws.cell(2, 11, "Non"), ws.cell(2, 12, "Pas d'accord.\nUne raison."))),
    ("Non without reason", lambda ws: (ws.cell(2, 11, "Non"), ws.cell(2, 12, "Monopole 0,5     Quota 0     Responsabilité 0     R = 0,5"))),
    ("R not the maximum", lambda ws: (ws.cell(2, 11, "Non"), ws.cell(2, 12, "Monopole 0,5     Quota 0     Responsabilité 0     R = 1\nRaison."))),
    ("score 0.7", lambda ws: (ws.cell(2, 11, "Oui"), ws.cell(2, 4, 0.7), ws.cell(2, 6, 0), ws.cell(2, 8, 0), ws.cell(2, 10, 0.7))),
    ("a family twice", lambda ws: ws.cell(3, 1, ws.cell(2, 1).value)),
    ("another header", lambda ws: ws.cell(1, 4, "Monopole")),
]


@check("RR3 hostile workbooks are refused (verdict, missing scores or reason, R, a score, duplicates, header)")
def rr3(c: Ctx):
    from openpyxl import load_workbook
    missed = []
    with tempfile.TemporaryDirectory() as d:
        for name, edit in HOSTILE:
            wb = load_workbook(c.B.CLASSEUR)
            edit(wb.worksheets[0])
            p = Path(d) / "h.xlsx"
            wb.save(p)
            try:
                c.B.lire_classeur(p)
                missed.append(name)
            except ValueError:
                pass
    return not missed, f"{len(HOSTILE) - len(missed)}/{len(HOSTILE)} refused; accepted {missed}"


@check("RR4 the pre-registration names the table and its rule; the source register lists the workbook")
def rr4(c: Ctx):
    from suptracker import sources
    bad = []
    doc = DOC.read_text(encoding="utf-8")
    for need in ("R, la barrière réglementaire", "monopole d'exercice", "quota de\n  formation", "`R` = leur maximum"):
        if need not in doc:
            bad.append(f"v27 lacks {need!r}")
    reg = [s for s in sources.SOURCES if s.get("file_glob") == c.B.CLASSEUR.name]
    if len(reg) != 1 or reg[0].get("status") != "depose":
        bad.append("the workbook is not registered once as « depose »")
    return not bad, f"problems {bad}"


@check("RR5 real data: the families are exactly the Métiers 2030 families of the warehouse")
def rr5(c: Ctx):
    if not c.real:
        return True, "skipped (crafted mode)"
    import duckdb
    from suptracker import config
    con = duckdb.connect(str(config.DB_PATH), read_only=True)
    fam = {r[0]: r[1] for r in con.execute("SELECT fap87, libelle FROM core.m2030_famille").fetchall()}
    rows = frozen(c)
    names = {r["fap87"]: r["famille"] for r in csv.DictReader(io.StringIO(c.B.TABLE.read_text(encoding="utf-8")))}
    bad = sorted(set(fam) ^ set(rows))[:5] + [k for k in fam if k in names and names[k] != fam[k]][:5]
    return not bad, f"{len(fam)} families in the warehouse; differences {bad}"


MUTANTS = [  # (key, name, old, new, checks expected to catch it)
    ("b", "Oui read from the comment", 'if verdict == "Oui":', 'if verdict == "Ouiii":', {"RR1", "RR3"}),
    ("b", "R not checked against the maximum", "if rr != max(m, q, s):", "if False:", {"RR3"}),
    ("b", "a Non without reason accepted", "if not raison:", "if False:", {"RR3"}),
    ("b", "score 0.7 accepted", "if x not in SCORES:", "if False:", {"RR3"}),
    ("b", "a family twice accepted", "if code in seen:", "if False:", {"RR3"}),
    ("b", "header not checked", "if tuple(rows[0][:len(HEAD)]) != HEAD:", "if False:", {"RR3"}),
    ("b", "digest not enforced", "if EMPREINTE_R is None or empreinte(path) != EMPREINTE_R:", "if EMPREINTE_R is None:", {"RR2"}),
    ("b", "unsorted writing", 'for r in sorted(rows, key=lambda x: x["fap87"]):', "for r in rows[::-1]:", {"RR2"}),
    ("b", "responsibility dropped from R", '"R": max(m, q, s)', '"R": max(m, q)', {"RR1"}),
    ("b", "quota read in the monopoly's place", "m, q, s = _score(r[3]), _score(r[5]), _score(r[7])",
     "m, q, s = _score(r[5]), _score(r[5]), _score(r[7])", {"RR1"}),
]


def run(real: bool = False, src: dict | None = None, only: set | None = None) -> list[tuple[str, bool, str]]:
    c = Ctx(real, src)
    out = []
    for fn in CHECKS:
        tag = fn.check_name.split()[0]
        if only and tag not in only:
            continue
        try:
            ok, msg = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, msg = False, f"crash: {type(e).__name__}: {e}"
        out.append((fn.check_name, ok, msg))
    return out


@check("RR6 mutation test: every seeded bug is caught")
def rr6(c: Ctx):
    missed = []
    for key, name, old, new, expect in MUTANTS:
        if c.src[key].count(old) != 1:
            missed.append(f"{name}: anchor found {c.src[key].count(old)} times")
            continue
        res = run(False, {**c.src, key: c.src[key].replace(old, new)}, only=expect)
        if all(ok for _, ok, _ in res):
            missed.append(name)
    return not missed, f"{len(MUTANTS) - len(missed)}/{len(MUTANTS)} caught; missed {missed}"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--real", action="store_true")
    a = ap.parse_args()
    res = run(a.real)
    for name, ok, msg in res:
        print(("PASS " if ok else "FAIL ") + name + "\n     " + msg)
    return 0 if all(ok for _, ok, _ in res) else 1


if __name__ == "__main__":
    sys.exit(main())
