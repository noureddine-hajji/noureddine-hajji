"""Red team of rule 3.8 in SHADOW (pre-registration v3, sections 4 to 6; owner, 2026-12-07): suptracker/robustesse_regle38.py and
its section of the method page. Nothing a student reads changes.

    python scripts/redteam_regle38.py [--real]

  RG1 shadow and wiring: the build runs the rule after robustesse_formation.build (with its outlets) and poursuite.build; only the
      method page and the build import the module; no page script, API route or card names r38_ / regle38
  RG2 constants = the deposited text: weights 0.50 / 0.25 / 0.25 (0.50 / 0.50 without criterion 2, v6), λ 0.67, 10,000 draws, seed
      2027, 70 % to show a class alone, 60-80 % sensitivity, 90 % ordered pairs, ± 15 / ± 25 points, P10/30/70/90, q 2 points
      and 2 %, floor 50 %, fusion 0.7, dropout 0 to 50 %; each value read in the frozen v3 document
  RG3 salary shares from quartiles (own interpolation): central value inside its bounds, 87.5 / 12.5 % outside the quartiles,
      decreasing with the threshold; the median-only bound
  RG4 thresholds q, p, v re-derived from the text on random increasing profiles (p = min(2q, v/2), q = p/2 when p = v/2)
  RG5 ELECTRE Tri-B re-written as scalar Python (concordance, discordance, σ, pessimistic assignment) = the module's arrays on
      3,000 random formations, frozen and random profiles, two and three criteria
  RG6 probabilised class: alone from 70 % exactly, else the two most probable classes in order; ties to the higher class
  RG7 criteria: licence, BUT and BTS written out by hand (entrants, LEAVERS' shares) = the module's central values; draws: an own
      figure never moves, a national one stays within ± 15 points clipped to [0, 100] and fills it, a published range is uniform
  RG8 frozen profiles: own SHA-256 of the values = the published digest; increasing; own percentile = the module's = numpy's
  RG9 ordered pairs: brute force over every pair (own sums) = the module's share
  RG10 end to end on crafted formations: all-own figures give a point mass on the own scalar class; the floor caps at « Dans la
      moyenne » when C3 is under b1; a national figure gives the own Monte-Carlo distribution (own generator, ± 0.03)
  RG11 optionality on a crafted ROME 4.0 export and warehouse: regulated sheets out, the job's own families out, the parent sheet,
      grouped families, split professions, the national mean salary; the formation's ω-weighted mean
  RG12 method page: every gap and reason has its sentence and is printed, every figure equals the stored one, exit levels
      « bac + 2 », nothing printed without stored figures, no chance or probability of admission, sentences <= 30 words
  RG13 real data: stored figures complete and coherent; every formation's class re-derived from its stored criteria with the
      scalar ELECTRE, its C1 / C2 from its stored components, its C3 from its jobs' O; a sample re-read from the warehouse
  RG14 mutation test: every seeded bug is caught
"""
from __future__ import annotations

import argparse
import hashlib
import html
import io
import json
import math
import random
import re
import sys
import types
import zipfile
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

SRC = {"r38": ROOT / "suptracker" / "robustesse_regle38.py", "mr": ROOT / "suptracker" / "methode_robustesse.py",
       "build": ROOT / "suptracker" / "build.py"}
V3 = ROOT / "docs" / "robustesse" / "preenregistrement-v3.md"
V6 = ROOT / "docs" / "robustesse" / "preenregistrement-v6.md"   # amends v3's weights without criterion 2 (owner, 2026-12-09)
CHECKS = []
CLASSES = ("tres_exposee", "plus_exposee", "moyenne", "robuste", "tres_robuste")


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
        self.R = load(SRC["r38"], "suptracker.robustesse_regle38_rt", self.src["r38"])
        self.MR = load(SRC["mr"], "suptracker.methode_robustesse_rt", self.src["mr"])
        self.MR.R38 = self.R
        self.MR.R38_ECARTS_COURT = dict(self.R.ECARTS)


# ------------------------------------------------------------------------------------------------------------ own oracles
def own_share(t, q1, q2, q3):
    """Share above t of a law with these quartiles, read linearly inside, the outer quarters split in two."""
    if t <= q1:
        return 87.5, 75.0, 100.0
    if t >= q3:
        return 12.5, 0.0, 25.0
    lo_q, hi_q, lo_s = (q1, q2, 75.0) if t <= q2 else (q2, q3, 50.0)
    return lo_s - 25.0 * (t - lo_q) / (hi_q - lo_q), lo_s - 25.0, lo_s


def own_thr(b, crit):
    """(q, p, v) for b1..b4, as section 4.3 of v3 writes them."""
    res = []
    for h in range(4):
        q = 2.0 if crit != "c3" else 0.02 * (b[3] - b[0])
        v = b[1] - b[0] if h == 0 else b[h] - b[h - 1]
        if v / 2 <= 2 * q:
            p = v / 2
            q = p / 2
        else:
            p = 2 * q
        res.append((q, p, v))
    return res


def own_sigma(x, prof, w, h):
    conc = 0.0
    ds = []
    for k, wk in w.items():
        b = prof[k][h]
        q, p, v = own_thr(prof[k], k)[h]
        a = x[k]
        if a >= b - q:
            ck = 1.0
        elif a <= b - p:
            ck = 0.0
        else:
            ck = (a - (b - p)) / (p - q)
        if a >= b - p:
            dk = 0.0
        elif a <= b - v:
            dk = 1.0
        else:
            dk = ((b - p) - a) / (v - p)
        conc += wk * ck
        ds.append(dk)
    s = conc
    for dk in ds:
        if dk > conc:
            s *= (1 - dk) / (1 - conc)
    return s


def own_class(x, prof, w, lam=0.67):
    for h in (3, 2, 1, 0):
        if own_sigma(x, prof, w, h) >= lam:
            return h + 2
    return 1


def own_probable(dist):
    """The most probable class 1..5, a tie to the higher class."""
    best = 0
    for i in range(5):
        if dist[i] >= dist[best]:
            best = i
    return best + 1


def own_label(dist, seuil=0.70):
    order = sorted(range(5), key=lambda i: (-dist[i], -i))
    if dist[order[0]] >= seuil:
        return {"classe": CLASSES[order[0]]}
    a, b = sorted(order[:2])
    return {"entre": [CLASSES[a], CLASSES[b]]}


def own_c1(t, v):
    """C1 of an entrant from the central values of the components (percent; P(k) in percent)."""
    if t == "licence":
        pd, pm = v["pd"] / 100, v["pm"] / 100
        return pd * (pm * v["em"] + (1 - pm) * v["el"]) + (1 - pd) * v["nd"]
    if t == "but":
        pd, pp = v["pd"] / 100, v["pp"] / 100
        return pd * (pp * v["ep"] + (1 - pp) * v["es"]) + (1 - pd) * v["nd"]
    ab, pp = v["ab"] / 100, v["pp"] / 100
    return ab * v["nd"] + (1 - ab) * (pp * v["ep"] + (1 - pp) * v["es"])


def own_c2(v):
    pd, pm = v["pd"] / 100, v["pm"] / 100
    parts = [(pd * (1 - pm) * v["el"], v.get("sl")), (pd * pm * v["em"], v.get("sm")), ((1 - pd) * v["nd"], v.get("snd"))]
    parts = [(w, s) for w, s in parts if s is not None]
    den = sum(w for w, _ in parts)
    return sum(w * s for w, s in parts) / den if den else 0.0


def own_pct(xs, p):
    s = sorted(xs)
    pos = (len(s) - 1) * p / 100
    i = int(pos)
    j = min(i + 1, len(s) - 1)
    return s[i] + (s[j] - s[i]) * (pos - i)


def random_profiles(rng, three=True):
    prof = {}
    for k, (lo, hi) in {"c1": (20, 70), "c2": (10, 60), "c3": (0.02, 0.2)}.items():
        if k == "c2" and not three:
            continue
        xs = sorted(rng.uniform(lo, hi) for _ in range(4))
        if xs[3] - xs[0] < (hi - lo) / 10:
            xs = [lo + (hi - lo) * f for f in (0.1, 0.3, 0.7, 0.9)]
        prof[k] = xs
    return prof


# ------------------------------------------------------------------------------------------------------------------ checks
@check("RG1 shadow and wiring: run after the formations' outlets and poursuite, read by the method page only")
def rg1(c: Ctx):
    b = c.src["build"]
    i_rf, i_pou = b.find("robustesse_formation.build("), b.find("poursuite.build(con, pou)")
    i_r38 = b.find("robustesse_regle38.build(con, rapports.textes_path(db_path), outlets,")
    if min(i_rf, i_pou, i_r38) < 0 or not (i_rf < i_r38 and i_pou < i_r38):
        return False, f"build order: formations {i_rf}, poursuite {i_pou}, rule 3.8 {i_r38}"
    if "trace=outlets" not in b[i_rf:i_r38]:
        return False, "the formations' outlets are not traced for the rule"
    bad = []
    for p in (ROOT / "suptracker").rglob("*.py"):
        # pre-registration v4's, v8's and v11's shadow modules build on the rule's tables (each read by the method page
        # only: red teams EM1, HT1 and SK1)
        if p.name in ("robustesse_regle38.py", "methode_robustesse.py", "build.py", "robustesse_emprunts.py",
                      "robustesse_v8.py", "robustesse_socle.py"):
            continue
        t = p.read_text()
        if "robustesse_regle38" in t or "r38_ombre" in t or "r38_detail" in t:
            bad.append(p.name)
    for p in (ROOT / "suptracker" / "static").glob("*.js"):
        t = p.read_text()
        if re.search(r"regle38|r38_|robustesse_regle", t):
            bad.append(p.name)
    if bad:
        return False, f"read outside the method page: {bad}"
    comp_ = c.src["r38"][c.src["r38"].find("\ndef compute("):]
    comp_ = comp_[:comp_.find("\ndef ", 1)]
    if ("run(np, sp, prof, draws, largeur=LARGEUR_SENS)" not in comp_
            or '"sensibilite_largeur": largeur_sens(sp, res, res_l)' not in comp_):
        return False, "the ± 25 points run is not computed or not stored (v3 4.1)"
    if "R38.stored()" not in c.src["mr"] or "regle38_html()" not in c.src["mr"]:
        return False, "the method page does not print the shadow section"
    return True, "after formations + poursuite; read only by the method page"


