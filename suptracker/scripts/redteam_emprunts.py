"""Red team of pre-registration v4 in SHADOW (owner, 2026-12-07): suptracker/robustesse_emprunts.py and its section of the method
page. Schools read their own InserSup row, a BTS borrows from its same-title peers, the rest is read through its outlet jobs; nothing
a student reads changes.

    python scripts/redteam_emprunts.py [--real]

  EM1 shadow and wiring: the build runs the module right after rule 3.8 with the outlets; only the method page and the build import
      it; no page script names r4_ / emprunts; the method page prints the section
  EM2 constants = the deposited v4 text (3 peers, 90th centile, 85 %, 5 points, 5 groups, 200 per method, 100 per level and for the
      bac+5 base and the confirmatory test, dropout 0-50 %, 2023-2025, seed 2027); v4 is published with its own digest
  EM3 « Entre X et Y » always: own re-writing of the two most probable classes (ties to the higher), the neighbour of a point mass
      toward « Dans la moyenne », « Plus exposée » for « Dans la moyenne »; the naive label
  EM4 Dares guard: on a crafted workbook with headcounts and both periods, only 2023-2025 CDI shares (x 100) and medians come back,
      never a headcount; a missing column raises; real files read with values in range
  EM5 job values on a crafted warehouse: every FAP-2021 family of every ROME code at equal weight, a code without a figure through
      its parent (5 then 3 characters), a name-linked job keeps all its codes; the ω-weighted formation value
  EM6 passage by ranks: own mid-rank fraction (ties at their mean position, linear between values, clipped) and own percentile =
      the module, increasing in J, on random data with ties
  EM7 peers: own brute force of académie >= 3, else region >= 3, else France >= 3, never the BTS itself
  EM8 schools: the type table of v4 2.2; two types published = no figure; an engineering school's « Bac + 3 » never reads the
      engineer's row; continuation = poursuivants / (sortants + poursuivants); E = salaried x stable; no type for « Bac + 4 »
      of an engineering school
  EM9 criteria written out by hand: a school's C1 and C2 (P(k) x E(k) weights), a job-read formation's draws inside their range;
      a borrowed BTS drawn within ± L of its peers' medians
  EM10 folds by title: every formation of a title in the same group, groups balanced by titles, seeded and repeatable
  EM11 real data, tests re-derived: the BTS control and the job test recomputed from their per-formation detail (shares, naive
      label, verdicts at 85 % and +5 points, ≥ 200 per method), peers and medians re-read from the stored own values, widths
  EM12 method page: every route, reason and gap has its sentence and is printed; figures as stored; « entre » said; no chance or
      probability of admission; sentences <= 30 words; nothing printed without stored figures
  EM13 real data, coherence: routes add up, reasons add up, every borrowed or job-read class is shown « Entre » its two most
      probable classes, a route used only when its test passed, schools' types as the table
  EM14 mutation test: every seeded bug is caught
"""
from __future__ import annotations

import argparse
import hashlib
import html
import io
import json
import random
import re
import sys
import types
import zipfile
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

SRC = {"em": ROOT / "suptracker" / "robustesse_emprunts.py", "mr": ROOT / "suptracker" / "methode_robustesse.py",
       "build": ROOT / "suptracker" / "build.py"}
V4 = ROOT / "docs" / "robustesse" / "preenregistrement-v4.md"
CHECKS = []
CLASSES = ("tres_exposee", "plus_exposee", "moyenne", "robuste", "tres_robuste")


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


def load(path: Path, name: str, src: str):
    m = types.ModuleType(name)
    m.__file__, m.__package__ = str(path), "suptracker"
    sys.modules[name] = m
    exec(compile(src, str(path), "exec"), m.__dict__)
    return m


class Ctx:
    def __init__(self, real: bool = False, src: dict | None = None):
        self.real = real
        self.src = {k: p.read_text() for k, p in SRC.items()}
        self.src.update(src or {})
        self.E = load(SRC["em"], "suptracker.robustesse_emprunts_rt", self.src["em"])
        self.MR = load(SRC["mr"], "suptracker.methode_robustesse_em", self.src["mr"])
        self.MR.R4 = self.E
        self.MR.R4_ECARTS = dict(self.E.ECARTS)
        from suptracker import robustesse_regle38 as R
        self.R = R


# ------------------------------------------------------------------------------------------------------------ own oracles
def own_entre(dist):
    order = sorted(range(5), key=lambda i: (dist[i], i), reverse=True)
    a, b = order[0], order[1]
    if dist[b] == 0:
        b = {0: 1, 1: 2, 2: 1, 3: 2, 4: 3}[a]
    return [CLASSES[min(a, b)], CLASSES[max(a, b)]]


def own_pct(xs, p):
    s = sorted(xs)
    pos = (len(s) - 1) * p / 100
    i = int(pos)
    j = min(i + 1, len(s) - 1)
    return s[i] + (s[j] - s[i]) * (pos - i)


def own_rank_map(js, cs, x):
    s = sorted(js)
    n = len(s)
    vals = sorted(set(s))
    mid = {v: (sum(i for i, y in enumerate(s) if y == v) / s.count(v)) / (n - 1) for v in vals}
    if x <= vals[0]:
        u = mid[vals[0]]
    elif x >= vals[-1]:
        u = mid[vals[-1]]
    else:
        lo = max(v for v in vals if v <= x)
        hi = min(v for v in vals if v > x)
        u = mid[lo] + (mid[hi] - mid[lo]) * (x - lo) / (hi - lo)
    return own_pct(cs, 100 * u)


def own_peers(cod, meta, pool):
    t, aca, reg = meta[cod]
    same = [c for c in pool if c != cod and meta[c][0] == t]
    for lvl, ok in (("academie", lambda c: aca and meta[c][1] == aca), ("region", lambda c: reg and meta[c][2] == reg),
                    ("national", lambda c: True)):
        ps = [c for c in same if ok(c)]
        if len(ps) >= 3:
            return lvl, sorted(ps)
    return None, []


