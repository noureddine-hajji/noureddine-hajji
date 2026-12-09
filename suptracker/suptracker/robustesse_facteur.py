"""Robustesse remodel, module 3.1: the common AI-exposure factor (pre-registration v3 section 3, made exact by v7). SHADOW.

Five published measures of exposure to AI (robustesse_indices: OIT, OCDE, Eloundou GPT-4 β, Felten, LIFT) on the site's ISCO-08
groups are read as the noisy measures of ONE exposure e per group:

    x(q, i) = α(q) + λ(q) · e(i) + γ(q) · ς(i) + ε(q, i)

- e(i) ~ N(0, 1); λ(OIT) > 0 sets the direction; the other λ are free, sign included.
- ς(i) ~ N(0, 1) is the error shared by the three indices rated by a language model (OIT, Eloundou, LIFT), ONE loading γ >= 0
  (γ(q) = γ for those three, 0 for OCDE and Felten).
- Continuous indices enter by their rank normal scores, Φ⁻¹((r − 0.5) / n); ε(q) ~ N(0, σ²(q)), σ² >= VAR_MIN.
- The OIT enters by its published gradient, six ordered classes, an ordered probit (unit error, five increasing thresholds).

Maximum likelihood (the integral over e and ς by Gauss-Hermite, N_GH points each), maximised by BFGS with the exact gradient
(Fisher's identity: the posterior mean of the complete-data score); 200 resamples of the groups (seed 2027) for the loadings'
90 % intervals and the exposure's mixture of posteriors; the acceptance criterion re-fits the model without each index in turn and
counts the groups whose value of that index falls inside its predicted 80 % interval (70-90 % for every index, else the
exposure stays the OIT alone). Nothing a student reads changes: `r35_facteur` beside the warehouse, read by the method page only.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import statistics
from pathlib import Path

VERSION = "rm7-f"
INDICES = ("oit", "ocde", "eloundou", "felten", "lift")
CONTINUS = ("ocde", "eloundou", "felten", "lift")
LLM = ("oit", "eloundou", "lift")                     # rated by a language model: the shared error ς
OIT_CLASSES = ("Not Exposed", "Minimal Exposure", "Exposed: Gradient 1", "Exposed: Gradient 2", "Exposed: Gradient 3",
               "Exposed: Gradient 4")
N_GH = 40                      # v3 3 / v7 2: Gauss-Hermite points on e and on ς
N_BOOT = 200                   # v3 3: resamples of the ISCO groups
SEED = 2027                    # v7 3
VAR_MIN = 0.01                 # v7 2: own variance of a continuous index
TOL = 1e-7                     # v7 2: relative gain of the log-likelihood that stops the fit
MAX_IT = 2000                  # v7 2
START = {"lambda": 0.7, "gamma": 0.3, "var": 0.5}   # v7 2
MIN_INDICES = 2                # v7 1: a group enters with at least two indices
MIN_AUTRES = 2                 # v7 4: a group counts in the criterion of q with q and at least two other indices
CI = (5.0, 95.0)               # v3 3: the loadings' 90 % interval
PRED = (10.0, 90.0)            # v3 3: the 80 % interval of the criterion and of the published exposure
ACCEPTE = (0.70, 0.90)         # v3 3: coverage needed for EVERY index, bounds included
GRILLE = (-6.0, 6.0, 0.025)    # v7 3: fine grid of e for the published posteriors and the predictive draws
TIRAGES_PRED = 10              # v7 4: predictive draws per resample and group (2,000 per group)
LABELS = {"oit": "OIT 2025", "ocde": "OCDE 2026", "eloundou": "Eloundou et al. (GPT-4)", "felten": "Felten et al.",
          "lift": "LIFT (HEC Paris)"}


# --- small exact helpers (no scipy: the pipeline has numpy only) -------------------------------------------------------------
def ncdf(x):
    """Φ, element-wise, through math.erfc (exact in double precision)."""
    import numpy as np
    f = np.frompyfunc(lambda v: 0.5 * math.erfc(-v / math.sqrt(2.0)), 1, 1)
    return np.asarray(f(np.asarray(x, dtype=float)), dtype=float)


def npdf(x):
    import numpy as np
    x = np.asarray(x, dtype=float)
    with np.errstate(over="ignore"):                      # far tails: φ = 0
        return np.exp(-0.5 * x * x) / math.sqrt(2.0 * math.pi)


def scores(values: dict) -> dict:
    """Rank normal scores Φ⁻¹((r − 0.5) / n), r the mean rank of ties (1 = least exposed)."""
    keys = sorted(values, key=lambda k: (values[k], k))
    n, out, i = len(keys), {}, 0
    inv = statistics.NormalDist().inv_cdf
    while i < n:
        j = i
        while j + 1 < n and values[keys[j + 1]] == values[keys[i]]:
            j += 1
        r = (i + j) / 2 + 1
        for k in keys[i:j + 1]:
            out[k] = inv((r - 0.5) / n)
        i = j + 1
    return out


def gh_nodes(n: int = N_GH):
    """Nodes and weights of N(0, 1) by Gauss-Hermite: ∫ f(z) φ(z) dz ≈ Σ w f(z)."""
    import numpy as np
    x, w = np.polynomial.hermite.hermgauss(n)
    return x * math.sqrt(2.0), w / math.sqrt(math.pi)


# --- data ------------------------------------------------------------------------------------------------------------------
def donnees(vals: dict, oit_classes: dict, perimetre: set) -> dict:
    """{groups, x: {q: [score or None]}, c: [class 0-5 or None]} on the perimeter's groups having >= MIN_INDICES indices."""
    cont = {q: scores({i: v[0] for i, v in (vals.get(q) or {}).items() if i in perimetre}) for q in CONTINUS}
    cls = {i: OIT_CLASSES.index(g) for i, g in oit_classes.items() if i in perimetre and g in OIT_CLASSES}
    groups = sorted(i for i in perimetre
                    if (i in cls) + sum(i in cont[q] for q in CONTINUS) >= MIN_INDICES)
    return {"groupes": groups, "x": {q: [cont[q].get(i) for i in groups] for q in CONTINUS},
            "c": [cls.get(i) for i in groups]}


