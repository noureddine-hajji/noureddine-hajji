"""Robustesse 2035, the short-term insertion model (CDC module 3.6, public version) and test T4: pre-registration v15
(`docs/robustesse/preenregistrement-v15.md`, SHA-256 in `methode_robustesse.PREENREGISTREMENT`).

- `cells(con)` (v15 1): every published cell of InserSup (employment rate = salaried in France + self-employed, h = 6, 12, 18;
  single-promotion rows only, >= 20 leavers, unit = Paysage id x type x diploma code x label x sector) and InserJeunes BTS
  (lycées and CFA, h = 6, 12, unit = source x UAI x formation code, per two-year cumul).
- `forecast(train, targets, ...)` (v15 2-3): logit scale; ridge mean (type unpenalised; discipline, establishment, region
  penalised, lambda by leaving out the last training promotion); year shock per type (mean of past shocks, their variance);
  formation effect tau2 and formation x promotion effect sigma2 by moments; normal predictive law, 2,000 draws (seed 2027).
- Competitors (v15 4): C1 last published rate, C2 diploma-type mean, each + its own errors on the previous transition (Gaussian
  kernel, Silverman); C3 the published reference on ranks only.
- Scores (v15 5): CRPS (decides), log score, 50 / 80 % coverage, PIT; establishment block bootstrap (2,000, seed 2027 retro,
  2028 confirmatory); a year passes when the 5th percentile of the gain against C1 AND C2 is positive; MDE = 2.486 x SE on the
  transition before the first year, published first (`edm-t4.json`, `EMPREINTE_EDM`).
- Files are written ONCE by scripts (`scripts/t4_edm.py`, `scripts/t4_essai.py`, `scripts/t4_previsions.py`); the build
  estimates nothing and the method page reads the JSON only.

Nothing a student reads uses this module. Red team `scripts/redteam_t4.py`.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from pathlib import Path



class _NumpyOnFirstUse:
    """NumPy is a pipeline dependency, absent from the site's requirements: the method page imports this module for stored() and
    its constants, so NumPy is imported on the first calculation only, then bound in place of this stand-in (Codex, PR #203)."""

    def __getattr__(self, name):
        import numpy
        globals()["np"] = numpy
        return getattr(numpy, name)


np = _NumpyOnFirstUse()

VERSION = "t4-0"
DOC = "docs/robustesse/preenregistrement-v15.md"
EDM_JSON = "docs/robustesse/edm-t4.json"
RESULTAT_JSON = "docs/robustesse/t4-resultat.json"
PREVISIONS_JSON = "docs/robustesse/t4-previsions-2025.json"
# SHA-256 of EDM_JSON, set in its own commit; the retrospective test is refused until it is set (scripts/t4_essai.py)
EMPREINTE_EDM: str | None = "45643575508d41c8bb9de348479c3bf19236fa576e8451f81ddc0b2b5c9644aa"
# SHA-256 of PREVISIONS_JSON, set in its own commit; the confirmatory judgement reads only this file
EMPREINTE_PREVISIONS: str | None = "1e18a89f647630a44690dad9ef3fefba4f7494c8a0ee27e7c2bb716a58bf4dcd"
# SHA-256 of the cells the three files were computed from (`empreinte_cellules`, warehouse of 11 December 2026)
EMPREINTE_CELLULES: str | None = "d56a48bad76b55ff1b5826583de3e7473d7874e3539b84cd965cdb41368ee3a7"

HORIZONS = {"insersup": (6, 12, 18), "inserjeunes": (6, 12)}
SEUIL_SORTANTS = 20                       # v15 1: the ministry's diffusion threshold
P_MIN, P_MAX = 0.5, 99.5                  # v15 2
Q_MIN, Q_MAX = 0.02, 0.98
LAMBDAS = (1.0, 3.0, 10.0, 30.0, 100.0)   # v15 3
VAR_MIN = 0.001
N_TIRAGES = 2000
GRAINE, GRAINE_CONF = 2027, 2028
N_BOOT = 2000
MIN_ERREURS = 30                          # v15 4: else the source x horizon errors
MIN_RANGS = 30                            # v15 4: C3 below this = not computed
EDM_FACTEUR = 2.486                       # v15 5: 1.645 + 0.841 (5 % one-sided, 80 % power)
EDM_MAX = 0.15                            # versions 0 and 3
QUANTILES = tuple(range(1, 100))          # v15 6: what the confirmatory file stores per cell
RETRO = ({"annee": 1, "insersup": 2023, "inserjeunes": 2023}, {"annee": 2, "insersup": 2024, "inserjeunes": 2024})
CONF = {"insersup": 2025, "inserjeunes": 2025}
# an InserJeunes cumul « cumul A-B » is indexed by B: the target 2023 = « cumul 2022-2023 »


# ------------------------------------------------------------------------------------------------------------ reading
def num(v) -> float | None:
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return None if v != v else float(v)
    try:
        return float(str(v).strip().replace(",", "."))
    except ValueError:
        return None


def cumul_year(annee: str | None) -> int | None:
    """« cumul 2022-2023 » -> 2023 (the cumul's last year); anything else -> None."""
    m = re.fullmatch(r"\s*cumul\s+(\d{4})\s*-\s*(\d{4})\s*", annee or "")
    return int(m.group(2)) if m and int(m.group(2)) == int(m.group(1)) + 1 else None


def nsf(code: str | None) -> str | None:
    """The NSF group of an InserJeunes formation code: digits 4 to 6 (v15 3)."""
    c = (code or "").strip()
    return c[3:6] if len(c) >= 6 and c[3:6].isdigit() else None


def cells(con) -> list[dict]:
    """Every published cell (v15 1), from the staging tables beside the warehouse."""
    from suptracker import staging
    out: list[dict] = []
    ins = staging.relation(con, "insersup")
    if ins:
        cols = [f"nb_sortants_{h}, tx_sortants_en_emploi_sal_fr_{h}, tx_sortants_en_emploi_non_sal_{h}" for h in HORIZONS["insersup"]]
        q = (f"SELECT coalesce(id_paysage_actuel, id_paysage), type_diplome_long, diplome, libelle_diplome, sectdis, reg_nom, promo, "
             f"{', '.join(cols)} FROM {ins} WHERE coalesce(id_paysage_actuel, id_paysage) <> 'all'")
        for row in con.execute(q).fetchall():
            etab, typ, dip, lib, sect, reg, promo = row[:7]
            if not re.fullmatch(r"\d{4}", str(promo or "")) or not etab:
                continue
            for i, h in enumerate(HORIZONS["insersup"]):
                n, a, b = (num(x) for x in row[7 + 3 * i: 10 + 3 * i])
                if n is None or a is None or b is None or n < SEUIL_SORTANTS:
                    continue
                out.append({"source": "insersup", "unite": f"S|{etab}|{typ}|{dip}|{lib}|{sect}", "etab": f"P:{etab}",
                            "type": typ, "disc": f"S:{sect}", "region": reg or "", "t": int(promo), "h": h,
                            "p": a + b, "n": n})
    for table, src_tag, code_col in (("inserjeunes_lycee", "lycee", "code_formation_mefstat11"),
                                     ("inserjeunes_cfa", "cfa", "code_formation_apprentissage")):
        rel = staging.relation(con, table)
        if not rel:
            continue
        q = (f"SELECT annee, uai, region, {code_col}, type_diplome, taux_emploi_6_mois, taux_emploi_12_mois FROM {rel} "
             f"WHERE type_diplome = 'BTS'")
        for annee, uai, reg, code, typ, t6, t12 in con.execute(q).fetchall():
            y = cumul_year(annee)
            if y is None or not uai or not code:
                continue
            for h, v in ((6, num(t6)), (12, num(t12))):
                if v is None:
                    continue
                out.append({"source": "inserjeunes", "unite": f"J|{src_tag}|{uai}|{code}", "etab": f"U:{uai}",
                            "type": f"BTS {src_tag}", "disc": f"N:{nsf(code)}", "region": reg or "", "t": y, "h": h,
                            "p": v, "n": None})
    return out


# ------------------------------------------------------------------------------------------------------------- scales
def logit(p: float) -> float:
    p = min(P_MAX, max(P_MIN, p))
    return math.log(p / (100.0 - p))


def expit100(z):
    return 100.0 / (1.0 + np.exp(-z))


def s2(c: dict) -> float:
    """Sampling noise on the logit scale (v15 2); InserJeunes publishes no headcount: 0."""
    if not c.get("n"):
        return 0.0
    q = min(Q_MAX, max(Q_MIN, c["p"] / 100.0))
    return 1.0 / (c["n"] * q * (1.0 - q))


# --------------------------------------------------------------------------------------------------------- the model
def _design(rows: list[dict], levels: dict | None = None):
    """One-hot columns: type (unpenalised), then discipline, establishment, region (penalised)."""
    if levels is None:
        levels = {k: sorted({r[k] for r in rows}) for k in ("type", "disc", "etab", "region")}
    idx, pen, j = {}, [], 0
    for k in ("type", "disc", "etab", "region"):
        for v in levels[k]:
            idx[(k, v)] = j
            pen.append(0.0 if k == "type" else 1.0)
            j += 1
    X = np.zeros((len(rows), j))
    for i, r in enumerate(rows):
        for k in ("type", "disc", "etab", "region"):
            col = idx.get((k, r[k]))
            if col is not None:
                X[i, col] = 1.0
    return X, np.array(pen), levels


def _ridge(X, y, pen, lam):
    A = X.T @ X + lam * np.diag(pen) + 1e-9 * np.eye(X.shape[1])
    return np.linalg.solve(A, X.T @ y)


def fit(train: list[dict]) -> dict:
    """v15 3 on the training cells of one source x horizon."""
    y = np.array([logit(r["p"]) for r in train])
    last = max(r["t"] for r in train)
    fit_rows = [i for i, r in enumerate(train) if r["t"] < last]
    val_rows = [i for i, r in enumerate(train) if r["t"] == last]
    lam = LAMBDAS[-1]
    if fit_rows and val_rows:
        best = None
        sub = [train[i] for i in fit_rows]
        Xs, pen_s, lev = _design(sub)
        Xv, _, _ = _design([train[i] for i in val_rows], lev)
        for l in LAMBDAS:
            beta = _ridge(Xs, y[fit_rows], pen_s, l)
            err = float(np.mean((Xv @ beta - y[val_rows]) ** 2))
            if best is None or err <= best[0]:      # a tie keeps the larger lambda (LAMBDAS ascending)
                best = (err, l)
        lam = best[1]
    X, pen, levels = _design(train)
    beta = _ridge(X, y, pen, lam)
    res = y - X @ beta
    # year shock per type
    shocks: dict = {}
    for r, e in zip(train, res):
        shocks.setdefault((r["type"], r["t"]), []).append(e)
    delta = {k: float(np.mean(v)) for k, v in shocks.items()}
    r2 = res - np.array([delta[(r["type"], r["t"])] for r in train])
    s2v = np.array([s2(r) for r in train])
    # moments
    by_unit: dict = {}
    for i, r in enumerate(train):
        by_unit.setdefault(r["unite"], []).append(i)
    within, wn = 0.0, 0
    for ix in by_unit.values():
        if len(ix) >= 2:
            v = r2[ix]
            within += float(np.sum((v - v.mean()) ** 2)); wn += len(ix) - 1
    sigma2 = max(VAR_MIN, (within / wn if wn else 0.0) - float(s2v.mean()))
    means = [float(r2[ix].mean()) for ix in by_unit.values()]
    corr = [float(np.mean(sigma2 + s2v[ix]) / len(ix)) for ix in by_unit.values()]
    tau2 = max(VAR_MIN, float(np.var(means)) - float(np.mean(corr)))
    # formation effect posterior
    post = {}
    for u, ix in by_unit.items():
        w = 1.0 / (sigma2 + s2v[ix])
        P = 1.0 / tau2 + float(w.sum())
        post[u] = (float((r2[ix] * w).sum()) / P, 1.0 / P)
    types_delta: dict = {}
    for (typ, t), d in delta.items():
        types_delta.setdefault(typ, []).append(d)
    all_d = list(delta.values())
    vdelta_all = float(np.var(all_d, ddof=1)) if len(all_d) >= 2 else 0.0
    dhat = {typ: (float(np.mean(v)), float(np.var(v, ddof=1)) if len(v) >= 2 else vdelta_all) for typ, v in types_delta.items()}
    last_n = {}
    for r in sorted(train, key=lambda r: r["t"]):
        if r.get("n"):
            last_n[r["unite"]] = r
    return {"beta": beta, "levels": levels, "lam": lam, "tau2": tau2, "sigma2": sigma2, "post": post, "dhat": dhat,
            "vdelta_all": vdelta_all, "last": last_n}


def law(model: dict, cell: dict) -> tuple[float, float] | None:
    """Mean and variance of the predictive law on the logit scale; None when the unit has no training promotion."""
    post = model["post"].get(cell["unite"])
    if post is None:
        return None
    X, _, _ = _design([cell], model["levels"])
    mu = float((X @ model["beta"])[0])
    dm, dv = model["dhat"].get(cell["type"], (0.0, model["vdelta_all"]))
    lastc = model["last"].get(cell["unite"])
    s2t = s2(lastc) if lastc else 0.0
    return mu + dm + post[0], post[1] + model["sigma2"] + s2t + dv


# ---------------------------------------------------------------------------------------------------------- competitors
def silverman(x: np.ndarray) -> float:
    if len(x) < 2:
        return 1.0
    sd = float(np.std(x, ddof=1))
    iqr = float(np.subtract(*np.percentile(x, [75, 25])))
    s = min(sd, iqr / 1.349) if iqr > 0 else sd
    return max(1e-3, 0.9 * s * len(x) ** (-0.2))


def c1_point(train: list[dict], unite: str) -> float | None:
    past = [r for r in train if r["unite"] == unite]
    return max(past, key=lambda r: r["t"])["p"] if past else None


def c2_point(train: list[dict], typ: str) -> float | None:
    v = [r["p"] for r in train if r["type"] == typ]
    return float(np.mean(v)) if v else None


def competitor_errors(cells_h: list[dict], target: int) -> dict:
    """v15 4: errors of C1 and C2 on the transition before `target`, per type (pooled over the source x horizon below 30)."""
    prev = target - 1
    train = [r for r in cells_h if r["t"] < prev]
    tgt = [r for r in cells_h if r["t"] == prev]
    last = {}
    for r in sorted(train, key=lambda r: r["t"]):
        last[r["unite"]] = r["p"]
    tmean = {}
    for r in train:
        tmean.setdefault(r["type"], []).append(r["p"])
    tmean = {k: float(np.mean(v)) for k, v in tmean.items()}
    err = {"C1": {}, "C2": {}}
    for r in tgt:
        if r["unite"] in last:
            err["C1"].setdefault(r["type"], []).append(r["p"] - last[r["unite"]])
            if r["type"] in tmean:
                err["C2"].setdefault(r["type"], []).append(r["p"] - tmean[r["type"]])
    out = {}
    for c, d in err.items():
        pooled = np.array([e for v in d.values() for e in v])
        out[c] = {k: np.array(v) if len(v) >= MIN_ERREURS else pooled for k, v in d.items()}
        out[c]["*"] = pooled
    return out


def kernel_draws(point: float, errs: np.ndarray, rng) -> np.ndarray:
    """point + a draw of the competitor's own errors + Gaussian kernel noise, clipped to [0, 100]."""
    if len(errs) == 0:
        return np.full(N_TIRAGES, point)
    bw = silverman(errs)
    e = rng.choice(errs, N_TIRAGES) + rng.normal(0.0, bw, N_TIRAGES)
    return np.clip(point + e, 0.0, 100.0)


# ------------------------------------------------------------------------------------------------------------ scores
def crps(draws: np.ndarray, y: float) -> float:
    x = np.sort(draws)
    n = len(x)
    a = float(np.mean(np.abs(x - y)))
    i = np.arange(1, n + 1)
    b = float(2.0 * np.sum((2 * i - n - 1) * x) / (n * n))
    return a - 0.5 * b


def log_score(draws: np.ndarray, y: float) -> float:
    bw = silverman(draws)
    d = float(np.mean(np.exp(-0.5 * ((y - draws) / bw) ** 2)) / (bw * math.sqrt(2 * math.pi)))
    return math.log(max(1e-6, d))


def pit(draws: np.ndarray, y: float) -> float:
    return float(np.mean(draws < y) + 0.5 * np.mean(draws == y))


# ------------------------------------------------------------------------------------------------------- one target
def predict(all_cells: list[dict], targets: dict, seed: int, with_competitors: bool = True) -> list[dict]:
    """Laws for every target cell of each source x horizon (v15 1-4). `targets` = {source: year}."""
    rng = np.random.default_rng(seed)
    out = []
    for source, year in targets.items():
        for h in HORIZONS[source]:
            ch = [c for c in all_cells if c["source"] == source and c["h"] == h]
            train = [c for c in ch if c["t"] < year]
            if not train:
                continue
            model = fit(train)
            errs = competitor_errors(ch, year) if with_competitors else None
            last = {}
            for r in sorted(train, key=lambda r: r["t"]):
                last[r["unite"]] = r
            tmean = {}
            for r in train:
                tmean.setdefault(r["type"], []).append(r["p"])
            tgt_units = {c["unite"]: c for c in ch if c["t"] == year} if with_competitors else {
                u: {**r, "t": year} for u, r in last.items()}
            for u, cell in sorted(tgt_units.items()):
                if u not in last:
                    continue
                m, v = law(model, cell)
                draws = expit100(rng.normal(m, math.sqrt(v), N_TIRAGES))
                row = {"source": source, "h": h, "unite": u, "etab": cell["etab"], "type": cell["type"],
                       "y": cell["p"] if with_competitors else None, "modele": draws}
                if with_competitors:
                    e1 = errs["C1"].get(cell["type"], errs["C1"]["*"])
                    e2 = errs["C2"].get(cell["type"], errs["C2"]["*"])
                    row["C1"] = kernel_draws(last[u]["p"], e1, rng)
                    row["C2"] = kernel_draws(float(np.mean(tmean[cell["type"]])), e2, rng)
                out.append(row)
    return out


def score_rows(rows: list[dict]) -> list[dict]:
    out = []
    for r in rows:
        s = {"source": r["source"], "h": r["h"], "etab": r["etab"], "y": r["y"]}
        for k in ("modele", "C1", "C2"):
            s[f"crps_{k}"] = crps(r[k], r["y"])
            s[f"log_{k}"] = log_score(r[k], r["y"])
        q = np.percentile(r["modele"], [10, 25, 75, 90])
        s["in50"] = float(q[1] <= r["y"] <= q[2])
        s["in80"] = float(q[0] <= r["y"] <= q[3])
        s["pit"] = pit(r["modele"], r["y"])
        out.append(s)
    return out


def gains(scored: list[dict], seed: int) -> dict:
    """Gains against C1 and C2 with the establishment block bootstrap (v15 5)."""
    rng = np.random.default_rng(seed)
    etabs = sorted({s["etab"] for s in scored})
    by = {e: [] for e in etabs}
    for s in scored:
        by[s["etab"]].append(s)
    sums = {e: np.array([[sum(x[f"crps_{k}"] for x in by[e]) for k in ("modele", "C1", "C2")], [len(by[e])] * 3]) for e in etabs}
    tot = sum(sums.values())
    point = {c: 1.0 - tot[0][0] / tot[0][j] for j, c in ((1, "C1"), (2, "C2"))}
    boots = {"C1": [], "C2": [], "in50": [], "in80": []}
    arr = np.array([sums[e][0] for e in etabs])
    cov = np.array([[sum(x["in50"] for x in by[e]), sum(x["in80"] for x in by[e]), len(by[e])] for e in etabs])
    for _ in range(N_BOOT):
        ix = rng.integers(0, len(etabs), len(etabs))
        a = arr[ix].sum(axis=0)
        boots["C1"].append(1.0 - a[0] / a[1])
        boots["C2"].append(1.0 - a[0] / a[2])
        c = cov[ix].sum(axis=0)
        boots["in50"].append(c[0] / c[2]); boots["in80"].append(c[1] / c[2])
    out = {"cellules": len(scored), "etablissements": len(etabs)}
    for c in ("C1", "C2"):
        b = np.array(boots[c])
        out[c] = {"gain": round(point[c], 4), "p5": round(float(np.percentile(b, 5)), 4),
                  "et": round(float(np.std(b, ddof=1)), 4)}
    n = len(scored)
    for k, nom in (("in50", 0.5), ("in80", 0.8)):
        b = np.array(boots[k])
        val = sum(s[k] for s in scored) / n
        lo, hi = float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5))
        out[k] = {"couverture": round(val, 4), "ic": [round(lo, 4), round(hi, 4)], "non_rejetee": lo <= nom <= hi}
    out["pit"] = [int(x) for x in np.histogram([s["pit"] for s in scored], bins=10, range=(0, 1))[0]]
    out["crps"] = {k: round(sum(s[f"crps_{k}"] for s in scored) / n, 4) for k in ("modele", "C1", "C2")}
    out["log"] = {k: round(sum(s[f"log_{k}"] for s in scored) / n, 4) for k in ("modele", "C1", "C2")}
    out["reussie"] = bool(out["C1"]["p5"] > 0 and out["C2"]["p5"] > 0)
    return out


