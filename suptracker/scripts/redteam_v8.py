"""Red team of pre-registration v8 in shadow (`suptracker/robustesse_v8.py`): passerelles, afflux, Sobol by groups, classes.

  HT1 wiring: built after rule 3.8's shadow blocks, read by the method page only (no API route, no page a student reads).
  HT2 constants = the deposited text of pre-registration v8 (thresholds, draws, seeds, groups) and its digest is published.
  HT3 distance and validity: own Jaccard, own AUC by brute force (ties half), linked pairs = the listed links between two
      different fiches with skills, negatives as many, never linked either way, distinct; scale = median distance of the links.
  HT4 passerelles re-derived by an own loop: own families excluded, regulated fiches never a destination, smallest distance,
      p w exp(-D/s); a fiche split in two changes nothing; the share outside the listed mobilities.
  HT5 afflux re-derived: G (admits x normalised ω, a job's families at equal shares), P = G / (postes / 11), rank centiles with
      ties, own Spearman with the young entrants, the threshold, each formation's weighted centile, the coverage.
  HT6 Sobol estimators on functions whose indices are known (additive: S = ST = a² / Σa²; product: S = 3/7, ST = 4/7).
  HT7 the chain: nominal = the diagnostics' re-computation; t and u add exactly S1 - S2 and S3 - S2; the index switch reads the
      substituted exposure; a Dirichlet draw keeps each outlet set summing to 1; one column re-derived by an own scalar loop.
  HT8 the class reading: a level alone from 70 % (included), else the two most probable; counts add up to the draws.
  HT9 method page: sentences follow the stored figures and thresholds; « pas calculées » / « pas classé » / « pas faites »;
      the heaviest group named; the empty groups said; never a chance, never « trop de diplômés ».
  HT10 real data: stored block of this version; validity re-derived from the ROME export by the own code; afflux centiles
      re-derived from the stored families; Sobol and class figures coherent; the page prints the stored figures.
  HT11 mutation test: every seeded bug is caught.

Run: python scripts/redteam_v8.py [--real]
"""
from __future__ import annotations

import argparse
import hashlib
import html
import math
import random
import re
import statistics
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

SRC = {"v8": ROOT / "suptracker" / "robustesse_v8.py", "mr": ROOT / "suptracker" / "methode_robustesse.py",
       "build": ROOT / "suptracker" / "build.py"}
V8DOC = ROOT / "docs" / "robustesse" / "preenregistrement-v8.md"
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
    sys.modules[name] = m
    exec(compile(src, str(path), "exec"), m.__dict__)
    return m


class Ctx:
    def __init__(self, real: bool = False, src: dict | None = None):
        self.real = real
        self.src = {k: p.read_text() for k, p in SRC.items()}
        self.src.update(src or {})
        self.V = load(SRC["v8"], "suptracker.robustesse_v8_rt", self.src["v8"])
        self.MR = load(SRC["mr"], "suptracker.methode_robustesse_rt8", self.src["mr"])
        self.MR.V8 = self.V


