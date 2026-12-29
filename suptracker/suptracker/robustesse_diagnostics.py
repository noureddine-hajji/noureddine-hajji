"""Robustesse 2035, remodel phase 1 (owner, 2026-12-06: « Lance la remodélisation de la robustesse et suis tes recommandations »):
the five diagnostics 1.8 of the specification and its stability test T3, measured on the CURRENT model (the reference: robustesse.py
2027.3 for the jobs, robustesse_formation.py 2027.9-f for the formations). SHADOW ONLY: no score, level or repère a student reads
changes; the figures are stored beside the warehouse (r35_diagnostic) and printed on the method page (methode_robustesse).

Everything is re-computed from the stored blocks (r35_metier, r35_formation) and the formations' outlets ω (`trace` of
robustesse_formation.build); the re-computation must give back the stored scores (`reproduction`, red team DG2) before any
perturbation is read.

Diagnostics 1.8 (specification's alert thresholds, `ALERTES`):
  D1 redundancy of the projections: Spearman of Cedefop and Métiers 2030 positions to fill, per FAP-87 family (Cedefop read
     through the family's ROME -> ISCO-08 links, official tables), and per job.                                 alert > 0.8
  D2 real dimension of the demand: share of the first principal component of the three demand terms (correlation matrix).
                                                                                                                alert > 70 %
  D3 effective weights: first-order index corr(x, R)² and the variance share w cov(x, R) / var(R) of each term, vs its nominal
     weight (the job score; the formation's DISPLAYED basis, jobs + diversity; insertion and skills never reach the level).
                                                                                                         alert > 10 points
  D4 redundancy of the optionality: Spearman of the diversity of the outlets and the transferable skills.      alert > 0.7
  D5 missing data: score of each formation with a published insertion, with and without that term (same jobs), vs the width
     of a class of the five levels.                                                                  alert > narrowest class
Stability T3 (central scenario S2, the level a page leads with): the level and rank of each job and own formation under
  weights drawn from Dirichlet laws centred on the nominal weights (concentration such that the largest weight's coefficient of
  variation is CV, c ≈ 10.6 for 58/42), one source removed at a time, the exposure index substituted (OECD, LIFT, by rank),
  another normalisation (min-max, z-score, ranks), and a draw among the multiple ISCO codes of each job. Criterion of the
  specification: >= 90 % in the same class and <= 1 % two classes away. Stability is not validity (a constant ranking passes).
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import duckdb

from . import robustesse as RJ
from . import robustesse_formation as RF

VERSION = "rm1"                       # the diagnostics' own version (the model they measure keeps its MODEL_VERSION)
N_DRAWS = 5000                        # specification 4.4: 5,000 draws per perturbation
SEED = 2027
CV = 0.25                             # coefficient of variation of the largest weight (specification 4.4)
SAME_MIN, TWO_MAX = 0.90, 0.01        # T3 criterion: same class >= 90 %, two classes or more <= 1 %
ALERTES = {"d1": 0.8, "d2": 0.70, "d3": 0.10, "d4": 0.7}
REPRO_TOL = 0.15                      # stored scores are rounded to 0.1: a re-computation within 0.15 gives them back
CHUNK = 250


def concentration(weights: tuple[float, ...], cv: float = CV) -> float:
    """Dirichlet concentration c of the law centred on `weights` (alpha = c w) such that the largest weight's coefficient of
    variation is `cv`: Var = w (1 - w) / (c + 1), hence c = (1 - w) / (w cv²) - 1."""
    w = max(weights) / sum(weights)
    return (1 - w) / (w * cv * cv) - 1


# ------------------------------------------------------------------------------------------------------------- statistics
def ranks(x: list[float]) -> list[float]:
    """Average ranks (ties share their mean rank), 1-based."""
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


def pearson(a: list[float], b: list[float]) -> float | None:
    n = len(a)
    if n < 3:
        return None
    ma, mb = sum(a) / n, sum(b) / n
    sa = math.sqrt(sum((x - ma) ** 2 for x in a))
    sb = math.sqrt(sum((y - mb) ** 2 for y in b))
    if not sa or not sb:
        return None
    return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / (sa * sb)


def spearman(a: list[float], b: list[float]) -> float | None:
    return pearson(ranks(a), ranks(b))


def r4(x):
    return None if x is None else round(float(x), 4)


# ---------------------------------------------------------------------------------------------------------- job terms
def job_terms(b: dict) -> dict | None:
    """The terms of one SCORED job, as robustesse.job combined them (central scenario), from its stored block."""
    if not b.get("score") or not b.get("scenarios"):
        return None
    c = b["composantes"]
    if c.get("exposition") is None or c.get("augmentation") is None:
        return None
    # owner, 2026-12-09 (model 2027.4): an arbitrated job's demand left one source out (robustesse.arbitrages): so does its copy
    drop = (b.get("arbitrage") or {}).get("source")
    return {"exp": c["exposition"], "aug": c["augmentation"],
            "ced": None if drop == "m2030" else RJ.norm(c.get("cedefop_taux"), "ced"),
            "m2030": None if drop == "cedefop" else RJ.norm(c.get("m2030_taux"), "m2030"),
            # both sources kept (pre-registration v62, the reading « sans arbitrage »)
            "ced_brut": RJ.norm(c.get("cedefop_taux"), "ced"), "m2030_brut": RJ.norm(c.get("m2030_taux"), "m2030"),
            "bmo": c.get("tension"), "s2": b["scenarios"]["S2"],
            # the per-ISCO Cedefop values too: the correspondence draws read them (Codex, PR #192)
            "lignes": [(x.get("poids") or 0, x.get("exposition"), x.get("augmentation"),
                        None if drop == "m2030" else x.get("cedefop_postes"))
                       for x in b.get("isco") or []],
            "ocde_exp": (b.get("ocde") or {}).get("exposition"), "lift_centile": (b.get("lift") or {}).get("centile")}


def job_score(ia: float, ced, m2030, bmo, w=(RJ.W_IA, RJ.W_DEM), wd=(RJ.W_CED, RJ.W_M2030, RJ.W_BMO)) -> float | None:
    """robustesse.job's central score: demand = weighted mean of the PRESENT terms, then (w_IA IA + w_Dem Dem) / (w_IA + w_Dem)."""
    parts = [(v, x) for v, x in zip((ced, m2030, bmo), wd) if v is not None]
    if not parts:
        return None
    dem = sum(v * x for v, x in parts) / sum(x for _, x in parts)
    return (w[0] * ia + w[1] * dem) / (w[0] + w[1])