def xlsx(rows: list[list]) -> bytes:
    """A minimal xlsx (inline strings) with the given rows."""
    def cell(ref, v):
        if isinstance(v, (int, float)):
            return f'<c r="{ref}"><v>{v}</v></c>'
        return f'<c r="{ref}" t="inlineStr"><is><t>{html.escape(str(v))}</t></is></c>'
    body = "".join(f'<row r="{i + 1}">' + "".join(cell(f"{chr(65 + j)}{i + 1}", v) for j, v in enumerate(r)) + "</row>"
                   for i, r in enumerate(rows))
    sheet = ('<?xml version="1.0" encoding="UTF-8"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
             f"<sheetData>{body}</sheetData></worksheet>")
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("xl/worksheets/sheet1.xml", sheet)
    return b.getvalue()


# ---------------------------------------------------------------------------------------------------------------- checks
@check("EM1 shadow and wiring: after rule 3.8 with the outlets, read by the method page only")
def em1(c: Ctx):
    b = c.src["build"]
    i38 = b.find("robustesse_regle38.build(con, rapports.textes_path(db_path), outlets,")
    i4 = b.find("robustesse_emprunts.build(con, rapports.textes_path(db_path), outlets,")
    if i38 < 0 or i4 < i38 or b[i38:i4].count("\n") > 3:
        return False, f"build order: rule 3.8 at {i38}, v4 at {i4} (right after it, with the outlets)"
    bad = []
    for p in (ROOT / "suptracker").rglob("*.py"):
        if p.name in ("robustesse_emprunts.py", "methode_robustesse.py", "build.py"):
            continue
        t = p.read_text()
        if "robustesse_emprunts" in t or "r4_ombre" in t or "r4_detail" in t:
            bad.append(p.name)
    for p in (ROOT / "suptracker" / "static").glob("*.js"):
        if re.search(r"emprunts|r4_ombre|r4_detail", p.read_text()):
            bad.append(p.name)
    if bad:
        return False, f"read outside the method page: {bad}"
    if "R4.ombre()" not in c.src["mr"] or "{emprunts_html()}" not in c.src["mr"]:
        return False, "the method page does not print the v4 section"
    return True, "right after rule 3.8; read only by the method page"


@check("EM2 constants = the deposited v4 text; v4 published with its digest")
def em2(c: Ctx):
    E, t = c.E, V4.read_text()
    bad = []
    want = {"K_PAIRS": (3, "au moins 3 pairs dans l'académie"), "P_LARGEUR": (90, "90ᵉ centile des écarts absolus"),
            "CONTENANCE": (0.85, "doit atteindre **85 %**"), "GAIN": (0.05, "au moins **5 points**"),
            "FOLDS": (5, "5 groupes, graine 2027"), "MIN_METHODE": (200, "au moins **200** formations classées"),
            "MIN_NIVEAU": (100, "Moins de 100 formations d'apprentissage pour un niveau"),
            "MIN_BASE_BAC5": (100, "Moins de 100 formations de base"), "MIN_CONFIRMATOIRE": (100, "Moins de 100 BTS concernés"),
            "SEED": (2027, "graine 2027"), "N_DRAWS": (10_000, "10 000 tirages"), "PERIODE": ("2023-2025", "période 2023-2025")}
    for k, (v, phrase) in want.items():
        if getattr(E, k) != v:
            bad.append(f"{k} = {getattr(E, k)}, the text says {v}")
        if phrase not in t:
            bad.append(f"the text no longer says « {phrase} »")
    if E.PROFILS_BAC5 is not None and c.R.digest(E.PROFILS_BAC5) != E.PROFILS_BAC5_EMPREINTE:
        bad.append("the frozen bac+5 profiles do not match their digest")
    if tuple(E.ABANDON_ECOLE) != (0.0, 0.5) or "uniformément entre 0 et 50 %" not in t:
        bad.append(f"school dropout {E.ABANDON_ECOLE}, the text says 0 to 50 %")
    if "Toujours « Entre X et Y »" not in t or "jamais une classe seule" not in t:
        bad.append("the text no longer fixes « Entre X et Y » always")
    from suptracker import methode_robustesse as MR
    row = [r for r in MR.PREENREGISTREMENT if r[2].endswith("preenregistrement-v4.md")]
    if not row or row[0][3] != hashlib.sha256(V4.read_bytes()).hexdigest():
        bad.append("v4 is not published with the digest of the deposited file")
    for (kind, n), ts in E.ECOLE_TYPES.items():
        for ty in ts:
            raw = "Formation ingénieur" if ty == "Diplôme d'ingénieurs" else ty
            if f"« {raw} »" not in t:
                bad.append(f"type {ty} of ({kind}, {n}) is not in the text's table")
    return not bad, "; ".join(bad[:4]) or f"{len(want) + 2} constants as deposited"


@check("EM3 « Entre X et Y » always (own re-writing), neighbour of a point mass, naive label")
def em3(c: Ctx):
    E = c.E
    rng = random.Random(3)
    bad = []
    cases = [[0, 0, 0, 0, 0] for _ in range(5)]
    for i in range(5):
        cases[i][i] = 1.0
    cases += [[0.2, 0.2, 0.2, 0.2, 0.2], [0.5, 0.5, 0, 0, 0], [0, 0.3, 0.3, 0.4, 0], [0.9, 0, 0, 0, 0.1]]
    for _ in range(3000):
        w = [rng.choice([0, 0, rng.random(), round(rng.random(), 1)]) for _ in range(5)]
        s = sum(w) or 1
        cases.append([x / s for x in w] if sum(w) else [0, 0, 1, 0, 0])
    for d in cases:
        if E.entre2(d) != own_entre(d):
            bad.append(f"{d}: {E.entre2(d)} vs {own_entre(d)}")
    if E.entre2([0, 0, 1, 0, 0]) != ["plus_exposee", "moyenne"]:
        bad.append("« Dans la moyenne » alone is not paired with « Plus exposée »")
    if E.naive([1, 1, 2, 5, 5, 5]) != ["tres_exposee", "tres_robuste"] or E.naive([3, 3, 4, 4]) != ["moyenne", "robuste"]:
        bad.append(f"naive label: {E.naive([1, 1, 2, 5, 5, 5])}, {E.naive([3, 3, 4, 4])}")
    return not bad, "; ".join(bad[:3]) or f"{len(cases)} distributions"


