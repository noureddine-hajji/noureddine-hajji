"""Robustesse 2035, backtest T1-p: the demand module, its competitors, the tests and the minimum detectable effect, exactly as
pre-registration v5 freezes them (`docs/robustesse/preenregistrement-v5.md`, SHA-256 in `methode_robustesse.PREENREGISTREMENT`).

- `donnees()`: the 86 FAP86 families (the portraits' « ENS » total row out), their domain, employment 2004-2015 (through
  `robustesse_t1.portraits`, the only door: no year after the origin while `EMPREINTE_EDM` is unset).
- `entrees()`: the era inputs per family (v5 2): Métiers 2022 central growth and posts-to-fill share, BMO 2015 difficult share,
  Frey and Osborne through SOC -> ISCO -> PCS 2020 -> FAP86; sub-code weights by multiplicative NNLS on the 2014-2015 FAP228 employment.
- `module_fit` / `module_loi`: v5 3 (prior, pseudo-origins 2009-2011, sigma and tau on the frozen grid by marginal likelihood,
  posterior covariance x 3, normal predictive law scaled by h / 4).
- `idr_fit` / `idr_loi`: isotonic distributional regression (v5 4.2), the competitors' laws (discrete, on the training targets).
- `scores()`: the four competitors' scores (v5 4.1; « Cedefop seul » is not built).
- `gain_test`: the CRPS gain and its domain-block bootstrap (v5 5).
- `edm()`: the simulation of the minimum detectable effect (v5 6). Written once to `docs/robustesse/edm-t1p.json` by
  `scripts/t1_edm.py`; its SHA-256 goes into `robustesse_t1.EMPREINTE_EDM`, which only then opens the years after 2015.

Nothing a student reads uses this module. Red team `scripts/redteam_t1p.py`.
"""
from __future__ import annotations

import collections
import csv
import math

import numpy as np

from suptracker import robustesse_t1 as T

VERSION = "t1-1"
ANNEES = tuple(range(2004, T.ANNEE_ORIGINE + 1))
ORIGINES_FICTIVES = (2009, 2010, 2011)                  # v5 3.4
H = 4                                                   # v5 3.1: principal horizon, 2014-2015 -> 2018-2019
PRIOR_MOY = np.array([0.0, 0.5, 0.5, 0.0, 0.0])        # v5 3.3: (1, 4T, 4M, F - F̄, B - B̄)
PRIOR_ET = np.array([0.03, 0.3, 0.3, 0.05, 0.05])
GRILLE_SIGMA = tuple(round(0.020 + 0.005 * i, 3) for i in range(37))   # 0.020 .. 0.200
GRILLE_TAU = tuple(round(0.005 * i, 3) for i in range(21))             # 0 .. 0.100
NNLS_ITER = 20000                                      # v5 2.2
BORNES = {"m2030": (0.0, 0.60), "bmo": (0.0, 1.0)}      # v5 4.1 = robustesse.BOUNDS
N_BOOT = 10000                                          # v5 5
N_BOOT_EDM = 1000                                       # v5 6
N_REP = 1000
GRAINE = 2027
KAPPAS = tuple(round(0.05 * i, 2) for i in range(13))   # 0 .. 0.60
PUISSANCE = 0.80
SEUIL_NON_CONCLUANT = T.SEUIL_NON_CONCLUANT              # stdlib side: the method page reads it without numpy
CONCURRENTS = ("tendance", "metiers2022", "reference", "poids_egaux")


# -------------------------------------------------------------------------------------------------------------- data
def donnees() -> dict:
    """86 families (three-character FAP-2021 codes, « ENS » out), domains, employment 2004..origin, and the detailed rows."""
    rows = T.portraits()
    emp = collections.defaultdict(dict)
    for y, c, _l, v in rows:
        emp[c][y] = v
    fam = sorted(c for c in emp if len(c) == 3 and c != "ENS")
    Y = np.array([[emp[c][y] for y in ANNEES] for c in fam], dtype=float)
    return {"familles": fam, "domaines": np.array([c[0] for c in fam]), "Y": Y, "emploi": emp}


