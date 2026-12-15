"""Robustesse 2035, the demand module of pre-registration v5 with the BMO surveys 2016-2026: pre-registration v10
(`docs/robustesse/preenregistrement-v10.md`, SHA-256 in `methode_robustesse.PREENREGISTREMENT`).

- `bmo(annee)` (v10 2): one BMO workbook summed per BMO métier, over every basin x département row (an exact repeat counted once);
  the difficult share over the rows where both numbers are published (« * » = masked, from 2018). 2016-2023: FAP-2009 sub-codes;
  2024-2026: FAP-2021 codes, a family = the first three characters.
- Test B (v10 3, EXPLORATORY: employment 2004-2024 was read for the 2015 test): five rolling origins 2016-2020; at origin o the
  inputs are « Les métiers en 2022 » (M, p), the BMO of year o (B), Frey and Osborne (F), sub-code weights from the employment
  of (o - 1, o); v5's module and four competitors on the pseudo-origins o - 6 .. o - 4; h = 4. Measures pooled over the five
  origins in one domain bootstrap (a drawn domain brings its families at every origin), each origin and the origins 2018-2019
  (no window touching 2020) published apart. Minimum detectable effect by v5 section 6 at the five origins, first.
- Test C (v10 4, CONFIRMATORY): the laws at the origin 2024 (« Les métiers en 2030 », BMO 2024, pseudo-origins 2018-2020),
  h = 1..4, written ONCE to `docs/robustesse/t1r-c-previsions-2024.json` with the BMO 2025 and 2026 sensitivity; judged by the
  frozen `juge_c` when the Dares publishes later years (seed 2028), only once C's minimum detectable effect is published
  (`edm_c_publie`: file + `EMPREINTE_EDM_C`); above 15 % C is « non concluant ».

Nothing a student reads uses this module. Red team `scripts/redteam_t1r.py`.
"""
from __future__ import annotations

import collections
import hashlib
import json
import math
import zipfile
from pathlib import Path

import numpy as np

from suptracker import robustesse_t1 as T
from suptracker import robustesse_t1o as O
from suptracker import robustesse_t1p as P

VERSION = "t1r-0"
# SHA-256 of docs/robustesse/edm-t1r-b.json, published in its own commit; test B is refused until it is set (scripts/t1r_essai.py)
EMPREINTE_EDM_B: str | None = "5ea32e6ec49e13260ffda79db25148baa00a41507882c6a24e8ddb4426d6145e"
# SHA-256 of docs/robustesse/t1r-c-previsions-2024.json, published in its own commit; the judgement of C reads only this file
EMPREINTE_PREVISIONS_C: str | None = "536b0c4530eb087243824d58b01c88bad3dce4e4961c233d2c20ff6bcb4cb8f1"
# SHA-256 of docs/robustesse/edm-t1r-c.json (v10 4.3: published before the first judgement); C is never judged until it is set
EMPREINTE_EDM_C: str | None = None

BMO_DIR = T.EPOQUE / "bmo"
ANNEES_BMO = tuple(range(2016, 2027))
FAP2021_DES = 2024                                       # v10 2: from 2024 the BMO codes are FAP-2021
ORIGINES_B = (2016, 2017, 2018, 2019, 2020)              # v10 3
SANS_2020 = (2018, 2019)                                 # v10 3.3: no window (o - 1, o) .. (o + 3, o + 4) contains 2020
DECALAGES = (6, 5, 4)                                    # v10 3.2: pseudo-origins o - 6, o - 5, o - 4
H = P.H
ORIGINE_C = 2024                                         # v10 4
HORIZONS_C = (1, 2, 3, 4)
SENSIBILITE_C = (2025, 2026)                             # v10 4.2: BMO 2025, 2026 in place of 2024, frozen, outside the rule
GRAINE_C = 2028                                          # v10 4.3
PART_COMPARABLE_MIN = 0.80                               # v10 4.3: under 80 % of the 86 families comparable = non concluant
CONCURRENTS_B = P.CONCURRENTS                            # tendance, metiers2022, reference, poids_egaux (v5 4.1)
CONCURRENTS_C = ("tendance", "metiers2030", "reference", "poids_egaux")
N_BOOT = P.N_BOOT
N_BOOT_EDM = P.N_BOOT_EDM
N_REP = P.N_REP
GRAINE = P.GRAINE
DOCS = T.ROOT / "docs" / "robustesse"
EDM_B = DOCS / "edm-t1r-b.json"
RESULTAT_B = DOCS / "t1r-b-resultat.json"
PREVISIONS_C = DOCS / "t1r-c-previsions-2024.json"
# The forecasts file (4.4 MB) is left out of the Vercel function (.vercelignore, v50: the bundle limit); the method page prints
# its frozen digest and this summary, which the red team TR checks against the file wherever the file is present
PREVISIONS_C_RESUME = {"concurrents": ["tendance", "metiers2030", "reference", "poids_egaux"], "familles": 86}
EDM_C = DOCS / "edm-t1r-c.json"