# --------------------------------------------------------------------------------------------------------- diagnostics
def d1_fap(con, ced_isco2: dict) -> dict:
    """Cedefop and Métiers 2030 positions to fill per FAP-87 family. Cedefop per family = the mean of its ISCO 2-digit groups'
    rates over the distinct (ROME, ISCO-08) links of the family's ROME codes (Dares and Insee tables, sprint 13)."""
    have = {t for (t,) in con.execute("SELECT table_name FROM information_schema.tables WHERE table_schema = 'core'").fetchall()}
    if not {"m2030_famille", "nomen_rome_fap2009", "nomen_rome_isco"} <= have or not ced_isco2:
        return {}
    fam = con.execute("SELECT fap87, membres, postes / emploi_2019 FROM core.m2030_famille WHERE emploi_2019 > 0 ORDER BY 1").fetchall()
    links = con.execute("""SELECT DISTINCT substr(f.fap2009, 1, 3), i.rome, i.isco FROM core.nomen_rome_fap2009 f
                           JOIN core.nomen_rome_isco i USING (rome) WHERE i.precision >= 2""").fetchall()
    by: dict = {}
    for f87, rome, isco in links:
        v = ced_isco2.get(isco[:2])
        if v is not None:
            by.setdefault(f87, []).append(v)
    xs, ys = [], []
    for f87, membres, m in fam:
        vals = [v for code in (membres or f87).split(",") for v in by.get(code.strip(), [])]
        if vals and m is not None:
            xs.append(sum(vals) / len(vals))
            ys.append(m)
    return {"n": len(xs), "spearman": r4(spearman(xs, ys))}


def pca_first(rows: list[tuple[float, ...]]) -> float | None:
    """Share of the variance of the first principal component of the standardised columns (eigenvalues of the correlation
    matrix by Jacobi rotations: no library)."""
    k = len(rows[0]) if rows else 0
    if len(rows) < 10 or k < 2:
        return None
    cols = list(zip(*rows))
    m = [[1.0 if i == j else (pearson(list(cols[i]), list(cols[j])) or 0.0) for j in range(k)] for i in range(k)]
    for _ in range(100):
        p, q, big = 0, 1, 0.0
        for i in range(k):
            for j in range(i + 1, k):
                if abs(m[i][j]) > big:
                    p, q, big = i, j, abs(m[i][j])
        if big < 1e-12:
            break
        th = 0.5 * math.atan2(2 * m[p][q], m[q][q] - m[p][p])
        c, s = math.cos(th), math.sin(th)
        for r in range(k):
            mrp, mrq = m[r][p], m[r][q]
            m[r][p], m[r][q] = c * mrp - s * mrq, s * mrp + c * mrq
        for r in range(k):
            mpr, mqr = m[p][r], m[q][r]
            m[p][r], m[q][r] = c * mpr - s * mqr, s * mpr + c * mqr
    eig = [m[i][i] for i in range(k)]
    return max(eig) / sum(eig)