def poids_souscodes(emp: dict) -> tuple[list[str], np.ndarray]:
    """v5 2.2: x(c) per FAP-2009 sub-code by multiplicative NNLS on the 2014-2015 FAP228 employment."""
    b = T.bascule(sheet="FAP2009_FAP228")
    src = sorted({a for a, _, _ in b})
    tg = sorted({t for _, t, _ in b})
    si, ti = {s: i for i, s in enumerate(src)}, {t: i for i, t in enumerate(tg)}
    A = np.zeros((len(tg), len(src)))
    for a, t, p in b:
        A[ti[t], si[a]] += p
    y = np.array([(emp[t][2014] + emp[t][2015]) / 2 if 2014 in emp.get(t, {}) and 2015 in emp.get(t, {}) else np.nan
                  for t in tg])
    ok = ~np.isnan(y)
    Ao, yo = A[ok], y[ok]
    x = np.full(len(src), yo.sum() / len(src))
    aty = Ao.T @ yo
    for _ in range(NNLS_ITER):
        x *= aty / np.maximum(Ao.T @ (Ao @ x), 1e-12)
    return src, x


def _famille_m2022(code: str, familles: list[dict]) -> str:
    """v5 2.3: a FAP-2009 sub-code's Tableau B family: its first three characters, else a published merge of TWO families
    (« D0Z-D3Z » = D0Z and D3Z, the unqualified workers; D1Z and D2Z have rows of their own), else « Autres »."""
    for r in familles:
        if code[:3] == r["code"]:
            return r["code"]
    for r in familles:
        if "-" in r["code"] and code[:3] in r["code"].split("-"):
            return r["code"]
    return "AUTRES"


def _fo_familles(fam: list[str]) -> np.ndarray:
    """v5 2.3: Frey and Osborne -> ISCO-08 (mean of linked SOC) -> PCS 2020 (PCT-weighted, « ns » out) -> FAP86 (probability)."""
    import pandas as pd   # the crosswalk workbooks; pipeline-only dependency
    fo = {r["soc"]: float(r["probabilite"]) for r in T.frey_osborne()}
    sx = pd.read_excel(T.SOURCES / "ISCO_SOC_Crosswalk.xls", sheet_name="2010 SOC to ISCO-08", header=6, dtype=str)
    isco = collections.defaultdict(list)
    for s, i in zip(sx["2010 SOC Code"], sx["ISCO-08 Code"]):
        s, i = str(s).strip(), str(i).strip()
        if s in fo and i.isdigit() and len(i) == 4:
            isco[i].append(fo[s])
    iscov = {i: sum(v) / len(v) for i, v in isco.items()}
    pcs = collections.defaultdict(lambda: [0.0, 0.0])
    with open(T.SOURCES / "Matrice_PCS_ISCO_pour_programmes.csv", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f, delimiter=";"):
            try:
                w = float(r["PCT"].replace(",", "."))
            except ValueError:
                continue
            if r["ISCO4"] in iscov:
                pcs[r["PCS4"]][0] += w * iscov[r["ISCO4"]]
                pcs[r["PCS4"]][1] += w
    pcsv = {k: a / b for k, (a, b) in pcs.items() if b > 0}
    d = pd.read_excel(T.SOURCES / "Dares_Table_passage_PCS2020_FAP2021.xlsx", sheet_name="PCS2020_FAP86", dtype={"PCS2020": str})
    acc = collections.defaultdict(lambda: [0.0, 0.0])
    for p, f, w in zip(d["PCS2020"], d["FAP86"], d["proba"]):
        if str(p) in pcsv:
            acc[str(f)][0] += float(w) * pcsv[str(p)]
            acc[str(f)][1] += float(w)
    return np.array([acc[c][0] / acc[c][1] if acc[c][1] > 0 else np.nan for c in fam])


def entrees(d: dict) -> dict:
    """The era inputs per family (v5 2.3): M (growth), p (posts share), B (difficult share), F (Frey and Osborne)."""
    fam = d["familles"]
    src, x = poids_souscodes(d["emploi"])
    si = {s: i for i, s in enumerate(src)}
    fi = {c: i for i, c in enumerate(fam)}
    P = np.zeros((len(fam), len(src)))
    for a, t, p in T.bascule():
        P[fi[t], si[a]] += p
    W = P * x

    def spread(vals: dict) -> np.ndarray:
        v = np.array([vals.get(s, np.nan) for s in src])
        m = ~np.isnan(v)
        den = W[:, m].sum(1)
        return np.where(den > 0, (W[:, m] * v[m]).sum(1) / np.where(den > 0, den, 1.0), np.nan)

    fr = [r for r in T.metiers2022() if r["niveau"] == "famille"]
    g = {r["code"]: math.log(r["emploi_2022"] / (r["emploi_2022"] - r["creations_central"])) / 10 for r in fr}
    p = {r["code"]: r["postes_central"] / (r["emploi_2022"] - r["creations_central"]) for r in fr}
    of = {s: _famille_m2022(s, fr) for s in src}
    bmo = {r["metier"]: r for r in T.bmo2015()}
    bd = {s: float(bmo[s]["difficiles"]) / float(bmo[s]["projets"]) for s in src if s in bmo and float(bmo[s]["projets"]) > 0}
    return {"M": spread({s: g[of[s]] for s in src}), "p": spread({s: p[of[s]] for s in src}), "B": spread(bd),
            "F": _fo_familles(fam), "souscodes": src, "x": x}