def detail(scored: list[dict]) -> dict:
    """Per source and per source x horizon: published, never decides."""
    out = {}
    keys = sorted({(s["source"],) for s in scored} | {(s["source"], s["h"]) for s in scored}, key=str)
    for k in keys:
        sub = [s for s in scored if (s["source"],) == k or (s["source"], s["h"]) == k]
        n = len(sub)
        if not n:
            continue
        c = {m: sum(s[f"crps_{m}"] for s in sub) / n for m in ("modele", "C1", "C2")}
        out["|".join(map(str, k))] = {"cellules": n, "crps": {m: round(v, 4) for m, v in c.items()},
                                      "gain_C1": round(1 - c["modele"] / c["C1"], 4),
                                      "gain_C2": round(1 - c["modele"] / c["C2"], 4)}
    return out


# ---------------------------------------------------------------------------------------------------- C3, on ranks
def reference_links(con) -> dict:
    """v15 4: {InserSup unit prefix (Paysage id, type, diploma, label): median reference score of the Parcoursup formations
    the socle (version 11) links to that row}; the reference = the published model's national score (r35_formation)."""
    import statistics
    from suptracker import config, rapports
    from suptracker import robustesse_socle as S
    det = S.detail(con) or {}
    try:
        tc = duckdb_connect(rapports.textes_path(config.DB_PATH))
        rows = tc.execute("SELECT cod_aff_form, data FROM r35_formation").fetchall()
    except Exception:  # noqa: BLE001
        return {}
    score = {}
    for cod, data in rows:
        v = json.loads(data).get("score_national")
        if v is not None:
            score[str(cod)] = float(v)
    by: dict = {}
    for cod, c in (det.get("cellules") or {}).items():
        ln = c.get("ligne") if isinstance(c, dict) else None
        if not ln or c.get("source") != "insersup" or str(cod) not in score:
            continue
        by.setdefault(f"S|{ln.get('pid')}|{ln.get('type')}|{ln.get('diplome')}|{ln.get('libelle')}|", []).append(score[str(cod)])
    return {k: statistics.median(v) for k, v in by.items()}