# ----------------------------------------------------------------------------------------------------- the BMO (v10 2)
def _num(v) -> float | None:
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip()
    if s in ("", "*"):
        return None
    return float(s.replace(",", "."))


def _cle(h) -> str:
    return str(h or "").strip().lower()


def bmo(annee: int, path: Path | None = None) -> dict[str, dict]:
    """Per BMO métier: projects and difficult projects over the rows where BOTH are published (`projets_lus`, `difficiles_lus`),
    all published projects (`projets`), rows read, masked rows. An exact repeat of a row (basin, métier, département code and the
    three numbers) is counted once."""
    path = path or BMO_DIR / f"bmo_{annee}.xlsx"
    with zipfile.ZipFile(path) as z:
        wb = T.ET.fromstring(z.read("xl/workbook.xml"))
        noms = [s.get("name") for s in wb.iter(f"{T._NS}sheet")]
        feuille = next(n for n in noms if not n.lower().startswith("description"))
        it = T._rows(z, T._sheet_path(z, feuille), T._shared(z))
        head = [_cle(h) for h in next(it)]
        im = next(i for i, h in enumerate(head) if h in ("métier", "metier", "code métier bmo"))
        idp = next(i for i, h in enumerate(head) if h in ("département", "dept"))
        ib = next(i for i, h in enumerate(head) if h.startswith("be") and h[2:].isdigit())
        ia, ix, isn = head.index("met"), head.index("xmet"), head.index("smet")
        vus: set = set()
        acc: dict[str, dict] = {}
        for r in it:
            if not r or len(r) <= max(im, ia, ix) or not r[im]:
                continue
            code = str(r[im]).strip()
            dep = r[idp]
            dep = str(int(dep)) if isinstance(dep, float) else str(dep or "").strip().lstrip("0")
            bas = r[ib]
            bas = str(int(bas)) if isinstance(bas, float) else str(bas or "").strip().lstrip("0")
            cle = (bas, code, dep, str(r[ia]).strip(), str(r[ix]).strip(), str(r[isn] if isn < len(r) else "").strip())
            if cle in vus:
                continue
            vus.add(cle)
            a = acc.setdefault(code, {"projets": 0.0, "projets_lus": 0.0, "difficiles_lus": 0.0, "lignes": 0, "masquees": 0})
            a["lignes"] += 1
            m, x = _num(r[ia]), _num(r[ix])
            if m is not None:
                a["projets"] += m
            if m is None or x is None:
                a["masquees"] += 1
                continue
            a["projets_lus"] += m
            a["difficiles_lus"] += x
    return acc


def part_difficile(acc: dict[str, dict]) -> dict[str, float]:
    """B(c) = difficult / projects over the rows where both are published, when those projects are > 0 (v10 2)."""
    return {c: a["difficiles_lus"] / a["projets_lus"] for c, a in acc.items() if a["projets_lus"] > 0}


