"""Red team of the T1-p demand module, its competitors, tests and minimum-detectable-effect simulation (pre-registration v5).

    python scripts/redteam_t1p.py [--real]

  TQ1 frozen numbers: every constant of the module is the one pre-registration v5 prints (priors, grids, pseudo-origins,
      NNLS iterations, bootstrap draws, repetitions, seed, kappa grid, 80 % power, 15 % threshold)
  TQ2 module fit = an independent DENSE computation: the marginal likelihood of every grid point (full covariance matrix, no
      Woodbury, no closed-form blocks), its argmax, the posterior mean and covariance x the number of origins
  TQ3 isotonic distributional regression = an independent min-max formula per threshold (weighted, ties pooled); the CDF is
      non-increasing in the score, non-decreasing in the threshold, ends at 1; interpolation between scores, ends outside
  TQ4 CRPS: the exact discrete formula and the normal closed form = numerical integration of (F - 1{y <= z})^2
  TQ5 competitors: the rebuilt reference re-derived from the PUBLISHED formula's constants (robustesse.W_*, robustesse.BOUNDS),
      IA = 100 (1 - FO), the missing BMO renormalised; equal weights = mean of the available terms; higher = more employment
  TQ6 era inputs (real files): Frey and Osborne re-derived by pandas merges (SOC -> ISCO mean, PCT-weighted PCS, Dares FAP86
      probability); Métiers 2022 growth with an own reading of the merged families; NNLS weights at their fixed point
  TQ7 domain-block bootstrap: gain_test = an explicit resampling loop with the same counts; G = 1 - ratio of mean CRPS
  TQ8 simulated process: drift, residual sd and the within-domain correlation re-derived; the Cholesky factor gives back the
      equicorrelation matrix; the power interpolation on crafted curves
  TQ9 the outcome stays shut: this module names no file, never asks the portraits for a year after the origin, and its data
      years end at the origin; real mode: the MDE run is reproducible (same seed, same answer)
  TQ10 mutation test: every seeded bug is caught
  TQ11 the test (v5 5) re-derived on crafted outcomes 2004-2024: the CRPS gains and their bootstrap, Spearman of the predicted
      medians (expanded samples, average ranks), the module's 50 % / 80 % coverage and its 97.5 % intervals, AUC, Brier, PIT,
      deciles, the rule and the verdict (« non concluant » whenever the published MDE says so)
  TQ12 the method page prints the published files as they are, says « non concluant » exactly when the effect does, refuses a
      verdict that disagrees with it; neither the page nor robustesse_t1 imports numpy (absent from the site's requirements);
      real mode: the published result is reproduced exactly, its verdict is the rule's, it names the published effect's digest
"""
from __future__ import annotations

import argparse
import math
import re
import sys
import types
from functools import lru_cache
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from suptracker import robustesse as RJ  # noqa: E402

SRC = {"t1p": ROOT / "suptracker" / "robustesse_t1p.py"}
V5 = ROOT / "docs" / "robustesse" / "preenregistrement-v5.md"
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
        self.P = load(SRC["t1p"], "suptracker.robustesse_t1p_rt", self.src["t1p"])


@lru_cache(maxsize=1)
def real_data():
    from suptracker import robustesse_t1p as P
    d = P.donnees()
    return d, P.entrees(d)


def milliers(n: int) -> str:
    return f"{n:,}".replace(",", " ")


def fr(x: float) -> str:
    return str(x).replace(".", ",")


# ------------------------------------------------------------------------------------------------------------- checks
@check("TQ1 frozen numbers: the module's constants are the ones pre-registration v5 prints")
def tq1(c: Ctx):
    P, doc = c.P, V5.read_text()
    m = [fr(v).rstrip("0").rstrip(",") if v else "0" for v in P.PRIOR_MOY]
    sd = [fr(v) for v in P.PRIOR_ET]
    want = {
        "prior means": "(" + " ; ".join(m) + ")",
        "prior sds": "(" + " ; ".join(sd) + ")",
        "origins": ", ".join(str(o) for o in P.ORIGINES_FICTIVES[:-1]) + f" et {P.ORIGINES_FICTIVES[-1]}",
        "sigma grid": f"σ de {P.GRILLE_SIGMA[0]:.3f} à {P.GRILLE_SIGMA[-1]:.3f} par pas de 0,005".replace(".", ","),
        "tau grid": f"τ de 0 à {P.GRILLE_TAU[-1]:.3f} par pas de 0,005".replace(".", ","),
        "nnls": f"{P.NNLS_ITER:,} mises à jour".replace(",", " "),
        "boot": f"{milliers(P.N_BOOT)} tirages, graine {P.GRAINE}",
        "boot edm": f"{P.N_BOOT_EDM:,} tirages bootstrap par répétition".replace(",", " "),
        "reps": f"**Répétitions :** {milliers(P.N_REP)}, graine {P.GRAINE}",
        "kappa": "{0 ; 0,05 ; 0,10 ; … ; " + f"{P.KAPPAS[-1]:.2f}".replace(".", ",") + "}",
        "power": f"atteint {round(100 * P.PUISSANCE)} %",
        "threshold": f"dépasse un gain de {round(100 * P.SEUIL_NON_CONCLUANT)} %",
    }
    hz = {h: f"{a - h}-{b - h} à {a}-{b}" for h, (a, b) in P.HORIZONS.items() if h != 6}
    want.update({f"horizon {h}": f"h = {h}, de {v}" for h, v in hz.items()})
    want["covid years"] = "{}-{} est publiée à part".format(*P.HORIZONS[6])
    want["bonferroni"] = f"à {fr(P.BONFERRONI[1] - P.BONFERRONI[0])} %"
    want["rank margin"] = "dépasse " + fr(P.MARGE_RANGS).replace("-", "−")
    miss = [k for k, v in want.items() if v not in doc]
    zq = abs(P.Z50 - __import__("statistics").NormalDist().inv_cdf(0.75)) < 1e-12 and abs(
        P.Z80 - __import__("statistics").NormalDist().inv_cdf(0.90)) < 1e-12 and P.BONFERRONI[0] == 100 - P.BONFERRONI[1]
    grid = zq and (np.allclose(np.diff(P.GRILLE_SIGMA), 0.005) and np.allclose(np.diff(P.GRILLE_TAU), 0.005)
            and np.allclose(np.diff(P.KAPPAS), 0.05) and P.GRILLE_TAU[0] == 0 and P.KAPPAS[0] == 0)
    other = (P.H == 4 and P.CONCURRENTS == ("tendance", "metiers2022", "reference", "poids_egaux")
             and P.BORNES == {k: RJ.BOUNDS[k] for k in ("m2030", "bmo")})
    return not miss and grid and other, f"not in v5 {miss}; grids regular {grid}; horizon, competitors, bounds {other}"


