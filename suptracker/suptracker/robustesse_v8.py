"""Pre-registration v8 (owner, 2026-12-10: « Oui lance toi »), SHADOW ONLY: nothing a student reads changes. Three pieces of the
specification the public data allow, every rule frozen by `docs/robustesse/preenregistrement-v8.md` (SHA-256 published on /robustesse)
before any result was computed; the method page alone reads what this module stores (`r8_ombre`, `r8_detail` beside the warehouse).

1. Passerelles (module 3.5): a variant O_d of rule 3.8's criterion 3 where each FAP-87 family counts by its SKILL distance to the job.
   D = 1 - Jaccard of the fiches' « cohérence item » sets (ROME 4.0); validity test = AUC of -D separating the ROME « mobilités »
   links from as many unlinked pairs (seed 2027), threshold 0.70 (below: no O_d, said). O_d(m) = sum over the families outside m's
   of p(F) w(F) exp(-D*(m, F) / s), D* = the smallest distance to a NON-regulated fiche of F, s = the median D of the linked pairs,
   p and w = criterion 3's. Never in rule 3.8 (it would change the protocol of v6's confirmatory T3).
2. Afflux (static part of module 3.4): latest campaign's admits x the published outlets ω -> the jobs' FAP-87 families (equal shares)
   = G(F); pressure P(F) = G(F) / (« postes à pourvoir » 2019-2030 / 11); only its RANK centile is published, never an excess.
   Validity: Spearman(G, « jeunes débutants » 2019-2030) >= 0.30 (below: no ranking, said).
3. Sobol by groups (module 3.7) on the PUBLISHED model (central scenario S2): Technologie t ~ U[0, 1] (+ t (S1 - S2)), Macro
   u ~ U[0, 1] (+ u (S3 - S2)), Mesure (an ISCO code per job by its published weights; Dirichlet outlet weights, largest weight's CV
   25 %), Structure (Dirichlet model weights, CV 25 %; exposure index OIT / OCDE / LIFT, one chance in three). Démographie and
   Comportement are empty (no public input). Saltelli 2010 first order and Jansen total per group, 2,000 base points (12,000 direct
   evaluations, no emulator); convergence on the first 1,000 (> 0.05 on a group's median total index = « à confirmer »); alert when
   Structure's total index exceeds each of the three others. Then 10,000 joint draws give the published model's probabilised class
   (rounded like production, the stored scores' cut points, a level alone from 70 %, else « Entre X et Y »).

Random streams: every group draws its sample k from numpy's default_rng([2027, group, k]); the Sobol base matrices use the samples
0 .. 2N - 1, the 10,000 joint draws the samples that follow (2N .. 2N + 9,999), the same streams.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from . import robustesse as RJ
from . import robustesse_diagnostics as RD
from . import robustesse_formation as RF
from . import robustesse_regle38 as R38

VERSION = "rm8"
SEED = 2027
AUC_MIN = 0.70                 # v8 1.2
AFFLUX_RHO_MIN = 0.30          # v8 2.3
ANS_POSTES = 11                # « postes à pourvoir » 2019-2030 = 11 years (v8 2.2)
N_BASE = 2000                  # v8 3.3
N_CONV = 1000                  # convergence: the first 1,000 base points
CONV_TOL = 0.05
VAR_MIN = 1e-9
N_CLASSE = 10000               # v8 3.5 (version 3, section 5)
SEUIL_CLASSE = 0.70
CV = RD.CV                     # 25 %: largest weight's coefficient of variation, the T3 laws
GROUPES = ("technologie", "macro", "mesure", "structure")
VIDES = ("demographie", "comportement")
INDICES = ("oit", "ocde_exp", "lift_centile")   # Structure's exposure index, one chance in three
CHUNK = 128


def r4(x):
    return None if x is None or (isinstance(x, float) and math.isnan(x)) else round(float(x), 4)


# ------------------------------------------------------------------------------------------------------- 1. passerelles
def skills(rome_zip: Path) -> dict:
    """{fiche: frozenset of its OGR codes} from the ROME 4.0 « cohérence item » table (every item, unweighted: v8 1.1)."""
    import zipfile
    out: dict = {}
    with zipfile.ZipFile(rome_zip) as z:
        for r in RF._csv(z, "coherence_item"):
            out.setdefault(r["code_rome"], set()).add(r["code_ogr"])
    return {k: frozenset(v) for k, v in out.items() if v}


def distance(a: frozenset, b: frozenset) -> float:
    """1 - Jaccard (v8 1.1)."""
    u = len(a | b)
    return 1.0 - (len(a & b) / u if u else 0.0)


def auc(pos: list[float], neg: list[float]) -> float | None:
    """P(score of a positive > score of a negative), ties counted half (Mann-Whitney), by sorting."""
    if not pos or not neg:
        return None
    allv = sorted([(v, 1) for v in pos] + [(v, 0) for v in neg])
    rank_sum, i, n = 0.0, 0, len(allv)
    while i < n:
        j = i
        while j < n and allv[j][0] == allv[i][0]:
            j += 1
        mean_rank = (i + 1 + j) / 2
        rank_sum += mean_rank * sum(1 for k in range(i, j) if allv[k][1])
        i = j
    npos, nneg = len(pos), len(neg)
    return (rank_sum - npos * (npos + 1) / 2) / (npos * nneg)


def validity(items: dict, mob: dict, seed: int = SEED) -> dict:
    """v8 1.2: the « mobilités » links between two different fiches with skills, as many unlinked pairs drawn at random."""
    import numpy as np
    linked = sorted({(r, t) for r, ts in mob.items() for t in ts if r != t and r in items and t in items})
    both = {p for p in linked} | {(t, r) for r, t in linked}
    codes = sorted(items)
    rng = np.random.default_rng(seed)
    neg: list = []
    seen: set = set()
    while len(neg) < len(linked):
        i, j = rng.integers(len(codes), size=2)
        if i == j:
            continue
        p = (codes[i], codes[j])
        if p in both or p in seen:
            continue
        seen.add(p)
        neg.append(p)
    dl = [distance(items[a], items[b]) for a, b in linked]
    dn = [distance(items[a], items[b]) for a, b in neg]
    a = auc([-x for x in dl], [-x for x in dn])
    s = float(np.median(dl)) if dl else None
    return {"liees": len(linked), "non_liees": len(neg), "auc": r4(a), "echelle": r4(s), "ok": a is not None and a >= AUC_MIN}


def passerelles(items: dict, mob: dict, regl: set, parent: dict, fam09: dict, groups: dict, emp: dict, w: dict,
                romes: dict, s: float) -> dict:
    """{job: {"od", "hors_mobilites", "familles"}} (v8 1.3). A job none of whose fiches has skills gets nothing."""
    tot = sum(emp.values())

    def fams(code: str) -> set:
        return {groups[f[:3]] for f in fam09.get(parent.get(code, code), set()) if f[:3] in groups}
    fiches: dict = {}
    for code in items:
        if code in regl:                       # a regulated fiche is never a destination (barrier F)
            continue
        for F in fams(code):
            fiches.setdefault(F, []).append(code)
    dest = {F: fs for F, fs in fiches.items() if F in w and F in emp}
    out: dict = {}
    for mid, codes in romes.items():
        own_codes = [c for c in codes if c in items]
        if not own_codes:
            continue
        own = set().union(*(fams(c) for c in codes))
        cibles = set().union(*(mob.get(c, set()) for c in codes)) - set(codes)
        listed = set().union(*(fams(c) for c in cibles - regl)) - own if cibles - regl else set()
        od, hors, n = 0.0, 0.0, 0
        for F, fs in dest.items():
            if F in own:
                continue
            d = min(distance(items[a], items[b]) for a in own_codes for b in fs)
            term = (emp[F] / tot) * w[F] * math.exp(-d / s)
            od += term
            n += 1
            if F not in listed:
                hors += term
        if not own and not n:
            continue
        out[mid] = {"od": round(od, 6), "hors_mobilites": r4(hors / od) if od else None, "familles": n}
    return out


# ------------------------------------------------------------------------------------------------------------ 2. afflux
def centiles(values: dict) -> dict:
    """{key: 100 (average rank - 0.5) / n}, ties sharing their mean rank."""
    keys = sorted(values)
    rk = RD.ranks([values[k] for k in keys])
    n = len(keys)
    return {k: 100.0 * (r - 0.5) / n for k, r in zip(keys, rk)}


def afflux(admis: dict, omega: dict, job_fams: dict, postes: dict, debutants: dict) -> dict:
    """v8 2: G(F) (people), P(F) = G / (postes / 11), its rank centile, the validity correlation and each formation's afflux."""
    G: dict = {}
    covered = total = 0.0
    for f, n in admis.items():
        if not n:
            continue
        total += n
        om = {m: x for m, x in (omega.get(f) or {}).items() if job_fams.get(m)}
        tot = sum((omega.get(f) or {}).values())
        if not tot or not om:
            continue
        covered += n
        for m, x in om.items():
            share = n * (x / tot) / len(job_fams[m])
            for F in job_fams[m]:
                G[F] = G.get(F, 0.0) + share
    P = {F: g / (postes[F] * 1000.0 / ANS_POSTES) for F, g in G.items() if g > 0 and (postes.get(F) or 0) > 0}
    pct = centiles(P) if P else {}
    pairs = [(G[F], debutants[F]) for F in sorted(G) if G[F] > 0 and (debutants.get(F) or 0) > 0]
    rho = RD.spearman([a for a, _ in pairs], [b for _, b in pairs]) if len(pairs) >= 3 else None
    forms: dict = {}
    for f, om in omega.items():
        tot = num = 0.0
        for m, x in om.items():
            fs = [F for F in job_fams.get(m) or () if F in pct]
            k = len(job_fams.get(m) or ())
            for F in fs:
                num += x / k * pct[F]
                tot += x / k
        if tot:
            forms[f] = round(num / tot, 2)
    return {"familles": {F: {"flux": round(G[F], 1), "pression": r4(P.get(F)), "centile": r4(pct.get(F))} for F in sorted(G)},
            "rho": r4(rho), "n_familles_rho": len(pairs), "ok": rho is not None and rho >= AFFLUX_RHO_MIN,
            "couverture": r4(covered / total) if total else None, "admis": int(total), "formations": forms}


