"""Red team of the common AI-exposure factor (module 3.1, pre-registration v7, `suptracker/robustesse_facteur.py`). SHADOW.

  FA1 wiring: built after the five-index comparison, read by the method page only (no page a student reads, no API route).
  FA2 constants = the deposited text of pre-registration v7 (and v3's 40 points, 200 resamples, 90 % loadings, 70-90 %).
  FA3 rank normal scores re-derived (mean rank of ties, Φ⁻¹((r − 0.5) / n)); the OIT's six classes in the published order.
  FA4 the likelihood re-derived by an own scalar loop (own Gauss-Hermite nodes by Golub-Welsch, own Φ, own parameter reading);
      the module's gradient = own central differences of that own likelihood.
  FA5 a fit is a maximum: own likelihood lower at every nudged parameter; the identified signs (λ(OIT) > 0, γ >= 0).
  FA6 simulated from the model itself: loadings recovered, the criterion between 70 and 90 % for every index; a pure-noise index
      is « sans poids mesurable ».
  FA7 coverage rules by hand: the PIT of a continuous index, the share of an OIT class's [F(c − 1), F(c)] inside 10-90 %.
  FA8 method page: figures as stored, the verdict follows the stored coverages, « OIT seule » on a failure, plain words.
  FA9 real data: stored block of this version, digest = the inputs, the verdict = the rule on the stored figures, the stored
      log-likelihood re-derived by the own loop at the stored parameters, the gradient there ~ 0.
  FA10 mutation test: every seeded bug is caught.
  FA11 the build never estimates: it stores the published result only for the SAME inputs (digest), else says « à refaire »
       with no figure; no published file = « pas encore publié ».

Run: python scripts/redteam_facteur.py [--real]
"""
from __future__ import annotations

import argparse
import hashlib
import html
import math
import re
import statistics
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

SRC = {"fa": ROOT / "suptracker" / "robustesse_facteur.py", "mr": ROOT / "suptracker" / "methode_robustesse.py",
       "build": ROOT / "suptracker" / "build.py", "wf": ROOT.parent / ".github" / "workflows" / "suptracker-data.yml"}
V7 = ROOT / "docs" / "robustesse" / "preenregistrement-v7.md"
CHECKS = []
NORM = statistics.NormalDist()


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
        self.F = load(SRC["fa"], "suptracker.robustesse_facteur_rt", self.src["fa"])
        self.MR = load(SRC["mr"], "suptracker.methode_robustesse_rt", self.src["mr"])
        self.MR.RFA = self.F


# ------------------------------------------------------------------------------------------------------------ own oracles
def own_nodes(n: int):
    """Gauss-Hermite nodes and weights for N(0, 1) by Golub-Welsch (eigenvalues of the Jacobi matrix of the probabilists'
    Hermite polynomials), independent of numpy's hermgauss."""
    import numpy as np
    k = np.arange(1, n)
    J = np.diag(np.sqrt(k), 1) + np.diag(np.sqrt(k), -1)
    x, V = np.linalg.eigh(J)
    return x, V[0, :] ** 2


def own_scores(values: dict) -> dict:
    by = {}
    for k, v in values.items():
        by.setdefault(v, []).append(k)
    out, pos, n = {}, 0, len(values)
    for v in sorted(by):
        ks = by[v]
        r = pos + (len(ks) + 1) / 2            # mean rank (1-based) of the tie
        for k in ks:
            out[k] = NORM.inv_cdf((r - 0.5) / n)
        pos += len(ks)
    return out


CONT = ("ocde", "eloundou", "felten", "lift")
LLM = ("oit", "eloundou", "lift")


def own_read(th, omis=None):
    """The parameter vector read by hand: [τ1, log gaps x4, λ(OIT), γ] (OIT in) or [γ], then (α, λ, log(σ² − 0.01)) per index."""
    th = list(th)
    p, k = {}, 0
    if omis != "oit":
        tau = [th[0]]
        for j in range(1, 5):
            tau.append(tau[-1] + math.exp(th[j]))
        p["tau"], p["lo"], p["g"], k = tau, th[5], th[6], 7
    else:
        p["g"], k = th[0], 1
    p["q"] = {}
    for q in CONT:
        if q == omis:
            continue
        a, lam, s = th[k:k + 3]
        p["q"][q] = (a, lam, p["g"] if q in LLM else 0.0, 0.01 + math.exp(s))
        k += 3
    return p