V3_VALUES = [  # (constant read from the module, expected value, phrase of the deposited text)
    (lambda R: R.W["c1"], 0.50, "Critère 1 (poids 0,50)"), (lambda R: R.W["c2"], 0.25, "Critère 2 (poids 0,25)"),
    (lambda R: R.W["c3"], 0.25, "Critère 3 (poids 0,25)"), (lambda R: R.LAMBDA, 0.67, "**Concordance λ :** 0,67"),
    (lambda R: R.N_DRAWS, 10_000, "10 000 tirages conjoints par formation, graine 2027"), (lambda R: R.SEED, 2027, "graine 2027"),
    (lambda R: R.AFFICHE, 0.70, "affichée seule si sa probabilité atteint 70 %"),
    (lambda R: R.AFFICHE_SENS, (0.60, 0.70, 0.80), "La sensibilité au seuil, entre 60 et 80 %"),
    (lambda R: R.ORDRE, 0.90, "dépasse l'autre atteint 90 %"), (lambda R: R.LARGEUR, 15.0, "tirée uniformément à ± 15 points"),
    (lambda R: R.LARGEUR_SENS, 25.0, "La sensibilité à ± 25 points est publiée"),
    (lambda R: R.CENTILES, (10, 30, 70, 90), "les 10ᵉ, 30ᵉ, 70ᵉ et 90ᵉ centiles"),
    (lambda R: R.Q_POINTS, 2.0, "2 points de probabilité pour les critères 1 et 2"),
    (lambda R: R.Q_OPT, 0.02, "2 % de l'écart b4 − b1"), (lambda R: R.PLANCHER, 0.50, "sous b1 dépasse 50 %"),
    (lambda R: R.CORR_FUSION, 0.7, "corrélés à plus de 0,7"), (lambda R: R.ABANDON, (0.0, 0.5), "uniformément entre 0 et 50 %"),
    (lambda R: R.PROMOS_BASE, (2019, 2020, 2021), "promotions 2019 à 2021"), (lambda R: R.H, 30, "emploi stable à 30 mois"),
]


V6_VALUES = [  # v6 amends v3: weights without criterion 2, the confirmatory T3's seed and the data seen at the deposit
    (lambda R: R.W_SANS_C2["c1"], 0.50, "Sans critère 2, les poids des critères 1 et 3 sont 0,50 et 0,50"),
    (lambda R: R.W_SANS_C2["c3"], 0.50, "0,50 et 0,50 sans critère 2"),
    (lambda R: R.SEED_T3_CONF, 2028, "graine 2028 au lieu de 2027"),
    (lambda R: R.DEPOT_INSERJEUNES, ("cumul 2023-2024",), "un autre millésime que « cumul 2023-2024 »"),
    (lambda R: R.DEPOT_INSERSUP, 2024, "une promotion plus récente que 2024"),
]


@check("RG2 constants = the deposited text of pre-registration v3 (and v6, which amends it)")
def rg2(c: Ctx):
    doc = V3.read_text()
    flat = re.sub(r"\s+", " ", doc)
    bad = []
    for get, want, phrase in V3_VALUES:
        got = get(c.R)
        if (isinstance(want, float) and not math.isclose(got, want, rel_tol=1e-9)) or (not isinstance(want, float) and got != want):
            bad.append(f"{phrase!r}: module {got}, text {want}")
        if re.sub(r"\s+", " ", phrase) not in flat:
            bad.append(f"phrase missing from v3: {phrase!r}")
    flat6 = re.sub(r"\s+", " ", V6.read_text())
    for get, want, phrase in V6_VALUES:
        got = get(c.R)
        if got != want and not (isinstance(want, float) and math.isclose(got, want, rel_tol=1e-9)):
            bad.append(f"{phrase!r}: module {got}, v6 {want}")
        if re.sub(r"\s+", " ", phrase) not in flat6:
            bad.append(f"phrase missing from v6: {phrase!r}")
    if not math.isclose(sum(c.R.W.values()), 1) or not math.isclose(sum(c.R.W_SANS_C2.values()), 1):
        bad.append("weights do not sum to 1")
    if c.R.CLASSES != CLASSES:
        bad.append(f"classes {c.R.CLASSES}")
    return not bad, "; ".join(bad) or f"{len(V3_VALUES)} values agree with the text"


@check("RG3 salary shares from the published quartiles (own interpolation, bounds, monotony)")
def rg3(c: Ctx):
    rng = random.Random(3)
    bad = []
    for _ in range(2000):
        q1 = rng.uniform(1200, 2200)
        q2, q3 = q1 + rng.uniform(50, 600), 0
        q3 = q2 + rng.uniform(50, 900)
        ts = sorted(rng.uniform(q1 - 400, q3 + 400) for _ in range(6)) + [q1, q2, q3]
        prev = None
        for t in sorted(ts):
            got = c.R.share_above(t, q1, q2, q3)
            want = own_share(t, q1, q2, q3)
            if any(abs(a - b) > 1e-9 for a, b in zip(got, want)):
                bad.append(f"t={t:.1f} q={q1:.0f}/{q2:.0f}/{q3:.0f}: {got} vs {want}")
            if not want[1] <= got[0] <= want[2]:
                bad.append(f"central {got[0]} outside [{want[1]}, {want[2]}]")
            if prev is not None and got[0] > prev + 1e-9:
                bad.append(f"share rises with the threshold at t={t:.1f}")
            prev = got[0]
    if c.R.share_median(1500, 1400) != (25.0, 0.0, 50.0) or c.R.share_median(1500, 1600) != (75.0, 50.0, 100.0):
        bad.append(f"median bound {c.R.share_median(1500, 1400)} / {c.R.share_median(1500, 1600)}")
    return not bad, "; ".join(bad[:4]) or "2,000 laws x 9 thresholds agree"


@check("RG4 indifference, preference and veto thresholds re-derived from the text")
def rg4(c: Ctx):
    rng = random.Random(4)
    bad = []
    cases = [([30.0, 31.0, 36.0, 50.0], "c1"), ([30.0, 34.0, 40.0, 41.0], "c2"), ([0.05, 0.06, 0.09, 0.1], "c3")]
    for _ in range(1500):
        k = rng.choice(("c1", "c2", "c3"))
        prof = random_profiles(rng)
        cases.append((prof[k], k))
    for b, k in cases:
        got, want = c.R.thresholds(b, k), own_thr(b, k)
        for g, w in zip(got, want):
            if any(abs(x - y) > 1e-12 for x, y in zip(g, w)):
                bad.append(f"{k} {b}: {got} vs {want}")
                break
        if any(not (0 <= q <= p <= v / 2 + 1e-12) for q, p, v in got):
            bad.append(f"{k} {b}: not 0 <= q <= p <= v/2 ({got})")
    return not bad, "; ".join(bad[:3]) or f"{len(cases)} profiles agree"


@check("RG5 ELECTRE Tri-B, scalar re-writing = the module (concordance, discordance, pessimistic assignment)")
def rg5(c: Ctx):
    import numpy as np
    rng = random.Random(5)
    bad = []
    n = 0
    for trial in range(60):
        three = trial % 2 == 0
        prof = c.R.PROFILS_GELES["bac+3" if three else "bac+2"] if trial < 10 else random_profiles(rng, three)
        w = c.R.W if three else c.R.W_SANS_C2
        thr = {k: c.R.thresholds(b, k) for k, b in prof.items()}
        pts = []
        for _ in range(50):
            x = {}
            for k, b in prof.items():
                span = b[3] - b[0]
                # around the profiles, often exactly on a profile or its q / p / v edges
                choice = rng.random()
                if choice < 0.3:
                    h = rng.randrange(4)
                    q, p, v = own_thr(b, k)[h]
                    x[k] = b[h] - rng.choice((0.0, q, p, v, (q + p) / 2, (p + v) / 2))
                else:
                    x[k] = rng.uniform(b[0] - span, b[3] + span)
            pts.append(x)
        g = {k: np.array([x[k] for x in pts]) for k in w}
        cls = c.R.assign(np, g, prof, thr, w)
        for i, x in enumerate(pts):
            n += 1
            mine = own_class(x, prof, w)
            if int(cls[i]) != mine:
                bad.append(f"{x} -> module {int(cls[i])}, own {mine}")
            # v3's veto (v = b_h - b_(h-1)): in one draw, a criterion under b1 vetoes b2, b3 and b4, so the class is at most 2; the
            # 50 % floor acts across draws (the draws where it is above b1), and the page prints how many formations it lowers
            if any(x[k] < prof[k][0] for k in w) and mine > 2:
                bad.append(f"{x}: a criterion under b1 and class {mine}")
    return not bad, "; ".join(bad[:3]) or f"{n} formations, same class; a criterion under b1 = class <= 2"