# ------------------------------------------------------------------------------------------------- 3. Sobol and classes
class Chain:
    """The published model's central chain (robustesse_diagnostics.Model) with v8's four groups, evaluated on B columns at once."""

    def __init__(self, np, jobs: dict, forms: dict, omega: dict):
        self.np = np
        self.mod = mod = RD.Model(np, jobs, forms, omega)
        J = len(mod.ids)
        sc = [jobs[m]["scenarios"] for m in mod.ids]
        self.d1 = np.array([(x.get("S1", x["S2"]) - x["S2"]) for x in sc], dtype=float)
        self.d3 = np.array([(x.get("S3", x["S2"]) - x["S2"]) for x in sc], dtype=float)
        # Mesure (a): each job's ISCO lines with their published weights (the T3 « correspondances » draw)
        self.lines = []
        for i, t in enumerate(mod.t):
            ln = [x for x in t["lignes"] if x[1] is not None]
            p = np.array([max(x[0] or 0, 0) for x in ln], dtype=float)
            if len(ln) < 2 or not p.sum():
                self.lines.append(None)
                continue
            exp = np.array([x[1] for x in ln], dtype=float)
            aug = np.array([x[2] if x[2] is not None else mod.aug[i] for x in ln], dtype=float)
            ced = np.array([RJ.norm(x[3], "ced") if x[3] is not None else mod.dem["ced"][i] for x in ln], dtype=float)
            self.lines.append((np.cumsum(p / p.sum()), exp, aug, ced))
        self.drawn = [i for i, x in enumerate(self.lines) if x is not None]
        # Mesure (b): the outlet sets as sparse rows; a set whose largest weight a Dirichlet law cannot give CV 25 % keeps its weights
        rows, cols, vals, starts, alpha = [], [], [], [], []
        self.fixed_rows = 0
        for r in range(mod.W.shape[0]):
            nz = np.nonzero(mod.W[r])[0]
            starts.append(len(cols))
            wr = mod.W[r, nz]
            c = RD.concentration(tuple(wr), CV) if len(nz) > 1 else 0.0
            if len(nz) > 1 and c <= 0:
                self.fixed_rows += 1
            for j, x in zip(nz, wr):
                rows.append(r)
                cols.append(j)
                vals.append(x)
                alpha.append(c * x if c > 0 and len(nz) > 1 else 0.0)
        self.nz_row = np.array(rows, dtype=np.int64)
        self.nz_col = np.array(cols, dtype=np.int64)
        self.nz_w = np.array(vals, dtype=float)
        self.nz_alpha = np.array(alpha, dtype=float)
        self.row_start = np.array(starts, dtype=np.int64)
        self.n_rows = mod.W.shape[0]
        # Structure: the exposure substituted by the OECD / LIFT index (T3's rank substitution), the OIT one as published
        self.subst = {"oit": mod.exp, **{k: RD.substituted(np, mod, k) for k in INDICES[1:]}}
        self.conc = {"metier": RD.concentration((RJ.W_IA, RJ.W_DEM)), "demande": RD.concentration((RJ.W_CED, RJ.W_M2030, RJ.W_BMO)),
                     "formation": RD.concentration((RF.W_JOBS, RF.W_DIV))}

    # one sample of one group, from its own stream
    def sample(self, g: int, k: int) -> dict:
        np = self.np
        rng = np.random.default_rng([SEED, g, k])
        if g == 0:
            return {"t": float(rng.random())}
        if g == 1:
            return {"u": float(rng.random())}
        if g == 2:
            u = rng.random(len(self.drawn))
            pick = {i: int(np.searchsorted(self.lines[i][0], x, side="right").clip(0, len(self.lines[i][0]) - 1))
                    for i, x in zip(self.drawn, u)}
            gam = np.where(self.nz_alpha > 0, rng.gamma(np.where(self.nz_alpha > 0, self.nz_alpha, 1.0)), self.nz_w)
            sums = np.add.reduceat(gam, self.row_start) if len(gam) else gam
            return {"pick": pick, "wnz": gam / sums[self.nz_row]}
        w = lambda nominal, c: rng.dirichlet([c * x / sum(nominal) for x in nominal])  # noqa: E731
        return {"wj": w((RJ.W_IA, RJ.W_DEM), self.conc["metier"]),
                "wd": w((RJ.W_CED, RJ.W_M2030, RJ.W_BMO), self.conc["demande"]),
                "wf": w((RF.W_JOBS, RF.W_DIV), self.conc["formation"]), "idx": int(rng.integers(3))}

    def nominal(self) -> list[dict]:
        return [{"t": 0.0}, {"u": 0.0}, {"pick": {}, "wnz": self.nz_w},
                {"wj": (RJ.W_IA, RJ.W_DEM), "wd": (RJ.W_CED, RJ.W_M2030, RJ.W_BMO), "wf": (RF.W_JOBS, RF.W_DIV), "idx": 0}]

    def evaluate(self, cols: list[list[dict]], rounded: bool = False):
        """cols: B evaluations, each a list of the four groups' samples -> (job scores J x B, formation scores F x B)."""
        np = self.np
        mod = self.mod
        B = len(cols)
        J = len(mod.ids)
        exp = np.empty((J, B))
        aug = np.repeat(mod.aug[:, None], B, axis=1)
        ced = np.repeat(mod.dem["ced"][:, None], B, axis=1)
        wnz = np.empty((len(self.nz_w), B))
        wj = np.empty((2, B))
        wd = np.empty((3, B))
        wf = np.empty((2, B))
        t = np.empty(B)
        u = np.empty(B)
        for b, (gt, gm, me, st) in enumerate(cols):
            t[b], u[b] = gt["t"], gm["u"]
            exp[:, b] = self.subst[INDICES[st["idx"]]]
            for i, k in me["pick"].items():
                _, e, a, c = self.lines[i]
                if st["idx"] == 0:
                    exp[i, b] = e[k]
                aug[i, b] = a[k]
                ced[i, b] = c[k]
            wnz[:, b] = me["wnz"]
            wj[:, b], wd[:, b], wf[:, b] = st["wj"], st["wd"], st["wf"]
        ia = 100.0 * (1.0 - exp * (1.0 - aug))
        m2030, bmo = mod.dem["m2030"][:, None], mod.dem["bmo"][:, None]
        num = np.nan_to_num(ced) * wd[0] + np.nan_to_num(m2030) * wd[1] + np.nan_to_num(bmo) * wd[2]
        den = (~np.isnan(ced)) * wd[0] + (~np.isnan(m2030)) * wd[1] + (~np.isnan(bmo)) * wd[2]
        r = (wj[0] * ia + wj[1] * num / den) / (wj[0] + wj[1]) + t * self.d1[:, None] + u * self.d3[:, None]
        if rounded:
            r = np.round(r, 1)
        contrib = wnz * r[self.nz_col]
        a_rows = np.add.reduceat(contrib, self.row_start, axis=0)
        a = a_rows[mod.f_map]
        f = (wf[0] * a + wf[1] * mod.div[:, None]) / (wf[0] + wf[1])
        if rounded:
            f = np.round(f, 1)
        return r, f