class Modele:
    """The likelihood on a fixed set of rows. `omis` = an index left out (the acceptance criterion)."""

    def __init__(self, data: dict, rows=None, omis: str | None = None, n_gh: int = N_GH):
        import numpy as np
        self.np = np
        n = len(data["groupes"])
        self.rows = np.arange(n) if rows is None else np.asarray(rows)
        self.omis = omis
        self.q = [q for q in CONTINUS if q != omis]
        self.oit = omis != "oit"
        z, w = gh_nodes(n_gh)
        self.z = z
        self.H = None                            # the last fit's inverse Hessian (a warm start for the resamples)
        self.E = np.repeat(z, n_gh)              # node k = (e_a, ς_b), a major
        self.S = np.tile(z, n_gh)
        self.logW = np.log(np.repeat(w, n_gh) * np.tile(w, n_gh))
        self.x, self.m = {}, {}
        for q in self.q:
            col = np.array([np.nan if v is None else v for v in data["x"][q]], dtype=float)[self.rows]
            self.m[q] = ~np.isnan(col)
            self.x[q] = np.nan_to_num(col)
        c = np.array([-1 if v is None else v for v in data["c"]], dtype=int)[self.rows]
        self.c = c if self.oit else np.full(len(self.rows), -1)
        self.mo = self.c >= 0

    # parameters: [τ1, d2..d5, λo, γ] (OIT part, only when the OIT is in) + per continuous q [α, λ, s] ; σ² = VAR_MIN + exp(s)
    def taille(self) -> int:
        return (7 if self.oit else 1) + 3 * len(self.q)

    def depart(self, c_all=None) -> list:
        np = self.np
        th = []
        if self.oit:
            cc = self.c[self.mo] if c_all is None else c_all
            cum = np.cumsum(np.bincount(cc, minlength=6))[:5] / max(1, len(cc))
            cum = np.clip(cum, 0.02, 0.98)
            tau = [statistics.NormalDist().inv_cdf(float(p)) * math.sqrt(1 + START["lambda"] ** 2 + START["gamma"] ** 2)
                   for p in cum]
            for k in range(1, 5):
                tau[k] = max(tau[k], tau[k - 1] + 0.05)
            th += [tau[0]] + [math.log(tau[k] - tau[k - 1]) for k in range(1, 5)] + [START["lambda"], START["gamma"]]
        else:
            th += [START["gamma"]]
        for _q in self.q:
            th += [0.0, START["lambda"], math.log(START["var"] - VAR_MIN)]
        return th

    def lire(self, th) -> dict:
        """Named parameters from the vector."""
        p, k = {"q": {}}, 0
        if self.oit:
            tau = [th[0]]
            for j in range(1, 5):
                tau.append(tau[-1] + math.exp(th[j]))
            p["tau"], p["lo"], p["g"], k = tau, th[5], th[6], 7
        else:
            p["g"], k = th[0], 1
        for q in self.q:
            a, lam, s = th[k:k + 3]
            p["q"][q] = (a, lam, (p["g"] if q in LLM else 0.0), VAR_MIN + math.exp(s))
            k += 3
        return p

    def oit_logp(self, p):
        """log P(class | node) for the six classes, (nodes, 6), and the pieces of its derivatives."""
        np = self.np
        eta = p["lo"] * self.E + p["g"] * self.S
        t = np.array(p["tau"])
        a = t[None, :] - eta[:, None]                        # (nodes, 5)
        cdf = np.concatenate([np.zeros((len(eta), 1)), ncdf(a), np.ones((len(eta), 1))], axis=1)
        pr = np.clip(np.diff(cdf, axis=1), 1e-300, None)     # (nodes, 6)
        return np.log(pr), pr, a

    def logf(self, th):
        """(rows, nodes): log density of each row's indices at each node."""
        np = self.np
        p = self.lire(th)
        n, k = len(self.rows), len(self.z)
        L = np.zeros((n, k, k))                              # (rows, e node, ς node)
        if self.oit:
            lp, _, _ = self.oit_logp(p)
            L[self.mo] += lp[:, self.c[self.mo]].T.reshape(-1, k, k)
        for q in self.q:
            a, lam, g, v = p["q"][q]
            sel = self.m[q]
            if g == 0.0:                                     # depends on e only: computed on (rows, e) and broadcast over ς
                r = self.x[q][sel, None] - (a + lam * self.z)[None, :]
                L[sel] += (-0.5 * math.log(2 * math.pi * v) - r * r / (2 * v))[:, :, None]
            else:
                r = self.x[q][sel, None, None] - (a + lam * self.z[:, None] + g * self.z[None, :])[None]
                L[sel] += -0.5 * math.log(2 * math.pi * v) - r * r / (2 * v)
        return L.reshape(n, k * k)

    def post(self, th):
        """Posterior weights (rows, nodes) and the log-likelihood."""
        np = self.np
        L = self.logf(th) + self.logW[None, :]
        mx = L.max(axis=1, keepdims=True)
        ex = np.exp(L - mx)
        tot = ex.sum(axis=1, keepdims=True)
        return ex / tot, float((mx[:, 0] + np.log(tot[:, 0])).sum())

    def ll_grad(self, th):
        """Log-likelihood and its exact gradient (Fisher's identity)."""
        np = self.np
        P, ll = self.post(th)
        p = self.lire(th)
        g = np.zeros(len(th))
        dg = 0.0                                             # d ll / d γ, accumulated over the LLM indices
        k0 = 0
        if self.oit:
            lp, pr, a = self.oit_logp(p)
            N = np.zeros((len(self.E), 6))
            for c in range(6):
                sel = self.mo & (self.c == c)
                if sel.any():
                    N[:, c] = P[sel].sum(axis=0)
            fa = npdf(a)                                     # (nodes, 5)
            up = np.concatenate([fa, np.zeros((len(self.E), 1))], axis=1)     # φ(τ_c − η) for c = 0..5 (τ_6 = +inf)
            lo = np.concatenate([np.zeros((len(self.E), 1)), fa], axis=1)     # φ(τ_{c−1} − η)
            R = N / pr
            d_eta = (-(up - lo) * R).sum(axis=1)             # d/dη per node
            dtau = np.array([(R[:, k] * fa[:, k]).sum() - (R[:, k + 1] * fa[:, k]).sum() for k in range(5)])
            g[0] = dtau.sum()
            for j in range(1, 5):
                g[j] = math.exp(th[j]) * dtau[j:].sum()
            g[5] = float((d_eta * self.E).sum())
            dg += float((d_eta * self.S).sum())
            k0 = 7
        else:
            k0 = 1
        mE, mS = P @ self.E, P @ self.S
        mEE, mSS, mES = P @ (self.E ** 2), P @ (self.S ** 2), P @ (self.E * self.S)
        k = k0
        for q in self.q:
            a, lam, gq, v = p["q"][q]
            sel = self.m[q]
            x = self.x[q][sel]
            e, s_, ee, ss, es = mE[sel], mS[sel], mEE[sel], mSS[sel], mES[sel]
            Er = x - a - lam * e - gq * s_
            ErE = x * e - a * e - lam * ee - gq * es
            ErS = x * s_ - a * s_ - lam * es - gq * ss
            Er2 = (x * x + a * a + lam * lam * ee + gq * gq * ss - 2 * x * a - 2 * x * lam * e - 2 * x * gq * s_
                   + 2 * a * lam * e + 2 * a * gq * s_ + 2 * lam * gq * es)
            g[k] = Er.sum() / v
            g[k + 1] = ErE.sum() / v
            g[k + 2] = (-0.5 / v * sel.sum() + Er2.sum() / (2 * v * v)) * (v - VAR_MIN)
            if q in LLM:
                dg += ErS.sum() / v
            k += 3
        g[6 if self.oit else 0] = dg
        return ll, g

    def ajuster(self, th0=None, H0=None, libres=None):
        """BFGS on −ll with a backtracking line search; stops on a relative gain < TOL or MAX_IT iterations. `H0` = an inverse
        Hessian to start from (the full model's, for its resamples)."""
        np = self.np
        th = np.array(self.depart() if th0 is None else th0, dtype=float)
        mask = np.ones(len(th)) if libres is None else np.array(libres, dtype=float)   # fixed coordinates never move
        ll, g = self.ll_grad(th)
        g = g * mask
        H = np.eye(len(th)) * 0.01 if H0 is None else np.array(H0, dtype=float)
        it = 0
        for it in range(1, MAX_IT + 1):
            d = H @ g
            if g @ d <= 0:
                H = np.diag(mask) * 0.01
                d = H @ g
            step, ok = 1.0, False
            while step > 1e-12:
                th2 = th + step * d
                try:                                         # a trial step too long for exp() is a failed step, never a crash
                    ll2, g2 = self.ll_grad(th2)
                except (OverflowError, ValueError, FloatingPointError):
                    step *= 0.5
                    continue
                g2 = g2 * mask
                if math.isfinite(ll2) and ll2 >= ll + 1e-4 * step * float(g @ d):
                    ok = True
                    break
                step *= 0.5
            if not ok:
                break
            s, y = th2 - th, -(g2 - g)
            gain = ll2 - ll
            th, ll, g = th2, ll2, g2
            sy = float(s @ y)
            if sy > 1e-12:
                rho = 1.0 / sy
                I = np.eye(len(th))
                H = (I - rho * np.outer(s, y)) @ H @ (I - rho * np.outer(y, s)) + rho * np.outer(s, s)
            if abs(gain) < TOL * abs(ll):
                break
        self.H = H
        return th, ll, it

    def canon(self, th):
        """The identified sign: λ(OIT) > 0 (else every λ flips: e -> −e), γ >= 0 (ς -> −ς). Without the OIT, λ of the first
        continuous index sets the sign (the comparison only reads predictions, which do not depend on it)."""
        th = list(th)
        p = self.lire(th)
        flip = (p["lo"] < 0) if self.oit else (p["q"][self.q[0]][1] < 0)
        k = 7 if self.oit else 1
        if flip:
            if self.oit:
                th[5] = -th[5]
            for j in range(len(self.q)):
                th[k + 3 * j + 1] = -th[k + 3 * j + 1]
        gi = 6 if self.oit else 0
        d = [1.0] * len(th)
        if flip:
            if self.oit:
                d[5] = -1.0
            for j in range(len(self.q)):
                d[k + 3 * j + 1] = -1.0
        if th[gi] < 0:
            d[gi] = -1.0
        th[gi] = abs(th[gi])
        if self.H is not None:                                  # the inverse Hessian in the turned coordinates
            D = self.np.array(d)
            self.H = self.H * D[:, None] * D[None, :]
        return th