def text(h: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", h))).strip()


# ------------------------------------------------------------------------------------------------------------ own oracles
def own_dist(a, b) -> float:
    inter = sum(1 for x in a if x in b)
    union = len(set(a) | set(b))
    return 1.0 - inter / union if union else 1.0


def own_auc(pos, neg) -> float:
    s = 0.0
    for p in pos:
        for n in neg:
            s += 1.0 if p > n else (0.5 if p == n else 0.0)
    return s / (len(pos) * len(neg))


def own_ranks(x):
    order = sorted(range(len(x)), key=lambda i: x[i])
    r = [0.0] * len(x)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and x[order[j + 1]] == x[order[i]]:
            j += 1
        for k in range(i, j + 1):
            r[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return r


def own_spearman(a, b):
    ra, rb = own_ranks(a), own_ranks(b)
    return statistics.correlation(ra, rb)


def world(seed: int = 3):
    """A small ROME world: 30 fiches over 6 families (FAP-2009 codes « F1Z40 » -> group « F1Z »), skills drawn from per-family
    pools, two regulated fiches, three mobilities per fiche (a self link too: never a pair), one family without a wage."""
    rnd = random.Random(seed)
    fams = [f"F{i}Z" for i in range(1, 7)]
    items, fam09, parent, mob = {}, {}, {}, {}
    for i in range(30):
        code = f"R{i:04d}"
        F = fams[i % 6]
        pool = [f"{F}-{k}" for k in range(25)] + [f"X-{k}" for k in range(40)]
        items[code] = frozenset(rnd.sample(pool, 18))
        fam09[code] = {F + "40"}
        parent[code] = code
    codes = sorted(items)
    for c in codes:
        mob[c] = set(rnd.sample([x for x in codes if x != c], 3)) | {c}
    regl = {codes[4], codes[11]}
    groups = {F: F for F in fams}
    emp = {F: 100.0 + 37 * i for i, F in enumerate(fams)}
    w = {F: 0.8 + 0.1 * i for i, F in enumerate(fams) if i != 5}
    romes = {"MET.1": {codes[0]}, "MET.2": {codes[1], codes[7]}, "MET.3": {codes[4]}, "MET.4": {"ZZZ9"}}
    return items, mob, regl, parent, fam09, groups, emp, w, romes


def own_od(items, mob, regl, parent, fam09, groups, emp, w, codes, s):
    tot = sum(emp.values())

    def fams(c):
        return {groups[f[:3]] for f in fam09.get(parent.get(c, c), set()) if f[:3] in groups}
    own = set()
    for c in codes:
        own |= fams(c)
    mine = [c for c in codes if c in items]
    listed = set()
    for c in codes:
        for t in mob.get(c, set()):
            if t not in codes and t not in regl:
                listed |= fams(t)
    listed -= own
    od = hors = 0.0
    for F in sorted(set(groups.values())):
        if F in own or F not in w or F not in emp:
            continue
        dests = [x for x in items if x not in regl and F in fams(x)]
        if not dests:
            continue
        d = min(own_dist(items[a], items[b]) for a in mine for b in dests)
        term = emp[F] / tot * w[F] * math.exp(-d / s)
        od += term
        if F not in listed:
            hors += term
    return od, (hors / od if od else None)


# ------------------------------------------------------------------------------------------------------------------ checks
@check("HT1 wiring: built after rule 3.8's shadow blocks, read by the method page only")
def ht1(c: Ctx):
    bad = []
    b = c.src["build"]
    i, j = b.find("robustesse_emprunts.build(con"), b.find("robustesse_v8.build(con")
    if j < 0 or i < 0 or j < i:
        bad.append("robustesse_v8.build is not called after robustesse_emprunts.build")
    if "{v8_html()}" not in c.src["mr"]:
        bad.append("the method page does not print the v8 section")
    for p in sorted((ROOT / "suptracker").rglob("*.py")):
        if p.name in ("robustesse_v8.py", "methode_robustesse.py", "build.py"):
            continue
        t = p.read_text()
        if "robustesse_v8" in t or "r8_ombre" in t or "r8_detail" in t:
            bad.append(f"{p.name} reads the shadow block")
    for p in (ROOT / "suptracker" / "static").glob("*.js"):
        if re.search(r"r8_|robustesse_v8", p.read_text()):
            bad.append(f"{p.name} reads the shadow block")
    return not bad, "; ".join(bad) or "build -> method page only"


@check("HT2 constants = the deposited text of pre-registration v8; its digest is published")
def ht2(c: Ctx):
    V, doc = c.V, V8DOC.read_text()
    bad = []
    need = {
        "AUC_MIN": (V.AUC_MIN == 0.70, "**Seuil :** 0,70"),
        "AFFLUX_RHO_MIN": (V.AFFLUX_RHO_MIN == 0.30, "**Seuil :** 0,30"),
        "ANS_POSTES": (V.ANS_POSTES == 11, "divisés par 11"),
        "N_BASE": (V.N_BASE == 2000, "2 000 points de base, graine 2027"),
        "evaluations": (V.N_BASE * (len(V.GROUPES) + 2) == 12000, "2 000 × (4 + 2) = 12 000"),
        "N_CONV": (V.N_CONV == 1000, "les 1 000 premiers points"),
        "CONV_TOL": (V.CONV_TOL == 0.05, "plus de 0,05"),
        "VAR_MIN": (V.VAR_MIN == 1e-9, "inférieure à 10⁻⁹"),
        "N_CLASSE": (V.N_CLASSE == 10000, "**Tirages :** 10 000 tirages conjoints"),
        "SEUIL_CLASSE": (V.SEUIL_CLASSE == 0.70, "un niveau seul si sa probabilité atteint 70 %"),
        "SEED": (V.SEED == 2027, "graine 2027"),
        "CV": (V.CV == 0.25, "coefficient de variation 25 %"),
    }
    for k, (ok, phrase) in need.items():
        if not ok:
            bad.append(f"{k} differs from v8")
        if phrase not in doc:
            bad.append(f"v8 does not say « {phrase} »")
    if V.GROUPES != ("technologie", "macro", "mesure", "structure") or V.VIDES != ("demographie", "comportement"):
        bad.append(f"groups {V.GROUPES} / {V.VIDES}")
    if V.INDICES != ("oit", "ocde_exp", "lift_centile") or "parmi OIT, OCDE et LIFT avec une chance sur trois" not in doc:
        bad.append("the exposure index switch differs from v8")
    row = [r for r in c.MR.PREENREGISTREMENT if r[2].endswith("preenregistrement-v8.md")]
    if not row or row[0][3] != hashlib.sha256(V8DOC.read_bytes()).hexdigest():
        bad.append("v8's digest is not the published one")
    return not bad, "; ".join(bad[:4]) or "every constant as frozen"


@check("HT3 distance and validity: own Jaccard, own AUC, the pairs as frozen, the scale = median distance of the links")
def ht3(c: Ctx):
    V = c.V
    bad = []
    items, mob, *_ = world()
    codes = sorted(items)
    for a in codes[:8]:
        for b in codes[:8]:
            if abs(V.distance(items[a], items[b]) - own_dist(items[a], items[b])) > 1e-12:
                bad.append(f"distance {a} {b}")
    rnd = random.Random(5)
    for _ in range(20):
        pos = [rnd.choice((0.1, 0.2, 0.3, 0.5)) for _ in range(rnd.randint(1, 9))]
        neg = [rnd.choice((0.1, 0.2, 0.3, 0.5)) for _ in range(rnd.randint(1, 9))]
        if abs(V.auc(pos, neg) - own_auc(pos, neg)) > 1e-12:
            bad.append(f"auc {pos} {neg}")
            break
    val = V.validity(items, mob)
    linked = sorted({(r, t) for r, ts in mob.items() for t in ts if r != t})
    if val["liees"] != len(linked) or val["non_liees"] != len(linked):
        bad.append(f"pairs {val['liees']} / {val['non_liees']} vs {len(linked)}")
    # the negatives as the module draws them: re-drawn by the own reading of the rule
    import numpy as np
    rng = np.random.default_rng(c.V.SEED)
    both = set(linked) | {(t, r) for r, t in linked}
    neg, seen = [], set()
    while len(neg) < len(linked):
        i, j = rng.integers(len(codes), size=2)
        if i == j:
            continue
        p = (codes[i], codes[j])
        if p in both or p in seen:
            continue
        seen.add(p)
        neg.append(p)
    dl = [own_dist(items[a], items[b]) for a, b in linked]
    dn = [own_dist(items[a], items[b]) for a, b in neg]
    if abs(val["auc"] - round(own_auc([-x for x in dl], [-x for x in dn]), 4)) > 1e-9:
        bad.append(f"auc {val['auc']}")
    if abs(val["echelle"] - round(statistics.median(dl), 4)) > 1e-9:
        bad.append(f"scale {val['echelle']} vs {statistics.median(dl)}")
    if val["ok"] != (val["auc"] >= c.V.AUC_MIN):
        bad.append("ok does not follow the threshold")
    return not bad, "; ".join(bad[:4]) or f"auc {val['auc']}, scale {val['echelle']}"


@check("HT4 passerelles re-derived; a regulated fiche never a destination; a split fiche changes nothing")
def ht4(c: Ctx):
    V = c.V
    bad = []
    items, mob, regl, parent, fam09, groups, emp, w, romes = world()
    s = 0.8
    got = V.passerelles(items, mob, regl, parent, fam09, groups, emp, w, romes, s)
    for mid, codes in romes.items():
        if not any(x in items for x in codes):
            if mid in got:
                bad.append(f"{mid}: no fiche with skills, yet a figure")
            continue
        od, hors = own_od(items, mob, regl, parent, fam09, groups, emp, w, codes, s)
        g = got.get(mid)
        if g is None or abs(g["od"] - round(od, 6)) > 1e-9 or (hors is not None and abs(g["hors_mobilites"] - round(hors, 4)) > 1e-9):
            bad.append(f"{mid}: {g} vs {od:.6f} {hors}")
    # a fiche split in two (same skills, same family): nothing changes
    code = sorted(items)[9]
    items2 = dict(items, **{code + "b": items[code]})
    fam2 = dict(fam09, **{code + "b": fam09[code]})
    got2 = V.passerelles(items2, mob, regl, parent, fam2, groups, emp, w, romes, s)
    if any(abs(got2[m]["od"] - got[m]["od"]) > 1e-9 for m in got):
        bad.append("a split fiche changes O_d")
    # every fiche of one family regulated: that family is no destination any more
    F = "F3Z"
    regl3 = set(regl) | {x for x in items if any(f[:3] == F for f in fam09[x])}
    got3 = V.passerelles(items, mob, regl3, parent, fam09, groups, emp, w, romes, s)
    for m in got3:
        od, _ = own_od(items, mob, regl3, parent, fam09, groups, emp, w, romes[m], s)
        if abs(got3[m]["od"] - round(od, 6)) > 1e-9:
            bad.append(f"{m}: regulated family still counted")
    return not bad, "; ".join(bad[:4]) or f"{len(got)} jobs re-derived"


@check("HT5 afflux re-derived: G, P = G / (postes / 11), rank centiles with ties, Spearman, formations, coverage")
def ht5(c: Ctx):
    V = c.V
    bad = []
    rnd = random.Random(11)
    fams = [f"G{i}Z" for i in range(12)]
    job_fams = {f"MET.{i}": sorted(rnd.sample(fams, rnd.choice((1, 1, 2, 3)))) for i in range(40)}
    job_fams["MET.0"] = []
    omega = {f"F{f}": {f"MET.{rnd.randrange(40)}": rnd.choice((1.0, 2.0)) for _ in range(rnd.choice((1, 2, 3)))} for f in range(60)}
    admis = {f"F{f}": rnd.choice((0, 12, 30, 55)) for f in range(60)}
    admis["F999"] = 40                                   # a formation without outlets: not covered
    postes = {F: rnd.choice((10.0, 20.0, 35.0)) for F in fams}
    postes[fams[0]] = 0                                  # no posts: no pressure
    deb = {F: rnd.choice((3.0, 8.0, 15.0)) for F in fams}
    got = V.afflux(admis, omega, {m: v for m, v in job_fams.items() if v}, postes, deb)
    G, total, cov = {}, 0.0, 0.0
    for f, n in admis.items():
        if not n:
            continue
        total += n
        om = omega.get(f) or {}
        tot = sum(om.values())
        use = {m: x for m, x in om.items() if job_fams.get(m)}
        if not tot or not use:
            continue
        cov += n
        for m, x in use.items():
            for F in job_fams[m]:
                G[F] = G.get(F, 0.0) + n * x / tot / len(job_fams[m])
    P = {F: g / (postes[F] * 1000 / 11) for F, g in G.items() if g > 0 and postes.get(F)}
    keys = sorted(P)
    rk = own_ranks([P[k] for k in keys])
    pct = {k: 100 * (r - 0.5) / len(keys) for k, r in zip(keys, rk)}
    for F in G:
        g = got["familles"][F]
        if abs(g["flux"] - round(G[F], 1)) > 1e-9 or (F in P and abs(g["pression"] - round(P[F], 4)) > 1e-9) or (F in pct and abs(g["centile"] - round(pct[F], 4)) > 1e-9) or (
                F not in pct and g["centile"] is not None):
            bad.append(f"{F}: {g} vs {G[F]:.1f} {pct.get(F)}")
    pairs = [(G[F], deb[F]) for F in sorted(G) if G[F] > 0 and deb.get(F)]
    rho = own_spearman([a for a, _ in pairs], [b for _, b in pairs])
    if abs(got["rho"] - round(rho, 4)) > 1e-9 or got["ok"] != (got["rho"] >= V.AFFLUX_RHO_MIN):
        bad.append(f"rho {got['rho']} vs {rho:.4f}")
    if abs(got["couverture"] - round(cov / total, 4)) > 1e-9:
        bad.append(f"coverage {got['couverture']}")
    for f, om in omega.items():
        num = den = 0.0
        for m, x in om.items():
            fs = job_fams.get(m) or []
            for F in fs:
                if F in pct:
                    num += x / len(fs) * pct[F]
                    den += x / len(fs)
        want = round(num / den, 2) if den else None
        if got["formations"].get(f) != want:
            bad.append(f"{f}: {got['formations'].get(f)} vs {want}")
            break
    return not bad, "; ".join(bad[:4]) or f"{len(G)} families, rho {got['rho']}"


class FakeChain:
    """Four scalar groups x_g ~ U(0, 1) from the module's own streams (or another seed); rows = functions with known indices."""

    def __init__(self, np, V, seed=None):
        self.np, self.seed = np, (V.SEED if seed is None else seed)
        self.mod = types.SimpleNamespace(f_ids=["add", "prod", "const"])

    def sample(self, g, k):
        return {"x": float(self.np.random.default_rng([self.seed, g, k]).random())}

    def evaluate(self, cols, rounded=False):
        np = self.np
        x = np.array([[c[g]["x"] for c in cols] for g in range(4)])
        add = 1.0 * x[0] + 2.0 * x[1] + 0.0 * x[2] + 3.0 * x[3]
        prod = x[0] * x[1]
        return None, np.vstack([add, prod, np.full(x.shape[1], 5.0)])


# additive a = (1, 2, 0, 3): S = ST = a² / Σa²; product x0 x1: S = 3/7, ST = 4/7 for groups 0 and 1
TRUE_S1 = {0: [1 / 14, 4 / 14, 0.0, 9 / 14], 1: [3 / 7, 3 / 7, 0.0, 0.0]}
TRUE_ST = {0: [1 / 14, 4 / 14, 0.0, 9 / 14], 1: [4 / 7, 4 / 7, 0.0, 0.0]}


@check("HT6 Sobol estimators on functions whose indices are known: module streams within 4 standard errors, unbiased over seeds")
def ht6(c: Ctx):
    import numpy as np
    V = c.V
    bad = []
    so = V.sobol(np, FakeChain(np, V), 2000, 1000)["tout"]
    # the module's own streams: within 0.05 (additive) and 0.10 (product: Jansen's standard error there is 0.026 at N = 2,000)
    for row, tol in ((0, 0.05), (1, 0.10)):
        for i in range(4):
            if abs(so["S1"][i][row] - TRUE_S1[row][i]) > tol or abs(so["ST"][i][row] - TRUE_ST[row][i]) > tol:
                bad.append(f"row {row} group {i}: S1 {so['S1'][i][row]:.3f} ST {so['ST'][i][row]:.3f}")
    if so["ok"][2]:
        bad.append("a constant output has an index")
    # the convergence snapshot holds EXACTLY the first n_conv base points (v8 3.3): one point per chunk is the oracle (Codex)
    one, chunk = V.sobol(np, FakeChain(np, V, seed=77), 300, 130)["debut"], V.CHUNK
    try:
        V.CHUNK = 1
        ref = V.sobol(np, FakeChain(np, V, seed=77), 300, 130)["debut"]
    finally:
        V.CHUNK = chunk
    if not (np.allclose(one["S1"], ref["S1"], atol=1e-9) and np.allclose(one["ST"], ref["ST"], atol=1e-9)):
        bad.append("the convergence snapshot is not the first n_conv points")
    # unbiased: the mean over 10 other seeds within 0.02 of the truth
    m1, mt = np.zeros((4, 2)), np.zeros((4, 2))
    for s in range(10):
        r = V.sobol(np, FakeChain(np, V, seed=5000 + s), 1000, 500)["tout"]
        m1 += r["S1"][:, :2] / 10
        mt += r["ST"][:, :2] / 10
    for row in (0, 1):
        for i in range(4):
            if abs(m1[i, row] - TRUE_S1[row][i]) > 0.02 or abs(mt[i, row] - TRUE_ST[row][i]) > 0.02:
                bad.append(f"biased: row {row} group {i}: S1 {m1[i, row]:.3f} ST {mt[i, row]:.3f}")
    return not bad, "; ".join(bad[:4]) or "indices recovered, no bias"


def crafted_chain(V):
    import numpy as np
    from redteam_diagnostics import crafted
    jobs, forms, omega = crafted()
    for i, m in enumerate(sorted(jobs)):                      # S3 differing from S2 for some jobs, so u has an effect
        if jobs[m].get("scenarios") and i % 3 == 0:
            jobs[m]["scenarios"]["S3"] = jobs[m]["scenarios"]["S2"] + 1.5
    return np, V.Chain(np, jobs, forms, omega), jobs




def own_column(ch, jobs, cols):
    """One evaluation re-derived by an own scalar loop over jobs and formations (only the substituted exposures are shared)."""
    import numpy as np
    mod = ch.mod
    (gt, gm, me, st) = cols
    key = ("oit", "ocde_exp", "lift_centile")[st["idx"]]
    sub = mod.exp if key == "oit" else ch.subst[key]
    r = []
    for i, m in enumerate(mod.ids):
        t = mod.t[i]
        exp, aug, ced = float(sub[i]), float(mod.aug[i]), mod.dem["ced"][i]
        if i in me["pick"]:
            ln = [x for x in t["lignes"] if x[1] is not None][me["pick"][i]]
            if key == "oit":
                exp = ln[1]
            aug = ln[2] if ln[2] is not None else aug
            ced = c_norm(ln[3]) if ln[3] is not None else ced
        ia = 100 * (1 - exp * (1 - aug))
        parts = [(v, wv) for v, wv in ((ced, st["wd"][0]), (mod.dem["m2030"][i], st["wd"][1]), (mod.dem["bmo"][i], st["wd"][2]))
                 if v is not None and not (isinstance(v, float) and math.isnan(v))]
        d = sum(v * wv for v, wv in parts) / sum(wv for _, wv in parts)
        sc = jobs[m]["scenarios"]
        r.append((st["wj"][0] * ia + st["wj"][1] * d) / (st["wj"][0] + st["wj"][1])
                 + gt["t"] * (sc["S1"] - sc["S2"]) + gm["u"] * (sc["S3"] - sc["S2"]))
    rows = {}
    for k in range(len(ch.nz_w)):
        rows[int(ch.nz_row[k])] = rows.get(int(ch.nz_row[k]), 0.0) + float(me["wnz"][k]) * r[int(ch.nz_col[k])]
    f = [(st["wf"][0] * rows[int(mod.f_map[x])] + st["wf"][1] * float(mod.div[x])) / (st["wf"][0] + st["wf"][1])
         for x in range(len(mod.f_ids))]
    return np.array(r), np.array(f)


def c_norm(x):
    from suptracker import robustesse as RJ
    return RJ.norm(x, "ced")


@check("HT7 the chain: nominal = re-computation; t, u add S1 - S2, S3 - S2; Dirichlet sums and CV; own scalar columns")
def ht7(c: Ctx):
    np, ch, jobs = crafted_chain(c.V)
    bad = []
    mod = ch.mod
    nom = ch.nominal()
    r0, f0 = ch.evaluate([nom])
    if np.abs(f0[:, 0] - mod.forms(mod.jobs(mod.ia()))).max() > 1e-9:
        bad.append("nominal evaluation differs from the diagnostics' re-computation")
    s = {m: jobs[m]["scenarios"] for m in mod.ids}
    r1, _ = ch.evaluate([[{"t": 1.0}] + nom[1:]])
    if max(abs(r1[i, 0] - r0[i, 0] - (s[m]["S1"] - s[m]["S2"])) for i, m in enumerate(mod.ids)) > 1e-9:
        bad.append("t = 1 does not add S1 - S2")
    r3, _ = ch.evaluate([[nom[0], {"u": 1.0}] + nom[2:]])
    if max(abs(r3[i, 0] - r0[i, 0] - (s[m]["S3"] - s[m]["S2"])) for i, m in enumerate(mod.ids)) > 1e-9:
        bad.append("u = 1 does not add S3 - S2")
    starts = list(ch.row_start) + [len(ch.nz_w)]
    big = [(a, b) for a, b in zip(starts, starts[1:]) if b - a > 1 and ch.nz_alpha[a:b].sum() > 0]
    draws = [ch.sample(2, k)["wnz"] for k in range(1500)]
    for a, b in big[:20]:
        if any(abs(float(d[a:b].sum()) - 1) > 1e-9 for d in draws[:50]):
            bad.append("a Dirichlet draw of an outlet set does not sum to 1")
            break
    if big:
        a, b = big[0]
        j = a + int(np.argmax(ch.nz_w[a:b]))
        xs = [float(d[j]) for d in draws]
        cv = statistics.pstdev(xs) / statistics.mean(xs)
        if abs(cv - c.V.CV) > 0.03:
            bad.append(f"largest outlet weight's CV {cv:.3f}, not {c.V.CV}")
    for k in (0, 5, 17, 40):
        cols = [ch.sample(g, k) for g in range(4)]
        cols[3] = dict(cols[3], idx=k % 3)
        rj, fj = ch.evaluate([cols])
        orj, ofj = own_column(ch, jobs, cols)
        if np.abs(rj[:, 0] - orj).max() > 1e-9 or np.abs(fj[:, 0] - ofj).max() > 1e-9:
            bad.append(f"sample {k}: the chain differs from the own loop")
    return not bad, "; ".join(bad[:4]) or f"{len(mod.ids)} jobs, {len(mod.f_ids)} formations re-derived"


@check("HT8 the class reading: a level alone from 70 % (included), else the two most probable; counts add up")
def ht8(c: Ctx):
    V = c.V
    bad = []
    cases = [([0.7, 0.3, 0, 0, 0], (0,)), ([0.69, 0.31, 0, 0, 0], (0, 1)), ([0.1, 0.2, 0.6, 0.1, 0], (1, 2)),
             ([0, 0, 0.35, 0.3, 0.35], (2, 4)), ([0, 0, 0, 0, 1.0], (4,)), ([0.2, 0.2, 0.2, 0.2, 0.2], (0, 1))]
    for p, want in cases:
        if V.lecture(p) != want:
            bad.append(f"{p}: {V.lecture(p)} not {want}")
    np, ch, _ = crafted_chain(V)
    cl = V.classes(np, ch, n_base=8, n_draws=300)
    if (cl["comptes"].sum(1) != 300).any():
        bad.append("class counts do not add up to the draws")
    if (cl["stocke"] != __import__("suptracker.robustesse_diagnostics", fromlist=["x"]).levels(np, ch.mod.f_stored,
                                                                                         np.sort(ch.mod.f_stored))).any():
        bad.append("the displayed level is not the stored scores' level")
    return not bad, "; ".join(bad[:4]) or "reading rule as frozen"


def block(auc_ok=True, af_ok=True, calc=True, dep=0.4, conf=False):
    return {"version": "rm8", "passerelles": {"validite": {"liees": 18601, "non_liees": 18601, "auc": 0.8384 if auc_ok else 0.6211,
                                                           "echelle": 0.935, "ok": auc_ok},
                                              **({"n_metiers": 1032, "n_formations": 13309, "rho_metiers": 0.0362,
                                                  "rho_formations": -0.0125, "hors_mobilites_mediane": 0.9113} if auc_ok else {})},
            "afflux": {"rho": 0.4511 if af_ok else 0.1734, "n_familles_rho": 70, "ok": af_ok, "couverture": 0.9621, "admis": 660752,
                       "campagne": 2025},
            "sobol": ({"calcule": True, "avec_indice": 13279, "base": 2000, "evaluations": 12000, "graine": 2027,
                       "medianes": {"technologie": {"S1": 0.02, "ST": 0.03}, "macro": {"S1": -0.001, "ST": 0.0},
                                    "mesure": {"S1": 0.003, "ST": 0.41}, "structure": {"S1": 0.5, "ST": 0.62}},
                       "dependantes": dep, "a_confirmer": conf,
                       "classes": {"tirages": 10000, "seul": 0.076, "entre": 0.924, "differe": 0.5132}} if calc else
                      {"calcule": False})}


@check("HT9 method page: sentences follow the stored figures and thresholds; the heaviest group named; never a chance")
def ht9(c: Ctx):
    bad = []

    def page(b):
        c.V.stored = lambda con=None: b
        return text(c.MR.v8_html())
    t = page(block())
    for want in ("0,84 sur 1", "seuil de 0,70", "0,04 pour les métiers", "−0,01 pour les formations", "au moins 91 %",
                 "corrélation de rangs 0,45", "seuil de 0,30", "96 % des 660 752 admis de la campagne 2025",
                 "Structure", "Pour 40 % des formations", "8 % des formations gardent un même niveau au moins 70 %",
                 "92 % sont entre deux niveaux", "Pour 51 %", "la démographie", "2 000 points de base",
                 "Un écart à ce texte", "centrés sur leur moyenne"):
        if want not in t:
            bad.append(f"missing « {want} »")
    if "à confirmer" in t:
        bad.append("« à confirmer » without the flag")
    if "Le groupe qui pèse le plus, en médiane : Structure" not in t:
        bad.append("heaviest group not named as stored")
    b2 = block(); b2["sobol"]["medianes"]["mesure"]["ST"] = 0.9
    if "Le groupe qui pèse le plus, en médiane : Mesure" not in page(b2):
        bad.append("heaviest group does not follow the figures")
    if "ne sont donc pas calculées" not in page(block(auc_ok=False)) or "0,62" not in page(block(auc_ok=False)):
        bad.append("a failed distance test is not said")
    if "ne sont donc pas calculées" in t:
        bad.append("a passed distance test said failed")
    if "L'afflux n'est donc pas classé" not in page(block(af_ok=False)) or "L'afflux n'est donc pas classé" in t:
        bad.append("the afflux verdict does not follow the threshold")
    if "les simulations ne sont pas faites" not in page(block(calc=False)):
        bad.append("an uncomputed simulation is not said")
    if "Pour aucune formation" not in page(block(dep=0)):
        bad.append("no method-dependent formation not said")
    if "à confirmer" not in page(block(conf=True)):
        bad.append("« à confirmer » not said")
    for banned in ("chances", "probabilité d'admission", "vous gagnerez"):
        if banned in t.lower():
            bad.append(f"« {banned} »")
    return not bad, "; ".join(bad[:5]) or "page follows the figures"


@check("HT10 real data: stored block; validity re-derived from the ROME export; afflux centiles; Sobol and class figures")
def ht10(c: Ctx):
    if not c.real:
        return True, "skipped (no --real)"
    import csv
    import io
    import zipfile
    import numpy as np
    from suptracker import robustesse_formation as RF
    from suptracker import robustesse_v8 as V8
    r, d = V8.stored(), V8.stored_detail()
    if not r:
        return True, "no stored block (warehouse built before v8)"
    bad = []
    if r.get("version") != c.V.VERSION or r.get("absent"):
        return False, f"stored block {r.get('version')} / absent {r.get('absent')}"
    zp = RF.DIR / RF.ROME_ZIP
    with zipfile.ZipFile(zp) as z:
        def rows(part):
            name = next(n for n in z.namelist() if part in n)
            return list(csv.DictReader(io.TextIOWrapper(z.open(name), encoding="utf-8-sig")))
        items: dict = {}
        for x in rows("coherence_item"):
            items.setdefault(x["code_rome"], set()).add(x["code_ogr"])
        mob: dict = {}
        for x in rows("rubrique_mobilite"):
            mob.setdefault(x["code_rome"], set()).add(x["code_rome_cible"])
    items = {k: frozenset(v) for k, v in items.items() if v}
    linked = sorted({(a, t) for a, ts in mob.items() for t in ts if a != t and a in items and t in items})
    both = set(linked) | {(t, a) for a, t in linked}
    codes = sorted(items)
    rng = np.random.default_rng(c.V.SEED)
    neg, seen = [], set()
    while len(neg) < len(linked):
        i, j = rng.integers(len(codes), size=2)
        if i == j:
            continue
        p = (codes[i], codes[j])
        if p in both or p in seen:
            continue
        seen.add(p)
        neg.append(p)
    dl = [own_dist(items[a], items[b]) for a, b in linked]
    dn = [own_dist(items[a], items[b]) for a, b in neg]
    sc = [-x for x in dl] + [-x for x in dn]
    rk = own_ranks(sc)
    n1, n0 = len(dl), len(dn)
    auc = (sum(rk[:n1]) - n1 * (n1 + 1) / 2) / (n1 * n0)
    va = r["passerelles"]["validite"]
    if va["liees"] != n1 or abs(va["auc"] - round(auc, 4)) > 1e-9 or abs(va["echelle"] - round(statistics.median(dl), 4)) > 1e-9:
        bad.append(f"validity {va} vs auc {auc:.4f}, scale {statistics.median(dl):.4f}")
    fam = d.get("afflux_familles") or {}
    P = {F: v["pression"] for F, v in fam.items() if v["pression"] is not None}
    keys = sorted(P)
    rk = own_ranks([P[k] for k in keys])
    for k, x in zip(keys, rk):
        if abs(fam[k]["centile"] - round(100 * (x - 0.5) / len(keys), 4)) > 1e-9:
            bad.append(f"afflux centile {k}")
            break
    af = r["afflux"]
    if af["ok"] != (af["rho"] is not None and af["rho"] >= c.V.AFFLUX_RHO_MIN) or not 0 < af["couverture"] <= 1:
        bad.append(f"afflux {af}")
    so = r["sobol"]
    if so.get("calcule"):
        cl = so["classes"]
        if not so["reproduction"]["ok"] or abs(cl["seul"] + cl["entre"] - 1) > 2e-4 or so["evaluations"] != so["base"] * 6:
            bad.append(f"sobol {cl} / {so['evaluations']}")
    from suptracker import methode_robustesse as MR
    t = text(MR.v8_html())
    for want in (MR.fr(va["auc"]), MR._corr(af["rho"])):
        if want not in t:
            bad.append(f"page lacks {want}")
    return not bad, "; ".join(bad[:4]) or f"auc {va['auc']}, rho {af['rho']}, classes {so.get('classes')}"


MUTANTS = [  # (file, name, old, new, checks expected to catch it)
    ("v8", "AUC threshold", "AUC_MIN = 0.70", "AUC_MIN = 0.60", {"HT2"}),
    ("v8", "rho threshold", "AFFLUX_RHO_MIN = 0.30", "AFFLUX_RHO_MIN = 0.20", {"HT2"}),
    ("v8", "level alone at 60 %", "SEUIL_CLASSE = 0.70", "SEUIL_CLASSE = 0.60", {"HT2", "HT8"}),
    ("v8", "ties counted whole", "mean_rank = (i + 1 + j) / 2", "mean_rank = j", {"HT3"}),
    ("v8", "self links paired", "for t in ts if r != t and r in items", "for t in ts if r in items", {"HT3"}),
    ("v8", "scale = mean", "float(np.median(dl))", "float(np.mean(dl))", {"HT3"}),
    ("v8", "regulated destination", "        if code in regl:", "        if False:", {"HT4"}),
    ("v8", "own family counted", "            if F in own:\n                continue\n", "", {"HT4"}),
    ("v8", "largest distance", "d = min(distance(", "d = max(distance(", {"HT4"}),
    ("v8", "listed includes regulated", "for c in cibles - regl)) - own if cibles - regl else set()",
     "for c in cibles)) - own if cibles else set()", {"HT4"}),
    ("v8", "job families counted whole", "share = n * (x / tot) / len(job_fams[m])", "share = n * (x / tot)", {"HT5"}),
    ("v8", "posts not annualised", "(postes[F] * 1000.0 / ANS_POSTES)", "(postes[F] * 1000.0)", {"HT5"}),
    ("v8", "centile offset", "100.0 * (r - 0.5) / n", "100.0 * r / n", {"HT5"}),
    ("v8", "Saltelli first order", "(fb * (fab - fa)).sum(1)", "(fa * (fab - fb)).sum(1)", {"HT6"}),
    ("v8", "Jansen halved once", 'acc["st"] / (2 * n) / Vs', 'acc["st"] / n / Vs', {"HT6"}),
    ("v8", "AB matrix from A", "(Bm[x][g] if g == i else A[x][g])", "(A[x][g] if g == i else Bm[x][g])", {"HT6"}),
    ("v8", "variance floor", "ok = V >= VAR_MIN", "ok = V >= -1", {"HT6"}),
    ("v8", "first order not centred", '"S1": (acc["s1"] - m[None] * acc["d"]) / n / Vs', '"S1": acc["s1"] / n / Vs', {"HT6"}),
    ("v8", "t reads S3", "t * self.d1[:, None] + u * self.d3[:, None]", "t * self.d3[:, None] + u * self.d1[:, None]", {"HT7"}),
    ("v8", "index switch ignored", 'exp[:, b] = self.subst[INDICES[st["idx"]]]', 'exp[:, b] = self.subst["oit"]', {"HT7"}),
    ("v8", "Dirichlet unnormalised", '"wnz": gam / sums[self.nz_row]', '"wnz": gam', {"HT7"}),
    ("v8", "strict threshold", "if p[order[0]] >= seuil:", "if p[order[0]] > seuil:", {"HT8"}),
    ("v8", "convergence snapshot past n_conv", "*([n_conv] if 0 < n_conv < n_base else []), ", "", {"HT6"}),
    ("mr", "AUC verdict inverted", '    elif not va.get("ok"):', '    elif va.get("ok"):', {"HT9"}),
    ("mr", "afflux verdict inverted", '        if af.get("ok"):', '        if not af.get("ok"):', {"HT9"}),
    ("mr", "heaviest group = first", 'big = max(V8.GROUPES, key=lambda g: med[g]["ST"])', "big = V8.GROUPES[0]", {"HT9"}),
    ("mr", "à confirmer never said", 'if so.get("a_confirmer") else "")', 'if False else "")', {"HT9"}),
    ("mr", "section not printed", "{emprunts_html()}\n{v8_html()}", "{emprunts_html()}", {"HT1"}),
    ("build", "not built", "        robustesse_v8.build(con,", "        (lambda *a: None)(con,", {"HT1"}),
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


@check("HT11 mutation test: every seeded bug is caught")
def ht11(c: Ctx):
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