# ------------------------------------------------------------------------------------------------------- shared pieces
def pente(L: np.ndarray, annees: tuple, o: int) -> np.ndarray:
    """OLS slope of ln employment on the year, 2004..o, per family (rows of L, columns = `annees`)."""
    ii = [k for k, y in enumerate(annees) if y <= o]
    t = np.array([annees[k] for k in ii], dtype=float)
    t = t - t.mean()
    Z = L[:, ii]
    return (Z - Z.mean(1, keepdims=True)) @ t / (t @ t)


def moy2(Y: np.ndarray, annees: tuple, a: int, b: int) -> np.ndarray:
    return np.log((Y[:, annees.index(a)] + Y[:, annees.index(b)]) / 2)


def cible(Y: np.ndarray, annees: tuple, o: int, h: int = H) -> np.ndarray:
    """v5 3.4: ln mean(o + h - 1, o + h) - ln mean(o - 1, o)."""
    return moy2(Y, annees, o + h - 1, o + h) - moy2(Y, annees, o - 1, o)


def centre(v: np.ndarray) -> np.ndarray:
    m = np.nanmean(v)
    return np.where(np.isnan(v), 0.0, v - m)


def design(T_: np.ndarray, e: dict) -> np.ndarray:
    return np.column_stack([np.ones(len(T_)), 4 * T_, 4 * e["M"], centre(e["F"]), centre(e["B"])])


# ---------------------------------------------------------------------------------------------------- the module (v5 3)
def _ainv(Z: np.ndarray, groupes: np.ndarray, s2: float, t2: float) -> np.ndarray:
    """A^-1 Z for A = blockdiag over groups of s2 I + t2 J (closed form)."""
    out = Z / s2
    for g in np.unique(groupes):
        m = groupes == g
        n = m.sum()
        c = t2 / (s2 * (s2 + n * t2))
        out[m] -= c * Z[m].sum(0)
    return out


def _logdet_a(groupes: np.ndarray, s2: float, t2: float) -> float:
    _, n = np.unique(groupes, return_counts=True)
    return float(np.sum(n * math.log(s2) + np.log1p(n * t2 / s2)))


def module_fit(X: np.ndarray, y: np.ndarray, groupes: np.ndarray, n_origines: int = len(ORIGINES_FICTIVES)) -> dict:
    """v5 3.4: sigma and tau maximise the marginal likelihood (theta integrated) on the frozen grid; theta's normal posterior,
    its covariance x the number of stacked origins. `groupes` = domain x origin labels (a domain effect per origin)."""
    Pinv = np.diag(1 / PRIOR_ET ** 2)
    ld_p = float(np.sum(np.log(PRIOR_ET ** 2)))
    e0 = y - X @ PRIOR_MOY
    best = None
    for s in GRILLE_SIGMA:
        for t in GRILLE_TAU:
            s2, t2 = s * s, t * t
            AiX = _ainv(X.copy(), groupes, s2, t2)
            Aie = _ainv(e0[:, None].copy(), groupes, s2, t2)[:, 0]
            K = Pinv + X.T @ AiX
            sign, ld_k = np.linalg.slogdet(K)
            q = e0 @ Aie - (X.T @ Aie) @ np.linalg.solve(K, X.T @ Aie)
            ll = -0.5 * (_logdet_a(groupes, s2, t2) + ld_p + ld_k + q)
            if best is None or ll > best[0] + 1e-12:
                best = (ll, s, t)
    _, s, t = best
    s2, t2 = s * s, t * t
    AiX = _ainv(X.copy(), groupes, s2, t2)
    Aiy = _ainv(y[:, None].copy(), groupes, s2, t2)[:, 0]
    Sig = np.linalg.inv(Pinv + X.T @ AiX)
    th = Sig @ (X.T @ Aiy + Pinv @ PRIOR_MOY)
    return {"theta": th, "cov": Sig * n_origines, "sigma": s, "tau": t}


def module_loi(fit: dict, X: np.ndarray, h: int = H) -> tuple[np.ndarray, np.ndarray]:
    """v5 3.5: normal law, mean x'theta and variance sigma^2 + tau^2 + x'Sigma x, both x h / 4."""
    mu = X @ fit["theta"]
    var = fit["sigma"] ** 2 + fit["tau"] ** 2 + np.einsum("ij,jk,ik->i", X, fit["cov"], X)
    return mu * h / H, np.sqrt(var * h / H)