def own_ll(data, th, omis=None, rows=None, n_gh=40):
    """The marginal log-likelihood by an explicit loop over the groups and the (e, ς) nodes."""
    z, w = own_nodes(n_gh)
    p = own_read(th, omis)
    idx = range(len(data["groupes"])) if rows is None else rows
    tot = 0.0
    for i in idx:
        c = data["c"][i] if omis != "oit" else None
        xs = [(q, data["x"][q][i]) for q in p["q"] if data["x"][q][i] is not None]
        acc = 0.0
        for a_, e in enumerate(z):
            for b_, s in enumerate(z):
                lf = 0.0
                if c is not None:
                    eta = p["lo"] * e + p["g"] * s
                    up = 1.0 if c == 5 else NORM.cdf(p["tau"][c] - eta)
                    lo = 0.0 if c == 0 else NORM.cdf(p["tau"][c - 1] - eta)
                    lf += math.log(max(up - lo, 1e-300))
                for q, x in xs:
                    a, lam, g, v = p["q"][q]
                    r = x - a - lam * e - g * s
                    lf += -0.5 * math.log(2 * math.pi * v) - r * r / (2 * v)
                acc += w[a_] * w[b_] * math.exp(lf)
        tot += math.log(acc)
    return tot


def simulate(F, n=200, seed=11, noise=False, lam=None, g=0.4):
    import numpy as np
    rng = np.random.default_rng(seed)
    e, s = rng.standard_normal(n), rng.standard_normal(n)
    lam = lam or {"ocde": 0.6, "eloundou": 0.85, "felten": 0.7, "lift": 0.75}
    vals = {}
    for q, l in lam.items():
        x = (0.0 if (noise and q == "felten") else l) * e + (g if q in LLM else 0) * s + rng.standard_normal(n) * 0.5
        vals[q] = {f"{i:04d}": (float(x[i]), 1) for i in range(n) if rng.random() > 0.03}
    eta = 1.2 * e + g * s + rng.standard_normal(n)
    tau = [0.0, 0.8, 1.3, 1.9, 2.6]
    cls = {f"{i:04d}": F.OIT_CLASSES[int(np.searchsorted(tau, eta[i]))] for i in range(n) if rng.random() > 0.02}
    return F.donnees(vals, cls, {f"{i:04d}" for i in range(n)})


# ------------------------------------------------------------------------------------------------------------------ checks
@check("FA1 wiring: after the five-index comparison, read by the method page only")
def fa1(c: Ctx):
    bad = []
    b = c.src["build"]
    i, j = b.find("robustesse_indices.build("), b.find("robustesse_facteur.build(")
    if i < 0 or j < 0 or j < i:
        bad.append("not built after robustesse_indices")
    for f in list((ROOT / "suptracker").glob("*.py")) + [ROOT / "suptracker" / "static" / "app.js"]:
        if f.name in ("robustesse_facteur.py", "methode_robustesse.py", "build.py"):
            continue
        t = f.read_text()
        if "robustesse_facteur" in t or "r35_facteur" in t:
            bad.append(f"{f.name} reads the factor")
    if "{facteur_html()}" not in c.src["mr"]:
        bad.append("the method page does not print the section")
    fa = c.src["fa"]
    body = fa[fa.find("\ndef build("):fa.find("\ndef stored(")]
    if not body or "estimer(" in body or "publie(" not in body:
        bad.append("the build estimates the model (hours) instead of reading the published result")
    if "docs/robustesse/facteur-resultat.json" not in c.src["wf"].split("git ls-files -s -- $inputs scripts/", 1)[-1].split("\n", 1)[0]:
        bad.append("the data fingerprint ignores the published result: committing it would rebuild nothing")
    return not bad, "; ".join(bad) or "built after the comparison; method page only"