def crafted_fit(seed: int = 7):
    rng = np.random.default_rng(seed)
    n, k = 30, 3
    X1 = np.column_stack([np.ones(n), rng.normal(0, 0.04, n), rng.normal(0, 0.03, n), rng.normal(0, 0.2, n), rng.normal(0, 0.1, n)])
    X = np.vstack([X1 + np.column_stack([np.zeros(n), rng.normal(0, 0.01, (n, 4))]) for _ in range(k)])
    dom = np.array([chr(65 + i % 6) for i in range(n)])
    g = np.concatenate([np.array([f"{d}{o}" for d in dom]) for o in range(k)])
    eff = {x: rng.normal(0, 0.05) for x in set(g)}
    y = X @ np.array([-0.01, 0.4, 0.6, -0.08, 0.02]) + np.array([eff[x] for x in g]) + rng.normal(0, 0.07, len(g))
    return X, y, g, k


def dense_fit(P, X, y, g, k):
    Pm = np.diag(P.PRIOR_ET ** 2)
    e0 = y - X @ P.PRIOR_MOY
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
    Ai = np.linalg.inv(A)
    Pi = np.linalg.inv(Pm)
    S = np.linalg.inv(Pi + X.T @ Ai @ X)
    return {"theta": S @ (X.T @ Ai @ y + Pi @ P.PRIOR_MOY), "cov": S * k, "sigma": s, "tau": t}


@check("TQ2 module fit = an independent dense marginal likelihood, argmax and posterior")
def tq2(c: Ctx):
    P = c.P
    X, y, g, k = crafted_fit()
    a, b = P.module_fit(X, y, g, k), dense_fit(P, X, y, g, k)
    ok = (a["sigma"] == b["sigma"] and a["tau"] == b["tau"] and np.allclose(a["theta"], b["theta"], atol=1e-10)
          and np.allclose(a["cov"], b["cov"], atol=1e-12))
    msg = f"crafted: sigma {a['sigma']}/{b['sigma']} tau {a['tau']}/{b['tau']} theta {np.round(a['theta'], 4)}"
    mu, sd = P.module_loi(a, X[:5], h=9)
    mu4, sd4 = P.module_loi(a, X[:5])
    ok_h = np.allclose(mu, mu4 * 9 / 4) and np.allclose(sd ** 2, sd4 ** 2 * 9 / 4) and np.allclose(
        sd4 ** 2, a["sigma"] ** 2 + a["tau"] ** 2 + np.einsum("ij,jk,ik->i", X[:5], a["cov"], X[:5]))
    if c.real:
        d, e = real_data()
        L = np.log(d["Y"])
        Xr, yr, gr, _ = P.empile(L, d["Y"], P.ANNEES, d["domaines"], e)
        ar, br = P.module_fit(Xr, yr, gr), dense_fit(P, Xr, yr, gr, len(P.ORIGINES_FICTIVES))
        ok = ok and ar["sigma"] == br["sigma"] and ar["tau"] == br["tau"] and np.allclose(ar["theta"], br["theta"], atol=1e-9)
        # the design: 4 x own OLS slope, 4 x M, centred F and B (missing B = the mean)
        o = P.ORIGINES_FICTIVES[0]
        yrs = [y_ for y_ in P.ANNEES if y_ <= o]
        sl = np.array([np.polyfit(yrs, L[j, :len(yrs)], 1)[0] for j in range(len(L))])
        n = len(L)
        Bc = np.where(np.isnan(e["B"]), np.nanmean(e["B"]), e["B"]) - np.nanmean(e["B"])
        ok = ok and np.allclose(Xr[:n], np.column_stack([np.ones(n), 4 * sl, 4 * e["M"], e["F"] - e["F"].mean(), Bc]))
        tgt = np.log(d["Y"][:, [o + 3 - 2004, o + 4 - 2004]].mean(1)) - np.log(d["Y"][:, [o - 1 - 2004, o - 2004]].mean(1))
        ok = ok and np.allclose(yr[:n], tgt)
        msg += f"; real: sigma {ar['sigma']} tau {ar['tau']}, {len(yr)} stacked rows"
    return ok and ok_h, msg + f"; horizon scaling {ok_h}"


def minmax_antitone(v, w):
    n = len(w)
    out = np.empty(n)
    for i in range(n):
        best = math.inf
        for j in range(i + 1):
            mx = -math.inf
            for k in range(i, n):
                mx = max(mx, float(np.dot(v[j:k + 1], w[j:k + 1]) / w[j:k + 1].sum()))
            best = min(best, mx)
        out[i] = best
    return out


