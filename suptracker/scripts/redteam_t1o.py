"""Red team of the backtest T1-p at the origin 2012 (pre-registration v8 section 4, v9; EXPLORATORY).

    python scripts/redteam_t1o.py [--real]

  TO1 frozen numbers: the module's constants are the ones v8 section 4 prints (pseudo-origins 2007 and 2008, priors of the three
      terms, h = 4 from 2011-2012 to 2015-2016, covariance x 2, three competitors, 10,000 draws, seed 2027) and v5's grids
  TO2 module = an independent DENSE computation with the three-term prior (full covariance, no Woodbury); with v5's prior it is
      `robustesse_t1p.module_fit` itself; the design is (1, 4T, 4M); the predictive law adds sigma^2 + tau^2 + x'Sigma x
  TO3 era inputs (real files): M and p re-derived from the frozen CSV of « Les métiers en 2020 » by an own reading (csv module,
      base = 2020 employment minus creations 2010-2020, growth over ten years, the pair « D0Z-D3Z »), passed to the families by
      plain loops over v5's sub-code weights; every family has both
  TO4 competitors: the reference is p normalised like « Les métiers en 2030 »; each competitor's isotonic law is fitted on the
      2007 and 2008 pseudo-origins only (own stacking)
  TO5 the outcome stays shut while fitting: data, module, competitors and the minimum detectable effect ask the portraits for no
      year after 2012 (the 2014-2015 sub-code weights come from v5's frozen reading, said by v9); changing 2013-2016 changes no
      fitted law; the test script refuses to run before the published effect's digest is set
  TO6 the 2015 side of the pooled bootstrap (real files): the per-family CRPS rebuilt by the frozen 2015 code have exactly the
      published means of `t1p-resultat.json`
  TO7 the pooled bootstrap of 2012 and 2015 = an explicit resampling loop (each drawn domain brings its families at BOTH origins)
  TO8 the test (v5 5 at h = 4) re-derived on crafted outcomes: target, coverage and its 97.5 % interval, CRPS gains and their 5th
      percentile, rank differences, the rule; the verdict is « non concluant » whenever the published effect says so
  TO9 the minimum detectable effect: reproducible (same seed, same answer), the largest of the three competitors' thresholds,
      « non concluant » above 15 % or when one is never reached
  TO10 the published files (real): the effect's digest is the module's; the result names it, is reproduced exactly, and its
      verdict is the rule's
  TO11 mutation test: every seeded bug is caught
  TO12 the method page prints the published files as they are, says « exploratoire », refuses a « réussi » beside a
      non-concluant effect, and imports neither numpy nor the 2012 module
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import re
import sys
import types
from functools import lru_cache
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from suptracker import robustesse_t1 as T  # noqa: E402
from suptracker import robustesse_t1p as P  # noqa: E402

SRC = {"t1o": ROOT / "suptracker" / "robustesse_t1o.py"}
V8 = ROOT / "docs" / "robustesse" / "preenregistrement-v8.md"
V9 = ROOT / "docs" / "robustesse" / "preenregistrement-v9.md"
DOCS = ROOT / "docs" / "robustesse"
EDM_FILE = DOCS / "edm-t1o-2012.json"
RES_FILE = DOCS / "t1o-2012-resultat.json"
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
        self.O = load(SRC["t1o"], "suptracker.robustesse_t1o_rt", self.src["t1o"])


@lru_cache(maxsize=1)
def p_donnees():
    return P.donnees()


def section4() -> str:
    t = V8.read_text()
    return t[t.index("## 4."):t.index("## 5.")]


def fr(x) -> str:
    return str(x).replace(".", ",")


# ------------------------------------------------------------------------------------------------------------- checks
@check("TO1 frozen numbers: the constants are the ones v8 section 4 prints")
def to1(c: Ctx):
    O, s4 = c.O, re.sub(r"\s+", " ", section4())
    m = ["0" if v == 0 else fr(v) for v in O.PRIOR_MOY]
    want = {
        "prior means": "moyennes (" + " ; ".join(m) + ")",
        "prior sds": "écarts-types (" + " ; ".join(fr(v) for v in O.PRIOR_ET) + ")",
        "origins": f"origines fictives {O.ORIGINES_FICTIVES[0]} et {O.ORIGINES_FICTIVES[1]}",
        "covariance": f"la covariance multipliée par {len(O.ORIGINES_FICTIVES)}",
        "horizon": f"h = {O.H}, de {O.ORIGINE - 1}-{O.ORIGINE} à {O.FIN[0]}-{O.FIN[1]}",
        "draws": f"{O.N_BOOT:,}".replace(",", " ") + f" tirages, graine {O.GRAINE}",
        "design": "x(j) = (1 ; 4 × T(j) ; 4 × M(j))",
    }
    miss = [k for k, v in want.items() if v not in s4]
    other = (O.ORIGINE == 2012 and O.CONCURRENTS == ("tendance", "metiers2020", "reference") and O.N_BOOT == P.N_BOOT == 10000
             and O.GRAINE == P.GRAINE == 2027 and O.N_REP == P.N_REP and O.ANNEES == tuple(range(2004, 2013))
             and O.COMMUNS_2015 == {"tendance": "tendance", "metiers2020": "metiers2022", "reference": "reference"}
             and "Poids égaux » se confond avec la référence" in s4 and "exploratoire" in s4)
    return not miss and other, f"not in v8 section 4 {miss}; origin, competitors, draws, seed {other}"


def crafted_fit(seed: int = 7, k: int = 2, ncol: int = 3):
    rng = np.random.default_rng(seed)
    n = 30
    X1 = np.column_stack([np.ones(n)] + [rng.normal(0, 0.05, n) for _ in range(ncol - 1)])
    X = np.vstack([X1 + np.column_stack([np.zeros(n), rng.normal(0, 0.01, (n, ncol - 1))]) for _ in range(k)])
    dom = np.array([chr(65 + i % 6) for i in range(n)])
    g = np.concatenate([np.array([f"{d}{o}" for d in dom]) for o in range(k)])
    eff = {x: rng.normal(0, 0.05) for x in set(g)}
    beta = np.array([-0.01, 0.4, 0.6, -0.08, 0.02])[:ncol]
    y = X @ beta + np.array([eff[x] for x in g]) + rng.normal(0, 0.07, len(g))
    return X, y, g, k


def dense_fit(moy, et, X, y, g, k):
    Pm = np.diag(et ** 2)
    e0 = y - X @ moy
    best = None
    for s in P.GRILLE_SIGMA:
        for t in P.GRILLE_TAU:
            A = np.where(g[:, None] == g[None, :], t * t, 0.0) + s * s * np.eye(len(g))
            V = A + X @ Pm @ X.T
            _, ld = np.linalg.slogdet(V)
            ll = -0.5 * (ld + e0 @ np.linalg.solve(V, e0))
            if best is None or ll > best[0] + 1e-12:
                best = (ll, s, t)
    _, s, t = best
    A = np.where(g[:, None] == g[None, :], t * t, 0.0) + s * s * np.eye(len(g))
    Ai, Pi = np.linalg.inv(A), np.linalg.inv(Pm)
    S = np.linalg.inv(Pi + X.T @ Ai @ X)
    return {"theta": S @ (X.T @ Ai @ y + Pi @ moy), "cov": S * k, "sigma": s, "tau": t}


@check("TO2 module = an independent dense fit with the three-term prior; = robustesse_t1p's with v5's prior; design; law")
def to2(c: Ctx):
    O, bad = c.O, []
    for seed in (7, 19):
        X, y, g, k = crafted_fit(seed)
        a, b = O.module_fit(X, y, g), dense_fit(O.PRIOR_MOY, O.PRIOR_ET, X, y, g, k)
        if not (a["sigma"] == b["sigma"] and a["tau"] == b["tau"] and np.allclose(a["theta"], b["theta"], atol=1e-9)
                and np.allclose(a["cov"], b["cov"], atol=1e-11)):
            bad.append(f"dense {seed}")
        X5, y5, g5, k5 = crafted_fit(seed, k=3, ncol=5)
        a5 = O.module_fit(X5, y5, g5, n_origines=3, prior_moy=P.PRIOR_MOY, prior_et=P.PRIOR_ET)
        p5 = P.module_fit(X5, y5, g5)
        if not (a5["sigma"] == p5["sigma"] and a5["tau"] == p5["tau"] and np.allclose(a5["theta"], p5["theta"], atol=1e-12)
                and np.allclose(a5["cov"], p5["cov"], atol=1e-13)):
            bad.append(f"v5 prior {seed}")
    T_ = np.array([0.01, -0.02, 0.0])
    e = {"M": np.array([0.005, 0.0, -0.01])}
    D = O.design(T_, e)
    if D.shape != (3, 3) or not np.allclose(D, np.column_stack([np.ones(3), 4 * T_, 4 * e["M"]])):
        bad.append("design")
    X, y, g, k = crafted_fit(5)
    f = O.module_fit(X, y, g)
    mu, sd = O.module_loi(f, X[:4])
    own = [math.sqrt(f["sigma"] ** 2 + f["tau"] ** 2 + float(x @ f["cov"] @ x)) for x in X[:4]]
    if not (np.allclose(mu, X[:4] @ f["theta"]) and np.allclose(sd, own)):
        bad.append("predictive law")
    return not bad, f"differ {bad}"


def own_m2020():
    rows = list(csv.DictReader(open(T.M2020_CSV, encoding="utf-8")))
    out = {}
    for r in rows:
        if r["niveau"] != "famille":
            continue
        e20, cr, po = float(r["emploi_2020"]), float(r["creations_2010_2020"]), float(r["postes_2010_2020"])
        base = e20 - cr
        out[r["code"]] = (math.log(e20 / base) / 10, po / base)
    return out


def own_family(code: str, fams) -> str:
    if code[:3] in fams:
        return code[:3]
    for f in fams:
        if "-" in f and code[:3] in f.split("-"):
            return f
    return "AUTRES"


@check("TO3 era inputs (real files): M and p from an own reading of « Les métiers en 2020 », passed by plain loops")
def to3(c: Ctx):
    if not c.real:
        return True, "skipped (real files)"
    O = c.O
    d = O.donnees(O.ORIGINE)
    e = O.entrees(d)
    m20 = own_m2020()
    src, x = P.poids_souscodes(p_donnees()["emploi"])
    fam = d["familles"]
    acc = {f: [0.0, 0.0, 0.0] for f in fam}
    for a, t, p in T.bascule():
        i = src.index(a)
        g, pp = m20[own_family(a, m20)]
        w = p * float(x[i])
        if w > 0:
            acc[t][0] += w * g
            acc[t][1] += w * pp
            acc[t][2] += w
    M = np.array([acc[f][0] / acc[f][2] for f in fam])
    pv = np.array([acc[f][1] / acc[f][2] for f in fam])
    ok = (len(fam) == 86 and np.allclose(e["M"], M, atol=1e-12) and np.allclose(e["p"], pv, atol=1e-12)
          and not np.isnan(e["M"]).any() and not np.isnan(e["p"]).any() and len(m20) == 83)
    return ok, (f"families {len(fam)}; M equal {np.allclose(e['M'], M, atol=1e-12)}; p equal "
                f"{np.allclose(e['p'], pv, atol=1e-12)}; rows read {len(m20)}; M {e['M'].min():.4f}..{e['M'].max():.4f}")


def crafted(seed: int = 11, n: int = 30):
    """30 families in 6 domains, employment 2004-2016, crafted M and p."""
    rng = np.random.default_rng(seed)
    fam = [f"{chr(65 + i % 6)}{i:02d}" for i in range(n)]
    years = list(range(2004, 2017))
    drift = rng.normal(0.005, 0.02, n)
    L = 10 + np.cumsum(drift[:, None] + rng.normal(0, 0.03, (n, len(years))), axis=1)
    annuel = {f: {y: float(np.exp(L[i, j])) for j, y in enumerate(years)} for i, f in enumerate(fam)}
    annuel[fam[3]].pop(2016)                                    # one family not read
    d = {"familles": fam, "domaines": np.array([f[0] for f in fam]), "Y": np.exp(L[:, :9]), "annees": tuple(range(2004, 2013))}
    e = {"M": drift + rng.normal(0, 0.01, n), "p": rng.uniform(0.1, 0.5, n)}
    return d, e, annuel


@check("TO4 competitors: the reference is p normalised like Métiers 2030; laws fitted on the 2007 and 2008 stack only")
def to4(c: Ctx):
    O = c.O
    d, e, _ = crafted()
    L, Y, dom = np.log(d["Y"]), d["Y"], d["domaines"]
    T12 = P.pente(L, O.ANNEES, 2012)
    sc = O.scores(e, T12)
    lo, hi = P.BORNES["m2030"]
    ref = np.clip(100 * (e["p"] - lo) / (hi - lo), 0, 100)
    bad = []
    if not (np.allclose(sc["reference"], ref) and np.allclose(sc["metiers2020"], e["M"]) and np.allclose(sc["tendance"], T12)
            and set(sc) == set(O.CONCURRENTS)):
        bad.append("scores")
    lois = O.lois_concurrents(L, Y, O.ANNEES, dom, e, T12)
    ys, Ts = [], []
    for o in (2007, 2008):
        ii = [k for k, yy in enumerate(O.ANNEES) if yy <= o]
        t = np.array([O.ANNEES[k] for k in ii], float)
        t -= t.mean()
        Z = L[:, ii]
        Ts.append((Z - Z.mean(1, keepdims=True)) @ t / (t @ t))
        col = {yy: k for k, yy in enumerate(O.ANNEES)}
        ys.append(np.log((Y[:, col[o + 3]] + Y[:, col[o + 4]]) / 2) - np.log((Y[:, col[o - 1]] + Y[:, col[o]]) / 2))
    y = np.concatenate(ys)
    for k in O.CONCURRENTS:
        train = np.concatenate([O.scores(e, Ts[0])[k], O.scores(e, Ts[1])[k]])
        f = P.idr_fit(train, y)
        z, Fs = lois[k]
        if not (np.array_equal(z, f["z"]) and all(np.allclose(F, P.idr_loi(f, v)) for F, v in zip(Fs, sc[k]))):
            bad.append(k)
    return not bad, f"differ {bad}"


@check("TO5 the outcome stays shut while fitting; changing 2013-2016 changes nothing; the test waits for the effect's digest")
def to5(c: Ctx):
    O, bad = c.O, []
    d, e, _ = crafted()
    a = O.ajuste(d, e)
    d2 = dict(d, Y=np.column_stack([d["Y"], d["Y"][:, -4:] * 3.0]))
    b = O.ajuste(d2, e)
    if not (np.allclose(a["mu"], b["mu"]) and np.allclose(a["sd"], b["sd"])
            and all(np.array_equal(a["lois"][k][0], b["lois"][k][0]) for k in O.CONCURRENTS)):
        bad.append("fit reads years after 2012")
    asked = []
    if c.real:
        cached = p_donnees()
        real_portraits = T.portraits

        def spy(annee_max=None, *a_, **k_):
            asked.append(annee_max)
            return real_portraits(annee_max, *a_, **k_)
        old_pd = P.donnees
        try:
            T.portraits = spy
            P.donnees = lambda *a_, **k_: cached        # v9 2: the 2014-2015 weights come from v5's frozen reading
            dd = O.donnees(O.ORIGINE)
            ee = O.entrees(dd)
            O.edm(dd, ee, n_rep=1, n_boot=20)
            O.edm(n_rep=1, n_boot=20)
        finally:
            T.portraits, P.donnees = real_portraits, old_pd
        if any(v is None or v > O.ORIGINE for v in asked) or not asked:
            bad.append(f"portraits asked for {sorted(set(map(str, asked)))}")
    s = (ROOT / "scripts" / "t1o_essai.py").read_text()
    if "O.EMPREINTE_EDM" not in s or "sha256" not in s or "refus" not in s.lower() and "return 1" not in s:
        bad.append("t1o_essai.py does not wait for the digest")
    return not bad, f"wrong {bad}; years asked {sorted(set(map(str, asked)))}"


@check("TO6 the 2015 side (real files): per-family CRPS rebuilt with the published means")
def to6(c: Ctx):
    if not c.real:
        return True, "skipped (real files)"
    O = c.O
    c15, dom15, fam15 = O.crps_2015()
    pub = json.loads((DOCS / "t1p-resultat.json").read_text())["horizons"]["4"]
    want = {"module": pub["module"]["crps_moyen"]}
    want.update({k12: pub["concurrents"][k15]["crps_moyen"] for k12, k15 in O.COMMUNS_2015.items()})
    got = {k: round(float(np.nanmean(v)), 5) for k, v in c15.items()}
    n_ok = {k: int((~np.isnan(v)).sum()) for k, v in c15.items()}
    n_pub = {"module": pub["familles_lues"]}
    n_pub.update({k12: pub["concurrents"][k15]["familles"] for k12, k15 in O.COMMUNS_2015.items()})
    return got == want and n_ok == n_pub and len(fam15) == 86, f"means {got} vs published {want}; families {n_ok} vs {n_pub}"


def expand_dom(row, doms):
    return [doms[k] for k, n in enumerate(row) for _ in range(int(n))]


@check("TO7 pooled 2012 + 2015 bootstrap = an explicit resampling loop with both origins per drawn domain")
def to7(c: Ctx):
    O = c.O
    rng = np.random.default_rng(3)
    doms = list("ABCDEF")
    dom12 = np.array([doms[i % 6] for i in range(24)])
    dom15 = np.array([doms[(i * 5) % 6] for i in range(30)])
    mk = lambda n: {k: rng.uniform(0.02, 0.1, n) for k in ("module",) + O.CONCURRENTS}  # noqa: E731
    c12, c15 = mk(24), mk(30)
    c12["tendance"][2] = np.nan
    c15["reference"][[1, 7]] = np.nan
    c15["module"][4] = np.nan
    comptes = np.random.default_rng(5).multinomial(6, np.full(6, 1 / 6), size=200).astype(float)
    r = O.reunion(c12, dom12, c15, dom15, comptes, doms)
    bad = []
    for k in O.CONCURRENTS:
        pairs = [(c12["module"][i], c12[k][i], dom12[i]) for i in range(24)] + \
                [(c15["module"][i], c15[k][i], dom15[i]) for i in range(30)]
        pairs = [p for p in pairs if not (math.isnan(p[0]) or math.isnan(p[1]))]
        G = 1 - sum(p[0] for p in pairs) / sum(p[1] for p in pairs)
        gs = []
        for row in comptes:
            sm = sk = 0.0
            for dd in expand_dom(row, doms):
                sm += sum(p[0] for p in pairs if p[2] == dd)
                sk += sum(p[1] for p in pairs if p[2] == dd)
            gs.append(1 - sm / sk)
        if abs(r[k]["gain"] - round(G, 5)) > 1e-9 or abs(r[k]["gain_p5"] - round(float(np.percentile(gs, 5)), 5)) > 1e-9 \
                or r[k]["gain_intervalle_90"] != [round(float(v), 5) for v in np.percentile(gs, (5, 95))]:
            bad.append(k)
    return not bad, f"differ {bad}"


def own_spearman(a, b):
    def ranks(v):
        order = sorted(range(len(v)), key=lambda i: v[i])
        r, i = [0.0] * len(v), 0
        while i < len(order):
            j = i
            while j + 1 < len(order) and v[order[j + 1]] == v[order[i]]:
                j += 1
            for q in range(i, j + 1):
                r[order[q]] = (i + j) / 2 + 1
            i = j + 1
        return r
    ra, rb = ranks(list(a)), ranks(list(b))
    if len(set(ra)) < 2 or len(set(rb)) < 2:
        return float("nan")
    return float(np.corrcoef(ra, rb)[0, 1])


@check("TO8 the test (v5 5 at h = 4) re-derived on crafted outcomes; the verdict follows the published effect")
def to8(c: Ctx):
    O = c.O
    d, e, annuel = crafted()
    nb = 80
    r = O.essai(d, e, n_boot=nb, graine=31, annuel=annuel, avec_2015=False)
    R = r["h4"]
    fam, dom = d["familles"], d["domaines"]
    doms = sorted(set(dom))
    counts = np.random.default_rng(31).multinomial(len(doms), np.full(len(doms), 1 / len(doms)), size=nb)
    a = O.ajuste(d, e)
    mu, sd = a["mu"], a["sd"]
    yv = np.array([math.log((annuel[f].get(2015, np.nan) + annuel[f].get(2016, np.nan)) / 2)
                   - math.log((annuel[f][2011] + annuel[f][2012]) / 2) for f in fam])
    vu = ~np.isnan(yv)
    bad = []
    if R["familles_lues"] != int(vu.sum()) or R["absentes"] != [f for f, v in zip(fam, vu) if not v] or R["annees"] != [2015, 2016]:
        bad.append("families read")

    def expand(row, keep):
        return [i for k, n in enumerate(row) for _ in range(int(n)) for i in range(len(fam)) if keep[i] and dom[i] == doms[k]]

    for nom, q in (("couverture_50", 0.5), ("couverture_80", 0.8)):
        z = __import__("statistics").NormalDist().inv_cdf(0.5 + q / 2)
        inside = [bool(vu[i] and abs(yv[i] - mu[i]) <= z * sd[i]) for i in range(len(fam))]
        parts = [sum(inside[i] for i in idx) / len(idx) for idx in (expand(row, vu) for row in counts)]
        lo, hi = np.percentile(parts, [1.25, 98.75])
        if abs(R[nom]["part"] - round(sum(inside) / vu.sum(), 4)) > 1e-9 or abs(R[nom]["intervalle"][0] - lo) > 1e-4 \
                or abs(R[nom]["intervalle"][1] - hi) > 1e-4 or R[nom]["rejetee"] != (not lo <= q <= hi):
            bad.append(nom)
    cm = P.crps_normal(mu, sd, np.where(vu, yv, 0))
    for k in O.CONCURRENTS:
        zz, Fs = a["lois"][k]
        keep = vu & np.array([F is not None for F in Fs])
        ii = list(np.flatnonzero(keep))
        ck = {i: P.crps_discret(zz, Fs[i], float(yv[i])) for i in ii}
        med = {i: float(zz[np.argmax(Fs[i] >= 0.5)]) for i in ii}
        gains, diffs = [], []
        for row in counts:
            idx = expand(row, keep)
            gains.append(1 - np.mean([cm[i] for i in idx]) / np.mean([ck[i] for i in idx]))
            diffs.append(own_spearman([mu[i] for i in idx], [yv[i] for i in idx])
                         - own_spearman([med[i] for i in idx], [yv[i] for i in idx]))
        G = 1 - np.mean([cm[i] for i in ii]) / np.mean([ck[i] for i in ii])
        g5 = float(np.percentile(gains, 5))
        d5 = float(np.percentile([x for x in diffs if not np.isnan(x)], 5))
        C = R["concurrents"][k]
        want = {"familles": len(ii), "gain": round(G, 5), "gain_p5": round(g5, 5), "ecart_rangs_p5": round(d5, 4),
                "gain_ok": g5 > 0, "rangs_ok": d5 > -0.05}
        if any((abs(C[x] - want[x]) > 1e-4) if isinstance(want[x], float) else C[x] != want[x] for x in want):
            bad.append(f"{k} {[x for x in want if C[x] != want[x]]}")
    rule = all(C["gain_ok"] and C["rangs_ok"] for C in R["concurrents"].values()) and not (
        R["couverture_50"]["rejetee"] or R["couverture_80"]["rejetee"])
    if R["regle"] != rule or r["statut"] != "exploratoire":
        bad.append("rule or status")
    v = (O.verdict({"h4": {"regle": True}}, {"non_concluant": True}) == "non concluant"
         and O.verdict({"h4": {"regle": True}}, {"non_concluant": False}) == "réussi"
         and O.verdict({"h4": {"regle": False}}, {"non_concluant": False}) == "raté"
         and O.verdict({"h4": {"regle": True}}, {}) == "non concluant")
    return not bad and v, f"differ {bad[:6]}; verdict rule {v}"


@check("TO9 minimum detectable effect: the largest threshold of the three; « non concluant » rule; reproducible (real)")
def to9(c: Ctx):
    O, bad = c.O, []
    calls = []

    def fake_seuil(p, gm):
        calls.append(1)
        return [0.04, 0.12, 0.07][len(calls) - 1] if len(calls) <= 3 else None
    old = P.seuil_puissance
    d, e, _ = crafted()
    try:
        P.seuil_puissance = fake_seuil
        r = O.edm(d, e, n_rep=1, n_boot=20)
        calls.clear()
        P.seuil_puissance = lambda p, gm: (calls.append(1), [0.04, 0.12, 0.17][len(calls) - 1])[1]
        r2 = O.edm(d, e, n_rep=1, n_boot=20)
        calls.clear()
        P.seuil_puissance = lambda p, gm: (calls.append(1), [0.04, None, 0.07][len(calls) - 1])[1]
        r3 = O.edm(d, e, n_rep=1, n_boot=20)
    finally:
        P.seuil_puissance = old
    if not (r["edm"] == 0.12 and r["non_concluant"] is False and r2["edm"] == 0.17 and r2["non_concluant"] is True
            and r3["edm"] is None and r3["non_concluant"] is True and set(r["par_concurrent"]) == set(O.CONCURRENTS)):
        bad.append(f"threshold rule {r['edm']} {r2['edm']} {r3['edm']}")
    a, b = O.edm(d, e, n_rep=2, n_boot=30), O.edm(d, e, n_rep=2, n_boot=30)
    if a != b:
        bad.append("not reproducible")
    return not bad, f"wrong {bad}"


@check("TO10 published files (real): digests chain; the result is reproduced exactly; its verdict is the rule's")
def to10(c: Ctx):
    if not c.real:
        return True, "skipped (real files)"
    O, bad = c.O, []
    if EDM_FILE.exists():
        dg = hashlib.sha256(EDM_FILE.read_bytes()).hexdigest()
        if O.EMPREINTE_EDM not in (None, dg):
            bad.append("module digest differs from the published effect")
    elif O.EMPREINTE_EDM is not None:
        bad.append("a digest without its file")
    if RES_FILE.exists():
        r = json.loads(RES_FILE.read_text())
        e = json.loads(EDM_FILE.read_text())
        again = json.loads(json.dumps(O.essai()))
        same = {k: v for k, v in r.items() if k not in ("verdict", "edm_empreinte")} == again
        if not same or r["verdict"] != O.verdict(r, e) or r["edm_empreinte"] != O.EMPREINTE_EDM:
            bad.append(f"published result: reproduced {same}, verdict {r['verdict']}")
    return not bad, f"wrong {bad}; effect published {EDM_FILE.exists()}, result published {RES_FILE.exists()}"


@check("TO12 the method page prints the files as they are, says « exploratoire », refuses a verdict against the effect")
def to12(c: Ctx):
    import tempfile
    from suptracker import methode_robustesse as M
    bad = []
    t = (ROOT / "suptracker" / "methode_robustesse.py").read_text()
    if re.search(r"^\s*(import numpy|from numpy|.*robustesse_t1o)", t, re.M):
        bad.append("the page imports numpy or the 2012 module")
    comp = {k: {"edm": v, "puissance": pw, "gain_moyen": []} for k, v, pw in
            zip(c.O.CONCURRENTS, (0.081, 0.123, 0.05), ([0.3, 0.9], [0.85, 1.0], [0.1, 0.9]))}
    base = {"familles": 86, "repetitions": 1000, "graine": 2027, "puissance_visee": 0.8, "par_concurrent": comp}
    old = M.T1P_DIR
    try:
        with tempfile.TemporaryDirectory() as d:
            M.T1P_DIR = Path(d)
            if M.t1o_html() != "":
                bad.append("a section without the file")
            for edm, nc in ((0.123, False), (0.181, True), (None, True)):
                (Path(d) / "edm-t1o-2012.json").write_text(json.dumps({**base, "edm": edm, "non_concluant": nc}))
                h = re.sub(r"\s+", " ", M.t1o_html())
                if ("ne peut pas trancher" in h or "non concluant de toute façon" in h) != nc or "8,1 %" not in h \
                        or "exploratoire" not in h or "pas encore calculé" not in h or "« Les métiers en 2020 » seul" not in h:
                    bad.append(f"edm {edm}")
            cc = {k: {"gain": 0.02, "gain_p5": -0.01, "gain_ok": k == "tendance", "rangs_ok": True} for k in c.O.CONCURRENTS}
            h4 = {"concurrents": cc, "couverture_50": {"part": 0.62, "rejetee": True},
                  "couverture_80": {"part": 0.79, "rejetee": False}, "calage_ok": False, "regle": False}
            ru = {k: {"gain": 0.03, "gain_p5": 0.004} for k in c.O.CONCURRENTS}
            res = {"h4": h4, "verdict": "réussi", "reunion_2012_2015": ru}
            (Path(d) / "t1o-2012-resultat.json").write_text(json.dumps(res))
            try:
                M.t1o_html()
                bad.append("a « réussi » beside a non-concluant effect was printed")
            except ValueError:
                pass
            (Path(d) / "t1o-2012-resultat.json").write_text(json.dumps({**res, "verdict": "non concluant"}))
            txt = re.sub(r"\s+", " ", M.t1o_html())
            want = ("<strong>non concluant</strong> (exploratoire)", "manquée", "2,0 %", "−1,0 %", "trop larges",
                    "Elle est rejetée", "Les origines 2012 et 2015 réunies", "3,0 %", "0,4 %", "sans verdict")
            if [w for w in want if w not in txt]:
                bad.append(f"result text {[w for w in want if w not in txt]}")
    finally:
        M.T1P_DIR = old
    if "{t1o_html()}" not in t:
        bad.append("the section is not on the page")
    return not bad, f"wrong {bad}"


MUTANTS = [
    ("t1o", "prior mean of the trend", "PRIOR_MOY = np.array([0.0, 0.5, 0.5])", "PRIOR_MOY = np.array([0.0, 1.0, 0.5])", {"TO1"}),
    ("t1o", "pseudo-origins", "ORIGINES_FICTIVES = (2007, 2008)", "ORIGINES_FICTIVES = (2006, 2008)", {"TO1", "TO4"}),
    ("t1o", "outcome years shifted", "FIN = (ORIGINE + H - 1, ORIGINE + H)", "FIN = (ORIGINE + H, ORIGINE + H + 1)", {"TO1", "TO8"}),
    ("t1o", "covariance not inflated", '"cov": Sig * n_origines', '"cov": Sig', {"TO2"}),
    ("t1o", "prior mean left out of theta", "th = Sig @ (X.T @ Aiy + Pinv @ prior_moy)", "th = Sig @ (X.T @ Aiy)", {"TO2"}),
    ("t1o", "M not scaled by 4", '4 * T_, 4 * e["M"]])', '4 * T_, e["M"]])', {"TO2"}),
    ("t1o", "law without the parameter uncertainty", 'fit["tau"] ** 2 + np.einsum("ij,jk,ik->i", X, fit["cov"], X)',
     'fit["tau"] ** 2', {"TO2"}),
    ("t1o", "base = 2020 employment", 'base = {r["code"]: r["emploi_2020"] - r["creations_2010_2020"] for r in fr}',
     'base = {r["code"]: r["emploi_2020"] for r in fr}', {"TO3"}),
    ("t1o", "growth over eight years", '/ base[r["code"]]) / 10 for r in fr}', '/ base[r["code"]]) / 8 for r in fr}', {"TO3"}),
    ("t1o", "posts over 2020 employment", 'p = {r["code"]: r["postes_2010_2020"] / base[r["code"]] for r in fr}',
     'p = {r["code"]: r["postes_2010_2020"] / r["emploi_2020"] for r in fr}', {"TO3"}),
    ("t1o", "reference on BMO bounds", '"reference": P.norm(e["p"], "m2030")}', '"reference": P.norm(e["p"], "bmo")}', {"TO4"}),
    ("t1o", "competitors' laws see one pseudo-origin twice",
     "sc_train = np.concatenate([scores(e, Ts[i * n:(i + 1) * n])[k] for i in range(len(ORIGINES_FICTIVES))])",
     "sc_train = np.concatenate([scores(e, Ts[0:n])[k] for i in range(len(ORIGINES_FICTIVES))])", {"TO4"}),
    ("t1o", "effect opens the outcome", "    d = d or donnees(ORIGINE)\n    e = e or entrees(d)\n    g = P._dgp",
     "    d = d or donnees(FIN[1])\n    e = e or entrees(d)\n    g = P._dgp", {"TO5"}),
    ("t1o", "2015 merged with poids égaux", '"metiers2020": "metiers2022", "reference"', '"metiers2020": "poids_egaux", "reference"',
     {"TO1", "TO6"}),
    ("t1o", "pooled bootstrap without 2015", "for c, ii in ((c12, i12), (c15, i15)):", "for c, ii in ((c12, i12),):", {"TO7"}),
    ("t1o", "pooled 5th percentile as a median", '"gain_p5": round(float(np.percentile(gb, 5)), 5),\n                  "gain_intervalle_90"',
     '"gain_p5": round(float(np.percentile(gb, 50)), 5),\n                  "gain_intervalle_90"', {"TO7"}),
    ("t1o", "base from the origin only",
     "- np.log(np.array([(annuel[c].get(o - 1, np.nan) + annuel[c].get(o, np.nan)) / 2 for c in fam])))\n    res, crps",
     "- np.log(np.array([annuel[c].get(o, np.nan) for c in fam])))\n    res, crps", {"TO8"}),
    ("t1o", "80 % interval as 50 %", '("couverture_80", P.Z80)', '("couverture_80", P.Z50)', {"TO8"}),
    ("t1o", "rank margin zero", '"rangs_ok": float(np.percentile(diffs, 5)) > P.MARGE_RANGS',
     '"rangs_ok": float(np.percentile(diffs, 5)) > 0', {"TO8"}),
    ("t1o", "gain as a difference", "        g, g5 = P.gain_test(cm[ok], ck, di, comptes)\n        sm",
     "        g, g5 = P.gain_test(cm[ok], ck, di, comptes)\n        g = float(ck.mean() - cm[ok].mean())\n        sm", {"TO8"}),
    ("t1o", "verdict ignores the effect", '    if edm_publie.get("non_concluant", True):', "    if False:", {"TO8"}),
    ("t1o", "effect = the smallest threshold", "total = None if any(v is None for v in vals) else max(vals)",
     "total = None if any(v is None for v in vals) else min(vals)", {"TO9"}),
    ("t1o", "effect ignores an unreached threshold", "total = None if any(v is None for v in vals) else max(vals)",
     "total = max((v for v in vals if v is not None), default=None)", {"TO9"}),
    ("t1o", "15 % threshold ignored", '"non_concluant": total is None or total > P.SEUIL_NON_CONCLUANT}',
     '"non_concluant": total is None}', {"TO9"}),
]


REAL_ONLY = {"effect opens the outcome"}       # caught by TO5's watch on the portraits, which reads the real files


@check("TO11 mutation test: every seeded bug is caught")
def to11(c: Ctx):
    missed = []
    for key, name, old, new, expect in MUTANTS:
        if c.src[key].count(old) != 1:
            missed.append(f"{name}: anchor found {c.src[key].count(old)} times")
            continue
        if not c.real and (expect <= {"TO3", "TO6"} or name in REAL_ONLY):
            continue                                    # real-file checks only
        try:
            res = run(c.real, {**c.src, key: c.src[key].replace(old, new)}, only=expect)
        except Exception:  # noqa: BLE001 — a mutant that breaks the import is caught
            continue
        if all(ok for _, ok, _ in res):
            missed.append(name)
    return not missed, f"{len(MUTANTS) - len(missed)}/{len(MUTANTS)} caught; missed {missed}"


def run(real: bool = False, src: dict | None = None, only: set | None = None) -> list[tuple[str, bool, str]]:
    c = Ctx(real, src)
    out = []
    for fn in CHECKS:
        tag = fn.check_name.split()[0]
        if only and tag not in only:
            continue
        if tag in ("TO11", "TO10") and src is not None:
            continue
        try:
            ok, msg = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, msg = False, f"crash: {type(e).__name__}: {e}"
        out.append((fn.check_name, ok, msg))
    return out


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