def duckdb_connect(path):
    import duckdb
    return duckdb.connect(str(path), read_only=True)


def spearman(a, b) -> float | None:
    if len(a) < 2:
        return None
    ra = np.argsort(np.argsort(a)).astype(float)
    rb = np.argsort(np.argsort(b)).astype(float)

    def avg(x, r):
        out = r.copy()
        xs = np.asarray(x)
        for v in np.unique(xs):
            ix = np.where(xs == v)[0]
            out[ix] = r[ix].mean()
        return out
    ra, rb = avg(a, ra), avg(b, rb)
    if ra.std() == 0 or rb.std() == 0:
        return None
    return float(np.corrcoef(ra, rb)[0, 1])


def rangs(rows: list[dict], links: dict) -> dict:
    """v15 4: Spearman of the reference score and of the model's mean with the realised rate, on the linked cells only."""
    ref, mod, y = [], [], []
    for r in rows:
        if r["source"] != "insersup":
            continue
        key = "|".join(r["unite"].split("|")[:5]) + "|"
        if key in links:
            ref.append(links[key]); mod.append(float(np.mean(r["modele"]))); y.append(r["y"])
    if len(y) < MIN_RANGS:
        return {"cellules": len(y), "calcule": False}
    return {"cellules": len(y), "calcule": True, "spearman_reference": round(spearman(ref, y), 4),
            "spearman_modele": round(spearman(mod, y), 4)}