V7_VALUES = [
    (lambda F: F.N_GH, 40, "Gauss-Hermite à 40 points"), (lambda F: F.N_BOOT, 200, "200 tirages des groupes avec remise"),
    (lambda F: F.SEED, 2027, "graine 2027"), (lambda F: F.VAR_MIN, 0.01, "au moins 0,01"),
    (lambda F: F.TOL, 1e-7, "moins\n  de 1e-7 en valeur relative"), (lambda F: F.MAX_IT, 2000, "après 2 000 itérations"),
    (lambda F: F.START, {"lambda": 0.7, "gamma": 0.3, "var": 0.5}, "λ = 0,7, γ = 0,3, variances 0,5"),
    (lambda F: F.MIN_INDICES, 2, "s'il a au moins deux des cinq indices"),
    (lambda F: F.MIN_AUTRES, 2, "ceux qui ont q et au moins deux autres indices"),
    (lambda F: F.CI, (5.0, 95.0), "l'intervalle des 5ᵉ et 95ᵉ centiles"), (lambda F: F.PRED, (10.0, 90.0), "entre 10 % et 90 %"),
    (lambda F: F.ACCEPTE, (0.70, 0.90), "entre 70 % et 90 %, bornes comprises"),
    (lambda F: F.GRILLE, (-6.0, 6.0, 0.025), "pas de 0,025 entre −6 et 6"),
    (lambda F: F.TIRAGES_PRED, 10, "10 tirages par rééchantillonnage, 2 000 par groupe"),
    (lambda F: F.LLM, ("oit", "eloundou", "lift"), "L'erreur commune ς touche l'OIT, Eloundou et LIFT"),
    (lambda F: F.OIT_CLASSES[:2], ("Not Exposed", "Minimal Exposure"), "« Not Exposed », « Minimal Exposure », puis les gradients 1, 2"),
]


@check("FA2 constants = the deposited text of pre-registration v7")
def fa2(c: Ctx):
    flat = re.sub(r"\s+", " ", V7.read_text())
    bad = []
    for get, want, phrase in V7_VALUES:
        got = get(c.F)
        same = math.isclose(got, want, rel_tol=1e-12) if isinstance(want, float) else got == want
        if not same:
            bad.append(f"{phrase!r}: module {got}, text {want}")
        if re.sub(r"\s+", " ", phrase) not in flat:
            bad.append(f"phrase missing from v7: {phrase!r}")
    if c.F.OIT_CLASSES[2:] != tuple(f"Exposed: Gradient {k}" for k in range(1, 5)):
        bad.append(f"OIT classes {c.F.OIT_CLASSES}")
    pre = {v: h for v, _d, _f, h, _o in c.MR.PREENREGISTREMENT}
    if pre.get("7") != hashlib.sha256(V7.read_bytes()).hexdigest():
        bad.append("v7 digest not the file's")
    return not bad, "; ".join(bad) or f"{len(V7_VALUES)} values agree with v7"


@check("FA3 rank normal scores and OIT classes re-derived")
def fa3(c: Ctx):
    import random
    rng = random.Random(3)
    bad = []
    for _ in range(50):
        vals = {f"k{i}": rng.choice([rng.random(), 0.5, 0.25]) for i in range(rng.randint(3, 40))}
        a, b = c.F.scores(vals), own_scores(vals)
        if any(abs(a[k] - b[k]) > 1e-12 for k in vals):
            bad.append("scores differ")
            break
    d = c.F.donnees({"ocde": {"1": (3.0, 1), "2": (1.0, 1), "3": (2.0, 1)}, "felten": {"1": (1.0, 1)}},
                    {"1": "Exposed: Gradient 4", "2": "Not Exposed", "4": "Minimal Exposure", "5": "bogus"},
                    {"1", "2", "3", "4", "5"})
    if d["groupes"] != ["1", "2"]:                                   # 3 and 4 have one index, 5 a class outside the list
        bad.append(f"groups with >= 2 indices: {d['groupes']}")
    if d["c"] != [5, 0]:
        bad.append(f"OIT classes {d['c']}")
    if abs(d["x"]["ocde"][0] - NORM.inv_cdf(2.5 / 3)) > 1e-12:
        bad.append("ocde score of the top group")
    return not bad, "; ".join(bad) or "50 crafted sets; classes in the published order"