@check("RG6 probabilised class: alone from 70 %, else « Entre » the two most probable classes in order")
def rg6(c: Ctx):
    rng = random.Random(6)
    bad = []
    cases = [[0, 0, 0.7, 0.3, 0], [0, 0, 0.69999, 0.30001, 0], [0.35, 0, 0.35, 0.3, 0], [0.2] * 5, [0, 0.5, 0, 0, 0.5]]
    for _ in range(3000):
        raw = [rng.random() ** 3 for _ in range(5)]
        s = sum(raw)
        cases.append([round(x / s, 2) for x in raw])
    for d in cases:
        if c.R.label(d) != own_label(d):
            bad.append(f"{d}: {c.R.label(d)} vs {own_label(d)}")
        if c.R.probable(d) != own_probable(d):
            bad.append(f"{d}: most probable {c.R.probable(d)} vs {own_probable(d)}")
    return not bad, "; ".join(bad[:3]) or f"{len(cases)} distributions agree (label and most probable class)"


def comp(R, v, own=True, lo=None, hi=None, src="x"):
    return R.Comp(v, own, src, lo, hi)


def crafted_spec(R, t, rng, own=True):
    pct = lambda a=10, b=90: round(rng.uniform(a, b), 2)   # noqa: E731
    if t == "licence":
        s = {"type": "licence", "pd": comp(R, pct(20, 80), own), "pm": comp(R, pct(20, 80), False), "el": comp(R, pct(20, 60), own),
             "em": comp(R, pct(30, 70), own), "nd": comp(R, pct(10, 40), False)}
        for k in ("sl", "sm", "snd"):
            ce, lo, hi = own_share(rng.uniform(1500, 2600), 1700, 2000, 2400)
            s[k] = comp(R, ce, own, lo, hi) if rng.random() < 0.8 else None
        return s
    if t == "but":
        return {"type": "but", "pd": comp(R, pct(40, 80), own), "pp": comp(R, pct(30, 80), own), "es": comp(R, pct(20, 60), own),
                "ep": comp(R, pct(30, 70), False), "nd": comp(R, pct(10, 40), False)}
    return {"type": "bts", "pp": comp(R, pct(20, 70), own), "es": comp(R, pct(20, 60), own), "ep": comp(R, pct(30, 60), False),
            "nd": comp(R, pct(10, 40), False), "ab": comp(R, 25.0, False, None, 0.0, 50.0)}


@check("RG7 criteria written out by hand; draws of an own, a national and a ranged component")
def rg7(c: Ctx):
    import numpy as np
    R = c.R
    rng = random.Random(7)
    bad = []
    for i in range(600):
        t = ("licence", "but", "bts")[i % 3]
        s = crafted_spec(R, t, rng)
        if t == "bts":
            s["ab"] = comp(R, 25.0, False, 0.0, 50.0)
        v = {k: x.v for k, x in s.items() if isinstance(x, R.Comp)}
        c1, c2 = R.criteria(np, s, None, 0)
        if abs(float(c1[0]) - own_c1(t, v)) > 1e-9:
            bad.append(f"{t} C1 {float(c1[0])} vs {own_c1(t, v)}")
        if t == "licence":
            want = own_c2(v) if any(s.get(k) is not None for k in ("sl", "sm", "snd")) else None
            got = None if c2 is None else float(c2[0])
            if (want is None) != (got is None) or (want is not None and abs(got - want) > 1e-9):
                bad.append(f"licence C2 {got} vs {want}")
        elif c2 is not None:
            bad.append(f"{t} has a criterion 2")
    g = np.random.default_rng(1)
    own_c = comp(R, 42.0, True)
    if np.ptp(own_c.draw(np, g, 1000, 15.0)) != 0:
        bad.append("an own figure moves")
    for v0 in (50.0, 8.0, 95.0):
        d = comp(R, v0, False).draw(np, g, 10_000, 15.0)
        lo, hi = max(0.0, v0 - 15), min(100.0, v0 + 15)
        if d.min() < lo - 1e-9 or d.max() > hi + 1e-9 or d.min() > lo + 0.1 or d.max() < hi - 0.1:
            bad.append(f"national {v0}: draws in [{d.min():.2f}, {d.max():.2f}], expected to fill [{lo}, {hi}]")
        if abs(d.mean() - (lo + hi) / 2) > 0.3:
            bad.append(f"national {v0}: mean {d.mean():.2f}, uniform mean {(lo + hi) / 2}")
    d = comp(R, 62.5, True, 50.0, 75.0).draw(np, g, 10_000, 15.0)
    if d.min() < 50 or d.max() > 75 or abs(d.mean() - 62.5) > 0.3:
        bad.append(f"ranged draws [{d.min():.1f}, {d.max():.1f}] mean {d.mean():.2f}")
    # a BTS's link: the lycée row first, else apprenticeship; several Inserjeunes rows under its key (two diploma codes) = no
    # figure, never one of them; a masked cell = no figure
    fake = types.SimpleNamespace(
        bts={"B1": [("lycee", "U1", "x"), ("apprentissage", "U1", "x")], "B2": [("lycee", "U2", "y")], "B3": [("apprentissage", "U3", "z")],
             "B4": [("lycee", "U4", "w")], "B5": [("lycee", "U5", "v"), ("lycee", "U5", "v2")]},
        ij={("lycee", "U1", "x"): [(40.0, 70.0)], ("apprentissage", "U1", "x"): [(10.0, 90.0)],
            ("lycee", "U2", "y"): [(50.0, 60.0), (30.0, 80.0)], ("apprentissage", "U3", "z"): [(20.0, 85.0)],
            ("lycee", "U4", "w"): [(None, 70.0)]},
        cereq={R.CEREQ_BTS: (80.0, 75.0, 1500.0)}, nondip=lambda bg, bt, bp: (comp(R, 30.0, False), 1200.0),
        nat_stable=lambda t, h=30: 55.0)
    want = {"B1": (40.0, 70.0 * 75.0 / 100), "B2": "plusieurs_lignes", "B3": (20.0, 85.0 * 75.0 / 100), "B4": "inserjeunes_masque",
            "B5": "plusieurs_lignes"}
    for cod, w_ in want.items():
        got = R.bts(fake, cod, ("BTS", "Public", 1, 1, 1))
        if isinstance(w_, str):
            if got.get("raison") != w_:
                bad.append(f"BTS {cod}: {got.get('raison') or 'a figure'} instead of {w_}")
        elif "raison" in got or abs(got["pp"].v - w_[0]) > 1e-9 or abs(got["es"].v - w_[1]) > 1e-9 or not got["pp"].own:
            bad.append(f"BTS {cod}: {got} vs continuation {w_[0]}, employment x EDI {w_[1]}")
    return not bad, "; ".join(bad[:4]) or "600 formations by hand; draws as written; BTS links as written"


@check("RG8 frozen profiles: own SHA-256 = the published digest; increasing; own percentile")
def rg8(c: Ctx):
    import numpy as np
    R = c.R
    bad = []
    if R.PROFILS_GELES is None or R.PROFILS_EMPREINTE is None:
        return False, "profiles not frozen"
    own = hashlib.sha256(json.dumps(R.PROFILS_GELES, sort_keys=True).encode()).hexdigest()
    if own != R.PROFILS_EMPREINTE or R.digest(R.PROFILS_GELES) != own:
        bad.append(f"digest {R.PROFILS_EMPREINTE} vs own {own}")
    if set(R.PROFILS_GELES) != {"bac+2", "bac+3"} or "c2" in R.PROFILS_GELES["bac+2"]:
        bad.append(f"levels {sorted(R.PROFILS_GELES)}: bac + 2 has no criterion 2 (BTS), bac + 3 has three")
    for lvl, crit in R.PROFILS_GELES.items():
        for k, b in crit.items():
            if len(b) != 4 or any(b[i] >= b[i + 1] for i in range(3)):
                bad.append(f"{lvl} {k} not increasing: {b}")
    rng = random.Random(8)
    for _ in range(300):
        xs = [rng.uniform(0, 100) for _ in range(rng.randrange(5, 60))]
        for p in R.CENTILES:
            a, b, n_ = R.percentile(xs, p), own_pct(xs, p), float(np.percentile(xs, p))
            if abs(a - b) > 1e-9 or abs(a - n_) > 1e-9:
                bad.append(f"P{p}: {a} / own {b} / numpy {n_}")
    xs = [float(i) for i in range(4)]
    if R.profiles({"c1": xs}) != {}:
        bad.append("profiles from fewer than 5 formations")
    return not bad, "; ".join(bad[:3]) or "digest, order and percentiles agree"