def effective(cols: dict, nominal: dict, score: list[float]) -> dict:
    """Per term: nominal weight (renormalised), first-order index corr(x, R)², variance share w cov(x, R) / var(R)."""
    n = len(score)
    mr = sum(score) / n
    vr = sum((r - mr) ** 2 for r in score) / n
    tot = sum(nominal.values())
    out = {}
    for k, xs in cols.items():
        mx = sum(xs) / n
        cov = sum((x - mx) * (r - mr) for x, r in zip(xs, score)) / n
        rho = pearson(xs, score)
        out[k] = {"nominal": r4(nominal[k] / tot), "indice_premier_ordre": r4(rho * rho if rho is not None else None),
                  "part_variance": r4(nominal[k] / tot * cov / vr) if vr else None,
                  "ecart_type": r4(math.sqrt(sum((x - mx) ** 2 for x in xs) / n))}
    return out


def class_widths(scores: list[float]) -> dict:
    """The five levels' cut points on the sorted scores (ECHELLE_PARTS: 10/30/70/90 %) and the widths of the three inner classes."""
    s = sorted(scores)
    p1, p2 = RF.ECHELLE_PARTS

    def q(p):
        i = p * (len(s) - 1)
        lo = int(math.floor(i))
        return s[lo] + (s[min(lo + 1, len(s) - 1)] - s[lo]) * (i - lo)
    cuts = [q(p1), q(p2), q(1 - p2), q(1 - p1)]
    widths = [cuts[1] - cuts[0], cuts[2] - cuts[1], cuts[3] - cuts[2]]
    return {"coupures": [r4(c) for c in cuts], "largeurs": [r4(w) for w in widths], "plus_etroite": r4(min(widths))}


def diagnostics(con, jobs: dict, forms: dict, ced_isco2: dict) -> dict:
    terms = {m: t for m, b in jobs.items() if (t := job_terms(b))}
    full = [t for t in terms.values() if None not in (t["ced"], t["m2030"], t["bmo"])]
    jx = [t for t in terms.values() if t["ced"] is not None and t["m2030"] is not None]
    d1 = {"par_famille": d1_fap(con, ced_isco2),
          "par_metier": {"n": len(jx), "spearman": r4(spearman([t["ced"] for t in jx], [t["m2030"] for t in jx]))}}
    d1["alerte"] = any((v.get("spearman") or 0) > ALERTES["d1"] for v in (d1["par_famille"], d1["par_metier"]))
    share = pca_first([(t["ced"], t["m2030"], t["bmo"]) for t in full])
    d2 = {"n": len(full), "premiere_composante": r4(share), "alerte": share is not None and share > ALERTES["d2"]}
    # D3 jobs: the four terms of the central score, nominal weights as combined (w_IA, w_Dem x each demand weight)
    sc = [t["s2"] for t in full]
    cols = {"ia": [RJ.ia_score(t["exp"], t["aug"]) for t in full], "cedefop": [t["ced"] for t in full],
            "m2030": [t["m2030"] for t in full], "bmo": [t["bmo"] for t in full]}
    nom = {"ia": RJ.W_IA, "cedefop": RJ.W_DEM * RJ.W_CED, "m2030": RJ.W_DEM * RJ.W_M2030, "bmo": RJ.W_DEM * RJ.W_BMO}
    d3_jobs = effective(cols, nom, sc) if len(full) >= 10 else {}
    # D3 formations: the displayed basis (national: jobs + diversity, central scenario)
    own = [b for b in forms.values() if b.get("nationaux") and RF.own_block(b) and b["composantes"].get("diversite") is not None
           and b["composantes"].get("metiers") is not None]
    fcols = {"metiers": [b["composantes"]["metiers"] for b in own], "diversite": [b["composantes"]["diversite"] for b in own]}
    d3_forms = effective(fcols, {"metiers": RF.W_JOBS, "diversite": RF.W_DIV}, [b["nationaux"]["S2"] for b in own]) if len(own) >= 10 else {}
    gaps = [abs(v["part_variance"] - v["nominal"]) for d in (d3_jobs, d3_forms) for v in d.values()
            if v["part_variance"] is not None]
    d3 = {"metiers": d3_jobs, "formations_niveau": d3_forms,
          "formations_poids_hors_niveau": {"insertion": r4(RF.W_INS), "competences": r4(RF.W_COMP)},
          "alerte": bool(gaps) and max(gaps) > ALERTES["d3"]}
    # D4
    both = [b for b in forms.values() if RF.own_block(b) and b.get("score") and b["composantes"].get("diversite") is not None
            and b["composantes"].get("competences") is not None]
    rho4 = spearman([b["composantes"]["diversite"] for b in both], [b["composantes"]["competences"] for b in both])
    d4 = {"n": len(both), "spearman": r4(rho4), "pearson": r4(pearson([b["composantes"]["diversite"] for b in both],
                                                                       [b["composantes"]["competences"] for b in both])),
          "alerte": rho4 is not None and rho4 > ALERTES["d4"]}
    # D5: the same formation (same jobs) with and without its published insertion, central scenario's filière score
    diffs = []
    for b in forms.values():
        c = b["composantes"]
        if not (b.get("scenarios") and RF.own_block(b)) or c.get("insertion") is None or c.get("metiers") is None:
            continue
        parts = [(c["metiers"], RF.W_JOBS), (c.get("diversite"), RF.W_DIV), (c.get("competences"), RF.W_COMP)]
        parts = [(v, w) for v, w in parts if v is not None]
        sans = sum(v * w for v, w in parts) / sum(w for _, w in parts)
        avec = sum(v * w for v, w in parts + [(c["insertion"], RF.W_INS)]) / sum(w for _, w in parts + [(c["insertion"], RF.W_INS)])
        diffs.append(avec - sans)
    filiere = [b["scenarios"]["S2"] for b in forms.values() if b.get("scenarios") and RF.own_block(b)]
    cw = class_widths(filiere) if len(filiere) >= 20 else None
    mean_abs = sum(abs(x) for x in diffs) / len(diffs) if diffs else None
    d5 = {"n": len(diffs), "ecart_moyen": r4(sum(diffs) / len(diffs)) if diffs else None, "ecart_absolu_moyen": r4(mean_abs),
          "ecart_absolu_max": r4(max(abs(x) for x in diffs)) if diffs else None, "classes": cw,
          "alerte": mean_abs is not None and cw is not None and mean_abs > cw["plus_etroite"]}
    return {"d1": d1, "d2": d2, "d3": d3, "d4": d4, "d5": d5}


