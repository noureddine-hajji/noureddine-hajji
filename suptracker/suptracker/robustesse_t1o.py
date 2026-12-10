"""Robustesse 2035, backtest T1-p at another origin: the origin 2012 of pre-registration v8 section 4, with « Les métiers en
2020 » frozen by pre-registration v9 (`docs/robustesse/preenregistrement-v8.md`, `-v9.md`, SHA-256 in
`methode_robustesse.PREENREGISTREMENT`). EXPLORATORY: the employment of 2004-2024 was read for the 2015 test (v5).

What v8 section 4 fixes, and how this module reads it:
- inputs (4.2): M(j) = annual growth of « Les métiers en 2020 » (its only scenario), p(j) = its posts-to-fill share, passed to
  the 86 families by v5 2.2 and 2.3 unchanged (sub-code weights from the 2014-2015 employment, said by v9 section 2); no BMO
  (none before 2014 nationally), no Frey and Osborne (published in 2013, after the origin);
- module (4.3): x(j) = (1 ; 4T ; 4M), prior means (0 ; 0.5 ; 0.5) and sds (0.03 ; 0.3 ; 0.3), pseudo-origins 2007 and 2008,
  sigma and tau on v5's grid by marginal likelihood, covariance x 2; law at h = 4, from 2011-2012 to 2015-2016;
- competitors (4.4): the trend, « Les métiers en 2020 » alone, the reference = p normalised like « Les métiers en 2030 »
  (« poids égaux » = the reference, not built apart), each with its isotonic distributional regression on 2007 and 2008;
- measures (4.5): v5 section 5 against the three, 10,000 domain-block draws, seed 2027; the origins 2012 and 2015 pooled in
  one domain bootstrap, published apart (2015's per-family scores rebuilt by `robustesse_t1p`, checked equal to the published
  file); the minimum detectable effect by v5 section 6 on 2004-2012 and the three competitors, published beside.

Nothing a student reads uses this module. Results: `docs/robustesse/edm-t1o-2012.json` (written first, by
`scripts/t1o_edm.py`), then `docs/robustesse/t1o-2012-resultat.json` (`scripts/t1o_essai.py`, once). Red team
`scripts/redteam_t1o.py`.
"""
from __future__ import annotations

import collections
import math

import numpy as np

from suptracker import robustesse_t1 as T
from suptracker import robustesse_t1p as P

VERSION = "t1o-0"
# SHA-256 of docs/robustesse/edm-t1o-2012.json, published in its own commit; the test of the origin 2012 is refused until it
# is set (scripts/t1o_essai.py)
EMPREINTE_EDM: str | None = "f7b13ebe9bcd262bb2d26fff4d2d204a90795d16d9cc854fbc47506779a5eefc"
ORIGINE = T.ORIGINE_2012                                  # v8 4
ANNEES = tuple(range(2004, ORIGINE + 1))
ORIGINES_FICTIVES = (2007, 2008)                          # v8 4.3
H = 4                                                     # v8 4.3: 2011-2012 -> 2015-2016
FIN = (ORIGINE + H - 1, ORIGINE + H)
PRIOR_MOY = np.array([0.0, 0.5, 0.5])                     # v8 4.3 = v5's (1, 4T, 4M)
PRIOR_ET = np.array([0.03, 0.3, 0.3])
CONCURRENTS = ("tendance", "metiers2020", "reference")    # v8 4.4 (« poids égaux » = the reference)
COMMUNS_2015 = {"tendance": "tendance", "metiers2020": "metiers2022", "reference": "reference"}  # pooled with 2015 (v8 4.5)
N_BOOT = P.N_BOOT
N_BOOT_EDM = P.N_BOOT_EDM
N_REP = P.N_REP
GRAINE = P.GRAINE


# -------------------------------------------------------------------------------------------------------------- data
def donnees(annee_max: int = ORIGINE) -> dict:
    """The 86 families, their domain, employment 2004..annee_max (the portraits' only door), and the detailed rows."""
    rows = T.portraits(annee_max)
    emp = collections.defaultdict(dict)
    for y, c, _l, v in rows:
        emp[c][y] = v
    fam = sorted(c for c in emp if len(c) == 3 and c != "ENS")
    annees = tuple(range(2004, annee_max + 1))
    Y = np.array([[emp[c][y] for y in annees] for c in fam], dtype=float)
    return {"familles": fam, "domaines": np.array([c[0] for c in fam]), "Y": Y, "annees": annees, "emploi": emp}