@check("EM4 Dares guard: only 2023-2025 CDI shares and medians, never a headcount")
def em4(c: Ctx):
    E = c.E
    import tempfile
    bad = []
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "c.xlsx"
        p.write_bytes(xlsx([["Code FAP", "Libellé", "Statut", "Période", "Pourcentage", "Effectif"],
                            ["A0X40", "x", "CDI", "2023-2025", 0.61, 98765],
                            ["A0X40", "x", "CDD", "2023-2025", 0.2, 11111],
                            ["A0X40", "x", "CDI", "2003-2005", 0.7, 22222],
                            ["B1Z", "y", "CDI", "2023-2025", 0.5, 33333],
                            ["B1Z", "y", "CDI", "2003-2005", 0.9, 44444]]))
        got = E.read_dares(p, "contrats")
        if set(got) != {"A0X40", "B1Z"} or abs(got["A0X40"] - 61) > 1e-9 or abs(got["B1Z"] - 50) > 1e-9:
            bad.append(f"contracts read {got}")
        if any(v in (98765, 11111, 22222, 33333, 44444) or v > 100 for v in got.values()):
            bad.append("a headcount came back")
        s = Path(d) / "s.xlsx"
        s.write_bytes(xlsx([["Code FAP", "Libellé", "Année", "Salaire médian"], ["A0X40", "x", "2023-2025", 1800],
                            ["A0X40", "x", "2003-2005", 1200]]))
        if E.read_dares(s, "salaire") != {"A0X40": 1800.0}:
            bad.append(f"salary read {E.read_dares(s, 'salaire')}")
        m = Path(d) / "m.xlsx"
        m.write_bytes(xlsx([["Code FAP", "Statut", "Période"], ["A0X40", "CDI", "2023-2025"]]))
        try:
            E.read_dares(m, "contrats")
            bad.append("a workbook without « Pourcentage » was read")
        except ValueError:
            pass
    if "Effectif" in "".join(E.ALLOWED["contrats"] + E.ALLOWED["salaire"]):
        bad.append("the headcount column is allowed")
    files = E.dares_files(ROOT / "data" / "sources")
    if c.real and len(files) == 2:
        cdi, sal = E.read_dares(files["contrats"], "contrats"), E.read_dares(files["salaire"], "salaire")
        if len(cdi) < 100 or not all(0 <= v <= 100 for v in cdi.values()):
            bad.append(f"real CDI shares: {len(cdi)}")
        if len(sal) < 100 or not all(800 < v < 10000 for v in sal.values()):
            bad.append(f"real medians: {len(sal)}")
    return not bad, "; ".join(bad[:3]) or "guard holds"


def crafted_jobs_wh():
    con = duckdb.connect()
    con.execute("CREATE SCHEMA core")
    con.execute("CREATE TABLE core.nomen_rome_fap2021 (rome VARCHAR, qualif INTEGER, fap341 VARCHAR)")
    con.execute("""INSERT INTO core.nomen_rome_fap2021 VALUES ('A1', 1, 'A0X40'), ('A1', 2, 'A0X41a'), ('B1', 1, 'B2X10'),
                   ('C1', 1, 'C9Z99'), ('D1', 1, 'D1X10'), ('E1', 1, 'E1X10')""")
    con.execute("CREATE TABLE core.onisep_metier_rome (met_id VARCHAR, rome VARCHAR)")
    con.execute("INSERT INTO core.onisep_metier_rome VALUES ('M1', 'A1'), ('M1', 'B1'), ('M2', 'C1'), ('M4', 'E1')")
    con.execute("CREATE TABLE core.nomen_metier_rome_titre (met_id VARCHAR, rome VARCHAR)")
    con.execute("INSERT INTO core.nomen_metier_rome_titre VALUES ('M3', 'D1'), ('M3', 'B1'), ('M1', 'D1')")
    return con


@check("EM5 job values: families at equal weight, parent codes, name-linked jobs keep all their codes")
def em5(c: Ctx):
    E = c.E
    con = crafted_jobs_wh()
    cdi = {"A0X40": 60.0, "A0X41": 30.0, "B2X": 80.0, "D1X10": 30.0}       # A0X41a through A0X41, B2X10 through B2X
    sal = {"A0X40": 2000.0, "D1X10": 1500.0}
    got = E.job_values(con, Path("/nonexistent.zip"), cdi, sal)
    bad = []
    exp = {"M1": (60 + 30 + 80) / 3, "M3": (30 + 80) / 2}
    for j, v in exp.items():
        if j not in got or abs(got[j]["j1"] - v) > 1e-9:
            bad.append(f"{j}: {got.get(j)} vs {v}")
    if "M2" in got or "M4" in got:
        bad.append("a job without any CDI share has a value")
    if got.get("M1", {}).get("j2") != 2000.0 or got.get("M3", {}).get("j2") != 1500.0:
        bad.append(f"salaries {got.get('M1')}, {got.get('M3')}")
    if got.get("M1", {}).get("faps") != 3:
        bad.append("an Onisep-linked job took a name-linked code too")
    f = E.formation_j({"M1": 0.75, "M3": 0.25, "M9": 5}, got, "j1")
    if f is None or abs(f - (0.75 * exp["M1"] + 0.25 * exp["M3"])) > 1e-9:
        bad.append(f"formation value {f}")
    return not bad, "; ".join(bad[:3]) or "4 crafted jobs"


@check("EM6 passage by ranks: own mid-ranks and percentile = the module, increasing")
def em6(c: Ctx):
    E = c.E
    rng = random.Random(6)
    bad = []
    for t in range(60):
        n = rng.randint(2, 60)
        js = [round(rng.uniform(0, 100), rng.choice([0, 1, 3])) for _ in range(n)]
        cs = [rng.uniform(20, 70) for _ in range(n)]
        m = E.RankMap(js, cs)
        xs = sorted([rng.uniform(-10, 110) for _ in range(30)] + js)
        prev = -1e9
        for x in xs:
            a, b = m(x), own_rank_map(js, cs, x)
            if abs(a - b) > 1e-9:
                bad.append(f"case {t}, J={x}: {a} vs {b}")
                break
            if a < prev - 1e-9:
                bad.append(f"case {t}: not increasing at {x}")
                break
            prev = a
    return not bad, "; ".join(bad[:3]) or "60 random sets with ties"