# ---------------------------------------------------------------------------------------------- the inputs (v10 3.1, 4.1)
def poids(emp: dict, a: int, b: int) -> tuple[list[str], np.ndarray]:
    """v5 2.2 with the employment mean of the years (a, b): x(c) per FAP-2009 sub-code by multiplicative NNLS on the FAP228
    employment. `poids(emp, 2014, 2015)` = `robustesse_t1p.poids_souscodes` (red team TR3)."""
    bs = T.bascule(sheet="FAP2009_FAP228")
    src = sorted({s for s, _, _ in bs})
    tg = sorted({t for _, t, _ in bs})
    si, ti = {s: i for i, s in enumerate(src)}, {t: i for i, t in enumerate(tg)}
    A = np.zeros((len(tg), len(src)))
    for s, t, p in bs:
        A[ti[t], si[s]] += p
    y = np.array([(emp[t][a] + emp[t][b]) / 2 if a in emp.get(t, {}) and b in emp.get(t, {}) else np.nan for t in tg])
    ok = ~np.isnan(y)
    Ao, yo = A[ok], y[ok]
    x = np.full(len(src), yo.sum() / len(src))
    aty = Ao.T @ yo
    for _ in range(P.NNLS_ITER):
        x *= aty / np.maximum(Ao.T @ (Ao @ x), 1e-12)
    return src, x


def _etaleur(fam: list[str], src: list[str], x: np.ndarray):
    """The v5 2.2 family value: the W(j, c) = x(c) P(j | c) weighted mean of the sub-codes having one."""
    si = {s: i for i, s in enumerate(src)}
    fi = {c: i for i, c in enumerate(fam)}
    Pm = np.zeros((len(fam), len(src)))
    for s, t, p in T.bascule():
        Pm[fi[t], si[s]] += p
    W = Pm * x

    def spread(vals: dict) -> np.ndarray:
        v = np.array([vals.get(s, np.nan) for s in src])
        m = ~np.isnan(v)
        den = W[:, m].sum(1)
        return np.where(den > 0, (W[:, m] * v[m]).sum(1) / np.where(den > 0, den, 1.0), np.nan)
    return spread


def b_familles(annee: int, fam: list[str], src: list[str], spread, acc: dict | None = None) -> np.ndarray:
    """B(j) of the BMO `annee` (v10 2): FAP-2009 years through the sub-code weights; FAP-2021 years per family (first three
    characters), difficult / projects summed over the family's codes on the both-published rows."""
    acc = acc if acc is not None else bmo(annee)
    if annee < FAP2021_DES:
        return spread(part_difficile(acc))
    num, den = collections.Counter(), collections.Counter()
    for c, a in acc.items():
        num[c[:3]] += a["difficiles_lus"]
        den[c[:3]] += a["projets_lus"]
    return np.array([num[f] / den[f] if den[f] > 0 else np.nan for f in fam])


def entrees_b(d: dict, o: int, F: np.ndarray | None = None, acc: dict | None = None) -> dict:
    """v10 3.1 at the origin o: M, p of « Les métiers en 2022 » (v5 2.3), B of the BMO o, F of Frey and Osborne, the sub-code
    weights from the employment of (o - 1, o)."""
    fam = d["familles"]
    src, x = poids(d["emploi"], o - 1, o)
    spread = _etaleur(fam, src, x)
    fr = [r for r in T.metiers2022() if r["niveau"] == "famille"]
    g = {r["code"]: math.log(r["emploi_2022"] / (r["emploi_2022"] - r["creations_central"])) / 10 for r in fr}
    p = {r["code"]: r["postes_central"] / (r["emploi_2022"] - r["creations_central"]) for r in fr}
    of = {s: P._famille_m2022(s, fr) for s in src}
    return {"M": spread({s: g[of[s]] for s in src}), "p": spread({s: p[of[s]] for s in src}),
            "B": b_familles(o, fam, src, spread, acc), "F": P._fo_familles(fam) if F is None else F, "souscodes": src, "x": x}


def metiers2030() -> list[dict]:
    """The published families and the two calculated groups of « Les métiers en 2030 » (the site's own reader)."""
    from suptracker import emploi2030
    return emploi2030.read_workbook(emploi2030.source_path())