def sobol(np, ch: Chain, n_base: int = N_BASE, n_conv: int = N_CONV) -> dict:
    """Saltelli 2010 first order and Jansen total per group, per formation; also on the first n_conv base points."""
    F = len(ch.mod.f_ids)
    k = len(GROUPES)

    def zeros():
        return {"sa": np.zeros(F), "sb": np.zeros(F), "saa": np.zeros(F), "sbb": np.zeros(F),
                "s1": np.zeros((k, F)), "st": np.zeros((k, F)), "d": np.zeros((k, F)), "n": 0}
    acc, conv = zeros(), None
    # chunks never straddle n_conv: the convergence snapshot holds EXACTLY the first n_conv base points (v8 section 3.3; Codex)
    edges = sorted({*range(0, n_base, CHUNK), *([n_conv] if 0 < n_conv < n_base else []), n_base})
    for j0, j1 in zip(edges, edges[1:]):
        js = range(j0, j1)
        A = [[ch.sample(g, j) for g in range(k)] for j in js]
        Bm = [[ch.sample(g, n_base + j) for g in range(k)] for j in js]
        cols = A + Bm + [[(Bm[x][g] if g == i else A[x][g]) for g in range(k)] for i in range(k) for x in range(len(js))]
        _, f = ch.evaluate(cols)
        n = len(js)
        fa, fb = f[:, :n], f[:, n:2 * n]
        acc["sa"] += fa.sum(1)
        acc["sb"] += fb.sum(1)
        acc["saa"] += (fa * fa).sum(1)
        acc["sbb"] += (fb * fb).sum(1)
        for i in range(k):
            fab = f[:, (2 + i) * n:(3 + i) * n]
            acc["s1"][i] += (fb * (fab - fa)).sum(1)
            acc["d"][i] += (fab - fa).sum(1)
            acc["st"][i] += ((fa - fab) ** 2).sum(1)
        acc["n"] += n
        if conv is None and acc["n"] == n_conv:
            conv = {key: (v.copy() if hasattr(v, "copy") else v) for key, v in acc.items()}
    return {"tout": indices(np, acc), "debut": indices(np, conv or acc)}