@check("EM7 peers: académie, then region, then France, at least 3, never itself")
def em7(c: Ctx):
    E = c.E
    rng = random.Random(7)
    bad = []
    for _ in range(40):
        meta = {f"F{i}": (rng.choice("TU"), rng.choice(["a1", "a2", "a3", None]), rng.choice(["r1", "r2"]))
                for i in range(rng.randint(3, 40))}
        pool = {k: 1 for k in meta if rng.random() < 0.7}
        for cod in meta:
            if E.peers_of(cod, meta, pool) != own_peers(cod, meta, pool):
                bad.append(f"{cod}: {E.peers_of(cod, meta, pool)} vs {own_peers(cod, meta, pool)}")
    return not bad, "; ".join(bad[:3]) or "40 random groups"


class FakeData:
    def __init__(self, rows, promos=None):
        self.ins, self.promos = rows, promos

    def nondip(self, bg, bt, bp):
        from suptracker import robustesse_regle38 as R
        return R.Comp(40.0, False, "cereq_non_diplome"), 1400.0


def ins_row(pid, ty, sal_fr=80.0, stable=90.0, s=40, p=10, promo="2021", q=(2200.0, 2600.0, 3000.0)):
    r = {"id_paysage": pid, "type_diplome": ty, "diplome": "all", "promo": promo, "pooled": False}
    for h in (6, 12, 18, 24, 30):
        r.update({f"tx_sortants_en_emploi_sal_fr_{h}": sal_fr, f"tx_sortants_en_emploi_stable_{h}": stable,
                  f"nb_sortants_{h}": s, f"nb_poursuivants_{h}": p,
                  f"salaire_q1_{h}": q[0], f"salaire_q2_{h}": q[1], f"salaire_q3_{h}": q[2]})
    return r


@check("EM8 schools: the type table, two types = none, a bachelor never reads the engineer's row")
def em8(c: Ctx):
    E, R = c.E, c.R
    thr = {"bac+3": 1800.0, "bac+5": 2400.0}
    f_ing, f_com = ("Ecole d'Ingénieur", "Privé", 10, 5, 0), ("Ecole de Commerce", "Privé", 10, 5, 0)
    bad = []
    d = FakeData([ins_row("P1", "Diplôme d'ingénieurs"), ins_row("P2", "Diplôme d'ingénieurs"),
                  ins_row("P2", "Diplôme visé niveau bac + 3", s=30, p=30), ins_row("P3", "Diplôme visé niveau bac + 5 grade master"),
                  ins_row("P3", "Diplôme visé niveau bac + 5"), ins_row("P4", "Diplôme visé niveau bac + 4")])
    s = E.ecole(d, f_ing, "Formation d'ingénieur Bac + 5", "P1", thr, 70.0)
    if s.get("type") != "ecole" or s["insersup_type"] != "Diplôme d'ingénieurs" or s["niveau"] != "bac+5":
        bad.append(f"engineer Bac + 5: {s}")
    else:
        if abs(s["pp"].v - 100 * 10 / 50) > 1e-9 or abs(s["es"].v - 80 * 90 / 100) > 1e-9 or not s["pp"].own or not s["es"].own:
            bad.append(f"continuation {s['pp'].v}, E {s['es'].v}")
        if s["ab"].lo != 0 or s["ab"].hi != 50 or s["ep"].own:
            bad.append("dropout or E(poursuite) misread")
    s = E.ecole(d, f_ing, "Formation Bac + 3", "P1", thr, 70.0)
    if s.get("raison") != "insersup_absent":
        bad.append(f"a bachelor read the engineer's row: {s.get('raison') or s.get('insersup_type')}")
    s = E.ecole(d, f_ing, "Formation Bac + 3", "P2", thr, 70.0)
    if s.get("insersup_type") != "Diplôme visé niveau bac + 3" or s.get("niveau") != "bac+3":
        bad.append(f"engineering bachelor: {s}")
    if E.ecole(d, f_com, "Formation des écoles de commerce et de management Bac + 5", "P3", thr, 70.0).get("raison") != \
            "plusieurs_lignes":
        bad.append("two types published gave a figure")
    s = E.ecole(d, f_com, "Formation des écoles de commerce et de management Bac + 4", "P4", thr, 70.0)
    if s.get("niveau") != "bac+3" or s.get("insersup_type") != "Diplôme visé niveau bac + 4":
        bad.append(f"business Bac + 4: {s.get('niveau')}")
    if E.ecole(d, f_ing, "Formation Bac + 4", "P1", thr, 70.0).get("raison") != "niveau_non_prevu":
        bad.append("an engineering Bac + 4 got a type")
    if E.ecole(d, f_ing, "Formation d'ingénieur Bac + 5", None, thr, 70.0).get("raison") != "non_rattachee":
        bad.append("a school without id got a figure")
    if E.bac_n("Formation d'ingénieur Bac+5") != 5 or E.bac_n("BAC + 3") != 3 or E.bac_n("Licence") is not None:
        bad.append("« Bac + N » misread")
    return not bad, "; ".join(bad[:3]) or "type table, two types, bachelor, Bac + 4"