@check("RG9 ordered pairs: brute force over every pair = the module")
def rg9(c: Ctx):
    import numpy as np
    rng = random.Random(9)
    bad = []
    for trial in range(8):
        n = rng.randrange(20, 120)
        dists = []
        for i in range(n):
            if i % 4 == 0:
                d = [0.0] * 5
                d[rng.randrange(5)] = 1.0
            else:
                raw = [rng.random() ** 4 for _ in range(5)]
                s = sum(raw)
                d = [x / s for x in raw]
            dists.append(d)
        cnt = 0
        for a in range(n):
            for b in range(a + 1, n):
                pab = sum(dists[a][i] * sum(dists[b][:i]) for i in range(5))
                pba = sum(dists[b][i] * sum(dists[a][:i]) for i in range(5))
                cnt += pab >= 0.9 or pba >= 0.9
        want = round(cnt / (n * (n - 1) // 2), 4)
        got = c.R.ordered_pairs(np, dists, chunk=rng.choice((7, 50, 400)))
        if got["paires"] != n * (n - 1) // 2 or abs(got["ordonnees"] - want) > 1e-9:
            bad.append(f"n={n}: {got} vs {want}")
    return not bad, "; ".join(bad[:3]) or "8 crafted sets agree"


@check("RG10 end to end on crafted formations: point mass, floor, own Monte-Carlo")
def rg10(c: Ctx):
    import numpy as np
    R = c.R
    rng = random.Random(10)
    prof = {"bac+3": R.PROFILS_GELES["bac+3"], "bac+2": R.PROFILS_GELES["bac+2"]}
    sp = {}
    for i in range(40):
        t = ("licence", "but")[i % 2]
        s = crafted_spec(R, t, rng)
        for k, x in s.items():                       # every figure own, no range: nothing is drawn
            if isinstance(x, R.Comp):
                s[k] = comp(R, x.v, True)
        s["c3"] = prof["bac+3"]["c3"][0] * (0.5 if i % 5 == 0 else 1.4)
        s["niveau"] = "bac+3"
        sp[f"P{i:02d}"] = s
    # a BTS with a national dropout range: its distribution must follow an own Monte-Carlo
    bts = crafted_spec(R, "bts", rng)
    bts["ab"] = comp(R, 25.0, False, 0.0, 50.0)
    bts["nd"] = comp(R, 20.0, True)
    bts["pp"], bts["es"], bts["ep"] = comp(R, 45.0, True), comp(R, 50.0, True), comp(R, 52.0, False)
    bts["c3"], bts["niveau"] = prof["bac+2"]["c3"][2], "bac+2"
    sp["B0"] = bts
    # a skewed BTS (dropout central 0, drawn 0-50 %): its class at the central values is NOT its most probable class (Codex,
    # PR #181: the nominal class is the most probable one, v3 5)
    sk = crafted_spec(R, "bts", rng)
    sk["ab"], sk["nd"] = comp(R, 0.0, False, 0.0, 50.0), comp(R, 20.0, True)
    sk["pp"], sk["es"], sk["ep"] = comp(R, 58.8, True), comp(R, 61.8, True), comp(R, 55.8, True)
    sk["c3"], sk["niveau"] = 0.1123, "bac+2"
    sp["S0"] = sk
    # a BTS whose only drawn input is a national figure near a class edge: shown alone at ± 15 points, « entre » at ± 25 (v3 4.1)
    wd = crafted_spec(R, "bts", rng)
    wd["ab"], wd["nd"], wd["pp"] = comp(R, 0.0, True), comp(R, 20.0, True), comp(R, 0.0, True)
    wd["ep"], wd["es"] = comp(R, 50.0, True), comp(R, 40.0, False)
    wd["c3"], wd["niveau"] = 0.11, "bac+2"
    sp["W0"] = wd
    res = R.run(np, sp, prof, draws=4000)
    bad = []
    for cod, s in sp.items():
        if res[cod]["nominale"] != own_probable(res[cod]["dist"]):
            bad.append(f"{cod}: nominal class {res[cod]['nominale']} is not the most probable of {res[cod]['dist']}")
        if cod in ("B0", "S0", "W0"):
            continue
        w = R.weights_of(s)
        x = {"c1": own_c1(s["type"], {k: v.v for k, v in s.items() if isinstance(v, R.Comp)}), "c3": s["c3"]}
        if "c2" in w:
            x["c2"] = own_c2({k: (v.v if isinstance(v, R.Comp) else None) for k, v in s.items()})
        want = own_class(x, prof["bac+3"], w)
        floor = x["c3"] < prof["bac+3"]["c3"][0] or ("c2" in x and x["c2"] < prof["bac+3"]["c2"][0])
        if floor:
            want = min(want, 3)
        r = res[cod]
        if r["dist"][want - 1] != 1.0 or r["nominale"] != want or r["plancher"] != floor or r["abaisse"]:
            bad.append(f"{cod}: {r} vs class {want}, floor {floor}")
    # own Monte-Carlo of the BTS (own generator, own formula, own assignment)
    g = random.Random(11)
    counts = [0] * 5
    p2 = prof["bac+2"]
    for _ in range(4000):
        ab = g.uniform(0, 0.5)
        ep = g.uniform(52 - 15, 52 + 15)
        c1 = ab * 20 + (1 - ab) * (0.45 * ep + 0.55 * 50)
        counts[own_class({"c1": c1, "c3": bts["c3"]}, p2, R.W_SANS_C2) - 1] += 1
    mine = [x / 4000 for x in counts]
    got = res["B0"]["dist"]
    if any(abs(a - b) > 0.03 for a, b in zip(mine, got)):
        bad.append(f"BTS distribution {[round(x, 3) for x in got]} vs own {[round(x, 3) for x in mine]}")
    if not any(0 < x < 1 for x in got):
        bad.append(f"BTS distribution does not spread: {got}")
    counts = [0] * 5
    for _ in range(4000):
        ab = g.uniform(0, 0.5)
        counts[own_class({"c1": ab * 20 + (1 - ab) * (0.588 * 55.8 + 0.412 * 61.8), "c3": 0.1123}, p2, R.W_SANS_C2) - 1] += 1
    central = own_class({"c1": 0.588 * 55.8 + 0.412 * 61.8, "c3": 0.1123}, p2, R.W_SANS_C2)
    mine = own_probable(counts)
    if central == mine:
        bad.append("the skewed formation no longer separates the central class from the most probable one")
    if res["S0"]["nominale"] != mine:
        bad.append(f"skewed BTS: nominal {res['S0']['nominale']} vs own most probable {mine} (central class {central})")
    # v3 4.1: the sensitivity to ± 25 points on the same profiles; B0's own Monte-Carlo at that width, the comparison by hand
    res_l = R.run(np, sp, prof, draws=4000, largeur=25.0)
    counts = [0] * 5
    for _ in range(4000):
        ab = g.uniform(0, 0.5)
        ep = g.uniform(52 - 25, 52 + 25)
        counts[own_class({"c1": ab * 20 + (1 - ab) * (0.45 * ep + 0.55 * 50), "c3": bts["c3"]}, p2, R.W_SANS_C2) - 1] += 1
    if any(abs(a / 4000 - b) > 0.03 for a, b in zip(counts, res_l["B0"]["dist"])):
        bad.append(f"BTS at ± 25 points {[round(x, 3) for x in res_l['B0']['dist']]} vs own {[x / 4000 for x in counts]}")
    if "classe" not in own_label(res["W0"]["dist"]) or "entre" not in own_label(res_l["W0"]["dist"]):
        bad.append(f"the width's BTS: {res['W0']['dist']} at ± 15, {res_l['W0']['dist']} at ± 25 (alone, then « entre »)")
    nat = [k for k, s in sp.items() if any(isinstance(x, R.Comp) and not x.as_dict()["propre"] and "bas" not in x.as_dict()
                                           for x in s.values())]
    n_ = len(sp)
    want = {"largeur": 15.0, "largeur_sens": 25.0, "formations": n_, "nationales": len(nat),
            "meme_nominale": round(sum(res_l[k]["nominale"] == res[k]["nominale"] for k in sp) / n_, 4),
            "meme_nominale_nationales": round(sum(res_l[k]["nominale"] == res[k]["nominale"] for k in nat) / len(nat), 4),
            "deux_niveaux": round(sum(abs(res_l[k]["nominale"] - res[k]["nominale"]) >= 2 for k in sp) / n_, 4),
            "entre": round(sum("entre" in own_label(res_l[k]["dist"]) for k in sp) / n_, 4),
            "entre_nominal": round(sum("entre" in own_label(res[k]["dist"]) for k in sp) / n_, 4)}
    got = R.largeur_sens(sp, res, res_l)
    if got != want or nat != ["B0", "W0"]:
        bad.append(f"sensitivity to the width {got} vs own {want} (national: {nat})")
    # the comparison on hand-made results: one class apart, two apart, unchanged, a ranged formation that is not national
    one_hot = lambda k: [1.0 if i == k - 1 else 0.0 for i in range(5)]       # noqa: E731
    hs = {"A": {"x": comp(R, 40.0, False)}, "B": {"x": comp(R, 40.0, False)}, "C": {"x": comp(R, 0.0, False, 0.0, 50.0)},
          "D": {"x": comp(R, 40.0, True)}}
    r15 = {k: {"nominale": n, "dist": one_hot(n)} for k, n in (("A", 2), ("B", 3), ("C", 4), ("D", 5))}
    r25 = {"A": {"nominale": 3, "dist": [0, 0.4, 0.6, 0, 0]}, "B": {"nominale": 1, "dist": one_hot(1)},
           "C": {"nominale": 4, "dist": one_hot(4)}, "D": {"nominale": 5, "dist": one_hot(5)}}
    hand = R.largeur_sens(hs, r15, r25)
    if (hand["nationales"], hand["meme_nominale"], hand["meme_nominale_nationales"], hand["deux_niveaux"], hand["entre"],
            hand["entre_nominal"]) != (2, 0.5, 0.0, 0.25, 0.25, 0.0):
        bad.append(f"sensitivity to the width on hand-made results: {hand}")
    # the floor's measured effect: with an assignment that ignores the veto, a floored formation IS lowered, and said
    keep = R.assign
    R.assign = lambda np_, g, p, t, w, lam=R.LAMBDA: np_.full(len(next(iter(g.values()))), 5, dtype=np_.int8)
    try:
        low = R.run(np, {"P00": sp["P00"]}, prof, draws=50)["P00"]
    finally:
        R.assign = keep
    if not (low["plancher"] and low["abaisse"] and low["dist"][2] == 1.0 and low["nominale"] == 3):
        bad.append(f"floor without the veto: {low}")
    return not bad, "; ".join(bad[:3]) or f"{len(sp) - 3} point masses with the floor; the BTS follows its own Monte-Carlo at ± 15 and ± 25 points"


@check("RG15 stability T3 on the most probable class: own scalar re-derivation (weights, common draws, removal, floor)")
def rg15(c: Ctx):
    import numpy as np
    R = c.R
    rng = random.Random(25)                             # a crafted set whose most probable classes move under the weights
    prof = {"bac+3": R.PROFILS_GELES["bac+3"], "bac+2": R.PROFILS_GELES["bac+2"]}
    sp = {}
    for i in range(6):                                  # licences / BUT with national components (drawn), one low C3 (veto)
        t = ("licence", "but")[i % 2]
        s_ = crafted_spec(R, t, rng, own=False)
        s_["c3"] = prof["bac+3"]["c3"][1 + i % 3] * (0.4 if i == 3 else 1.0)
        s_["niveau"] = "bac+3"
        sp[f"T{i}"] = s_
    sk = crafted_spec(R, "bts", rng)
    sk["ab"], sk["nd"] = comp(R, 0.0, False, 0.0, 50.0), comp(R, 20.0, True)
    sk["pp"], sk["es"], sk["ep"] = comp(R, 58.8, True), comp(R, 61.8, True), comp(R, 55.8, True)
    sk["c3"], sk["niveau"] = 0.1123, "bac+2"
    sp["S0"] = sk
    # a licence, all figures own: C1 high, C2 slightly concordant with b4 (0.2), C3 at b3 = vetoed at b4 only. Nominal class 4
    # (the C3 veto); C3 removed, C1 and C2 outrank b4 (2/3 + 0.2/3 >= 0.67): class 5, unless C3's veto is wrongly kept
    sp["V0"] = {"type": "licence", "pd": comp(R, 90.0), "pm": comp(R, 50.0), "el": comp(R, 75.0), "em": comp(R, 85.0),
                "nd": comp(R, 60.0), "sl": comp(R, 37.51), "sm": comp(R, 37.51), "snd": comp(R, 37.51), "c3": 0.0815,
                "niveau": "bac+3"}
    res = R.run(np, sp, prof, draws=800)
    if res["V0"]["plancher"] or res["V0"]["nominale"] != 4 or own_class({"c1": 78.0, "c2": 37.51}, prof["bac+3"],
                                                                         {"c1": 2 / 3, "c2": 1 / 3}) != 5:
        return False, f"crafted vetoed formation: {res['V0']}"
    W_, M_ = 60, 40
    got = R.t3(np, sp, prof, res, draws=W_, mesure=M_, seed=99)
    # own: the same generators in the same order (weights: seed; criterion draws: seed + 1), every class by the scalar ELECTRE
    from suptracker import robustesse_diagnostics as RD
    gw, gm = np.random.default_rng(99), np.random.default_rng(100)
    same = two = tot = acc = 0
    removed = {}
    for cod in sorted(sp):
        s_ = sp[cod]
        w = R.weights_of(s_)
        keys = list(w)
        p = prof[s_["niveau"]]
        c1, c2 = R.criteria(np, s_, gm, M_)
        xs = [{"c1": float(c1[m]), "c3": s_["c3"], **({"c2": float(c2[m])} if "c2" in w else {})} for m in range(M_)]
        floor = res[cod]["plancher"]

        def mode(ww):
            cnt = [0] * 5
            for x in xs:
                k_ = own_class(x, p, ww)
                cnt[(min(k_, 3) if floor else k_) - 1] += 1
            return own_probable(cnt)

        nom = mode(w)
        acc += int(nom == res[cod]["nominale"])
        conc = RD.concentration(tuple(w.values()), R.CV_T3)
        for row in gw.dirichlet([conc * w[k] for k in keys], W_):
            d = abs(mode(dict(zip(keys, (float(x) for x in row)))) - nom)
            same += d == 0
            two += d >= 2
            tot += 1
        for k in keys:
            rest = {j: w[j] for j in keys if j != k}
            sw = sum(rest.values())
            r_ = removed.setdefault(k, [0, 0])
            r_[0] += int(mode({j: x / sw for j, x in rest.items()}) == nom)
            r_[1] += 1
    want = {"meme_classe": round(same / tot, 4), "deux_classes": round(two / tot, 4),
            "retrait": {k: round(a / b, 4) for k, (a, b) in removed.items()}, "accord_nominale": round(acc / len(sp), 4)}
    bad = [f"{k}: {got.get(k)} vs own {v}" for k, v in want.items() if got.get(k) != v]
    if got.get("tirages") != W_ or got.get("tirages_mesure") != M_:
        bad.append(f"draws {got.get('tirages')}, {got.get('tirages_mesure')}")
    if got.get("critere") != (want["meme_classe"] >= R.T3_SAME and want["deux_classes"] <= R.T3_TWO):
        bad.append("verdict does not follow the figures")
    if want["meme_classe"] in (0.0, 1.0):
        bad.append(f"crafted set does not move under the weights: {want}")
    # the floor holds in T3 too: with every class drawn at 5, a floored formation's reference is « Dans la moyenne »
    keep = R.classes_under
    R.classes_under = lambda np_, g, p, t, ks, ws: np_.full((len(g[ks[0]]), ws.shape[0]), 5, dtype=np_.int8)
    try:
        fl = R.t3(np, {"V0": sp["V0"]}, prof, {"V0": {"plancher": True, "nominale": 3}}, draws=5, mesure=4)
    finally:
        R.classes_under = keep
    if fl.get("accord_nominale") != 1.0 or fl.get("meme_classe") != 1.0:
        bad.append(f"T3 ignores the floor: {fl}")
    return not bad, "; ".join(bad[:4]) or f"{tot} weight draws x {M_} common draws re-derived: {want}"


def crafted_optionality():
    """A crafted ROME 4.0 export and warehouse with a hand-computed optionality (see RG11)."""
    ref = ("code_rome;code_rome_parent;emploi_reglemente\nA1;;N\nA2;;N\nA3;;O\nA4;A7;N\nA5;;N\nA6;;N\nA7;;N\n")
    mob = ("code_rome;code_rome_cible\nA1;A1\nA1;A2\nA1;A3\nA1;A4\nA1;A5\nA1;A6\n")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("unix_referentiel_code_rome_v999_utf8.csv", ref)
        z.writestr("unix_rubrique_mobilite_v999_utf8.csv", mob)
    con = duckdb.connect()
    con.execute("CREATE SCHEMA core")
    con.execute("CREATE TABLE core.nomen_rome_fap2009 (rome VARCHAR, fap2009 VARCHAR)")
    con.execute("INSERT INTO core.nomen_rome_fap2009 VALUES ('A1','X0Z10'),('A2','Y1Z20'),('A3','Z2Z30'),('A5','W3Z40'),"
                "('A6','X0Z11'),('A7','T5Z10')")
    con.execute("CREATE TABLE core.m2030_famille (fap87 VARCHAR, membres VARCHAR, emploi_2019 DOUBLE)")
    con.execute("INSERT INTO core.m2030_famille VALUES ('X0Z','X0Z',100),('Y1Z','Y1Z',200),('Z2Z','Z2Z',300),"
                "('V9Z','V9Z,W3Z',400),('U8Z','U8Z',NULL),('T5Z','T5Z',0)")
    con.execute("CREATE TABLE core.salaire_pcs (pcs VARCHAR, secteur VARCHAR, moyenne DOUBLE, eqtp DOUBLE)")
    con.execute("INSERT INTO core.salaire_pcs VALUES ('P1','prive',2000,10),('P2','prive',3000,10),('P3B','prive',4000,30),"
                "('X9','prive',1000,50),('P1','public',9000,1000),('P4','prive',NULL,10)")
    con.execute("CREATE TABLE core.salaire_pcs_split (pcs2003 VARCHAR, pcs VARCHAR)")
    con.execute("INSERT INTO core.salaire_pcs_split VALUES ('P3A','P3B'),('P3A','P3C')")
    con.execute("CREATE TABLE core.salaire_fap_pcs (fap2009 VARCHAR, pcs VARCHAR)")
    con.execute("INSERT INTO core.salaire_fap_pcs VALUES ('Y1Z20','p1'),('W3Z40','P2'),('W3Z41','p3a'),('Z2Z30','P2'),"
                "('X0Z10','P3B')")
    con.execute("CREATE TABLE core.onisep_metier_rome (met_id VARCHAR, rome VARCHAR)")
    con.execute("INSERT INTO core.onisep_metier_rome VALUES ('M1','A1'),('M2','A2'),('M3','Q9')")
    con.execute("CREATE TABLE core.nomen_metier_rome_titre (met_id VARCHAR, rome VARCHAR)")
    con.execute("INSERT INTO core.nomen_metier_rome_titre VALUES ('M4','A5'),('M1','A6'),('M5','A5'),('M5','A1')")
    return con, buf.getvalue()


@check("RG11 optionality by hand on a crafted export: regulated out, own families out, parent, groups, splits")
def rg11(c: Ctx):
    con, raw = crafted_optionality()
    tmp = Path(__import__("tempfile").mkdtemp()) / "rome.zip"
    tmp.write_bytes(raw)
    got = c.R.optionality(con, tmp)
    # national mean (private, with a salary and a headcount): (2000x10 + 3000x10 + 4000x30 + 1000x50) / 100 = 2200
    # reachable from M1 (A1): A2 -> Y1Z; A4 through its parent A7 -> T5Z (no salary: counted, adds nothing); A5 -> W3Z, grouped
    # in V9Z; A3 regulated (Z2Z) out; A6 -> X0Z = own, out
    # w(Y1Z) = 2000 / 2200 (P1); w(V9Z) = (3000x10 + 4000x30) / 40 / 2200 (P2, then P3A split into P3B; P3C has no salary)
    o1 = 200 / 1000 * 2000 / 2200 + 400 / 1000 * (3000 * 10 + 4000 * 30) / 40 / 2200
    want = {"M1": {"o": round(o1, 6), "familles": 3, "cibles": 5, "reglementees": 1, "sans_salaire": 1},
            "M2": {"o": 0.0, "familles": 0, "cibles": 0, "reglementees": 0, "sans_salaire": 0},
            "M4": {"o": 0.0, "familles": 0, "cibles": 0, "reglementees": 0, "sans_salaire": 0},
            # M5, linked by name only, keeps BOTH its codes A5 and A1 (Codex, PR #181: MET.942 kept one of H3402/H3403): own
            # families V9Z (A5) and X0Z (A1); targets of A1 minus its own codes: A2, A3 (regulated), A4 (parent A7), A6 (X0Z,
            # own) -> Y1Z and T5Z (no salary)
            "M5": {"o": round(200 / 1000 * 2000 / 2200, 6), "familles": 2, "cibles": 4, "reglementees": 1, "sans_salaire": 1}}
    bad = []
    if got != want:
        bad.append(f"optionality {got} vs {want}")
    fo = c.R.formation_o({"M1": 2.0, "M2": 1.0, "MX": 5.0}, want)
    if fo is None or abs(fo - (2 * o1 + 0) / 3) > 1e-6:
        bad.append(f"formation O {fo} vs {(2 * o1) / 3}")
    if c.R.formation_o({"MX": 1.0}, want) is not None:
        bad.append("a formation without a scored job gets an O")
    return not bad, "; ".join(bad) or f"O(M1) = {o1:.6f} by hand"


def crafted_stored(R) -> dict:
    return {
        "version": R.VERSION, "tirages": R.N_DRAWS, "graine": R.SEED, "formations": 1234, "avec_classe": 567,
        "raisons": {"aucun_chiffre": 300, "chiffres_nationaux": 200, "inserjeunes_masque": 100, "non_rattachee": 67},
        "parts": {"tres_exposee": 0.105, "plus_exposee": 0.048, "moyenne": 0.056, "robuste": 0.084, "tres_robuste": 0.016},
        "entre": 0.691, "plancher": 87, "plancher_abaisse": 0, "sensibilite_affichage": {"0.6": 0.48, "0.7": 0.309, "0.8": 0.25},
        "sensibilite_largeur": {"largeur": 15.0, "largeur_sens": 25.0, "formations": 5678, "nationales": 4321,
                                "meme_nominale": 0.873, "meme_nominale_nationales": 0.712, "deux_niveaux": 0.019, "entre": 0.744,
                                "entre_nominal": 0.691},
        "correlations": {"c1_c2": 0.45, "c1_c3": 0.43, "c2_c3": 0.55}, "fusion": [],
        "paires": {"paires": 160461, "ordonnees": 0.167},
        "t3": {"tirages": 5000, "tirages_mesure": 500, "meme_classe": 0.853, "deux_classes": 0.0, "critere": False,
               "retrait": {"c1": 0.64}, "statut": "exploratoire"},
        "base_bts_millesimes": ["cumul 2023-2024"],
        "profils": R.PROFILS_GELES, "profils_geles": True, "profils_empreinte": R.PROFILS_EMPREINTE,
        "croise": {"robuste|moyenne": 12, "entre|tres_robuste": 3, "tres_exposee|tres_exposee": 41},
        "ecarts": [k for k, _ in R.ECARTS],
    }


def page_text(h: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", " ", h))


@check("RG12 method page: gaps, reasons and figures printed as stored, plain words")
def rg12(c: Ctx):
    R, MR = c.R, c.MR
    keep = R.stored
    try:
        return _rg12(R, MR)
    finally:
        R.stored = keep                                  # RG13 reads the real stored figures afterwards


def _rg12(R, MR):
    st = crafted_stored(R)
    bad = []
    R.stored = lambda con=None: st
    h = MR.regle38_html()
    t = re.sub(r"\s+", " ", page_text(h))
    for k, sentence in R.ECARTS:
        if re.sub(r"\s+", " ", sentence) not in t:
            bad.append(f"gap {k} not printed")
    for k in st["raisons"]:
        if k not in MR.R38_RAISONS or MR.R38_RAISONS[k] not in t:
            bad.append(f"reason {k} not printed")
    for want in (MR.nb(1234), MR.nb(567), MR.pct(st["entre"]), MR.nb(st["plancher"]), MR.pct(st["paires"]["ordonnees"]),
                 MR.pct(st["t3"]["meme_classe"]), MR.fr(0.45), MR.fr(0.55), MR.pct(0.48), MR.nb(10_000), MR.nb(5_000), "bac + 2",
                 "bac + 3", R.PROFILS_EMPREINTE, "Elle ne change aucun niveau affiché", "ce plancher ne change le niveau d'aucune",
                 "leur niveau le plus probable", MR.nb(500), "le millésime « cumul 2023-2024 »", "Avec ± 25 points",
                 "tiré à ± 15 points", MR.nb(4321), MR.pct(0.873), MR.pct(0.712), MR.pct(0.019), MR.pct(0.744)):
        if re.sub(r"[\s\u202f\xa0]", "", want) not in re.sub(r"[\s\u202f\xa0]", "", t):
            bad.append(f"missing {want!r}")
    if "bac+2" in t or "bac+3" in t:
        bad.append("an exit level written « bac+2 »")
    if re.search(r"chances?\b|probabilité d'admission|bac\+", t, re.I):
        bad.append("a chance or a raw label in the text")
    if re.search(r"\b(c1|c2|c3|r38|regle38|ELECTRE)\b", t):
        bad.append("a raw code in the text")
    prose = " ".join(page_text(x) for x in re.findall(r"<(?:p|li)>(.*?)</(?:p|li)>", h, re.S))
    for sen in re.split(r"(?<=[.:;])\s+", re.sub(r"\s+", " ", prose)):
        if len(sen.split()) > 30 and "SHA-256" not in sen:
            bad.append(f"sentence of {len(sen.split())} words: {sen[:60]}…")
    lg = dict(st["sensibilite_largeur"], nationales=5678)
    R.stored = lambda con=None: dict(st, sensibilite_largeur=lg)
    t2 = re.sub(r"\s+", " ", page_text(MR.regle38_html()))
    if "toutes les formations classées en ont au moins un" not in t2 or MR.pct(0.712) in t2:
        bad.append("every formation with a national figure: not said, or the duplicate share printed")
    if "Test exploratoire" not in t or "Le test qui compte sera refait" not in t:
        bad.append("an exploratory T3 is not said exploratory (v6 4)")
    conf = dict(st["t3"], statut="confirmatoire", meme_classe=0.931, millesimes=["cumul 2024-2025"], promos=["2024"])
    R.stored = lambda con=None: dict(st, t3_confirmatoire=conf, t3_statut="confirmatoire")
    t3c = re.sub(r"\s+", " ", page_text(MR.regle38_html()))
    for want in ("celui que le pré-enregistrement 6 prévoyait", "cumul 2024-2025", "Test exploratoire, gardé",
                 MR.pct(0.931), MR.pct(st["t3"]["meme_classe"])):
        if re.sub(r"[\s\u202f\xa0]", "", want) not in re.sub(r"[\s\u202f\xa0]", "", t3c):
            bad.append(f"confirmatory T3: missing {want!r} (both measures are published, v6 4)")
    if "Le test qui compte sera refait" in t3c or t3c.index("Test confirmatoire") > t3c.index("Test exploratoire"):
        bad.append("confirmatory T3: still announced as to come, or printed after the exploratory one")
    R.stored = lambda con=None: dict(st, plancher_abaisse=4)
    if "abaisse le niveau de 4 d'entre elles" not in page_text(MR.regle38_html()):
        bad.append("the floor's measured effect is not printed")
    for label in ("Niveau de sortie", "Critère", "Profils b1 à b4", "Niveau affiché aujourd'hui"):
        if f'data-label="{label}"' not in h.replace("&#x27;", "'"):
            bad.append(f"stacked table without data-label {label!r}")
    try:
        R.stored = lambda con=None: dict(st, raisons={"inconnue": 3})
        MR.regle38_html()
        bad.append("an unknown reason is printed without its sentence")
    except ValueError:
        pass
    for empty in (None, {"version": R.VERSION, "absent": ["insersup"]}, dict(st, avec_classe=0)):
        R.stored = lambda con=None, e=empty: e
        if MR.regle38_html():
            bad.append(f"printed without stored figures: {str(empty)[:40]}")
    return not bad, "; ".join(bad[:5]) or "every gap, reason and figure printed"


@check("RG13 real data: stored figures coherent, every class and criterion re-derived")
def rg13(c: Ctx):
    if not c.real:
        return True, "skipped (crafted mode)"
    from suptracker import config
    R = c.R
    st, det = R.stored(), R.stored_detail()
    if not st or not det:
        return False, "no stored shadow figures (run the data workflow)"
    if st.get("absent"):
        return False, f"inputs absent: {st['absent']}"
    F, J = det["formations_detail"], det["metiers_detail"]
    bad = []
    if st["version"] != R.VERSION or st["tirages"] != R.N_DRAWS or st["avec_classe"] != len(F):
        bad.append(f"version {st['version']}, draws {st['tirages']}, {st['avec_classe']} vs {len(F)} detailed")
    if st["profils"] != R.PROFILS_GELES or st["profils_empreinte"] != R.PROFILS_EMPREINTE or not st["profils_geles"]:
        bad.append("classified with other profiles than the frozen ones")
    if abs(sum(st["parts"].values()) + st["entre"] - 1) > 2e-3:
        bad.append(f"parts + entre = {sum(st['parts'].values()) + st['entre']}")
    if sum(st["raisons"].values()) + st["avec_classe"] > st["formations"]:
        bad.append("more reasons and classes than formations")
    if st["fusion"]:
        bad.append(f"criteria to merge {st['fusion']}: the fusion rule of v3 4.3 is not implemented")
    if st["ecarts"] != [k for k, _ in R.ECARTS]:
        bad.append("gaps stored differ from the module's")
    for t3 in (x for x in (st.get("t3"), st.get("t3_confirmatoire")) if x):
        if t3.get("critere") != (t3["meme_classe"] >= R.T3_SAME and t3["deux_classes"] <= R.T3_TWO):
            bad.append(f"{t3.get('statut')} T3 verdict does not follow its figures")
        if t3.get("tirages_mesure") != R.N_T3_MESURE or t3.get("tirages") != R.N_T3:
            bad.append(f"T3 draws {t3.get('tirages')} x {t3.get('tirages_mesure')}")
    lg = st.get("sensibilite_largeur") or {}
    nat = [k for k, d in F.items() if any(not x["propre"] and "bas" not in x for x in d["composantes"].values())]
    if [k for k, d in F.items() if d.get("nationale")] != nat:
        bad.append("national flags differ from the stored components")
    if F and nat:
        n_ = len(F)
        nom = {k: CLASSES.index(d["nominale"]) for k, d in F.items()}
        lar = {k: CLASSES.index(d.get("nominale_large", "")) if d.get("nominale_large") in CLASSES else -9 for k, d in F.items()}
        want = {"largeur": R.LARGEUR, "largeur_sens": 25.0, "formations": n_, "nationales": len(nat),
                "meme_nominale": round(sum(lar[k] == nom[k] for k in F) / n_, 4),
                "meme_nominale_nationales": round(sum(lar[k] == nom[k] for k in nat) / len(nat), 4),
                "deux_niveaux": round(sum(abs(lar[k] - nom[k]) >= 2 for k in F) / n_, 4),
                "entre": round(sum("entre" in own_label(d["dist_large"]) for d in F.values()) / n_, 4),
                "entre_nominal": round(sum("entre" in own_label(d["dist"]) for d in F.values()) / n_, 4)}
        if lg != want:
            bad.append(f"sensitivity to the width {lg} vs re-derived {want}")
        if any(CLASSES[own_probable(d["dist_large"]) - 1] != d["nominale_large"] for d in F.values()):
            bad.append("a ± 25 nominal class is not the most probable of its distribution")
        if any(d["dist_large"] != d["dist"] for k, d in F.items() if k not in nat and not any(
                "bas" in x for x in d["composantes"].values())):
            bad.append("a formation with nothing drawn moves with the width")
        if not any(d["dist_large"] != d["dist"] for k, d in F.items() if k in nat):
            bad.append("no national formation moves with the width")
    if sum(st["croise"].values()) > len(F):
        bad.append("cross-table counts more formations than classified")
    mism = []
    c1x = c2x = c3x = 0
    shown = {c_: 0 for c_ in CLASSES}
    entre = 0
    for cod, d in F.items():
        prof = R.PROFILS_GELES[d["niveau"]]
        cr = d["criteres"]
        w = R.W if "c2" in cr else R.W_SANS_C2
        if abs(sum(d["dist"]) - 1) > 2e-3:
            bad.append(f"{cod}: distribution sums to {sum(d['dist'])}")
        mine = own_class(cr, prof, w)
        if cr["c3"] < prof["c3"][0] and not d["plancher"]:
            bad.append(f"{cod}: C3 under b1 without the floor")
        if d["plancher"]:
            mine = min(mine, 3)
        if max(d["dist"]) == 1.0 and CLASSES[mine - 1] != d["nominale"]:     # nothing drawn: the scalar ELECTRE's class
            mism.append(cod)
        if CLASSES[own_probable(d["dist"]) - 1] != d["nominale"]:          # v3 5: the nominal class is the most probable
            bad.append(f"{cod}: nominal {d['nominale']} is not the most probable of {d['dist']}")
        lab = own_label(d["dist"])
        if {k: v for k, v in d.items() if k in ("classe", "entre")} != lab:
            bad.append(f"{cod}: shown {d.get('classe') or d.get('entre')} vs own {lab}")
        if "classe" in lab:
            shown[lab["classe"]] += 1
        else:
            entre += 1
        v = {k: x["v"] for k, x in d["composantes"].items()}
        if abs(own_c1(d["type"], v) - cr["c1"]) > 0.02:
            c1x += 1
        if d["type"] == "licence" and "c2" in cr and abs(own_c2(v) - cr["c2"]) > 0.05:
            c2x += 1
        om = d["metiers"]
        tot = sum(wt for j, wt in om if j in J)
        if tot and abs(sum(wt * J[j]["o"] for j, wt in om if j in J) / tot - cr["c3"]) > 1e-4:
            c3x += 1
    if mism:
        bad.append(f"{len(mism)} nominal classes differ from the scalar ELECTRE ({mism[:3]})")
    if c1x or c2x or c3x:
        bad.append(f"criteria re-derived from components differ: C1 {c1x}, C2 {c2x}, C3 {c3x}")
    n = len(F)
    if any(abs(shown[k] / n - st["parts"][k]) > 1e-3 for k in CLASSES) or abs(entre / n - st["entre"]) > 1e-3:
        bad.append("parts differ from the detail's labels")
    # a sample re-read from the warehouse with own SQL: the BTS's continuation share and the licence's success rate
    import os
    con = duckdb.connect(os.environ.get("SUPTRACKER_DB", str(config.DB_PATH)), read_only=True)
    sess = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
    rd = random.Random(13)
    bts = [k for k, d in F.items() if d["type"] == "bts"]
    for cod in rd.sample(bts, min(40, len(bts))):
        rows = con.execute("""SELECT i.part_poursuite, l.ij_source FROM core.bts_insertion_link l JOIN core.inserjeunes_bts i
                              ON i.source = l.ij_source AND i.uai = l.uai AND i.libelle_formation = l.ij_libelle
                              WHERE l.cod_aff_form = ? AND l.session = ? AND l.status = 'ok'""", [cod, sess]).fetchall()
        pick_ = [r for r in rows if r[1] == "lycee"] or [r for r in rows if r[1] == "apprentissage"]
        if len(pick_) != 1 or abs(pick_[0][0] - F[cod]["composantes"]["pp"]["v"]) > 1e-3:
            bad.append(f"BTS {cod}: continuation {F[cod]['composantes']['pp']['v']} vs warehouse {pick_}")
    lic = [k for k, d in F.items() if d["type"] == "licence" and d["composantes"]["pd"]["propre"]]
    for cod in rd.sample(lic, min(40, len(lic))):
        r = con.execute("""SELECT s.taux FROM core.licence_success_link l JOIN core.licence_success s
                           ON s.etab = l.etab AND s.discipline = l.discipline AND s.kind = 'reussite34'
                           WHERE l.cod_aff_form = ? AND l.session = ?""", [cod, sess]).fetchall()
        if len(r) != 1 or abs(r[0][0] - F[cod]["composantes"]["pd"]["v"]) > 1e-3:
            bad.append(f"licence {cod}: success {F[cod]['composantes']['pd']['v']} vs warehouse {r}")
    mill = [a for (a,) in con.execute("SELECT DISTINCT annee FROM core.inserjeunes_bts WHERE annee IS NOT NULL ORDER BY 1").fetchall()]
    if st.get("base_bts_millesimes") != mill:
        bad.append(f"BTS base vintages {st.get('base_bts_millesimes')} vs warehouse {mill}")
    con.close()
    return not bad, "; ".join(bad[:5]) or f"{n} formations, {len(J)} jobs re-derived"


@check("RG16 v6: the T3 is confirmatory only on insertion data newer than the deposit, with its own seed")
def rg16(c: Ctx):
    R, bad = c.R, []
    cases = [((["cumul 2023-2024"], ["2022", "2023", "2024"]), "exploratoire"),
             ((["cumul 2023-2024"], ["2024"]), "exploratoire"),
             ((["cumul 2023-2024"], []), "exploratoire"),
             ((["cumul 2024-2025"], ["2024"]), "confirmatoire"),
             ((["cumul 2023-2024", "cumul 2024-2025"], ["2024"]), "confirmatoire"),
             ((["cumul 2023-2024"], ["2022", "2025"]), "confirmatoire"),
             ((["cumul 2023-2024"], ["promo 2025"]), "confirmatoire"),
             (([], ["2024"]), "exploratoire"),            # missing data are not new data (Codex, PR #194)
             ((["cumul 2022-2023"], ["2024"]), "exploratoire"),   # an older vintage is not new either
             ((["Inserjeunes"], []), "exploratoire"),     # a label without a year
             ((["cumul 2022-2023", "cumul 2024-2025"], []), "confirmatoire"),
             (([], [2025]), "confirmatoire")]
    for (ij, promos), want in cases:
        got = R.t3_statut(ij, promos)
        if got != want:
            bad.append(f"t3_statut({ij}, {promos}) = {got}, want {want}")
    # v6 4: the exploratory measure stays published; the FIRST confirmatory one is kept, never redrawn (Codex, PR #194)
    calls = []

    def calc(seed):
        calls.append(seed)
        return {"meme_classe": seed / 10_000, "critere": False}
    V = R.VERSION
    e_ = {"meme_classe": 0.9178, "statut": "exploratoire"}
    c_ = {"meme_classe": 0.95, "statut": "confirmatoire", "millesimes": ["cumul 2024-2025"]}
    blocs = [("exploratoire", None, None, ({"meme_classe": R.SEED / 10_000, "critere": False, "statut": "exploratoire"}, None),
              [R.SEED]),
             ("confirmatoire", {"version": V, "t3": e_}, None,
              (e_, {"meme_classe": R.SEED_T3_CONF / 10_000, "critere": False, "statut": "confirmatoire"}), [R.SEED_T3_CONF]),
             ("confirmatoire", {"version": V, "t3": e_, "t3_confirmatoire": c_}, None, (e_, c_), []),
             ("exploratoire", {"version": V, "t3": e_, "t3_confirmatoire": c_}, None,
              ({"meme_classe": R.SEED / 10_000, "critere": False, "statut": "exploratoire"}, c_), [R.SEED]),
             ("confirmatoire", {"version": "rm0", "t3": e_, "t3_confirmatoire": c_}, None,
              (None, {"meme_classe": R.SEED_T3_CONF / 10_000, "critere": False, "statut": "confirmatoire"}), [R.SEED_T3_CONF])]
    for statut, prev, _, want, seeds in blocs:
        calls.clear()
        got = R.t3_blocs(statut, prev, calc)
        if got != want or calls != seeds:
            bad.append(f"t3_blocs({statut}, {str(prev)[:50]}) = {got} with seeds {calls}, want {want} with {seeds}")
    comp = c.src["r38"].split("\ndef compute(", 1)[-1].split("\ndef ", 1)[0]
    if "t3_blocs(statut, prev," not in comp or '"t3": t3x, "t3_confirmatoire": t3c' not in comp:
        bad.append("compute does not store both T3 measures through t3_blocs")
    bld = c.src["r38"].split("\ndef build(", 1)[-1].split("\ndef ", 1)[0]
    if "prev=previous(textes)" not in bld:
        bad.append("the build does not hand the previous stored block to compute")
    if R.SEED_T3_CONF == R.SEED:
        bad.append("the confirmatory seed is the exploratory one")
    if c.real:
        from suptracker import config
        con = duckdb.connect(__import__("os").environ.get("SUPTRACKER_DB", str(config.DB_PATH)), read_only=True)
        try:
            want = R.t3_statut([a for (a,) in con.execute("SELECT DISTINCT annee FROM core.inserjeunes_bts "
                                                           "WHERE annee IS NOT NULL").fetchall()],
                               [p for (p,) in con.execute("SELECT DISTINCT promo FROM core.insersup").fetchall()])
        finally:
            con.close()
        st = R.stored() or {}
        if st.get("t3_statut") != want:
            bad.append(f"stored T3 status {st.get('t3_statut')} vs {want} on the warehouse")
        if want == "exploratoire" and (st.get("t3") or {}).get("statut") != "exploratoire":
            bad.append("an exploratory warehouse without its exploratory T3")
        if want == "confirmatoire" and (st.get("t3_confirmatoire") or {}).get("statut") != "confirmatoire":
            bad.append("a confirmatory warehouse without its confirmatory T3")
    return not bad, "; ".join(bad) or f"{len(cases)} cases; seed {R.SEED_T3_CONF} when confirmatory"


MUTANTS = [  # (file, name, old, new, checks expected to catch it)
    ("r38", "lambda 0.60", "LAMBDA = 0.67", "LAMBDA = 0.60", {"RG2", "RG5", "RG10"}),
    ("r38", "weight of C1 0.55", 'W = {"c1": 0.50, "c2": 0.25', 'W = {"c1": 0.55, "c2": 0.20', {"RG2"}),
    ("r38", "outer quarter 75 %", "        return 87.5, 75.0, 100.0", "        return 75.0, 75.0, 100.0", {"RG3"}),
    ("r38", "optimistic order", "    for h in (3, 2, 1, 0):\n        s = credibility", "    for h in (0, 1, 2, 3):\n        s = credibility",
     {"RG5", "RG10"}),
    ("r38", "no discordance", "        sigma = sigma * f\n", "        sigma = sigma * 1\n", {"RG5"}),
    ("r38", "q not halved", "            q = p / 2\n", "            q = p\n", {"RG4", "RG5"}),
    ("r38", "veto of b1 = b1", "v = (b[1] - b[0]) if h == 0", "v = b[0] if h == 0", {"RG4", "RG5"}),
    ("r38", "alone above 70 % only", "    if dist[best] >= seuil:", "    if dist[best] > seuil:", {"RG6"}),
    ("r38", "non-graduates by continuation", "c1 = pd * (pm * em + (1 - pm) * el) + (1 - pd) * nd",
     "c1 = pd * (pm * em + (1 - pm) * el) + (1 - pm) * nd", {"RG7", "RG10"}),
    ("r38", "BTS dropout ignored", "return ab * nd + (1 - ab) * (pp * ep + (1 - pp) * es), None",
     "return (pp * ep + (1 - pp) * es), None", {"RG7", "RG10"}),
    ("r38", "one of several Inserjeunes rows", "    if len(rows) != 1:  ", "    if not rows:  ", {"RG7"}),
    ("r38", "national width halved", "largeur * unit / 100), min(unit, self.v + largeur * unit / 100)",
     "largeur * unit / 200), min(unit, self.v + largeur * unit / 200)", {"RG7"}),
    ("r38", "profile moved", '"c1": [33.501195,', '"c1": [33.6,', {"RG8"}),
    ("r38", "one direction only", "(((above >= seuil) | (under >= seuil)) & mask)", "((above >= seuil) & mask)", {"RG9"}),
    ("r38", "floor never flagged", "        floor = bool(low.mean() > PLANCHER)", "        floor = False", {"RG10"}),
    ("r38", "floor effect not measured", "lowered = floor and bool((cls > 3).any())", "lowered = floor", {"RG10"}),
    ("r38", "regulated sheets reachable", "        ok = cibles - regl\n", "        ok = cibles\n", {"RG11"}),
    ("r38", "own families reachable", "- own if ok else set()", "if ok else set()", {"RG11"}),
    ("r38", "no parent sheet", 'parent = {k: (r.get("code_rome_parent") or k)', 'parent = {k: (k or r.get("code_rome_parent"))',
     {"RG11"}),
    ("r38", "public salaries", "WHERE secteur = 'prive' AND", "WHERE", {"RG11"}),
    ("r38", "T3 reference at one draw", "        nom = int(mode(np.array([[w[k] for k in keys]]))[0])",
     "        nom = int(classes_under(np, {k: v[:1] for k, v in g.items()}, p, t, keys, np.array([[w[k] for k in keys]]))[0][0])",
     {"RG15"}),
    ("r38", "T3 removal keeps the veto", "mode(np.array([[w[j] / sw for j in rest]]), rest)",
     "mode(np.array([[0.0 if j == k else w[j] / sw for j in keys]]))", {"RG15"}),
    ("r38", "T3 without the floor", "            if floor:\n                cl = np.minimum(cl, 3)", "            if False:\n                cl = np.minimum(cl, 3)",
     {"RG15"}),
    ("r38", "a name-linked job keeps one code", "            if mid not in primary:", "            if mid not in romes:", {"RG11"}),
    ("r38", "nominal class at the central values", "        nom = probable(dist)  ",
     "        nom = min(int(assign(np, {k: v[:1] * 0 + float(criteria(np, s, None, 0)[0][0]) if k == 'c1' else v[:1] "
     "for k, v in g.items()}, p, t, w)[0]), 3 if floor else 5)  ", {"RG10"}),
    ("r38", "wider run at ± 15 points", "res_l = run(np, sp, prof, draws, largeur=LARGEUR_SENS)",
     "res_l = run(np, sp, prof, draws, largeur=LARGEUR)", {"RG1"}),
    ("r38", "wider « entre » read at ± 15", '"entre": share(cods, lambda c: "classe" not in label(res_l[c]["dist"]))',
     '"entre": share(cods, lambda c: "classe" not in label(res[c]["dist"]))', {"RG10"}),
    ("r38", "a published range counted national", "not c.own and c.lo is None for c in s.values()",
     "not c.own for c in s.values()", {"RG10"}),
    ("r38", "two classes counted from one", "abs(res_l[c][\"nominale\"] - res[c][\"nominale\"]) >= 2)",
     "abs(res_l[c][\"nominale\"] - res[c][\"nominale\"]) >= 1)", {"RG10"}),
    ("mr", "width sensitivity not printed", "Part des formations dont le niveau serait donné seul : {seuils}.</p>\n{largeur}",
     "Part des formations dont le niveau serait donné seul : {seuils}.</p>\n", {"RG12"}),
    ("mr", "gaps not printed", "<ul>{ecarts}</ul>", "<ul></ul>", {"RG12"}),
    ("mr", "T3 status never said", "<p>{tete} Avec", "<p>Avec", {"RG12"}),
    ("mr", "exploratory T3 dropped once confirmatory", '((r.get("t3_confirmatoire"), True), (r.get("t3"), False))',
     '((r.get("t3_confirmatoire"), True),)', {"RG12"}),
    ("r38", "weights back to 2/3 and 1/3", 'W_SANS_C2 = {"c1": 0.50, "c3": 0.50}', 'W_SANS_C2 = {"c1": 2 / 3, "c3": 1 / 3}',
     {"RG2"}),
    ("r38", "T3 never confirmatory", '    return "confirmatoire" if new else "exploratoire"', '    return "exploratoire"', {"RG16"}),
    ("r38", "InserSup class ignored", "or (bool(years) and max(years) > DEPOT_INSERSUP)", "or False", {"RG16"}),
    ("r38", "confirmatory T3 on seed 2027", "        r = calc(SEED_T3_CONF)", "        r = calc(SEED)", {"RG16"}),
    ("r38", "any other vintage is new", "(bool(ij) and max(ij) > depot_ij)",
     "(tuple(sorted(set(inserjeunes))) != DEPOT_INSERJEUNES)", {"RG16"}),
    ("r38", "first confirmatory T3 redrawn", "    elif conf is None:\n        r = calc(SEED_T3_CONF)",
     "    else:\n        r = calc(SEED_T3_CONF)", {"RG16"}),
    ("r38", "exploratory T3 dropped", '    exp = exp if (exp or {}).get("statut") == "exploratoire" else None', "    exp = None",
     {"RG16"}),
    ("r38", "previous block not read", "prev=previous(textes))", "prev=None)", {"RG16"}),
    ("mr", "BTS vintage not said", "    mill = r.get(\"base_bts_millesimes\") or []", "    mill = []", {"RG12"}),
    ("mr", "raw exit level", "esc(lvl.replace('+', ' + '))", "esc(lvl)", {"RG12"}),
    ("build", "rule before poursuite", "        pou = (poursuite.find_sources()",
     "        robustesse_regle38.build(con, rapports.textes_path(db_path), outlets, x)\n        pou = (poursuite.find_sources()",
     {"RG1"}),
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


@check("RG14 mutation test: every seeded bug is caught")
def rg14(c: Ctx):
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