# ------------------------------------------------------------------------------------------------------------- stability
def levels(np, v, ref_sorted):
    """robustesse_formation.niveau5 on arrays: index 0 (très robuste) .. 4 (très exposée); ties never above or below."""
    n = len(ref_sorted)
    below = np.searchsorted(ref_sorted, v, "left") / n
    above = (n - np.searchsorted(ref_sorted, v, "right")) / n
    p1, p2 = RF.ECHELLE_PARTS
    out = np.full(v.shape, 2, dtype=np.int8)
    out[above >= 1 - p2] = 3
    out[above >= 1 - p1] = 4
    out[below >= 1 - p2] = 1
    out[below >= 1 - p1] = 0
    return out


class Model:
    """The reference, vectorised: scored jobs (central scenario) and own formations' national scores (jobs + diversity)."""

    def __init__(self, np, jobs: dict, forms: dict, omega: dict):
        self.np = np
        self.indices: dict = {}
        t = {m: x for m, b in jobs.items() if (x := job_terms(b))}
        self.ids = sorted(t)
        self.t = [t[m] for m in self.ids]
        idx = {m: i for i, m in enumerate(self.ids)}
        nan = float("nan")
        self.exp = np.array([x["exp"] for x in self.t])
        self.aug = np.array([x["aug"] for x in self.t])
        self.dem = {k: np.array([nan if x[k] is None else x[k] for x in self.t]) for k in ("ced", "m2030", "bmo", "ced_brut", "m2030_brut")}
        self.s2 = np.array([x["s2"] for x in self.t])
        fs = [(c, b) for c, b in sorted(forms.items()) if b.get("nationaux") and RF.own_block(b) and c in omega
              and b["composantes"].get("diversite") is not None]
        rows, keys, self.f_row = [], {}, []
        for c, b in fs:
            om = {m: w for m, w in omega[c].items() if m in idx}
            tot = sum(om.values())
            if not tot:
                continue
            key = tuple(sorted((idx[m], round(w / tot, 12)) for m, w in om.items()))
            if key not in keys:
                keys[key] = len(rows)
                rows.append(key)
            self.f_row.append((c, keys[key], b["composantes"]["diversite"], b["nationaux"]["S2"]))
        self.W = np.zeros((len(rows), len(self.ids)))
        for r, key in enumerate(rows):
            for j, w in key:
                self.W[r, j] = w
        self.f_ids = [c for c, *_ in self.f_row]
        self.f_map = np.array([r for _, r, _, _ in self.f_row], dtype=np.int64)
        self.div = np.array([d for *_, d, _ in self.f_row])
        self.f_stored = np.array([s for *_, s in self.f_row])

    def ia(self, exp=None, aug=None):
        exp = self.exp if exp is None else exp
        aug = self.aug if aug is None else aug
        return 100.0 * (1.0 - exp * (1.0 - aug))

    def jobs(self, ia, dem=None, w=(RJ.W_IA, RJ.W_DEM), wd=(RJ.W_CED, RJ.W_M2030, RJ.W_BMO)):
        """Job scores for one set of weights (w, wd: scalars) or B sets (arrays of length B): shape (J,) or (J, B)."""
        np = self.np
        dem = self.dem if dem is None else dem
        wd = [np.asarray(x, dtype=float) for x in wd]
        wi, wde = (np.asarray(x, dtype=float) for x in w)
        num = sum(np.nan_to_num(dem[k])[:, None] * x[None] if x.ndim else np.nan_to_num(dem[k]) * x
                  for k, x in zip(("ced", "m2030", "bmo"), wd))
        den = sum((~np.isnan(dem[k]))[:, None] * x[None] if x.ndim else (~np.isnan(dem[k])) * x
                  for k, x in zip(("ced", "m2030", "bmo"), wd))
        d = num / den
        if wi.ndim:
            return (wi[None] * ia[:, None] + wde[None] * d) / (wi + wde)[None]
        return (wi * ia + wde * d) / (wi + wde)

    def forms(self, r, wf=(RF.W_JOBS, RF.W_DIV), div=None):
        np = self.np
        div = self.div if div is None else div
        wj, wv = (np.asarray(x, dtype=float) for x in wf)
        a = (self.W @ r)[self.f_map]
        if a.ndim == 2:
            return (wj[None] * a + wv[None] * div[:, None]) / (wj + wv)[None]
        return (wj * a + wv * div) / (wj + wv)