@check("EM9 criteria by hand: a school's C1 and C2, job-read and borrowed draws inside their ranges")
def em9(c: Ctx):
    import numpy as np
    E, R = c.E, c.R
    rng = random.Random(9)
    bad = []
    for _ in range(200):
        v = {k: rng.uniform(5, 95) for k in ("ab", "pp", "es", "ep", "nd", "se", "snd")}
        s = {"type": "ecole", **{k: R.Comp(x, True, k) for k, x in v.items()}}
        c1, c2 = E.criteria(np, s, None, 0)
        ab, pp = v["ab"] / 100, v["pp"] / 100
        own1 = ab * v["nd"] + (1 - ab) * (pp * v["ep"] + (1 - pp) * v["es"])
        w1, w2 = (1 - ab) * (1 - pp) * v["es"], ab * v["nd"]
        own2 = (w1 * v["se"] + w2 * v["snd"]) / (w1 + w2)
        if abs(c1[0] - own1) > 1e-9 or abs(c2[0] - own2) > 1e-9:
            bad.append(f"school: {c1[0]}, {c2[0]} vs {own1}, {own2}")
            break
    sp = E.metiers_spec(97.0, 3.0, {"c1": 10.0, "c2": 5.0}, 0.1, "bac+3")
    g = np.random.default_rng(1)
    a, b = E.criteria(np, sp, g, 4000)
    if a.min() < 87 or a.max() > 100 or b.min() < 0 or b.max() > 8 or a.max() < 99 or b.min() > 0.2:
        bad.append(f"job-read draws [{a.min():.1f}, {a.max():.1f}] and [{b.min():.1f}, {b.max():.1f}]")
    if E.weights_of(E.metiers_spec(50, None, {"c1": 1}, 0.1, "bac+2")) != R.W_SANS_C2:
        bad.append("a job-read BTS keeps criterion 2")
    tpl = {"type": "bts", "ep": R.Comp(50, False, "x"), "nd": R.Comp(40, False, "x"), "ab": R.Comp(25, False, "x", 0, 50)}
    bs = E.borrowed(tpl, 4.0, 60.0, (10.0, 5.0), "emprunt_pairs")
    if (bs["pp"].lo, bs["pp"].hi, bs["es"].lo, bs["es"].hi) != (0.0, 14.0, 55.0, 65.0) or bs["pp"].own or bs["es"].own:
        bad.append(f"borrowed ranges {bs['pp'].as_dict()}, {bs['es'].as_dict()}")
    if E.bts_spec(tpl, 0.1, [(4.0, 60.0)] * 3, None, "academie", "inserjeunes_masque") != {"raison": "bts_emprunt_non_valide"}:
        bad.append("a BTS is borrowed with no control width (Codex PR #183)")
    if E.bts_spec(None, 0.1, [(4.0, 60.0)] * 3, (1.0, 1.0), "academie", "x") != {"raison": "bts_incomplet"}:
        bad.append("a BTS without its template is borrowed")
    b2 = E.bts_spec(tpl, 0.1, [(2.0, 50.0), (4.0, 60.0), (9.0, 70.0)], (1.0, 1.0), "region", "x")
    if (b2.get("pp").v, b2.get("es").v, b2.get("pairs"), b2.get("pairs_niveau")) != (4.0, 60.0, 3, "region"):
        bad.append(f"borrowed spec {b2}")
    return not bad, "; ".join(bad[:3]) or "200 schools, ranges, borrowing guards"


@check("EM10 folds by title: one group per title, balanced, seeded")
def em10(c: Ctx):
    E = c.E
    rng = random.Random(10)
    titles = {f"F{i}": f"T{rng.randint(0, 120)}" for i in range(2000)}
    f1, f2 = E.title_folds(titles), E.title_folds(dict(reversed(list(titles.items()))))
    bad = []
    if f1 != f2:
        bad.append("the groups depend on the order of the formations")
    sizes = [sum(1 for v in f1.values() if v == k) for k in range(E.FOLDS)]
    if max(sizes) - min(sizes) > 1 or set(f1) != set(titles.values()):
        bad.append(f"groups by titles {sizes}")
    if E.title_folds(titles, seed=1) == f1:
        bad.append("the seed changes nothing")
    return not bad, "; ".join(bad[:3]) or f"{len(set(titles.values()))} titles in {sizes}"


def stored(c: Ctx):
    return c.E.ombre(), c.E.detail()


@check("EM11 real data: the BTS control and the job test re-derived from their detail")
def em11(c: Ctx):
    if not c.real:
        return True, "skipped (--real)"
    E, R = c.E, c.R
    st, det = stored(c)
    if not st:
        return False, "no r4_ombre beside the warehouse (run the data workflow on the branch)"
    if st.get("absent"):
        return False, f"inputs absent: {st['absent']}"
    bad = []
    bt = det["bts_test_detail"]
    b = st["controle_bts"]
    own = {k: v for k, v in R.stored_detail()["formations_detail"].items() if v["type"] == "bts"}
    import os
    from suptracker import config
    con = duckdb.connect(os.environ.get("SUPTRACKER_DB", str(config.DB_PATH)), read_only=True)
    sess = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
    meta = {cod: (t, a, r) for cod, t, a, r in con.execute(
        """SELECT cod_aff_form, any_value(fil_lib_voe_acc), any_value(acad_mies), any_value(region_etab_aff)
           FROM core.formation_year WHERE session = ? GROUP BY 1""", [sess]).fetchall()}
    con.close()
    vals = {k: (v["composantes"]["pp"]["v"], v["composantes"]["es"]["v"]) for k, v in own.items()}
    rd = random.Random(11)
    for cod in rd.sample(sorted(bt), min(150, len(bt))):
        lvl, ps = own_peers(cod, meta, vals)
        row = bt[cod]
        mp = own_pct([vals[p][0] for p in ps], 50) if ps else None
        me = own_pct([vals[p][1] for p in ps], 50) if ps else None
        if lvl != row[0] or len(ps) != row[1] or abs(mp - row[2]) > 1e-3 or abs(me - row[3]) > 1e-3:
            bad.append(f"BTS {cod}: {row[:4]} vs {lvl}, {len(ps)}, {mp}, {me}")
            break
    errs = [abs(v[2] - vals[k][0]) for k, v in bt.items()], [abs(v[3] - vals[k][1]) for k, v in bt.items()]
    if bt and (abs(own_pct(errs[0], 90) - b["largeur_poursuite"]) > 1e-3 or abs(own_pct(errs[1], 90) - b["largeur_emploi"]) > 1e-3):
        bad.append("BTS widths are not the 90th centile of the leave-one-out errors")
    hits = [v[4] for v in bt.values() if v[4] is not None]
    base = [v[5] for v in bt.values() if v[5] is not None]
    if hits:
        cont, contn = sum(hits) / len(hits), sum(base) / len(base)
        if abs(cont - b["contenance"]) > 1e-3 or abs(contn - b["contenance_naive"]) > 1e-3:
            bad.append(f"BTS control shares {b['contenance']}, {b['contenance_naive']} vs {cont}, {contn}")
        if b["passe"] != (cont >= 0.85 and cont >= contn + 0.05):
            bad.append("BTS verdict does not follow 85 % and +5 points")
        nv = own_entre([sum(1 for v in own.values() if CLASSES.index(v["nominale"]) == i) for i in range(5)])
        if nv != b["naive"]:
            bad.append(f"naive BTS label {b['naive']} vs {nv}")
    td = det.get("metiers_test_detail") or {}
    for lvl, t in st["test_metiers"].items():
        rows = {k: v for k, v in td.items() if v[0] == lvl}
        if not t.get("formations"):
            continue
        h = [v[4] for v in rows.values()]
        n = [v[5] for v in rows.values()]
        if len(h) != t["formations"] or abs(sum(h) / len(h) - t["contenance"]) > 1e-3 or abs(sum(n) / len(n) - t["contenance_naive"]) > 1e-3:
            bad.append(f"job test {lvl}: shares differ from the detail")
        a, z = sum(h) / len(h), sum(n) / len(n)
        if t["passe"] != (a >= 0.85 and a >= z + 0.05):
            bad.append(f"job test {lvl}: verdict")
        for m, v in t["methodes"].items():
            hm = [r[4] for r in rows.values() if r[6] == m]
            nm = [r[5] for r in rows.values() if r[6] == m]
            ok = len(hm) >= 200 and sum(hm) / len(hm) >= 0.85 and sum(hm) / len(hm) >= sum(nm) / len(nm) + 0.05
            if v["formations"] != len(hm) or v["lue"] != ok:
                bad.append(f"job test {lvl} / {m}: {v} vs {len(hm)}, {ok}")
        titles = {}
        for k, v in rows.items():
            titles.setdefault(meta.get(k, ("",))[0], set()).add(v[1])
        if any(len(s) > 1 for s in titles.values()):
            bad.append(f"job test {lvl}: a title in two groups")
    return not bad, "; ".join(bad[:4]) or f"{len(bt)} BTS, {len(td)} job-read formations re-derived"