def indices(np, acc: dict) -> dict:
    """Saltelli 2010's first order on outputs CENTRED on their mean m (as SALib does: the index is unchanged, its noise is not:
    a score near 50 moving by a few points makes the raw f(B) (f(A_B) - f(A)) products swamp the signal); exact from the running
    sums, since sum (fB - m)(fAB - fA) = sum fB (fAB - fA) - m sum (fAB - fA). Jansen's total uses differences only."""
    n = acc["n"]
    m = (acc["sa"] + acc["sb"]) / (2 * n)
    V = (acc["saa"] + acc["sbb"]) / (2 * n) - m * m
    ok = V >= VAR_MIN
    Vs = np.where(ok, V, 1.0)
    return {"ok": ok, "var": V, "S1": (acc["s1"] - m[None] * acc["d"]) / n / Vs, "ST": acc["st"] / (2 * n) / Vs}


def classes(np, ch: Chain, n_base: int = N_BASE, n_draws: int = N_CLASSE) -> dict:
    """v8 3.5: 10,000 joint draws (samples 2N .. 2N + n - 1 of every stream), rounded like production, the stored scores' cut points."""
    k = len(GROUPES)
    ref = np.sort(ch.mod.f_stored)
    counts = np.zeros((len(ch.mod.f_ids), 5), dtype=np.int64)
    for j0 in range(0, n_draws, CHUNK):
        js = range(2 * n_base + j0, 2 * n_base + min(j0 + CHUNK, n_draws))
        _, f = ch.evaluate([[ch.sample(g, j) for g in range(k)] for j in js], rounded=True)
        lv = RD.levels(np, f, ref)
        for lvl in range(5):
            counts[:, lvl] += (lv == lvl).sum(1)
    return {"comptes": counts, "stocke": RD.levels(np, ch.mod.f_stored, ref), "tirages": n_draws}