def famille_m2030(code: str, lignes: list[dict]) -> dict | None:
    """v10 4.1: a FAP-2009 sub-code's row: its first three characters, else the calculated group listing them; K0Z, X0Z: none."""
    for r in lignes:
        if not r["calcule"] and r["fap87"] == code[:3]:
            return r
    for r in lignes:
        if r["calcule"] and code[:3] in r["membres"].split(","):
            return r
    return None


def entrees_c(d: dict, b_annee: int = ORIGINE_C, F: np.ndarray | None = None, acc: dict | None = None,
              lignes: list[dict] | None = None) -> dict:
    """v10 4.1: M = ln((E2019 + net creations) / E2019) / 11 and p = posts / E2019 of « Les métiers en 2030 » (reference
    scenario), B of the BMO `b_annee` (2024; 2025 and 2026 for the sensitivity), F, sub-code weights from 2023-2024."""
    fam = d["familles"]
    src, x = poids(d["emploi"], ORIGINE_C - 1, ORIGINE_C)
    spread = _etaleur(fam, src, x)
    lignes = lignes if lignes is not None else metiers2030()
    g, p = {}, {}
    for s in src:
        r = famille_m2030(s, lignes)
        if r and r["emploi_2019"] and r["creations"] is not None and r["postes"] is not None:
            g[s] = math.log((r["emploi_2019"] + r["creations"]) / r["emploi_2019"]) / 11
            p[s] = r["postes"] / r["emploi_2019"]
    return {"M": spread(g), "p": spread(p), "B": b_familles(b_annee, fam, src, spread, acc),
            "F": P._fo_familles(fam) if F is None else F, "souscodes": src, "x": x}


# ------------------------------------------------------------------------------------------ module and competitors
def scores(e: dict, T_: np.ndarray, concurrents: tuple) -> dict:
    """v5 4.1, the projection's key renamed to the test's (« metiers2022 » for B, « metiers2030 » for C)."""
    s = P.scores(e, T_)
    return dict(zip(concurrents, (s["tendance"], s["metiers2022"], s["reference"], s["poids_egaux"])))


def ajuste(L: np.ndarray, Y: np.ndarray, annees: tuple, dom: np.ndarray, e: dict, o: int, concurrents: tuple) -> dict:
    """v5 3-4 at the origin o: the module on the pseudo-origins o - 6 .. o - 4 (covariance x 3), the competitors' isotonic
    distributional regressions on the same; the law at h = 4 and the trend at o."""
    origines = tuple(o - k for k in DECALAGES)
    X, y, gr, Ts = P.empile(L, Y, annees, dom, e, origines)
    fit = P.module_fit(X, y, gr, len(origines))
    T_ = P.pente(L, annees, o)
    Xo = P.design(T_, e)
    n = len(dom)
    lois = {}
    for k in concurrents:
        sc_train = np.concatenate([scores(e, Ts[i * n:(i + 1) * n], concurrents)[k] for i in range(len(origines))])
        f = P.idr_fit(sc_train, y)
        sc = scores(e, T_, concurrents)[k]
        lois[k] = (f["z"], [P.idr_loi(f, v) if not np.isnan(v) else None for v in sc])
    mu, sd = P.module_loi(fit, Xo, H)
    return {"fit": fit, "T": T_, "X": Xo, "mu": mu, "sd": sd, "lois": lois}


# ---------------------------------------------------------------------------------------------------- data access
def donnees(annee_max: int) -> dict:
    """The 86 families, their domain and the employment 2004..annee_max (the portraits' only door)."""
    return O.donnees(annee_max)


def realise(Y: np.ndarray, annees: tuple, o: int, h: int = H) -> np.ndarray:
    """ln mean(o + h - 1, o + h) - ln mean(o - 1, o); NaN when a year is missing."""
    ok = all(a in annees for a in (o - 1, o, o + h - 1, o + h))
    return P.cible(Y, annees, o, h) if ok else np.full(len(Y), np.nan)