def aligner(m: Modele, th, ref: dict) -> list:
    """Turn e of a model without one index the way of the full model's e: the loadings both share must agree in sign on the
    whole (Σ λ·λ_ref >= 0), else every λ of this model flips (e -> −e, the same model)."""
    c = charges(m, th)
    if sum(c[q] * ref[q] for q in c if q in ref) >= 0:
        return list(th)
    th = list(th)
    k = 7 if m.oit else 1
    if m.oit:
        th[5] = -th[5]
    for j in range(len(m.q)):
        th[k + 3 * j + 1] = -th[k + 3 * j + 1]
    return th


def charges(m: Modele, th) -> dict:
    p = m.lire(th)
    out = {q: p["q"][q][1] for q in m.q}
    if m.oit:
        out["oit"] = p["lo"]
    return out


def grille():
    import numpy as np
    lo, hi, h = GRILLE
    return np.arange(lo, hi + h / 2, h)


def post_e(m: Modele, th, data_rows=None):
    """Posterior of e on the fine grid (rows of `m`, grid), ς integrated by its Gauss-Hermite nodes; also the joint weights."""
    np = m.np
    eg = grille()
    zs, ws = gh_nodes(N_GH)
    p = m.lire(th)
    n = len(m.rows)
    L = np.zeros((n, len(eg), len(zs)))
    E3, S3 = eg[:, None], zs[None, :]
    if m.oit:
        t = np.array(p["tau"])
        eta = (p["lo"] * E3 + p["g"] * S3).ravel()
        cdf = np.concatenate([np.zeros((len(eta), 1)), ncdf(t[None, :] - eta[:, None]), np.ones((len(eta), 1))], axis=1)
        lp = np.log(np.clip(np.diff(cdf, axis=1), 1e-300, None)).reshape(len(eg), len(zs), 6)
        L[m.mo] += np.moveaxis(lp[:, :, m.c[m.mo]], 2, 0)
    for q in m.q:
        a, lam, g, v = p["q"][q]
        mu = a + lam * E3 + g * S3
        r = m.x[q][m.m[q], None, None] - mu[None]
        L[m.m[q]] += -0.5 * math.log(2 * math.pi * v) - r * r / (2 * v)
    L += (-0.5 * eg * eg)[None, :, None] + np.log(ws)[None, None, :]
    L -= L.max(axis=(1, 2), keepdims=True)
    J = np.exp(L)
    J /= J.sum(axis=(1, 2), keepdims=True)
    return J                                              # (rows, grid, ς nodes)