def lecture(p: list[float], seuil: float = SEUIL_CLASSE) -> tuple:
    """A level alone from `seuil`, else the two most probable (ties to the lower index, i.e. the more robust): version 3, section 5."""
    order = sorted(range(len(p)), key=lambda i: (-p[i], i))
    if p[order[0]] >= seuil:
        return (order[0],)
    return tuple(sorted(order[:2]))


def compute_sobol(np, jobs: dict, forms: dict, omega: dict, n_base: int = N_BASE, n_conv: int = N_CONV,
                  n_draws: int = N_CLASSE) -> tuple[dict, dict]:
    ch = Chain(np, jobs, forms, omega)
    rep = RD.reproduction(np, ch.mod)
    _, f0 = ch.evaluate([ch.nominal()])
    ecart = float(np.abs(f0[:, 0] - ch.mod.forms(ch.mod.jobs(ch.mod.ia()))).max()) if len(ch.mod.f_ids) else None
    head = {"reproduction": rep, "ecart_chaine": r4(ecart), "n_metiers": len(ch.mod.ids), "n_formations": len(ch.mod.f_ids),
            "lignes_tirees": len(ch.drawn), "ensembles_debouches": ch.n_rows, "ensembles_fixes": ch.fixed_rows,
            "base": n_base, "evaluations": n_base * (len(GROUPES) + 2), "graine": SEED, "vides": list(VIDES)}
    if not rep["ok"] or len(ch.mod.f_ids) < 20 or (ecart is not None and ecart > 1e-6):
        head["calcule"] = False
        return head, {}
    so = sobol(np, ch, n_base, n_conv)
    tout, debut = so["tout"], so["debut"]
    ok = tout["ok"]
    med = {g: {"S1": r4(float(np.median(tout["S1"][i][ok]))) if ok.any() else None,
               "ST": r4(float(np.median(tout["ST"][i][ok]))) if ok.any() else None} for i, g in enumerate(GROUPES)}
    okd = debut["ok"] & ok
    bouge = {g: r4(abs(float(np.median(tout["ST"][i][okd])) - float(np.median(debut["ST"][i][okd])))) if okd.any() else None
             for i, g in enumerate(GROUPES)}
    st = tout["ST"]
    dep = ok & (st[3] > np.max(st[:3], axis=0))
    top = np.argsort(-st, axis=0)[:3]
    premier = {g: int(((top[0] == i) & ok).sum()) for i, g in enumerate(GROUPES)}
    cl = classes(np, ch, n_base, n_draws)
    probs = cl["comptes"] / cl["tirages"]
    seul = entre = differe = 0
    detail: dict = {}
    for x, c in enumerate(ch.mod.f_ids):
        lec = lecture(list(probs[x]))
        stocke = int(cl["stocke"][x])
        if len(lec) == 1:
            seul += 1
        else:
            entre += 1
        if stocke not in lec:
            differe += 1
        detail[c] = {"S1": [r4(v) for v in tout["S1"][:, x]] if ok[x] else None,
                     "ST": [r4(v) for v in tout["ST"][:, x]] if ok[x] else None,
                     "groupes": [GROUPES[i] for i in top[:, x]] if ok[x] else None,
                     "probas": [r4(v) for v in probs[x]], "lecture": list(lec), "stocke": stocke}
    n = len(ch.mod.f_ids)
    head.update({"calcule": True, "avec_indice": int(ok.sum()), "medianes": med, "convergence": bouge,
                 "a_confirmer": any(v is not None and v > CONV_TOL for v in bouge.values()),
                 "dependantes": r4(float(dep.sum()) / max(int(ok.sum()), 1)), "premier_groupe": premier,
                 "classes": {"tirages": n_draws, "seul": r4(seul / n), "entre": r4(entre / n), "differe": r4(differe / n)}})
    return head, detail