# ------------------------------------------------------------------------------------------------ the pooled measures
def mesures(mu, sd, yv, lois_lignes, dom_all, comptes, concurrents) -> dict:
    """v5 section 5 on stacked rows (origin, family): `lois_lignes[k]` = per row (support, CDF) or None. Calibration, ranks,
    recul, deciles, PIT of the module; per competitor the CRPS gain, its 5th percentile, the rank difference and its 5th
    percentile, the recul AUC and Brier. The bootstrap draws domains (`comptes` columns), each bringing all its rows."""
    vu = ~np.isnan(yv)
    nd = comptes.shape[1]
    n_boot = comptes.shape[0]
    cm = P.crps_normal(mu, sd, np.where(vu, yv, 0.0))
    res = {"lignes_lues": int(vu.sum()), "concurrents": {}}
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
    for k in concurrents:
        rows = lois_lignes[k]
        ok = vu & np.array([r is not None for r in rows])
        idx = np.flatnonzero(ok)
        ck = np.array([P.crps_discret(rows[i][0], rows[i][1], float(yv[i])) for i in idx])
        med = np.array([rows[i][0][int(np.searchsorted(rows[i][1], 0.5))] for i in idx])
        p0 = np.array([float(rows[i][1][rows[i][0] < 0][-1]) if (rows[i][0] < 0).any() else 0.0 for i in idx])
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
            "lignes": len(idx), "crps_moyen": round(float(ck.mean()), 5),
            "gain": round(g, 5), "gain_p5": round(g5, 5), "gain_intervalle_90": P._q(gb, (5, 95)),
            "spearman": round(rk, 4), "spearman_module": round(rm, 4), "ecart_rangs": round(rm - rk, 4),
            "ecart_rangs_p5": round(float(np.percentile(diffs, 5)), 4), "tirages_rangs_indefinis": n_boot - len(diffs),
            "auc_recul": None if (a_ := P.auc(p0, evt[ok])) is None else round(a_, 4),
            "brier_recul": round(float(np.mean((p0 - evt[ok]) ** 2)), 4),
            "gain_ok": g5 > 0, "rangs_ok": float(np.percentile(diffs, 5)) > P.MARGE_RANGS,
        }
    res["calage_ok"] = not (res["couverture_50"]["rejetee"] or res["couverture_80"]["rejetee"])
    res["regle"] = P.regle(res)
    return res


# -------------------------------------------------------------------------------------------------------- test B
def _empile_b(par_origine: dict, yv: dict, dom: np.ndarray, doms: list, origines: tuple, concurrents: tuple):
    """Stack the given origins' laws and outcomes: (mu, sd, y, per-row laws, domain index)."""
    di = np.array([doms.index(x) for x in dom])
    mu = np.concatenate([par_origine[o]["mu"] for o in origines])
    sd = np.concatenate([par_origine[o]["sd"] for o in origines])
    y = np.concatenate([yv[o] for o in origines])
    lois = {k: [(par_origine[o]["lois"][k][0], F) if F is not None else None for o in origines
                for F in par_origine[o]["lois"][k][1]] for k in concurrents}
    return mu, sd, y, lois, np.tile(di, len(origines))


def ajuste_b(d: dict, L: np.ndarray, Y: np.ndarray, annees: tuple, F: np.ndarray, bmos: dict) -> dict:
    """Module and competitors at each of the five origins (inputs of that origin, years up to it only)."""
    out = {}
    for o in ORIGINES_B:
        k = annees.index(o) + 1
        e = entrees_b(d, o, F, bmos.get(o))
        out[o] = ajuste(L[:, :k], Y[:, :k], annees[:k], d["domaines"], e, o, CONCURRENTS_B)
    return out