def quantiles_mix(cdf_rows, eg, probs):
    """Quantiles of distributions given by their CDF on the grid (linear interpolation)."""
    import numpy as np
    out = []
    for cdf in cdf_rows:
        out.append([float(np.interp(pp, cdf, eg)) for pp in probs])
    return out


def resample(n: int, seed: int = SEED, nboot: int = N_BOOT):
    import numpy as np
    rng = np.random.default_rng(seed)
    return [rng.integers(0, n, n) for _ in range(nboot)]


def _refits(data: dict, th, H, boots) -> list:
    """The full model re-fitted on each resample, from the full estimate (a top-level function: it runs in a worker)."""
    out = []
    for rows in boots:
        mb = Modele(data, rows=rows)
        t, _, _ = mb.ajuster(th, H0=H)
        out.append(mb.canon(t))
    return out


def _point(reprise: Path | None, nom: str, cle: str):
    """A checkpoint of the one-off computation (`scripts/facteur_calcul.py`): read back only for the SAME key."""
    if reprise is None:
        return None
    f = Path(reprise) / nom
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return d.get("v") if d.get("cle") == cle else None


def _poser(reprise: Path | None, nom: str, cle: str, v) -> None:
    if reprise is not None:
        Path(reprise).mkdir(parents=True, exist_ok=True)
        tmp = Path(reprise) / (nom + ".tmp")
        tmp.write_text(json.dumps({"cle": cle, "v": v}), encoding="utf-8")
        tmp.replace(Path(reprise) / nom)