@check("EM12 method page: routes, reasons and gaps said, figures as stored, plain words")
def em12(c: Ctx):
    keep = c.E.ombre
    try:
        return _em12(c)
    finally:
        c.E.ombre = keep


def _em12(c: Ctx):
    MR, E = c.MR, c.E
    bad = []
    fake = {"version": E.VERSION, "formations": 1000, "avec_classe": 700,
            "par_voie": {"propre": 400, "ecole": 100, "emprunt_bts": 120, "metiers": 80},
            "raisons": {"bts_sans_pairs": 120, "niveau_sortie_inconnu": 100, "ecole_plusieurs_lignes": 80},
            "controle_bts": {"testes": 900, "contenance": 0.8731, "contenance_naive": 0.6012, "passe": True,
                             "largeur_poursuite": 17.53, "largeur_emploi": 13.21, "naive": ["moyenne", "robuste"]},
            "test_metiers": {"bac+2": {"formations": 800, "contenance": 0.7123, "contenance_naive": 0.6544, "passe": False,
                                       "methodes": {"direct": {"formations": 800, "contenance": 0.7123,
                                                               "contenance_naive": 0.6544, "lue": False}}}},
            "profils_bac5": {"c1": [1, 2, 3, 4], "c3": [0.1, 0.1, 0.1, 0.1]}, "profils_bac5_empreinte": "ab" * 32, "profils_bac5_geles": True, "base_bac5": 321,
            "ecarts": [k for k, _ in E.ECARTS], "confirmatoire": "en_attente"}
    MR.R4.ombre = lambda con=None: fake
    page = MR.emprunts_html()
    txt = re.sub(r"<[^>]+>", " ", html.unescape(page))
    txt = re.sub(r"\s+", " ", txt)
    for k in list(fake["par_voie"]) + list(fake["raisons"]):
        s = (MR.R4_VOIES.get(k) or MR.R4_RAISONS.get(k))
        if not s or s not in txt:
            bad.append(f"no sentence printed for {k}")
    for k, s in E.ECARTS:
        if s not in txt:
            bad.append(f"gap {k} not printed")
    for fig in ("87 %", "60 %", "71 %", "65 %", "17,5", "13,2", "1 000", "700", "300", "321", "ab" * 32):
        if fig not in txt:
            bad.append(f"figure {fig} not printed")
    if "ce critère ne sépare pas les écoles bac + 5" not in txt:
        bad.append("a criterion 3 with four equal bac+5 thresholds is not said")
    if "« entre » deux niveaux, jamais seul" not in txt:
        bad.append("« Entre » always is not said")
    if "Le test n'est pas réussi" not in txt and "pas réussi" not in txt:
        bad.append("a failed test is not said")
    low = txt.lower()
    for w in ("chance", "probabilité d'admission", "doublette"):
        if w in low:
            bad.append(f"« {w} » printed")
    prose = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.unescape(re.sub(r"</li>", ". ", re.sub(r"<table.*?</table>", " ", page, flags=re.S)))))
    for sent in re.split(r"(?<=[.!?:])\s+", prose):
        if len(sent.split()) > 30:
            bad.append(f"sentence of {len(sent.split())} words: {sent[:60]}")
            break
    fake2 = dict(fake, raisons={"inconnue": 1})
    MR.R4.ombre = lambda con=None: fake2
    try:
        MR.emprunts_html()
        bad.append("an unknown reason was printed without a sentence")
    except ValueError:
        pass
    MR.R4.ombre = lambda con=None: None
    if MR.emprunts_html():
        bad.append("printed without stored figures")
    MR.R4.ombre = lambda con=None: {"version": E.VERSION, "absent": ["x"]}
    if MR.emprunts_html():
        bad.append("printed with absent inputs")
    return not bad, "; ".join(bad[:4]) or "every route, reason, gap and figure"


@check("EM13 real data: routes and reasons add up, borrowed and job-read classes « Entre », routes only when tested")
def em13(c: Ctx):
    if not c.real:
        return True, "skipped (--real)"
    E = c.E
    st, det = stored(c)
    if not st or st.get("absent"):
        return False, "no stored v4 result"
    bad = []
    if sum(st["par_voie"].values()) != st["avec_classe"]:
        bad.append(f"routes {sum(st['par_voie'].values())} vs {st['avec_classe']} classed")
    if sum(st["raisons"].values()) != st["formations"] - st["avec_classe"]:
        bad.append("reasons do not add up to the formations without a class")
    F = det["formations_detail"]
    for cod, d in F.items():
        if d["voie"] in ("emprunt_bts", "metiers") and d["entre"] != own_entre(d["dist"]):
            bad.append(f"{cod}: shown {d['entre']} vs {own_entre(d['dist'])}")
            break
        if d["voie"] == "emprunt_bts" and not st["controle_bts"]["passe"]:
            bad.append(f"{cod}: borrowed while the control failed")
            break
        if d["voie"] == "metiers":
            t = st["test_metiers"].get(d["niveau"]) or {}
            if not t.get("passe") or not (t.get("methodes", {}).get(d.get("methode")) or {}).get("lue"):
                bad.append(f"{cod}: read through its jobs while its level or method failed")
                break
        if d["voie"] == "ecole" and d.get("insersup_type") not in {x for v in E.ECOLE_TYPES.values() for x in v}:
            bad.append(f"{cod}: school type {d.get('insersup_type')}")
            break
        if d["voie"] == "emprunt_bts" and (d["composantes"]["pp"]["propre"] or d["composantes"]["es"]["propre"]):
            bad.append(f"{cod}: a borrowed value counted as own")
            break
    n = {k: sum(1 for d in F.values() if d["voie"] == k) for k in ("ecole", "emprunt_bts", "metiers", "licence_regle")}
    for k, v in n.items():
        if st["par_voie"].get(k, 0) != v:
            bad.append(f"route {k}: {st['par_voie'].get(k, 0)} vs {v} in the detail")
    return not bad, "; ".join(bad[:4]) or f"{len(F)} formations by a v4 route; {st['par_voie']}"