@check("TQ3 isotonic distributional regression = an independent min-max formula; monotone CDFs; interpolation")
def tq3(c: Ctx):
    P = c.P
    rng = np.random.default_rng(3)
    s = np.round(rng.normal(0, 1, 40), 1)                 # ties on purpose
    y = 0.5 * s + rng.normal(0, 0.7, 40)
    f = P.idr_fit(s, y)
    xs, inv = np.unique(s, return_inverse=True)
    w = np.bincount(inv).astype(float)
    bad = 0
    for jz, z in enumerate(f["z"]):
        v = np.bincount(inv, weights=(y <= z).astype(float)) / w
        own = np.clip(minmax_antitone(v, w), 0, 1)
        bad += not np.allclose(own, f["F"][:, jz], atol=1e-12) and jz < len(f["z"]) - 1
    F = f["F"]
    mono = (np.all(np.diff(F, axis=0) <= 1e-12) and np.all(np.diff(F, axis=1) >= -1e-12) and np.allclose(F[:, -1], 1)
            and np.array_equal(f["z"], np.unique(y)) and np.array_equal(f["x"], xs))
    mid = (xs[2] + xs[3]) / 2
    lam = (mid - xs[2]) / (xs[3] - xs[2])
    interp = (np.allclose(P.idr_loi(f, mid), (1 - lam) * F[2] + lam * F[3]) and np.array_equal(P.idr_loi(f, xs[0] - 5), F[0])
              and np.array_equal(P.idr_loi(f, xs[-1] + 5), F[-1]))
    # another horizon: annualised, deviations from the median x sqrt(4/h), then x h
    z9 = P.idr_horizon(f["z"], F[5], 9)
    za = f["z"] / 4
    med = za[np.argmax(F[5] >= 0.5)]
    hz = np.allclose(z9, (med + (za - med) * math.sqrt(4 / 9)) * 9)
    return bad == 0 and mono and interp and hz, f"thresholds differing {bad}; monotone {mono}; interpolation {interp}; horizon {hz}"


@check("TQ4 CRPS: exact discrete formula and normal closed form = numerical integration")
def tq4(c: Ctx):
    P = c.P
    rng = np.random.default_rng(4)
    z = np.sort(rng.normal(0, 0.1, 25))
    Fc = np.sort(rng.uniform(0, 1, 25))
    Fc[-1] = 1.0
    grid = np.linspace(-1, 1, 400001)
    dz = grid[1] - grid[0]
    bad = []
    for y in (-0.3, 0.0, 0.02, 0.4):
        Fg = np.where(grid < z[0], 0.0, Fc[np.clip(np.searchsorted(z, grid, side="right") - 1, 0, None)])
        num = float(np.sum((Fg - (grid >= y)) ** 2) * dz)
        if abs(num - P.crps_discret(z, Fc, y)) > 2e-5:
            bad.append(("discret", y))
        Phi = 0.5 * (1 + np.array([math.erf(v) for v in (grid - 0.05) / (0.08 * math.sqrt(2))]))
        numn = float(np.sum((Phi - (grid >= y)) ** 2) * dz)
        if abs(numn - float(P.crps_normal(np.array([0.05]), np.array([0.08]), np.array([y]))[0])) > 2e-5:
            bad.append(("normal", y))
    return not bad, f"differing {bad}"


@check("TQ5 competitors: the reference re-derived from the published formula's constants; equal weights; direction")
def tq5(c: Ctx):
    P = c.P
    e = {"F": np.array([0.1, 0.9, 0.5, 0.3]), "p": np.array([0.2, 0.05, 0.7, 0.3]), "B": np.array([0.4, np.nan, 0.9, 0.0]),
         "M": np.array([0.01, -0.02, 0.0, 0.005])}
    T_ = np.array([0.02, -0.01, 0.0, 0.03])
    sc = P.scores(e, T_)

    def nrm(v, key):
        lo, hi = RJ.BOUNDS[key]
        return max(0.0, min(100.0, 100 * (v - lo) / (hi - lo)))
    ref, eq = [], []
    for i in range(4):
        ia = 100 * (1 - e["F"][i] * (1 - 0.0))
        parts = [(nrm(e["p"][i], "m2030"), RJ.W_M2030)] + ([] if np.isnan(e["B"][i]) else [(nrm(e["B"][i], "bmo"), RJ.W_BMO)])
        dem = sum(v * w for v, w in parts) / sum(w for _, w in parts)
        ref.append((RJ.W_IA * ia + RJ.W_DEM * dem) / (RJ.W_IA + RJ.W_DEM))
        terms = [ia, nrm(e["p"][i], "m2030")] + ([] if np.isnan(e["B"][i]) else [nrm(e["B"][i], "bmo")])
        eq.append(sum(terms) / len(terms))
    ok = (np.allclose(sc["reference"], ref) and np.allclose(sc["poids_egaux"], eq) and np.array_equal(sc["tendance"], T_)
          and np.array_equal(sc["metiers2022"], e["M"]) and set(sc) == set(P.CONCURRENTS))
    # direction: the CDF of a higher score lies below (more employment announced)
    f = P.idr_fit(np.array([0.0, 0.0, 1.0, 1.0, 2.0, 2.0]), np.array([0.0, 0.1, 0.2, 0.3, 0.4, 0.5]))
    dirn = np.all(f["F"][-1] <= f["F"][0])
    return ok and dirn, f"reference {np.round(sc['reference'], 2)} vs {np.round(ref, 2)}; equal weights {np.round(eq, 2)}; direction {dirn}"


