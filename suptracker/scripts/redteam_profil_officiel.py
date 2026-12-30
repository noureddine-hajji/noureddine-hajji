"""Red team of the fiche's per-bac figures in the warehouse (owner, 2026-12-11: « au plus proche des chiffres officiels »).

    python scripts/redteam_profil_officiel.py [--real] [--checks FO1,FO2]

`suptracker/profil_officiel.py` puts the harvested « selon mon profil » figures (data/fiches/profil/profil.csv) in
`core.fiche_profil` and says, row by row, whether the fiche counts the candidates the ministry counts. No page reads the
table yet.

  FO1 the table against an INDEPENDENT reading of the file (csv rows, own rules) and of the ministry's counts: same rows, same
      figures, same `concorde`; nothing computed (the rate is the file's)
  FO2 doctored files: a formation with a bac missing or twice, a rate that is not the truncated ratio, proposals above the
      candidates, a rate printed under two proposals, letters in a cell, a code or a year that is not digits are dropped
      WHOLE with their reason; the others stay; no file = an empty table
  FO3 `concorde`: equal, within 5 %, just outside, no ministry row, a campaign the ministry has not published (NULL, never
      false), a fiche with no candidate; `usable` needs the rate, the agreement and 20 candidates
  FO4 `niveaux` against its own re-derivation (crafted world, and the real warehouse with --real): the shares add up to 100,
      a line under 20 candidates or with more ranked than confirmed never counts, a report that is not cross-checked never
  FO5 wiring: the build calls the module after the reports, the file is in the data fingerprint, the register names the
      source, and NO page or route reads the table while the register says « prevu »
  FO6 mutation test: each seeded bug of the module (built in memory) is caught by FO1-FO4
  FO7 docs: README section, CLAUDE.md rule, test file and its CI duration
  FO8 (PR 2) `route`: only the rows a page may put forward (rate printed, the ministry's candidates, at least 20), the
      fiche's printed rate, the asked campaign; by hand on the crafted world, an independent reading of the real table
  FO9 (PR 2, real data) served: `carte.bac_lines` reads the fiche first exactly where a usable row exists, `voeux.figures`
      (Mes vœux, the search card, the one-page list) carries it and the report's total, /api/formation its own campaign's
  FO10 (PR 2) ONE order on every page, in Node on the page's own functions against an own re-derivation over every
      combination of sources: the student's line from 20 candidates, the fiche, a weaker line, the report's total, the
      estimates last; who the fiche counts is said; 16 seeded bugs (page and module) are caught
"""
from __future__ import annotations

import argparse
import csv
import math
import json
import re
import sys
import tempfile
import time
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import apitext  # noqa: E402  (sprint 8.3: the server, whole)
import memoire  # noqa: E402  (A5.3: CLAUDE.md + .claude/rules)
import nodefile  # noqa: E402

WAREHOUSE = ROOT / "data" / "suptracker.duckdb"
STORE = ROOT / "data" / "fiches" / "profil"
HEAD = ["cod_aff_form", "annee", "bac", "candidats", "classes", "tous_classes", "propositions", "taux", "integres", "secteur",
        "simulateur", "base_ans", "moyennes", "combinaisons"]
CHECKS = []


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


def module(src: str | None = None):
    """The module, or a mutant of it, built in memory."""
    path = ROOT / "suptracker" / "profil_officiel.py"
    text = path.read_text(encoding="utf-8") if src is None else src
    mod = types.ModuleType("suptracker.profil_officiel_rt")
    mod.__file__ = str(path)
    mod.__package__ = "suptracker"
    exec(compile(text, mod.__file__, "exec"), mod.__dict__)  # noqa: S102
    return mod