def edm_b(d: dict | None = None, n_rep: int = N_REP, n_boot: int = N_BOOT_EDM, graine: int = GRAINE, progres=None,
          entrees: dict | None = None, etat: Path | None = None) -> dict:
    """v10 3.3: v5 section 6 at the five origins. Drift and shocks from 2004-2015 (v5), trajectories 2004-2024 from the
    observed 2004, the module and the four competitors fitted at each origin on the simulated years, skill kappa injected on
    every stacked row; the pooled gain tested against each competitor; the largest of the four thresholds. `etat`: a resume file
    written after every repetition (counters and the generator's state), read back if present for the SAME plan: a resumed run
    gives exactly the uninterrupted result (red team TR8)."""
    d = d or donnees(max(ORIGINES_B) + H)
    annees = d["annees"]
    dom = d["domaines"]
    doms = sorted(set(dom))
    n = len(dom)
    F = P._fo_familles(d["familles"])
    entrees = entrees or {o: entrees_b(d, o, F) for o in ORIGINES_B}
    g = P._dgp({"Y": d["Y"][:, :annees.index(T.ANNEE_ORIGINE) + 1], "domaines": dom})
    rng = np.random.default_rng(graine)
    succes = {k: np.zeros(len(P.KAPPAS)) for k in CONCURRENTS_B}
    gains = {k: np.zeros(len(P.KAPPAS)) for k in CONCURRENTS_B}
    plan = {"version": VERSION, "repetitions": n_rep, "tirages": n_boot, "graine": graine, "familles": list(d["familles"])}
    debut = 0
    if etat is not None and Path(etat).exists():
        st = json.loads(Path(etat).read_text())
        if st["plan"] != plan:
            raise ValueError("test B : le fichier de reprise ne correspond pas à ce calcul")
        debut = st["fait"]
        succes = {k: np.array(v) for k, v in st["succes"].items()}
        gains = {k: np.array(v) for k, v in st["gains"].items()}
        rng.bit_generator.state = st["generateur"]
    for r in range(debut, n_rep):
        eps = (g["chol"] @ rng.standard_normal((n, len(annees) - 1))) * g["s"][:, None]
        Lsim = np.log(d["Y"][:, :1]) + np.concatenate([np.zeros((n, 1)), np.cumsum(g["delta"][:, None] + eps, axis=1)], axis=1)
        Ysim = np.exp(Lsim)
        par, ys = {}, {}
        for o in ORIGINES_B:
            k = annees.index(o) + 1
            par[o] = ajuste(Lsim[:, :k], Ysim[:, :k], annees[:k], dom, entrees[o], o, CONCURRENTS_B)
            ys[o] = P.cible(Ysim, annees, o, H)
        mu, sd, y, lois, dall = _empile_b(par, ys, dom, doms, ORIGINES_B, CONCURRENTS_B)
        ck = {k: np.array([P.crps_discret(l[0], l[1], float(v)) if l is not None else np.nan for l, v in zip(lois[k], y)])
              for k in CONCURRENTS_B}
        comptes = P.comptes_bootstrap(rng, len(doms), n_boot)
        for i, kap in enumerate(P.KAPPAS):
            cm = P.crps_normal((1 - kap) * mu + kap * y, sd, y)
            for k in CONCURRENTS_B:
                ok = ~np.isnan(ck[k])
                gv, p5 = P.gain_test(cm[ok], ck[k][ok], dall[ok], comptes)
                gains[k][i] += gv
                succes[k][i] += p5 > 0
        if etat is not None:
            tmp = Path(str(etat) + ".tmp")
            tmp.write_text(json.dumps({"plan": plan, "fait": r + 1, "generateur": rng.bit_generator.state,
                                       "succes": {k: v.tolist() for k, v in succes.items()},
                                       "gains": {k: v.tolist() for k, v in gains.items()}}))
            tmp.replace(etat)
        if progres:
            progres(r)
    par_c = {}
    for k in CONCURRENTS_B:
        p = succes[k] / n_rep
        gm = gains[k] / n_rep
        m = P.seuil_puissance(p, gm)
        par_c[k] = {"puissance": [round(float(v), 4) for v in p], "gain_moyen": [round(float(v), 5) for v in gm],
                    "edm": None if m is None else round(m, 5)}
    vals = [par_c[k]["edm"] for k in CONCURRENTS_B]
    total = None if any(v is None for v in vals) else max(vals)
    return {"version": VERSION, "preenregistrement": "v10 section 3", "origines": list(ORIGINES_B), "repetitions": n_rep,
            "tirages_bootstrap": n_boot, "graine": graine, "kappas": list(P.KAPPAS), "puissance_visee": P.PUISSANCE,
            "rho_domaine": round(g["rho"], 4), "familles": n, "par_concurrent": par_c, "edm": total,
            "non_concluant": total is None or total > P.SEUIL_NON_CONCLUANT}