def entrees(d: dict) -> dict:
    """v8 4.2 / v9 2: M (growth 2010-2020) and p (posts-to-fill share) of « Les métiers en 2020 », through v5 2.2-2.3."""
    fam = d["familles"]
    src, x = P.poids_souscodes(P.donnees()["emploi"])   # v9 2: v5 2.2's weights, from the 2014-2015 employment (said)
    si = {s: i for i, s in enumerate(src)}
    fi = {c: i for i, c in enumerate(fam)}
    Pm = np.zeros((len(fam), len(src)))
    for a, t, p in T.bascule():
        Pm[fi[t], si[a]] += p
    W = Pm * x

    def spread(vals: dict) -> np.ndarray:
        v = np.array([vals.get(s, np.nan) for s in src])
        m = ~np.isnan(v)
        den = W[:, m].sum(1)
        return np.where(den > 0, (W[:, m] * v[m]).sum(1) / np.where(den > 0, den, 1.0), np.nan)

    fr = [r for r in T.metiers2020() if r["niveau"] == "famille"]
    base = {r["code"]: r["emploi_2020"] - r["creations_2010_2020"] for r in fr}
    g = {r["code"]: math.log(r["emploi_2020"] / base[r["code"]]) / 10 for r in fr}
    p = {r["code"]: r["postes_2010_2020"] / base[r["code"]] for r in fr}
    of = {s: P._famille_m2022(s, fr) for s in src}
    return {"M": spread({s: g[of[s]] for s in src}), "p": spread({s: p[of[s]] for s in src}), "souscodes": src, "x": x}


def design(T_: np.ndarray, e: dict) -> np.ndarray:
    return np.column_stack([np.ones(len(T_)), 4 * T_, 4 * e["M"]])


# ---------------------------------------------------------------------------------------------------- the module (v8 4.3)
def module_fit(X: np.ndarray, y: np.ndarray, groupes: np.ndarray, n_origines: int = len(ORIGINES_FICTIVES),
               prior_moy: np.ndarray = PRIOR_MOY, prior_et: np.ndarray = PRIOR_ET) -> dict:
    """v5 3.4 with the given prior (v8 4.3: three terms): sigma and tau maximise the marginal likelihood on v5's grid, theta's
    normal posterior, its covariance x the number of stacked origins. Identical to `robustesse_t1p.module_fit` with v5's prior
    (red team TO2)."""
    Pinv = np.diag(1 / prior_et ** 2)
    ld_p = float(np.sum(np.log(prior_et ** 2)))
    e0 = y - X @ prior_moy
    best = None
    for s in P.GRILLE_SIGMA:
        for t in P.GRILLE_TAU:
            s2, t2 = s * s, t * t
            AiX = P._ainv(X.copy(), groupes, s2, t2)
            Aie = P._ainv(e0[:, None].copy(), groupes, s2, t2)[:, 0]
            K = Pinv + X.T @ AiX
            _sign, ld_k = np.linalg.slogdet(K)
            q = e0 @ Aie - (X.T @ Aie) @ np.linalg.solve(K, X.T @ Aie)
            ll = -0.5 * (P._logdet_a(groupes, s2, t2) + ld_p + ld_k + q)
            if best is None or ll > best[0] + 1e-12:
                best = (ll, s, t)
    _, s, t = best
    s2, t2 = s * s, t * t
    AiX = P._ainv(X.copy(), groupes, s2, t2)
    Aiy = P._ainv(y[:, None].copy(), groupes, s2, t2)[:, 0]
    Sig = np.linalg.inv(Pinv + X.T @ AiX)
    th = Sig @ (X.T @ Aiy + Pinv @ prior_moy)
    return {"theta": th, "cov": Sig * n_origines, "sigma": s, "tau": t}