# the ministry's grande discipline of a MonMaster mention (disci_master, every spelling seen) -> B1 code; own table
GRANDE = {"economie, gestion et aes": "eco", "economie, gestion et a.e.s.": "eco", "droit et sc. politiques": "droit",
          "shs": "alsh", "s.h.s.": "alsh", "lettres, langues, art": "alsh",
          "sc. fondamentales et appliquees (dont staps)": "sciences", "sc. fondamentales et appliquees (dont s.t.a.p.s.)": "sciences"}


# the ministry's discipline of a licence title (« Principaux diplômes », discipline_lib) -> B1 code; own table, None = several
SISE = ROOT / "data" / "sources" / "sies_licence_disciplines_2024.json"
SISE_B1 = {"Droit, sciences politiques": "droit", "Sciences économiques, gestion": "eco", "Administration économique et sociale": "eco",
           "Langues": "alsh", "Lettres, sciences du langage, arts": "alsh", "Sciences humaines et sociales": "alsh",
           "Pluridisciplinaire lettres, langues, sciences humaines": "alsh", "Sciences fondamentales et applications": "sciences",
           "Sciences de la vie, de la terre et de l'univers": "sciences", "Pluridisciplinaire sciences": "sciences", "STAPS": "staps",
           "Pluridisciplinaire droit, sciences économiques, AES": None}


def own_fold(s):
    import unicodedata
    s = unicodedata.normalize("NFKD", s or "")
    return " ".join("".join(ch for ch in s if not unicodedata.combining(ch)).lower().split())


@check("EM15 licence rules: owner-dated, one title each, never mixed, the same-title master's discipline, printed")
def em15(c: Ctx):
    keep = c.E.ombre
    try:
        return _em15(c)
    finally:
        c.E.ombre = keep


def _em15(c: Ctx):
    import datetime
    from suptracker import success as SU
    E, MR = c.E, c.MR
    bad = []
    rules = E.LICENCE_DISCIPLINE
    d = E.LICENCE_DISCIPLINE_VALIDEE
    if rules:
        try:
            if datetime.date.fromisoformat(d) > datetime.date.today():
                bad.append(f"validation date {d} in the future")
        except (TypeError, ValueError):
            bad.append(f"validation date {d!r} is not a date")
    folded = [own_fold(t) for t in rules]
    if len(set(folded)) != len(folded):
        bad.append("two rules for one folded title")
    src = E.LICENCE_SOURCE
    sise = {}
    for x in json.loads(SISE.read_text(encoding="utf-8")):
        sise.setdefault(own_fold(x["libelle_intitule_1"]), set()).add(SISE_B1.get(x["discipline_lib"], f"?{x['discipline_lib']}"))
    if set(src) != set(rules):
        bad.append("a rule without its source, or a source without its rule")
    for t, v in rules.items():
        if v not in SU.DISCIPLINES or v == "toutes":
            bad.append(f"{t}: {v} is not a B1 discipline")
        if t in SU.PROGRAMME_DISCIPLINE:
            bad.append(f"{t}: already has a discipline")
        if src.get(t) not in ("master", "licence"):
            bad.append(f"{t}: source {src.get(t)!r}")
        if src.get(t) == "licence" and sise.get(own_fold(t)) != {v}:
            bad.append(f"{t}: rule {v}, the ministry's licence table {sorted(sise.get(own_fold(t)) or ['absent'])}")
        if ("," in t or "/" in t) and src.get(t) != "licence":
            bad.append(f"{t}: a double mention only with the ministry's own single discipline (v4 5)")
    fake = {"version": E.VERSION, "formations": 10, "avec_classe": 1, "par_voie": {"licence_regle": 1}, "raisons": {"sans_metiers": 9},
            "controle_bts": {}, "test_metiers": {}, "profils_bac5": None, "ecarts": [], "confirmatoire": "en_attente",
            "licence_regles": dict(rules), "licence_regles_validees": d}
    MR.R4.ombre = lambda con=None: fake
    page = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.unescape(MR.emprunts_html())))
    fake["licence_regles_sources"] = dict(src)
    MR.R4.ombre = lambda con=None: fake
    page = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.unescape(MR.emprunts_html())))
    said = {"master": "comme le master du même nom", "licence": "classement de la licence par le ministère"}
    for t, v in rules.items():
        if v not in SU.DISCIPLINES or f"{t} : {SU.DISCIPLINES[v][1]} ({said.get(src.get(t), '?')})" not in page:
            bad.append(f"page does not print the rule {t}")
            break
    if rules and d and len(d) == 10 and f"le {int(d[8:10])} " not in page:
        bad.append("page does not print the validation date")
    if c.real:
        import os
        from suptracker import config
        con = duckdb.connect(os.environ.get("SUPTRACKER_DB", str(config.DB_PATH)), read_only=True)
        seen = {}
        for m, g in con.execute("SELECT DISTINCT mention, disci_master FROM core.monmaster").fetchall():
            seen.setdefault(own_fold(m), set()).add(GRANDE.get(own_fold(g), f"?{g}"))
        session = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
        lic = {own_fold(t) for (t,) in con.execute(
            "SELECT DISTINCT fil_lib_voe_acc FROM core.formation_year WHERE session = ? AND fili IN ('Licence', 'Licence_Las')",
            [session]).fetchall()}
        for t, v in rules.items():
            g = seen.get(own_fold(t))
            if src.get(t) == "master" and g != {v}:
                bad.append(f"{t}: rule {v}, same-title master {sorted(g) if g else 'absent'}")
            if own_fold(t) not in lic:
                bad.append(f"{t}: no licence of the latest campaign carries this title")
    return not bad, "; ".join(bad[:4]) or f"{len(rules)} rules, validated {d}"


