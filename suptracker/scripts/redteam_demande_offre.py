"""Red team of modules 3.3 and 3.4 in shadow (pre-registrations v27 to v33; `suptracker/robustesse_demande_offre.py`).

  DO1  the unit tests of v27 section 10, on the module's pure equations: ΔA = 0 gives no AI effect; R = 1 gives Λ = 0; ρ = 1 gives
       a zero employment-weighted sum of the AI effects; a student in L3 then in a master is counted once; a very large C saturates
       at K; a formation « sans sortie » has no leavers.
  DO2  the adoption curve, re-derived: ΔA is 0 before 2026, its sum over 2026-2035 is D, a later middle year moves it later.
  DO3  Anderson-Hsiao by an OWN two-stage least squares (constant in both stages, numpy lstsq): same ρ̂ and F = t², ρ recovered on
       crafted panels; the weak-instrument rule (type → pooled with doubled sd → uniform) and the masters' pooled law.
  DO4  draws: one generator per group = SeedSequence(2027).spawn(6), a keyed one = the nested spawn; same numbers twice; a
       truncated normal stays in its bounds.
  DO5  the other equations re-derived by own code on random arrays: Λ̄ weighted, Δln L, the stock loop with η × N, the tension
       change summed from 2026, E2's window 2031-2035, the spectral radius; the prior checks fail when a crafted family's employment
       moves too much.
  DO6  units (v30) and v39: the stock is fed by every post to fill (departures + creations, published in thousands, converted
       into persons): a crafted steady state stays exact, a growing family is re-derived, the two references are re-derived.
  DO7  the published files: the result's digest is `EMPREINTE_RESULTAT`, the faulty runs' are `EMPREINTE_FAUTIF` (v29),
       `EMPREINTE_FAUTIF_V30` and `EMPREINTE_FAUTIF_V31`; v29's run differs from v30's only in the stock criterion, v30's from
       v31's only in υ and the laws' means, v31's from v32's stopped run only in the continuation shares and leavers per type and
       the masters' links (v32), the stopped run from v33's run only in the masters' links (v33, `EMPREINTE_ARRETE_V32`), v33's
       run from v34's only in the leavers per type (v34, `EMPREINTE_FAUTIF_V33`: a published zero capacity read as absent),
       v34's run from v35's only in the leavers per type (v35, `EMPREINTE_FAUTIF_V34`: a published zero candidate count
       skipped), v35's run from v36's stopped run only in the leavers per type and the continuation-source counts (v36,
       `EMPREINTE_FAUTIF_V35`: a masked InserJeunes row skipped in a BTS's single-row link), the stopped run from the result only
       in the version (v37, `EMPREINTE_ARRETE_V36`), v37's run from the result only in the stock criterion (v39, `EMPREINTE_V37`:
       the stock fed by every post to fill, references published); v29 to v39 are registered with their files' digests; every verdict follows its parts and thresholds; `stored` refuses an altered
       copy.
  DO8  the gate: no projection while `porte.franchie` is false (v27 section 13).
  DO9  the method page: it follows the file (a verdict changed in a copy changes the sentence), escapes what it prints, names every
       type, and its rendering imports no numpy.
  DO10 real data: the calculation redone gives the published result exactly; every latest-campaign Parcoursup formation and every
       MonMaster formation is there. Only on the InserSup rows it was computed on (`EMPREINTE_INSERSUP`, digest order-independent
       and value-sensitive, checked on crafted rows): the ministry republished InserSup on 17 December 2026 (v60), the result
       stands as published there (IT8's precedent), the formation count still checked.
  DO11 mutation test: every seeded bug is caught.
  DO12 the two code faults of v31 (Codex): a ρ_C law's mean is its TRUNCATED expectation (own numerical integration of the density
       on [0, 0.99], the published laws included: 0.500 for the pooled one), the υ residuals read it (own residuals on crafted
       panels), and π weighs each FAP-2009 code of a ROME code equally before summing by family (H2912: 1/3 D1Z, 2/3 D6Z; own
       re-derivation on random crafted links). v32: a school's socle cell keeps its continuers `c` (a crafted InserSup row read by
       `robustesse_socle._ecole`), and a cell with `n` and `c` reads `c / (n + c)` (source « insersup »). v33: a master's title is
       its latest session's whatever the rows' order (`mention_recente`, every permutation of crafted rows).

Run: python scripts/redteam_demande_offre.py [--real]
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
import subprocess
import sys
import tempfile
import types
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
SRC = {"d": ROOT / "suptracker" / "robustesse_demande_offre.py", "m": ROOT / "suptracker" / "methode_robustesse.py",
       "s": ROOT / "suptracker" / "robustesse_socle.py"}
CHECKS = []


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


def load(key: str, src: str, extra: dict | None = None):
    m = types.ModuleType(f"suptracker._rt_{key}")
    m.__file__, m.__package__ = str(SRC[key]), "suptracker"
    exec(compile(src, str(SRC[key]), "exec"), m.__dict__)
    for k, v in (extra or {}).items():
        setattr(m, k, v)
    return m


class Ctx:
    def __init__(self, real: bool, src: dict | None = None):
        self.real = real
        self.src = src or {k: p.read_text(encoding="utf-8") for k, p in SRC.items()}
        self.D = load("d", self.src["d"])
        self._M = None
        self._S = None

    @property
    def S(self):
        if self._S is None:
            self._S = load("s", self.src["s"])
        return self._S

    @property
    def M(self):
        if self._M is None:
            self._M = load("m", self.src["m"], {"DO": self.D})
        return self._M


@check("DO1 the unit tests of v27 section 10 hold on the module's equations")
def do1(c: Ctx):
    D = c.D
    rng = np.random.default_rng(11)
    n, F = 300, 6
    a, R, w = rng.normal(0, 1, F), np.array([0, .5, 1, 0, .5, 0.]), rng.uniform(1, 9, F)
    u, lam, rho = rng.normal(0, .2, (n, F)), rng.normal(0, .15, n), rng.uniform(0, 1, n)
    dA = D.delta_A(rng.uniform(.2, .8, n), rng.uniform(2027, 2032, n))
    L = D.lambda_familles(lam, R, a, u)
    Lb = D.lambda_moyen(L, w)
    bad = []
    if np.abs(D.choc_ia(L, Lb, rho, np.zeros_like(dA))).max() != 0:
        bad.append("ΔA = 0")
    if np.abs(L[:, R == 1]).max() != 0:
        bad.append("R = 1")
    ch1 = D.choc_ia(L, Lb, np.ones(n), dA)
    if np.abs(np.einsum("dft,f->dt", ch1, w)).max() > 1e-12:
        bad.append("ρ = 1")
    # a cohort of 100 entering a licence: 60 go on to a master, all 60 graduate there; 40 leave after the licence
    lic = float(D.sortants(None, 1.0, 100.0, 1.0, 0.6, 3))
    mas = float(D.sortants(None, 1.0, 60.0, 1.0, 0.0, 2))
    if abs(lic + mas - 100.0) > 1e-9:
        bad.append(f"L3 + master {lic + mas}")
    if float(D.sortants(50.0, 0.5, 1e9, 1.0, 0.0, 2)) != 50.0:
        bad.append("C large not saturated at K")
    if float(np.sum(D.sortants(50.0, 0.5, 500.0, 1.0, 0.0, None))) != 0.0:
        bad.append("sans sortie has leavers")
    return not bad, f"failed {bad}"


@check("DO2 the adoption curve: 0 before 2026, sums to D, a later middle year moves it later")
def do2(c: Ctx):
    D = c.D
    Dv, tm = np.array([.2, .5, .8, .8]), np.array([2027., 2029.5, 2032., 2027.])
    dA = D.delta_A(Dv, tm)
    ann = list(D.ANNEES)
    own = np.zeros_like(dA)
    Fl = lambda t, m: 1 / (1 + math.exp(-0.8 * (t - m)))   # noqa: E731
    for i in range(len(Dv)):
        den = Fl(2035, tm[i]) - Fl(2025, tm[i])
        for j, t in enumerate(ann):
            own[i, j] = 0.0 if t < 2026 else Dv[i] * (Fl(t, tm[i]) - Fl(t - 1, tm[i])) / den
    bad = []
    if np.abs(dA - own).max() > 1e-12:
        bad.append("formula")
    if np.abs(dA.sum(1) - Dv).max() > 1e-12:
        bad.append("sum")
    if dA[:, ann.index(2025)].any():
        bad.append("2025")
    late, early = D.delta_A(np.array([.5]), np.array([2032.]))[0], D.delta_A(np.array([.5]), np.array([2027.]))[0]
    if not (np.argmax(late) > np.argmax(early)):
        bad.append("t_m")
    return not bad, f"failed {bad}; max gap {np.abs(dA - own).max():.2e}"


def own_2sls(y, x, z):
    """Two stages with a constant: x on (1, z); y on (1, x̂); F = t² of z in the first stage."""
    n = len(y)
    Z = np.column_stack([np.ones(n), z])
    g, *_ = np.linalg.lstsq(Z, x, rcond=None)
    xh = Z @ g
    b, *_ = np.linalg.lstsq(np.column_stack([np.ones(n), xh]), y, rcond=None)
    res = x - xh
    s2 = res @ res / (n - 2)
    var = s2 * np.linalg.inv(Z.T @ Z)[1, 1]
    return float(b[1]), float(g[1] ** 2 / var)


def panel(rng, n, rho, dev=1.5, fili="BTS"):
    mu = rng.normal(5, 1, n)
    x = np.zeros((n, 4))
    x[:, 0] = mu + rng.normal(0, dev, n)
    for t in range(1, 4):
        x[:, t] = (1 - rho) * mu + rho * x[:, t - 1] + rng.normal(0, .2, n)
    return [{"source": "parcoursup", "fili": fili, "C": {2022 + t: float(math.exp(min(x[i, t], 12))) for t in range(4)}}
            for i in range(n)]


@check("DO3 Anderson-Hsiao: own 2SLS agrees, ρ recovered, weak instruments fall back as written")
def do3(c: Ctx):
    D = c.D
    rng = np.random.default_rng(5)
    bad = []
    for rho in (0.3, 0.6, 0.9):
        fs = panel(rng, 6000, rho)
        p = D.panel_ah(fs)["BTS"]
        r_m, f_m = D._ah(D._dm(p["y"]), D._dm(p["x"]), D._dm(p["z"]))
        r_o, f_o = own_2sls(p["y"], p["x"], p["z"])
        if abs(r_m - r_o) > 1e-8 or abs(f_m - f_o) / f_o > 1e-6:
            bad.append(f"ρ {rho}: module ({r_m:.6f}, {f_m:.2f}) own ({r_o:.6f}, {f_o:.2f})")
        if abs(r_m - rho) > 0.03:
            bad.append(f"ρ {rho} not recovered: {r_m:.3f}")
    # a strong type, a weak type (no initial deviation): the weak one takes the pooled law, sd doubled
    fs = panel(rng, 4000, 0.6, 1.5, "BTS") + panel(rng, 300, 0.6, 0.0, "IFSI")
    est = D.estime_rho_c(D.panel_ah(fs), n_boot=50)
    lb, li, lm = est["lois"]["BTS"], est["lois"]["IFSI"], est["lois"]["master"]
    if est["par_type"]["IFSI"]["F"] >= D.F_FAIBLE:
        bad.append("crafted weak type is not weak")
    if lb["source"] != "type" or li["source"] != "commune" or lm["source"] != "commune":
        bad.append(f"sources {lb['source']} {li['source']} {lm['source']}")
    cm = est["commune"]
    if abs(li["et"] - 2 * max(2 * cm["se"], D.RHO_C_MIN_ET)) > 1e-12 or abs(li["moyenne"] - cm["rho"]) > 1e-12:
        bad.append("pooled law not doubled")
    if abs(lb["et"] - max(2 * est["par_type"]["BTS"]["se"], D.RHO_C_MIN_ET)) > 1e-12:
        bad.append("type law sd")
    weak = D.loi_rho_c({"rho": .5, "F": 1.0, "se": .1}, {"rho": .5, "F": 2.0, "se": .1})
    if weak["loi"] != "uniforme" or weak["bornes"] != [0.0, 0.99]:
        bad.append("pooled weak not uniform")
    return not bad, f"failed {bad}"


@check("DO4 draws: generators keyed as written, reproducible, truncation in bounds")
def do4(c: Ctx):
    D = c.D
    bad = []
    kids = np.random.SeedSequence(2027).spawn(6)
    for i, g in enumerate(D.GROUPES):
        a = D._gen(g).random(5)
        b = np.random.Generator(np.random.PCG64(kids[i])).random(5)
        if not np.array_equal(a, b):
            bad.append(f"group {g}")
    nested = np.random.SeedSequence(2027).spawn(6)[3].spawn(3)[2].spawn(4)[3]
    if not np.array_equal(D._gen("comportement", 2, 3).random(5), np.random.Generator(np.random.PCG64(nested)).random(5)):
        bad.append("keyed generator")
    t = D._tronquee(np.random.default_rng(1), 0.95, 0.5, 0.0, 0.99, 20000)
    if t.min() < 0 or t.max() > 0.99:
        bad.append("truncation")
    fams = [{"code": f"F{i}", "beta_bc": 0.0, "beta_cr": 0.0, "g": 0.0, "d": 0.03} for i in range(3)]
    expo = {"a": {f["code"]: 0.0 for f in fams}, "se": {f["code"]: 0.1 for f in fams}}
    lois = {"BTS": {"loi": "uniforme", "bornes": [0.0, 0.99]}}
    x1 = D.tire_familles(fams, expo, 50, 0.01, 0.02, lois, {"loi": "demi-normale"})
    x2 = D.tire_familles(fams, expo, 50, 0.01, 0.02, lois, {"loi": "demi-normale"})
    if any(not np.array_equal(x1[k], x2[k]) for k in x1 if k != "rho_c"):
        bad.append("not reproducible")
    if not np.array_equal(x1["lambda_ia"], D._gen("technologie").normal(0.0, D.LAMBDA_ET, 50)):
        bad.append("λ_IA not first in the technology generator")
    return not bad, f"failed {bad}"


@check("DO5 the other equations re-derived; the prior checks can fail")
def do5(c: Ctx):
    D = c.D
    rng = np.random.default_rng(9)
    n, F = 40, 5
    ann = list(D.ANNEES)
    T = len(ann)
    bad = []
    L, w = rng.normal(0, 1, (n, F)), rng.uniform(1, 5, F)
    if np.abs(D.lambda_moyen(L, w) - (L * w).sum(1) / w.sum()).max() > 1e-12:
        bad.append("Λ̄")
    g, eg, z, ch, nn = rng.normal(0, .01, F), rng.normal(0, .01, (n, F, T)), rng.normal(0, .01, (n, F)), \
        rng.normal(0, .01, (n, F, T)), rng.normal(0, .01, (n, F, T))
    own = g[None, :, None] + eg + z[:, :, None] + ch + nn
    if np.abs(D.delta_ln_emploi(g, eg, z, ch, nn) - own).max() > 1e-15:
        bad.append("Δln L")
    N0, d = rng.uniform(100, 200, F), rng.uniform(.01, .05, F)
    flux, eta = rng.uniform(0, 5, (n, F, 4)), rng.normal(0, .02, (n, F, 4))
    Nm = D.stock(N0[None, :], d, flux, eta)
    No = np.zeros((n, F, 5))
    No[:, :, 0] = N0
    for t in range(4):
        No[:, :, t + 1] = No[:, :, t] * (1 - d) + flux[:, :, t] + eta[:, :, t] * No[:, :, t]
    if np.abs(Nm - No).max() > 1e-9:
        bad.append("stock")
    h, dl, dn = rng.uniform(0, 2, n), rng.normal(0, .02, (n, F, T)), rng.normal(0, .02, (n, F, T))
    ot = np.zeros((n, F, T))
    acc = np.zeros((n, F))
    for j, a in enumerate(ann):
        if a >= 2026:
            acc = acc + (dl[:, :, j] - dn[:, :, j])
        ot[:, :, j] = h[:, None] * acc
    if np.abs(D.variation_tension(h, dl, dn) - ot).max() > 1e-12:
        bad.append("tension")
    win = [j for j, a in enumerate(ann) if 2031 <= a <= 2035]
    de = rng.normal(-0.021, 0.03, (400, F, T))   # five-year sums near ln 0.9, so a shifted window changes E2
    if np.abs(D.e2(de) - (de[:, :, win].sum(-1) < math.log(0.9)).mean(0)).max() > 0:
        bad.append("E2")
    rc = rng.uniform(0, .99, (n, 3))
    if np.abs(D.rayon_spectral(rc, d) - np.maximum(rc.max(1), (1 - d).max())).max() > 0:
        bad.append("rayon")
    # prior checks on crafted families: a scenario sensitivity of 0.2 a year moves the employment far beyond ±35 % in five years
    fams = [{"code": f"F{i}", "beta_bc": (0.2 if i == 0 else 0.0), "beta_cr": 0.0, "g": 0.0, "d": 0.03} for i in range(2)]
    expo = {"a": {f["code"]: 0.0 for f in fams}, "se": {f["code"]: 0.0 for f in fams}}
    calm = D.controles_prealables([{**f, "beta_bc": 0.0} for f in fams], expo, {"F0": 0.0, "F1": 0.0}, np.ones(2), 0.0,
                                  0.0, ["BTS"], n=2000)
    loud = D.controles_prealables(fams, expo, {"F0": 0.0, "F1": 0.0}, np.ones(2), 0.0, 0.0, ["BTS"], n=2000)
    if not calm["reussis"] or loud["reussis"] or loud["emploi"]["reussi"]:
        bad.append(f"prior checks calm {calm['reussis']} loud {loud['reussis']}")
    return not bad, f"failed {bad}"


@check("DO6 units (v30) and the v39 stock: every post to fill in persons, a growing family and the references re-derived")
def do6(c: Ctx):
    D = c.D
    # v39 steady state in persons: N = 1,000,000, d = 0.02, posts to fill = departures 220 thousand + creations 0 over 11 years
    # = 20,000 a year = d × N; the entrants (150 thousand) alone would make it shrink (v37's rule)
    fams = [{"code": "A", "d": 0.02, "debutants": 150.0, "departs": 220.0, "creations": 0.0}]
    emp = {"annees": tuple(range(2004, 2025)), "emploi": np.full((1, 21), 1_000_000.0)}
    r = D.reconstitue_stock(fams, emp)
    bad = []
    if not (r["reussi"] and r["ecart_median_2024"] < 1e-9):
        bad.append(f"steady state {r['reussi']} {r['ecart_median_2024']:.3g}")
    # growing family: creations 110 thousand over 11 years on top of the departures -> + 10,000 a year exactly
    g = [{"code": "B", "d": 0.02, "debutants": 150.0, "departs": 220.0, "creations": 110.0}]
    E = np.array([[1_000_000.0 + 10_000.0 * max(0, a - 2015) for a in range(2004, 2025)]])
    rg = D.reconstitue_stock(g, {"annees": tuple(range(2004, 2025)), "emploi": E})
    N, want = 1_000_000.0, []
    for t in range(10):
        want.append(N)
        N = N * 0.98 + 30_000.0
    obs = E[0, 11:21]
    mine = [float(abs(w - o) / o <= 0.10) for w, o in zip(want, obs)]
    if [rg["parts"][str(2015 + t)] for t in range(10)] != mine:
        bad.append(f"growing family {rg['parts']}")
    if abs(float(D.postes_a_pourvoir(g)[0]) - 30_000.0) > 1e-9 or abs(float(D.autres_entrants(g)[0]) - 16_363.636363636364) > 1e-6:
        bad.append("posts to fill / other entrants")
    # the references (v39 3): the 2015 employment held, and the 2005-2015 trend of each family
    E2 = np.array([[100.0 * 1.02 ** (a - 2004) for a in range(2004, 2025)]])
    r2 = D.reconstitue_stock(fams, {"annees": tuple(range(2004, 2025)), "emploi": E2})
    held = {str(2015 + t): float(abs(E2[0, 11] - E2[0, 11 + t]) / E2[0, 11 + t] <= 0.10) for t in range(10)}
    if r2["reperes"]["emploi_initial"] != held or set(r2["reperes"]["tendance_passee"].values()) != {1.0} or \
            r2["reperes"]["tendance_annees"] != [2005, 2015]:
        bad.append(f"references {r2['reperes']}")
    # a trend that stops in 2010: the 2005-2015 slope is not the 2010-2015 one
    E3 = np.array([[100.0 * 1.05 ** (min(a, 2010) - 2004) for a in range(2004, 2025)]])
    r3 = D.reconstitue_stock(fams, {"annees": tuple(range(2004, 2025)), "emploi": E3})
    pente = np.log(E3[0, 11] / E3[0, 1]) / 10
    tend = {str(2015 + t): float(abs(E3[0, 11] * np.exp(pente * t) - E3[0, 11 + t]) / E3[0, 11 + t] <= 0.10) for t in range(10)}
    if r3["reperes"]["tendance_passee"] != tend or min(tend.values()) != 0.0:
        bad.append(f"trend reference {r3['reperes']['tendance_passee']}")
    return not bad, f"failed {bad}" if bad else f"criterion {r['reussi']}, gap 2024 {r['ecart_median_2024']:.3g}; growing family and references re-derived"


def _diff(a, b, p=""):
    out = []
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            out += _diff(a.get(k), b.get(k), f"{p}/{k}")
    elif a != b:
        out.append(p)
    return out


REPRO_REL = 1e-9   # DO10: a reproduced float may differ from the published one by this relative gap, no more


def _ecarts(a, b, p="") -> tuple[list, float]:
    """DO10: the paths where a and b differ (floats beyond REPRO_REL, anything else at all) and the largest relative float gap."""
    if isinstance(a, dict) and isinstance(b, dict):
        out, m = [], 0.0
        for k in sorted(set(a) | set(b)):
            o, e = _ecarts(a.get(k), b.get(k), f"{p}/{k}")
            out += o
            m = max(m, e)
        return out, m
    if isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        out, m = [], 0.0
        for i, (x, y) in enumerate(zip(a, b)):
            o, e = _ecarts(x, y, f"{p}/{i}")
            out += o
            m = max(m, e)
        return out, m
    if isinstance(a, float) and isinstance(b, float) and not isinstance(a, bool):
        if a == b:
            return [], 0.0
        e = abs(a - b) / max(abs(a), abs(b))
        return ([p] if e > REPRO_REL else []), e
    return ([] if a == b else [p]), 0.0


@check("DO7 the published files: digests, v29 to v39 registered, each rerun differs only where declared, verdicts follow their figures")
def do7(c: Ctx):
    D, M = c.D, c.M
    bad = []
    if not D.RESULTAT.exists() or hashlib.sha256(D.RESULTAT.read_bytes()).hexdigest() != D.EMPREINTE_RESULTAT:
        bad.append("result digest")
    if not D.RESULTAT_FAUTIF.exists() or hashlib.sha256(D.RESULTAT_FAUTIF.read_bytes()).hexdigest() != D.EMPREINTE_FAUTIF:
        bad.append("faulty digest")
    if not D.RESULTAT_FAUTIF_V30.exists() or \
            hashlib.sha256(D.RESULTAT_FAUTIF_V30.read_bytes()).hexdigest() != D.EMPREINTE_FAUTIF_V30:
        bad.append("v30 faulty digest")
    reg = {e[0]: e for e in M.PREENREGISTREMENT}
    for v in ("29", "30", "31", "32", "33", "34", "35", "36", "37", "38", "39"):
        e = reg.get(v)
        if not e or hashlib.sha256((ROOT / e[2]).read_bytes()).hexdigest() != e[3]:
            bad.append(f"v{v} not registered")
    r, f = json.loads(D.RESULTAT.read_text()), json.loads(D.RESULTAT_FAUTIF.read_text())
    f30 = json.loads(D.RESULTAT_FAUTIF_V30.read_text())
    if not D.RESULTAT_FAUTIF_V31.exists() or \
            hashlib.sha256(D.RESULTAT_FAUTIF_V31.read_bytes()).hexdigest() != D.EMPREINTE_FAUTIF_V31:
        bad.append("v31 faulty digest")
    f31 = json.loads(D.RESULTAT_FAUTIF_V31.read_text())
    if not D.RESULTAT_ARRETE_V32.exists() or \
            hashlib.sha256(D.RESULTAT_ARRETE_V32.read_bytes()).hexdigest() != D.EMPREINTE_ARRETE_V32:
        bad.append("v32 stopped digest")
    a32 = json.loads(D.RESULTAT_ARRETE_V32.read_text())
    if not D.RESULTAT_FAUTIF_V33.exists() or \
            hashlib.sha256(D.RESULTAT_FAUTIF_V33.read_bytes()).hexdigest() != D.EMPREINTE_FAUTIF_V33:
        bad.append("v33 faulty digest")
    f33 = json.loads(D.RESULTAT_FAUTIF_V33.read_text())
    if not D.RESULTAT_FAUTIF_V34.exists() or \
            hashlib.sha256(D.RESULTAT_FAUTIF_V34.read_bytes()).hexdigest() != D.EMPREINTE_FAUTIF_V34:
        bad.append("v34 faulty digest")
    f34 = json.loads(D.RESULTAT_FAUTIF_V34.read_text())
    if not D.RESULTAT_FAUTIF_V35.exists() or \
            hashlib.sha256(D.RESULTAT_FAUTIF_V35.read_bytes()).hexdigest() != D.EMPREINTE_FAUTIF_V35:
        bad.append("v35 faulty digest")
    f35 = json.loads(D.RESULTAT_FAUTIF_V35.read_text())
    if not D.RESULTAT_ARRETE_V36.exists() or \
            hashlib.sha256(D.RESULTAT_ARRETE_V36.read_bytes()).hexdigest() != D.EMPREINTE_ARRETE_V36:
        bad.append("v36 stopped digest")
    a36 = json.loads(D.RESULTAT_ARRETE_V36.read_text())
    if not D.RESULTAT_V37.exists() or hashlib.sha256(D.RESULTAT_V37.read_bytes()).hexdigest() != D.EMPREINTE_V37:
        bad.append("v37 digest")
    r37 = json.loads(D.RESULTAT_V37.read_text())
    extra = [p for p in _diff(f30, f) if not (p.startswith("/criteres/stock/") or p.startswith("/preenregistrement/"))]
    if extra:
        bad.append(f"v30 differs from v29 outside the stock {extra[:3]}")
    extra = [p for p in _diff(f31, f30) if not (p.startswith("/upsilon/") or p.startswith("/preenregistrement/")
                                                 or (p.startswith("/rho_c/lois/") and p.endswith("/esperance")))]
    if extra:
        bad.append(f"v31 differs from v30 outside υ and the laws' means {extra[:3]}")
    pours = ("q_pours", "sortants", "sortants_sans_lien", "part_sortants_sans_lien")
    lien = ("sans_lien", "sortants_sans_lien", "part_sortants_sans_lien")
    extra = [p for p in _diff(a32, f31) if not (p.startswith("/preenregistrement/") or
                                                (p.startswith("/formations/par_type/") and p.split("/")[4] in pours)
                                                or (p.startswith("/formations/par_type/master/") and p.split("/")[4] in lien))]
    if extra:
        bad.append(f"v32 differs from v31 outside the continuation shares and the masters' links {extra[:3]}")
    extra = [p for p in _diff(f33, a32) if not (p.startswith("/preenregistrement/") or
                                                (p.startswith("/formations/par_type/master/") and p.split("/")[4] in lien))]
    if extra:
        bad.append(f"v33 differs from v32's stopped run outside the masters' links {extra[:3]}")
    sorties = ("sortants", "sortants_sans_lien", "part_sortants_sans_lien")
    extra = [p for p in _diff(f34, f33) if not (p.startswith("/preenregistrement/") or
                                                (p.startswith("/formations/par_type/") and p.split("/")[4] in sorties))]
    if extra:
        bad.append(f"v34 differs from v33's run outside the leavers per type {extra[:3]}")
    extra = [p for p in _diff(f35, f34) if not (p.startswith("/preenregistrement/") or
                                                (p.startswith("/formations/par_type/") and p.split("/")[4] in sorties))]
    if extra:
        bad.append(f"v35 differs from v34's run outside the leavers per type {extra[:3]}")
    extra = [p for p in _diff(a36, f35) if not (p.startswith("/preenregistrement/") or
                                                (p.startswith("/formations/par_type/") and p.split("/")[4] in sorties + ("q_pours",)))]
    if extra:
        bad.append(f"v36 differs from v35's run outside the leavers and the continuation sources {extra[:3]}")
    extra = [p for p in _diff(r37, a36) if not p.startswith("/preenregistrement/")]
    if extra:
        bad.append(f"v37 differs from v36's stopped run outside the version {extra[:3]}")
    extra = [p for p in _diff(r, r37) if not (p.startswith("/preenregistrement/") or p.startswith("/criteres/stock/"))]
    if extra:
        bad.append(f"v39 differs from v37's run outside the stock criterion {extra[:3]}")
    if not all("esperance" in l for l in r["rho_c"]["lois"].values()):
        bad.append("a law without its mean")
    if r["preenregistrement"]["version"] != "39" or r.get("projection") is not None:
        bad.append("not the v39 run, or a projection present")
    cp = r["controles_prealables"]
    e_ok = all(v >= cp["emploi"]["seuil"] for v in cp["emploi"]["parts"].values())
    if e_ok != cp["emploi"]["reussi"] or (cp["ia"]["part"] >= cp["ia"]["seuil"]) != cp["ia"]["reussi"] or \
            (cp["rayon"]["part"] >= cp["rayon"]["seuil"]) != cp["rayon"]["reussi"] or \
            cp["reussis"] != (cp["emploi"]["reussi"] and cp["ia"]["reussi"] and cp["rayon"]["reussi"]):
        bad.append("prior verdicts")
    st = r["criteres"]["stock"]
    if st["reussi"] != all(v >= st["seuil"] for v in st["parts"].values()) or sorted(st["parts"]) != [str(a) for a in range(2015, 2025)]:
        bad.append("stock verdict")
    if r["criteres"]["t1"]["reussi"] != all(v not in (None, "raté") for v in r["criteres"]["t1"]["verdicts"].values()):
        bad.append("T1 verdict")
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "x.json"
        p.write_bytes(D.RESULTAT.read_bytes().replace(b'"reussi": false', b'"reussi": true', 1))
        try:
            D.stored(p)
            bad.append("an altered copy is read")
        except ValueError:
            pass
    return not bad, f"failed {bad}"


@check("DO8 the gate: no projection while the version-2 gate is closed")
def do8(c: Ctx):
    D = c.D
    bad = []
    if D.porte_ouverte():
        return True, "the gate is open: nothing to check here (a new version decides)"
    try:
        D.projection()
        bad.append("projection ran")
    except PermissionError:
        pass
    except Exception as e:  # noqa: BLE001
        bad.append(f"wrong refusal {type(e).__name__}")
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "v16.json"
        p.write_text(json.dumps({"porte": {"franchie": True}}))
        if not D.porte_ouverte(p):
            bad.append("open gate not read")
        p.write_text(json.dumps({"porte": {"franchie": False}}))
        if D.porte_ouverte(p):
            bad.append("closed gate read as open")
    return not bad, f"failed {bad}"


def _render(c: Ctx, r: dict) -> str:
    D = c.D
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "r.json"
        body = json.dumps(r, ensure_ascii=False, sort_keys=True, indent=1).encode()
        p.write_bytes(body)
        old = (D.RESULTAT, D.EMPREINTE_RESULTAT)
        D.RESULTAT, D.EMPREINTE_RESULTAT = p, hashlib.sha256(body).hexdigest()
        try:
            return c.M.demande_offre_html()
        finally:
            D.RESULTAT, D.EMPREINTE_RESULTAT = old


RATE39 = "Raté : le module de l'offre n'est pas accepté."   # v39's own sentence (v43 and v44 print their own verdicts)


@check("DO9 the method page follows the file, escapes, names every type, imports no numpy")
def do9(c: Ctx):
    bad = []
    r = json.loads(c.D.RESULTAT.read_text())
    h = _render(c, r)
    if (RATE39 in h) == r["criteres"]["stock"]["reussi"]:
        bad.append("stock sentence")
    r2 = copy.deepcopy(r)
    r2["criteres"]["stock"]["reussi"] = not r["criteres"]["stock"]["reussi"]
    if (RATE39 in _render(c, r2)) == r2["criteres"]["stock"]["reussi"]:
        bad.append("stock sentence does not follow the file")
    r3 = copy.deepcopy(r)
    r3["controles_prealables"]["reussis"] = not r["controles_prealables"]["reussis"]
    word = "réussis" if r3["controles_prealables"]["reussis"] else "ratés"
    if f"<strong>{word}</strong>" not in _render(c, r3):
        bad.append("prior sentence does not follow the file")
    r4 = copy.deepcopy(r)
    r4["criteres"]["t1"]["verdicts"]["t1p-resultat.json"] = "<b>x</b>"
    if "<b>x</b>" in _render(c, r4):
        bad.append("T1 verdict not escaped")
    r5 = copy.deepcopy(r)
    r5["rho_c"]["lois"]["Inconnu"] = r5["rho_c"]["lois"]["BTS"]
    try:
        _render(c, r5)
        bad.append("unknown type printed")
    except ValueError:
        pass
    r6 = copy.deepcopy(r)
    r6["rho_c"]["lois"]["BTS"]["esperance"] = 0.4321
    cell = 'data-label="Moyenne de la loi">0,43<'
    if cell not in _render(c, r6) or cell in h:
        bad.append("the law's mean does not follow the file")
    prog = ("import sys; sys.path.insert(0, %r); from suptracker import methode_robustesse as M; M.demande_offre_html(); "
            "print('numpy' in sys.modules)") % str(ROOT)
    out = subprocess.run([sys.executable, "-c", prog], capture_output=True, text=True, timeout=300)
    if out.returncode != 0 or out.stdout.strip() != "False":
        bad.append(f"rendering imports numpy or fails: {out.stdout.strip()} {out.stderr[-200:]}")
    return not bad, f"failed {bad}"


@check("DO10 real data: the calculation redone gives the published result; every formation is there")
def do10(c: Ctx):
    import duckdb
    D = c.D
    # the InserSup digest: the same rows in any order give the same digest, one changed value another (crafted, always run)
    m = duckdb.connect()
    m.execute("CREATE TABLE t (a VARCHAR, b DOUBLE)")
    m.execute("INSERT INTO t VALUES ('x', 1.5), ('y', 2.0), ('z', NULL)")
    d0 = D.empreinte_insersup(m, "t")
    m.execute("CREATE TABLE u AS SELECT * FROM t ORDER BY a DESC")
    m.execute("CREATE TABLE v AS SELECT a, CASE WHEN a = 'y' THEN 2.5 ELSE b END AS b FROM t")
    if d0 != D.empreinte_insersup(m, "u") or d0 == D.empreinte_insersup(m, "v") or len(d0 or "") != 64:
        return False, "the InserSup digest depends on the rows' order or misses a changed value"
    if not c.real:
        return True, "InserSup digest checked on crafted rows; reproduction skipped (no --real)"
    from suptracker import config
    con = duckdb.connect(str(config.DB_PATH), read_only=True)
    pub = json.loads(D.RESULTAT.read_text())
    s = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
    nps = con.execute("SELECT count(DISTINCT cod_aff_form) FROM core.formation_year WHERE session = ?", [s]).fetchone()[0]
    nmm = con.execute("SELECT count(DISTINCT ifc) FROM core.monmaster WHERE ifc IS NOT NULL").fetchone()[0]
    if D.empreinte_insersup(con) != D.EMPREINTE_INSERSUP:
        # v60: the ministry republished InserSup on 17 December 2026; the result stands as computed (IT8's precedent)
        n = pub["formations"]["n"]
        return n == nps + nmm, ("the InserSup rows changed since 16 December 2026: the published result stands as computed (said, "
                                f"not re-run); formations {n} = {nps} Parcoursup + {nmm} MonMaster")
    new = json.loads(json.dumps(D.calcule(con), ensure_ascii=False, sort_keys=True, default=float))
    # floats within REPRO_REL (another numpy build or CPU sums in another order: 2.5.3 here, 2.5.5 on the CI's runners), every
    # other leaf exact; the largest relative gap is printed (IT8's precedent: exact where reproduced, a tolerance elsewhere)
    gaps, ecart = _ecarts(new, pub)
    gaps = [p for p in gaps if not p.startswith("/preenregistrement")]
    n = pub["formations"]["n"]
    ok = not gaps and n == nps + nmm
    return ok, f"differences {gaps[:5]}; largest relative float gap {ecart:.1e}; formations {n} = {nps} Parcoursup + {nmm} MonMaster"


def _esperance_num(m: float, s: float, a: float = 0.0, b: float = 0.99, n: int = 200_001) -> float:
    x = np.linspace(a, b, n)
    w = np.exp(-0.5 * ((x - m) / s) ** 2)
    return float(np.sum((x * w)[1:] + (x * w)[:-1]) / np.sum(w[1:] + w[:-1]))   # trapezoids on an even grid


@check("DO12 v31: a law's mean is its truncated expectation, υ reads it, π weighs each FAP-2009 code equally")
def do12(c: Ctx):
    D = c.D
    bad = []
    rng = np.random.default_rng(31)
    for m, s in [(4.735102140107362, 8.140356163146881), (0.9724249471053829, 0.25873300600749943),
                 (-0.5716366372666962, 0.11900543012107688)] + [(float(rng.uniform(-3, 4)), float(rng.uniform(0.05, 9))) for _ in range(8)]:
        e, o = D.esperance_loi({"loi": "normale tronquée", "moyenne": m, "et": s}), _esperance_num(m, s)
        if abs(e - o) > 1e-6:
            bad.append(f"mean of N({m:.3f}, {s:.3f}) {e:.5f} vs {o:.5f}")
    if abs(D.esperance_loi({"loi": "uniforme"}) - 0.495) > 1e-12:
        bad.append("uniform's mean")
    if D.RESULTAT.exists():
        for t, l in json.loads(D.RESULTAT.read_text())["rho_c"]["lois"].items():
            if l["loi"] != "uniforme" and abs(l.get("esperance", 9) - _esperance_num(l["moyenne"], l["et"])) > 1e-6:
                bad.append(f"published mean of {t}")
    lois = {"A": {"loi": "normale tronquée", "moyenne": 4.735, "et": 8.14}, "B": {"loi": "uniforme"}}
    rm = D.rho_moyens(copy.deepcopy(lois))
    if abs(rm["A"] - _esperance_num(4.735, 8.14)) > 1e-6 or abs(rm["B"] - 0.495) > 1e-12:
        bad.append("υ does not read the laws' means")
    F = [{"source": "parcoursup", "fili": "A", "C": {str(2022 + i): float(v) for i, v in enumerate(rng.integers(5, 400, 4))}}
         for _ in range(40)]
    u = D.residus_upsilon(F, {"A": 0.5})["A"]
    res = []
    for f in F:
        c_ = {int(k): v for k, v in f["C"].items()}
        mm = float(np.mean([math.log(v) for v in c_.values()]))
        res += [math.log(c_[a]) - 0.5 * math.log(c_[a - 1]) - 0.5 * mm for a in sorted(c_) if a - 1 in c_]
    if u["n"] != len(res) or abs(u["et"] - float(np.std(res, ddof=1))) > 1e-9:
        bad.append("υ residuals")
    mem = D.membre_de([{"code": "D1Z", "membres": ["D1Z"]}, {"code": "D6Z", "membres": ["D6Z"]}])
    p = D.pi_formation(["f"], {"f": {"m"}}, {"m": {"H2912"}}, {"H2912": {"D1Z40", "D6Z70", "D6Z80"}}, mem)
    if abs(p.get("D1Z", 0) - 1 / 3) > 1e-12 or abs(p.get("D6Z", 0) - 2 / 3) > 1e-12:
        bad.append(f"H2912 gives {p}")
    fams = [{"code": f"F{i}", "membres": [f"F{i}Z"]} for i in range(5)]
    mem = D.membre_de(fams)
    for _ in range(30):
        jobs = {f"m{j}": {f"R{j}{k}" for k in range(int(rng.integers(1, 4)))} for j in range(int(rng.integers(1, 4)))}
        faps = {r_: {f"F{int(rng.integers(0, 6))}Z{int(rng.integers(10, 99))}" for _ in range(int(rng.integers(1, 5)))}
                for rs in jobs.values() for r_ in rs}
        own: dict = {}
        for m_ in sorted(jobs):
            for r_ in sorted(jobs[m_]):
                for fp in sorted(faps[r_]):
                    fam = mem.get(fp[:3])
                    if fam:
                        own[fam] = own.get(fam, 0.0) + 1 / len(jobs) / len(jobs[m_]) / len(faps[r_])
        tot = sum(own.values())
        own = {k: v / tot for k, v in own.items()} if tot else {}
        got = D.pi_formation(["f"], {"f": set(jobs)}, jobs, faps, mem)
        if set(got) != set(own) or any(abs(got[k] - own[k]) > 1e-12 for k in own):
            bad.append("π re-derived")
            break
    S = c.S
    row = {"pid": "P1", "type": "Diplôme d'ingénieurs", "diplome": "all", "promo": "2021", "libelle": "x", "uai": "u",
           "uo_lib": "y", "tx_sal_30": 90.0, "tx_stable_30": 80.0, "tx_ns_30": 5.0, "nb_sortants_30": 120.0,
           "nb_poursuivants_30": 30.0}
    inp = {"links": {"ecole": {"K": "P1"}}, "ins_by": {("P1", "Diplôme d'ingénieurs"): [row]}}
    cell = S._ecole("K", {"fili": "Ecole d'Ingénieur", "titre": "Diplôme d'ingénieur Bac + 5"}, inp)
    if cell.get("n") != 120.0 or cell.get("c") != 30.0 or abs(cell.get("e1", 0) - 77.0) > 1e-9:
        bad.append(f"school cell {cell}")
    q, src = D._q_pours("K", "Ecole d'Ingénieur", cell, [], {}, {}, {"Ecole d'Ingénieur": 0.9})
    if src != "insersup" or abs(q - 30 / 150) > 1e-12:
        bad.append(f"school q_pours {q} {src}")
    import itertools
    rows = [("A", "2024", "VIEUX"), ("A", "2026", "NEUF"), ("A", "2025", "MILIEU"), ("B", "2025", "SEUL")]
    for perm in itertools.permutations(rows):
        if D.mention_recente(perm) != {"A": "NEUF", "B": "SEUL"}:
            bad.append(f"master title depends on the order {perm}")
            break
    if D.capacite(0) != 0.0 or D.capacite(None) is not None or D.capacite(35) != 35.0:
        bad.append("capacity read")
    if float(D.sortants(D.capacite(0), 0.25, 100.0, 0.8, 0.1, 1)) != 0.0 or \
            abs(float(D.sortants(D.capacite(None), 0.25, 100.0, 0.8, 0.1, 1)) - 18.0) > 1e-12:
        bad.append("leavers under a published zero capacity")
    zero = {"C": {2024: 100.0}, "C_dernier": 0.0, "K": 100.0, "p": 0.5, "q_dipl": 0.8, "q_pours": 0.0, "tau": 2, "pi": {},
            "type": "BTS", "q_pours_source": "zero"}
    if D.derniers_candidats(zero) != 0.0 or D.derniers_candidats({**zero, "C_dernier": 60}) != 60.0 or \
            D.derniers_candidats({**zero, "C_dernier": None}) != 0.0:
        bad.append("latest candidates read")
    if D.resume_formations([zero])["BTS"]["sortants"] != 0.0 or \
            abs(D.resume_formations([{**zero, "C_dernier": 60.0}])["BTS"]["sortants"] - 24.0) > 1e-9:
        bad.append("leavers under a published zero candidate count")
    # v36: a BTS's own continuation share only when its link has ONE InserJeunes row in all, masked rows counted
    lk = [("lycee", "U1", "BTS X")]
    voie = {"lycee": [0.5, 0.9]}
    for rows_, want in (([0.10, None], (0.7, "inserjeunes_moyenne")), ([None, 0.10], (0.7, "inserjeunes_moyenne")),
                        ([None], (0.7, "inserjeunes_moyenne")), ([0.10], (0.10, "inserjeunes")),
                        ([0.10, 0.20], (0.7, "inserjeunes_moyenne"))):
        got = D._q_pours("B", "BTS", {}, lk, {lk[0]: rows_}, voie, {})
        if got[1] != want[1] or abs(got[0] - want[0]) > 1e-12:
            bad.append(f"BTS single-row link {rows_} -> {got}")
    il, iv = D.lignes_ij([("lycee", "U1", "BTS X", 10.0), ("lycee", "U1", "BTS X", None), ("lycee", "U2", "BTS Y", 90.0)])
    if il.get(lk[0]) != [0.10, None] or sorted(iv["lycee"]) != [0.10, 0.90] or \
            D._q_pours("B", "BTS", {}, lk, il, iv, {}) != (0.5, "inserjeunes_moyenne"):
        bad.append(f"InserJeunes rows read {il} {dict(iv)}")
    return not bad, f"failed {bad}" if bad else ("truncated means (published laws included), υ residuals, π per FAP-2009 code, "
                                                "the school cell's continuers, the master's latest title, a published zero capacity, a published zero candidate count, "
                                                "a masked BTS row in the single-row link")


MUTANTS = [  # (key, name, old, new, checks expected to catch it)
    ("d", "InserSup digest in the rows' order", "string_agg(h, ',' ORDER BY h)) FROM (SELECT md5(CAST(r AS VARCHAR)) h FROM {rel} r)",
     "string_agg(h, ',')) FROM (SELECT md5(CAST(r AS VARCHAR)) h FROM {rel} r)", {"DO10"}),
    ("d", "InserSup digest of the row count only", "string_agg(h, ',' ORDER BY h)) FROM (SELECT md5(CAST(r AS VARCHAR)) h FROM {rel} r)",
     "string_agg(h, ',' ORDER BY h)) FROM (SELECT md5('row') h FROM {rel} r)", {"DO10"}),
    ("d", "ΔA from 2025", "np.zeros_like(D) if a < ADOPTION_DEBUT else", "np.zeros_like(D) if a < 2025 else", {"DO2"}),
    ("d", "Λ without (1 − R)", "* (1.0 - np.asarray(R))[None, :] *", "* np.ones_like(np.asarray(R, dtype=float))[None, :] *", {"DO1"}),
    ("d", "reallocation (1 − ρ) dropped", "(1.0 - np.asarray(rho))[:, None] * Lbar", "np.asarray(rho)[:, None] * Lbar", {"DO1"}),
    ("d", "Λ̄ unweighted", "return L @ w / w.sum()", "return L.mean(axis=1)", {"DO5"}),
    ("d", "no saturation at K", "np.minimum(K, np.asarray(p) * np.asarray(C))", "(np.asarray(p) * np.asarray(C))", {"DO1"}),
    ("d", "continuers counted as leavers", "* q_dipl * (1.0 - q_pours)", "* q_dipl", {"DO1"}),
    ("d", "η not relative", "+ eta[..., t] * N[..., t]", "+ eta[..., t]", {"DO5"}),
    ("d", "tension summed from 2025", "m = np.array([a >= ADOPTION_DEBUT for a in annees], dtype=float)",
     "m = np.array([True for a in annees], dtype=float)", {"DO5"}),
    ("d", "E2 window one year early", "m = np.array([E2_FENETRE[0] <= a <= E2_FENETRE[1] for a in annees])",
     "m = np.array([E2_FENETRE[0] - 1 <= a <= E2_FENETRE[1] for a in annees])", {"DO5"}),
    ("d", "F not squared", "f = (b * b * szz / s2)", "f = (b * szz / s2)", {"DO3"}),
    ("d", "AH ratio inverted", "rho = float(z @ y) / float(z @ x)", "rho = float(z @ x) / float(z @ y)", {"DO3"}),
    ("d", "weak type kept", 'if e is not None and e["F"] >= F_FAIBLE', "if e is not None", {"DO3"}),
    ("d", "pooled sd not doubled", '"et": float(2 * et if double else et)', '"et": float(et)', {"DO3"}),
    ("d", "posts to fill left in thousands", 'for f in fams]) * MILLIERS / 11\n\n\ndef autres_entrants', 'for f in fams]) / 11\n\n\ndef autres_entrants', {"DO6"}),
    ("d", "digest not enforced", "if EMPREINTE_RESULTAT is None or hashlib.sha256(body).hexdigest() != EMPREINTE_RESULTAT:",
     "if EMPREINTE_RESULTAT is None:", {"DO7"}),
    ("d", "gate removed", "    if not porte_ouverte():\n        raise PermissionError", "    if False:\n        raise PermissionError",
     {"DO8"}),
    ("d", "truncation ignored", "    out = rng.normal(m, e)\n    bad = (out < bas) | (out > haut)",
     "    out = rng.normal(m, e)\n    bad = out != out", {"DO4"}),
    ("d", "generator key reordered", "spawn_key=(GROUPES.index(groupe),) + tuple(cle)",
     "spawn_key=tuple(cle) + (GROUPES.index(groupe),)", {"DO4"}),
    ("d", "prior checks pass when one passes", "bool(ok_e and ok_i and ok_r)", "bool(ok_e or ok_i or ok_r)", {"DO5"}),
    ("d", "υ at the law's location (v30)", "    return m + s * (phi(al) - phi(be)) / z", "    return m", {"DO12"}),
    ("d", "υ residuals ignore the laws' means", 'return {t: loi["esperance"] for t, loi in lois.items()}',
     'return {t: (loi.get("moyenne") if loi["loi"] != "uniforme" else 0.495) for t, loi in lois.items()}', {"DO12"}),
    ("d", "π per family (v30)", "                if fam is not None:\n                    out[fam] += 1.0 / len(jobs) / len(rs) / len(fps)",
     "                if fam is not None:\n                    out[fam] = 1.0 / len(jobs) / len(rs)", {"DO12"}),
    ("m", "the law's mean printed from its location",
     'f\'<td data-label="Moyenne de la loi">{fr(loi["esperance"], 2) if "esperance" in loi else "—"}</td>\'',
     'f\'<td data-label="Moyenne de la loi">{fr(loi["moyenne"], 2)}</td>\'', {"DO9"}),
    ("d", "master title = last row read (v32)", "if ifc not in best or k > best[ifc][0] or", "if True or", {"DO12"}),
    ("s", "school cell drops c (v31)", '("e1", "h", "promo", "n", "c", "cumul", "court", "ligne")',
     '("e1", "h", "promo", "n", "cumul", "court", "ligne")', {"DO12"}),
    ("d", "published zero capacity read as absent (v33)", "return None if capa is None else float(capa)",
     "return float(capa) if capa else None", {"DO12"}),
    ("d", "leavers skip a published zero count (v34)", '    c = f.get("C_dernier")\n    return 0.0 if c is None else float(c)',
     '    return float(f["C"][max(f["C"])]) if f["C"] else 0.0', {"DO12"}),
    ("d", "masked BTS rows dropped before the single-row check (v35)",
     "        ij_line.setdefault((src, uai, libf), []).append(None if tp is None else tp / 100.0)\n        if tp is not None:",
     "        if tp is not None:\n            ij_line.setdefault((src, uai, libf), []).append(tp / 100.0)", {"DO12"}),
    ("d", "a single masked row read as a rate", "if len(rows) == 1 and rows[0] is not None:", "if len(rows) == 1:", {"DO12"}),
    ("d", "stock fed by the entrants alone (v37)", "flux = np.repeat(postes_a_pourvoir(fams)[None, :, None], steps, axis=2)   # v39",
     "flux = np.repeat((np.array([f['debutants'] for f in fams]) * MILLIERS / 11)[None, :, None], steps, axis=2)   # v39", {"DO6"}),
    ("d", "other entrants keep the entrants", 'return np.array([(f["departs"] + f["creations"] - f["debutants"]) for f in fams])',
     'return np.array([(f["departs"] + f["creations"]) for f in fams])', {"DO6"}),
    ("d", "trend reference over 5 years", "j0 = ys.index(annees[0] - 10)", "j0 = ys.index(annees[0] - 5)", {"DO6"}),
    ("m", "stock sentence inverted", '{"Réussi." if st["reussi"] else "Raté : le module de l\'offre n\'est pas accepté."}',
     '{"Raté : le module de l\'offre n\'est pas accepté." if st["reussi"] else "Réussi."}', {"DO9"}),
    ("m", "T1 verdicts not escaped", '{esc(v) for v in k["t1"]["verdicts"].values()}', '{v for v in k["t1"]["verdicts"].values()}',
     {"DO9"}),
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


@check("DO11 mutation test: every seeded bug is caught")
def do11(c: Ctx):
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