def module_loi(fit: dict, X: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """v5 3.5 at h = 4: normal law, mean x'theta, variance sigma^2 + tau^2 + x'Sigma x."""
    mu = X @ fit["theta"]
    var = fit["sigma"] ** 2 + fit["tau"] ** 2 + np.einsum("ij,jk,ik->i", X, fit["cov"], X)
    return mu, np.sqrt(var)


def empile(L: np.ndarray, Y: np.ndarray, annees: tuple, dom: np.ndarray, e: dict, origines=ORIGINES_FICTIVES):
    """The stacked pseudo-origins (v8 4.3): design rows, targets (o - 1, o) -> (o + 3, o + 4), groups (domain x origin), trends."""
    Xs, ys, gs, Ts = [], [], [], []
    for o in origines:
        T_ = P.pente(L, annees, o)
        Xs.append(design(T_, e))
        ys.append(P.cible(Y, annees, o, H))
        gs.append(np.array([f"{d}{o}" for d in dom]))
        Ts.append(T_)
    return np.vstack(Xs), np.concatenate(ys), np.concatenate(gs), np.concatenate(Ts)


# ----------------------------------------------------------------------------------------- the competitors (v8 4.4)
def scores(e: dict, T_: np.ndarray) -> dict:
    """Higher = more employment announced. The reference keeps the only term of the published formula that exists in 2012."""
    return {"tendance": T_, "metiers2020": e["M"], "reference": P.norm(e["p"], "m2030")}


def lois_concurrents(L, Y, annees, dom, e, T_origine) -> dict:
    _X, y, _g, Ts = empile(L, Y, annees, dom, e)
    n = len(dom)
    out = {}
    for k in CONCURRENTS:
        sc_train = np.concatenate([scores(e, Ts[i * n:(i + 1) * n])[k] for i in range(len(ORIGINES_FICTIVES))])
        fit = P.idr_fit(sc_train, y)
        sc = scores(e, T_origine)[k]
        out[k] = (fit["z"], [P.idr_loi(fit, v) if not np.isnan(v) else None for v in sc])
    return out


def ajuste(d: dict, e: dict, L: np.ndarray | None = None, Y: np.ndarray | None = None) -> dict:
    """Module and competitors fitted on 2004..2012 (real years, or simulated ones for the minimum detectable effect)."""
    Y = d["Y"][:, :len(ANNEES)] if Y is None else Y
    L = np.log(Y) if L is None else L
    X, y, gr, _ = empile(L, Y, ANNEES, d["domaines"], e)
    fit = module_fit(X, y, gr)
    T12 = P.pente(L, ANNEES, ORIGINE)
    mu, sd = module_loi(fit, design(T12, e))
    return {"fit": fit, "mu": mu, "sd": sd, "T": T12, "lois": lois_concurrents(L, Y, ANNEES, d["domaines"], e, T12)}


# ---------------------------------------------------------------------------------- minimum detectable effect (v8 4.5)
def edm(d: dict | None = None, e: dict | None = None, n_rep: int = N_REP, n_boot: int = N_BOOT_EDM, graine: int = GRAINE,
        progres=None) -> dict:
    """v5 section 6 at the origin 2012: drift and shocks from 2004-2012, trajectories 2004-2016, module and the three
    competitors fitted on the simulated 2004-2012, skill kappa injected; the largest of the three thresholds."""
    d = d or donnees(ORIGINE)
    e = e or entrees(d)
    g = P._dgp({"Y": d["Y"][:, :len(ANNEES)], "domaines": d["domaines"]})
    rng = np.random.default_rng(graine)
    dom = d["domaines"]
    doms = sorted(set(dom))
    dom_idx = np.array([doms.index(x) for x in dom])
    n = len(dom)
    annees = tuple(range(2004, FIN[1] + 1))
    succes = {k: np.zeros(len(P.KAPPAS)) for k in CONCURRENTS}
    gains = {k: np.zeros(len(P.KAPPAS)) for k in CONCURRENTS}
    for r in range(n_rep):
        eps = (g["chol"] @ rng.standard_normal((n, len(annees) - 1))) * g["s"][:, None]
        Lsim = np.log(d["Y"][:, :1]) + np.concatenate([np.zeros((n, 1)), np.cumsum(g["delta"][:, None] + eps, axis=1)], axis=1)
        Ysim = np.exp(Lsim)
        a = ajuste(d, e, Lsim[:, :len(ANNEES)], Ysim[:, :len(ANNEES)])
        ysim = P.cible(Ysim, annees, ORIGINE, H)
        ck = {k: P.crps_concurrent(a["lois"][k], ysim) for k in CONCURRENTS}
        comptes = P.comptes_bootstrap(rng, len(doms), n_boot)
        for i, kap in enumerate(P.KAPPAS):
            cm = P.crps_normal((1 - kap) * a["mu"] + kap * ysim, a["sd"], ysim)
            for k in CONCURRENTS:
                ok = ~np.isnan(ck[k])
                gv, p5 = P.gain_test(cm[ok], ck[k][ok], dom_idx[ok], comptes)
                gains[k][i] += gv
                succes[k][i] += p5 > 0
        if progres:
            progres(r)
    par = {}
    for k in CONCURRENTS:
        p = succes[k] / n_rep
        gm = gains[k] / n_rep
        m = P.seuil_puissance(p, gm)
        par[k] = {"puissance": [round(float(v), 4) for v in p], "gain_moyen": [round(float(v), 5) for v in gm],
                  "edm": None if m is None else round(m, 5)}
    vals = [par[k]["edm"] for k in CONCURRENTS]
    total = None if any(v is None for v in vals) else max(vals)
    return {"version": VERSION, "preenregistrement": "v8 section 4, v9", "origine": ORIGINE, "repetitions": n_rep,
            "tirages_bootstrap": n_boot, "graine": graine, "kappas": list(P.KAPPAS), "puissance_visee": P.PUISSANCE,
            "rho_domaine": round(g["rho"], 4), "familles": n, "par_concurrent": par, "edm": total,
            "non_concluant": total is None or total > P.SEUIL_NON_CONCLUANT}


# ------------------------------------------------------------------------------------- the test itself (v8 4.5)
def mesures(mu, sd, yv, lois, dom_all, comptes, concurrents) -> dict:
    """v5 section 5 at h = 4: the module's calibration, ranks, recul law, deciles, PIT; per competitor the CRPS gain and its
    5th percentile, the rank difference and its 5th percentile, the recul AUC and Brier. Also returns the per-family CRPS."""
    vu = ~np.isnan(yv)
    nd = comptes.shape[1]
    n_boot = comptes.shape[0]
    cm = P.crps_normal(mu, sd, np.where(vu, yv, 0.0))
    res = {"familles_lues": int(vu.sum()), "concurrents": {}}
    for nom, z in (("couverture_50", P.Z50), ("couverture_80", P.Z80)):
        dedans = (np.abs(yv - mu) <= z * sd) & vu
        num = comptes @ np.bincount(dom_all, weights=dedans.astype(float), minlength=nd)
        den = comptes @ np.bincount(dom_all, weights=vu.astype(float), minlength=nd)
        lo, hi = P._q(num / den, P.BONFERRONI)
        nominal = 0.5 if nom.endswith("50") else 0.8
        res[nom] = {"part": round(float(dedans.sum() / vu.sum()), 4), "intervalle": [lo, hi], "rejetee": not (lo <= nominal <= hi)}
    evt = (yv < 0) & vu
    p_mod = P._phi(-mu / sd)
    res["module"] = {
        "spearman": round(P.spearman_pondere(mu[vu], yv[vu], np.ones(int(vu.sum()))), 4),
        "auc_recul": None if (a_ := P.auc(p_mod[vu], evt[vu])) is None else round(a_, 4),
        "brier_recul": round(float(np.mean((p_mod[vu] - evt[vu]) ** 2)), 4),
        "crps_moyen": round(float(cm[vu].mean()), 5),
        "pit": np.histogram(P._phi((yv[vu] - mu[vu]) / sd[vu]), bins=10, range=(0, 1))[0].tolist(),
        "deciles": [round(float(yv[vu][g].mean()), 4) for g in np.array_split(np.argsort(mu[vu], kind="stable"), 10)],
    }
    crps = {"module": np.where(vu, cm, np.nan)}
    for k in concurrents:
        z, Fs = lois[k]
        ok = vu & np.array([F is not None for F in Fs])
        idx = np.flatnonzero(ok)
        ck = np.array([P.crps_discret(z, Fs[i], float(yv[i])) for i in idx])
        full = np.full(len(yv), np.nan)
        full[idx] = ck
        crps[k] = full
        med = np.array([z[int(np.searchsorted(Fs[i], 0.5))] for i in idx])
        p0 = np.array([float(Fs[i][z < 0][-1]) if (z < 0).any() else 0.0 for i in idx])
        di = dom_all[ok]
        g, g5 = P.gain_test(cm[ok], ck, di, comptes)
        sm = np.bincount(di, weights=cm[ok], minlength=nd)
        sk = np.bincount(di, weights=ck, minlength=nd)
        gb = 1 - (comptes @ sm) / (comptes @ sk)
        rm = P.spearman_pondere(mu[ok], yv[ok], np.ones(len(idx)))
        rk = P.spearman_pondere(med, yv[ok], np.ones(len(idx)))
        diffs = np.empty(n_boot)
        for t in range(n_boot):
            w = comptes[t, di]
            diffs[t] = P.spearman_pondere(mu[ok], yv[ok], w) - P.spearman_pondere(med, yv[ok], w)
        diffs = diffs[~np.isnan(diffs)]
        res["concurrents"][k] = {
            "familles": len(idx), "crps_moyen": round(float(ck.mean()), 5),
            "gain": round(g, 5), "gain_p5": round(g5, 5), "gain_intervalle_90": P._q(gb, (5, 95)),
            "spearman": round(rk, 4), "spearman_module": round(rm, 4), "ecart_rangs": round(rm - rk, 4),
            "ecart_rangs_p5": round(float(np.percentile(diffs, 5)), 4), "tirages_rangs_indefinis": n_boot - len(diffs),
            "auc_recul": None if (a_ := P.auc(p0, evt[ok])) is None else round(a_, 4),
            "brier_recul": round(float(np.mean((p0 - evt[ok]) ** 2)), 4),
            "gain_ok": g5 > 0, "rangs_ok": float(np.percentile(diffs, 5)) > P.MARGE_RANGS,
        }
    res["calage_ok"] = not (res["couverture_50"]["rejetee"] or res["couverture_80"]["rejetee"])
    res["regle"] = P.regle(res)
    return res, crps


def crps_2015(d15: dict | None = None, e15: dict | None = None) -> tuple[dict, np.ndarray, list]:
    """The 2015 test's per-family CRPS at h = 4, rebuilt by `robustesse_t1p` exactly as its published essai (red team TO6
    checks their means equal the published file): module and the three competitors it shares with 2012."""
    d15 = d15 or P.donnees()
    e15 = e15 or P.entrees(d15)
    fam, dom = d15["familles"], d15["domaines"]
    annuel = P.realises(fam)
    L = np.log(d15["Y"])
    X, y, gr, _ = P.empile(L, d15["Y"], P.ANNEES, dom, e15)
    fit = P.module_fit(X, y, gr)
    T15 = P.pente(L, P.ANNEES, T.ANNEE_ORIGINE)
    mu, sd = P.module_loi(fit, P.design(T15, e15), P.H)
    lois = P.lois_concurrents(L, d15["Y"], P.ANNEES, dom, e15, T15)
    o = T.ANNEE_ORIGINE
    a, b = P.HORIZONS[P.H]
    yv = (np.log(np.array([(annuel[c].get(a, np.nan) + annuel[c].get(b, np.nan)) / 2 for c in fam]))
          - np.log(np.array([(annuel[c].get(o - 1, np.nan) + annuel[c].get(o, np.nan)) / 2 for c in fam])))
    vu = ~np.isnan(yv)
    out = {"module": np.where(vu, P.crps_normal(mu, sd, np.where(vu, yv, 0.0)), np.nan)}
    for k12, k15 in COMMUNS_2015.items():
        z, Fs = lois[k15]
        out[k12] = np.array([P.crps_discret(z, Fs[i], float(yv[i])) if vu[i] and Fs[i] is not None else np.nan
                             for i in range(len(fam))])
    return out, dom, fam


def reunion(c12: dict, dom12: np.ndarray, c15: dict, dom15: np.ndarray, comptes: np.ndarray, doms: list) -> dict:
    """v8 4.5: the origins 2012 and 2015 in ONE domain bootstrap (a draw resamples the domains, each brings its families at both
    origins): pooled gain against each shared competitor, its 5th percentile and 90 % interval. Published apart, no verdict."""
    nd = len(doms)
    i12 = np.array([doms.index(x) for x in dom12])
    i15 = np.array([doms.index(x) for x in dom15])
    out = {}
    for k in CONCURRENTS:
        sm = np.zeros(nd)
        sk = np.zeros(nd)
        for c, ii in ((c12, i12), (c15, i15)):
            ok = ~np.isnan(c["module"]) & ~np.isnan(c[k])
            sm += np.bincount(ii[ok], weights=c["module"][ok], minlength=nd)
            sk += np.bincount(ii[ok], weights=c[k][ok], minlength=nd)
        g = 1 - sm.sum() / sk.sum()
        gb = 1 - (comptes @ sm) / (comptes @ sk)
        out[k] = {"gain": round(float(g), 5), "gain_p5": round(float(np.percentile(gb, 5)), 5),
                  "gain_intervalle_90": P._q(gb, (5, 95))}
    return out


def essai(d: dict | None = None, e: dict | None = None, n_boot: int = N_BOOT, graine: int = GRAINE,
          annuel: dict | None = None, avec_2015: bool = True) -> dict:
    """v8 4.5: the module and the three competitors fitted on 2004-2012, scored on 2015-2016; then the origins 2012 and 2015
    pooled. `annuel` = employment per family and year (default: the portraits up to 2016)."""
    d = d or donnees(ORIGINE)
    e = e or entrees(d)
    fam, dom = d["familles"], d["domaines"]
    if annuel is None:
        dd = donnees(FIN[1])
        annuel = {c: {y: dd["emploi"][c][y] for y in dd["annees"] if y in dd["emploi"][c]} for c in fam}
    a = ajuste(d, e)
    doms = sorted(set(dom))
    dom_all = np.array([doms.index(x) for x in dom])
    rng = np.random.default_rng(graine)
    comptes = P.comptes_bootstrap(rng, len(doms), n_boot)
    o = ORIGINE
    yv = (np.log(np.array([(annuel[c].get(FIN[0], np.nan) + annuel[c].get(FIN[1], np.nan)) / 2 for c in fam]))
          - np.log(np.array([(annuel[c].get(o - 1, np.nan) + annuel[c].get(o, np.nan)) / 2 for c in fam])))
    res, crps = mesures(a["mu"], a["sd"], yv, a["lois"], dom_all, comptes, CONCURRENTS)
    res["annees"] = list(FIN)
    res["absentes"] = [c for c, v in zip(fam, ~np.isnan(yv)) if not v]
    out = {"version": VERSION, "preenregistrement": "v8 section 4, v9", "statut": "exploratoire", "origine": ORIGINE,
           "familles": len(fam), "domaines": len(doms), "tirages_bootstrap": n_boot, "graine": graine,
           "module": {"theta": [round(float(v), 5) for v in a["fit"]["theta"]], "sigma": a["fit"]["sigma"],
                      "tau": a["fit"]["tau"]},
           "h4": res}
    if avec_2015:
        c15, dom15, _f15 = crps_2015()
        out["reunion_2012_2015"] = reunion(crps, dom, c15, dom15, comptes, doms)
        out["reunion_2012_2015"]["crps_2015_moyens"] = {k: round(float(np.nanmean(v)), 5) for k, v in c15.items()}
    return out


def verdict(resultat: dict, edm_publie: dict) -> str:
    """Exploratory (v8 4.1): « non concluant » when the published MDE says so; else « réussi » or « raté », always followed
    by « exploratoire » where it is shown."""
    if edm_publie.get("non_concluant", True):
        return "non concluant"
    return "réussi" if resultat["h4"]["regle"] else "raté"