MUTANTS = [  # (file, name, old, new, checks expected to catch it)
    ("em", "two peers", "K_PAIRS = 3 ", "K_PAIRS = 2 ", {"EM2", "EM7"}),
    ("em", "80 % accepted", "CONTENANCE = 0.85 ", "CONTENANCE = 0.80 ", {"EM2"}),
    ("em", "a class alone", "    if dist[b] <= 0:\n        b = a + 1 if a < 2 else a - 1 if a > 2 else 1",
     "    if dist[b] <= 0:\n        b = a", {"EM3"}),
    ("em", "neighbour away from the middle", "b = a + 1 if a < 2 else a - 1 if a > 2 else 1",
     "b = a - 1 if a > 0 else 1", {"EM3"}),
    ("em", "tie to the lower class", "order = sorted(range(5), key=lambda i: (-dist[i], -i))",
     "order = sorted(range(5), key=lambda i: (-dist[i], i))", {"EM3"}),
    ("em", "headcounts read", 'out[code] = float(g("Pourcentage")) * 100', 'out[code] = float(r[-1] or 0)', {"EM4"}),
    ("em", "both periods", "        if str(g(per) or \"\").strip() != PERIODE:\n            continue\n", "", {"EM4"}),
    ("em", "no parent code", "    for c in (code, code[:5], code[:3]):", "    for c in (code,):", {"EM5"}),
    ("em", "one family picked", 'out[mid] = {"j1": sum(v1) / len(v1)', 'out[mid] = {"j1": v1[0]', {"EM5"}),
    ("em", "name links for every job", "            if mid not in primary:", "            if True:", {"EM5"}),
    ("em", "ranks without ties", "self.us = [(sum(pos[x]) / len(pos[x])) / (n - 1)", "self.us = [(pos[x][0]) / (n - 1)", {"EM6"}),
    ("em", "peers include itself", "same = [c for c in pool if c != cod and", "same = [c for c in pool if", {"EM7"}),
    ("em", "region skipped", '("region", lambda c: meta[c][2] == reg and reg),', "", {"EM7"}),
    ("em", "first of two types", "    if len(present) > 1:\n        return {\"raison\": \"plusieurs_lignes\"}\n", "", {"EM8"}),
    ("em", "bachelor reads the engineer", '("ingenieur", 3): ("Diplôme visé niveau bac + 3 ou bac + 4 grade licence", "Diplôme visé niveau bac + 3"),',
     '("ingenieur", 3): ("Diplôme d\'ingénieurs",),', {"EM8", "EM2"}),
    ("em", "continuation over leavers", '"pp": R.Comp(100 * p / (s + p), True', '"pp": R.Comp(100 * p / s, True', {"EM8"}),
    ("em", "school C2 unweighted", "parts = [((1 - ab) * (1 - pp) * es, s.get(\"se\")), (ab * nd, s.get(\"snd\"))]",
     "parts = [(1.0, s.get(\"se\")), (1.0, s.get(\"snd\"))]", {"EM9"}),
    ("em", "borrowed counted own", 's["pp"] = R.Comp(pp, False, src,', 's["pp"] = R.Comp(pp, True, src,', {"EM9"}),
    ("em", "borrowing without a control width", "    if L is None:\n        return {\"raison\": \"bts_emprunt_non_valide\"}\n", "",
     {"EM9"}),
    ("em", "folds by formation", "    ts = sorted(set(titles.values()))", "    ts = sorted(titles)", {"EM10"}),
    ("em", "folds unseeded order", "order = np.random.default_rng(seed).permutation(len(ts))", "order = np.arange(len(ts))", {"EM10"}),
    ("em", "frozen profile edited", '"c1": [58.879185,', '"c1": [58.879186,', {"EM2"}),
    ("mr", "flat criterion 3 not said", 'if p5 and len(set(p5.get("c3") or [])) == 1 else ""', 'if False else ""', {"EM12"}),
    ("mr", "gaps not printed", "<ul>{ecarts4}</ul>", "<ul></ul>", {"EM12"}),
    ("mr", "« entre » not said", "<p>Un niveau emprunté ou lu par les métiers est toujours donné « entre » deux niveaux, jamais seul.</p>\n",
     "", {"EM12"}),
    ("mr", "naive share not printed", "fourchette des deux niveaux les plus fréquents ({pct(b['contenance_naive'])})",
     "fourchette des deux niveaux les plus fréquents", {"EM12"}),
    ("em", "rule to no discipline", '"Tourisme": "eco",', '"Tourisme": "toutes",', {"EM15"}),
    ("em", "a mixed double mention ruled", '    "Tourisme": "eco",', '    "Droit, Economie": "droit",\n    "Tourisme": "eco",', {"EM15"}),
    ("em", "MIASHS against the ministry", '"Mathématiques et informatique appliquées aux sciences humaines et sociales": "sciences",',
     '"Mathématiques et informatique appliquées aux sciences humaines et sociales": "alsh",', {"EM15"}),
    ("em", "sources swapped", '{t: "master" if t in _PAR_MASTER else "licence"', '{t: "licence" if t in _PAR_MASTER else "master"', {"EM15"}),
    ("mr", "rule source not said", 'f" ({esc(par[srcs[t]])})" if srcs.get(t) in par else ""', '""', {"EM15"}),
    ("em", "rules undated", 'LICENCE_DISCIPLINE_VALIDEE = "2026-12-07"', 'LICENCE_DISCIPLINE_VALIDEE = ""', {"EM15"}),
    ("mr", "rules not printed", '+ "".join(f"<li>{esc(t)} : {esc(SU.DISCIPLINES[v][1])}"', '+ "".join(f"<li>{esc(t)}"', {"EM15"}),
    ("build", "v4 without the outlets", "        robustesse_emprunts.build(con, rapports.textes_path(db_path), outlets,",
     "        robustesse_emprunts.build(con, rapports.textes_path(db_path), {},", {"EM1"}),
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


@check("EM14 mutation test: every seeded bug is caught")
def em14(c: Ctx):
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