def avg_ranks(np, x):
    """0-based AVERAGE ranks of the non-missing values (ties share their mean rank, Codex PR #175); NaN stays NaN. A stable
    argsort alone would rank equal values by array order: 936 formations of diversity 48.0 would get different contributions."""
    x = np.asarray(x, dtype=float)
    out = np.full(x.shape, np.nan)
    m = ~np.isnan(x)
    v = x[m]
    if not len(v):
        return out
    order = np.argsort(v, kind="stable")
    _, first, counts = np.unique(v[order], return_index=True, return_counts=True)
    r = np.empty(len(v))
    r[order] = np.repeat(first + (counts - 1) / 2, counts)
    out[m] = r
    return out


def rank_scale(np, x):
    """The stability test's "rangs" normalisation: the average rank of each non-missing value on 0-100 (ties stay equal)."""
    return 100 * avg_ranks(np, x) / max(1, int((~np.isnan(np.asarray(x, dtype=float))).sum()) - 1)

class Tally:
    """Shares of units in the same class, one class away, two or more, and the rank correlation with the reference, summed
    over perturbations given chunk by chunk (5,000 draws of 13,000 formations never sit in memory at once)."""

    def __init__(self, np, ref_score):
        self.np = np
        self.ref_lv = levels(np, ref_score, np.sort(ref_score))
        self.rr = avg_ranks(np, ref_score)
        self.out = {"meme": [], "un": [], "deux": [], "rang": []}

    def add(self, new):
        np = self.np
        new = new if new.ndim == 2 else new[:, None]
        for b in range(new.shape[1]):
            col = new[:, b]
            d = np.abs(levels(np, col, np.sort(col)).astype(int) - self.ref_lv.astype(int))
            self.out["meme"].append(float((d == 0).mean()))
            self.out["un"].append(float((d == 1).mean()))
            self.out["deux"].append(float((d >= 2).mean()))
            nr = avg_ranks(np, col)
            self.out["rang"].append(float(np.corrcoef(self.rr, nr)[0, 1]))

    def result(self) -> dict:
        o = self.out
        m = lambda xs: sum(xs) / len(xs)  # noqa: E731
        res = {"tirages": len(o["meme"]), "meme_classe": r4(m(o["meme"])), "une_classe": r4(m(o["un"])),
               "deux_classes": r4(m(o["deux"])), "rang_spearman": r4(m(o["rang"]))}
        if len(o["meme"]) > 1:
            s = sorted(o["meme"])
            res["meme_classe_p5"] = r4(s[int(0.05 * (len(s) - 1))])
            res["deux_classes_max"] = r4(max(o["deux"]))
        res["reussi"] = res["meme_classe"] >= SAME_MIN and res["deux_classes"] <= TWO_MAX
        return res


def substitute(np, ref: "np.ndarray", ranks_of: list) -> "np.ndarray":
    """The OIT exposure replaced by another index BY RANK: the job takes the OIT exposure found at its rank in the other
    index (quantile mapping over the scored jobs); a job the other index does not rank keeps its OIT exposure."""
    srt = np.sort(ref)
    out = ref.copy()
    for i, rk in enumerate(ranks_of):
        if rk is not None:
            out[i] = float(np.quantile(srt, min(1.0, max(0.0, rk))))
    return out


INDEX_KEYS = (("ocde_exp", "exposition_ocde"), ("lift_centile", "exposition_lift"))


def index_ranks(np, values: list) -> list:
    """Tie-aware ranks (0-1) of a job-level index over the TESTED jobs (Codex, PR #175): the stored `rang_ocde` is a mean of
    per-ISCO ranks and `rang_lift` a rank among another population, so neither keeps the order of the index itself. None stays
    None (the job keeps its OIT exposure)."""
    x = np.array([float("nan") if v is None else float(v) for v in values])
    r = avg_ranks(np, x)
    n = int((~np.isnan(x)).sum())
    return [None if np.isnan(v) else (float(v) / (n - 1) if n > 1 else 0.5) for v in r]


