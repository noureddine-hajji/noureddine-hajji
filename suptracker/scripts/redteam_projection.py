"""Red team of pre-registration v51: the 2035 projection of the job families and of the formations.

PJ1  the frozen numbers: the module's constants are v51's (draws, seed, sensitivities, Sobol, warehouse pin, P families), v51's
     digest is the registered one.
PJ2  candidates and leavers re-derived by hand on crafted formations: the AR path after the last campaign, a gap year, the years
     before the first campaign, a last campaign at 0 (then 0), no positive campaign, MonMaster's later campaign, K = 0, no exit,
     ψ3 σ cl added each projected year; the B class coded −2..+2, masters 0.
PJ3  π̃: rows sum to 1 on the support π > 0 and 0 outside, mean ≈ π, an all-zero gamma row takes π.
PJ4  one simulation re-derived independently: the generator keys (g, bloc, paquet), the family inflow deviation Σ π̃ ΔG from
     2024, the outlook V[k] (NaN without a link), the G_sort centiles, the first draws equal whatever n (the sensitivities reuse
     the reference's first 2,000), Σ(2031..2035).
PJ5  the stock: N39 by hand, NT the 2014-2024 trend, Ñ the log mean, a non-positive N39 stops; the 2025 level with P0Z-P4Z drawn,
     the tension change, the published centiles and E2.
PJ6  Sobol: Saltelli first order and Jansen total on a function with known indices, « non défini » on a zero variance, the three
     groups, the « dépendante de la méthode » rule, AB_g swaps only group g.
PJ7  the refusals: another warehouse tag or file, a gate file with another digest, a closed gate.
PJ8  (--real, files present) the written files: digests frozen, v51's digest inside, the summary re-derived from the formations
     file, centiles ordered, E2 in [0, 1], the v50 confidence split, linked + unlinked = all.
PJ9  the method page block: read from the files, « données déjà vues », E2 never a chance, no numpy import, sentences <= 30 words.
Mutants: each seeded bug (a copy of the module's source with one change) must be caught.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
import tempfile
import types
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from suptracker import robustesse_demande_offre as D   # noqa: E402
from suptracker import robustesse_projection as P0     # noqa: E402

CHECKS = []
SRC = Path(P0.__file__).read_text(encoding="utf-8")


def check(name):
    def deco(f):
        CHECKS.append((name, f))
        return f
    return deco


class Ctx:
    def __init__(self, real: bool, mod=P0):
        self.real = real
        self.P = mod


# ------------------------------------------------------------------------------------------------- crafted data

YEARS = list(range(2019, 2035))
LOIS = {t: {"loi": "uniforme", "bornes": [0.0, 0.99]} for t in ("BTS", "Licence", "_defaut", "master")}


def formations_crafted() -> list[dict]:
    base = {"source": "parcoursup", "type": "BTS", "fili": "BTS", "tau": 2, "K": None, "p": 0.5, "q_dipl": 0.8,
            "q_pours": 0.25, "q_pours_source": "nationale"}
    return [
        {**base, "cle": "a", "tau": 1, "C": {2022: 100, 2024: 120, 2025: 150}, "C_dernier": 150, "pi": {"F1": 0.7, "F2": 0.3}},
        {**base, "cle": "b", "fili": "Licence", "type": "Licence", "tau": 3, "C": {2022: 50, 2023: 60, 2024: 70},
         "C_dernier": 0, "K": 40.0, "pi": {"F2": 1.0}},
        {**base, "cle": "c", "C": {}, "C_dernier": None, "pi": {"F1": 1.0}},
        {**base, "cle": "d", "source": "monmaster", "fili": "master", "type": "master", "C": {2024: 30, 2025: 40, 2026: 50},
         "C_dernier": 50, "pi": {"F1": 0.5, "F3": 0.5}},
        {**base, "cle": "e", "C": {2022: 80, 2023: 90, 2024: 100, 2025: 110}, "C_dernier": 110, "K": 0.0, "pi": {"F3": 1.0}},
        {**base, "cle": "f", "tau": None, "C": {2022: 200, 2025: 300}, "C_dernier": 300, "pi": {"F1": 0.2, "F3": 0.8}},
        {**base, "cle": "g", "C": {2023: 40, 2025: 44}, "C_dernier": 44, "pi": {}},
        # v52: a master absent from the latest MonMaster session (its own last session 2024): 0 from 2025
        {**base, "cle": "h", "source": "monmaster", "fili": "master", "type": "master", "C": {2023: 20, 2024: 25},
         "C_dernier": 25, "derniere": 2024, "pi": {"F2": 1.0}},
    ]


CODES = ["F1", "F2", "F3"]
UPS = {"BTS": {"et": 0.2}, "Licence": {"et": 0.1}, "master": {"et": 0.3}}
CLASSES = {"a": "23", "b": "5", "c": "1", "d": "5", "e": "4", "f": "3"}


def fp_crafted(P):
    return P.prepare_formations(formations_crafted(), CODES, LOIS, UPS, CLASSES)


def last_src(F):
    out = {}
    for f in F:
        if f["C"]:
            out[f["source"]] = max(out.get(f["source"], 0), max(f["C"]))
    return out


def hand_lnC(f, src_last, m, rc, ups: dict, choc: float):
    """Candidates by entry year 2019..2034, written from v29 and v51's precisions without the module; v52: the formation's
    OWN last campaign, and 0 from the year after it when the source published a later one."""
    last = f.get("derniere", src_last)
    c = {y: v for y, v in f["C"].items() if v and v > 0}
    if not c:
        return {y: 0.0 for y in YEARS}
    first = min(c)
    out, prev, zero_from = {}, None, None
    for y in YEARS:
        if y < last:
            pub = [z for z in c if z <= y]
            out[y] = math.log(c[max(pub)] if pub else c[first])
        elif y == last:
            dc = f["C_dernier"] or 0
            if dc > 0:
                out[y] = math.log(dc)
            else:
                zero_from = y
                out[y] = float("nan")
        else:
            out[y] = (1 - rc) * m + rc * out[y - 1] + ups.get(y, 0.0) + choc
        prev = out[y]
    del prev
    if last < src_last:
        zero_from = last + 1 if zero_from is None else min(zero_from, last + 1)
    C = {y: (0.0 if (zero_from is not None and y >= zero_from) else math.exp(v)) for y, v in out.items()}
    return C


def hand_G(f, C: dict):
    out = []
    for t in range(2024, 2036):
        if f["tau"] is None:
            out.append(0.0)
            continue
        e = max(2019, t - f["tau"])
        K = math.inf if f["K"] is None else f["K"]
        out.append(min(K, f["p"] * C[e]) * f["q_dipl"] * (1 - f["q_pours"]))
    return out


# ------------------------------------------------------------------------------------------------- checks

@check("PJ1 frozen numbers: the module's constants are v51's, v51 to v58 digests registered, the module follows v58")
def pj1(c):
    P = c.P
    from suptracker import methode_robustesse as M
    v51 = P.DOC.parent / "preenregistrement-v51.md"
    doc = v51.read_text(encoding="utf-8")
    reg = {v: d for v, _, f, d, *_ in M.PREENREGISTREMENT}
    bad = []
    if reg.get("51") != hashlib.sha256(v51.read_bytes()).hexdigest():
        bad.append("v51 digest")
    v52p = P.DOC.parent / "preenregistrement-v52.md"
    if reg.get("52") != hashlib.sha256(v52p.read_bytes()).hexdigest():
        bad.append("v52 digest")
    v53p = P.DOC.parent / "preenregistrement-v53.md"
    if reg.get("53") != hashlib.sha256(v53p.read_bytes()).hexdigest():
        bad.append("v53 digest")
    if "`G_sort`" not in v53p.read_text(encoding="utf-8"):
        bad.append("v53 does not name G_sort")
    v54p = P.DOC.parent / "preenregistrement-v54.md"
    if reg.get("54") != hashlib.sha256(v54p.read_bytes()).hexdigest():
        bad.append("v54 digest")
    v55p = P.DOC.parent / "preenregistrement-v55.md"
    if reg.get("55") != hashlib.sha256(v55p.read_bytes()).hexdigest() or "`par_type`" not in v55p.read_text(encoding="utf-8"):
        bad.append("v55 digest or its named field")
    v56p = P.DOC.parent / "preenregistrement-v56.md"
    if reg.get("56") != hashlib.sha256(v56p.read_bytes()).hexdigest():
        bad.append("v56 digest")
    v56 = v56p.read_text(encoding="utf-8")
    from suptracker import robustesse_liens as LI
    if LI.EMPREINTE_REPRISES not in v56 or "suivie de 56" not in v56 or P.V56_FLUX != 56:
        bad.append("v56 reprises digest or its stream")
    v57p = P.DOC.parent / "preenregistrement-v57.md"
    if reg.get("57") != hashlib.sha256(v57p.read_bytes()).hexdigest():
        bad.append("v57 digest")
    v57 = v57p.read_text(encoding="utf-8")
    if P.DOC.name != "preenregistrement-v58.md" or reg.get("58") != hashlib.sha256(P.DOC.read_bytes()).hexdigest() \
            or "35543" not in P.DOC.read_text(encoding="utf-8"):
        bad.append("v58 digest")
    if (P.VERSION != "rm58" or P.V57_CONFIANCE != "faible" or "faible" not in v57
            or any(k not in v57 for k in (*P.V57_CUPGE_ARRIVEES, P.V57_CUPGE, *P.V57_PPPE, "K2106"))):
        bad.append("v57 version, confidence or its named formations")
    v52 = v52p.read_text(encoding="utf-8")
    for champ in ("stock_2035_median", "variation_tension_2035_mediane", "niveau_tension", "variation_tension"):
        if f"`{champ}`" not in v52:
            bad.append(f"v52 does not name {champ}")
    for cond, name in ((P.N == 10_000 and "10 000 tirages" in doc, "draws"), (D.SEED == 2027 and "graine 2027" in doc, "seed"),
                       (P.N_SENS == 2000 and "2 000 premiers tirages" in doc, "sensitivities"),
                       (P.SOBOL_N == 2048 and "2 048 points" in doc, "Sobol points"),
                       (P.SOBOL_PAQUET == 512 and "paquets de 512" in doc, "Sobol paquets"),
                       (P.SOBOL_BOOT == 200 and "200 rééchantillonnages" in doc, "bootstrap"),
                       (P.SOBOL_SEUIL == 0.90 and "au moins 90 %" in doc, "dependence threshold"),
                       (P.SOBOL_CLES == (7, 8, 9), "Sobol keys"),
                       (P.BLOC == 500 and P.PAQUET == 500 and "blocs de 500" in doc, "blocks"),
                       (D.CONCENTRATION_PI == 5.0 and tuple(P.CONC_SENS) == (2.0, 20.0), "concentration"),
                       (tuple(P.SIGMA_SENS) == (0.1, 0.2, 0.3) and "0,1, 0,2 et 0,3" in doc, "sigma"),
                       (P.TM_SENS == 2026.0, "t_m"),
                       (P.ENTREPOT_TAG in doc and P.ENTREPOT_SHA in doc, "warehouse pin"),
                       (tuple(P.P_FAMILLES) == ("P0Z", "P1Z", "P2Z", "P4Z") and "P0Z, P1Z, P2Z, P4Z" in doc, "P families"),
                       (tuple(P.FENETRE_V) == (2031, 2035) and abs(D.E2_SEUIL - math.log(0.9)) < 1e-15, "E2 window"),
                       (tuple(P.CENTILES) == (5, 25, 50, 75, 95), "centiles"),
                       (P.ANNEE_REF == 2024 and tuple(P.SORTIES) == tuple(range(2024, 2036)), "years"),
                       (tuple(P.UPS_ANNEES) == tuple(range(2026, 2036)), "υ years")):
        if not cond:
            bad.append(name)
    return not bad, f"wrong: {bad}" if bad else "every frozen number found in the module and in v51"


@check("PJ2 candidates and leavers by hand (gap, before first, last at 0, none, MonMaster, K = 0, no exit, ψ3 σ cl), classes")
def pj2(c):
    P = c.P
    F = sorted(formations_crafted(), key=lambda f: f["cle"])
    fp = fp_crafted(P)
    ls = last_src(F)
    rng = np.random.default_rng(5)
    nd, nf = 4, len(F)
    m = rng.normal(4.0, 0.3, (nd, nf))
    ups = rng.normal(0, 0.2, (nd, nf, len(P.UPS_ANNEES)))
    rc = rng.uniform(0, 0.99, (nd, nf))
    choc = rng.normal(0, 0.05, (nd, nf))
    sl = slice(0, nf)
    Cm = P.chemins_candidats(fp, sl, rc, m, ups, choc)
    Gm = P.sortants_annees(fp, sl, Cm)
    bad = []
    for i, f in enumerate(F):
        last = ls[f["source"]]
        for d in range(nd):
            u = {y: ups[d, i, P.UPS_ANNEES.index(y)] for y in P.UPS_ANNEES}
            C = hand_lnC(f, last, m[d, i], rc[d, i], u, choc[d, i])
            G = hand_G(f, C)
            for j, y in enumerate(YEARS):
                if not math.isclose(Cm[d, i, j], C[y], rel_tol=1e-9, abs_tol=1e-9):
                    bad.append(f"C {f['cle']} {y}: {Cm[d, i, j]} vs {C[y]}")
                    break
            for j in range(12):
                if not math.isclose(Gm[d, i, j], G[j], rel_tol=1e-9, abs_tol=1e-9):
                    bad.append(f"G {f['cle']} {2024 + j}: {Gm[d, i, j]} vs {G[j]}")
                    break
    exp_cl = {"a": -0.5, "b": 2.0, "c": -2.0, "d": 0.0, "e": 1.0, "f": 0.0, "g": 0.0, "h": 0.0}
    for i, f in enumerate(F):
        if not math.isclose(fp["cl"][i], exp_cl[f["cle"]]):
            bad.append(f"cl {f['cle']} {fp['cl'][i]}")
    if not (fp["lie"].tolist() == [bool(f["pi"]) for f in F]):
        bad.append("links")
    return not bad, f"{bad[:4]}" if bad else f"{nf} formations x {nd} draws equal by hand; B classes coded −2..+2, masters 0"


@check("PJ3 π̃: sums to 1 on the support, 0 outside, mean π, an all-zero gamma row takes π")
def pj3(c):
    P = c.P
    pis = np.array([[0.7, 0.3, 0.0], [1.0, 0.0, 0.0], [0.2, 0.5, 0.3]])
    rng = np.random.default_rng(3)
    pt = P.tire_pi(rng, pis, 40_000, 5.0)
    bad = []
    if not np.allclose(pt.sum(-1), 1.0):
        bad.append("sum")
    if np.any(pt[:, pis == 0] != 0):
        bad.append("outside the support")
    if np.abs(pt.mean(0) - pis).max() > 0.01:
        bad.append(f"mean {pt.mean(0).round(3).tolist()}")
    v_hand = pis * (1 - pis) / (5.0 + 1)
    if np.abs(pt.var(0) - v_hand).max() > 0.004:
        bad.append("variance (concentration)")
    z = P.tire_pi(np.random.default_rng(1), np.array([[0.5, 0.5]]), 3, 1e-320)
    if not np.allclose(z, 0.5):
        bad.append("all-zero row")
    return not bad, f"{bad}" if bad else "Dirichlet(5 π) on the support; fallback to π"


def tp_crafted(nd, F, P, seed=11):
    rng = np.random.default_rng(seed)
    return {"rho_c": {t: rng.uniform(0, 0.99, nd) for t in sorted(LOIS)}, "psi3": np.abs(rng.normal(0.05, 0.05, nd))}


@check("PJ4 one simulation re-derived: keys (g, bloc, paquet), Σ π̃ ΔG from 2024, V[k], G_sort centiles, first draws fixed")
def pj4(c):
    P = c.P
    F = sorted(formations_crafted(), key=lambda f: f["cle"])
    fp = fp_crafted(P)
    ls = last_src(F)
    nd, pq = 7, 3
    tp = tp_crafted(nd, F, P)
    Sv = np.random.default_rng(2).normal(0, 0.1, (nd, len(CODES)))
    bad = []
    for sigma in (0.0, 0.2):
        flux, Gq, Vs = P.simule(fp, tp, Sv, len(CODES), nd, paquet=pq, sigma=sigma)
        fl_h = np.zeros_like(flux)
        V_h = np.full((nd, len(F)), np.nan)
        G_h = np.zeros((nd, len(F), 11))
        for q in range(math.ceil(nd / pq)):
            d0, d1 = q * pq, min(nd, (q + 1) * pq)
            k = d1 - d0
            key = (D.GROUPES.index("comportement"), 0, q)
            rngc = np.random.Generator(np.random.PCG64(np.random.SeedSequence(2027, spawn_key=key)))
            m = rngc.normal(fp["mk"][None, :], fp["mse"][None, :], (k, len(F)))
            u = rngc.normal(0.0, 1.0, (k, len(F), 10)) * fp["sd"][None, :, None]
            rngs = np.random.Generator(np.random.PCG64(np.random.SeedSequence(2027, spawn_key=(5, 0, q))))
            alpha = 5.0 * fp["pi"]
            gam = rngs.standard_gamma(alpha[None], size=(k,) + alpha.shape)
            pt = gam / np.where(gam.sum(-1, keepdims=True) > 0, gam.sum(-1, keepdims=True), 1)
            for dd in range(k):
                d = d0 + dd
                for i, f in enumerate(F):
                    t = f["fili"] if f["source"] != "monmaster" else "master"
                    rc = tp["rho_c"][t if t in LOIS else "_defaut"][d]
                    ch = tp["psi3"][d] * sigma * fp["cl"][i]
                    uu = {y: u[dd, i, P.UPS_ANNEES.index(y)] for y in P.UPS_ANNEES}
                    G = hand_G(f, hand_lnC(f, ls[f["source"]], m[dd, i], rc, uu, ch))
                    G_h[d, i] = G[1:]
                    sup = sorted(f["pi"])
                    if sup:
                        V_h[d, i] = sum(pt[dd, i, j] * Sv[d, CODES.index(r)] for j, r in enumerate(sup))
                    for j, r in enumerate(sup):
                        for s in range(11):
                            fl_h[d, CODES.index(r), s] += pt[dd, i, j] * (G[s] - G[0])
        if not np.allclose(flux, fl_h, rtol=1e-9, atol=1e-9):
            bad.append(f"flux σ={sigma} max diff {np.nanmax(np.abs(flux - fl_h))}")
        if not np.allclose(Vs, V_h, rtol=1e-5, atol=1e-6, equal_nan=True):
            bad.append(f"V σ={sigma}")
        if not np.allclose(Gq, np.percentile(G_h, P.CENTILES, axis=0).transpose(1, 2, 0), rtol=1e-5, atol=1e-4):
            bad.append(f"G centiles σ={sigma}")
    f6, _, V6 = P.simule(fp, tp, Sv, len(CODES), 6, paquet=pq)
    f3, _, V3 = P.simule(fp, {k: (v if not isinstance(v, dict) else v) for k, v in tp.items()}, Sv, len(CODES), 3, paquet=pq)
    if not (np.allclose(f6[:3], f3) and np.allclose(V6[:3], V3, equal_nan=True)):
        bad.append("first draws depend on n")
    dl = np.random.default_rng(4).normal(0, 0.01, (5, 3, 11))
    if not np.allclose(P.somme_fenetre(dl), dl[:, :, 6:11].sum(-1)):
        bad.append("Σ(2031..2035)")
    return not bad, f"{bad}" if bad else "flux, V, centiles and keys equal an independent loop; σ = 0 and 0.2; Σ 2031-2035"


def e_crafted():
    return {"codes": ["A1Z", "P0Z", "P1Z", "P2Z", "P4Z", "B2Z"], "L0": np.array([1000.0, 500, 400, 300, 200, 800]),
            "d": np.array([0.03, 0.02, 0.025, 0.02, 0.03, 0.04]), "P": np.array([40.0, 12, 11, 6, 7, 30]),
            "g10": np.array([0.01, -0.005, 0.0, 0.02, 0.003, -0.01]),
            "niveau2025": np.array([0.3, np.nan, np.nan, np.nan, np.nan, -0.4])}


@check("PJ5 stock N39 / NT / Ñ by hand, a non-positive N39 stops; levels with P0Z-P4Z drawn, tension, centiles, E2")
def pj5(c):
    P = c.P
    e = e_crafted()
    rng = np.random.default_rng(8)
    nd, F = 300, 6
    flux = rng.normal(0, 3, (nd, F, 11))
    eta = rng.normal(0, 0.02, (nd, F, 11))
    st = P.stock_v51(e, flux, eta)
    bad = []
    N = np.zeros((nd, F, 12))
    N[:, :, 0] = e["L0"]
    for t in range(11):
        N[:, :, t + 1] = N[:, :, t] * (1 - e["d"]) + e["P"] + flux[:, :, t] + eta[:, :, t] * N[:, :, t]
    NT = e["L0"][:, None] * np.exp(e["g10"][:, None] * np.arange(12))
    if not np.allclose(st["N39"], N):
        bad.append("N39")
    if not np.allclose(st["NT"], NT):
        bad.append("NT")
    if not np.allclose(st["N"], np.sqrt(N * NT[None])):
        bad.append("Ñ")
    try:
        P.stock_v51(e, np.full((2, F, 11), -1e6), np.zeros((2, F, 11)))
        bad.append("no stop on N39 <= 0")
    except P.Refus:
        pass
    dl = rng.normal(0.005, 0.01, (nd, F, 11))
    ch = rng.normal(0, 0.002, (nd, F, 11))
    tp = {"h": np.abs(rng.normal(1, 0.3, nd)), "eta": eta, "ten_P": rng.normal(0.4, 0.5, (nd, 4))}
    fam, raw = P.sorties_familles(e, tp, dl, ch, flux)
    lnN = np.log(np.sqrt(N * NT[None]))
    var = tp["h"][:, None, None] * np.cumsum((dl - np.diff(lnN, axis=-1)) * (np.arange(2025, 2036) >= 2026)[None, None, :], axis=-1)
    lv = np.tile(e["niveau2025"], (nd, 1))
    lv[:, 1:5] = tp["ten_P"]
    lvl = lv[:, :, None] + var
    Lp = e["L0"][None, :, None] * np.exp(np.cumsum(dl, -1))
    for i, code in enumerate(e["codes"]):
        q = lambda x: np.percentile(x, P.CENTILES, axis=0).T   # noqa: E731
        if not np.allclose(fam[code]["niveau_tension"], q(lvl[:, i, :]), atol=1e-4):
            bad.append(f"level {code}")
        if not np.allclose(fam[code]["variation_tension"], q(var[:, i, :]), atol=1e-4):
            bad.append(f"tension {code}")
        if not np.allclose(fam[code]["emploi"], q(Lp[:, i, :]), atol=0.51):
            bad.append(f"employment {code}")
        if not np.allclose(fam[code]["stock"], q(np.sqrt(N * NT[None])[:, i, 1:]), atol=0.51):
            bad.append(f"stock {code}")
        if not np.allclose(fam[code]["choc_ia_cumule"], q(np.expm1(np.cumsum(ch, -1))[:, i, :]), atol=1e-5):
            bad.append(f"AI shock {code}")
        e2 = float((dl[:, i, 6:11].sum(-1) < math.log(0.9)).mean())
        if abs(fam[code]["E2"] - e2) > 1e-4:
            bad.append(f"E2 {code}")
    return not bad, f"{bad[:5]}" if bad else "stock, trend, log mean, stop rule, drawn P levels, tension and centiles by hand"


@check("PJ6 Sobol: Saltelli / Jansen on known indices, « non défini », three groups, dependence rule, AB_g swaps g only")
def pj6(c):
    P = c.P
    rng = np.random.default_rng(21)
    n = 40_000
    A, B = rng.uniform(-1, 1, (n, 3)), rng.uniform(-1, 1, (n, 3))
    f = lambda X: np.stack([X[:, 0] + 2 * X[:, 1], np.zeros(len(X)), X[:, 0] * X[:, 1]], 1)  # noqa: E731
    AB = {}
    for j, g in enumerate(("technologie", "macro", "mesure")):
        X = A.copy()
        X[:, j] = B[:, j]
        AB[g] = f(X)
    ix = P.indices(f(A), f(B), AB)
    bad = []
    s1 = [ix[g][0][0] for g in ("technologie", "macro", "mesure")]
    stt = [ix[g][1][0] for g in ("technologie", "macro", "mesure")]
    if not (abs(s1[0] - 0.2) < 0.03 and abs(s1[1] - 0.8) < 0.03 and abs(s1[2]) < 0.03):
        bad.append(f"S1 {np.round(s1, 3)}")
    if not (abs(stt[0] - 0.2) < 0.03 and abs(stt[1] - 0.8) < 0.03 and abs(stt[2]) < 0.03):
        bad.append(f"ST {np.round(stt, 3)}")
    if not all(math.isnan(ix[g][0][1]) and math.isnan(ix[g][1][1]) for g in ix):
        bad.append("zero variance not « non défini »")
    s1x = [ix[g][0][2] for g in ("technologie", "macro")]
    if not (abs(s1x[0]) < 0.03 and abs(s1x[1]) < 0.03 and abs(ix["technologie"][1][2] - 1) < 0.05):
        bad.append(f"interaction {np.round(s1x, 3)}")
    tot = {"technologie": np.array([0.1]), "macro": np.array([0.5]), "mesure": np.array([0.3]), "structure": np.array([0.3])}
    if P.trois_groupes(tot, 0) != ["macro", "mesure", "structure"]:
        bad.append(f"three groups {P.trois_groupes(tot, 0)}")
    m = 400
    xa, xb = rng.normal(0, 1, (m, 2)), rng.normal(0, 1, (m, 2))
    VA = np.stack([3 * xa[:, 0] + 0.2 * xa[:, 1], 0.2 * xa[:, 0] + 3 * xa[:, 1]], 1)
    VB = np.stack([3 * xb[:, 0] + 0.2 * xb[:, 1], 0.2 * xb[:, 0] + 3 * xb[:, 1]], 1)
    s_ab = np.stack([3 * xa[:, 0] + 0.2 * xb[:, 1], 0.2 * xa[:, 0] + 3 * xb[:, 1]], 1)
    t_ab = np.stack([3 * xb[:, 0] + 0.2 * xa[:, 1], 0.2 * xb[:, 0] + 3 * xa[:, 1]], 1)
    w = (1.0, 1.0)
    VA = np.concatenate([VA, (w[0] * xa[:, 0] + w[1] * xa[:, 1])[:, None]], 1)
    VB = np.concatenate([VB, (w[0] * xb[:, 0] + w[1] * xb[:, 1])[:, None]], 1)
    s_ab = np.concatenate([s_ab, (w[0] * xa[:, 0] + w[1] * xb[:, 1])[:, None]], 1)
    t_ab = np.concatenate([t_ab, (w[0] * xb[:, 0] + w[1] * xa[:, 1])[:, None]], 1)
    dep = P.dependante(VA, VB, {"structure": s_ab, "technologie": t_ab, "demographie": VA}, chunk=1)
    # by hand on the third output: the share of the 200 bootstraps (key (9,)) where structure's total index wins
    br = np.random.Generator(np.random.PCG64(np.random.SeedSequence(2027, spawn_key=(9,))))
    idx = br.integers(0, m, (200, m))
    wins = 0
    for i in idx:
        a_, b_, s_, t_ = VA[i, 2], VB[i, 2], s_ab[i, 2], t_ab[i, 2]
        v = np.var(np.concatenate([a_, b_]), ddof=1)
        wins += np.mean((a_ - s_) ** 2) > max(np.mean((a_ - t_) ** 2), np.mean((a_ - a_) ** 2))
        del v
    frac = wins / 200
    if not 0.4 < frac < 0.9:
        bad.append(f"borderline output not borderline ({frac})")
    if dep.tolist() != [False, True, frac >= 0.9]:
        bad.append(f"dependence {dep.tolist()} (third: {frac})")
    # which arrays each group's generator draws, found by drawing (not read from the module's table)
    fams = [{"code": "X", "beta_bc": 0, "beta_cr": 0}, {"code": "Y", "beta_bc": 0, "beta_cr": 0}]
    expo = {"se": {"X": 0.1, "Y": 0.2}}
    extra = {"ten_P": ([0.1, 0.2, 0.3, 0.4], [0.5, 0.5, 0.5, 0.5])}

    def gens(swap):
        def g(groupe):
            key = (8 if groupe == swap else 7, D.GROUPES.index(groupe))
            return np.random.Generator(np.random.PCG64(np.random.SeedSequence(2027, spawn_key=key)))
        return g
    args = (fams, expo, 50, 0.01, 0.02, LOIS, {"loi": "demi-normale"})
    tA = D.tire_familles(*args, gen=gens(None), extra=extra)
    owner = {}
    for g in D.GROUPES:
        tg = D.tire_familles(*args, gen=gens(g), extra=extra)
        for k in tA:
            same = (all(np.array_equal(tA[k][t], tg[k][t]) for t in tA[k]) if isinstance(tA[k], dict)
                    else np.array_equal(tA[k], tg[k]))
            if not same:
                owner.setdefault(g, set()).add(k)
    for g in D.GROUPES:
        if owner.get(g, set()) != set(P.GROUPE_CLES[g]):
            bad.append(f"group {g}: drawn {sorted(owner.get(g, set()))}, swapped {sorted(P.GROUPE_CLES[g])}")
    tB = D.tire_familles(*args, gen=gens("ALL"), extra=extra)
    for g in D.GROUPES:
        mx = P.melange(tA, tB, g)
        if {k for k in mx if mx[k] is tB[k]} != owner.get(g, set()):
            bad.append(f"AB {g}")
    return not bad, f"{bad}" if bad else f"S1 0.2/0.8/0, ST equal, interaction only in ST, NaN on 0 variance, rule 90 % of 200 (borderline {frac})"


@check("PJ7 refusals: another warehouse tag or file, a gate file with another digest, a closed gate")
def pj7(c):
    P = c.P
    from suptracker import robustesse_v16 as V
    bad = []
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        db = td / "x.duckdb"
        db.write_bytes(b"not the warehouse")
        ptr = td / "e.json"
        ptr.write_text(json.dumps({"tag": "entrepot-2026-12-16-ffffffffffff"}))
        for name, args in (("tag", (ptr, db)),):
            try:
                P.entrepot_ok(*args)
                bad.append(name)
            except P.Refus:
                pass
        ptr.write_text(json.dumps({"tag": P.ENTREPOT_TAG}))
        try:
            P.entrepot_ok(ptr, db)
            bad.append("file digest")
        except P.Refus:
            pass
        old_sha = P.ENTREPOT_SHA
        try:
            P.ENTREPOT_SHA = hashlib.sha256(db.read_bytes()).hexdigest()
            P.entrepot_ok(ptr, db)                                   # right tag, right file: accepted
            ptr.write_text(json.dumps({"tag": "entrepot-2026-12-16-ffffffffffff"}))
            try:
                P.entrepot_ok(ptr, db)
                bad.append("tag alone")
            except P.Refus:
                pass
        except P.Refus:
            bad.append("the pinned pair refused")
        finally:
            P.ENTREPOT_SHA = old_sha
        gate = td / "porte.json"
        body = json.dumps({"porte": {"franchie": False}}).encode()
        gate.write_bytes(body)
        old = (V.PORTE_V50_JSON, V.EMPREINTE_PORTE_V50)
        try:
            V.PORTE_V50_JSON = str(gate)
            V.EMPREINTE_PORTE_V50 = "0" * 64
            try:
                P.porte_v50()
                bad.append("gate digest")
            except P.Refus:
                pass
            V.EMPREINTE_PORTE_V50 = hashlib.sha256(body).hexdigest()
            try:
                P.porte_v50()
                bad.append("closed gate")
            except P.Refus:
                pass
            ok = json.dumps({"porte": {"franchie": True}}).encode()
            gate.write_bytes(ok)
            V.EMPREINTE_PORTE_V50 = hashlib.sha256(ok).hexdigest()
            if not P.porte_v50()["porte"]["franchie"]:
                bad.append("open gate refused")
        finally:
            V.PORTE_V50_JSON, V.EMPREINTE_PORTE_V50 = old
    return not bad, f"accepted: {bad}" if bad else "another tag, another file, another gate digest and a closed gate refused"


@check("PJ8 the written files: digests, v52 inside, v51 run kept apart and differing only where v52 and v53 say, summary from the formations file, ordered centiles, E2, v50 split")
def pj8(c):
    P = c.P
    old = {"familles": {"A": {"stock": [1], "niveau_tension": [1], "variation_tension": [1], "E2": 0.1, "emploi": [5]}},
           "sensibilites": {"s": {"familles": {"A": {"stock_2035_median": 1, "variation_tension_2035_mediane": 1, "E2": 0.1,
                                                     "emploi_2035_median": 5}}, "formations": {"E2_centiles": [0]}}},
           "version": "rm51", "preenregistrement": "x", "precisions": ["a"], "sobol": {"A": 1}}
    new = json.loads(json.dumps(old))
    for k in ("stock", "niveau_tension", "variation_tension"):
        new["familles"]["A"][k] = [2]
    for k in ("stock_2035_median", "variation_tension_2035_mediane"):
        new["sensibilites"]["s"]["familles"]["A"][k] = 2
    new.update(version="rm52", preenregistrement="y", precisions=["a", "b"])
    if P.ecarts_v52(old, new):
        return False, f"v52 rule refuses a named field: {P.ecarts_v52(old, new)}"
    for path in (("familles", "A", "E2"), ("familles", "A", "emploi"), ("sobol", "A"),
                 ("sensibilites", "s", "familles", "A", "E2"), ("sensibilites", "s", "familles", "A", "emploi_2035_median")):
        n2 = json.loads(json.dumps(new))
        d = n2
        for k in path[:-1]:
            d = d[k]
        d[path[-1]] = 9
        if ".".join(path) not in P.ecarts_v52(old, n2):
            return False, f"v52 rule lets {'.'.join(path)} move"
    fo_a = {"preenregistrement": "x", "formations": {"m": {"G_sort": [1], "lie": False, "type": "master"},
                                                       "k": {"G_sort": [1], "lie": True, "E2": 0.1, "type": "BTS"}}}
    fo_n = json.loads(json.dumps(fo_a))
    fo_n["preenregistrement"] = "y"
    fo_n["formations"]["m"]["G_sort"] = [2]
    if P.ecarts_v53(fo_a, fo_n, {"m"}, formations=True):
        return False, "v53 rule refuses an absent master's leavers"
    for k, champ in (("k", "G_sort"), ("k", "E2"), ("m", "lie")):
        n2 = json.loads(json.dumps(fo_n))
        n2["formations"][k][champ] = 9
        if not P.ecarts_v53(fo_a, n2, {"m"}, formations=True):
            return False, f"v53 rule lets {k}.{champ} move"
    F = [{"cle": "a", "source": "monmaster", "C": {2025: 3}, "derniere": 2025},
         {"cle": "b", "source": "monmaster", "C": {2026: 3}, "derniere": 2026},
         {"cle": "c", "source": "parcoursup", "C": {2025: 3}, "derniere": 2025}]
    if P.absents_derniere(F) != {"a"}:
        return False, f"absent set {P.absents_derniere(F)}"
    if not c.real:
        return True, "crafted run: the v52/v53 rules let only their named fields move; the files are read with --real"
    if not P.PROJECTION.exists():
        return True, "not written yet"
    bad = []
    from suptracker import robustesse_projection_gel as G
    for path, frozen in ((G.PROJECTION, G.EMPREINTE_PROJECTION), (G.PROJECTION_FORMATIONS, G.EMPREINTE_PROJECTION_FORMATIONS)):
        if frozen is None or hashlib.sha256(path.read_bytes()).hexdigest() != frozen:
            bad.append(f"digest {path.name}")
    fam = json.loads(P.PROJECTION.read_text())
    fo = json.loads(P.PROJECTION_FORMATIONS.read_text())
    sha = hashlib.sha256((P.DOC.parent / "preenregistrement-v53.md").read_bytes()).hexdigest()   # the v53 run
    if fam["preenregistrement"] != sha or fo["preenregistrement"] != sha:
        bad.append("v53 digest inside")
    # v52 2: the v51 run kept apart with its digests, and the rerun differs from it only in the fields v52 names
    for path, frozen in ((G.PROJECTION_V51_FAUTIF, G.EMPREINTE_PROJECTION_V51_FAUTIF),
                         (G.PROJECTION_FORMATIONS_V51_FAUTIF, G.EMPREINTE_PROJECTION_FORMATIONS_V51_FAUTIF)):
        if not path.exists() or hashlib.sha256(path.read_bytes()).hexdigest() != frozen:
            bad.append(f"v51 run kept apart: {path.name}")
    if not bad:
        import duckdb
        from suptracker import config
        con = duckdb.connect(str(config.DB_PATH), read_only=True)
        absents = P.absents_derniere(P.entrees(con)["formations"])
        ec = (P.ecarts_v53(json.loads(G.PROJECTION_V51_FAUTIF.read_text()), fam, absents)
              + P.ecarts_v53(json.loads(G.PROJECTION_FORMATIONS_V51_FAUTIF.read_text()), fo, absents, formations=True))
        if ec:
            bad.append(f"v52 moved outside its list: {ec[:3]}")
        old = json.loads(G.PROJECTION_V51_FAUTIF.read_text())
        if all(old["familles"][k]["stock"] == fam["familles"][k]["stock"] for k in fam["familles"]):
            bad.append("v52 moved no stock")
    # v54 6: the reference run with the owner's links, its digests, its pre-registration, and v53 moved only where v54 says
    if G.PROJECTION_V54.exists():
        for path, frozen in ((G.PROJECTION_V54, G.EMPREINTE_PROJECTION_V54),
                             (G.PROJECTION_FORMATIONS_V54, G.EMPREINTE_PROJECTION_FORMATIONS_V54)):
            if frozen is None or hashlib.sha256(path.read_bytes()).hexdigest() != frozen:
                bad.append(f"digest {path.name}")
        f54 = json.loads(G.PROJECTION_V54.read_text())
        o54 = json.loads(G.PROJECTION_FORMATIONS_V54.read_text())
        s54 = hashlib.sha256((P.DOC.parent / "preenregistrement-v54.md").read_bytes()).hexdigest()
        if f54["preenregistrement"] != s54 or o54["preenregistrement"] != s54 or f54["version"] != "rm54":
            bad.append("v54 digest or version inside")
        # v55 3: the reference run with the diploma types, its digests, and v54 moved only in the types
        if G.PROJECTION_V55.exists():
            for path, frozen in ((G.PROJECTION_V55, G.EMPREINTE_PROJECTION_V55),
                                 (G.PROJECTION_FORMATIONS_V55, G.EMPREINTE_PROJECTION_FORMATIONS_V55)):
                if frozen is None or hashlib.sha256(path.read_bytes()).hexdigest() != frozen:
                    bad.append(f"digest {path.name}")
            f55 = json.loads(G.PROJECTION_V55.read_text())
            o55 = json.loads(G.PROJECTION_FORMATIONS_V55.read_text())
            s55 = hashlib.sha256((P.DOC.parent / "preenregistrement-v55.md").read_bytes()).hexdigest()
            if f55["preenregistrement"] != s55 or o55["preenregistrement"] != s55 or f55["version"] != "rm55":
                bad.append("v55 digest or version inside")
            ec = P.ecarts_v55(f54, f55) + P.ecarts_v55(o54, o55, formations=True)
            if ec:
                bad.append(f"v55 moved outside its list: {ec[:3]}")
            sp = set(f55["formations"]["sortants_par_type"])
            if set(f55["formations"]["par_type"]) != sp or not set(r["type"] for r in o55["formations"].values()) <= sp:
                bad.append("v55 types are not the leavers' diploma types")
            # v56 6: the owner's reprises, its digests, and v55 moved only where v56 says
            if G.PROJECTION_V56.exists():
                for path, frozen in ((G.PROJECTION_V56, G.EMPREINTE_PROJECTION_V56),
                                     (G.PROJECTION_FORMATIONS_V56, G.EMPREINTE_PROJECTION_FORMATIONS_V56)):
                    if frozen is None or hashlib.sha256(path.read_bytes()).hexdigest() != frozen:
                        bad.append(f"digest {path.name}")
                f56 = json.loads(G.PROJECTION_V56.read_text())
                o56 = json.loads(G.PROJECTION_FORMATIONS_V56.read_text())
                s56 = hashlib.sha256((P.DOC.parent / "preenregistrement-v56.md").read_bytes()).hexdigest()
                if f56["preenregistrement"] != s56 or o56["preenregistrement"] != s56 or f56["version"] != "rm56":
                    bad.append("v56 digest or version inside")
                from suptracker import robustesse_liens as LI
                rep = LI.reprises()
                nouv56 = {k for k, v in rep.items() if v["statut"] == "relie" and o56["formations"][k]["lie"]}
                ss56 = {k for k, v in rep.items() if v["statut"] == "sans_sortie"}
                ec = P.ecarts_v56(f55, f56, nouv56, ss56) + P.ecarts_v56(o55, o56, nouv56, ss56, formations=True)
                if ec:
                    bad.append(f"v56 moved outside its list: {ec[:3]}")
                gained = {k for k, r in o56["formations"].items() if r["lie"] and not o55["formations"][k]["lie"]}
                if gained != nouv56 or len(gained) != f56["liens_v56"]["nouvelles"]:
                    bad.append("v56 linked formations")
                if any(o56["formations"][k]["G_sort"] is not None for k in ss56):
                    bad.append("a « sans double compte » formation kept its leavers")
                if any(f56["familles"][k]["E2"] != f55["familles"][k]["E2"]
                       or f56["familles"][k]["emploi"] != f55["familles"][k]["emploi"] for k in f55["familles"]):
                    bad.append("v56 moved a family's employment or E2")
        if not bad:
            import duckdb
            from suptracker import config
            F = P.entrees(duckdb.connect(str(config.DB_PATH), read_only=True))["formations"]
            nouv = {str(f["cle"]) for f in F if f.get("nouveau")}
            ret = {str(f["cle"]) for f in F if f.get("retype")}
            ec = P.ecarts_v54(fam, f54, nouv, ret) + P.ecarts_v54(fo, o54, nouv, ret, formations=True)
            if ec:
                bad.append(f"v54 moved outside its list: {ec[:3]}")
            gained = {k for k, r in o54["formations"].items() if r["lie"] and not fo["formations"][k]["lie"]}
            if gained != nouv or f54["liens_v54"]["nouvelles"] != len(nouv) or f54["formations"]["reliees"] != (
                    sum(r["lie"] for r in o54["formations"].values())):
                bad.append("v54 linked formations")
            if any(f54["familles"][k]["E2"] != fam["familles"][k]["E2"] for k in fam["familles"]):
                bad.append("v54 moved a family's E2")
    rows = fo["formations"]
    lie = [r for r in rows.values() if r["lie"]]
    res = fam["formations"]
    if res["formations"] != len(rows) or res["reliees"] != len(lie):
        bad.append("counts")
    if res["dependantes"] != sum(1 for r in lie if r.get("dependante")):
        bad.append("dependent count")
    pt: dict = {}
    for r in rows.values():
        d = pt.setdefault(r["type"], {"n": 0, "sans_lien": 0})
        d["n"] += 1
        d["sans_lien"] += int(not r["lie"])
    if pt != res["par_type"]:
        bad.append("per type")
    e2 = np.array([r["E2"] for r in lie])
    if not np.allclose(np.percentile(e2, P.CENTILES), res["E2_centiles"], atol=1e-4):
        bad.append("E2 centiles")
    med = np.array([r["variation_metiers"][2] for r in lie])
    if not np.allclose(np.percentile(med, P.CENTILES), res["variation_mediane_centiles"], atol=2e-4):
        bad.append("median change centiles")
    if not all(0 <= r["E2"] <= 1 for r in lie):
        bad.append("E2 range")
    for r in lie:
        v = r["variation_metiers"]
        if v != sorted(v):
            bad.append("unordered V centiles")
            break
    for code, f in fam["familles"].items():
        for key in ("emploi", "stock", "variation_tension", "niveau_tension", "choc_ia_cumule"):
            if any(row != sorted(row) for row in f[key]) or len(f[key]) != 11:
                bad.append(f"{key} {code}")
        if not 0 <= f["E2"] <= 1:
            bad.append(f"E2 {code}")
    if len(fam["familles"]) != 81:
        bad.append("81 families")
    from suptracker import robustesse_v16 as V
    pv = json.loads(Path(V.PORTE_V50_JSON).read_text())
    if fam["confiance_formations"] != pv["confiance_formations"] or fam["porte"] != pv["porte"]:
        bad.append("v50 confidence or gate")
    return not bad, f"{bad[:6]}" if bad else f"{len(rows)} formations, {len(lie)} linked, 81 families, digests and summaries"


@check("PJ9 the method page block: read from the files, « données déjà vues », E2 never a chance, no numpy, short sentences")
def pj9(c):
    from suptracker import methode_robustesse as M
    if not hasattr(M, "projection_html"):
        return True, "page block not written yet"
    import ast
    src = Path(M.__file__).read_text(encoding="utf-8")
    tree = ast.parse(src)
    bad = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            names = [a.name for a in node.names] + ([node.module] if isinstance(node, ast.ImportFrom) and node.module else [])
            if any(n and (n == "numpy" or n.endswith("robustesse_projection")) for n in names):
                bad.append("imports numpy or the projection module")
    if not c.real or not c.P.PROJECTION.exists():
        return not bad, f"{bad}" if bad else "no numpy import (the block is read with --real)"
    html = M.projection_html()
    txt = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"<table.*?</table>", " ", html, flags=re.S)))
    for w in ("données déjà vues", "ne sont ni le risque d'une personne"):
        if w not in txt:
            bad.append(f"missing « {w} »")
    if re.search(r"\bchances?\b", txt, re.I) and "ni une chance" not in txt:
        bad.append("a chance")
    for s in re.split(r"(?<=[.!?])\s+", re.sub(r"\s+", " ", txt)):
        if len(s.split()) > 30 and not re.search(r"\d+ %.*\d+ %.*\d+ %", s):
            bad.append(f"long: {s[:60]}")
            break
    from suptracker import robustesse_projection_gel as G
    pj, e_fam, e_form = G.affichee()                       # v55 2: the file shown and ITS digests
    fam = pj
    if e_fam not in html or e_form not in html:
        bad.append("the digests printed are not the shown files'")
    if pj.get("version") == "rm55":
        sp = pj["formations"]["sortants_par_type"]
        lignes = dict(re.findall(r"<tr><td>([^<]+)</td><td>[^<]*</td><td>[^<]*</td><td>([^<]*)</td></tr>", html))
        for t in pj["formations"]["par_type"]:
            part = (sp.get(t) or {}).get("part_sortants_sans_lien")
            lu = lignes.get(M.esc(M.PJ_TYPES.get(t, t)))
            if lu is None or (part is not None and lu == "—"):
                bad.append(f"type {t}: its share of leavers without a link is not joined")
                break
    if f"{fam['formations']['reliees']:,}".replace(",", "\u202f") not in html:
        bad.append("linked count not read from the file")
    if "liens_v54" in fam and (f"{fam['liens_v54']['nouvelles']:,}".replace(",", "\u202f") not in html
                               or G.EMPREINTE_PROJECTION not in html):
        bad.append("v54 counts or the v53 digest not printed")
    return not bad, f"{bad}" if bad else "block read from the files, wording and imports"


@check("PJ11 v55: the diploma type in the results, the allowed differences, the page prints the shown file's digests")
def pj11(c):
    P = c.P
    bad = []
    F = formations_crafted()
    F[1]["fili"], F[1]["type"] = "Autre formation", "DCG"          # a DCG in the filière « Autre formation »
    lois = {**LOIS, "Autre formation": LOIS["BTS"], "DCG": LOIS["BTS"]}     # both have a law: ρ_C must take the filière's
    fp = P.prepare_formations(F, CODES, lois, UPS)
    j = fp["cles"].index(F[1]["cle"])
    if fp["type_nom"][j] != "DCG":
        bad.append(f"type written {fp['type_nom'][j]!r}, the diploma type is DCG")
    if fp["types"][fp["typ"][j]] != "Autre formation":
        bad.append("ρ_C no longer read by the filière")
    a_fam = {"formations": {"par_type": {"Autre formation": {"n": 1}}, "reliees": 1}, "familles": {"A": {"E2": 0.1}},
             "version": "rm54", "preenregistrement": "x"}
    n_fam = {"formations": {"par_type": {"DCG": {"n": 1}}, "reliees": 1}, "familles": {"A": {"E2": 0.1}},
             "version": "rm55", "preenregistrement": "y"}
    if P.ecarts_v55(a_fam, n_fam):
        bad.append("par_type and the version should be free")
    for m in ({**n_fam, "familles": {"A": {"E2": 0.2}}}, {**n_fam, "formations": {"par_type": {}, "reliees": 2}}):
        if not P.ecarts_v55(a_fam, m):
            bad.append("a family or count change passed")
    a_rows = {"formations": {"1": {"type": "Autre formation", "E2": 0.1, "lie": True}}, "version": "rm54"}
    n_rows = {"formations": {"1": {"type": "DCG", "E2": 0.1, "lie": True}}, "version": "rm55"}
    if P.ecarts_v55(a_rows, n_rows, formations=True):
        bad.append("a row's type should be free")
    if not P.ecarts_v55(a_rows, {"formations": {"1": {"type": "DCG", "E2": 0.2, "lie": True}}, "version": "rm55"},
                        formations=True):
        bad.append("a row's E2 change passed")
    from suptracker import methode_robustesse as M
    if c.real and c.P.PROJECTION.exists():
        from suptracker import robustesse_projection_gel as G
        pj, e_fam, e_form = G.affichee()
        html = M.projection_html(pj, ("e" * 64, "f" * 64))
        if "e" * 64 not in html or "f" * 64 not in html or (G.EMPREINTE_PROJECTION_FORMATIONS in html
                                                             and G.EMPREINTE_PROJECTION_FORMATIONS != e_form):
            bad.append("the page prints other digests than the ones given")
    return not bad, f"{bad}" if bad else "diploma type written, ρ_C by filière, v55's allowed differences, digests followed"


@check("PJ12 v56: reprised links only where π was empty, sans sortie, their own stream (… 56), the allowed differences")
def pj12(c):
    P = c.P
    bad = []
    F = formations_crafted()
    for f in F:
        f["cle"] = {"a": "1", "b": "2", "c": "3", "d": "mm:4", "e": "5", "f": "6", "g": "7", "h": "mm:8"}[f["cle"]]
    F[4]["pi"], F[4]["nouveau"] = {"F2": 1.0}, True              # « 5 »: linked by v54 on stream 54
    liens = {"7": {"statut": "relie", "feuille": "À reprendre", "pi": {"F1": 0.25, "F2": 0.75}, "confiance": "haute",
                   "codes": 2, "codes_sans_famille": 0, "replis_niveau": 1, "niveau_lu": True},
             "2": {"statut": "sans_sortie", "feuille": "Sans lien – formations", "pi": {}, "confiance": None,
                   "codes": 0, "codes_sans_famille": 0, "replis_niveau": 0, "niveau_lu": False},
             "3": {"statut": "aucune_famille", "feuille": "Sans lien – formations", "pi": {}, "confiance": None,
                   "codes": 1, "codes_sans_famille": 1, "replis_niveau": 0, "niveau_lu": False}}
    for k in ("7", "2", "3"):
        next(f for f in F if f["cle"] == k)["pi"] = {}
    tau2 = next(f for f in F if f["cle"] == "2")["tau"]
    G, cpt = P.applique_liens_v56(None, [], F, liens=liens, verifier="lignes 24")
    by = {g["cle"]: g for g in G}
    if by["7"]["pi"] != {"F1": 0.25, "F2": 0.75} or not by["7"].get("nouveau56") or by["7"].get("nouveau"):
        bad.append("an empty π did not take the reprised link")
    if by["2"]["tau"] is not None or not by["2"].get("retype56") or by["2"].get("pi"):
        bad.append("« sans double compte » keeps its exit")
    if by["3"]["pi"] or by["3"].get("nouveau56") or by["3"]["tau"] != next(f for f in F if f["cle"] == "3")["tau"]:
        bad.append("a formation with no family changed")
    if next(f for f in F if f["cle"] == "2")["tau"] != tau2 or tau2 is None or next(f for f in F if f["cle"] == "7")["pi"]:
        bad.append("the input formations were modified")
    if (cpt["nouvelles"], cpt["sans_sortie"], cpt["replis_niveau"], cpt["codes_sans_famille"], cpt["a_verifier"]) != (
            1, 1, 1, 1, "lignes 24") or cpt["statuts"] != {"aucune_famille": 1, "relie": 1, "sans_sortie": 1}:
        bad.append(f"counts {cpt}")
    for nom, li in (("absent", {**liens, "99": liens["2"]}), ("already linked", {**liens, "1": liens["7"]})):
        try:
            P.applique_liens_v56(None, [], F, liens=li, verifier="")
            bad.append(f"{nom} formation read")
        except P.Refus:
            pass
    # the streams: v54's new link and the old ones draw exactly what they drew before v56; v56's on (5, b, q, 56)
    G55 = [dict(g) for g in G]
    for g, f in zip(G55, F):
        g["pi"], g["tau"] = dict(f["pi"]), f["tau"]
        g.pop("nouveau56", None)
        g.pop("retype56", None)
    fp56 = P.prepare_formations(G, CODES, LOIS, UPS)
    fp55 = P.prepare_formations(G55, CODES, LOIS, UPS)
    nd, pq = 6, 4
    Sv = np.random.default_rng(3).normal(0, 0.1, (nd, len(CODES)))
    _, _, V56 = P.simule(fp56, {}, Sv, len(CODES), nd, paquet=pq, garder=False, pi_only=True)
    _, _, V55 = P.simule(fp55, {}, Sv, len(CODES), nd, paquet=pq, garder=False, pi_only=True)
    old = fp55["lie"]
    if not np.array_equal(V56[:, old], V55[:, old], equal_nan=True):
        bad.append("a formation linked before v56 drew differently")
    j = fp56["cles"].index("7")
    exp = np.zeros(nd)
    for q in range(math.ceil(nd / pq)):
        d0, d1 = q * pq, min(nd, (q + 1) * pq)
        r = np.random.Generator(np.random.PCG64(np.random.SeedSequence(2027, spawn_key=(5, 0, q, 56))))
        gam = r.standard_gamma(np.array([5.0 * 0.25, 5.0 * 0.75])[None], size=(d1 - d0, 2))
        pt = gam / gam.sum(-1, keepdims=True)
        exp[d0:d1] = pt[:, 0] * Sv[d0:d1, 0] + pt[:, 1] * Sv[d0:d1, 1]
    if not np.allclose(V56[:, j], exp, rtol=1e-5, atol=1e-6):
        bad.append("the reprised link is not drawn on key (5, bloc, paquet, 56)")
    # the allowed differences against v55
    old_f = {"familles": {"A": {"stock": 1, "E2": 0.1}}, "formations": {"n": 1}, "sobol": {"dependantes": 3, "points": 2},
             "version": "rm55", "liens_v54": {"n": 1}}
    new_f = {"familles": {"A": {"stock": 2, "E2": 0.1}}, "formations": {"n": 2}, "sobol": {"dependantes": 4, "points": 2},
             "version": "rm56", "liens_v54": {"n": 1}, "liens_v56": {"x": 1}}
    if P.ecarts_v56(old_f, new_f, set(), set()):
        bad.append("an allowed family-file field flagged")
    for m in ({**new_f, "familles": {"A": {"stock": 2, "E2": 0.2}}}, {**new_f, "liens_v54": {"n": 2}},
              {**new_f, "sobol": {"dependantes": 4, "points": 3}}):
        if not P.ecarts_v56(old_f, m, set(), set()):
            bad.append("a frozen family-file field allowed to move")
    row = {"type": "BTS", "lie": False, "G_sort": [[1.0]]}
    a_rows = {"formations": {"7": dict(row), "6": dict(row), "1": dict(row)}, "version": "rm55"}
    n_rows = {"formations": {"7": {**row, "lie": True, "E2": 0.3}, "6": {**row, "G_sort": None}, "1": dict(row)},
              "version": "rm56"}
    if P.ecarts_v56(a_rows, n_rows, {"7"}, {"6"}, formations=True):
        bad.append("a reprised or sans-sortie row flagged")
    if not P.ecarts_v56(a_rows, n_rows, {"6"}, {"7"}, formations=True):
        bad.append("rows moved outside their own allowance")
    for m in ({**row, "type": "X", "G_sort": None}, ):
        n2 = json.loads(json.dumps(n_rows))
        n2["formations"]["6"] = m
        if not P.ecarts_v56(a_rows, n2, {"7"}, {"6"}, formations=True):
            bad.append("a sans-sortie row's type allowed to move")
    return not bad, f"{bad}" if bad else "v56 sections 2-6 on crafted rows; earlier draws identical; key (5, b, q, 56)"


def _con_v57(rows):
    import duckdb
    con = duckdb.connect(":memory:")
    con.execute("CREATE SCHEMA core")
    con.execute("CREATE TABLE core.formation_year (session INTEGER, cod_aff_form INTEGER, cod_uai VARCHAR, "
                "form_lib_voe_acc VARCHAR, fil_lib_voe_acc VARCHAR)")
    con.executemany("INSERT INTO core.formation_year VALUES (?, ?, ?, ?, ?)", rows)
    return con


V57_ROWS = [(2025, 10, "U1", "Mise à niveau", "Hôtellerie restauration"),
            (2025, 11, "U1", "BTS - Services", "Management en hôtellerie restauration"),
            (2025, 12, "U2", "BTS - Services", "Management en hôtellerie restauration"),
            (2025, 13, "U1", "BTS - Services", "Tourisme"),
            (2025, 36350, "V", "CUPGE", "Parcours Informatique / Mathématiques"),
            (2025, 35541, "V", "Licence", "Informatique"), (2025, 35543, "V", "Licence", "Informatique"),
            (2025, 36346, "V", "CMI", "Mathématiques"), (2025, 39999, "V", "Licence", "Droit"),
            (2025, 36321, "S", "Licence", "Sciences et société"),
            (2024, 14, "U1", "BTS - Services", "Management en hôtellerie restauration")]


def _f57():
    lien = {"pi": {"A": 1.0}, "tau": 2}
    F = [{"cle": "10", "pi": {}, "tau": None, "retype56": True}, {"cle": "11", **lien}, {"cle": "12", **lien},
         {"cle": "13", **lien}, {"cle": "36350", "pi": {}, "tau": None, "retype56": True},
         {"cle": "35541", **lien}, {"cle": "35543", **lien}, {"cle": "36346", **lien}, {"cle": "39999", **lien},
         {"cle": "36321", "pi": {}, "tau": None, "retype56": True}, {"cle": "14", **lien}]
    return F


@check("PJ13 v57: the 60 borrowers' arrivals (same UAI BTS, the CUPGE's licences, W0Z), the borrowed V, refusals, the allowed differences")
def pj13(c):
    P = c.P
    bad = []
    codes = ["A", "W0Z", "B"]
    con = _con_v57(V57_ROWS)
    emp, cpt = P.emprunts_v57(con, _f57(), codes, 2025)
    exp = {"10": {"vers": ["11"], "regle": "mise_a_niveau_bts_mhr", "confiance": "faible"},
           "36350": {"vers": ["35541", "35543", "36346"], "regle": "cupge_licence", "confiance": "faible"},
           "36321": {"famille": "W0Z", "regle": "pppe_professeur_ecoles", "confiance": "faible"}}
    if emp != exp:
        bad.append(f"arrivals {emp}")
    if cpt != {"formations": 3, "arrivees": 4,
               "par_regle": {"cupge_licence": 1, "mise_a_niveau_bts_mhr": 1, "pppe_professeur_ecoles": 1}}:
        bad.append(f"counts {cpt}")
    def refuse(F, rows=V57_ROWS, cds=codes):
        try:
            P.emprunts_v57(_con_v57(rows), F, cds, 2025)
            return False
        except P.Refus:
            return True
    F = _f57()
    F[5]["tau"] = None                                          # v58 2: a linked licence without exit of its own stays an arrival
    if refuse(F) or P.emprunts_v57(_con_v57(V57_ROWS), F, codes, 2025)[0] != exp:
        bad.append("a linked arrival without exit of its own refused (v58)")
    F = _f57()
    F[1]["pi"] = {}
    if not refuse(F):
        bad.append("an unlinked arrival accepted")
    F = _f57()
    F[3]["retype56"] = True                                     # a sans-sortie formation outside the three groups
    if not refuse(F):
        bad.append("a fourth group accepted")
    if not refuse(_f57(), cds=["A", "B"]):
        bad.append("W0Z absent accepted")
    if not refuse(_f57(), rows=[r for r in V57_ROWS if r[1] != 36346]):
        bad.append("the CUPGE's arrivals changed and accepted")
    if not refuse(_f57(), rows=[r for r in V57_ROWS if r[1] != 11]):
        bad.append("a mise à niveau without BTS accepted")
    # the borrowed V: mean of the arrivals' columns, or the family's Σ Δln L; a missing arrival V stops
    cles = [f["cle"] for f in _f57()]
    nd = 5
    rng = np.random.default_rng(4)
    V = rng.normal(0, 0.1, (nd, len(cles))).astype(np.float32)
    V[:, cles.index("10")] = np.nan
    S = rng.normal(0, 0.1, (nd, len(codes)))
    B = P.emprunte(V, cles, S, codes, exp)
    ix = {k: cles.index(k) for k in cles}
    want = np.stack([V[:, ix["11"]],                                     # sorted keys: "10", "36321", "36350"
                     S[:, codes.index("W0Z")],
                     (V[:, ix["35541"]].astype(float) + V[:, ix["35543"]] + V[:, ix["36346"]]) / 3], axis=1)
    if B.shape != (nd, 3) or not np.allclose(B, want, atol=1e-6):
        bad.append("borrowed V")
    V2 = V.copy()
    V2[2, ix["35543"]] = np.nan
    try:
        P.emprunte(V2, cles, S, codes, exp)
        bad.append("a missing arrival V read")
    except P.Refus:
        pass
    pt = P.resume_par_type(["MAN", "MAN", "BTS"], ["10", "15", "11"], [False, False, True], exp)
    if pt != {"MAN": {"n": 2, "sans_lien": 1}, "BTS": {"n": 1, "sans_lien": 0}}:
        bad.append(f"per type {pt}")
    # the allowed differences against v56
    old_f = {"familles": {"A": {"E2": 0.1}}, "version": "rm56", "precisions": ["a"],
             "formations": {"reliees": 5, "par_type": {"BTS": {"n": 3, "sans_lien": 2}}}, "sobol": {"dependantes": 3}}
    new_f = {"familles": {"A": {"E2": 0.1}}, "version": "rm57", "precisions": ["a", "b"],
             "formations": {"reliees": 5, "par_type": {"BTS": {"n": 3, "sans_lien": 1}}}, "sobol": {"dependantes": 3},
             "emprunts_v57": {"formations": 1}}
    if P.ecarts_v57(old_f, new_f, {"10"}):
        bad.append(f"an allowed family-file field flagged: {P.ecarts_v57(old_f, new_f, {'10'})}")
    for path in (("familles", "A", "E2"), ("formations", "reliees"), ("sobol", "dependantes"),
                 ("formations", "par_type", "BTS", "n")):
        n2 = json.loads(json.dumps(new_f))
        d = n2
        for k in path[:-1]:
            d = d[k]
        d[path[-1]] = 99
        if not P.ecarts_v57(old_f, n2, {"10"}):
            bad.append(f"{'.'.join(path)} allowed to move")
    row = {"type": "Mise à niveau", "lie": False, "G_sort": None}
    a_rows = {"formations": {"10": dict(row), "11": {"type": "BTS", "lie": True, "E2": 0.2, "G_sort": [1]}}, "version": "rm56"}
    n_rows = {"formations": {"10": {**row, "lie": True, "E2": 0.3, "variation_metiers": [0, 1, 2, 3, 4],
                                    "trois_groupes": ["structure"], "dependante": False,
                                    "emprunt": {"vers": ["11"], "regle": "mise_a_niveau_bts_mhr", "confiance": "faible"}},
                             "11": {"type": "BTS", "lie": True, "E2": 0.2, "G_sort": [1]}}, "version": "rm57"}
    if P.ecarts_v57(a_rows, n_rows, {"10"}, formations=True):
        bad.append("a borrower's own row flagged")
    if not P.ecarts_v57(a_rows, n_rows, set(), formations=True):
        bad.append("a borrower's row moved outside the list")
    for champ, val in (("G_sort", [1]), ("type", "X")):
        n2 = json.loads(json.dumps(n_rows))
        n2["formations"]["10"][champ] = val
        if not P.ecarts_v57(a_rows, n2, {"10"}, formations=True):
            bad.append(f"a borrower's {champ} allowed to move")
    n2 = json.loads(json.dumps(n_rows))
    n2["formations"]["11"]["E2"] = 0.4
    if not P.ecarts_v57(a_rows, n2, {"10"}, formations=True):
        bad.append("an arrival's row allowed to move")
    if c.real:
        from suptracker import robustesse_projection_gel as G
        if G.PROJECTION_V58.exists() and G.EMPREINTE_PROJECTION_V58:
            for path, frozen in ((G.PROJECTION_V58, G.EMPREINTE_PROJECTION_V58),
                                 (G.PROJECTION_FORMATIONS_V58, G.EMPREINTE_PROJECTION_FORMATIONS_V58)):
                if hashlib.sha256(path.read_bytes()).hexdigest() != frozen:
                    bad.append(f"digest {path.name}")
            f56, o56 = json.loads(G.PROJECTION_V56.read_text()), json.loads(G.PROJECTION_FORMATIONS_V56.read_text())
            f57, o57 = json.loads(G.PROJECTION_V58.read_text()), json.loads(G.PROJECTION_FORMATIONS_V58.read_text())
            s57 = hashlib.sha256(P.DOC.read_bytes()).hexdigest()
            if f57["preenregistrement"] != s57 or o57["preenregistrement"] != s57 or f57["version"] != "rm58":
                bad.append("v58 digest or version inside")
            emp57 = {k for k, r in o57["formations"].items() if r.get("emprunt")}
            ss56 = {k for k, r in o56["formations"].items() if r["G_sort"] is None and not r["lie"]
                    and r["type"] != "master"}
            if len(emp57) != 60 or f57["emprunts_v57"]["formations"] != 60:
                bad.append(f"{len(emp57)} borrowers")
            ec = P.ecarts_v57(f56, f57, emp57) + P.ecarts_v57(o56, o57, emp57, formations=True)
            if ec:
                bad.append(f"v57 moved outside its list: {ec[:3]}")
            for k in emp57:
                r = o57["formations"][k]
                if not r["lie"] or r["G_sort"] is not None or r["emprunt"]["confiance"] != "faible" \
                        or r["variation_metiers"] != sorted(r["variation_metiers"]) or not 0 <= r["E2"] <= 1:
                    bad.append(f"borrower {k}")
                    break
                if "vers" in r["emprunt"] and r["emprunt"]["regle"] == "mise_a_niveau_bts_mhr" and len(r["emprunt"]["vers"]) == 1:
                    a = o57["formations"][r["emprunt"]["vers"][0]]
                    if a["variation_metiers"][2] is None or abs(a["variation_metiers"][2] - r["variation_metiers"][2]) > 1e-4:
                        bad.append(f"borrower {k} is not its BTS's median")
                        break
            pt56, pt57 = f56["formations"]["par_type"], f57["formations"]["par_type"]
            if sum(v["sans_lien"] for v in pt56.values()) - sum(v["sans_lien"] for v in pt57.values()) != 60:
                bad.append("par_type sans_lien did not drop by 60")
            if f57["formations"]["reliees"] != f56["formations"]["reliees"]:
                bad.append("the own-linked count moved")
    return not bad, f"{bad[:6]}" if bad else "v57 sections 2-4 on crafted rows; refusals; allowed differences" + (
        " ; real files read" if c.real else "")


# ------------------------------------------------------------------------------------------------- mutants

@check("PJ10 v54: links only where π was empty, DN MADE and « sans sortie » types, new links on their own stream, the allowed differences")
def pj10(c):
    P = c.P
    bad = []
    F = formations_crafted()
    for f in F:
        f["cle"] = {"a": "1", "b": "2", "c": "3", "d": "mm:4", "e": "5", "f": "6", "g": "7", "h": "mm:8"}[f["cle"]]
    F[0]["type"], F[0]["tau"] = "BPJEPS_CS", 1              # « 1 » is a DN MADE typed with the BPJEPS
    liens = {"1": {"statut": "oui", "pi": {"F3": 1.0}}, "7": {"statut": "corrige", "pi": {"F1": 0.25, "F2": 0.75}},
             "5": {"statut": "a_reprendre", "pi": {}}, "2": {"statut": "sans_lien", "pi": {}}}
    props = {"2": ("Sans lien", "Licence", "Cycle préparatoire"), "5": ("Écoles", "X", "Y")}
    labels = {"1": "DN MADE - Animation", "2": "Licence - Animation"}
    G, cpt = P.applique_liens_v54(None, [], F, liens=liens, sans_sortie={("Licence", "Cycle préparatoire")}, props=props,
                                  labels=labels)
    by = {g["cle"]: g for g in G}
    if by["1"]["pi"] != {"F1": 0.7, "F2": 0.3} or by["1"].get("nouveau"):
        bad.append("a formation with a π took the link")
    if by["7"]["pi"] != {"F1": 0.25, "F2": 0.75} or not by["7"].get("nouveau"):
        bad.append("an empty π did not take the validated link")
    if (by["1"]["type"], by["1"]["tau"]) != ("autre_sans_duree", 3) or not by["1"].get("retype"):
        bad.append("DN MADE not retyped")
    if by["2"]["tau"] is not None or not by["2"].get("retype") or by["2"]["type"] != "Licence":
        bad.append("preparatory year not « sans sortie »")
    if by["5"]["tau"] != 2 or by["5"].get("retype") or by["5"]["pi"] != {"F3": 1.0}:
        bad.append("a formation to rework changed")
    if F[0]["type"] != "BPJEPS_CS" or F[6]["pi"]:
        bad.append("the input formations were modified")
    if cpt["nouvelles"] != 1 or cpt["dn_made"] != 1 or cpt["sans_sortie"] != 1:
        bad.append(f"counts {cpt}")
    # the separate stream: formations linked before draw exactly what they drew without the new link
    G53 = [dict(g, pi=dict(f["pi"])) for g, f in zip(G, F)]
    for g in G53:
        g.pop("nouveau", None)
    fp54 = P.prepare_formations(G, CODES, LOIS, UPS)
    fp53 = P.prepare_formations(G53, CODES, LOIS, UPS)
    nd, pq = 6, 4
    Sv = np.random.default_rng(3).normal(0, 0.1, (nd, len(CODES)))
    _, _, V54 = P.simule(fp54, {}, Sv, len(CODES), nd, paquet=pq, garder=False, pi_only=True)
    _, _, V53 = P.simule(fp53, {}, Sv, len(CODES), nd, paquet=pq, garder=False, pi_only=True)
    old = fp53["lie"]
    if not np.array_equal(V54[:, old], V53[:, old], equal_nan=True):
        bad.append("an already linked formation's draws moved")
    j = fp54["cles"].index("7")
    exp = np.zeros(nd)
    for q in range(math.ceil(nd / pq)):
        d0, d1 = q * pq, min(nd, (q + 1) * pq)
        r = np.random.Generator(np.random.PCG64(np.random.SeedSequence(2027, spawn_key=(5, 0, q, 54))))
        gam = r.standard_gamma(np.array([5.0 * 0.25, 5.0 * 0.75])[None], size=(d1 - d0, 2))
        pt = gam / gam.sum(-1, keepdims=True)
        exp[d0:d1] = pt[:, 0] * Sv[d0:d1, 0] + pt[:, 1] * Sv[d0:d1, 1]
    if not np.allclose(V54[:, j], exp, rtol=1e-5, atol=1e-6):
        bad.append("the new link is not drawn on key (5, bloc, paquet, 54)")
    # the allowed differences
    old_f = {"familles": {"A": {"stock": 1, "E2": 0.1}}, "formations": {"n": 1}, "sobol": {"dependantes": 3, "points": 2},
             "version": "rm53", "sensibilites": {"x": {"formations": {"E2_centiles": [1]}, "familles": {"A": {"E2": 1}}}}}
    new_f = {"familles": {"A": {"stock": 2, "E2": 0.1}}, "formations": {"n": 2}, "sobol": {"dependantes": 4, "points": 2},
             "version": "rm54", "liens_v54": {}, "sensibilites": {"x": {"formations": {"E2_centiles": [2]},
                                                                         "familles": {"A": {"E2": 1}}}}}
    if P.ecarts_v54(old_f, new_f, set(), set()):
        bad.append("an allowed family-file field flagged")
    for chemin, val in ((("familles", "A", "E2"), 0.2), (("sobol", "points"), 3),
                        (("sensibilites", "x", "familles", "A", "E2"), 2)):
        m = json.loads(json.dumps(new_f))
        o = m
        for k in chemin[:-1]:
            o = o[k]
        o[chemin[-1]] = val
        if not P.ecarts_v54(old_f, m, set(), set()):
            bad.append(f"{'.'.join(chemin)} allowed to move")
    row = {"type": "BTS", "lie": False, "G_sort": [[1.0]]}
    a_rows = {"formations": {"7": dict(row), "6": dict(row), "1": dict(row)}, "version": "rm53"}
    n_rows = {"formations": {"7": {**row, "lie": True, "E2": 0.3}, "6": {**row, "G_sort": None},
                             "1": dict(row)}, "version": "rm54"}
    if P.ecarts_v54(a_rows, n_rows, {"7"}, {"6"}, formations=True):
        bad.append("a new or retyped formation's row flagged")
    if not P.ecarts_v54(a_rows, n_rows, {"6"}, {"7"}, formations=True):
        bad.append("rows moved outside their own allowance")
    n_rows["formations"]["1"] = {**row, "G_sort": [[2.0]]}
    if not P.ecarts_v54(a_rows, n_rows, {"7"}, {"6"}, formations=True):
        bad.append("an untouched formation's leavers allowed to move")
    return not bad, f"{bad}" if bad else "rules of v54 sections 3-6 on crafted rows; old draws identical; key (5, b, q, 54)"


MUTANTS = {
    "AR: ρ and 1 − ρ swapped": ("(1.0 - rc) * m + rc * out[:, :, j - 1]", "rc * m + (1.0 - rc) * out[:, :, j - 1]"),
    "years before the first campaign not filled": ("prev = math.log(c[first])", "prev = float('nan')"),
    "a gap year takes nothing": ("                if y in c:\n                    prev = math.log(c[y])",
                                 "                if y in c:\n                    prev = math.log(c[y])\n                else:\n                    prev = float('nan')"),
    "last campaign at 0 ignored": ("    C[:, np.arange(C.shape[2])[None, :] >= zf[:, None]] = 0.0", "    pass"),
    "projection starts at the last campaign": ("proj = y > last", "proj = y >= last"),
    "exit year off by one": ("e = t - tau", "e = t - tau + 1"),
    "inflow measured from 2025": ("G[:, :, :-1] - G[:, :, [0]]", "G[:, :, :-1] - G[:, :, [1]]"),
    "π̃ not normalised": ("np.divide(gam, s, out=", "np.divide(gam, s * 0 + 1, out="),
    "concentration ignored": ("alpha = conc * pis", "alpha = 5.0 * pis"),
    "V includes 2030": ("FENETRE_V[0] <= a", "FENETRE_V[0] - 1 <= a"),
    "unlinked formation gets V = 0": ("v[:, ~lie[:, 0]] = np.nan", "v[:, ~lie[:, 0]] = 0.0"),
    "trend starts one year late": ("t = np.arange(len(SORTIES))[None, :]", "t = np.arange(1, len(SORTIES) + 1)[None, :]"),
    "Ñ weights 0.7 / 0.3": ("D.combine_v46(N39, NT[None])", "D.combine_v46(N39, NT[None], 0.7)"),
    "no stop on N39 <= 0": ("if not np.all(N39 > 0):", "if False:"),
    "P0Z-P4Z levels not drawn": ('lv[:, e["codes"].index(c)] = tp["ten_P"][:, j]', "pass"),
    "posts P left out": ('inflow = e["P"][None, :, None] + flux', "inflow = flux"),
    "ψ3 σ cl not added": ('choc = tp["psi3"][d0:d1][:, None] * sigma * fp["cl"][sl][None, :]', "choc = None"),
    "class coded from 2": ("- 3.0", "- 2.0"),
    "master gets a class": ('if classes is not None and f["source"] != "monmaster":', "if classes is not None:"),
    "comportement key is structure's": ('rngc = _gen_formation("comportement", b, q, cle)', 'rngc = _gen_formation("structure", b, q, cle)'),
    "Saltelli reads fA": ("np.mean(fB * (f - fA), 0)", "np.mean(fA * (f - fA), 0)"),
    "Jansen without the 2": ("np.mean((fA - f) ** 2, 0) / (2 * np.where(ok, var, 1)), np.nan)",
                             "np.mean((fA - f) ** 2, 0) / (1 * np.where(ok, var, 1)), np.nan)"),
    "dependence at 40 %": ("wins / boot >= seuil", "wins / boot >= seuil - 0.5"),
    "AB_g swaps one more array": ('"mesure": ("u", "ten_P"),', '"mesure": ("u", "ten_P", "h"),'),
    "warehouse tag not checked": ('if ptr.get("tag") != ENTREPOT_TAG:', "if False:"),
    "closed gate accepted": ('if not (out.get("porte") or {}).get("franchie"):', "if False:"),
    "Sobol seed key 8 for A": ("SOBOL_CLES = (7, 8, 9)", "SOBOL_CLES = (8, 8, 9)"),
    "v52: absent master keeps candidates": ("zfrom[i] = min(zfrom[i], years.index(lastc + 1))", "pass"),
    "v52: own last campaign ignored": ('lastc = int(f["derniere"]) if f.get("derniere") is not None else src_last', "lastc = src_last"),
    "v53: any formation's leavers may move": ("        if k in absents:\n            ra.pop", "        if True:\n            ra.pop"),
    "v53: absent set empty": ("int(f[\"derniere\"]) < last_src", "int(f[\"derniere\"]) < 0 and last_src"),
    "v54: new links on the reference stream": ("cle, v54=True),", "cle, v54=False),"),
    "v54: old rows drawn with the new π": ('fp["pi_ancien"][sl] if nv is not None else fp["pi"][sl]', 'fp["pi"][sl]'),
    "v54: stream key 55": ("V54_FLUX = 54 ", "V54_FLUX = 55 "),
    "v54: a link overwrites a π": ('if li["pi"] and not f.get("pi"):', 'if li["pi"]:'),
    "v54: DN MADE keeps τ 1": ('"autre_sans_duree", 3, True', '"autre_sans_duree", 1, True'),
    "v54: « sans sortie » keeps its exit": ('g["tau"], g["retype"] = None, True', 'g["retype"] = True'),
    "v56: reprised links on stream 54": ("cle, v56=True),", "cle, v54=True),"),
    "v56: stream key 57": ("V56_FLUX = 56 ", "V56_FLUX = 57 "),
    "v56: old rows drawn with the reprised π": ('np.where((nouveau | nouveau56)[:, None], 0.0, pis)', 'np.where(nouveau[:, None], 0.0, pis)'),
    "v56: a reprise overwrites a π": ("    if deja:\n        raise Refus", "    if False:\n        raise Refus"),
    "v56: absent formation ignored": ("    if absentes:\n        raise Refus(f\"version 56", "    if False:\n        raise Refus(f\"version 56"),
    "v56: sans sortie keeps its exit": ('g["tau"], g["retype56"] = None, True', 'g["retype56"] = True'),
    "v56: no-family formation linked": ('            if st == "relie":\n                g["pi"], g["nouveau56"]', '            if st != "sans_sortie":\n                g["pi"], g["nouveau56"]'),
    "v56: sans-sortie rows' type free": ('V56_LIGNE_SANS_SORTIE = ("G_sort",)', 'V56_LIGNE_SANS_SORTIE = ("G_sort", "type")'),
    "v56: liens_v54 may move": ("V56_CHAMPS_MOBILES = V54_CHAMPS_MOBILES", "V56_CHAMPS_MOBILES = V54_CHAMPS_MOBILES + ((\"liens_v54\",),)"),
    "v54: every row's leavers may move": ("(V54_LIGNE_RETYPEE if k in retypees else ())", "V54_LIGNE_RETYPEE"),
    "v54: family E2 allowed to move": ('("formations",), ("sobol", "dependantes")', '("formations",), ("familles", "*", "E2"), ("sobol", "dependantes")'),
    "v55: the filière written again": ('"type_nom": [f["type"] for f in F]}', '"type_nom": [_type(f) for f in F]}'),
    "v55: a row's E2 may move": ('("formations", "*", "type"))', '("formations", "*", "type"), ("formations", "*", "E2"))'),
    "v55: family E2 may move": ('V55_CHAMPS_MOBILES = (("formations", "par_type"),', 'V55_CHAMPS_MOBILES = (("formations", "par_type"), ("familles", "*", "E2"),'),
    "v57: a BTS MHR of another UAI": ("if u == uai and (fo, fl) == V57_BTS_MHR", "if (fo, fl) == V57_BTS_MHR"),
    "v57: an unlinked arrival read": ('bad = [k for k in e["vers"] if k not in relie]', 'bad = []'),
    "v58: an arrival needs its own exit again": ('if f.get("pi")}             # v58 2', 'if f.get("pi") and f.get("tau") is not None}  # v58 2'),
    "v57: a fourth group read": ('raise Refus(f"version 57 : formation sans sortie hors des trois groupes', 'continue\n            raise Refus(f"version 57 : formation sans sortie hors des trois groupes'),
    "v57: CUPGE arrivals not checked": ("if tuple(vers) != V57_CUPGE_ARRIVEES:", "if False:"),
    "v57: borrowed V is the first arrival": ("out[:, j] = cols.mean(1)", "out[:, j] = cols[:, 0]"),
    "v57: missing arrival V read": ("            if not np.isfinite(cols).all():\n", "            if False:\n"),
    "v57: borrowers counted without link": ('d["sans_lien"] += int(not ok and str(c) not in emp)', 'd["sans_lien"] += int(not ok)'),
    "v57: an arrival row may move": ("libres = V57_LIGNE_EMPRUNT if k in emprunteuses else ()", "libres = V57_LIGNE_EMPRUNT"),
    "v57: borrower's G_sort free": ('V57_LIGNE_EMPRUNT = ("lie",', 'V57_LIGNE_EMPRUNT = ("G_sort", "lie",'),
    "v57: confidence moyenne": ('V57_CONFIANCE = "faible"', 'V57_CONFIANCE = "moyenne"'),
    "v52: a moving field outside the list": ('("familles", "*", "stock"), ', '("familles", "*", "stock"), ("familles", "*", "E2"), '),
}


def mutant_module(old: str, new: str):
    assert SRC.count(old) >= 1, old
    src = SRC.replace(old, new, 1)
    mod = types.ModuleType("suptracker.robustesse_projection_mutant")
    mod.__package__ = "suptracker"
    mod.__file__ = P0.__file__
    exec(compile(src, P0.__file__, "exec"), mod.__dict__)     # noqa: S102 - a red team's own mutant
    return mod


def run_mutants() -> list[str]:
    missed = []
    for name, (old, new) in MUTANTS.items():
        mod = mutant_module(old, new)
        c = Ctx(False, mod)
        try:
            ok = all(f(c)[0] for n, f in CHECKS)
        except Exception:  # noqa: BLE001 - a crash is a catch
            ok = False
        if ok:
            missed.append(name)
    return missed


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--no-mutants", action="store_true")
    a = ap.parse_args(argv)
    c = Ctx(a.real)
    fails = 0
    for name, f in CHECKS:
        ok, info = f(c)
        print(("PASS " if ok else "FAIL ") + name)
        print("     ", info)
        fails += not ok
    if not a.no_mutants:
        missed = run_mutants()
        n = len(MUTANTS)
        print(("PASS " if not missed else "FAIL ") + f"mutants: {n - len(missed)} of {n} caught; missed {missed}")
        fails += bool(missed)
    print(f"{len(CHECKS)} checks passed" if not fails else f"{fails} failure(s)")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