def empile(L: np.ndarray, Y: np.ndarray, annees: tuple, dom: np.ndarray, e: dict, origines=ORIGINES_FICTIVES):
    """The stacked pseudo-origins: design rows, targets, groups (domain x origin), and each origin's trend."""
    Xs, ys, gs, Ts = [], [], [], []
    for o in origines:
        T_ = pente(L, annees, o)
        Xs.append(design(T_, e))
        ys.append(cible(Y, annees, o))
        gs.append(np.array([f"{d}{o}" for d in dom]))
        Ts.append(T_)
    return np.vstack(Xs), np.concatenate(ys), np.concatenate(gs), np.concatenate(Ts)


# ----------------------------------------------------------------------------------------- the competitors (v5 4)
def norm(v: np.ndarray, cle: str) -> np.ndarray:
    lo, hi = BORNES[cle]
    return np.clip(100 * (v - lo) / (hi - lo), 0, 100)


def scores(e: dict, T_: np.ndarray) -> dict:
    """v5 4.1: higher = more employment announced. « Cedefop seul » is not built."""
    ia = 100 * (1 - e["F"])
    m, b = norm(e["p"], "m2030"), norm(e["B"], "bmo")
    dem = np.where(np.isnan(b), m, (0.3 * m + 0.2 * np.nan_to_num(b)) / 0.5)
    ref = (0.35 * ia + 0.25 * dem) / 0.6
    terms = np.column_stack([ia, m, b])
    eq = np.nanmean(terms, axis=1)
    return {"tendance": T_, "metiers2022": e["M"], "reference": ref, "poids_egaux": eq}


def _pava_croissant(v: list[float], w: list[float]) -> list[float]:
    """Weighted isotonic (non-decreasing) least-squares fit by pool-adjacent-violators."""
    vals, wts, cnt = [], [], []
    for x, ww in zip(v, w):
        vals.append(x)
        wts.append(ww)
        cnt.append(1)
        while len(vals) > 1 and vals[-2] > vals[-1]:
            ww2 = wts[-2] + wts[-1]
            vals[-2] = (vals[-2] * wts[-2] + vals[-1] * wts[-1]) / ww2
            wts[-2] = ww2
            cnt[-2] += cnt[-1]
            vals.pop(), wts.pop(), cnt.pop()
    out = []
    for x, c in zip(vals, cnt):
        out.extend([x] * c)
    return out


def _antitone(v: np.ndarray, w: np.ndarray) -> np.ndarray:
    """Weighted antitonic (non-increasing) fit of each column of v over rows in increasing score order."""
    wl = list(w[::-1])
    out = np.empty_like(v)
    for c in range(v.shape[1]):
        out[:, c] = _pava_croissant(list(v[::-1, c]), wl)[::-1]
    return out


def idr_fit(score: np.ndarray, y: np.ndarray) -> dict:
    """v5 4.2: for each threshold z among the targets, F(z | score) = antitonic fit of 1{y <= z} over the sorted scores, ties
    pooled. Returns the distinct scores, the support (distinct targets) and the CDF table (scores x support)."""
    ok = ~np.isnan(score)
    s, yy = score[ok], y[ok]
    xs, inv = np.unique(s, return_inverse=True)
    z = np.unique(yy)
    w = np.bincount(inv).astype(float)
    ind = (yy[:, None] <= z[None, :]).astype(float)
    v = np.zeros((len(xs), len(z)))
    np.add.at(v, inv, ind)
    v /= w[:, None]
    F = _antitone(v, w)
    F = np.maximum.accumulate(np.clip(F, 0, 1), axis=1)
    F[:, -1] = 1.0
    return {"x": xs, "z": z, "F": F}


def idr_loi(fit: dict, score: float) -> np.ndarray:
    """The CDF at the support for a new score: linear interpolation between the two neighbouring fitted scores, the nearest
    end outside their range."""
    xs, F = fit["x"], fit["F"]
    if score <= xs[0]:
        return F[0]
    if score >= xs[-1]:
        return F[-1]
    k = int(np.searchsorted(xs, score))
    lam = (score - xs[k - 1]) / (xs[k] - xs[k - 1])
    return (1 - lam) * F[k - 1] + lam * F[k]