@check("TQ6 era inputs (real files): Frey and Osborne by pandas merges; Métiers 2022 merges; NNLS at its fixed point")
def tq6(c: Ctx):
    import pandas as pd
    P = c.P
    T = P.T
    d = real_data()[0]
    e = P.entrees(d)
    fo = pd.DataFrame(T.frey_osborne())[["soc", "probabilite"]].astype({"probabilite": float})
    sx = pd.read_excel(T.SOURCES / "ISCO_SOC_Crosswalk.xls", sheet_name="2010 SOC to ISCO-08", header=6, dtype=str)
    sx = sx.rename(columns={"2010 SOC Code": "soc", "ISCO-08 Code": "isco"})[["soc", "isco"]].astype(str)
    sx["soc"], sx["isco"] = sx["soc"].str.strip(), sx["isco"].str.strip()
    sx = sx[sx["isco"].str.fullmatch(r"\d{4}")]
    iscov = sx.merge(fo, on="soc").groupby("isco")["probabilite"].mean().rename("fo").reset_index()
    mp = pd.read_csv(T.SOURCES / "Matrice_PCS_ISCO_pour_programmes.csv", sep=";", dtype=str, encoding="utf-8-sig")
    mp["w"] = pd.to_numeric(mp["PCT"].str.replace(",", "."), errors="coerce")
    mp = mp.dropna(subset=["w"]).merge(iscov, left_on="ISCO4", right_on="isco")
    pcs = (mp.assign(wf=mp["w"] * mp["fo"]).groupby("PCS4")[["wf", "w"]].sum())
    pcs = (pcs["wf"] / pcs["w"]).rename("fp").reset_index()
    t = pd.read_excel(T.SOURCES / "Dares_Table_passage_PCS2020_FAP2021.xlsx", sheet_name="PCS2020_FAP86", dtype={"PCS2020": str})
    t = t.merge(pcs, left_on="PCS2020", right_on="PCS4")
    fam = (t.assign(a=t["proba"] * t["fp"]).groupby("FAP86")[["a", "proba"]].sum())
    own_f = (fam["a"] / fam["proba"]).reindex(d["familles"]).to_numpy()
    ok_f = np.allclose(own_f, e["F"], atol=1e-12, equal_nan=True) and not np.isnan(e["F"]).any()
    # Métiers 2022: own expansion of the merged families
    fr_ = [r for r in T.metiers2022() if r["niveau"] == "famille"]
    # « D0Z-D3Z » names two families (D0Z and D3Z, unqualified); D1Z and D2Z are rows of their own (the printed labels)
    own_map = {}
    for r in fr_:
        for part in r["code"].split("-"):
            if part != "AUTRES":
                own_map.setdefault(part, r["code"])
    for r in fr_:
        if r["code"] != "AUTRES" and "-" not in r["code"]:
            own_map[r["code"]] = r["code"]
    src, x = e["souscodes"], e["x"]
    g = {r["code"]: math.log(r["emploi_2022"] / (r["emploi_2022"] - r["creations_central"])) / 10 for r in fr_}
    gc = np.array([g[own_map.get(s[:3], "AUTRES")] for s in src])
    Pm = np.zeros((len(d["familles"]), len(src)))
    fi, si = {f: i for i, f in enumerate(d["familles"])}, {s: i for i, s in enumerate(src)}
    for a, tt, p in T.bascule():
        Pm[fi[tt], si[a]] += p
    W = Pm * x
    ok_m = np.allclose((W @ gc) / W.sum(1), e["M"], atol=1e-12)
    autres = sorted(s for s in src if s[:3] not in own_map)
    # NNLS fixed point: x >= 0 and x (A'y - A'Ax) ~ 0 relative to x A'y
    b = T.bascule(sheet="FAP2009_FAP228")
    tg = sorted({t_ for _, t_, _ in b})
    ti = {t_: i for i, t_ in enumerate(tg)}
    A = np.zeros((len(tg), len(src)))
    for a, t_, p in b:
        A[ti[t_], si[a]] += p
    emp = d["emploi"]
    yv = np.array([(emp[t_][2014] + emp[t_][2015]) / 2 if {2014, 2015} <= set(emp.get(t_, {})) else np.nan for t_ in tg])
    m = ~np.isnan(yv)
    grad = A[m].T @ yv[m] - A[m].T @ (A[m] @ x)
    kkt = float(np.max(np.abs(x * grad)) / np.max(x * (A[m].T @ yv[m])))
    r2 = 1 - np.sum((yv[m] - A[m] @ x) ** 2) / np.sum((yv[m] - yv[m].mean()) ** 2)
    ok_n = (x >= 0).all() and kkt < 1e-3 and r2 > 0.99
    return ok_f and ok_m and ok_n and autres == ["K0Z20", "K0Z40", "X0Z00", "X0Z01"], (
        f"FO equal {ok_f}; M2022 equal {ok_m}; « Autres » sub-codes {autres}; NNLS kkt {kkt:.1e} R² {r2:.4f}")


@check("TQ7 domain-block bootstrap: gain_test = an explicit resampling loop")
def tq7(c: Ctx):
    P = c.P
    rng = np.random.default_rng(5)
    dom = rng.integers(0, 6, 40)
    cm, ck = rng.uniform(0.02, 0.1, 40), rng.uniform(0.03, 0.12, 40)
    counts = P.comptes_bootstrap(np.random.default_rng(9), 6, 300)
    g, p5 = P.gain_test(cm, ck, dom, counts)
    gb = []
    for row in counts:
        idx = np.concatenate([np.repeat(np.where(dom == k)[0][None, :], int(n), axis=0).ravel() for k, n in enumerate(row)
                              if n > 0])
        gb.append(1 - cm[idx].mean() / ck[idx].mean())
    ok = (abs(g - (1 - cm.mean() / ck.mean())) < 1e-12 and abs(p5 - np.percentile(gb, 5)) < 1e-12
          and (counts.sum(1) == 6).all())
    return ok, f"G {g:.4f}; p5 {p5:.4f} vs {np.percentile(gb, 5):.4f}"


@check("TQ8 simulated process: drift, sd, within-domain correlation, Cholesky; the power interpolation")
def tq8(c: Ctx):
    P = c.P
    rng = np.random.default_rng(6)
    Y = np.exp(np.cumsum(rng.normal(0.01, 0.03, (8, 12)), axis=1) + 10)
    dom = np.array(list("AABBBCCD"))
    g = P._dgp({"Y": Y, "domaines": dom})
    D = np.diff(np.log(Y), axis=1)
    U = D - D.mean(1, keepdims=True)
    pairs = [np.corrcoef(U[i], U[j])[0, 1] for i in range(8) for j in range(i + 1, 8) if dom[i] == dom[j]]
    rho = min(0.95, max(0.0, float(np.mean(pairs))))
    Cm = np.where(dom[:, None] == dom[None, :], rho, 0.0)
    np.fill_diagonal(Cm, 1)
    # a domain whose families move in opposite directions: the mean correlation is negative, clipped to 0
    Yn = np.exp(np.cumsum(np.vstack([rng.normal(0.01, 0.03, (1, 12))] * 2) * np.array([[1], [-1]]), axis=1) + 10)
    gn = P._dgp({"Y": Yn, "domaines": np.array(["A", "A"])})
    ok = (gn["rho"] == 0.0 and np.allclose(g["delta"], D.mean(1)) and np.allclose(g["s"], U.std(1, ddof=1)) and abs(g["rho"] - rho) < 1e-12
          and np.allclose(g["chol"] @ g["chol"].T, Cm))
    p = [0.1, 0.5, 0.7, 0.9, 1.0]
    gm = [0.0, 0.02, 0.04, 0.06, 0.08]
    interp = (abs(P.seuil_puissance(p, gm) - (0.04 + (0.8 - 0.7) / 0.2 * 0.02)) < 1e-12
              and P.seuil_puissance([0.85, 0.9], [0.01, 0.02]) == 0.01 and P.seuil_puissance([0.1, 0.79], [0, 0.1]) is None)
    return ok and interp, f"process {ok} (rho {rho:.3f}); interpolation {interp}"


