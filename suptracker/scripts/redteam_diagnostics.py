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
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import math
import random
import re
import sys
import types
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from suptracker import robustesse as RJ  # noqa: E402
from suptracker import robustesse_formation as RF  # noqa: E402

SRC = {"rd": ROOT / "suptracker" / "robustesse_diagnostics.py", "mr": ROOT / "suptracker" / "methode_robustesse.py",
       "build": ROOT / "suptracker" / "build.py", "rf": ROOT / "suptracker" / "robustesse_formation.py"}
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
        self.MR.RD = self.RD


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
                            "isco": lines, "ocde": {"rang_ocde": round(rng.random(), 3)},
                            "lift": {"rang_lift": round(rng.random(), 3)} if i % 4 else None}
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
    if readers != ["methode_robustesse.py"]:
        bad.append(f"the diagnostics are read outside the method page: {sorted(readers)}")
    jobs, forms, omega = crafted()
    got = set((run_diag(c, jobs, forms, omega, draws=5)["stabilite"] or {}).get("perturbations", {}))
    if not got or got - set(c.MR.PERT):
        bad.append(f"perturbations without a label on the method page: {sorted(got - set(c.MR.PERT))}")
    if set(c.MR.PERT) - got:
        bad.append(f"labels for perturbations the module no longer runs: {sorted(set(c.MR.PERT) - got)}")
    readme, claude = (ROOT / "README.md").read_text(), (ROOT.parent / "CLAUDE.md").read_text()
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
    ref_j = {m: job_s(b) for m, b in sc.items()}
    new_j = {m: job_s(b, True) for m, b in sc.items()}

    def nat(js, f):
        ss = [m for m in omega[f] if m in sc]
        return (RF.W_JOBS * sum(js[m] for m in ss) / len(ss) + RF.W_DIV * forms[f]["composantes"]["diversite"]) / (RF.W_JOBS + RF.W_DIV)
    fs = sorted(f for f in forms if f != "Fherite")
    for unit, ref, new in (("metiers", list(ref_j.values()), list(new_j.values())),
                           ("formations", [nat(ref_j, f) for f in fs], [nat(new_j, f) for f in fs])):
        same = sum(own_level(a, ref) == own_level(b, new) for a, b in zip(ref, new)) / len(ref)
        got = st["perturbations"]["sans_cedefop"][unit]["meme_classe"]
        if abs(got - same) > 1e-4:
            bad.append(f"sans_cedefop {unit}: module {got}, by hand {round(same, 4)}")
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
        c.RD.concentration = lambda w, cv=None: saved(w, 1e-4)
        tiny = run_diag(c, jobs, forms, omega, draws=10)["stabilite"]["perturbations"]["poids"]
    finally:
        c.RD.concentration = saved
    if tiny["formations"]["meme_classe"] != 1.0 or tiny["metiers"]["meme_classe"] != 1.0:
        bad.append(f"no perturbation moves levels {tiny}")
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
    if text(page_with(c, None)).count("Empreinte SHA-256") != 1 or "Les niveaux tiennent" in text(page_with(c, None)):
        bad.append("without stored diagnostics the page must print the pre-registration only")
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


@check("DG7 pre-registration: the published SHA-256 is the file's, the document states the module's thresholds")
def dg7(c: Ctx):
    bad = []
    if not c.MR.PREENREGISTREMENT:
        return False, "no pre-registration published"
    for v, _d, f, h in c.MR.PREENREGISTREMENT:
        p = ROOT / f
        if not p.exists() or hashlib.sha256(p.read_bytes()).hexdigest() != h:
            bad.append(f"version {v}: digest differs from {f}")
    doc = (ROOT / c.MR.PREENREGISTREMENT[0][2]).read_text()
    need = [f"{round(100 * c.RD.SAME_MIN)} %", f"{round(100 * c.RD.TWO_MAX)} %", f"{c.RD.N_DRAWS:,}".replace(",", " "),
            f"graine {c.RD.SEED}", f"{round(100 * c.RD.CV)} %", f"> {str(c.RD.ALERTES['d1']).replace('.', ',')}",
            f"> {round(100 * c.RD.ALERTES['d2'])} %", f"> {round(100 * c.RD.ALERTES['d3'])} points",
            f"> {str(c.RD.ALERTES['d4']).replace('.', ',')}", f"{str(c.RD.REPRO_TOL).replace('.', ',')} point"]
    miss = [n for n in need if n not in doc]
    if miss:
        bad.append(f"the document does not state the module's thresholds {miss}")
    return not bad, f"{len(c.MR.PREENREGISTREMENT)} version(s); {bad[:3]}"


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
    ("rd", "reproduction ignored", "if rep[\"ok\"] and len(mod.ids)", "if len(mod.ids)", {"DG2"}),
    ("rd", "removal keeps the source", 'dem[k] = np.full(len(mod.ids), float("nan"))', "dem[k] = dem[k]", {"DG5"}),
    ("rd", "D5 without renormalising", "sans = sum(v * w for v, w in parts) / sum(w for _, w in parts)",
     "sans = sum(v * w for v, w in parts) / 0.9", {"DG4"}),
    ("rd", "D1 reads one-digit codes", "WHERE i.precision >= 2", "WHERE i.precision >= 1", {"DG4"}),
    ("rd", "D1 family ignores members", "for code in (membres or f87).split(\",\")", "for code in f87.split(\",\")", {"DG4"}),
    ("rd", "D2 alert inverted", 'share is not None and share > ALERTES["d2"]', 'share is not None and share < ALERTES["d2"]', {"DG4"}),
    ("rd", "verdict without the two-class rule", 'res["meme_classe"] >= SAME_MIN and res["deux_classes"] <= TWO_MAX',
     'res["meme_classe"] >= SAME_MIN', {"DG5"}),
    ("rd", "draws not chunked right", "n = min(CHUNK, draws - start)\n            wj", "n = CHUNK\n            wj", {"DG5"}),
    ("mr", "D1 sentence ignores the alert", 'if d1["spearman"] > RD.ALERTES["d1"]', 'if False', {"DG6"}),
    ("mr", "stability row swapped", 'f\'<td data-label="Métiers au même niveau">{pct(per[k]["metiers"]["meme_classe"])}</td>\'',
     'f\'<td data-label="Métiers au même niveau">{pct(per[k]["formations"]["meme_classe"])}</td>\'', {"DG6"}),
    ("mr", "formula typed", "({fr(RJ.W_IA)} IA + {fr(RJ.W_DEM)} demande)", "(0,30 IA + 0,25 demande)", {"DG6"}),
    ("mr", "digest typed wrong", '"c1d5080b78836225', '"c1d5080b78836226', {"DG7"}),
    ("mr", "verdict always passes", '("Le calcul actuel passe ce test." if ok else', '("Le calcul actuel passe ce test." if True else',
     {"DG6"}),
    ("mr", "perturbation label lost", '    "rangs": "Autre échelle : les rangs",\n', "", {"DG1", "DG6"}),
    ("build", "outlets not passed", "trace=outlets)", ")", {"DG1"}),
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