def idr_horizon(z: np.ndarray, Fc: np.ndarray, h: int) -> np.ndarray:
    """v5 4.2, another horizon: the law fitted on h = 4 targets, annualised, deviations from its median x sqrt(4 / h), then x h."""
    za = z / H
    med = za[int(np.searchsorted(Fc, 0.5))]
    return (med + (za - med) * math.sqrt(H / h)) * h


# --------------------------------------------------------------------------------------------------------- CRPS
def crps_normal(mu: np.ndarray, sd: np.ndarray, y: np.ndarray) -> np.ndarray:
    zz = (y - mu) / sd
    phi = np.exp(-zz * zz / 2) / math.sqrt(2 * math.pi)
    Phi = 0.5 * (1 + np.array([math.erf(v / math.sqrt(2)) for v in np.ravel(zz)]).reshape(np.shape(zz)))
    return sd * (zz * (2 * Phi - 1) + 2 * phi - 1 / math.sqrt(math.pi))


def crps_discret(z: np.ndarray, Fc: np.ndarray, y: float) -> float:
    """Exact CRPS of a discrete law (support z, CDF Fc at z): sum w |z - y| - 1/2 sum sum w w' |z - z'|."""
    w = np.diff(np.concatenate([[0.0], Fc]))
    a = float(w @ np.abs(z - y))
    # sum_k sum_l w_k w_l |z_k - z_l| = 2 sum_k w_k (z_k F_{k-1} - G_{k-1}) with G = cumulative w z (z sorted)
    Fm = np.concatenate([[0.0], Fc[:-1]])
    G = np.concatenate([[0.0], np.cumsum(w * z)[:-1]])
    b = float(2 * np.sum(w * (z * Fm - G)))
    return a - 0.5 * b


# ---------------------------------------------------------------------------------------------- tests (v5 5, 6)
def comptes_bootstrap(rng: np.random.Generator, n_dom: int, n_boot: int) -> np.ndarray:
    """Multinomial counts of each domain in n_boot resamples of the domains with replacement."""
    return rng.multinomial(n_dom, np.full(n_dom, 1 / n_dom), size=n_boot).astype(float)


def gain_test(c_mod: np.ndarray, c_k: np.ndarray, dom_idx: np.ndarray, comptes: np.ndarray) -> tuple[float, float]:
    """G = 1 - mean CRPS module / mean CRPS k; the 5th percentile of the domain-block bootstrap of G."""
    nd = comptes.shape[1]
    sm = np.bincount(dom_idx, weights=c_mod, minlength=nd)
    sk = np.bincount(dom_idx, weights=c_k, minlength=nd)
    g = 1 - sm.sum() / sk.sum()
    gb = 1 - (comptes @ sm) / (comptes @ sk)
    return float(g), float(np.percentile(gb, 5))


def lois_concurrents(L, Y, annees, dom, e, T_origine):
    """Fit each competitor's IDR on the stacked pseudo-origins; return (support, CDF per family) at the origin's scores."""
    _X, y, _g, Ts = empile(L, Y, annees, dom, e)
    n = len(dom)
    out = {}
    for k in CONCURRENTS:
        sc_train = np.concatenate([scores(e, Ts[i * n:(i + 1) * n])[k] for i in range(len(ORIGINES_FICTIVES))])
        fit = idr_fit(sc_train, y)
        sc = scores(e, T_origine)[k]
        out[k] = (fit["z"], [idr_loi(fit, v) if not np.isnan(v) else None for v in sc])
    return out


def crps_concurrent(loi, y: np.ndarray) -> np.ndarray:
    z, Fs = loi
    return np.array([crps_discret(z, Fc, float(v)) if Fc is not None else np.nan for Fc, v in zip(Fs, y)])


def _dgp(d: dict) -> dict:
    """v5 6: drift and residual sd per family over 2005-2015, one within-domain correlation (mean of within-domain pairs,
    clipped to [0, 0.95]), none across domains."""
    L = np.log(d["Y"])
    D = np.diff(L, axis=1)
    delta = D.mean(1)
    U = D - delta[:, None]
    s = U.std(1, ddof=1)
    R = np.corrcoef(U)
    dom = d["domaines"]
    pairs = [R[i, j] for i in range(len(dom)) for j in range(i + 1, len(dom)) if dom[i] == dom[j]]
    rho = float(min(0.95, max(0.0, np.mean(pairs))))
    C = np.where(dom[:, None] == dom[None, :], rho, 0.0)
    np.fill_diagonal(C, 1.0)
    return {"delta": delta, "s": s, "rho": rho, "chol": np.linalg.cholesky(C)}