def substituted(np, mod: "Model", key: str) -> "np.ndarray":
    """The OIT exposure replaced by the job-level index `key` (its value per job, ranked over the tested jobs)."""
    return substitute(np, mod.exp, index_ranks(np, [x[key] for x in mod.t]))


def tirage_poids(np, rng, w, n: int):
    """n weight vectors of the Dirichlet law centred on `w` (coefficient of variation CV on the largest): shape (len(w), n)."""
    return rng.dirichlet([concentration(w) * x / sum(w) for x in w], size=n).T


def lectures(np, mod: "Model", w=(RJ.W_IA, RJ.W_DEM), wd=(RJ.W_CED, RJ.W_M2030, RJ.W_BMO), exp=None) -> dict:
    """The named readings of the job scores, rounded to 0.1: one source removed at a time (the demand renormalised over the others;
    AEI: the mean augmentation share for every job), both demand sources kept where the Dares arbitrated, the exposure replaced by
    the OECD's or the LIFT's index by rank. A job whose only demand source is removed keeps its stored score. Read by the
    stability test and by the formations' messages (robustesse_message, pre-registration v62)."""
    ia = mod.ia(exp=exp)
    nan = np.full(len(mod.ids), float("nan"))

    def J(i, dem=None):
        with np.errstate(invalid="ignore", divide="ignore"):
            r = np.round(mod.jobs(i, dem, w=w, wd=wd), 1)
        return np.where(np.isnan(r), mod.s2, r)
    out = {name: J(ia, {**mod.dem, k: nan}) for k, name in (("ced", "sans_cedefop"), ("m2030", "sans_metiers_2030"), ("bmo", "sans_bmo"))}
    out["sans_aei"] = J(mod.ia(exp=exp, aug=np.full(len(mod.ids), float(mod.aug.mean()))))
    out["sans_arbitrage"] = J(ia, {**mod.dem, "ced": mod.dem["ced_brut"], "m2030": mod.dem["m2030_brut"]})
    for key, name in INDEX_KEYS:
        if key not in mod.indices:                       # the same for every set of weights: ranked once per model
            mod.indices[key] = substituted(np, mod, key)
        out[name] = J(mod.ia(exp=mod.indices[key]))
    return out


def tirage_isco(np, mod: "Model", rng, n: int):
    """n draws among each job's ISCO-08 codes (weights = their counts of titles): exposure, augmentation, Cedefop of that code.
    Job scores rounded to 0.1, shape (J, n)."""
    w_dem = (RJ.W_CED, RJ.W_M2030, RJ.W_BMO)
    exp = np.repeat(mod.exp[:, None], n, axis=1)
    aug = np.repeat(mod.aug[:, None], n, axis=1)
    ced = np.repeat(mod.dem["ced"][:, None], n, axis=1)
    for i, x in enumerate(mod.t):
        ln = [z for z in x["lignes"] if z[1] is not None]
        if len(ln) < 2:
            continue
        p = np.array([max(z[0], 0) for z in ln], dtype=float)
        if not p.sum():
            continue
        pick = rng.choice(len(ln), size=n, p=p / p.sum())
        exp[i] = [ln[k][1] for k in pick]
        aug[i] = [ln[k][2] if ln[k][2] is not None else mod.aug[i] for k in pick]
        ced[i] = [RJ.norm(ln[k][3], "ced") if ln[k][3] is not None else mod.dem["ced"][i] for k in pick]
    ia = 100.0 * (1.0 - exp * (1.0 - aug))
    dem = {"ced": ced, "m2030": np.repeat(mod.dem["m2030"][:, None], n, axis=1), "bmo": np.repeat(mod.dem["bmo"][:, None], n, axis=1)}
    num = sum(np.nan_to_num(dem[k]) * x for k, x in zip(("ced", "m2030", "bmo"), w_dem))
    den = sum((~np.isnan(dem[k])) * x for k, x in zip(("ced", "m2030", "bmo"), w_dem))
    return np.round((RJ.W_IA * ia + RJ.W_DEM * num / den) / (RJ.W_IA + RJ.W_DEM), 1)