# --------------------------------------------------------------------------------------------------------- the tests
def edm(all_cells: list[dict]) -> dict:
    """v15 5: the MDE on the transition before the first retrospective year (2022), before any target law."""
    tg = {s: RETRO[0][s] - 1 for s in HORIZONS}
    rows = predict(all_cells, tg, GRAINE)
    g = gains(score_rows(rows), GRAINE)
    et = g["C1"]["et"]
    v = EDM_FACTEUR * et
    return {"version": VERSION, "transition": tg, "cellules": g["cellules"], "etablissements": g["etablissements"],
            "et_gain_C1": et, "edm": round(v, 4), "non_concluant": v > EDM_MAX}


def essai(all_cells: list[dict], edm_res: dict, links: dict | None = None) -> dict:
    """v15 5: the two retrospective years, run once."""
    ans = []
    for yr in RETRO:
        tg = {s: yr[s] for s in HORIZONS}
        rows = predict(all_cells, tg, GRAINE)
        sc = score_rows(rows)
        ans.append({"annee": yr["annee"], "visees": tg, **gains(sc, GRAINE), "detail": detail(sc),
                    "rangs": rangs(rows, links or {})})
    if edm_res["non_concluant"]:
        verdict = "non concluant"
    elif all(a["reussie"] for a in ans):
        verdict = "réussi"
    else:
        verdict = "raté"
    return {"version": VERSION, "statut": "exploratoire", "edm": edm_res["edm"], "annees": ans, "verdict": verdict}