def seuil_puissance(p, gm) -> float | None:
    """v5 6: the mean gain where the share of successful repetitions first reaches PUISSANCE, by linear interpolation between
    the grid's points; the first point's gain when it is already reached there; None when never reached."""
    hit = [i for i in range(len(p)) if p[i] >= PUISSANCE]
    if not hit:
        return None
    i = hit[0]
    if i == 0:
        return float(gm[0])
    return float(gm[i - 1] + (PUISSANCE - p[i - 1]) / (p[i] - p[i - 1]) * (gm[i] - gm[i - 1]))


def edm(d: dict | None = None, e: dict | None = None, n_rep: int = N_REP, n_boot: int = N_BOOT_EDM, graine: int = GRAINE,
        progres=None) -> dict:
    """v5 6: the minimum detectable effect. Every quantity here is computed from 2004-2015 only."""
    d = d or donnees()
    e = e or entrees(d)
    g = _dgp(d)
    rng = np.random.default_rng(graine)
    dom = d["domaines"]
    doms = sorted(set(dom))
    dom_idx = np.array([doms.index(x) for x in dom])
    n = len(dom)
    annees = tuple(range(2004, 2020))
    succes = {k: np.zeros(len(KAPPAS)) for k in CONCURRENTS}
    gains = {k: np.zeros(len(KAPPAS)) for k in CONCURRENTS}
    for r in range(n_rep):
        eps = (g["chol"] @ rng.standard_normal((n, len(annees) - 1))) * g["s"][:, None]
        Lsim = np.log(d["Y"][:, :1]) + np.concatenate([np.zeros((n, 1)),
                                                       np.cumsum(g["delta"][:, None] + eps, axis=1)], axis=1)
        Ysim = np.exp(Lsim)
        Lp, Yp, ap = Lsim[:, :len(ANNEES)], Ysim[:, :len(ANNEES)], ANNEES
        X, y, gr, _ = empile(Lp, Yp, ap, dom, e)
        fit = module_fit(X, y, gr)
        T15 = pente(Lp, ap, T.ANNEE_ORIGINE)
        mu, sd = module_loi(fit, design(T15, e))
        ysim = cible(Ysim, annees, T.ANNEE_ORIGINE)
        lois = lois_concurrents(Lp, Yp, ap, dom, e, T15)
        ck = {k: crps_concurrent(lois[k], ysim) for k in CONCURRENTS}
        comptes = comptes_bootstrap(rng, len(doms), n_boot)
        for i, kap in enumerate(KAPPAS):
            cm = crps_normal((1 - kap) * mu + kap * ysim, sd, ysim)
            for k in CONCURRENTS:
                ok = ~np.isnan(ck[k])
                gv, p5 = gain_test(cm[ok], ck[k][ok], dom_idx[ok], comptes)
                gains[k][i] += gv
                succes[k][i] += p5 > 0
        if progres:
            progres(r)
    par = {}
    for k in CONCURRENTS:
        p = succes[k] / n_rep
        gm = gains[k] / n_rep
        m = seuil_puissance(p, gm)
        par[k] = {"puissance": [round(float(v), 4) for v in p], "gain_moyen": [round(float(v), 5) for v in gm],
                  "edm": None if m is None else round(m, 5)}
    vals = [par[k]["edm"] for k in CONCURRENTS]
    total = None if any(v is None for v in vals) else max(vals)
    return {"version": VERSION, "preenregistrement": "v5", "repetitions": n_rep, "tirages_bootstrap": n_boot, "graine": graine,
            "kappas": list(KAPPAS), "puissance_visee": PUISSANCE, "rho_domaine": round(g["rho"], 4), "familles": n,
            "par_concurrent": par, "edm": total,
            "non_concluant": total is None or total > SEUIL_NON_CONCLUANT}


# ------------------------------------------------------------------------------------- the test itself (v5 5, 7.2)
HORIZONS = {4: (2018, 2019), 9: (2023, 2024), 6: (2020, 2021)}  # v5 5: principal, secondary, the Covid years apart
ANNEE_FIN = max(b for _a, b in HORIZONS.values())
Z50 = 0.6744897501960817                                # NormalDist().inv_cdf(0.75)
Z80 = 1.2815515655446004                                # NormalDist().inv_cdf(0.90)
BONFERRONI = (1.25, 98.75)                              # v5 5: two shares, a 97.5 % interval each
MARGE_RANGS = -0.05


def realises(familles: list[str]) -> dict:
    """Employment of the families for every year up to ANNEE_FIN (the guard refuses while the MDE is not published)."""
    emp = collections.defaultdict(dict)
    for y, c, _l, v in T.portraits(ANNEE_FIN):
        emp[c][y] = v
    return {c: emp.get(c, {}) for c in familles}