@check("FA4 likelihood: own scalar loop = the module; gradient = own central differences")
def fa4(c: Ctx):
    import numpy as np
    F = c.F
    data = simulate(F, n=24, seed=5)
    rng = np.random.default_rng(4)
    bad = []
    for omis in (None, "oit", "felten", "lift"):
        m = F.Modele(data, omis=omis, n_gh=12)
        th = np.array(m.depart()) + rng.normal(0, 0.2, m.taille())
        ll = m.post(th)[1]
        own = own_ll(data, th, omis, n_gh=12)
        if abs(ll - own) > 1e-7 * max(1, abs(own)):
            bad.append(f"omis={omis}: ll {ll:.8f} vs own {own:.8f}")
        _, g = m.ll_grad(th)
        for k in range(len(th)):
            h = 1e-5
            a, b = th.copy(), th.copy()
            a[k] += h
            b[k] -= h
            num = (own_ll(data, a, omis, n_gh=12) - own_ll(data, b, omis, n_gh=12)) / (2 * h)
            if abs(num - g[k]) > 1e-4 * max(1, abs(num)):
                bad.append(f"omis={omis}: gradient {k} {g[k]:.6f} vs {num:.6f}")
                break
    return not bad, "; ".join(bad[:4]) or "4 models x 24 groups (12 nodes): likelihood and gradient agree"


@check("FA5 a fit is a maximum, with the identified signs")
def fa5(c: Ctx):
    import numpy as np
    F = c.F
    data = simulate(F, n=40, seed=8)
    m = F.Modele(data, n_gh=12)
    th0 = list(m.depart())
    th0[5], th0[6] = -th0[5], -th0[6]                           # start in the mirrored mode: e -> −e and ς -> −ς
    for j in range(4):
        th0[7 + 3 * j + 1] = -th0[7 + 3 * j + 1]
    th, ll, _ = m.ajuster(th0)
    th = np.array(m.canon(th))
    own = own_ll(data, th, n_gh=12)
    bad = []
    p = own_read(th)
    if p["lo"] <= 0 or p["g"] < 0:
        bad.append(f"signs λ(OIT) {p['lo']:.3f}, γ {p['g']:.3f}")
    for k in range(len(th)):
        for h in (1e-3, -1e-3):
            t = th.copy()
            t[k] += h
            if own_ll(data, t, n_gh=12) > own + F.TOL * abs(own):    # within the stop rule's own precision (v7 2)
                bad.append(f"parameter {k} nudged by {h} raises the likelihood")
    return not bad, "; ".join(bad[:4]) or f"{len(th)} parameters, each nudged both ways: lower"


@check("FA6 simulated from the model: loadings recovered, criterion 70-90 % for every index, noise without weight")
def fa6(c: Ctx):
    F = c.F
    bad = []
    data = simulate(F, n=200, seed=11)
    r = F.estimer(data, nboot=6, paralleles=False)
    for q, v in r["critere"].items():
        if v["couverture"] is None or not 0.70 <= v["couverture"] <= 0.90:
            bad.append(f"{q} covered {v['couverture']}")
    if not r["accepte"]:
        bad.append("an exact model is rejected")
    for q, lo in (("ocde", 0.4), ("eloundou", 0.5), ("felten", 0.5), ("lift", 0.5), ("oit", 0.6)):
        if r["poids"][q]["charge"] < lo:
            bad.append(f"{q} loading {r['poids'][q]['charge']}")
    noisy = F.estimer(simulate(F, n=200, seed=12, noise=True), nboot=6, paralleles=False)
    if not noisy["poids"]["felten"]["sans_poids"] or noisy["poids"]["ocde"]["sans_poids"]:
        bad.append(f"noise index: {noisy['poids']['felten']}, ocde {noisy['poids']['ocde']}")
    cov = {q: v["couverture"] for q, v in r["critere"].items()}
    return not bad, "; ".join(bad) or f"coverage {cov}; noise index without weight"