def estimer(data: dict, nboot: int = N_BOOT, seed: int = SEED, log=None, paralleles: bool = True,
            reprise: Path | None = None) -> dict:
    """The full model, its resamples, the exposure per group, the acceptance criterion (one index left out at a time).
    `reprise`: a folder of checkpoints (resamples, then each index's criterion), keyed by the inputs: the computation takes
    hours on four processors, so it runs once outside the build and can resume where it stopped."""
    import numpy as np
    n = len(data["groupes"])
    cle = hashlib.sha256(json.dumps({"d": data, "n": nboot, "s": seed, "v": VERSION}, sort_keys=True).encode()).hexdigest()
    full = Modele(data)
    th, ll, it = full.ajuster()
    th = full.canon(th)
    boots = resample(n, seed, nboot)
    workers = max(1, min(4, os.cpu_count() or 1)) if paralleles else 1
    kept = _point(reprise, "reechantillonnages.json", cle)
    if kept is not None:
        thb = [np.array(t) for t in kept]
    elif workers > 1:                                         # the resamples are independent: split them over the processors
        from concurrent.futures import ProcessPoolExecutor
        parts = [boots[k::workers] for k in range(workers)]
        with ProcessPoolExecutor(max_workers=workers) as ex:
            res = list(ex.map(_refits, [data] * workers, [th] * workers, [full.H] * workers, parts))
        thb = [None] * len(boots)
        for k, part in enumerate(res):
            for j, t in enumerate(part):
                thb[k + j * workers] = t
    else:
        thb = _refits(data, th, full.H, boots)
    if kept is None:
        _poser(reprise, "reechantillonnages.json", cle, [[float(v) for v in t] for t in thb])
    if log:
        log(f"facteur: modèle complet ll {ll:.3f} en {it} itérations, {nboot} rééchantillonnages")
    lam_full = charges(full, th)
    lam_b = [charges(full, t) for t in thb]
    poids = {}
    for q in INDICES:
        vals = [d[q] for d in lam_b if q in d]
        lo, hi = (float(np.percentile(vals, CI[0])), float(np.percentile(vals, CI[1]))) if vals else (None, None)
        poids[q] = {"charge": round(lam_full[q], 4), "ic90": [round(lo, 4), round(hi, 4)],
                    "sans_poids": bool(lo is not None and lo <= 0 <= hi)}
    eg = grille()
    cdf = np.zeros((n, len(eg)))
    mean = np.zeros(n)
    for t in thb:
        J = post_e(full, t).sum(axis=2)
        cdf += np.cumsum(J, axis=1)
        mean += J @ eg
    cdf /= len(thb)
    mean /= len(thb)
    qs = quantiles_mix(cdf, eg, [PRED[0] / 100, PRED[1] / 100])
    expo = {g: {"e": round(float(mean[i]), 4), "i80": [round(qs[i][0], 4), round(qs[i][1], 4)]}
            for i, g in enumerate(data["groupes"])}
    crit = {q: v for q in INDICES if (v := _point(reprise, f"critere_{q}.json", cle)) is not None}
    todo = [q for q in INDICES if q not in crit]
    workers = max(1, min(len(todo), os.cpu_count() or 1)) if paralleles and todo else 1
    if workers > 1:                                           # the five re-fits are independent (own seeds): one process each
        from concurrent.futures import ProcessPoolExecutor, as_completed
        with ProcessPoolExecutor(max_workers=workers) as ex:
            futs = {ex.submit(critere, data, q, th, thb, boots, seed): q for q in todo}
            for f in as_completed(futs):
                crit[futs[f]] = f.result()
                _poser(reprise, f"critere_{futs[f]}.json", cle, crit[futs[f]])
                if log:
                    log(f"facteur: critère {futs[f]} calculé")
    else:
        for q in todo:
            crit[q] = critere(data, q, th, thb, boots, seed)
            _poser(reprise, f"critere_{q}.json", cle, crit[q])
    crit = {q: crit[q] for q in INDICES}
    if log:
        for q in INDICES:
            log(f"facteur: sans {q}, couverture {crit[q]['couverture']} sur {crit[q]['groupes']} groupes")
    accepte = all(ACCEPTE[0] <= c["couverture"] <= ACCEPTE[1] for c in crit.values() if c["couverture"] is not None) \
        and all(c["couverture"] is not None for c in crit.values())
    p = full.lire(th)
    return {"version": VERSION, "groupes": n, "loglik": round(ll, 4), "iterations": it, "reechantillonnages": nboot,
            "graine": seed, "parametres": [round(float(v), 8) for v in th], "gamma": round(p["g"], 4),
            "seuils_oit": [round(v, 4) for v in p["tau"]], "poids": poids, "critere": crit, "accepte": bool(accepte),
            "exposition": expo}


