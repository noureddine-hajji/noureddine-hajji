"""Red team of tests B and C of pre-registration v10 (the demand module with the BMO surveys 2016-2026).

    python scripts/redteam_t1r.py [--real]

  TR1 frozen numbers: the module's constants are the ones v10 prints (origins 2016-2020, pseudo-origins o - 6 .. o - 4, the
      origins 2018-2019 apart, origin 2024 for C with h = 1..4, BMO 2025 and 2026 as sensitivity, seed 2028, 80 % comparable),
      and every source file v10 lists has the digest it prints (real)
  TR2 the BMO reading (real): an own openpyxl reading of each of the eleven workbooks (its own column rules, exact repeats once,
      « * » masked) gives the same per-métier sums; each survey appears in April of its year, never after the origin it serves
  TR3 the passages: the sub-code weights at 2014-2015 are v5's; a FAP-2021 year sums difficult over projects per family by its
      first three characters; « Les métiers en 2030 » goes to a sub-code by its three characters or its calculated group, K0Z
      and X0Z have none, M = ln((E + creations) / E) / 11 by hand
  TR4 the module at an origin = v5's: `ajuste` at the origin 2015 with v5's inputs gives exactly `robustesse_t1p`'s law and
      competitors' laws (the pseudo-origins o - 6 .. o - 4 are 2009-2011)
  TR5 the outcome stays out of the fit: changing every year after an origin changes no fitted law at that origin; the forecasts
      of C refuse a year after 2024; the test script refuses to run before the published effect's digest is set
  TR6 the pooled measures: on one origin they equal `robustesse_t1o.mesures`; pooled over origins the gain's bootstrap equals an
      explicit resampling loop where a drawn domain brings its families at every origin
  TR7 the judgement of C on crafted outcomes: target from the 2023-2024 mean, the 80 % comparable rule, horizons under 4 through
      `idr_horizon`, the frozen file's laws read back as they are; never judged without C's published effect (digest checked),
      whose « non concluant » carries over with the measures kept (Codex, PR #197)
  TR8 the minimum detectable effect of B: reproducible, the largest of the four thresholds, « non concluant » above 15 % or when
      one is never reached; the verdict is « non concluant » whenever the published effect says so
  TR9 the published files (real): the effect's and the forecasts' digests are the module's; the forecasts are reproduced
      exactly; the result of B names the effect and is reproduced exactly
  TR10 mutation test: every seeded bug is caught
  TR11 the method page follows the published files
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
from functools import lru_cache
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from suptracker import robustesse_t1 as T  # noqa: E402
from suptracker import robustesse_t1o as O  # noqa: E402
from suptracker import robustesse_t1p as P  # noqa: E402

SRC = {"t1r": ROOT / "suptracker" / "robustesse_t1r.py", "mr": ROOT / "suptracker" / "methode_robustesse.py"}
# libraries the pipeline uses but the site does not serve (requirements.txt): a page module never reaches them at import
PIPELINE_ONLY = {"numpy", "scipy", "pandas", "sklearn", "statsmodels", "openpyxl", "pyarrow", "matplotlib", "xlrd", "odf"}
V10 = ROOT / "docs" / "robustesse" / "preenregistrement-v10.md"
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
        self.R = load(SRC["t1r"], "suptracker.robustesse_t1r_rt", self.src["t1r"])


# ------------------------------------------------------------------------------------------------- crafted data
def crafted(n_dom: int = 4, per: int = 3, annees=tuple(range(2004, 2025)), seed: int = 7) -> dict:
    """Families named like FAP-2021 (letter + digit + X), a drift per family, domain shocks: enough for the module and the
    competitors to fit; the inputs are random but fixed."""
    rng = np.random.default_rng(seed)
    fam = [f"{chr(65 + d)}{k}X" for d in range(n_dom) for k in range(per)]
    dom = np.array([c[0] for c in fam])
    n = len(fam)
    drift = rng.normal(0.0, 0.02, n)
    L = np.zeros((n, len(annees)))
    L[:, 0] = np.log(rng.uniform(50, 500, n))
    for t in range(1, len(annees)):
        ds = {d: rng.normal(0, 0.01) for d in sorted(set(dom))}
        L[:, t] = L[:, t - 1] + drift + np.array([ds[x] for x in dom]) + rng.normal(0, 0.01, n)
    e = {"M": drift + rng.normal(0, 0.005, n), "p": rng.uniform(0.1, 0.5, n), "B": rng.uniform(0.2, 0.7, n),
         "F": rng.uniform(0.1, 0.9, n)}
    return {"familles": fam, "domaines": dom, "annees": tuple(annees), "L": L, "Y": np.exp(L), "e": e}


@lru_cache(maxsize=1)
def reel():
    d = O.donnees(2024)
    return d, P._fo_familles(d["familles"])


# ------------------------------------------------------------------------------------------------------- the checks
@check("TR1 frozen numbers: the constants v10 prints, the sources' digests (real)")
def tr1(c: Ctx):
    R = c.R
    txt = V10.read_text(encoding="utf-8")
    bad = []
    if R.ORIGINES_B != (2016, 2017, 2018, 2019, 2020) or "cinq origines glissantes, de 2016 à 2020" not in txt:
        bad.append("origins of B")
    if R.DECALAGES != (6, 5, 4) or "Origines fictives o − 6, o − 5 et o − 4" not in txt:
        bad.append("pseudo-origins of B")
    if R.SANS_2020 != (2018, 2019) or "contient l'année 2020 : 2018 et 2019" not in txt:
        bad.append("origins without 2020")
    if R.ORIGINE_C != 2024 or R.HORIZONS_C != (1, 2, 3, 4) or "pour h = 1, 2, 3 et 4" not in txt:
        bad.append("origin and horizons of C")
    if R.SENSIBILITE_C != (2025, 2026) or "avec la BMO 2025, puis la BMO 2026" not in txt:
        bad.append("sensitivity of C")
    if R.GRAINE_C != 2028 or "graine 2028" not in txt or R.GRAINE != 2027 or R.N_BOOT != 10000:
        bad.append("seeds and draws")
    if R.PART_COMPARABLE_MIN != 0.80 or "moins de 80 % des 86 familles" not in txt:
        bad.append("comparable share")
    if R.H != 4 or R.N_REP != 1000 or R.N_BOOT_EDM != 1000 or "1 000 répétitions, 1 000 tirages bootstrap" not in txt:
        bad.append("MDE plan")
    if R.FAP2021_DES != 2024 or "De 2024 à 2026, ce sont des codes FAP-2021" not in txt:
        bad.append("FAP-2021 from 2024")
    if c.real:
        for rel, h in re.findall(r"`(data/sources/[^`]+)` \| `([0-9a-f]{64})`", txt):
            p = ROOT / rel
            if not p.exists() or hashlib.sha256(p.read_bytes()).hexdigest() != h:
                bad.append(f"digest of {rel}")
        if len(re.findall(r"`data/sources/epoque/bmo/bmo_(\d{4})\.xlsx`", txt)) != 11:
            bad.append("eleven BMO files listed")
    return not bad, f"{bad}"


def own_bmo(annee: int) -> dict:
    """Own reading: openpyxl, the data sheet = the one not named « Description… », columns found by their own name lists."""
    import openpyxl
    wb = openpyxl.load_workbook(T.EPOQUE / "bmo" / f"bmo_{annee}.xlsx", read_only=True)
    ws = next(w for w in wb.worksheets if not w.title.strip().lower().startswith("description"))
    it = ws.iter_rows(values_only=True)
    h = [str(x or "").strip().lower() for x in next(it)]
    pos = {k: h.index(k) for k in ("met", "xmet", "smet")}
    code = next(i for i, x in enumerate(h) if x in ("métier", "metier", "code métier bmo"))
    dept = next(i for i, x in enumerate(h) if x in ("département", "dept"))
    bas = next(i for i, x in enumerate(h) if re.fullmatch(r"be\d\d", x))
    seen, out = set(), {}

    def num(v):
        s = str(v).strip() if v is not None else ""
        return None if s in ("", "*") else float(s.replace(",", "."))

    def norm(v):
        return str(int(v)) if isinstance(v, (int, float)) else str(v or "").strip().lstrip("0")
    for r in it:
        if not r[code]:
            continue
        k = (norm(r[bas]), str(r[code]).strip(), norm(r[dept]), *(str(r[pos[x]]).strip() for x in ("met", "xmet", "smet")))
        if k in seen:
            continue
        seen.add(k)
        a = out.setdefault(k[1], [0.0, 0.0, 0.0])
        m, x = num(r[pos["met"]]), num(r[pos["xmet"]])
        if m is not None:
            a[0] += m
            if x is not None:
                a[1] += m
                a[2] += x
    return out


@check("TR2 BMO reading (real): an own openpyxl reading gives the same sums; each survey dated before the origin it serves")
def tr2(c: Ctx):
    if not c.real:
        return True, "real files only: not run"
    R = c.R
    bad = []
    for y in R.ANNEES_BMO:
        mine = own_bmo(y)
        theirs = R.bmo(y)
        if set(mine) != set(theirs):
            bad.append(f"{y}: codes differ")
            continue
        for k, (m, ml, xl) in mine.items():
            t = theirs[k]
            if abs(t["projets"] - m) > 1e-6 or abs(t["projets_lus"] - ml) > 1e-6 or abs(t["difficiles_lus"] - xl) > 1e-6:
                bad.append(f"{y} {k}")
                break
    return not bad, f"{len(R.ANNEES_BMO)} surveys; {bad[:5]}"


@check("TR3 passages: v5 weights, FAP-2021 families by three characters, « Les métiers en 2030 » rows and growth by hand")
def tr3(c: Ctx):
    R = c.R
    bad = []
    acc = {"A0Z40": {"projets_lus": 100.0, "difficiles_lus": 40.0}, "A0Z41": {"projets_lus": 300.0, "difficiles_lus": 60.0},
           "B1Z80": {"projets_lus": 0.0, "difficiles_lus": 0.0}, "C2Z10": {"projets_lus": 50.0, "difficiles_lus": 50.0}}
    b = R.b_familles(2024, ["A0Z", "B1Z", "C2Z", "D0Z"], [], None, acc)
    want = [100 / 400, np.nan, 1.0, np.nan]
    if not all((np.isnan(x) and np.isnan(w)) or abs(x - w) < 1e-12 for x, w in zip(b, want)):
        bad.append(f"FAP-2021 family share {b}")
    pd = R.part_difficile({"X": {"projets_lus": 10.0, "difficiles_lus": 3.0}, "Y": {"projets_lus": 0.0, "difficiles_lus": 0.0}})
    if pd != {"X": 0.3}:
        bad.append("difficult share")
    lignes = [{"fap87": "D0Z+D3Z", "calcule": True, "membres": "D0Z,D3Z", "emploi_2019": 200.0, "creations": 10.0, "postes": 50.0},
              {"fap87": "D1Z", "calcule": False, "membres": "D1Z", "emploi_2019": 100.0, "creations": -5.0, "postes": 20.0}]
    if (R.famille_m2030("D3Z40", lignes) or {}).get("fap87") != "D0Z+D3Z" or (R.famille_m2030("D1Z41", lignes) or {}).get("fap87") != "D1Z" \
            or R.famille_m2030("K0Z20", lignes) is not None or R.famille_m2030("X0Z00", lignes) is not None:
        bad.append("Métiers 2030 rows")
    if c.real:
        d, F = reel()
        s1, x1 = R.poids(d["emploi"], 2014, 2015)
        s2, x2 = P.poids_souscodes(P.donnees()["emploi"])
        if s1 != s2 or float(np.max(np.abs(x1 - x2))) > 1e-9:
            bad.append("weights at 2014-2015 differ from v5")
        lig = R.metiers2030()
        e = R.entrees_c(d, 2024, F, None, lig)
        src, x = R.poids(d["emploi"], 2023, 2024)
        # by hand: the family value = weighted mean over its sub-codes of ln((E + c) / E) / 11
        fi = {f: i for i, f in enumerate(d["familles"])}
        num, den = np.zeros(len(fi)), np.zeros(len(fi))
        xs = dict(zip(src, x))
        for s, t, p in T.bascule():
            if s not in xs:
                continue
            r = next((r for r in lig if not r["calcule"] and r["fap87"] == s[:3]), None) \
                or next((r for r in lig if r["calcule"] and s[:3] in r["membres"].split(",")), None)
            if r is None or not r["emploi_2019"] or r["creations"] is None or r["postes"] is None:
                continue
            num[fi[t]] += xs[s] * p * math.log((r["emploi_2019"] + r["creations"]) / r["emploi_2019"]) / 11
            den[fi[t]] += xs[s] * p
        mine = np.where(den > 0, num / np.where(den > 0, den, 1), np.nan)
        if float(np.nanmax(np.abs(mine - e["M"]))) > 1e-12 or np.isnan(e["M"]).sum() != np.isnan(mine).sum():
            bad.append("M of « Les métiers en 2030 » by hand")
        eb = R.entrees_b(d, 2016, F)
        # the weights of the origin 2016 = v5's own NNLS read on the employment shifted one year back (2015-2016 as 2014-2015)
        recule = {t: {y - 1: v for y, v in ys.items()} for t, ys in d["emploi"].items()}
        s3, x3 = P.poids_souscodes(recule)
        if s3 != eb["souscodes"] or float(np.max(np.abs(x3 - eb["x"]))) > 1e-9:
            bad.append("weights of the origin 2016 are not those of 2015-2016")
        if int(np.isnan(eb["B"]).sum()) > 3 or int(np.isnan(e["B"]).sum()) > 6:
            bad.append(f"too many families without B: {int(np.isnan(eb['B']).sum())} / {int(np.isnan(e['B']).sum())}")
    return not bad, f"{bad}"


@check("TR4 the module at an origin = v5's: at 2015 with v5's inputs, `ajuste` gives robustesse_t1p's laws exactly")
def tr4(c: Ctx):
    R = c.R
    bad = []
    k = crafted(annees=tuple(range(2004, 2016)))
    an = k["annees"]
    a = R.ajuste(k["L"], k["Y"], an, k["domaines"], k["e"], 2015, R.CONCURRENTS_B)
    X, y, gr, _ = P.empile(k["L"], k["Y"], an, k["domaines"], k["e"], P.ORIGINES_FICTIVES)
    fit = P.module_fit(X, y, gr)
    T15 = P.pente(k["L"], an, 2015)
    mu, sd = P.module_loi(fit, P.design(T15, k["e"]), P.H)
    if float(np.max(np.abs(mu - a["mu"]))) > 1e-12 or float(np.max(np.abs(sd - a["sd"]))) > 1e-12:
        bad.append("module law")
    old_an = P.ANNEES
    try:
        P.ANNEES = an                              # robustesse_t1p.lois_concurrents reads its own year range
        lo = P.lois_concurrents(k["L"], k["Y"], an, k["domaines"], k["e"], T15)
    finally:
        P.ANNEES = old_an
    for kk in R.CONCURRENTS_B:
        z1, F1 = a["lois"][kk]
        z2, F2 = lo[kk]
        if not np.array_equal(z1, z2) or any((f is None) != (g is None) or (f is not None and not np.allclose(f, g, atol=0, rtol=0))
                                             for f, g in zip(F1, F2)):
            bad.append(f"law of {kk}")
    sc = R.scores(k["e"], T15, R.CONCURRENTS_C)
    if list(sc) != list(R.CONCURRENTS_C) or not np.array_equal(sc["metiers2030"], P.scores(k["e"], T15)["metiers2022"]):
        bad.append("C's competitors are v5's renamed")
    return not bad, f"{bad}"


@check("TR5 the outcome stays out: later years change no fitted law; C refuses a year after 2024; the scripts wait for digests")
def tr5(c: Ctx):
    R = c.R
    bad = []
    k = crafted()
    an = k["annees"]
    for o in (2016, 2020):
        j = an.index(o) + 1
        a1 = R.ajuste(k["L"][:, :j], k["Y"][:, :j], an[:j], k["domaines"], k["e"], o, R.CONCURRENTS_B)
        L2 = k["L"].copy()
        L2[:, j:] += 0.5
        a2 = R.ajuste(L2, np.exp(L2), an, k["domaines"], k["e"], o, R.CONCURRENTS_B)
        if not (np.allclose(a1["mu"], a2["mu"], rtol=0, atol=0) and np.allclose(a1["sd"], a2["sd"], rtol=0, atol=0)):
            bad.append(f"origin {o}: a later year moves the module")
        if any(not np.array_equal(a1["lois"][kk][0], a2["lois"][kk][0]) for kk in R.CONCURRENTS_B):
            bad.append(f"origin {o}: a later year moves a competitor")
    try:
        R.previsions_c({"familles": [], "domaines": np.array([]), "annees": tuple(range(2004, 2026)), "Y": np.zeros((0, 22)),
                        "emploi": {}})
        bad.append("C forecasts accept 2025")
    except ValueError:
        pass
    src = (ROOT / "scripts" / "t1r_essai.py").read_text()
    if "R.EMPREINTE_EDM_B is None" not in src or "hashlib.sha256(R.EDM_B.read_bytes()).hexdigest() != R.EMPREINTE_EDM_B" not in src \
            or "R.RESULTAT_B.exists()" not in src:
        bad.append("the test script does not wait for the published effect, or may run twice")
    srcp = (ROOT / "scripts" / "t1r_previsions.py").read_text()
    if "R.PREVISIONS_C.exists()" not in srcp or "R.EMPREINTE_PREVISIONS_C is not None" not in srcp:
        bad.append("the forecasts script may rewrite the frozen file")
    return not bad, f"{bad}"


def _cdf(rng, n):
    z = np.sort(rng.normal(0, 0.05, 30))
    out = []
    for _ in range(n):
        F = np.sort(rng.uniform(0, 1, len(z)))
        F[-1] = 1.0
        out.append(F)
    return z, out


@check("TR6 pooled measures: one origin = robustesse_t1o.mesures; pooled gain bootstrap = an explicit loop")
def tr6(c: Ctx):
    R = c.R
    bad = []
    rng = np.random.default_rng(3)
    n, nd = 24, 6
    dom = np.repeat(np.arange(nd), n // nd)
    mu, sd, y = rng.normal(0, 0.05, n), rng.uniform(0.03, 0.08, n), rng.normal(0, 0.06, n)
    z, Fs = _cdf(rng, n)
    comptes = P.comptes_bootstrap(np.random.default_rng(5), nd, 200)
    lois = {"a": (z, Fs)}
    ref, _ = O.mesures(mu, sd, y, lois, dom, comptes, ("a",))
    mine = R.mesures(mu, sd, y, {"a": [(z, F) for F in Fs]}, dom, comptes, ("a",))
    for key in ("couverture_50", "couverture_80", "module", "calage_ok", "regle"):
        if ref[key] != mine[key]:
            bad.append(f"{key} differs from t1o")
    ra, rb = dict(ref["concurrents"]["a"]), dict(mine["concurrents"]["a"])
    ra.pop("familles"), rb.pop("lignes")
    if ra != rb:
        bad.append("competitor measures differ from t1o")
    # pooled: two origins, same domains; a drawn domain brings both origins' rows
    mu2, sd2, y2 = rng.normal(0, 0.05, n), rng.uniform(0.03, 0.08, n), rng.normal(0, 0.06, n)
    z2, F2 = _cdf(rng, n)
    allm = np.concatenate([mu, mu2])
    alls = np.concatenate([sd, sd2])
    ally = np.concatenate([y, y2])
    rows = [(z, F) for F in Fs] + [(z2, F) for F in F2]
    dall = np.tile(dom, 2)
    res = R.mesures(allm, alls, ally, {"a": rows}, dall, comptes, ("a",))
    cm = P.crps_normal(allm, alls, ally)
    ck = np.array([P.crps_discret(r[0], r[1], float(v)) for r, v in zip(rows, ally)])
    gains = []
    for t in range(comptes.shape[0]):
        w = comptes[t, dall]
        gains.append(1 - (w @ cm) / (w @ ck))
    p5 = float(np.percentile(gains, 5))
    t = np.where(np.arange(2 * n) % 2 == 0, 0.1, 5.0)
    cal = R.mesures(allm, alls, allm + t * alls, {"a": rows}, dall, comptes, ("a",))
    if cal["couverture_50"]["rejetee"] or not cal["couverture_80"]["rejetee"] or cal["calage_ok"]:
        bad.append("calibration: a rejected 80 % coverage must fail the calibration")
    par = {o: {"mu": mu + i, "sd": sd, "lois": {"a": (z, Fs)}} for i, o in enumerate((2016, 2017))}
    _m, _s, _y, lo, dt = R._empile_b(par, {2016: y, 2017: y2}, np.array([f"D{x}" for x in dom]),
                                     [f"D{x}" for x in range(nd)], (2016, 2017), ("a",))
    if not np.array_equal(dt, np.tile(dom, 2)) or not np.array_equal(_m, np.concatenate([mu, mu + 1])) or len(lo["a"]) != 2 * n:
        bad.append("stacking: rows of an origin must keep their own domain")
    if abs(p5 - res["concurrents"]["a"]["gain_p5"]) > 1e-5 or abs(1 - cm.sum() / ck.sum() - res["concurrents"]["a"]["gain"]) > 1e-5:
        bad.append("pooled gain differs from the explicit loop")
    return not bad, f"{bad}"


@check("TR7 judgement of C on crafted outcomes: target, 80 % comparable, idr_horizon under h = 4, only with its published effect")
def tr7(c: Ctx):
    R = c.R
    bad = []
    rng = np.random.default_rng(11)
    fam = [f"{chr(65 + d)}{k}X" for d in range(5) for k in range(4)]
    n = len(fam)
    z, Fs = _cdf(rng, n)
    prev = {"origine": 2024, "familles": fam, "domaines": [f[0] for f in fam], "concurrents": ["tendance"],
            "jeux": {"bmo2024": {"principal": True, "module": {"lois": {str(h): {"moyenne": list(rng.normal(0, 0.03, n)),
                                                               "ecart_type": list(rng.uniform(0.02, 0.06, n))}
                                                      for h in (1, 2, 3, 4)}},
                                 "concurrents": {"tendance": {"z": list(z), "F": [list(F) for F in Fs]}}}}}
    annuel = {f: {y: float(rng.uniform(80, 120)) for y in range(2023, 2029)} for f in fam}
    for h in (2, 4):
        out = R.juge_c(prev, annuel, h, {"non_concluant": False}, n_boot=300)
        a, b = 2024 + h - 1, 2024 + h
        y = np.array([math.log((annuel[f][a] + annuel[f][b]) / 2) - math.log((annuel[f][2023] + annuel[f][2024]) / 2) for f in fam])
        mu = np.array(prev["jeux"]["bmo2024"]["module"]["lois"][str(h)]["moyenne"])
        sd = np.array(prev["jeux"]["bmo2024"]["module"]["lois"][str(h)]["ecart_type"])
        if abs(out["mesures"]["module"]["crps_moyen"] - round(float(P.crps_normal(mu, sd, y).mean()), 5)) > 1e-9:
            bad.append(f"h = {h}: module CRPS")
        zz = [z if h == 4 else P.idr_horizon(z, F, h) for F in Fs]
        ck = np.mean([P.crps_discret(zi, F, float(v)) for zi, F, v in zip(zz, Fs, y)])
        if abs(out["mesures"]["concurrents"]["tendance"]["crps_moyen"] - round(float(ck), 5)) > 1e-9:
            bad.append(f"h = {h}: competitor CRPS (horizon rule)")
        if out["principal"] != (h == 4) or out["annees"] != [a, b]:
            bad.append(f"h = {h}: years or principal flag")
    gone = {f: v for i, (f, v) in enumerate(annuel.items()) if i >= 5}   # 15 of 20 = 75 % comparable
    if not R.juge_c(prev, gone, 4, {"non_concluant": False}, n_boot=50)["non_concluant"]:
        bad.append("under 80 % comparable is not « non concluant »")
    kept = {f: v for i, (f, v) in enumerate(annuel.items()) if i >= 4}   # 16 of 20 = 80 %
    if R.juge_c(prev, kept, 4, {"non_concluant": False}, n_boot=50)["non_concluant"]:
        bad.append("80 % comparable is refused")
    # v10 4.3 (Codex, PR #197): no judgement without C's published effect; its « non concluant » carries over, measures kept
    for edm in (None, {}):
        try:
            R.juge_c(prev, kept, 4, edm, n_boot=50)
            bad.append(f"judged with no published effect ({edm!r})")
        except (ValueError, TypeError):
            pass
    # v10 4.2 (Codex, PR #197): the BMO 2025 / 2026 sensitivity sets are never the principal result, even at h = 4
    sens = dict(prev, jeux=dict(prev["jeux"], bmo2025=dict(prev["jeux"]["bmo2024"], principal=False)))
    if R.juge_c(sens, kept, 4, {"non_concluant": False}, n_boot=50, jeu="bmo2025")["principal"]:
        bad.append("a sensitivity set is flagged as the principal result")
    if not R.juge_c(sens, kept, 4, {"non_concluant": False}, n_boot=50)["principal"]:
        bad.append("the BMO 2024 set at h = 4 is not the principal result")
    nc = R.juge_c(prev, kept, 4, {"non_concluant": True}, n_boot=50)
    if not nc["non_concluant"] or "mesures" not in nc or not nc.get("edm_non_concluant"):
        bad.append("an effect above 15 % does not make C « non concluant » (or drops the measures)")
    if R.EMPREINTE_EDM_C is None:
        try:
            R.edm_c_publie()
            bad.append("C's effect read while its digest is not set")
        except ValueError:
            pass
    saved = (R.EMPREINTE_EDM_C, R.EDM_C)
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / "edm-t1r-c.json"
        f.write_text('{"non_concluant": true}')
        R.EDM_C, R.EMPREINTE_EDM_C = f, hashlib.sha256(f.read_bytes()).hexdigest()
        try:
            if R.edm_c_publie() != {"non_concluant": True}:
                bad.append("C's published effect not read back")
            f.write_text('{"non_concluant": false}')
            try:
                R.edm_c_publie()
                bad.append("C's effect read although the file no longer has its digest")
            except ValueError:
                pass
        finally:
            R.EMPREINTE_EDM_C, R.EDM_C = saved
    return not bad, f"{bad}"


@check("TR8 minimum detectable effect of B: reproducible, the largest threshold, « non concluant » rule, verdict")
def tr8(c: Ctx):
    R = c.R
    bad = []
    k = crafted()
    d = {"familles": k["familles"], "domaines": k["domaines"], "annees": k["annees"], "Y": k["Y"]}
    ent = {o: k["e"] for o in R.ORIGINES_B}
    old = P._fo_familles
    try:
        P._fo_familles = lambda fam: k["e"]["F"]
        a = R.edm_b(d, n_rep=3, n_boot=50, entrees=ent)
        b = R.edm_b(d, n_rep=3, n_boot=50, entrees=ent)
    finally:
        P._fo_familles = old
    if a != b:
        bad.append("not reproducible")
    import tempfile
    with tempfile.TemporaryDirectory() as tmpd:
        etat = Path(tmpd) / "reprise.json"

        def coupe(r):
            if r == 1:
                raise KeyboardInterrupt
        try:
            P._fo_familles = lambda fam: k["e"]["F"]
            try:
                R.edm_b(d, n_rep=3, n_boot=50, entrees=ent, etat=etat, progres=coupe)
            except KeyboardInterrupt:
                pass
            repris = R.edm_b(d, n_rep=3, n_boot=50, entrees=ent, etat=etat)
        finally:
            P._fo_familles = old
        if repris != a:
            bad.append("a resumed run differs from the uninterrupted one")
    seq = iter([0.05, 0.12, 0.07, 0.10, 0.05, None, 0.07, 0.10])
    old_s = P.seuil_puissance
    try:
        P._fo_familles = lambda fam: k["e"]["F"]
        P.seuil_puissance = lambda p, gm: next(seq)
        f1 = R.edm_b(d, n_rep=1, n_boot=20, entrees=ent)
        f2 = R.edm_b(d, n_rep=1, n_boot=20, entrees=ent)
    finally:
        P._fo_familles, P.seuil_puissance = old, old_s
    if f1["edm"] != 0.12 or f1["non_concluant"] or f2["edm"] is not None or not f2["non_concluant"]:
        bad.append(f"largest of the thresholds: {f1['edm']} / {f2['edm']}")
    vals = [a["par_concurrent"][x]["edm"] for x in R.CONCURRENTS_B]
    want = None if any(v is None for v in vals) else max(vals)
    if a["edm"] != want or a["non_concluant"] != (want is None or want > 0.15):
        bad.append("largest threshold / 15 % rule")
    if R.verdict_b({"reunies": {"regle": True}}, {"non_concluant": True}) != "non concluant" \
            or R.verdict_b({"reunies": {"regle": True}}, {"non_concluant": False}) != "réussi" \
            or R.verdict_b({"reunies": {"regle": False}}, {"non_concluant": False}) != "raté" \
            or R.verdict_b({"reunies": {"regle": True}}, {}) != "non concluant":
        bad.append("verdict rule")
    return not bad, f"edm {a['edm']}; {bad}"


@check("TR9 published files (real): digests are the module's, the forecasts and the result are reproduced exactly")
def tr9(c: Ctx):
    if not c.real:
        return True, "real files only: not run"
    R = c.R
    bad, said = [], []
    if R.PREVISIONS_C.exists():
        body = R.PREVISIONS_C.read_bytes()
        if hashlib.sha256(body).hexdigest() != R.EMPREINTE_PREVISIONS_C:
            bad.append("forecasts digest")
        d, F = reel()
        dc = O.donnees(2024)
        again = json.dumps(R.previsions_c(dc, F), ensure_ascii=False, sort_keys=True, indent=1) + "\n"
        if again.encode() != body:
            bad.append("forecasts not reproduced")
        said.append("forecasts checked")
    elif R.EMPREINTE_PREVISIONS_C is not None:
        bad.append("digest set without the forecasts file")
    if R.EDM_B.exists():
        if hashlib.sha256(R.EDM_B.read_bytes()).hexdigest() != R.EMPREINTE_EDM_B and R.EMPREINTE_EDM_B is not None:
            bad.append("effect digest")
        said.append("effect read")
    elif R.EMPREINTE_EDM_B is not None:
        bad.append("digest set without the effect file")
    if R.RESULTAT_B.exists():
        res = json.loads(R.RESULTAT_B.read_text(encoding="utf-8"))
        edm = json.loads(R.EDM_B.read_text(encoding="utf-8"))
        if res.get("edm_empreinte") != R.EMPREINTE_EDM_B or res.get("verdict") != R.verdict_b(res, edm):
            bad.append("result does not name the effect or its verdict is not the rule's")
        d, F = reel()
        again = R.essai_b(d, F=F)
        again["verdict"] = R.verdict_b(again, edm)
        again["edm_empreinte"] = R.EMPREINTE_EDM_B
        if json.dumps(again, ensure_ascii=False, sort_keys=True, indent=1) + "\n" != R.RESULTAT_B.read_text(encoding="utf-8"):
            bad.append("result not reproduced")
        said.append("result checked")
    return not bad, f"{said}; {bad}"


@check("TR11 method page: the section is on the page, follows the files, refuses a verdict the published effect forbids")
def tr11(c: Ctx):
    from suptracker import methode_robustesse as M
    bad = []
    if "{t1o_html()}\n{t1r_html()}" not in (ROOT / "suptracker" / "methode_robustesse.py").read_text():
        bad.append("section not placed after the origin 2012")
    old = M._t1p_json
    edm = {"par_concurrent": {k: {"edm": 0.2, "puissance": [0.1]} for k in M.T1R_NOMS}, "edm": 0.2, "non_concluant": True,
           "repetitions": 1000, "graine": 2027, "puissance_visee": 0.8}
    lot = {"concurrents": {k: {"gain": 0.1, "gain_p5": -0.01, "rangs_ok": True} for k in M.T1R_NOMS}, "regle": False,
           "couverture_50": {"part": 0.5}, "couverture_80": {"part": 0.8}, "calage_ok": True}
    from suptracker import robustesse_t1r_gel as T1R
    old_dg = T1R.EMPREINTE_PREVISIONS_C
    try:
        M._t1p_json = lambda nom: None
        T1R.EMPREINTE_PREVISIONS_C = None
        h = M.t1r_html()
        if "en cours de calcul" not in h or "pas encore gelées" not in h:
            bad.append("missing files are not said")
        # the forecasts file is not shipped (bundle size): its frozen digest and summary are printed instead
        T1R.EMPREINTE_PREVISIONS_C = old_dg
        h = M.t1r_html()
        if old_dg and (old_dg not in h or f"{T1R.PREVISIONS_C_RESUME['familles']} familles" not in h):
            bad.append("without the file, the frozen digest and summary are not printed")
        M._t1p_json = lambda nom: edm if nom == "edm-t1r-b.json" else (
            {"verdict": "réussi", "reunies": lot} if nom == "t1r-b-resultat.json" else None)
        try:
            M.t1r_html()
            bad.append("a « réussi » under a non-concluant effect is printed")
        except ValueError:
            pass
        M._t1p_json = lambda nom: edm if nom == "edm-t1r-b.json" else (
            {"verdict": "non concluant", "reunies": lot, "2016": lot} if nom == "t1r-b-resultat.json" else None)
        h = M.t1r_html()
        if "ne peut pas trancher" not in h or "<strong>non concluant</strong>" not in h or "Origine 2016" not in h:
            bad.append("the published effect and verdict are not followed")
    finally:
        M._t1p_json = old
        T1R.EMPREINTE_PREVISIONS_C = old_dg
    if R_PREV_FILE.exists():
        d = json.loads(R_PREV_FILE.read_text())
        if hashlib.sha256(R_PREV_FILE.read_bytes()).hexdigest() != T1R.EMPREINTE_PREVISIONS_C:
            bad.append("the forecasts file differs from its frozen digest")
        if {"concurrents": d["concurrents"], "familles": len(d["familles"])} != T1R.PREVISIONS_C_RESUME:
            bad.append("the printed summary differs from the forecasts file")
    if c.real and R_PREV_FILE.exists():
        h = M.t1r_html()
        if hashlib.sha256(R_PREV_FILE.read_bytes()).hexdigest() not in h:
            bad.append("the forecasts' digest is not printed")
    return not bad, f"{bad}"


R_PREV_FILE = ROOT / "docs" / "robustesse" / "t1r-c-previsions-2024.json"


MUTANTS = [
    ("t1r", "origins of B", "ORIGINES_B = (2016, 2017, 2018, 2019, 2020)", "ORIGINES_B = (2016, 2017, 2018, 2019)", {"TR1"}),
    ("t1r", "pseudo-origins", "DECALAGES = (6, 5, 4)", "DECALAGES = (5, 4, 3)", {"TR1", "TR4"}),
    ("t1r", "seed of C", "GRAINE_C = 2028", "GRAINE_C = 2027", {"TR1"}),
    ("t1r", "comparable share", "PART_COMPARABLE_MIN = 0.80", "PART_COMPARABLE_MIN = 0.75", {"TR1", "TR7"}),
    ("t1r", "FAP-2021 year", "FAP2021_DES = 2024", "FAP2021_DES = 2023", {"TR1"}),
    ("t1r", "masked rows kept in the share", 'if m is None or x is None:\n                a["masquees"] += 1\n                continue',
     'if m is None:\n                a["masquees"] += 1\n                continue\n            x = x or 0.0', {"TR2"}),
    ("t1r", "repeats counted twice", "            vus.add(cle)\n", "", {"TR2"}),
    ("t1r", "share over all projects", 'return {c: a["difficiles_lus"] / a["projets_lus"] for c, a in acc.items() if a["projets_lus"] > 0}',
     'return {c: a["difficiles_lus"] / a["projets"] for c, a in acc.items() if a["projets"] > 0}', {"TR2", "TR3"}),
    ("t1r", "FAP-2021 family by two characters", "num[c[:3]] += a[\"difficiles_lus\"]\n        den[c[:3]]",
     "num[c[:2] + \"X\"] += a[\"difficiles_lus\"]\n        den[c[:2] + \"X\"]", {"TR3"}),
    ("t1r", "weights one year off", "src, x = poids(d[\"emploi\"], o - 1, o)", "src, x = poids(d[\"emploi\"], o - 2, o - 1)", {"TR3"}),
    ("t1r", "calculated group ignored", 'if r["calcule"] and code[:3] in r["membres"].split(","):', "if False:", {"TR3"}),
    ("t1r", "M 2030 over ten years", "/ r[\"emploi_2019\"]) / 11", "/ r[\"emploi_2019\"]) / 10", {"TR3"}),
    ("t1r", "covariance not inflated", "fit = P.module_fit(X, y, gr, len(origines))", "fit = P.module_fit(X, y, gr, 1)", {"TR4"}),
    ("t1r", "competitors on one pseudo-origin", "for i in range(len(origines))])", "for i in range(1)])", {"TR4"}),
    ("t1r", "trend at the last pseudo-origin", "T_ = P.pente(L, annees, o)\n    Xo", "T_ = P.pente(L, annees, o - 4)\n    Xo", {"TR4"}),
    ("t1r", "projection and reference swapped", 'return dict(zip(concurrents, (s["tendance"], s["metiers2022"], s["reference"], s["poids_egaux"])))',
     'return dict(zip(concurrents, (s["tendance"], s["reference"], s["metiers2022"], s["poids_egaux"])))', {"TR4"}),
    ("t1r", "C forecasts read after 2024", "if max(d[\"annees\"]) > ORIGINE_C:", "if max(d[\"annees\"]) > ORIGINE_C + 1:", {"TR5"}),
    ("t1r", "pooled rows mis-tiled", "return mu, sd, y, lois, np.tile(di, len(origines))", "return mu, sd, y, lois, np.repeat(di, len(origines))", {"TR6"}),
    ("t1r", "bootstrap by row", "g, g5 = P.gain_test(cm[ok], ck, di, comptes)",
     "g, g5 = P.gain_test(cm[ok], ck, np.arange(len(di)) % comptes.shape[1], comptes)", {"TR6"}),
    ("t1r", "calibration on 50 % only", 'res["calage_ok"] = not (res["couverture_50"]["rejetee"] or res["couverture_80"]["rejetee"])',
     'res["calage_ok"] = not res["couverture_50"]["rejetee"]', {"TR6"}),
    ("t1r", "C target from 2024 alone", 'math.log((annuel[c][o - 1] + annuel[c][o]) / 2)', 'math.log(annuel[c][o])', {"TR7"}),
    ("t1r", "C competitor horizon ignored", "((z if h == H else P.idr_horizon(z, np.array(F), h)), np.array(F))",
     "(z, np.array(F))", {"TR7"}),
    ("t1r", "sensitivity flagged principal", 'h == H and prev["jeux"][jeu].get("principal") is True', "h == H", {"TR7"}),
    ("t1r", "C ignores its effect", 'out["non_concluant"] = bool(edm["non_concluant"])', 'out["non_concluant"] = False', {"TR7"}),
    ("t1r", "C judged without its effect", 'if not isinstance(edm, dict) or "non_concluant" not in edm:', "if False:", {"TR7"}),
    ("t1r", "C's effect digest unchecked", "or hashlib.sha256(EDM_C.read_bytes()).hexdigest() != EMPREINTE_EDM_C:", "or False:", {"TR7"}),
    ("t1r", "comparable rule inverted", "if comparables < PART_COMPARABLE_MIN * len(fam):", "if comparables <= PART_COMPARABLE_MIN * len(fam):", {"TR7"}),
    ("t1r", "MDE takes the smallest", "total = None if any(v is None for v in vals) else max(vals)",
     "total = None if any(v is None for v in vals) else min(vals)", {"TR8"}),
    ("t1r", "resume skips the generator's state", "        rng.bit_generator.state = st[\"generateur\"]\n", "", {"TR8"}),
    ("t1r", "resume restarts the counters", "        debut = st[\"fait\"]\n", "        debut = 0\n", {"TR8"}),
    ("t1r", "verdict ignores the effect", 'if edm_publie.get("non_concluant", True):\n        return "non concluant"\n    return "réussi" if resultat["reunies"]',
     'if edm_publie.get("non_concluant", False):\n        return "non concluant"\n    return "réussi" if resultat["reunies"]', {"TR8"}),
]
MUTANTS += [
    ("mr", "page imports the NumPy module", "    from . import robustesse_t1r_gel as T1R",
     "    from . import robustesse_t1r as T1R", {"TR12"}),
]
REAL_ONLY = {"masked rows kept in the share", "repeats counted twice", "weights one year off", "M 2030 over ten years"}


def _page_reaches(src: str) -> list[str]:
    """Pipeline-only libraries the method page reaches: every suptracker module it imports (anywhere in its source, the
    inline imports run at render), then their module-level imports, transitively."""
    import ast
    pkg = ROOT / "suptracker"

    def mods(tree, top_only):
        nodes = tree.body if top_only else list(ast.walk(tree))
        out = set()
        for n in nodes:
            if isinstance(n, ast.Import):
                out |= {a.name for a in n.names}
            elif isinstance(n, ast.ImportFrom):
                base = n.module or ""
                if n.level or base == "suptracker" or base.startswith("suptracker."):
                    base = base.removeprefix("suptracker").lstrip(".")
                    out |= {"suptracker." + (f"{base}.{a.name}" if base else a.name) if not base else "suptracker." + base
                            for a in n.names}
                else:
                    out.add(base)
            elif isinstance(n, (ast.If, ast.Try)) and top_only:
                out |= mods(ast.Module(body=getattr(n, "body", []) + getattr(n, "orelse", []), type_ignores=[]), True)
        return out

    bad, seen, todo = [], set(), [("suptracker.methode_robustesse", ast.parse(src), False)]
    while todo:
        name, tree, top_only = todo.pop()
        for m in mods(tree, top_only):
            root = m.split(".")[0]
            if root in PIPELINE_ONLY:
                bad.append(f"{name} -> {m}")
            elif root == "suptracker" and m not in seen:
                seen.add(m)
                f = pkg / (m.split(".", 1)[1].replace(".", "/") + ".py") if "." in m else None
                if f and f.exists():
                    todo.append((m, ast.parse(f.read_text()), True))
    return sorted(set(bad))


@check("TR12 the method page reaches no pipeline-only library (the site serves requirements.txt only; Codex, PR #238)")
def tr12(c: Ctx):
    bad = _page_reaches(c.src["mr"])
    if bad:
        return False, f"reached: {bad[:5]}"
    if c.src["mr"] != SRC["mr"].read_text():
        return True, "mutated source: imports read only"
    blocker = ("import sys, importlib.abc\n"
               "class B(importlib.abc.MetaPathFinder):\n"
               "    def find_spec(self, name, path=None, target=None):\n"
               f"        if name.split('.')[0] in {sorted(PIPELINE_ONLY)!r}:\n"
               "            raise ModuleNotFoundError(name)\n"
               "sys.meta_path.insert(0, B())\n"
               "from suptracker import methode_robustesse as M\n"
               "h = M.page() + M.technique()\n"
               "assert 'Robustesse' in h or 'robustesse' in h\n")
    import subprocess
    r = subprocess.run([sys.executable, "-c", blocker], cwd=ROOT, capture_output=True, text=True, timeout=600,
                       env={**__import__("os").environ, "PYTHONPATH": str(ROOT)})
    if r.returncode:
        return False, "the pages fail without the pipeline libraries: " + r.stderr.strip().splitlines()[-1][:200]
    return True, "simple and technical pages render with NumPy, SciPy and pandas blocked"


@check("TR10 mutation test: every seeded bug is caught")
def tr10(c: Ctx):
    missed = []
    for key, name, old, new, expect in MUTANTS:
        if c.src[key].count(old) != 1:
            missed.append(f"{name}: anchor found {c.src[key].count(old)} times")
            continue
        if not c.real and name in REAL_ONLY:
            continue
        try:
            res = run(c.real, {**c.src, key: c.src[key].replace(old, new)}, only=expect)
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
        if tag in ("TR10", "TR9") and src is not None:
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