@check("FA7 coverage rules by hand (PIT, OIT class share)")
def fa7(c: Ctx):
    src = c.src["fa"]
    bad = []
    # the OIT class rule: share of [F(c−1), F(c)] inside [0.1, 0.9]
    if "max(0.0, min(f1, hi) - max(f0, lo)) / (f1 - f0)" not in src:
        bad.append("the OIT class share is not the interval rule")
    if "lo <= pit <= hi" not in src or "np.mean(np.array(draws[j]) <= data[\"x\"][q][r])" not in src:
        bad.append("the continuous PIT rule is not the one of v7")
    for f0, f1, want in ((0.0, 0.05, 0.0), (0.0, 0.3, 2 / 3), (0.2, 0.6, 1.0), (0.85, 1.0, 1 / 3), (0.05, 0.95, 0.8 / 0.9)):
        got = max(0.0, min(f1, 0.9) - max(f0, 0.1)) / (f1 - f0)
        if abs(got - want) > 1e-12:
            bad.append(f"by hand [{f0}, {f1}] {got} vs {want}")
    if "fb.ajuster(tc, H0=H0, libres=libre)" not in src or "combiner(fb, mb, t, tf)" not in src:
        bad.append("q's equation is not re-estimated on the model without q (v7 4)")
    return not bad, "; ".join(bad) or "rules as written; 5 hand cases"


def crafted(F, accepte=True):
    cr = {q: {"groupes": 370, "couverture": 0.81} for q in F.INDICES}
    if not accepte:
        cr["felten"]["couverture"] = 0.62
    return {"version": F.VERSION, "groupes": 380, "loglik": -2000.0, "iterations": 30, "reechantillonnages": 200, "graine": 2027,
            "parametres": [], "gamma": 0.3, "seuils_oit": [0, 1, 2, 3, 4], "accepte": accepte, "exposition": {},
            "poids": {q: {"charge": 0.71, "ic90": [0.62, 0.79], "sans_poids": q == "felten"} for q in F.INDICES},
            "critere": cr}


def F_lab(c, q):
    from suptracker import robustesse_indices as RI
    return RI.LABELS[q]


def text(h):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", h)))


@check("FA8 method page: figures as stored, verdict follows the coverages, plain words")
def fa8(c: Ctx):
    F, MR = c.F, c.MR
    keep = F.stored
    bad = []
    try:
        F.stored = lambda con=None, textes=None: crafted(F, True)
        h = MR.facteur_html()
        t = text(h)
        for want in ("380 groupes", "0,71", "0,62 à 0,79", "81", "Sans poids mesurable : Felten", "passe son critère",
                     "aucun niveau affiché ne change", "pré-enregistrement 7"):
            if want not in t.replace(" ", " ").replace("\xa0", " "):
                bad.append(f"missing {want!r}")
        if "OIT seule" in t:
            bad.append("an accepted model says « OIT seule »")
        if "négatif" in t:
            bad.append("a positive loading is said negative")
        neg = crafted(F, True)
        neg["poids"]["ocde"] = {"charge": -0.26, "ic90": [-0.37, -0.11], "sans_poids": False}
        F.stored = lambda con=None, textes=None: neg
        tn = text(MR.facteur_html())
        if f"« {F_lab(c, 'ocde')} » est négatif" not in tn or "négatif" in tn.split("« ")[0]:
            bad.append("a negative loading (the measure goes the other way) is not said")
        F.stored = lambda con=None, textes=None: crafted(F, True)
        F.stored = lambda con=None, textes=None: crafted(F, False)
        t2 = text(MR.facteur_html())
        if "ne passe pas son critère" not in t2 or "OIT seule" not in t2 or "Felten" not in t2.split("Ce n'est pas le cas pour")[-1]:
            bad.append("a failed model is not said failed with its index, or the OIT fallback is not said")
        prose = " ".join(text(x) for x in re.findall(r"<(?:p|li)>(.*?)</(?:p|li)>", h, re.S))
        for sen in re.split(r"(?<=[.:;])\s+", prose):
            if len(sen.split()) > 30:
                bad.append(f"sentence of {len(sen.split())} words")
        if re.search(r"chances?\b|\b(lambda|gamma|loglik|ocde_|rm7)\b", t, re.I):
            bad.append("a chance or a raw code in the text")
        for label in ("Mesure", "Poids mesuré", "Intervalle à 90 %", "Retrouvée sans elle"):
            if f'data-label="{label}"' not in h:
                bad.append(f"stacked table without {label!r}")
        F.stored = lambda con=None, textes=None: None
        if MR.facteur_html() != "":
            bad.append("a page without the stored block prints something")
        F.stored = lambda con=None, textes=None: {"version": F.VERSION, "absent": "calcul publié sur d'autres données",
                                                  "a_refaire": True, "groupes": 380}
        t3 = text(MR.facteur_html())
        if "à refaire" not in t3 or re.search(r"\d+ ?%|0,\d", t3):
            bad.append("a result computed on other data is not said « à refaire », or a figure is printed")
    finally:
        F.stored = keep
    return not bad, "; ".join(bad) or "figures, verdicts and fallback printed"