# ------------------------------------------------------------------ crafted world
def row(cod, bac, n, cl=None, p=None, t="auto", g=None, annee=2025):
    if n and p is None:
        p, g = 0, 0
    if t == "auto":
        t = (100 * p // n) if n and p is not None and p >= 2 else None
    f = lambda x: "" if x is None else str(x)  # noqa: E731
    return {"cod_aff_form": str(cod), "annee": str(annee), "bac": bac, "candidats": f(n), "classes": f(cl),
            "propositions": f(p), "taux": f(t), "integres": f(g)}


def write(folder: Path, rows: list[dict]) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    with open(folder / "profil.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=HEAD, restval="")
        w.writeheader()
        w.writerows(rows)
    return folder


GOOD = [  # code 101: plain; 102: a bac without candidate; 103: within 5 %; 104: outside; 105: no ministry row; 106: year 2026
    row(101, "bg", 200, 150, 80, g=30), row(101, "bt", 40, 30, 10, g=4), row(101, "bp", 25, 20, 1, g=0),
    row(102, "bg", 60, 60, 60, g=20), row(102, "bt", 0), row(102, "bp", 19, 10, 5, g=1),
    row(103, "bg", 100, None, 50, g=10), row(103, "bt", 21, 21, 7, g=2), row(103, "bp", 20, 15, 4, g=1),
    row(104, "bg", 100, 90, 50, g=10), row(104, "bt", 30, 20, 6, g=1), row(104, "bp", 0),
    row(105, "bg", 50, 40, 20, g=5), row(105, "bt", 0), row(105, "bp", 0),
    row(106, "bg", 80, 70, 40, g=9, annee=2026), row(106, "bt", 0, annee=2026), row(106, "bp", 0, annee=2026),
    row(101, "bg", 210, 160, 90, g=33, annee=2024), row(101, "bt", 0, annee=2024), row(101, "bp", 0, annee=2024),
    # 110: the fiche prints a bac pro rate, the ministry publishes NO proposal to bac pro candidates (« aucune proposition » stays)
    row(110, "bg", 0), row(110, "bt", 0), row(110, "bp", 40, 30, 8, g=0),
]
SIES = [  # cod, session, pp bg/bt/bp, pc bg/bt/bp, prop bg/bt/bp, taux
    ("101", 2025, 200, 40, 25, 10, 0, 0, 90, 12, 1, 45.0),
    ("102", 2025, 60, 0, 19, 0, 0, 0, 60, 0, 5, 95.0),
    ("103", 2025, 105, 20, 22, 0, 0, 0, 55, 7, 4, 50.0),     # 100/105 in, 21/20 in, 20/22 out (2 > 1.1)
    ("104", 2025, 106, 30, None, 300, 0, 0, 200, 6, 0, 30.0),  # 100/106 out
    ("106", 2025, 80, 0, 0, 0, 0, 0, 40, 0, 0, 50.0),
    ("107", 2025, 500, 60, 30, 0, 0, 0, 250, 20, 3, 40.0),   # no fiche, a report
    ("108", 2025, 15, 300, 0, 0, 0, 0, 5, 100, 0, 35.0),     # no fiche, no report: estimate for bt, nothing for bg
    ("110", 2025, 0, 0, 40, 0, 0, 0, 0, 0, 0, 20.0),
    ("101", 2024, 210, 0, 0, 0, 0, 0, 95, 0, 0, 44.0),
]
REPORTS = [("101", 2025, True), ("107", 2025, True), ("103", 2025, False)]
LINES = [  # cod, session, bac, rang, libelle, autres, confirmes, en_position
    ("101", 2025, "bg", 1, "A & B", False, 150, 60), ("101", 2025, "bg", 2, "A & C", False, 19, 9),
    ("101", 2025, "bg", 3, "Autres doublettes", True, 60, 20), ("101", 2025, "bt", 1, "STI2D", False, 30, 40),
    ("107", 2025, "bg", 1, "A & B", False, 400, 200), ("107", 2025, "bg", 2, "Autres doublettes", True, 10, 3),
    ("107", 2025, "bt", 1, "STMG", False, 12, 2), ("107", 2025, "bt", 2, "Autres doublettes", True, 60, 9),
    ("103", 2025, "bg", 1, "A & B", False, 90, 50),
    ("107", 2025, "bp", 1, "Commerce", False, 35, 10),  # its one line answers every bac pro candidate: no fallback used
]


def world(con):
    con.execute("CREATE SCHEMA IF NOT EXISTS core")
    con.execute("""CREATE OR REPLACE TABLE core.formation_year (cod_aff_form VARCHAR, session INTEGER, nb_voe_pp_bg INTEGER,
        nb_voe_pp_bt INTEGER, nb_voe_pp_bp INTEGER, nb_voe_pc_bg INTEGER, nb_voe_pc_bt INTEGER, nb_voe_pc_bp INTEGER,
        prop_tot_bg INTEGER, prop_tot_bt INTEGER, prop_tot_bp INTEGER, taux_acces_ens DOUBLE, nb_voe_pp INTEGER,
        nb_voe_pc INTEGER, prop_tot INTEGER)""")
    for r in SIES:
        pp = sum(x or 0 for x in r[2:5])
        pc = sum(x or 0 for x in r[5:8])
        con.execute("INSERT INTO core.formation_year VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    [*r, pp, pc, sum(r[8:11])])
    con.execute("CREATE OR REPLACE TABLE core.rapport (cod_aff_form VARCHAR, session INTEGER, recoupe BOOLEAN)")
    con.executemany("INSERT INTO core.rapport VALUES (?, ?, ?)", REPORTS)
    con.execute("""CREATE OR REPLACE TABLE core.rapport_doublette (cod_aff_form VARCHAR, session INTEGER, bac VARCHAR,
        rang INTEGER, libelle VARCHAR, autres BOOLEAN, confirmes INTEGER, en_position INTEGER)""")
    con.executemany("INSERT INTO core.rapport_doublette VALUES (?, ?, ?, ?, ?, ?, ?, ?)", LINES)
    return con


class Ctx:
    def __init__(self, real: bool, mod=None):
        import duckdb
        self.real = real and WAREHOUSE.exists() and (STORE / "profil.csv").exists()
        self.M = mod or module()
        self.tmp = Path(tempfile.mkdtemp(prefix="rt_po_"))
        self.con = world(duckdb.connect())
        self.src = write(self.tmp / "ok", GOOD)
        self.M.build(self.con, self.src)
        self.rcon = None
        if self.real:
            self.rcon = duckdb.connect()
            self.rcon.execute(f"ATTACH '{WAREHOUSE}' AS w (READ_ONLY)")
            self.rcon.execute("CREATE SCHEMA core")
            for t in ("formation_year", "rapport", "rapport_doublette"):
                self.rcon.execute(f"CREATE VIEW core.{t} AS SELECT * FROM w.core.{t}")
            self.rstat = self.M.build(self.rcon, STORE)


# ------------------------------------------------------------------ FO1 independent reading
def own_rows(folder: Path, con) -> dict:
    """{(code, year, bac): (candidats, classes, propositions, taux, integres, ministere, concorde)} by this file's own rules."""
    num = lambda x: int(x) if x.strip() else None  # noqa: E731
    by: dict = {}
    for r in csv.reader(open(folder / "profil.csv", encoding="utf-8", newline="")):
        if r[0] == "cod_aff_form":
            continue
        by.setdefault((r[0], r[1]), []).append(r)
    out = {}
    sies = {}
    for cod, an, *v in con.execute("SELECT cod_aff_form, session, nb_voe_pp_bg, nb_voe_pp_bt, nb_voe_pp_bp FROM core.formation_year").fetchall():
        for bac, m in zip(("bg", "bt", "bp"), v):
            if m is not None:
                sies[(str(cod), int(an), bac)] = int(m)
    for (cod, an), rs in by.items():
        if {x[2] for x in rs} != {"bg", "bt", "bp"} or len(rs) != 3:
            continue
        ok = True
        for x in rs:
            n, cl, p, t, g = (num(x[i]) for i in (3, 4, 6, 7, 8))
            if n == 0:
                ok &= cl is None and p is None and t is None and g is None
                continue
            ok &= p is not None and g is not None and g <= p <= n and (cl is None or p <= cl <= n)
            ok &= t is None or (p >= 2 and t == math.floor(100 * p / n))
        if not ok:
            continue
        for x in rs:
            n = num(x[3])
            m = sies.get((cod, int(an), x[2]))
            agree = None if m is None else (20 * abs(n - m) <= max(n, m))
            out[(cod, int(an), x[2])] = (n, num(x[4]), num(x[6]), num(x[7]), num(x[8]), m, agree)
    return out


def table(con) -> dict:
    return {(r[0], r[1], r[2]): tuple(r[3:]) for r in con.execute("""SELECT cod_aff_form, annee, bac, candidats, classes,
        propositions, taux, integres, ministere, concorde FROM core.fiche_profil""").fetchall()}


def fo1(c) -> list[str]:
    bad = []
    for name, con, folder in [("crafted", c.con, c.src)] + ([("real", c.rcon, STORE)] if c.real else []):
        want, got = own_rows(folder, con), table(con)
        if set(want) != set(got):
            bad.append(f"{name}: rows differ ({len(want)} wanted, {len(got)} stored, e.g. {sorted(set(want) ^ set(got))[:3]})")
        diff = [k for k in want if k in got and want[k] != got[k]]
        if diff:
            bad.append(f"{name}: {len(diff)} rows differ, e.g. {diff[0]} {want[diff[0]]} / {got[diff[0]]}")
        if not want:
            bad.append(f"{name}: no row")
    return bad


@check("FO1 the table = an independent reading of the file and of the ministry's counts")
def t1(c):
    bad = fo1(c)
    n = len(table(c.rcon)) if c.real else len(table(c.con))
    return not bad, "; ".join(bad[:4]) or f"{n} rows equal ({'real' if c.real else 'crafted'})"


# ------------------------------------------------------------------ FO2 doctored files
def doctored() -> list[tuple[str, list[dict], str]]:
    keep = [row(900, "bg", 50, 40, 20, g=5), row(900, "bt", 0), row(900, "bp", 0)]
    d = lambda rows: keep + rows  # noqa: E731
    return [
        ("bac missing", d([row(1, "bg", 30, 20, 10, g=1), row(1, "bt", 0)]), "pas les trois bacs"),
        ("bac twice", d([row(1, "bg", 30, 20, 10, g=1), row(1, "bg", 30, 20, 10, g=1), row(1, "bt", 0), row(1, "bp", 0)]),
         "pas les trois bacs"),
        ("unknown bac", d([row(1, "bg", 30, 20, 10, g=1), row(1, "bt", 0), row(1, "xx", 0)]), "pas les trois bacs"),
        ("rate rounded", d([row(1, "bg", 30, 20, 20, t=67, g=1), row(1, "bt", 0), row(1, "bp", 0)]), "comptes"),
        ("proposals above candidates", d([row(1, "bg", 30, None, 31, t=None, g=1), row(1, "bt", 0), row(1, "bp", 0)]), "comptes"),
        ("proposals above ranked", d([row(1, "bg", 30, 9, 10, g=1), row(1, "bt", 0), row(1, "bp", 0)]), "comptes"),
        ("joined above proposals", d([row(1, "bg", 30, 20, 10, g=11), row(1, "bt", 0), row(1, "bp", 0)]), "comptes"),
        ("rate under two proposals", d([row(1, "bg", 30, 20, 1, t=3, g=0), row(1, "bt", 0), row(1, "bp", 0)]), "comptes"),
        ("figures with no candidate", d([row(1, "bg", 30, 20, 10, g=1), row(1, "bt", 0, p=1), row(1, "bp", 0)]), "comptes"),
        ("no candidates cell", d([row(1, "bg", None), row(1, "bt", 0), row(1, "bp", 0)]), "comptes"),
        ("letters", d([{**row(1, "bg", 30, 20, 10, g=1), "propositions": "dix"}, row(1, "bt", 0), row(1, "bp", 0)]), "illisible"),
        ("negative", d([{**row(1, "bg", 30, 20, 10, g=1), "integres": "-1"}, row(1, "bt", 0), row(1, "bp", 0)]), "illisible"),
        ("code not digits", d([row("1;x", "bg", 30, 20, 10, g=1), row("1;x", "bt", 0), row("1;x", "bp", 0)]), "code ou année"),
        ("year not a year", d([row(1, "bg", 30, 20, 10, g=1, annee="25"), row(1, "bt", 0, annee="25"),
                               row(1, "bp", 0, annee="25")]), "code ou année"),
    ]


def fo2(c) -> list[str]:
    import duckdb
    bad = []
    for i, (name, rows, reason) in enumerate(doctored()):
        con = world(duckdb.connect())
        st = c.M.build(con, write(c.tmp / f"d{i}", rows))
        got = {k[0] for k in table(con)}
        if got != {"900"}:
            bad.append(f"{name}: kept {sorted(got)}")
        if not any(reason in k for k in st["ecartees"]) or sum(st["ecartees"].values()) != 1:
            bad.append(f"{name}: reasons {st['ecartees']}")
    con = world(duckdb.connect())
    for src in (c.tmp / "nothing", None):
        st = c.M.build(con, src)
        if st["lignes"] or table(con):
            bad.append("no file: rows stored")
    return bad


@check("FO2 a doctored formation is dropped whole with its reason, the others stay")
def t2(c):
    bad = fo2(c)
    return not bad, "; ".join(bad[:4]) or f"{len(doctored())} doctored files, no file"


# ------------------------------------------------------------------ FO3 concorde, usable
def fo3(c) -> list[str]:
    bad = []
    t = table(c.con)
    want = {("101", 2025, "bg"): True, ("101", 2025, "bp"): True, ("102", 2025, "bt"): True, ("103", 2025, "bg"): True,
            ("103", 2025, "bt"): True, ("103", 2025, "bp"): False, ("104", 2025, "bg"): False, ("104", 2025, "bp"): None,
            ("105", 2025, "bg"): None, ("106", 2026, "bg"): None, ("101", 2024, "bg"): True}
    for k, v in want.items():
        if k not in t or t[k][6] is not v:
            bad.append(f"{k}: concorde {t.get(k, ['?'] * 7)[6]} for {v}")
    for a, b, v in [(100, 100, True), (100, 105, True), (95, 100, True), (94, 100, False), (100, 106, False), (0, 0, True),
                    (0, 1, False), (20, 21, True), (20, 22, False), (None, 5, None), (5, None, None)]:
        if c.M.concorde(a, b) is not v:
            bad.append(f"concorde({a}, {b}) = {c.M.concorde(a, b)}")
    rows = c.M.of_codes(c.con, ["101", "102", "103", "104", "105", "106"], 2025)
    use = {(cod, b) for cod, d in rows.items() for b, r in d.items() if c.M.usable(r)}
    if use != {("101", "bg"), ("101", "bt"), ("102", "bg"), ("103", "bg"), ("103", "bt"), ("104", "bt")}:
        bad.append(f"usable: {sorted(use)}")
    if "106" in rows or set(c.M.of_codes(c.con, ["106"], 2026)) != {"106"}:
        bad.append("of_codes mixes the years")
    if c.M.of_codes(c.con, []) or c.M.usable(None) or c.M.usable({"taux": 50, "concorde": None, "candidats": 99}):
        bad.append("usable without agreement")
    return bad


@check("FO3 concorde (equal, within 5 %, outside, nothing to compare) and the rule of a usable rate")
def t3(c):
    bad = fo3(c)
    return not bad, "; ".join(bad[:4]) or "11 stored cases, 11 pairs, usable rows"


# ------------------------------------------------------------------ FO4 niveaux
def own_niveaux(con, annee: int) -> dict:
    checked = {r[0] for r in con.execute("SELECT cod_aff_form FROM core.rapport WHERE session = ? AND recoupe", [annee]).fetchall()}
    lines: dict = {}
    for cod, bac, autres, conf, pos in con.execute("""SELECT cod_aff_form, bac, autres, confirmes, en_position
            FROM core.rapport_doublette WHERE session = ?""", [annee]).fetchall():
        if cod in checked:
            lines.setdefault((cod, bac), []).append((autres, conf, pos))
    fiche = {(r[0], r[1]): r[2:] for r in con.execute("""SELECT cod_aff_form, bac, taux, concorde, candidats
        FROM core.fiche_profil WHERE annee = ?""", [annee]).fetchall()}
    out = {}
    for bac in ("bg", "bt", "bp"):
        acc = dict.fromkeys(("ligne", "autres", "fiche", "rapport_bac", "estimation", "rien"), 0.0)
        tot_n = 0
        left = dict.fromkeys(acc, 0)
        for cod, n, pc, prop, taux, pp_all, pc_all, prop_all in con.execute(f"""SELECT cod_aff_form, nb_voe_pp_{bac},
                nb_voe_pc_{bac}, prop_tot_{bac}, taux_acces_ens, nb_voe_pp, nb_voe_pc, prop_tot FROM core.formation_year
                WHERE session = {annee}""").fetchall():
            if not n or n <= 0:
                continue
            tot_n += n
            ls = lines.get((cod, bac), [])
            tot = sum(x[1] for x in ls)
            rest = float(n)
            if tot:
                for autres, conf, pos in ls:
                    if conf >= 20 and pos <= conf:
                        part = n * conf / tot
                        acc["autres" if autres else "ligne"] += part
                        rest -= part
            f = fiche.get((cod, bac))
            cand = n + (pc or 0)
            all_c = (pp_all or 0) + (pc_all or 0)
            est = None
            if taux is not None and prop is not None and cand and all_c and prop_all:
                est = taux * (prop / cand) / (prop_all / all_c)
            if f and f[0] is not None and f[1] is True and f[2] >= 20:
                k = "fiche"
            elif tot >= 20 and sum(x[2] for x in ls) <= tot:
                k = "rapport_bac"
            elif est is not None and cand >= 20:
                k = "estimation"
            else:
                k = "rien"
            acc[k] += rest
            answered = sum(n * conf / tot for _a, conf, pos in ls if conf >= 20 and pos <= conf) if tot else 0.0
            if n - answered > 1e-9:
                left[k] += 1
        out[bac] = (tot_n, {k: round(100 * v / tot_n, 1) if tot_n else None for k, v in acc.items()}, left)
    return out


def fo4(c) -> list[str]:
    bad = []
    for name, con in [("crafted", c.con)] + ([("real", c.rcon)] if c.real else []):
        got, want = c.M.niveaux(con, 2025), own_niveaux(con, 2025)
        for bac in ("bg", "bt", "bp"):
            g = got[bac]
            if g["candidats"] != want[bac][0]:
                bad.append(f"{name} {bac}: {g['candidats']} candidates for {want[bac][0]}")
            for k, v in want[bac][1].items():
                if v is None or g["parts"][k] is None or abs(g["parts"][k] - v) > 0.11:
                    bad.append(f"{name} {bac} {k}: {g['parts'][k]} for {v}")
            if g["formations_reste"] != want[bac][2]:  # Codex, PR #208
                bad.append(f"{name} {bac}: formations left per source {g['formations_reste']} for {want[bac][2]}")
            if g["candidats"] and abs(sum(g["parts"].values()) - 100) > 0.4:
                bad.append(f"{name} {bac}: shares add up to {sum(g['parts'].values())}")
    g = c.M.niveaux(c.con, 2025)
    # bg: 101 (200: line 150/229, autres 60/229, rest fiche), 102 60 fiche, 103 105 fiche (its report is not cross-checked),
    # 104 106 estimate (fiche disagrees), 106 80 estimate (its fiche is 2026's), 107 500 (line 400/410, rest report), 108 15 nothing
    exp = {"ligne": 200 * 150 / 229 + 500 * 400 / 410, "autres": 200 * 60 / 229,
           "fiche": 200 * 19 / 229 + 60 + 105, "rapport_bac": 500 * 10 / 410, "estimation": 106 + 80, "rien": 15}
    if g["bp"]["formations_reste"]["rapport_bac"] != 0:  # 107: nobody is left for the report's total
        bad.append(f"crafted bp: a formation with no candidate left is counted under a fallback source ({g['bp']['formations_reste']})")
    tot = sum(exp.values())
    for k, v in exp.items():
        if abs(g["bg"]["parts"][k] - round(100 * v / tot, 1)) > 0.11:
            bad.append(f"crafted bg {k}: {g['bg']['parts'][k]} for {round(100 * v / tot, 1)} (by hand)")
    return bad


@check("FO4 niveaux = its own re-derivation; shares add up; weak lines and unchecked reports never count")
def t4(c):
    bad = fo4(c)
    if bad:
        return False, "; ".join(bad[:4])
    g = c.M.niveaux(c.rcon if c.real else c.con, 2025)
    return True, " | ".join(f"{b}: " + ", ".join(f"{k} {v}" for k, v in g[b]["parts"].items()) for b in g)


# ------------------------------------------------------------------ FO5 wiring
def fo5(c) -> list[str]:
    import importlib
    bad = []
    b = (ROOT / "suptracker" / "build.py").read_text(encoding="utf-8")
    if "profil_officiel.build(con)" not in b or b.index("profil_officiel.build(con)") < b.index("rapports.build(con"):
        bad.append("the build does not call the module after the reports")
    fp = (ROOT / "scripts" / "harvest_fingerprint.sh").read_text(encoding="utf-8")
    if "data/fiches/profil/profil.csv" not in fp:
        bad.append("the file is not in the data fingerprint")
    S = importlib.import_module("suptracker.sources")
    reg = [s for s in S.SOURCES if s.get("key") == "fiches_parcoursup_profil"]
    if len(reg) != 1:
        return bad + ["the source is not in the register"]
    served = []
    for p in sorted((ROOT / "suptracker").glob("*.py")) + sorted((ROOT / "suptracker" / "static").glob("*.js")):
        if p.name in ("profil_officiel.py", "build.py", "sources.py"):
            continue
        t = p.read_text(encoding="utf-8")
        if "profil_officiel" in t or "fiche_profil" in t:
            served.append(p.name)
    if (reg[0].get("status") == "prevu") != (not served):
        bad.append(f"register status {reg[0].get('status')} with readers {served}")
    return bad


@check("FO5 wiring: build order, data fingerprint, register, no page reads the table while it is « prevu »")
def t5(c):
    bad = fo5(c)
    return not bad, "; ".join(bad) or "build, fingerprint, register, no reader"


# ------------------------------------------------------------------ FO6 mutation test
MUTANTS = [
    ("rate rounded accepted", "t != 100 * p // n", "t != round(100 * p / n)"),
    ("fallback formation counted with nobody left", "if rest > 1e-9:", "if True:"),
    ("rate under two proposals accepted", "(p < 2 or t != 100 * p // n)", "(t != 100 * p // n)"),
    ("proposals above candidates accepted", "p > n or g > p", "g > p"),
    ("joined above proposals accepted", "p > n or g > p", "p > n"),
    ("ranked not checked", "if cl is not None and (cl > n or p > cl):", "if False:"),
    ("figures with no candidate accepted", "return cl is None and p is None and t is None and g is None", "return True"),
    ("a bac missing accepted", "sorted(r[\"bac\"] for r in rows) != sorted(BACS)", "not rows"),
    ("an incoherent formation half kept", "elif not all(coherent(r) for r in rows):", "elif not any(coherent(r) for r in rows):"),
    ("letters read as nothing", "        raise ValueError(x)", "        return None"),
    ("code not checked", "not (cod.isdigit() and annee.isdigit() and len(annee) == 4)", "False"),
    ("concorde at 10 %", "CONCORDE = 0.05 ", "CONCORDE = 0.10 "),
    ("concorde against the fiche only", "CONCORDE * max(fiche, ministere)", "CONCORDE * fiche + 1"),
    ("nothing to compare = disagreement", "if fiche is None or ministere is None:\n        return None",
     "if fiche is None or ministere is None:\n        return False"),
    ("the ministry's count of another bac", '{"bg": bg, "bt": bt, "bp": bp}', '{"bg": bg, "bt": bg, "bp": bp}'),
    ("the ministry's count of any campaign", "sies[(str(cod), int(session))]", "sies[(str(cod), years[-1])]"),
    ("rate recomputed", 'r["propositions"], r["taux"],\n                    r["integres"]',
     'r["propositions"], (100 * r["propositions"] // r["candidats"] if r["candidats"] else None),\n                    r["integres"]'),
    ("usable without agreement", 'row.get("concorde") is True', 'row.get("concorde") is not False'),
    ("usable under 20", '(row.get("candidats") or 0) >= MIN_CANDIDATS', "True"),
    ("of_codes any year", "WHERE annee = ? AND list_contains(?, cod_aff_form)\"\"\", [annee, list(cods)]",
     "WHERE annee <= ? + 9 AND list_contains(?, cod_aff_form)\"\"\", [annee, list(cods)]"),
    ("weak line counted", "NOT d.autres AND d.confirmes >= {MIN_CANDIDATS} AND", "NOT d.autres AND"),
    ("impossible line counted", "NOT d.autres AND d.confirmes >= {MIN_CANDIDATS} AND d.en_position <= d.confirmes",
     "NOT d.autres AND d.confirmes >= {MIN_CANDIDATS}"),
    ("unchecked report counted", "AND d.bac = '{bac}' AND p.recoupe GROUP BY 1", "AND d.bac = '{bac}' GROUP BY 1"),
    ("fiche of any agreement", "p.taux IS NOT NULL AND p.concorde IS TRUE AND", "p.taux IS NOT NULL AND"),
    ("estimate under 20", "elif has_est and (n_est or 0) >= MIN_CANDIDATS:", "elif has_est:"),
    ("report before the fiche", "            if fiche:\n                k = \"fiche\"\n            elif tot and",
     "            if tot and tot >= MIN_CANDIDATS and (pos or 0) <= tot:\n                k = \"rapport_bac\"\n            elif fiche:\n                k = \"fiche\"\n            elif tot and"),
]


@check("FO6 mutation test: every seeded bug of the module is caught")
def t6(c):
    src = (ROOT / "suptracker" / "profil_officiel.py").read_text(encoding="utf-8")
    missed, n = [], 0
    for name, old, new in MUTANTS:
        if src.count(old) != 1:
            missed.append(f"{name}: anchor found {src.count(old)} times")
            continue
        n += 1
        try:
            m = Ctx(False, module(src.replace(old, new)))
            caught = bool(fo1(m) or fo2(m) or fo3(m) or fo4(m))
        except Exception:  # noqa: BLE001
            caught = True
        if not caught:
            missed.append(name)
    return not missed, f"mutants caught {n - len([m for m in missed if 'anchor' not in m])}/{len(MUTANTS)}; missed {missed}"


# ------------------------------------------------------------------ FO8-FO10 (PR 2): the fiche's rate served, one order of sources
def own_route(con, bac: str, annee: int) -> dict:
    """Independent reading: the rows a page may put forward (rate printed, both counts within 5 %, at least 20 candidates)."""
    out = {}
    none = {r[0] for r in con.execute(f"SELECT cod_aff_form FROM core.formation_year WHERE session = {int(annee)} AND prop_tot_{bac} = 0").fetchall()}
    for cod, n, t, m in con.execute("""SELECT cod_aff_form, candidats, taux, ministere FROM core.fiche_profil
            WHERE annee = ? AND bac = ?""", [annee, bac]).fetchall():
        if t is None or n is None or m is None or n < 20 or cod in none:        # no proposal published: « aucune proposition » stays
            continue
        if abs(n - m) <= 0.05 * max(n, m):
            out[cod] = (t, n)
    return out


def fo8(c) -> list[str]:
    bad = []
    for name, con in [("crafted", c.con)] + ([("real", c.rcon)] if c.real else []):
        for bac in ("bg", "bt", "bp"):
            want = own_route(con, bac, 2025)
            cods = [r[0] for r in con.execute("SELECT DISTINCT cod_aff_form FROM core.fiche_profil").fetchall()] + ["999999999"]
            got = c.M.route(con, cods, bac, 2025)
            if {k: (v["taux"], v["candidats"]) for k, v in got.items()} != want:
                bad.append(f"{name} {bac}: route() gives {len(got)} rows for {len(want)}")
            if any(v["annee"] != 2025 for v in got.values()):
                bad.append(f"{name} {bac}: a row of another campaign")
    exp = {"bg": {"101": 40, "102": 100, "103": 50}, "bt": {"101": 25, "103": 33, "104": 20}, "bp": {}}
    for bac, w in exp.items():                       # by hand: 104 bg disagrees (its bt agrees), 105 has no ministry row, 106 is 2026's
        g = {k: v["taux"] for k, v in c.M.route(c.con, ["101", "102", "103", "104", "105", "106", "110"], bac, 2025).items()}
        if g != w:
            bad.append(f"crafted {bac}: {g} for {w} (by hand)")
    g24 = {k: (v["taux"], v["annee"]) for k, v in c.M.route(c.con, ["101", "102"], "bg", 2024).items()}
    if g24 != {"101": (42, 2024)}:                   # the asked campaign's own row (90 of 210), never the latest's
        bad.append(f"crafted 2024: {g24}")
    if c.M.route(c.con, ["101"], "xx", 2025) or c.M.route(c.con, [], "bg", 2025):
        bad.append("an unknown bac or no code gives rows")
    return bad


@check("FO8 route(): only the rows a page may put forward, the fiche's printed rate, the asked campaign")
def t8(c):
    bad = fo8(c)
    return not bad, "; ".join(bad[:4]) or "crafted by hand + an independent reading" + (" on the real table" if c.real else "")


@check("FO9 served: bac_lines reads the fiche first; Mes vœux's and the search card's figures and the formation page carry it")
def t9(c):
    if not c.real:
        return True, "real warehouse absent: skipped"
    import duckdb
    from suptracker import carte as CA
    from suptracker import journey as J, voeux as V
    con = duckdb.connect(str(WAREHOUSE), read_only=True)
    latest = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
    lines, bad, n, n26 = CA._bac_lines(con), [], 0, 0
    for bac in ("bg", "bt", "bp"):
        want = own_route(con, bac, latest)
        for cod, e in lines.items():
            b = e["bacs"][bac]
            if (b.get("source") == "fiche") != (cod in want):
                bad.append(f"{cod} {bac}: source {b.get('source')}, usable fiche {cod in want}")
            elif cod in want and (b["taux"], b["n"]) != want[cod]:
                bad.append(f"{cod} {bac}: {b} for {want[cod]}")
            n += cod in want
        some = sorted(want)[:25] + sorted(set(lines) - set(want))[:15]
        types = dict.fromkeys(some)
        figs = V.figures(con, some, types, serie=bac, dkey="MATHS+SES" if bac == "bg" else None)
        # owner, 2026-12-22: the next campaign's figure first; its fiche rows re-read here, straight from the table
        nx = J.rates_next(con, some, latest, bac, "MATHS+SES" if bac == "bg" else None, None)
        raw26 = {k: (t, n) for k, t, n in con.execute("""SELECT cod_aff_form,
            coalesce(taux, 100.0 * propositions / candidats), candidats FROM core.fiche_profil   -- audit 11, PR 1: 0 or 1 proposal prints no rate
            WHERE annee = ? AND bac = ? AND (taux IS NOT NULL OR propositions IN (0, 1)) AND candidats >= 20""", [latest + 1, bac]).fetchall()}
        n26 += len(nx)
        for cod in some:
            f = figs[cod].get("fiche")
            if cod in nx:
                src = nx[cod]["source"]
                if (f is not None) != (src == "fiche") or (f and (f["taux"], f["candidats"], f["annee"]) != (*raw26.get(cod, (None, None)), latest + 1)):
                    bad.append(f"figures {cod} {bac}: next campaign {f} for {raw26.get(cod)}")
                if (figs[cod].get("rapport_bac") is not None) != (src == "rapport_bac"):
                    bad.append(f"figures {cod} {bac}: next campaign's report total beside its {src}")
                continue
            if (f is not None) != (cod in want) or (f and (f["taux"], f["candidats"], f["annee"]) != (*want[cod], latest)):
                bad.append(f"figures {cod} {bac}: {f}")
            rb, b = figs[cod].get("rapport_bac"), lines[cod]["bacs"][bac]
            if (rb is not None) != (b.get("source") == "rapport" and not b.get("masque") and b.get("taux") is not None):
                bad.append(f"figures {cod} {bac}: rapport_bac {rb} for {b}")
    api = apitext.API.read_text(encoding="utf-8")
    if '"fiche_profil": _fiche_profil_block(rec)' not in api or 'PO.route(con, [rec["cod_aff_form"]], b, rec["session"])' not in api:
        bad.append("/api/formation does not serve the fiche's rows of the page's own campaign")
    return not bad and n > 20000 and n26 > 10, f"{n26} figures of the next campaign; {n} usable rows are bac_lines' « fiche » rows; {len(bad)} differences {bad[:3]}"


def page_order(parts: dict, bg: bool) -> str:
    """The zone's order (audit 8 third pass, owner 2026-12-14, D1), re-derived: own line from 20 candidates (a bac techno row of
    its own, never « Autres »), the fiche, the report's route total from 20, then the official rate (bac général) or the
    route's estimate (bac techno / pro); a weaker line never leads any more."""
    line = parts.get("rapport")
    if line and (line.get("confirmes") or 0) >= 20 and (bg or line.get("source") == "voie"):
        return "ligne"
    if parts.get("fiche"):
        return "fiche"
    rb = parts.get("rapport_bac")
    if rb and (rb.get("n") or 0) >= 20:
        return "rapport_bac"
    return "officiel" if bg else "estimation"


ORDER_PROG = r"""
const cases = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const DBL_SEUIL = 20;
const isNum = (x) => typeof x === 'number' && Number.isFinite(x);
const esc = (x) => String(x), fmt = (x) => String(x), pct1 = (x) => x + ' %', rpLabel = (x) => x;
const estimTag = (t) => '<est>' + t + '</est>';
const zeroPublieTxt = () => 'zero';
__SRC__
const tagOf = (h) => (h === null ? 'none' : /fiche Parcoursup/.test(h) ? 'fiche' : /taux d'accès officiel de la formation, tous candidats/.test(h) ? 'officiel'
  : /<est>/.test(h) ? (/formations semblables/.test(h) ? 'semblable' : /ajusté à votre bac général/.test(h) ? 'route' : 'estimation')
  : /pas de ligne pour vos deux/.test(h) ? 'dash' : /rapport du jury/.test(h) ? 'rapport_bac' : /rapport public/.test(h) ? 'ligne' : 'other:' + h);
process.stdout.write(JSON.stringify(cases.map(([v, bg]) => {
  if (bg) { const p = dblParts({ taux_acces_ens: 61, ...v }); return [tagOf(p ? p.v + p.src : null), p ? p.v : null]; }
  const h = vxVoieFigure({ status: 'ok', taux_acces_ens: 33.3, ...v }, { serie: 'bt', voie: 'sti2d' });
  return [tagOf(h), h.split('<')[0]];
})));
"""


def order_cases() -> list:
    import itertools
    line = {"taux": 37.5, "en_position": 30, "confirmes": 80, "session": 2025, "source": "doublette", "libelle": "A & B"}
    weak = {**line, "taux": 21.1, "en_position": 4, "confirmes": 19}
    edge = {**line, "taux": 45.0, "en_position": 9, "confirmes": 20}
    out = []
    for rap, fi, rb, tb, sem, nat, bg in itertools.product((None, line, weak, edge), (None, {"taux": 57, "candidats": 61, "annee": 2025}),
                                                       (None, {"taux": 48.2, "n": 120}), (None, 2025), (None, {"taux": 44.4, "n_rapports": 5}),
                                                       (None, {"acces": 52.5, "candidats": 40, "taux": 50.0}), (True, False)):
        if rap and bg and not tb:
            continue                                         # a pair line comes from the formation's own bac général table
        if rap and not bg:
            rap = {**rap, "source": "voie"}                   # D1: a bac techno / pro reads its own row, never « Autres »
        out.append([{"rapport": rap, "fiche": fi, "rapport_bac": rb, "bg_table": tb if bg else None, "semblable": sem if bg else None,
                     "doublette": {"taux": 30} if bg else None, "route": nat if bg else None}, bg])
    return out


def js_order(js: str):
    import shutil

    exe = shutil.which("node")
    if not exe:
        return None
    grab = lambda pat: re.search(pat, js, re.M | re.S).group(0)  # noqa: E731
    src = "\n".join([grab(r"^const ESTIM_SANS = .*?$"), grab(r"^const zoneEstimee = .*?$"), grab(r"^const ligneForte = .*?$"), grab(r"^const FICHE_BAC = .*?$"), grab(r"^const ficheWho = .*?$"),
                     grab(r"^const ficheSrc = .*?$"), grab(r"^const ficheTxt = .*?$"), grab(r"^function dblParts\(v\) \{.*?^\}"),
                     grab(r"^function voieFigure\(r, prof\) \{.*?^\}"), grab(r"^function vxVoieFigure\(v, prof\) \{.*?^\}"),
                     grab(r"^function zoneRatePick\(serie, line, fiche, bac\) \{.*?^\}")])
    cases = order_cases()
    r = nodefile.run([exe, "-e", ORDER_PROG.replace("__SRC__", src)], input=json.dumps(cases), capture_output=True, text=True)
    if r.returncode:
        return r.stderr[-400:]
    return cases, json.loads(r.stdout)


def fo10(js: str) -> list[str]:
    got = js_order(js)
    if got is None:
        return []
    if isinstance(got, str):
        return [got]
    cases, res = got
    bad, seen = [], set()
    for (parts, bg), (tag, val) in zip(cases, res):
        want = page_order(parts, bg)
        seen.add((bg, want))
        if tag != want:
            bad.append(f"{'bg' if bg else 'bt'} {({k: bool(v) for k, v in parts.items()})}: {tag} for {want}")
        if want == "fiche" and val != "57 %":
            bad.append(f"the fiche's rate is not printed as published: {val}")
    need = {(True, k) for k in ("ligne", "fiche", "rapport_bac", "officiel")} | {(False, k) for k in ("ligne", "fiche", "rapport_bac", "estimation")}
    if need - seen:
        bad.append(f"uncovered {sorted(need - seen)}")
    for anchor in ('L && ligneForte(L) && L.recoupe !== false ? "ligne" : v.fiche && Number.isFinite(v.fiche.taux) ? "fiche"',
                   'if (line && ligneForte(line) && line.recoupe !== false && (serie === "bg" || line.source === "voie")) return "ligne";\n  if (fiche && Number.isFinite(fiche.taux)) return "fiche";',
                   'const pick = zoneRatePick(prof.serie, v.rapport, v.fiche, v.rapport_bac);\n  if (pick === "ligne") return voieFigure(v.rapport, prof);',
                   "const pick = zoneRatePick(ctx.serie, pv && { ...pv, recoupe: ch.voies.recoupe }, ch.fiche, bac);",
                   "fiche: (pr) => ficheSrc(pr, pr.serie),"):
        if js.count(anchor) != 1:
            bad.append(f"the order is not written as expected: {anchor[:50]!r} found {js.count(anchor)} times")
    if "lycéens" not in js[js.index("const ficheWho"):js.index("const ficheSrc")] or "phase principale" not in re.search(r"^const ficheSrc = .*?$", js, re.M).group(0):
        bad.append("the fiche figure does not say who it counts (lycéens, main phase)")
    return bad


JS_MUTANTS = [
    ("fiche before a strong line (bac général)", 'L && ligneForte(L) && L.recoupe !== false ? "ligne" : v.fiche && Number.isFinite(v.fiche.taux) ? "fiche"',
     'v.fiche && Number.isFinite(v.fiche.taux) ? "fiche" : L && ligneForte(L) && L.recoupe !== false ? "ligne"'),
    ("fiche never read (bac général)", 'v.fiche && Number.isFinite(v.fiche.taux) ? "fiche"', 'false ? "fiche"'),
    ("every line strong", "(x.confirmes || 0) >= DBL_SEUIL;", "(x.confirmes || 0) >= 0;"),
    ("threshold above 20", "(x.confirmes || 0) >= DBL_SEUIL;", "(x.confirmes || 0) > DBL_SEUIL;"),
    ("report total skipped (bac général)", ': B && isNum(B.taux) && (isNum(B.n) ? B.n : B.confirmes || 0) >= DBL_SEUIL ? "rapport_bac" : "taux";', ': "taux";'),
    ("fiche before a strong line (bac techno)", 'if (line && ligneForte(line) && line.recoupe !== false && (serie === "bg" || line.source === "voie")) return "ligne";\n  if (fiche && Number.isFinite(fiche.taux)) return "fiche";',
     'if (fiche && Number.isFinite(fiche.taux)) return "fiche";\n  if (line && ligneForte(line) && line.recoupe !== false && (serie === "bg" || line.source === "voie")) return "ligne";'),
    ("fiche never read (bac techno)", '  if (fiche && Number.isFinite(fiche.taux)) return "fiche";\n', ""),
    ("report total skipped (bac techno)", '  if (pick === "rapport_bac") return `${v.rapport_bac.taux === 0 ? "aucune proposition" : pct1(v.rapport_bac.taux)}<div', '  if (false) return `${v.rapport_bac.taux === 0 ? "aucune proposition" : pct1(v.rapport_bac.taux)}<div'),
    ("the fiche's rate rounded away", 'if (pick === "fiche") return { v: ficheTxt(v.fiche),', 'if (pick === "fiche") return { v: pct1(v.fiche.taux + 1),'),
    ("the official rate read as an estimate", "kind: \"officiel\", source: \"officiel\", src: '<div class=\"estim\">taux d\\'accès officiel de la formation, tous candidats",
     "kind: \"officiel\", source: \"officiel\", src: '<div class=\"estim\">taux d\\'accès de la formation"),
    ("who is counted not said", ", phase principale (${fmt(fp.candidats)} candidats)`;", " (${fmt(fp.candidats)} candidats)`;"),
]
PY_MUTANTS = [
    ("route: any row", "if serie in r and usable(r[serie])}", "if serie in r}"),
    ("route: a rate where the ministry publishes no proposal", "for c, r in rows.items() if c not in zero}", "for c, r in rows.items()}"),
    ("route: another bac's row", "rows = {c: r[serie] for c, r in", 'rows = {c: r["bg"] for c, r in'),
    ("route: the latest campaign whatever is asked", "in of_codes(con, list(cods), annee).items() if serie", "in of_codes(con, list(cods), None).items() if serie"),
]


@check("FO10 one order on every page: own line from 20 candidates, fiche, weaker line, report total, estimates; mutants caught")
def t10(c):
    js = (ROOT / "suptracker" / "static" / "app.js").read_text(encoding="utf-8")
    if js_order(js) is None:
        return True, "node not installed"
    bad = fo10(js)
    missed = []
    for name, old, new in JS_MUTANTS:
        if js.count(old) != 1:
            missed.append(f"{name}: anchor found {js.count(old)} times")
        elif not fo10(js.replace(old, new)):
            missed.append(name)
    src = (ROOT / "suptracker" / "profil_officiel.py").read_text(encoding="utf-8")
    for name, old, new in PY_MUTANTS:
        if src.count(old) != 1:
            missed.append(f"{name}: anchor found {src.count(old)} times")
            continue
        try:
            caught = bool(fo8(Ctx(False, module(src.replace(old, new)))))
        except Exception:  # noqa: BLE001
            caught = True
        if not caught:
            missed.append(name)
    return not bad and not missed, f"{len(order_cases())} combinations; {len(JS_MUTANTS) + len(PY_MUTANTS)} mutants, missed {missed}; {bad[:3]}"



# ------------------------------------------------------------------ FO7 docs
@check("FO7 docs: README, CLAUDE.md, test file, CI duration")
def t7(c):
    import json
    bad = []
    if "profil_officiel.py" not in (ROOT / "README.md").read_text(encoding="utf-8"):
        bad.append("README")
    if "redteam_profil_officiel.py" not in memoire.texte():
        bad.append("CLAUDE.md")
    if not (ROOT / "tests" / "test_profil_officiel.py").exists():
        bad.append("test file")
    if "tests/test_profil_officiel.py" not in json.loads((ROOT / "tests" / "durations.json").read_text(encoding="utf-8")):
        bad.append("durations.json")
    return not bad, "; ".join(bad) or "README, CLAUDE.md, test, duration"


def run(real: bool = False, checks: set | None = None) -> list[dict]:
    c = Ctx(real)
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
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--checks", default="")
    a = ap.parse_args(argv)
    res = run(a.real, set(a.checks.split(",")) - {""} or None)
    for r in res:
        print(("PASS " if r["ok"] else "FAIL ") + r["check"] + f" ({r['s']} s)\n       " + str(r["detail"])[:1500])
    print(f"\n{sum(r['ok'] for r in res)}/{len(res)} checks passed")
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    sys.exit(main())