def combiner(full: Modele, red: Modele, t_red, t_start) -> tuple[list, list]:
    """The full model's vector with every parameter of the model without q (t_red) and q's own from t_start; and the mask of q's
    own coordinates, the only ones the measurement equation of q re-estimates (v7 section 4). The shared γ stays the reduced
    model's: q's error shared with the other language-model indices is the one they measured."""
    pr, ps = red.lire(t_red), full.lire(t_start)
    q = red.omis
    th, libre = [], []
    if q == "oit":
        th += [t_start[0], *t_start[1:5], ps["lo"], pr["g"]]
        libre += [1] * 6 + [0]
    else:
        th += [*t_red[0:6], pr["g"]]
        libre += [0] * 7
    for qq in full.q:
        if qq == q:
            a, lam, _g, v = ps["q"][qq]
            libre += [1, 1, 1]
        else:
            a, lam, _g, v = pr["q"][qq]
            libre += [0, 0, 0]
        th += [a, lam, math.log(max(v - VAR_MIN, 1e-300))]
    return th, libre


def critere(data: dict, q: str, th_full, thb_full, boots, seed: int) -> dict:
    """Coverage of index q by the model fitted without it (v7 section 4): for each resample, the model without q is re-fitted,
    then q's own measurement equation is re-estimated on that model's exposure (every other parameter fixed); q's value is
    predicted from the posterior of (e, ς) given the OTHER indices of the group. A group is covered when the predictive
    probability below its observed value (its PIT) lies between 10 and 90 %; for the OIT's classes, the share of the class's
    PIT interval [F(c − 1), F(c)] that lies between 10 and 90 %."""
    import numpy as np
    full = Modele(data)
    red = Modele(data, omis=q)
    pf = full.lire(th_full)
    th0 = ([th_full[0], *th_full[1:5], pf["lo"], pf["g"]] if red.oit else [pf["g"]])
    for qq in red.q:
        a, lam, _g, v = pf["q"][qq]
        th0 += [a, lam, math.log(max(v - VAR_MIN, 1e-300))]
    thr, _, _ = red.ajuster(th0)
    thr = red.canon(thr)
    has = {qq: np.array([v is not None for v in data["x"][qq]]) for qq in CONTINUS}
    has["oit"] = np.array([v is not None for v in data["c"]])
    autres = sum(has[qq].astype(int) for qq in INDICES if qq != q)
    rows = np.nonzero(has[q] & (autres >= MIN_AUTRES))[0]
    if len(rows) == 0:
        return {"groupes": 0, "couverture": None}
    rng = np.random.default_rng([seed, INDICES.index(q)])     # v7 4: seed 2027, one stream per index
    eg = grille()
    zs, _ = gh_nodes(N_GH)
    E3, S3 = np.repeat(eg, len(zs)), np.tile(zs, len(eg))
    probs = np.zeros((len(rows), 6))
    draws = [[] for _ in rows]
    for rws, tf in zip(boots, thb_full):
        mb = Modele(data, rows=rws, omis=q)
        t, _, _ = mb.ajuster(thr, H0=red.H)
        t = aligner(mb, mb.canon(t), charges(full, tf))
        fb = Modele(data, rows=rws)
        tc, libre = combiner(fb, mb, t, tf)
        H0 = np.diag([0.01 if f else 0.0 for f in libre])
        tq, _, _ = fb.ajuster(tc, H0=H0, libres=libre)
        pq = fb.lire(tq)
        J = post_e(red, t)[rows].reshape(len(rows), -1)  # posterior of (e, ς) given the other indices, all groups' own data
        if q == "oit":
            eta = pq["lo"] * E3 + pq["g"] * S3
            cdf = np.concatenate([np.zeros((len(eta), 1)), ncdf(np.array(pq["tau"])[None, :] - eta[:, None]),
                                  np.ones((len(eta), 1))], axis=1)
            probs += J @ np.diff(cdf, axis=1)
            continue
        cum = np.cumsum(J, axis=1)
        u = rng.random((len(rows), TIRAGES_PRED)) * cum[:, -1:]
        idx = np.minimum(np.array([np.searchsorted(cum[j], u[j], side="right") for j in range(len(rows))]), J.shape[1] - 1)
        a, lam, g, v = pq["q"][q]
        val = a + lam * E3[idx] + g * S3[idx] + math.sqrt(v) * rng.standard_normal((len(rows), TIRAGES_PRED))
        for j in range(len(rows)):
            draws[j].extend(val[j].tolist())
    lo, hi = PRED[0] / 100, PRED[1] / 100
    couvert = 0.0
    for j, r in enumerate(rows):
        if q == "oit":
            pc = probs[j] / probs[j].sum()
            c = data["c"][r]
            f0, f1 = float(pc[:c].sum()), float(pc[:c + 1].sum())
            couvert += max(0.0, min(f1, hi) - max(f0, lo)) / (f1 - f0) if f1 > f0 else 0.0
        else:
            pit = float(np.mean(np.array(draws[j]) <= data["x"][q][r]))
            couvert += 1.0 if lo <= pit <= hi else 0.0
    return {"groupes": int(len(rows)), "couverture": round(couvert / len(rows), 4)}