@check("FA9 real data: stored block re-derived (digest, verdict, likelihood at its parameters, gradient ~ 0)")
def fa9(c: Ctx):
    if not c.real:
        return True, "skipped (crafted mode)"
    import os
    import duckdb
    import numpy as np
    from suptracker import config, rapports as RP
    F = c.F
    st = F.stored()
    if not st:
        return False, "no stored block (run the data workflow)"
    db = Path(os.environ.get("SUPTRACKER_DB", str(config.DB_PATH)))
    con = duckdb.connect(str(db), read_only=True)
    try:
        data = F.entrees(con, ROOT / "data" / "sources", RP.textes_path(db))
    finally:
        con.close()
    pub = F.publie()
    if st.get("a_refaire"):                       # said on the page; the published result is for other inputs
        if not pub or pub.get("empreinte") == F.empreinte(data) or st.get("empreinte") != F.empreinte(data):
            return False, "« à refaire » although the published result matches these inputs"
        return True, f"published result computed on other inputs ({pub.get('calcule_le')}): « à refaire » said, no figure"
    if st.get("absent"):
        return False, f"absent: {st['absent']} (run scripts/facteur_calcul.py and commit its result)"
    bad = []
    if pub != st:
        bad.append("stored block differs from the published result")
    if st["version"] != F.VERSION or st.get("empreinte") != F.empreinte(data):
        bad.append("stored for other inputs or another version")
    if st["groupes"] != len(data["groupes"]) or set(st["exposition"]) != set(data["groupes"]):
        bad.append("groups differ from the inputs")
    lo, hi = F.ACCEPTE
    rule = all(v["couverture"] is not None and lo <= v["couverture"] <= hi for v in st["critere"].values())
    if bool(st["accepte"]) != rule or set(st["critere"]) != set(F.INDICES):
        bad.append(f"verdict {st['accepte']} vs rule {rule}")
    for q, v in st["poids"].items():
        a, b = v["ic90"]
        if not a <= b or v["sans_poids"] != (a <= 0 <= b):
            bad.append(f"{q} interval {v}")
    th = np.array(st["parametres"])
    own = own_ll(data, th)
    if abs(own - st["loglik"]) > 1e-3:
        bad.append(f"stored log-likelihood {st['loglik']} vs own {own:.4f}")
    rng = np.random.default_rng(9)
    for k in rng.choice(len(th), 4, replace=False):             # a maximum: no nudge raises the own likelihood beyond the stop rule
        for h in (1e-3, -1e-3):
            t = th.copy()
            t[k] += h
            if own_ll(data, t) > own + F.TOL * abs(own):
                bad.append(f"parameter {k} nudged by {h} raises the likelihood")
    p = own_read(th)
    if p["lo"] <= 0 or p["g"] < 0:
        bad.append("signs not identified")
    for g_, e in st["exposition"].items():
        if not e["i80"][0] <= e["e"] <= e["i80"][1]:
            bad.append(f"{g_}: mean outside its 80 % interval")
            break
    return not bad, "; ".join(bad) or (f"{st['groupes']} groups, ll {st['loglik']} re-derived, accepted {st['accepte']}, "
                                       f"coverage {({q: v['couverture'] for q, v in st['critere'].items()})}")


