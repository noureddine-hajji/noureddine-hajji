"""Red team of the robustesse remodel, phase 1 (owner, 2026-12-06): the diagnostics 1.8 and the stability test T3 of the CURRENT
model (suptracker/robustesse_diagnostics.py), the exact formula and the measured figures on the method page
(methode_robustesse), the pre-registration's published digest. Shadow only: nothing a student reads besides the method page.

    python scripts/redteam_diagnostics.py [--real]

  DG1 shadow and wiring: the build passes the formations' outlets to the diagnostics right after robustesse_formation.build; only
      the method page reads r35_diagnostic (never app.js, the API, a card or a level); every perturbation has a label
  DG2 reproduction: on crafted jobs and formations the vectorised model gives back the stored central scores; a doctored score
      makes `reproduction` fail and the perturbations are then NOT read
  DG3 independent statistics: Spearman (own ranks), first principal component (power iteration), the five levels (own rank rule,
      ties) on random arrays, the Dirichlet concentration (empirical coefficient of variation of the largest weight), the variance
      shares summing to 1 for a linear score
  DG4 diagnostics on crafted data with known answers: Cedefop = Métiers 2030 by rank (D1 = 1, alert), one demand dimension (D2
      alert), a formation's score with and without insertion (D5) re-computed by hand; the per-family Cedefop read through the
      ROME -> ISCO links of a crafted warehouse
  DG5 stability: one perturbation (Cedefop removed) re-derived end to end in pure Python (own scores, own aggregation, own levels)
      equals the module's shares; the shares of each perturbation sum to 1; a vanishing coefficient of variation keeps every level
  DG6 method page: every sentence follows the figures (alert / no alert variants), every figure printed equals the stored one,
      the formula reads the modules' constants, no raw code (ISCO, ×digit), sentences <= 30 words, stacked tables labelled
  DG7 pre-registration: the published SHA-256 is the file's; the document states the module's own thresholds and draws
  DG8 real data: the stored diagnostics are complete and coherent (reproduction ok, 5,000 draws, shares in [0, 1] summing to 1,
      verdicts follow the criteria), and the method page prints them
  DG9 mutation test: every seeded bug is caught
  DG10 module 3.1 wiring: the build compares the five exposure indices after the diagnostics; only the method page reads
      r35_indices; the Eloundou file is in the source register (MIT); no student-facing file names the comparison
  DG11 independent statistics of the comparison: own ranks (ties at the mean rank), own Spearman, own share of groups ranked more
      than 30 points apart, the ISCO mean over linked occupations, coverage over the site's groups, no correlation under MIN_PAIR
  DG12 reading on crafted data: OIT as published, Eloundou's GPT-4 beta and Felten's AIOE averaged per ISCO group through the
      official links only, a missing file = an absent index (never a zero)
  DG13 method page for the comparison: sentences follow the figures (agree / contradict variants), figures equal the stored
      ones, labelled stacked table, sentences <= 30 words; real data: five indices stored for this version and printed
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import inspect
import math
import random
import re
import sys
import types
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import memoire  # noqa: E402  (A5.3: CLAUDE.md + .claude/rules)

from suptracker import robustesse as RJ  # noqa: E402
from suptracker import robustesse_formation as RF  # noqa: E402
from suptracker import sources as SO  # noqa: E402

SRC = {"rd": ROOT / "suptracker" / "robustesse_diagnostics.py", "mr": ROOT / "suptracker" / "methode_robustesse.py",
       "build": ROOT / "suptracker" / "build.py", "rf": ROOT / "suptracker" / "robustesse_formation.py",
       "ri": ROOT / "suptracker" / "robustesse_indices.py"}
CHECKS = []


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


def load(path: Path, name: str, src: str):
    m = types.ModuleType(name)
    m.__file__, m.__package__ = str(path), "suptracker"
    exec(compile(src, str(path), "exec"), m.__dict__)
    return m


class Ctx:
    def __init__(self, real: bool = False, src: dict | None = None):
        self.real = real
        self.src = {k: p.read_text() for k, p in SRC.items()}
        self.src.update(src or {})
        self.RD = load(SRC["rd"], "suptracker.robustesse_diagnostics_rt", self.src["rd"])
        self.MR = load(SRC["mr"], "suptracker.methode_robustesse_rt", self.src["mr"])
        self.RI = load(SRC["ri"], "suptracker.robustesse_indices_rt", self.src["ri"])
        self.MR.RD, self.MR.RI = self.RD, self.RI


# ----------------------------------------------------------------------------------------------------------- crafted data
def own_score(exp, aug, ced, m2030, bmo, w=(RJ.W_IA, RJ.W_DEM), wd=(RJ.W_CED, RJ.W_M2030, RJ.W_BMO)):
    ia = 100.0 * (1.0 - exp * (1.0 - aug))
    parts = [(v, x) for v, x in zip((ced, m2030, bmo), wd) if v is not None]
    dem = sum(v * x for v, x in parts) / sum(x for _, x in parts)
    return (w[0] * ia + w[1] * dem) / (w[0] + w[1])


def nrm(x, lo, hi):
    return max(0.0, min(100.0, 100.0 * (x - lo) / (hi - lo)))


def crafted(seed: int = 7, n_jobs: int = 60, n_forms: int = 90):
    rng = random.Random(seed)
    jobs, forms, omega = {}, {}, {}
    for i in range(n_jobs):
        lines = []
        for k in range(rng.choice((1, 2, 3))):
            lines.append({"poids": rng.choice((1, 2, 3)), "exposition": round(rng.uniform(0.1, 0.7), 4),
                          "augmentation": round(rng.uniform(0.2, 0.8), 4), "cedefop_postes": round(rng.uniform(0.0, 0.8), 4),
                          "isco": f"{2 + k}{i % 10}{k}1"})
        tot = sum(x["poids"] for x in lines)
        for x in lines:
            x["poids"] = round(x["poids"] / tot, 4)
        exp = round(sum(x["poids"] * x["exposition"] for x in lines), 4)
        aug = round(sum(x["poids"] * x["augmentation"] for x in lines), 4)
        ced_rate = round(sum(x["poids"] * x["cedefop_postes"] for x in lines), 4)
        m_rate = round(rng.uniform(0.05, 0.5), 4) if i % 13 else None
        bmo = round(rng.uniform(10, 80), 1)
        ced = nrm(ced_rate, *RJ.BOUNDS["ced"])
        m2030 = nrm(m_rate, *RJ.BOUNDS["m2030"]) if m_rate is not None else None
        s2 = round(own_score(exp, aug, ced, m2030, bmo), 1)
        jobs[f"MET.{i}"] = {"score": {"median": s2}, "scenarios": {"S1": s2 - 2, "S2": s2, "S3": s2},
                            "composantes": {"exposition": exp, "augmentation": aug, "cedefop_taux": ced_rate, "m2030_taux": m_rate,
                                            "tension": bmo, "cedefop": round(ced, 1),
                                            "m2030": round(m2030, 1) if m2030 is not None else None},
                            # job-level OECD exposure with ties, and a stored mean of ranks that does NOT follow it (Codex, PR #175)
                            "isco": lines, "ocde": {"exposition": round(((i * 37) % 11) / 10, 1), "rang_ocde": round(rng.random(), 3)},
                            "lift": {"centile": float((i * 53) % 29), "rang_lift": round(rng.random(), 3)} if i % 4 else None}
    jobs["MET.nos"] = {"score": None, "scenarios": None, "composantes": {}}
    ids = sorted(m for m in jobs if m != "MET.nos")
    for f in range(n_forms):
        om = {m: 1.0 for m in rng.sample(ids, rng.choice((1, 2, 3, 4)))}
        if f % 11 == 0:
            om["MET.nos"] = 1.0                                     # an unscored job among the outlets: left out of the mean
        sc = [m for m in om if jobs[m]["score"]]
        a = sum(jobs[m]["scenarios"]["S2"] for m in sc) / len(sc)
        div = round(rng.uniform(15, 85), 1)
        ins = round(rng.uniform(40, 90), 1) if f % 5 == 0 else None
        comp = round(rng.uniform(20, 80), 1) if f % 3 else None
        parts = [(v, w) for v, w in ((a, RF.W_JOBS), (ins, RF.W_INS), (div, RF.W_DIV), (comp, RF.W_COMP)) if v is not None]
        fil = round(sum(v * w for v, w in parts) / sum(w for _, w in parts), 1)
        nat = round((RF.W_JOBS * a + RF.W_DIV * div) / (RF.W_JOBS + RF.W_DIV), 1)
        forms[f"F{f}"] = {"score": {"median": fil}, "scenarios": {"S1": fil, "S2": fil, "S3": fil},
                          "nationaux": {"S1": nat, "S2": nat, "S3": nat}, "score_national": nat,
                          "composantes": {"metiers": round(a, 1), "insertion": ins, "diversite": div, "competences": comp}}
        omega[f"F{f}"] = om
    forms["Fherite"] = dict(forms["F1"], herite=True)              # a borrowed block: never counted
    omega["Fherite"] = dict(omega["F1"])
    return jobs, forms, omega


def own_rank(x):
    s = sorted(range(len(x)), key=lambda i: x[i])
    r = [0.0] * len(x)
    i = 0
    while i < len(s):
        j = i
        while j + 1 < len(s) and x[s[j + 1]] == x[s[i]]:
            j += 1
        for k in range(i, j + 1):
            r[s[k]] = (i + j) / 2
        i = j + 1
    return r


def own_corr(a, b):
    n = len(a)
    ma, mb = sum(a) / n, sum(b) / n
    num = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    return num / math.sqrt(sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b))


def own_level(v, ref):
    n = len(ref)
    below = sum(1 for x in ref if x < v) / n
    above = sum(1 for x in ref if x > v) / n
    return 0 if below >= 0.9 else 1 if below >= 0.7 else 4 if above >= 0.9 else 3 if above >= 0.7 else 2


def warehouse():
    """A crafted warehouse for D1: three families, their ROME codes and ISCO links."""
    con = duckdb.connect()
    con.execute("CREATE SCHEMA core")
    con.execute("CREATE TABLE core.m2030_famille (fap87 VARCHAR, membres VARCHAR, emploi_2019 DOUBLE, postes DOUBLE)")
    con.execute("INSERT INTO core.m2030_famille VALUES ('A0Z','A0Z',100,10),('B1Z','B1Z',100,30),('C2Z','C2Z,C3Z',100,50),"
                "('D4Z','D4Z',0,5)")
    con.execute("CREATE TABLE core.nomen_rome_fap2009 (rome VARCHAR, qualif INTEGER, fap2009 VARCHAR)")
    con.execute("INSERT INTO core.nomen_rome_fap2009 VALUES ('R1',0,'A0Z40'),('R2',0,'B1Z41'),('R3',0,'C2Z70'),('R4',0,'C3Z10')")
    con.execute("CREATE TABLE core.nomen_rome_isco (rome VARCHAR, qualif INTEGER, isco VARCHAR, precision INTEGER, intitule_id INTEGER)")
    # A0Z: 2111 (0.1) and a one-digit code « 1000 » (left out; read, it would lift A0Z to 0.5); C2Z alone: 2111 (0.1),
    # with its member C3Z: 2111, 4111, 4112 (0.1, 0.5, 0.5) = 0.37 > B1Z's 0.3: the same order as Métiers 2030 only when both are read
    con.execute("INSERT INTO core.nomen_rome_isco VALUES ('R1',0,'2111',4,1),('R1',0,'1000',1,9),('R2',0,'3111',4,2),"
                "('R3',0,'2112',4,3),('R4',0,'4111',4,4),('R4',0,'4112',4,5)")
    return con


def run_diag(c: Ctx, jobs, forms, omega, ced=None, draws=60):
    return c.RD.compute(warehouse(), jobs, forms, omega, ced if ced is not None else {"10": 0.9, "21": 0.1, "31": 0.3, "41": 0.5}, draws)


# ---------------------------------------------------------------------------------------------------------------- checks
@check("DG1 shadow and wiring: build passes the outlets, only the method page reads the diagnostics, every perturbation labelled")
def dg1(c: Ctx):
    bad = []
    b = c.src["build"]
    i, j = b.find("robustesse_formation.build("), b.find("robustesse_diagnostics.build(")
    if i < 0 or j < i or "trace=outlets" not in b[i:j] or "outlets)" not in b[j:j + 120]:
        bad.append("build.py does not pass the outlets of robustesse_formation.build to the diagnostics, right after it")
    rf = c.src["rf"]
    if rf.count("trace[cod] =") != 3:
        bad.append(f"robustesse_formation records the outlets at {rf.count('trace[cod] =')} of its 3 own-block calls")
    readers = [p.name for p in (ROOT / "suptracker").rglob("*") if p.suffix in (".py", ".js") and p.is_file()
               and p.name not in ("robustesse_diagnostics.py", "build.py")
               and re.search(r"r35_diagnostic|import[^\n]*\brobustesse_diagnostics\b", p.read_text(errors="ignore"))]
    # rule 3.8's shadow module (itself read by the method page only, red team RG1) borrows the Dirichlet concentration of T3, never
    # the stored diagnostics
    r38 = ROOT / "suptracker" / "robustesse_regle38.py"
    if "robustesse_regle38.py" in readers and "r35_diagnostic" not in r38.read_text() and "RD.concentration(" in r38.read_text():
        readers.remove("robustesse_regle38.py")
    # pre-registration v8's shadow module (read by the method page only, red team HT1) re-runs the diagnostics' vectorised model
    # and its reproduction guard, never the stored diagnostics
    v8 = ROOT / "suptracker" / "robustesse_v8.py"
    if "robustesse_v8.py" in readers and "r35_diagnostic" not in v8.read_text() and "RD.reproduction(" in v8.read_text():
        readers.remove("robustesse_v8.py")
    # pre-registration v16 / v17's chain (read by the method page only, red team V16-1) reads ONE thing of the stored diagnostics,
    # the reference's class changes under its two 5,000-draw perturbations (v17 2.10), in `reference_change`
    v16 = ROOT / "suptracker" / "robustesse_v16.py"
    if "robustesse_v16.py" in readers and "r35_diagnostic" not in v16.read_text() and "def reference_change(" in v16.read_text():
        readers.remove("robustesse_v16.py")
    # pre-registration v62's messages re-run the vectorised model at build (red team MS1-MS9), never the stored diagnostics
    v62 = (ROOT / "suptracker" / "robustesse_message.py").read_text()
    if "robustesse_message.py" in readers and "r35_diagnostic" not in v62 and "RD.stored(" not in v62:
        readers.remove("robustesse_message.py")
    if readers != ["methode_robustesse.py"]:
        bad.append(f"the diagnostics are read outside the method page: {sorted(readers)}")
    jobs, forms, omega = crafted()
    got = set((run_diag(c, jobs, forms, omega, draws=5)["stabilite"] or {}).get("perturbations", {}))
    if not got or got - set(c.MR.PERT):
        bad.append(f"perturbations without a label on the method page: {sorted(got - set(c.MR.PERT))}")
    if set(c.MR.PERT) - got:
        bad.append(f"labels for perturbations the module no longer runs: {sorted(set(c.MR.PERT) - got)}")
    readme, claude = (ROOT / "README.md").read_text(), memoire.texte()
    if "redteam_diagnostics" not in readme or "Robustesse 2035: diagnostics and stability of the current model" not in readme:
        bad.append("README section missing")
    if "robustesse_diagnostics" not in claude or "SHADOW" not in claude:
        bad.append("CLAUDE.md rule missing")
    if '"tests/test_robustesse_diagnostics.py"' not in (ROOT / "tests" / "durations.json").read_text():
        bad.append("the test file has no CI duration")
    return not bad, f"{len(got)} perturbations; {bad[:3]}"


@check("DG2 reproduction: the vectorised model gives back the stored scores; a doctored score stops the perturbations")
def dg2(c: Ctx):
    import numpy as np
    bad = []
    jobs, forms, omega = crafted()
    mod = c.RD.Model(np, jobs, forms, omega)
    rep = c.RD.reproduction(np, mod)
    if not rep["ok"] or rep["metiers_ecart_max"] > 0.06 or rep["formations_ecart_max"] > 0.1:
        bad.append(f"crafted reference not given back {rep}")
    if len(mod.ids) != 60 or "F1" not in mod.f_ids or "Fherite" in mod.f_ids:
        bad.append(f"units read: {len(mod.ids)} jobs, borrowed block counted={'Fherite' in mod.f_ids}")
    # the unscored job among the outlets is left out of the mean (robustesse_formation's sw)
    f0 = next(f for f in forms if "MET.nos" in omega[f])
    k = mod.f_ids.index(f0)
    if abs(float(mod.W[mod.f_map[k]].sum()) - 1.0) > 1e-9:
        bad.append("an unscored outlet keeps a weight")
    # an arbitrated job (owner, 2026-12-09) keeps its left-out source out of EVERY term, the per-ISCO lines the correspondence
    # draws read included (Codex, PR #192)
    b = json.loads(json.dumps(jobs["MET.3"]))
    b["isco"] = [{"poids": 0.5, "exposition": 0.4, "augmentation": 0.5, "cedefop_postes": 0.3},
                 {"poids": 0.5, "exposition": 0.4, "augmentation": 0.5, "cedefop_postes": 0.6}]
    b["composantes"]["cedefop_taux"], b["composantes"]["m2030_taux"] = 0.3, 0.2
    for src, gone in (("m2030", "ced"), ("cedefop", "m2030")):
        t = c.RD.job_terms({**b, "arbitrage": {"source": src}})
        if t is None or t[gone] is not None or (src == "m2030" and any(x[3] is not None for x in t["lignes"])) \
                or (src == "cedefop" and [x[3] for x in t["lignes"]] != [0.3, 0.6]):
            bad.append(f"arbitrated job keeping {src}: left-out source still read {t and (t[gone], t['lignes'])}")
    j2 = json.loads(json.dumps(jobs))
    j2["MET.3"]["scenarios"]["S2"] += 1.0
    out = run_diag(c, j2, forms, omega, draws=5)
    if out["reproduction"]["ok"] or out["stabilite"] is not None:
        bad.append("a doctored stored score passes the reproduction or the perturbations are still read")
    return not bad, f"reproduction {rep}; {bad[:3]}"


@check("DG3 independent statistics: Spearman, first component, levels with ties, Dirichlet CV, variance shares summing to 1")
def dg3(c: Ctx):
    import numpy as np
    bad = []
    rng = random.Random(3)
    for _ in range(20):
        a = [rng.choice(range(8)) for _ in range(40)]
        b = [x + rng.gauss(0, 2) for x in a]
        if abs(c.RD.spearman(a, b) - own_corr(own_rank(a), own_rank(b))) > 1e-9:
            bad.append("Spearman differs from this red team's")
            break
    rows = [(rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1)) for _ in range(300)]
    rows = [(x, 0.8 * x + 0.6 * y, z) for x, y, z in rows]
    cols = list(zip(*rows))
    m = [[own_corr(cols[i], cols[j]) for j in range(3)] for i in range(3)]
    v = [1.0, 1.0, 1.0]
    for _ in range(200):                                                 # power iteration
        w = [sum(m[i][j] * v[j] for j in range(3)) for i in range(3)]
        nv = math.sqrt(sum(x * x for x in w))
        v = [x / nv for x in w]
    lam = sum(v[i] * sum(m[i][j] * v[j] for j in range(3)) for i in range(3))
    if abs(c.RD.pca_first(rows) - lam / 3) > 1e-6:
        bad.append(f"first component {c.RD.pca_first(rows)} vs power iteration {lam / 3}")
    # tie-aware average ranks (Codex PR #175): equal values share their mean rank, NaN stays NaN, the "rangs" scale and the
    # rank correlation of the stability tally both read them
    for _ in range(30):
        xs = [rng.choice([None, 1.0, 2.0, 2.0, 48.0, 48.0, 48.0, 7.5]) for _ in range(rng.choice((5, 40, 120)))]
        got = c.RD.avg_ranks(np, np.array([np.nan if x is None else x for x in xs], dtype=float)).tolist()
        kept = [x for x in xs if x is not None]
        own = iter(own_rank(kept))                                        # 0-based, like avg_ranks
        want = [None if x is None else next(own) for x in xs]
        if any((w is None) != math.isnan(g) or (w is not None and abs(g - w) > 1e-9) for g, w in zip(got, want)):
            bad.append("average ranks differ from this red team's (ties must share their mean rank, NaN kept)")
            break
        scaled = c.RD.rank_scale(np, np.array([np.nan if x is None else x for x in xs], dtype=float)).tolist()
        n = max(1, len(kept) - 1)
        if any((w is None) != math.isnan(g) or (w is not None and abs(g - 100 * w / n) > 1e-9) for g, w in zip(scaled, want)):
            bad.append("the stability test's rank scale splits ties or ignores NaN")
            break
    # the tally's rank correlation is a Spearman with average ranks: equal to this red team's on tied scores
    for _ in range(10):
        ref = np.array([float(rng.choice(range(6))) for _ in range(60)])
        col = np.array([x + rng.choice((0.0, 0.0, 1.0)) for x in ref.tolist()])
        tl = c.RD.Tally(np, ref)
        tl.add(col)
        if abs(tl.out["rang"][0] - own_corr(own_rank(ref.tolist()), own_rank(col.tolist()))) > 1e-9:
            bad.append("the stability tally's rank correlation does not use average ranks")
            break
    for _ in range(30):
        ref = [round(rng.uniform(50, 80)) for _ in range(rng.choice((20, 57, 200)))]           # integers: many ties
        arr = np.array(ref, dtype=float)
        got = c.RD.levels(np, arr, np.sort(arr)).tolist()
        if got != [own_level(x, ref) for x in ref] or got != [RF.ECHELLE.index(RF.niveau5(x, sorted(ref))) for x in ref]:
            bad.append("levels differ from the rank rule (own and robustesse_formation.niveau5)")
            break
    gen = np.random.default_rng(1)
    for w in ((RJ.W_IA, RJ.W_DEM), (RJ.W_CED, RJ.W_M2030, RJ.W_BMO), (RF.W_JOBS, RF.W_DIV)):
        cc = c.RD.concentration(w)
        d = gen.dirichlet([cc * x / sum(w) for x in w], size=200000)
        i = max(range(len(w)), key=lambda k: w[k])
        cv = float(d[:, i].std() / d[:, i].mean())
        if abs(cv - c.RD.CV) > 0.005:
            bad.append(f"Dirichlet {w}: largest weight's CV {cv:.4f}, not {c.RD.CV}")
    if abs(c.RD.concentration((0.58, 0.42)) - 10.6) > 0.05:
        bad.append(f"c for 58/42 = {c.RD.concentration((0.58, 0.42))}, the specification says ≈ 10.6")
    xs = {k: [rng.uniform(0, 100) for _ in range(200)] for k in "abc"}
    nom = {"a": 0.5, "b": 0.3, "c": 0.2}
    sc = [sum(nom[k] * xs[k][i] for k in nom) for i in range(200)]
    eff = c.RD.effective(xs, nom, sc)
    if abs(sum(v["part_variance"] for v in eff.values()) - 1) > 2e-4:
        bad.append("variance shares of a linear score do not sum to 1")
    for k, v in eff.items():
        rho = own_corr(xs[k], sc)
        if abs(v["indice_premier_ordre"] - rho * rho) > 1e-4 or abs(v["nominal"] - nom[k]) > 1e-4:
            bad.append(f"first-order index or nominal weight of {k}")
    return not bad, f"{bad[:3]}"


@check("DG4 diagnostics with known answers: D1 per family and per job, D2 one dimension, D5 by hand")
def dg4(c: Ctx):
    bad = []
    jobs, forms, omega = crafted()
    d = run_diag(c, jobs, forms, omega, draws=5)["diagnostics"]
    # D1 per family: Cedefop of A0Z = 0.1, B1Z = 0.3, C2Z+C3Z = 0.37: same order as Métiers 2030 (0.1, 0.3, 0.5); D4Z has no
    # employment: out (see warehouse())
    if d["d1"]["par_famille"] != {"n": 3, "spearman": 1.0} or not d["d1"]["alerte"]:
        bad.append(f"D1 per family {d['d1']}")
    j2 = json.loads(json.dumps(jobs))
    for b in j2.values():
        cp = b.get("composantes") or {}
        if cp.get("m2030_taux") is not None:
            cp["cedefop_taux"] = cp["m2030_taux"] * 1.5 - 0.1                # same order, other scale
            cp["tension"] = 100 * cp["m2030_taux"]
    d2 = run_diag(c, j2, forms, omega, ced={"21": 0.6, "31": 0.3, "41": 0.1}, draws=5)["diagnostics"]
    if d2["d1"]["par_metier"]["spearman"] != 1.0 or d2["d1"]["par_famille"]["spearman"] != -1.0 or not d2["d1"]["alerte"]:
        bad.append(f"D1 with identical rankings {d2['d1']}")
    if not (d2["d2"]["premiere_composante"] > 0.99 and d2["d2"]["alerte"]):
        bad.append(f"D2 with one dimension {d2['d2']}")
    if d["d2"]["alerte"] or d["d1"]["par_metier"]["spearman"] is None:
        bad.append(f"D2 alert on independent sources {d['d2']}")
    # D5 by hand
    diffs = []
    for f, b in forms.items():
        cp = b["composantes"]
        if f == "Fherite" or cp["insertion"] is None:
            continue
        p = [(cp["metiers"], 0.60), (cp["diversite"], 0.15)] + ([(cp["competences"], 0.15)] if cp["competences"] is not None else [])
        sans = sum(v * w for v, w in p) / sum(w for _, w in p)
        p.append((cp["insertion"], 0.10))
        diffs.append(sum(v * w for v, w in p) / sum(w for _, w in p) - sans)
    want = round(sum(abs(x) for x in diffs) / len(diffs), 4)
    if d["d5"]["n"] != len(diffs) or d["d5"]["ecart_absolu_moyen"] != want:
        bad.append(f"D5 {d['d5']['n']} / {d['d5']['ecart_absolu_moyen']} vs {len(diffs)} / {want}")
    if d["d5"]["alerte"] != (want > d["d5"]["classes"]["plus_etroite"]):
        bad.append("D5 alert does not follow the narrowest class")
    return not bad, f"{bad[:3]}"


@check("DG5 stability: one perturbation re-derived end to end, shares summing to 1, no change without perturbation")
def dg5(c: Ctx):
    bad = []
    jobs, forms, omega = crafted()
    out = run_diag(c, jobs, forms, omega, draws=40)
    st = out["stabilite"]
    # Cedefop removed, by hand: own job scores, own aggregation over the scored outlets, own levels
    sc = {m: b for m, b in jobs.items() if b["score"]}

    def job_s(b, drop=False):
        cp = b["composantes"]
        ced = None if drop else nrm(cp["cedefop_taux"], *RJ.BOUNDS["ced"])
        m2 = nrm(cp["m2030_taux"], *RJ.BOUNDS["m2030"]) if cp["m2030_taux"] is not None else None
        return own_score(cp["exposition"], cp["augmentation"], ced, m2, cp["tension"])
    # the reference is the STORED scores (the levels a student reads, Codex PR #175); the perturbed ones are rounded to 0.1 at
    # each stage like production (a job's scenario score, then the formation's national score built from the rounded ones)
    ref_j = {m: b["scenarios"]["S2"] for m, b in sc.items()}
    new_j = {m: round(job_s(b, True), 1) for m, b in sc.items()}

    def nat(js, f):
        ss = [m for m in omega[f] if m in sc]
        return round((RF.W_JOBS * sum(js[m] for m in ss) / len(ss) + RF.W_DIV * forms[f]["composantes"]["diversite"]) / (RF.W_JOBS + RF.W_DIV), 1)
    fs = sorted(f for f in forms if f != "Fherite")
    for unit, ref, new in (("metiers", list(ref_j.values()), list(new_j.values())),
                           ("formations", [forms[f]["nationaux"]["S2"] for f in fs], [nat(new_j, f) for f in fs])):
        same = sum(own_level(a, ref) == own_level(b, new) for a, b in zip(ref, new)) / len(ref)
        got = st["perturbations"]["sans_cedefop"][unit]["meme_classe"]
        if abs(got - same) > 1e-4:
            bad.append(f"sans_cedefop {unit}: module {got}, by hand {round(same, 4)}")
        # the rank correlation sees the ties the 0.1 rounding makes, where a level may not (Codex PR #175)
        rho = own_corr(own_rank(ref), own_rank(new))
        got_r = st["perturbations"]["sans_cedefop"][unit]["rang_spearman"]
        if abs(got_r - rho) > 1e-4:
            bad.append(f"sans_cedefop {unit} rank correlation: module {got_r}, by hand {round(rho, 4)}")
    for k, v in st["perturbations"].items():
        for u, r in v.items():
            if abs(r["meme_classe"] + r["une_classe"] + r["deux_classes"] - 1) > 2e-4 or not 0 <= r["meme_classe"] <= 1:
                bad.append(f"{k} {u}: shares {r}")
            if r["reussi"] != (r["meme_classe"] >= c.RD.SAME_MIN and r["deux_classes"] <= c.RD.TWO_MAX):
                bad.append(f"{k} {u}: verdict does not follow the criterion")
        if k.startswith("poids") or k == "correspondances":
            if v["metiers"]["tirages"] != 40:
                bad.append(f"{k}: {v['metiers']['tirages']} draws, not 40")
    if st["reussi"]["formations"] != all(v["formations"]["reussi"] for v in st["perturbations"].values()):
        bad.append("overall verdict is not every perturbation's")
    if st["perturbations"]["poids_formation"]["metiers"]["meme_classe"] != 1.0:
        bad.append("the formations' weights moved a job's level")
    import numpy as np
    ref = np.arange(100, dtype=float)
    new = ref.copy()
    new[[99, 50]] = new[[50, 99]]                    # two units move two classes: 98 % same class, 2 % two classes away
    tl = c.RD.Tally(np, ref)
    tl.add(new)
    r = tl.result()
    if (r["meme_classe"], r["deux_classes"], r["reussi"]) != (0.98, 0.02, False):
        bad.append(f"98 % same class but 2 % two classes away must fail: {r}")
    saved = c.RD.concentration
    try:
        c.RD.concentration = lambda w, cv=None: saved(w, 1e-9)   # 1e-4 already flips a 0.1 rounding now and then (as production would)
        tiny = run_diag(c, jobs, forms, omega, draws=10)["stabilite"]["perturbations"]["poids"]
    finally:
        c.RD.concentration = saved
    # without perturbation the levels move only as far as the re-computation misses the stored levels (measured, printed)
    rep = out["reproduction"]
    if (abs(tiny["formations"]["meme_classe"] - rep["formations_niveaux"]) > 1e-4 or abs(tiny["metiers"]["meme_classe"] - rep["metiers_niveaux"]) > 1e-4
            or min(rep["formations_niveaux"], rep["metiers_niveaux"]) < 0.99):
        bad.append(f"no perturbation moves levels beyond the reproduction gap {tiny} vs {rep}")
    return not bad, f"{len(st['perturbations'])} perturbations; {bad[:3]}"


BAN = re.compile(r"\bISCO\b|FAP-20\d\d|O\*NET|×\s?\d|\bSIES\b|\bnan\b|None|chance", re.I)


def text(h: str) -> str:
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h)))


def page_with(c: Ctx, stored):
    saved = c.RD.stored
    try:
        c.RD.stored = lambda con=None: stored
        return c.MR.diagnostics_html()
    finally:
        c.RD.stored = saved


@check("DG6 method page: sentences follow the figures, figures equal the stored ones, formula from the constants, plain words")
def dg6(c: Ctx):
    bad = []
    jobs, forms, omega = crafted()
    r = run_diag(c, jobs, forms, omega, draws=20)
    h = page_with(c, r)
    t = text(h)
    st = r["stabilite"]["perturbations"]
    for k, v in st.items():
        row = re.search(re.escape(html.escape(c.MR.PERT[k], quote=True)) + r'</td><td data-label="[^"]+">([^<]+)</td><td data-label="[^"]+">([^<]+)<', h)
        if not row or row.group(1) != c.MR.pct(v["metiers"]["meme_classe"]) or row.group(2) != c.MR.pct(v["formations"]["meme_classe"]):
            bad.append(f"row {k} does not print the stored shares")
    d1 = r["diagnostics"]["d1"]["par_famille"]
    if f"corrélation de rangs de {c.MR.fr(d1['spearman'])}" not in t or "presque la même chose" not in t:
        bad.append("D1 alert sentence or figure missing")
    r2 = json.loads(json.dumps(r))
    r2["diagnostics"]["d1"]["par_famille"]["spearman"] = 0.3
    r2["diagnostics"]["d2"].update(premiere_composante=0.9, alerte=True)
    r2["diagnostics"]["d5"].update(ecart_absolu_moyen=9.0, alerte=True)
    t2 = text(page_with(c, r2))
    if "deux informations différentes" not in t2 or "presque à une seule mesure" not in t2 or "peut donc changer le niveau" not in t2:
        bad.append("sentences do not follow the figures (D1 / D2 / D5 variants)")
    ok = st and all(v["formations"]["reussi"] and v["metiers"]["reussi"] for v in st.values())
    if ("ne passe pas ce test" in t) == bool(ok) or ("ne passe pas ce test" in t) == r["stabilite"]["reussi"]["formations"]:
        bad.append("the verdict sentence does not follow the stored verdict")
    if text(page_with(c, None)).count("Empreinte SHA-256") != len(c.MR.PREENREGISTREMENT) or "Les niveaux tiennent" in text(page_with(c, None)):
        bad.append("without stored diagnostics the page must print the pre-registration only")
    css = (ROOT / "suptracker" / "static" / "style.css").read_text()
    if text(page_with(c, None)) and ("<code class='empreinte'>" not in page_with(c, None)
                                    or not re.search(r"code\.empreinte\s*\{[^}]*overflow-wrap:\s*anywhere", css)):
        bad.append("a digest must wrap (code.empreinte, overflow-wrap: anywhere): 64 characters overflow a 320 px screen")
    f = text(c.MR.formule_html())
    for need in (f"({c.MR.fr(RJ.W_IA)} IA + {c.MR.fr(RJ.W_DEM)} demande)", f"{c.MR.fr(RF.W_JOBS)} métiers + {c.MR.fr(RF.W_INS)} insertion",
                 f"de {c.MR.pct(RJ.BOUNDS['ced'][0])} à {c.MR.pct(RJ.BOUNDS['ced'][1])}", f"/ {c.MR.fr(RF.W_JOBS + RF.W_DIV)}"):
        if need not in f:
            bad.append(f"formula lacks « {need} »")
    for src, tx in (("diagnostics", text(re.sub(r"<table.*?</table>|<summary>.*?</summary>|<h\d>.*?</h\d>", " ", h, flags=re.S))),
                    ("formule", text(re.sub(r"<summary>.*?</summary>", " ", c.MR.formule_html(), flags=re.S)))):
        if BAN.search(tx):
            bad.append(f"{src}: raw word « {BAN.search(tx).group(0)} »")
        for s in re.split(r"(?<=[.!?])\s+", tx):
            if len(re.findall(r"[\wÀ-ÿ'’-]+", s)) > 30:
                bad.append(f"{src}: sentence over 30 words « {s[:50]} »")
    for tb in re.findall(r'<table class="stack">.*?</table>', h, re.S):
        if tb.count("<td ") != tb.count("<td data-label=") or "stack-head" not in tb:
            bad.append("a stacked table cell without its label")
    if "<script" in h:
        bad.append("markup")
    return not bad, f"{bad[:4]}"


REMPLACEE_PAR = {"38": "39"}   # a frozen version that omitted frozen numbers -> the version that replaces it and restates them


@check("DG7 pre-registration: the published SHA-256 is the file's, the document states the module's thresholds")
def dg7(c: Ctx):
    bad = []
    if not c.MR.PREENREGISTREMENT:
        return False, "no pre-registration published"
    for i, (v, _d, f, h, objet) in enumerate(c.MR.PREENREGISTREMENT):
        p = ROOT / f
        if v != str(i) or not objet.strip():
            bad.append(f"version {v}: versions are numbered 0, 1, ... in order and each says what it is about")
        if not p.exists() or hashlib.sha256(p.read_bytes()).hexdigest() != h:
            bad.append(f"version {v}: digest differs from {f}")
            continue
        if i:
            # a later version only ADDS: it says so, names the version it amends, and keeps the frozen numbers it reuses
            later = p.read_text()
            keep = ["s'ajoute", "version 0", "0,12 point", "M̄ = 1", "graine 2027", "5 000"]
            miss = [k for k in keep if k not in later]
            rep = REMPLACEE_PAR.get(v)
            if miss and rep:
                # a version that left a frozen number out passes only when the version replacing it names it, says it replaces
                # it, and restates every number itself (v38 -> v39, 14 December 2026)
                e = next((x for x in c.MR.PREENREGISTREMENT if x[0] == rep), None)
                t = (ROOT / e[2]).read_text() if e and (ROOT / e[2]).exists() else ""
                if f"la version {v} est remplacée par ce texte" in t and all(k in t for k in keep):
                    miss = []
            if miss:
                bad.append(f"version {v} does not restate {miss}")
    doc = (ROOT / c.MR.PREENREGISTREMENT[0][2]).read_text()
    need = [f"{round(100 * c.RD.SAME_MIN)} %", f"{round(100 * c.RD.TWO_MAX)} %", f"{c.RD.N_DRAWS:,}".replace(",", " "),
            f"graine {c.RD.SEED}", f"{round(100 * c.RD.CV)} %", f"> {str(c.RD.ALERTES['d1']).replace('.', ',')}",
            f"> {round(100 * c.RD.ALERTES['d2'])} %", f"> {round(100 * c.RD.ALERTES['d3'])} points",
            f"> {str(c.RD.ALERTES['d4']).replace('.', ',')}", f"{str(c.RD.REPRO_TOL).replace('.', ',')} point"]
    miss = [n for n in need if n not in doc]
    if miss:
        bad.append(f"the document does not state the module's thresholds {miss}")
    return not bad, f"{len(c.MR.PREENREGISTREMENT)} version(s); {bad[:3]}"


@check("DG14 index substitution: the job-level OECD / LIFT values ranked over the tested jobs (ties shared), order kept")
def dg14(c: Ctx):
    import numpy as np
    bad = []
    jobs, forms, omega = crafted()
    mod = c.RD.Model(np, jobs, forms, omega)
    srt = sorted(float(x) for x in mod.exp)

    def quant(q):                                    # numpy's default (linear) quantile, by hand
        h = (len(srt) - 1) * q
        lo = int(h)
        return srt[lo] + (h - lo) * (srt[min(lo + 1, len(srt) - 1)] - srt[lo])
    for key, block, field in (("ocde_exp", "ocde", "exposition"), ("lift_centile", "lift", "centile")):
        vals = [(jobs[m].get(block) or {}).get(field) for m in mod.ids]
        present = [v for v in vals if v is not None]
        n = len(present)
        own = []
        for v, e in zip(vals, mod.exp):
            if v is None:
                own.append(float(e))
                continue
            below, same = sum(x < v for x in present), sum(x == v for x in present)
            own.append(quant((below + (same - 1) / 2) / (n - 1)))
        got = c.RD.substituted(np, mod, key)
        if max(abs(a - b) for a, b in zip(own, got)) > 1e-9:
            bad.append(f"{key}: substituted exposure differs from the independent one")
        for i, a in enumerate(vals):
            for j, b in enumerate(vals):
                if a is not None and b is not None and a < b and got[i] > got[j] + 1e-12:
                    bad.append(f"{key}: order reversed ({mod.ids[i]} {a} < {mod.ids[j]} {b})")
                    break
            else:
                continue
            break
        ties = [i for i, a in enumerate(vals) if a is not None and vals.count(a) > 1]
        if not ties or len({round(float(got[i]), 12) for i in ties if vals[i] == vals[ties[0]]}) != 1:
            bad.append(f"{key}: tied values must take one exposure")
    if [k for k, _ in c.RD.INDEX_KEYS] != ["ocde_exp", "lift_centile"]:
        bad.append(f"stability substitutes {c.RD.INDEX_KEYS}")
    return not bad, f"{len(mod.ids)} jobs; {bad[:3]}"


@check("DG8 real data: stored diagnostics complete and coherent, printed by the method page")
def dg8(c: Ctx):
    if not c.real:
        return True, "skipped (--real)"
    r = c.RD.stored()
    if r is None:
        return False, "no r35_diagnostic beside the warehouse (run the data workflow on the branch)"
    bad = []
    if r.get("version") != c.RD.VERSION or r["modele"] != {"metiers": RJ.MODEL_VERSION, "formations": RF.MODEL_VERSION}:
        bad.append(f"stored for another version {r.get('version')} {r.get('modele')}")
    if not r["reproduction"]["ok"]:
        bad.append(f"reproduction failed on real data {r['reproduction']}")
    st = r.get("stabilite") or {}
    if st.get("tirages") != c.RD.N_DRAWS or st.get("graine") != c.RD.SEED or set(st.get("perturbations", {})) != set(c.MR.PERT):
        bad.append("stability: draws, seed or perturbations differ from the module")
    for k, v in st.get("perturbations", {}).items():
        for u, x in v.items():
            if abs(x["meme_classe"] + x["une_classe"] + x["deux_classes"] - 1) > 2e-4:
                bad.append(f"{k} {u} shares")
            if x["reussi"] != (x["meme_classe"] >= c.RD.SAME_MIN and x["deux_classes"] <= c.RD.TWO_MAX):
                bad.append(f"{k} {u} verdict")
    if st.get("n_metiers", 0) < 500 or st.get("n_formations", 0) < 5000:
        bad.append(f"too few units {st.get('n_metiers')} / {st.get('n_formations')}")
    g = r["diagnostics"]
    if g["d1"]["par_famille"].get("n", 0) < 70 or g["d2"].get("n", 0) < 500 or g["d5"].get("n", 0) < 500:
        bad.append("diagnostics on too few units")
    t = text(c.MR.diagnostics_html())
    if f"{c.MR.pct(st['perturbations']['poids']['formations']['meme_classe'])} des formations" not in t:
        bad.append("the method page does not print the stored stability")
    return not bad, (f"reproduction {r['reproduction']}; formations same level (all weights) "
                     f"{st.get('perturbations', {}).get('poids', {}).get('formations', {}).get('meme_classe')}; {bad[:3]}")


# --------------------------------------------------------------------------------------------- module 3.1: five indices compared
@check("DG10 module 3.1 wiring: build compares the indices after the diagnostics, only the method page reads them, source registered")
def dg10(c: Ctx):
    bad = []
    b = c.src["build"]
    i, j = b.find("robustesse_diagnostics.build("), b.find("robustesse_indices.build(")
    if i < 0 or j < i:
        bad.append("build.py does not run robustesse_indices.build after the diagnostics")
    readers = sorted(p.name for p in (ROOT / "suptracker").rglob("*") if p.suffix in (".py", ".js") and p.is_file()
                     and p.name not in ("robustesse_indices.py", "build.py")
                     and re.search(r"r35_indices|\brobustesse_indices\b", p.read_text(errors="ignore")))
    if readers != ["methode_robustesse.py", "robustesse_facteur.py"]:     # the factor (module 3.1, v7) is itself shadow: FA1
        bad.append(f"the comparison is read outside the method page and the shadow factor: {readers}")
    reg = [s for s in SO.SOURCES if c.RI.ELOUNDOU_CSV in (s.get("file_glob") if isinstance(s.get("file_glob"), tuple) else (s.get("file_glob"),))]
    if len(reg) != 1 or "MIT" not in (reg[0].get("licence") or ""):
        bad.append("the Eloundou file is not in the source register once, with its MIT licence")
    if not (ROOT / "data" / "sources" / c.RI.ELOUNDOU_CSV).exists():
        bad.append("the Eloundou file is not committed")
    fel = [s for s in SO.SOURCES if s.get("key") == "felten_aioe"]
    if not fel or "rang" not in fel[0].get("role", ""):
        bad.append("the Felten register entry does not say it is read by ranks")
    if set(c.RI.INDICES) != set(c.RI.LABELS) or set(c.RI.INDICES) != {"oit", "ocde", "eloundou", "felten", "lift"}:
        bad.append("indices and labels differ")
    readme, claude = (ROOT / "README.md").read_text(), memoire.texte()
    if "robustesse_indices" not in readme or "robustesse_indices" not in claude:
        bad.append("README or CLAUDE.md does not describe robustesse_indices")
    return not bad, f"{bad[:3]}"


def own_spearman(a: dict, b: dict):
    k = sorted(set(a) & set(b))
    return own_corr(own_rank([a[x] for x in k]), own_rank([b[x] for x in k])), len(k)


def own_gap(a: dict, b: dict, cut: float):
    """Exact arithmetic: ranks are half-integers, the cut a decimal; a group exactly at the cut is NOT far apart."""
    from fractions import Fraction
    k = sorted(set(a) & set(b))
    n = len(k)
    ra, rb = own_rank([a[x] for x in k]), own_rank([b[x] for x in k])
    lim = Fraction(str(cut)) * (n - 1)
    return sum(1 for p, q in zip(ra, rb) if abs(Fraction(p) - Fraction(q)) > lim) / n


@check("DG11 independent statistics of the comparison: ranks with ties, Spearman, 30-point gaps, ISCO means, coverage")
def dg11(c: Ctx):
    bad = []
    rnd = random.Random(11)
    for t in range(40):
        n = rnd.randint(5, 80)
        a = {f"{1000 + i}": float(rnd.randint(0, 6)) for i in range(n)}            # many ties
        b = {f"{1000 + i}": a[f"{1000 + i}"] * rnd.choice((1, -1, 0.5)) + rnd.random() for i in range(n) if rnd.random() < 0.9}
        rho, m = c.RI.spearman(a, b)
        orho, om = own_spearman(a, b)
        if m != om or rho is None or abs(rho - orho) > 1e-9:
            bad.append(f"spearman {t}: {rho} vs {orho}")
        g, og = c.RI.gap_share(a, b), own_gap(a, b, c.RI.ECART_RANG)
        if g is None or abs(g - og) > 1e-12:
            bad.append(f"gap {t}: {g} vs {og}")
        r = c.RI.ranks(a)
        orr = own_rank([a[k] for k in sorted(a)])
        if any(abs(r[k] - orr[i] / (n - 1)) > 1e-12 for i, k in enumerate(sorted(a))):
            bad.append(f"ranks {t}")
    links = {"2111": {"o1", "o2"}, "2112": {"o3"}, "2113": {"o9"}}
    m = c.RI._mean_by(links, {"o1": 1.0, "o2": 3.0, "o3": 5.0})
    if m != {"2111": (2.0, 2), "2112": (5.0, 1)}:
        bad.append(f"ISCO mean over linked occupations {m}")
    # compare: a perimeter of 40 groups, index « felten » covers half, « lift » only MIN_PAIR - 1 of them with the OIT
    per = {f"{2000 + i}" for i in range(40)}
    oit = {k: (float(i), 1) for i, k in enumerate(sorted(per))}
    oit["9999"] = (99.0, 1)                                                           # outside the perimeter: never read
    el = {k: (float(40 - i), 1) for i, k in enumerate(sorted(per))}                  # reversed order
    el["9999"] = (99.0, 1)                                                            # read, it would break the reversed order
    fe = {k: (float(i % 7), 1) for i, k in enumerate(sorted(per)) if i % 8 != 0}
    li = {k: (float(i), 1) for i, k in enumerate(sorted(per)) if i < c.RI.MIN_PAIR - 1}
    res = c.RI.compare({"oit": oit, "eloundou": el, "felten": fe, "lift": li}, per)
    pr = {(p["a"], p["b"]): p for p in res["paires"]}
    if res["perimetre"] != 40 or res["couverture"]["felten"] != {"n": 35, "part": 0.875} or res["couverture"]["oit"]["n"] != 40:
        bad.append(f"coverage {res['couverture']}")
    if pr[("oit", "eloundou")]["spearman"] != -1.0 or pr[("oit", "eloundou")]["n"] != 40:
        bad.append(f"reversed order is not -1 on the perimeter {pr[('oit', 'eloundou')]}")
    if pr[("oit", "lift")]["spearman"] is not None or pr[("oit", "lift")]["ecart_30"] is not None:
        bad.append("a correlation printed under MIN_PAIR groups")
    want = own_spearman({k: v[0] for k, v in oit.items() if k in per and k in fe}, {k: v[0] for k, v in fe.items()})[0]
    if abs(pr[("oit", "felten")]["spearman"] - round(want, 4)) > 1e-9:
        bad.append("oit-felten spearman")
    if res["commun"] != 25 or res["premiere_composante"] is not None:
        bad.append(f"common groups {res['commun']} (25, under MIN_PAIR: no first component)")
    return not bad, f"40 random pairs; {bad[:4]}"


@check("DG12 reading on crafted data: OIT as published, Eloundou and Felten averaged per ISCO group, a missing file = absent")
def dg12(c: Ctx):
    import tempfile
    import openpyxl
    bad = []
    con = duckdb.connect()
    con.execute("CREATE SCHEMA core")
    con.execute("CREATE TABLE core.ia_oit_isco (isco VARCHAR, moyenne DOUBLE)")
    con.execute("INSERT INTO core.ia_oit_isco VALUES ('2111', 0.4), ('2112', NULL), ('4111', 0.6)")
    con.execute("CREATE TABLE core.ia_theta_lien (onet VARCHAR, soc2010 VARCHAR, isco VARCHAR)")
    con.execute("INSERT INTO core.ia_theta_lien VALUES ('19-2011.00','19-2011','2111'),('19-2012.00','19-2012','2111'),"
                "('43-9061.00','43-9061','4111'),('43-9061.00','43-9061','4112')")
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        with open(d / c.RI.ELOUNDOU_CSV, "w", newline="", encoding="utf-8") as f:
            f.write("O*NET-SOC Code,Title,dv_rating_beta,human_rating_beta\n19-2011.00,A,0.2,0.3\n19-2012.00,B,0.6,0.5\n"
                    "43-9061.00,C,0.9,0.8\n99-9999.00,D,0.1,0.1\n")
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Appendix A"
        for row in (("SOC Code", "Occupation Title", "AIOE"), ("19-2011", "A", -1.0), ("19-2012", "B", 2.0), ("43-9061", "C", 0.5)):
            ws.append(row)
        wb.save(d / c.RI.FELTEN_XLSX)
        v = c.RI.collect(con, d)
    if v.get("oit") != {"2111": (0.4, 1), "4111": (0.6, 1)}:
        bad.append(f"OIT not as published (NULL dropped) {v.get('oit')}")
    e = v.get("eloundou") or {}
    if set(e) != {"2111", "4111", "4112"} or abs(e["2111"][0] - 0.4) > 1e-12 or e["2111"][1] != 2 or e["4112"] != (0.9, 1):
        bad.append(f"Eloundou GPT-4 beta per ISCO {e}")
    if abs((v.get("eloundou_humain") or {}).get("2111", (0,))[0] - 0.4) > 1e-12:
        bad.append("Eloundou human beta per ISCO")
    fe = v.get("felten") or {}
    if set(fe) != {"2111", "4111", "4112"} or abs(fe["2111"][0] - 0.5) > 1e-12:
        bad.append(f"Felten per ISCO {fe}")
    if "ocde" in v or "lift" in v:
        bad.append("an index read without its file")
    return not bad, f"{sorted(v)}; {bad[:3]}"


def indices_page_with(c: Ctx, stored):
    saved = c.RI.stored
    try:
        c.RI.stored = lambda con=None: stored
        return c.MR.indices_html()
    finally:
        c.RI.stored = saved


def crafted_indices(c: Ctx):
    rnd = random.Random(13)
    per = {f"{3000 + i}": None for i in range(120)}
    base = {k: rnd.random() for k in per}
    vals = {"oit": {k: (x, 1) for k, x in base.items()},
            "ocde": {k: (rnd.random(), 1) for k in per},
            "eloundou": {k: (x + rnd.random() * 0.2, 1) for k, x in base.items()},
            "felten": {k: (x + rnd.random() * 0.3, 1) for k, x in base.items() if rnd.random() < 0.95},
            "lift": {k: (x + rnd.random() * 0.6, 1) for k, x in base.items()}}
    return {"version": c.RI.VERSION, "comparaison": c.RI.compare(vals, set(per)), "humain": {"spearman_gpt4_humain": 0.93}}


@check("DG13 method page for the comparison: sentences follow the figures, figures as stored, labelled table, plain words")
def dg13(c: Ctx):
    bad = []
    r = crafted_indices(c)
    h = indices_page_with(c, r)
    t = text(h)
    lab = c.RI.LABELS
    for p in r["comparaison"]["paires"]:
        row = re.search(re.escape(html.escape(lab[p["a"]], quote=True) + " et " + html.escape(lab[p["b"]], quote=True))
                        + r'</th><td data-label="[^"]+">([^<]+)</td><td data-label="[^"]+">([^<]+)</td><td data-label="[^"]+">([^<]+)<', h)
        if not row or row.group(1) != c.MR.fr(p["spearman"]) or row.group(2) != c.MR.pct(p["ecart_30"]) or row.group(3) != c.MR.nb(p["n"]):
            bad.append(f"row {p['a']}-{p['b']} does not print the stored figures")
    pa, pc_ = re.search(r"<p>Vont dans le même sens.*?</ul>", h, re.S), re.search(r"<p>Se contredisent.*?</ul>", h, re.S)
    part_a, part_c = text(pa.group(0)) if pa else "", text(pc_.group(0)) if pc_ else ""
    for p in r["comparaison"]["paires"]:
        name = f"{lab[p['a']]} et {lab[p['b']]} : {c.MR.fr(p['spearman'])}"
        if (name in part_a) != (p["spearman"] >= c.RI.ACCORD) or (name in part_c) != (p["spearman"] < c.RI.DESACCORD):
            bad.append(f"sentence placement of {p['a']}-{p['b']} ({p['spearman']})")
    if not part_a or not part_c:
        bad.append("the crafted comparison must give both sentences")
    if f"{c.MR.nb(r['comparaison']['perimetre'])} groupes de métiers" not in t or f"dont {c.MR.nb(r['comparaison']['commun'])} couverts" not in t:
        bad.append("perimeter or common count not printed")
    r2 = json.loads(json.dumps(r))
    for p in r2["comparaison"]["paires"]:
        p["spearman"] = 0.5
    t2 = text(indices_page_with(c, r2))
    if "Aucune paire ne va nettement" not in t2 or "Vont dans le même sens" in t2 or "Se contredisent" in t2:
        bad.append("the neutral sentence does not follow middling correlations")
    # Codex, PR #175: a missing file drops its index; the count and the names follow the measures read
    if "couverts par les cinq mesures lues" not in t or "Non lue" in t:
        bad.append("five measures read: the page must say five and name none missing")
    v4 = {k: {i: (x, 1) for i, x in enumerate([0.1 * j for j in range(40)])} for k in ("oit", "ocde", "eloundou", "lift")}
    r4 = {"version": c.RI.VERSION, "comparaison": c.RI.compare({k: {str(3000 + i): v for i, v in d.items()} for k, d in v4.items()},
                                                              {str(3000 + i) for i in range(40)})}
    t4 = text(indices_page_with(c, r4))
    if ("couverts par les quatre mesures lues" not in t4 or "cinq mesures" in t4.lower()
            or f"Non lue, faute de fichier : {lab['felten']}" not in t4 or "Quatre mesures de l'exposition" not in t4):
        bad.append("without the Felten file the page still claims five measures or does not name the missing one")
    if indices_page_with(c, None) != "":
        bad.append("without a stored comparison the page must print nothing")
    if "GPT-4 et celles des annotateurs humains" not in t or "0,93" not in t:
        bad.append("the human-rating sentence is missing")
    for tb in re.findall(r'<table class="stack">.*?</table>', h, re.S):
        if tb.count("<td ") != tb.count("<td data-label=") or "stack-head" not in tb:
            bad.append("a stacked table cell without its label")
    for li in re.findall(r"<li>(.*?)</li>", h, re.S):
        if len(re.findall(r"[\wÀ-ÿ'’-]+", text(li))) > 30:
            bad.append(f"list item over 30 words « {text(li)[:50]} »")
    tx = text(re.sub(r"<table.*?</table>|<summary>.*?</summary>|<h\d>.*?</h\d>|<ul>.*?</ul>", " ", h, flags=re.S))
    if BAN.search(tx):
        bad.append(f"raw word « {BAN.search(tx).group(0)} »")
    for para in re.findall(r"<p[^>]*>(.*?)</p>", re.sub(r"<table.*?</table>", " ", h, flags=re.S), re.S):
        for s in re.split(r"(?<=[.!?])\s+", text(para).replace("et al.", "et al")):
            if len(re.findall(r"[\wÀ-ÿ'’-]+", s)) > 30:
                bad.append(f"sentence over 30 words « {s[:50]} »")
    if "<script" in h:
        bad.append("markup")
    if c.real:
        rr = c.RI.stored()
        if rr is None:
            bad.append("no r35_indices beside the warehouse (run the data workflow on the branch)")
        else:
            cc = rr["comparaison"]
            if rr.get("version") != c.RI.VERSION or set(cc["indices"]) != set(c.RI.INDICES):
                bad.append(f"stored for {rr.get('version')} with {cc['indices']}")
            if cc["perimetre"] < 300 or cc["commun"] < 300 or any(v["part"] < 0.9 for v in cc["couverture"].values()):
                bad.append(f"coverage too low {cc['perimetre']} / {cc['commun']} / {cc['couverture']}")
            if any(p["spearman"] is None or not -1 <= p["spearman"] <= 1 for p in cc["paires"]) or len(cc["paires"]) != 10:
                bad.append("pairs incomplete")
            if f"dont {c.MR.nb(cc['commun'])} couverts" not in text(c.MR.indices_html()):
                bad.append("the method page does not print the stored comparison")
    return not bad, f"{len(r['comparaison']['paires'])} pairs; {bad[:4]}"


MUTANTS = [
    ("rd", "concentration off", "return (1 - w) / (w * cv * cv) - 1", "return (1 - w) / (w * cv) - 1", {"DG3"}),
    ("rd", "levels: ties counted above", 'above = (n - np.searchsorted(ref_sorted, v, "right")) / n',
     'above = (n - np.searchsorted(ref_sorted, v, "left")) / n', {"DG3", "DG5"}),
    ("rd", "levels: 20 % top class", "out[below >= 1 - p1] = 0", "out[below >= 1 - p2 / 1.5] = 0", {"DG3", "DG5"}),
    ("rd", "spearman on raw values", "return pearson(ranks(a), ranks(b))", "return pearson(a, b)", {"DG3", "DG4"}),
    ("rd", "variance share without the weight", '"part_variance": r4(nominal[k] / tot * cov / vr)', '"part_variance": r4(cov / vr)',
     {"DG3"}),
    ("rd", "unscored outlets kept", "om = {m: w for m, w in omega[c].items() if m in idx}",
     "om = {m: w for m, w in omega[c].items() if m in idx or True}", {"DG2", "DG5"}),
    ("rd", "borrowed blocks counted", 'if b.get("nationaux") and RF.own_block(b) and c in omega', 'if b.get("nationaux") and c in omega',
     {"DG2"}),
    ("rd", "arbitrated job: Cedefop kept in the ISCO lines", 'None if drop == "m2030" else x.get("cedefop_postes"))',
     'x.get("cedefop_postes"))', {"DG2"}),
    ("rd", "arbitrated job: Cedefop kept in the aggregate", '"ced": None if drop == "m2030" else RJ.norm',
     '"ced": None if False else RJ.norm', {"DG2"}),
    ("rd", "reproduction ignored", "ok = rep[\"ok\"] and len(mod.ids)", "ok = len(mod.ids)", {"DG2"}),
    ("rd", "removal keeps the source", 'J(ia, {**mod.dem, k: nan})', "J(ia, {**mod.dem})", {"DG5"}),
    ("rd", "D5 without renormalising", "sans = sum(v * w for v, w in parts) / sum(w for _, w in parts)",
     "sans = sum(v * w for v, w in parts) / 0.9", {"DG4"}),
    ("rd", "D1 reads one-digit codes", "WHERE i.precision >= 2", "WHERE i.precision >= 1", {"DG4"}),
    ("rd", "D1 family ignores members", "for code in (membres or f87).split(\",\")", "for code in f87.split(\",\")", {"DG4"}),
    ("rd", "D2 alert inverted", 'share is not None and share > ALERTES["d2"]', 'share is not None and share < ALERTES["d2"]', {"DG4"}),
    ("rd", "verdict without the two-class rule", 'res["meme_classe"] >= SAME_MIN and res["deux_classes"] <= TWO_MAX',
     'res["meme_classe"] >= SAME_MIN', {"DG5"}),
    ("rd", "draws not chunked right", "n = min(CHUNK, draws - start)\n            wj", "n = CHUNK\n            wj", {"DG5"}),
    ("rd", "rank scale by array order (ties split)", "return 100 * avg_ranks(np, x) / max(",
     "return 100 * np.argsort(np.argsort(np.asarray(x, dtype=float), kind='stable'), kind='stable') / max(", {"DG3"}),
    ("rd", "average ranks without ties", "r[order] = np.repeat(first + (counts - 1) / 2, counts)",
     "r[order] = np.arange(len(v), dtype=float)", {"DG3"}),
    ("rd", "stability reference re-computed at full precision", "    r0, f0 = mod.s2, mod.f_stored\n",
     "    r0 = mod.jobs(ia0)\n    f0 = mod.forms(r0)\n", {"DG5"}),
    ("rd", "perturbed scores not rounded like production", "r = np.round(mod.jobs(i, dem, w=w, wd=wd), 1)",
     "r = mod.jobs(i, dem, w=w, wd=wd)", {"DG5"}),
    ("rd", "tally ranks by array order", "nr = avg_ranks(np, col)",
     "nr = np.argsort(np.argsort(col, kind='stable'), kind='stable').astype(float)", {"DG3"}),
    ("rd", "OECD substituted with the stored mean of ranks", '"ocde_exp": (b.get("ocde") or {}).get("exposition")',
     '"ocde_exp": (b.get("ocde") or {}).get("rang_ocde")', {"DG14"}),
    ("rd", "index ranks without ties", "    r = avg_ranks(np, x)\n    n = int(",
     "    r = np.argsort(np.argsort(x, kind='stable'), kind='stable').astype(float)\n    n = int(", {"DG14"}),
    ("rd", "index ranks over the wrong count", "float(v) / (n - 1) if n > 1", "float(v) / n if n > 1", {"DG14"}),
    ("mr", "digest that does not wrap", "<code class='empreinte'>{esc(h)}</code>", "<code>{esc(h)}</code>", {"DG6"}),
    ("mr", "D1 sentence ignores the alert", 'if d1["spearman"] > RD.ALERTES["d1"]', 'if False', {"DG6"}),
    ("mr", "stability row swapped", 'f\'<td data-label="Métiers au même niveau">{pct(per[k]["metiers"]["meme_classe"])}</td>\'',
     'f\'<td data-label="Métiers au même niveau">{pct(per[k]["formations"]["meme_classe"])}</td>\'', {"DG6"}),
    ("mr", "formula typed", "({fr(RJ.W_IA)} IA + {fr(RJ.W_DEM)} demande)", "(0,30 IA + 0,25 demande)", {"DG6"}),
    ("mr", "digest typed wrong", '"c1d5080b78836225', '"c1d5080b78836226', {"DG7"}),
    ("mr", "verdict always passes", '("Le calcul actuel passe ce test." if ok else', '("Le calcul actuel passe ce test." if True else',
     {"DG6"}),
    ("mr", "perturbation label lost", '    "rangs": "Autre échelle : les rangs",\n', "", {"DG1", "DG6"}),
    ("mr", "five measures typed", "couverts par les {mot} mesures lues", "couverts par les cinq mesures lues", {"DG13"}),
    ("mr", "missing measure not named", "if manquent else \"\"", "if False else \"\"", {"DG13"}),
    ("build", "outlets not passed", "trace=outlets)", ")", {"DG1"}),
    ("build", "indices not compared", "robustesse_indices.build(", "robustesse_indices.built(", {"DG10"}),
    ("ri", "ranks: ties not averaged", "r = ((i + j) / 2) / (n - 1) if n > 1 else 0.5", "r = i / (n - 1) if n > 1 else 0.5", {"DG11"}),
    ("ri", "gap measured at 20 points", "abs(ra[k] - rb[k]) > ECART_RANG + 1e-9", "abs(ra[k] - rb[k]) > ECART_RANG - 0.1", {"DG11"}),
    ("ri", "pairs read outside the perimeter", "xa, xb = {i: v[ks[a]][i] for i in per if i in v[ks[a]]}, {i: v[ks[b]][i] for i in per if i in v[ks[b]]}",
     "xa, xb = v[ks[a]], v[ks[b]]", {"DG11"}),
    ("ri", "correlation under MIN_PAIR", "ok = rho is not None and n >= MIN_PAIR", "ok = rho is not None", {"DG11"}),
    ("ri", "ISCO sum instead of mean", "out[isco] = (statistics.fmean(v), len(v))", "out[isco] = (sum(v), len(v))", {"DG11", "DG12"}),
    ("ri", "Eloundou human beta read as GPT-4", 'out[code] = (float(r["dv_rating_beta"]), float(r["human_rating_beta"]))',
     'out[code] = (float(r["human_rating_beta"]), float(r["human_rating_beta"]))', {"DG12"}),
    ("ri", "OIT NULL read as zero", "SELECT isco, moyenne FROM core.ia_oit_isco WHERE moyenne IS NOT NULL",
     "SELECT isco, coalesce(moyenne, 0) FROM core.ia_oit_isco", {"DG12"}),
    ("mr", "agreement threshold typed", "p for p in ok if p[\"spearman\"] >= RI.ACCORD]", "p for p in ok if p[\"spearman\"] >= 0.5]", {"DG13"}),
    ("mr", "gap and correlation columns swapped", "<td data-label=\"Corrélation de rang\">{fr(p[\"spearman\"])", "<td data-label=\"Corrélation de rang\">{pct(p[\"ecart_30\"])", {"DG13"}),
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


@check("DG9 mutation test: every seeded bug is caught")
def dg9(c: Ctx):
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