@check("TQ9 the outcome stays shut; real mode: the MDE run is reproducible")
def tq9(c: Ctx):
    P, src = c.P, c.src["t1p"]
    # the file's name and the reader's constant, built from robustesse_t1 (TP2 there: only it names the file)
    const = "".join(n for n in dir(P.T) if n.startswith("PORTR"))
    names = (getattr(P.T, const).split(" - ")[0], "annee_max", "T." + const)
    calls = re.findall(r"T\.portraits\(([^)]*)\)", src)
    leak = [n for n in names if n in src] + ([f"portraits{calls}"] if sorted(calls) != ["", "ANNEE_FIN"] else [])
    published = P.T.EMPREINTE_EDM
    P.T.EMPREINTE_EDM = None
    try:
        try:
            P.realises(["A0Z"])
            shut = False
        except P.T.PortraitsFermes:
            shut = True
    finally:
        P.T.EMPREINTE_EDM = published
    ok = not leak and shut and P.ANNEES[-1] == P.T.ANNEE_ORIGINE and P.ANNEES[0] == 2004
    msg = f"leaks {leak}; realises refused while shut {shut}; data years {P.ANNEES[0]}-{P.ANNEES[-1]}"
    if c.real:
        d, e = real_data()
        a = P.edm(d, e, n_rep=2, n_boot=100)
        b = P.edm(d, e, n_rep=2, n_boot=100)
        ok = ok and a == b and a["familles"] == 86 and 0 <= a["rho_domaine"] <= 0.95
        msg += f"; reproducible {a == b}; families {a['familles']}; rho {a['rho_domaine']}"
    return ok, msg


def crafted_test(seed: int = 11):
    """30 families in 6 domains, 2004-2024, crafted inputs: enough for the module, the competitors and every measure."""
    rng = np.random.default_rng(seed)
    fam = [f"{chr(65 + i % 6)}{i:02d}" for i in range(30)]
    dom = np.array([f[0] for f in fam])
    years = list(range(2004, 2025))
    drift = rng.normal(0.005, 0.02, 30)
    L = 10 + np.cumsum(drift[:, None] + rng.normal(0, 0.03, (30, len(years))), axis=1)
    annuel = {f: {y: float(np.exp(L[i, j])) for j, y in enumerate(years)} for i, f in enumerate(fam)}
    annuel[fam[3]].pop(2023)                                     # one family not read at h = 9
    n0 = 2015 - 2004 + 1
    d = {"familles": fam, "domaines": dom, "Y": np.exp(L[:, :n0])}
    B = rng.uniform(0.2, 0.7, 30)
    B[[2, 9]] = np.nan
    e = {"M": drift + rng.normal(0, 0.01, 30), "p": rng.uniform(0.1, 0.5, 30), "B": B, "F": rng.uniform(0, 1, 30)}
    e["F"][5] = np.nan
    return d, e, annuel