@check("FA11 the build stores the published result only for the same inputs, never estimates")
def fa11(c: Ctx):
    import json
    import tempfile
    import duckdb
    F = c.F
    data = {"groupes": [f"{i:04d}" for i in range(40)], "x": {}, "c": []}
    keep = F.entrees
    bad = []
    try:
        F.entrees = lambda con, d, textes: data
        dig = F.empreinte(data)
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "r.json"

            def stored_after(pub):
                if pub is None:
                    f.unlink(missing_ok=True)
                else:
                    f.write_text(json.dumps(pub), encoding="utf-8")
                con = duckdb.connect(":memory:")
                con.execute("CREATE SCHEMA core")
                F.build(con, None, Path(tmp), resultat=f)
                return json.loads(con.execute("SELECT data FROM core.r35_facteur").fetchone()[0])

            good = dict(crafted(F, True), empreinte=dig)
            if stored_after(good) != good:
                bad.append("the published result for these inputs is not stored as it is")
            other = stored_after(dict(good, empreinte="0" * 64))
            if not other.get("a_refaire") or "poids" in other or "critere" in other:
                bad.append("a result for other inputs is stored or not said « à refaire »")
            none = stored_after(None)
            if none.get("absent") != "calcul pas encore publié" or "poids" in none:
                bad.append("no published file is not said « pas encore publié »")
            old_v = stored_after(dict(good, version="rm0"))
            if "poids" in old_v:
                bad.append("a result of another version is stored")
    finally:
        F.entrees = keep
    return not bad, "; ".join(bad) or "same inputs stored, other inputs « à refaire », none « pas encore publié »"


MUTANTS = [  # (file, name, old, new, checks expected to catch it)
    ("fa", "score offset", "out[k] = inv((r - 0.5) / n)", "out[k] = inv(r / (n + 1))", {"FA3"}),
    ("fa", "ties at the first rank", "r = (i + j) / 2 + 1", "r = i + 1", {"FA3"}),
    ("fa", "OIT order", '"Not Exposed", "Minimal Exposure", "Exposed: Gradient 1"', '"Minimal Exposure", "Not Exposed", "Exposed: Gradient 1"',
     {"FA2", "FA3"}),
    ("fa", "one index enough", "MIN_INDICES = 2 ", "MIN_INDICES = 1 ", {"FA2", "FA3"}),
    ("fa", "γ on every index", '(p["g"] if q in LLM else 0.0)', 'p["g"]', {"FA4"}),
    ("fa", "variance floor dropped", 'VAR_MIN + math.exp(s))\n            k += 3', 'math.exp(s))\n            k += 3', {"FA4"}),
    ("fa", "gradient of λ(OIT) on ς", 'g[5] = float((d_eta * self.E).sum())', 'g[5] = float((d_eta * self.S).sum())', {"FA4"}),
    ("fa", "loadings at 80 %", "CI = (5.0, 95.0)", "CI = (10.0, 90.0)", {"FA2"}),
    ("fa", "acceptance window", "ACCEPTE = (0.70, 0.90)", "ACCEPTE = (0.60, 0.95)", {"FA2"}),
    ("fa", "full model's loading kept", "tq, _, _ = fb.ajuster(tc, H0=H0, libres=libre)", "tq = tc", {"FA6", "FA7"}),
    ("fa", "OIT class counted whole", "couvert += max(0.0, min(f1, hi) - max(f0, lo)) / (f1 - f0) if f1 > f0 else 0.0",
     "couvert += 1.0 if (f0 < hi and f1 > lo) else 0.0", {"FA6", "FA7"}),
    ("fa", "no sign identification", "        th[gi] = abs(th[gi])\n", "", {"FA5"}),
    ("mr", "verdict inverted", '    if r["accepte"]:\n        verdict', '    if not r["accepte"]:\n        verdict', {"FA8"}),
    ("mr", "no OIT fallback said", "<p>L'exposition reste donc celle de l'OIT seule, comme prévu par le pré-enregistrement.</p>", "",
     {"FA8"}),
    ("mr", "section not printed", "{indices_html()}\n{facteur_html()}", "{indices_html()}", {"FA1"}),
    ("wf", "result out of the data fingerprint", " docs/robustesse/facteur-resultat.json;", ";", {"FA1"}),
    ("mr", "negative loading not said", "    if neg:\n        sans_p +=", "    if False:\n        sans_p +=", {"FA8"}),
    ("fa", "digest not checked", "    elif pub.get(\"empreinte\") != dig:", "    elif False:", {"FA11"}),
    ("fa", "version not checked", "    elif not pub or pub.get(\"version\") != VERSION:", "    elif not pub:", {"FA11"}),
    ("fa", "build estimates", "    else:\n        res = pub\n", "    else:\n        res = estimer(data)\n", {"FA1"}),
    ("mr", "« à refaire » not said", "Il est à refaire : aucun ", "Aucun ", {"FA8"}),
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


@check("FA10 mutation test: every seeded bug is caught")
def fa10(c: Ctx):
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