def essai_b(d: dict | None = None, n_boot: int = N_BOOT, graine: int = GRAINE, F: np.ndarray | None = None,
            bmos: dict | None = None) -> dict:
    """v10 3.3: the five origins, each fitted on its own years, scored on (o + 3, o + 4); pooled measures (the verdict's),
    each origin alone and the origins 2018-2019 apart, all in the same domain draws."""
    d = d or donnees(max(ORIGINES_B) + H)
    annees = d["annees"]
    dom = d["domaines"]
    doms = sorted(set(dom))
    F = P._fo_familles(d["familles"]) if F is None else F
    bmos = bmos or {}
    L = np.log(d["Y"])
    par = ajuste_b(d, L, d["Y"], annees, F, bmos)
    ys = {o: realise(d["Y"], annees, o) for o in ORIGINES_B}
    rng = np.random.default_rng(graine)
    comptes = P.comptes_bootstrap(rng, len(doms), n_boot)
    out = {"version": VERSION, "preenregistrement": "v10 section 3", "statut": "exploratoire", "origines": list(ORIGINES_B),
           "familles": len(dom), "domaines": len(doms), "tirages_bootstrap": n_boot, "graine": graine,
           "modules": {str(o): {"theta": [round(float(v), 5) for v in par[o]["fit"]["theta"]],
                                "sigma": par[o]["fit"]["sigma"], "tau": par[o]["fit"]["tau"]} for o in ORIGINES_B}}
    for nom, origines in (("reunies", ORIGINES_B), ("sans_2020", SANS_2020), *((str(o), (o,)) for o in ORIGINES_B)):
        mu, sd, y, lois, dall = _empile_b(par, ys, dom, doms, origines, CONCURRENTS_B)
        out[nom] = mesures(mu, sd, y, lois, dall, comptes, CONCURRENTS_B)
    return out


def verdict_b(resultat: dict, edm_publie: dict) -> str:
    """Exploratory (v10 3.3): « non concluant » when the published MDE says so; else « réussi » / « raté » on the pooled rule."""
    if edm_publie.get("non_concluant", True):
        return "non concluant"
    return "réussi" if resultat["reunies"]["regle"] else "raté"


# -------------------------------------------------------------------------------------------------------- test C
def _loi_json(z: np.ndarray, Fs: list) -> dict:
    return {"z": [round(float(v), 6) for v in z], "F": [None if F is None else [round(float(v), 6) for v in F] for F in Fs]}


def previsions_c(d: dict | None = None, F: np.ndarray | None = None, bmos: dict | None = None,
                 lignes: list[dict] | None = None) -> dict:
    """v10 4.2: the laws at the origin 2024 for h = 1..4, module (mean, sd) and competitors (support, CDF at h = 4; other h by
    `robustesse_t1p.idr_horizon` when judged), with BMO 2024, then the 2025 and 2026 sensitivity. No year after 2024 is read."""
    d = d or donnees(ORIGINE_C)
    if max(d["annees"]) > ORIGINE_C:
        raise ValueError("test C : aucune année après 2024 ne sert à la prévision (pré-enregistrement v10, section 4.2)")
    fam = d["familles"]
    F = P._fo_familles(fam) if F is None else F
    bmos = bmos or {}
    lignes = lignes if lignes is not None else metiers2030()
    L = np.log(d["Y"])
    out = {"version": VERSION, "preenregistrement": "v10 section 4", "statut": "confirmatoire", "origine": ORIGINE_C,
           "base": [ORIGINE_C - 1, ORIGINE_C], "familles": fam, "domaines": [str(x) for x in d["domaines"]],
           "horizons": list(HORIZONS_C), "concurrents": list(CONCURRENTS_C), "jeux": {}}
    for b in (ORIGINE_C, *SENSIBILITE_C):
        e = entrees_c(d, b, F, bmos.get(b), lignes)
        a = ajuste(L, d["Y"], d["annees"], d["domaines"], e, ORIGINE_C, CONCURRENTS_C)
        mods = {}
        for h in HORIZONS_C:
            mu, sd = P.module_loi(a["fit"], a["X"], h)
            mods[str(h)] = {"moyenne": [round(float(v), 6) for v in mu], "ecart_type": [round(float(v), 6) for v in sd]}
        out["jeux"][f"bmo{b}"] = {
            "bmo": b, "principal": b == ORIGINE_C,
            "module": {"theta": [round(float(v), 6) for v in a["fit"]["theta"]], "sigma": a["fit"]["sigma"],
                       "tau": a["fit"]["tau"], "lois": mods},
            "concurrents": {k: _loi_json(*a["lois"][k]) for k in CONCURRENTS_C},
        }
    return out