def stability(np, mod: Model, draws: int = N_DRAWS, seed: int = SEED) -> dict:
    rng = np.random.default_rng(seed)
    ia0 = mod.ia()
    # the levels a student reads come from scores rounded to 0.1 (robustesse.job rounds each scenario, the formation's national
    # score is built from those rounded scores and rounded again: Codex, PR #175): the reference is the STORED scores and every
    # perturbed score goes through the same two roundings before its level (a z-score scale is not rounded: 0.1 would be coarse)
    r0, f0 = mod.s2, mod.f_stored

    def J(*a, rnd=True, **k):
        x = mod.jobs(*a, **k)
        return np.round(x, 1) if rnd else x

    def Fm(r, rnd=True, **k):
        x = mod.forms(r, **k)
        return np.round(x, 1) if rnd else x
    res: dict = {}

    def run(name, chunks):
        tj, tf = Tally(np, r0), Tally(np, f0)
        for rj, ff in chunks:
            tj.add(rj)
            tf.add(ff)
        res[name] = {"metiers": tj.result(), "formations": tf.result()}

    w_job = (RJ.W_IA, RJ.W_DEM)
    w_dem = (RJ.W_CED, RJ.W_M2030, RJ.W_BMO)
    w_frm = (RF.W_JOBS, RF.W_DIV)
    conc = {"metier": concentration(w_job), "demande": concentration(w_dem), "formation": concentration(w_frm)}

    def weight_chunks(which):
        for start in range(0, draws, CHUNK):
            n = min(CHUNK, draws - start)
            wj = tirage_poids(np, rng, w_job, n) if "metier" in which else [np.full(n, x) for x in w_job]
            wd = tirage_poids(np, rng, w_dem, n) if "demande" in which else [np.full(n, x) for x in w_dem]
            wf = tirage_poids(np, rng, w_frm, n) if "formation" in which else [np.full(n, x) for x in w_frm]
            rj = J(ia0, w=(wj[0], wj[1]), wd=(wd[0], wd[1], wd[2]))
            yield rj, Fm(rj, wf=(wf[0], wf[1]))

    for name, which in (("poids_metier", {"metier"}), ("poids_demande", {"demande"}), ("poids_formation", {"formation"}),
                        ("poids", {"metier", "demande", "formation"})):
        run(name, weight_chunks(which))
    # one source removed at a time, both demand sources kept, the exposure index substituted (`lectures`)
    for name, rj in lectures(np, mod).items():
        run(name, [(rj, Fm(rj))])
    # another normalisation of the four terms (the IA term included)
    raw = {"ia": ia0, **{k: mod.dem[k] for k in ("ced", "m2030", "bmo")}}
    for name, f in (("min_max", lambda x: 100 * (x - np.nanmin(x)) / (np.nanmax(x) - np.nanmin(x))),
                    ("centre_reduit", lambda x: (x - np.nanmean(x)) / np.nanstd(x)),
                    ("rangs", lambda x: rank_scale(np, x))):
        t = {k: f(v) for k, v in raw.items()}
        rnd = name != "centre_reduit"
        rj = J(t["ia"], {k: t[k] for k in ("ced", "m2030", "bmo")}, rnd=rnd)
        div = f(mod.div)
        run(name, [(rj, Fm(rj, div=div, rnd=rnd))])
    def crosswalk_chunks():
        for start in range(0, draws, CHUNK):
            rj = tirage_isco(np, mod, rng, min(CHUNK, draws - start))
            yield rj, Fm(rj)

    run("correspondances", crosswalk_chunks())
    fams = [k for k in res]
    return {"tirages": draws, "graine": seed, "cv": CV, "concentrations": {k: r4(v) for k, v in conc.items()},
            "criteres": {"meme_classe_min": SAME_MIN, "deux_classes_max": TWO_MAX},
            "n_metiers": len(mod.ids), "n_formations": len(mod.f_ids), "perturbations": res,
            "reussi": {u: all(res[k][u]["reussi"] for k in fams) for u in ("metiers", "formations")}}


def reproduction(np, mod: Model) -> dict:
    """The re-computed central scores vs the stored ones (rounded to 0.1)."""
    r0 = mod.jobs(mod.ia())
    f0 = mod.forms(r0)
    ej = float(np.abs(r0 - mod.s2).max()) if len(r0) else None
    ef = float(np.abs(f0 - mod.f_stored).max()) if len(f0) else None
    # the levels given back: the stored scores are the stability test's reference (what a student reads); the unperturbed
    # re-computation, rounded like production, keeps the stored level for this share of units (the diversity is stored rounded)
    def same(new, ref):
        if not len(ref):
            return None
        return float((levels(np, new, np.sort(new)) == levels(np, ref, np.sort(ref))).mean())
    rj = np.round(r0, 1)
    nj, nf = same(rj, mod.s2), same(np.round(mod.forms(rj), 1), mod.f_stored)
    return {"metiers_ecart_max": r4(ej), "formations_ecart_max": r4(ef), "metiers_niveaux": r4(nj), "formations_niveaux": r4(nf),
            "ok": (ej is None or ej <= REPRO_TOL) and (ef is None or ef <= REPRO_TOL)}