def rangs_ponderes(x: np.ndarray, w: np.ndarray) -> np.ndarray:
    """1-based average ranks of x in the sample where value i appears w[i] times (ties share their mean rank)."""
    o = np.argsort(x, kind="stable")
    _u, inv = np.unique(x[o], return_inverse=True)
    wg = np.bincount(inv, weights=w[o])
    avant = np.cumsum(wg) - wg
    r = np.empty(len(x))
    r[o] = avant[inv] + (wg[inv] + 1) / 2
    return r


def spearman_pondere(a: np.ndarray, b: np.ndarray, w: np.ndarray) -> float:
    """Spearman's correlation of the sample where pair i appears w[i] times (= Pearson of the weighted average ranks)."""
    ra, rb = rangs_ponderes(a, w), rangs_ponderes(b, w)
    W = w.sum()
    ma, mb = (w @ ra) / W, (w @ rb) / W
    ca, cb = ra - ma, rb - mb
    den = math.sqrt(float((w @ (ca * ca)) * (w @ (cb * cb))))
    return float((w @ (ca * cb)) / den) if den > 0 else float("nan")


def auc(p: np.ndarray, evt: np.ndarray) -> float | None:
    """Mann-Whitney area under the curve of the probability p for the event (ties count one half)."""
    pos, neg = p[evt], p[~evt]
    if not len(pos) or not len(neg):
        return None
    gt = (pos[:, None] > neg[None, :]).sum() + 0.5 * (pos[:, None] == neg[None, :]).sum()
    return float(gt / (len(pos) * len(neg)))


def _phi(v: np.ndarray) -> np.ndarray:
    return 0.5 * (1 + np.array([math.erf(x / math.sqrt(2)) for x in np.ravel(v)]).reshape(np.shape(v)))


def _q(v: np.ndarray, p) -> list[float]:
    return [round(float(x), 5) for x in np.percentile(v, p)]