def edm_c_publie() -> dict:
    """v10 4.3: C's minimum detectable effect as published (file + digest in `EMPREINTE_EDM_C`); refused otherwise."""
    if EMPREINTE_EDM_C is None or not EDM_C.exists() \
            or hashlib.sha256(EDM_C.read_bytes()).hexdigest() != EMPREINTE_EDM_C:
        raise ValueError("test C : l'effet minimal n'est pas publié avec son empreinte, aucun jugement (pré-enregistrement v10, 4.3)")
    return json.loads(EDM_C.read_text(encoding="utf-8"))


def juge_c(prev: dict, annuel: dict, h: int, edm: dict, n_boot: int = N_BOOT, graine: int = GRAINE_C,
           jeu: str = f"bmo{ORIGINE_C}") -> dict:
    """v10 4.3: the frozen laws of `prev` scored on the employment `annuel` (family -> year -> value) at horizon h, with v5
    section 5's measures. `edm` = C's published minimum detectable effect (`edm_c_publie()`): none = no judgement, above 15 %
    (its own « non concluant ») = non concluant, the measures still published. Families whose base or end years are missing
    are not comparable; under 80 % = non concluant."""
    if not isinstance(edm, dict) or "non_concluant" not in edm:
        raise ValueError("test C : jugé seulement avec son effet minimal publié (pré-enregistrement v10, 4.3)")
    fam, doms_l = prev["familles"], prev["domaines"]
    o = prev["origine"]
    a, b = o + h - 1, o + h
    yv = np.array([math.log((annuel[c][a] + annuel[c][b]) / 2) - math.log((annuel[c][o - 1] + annuel[c][o]) / 2)
                   if c in annuel and all(y in annuel[c] for y in (o - 1, o, a, b)) else np.nan for c in fam])
    comparables = int((~np.isnan(yv)).sum())
    out = {"horizon": h, "annees": [a, b], "jeu": jeu, "familles_comparables": comparables,
           "principal": h == H and prev["jeux"][jeu].get("principal") is True, "graine": graine, "tirages_bootstrap": n_boot, "edm_non_concluant": bool(edm["non_concluant"])}
    if comparables < PART_COMPARABLE_MIN * len(fam):
        out["non_concluant"] = True
        return out
    g = prev["jeux"][jeu]
    mu = np.array(g["module"]["lois"][str(h)]["moyenne"])
    sd = np.array(g["module"]["lois"][str(h)]["ecart_type"])
    lois = {}
    for k in prev["concurrents"]:
        z = np.array(g["concurrents"][k]["z"])
        lois[k] = [None if F is None else ((z if h == H else P.idr_horizon(z, np.array(F), h)), np.array(F))
                   for F in g["concurrents"][k]["F"]]
    doms = sorted(set(doms_l))
    dall = np.array([doms.index(x) for x in doms_l])
    comptes = P.comptes_bootstrap(np.random.default_rng(graine), len(doms), n_boot)
    out["mesures"] = mesures(mu, sd, yv, lois, dall, comptes, tuple(prev["concurrents"]))
    out["non_concluant"] = bool(edm["non_concluant"])
    return out