def own_ranks(v):
    """Average 1-based ranks by plain sorting (ties share their mean rank)."""
    order = sorted(range(len(v)), key=lambda i: v[i])
    r = [0.0] * len(v)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and v[order[j + 1]] == v[order[i]]:
            j += 1
        for k in range(i, j + 1):
            r[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return r


def own_auc(pos, neg):
    return round(sum((p > q) + 0.5 * (p == q) for p in pos for q in neg) / (len(pos) * len(neg)), 4)


def own_spearman(a, b):
    ra, rb = own_ranks(list(a)), own_ranks(list(b))
    if len(set(ra)) < 2 or len(set(rb)) < 2:
        return float("nan")
    return float(np.corrcoef(ra, rb)[0, 1])


@check("TQ11 the test (v5 5) = an independent re-derivation on crafted outcomes: gains, ranks, calibration, published measures")
def tq11(c: Ctx):
    P = c.P
    d, e, annuel = crafted_test()
    nb = 120
    r = P.essai(d, e, n_boot=nb, graine=31, annuel=annuel)
    fam, dom = d["familles"], d["domaines"]
    doms = sorted(set(dom))
    counts = np.random.default_rng(31).multinomial(len(doms), np.full(len(doms), 1 / len(doms)), size=nb)
    L = np.log(d["Y"])
    X, y, g, _ = P.empile(L, d["Y"], P.ANNEES, dom, e)
    fit = P.module_fit(X, y, g)
    T15 = P.pente(L, P.ANNEES, 2015)
    lois = P.lois_concurrents(L, d["Y"], P.ANNEES, dom, e, T15)
    bad = []

    def expand(row, keep):
        return [i for k, n in enumerate(row) for _ in range(int(n)) for i in range(len(fam)) if keep[i] and dom[i] == doms[k]]

    for h, (a, b) in {4: (2018, 2019), 9: (2023, 2024), 6: (2020, 2021)}.items():
        R = r["horizons"][str(h)]
        yv = np.array([math.log((annuel[f].get(a, np.nan) + annuel[f].get(b, np.nan)) / 2)
                       - math.log((annuel[f][2014] + annuel[f][2015]) / 2) for f in fam])
        vu = ~np.isnan(yv)
        mu, sd = P.module_loi(fit, P.design(T15, e), h)
        if R["familles_lues"] != int(vu.sum()) or R["absentes"] != [f for f, v in zip(fam, vu) if not v]:
            bad.append(f"h{h} families read")
        # calibration: an explicit expanded-sample loop, two-sided 97.5 % interval
        for nom, q in (("couverture_50", 0.5), ("couverture_80", 0.8)):
            z = __import__("statistics").NormalDist().inv_cdf(0.5 + q / 2)
            inside = [bool(vu[i] and abs(yv[i] - mu[i]) <= z * sd[i]) for i in range(len(fam))]
            parts = []
            for row in counts:
                idx = expand(row, vu)
                parts.append(sum(inside[i] for i in idx) / len(idx))
            lo, hi = np.percentile(parts, [1.25, 98.75])
            own = sum(inside) / vu.sum()
            if abs(R[nom]["part"] - round(own, 4)) > 1e-9 or abs(R[nom]["intervalle"][0] - lo) > 1e-4 \
                    or abs(R[nom]["intervalle"][1] - hi) > 1e-4 or R[nom]["rejetee"] != (not lo <= q <= hi):
                bad.append(f"h{h} {nom}")
        # the module's own measures
        evt = yv < 0
        pm = np.array([0.5 * (1 + math.erf(-m / s / math.sqrt(2))) for m, s in zip(mu, sd)])
        ii = np.flatnonzero(vu)
        pos, neg = [pm[i] for i in ii if evt[i]], [pm[i] for i in ii if not evt[i]]
        a_ = own_auc(pos, neg)
        pit = [0] * 10
        for i in ii:
            u = 0.5 * (1 + math.erf((yv[i] - mu[i]) / sd[i] / math.sqrt(2)))
            pit[min(9, int(u * 10))] += 1
        srt = sorted(ii, key=lambda i: mu[i])
        dec = [round(float(np.mean([yv[i] for i in grp])), 4) for grp in np.array_split(np.array(srt), 10)]
        M = R["module"]
        if abs(M["auc_recul"] - round(a_, 4)) > 1e-9 or M["pit"] != pit or M["deciles"] != dec \
                or abs(M["spearman"] - round(own_spearman(mu[vu], yv[vu]), 4)) > 1e-9 \
                or abs(M["brier_recul"] - round(float(np.mean((pm[vu] - evt[vu]) ** 2)), 4)) > 1e-9:
            bad.append(f"h{h} module measures")
        cm = P.crps_normal(mu, sd, np.where(vu, yv, 0))
        for k in P.CONCURRENTS:
            zz, Fs = lois[k]
            keep = vu & np.array([F is not None for F in Fs])
            sup = {i: (zz if h == 4 else P.idr_horizon(zz, Fs[i], h)) for i in np.flatnonzero(keep)}
            ck = {i: P.crps_discret(sup[i], Fs[i], float(yv[i])) for i in sup}
            med = {i: float(sup[i][np.argmax(Fs[i] >= 0.5)]) for i in sup}
            gains, diffs = [], []
            for row in counts:
                idx = expand(row, keep)
                gains.append(1 - np.mean([cm[i] for i in idx]) / np.mean([ck[i] for i in idx]))
                diffs.append(own_spearman([mu[i] for i in idx], [yv[i] for i in idx])
                             - own_spearman([med[i] for i in idx], [yv[i] for i in idx]))
            idx = sorted(sup)
            G = 1 - np.mean([cm[i] for i in idx]) / np.mean([ck[i] for i in idx])
            rk = own_spearman([med[i] for i in idx], [yv[i] for i in idx])
            p0 = [float(Fs[i][sup[i] < 0].max()) if (sup[i] < 0).any() else 0.0 for i in idx]
            C = R["concurrents"][k]
            undefined = int(np.isnan(diffs).sum())
            g5, d5 = np.percentile(gains, 5), np.percentile([x for x in diffs if not np.isnan(x)], 5)
            want = {"familles": len(idx), "gain": round(G, 5), "gain_p5": round(g5, 5), "spearman": round(rk, 4),
                    "ecart_rangs_p5": round(d5, 4), "tirages_rangs_indefinis": undefined, "gain_ok": g5 > 0, "rangs_ok": d5 > -0.05,
                    "brier_recul": round(float(np.mean([(p - evt[i]) ** 2 for p, i in zip(p0, idx)])), 4),
                    "auc_recul": own_auc([p0[j] for j, i in enumerate(idx) if evt[i]], [p0[j] for j, i in enumerate(idx) if not evt[i]])}
            got = {x: C[x] for x in want}
            if any((abs(got[x] - want[x]) > 1e-4) if isinstance(want[x], float) else got[x] != want[x] for x in want):
                bad.append(f"h{h} {k} {[x for x in want if got[x] != want[x]]}")
        rule = all(C["gain_ok"] and C["rangs_ok"] for C in R["concurrents"].values()) and not (
            R["couverture_50"]["rejetee"] or R["couverture_80"]["rejetee"])
        if R["regle"] != rule:
            bad.append(f"h{h} rule")
    ok_c = {"gain_ok": True, "rangs_ok": True}
    rules = (P.regle({"concurrents": {"a": ok_c, "b": ok_c}, "calage_ok": True})
             and not P.regle({"concurrents": {"a": ok_c, "b": ok_c}, "calage_ok": False})
             and not P.regle({"concurrents": {"a": ok_c, "b": {**ok_c, "rangs_ok": False}}, "calage_ok": True})
             and not P.regle({"concurrents": {"a": {**ok_c, "gain_ok": False}, "b": ok_c}, "calage_ok": True}))
    v = rules and (P.verdict({"regle_h4": True}, {"non_concluant": True}) == "non concluant"
         and P.verdict({"regle_h4": True}, {"non_concluant": False}) == "réussi"
         and P.verdict({"regle_h4": False}, {"non_concluant": False}) == "raté"
         and P.verdict({"regle_h4": True}, {}) == "non concluant" and r["regle_h4"] == r["horizons"]["4"]["regle"])
    return not bad and v, f"differ {bad[:6]}; verdict rule {v}"


@check("TQ12 the method page prints the published files as they are, says « non concluant » when they do, and stays off numpy")
def tq12(c: Ctx):
    import json as _json
    import tempfile
    from suptracker import methode_robustesse as M
    bad = []
    srcs = {n: (ROOT / "suptracker" / f"{n}.py").read_text() for n in ("methode_robustesse", "robustesse_t1")}
    for n, t in srcs.items():
        if re.search(r"^\s*(import numpy|from numpy|from \. import robustesse_t1p|import .*robustesse_t1p)", t, re.M):
            bad.append(f"{n} imports numpy or the T1-p module")
    comp = {k: {"edm": v, "puissance": pw, "gain_moyen": []} for k, v, pw in
            zip(c.P.CONCURRENTS, (0.081, 0.123, None, 0.05), ([0.3, 0.9], [0.85, 1.0], [0.1, 0.2], [0.8, 0.9]))}
    base = {"familles": 86, "repetitions": 1000, "graine": 2027, "puissance_visee": 0.8, "par_concurrent": comp}
    old = M.T1P_DIR
    try:
        with tempfile.TemporaryDirectory() as d:
            M.T1P_DIR = Path(d)
            if M.t1p_html() != "":
                bad.append("a page without the file")
            for edm, nc in ((0.123, False), (0.181, True), (None, True)):
                (Path(d) / "edm-t1p.json").write_text(_json.dumps({**base, "edm": edm, "non_concluant": nc}))
                h = M.t1p_html()
                if ("non concluant" in h) != nc or "8,1 %" not in h or "jamais atteint" not in h or "pas encore lu" not in h:
                    bad.append(f"edm {edm}")
                zero = re.search(r"le test réussit déjà[^<]*?contre ces concurrents : ([^<]*?)\. Dans", re.sub(r"\s+", " ", h))
                if not zero or zero.group(1) != " et ".join(M.esc(M.T1P_NOMS[k]) for k in ("metiers2022", "poids_egaux")):
                    bad.append(f"edm {edm}: competitors beaten with no skill {zero.group(1) if zero else None}")
            cc = {k: {"gain": 0.02, "gain_p5": -0.01, "ecart_rangs_p5": -0.02, "gain_ok": k == "tendance", "rangs_ok": True}
                  for k in c.P.CONCURRENTS}
            hz = {"concurrents": cc, "couverture_50": {"part": 0.62, "rejetee": True},
                  "couverture_80": {"part": 0.79, "rejetee": False}, "calage_ok": False}
            res = {"horizons": {"4": hz, "9": hz, "6": hz}, "regle_h4": False, "verdict": "réussi"}
            (Path(d) / "t1p-resultat.json").write_text(_json.dumps(res))
            try:
                M.t1p_html()
                bad.append("a « réussi » beside a non-concluant effect was printed")
            except ValueError:
                pass
            (Path(d) / "t1p-resultat.json").write_text(_json.dumps({**res, "verdict": "non concluant"}))
            h = M.t1p_html()
            txt = re.sub(r"\s+", " ", h)
            want = ("<strong>non concluant</strong>", "manquée", "2,0 %", "−1,0 %", "trop larges", "Elle est rejetée",
                    f"mieux que {M.esc(M.T1P_NOMS['tendance'])} :", "Contre « Les métiers en 2022 » seul,")
            if [w for w in want if w not in txt]:
                bad.append(f"result text {[w for w in want if w not in txt]}")
    finally:
        M.T1P_DIR = old
    if c.real and (old / "t1p-resultat.json").exists():
        # the published result: reproducible, its verdict the rule's, the effect it names the published one
        import hashlib
        r = _json.loads((old / "t1p-resultat.json").read_text())
        e = _json.loads((old / "edm-t1p.json").read_text())
        d, e2 = real_data()
        again = _json.loads(_json.dumps(c.P.essai(d, e2)))
        same = {k: v for k, v in r.items() if k not in ("verdict", "edm_empreinte")} == again
        if not same or r["verdict"] != c.P.verdict(r, e) or r["edm_empreinte"] != hashlib.sha256(
                (old / "edm-t1p.json").read_bytes()).hexdigest() or r["edm_empreinte"] != c.P.T.EMPREINTE_EDM:
            bad.append(f"published result: reproduced {same}, verdict {r['verdict']}")
    return not bad, f"wrong {bad}"


MUTANTS = [
    ("t1p", "prior mean of the trend", "PRIOR_MOY = np.array([0.0, 0.5, 0.5, 0.0, 0.0])",
     "PRIOR_MOY = np.array([0.0, 1.0, 0.5, 0.0, 0.0])", {"TQ1"}),
    ("t1p", "sigma grid shorter", "for i in range(37))   # 0.020 .. 0.200", "for i in range(30))   # 0.020 .. 0.200", {"TQ1"}),
    ("t1p", "covariance not inflated", '"cov": Sig * n_origines', '"cov": Sig', {"TQ2"}),
    ("t1p", "domain effect ignored in A^-1", "        out[m] -= c * Z[m].sum(0)\n", "", {"TQ2"}),
    ("t1p", "logdet without the domain term", "np.log1p(n * t2 / s2)", "0 * np.log1p(n * t2 / s2)", {"TQ2"}),
    ("t1p", "horizon scales the sd linearly", "np.sqrt(var * h / H)", "np.sqrt(var) * h / H", {"TQ2"}),
    ("t1p", "PAVA wrong direction", "while len(vals) > 1 and vals[-2] > vals[-1]:", "while len(vals) > 1 and vals[-2] < vals[-1]:",
     {"TQ3"}),
    ("t1p", "ties not pooled by weight", "    w = np.bincount(inv).astype(float)\n", "    w = np.ones(len(xs))\n", {"TQ3"}),
    ("t1p", "nearest end swapped", "    if score <= xs[0]:\n        return F[0]", "    if score <= xs[0]:\n        return F[-1]", {"TQ3"}),
    ("t1p", "horizon without the square root", "math.sqrt(H / h)", "(H / h)", {"TQ3"}),
    ("t1p", "CRPS pair term doubled", "return a - 0.5 * b", "return a - b", {"TQ4"}),
    ("t1p", "normal CRPS constant", "2 * phi - 1 / math.sqrt(math.pi)", "2 * phi - 1 / math.pi", {"TQ4"}),
    ("t1p", "reference 50/50", "ref = (0.35 * ia + 0.25 * dem) / 0.6", "ref = (0.5 * ia + 0.5 * dem)", {"TQ5"}),
    ("t1p", "missing BMO as zero", "dem = np.where(np.isnan(b), m, (0.3 * m + 0.2 * np.nan_to_num(b)) / 0.5)",
     "dem = (0.3 * m + 0.2 * np.nan_to_num(b)) / 0.5", {"TQ5"}),
    ("t1p", "IA not reversed", "ia = 100 * (1 - e[\"F\"])", "ia = 100 * e[\"F\"]", {"TQ5"}),
    ("t1p", "PCT ignored", "pcs[r[\"PCS4\"]][0] += w * iscov[r[\"ISCO4\"]]\n                pcs[r[\"PCS4\"]][1] += w",
     "pcs[r[\"PCS4\"]][0] += iscov[r[\"ISCO4\"]]\n                pcs[r[\"PCS4\"]][1] += 1", {"TQ6"}),
    ("t1p", "merged pair lost", 'if "-" in r["code"] and code[:3] in r["code"].split("-"):', 'if False:', {"TQ6"}),
    ("t1p", "merged pair read as a range, before the own rows",
     '    for r in familles:\n        if code[:3] == r["code"]:\n            return r["code"]\n    for r in familles:\n        if "-" in r["code"] and code[:3] in r["code"].split("-"):',
     '    for r in familles:\n        if "-" in r["code"] and r["code"][:2] <= code[:2] <= r["code"][4:6]:\n            return r["code"]\n    for r in familles:\n        if code[:3] == r["code"]:', {"TQ6"}),
    ("t1p", "NNLS stopped early", "NNLS_ITER = 20000 ", "NNLS_ITER = 20 ", {"TQ1", "TQ6"}),
    ("t1p", "bootstrap median", "np.percentile(gb, 5)", "np.percentile(gb, 50)", {"TQ7"}),
    ("t1p", "gain as a difference", "    g = 1 - sm.sum() / sk.sum()", "    g = (sk.sum() - sm.sum()) / sm.sum()", {"TQ7"}),
    ("t1p", "correlation not clipped", "rho = float(min(0.95, max(0.0, np.mean(pairs))))", "rho = float(np.mean(pairs))", {"TQ8"}),
    ("t1p", "power interpolation from the next point", "return float(gm[i - 1] + (PUISSANCE - p[i - 1])",
     "return float(gm[i] + (PUISSANCE - p[i - 1])", {"TQ8"}),
    ("t1p", "50 % interval as 80 %", "Z50 = 0.6744897501960817", "Z50 = 1.2815515655446004", {"TQ1", "TQ11"}),
    ("t1p", "calibration at 95 %", "BONFERRONI = (1.25, 98.75)", "BONFERRONI = (2.5, 97.5)", {"TQ1", "TQ11"}),
    ("t1p", "rank margin zero", "MARGE_RANGS = -0.05", "MARGE_RANGS = 0.0", {"TQ1", "TQ11"}),
    ("t1p", "secondary horizon years", "9: (2023, 2024)", "9: (2022, 2023)", {"TQ1", "TQ11"}),
    ("t1p", "base from the origin only", "(annuel[c].get(o - 1, np.nan) + annuel[c].get(o, np.nan)) / 2",
     "annuel[c].get(o, np.nan)", {"TQ11"}),
    ("t1p", "ranks unweighted in the bootstrap", "    ra, rb = rangs_ponderes(a, w), rangs_ponderes(b, w)",
     "    ra, rb = rangs_ponderes(a, np.ones(len(w))), rangs_ponderes(b, np.ones(len(w)))", {"TQ11"}),
    ("t1p", "ties ranked by order", "    r[o] = avant[inv] + (wg[inv] + 1) / 2", "    r[o] = np.cumsum(w[o])", {"TQ11"}),
    ("t1p", "other horizon not rescaled", "(z if h == H else idr_horizon(z, Fs[i], h))", "z", {"TQ11"}),
    ("t1p", "calibration left out of the rule", 'for v in res["concurrents"].values()) and res["calage_ok"]',
     'for v in res["concurrents"].values())', {"TQ11"}),
    ("t1p", "AUC ties counted whole", "+ 0.5 * (pos[:, None] == neg[None, :]).sum()", "+ (pos[:, None] == neg[None, :]).sum()",
     {"TQ11"}),
    ("t1p", "undefined rank draws kept as zero", "            diffs = diffs[~np.isnan(diffs)]", "            diffs = np.nan_to_num(diffs)",
     {"TQ11"}),
    ("t1p", "verdict ignores the MDE", '    if edm_publie.get("non_concluant", True):', "    if False:", {"TQ11"}),
    ("t1p", "realises unguarded", "    for y, c, _l, v in T.portraits(ANNEE_FIN):", "    for y, c, _l, v in T.portraits():", {"TQ9"}),
    ("t1p", "outcome opened", "    rows = T.portraits()", "    rows = T.portraits(annee_max=2019)", {"TQ9"}),
]


@check("TQ10 mutation test: every seeded bug is caught")
def tq10(c: Ctx):
    missed = []
    for key, name, old, new, expect in MUTANTS:
        if c.src[key].count(old) != 1:
            missed.append(f"{name}: anchor found {c.src[key].count(old)} times")
            continue
        try:
            res = run(False, {**c.src, key: c.src[key].replace(old, new)}, only=expect)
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
        if tag == "TQ10" and src is not None:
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