# --- build -----------------------------------------------------------------------------------------------------------------
def entrees(con, d: Path, textes: Path | None) -> dict:
    from . import robustesse_indices as RI
    vals = RI.collect(con, d)
    per = RI.perimetre(textes, con)
    oit = {}
    have = {t for (t,) in con.execute("SELECT table_name FROM information_schema.tables WHERE table_schema = 'core'").fetchall()}
    if "ia_oit_isco" in have:
        oit = dict(con.execute("SELECT isco, gradient FROM core.ia_oit_isco WHERE gradient IS NOT NULL").fetchall())
    return donnees(vals, oit, per)


RESULTAT = Path(__file__).resolve().parent.parent / "docs" / "robustesse" / "facteur-resultat.json"


def empreinte(data: dict) -> str:
    """Digest of the model's inputs and version: the published result is used only for the inputs it was computed on."""
    blob = json.dumps({"v": VERSION, "d": data, "k": [N_GH, N_BOOT, SEED, TOL, MAX_IT, VAR_MIN, GRILLE, TIRAGES_PRED]},
                      sort_keys=True)
    return hashlib.sha256(blob.encode()).hexdigest()


def publie(f: Path | None = None) -> dict | None:
    """The result `scripts/facteur_calcul.py` published (docs/robustesse/facteur-resultat.json), or None."""
    f = RESULTAT if f is None else Path(f)
    try:
        return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None
    except (OSError, ValueError):
        return None