# ------------------------------------------------------------------------------------------------------------- build
def compute(con, jobs: dict, forms: dict, omega: dict, ced_isco2: dict, draws: int = N_DRAWS) -> dict | None:
    import numpy as np
    if not jobs or not forms:
        return None
    mod = Model(np, jobs, forms, omega)
    rep = reproduction(np, mod)
    out = {"version": VERSION, "modele": {"metiers": RJ.MODEL_VERSION, "formations": RF.MODEL_VERSION},
           "diagnostics": diagnostics(con, jobs, forms, ced_isco2), "reproduction": rep}
    # the perturbations are read only when the reference is given back
    ok = rep["ok"] and len(mod.ids) >= 20 and len(mod.f_ids) >= 20
    out["stabilite"] = stability(np, mod, draws) if ok else None
    # pre-registration v62: the three messages re-run with other central weights and indices (published), and the build's alarms
    from . import robustesse_message as RM
    out["messages"] = RM.mesures(np, mod, forms) if ok else None
    if out["messages"]:
        out["messages"]["alarmes"] = RM.alarmes(np, mod, forms, admis_par_bac(con))
        if RM.GEL.exists():                          # test A, read by every build (v63, 2)
            out["messages"]["test_a"] = RM.test_a(json.loads(RM.GEL.read_text(encoding="utf-8")), forms, codes_campagne(con))
        out["debouches"] = RM.debouches(np, mod)
    return out


def codes_campagne(con) -> set:
    """The formations of the latest campaign, for test A: still published, with a block or not."""
    try:
        return {c for (c,) in con.execute("""SELECT DISTINCT cod_aff_form FROM core.formation_year
            WHERE session = (SELECT max(session) FROM core.formation_year)""").fetchall()}
    except duckdb.CatalogException:                # a synthetic warehouse without the campaign
        return set()


def admis_par_bac(con) -> dict:
    """code -> admits (général, techno, pro) of the latest campaign, for the alarm « who receives the warning »."""
    try:
        return {c: tuple(v) for c, *v in con.execute("""SELECT cod_aff_form, any_value(acc_bg), any_value(acc_bt), any_value(acc_bp)
            FROM core.formation_year WHERE session = (SELECT max(session) FROM core.formation_year) GROUP BY 1""").fetchall()}
    except Exception:  # noqa: BLE001 - a synthetic warehouse without these columns
        return {}


def build(con, textes: Path | None, omega: dict, draws: int = N_DRAWS) -> dict:
    """r35_diagnostic (cle, data) beside the warehouse (or in core. without the texts file), after robustesse_formation.build."""
    def read(c, p):
        return ({m: json.loads(d) for m, d in c.execute(f"SELECT met_id, data FROM {p}r35_metier").fetchall()},
                {k: json.loads(d) for k, d in c.execute(f"SELECT cod_aff_form, data FROM {p}r35_formation").fetchall()},
                dict(c.execute(f"SELECT isco2, postes FROM {p}r35_cedefop").fetchall()))

    try:
        if textes is not None and Path(textes).exists():
            import duckdb
            from . import rapports as RP
            RP._texts_con.cache_clear()            # the blocks robustesse_formation.build has just written (as its _jobs reads them)
            tc = duckdb.connect(str(textes), read_only=True)
            try:
                jobs, forms, ced = read(tc, "")
            finally:
                tc.close()
        else:
            jobs, forms, ced = read(con, "core.")
    except Exception:  # noqa: BLE001
        return {"diagnostic": False}
    res = compute(con, jobs, forms, omega, ced, draws)
    if (res or {}).get("messages"):
        from . import robustesse_message as RM
        for a in RM.alertes(res["messages"]):        # a line that starts with ::warning is shown on the workflow run's page
            print(f"::warning title=Robustesse, messages des formations::{a}")
    # the outlets apart: the method page reads the diagnostics at every rebuild, never this heavier row
    deb = res.pop("debouches", None) if res else None
    rows = [("robustesse_rm1", json.dumps(res, ensure_ascii=False, sort_keys=True))] if res else []
    if deb:
        rows.append(("debouches_v62", json.dumps(deb, sort_keys=True)))

    def write(cc, pp):
        cc.execute(f"CREATE OR REPLACE TABLE {pp}r35_diagnostic (cle VARCHAR, data VARCHAR)")
        if rows:
            cc.executemany(f"INSERT INTO {pp}r35_diagnostic VALUES (?, ?)", rows)

    if textes is None or not Path(textes).exists():
        write(con, "core.")
    else:
        import duckdb
        from . import rapports as RP
        con.execute("DROP TABLE IF EXISTS core.r35_diagnostic")
        RP._texts_con.cache_clear()
        tc = duckdb.connect(str(textes))
        try:
            write(tc, "")
            tc.execute("CHECKPOINT")
        finally:
            tc.close()
    return {"diagnostic": bool(rows), "reproduction": (res or {}).get("reproduction")}


def stored(con=None) -> dict | None:
    """The diagnostics stored at build; None without a warehouse or before the first build that computed them."""
    import os
    try:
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
        r = c.execute(f"SELECT data FROM {p}r35_diagnostic WHERE cle = 'robustesse_rm1'").fetchone()
    except Exception:  # noqa: BLE001
        return None
    return json.loads(r[0]) if r else None