def essai(d: dict | None = None, e: dict | None = None, n_boot: int = N_BOOT, graine: int = GRAINE,
          annuel: dict | None = None) -> dict:
    """v5 5: the module and the four competitors fitted on 2004-2015 exactly as for the MDE, then scored on what happened.
    `annuel` = employment per family and year (default: `realises`, behind the guard). Every figure, the rule's verdict
    on h = 4 only; h = 9 and the Covid horizon are published outside the rule."""
    d = d or donnees()
    e = e or entrees(d)
    fam, dom = d["familles"], d["domaines"]
    annuel = annuel if annuel is not None else realises(fam)
    L = np.log(d["Y"])
    X, y, gr, _ = empile(L, d["Y"], ANNEES, dom, e)
    fit = module_fit(X, y, gr)
    T15 = pente(L, ANNEES, T.ANNEE_ORIGINE)
    Xo = design(T15, e)
    lois = lois_concurrents(L, d["Y"], ANNEES, dom, e, T15)
    doms = sorted(set(dom))
    dom_all = np.array([doms.index(x) for x in dom])
    rng = np.random.default_rng(graine)
    comptes = comptes_bootstrap(rng, len(doms), n_boot)
    o = T.ANNEE_ORIGINE
    base = np.log(np.array([(annuel[c].get(o - 1, np.nan) + annuel[c].get(o, np.nan)) / 2 for c in fam]))
    out = {"version": VERSION, "preenregistrement": "v5", "familles": len(fam), "domaines": len(doms), "tirages_bootstrap": n_boot,
           "graine": graine, "module": {"theta": [round(float(v), 5) for v in fit["theta"]], "sigma": fit["sigma"],
                                        "tau": fit["tau"]}, "horizons": {}}
    for h, (a, b) in HORIZONS.items():
        yv = np.log(np.array([(annuel[c].get(a, np.nan) + annuel[c].get(b, np.nan)) / 2 for c in fam])) - base
        vu = ~np.isnan(yv)
        mu, sd = module_loi(fit, Xo, h)
        cm = crps_normal(mu, sd, np.where(vu, yv, 0.0))
        res = {"annees": [a, b], "familles_lues": int(vu.sum()), "absentes": [c for c, v in zip(fam, vu) if not v],
               "concurrents": {}}
        # calibration of the module (v5 5): shares inside the central 50 % and 80 % intervals, domain-block bootstrap
        for nom, z in (("couverture_50", Z50), ("couverture_80", Z80)):
            dedans = (np.abs(yv - mu) <= z * sd) & vu
            num = comptes @ np.bincount(dom_all, weights=dedans.astype(float), minlength=len(doms))
            den = comptes @ np.bincount(dom_all, weights=vu.astype(float), minlength=len(doms))
            part = float(dedans.sum() / vu.sum())
            lo, hi = _q(num / den, BONFERRONI)
            nominal = 0.5 if nom.endswith("50") else 0.8
            res[nom] = {"part": round(part, 4), "intervalle": [lo, hi], "rejetee": not (lo <= nominal <= hi)}
        # ranks of the module alone, its law of y < 0, deciles, PIT
        evt = (yv < 0) & vu
        p_mod = _phi(-mu / sd)
        res["module"] = {
            "spearman": round(spearman_pondere(mu[vu], yv[vu], np.ones(int(vu.sum()))), 4),
            "auc_recul": None if (a_ := auc(p_mod[vu], evt[vu])) is None else round(a_, 4),
            "brier_recul": round(float(np.mean((p_mod[vu] - evt[vu]) ** 2)), 4),
            "crps_moyen": round(float(cm[vu].mean()), 5),
            "pit": np.histogram(_phi((yv[vu] - mu[vu]) / sd[vu]), bins=10, range=(0, 1))[0].tolist(),
            "deciles": [round(float(yv[vu][g].mean()), 4) for g in np.array_split(np.argsort(mu[vu], kind="stable"), 10)],
        }
        for k in CONCURRENTS:
            z, Fs = lois[k]
            ok = vu & np.array([F is not None for F in Fs])
            zk = {i: (z if h == H else idr_horizon(z, Fs[i], h)) for i in np.flatnonzero(ok)}
            ck = np.array([crps_discret(zk[i], Fs[i], float(yv[i])) for i in np.flatnonzero(ok)])
            med = np.array([zk[i][int(np.searchsorted(Fs[i], 0.5))] for i in np.flatnonzero(ok)])
            p0 = np.array([float(Fs[i][zk[i] < 0][-1]) if (zk[i] < 0).any() else 0.0 for i in np.flatnonzero(ok)])
            di = dom_all[ok]
            g, g5 = gain_test(cm[ok], ck, di, comptes)
            nd = len(doms)
            sm = np.bincount(di, weights=cm[ok], minlength=nd)
            sk = np.bincount(di, weights=ck, minlength=nd)
            gb = 1 - (comptes @ sm) / (comptes @ sk)
            rm, rk = spearman_pondere(mu[ok], yv[ok], np.ones(int(ok.sum()))), spearman_pondere(med, yv[ok], np.ones(int(ok.sum())))
            diffs = np.empty(n_boot)
            for t in range(n_boot):
                w = comptes[t, di]
                diffs[t] = spearman_pondere(mu[ok], yv[ok], w) - spearman_pondere(med, yv[ok], w)
            diffs = diffs[~np.isnan(diffs)]        # a draw whose medians are all equal has no rank correlation: left out, counted
            res["concurrents"][k] = {
                "familles": int(ok.sum()), "crps_moyen": round(float(ck.mean()), 5),
                "gain": round(g, 5), "gain_p5": round(g5, 5), "gain_intervalle_90": _q(gb, (5, 95)),
                "spearman": round(rk, 4), "spearman_module": round(rm, 4), "ecart_rangs": round(rm - rk, 4),
                "ecart_rangs_p5": round(float(np.percentile(diffs, 5)), 4), "tirages_rangs_indefinis": n_boot - len(diffs),
                "auc_recul": None if (a_ := auc(p0, evt[ok])) is None else round(a_, 4),
                "brier_recul": round(float(np.mean((p0 - evt[ok]) ** 2)), 4),
                "gain_ok": g5 > 0, "rangs_ok": float(np.percentile(diffs, 5)) > MARGE_RANGS,
            }
        res["calage_ok"] = not (res["couverture_50"]["rejetee"] or res["couverture_80"]["rejetee"])
        res["regle"] = regle(res)
        out["horizons"][str(h)] = res
    out["regle_h4"] = out["horizons"][str(H)]["regle"]
    return out


def regle(res: dict) -> bool:
    """v5 5: success = every competitor's gain and rank tests pass AND the calibration is not rejected."""
    return all(v["gain_ok"] and v["rangs_ok"] for v in res["concurrents"].values()) and res["calage_ok"]


def verdict(resultat: dict, edm_publie: dict) -> str:
    """v3 / v5 6: « non concluant » when the published MDE says so, whatever the rule; else « réussi » or « raté » on h = 4."""
    if edm_publie.get("non_concluant", True):
        return "non concluant"
    return "réussi" if resultat["regle_h4"] else "raté"