def previsions(all_cells: list[dict]) -> dict:
    """v15 6: the confirmatory laws (quantiles 1..99), written once."""
    rows = predict(all_cells, CONF, GRAINE, with_competitors=False)
    cells_out = [{"source": r["source"], "h": r["h"], "unite": r["unite"], "etab": r["etab"], "type": r["type"],
                  "q": [round(float(x), 3) for x in np.percentile(r["modele"], QUANTILES)]} for r in rows]
    return {"version": VERSION, "visees": CONF, "graine": GRAINE, "quantiles": list(QUANTILES), "cellules": cells_out}


def empreinte_cellules(all_cells: list[dict]) -> str:
    """SHA-256 of the cells published before the confirmatory target (sorted, rounded): the red team reproduces the published
    files only on the data they were computed on (a later revision of past rows by the ministry is then said, not failed)."""
    rows = sorted((c["source"], c["unite"], c["t"], c["h"], round(c["p"], 4), c["n"]) for c in all_cells
                  if c["t"] < CONF[c["source"]])
    return hashlib.sha256(json.dumps(rows, ensure_ascii=False).encode()).hexdigest()


# --------------------------------------------------------------------------------------------------------- the files
def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _load(root: Path, rel: str, expected: str | None) -> dict | None:
    p = root / rel
    if not p.exists() or (expected is not None and digest(p) != expected):
        return None
    return json.loads(p.read_text(encoding="utf-8"))


def stored(root: Path | None = None) -> dict:
    """What the method page reads: the MDE and the retrospective result, each only when the MDE's digest matches (an unpublished
    digest = absent). The frozen forecasts are 21 MB and stay out of the site's bundle: the page prints their digest only."""
    root = root or Path(__file__).resolve().parent.parent
    e = _load(root, EDM_JSON, EMPREINTE_EDM) if EMPREINTE_EDM else None
    r = _load(root, RESULTAT_JSON, None) if e else None
    return {"edm": e, "resultat": r, "previsions": {"visees": CONF, "empreinte": EMPREINTE_PREVISIONS} if EMPREINTE_PREVISIONS else None}