def build(con, textes: Path | None, d: Path, log=None, resultat: Path | None = None) -> dict:
    """r35_facteur (key `facteur_<VERSION>`) beside the warehouse. The model is NEVER estimated here (hours of computation):
    the result published by `scripts/facteur_calcul.py` is stored when it was computed on the SAME inputs (digest), otherwise
    the block says so (`a_refaire`) and the page prints no figure of it."""
    data = entrees(con, d, textes)
    dig = empreinte(data) if data["groupes"] else None
    pub = publie(resultat)
    if len(data["groupes"]) < 30:
        res = {"version": VERSION, "absent": "moins de 30 groupes avec deux indices", "groupes": len(data["groupes"])}
    elif not pub or pub.get("version") != VERSION:
        res = {"version": VERSION, "absent": "calcul pas encore publié", "groupes": len(data["groupes"]), "empreinte": dig}
    elif pub.get("empreinte") != dig:
        res = {"version": VERSION, "absent": "calcul publié sur d'autres données", "a_refaire": True,
               "groupes": len(data["groupes"]), "empreinte": dig, "empreinte_publiee": pub.get("empreinte"),
               "calcule_le": pub.get("calcule_le")}
    else:
        res = pub
    if log:
        log(f"facteur: {res.get('absent') or 'résultat publié repris'} ({len(data['groupes'])} groupes)")
    blob = json.dumps(res, ensure_ascii=False, sort_keys=True)
    if textes is not None and Path(textes).exists():
        import duckdb
        from . import rapports as RP
        RP._texts_con.cache_clear()
        tc = duckdb.connect(str(textes))
        try:
            tc.execute("CREATE TABLE IF NOT EXISTS r35_facteur (cle VARCHAR, data VARCHAR)")
            tc.execute("DELETE FROM r35_facteur WHERE cle = ?", [f"facteur_{VERSION}"])
            tc.execute("INSERT INTO r35_facteur VALUES (?, ?)", [f"facteur_{VERSION}", blob])
        finally:
            tc.close()
        RP._texts_con.cache_clear()
    else:
        con.execute("CREATE TABLE IF NOT EXISTS core.r35_facteur (cle VARCHAR, data VARCHAR)")
        con.execute("DELETE FROM core.r35_facteur WHERE cle = ?", [f"facteur_{VERSION}"])
        con.execute("INSERT INTO core.r35_facteur VALUES (?, ?)", [f"facteur_{VERSION}", blob])
    return {k: res.get(k) for k in ("groupes", "accepte", "loglik")}


def stored(con=None, textes: Path | None = None) -> dict | None:
    """The stored result (None before the first build that computed it)."""
    import os
    from . import robustesse as RJ
    try:
        if textes is not None:
            import duckdb
            if not Path(textes).exists():
                return None
            c = duckdb.connect(str(textes), read_only=True)
            try:
                row = c.execute("SELECT data FROM r35_facteur WHERE cle = ?", [f"facteur_{VERSION}"]).fetchone()
            finally:
                c.close()
            return json.loads(row[0]) if row else None
        if con is None:
            from . import config
            from . import rapports as RP
            f = RP.textes_path(Path(os.environ.get("SUPTRACKER_DB", config.DB_PATH)))
            if not f.exists():
                return None
            c, p = RP._texts_con(str(f), f.stat().st_mtime_ns).cursor(), ""
        else:
            c, p = RJ._src(con)
            if c is None:
                return None
        row = c.execute(f"SELECT data FROM {p}r35_facteur WHERE cle = ?", [f"facteur_{VERSION}"]).fetchone()
    except Exception:  # noqa: BLE001
        return None
    return json.loads(row[0]) if row else None