# ------------------------------------------------------------------------------------------------------------- build
def compute(np, con, jobs: dict, forms: dict, omega: dict, rome_zip: Path, n_base: int = N_BASE, n_conv: int = N_CONV,
            n_draws: int = N_CLASSE) -> tuple[dict, dict]:
    from . import config
    out: dict = {"version": VERSION, "modele": {"metiers": RJ.MODEL_VERSION, "formations": RF.MODEL_VERSION}}
    detail: dict = {}
    # 1. passerelles
    parent, mob, regl = R38.rome_tables(rome_zip)
    fam09, groups, emp, w = R38.family_tables(con)
    romes = R38.job_romes(con)
    items = skills(rome_zip)
    val = validity(items, mob)
    out["passerelles"] = {"validite": val}
    if val["ok"]:
        od = passerelles(items, mob, regl, parent, fam09, groups, emp, w, romes, val["echelle"])
        c3 = R38.optionality(con, rome_zip)
        common = sorted(m for m in od if m in c3)
        fo = {f: x for f in omega if (x := R38.formation_o(omega[f], {m: {"o": v["od"]} for m, v in od.items()})) is not None}
        f3 = {f: x for f in omega if (x := R38.formation_o(omega[f], c3)) is not None}
        fc = sorted(f for f in fo if f in f3)
        hors = sorted(v["hors_mobilites"] for v in od.values() if v["hors_mobilites"] is not None)
        out["passerelles"].update({
            "n_metiers": len(od), "n_formations": len(fo),
            "rho_metiers": r4(RD.spearman([od[m]["od"] for m in common], [c3[m]["o"] for m in common])) if len(common) >= 3 else None,
            "rho_formations": r4(RD.spearman([fo[f] for f in fc], [f3[f] for f in fc])) if len(fc) >= 3 else None,
            "hors_mobilites_mediane": r4(hors[len(hors) // 2]) if hors else None})
        detail["metiers_od"] = od
        detail["formations_od"] = {f: round(x, 6) for f, x in fo.items()}
    # 2. afflux
    last = config.YEARS[-1]
    admis = {c: int(n) for c, n in con.execute(
        "SELECT cod_aff_form, sum(acc_tot) FROM core.formation_year WHERE session = ? AND acc_tot IS NOT NULL GROUP BY 1",
        [last]).fetchall()}

    def fams(code: str) -> set:
        return {groups[f[:3]] for f in fam09.get(parent.get(code, code), set()) if f[:3] in groups}
    job_fams = {m: sorted(set().union(*(fams(c) for c in codes))) for m, codes in romes.items()}
    job_fams = {m: v for m, v in job_fams.items() if v}
    postes, deb = {}, {}
    for code, p, d in con.execute("SELECT fap87, postes, debutants FROM core.m2030_famille").fetchall():
        postes[code], deb[code] = p, d
    af = afflux(admis, omega, job_fams, postes, deb)
    detail["afflux_familles"] = af.pop("familles")
    detail["afflux_formations"] = af.pop("formations") if af["ok"] else {}
    out["afflux"] = {**af, "campagne": last, "n_familles": len(detail["afflux_familles"]),
                     "n_formations": len(detail["afflux_formations"])}
    # 3. Sobol and classes
    head, sd = compute_sobol(np, jobs, forms, omega, n_base, n_conv, n_draws)
    out["sobol"] = head
    detail["sobol"] = sd
    return out, detail


def build(con, textes: Path | None, omega: dict, rome_zip: Path, n_base: int = N_BASE, n_draws: int = N_CLASSE) -> dict:
    """r8_ombre (page figures) and r8_detail (zlib JSON) beside the warehouse, after rule 3.8; a missing input stores what lacks."""
    import zlib
    import numpy as np
    have = {t for (t,) in con.execute("SELECT table_name FROM information_schema.tables WHERE table_schema = 'core'").fetchall()}
    need = ("nomen_rome_fap2009", "m2030_famille", "salaire_pcs", "salaire_fap_pcs", "onisep_metier_rome", "formation_year")
    absent = [t for t in need if t not in have] + ([] if Path(rome_zip).exists() else [Path(rome_zip).name])
    jobs, forms = _blocks(con, textes)
    if absent or not jobs:
        res, detail = {"version": VERSION, "absent": absent or ["r35_metier"]}, {}
    else:
        res, detail = compute(np, con, jobs, forms, omega, Path(rome_zip), n_base, min(N_CONV, n_base), n_draws)
    blob = json.dumps(res, ensure_ascii=False, sort_keys=True)
    packed = zlib.compress(json.dumps(detail, ensure_ascii=False, sort_keys=True).encode(), 9)
    key = f"v8_{VERSION}"

    def write(c, p):
        c.execute(f"CREATE OR REPLACE TABLE {p}r8_ombre (cle VARCHAR, data VARCHAR)")
        c.execute(f"INSERT INTO {p}r8_ombre VALUES (?, ?)", [key, blob])
        c.execute(f"CREATE OR REPLACE TABLE {p}r8_detail (cle VARCHAR, data BLOB)")
        c.execute(f"INSERT INTO {p}r8_detail VALUES (?, ?)", [key, packed])

    if textes is not None and Path(textes).exists():
        import duckdb
        from . import rapports as RP
        for t in ("r8_ombre", "r8_detail"):
            con.execute(f"DROP TABLE IF EXISTS core.{t}")
        RP._texts_con.cache_clear()
        tc = duckdb.connect(str(textes))
        try:
            write(tc, "")
            tc.execute("CHECKPOINT")
        finally:
            tc.close()
    else:
        write(con, "core.")
    return {"v8": not res.get("absent")}


def _blocks(con, textes: Path | None) -> tuple[dict, dict]:
    def read(c, p):
        return ({m: json.loads(d) for m, d in c.execute(f"SELECT met_id, data FROM {p}r35_metier").fetchall()},
                {k: json.loads(d) for k, d in c.execute(f"SELECT cod_aff_form, data FROM {p}r35_formation").fetchall()})
    try:
        if textes is not None and Path(textes).exists():
            import duckdb
            from . import rapports as RP
            RP._texts_con.cache_clear()
            tc = duckdb.connect(str(textes), read_only=True)
            try:
                return read(tc, "")
            finally:
                tc.close()
        return read(con, "core.")
    except Exception:  # noqa: BLE001
        return {}, {}


def _read(table: str, con=None):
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
        row = c.execute(f"SELECT data FROM {p}{table} WHERE cle = ?", [f"v8_{VERSION}"]).fetchone()
    except Exception:  # noqa: BLE001
        return None
    return row[0] if row else None


def stored(con=None) -> dict | None:
    d = _read("r8_ombre", con)
    return json.loads(d) if d else None


def stored_detail(con=None) -> dict | None:
    import zlib
    d = _read("r8_detail", con)
    return json.loads(zlib.decompress(bytes(d))) if d else None
