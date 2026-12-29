"""Red team of pre-registrations v62 and v63: a formation reads one of three messages or a silence (docs/robustesse/preenregistrement-v62.md).

    python scripts/redteam_robustesse_messages.py [--real] [--checks MS1,MS3]

The rule is written a second time here, from the frozen text alone: own places (bisection), own draws (Gamma variables, another
law's route and another seed), own readings, own outlets (the stored `debouches_v62`). Nothing of robustesse_message is reused.

  MS1 crafted warehouse: the four conditions, the two causes of `pas_net`, the OECD flag, against the second writing of the rule
  MS2 step A: licence, L.AS, family link, fewer than 3 DISTINCT scored jobs outside the closed list; borrowed blocks; a diploma's
      message copied by its offers; no score, no message
  MS3 the screens: no five-level word in the lists' payload nor on a formation's page; two answers per job on the frozen cuts
  MS4 test A and test B on crafted data: every branch of the verdicts, clusters by Dares domain, never by formation
  MS5 the frozen file: its digest, its 23 mixes, the past gap printed beside any later verdict
  MS6 real: every stored message re-derived; the counts of the pre-registration
  MS7 real: a clear message only where it is allowed, true in each clause and in each of the six readings; one message per title
  MS8 real: a second seed; the build alarms stored; the published re-runs measured a second time; an offer's message is its diploma's
  MS9 mutation test: each seeded defect is caught
  MS10 the card, cut from app.js and run in Node: the four states word for word, the fixed lines exactly when they are due
  MS11 the words: 30 a sentence, none banned, no old level word, hostile strings escaped; the method page says what is unknown
  MS12 Mes vœux: muted text beside the zone, no colour nor gauge, never merged nor sorted
  MS13 the search: nothing on a card, no filter, no sort; an old link opens, its robustesse filter ignored
  MS15 crafted: the published re-runs and every build alarm against the second writing; what the owner is told
  MS14 a job keeps its five levels under « Sa place parmi les métiers »; a formation lists every job of its diploma
"""
from __future__ import annotations

import argparse
import bisect
import hashlib
import html
import importlib.util
import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import duckdb  # noqa: E402
import numpy as np  # noqa: E402

import redteam_robustesse as RB  # noqa: E402  (top, node, the page's helpers)

PKG = ROOT / "suptracker"
SRC = {"rm": PKG / "robustesse_message.py", "rd": PKG / "robustesse_diagnostics.py", "rf": PKG / "robustesse_formation.py",
       "t": ROOT / "scripts" / "messages_v62.py", "js": PKG / "static" / "app.js", "mr": PKG / "methode_robustesse.py"}
DB = ROOT / "data" / "suptracker.duckdb"
NETS = ("favorable", "regarder")
# the counts of v62, 2.5, are those of ONE set of data: its digest (own formations, their step A inputs, their jobs' measures). Other data,
# other counts: test A judges the moves, never this red team
DONNEES_V62 = "f378d37456dbb439db66ade21b6c3e7ae30d7e16817af206e72b740406923a71"
ATTENDU = {"favorable": 598, "regarder": 1562, "milieu": 136, "partage": 3219, "masters": 3521, "apres_etudes": 2624, "peu_de_metiers": 1618}
CINQ = ("tres_robuste", "robuste", "moyenne", "plus_exposee", "tres_exposee")
# the frozen numbers of v62, typed here on purpose: a constant moved in the code must be seen
PART, SEUIL, POIDS, DEM, BORNES = 0.30, 0.80, (0.35, 0.25), (0.50, 0.30, 0.20), {"ced": (-0.10, 0.90), "m2030": (0.0, 0.60)}
CHECKS = []


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self, src: dict | None = None, real: bool = False):
        self.src, self.real, self._m = {**{k: p.read_text() for k, p in SRC.items()}, **(src or {})}, real, {}

    def module(self, key: str):
        """The module from this context's source; robustesse_message reads this context's diagnostics and formation modules."""
        if key not in self._m:
            spec = importlib.util.spec_from_loader(f"suptracker._ms_{key}", loader=None)
            m = importlib.util.module_from_spec(spec)
            m.__package__, m.__file__ = "suptracker", str(SRC[key])
            exec(compile(self.src[key], str(SRC[key]), "exec"), m.__dict__)
            if key == "rm":
                m.RD, m.RF = self.module("rd"), self.module("rf")
            self._m[key] = m
        return self._m[key]


# ---------------------------------------------------------------------------------------------- the rule, written a second time
def norme(v, k):
    a, b = BORNES[k]
    return None if v is None else 100 * min(1, max(0, (v - a) / (b - a)))


def rang(par_id: dict) -> dict:
    """0 for the least exposed, 1 for the most, equal values sharing their mean rank."""
    s = sorted(par_id.values())
    return {m: (bisect.bisect_left(s, v) + bisect.bisect_right(s, v) - 1) / 2 / max(1, len(s) - 1) for m, v in par_id.items()}


class Regle:
    """Pre-registration v62 on {job: stored block}, {formation: {job: weight}}."""

    def __init__(self, jobs: dict, form: dict):
        self.j = {m: b for m, b in jobs.items() if b.get("score")}
        self.ids = sorted(self.j)
        self.pos = {m: i for i, m in enumerate(self.ids)}
        mixes = {c: tuple(sorted((m, w) for m, w in o.items() if m in self.j)) for c, o in form.items()}
        self.mix = sorted(set(mixes.values()))
        num = {x: i for i, x in enumerate(self.mix)}
        self.de = {c: num[x] for c, x in mixes.items()}
        self.n = np.bincount(list(self.de.values()), minlength=len(self.mix)).astype(float)
        self.w = np.zeros((len(self.mix), len(self.ids)))
        for i, x in enumerate(self.mix):
            t = sum(w for _, w in x)
            for m, w in x:
                self.w[i, self.pos[m]] = w / t
        c = [self.j[m]["composantes"] for m in self.ids]
        self.expo = np.array([x["exposition"] for x in c], float)
        self.aide = np.array([x["augmentation"] for x in c], float)
        nan = float("nan")
        v = lambda k, q: np.array([nan if x.get(k) is None else norme(x[k], q) for x in c], float)  # noqa: E731
        bmo = np.array([nan if x.get("tension") is None else x["tension"] for x in c], float)
        self.brut = np.array([v("cedefop_taux", "ced"), v("m2030_taux", "m2030"), bmo])
        garde = [(self.j[m].get("arbitrage") or {}).get("source") for m in self.ids]        # the source the Dares kept, if any
        self.dem = self.brut.copy()
        self.dem[0][[g == "m2030" for g in garde]] = nan
        self.dem[1][[g == "cedefop" for g in garde]] = nan
        self.publie = np.array([self.j[m]["scenarios"]["S2"] for m in self.ids], float)

    def demande(self, d=None, w=DEM):
        d = self.dem if d is None else d
        ok = ~np.isnan(d)
        with np.errstate(invalid="ignore", divide="ignore"):
            return (np.where(ok, d, 0).T @ np.array(w)) / (ok.T @ np.array(w))

    def ia(self, e=None, aide=None):
        return 100 * (1 - (self.expo if e is None else e) * (1 - (self.aide if aide is None else aide)))

    def score(self, ia, d, w=POIDS):
        s = np.round((w[0] * ia + w[1] * d) / (w[0] + w[1]), 1)
        return np.where(np.isnan(s), self.publie, s)

    def moyenne(self, s, k=1):
        return np.round(np.round(self.w @ np.round(s, 1 if k == 1 else 12), 9), k)

    def place(self, v):
        """(strictly under, strictly over) each mix, in share of the formations, by bisection on the sorted formations."""
        s = np.sort(np.repeat(v, self.n.astype(int)))
        return np.searchsorted(s, v, "left") / len(s), (len(s) - np.searchsorted(s, v, "right")) / len(s)

    def bout(self, v):
        bas, haut = self.place(v)
        return np.where(bas >= 1 - PART, 1, np.where(haut >= 1 - PART, -1, 0))

    def index(self, bloc, k):
        """The exposure replaced by another index, by rank on the exposures of every scored job; unranked: its own exposure."""
        r = rang({m: x for m in self.ids if (x := (self.j[m].get(bloc) or {}).get(k)) is not None})
        order, e = np.sort(self.expo), self.expo.copy()
        for m, q in r.items():
            e[self.pos[m]] = np.interp(q * (len(order) - 1), np.arange(len(order)), order)
        return e

    def lectures(self, w=POIDS, wd=DEM, e=None):
        d0, out = self.demande(w=wd), {}
        for nom, bloc, k in (("lift", "lift", "centile"), ("ocde", "ocde", "exposition")):
            out[nom] = self.score(self.ia(self.index(bloc, k)), d0, w)
        for i, nom in enumerate(("sans_ced", "sans_m2030", "sans_bmo")):
            d = self.dem.copy()
            d[i] = np.nan
            out[nom] = self.score(self.ia(e), self.demande(d, wd), w)
        out["sans_aei"] = self.score(self.ia(e, np.full(len(self.ids), self.aide.mean())), d0, w)
        out["sans_arbitrage"] = self.score(self.ia(e), self.demande(self.brut, wd), w)
        return out

    @staticmethod
    def poids(rng, w, n):
        p = np.array(w) / sum(w)
        a = max((1 - p.max()) / (p.max() * 0.0625) - 1, 0.5)               # a central weight drawn near 1: the law of v62 has no width left
        g = rng.gamma(np.maximum(p * a, 1e-6), size=(n, len(p))) + 1e-300
        return g / g.sum(1, keepdims=True)

    def tirages(self, n=2000, graine=77, w=POIDS, wd=DEM, e=None):
        """Share of the draws at each end: Dirichlet by normalised Gamma variables, variation 0.25 on the largest weight."""
        rng = np.random.default_rng(graine)
        a, q, ia, tot = self.poids(rng, w, n), self.poids(rng, wd, n), self.ia(e), {k: np.zeros(len(self.mix)) for k in (-1, 0, 1)}
        for i in range(n):
            b = self.bout(self.moyenne(self.score(ia, self.demande(w=q[i]), a[i])))
            for k in tot:
                tot[k] += b == k
        return {k: v / n for k, v in tot.items()}

    def lire(self, n=2000, graine=77) -> list[dict]:
        self.lect = {k: self.bout(self.moyenne(v)) for k, v in self.lectures().items()}
        self.centre = self.bout(self.moyenne(self.publie))
        t = self.tirages(n, graine)
        self.tenue = np.choose(self.centre + 1, [t[-1], t[0], t[1]])
        e_bas, e_haut = self.place(self.moyenne(self.expo, 4))              # under = less exposed
        d_bas, d_haut = self.place(self.moyenne(self.demande()))
        self.vrai = {1: (e_haut >= 0.5) & (d_bas >= 0.5), -1: (e_bas >= 0.5) & (d_haut >= 0.5)}
        out = []
        for i in range(len(self.mix)):
            c, six = self.centre[i], all(self.lect[k][i] == self.centre[i] for k in self.lect if k != "ocde")
            net = c != 0 and self.tenue[i] >= SEUIL and six and self.vrai[int(c)][i]
            out.append({"message": {1: "favorable", -1: "regarder"}[int(c)] if net else "pas_net",
                        "cause": None if net else "milieu" if c == 0 and t[0][i] >= SEUIL and six else "partage",
                        "ocde_confirme": bool(self.lect["ocde"][i] == c) if net else None, "marge": abs(self.tenue[i] - SEUIL)})
        return out


    def refaite(self, w=POIDS, wd=DEM, e=None, n=100, graine=1):
        """The whole rule from other central weights or another exposure: 1, -1 or 0 per mix (the published re-run, v63, 1)."""
        expo = self.expo if e is None else e
        c = self.bout(self.moyenne(self.score(self.ia(e), self.demande(w=wd), w)))
        t = self.tirages(n, graine, w, wd, e)
        ok = np.choose(c + 1, [t[-1], t[0], t[1]]) >= SEUIL - 1e-9
        for k, s in self.lectures(w, wd, e).items():
            ok &= (k == "ocde") | (self.bout(self.moyenne(s)) == c)
        e_bas, e_haut = self.place(self.moyenne(expo, 4))
        d_bas, d_haut = self.place(self.moyenne(self.demande(w=wd)))
        ok &= np.where(c == 1, (e_haut >= 0.5) & (d_bas >= 0.5), (e_bas >= 0.5) & (d_haut >= 0.5))
        return np.where(ok, c, 0)

    def mesures(self, rows, n=100, graine=5) -> dict:
        """The published table, a second time: {measure: (mean, standard error)}, and each clear mix's kept share by formation."""
        codes = sorted(self.de)
        i = np.array([self.de[f] for f in codes])
        juge = np.array([rows[f]["message"] != "non_calcule" for f in codes])
        ref = np.array([{"favorable": 1, "regarder": -1}.get(rows[f]["message"], 0) for f in codes])

        def parts(y):
            ok = np.where(juge, y[i], 0) == ref
            return [ok.mean(), ok[juge].mean(), ok[ref != 0].mean(), ok[ref == 1].mean(), ok[ref == -1].mean()], ok
        rng, runs, tenus = np.random.default_rng(graine), [], np.zeros(len(codes))
        for _ in range(n):
            w, wd = self.poids(rng, POIDS, 1)[0], self.poids(rng, DEM, 1)[0]
            p, ok = parts(self.refaite(tuple(w), tuple(wd), graine=int(rng.integers(1 << 30))))
            runs.append(p)
            tenus += ok
        r, noms = np.array(runs), ("meme", "meme_juges", "nets_gardes", "favorables_gardes", "regarder_gardes")
        return {"reprises": {k: (m, s) for k, m, s in zip(noms, r.mean(0), r.std(0, ddof=1) / n ** 0.5)},
                "exposition_ocde": dict(zip(noms, parts(self.refaite(e=self.index("ocde", "exposition"), n=500))[0])),
                "exposition_lift": dict(zip(noms, parts(self.refaite(e=self.index("lift", "centile"), n=500))[0])),
                "par_formation": {f: t / n for f, t, x in zip(codes, tenus, ref) if x}}


def compare_mesures(m: dict, moi: dict, n: int) -> list:
    """The stored block against the second writing: 4 standard errors of the difference; the two index tables within 1 point."""
    bad, p = [], m["reprises"]
    for k, (v, es) in moi["reprises"].items():
        tol = 4 * es * (1 + n / p["n"]) ** 0.5 + 0.0005
        if abs(p[k] - v) > tol:
            bad.append(("re-runs", k, p[k], round(float(v), 4), f"tolerance {tol:.4f}"))
    es = moi["reprises"]["meme_juges"][1] * n ** 0.5
    if not 0.7 < p["marge"] / (2 * es / p["n"] ** 0.5) < 1.4:
        bad.append(("margin", p["marge"], 2 * es / p["n"] ** 0.5))
    for t in ("exposition_ocde", "exposition_lift"):
        bad += [(t, k, m[t][k], round(float(v), 4)) for k, v in moi[t].items() if abs(m[t][k] - v) > 0.01]
    for f, v in p["assemblages"].items():
        w = moi["par_formation"].get(f, -1)
        if abs(v - w) > 4 * (max(w * (1 - w), 0.02) * (1 / n + 1 / p["n"])) ** 0.5:
            bad.append(("mix of", f, v, w))
    if not p["assemblages"]:
        bad.append("no clear mix measured")
    return bad


def distincts(mets, jobs) -> int:
    vus = set()
    for m in mets:
        b = jobs.get(m) or {}
        if b.get("score"):
            c = b["composantes"]
            vus.add(tuple(json.dumps(c.get(k)) for k in ("exposition", "augmentation", "cedefop", "m2030", "tension")))
    return len(vus)


# -------------------------------------------------------------------------------------------------------- crafted warehouse
def entrepot(seed: int = 6, n_mix: int = 700, bruit: float = 1.5) -> tuple[dict, dict, dict, dict, dict]:
    """(rows, jobs, omega, fili, diplomes): jobs whose exposure and demand mostly go together, so every condition of the rule
    decides alone somewhere (MS1 checks it), then the special blocks of step A."""
    g, jobs = random.Random(seed), {}
    for i in range(110):
        q = g.random()                                                   # the job's quality, felt by both halves, with noise
        e = round(min(0.75, max(0.08, 0.62 - 0.45 * q + g.gauss(0, 0.10 * bruit))), 4)
        a = round(min(0.9, max(0.2, g.gauss(0.55, 0.12))), 4)
        c = round(0.10 + 0.55 * q + g.gauss(0, 0.13 * bruit), 4)
        m = round(0.05 + 0.40 * q + g.gauss(0, 0.11 * bruit), 4) if i % 9 else None
        t = round(min(95, max(5, 20 + 55 * q + g.gauss(0, 14 * bruit))), 1)
        garde = g.choice(("m2030", "cedefop")) if m is not None and i % 4 == 0 else None
        if garde:                                                        # an arbitrated job: its two sources far apart
            c, m = (round(c - 0.45, 4), m) if garde == "m2030" else (c, round(max(0, m - 0.35), 4))
        d = [(norme(c, "ced") if garde != "m2030" else None, DEM[0]), (norme(m, "m2030") if garde != "cedefop" else None, DEM[1]), (t, DEM[2])]
        d = sum(v * w for v, w in d if v is not None) / sum(w for v, w in d if v is not None)
        s2 = round((POIDS[0] * 100 * (1 - e * (1 - a)) + POIDS[1] * d) / sum(POIDS), 1)
        jobs[f"MET.9{i:03}"] = {
            "score": {"median": s2}, "scenarios": {"S1": s2, "S2": s2, "S3": s2}, "arbitrage": {"source": garde} if garde else None,
            "composantes": {"exposition": e, "augmentation": a, "cedefop_taux": c, "m2030_taux": m, "tension": t, "demande": round(d, 1),
                            "cedefop": round(norme(c, "ced"), 1), "m2030": None if m is None else round(norme(m, "m2030"), 1)},
            "ocde": {"exposition": round(e + g.gauss(0, 0.14), 2)}, "lift": {"centile": round(100 * e + g.gauss(0, 16), 1)} if i % 7 else None}
    jobs["MET.765"] = json.loads(json.dumps(jobs["MET.9001"]))           # the one job of a closed-list diploma
    jobs["MET.8"] = {"score": None, "scenarios": None, "composantes": {}}
    ids = sorted(m for m in jobs if m.startswith("MET.9"))
    par_q = sorted(ids, key=lambda m: jobs[m]["scenarios"]["S2"])
    rows, omega, fili, n = {}, {}, {}, 0

    def bloc(om, methode="direct", **k):
        sc = [m for m in om if jobs[m]["score"]]
        return {"score": {"median": 50.0}, "nationaux": {"S1": 50.0, "S2": 50.0, "S3": 50.0}, "composantes": {"diversite": 50.0},
                "methode": methode, "confiance": {"valeur": 0.7}, "metiers": {"n": len(om), "n_notes": len(sc), "principaux": [[m, w] for m, w in om.items()][:8]}, **k}
    for i in range(n_mix):
        c = g.randrange(len(par_q) - 14)                                 # jobs of near quality, as a real diploma's
        om = {m: float(g.choice((1, 1, 2, 3))) for m in g.sample(par_q[c:c + 14], g.choice((3, 4, 5, 6)))}
        if i % 11 == 0:
            om["MET.8"] = 1.0
        for _ in range(g.choice((1, 1, 2, 6))):
            rows[f"F{n}"], omega[f"F{n}"], fili[f"F{n}"], n = bloc(om), dict(om), "BTS", n + 1
    return rows, jobs, omega, fili, bloc


_CRAFT: dict = {}


def craft():
    if not _CRAFT:
        rows, jobs, omega, fili, bloc = entrepot()
        r = Regle(jobs, omega)
        _CRAFT.update(rows=rows, jobs=jobs, omega=omega, fili=fili, bloc=bloc, regle=r, lu=r.lire())
    return _CRAFT


def ecarts(rows, regle, lu, tol: float = 0.03):
    """(differences, near-threshold differences set aside): the two writings draw their weights apart, so a mix within `tol` of the
    80 % line may fall on either side; anything else must be equal."""
    faux, bord = [], 0
    for c, i in regle.de.items():
        a, b = rows[c], lu[i]
        if any(a.get(k) != b[k] for k in ("message", "cause", "ocde_confirme")):
            if b["marge"] < tol:
                bord += 1
            else:
                faux.append((c, a.get("message"), a.get("cause"), a.get("ocde_confirme"), {k: b[k] for k in ("message", "cause", "ocde_confirme")}))
    return faux, bord


@check("MS1 the rule on a crafted warehouse: four conditions, two causes of silence, the OECD flag, written twice")
def ms1(c: Ctx):
    k, bad = craft(), []
    rows = json.loads(json.dumps(k["rows"]))
    c.module("rm").with_message(rows, k["jobs"], k["omega"], k["fili"], {})
    r, lu = k["regle"], k["lu"]
    faux, bord = ecarts(rows, r, lu)
    bad += faux[:4]
    # the crafted data must let each condition decide ALONE, or a dropped condition would pass unseen
    seul = dict.fromkeys(("place", "poids", "moities", "lift", "sans_ced", "sans_m2030", "sans_bmo", "sans_aei", "sans_arbitrage"), 0)
    for i in range(len(lu)):
        ce = int(r.centre[i])
        if not ce:
            continue
        rate = [x for x in r.lect if x != "ocde" and r.lect[x][i] != ce]
        rate += ["poids"] * int(r.tenue[i] < SEUIL - 0.03) + ["moities"] * int(not r.vrai[ce][i])
        if len(rate) == 1 and abs(r.tenue[i] - SEUIL) > 0.03:
            seul[rate[0]] += 1
    seul.pop("place")
    n = {m: sum(1 for x in lu if (x["message"] if x["message"] != "pas_net" else x["cause"]) == m) for m in ("favorable", "regarder", "milieu", "partage")}
    if min(n.values()) < 3 or not {True, False} <= {x["ocde_confirme"] for x in lu}:
        bad.append(("crafted data too poor", n))
    if not all(seul.values()):
        bad.append(("a condition never decides alone", seul))
    return not bad, bad or f"{len(r.de)} formations, {len(lu)} job mixes {n}; decides alone: {seul}; {bord} at the 80 % line"


# ------------------------------------------------------------------------------------------------------- step A, borrowed blocks
@check("MS2 step A and the borrowed blocks: never a clear message where the rule forbids one; a diploma's offers copy it")
def ms2(c: Ctx):
    k, bad = craft(), []
    rm = c.module("rm")
    net = {m: next(f for f, i in k["regle"].de.items() if k["lu"][i]["message"] == m and k["lu"][i]["marge"] > 0.1) for m in NETS}
    fav, reg = net["favorable"], net["regarder"]
    rows, omega, fili = json.loads(json.dumps(k["rows"])), {f: dict(o) for f, o in k["omega"].items()}, dict(k["fili"])
    attendu = {}

    def ajoute(cod, d, voie, om, message, cause=None):
        rows[cod], fili[cod] = json.loads(json.dumps(d)), voie
        if om is not None:
            omega[cod] = dict(om)
        attendu[cod] = (message, cause)
    src, om = k["rows"][fav], k["omega"][fav]
    # a mix whose clear message rests on fewer than three DISTINCT jobs: two jobs of the same measures count for one
    jobs = json.loads(json.dumps(k["jobs"]))
    a, b = [m for m in om if jobs[m]["score"]][:2]
    jobs["MET.9900"], jobs["MET.9901"] = json.loads(json.dumps(jobs[a])), json.loads(json.dumps(jobs[a]))
    ajoute("LIC", src, "Licence", om, "non_calcule", "masters")
    ajoute("LAS", src, "Licence_Las", om, "non_calcule", "masters")
    ajoute("LICM", {**src, "methode": "poursuite"}, "Licence", om, "non_calcule", "masters")
    ajoute("PASS", {**src, "methode": "famille"}, "PASS", om, "non_calcule", "apres_etudes")
    ajoute("DEUX", src, "BTS", {a: 1.0, b: 1.0}, "non_calcule", "peu_de_metiers")
    ajoute("JUMEAUX", src, "BTS", {a: 1.0, "MET.9900": 1.0, "MET.9901": 1.0}, "non_calcule", "peu_de_metiers")
    # a licence is said a licence even when its jobs come by family; two jobs that differ by the BMO survey alone are two
    ajoute("LICFAM", {**src, "methode": "famille"}, "Licence", om, "non_calcule", "masters")
    jobs["MET.9902"], jobs["MET.9903"] = json.loads(json.dumps(jobs[a])), json.loads(json.dumps(jobs[a]))
    jobs["MET.9902"]["composantes"]["tension"], jobs["MET.9903"]["composantes"]["tension"] = 11.1, 88.8
    ajoute("BMO", src, "BTS", {a: 1.0, "MET.9902": 1.0, "MET.9903": 1.0}, "jugee")
    ajoute("SEUL", {**src, "metiers": {"n": 1, "n_notes": 1, "principaux": [["MET.9001", 1.0]]}}, "BTS", {"MET.9001": 1.0}, "non_calcule", "peu_de_metiers")
    ajoute("PROTHESE", {**src, "metiers": {"n": 1, "n_notes": 1, "principaux": [["MET.765", 1.0]]}}, "BTS", {"MET.765": 1.0}, "jugee")
    ajoute("VOISINE", {**src, "voisine": {"regle": "cmi_licence"}}, "BTS", None, "non_calcule", "hors_comparaison")
    ajoute("OFFRE", {**src, "diplome_offre": "titre_national"}, "BTS", None, "non_calcule", "hors_comparaison")
    ajoute("RNCP", {**src, "certification": {"fiches": ["RNCP1"]}}, "Autre", None, "non_calcule", "hors_comparaison")
    ajoute("OFFLIC", {**src, "diplome_offre": "titre_national"}, "Licence", None, "non_calcule", "masters")
    ajoute("SANS", {**src, "score": None, "nationaux": None}, "BTS", om, None)
    for cod, sources, mes, cau in (("HERITE", [fav], "favorable", None), ("HERITEMAL", [fav, reg], "non_calcule", "hors_comparaison"),
                                   ("HERITELIC", ["LIC"], "non_calcule", "masters")):
        ajoute(cod, {**src, "herite": {"source": "diplome", "formations": len(sources)}}, "BTS", None, mes, cau)
        attendu[cod] = (mes, cau, sources)
    dipl = {cod: v[2] for cod, v in attendu.items() if len(v) == 3}
    rm.with_message(rows, jobs, omega, fili, dipl)
    for cod, v in attendu.items():
        got = (rows[cod]["message"], rows[cod]["cause"])
        if v[0] == "jugee":
            if got[0] == "non_calcule":
                bad.append((cod, got, "a formation the rule judges is silenced"))
        elif got != (v[0], v[1]):
            bad.append((cod, got, v[:2]))
        if (rows[cod]["ocde_confirme"] is None) != (got[0] not in NETS):
            bad.append((cod, "ocde_confirme", rows[cod]["ocde_confirme"]))
    if rows["HERITE"]["ocde_confirme"] != rows[fav]["ocde_confirme"]:
        bad.append("an offer loses its diploma's OECD line")
    # a small synthetic warehouse gives no message at all, and NumPy never reaches the served module
    peu = {x: json.loads(json.dumps(rows[x])) for x in list(k["rows"])[:40]}
    if any(d["message"] for d in rm.with_message(peu, jobs, omega, fili, {}).values()):
        bad.append("a message from 40 formations")
    if "\nimport numpy" in c.src["rm"] or "\nimport numpy" in c.src["rf"]:
        bad.append("NumPy imported when the module loads")
    b = c.src["rf"]
    i, j = b.find("    with_echelle(rows) "), b.find("RM.with_message(rows, jobs, trace, fili, diplomes)")
    if not 0 < i < j:
        bad.append("the messages are not set in the build after every block exists")
    return not bad, bad[:5] or f"{len(attendu)} special blocks"


# --------------------------------------------------------------------------------------------------------------- the screens
@check("MS3 what the formation screens receive: the message, two answers per job on the frozen cuts, no five-level word")
def ms3(c: Ctx):
    rf, bad = c.module("rf"), []
    for e, d, w in ((0.2899, 47.1, ("plus_faible", "plus_faibles")), (0.29, 47.2, ("proche", "proches")), (0.3999, 54.2, ("proche", "proches")),
                    (0.40, 54.3, ("plus_forte", "plus_forts"))):
        got = rf.reponses({"score": {"median": 1}, "composantes": {"exposition": e, "demande": d}})
        if (got["exposition_ia"], got["recrutement"]) != w:
            bad.append((e, d, got))
    r4 = [rf.reponses({"score": {"median": 1}, "regime_ia": g, "composantes": {"exposition": 0.4, "demande": 50}})["exposition_ia"] for g in ("peu_expose", "mixte")]
    if r4 != ["proche", "plus_forte"]:
        bad.append(("a job « peu exposé » on its page and « plus forte » in the list", r4))
    if set(rf.reponses({"score": None, "composantes": {"exposition": 0.1, "demande": 90}}).values()) != {None}:
        bad.append("an answer for a job without a score")
    jb = {"score": {"median": 60}, "composantes": {"exposition": 0.1, "demande": 60.0}, "repere": {"niveau": "haut"}, "arbitrage": None}
    base = {"score": {"median": 60}, "echelle": {"niveaux": ["tres_robuste"]}, "repere": {"niveau": "haut"}, "repere_national": None, "ocde_confirme": False}
    blocs = {"1": {**base, "message": "favorable", "cause": None, "metiers": {"n": 2, "principaux": [["MET.1", 1.0], ["MET.2", 1.0]]}},
             "2": {**base, "message": "pas_net", "cause": "partage", "ocde_confirme": None, "metiers": {"n": 1, "principaux": [["MET.765", 1.0]]}},
             "3": {**base, "score": None, "message": None, "cause": None, "ocde_confirme": None, "metiers": {"n": 0, "principaux": []}}}
    con = duckdb.connect()
    con.execute("CREATE SCHEMA core; CREATE TABLE core.r35_formation (cod_aff_form VARCHAR, data VARCHAR); CREATE TABLE core.r35_metier (met_id VARCHAR, data VARCHAR); "
                "CREATE TABLE core.onisep_metier (met_id VARCHAR, nom VARCHAR); INSERT INTO core.onisep_metier VALUES ('MET.1', 'un'), ('MET.2', 'deux'), ('MET.765', 'orthophoniste')")
    con.executemany("INSERT INTO core.r35_formation VALUES (?, ?)", [(x, json.dumps(d)) for x, d in blocs.items()])
    con.executemany("INSERT INTO core.r35_metier VALUES (?, ?)", [(m, json.dumps(jb)) for m in ("MET.1", "MET.2", "MET.765")])
    k = rf.compact(con)
    con.execute("INSERT INTO core.r35_formation VALUES ('4', ?)", [json.dumps({**blocs["2"], "message": "favorable", "cause": None})])
    if k != {"message": {"favorable": "1", "pas_net_un": "2"}, "manque": {}} or rf.compact(con)["message"].get("favorable_un") != "4":
        bad.append(("lists", k))
    pages = {x: rf.for_formation(con, x) for x in blocs}
    for x, p in pages.items():
        mots = [w for w in CINQ if f'"{w}"' in json.dumps(p)]
        if mots or {"echelle", "repere", "repere_national", "score_national"} & set(p) or any({"niveau", "repere"} & set(m) for m in p["metiers"]["principaux"]):
            bad.append((x, "a five-level word reaches the formation's page", mots))
        if any(p[q] != blocs[x][q] for q in ("message", "cause", "ocde_confirme")):
            bad.append((x, "the stored message is not passed on"))
    if [(m["exposition_ia"], m["recrutement"]) for m in pages["1"]["metiers"]["principaux"]] != [("plus_faible", "plus_forts")] * 2:
        bad.append("a main job without its two answers")
    s = pages["2"].get("metier_seul") or {}
    if (s.get("nom"), s.get("exposition_ia"), s.get("recrutement")) != ("orthophoniste", "plus_faible", "plus_forts"):
        bad.append(("one-profession diploma", s))
    return not bad, bad[:5] or "lists and pages"


# ----------------------------------------------------------------------------------------------------------- the two tests
def gel_fictif(fav: float, reg: float, bruit: float, graine: int = 3, trous: int = 0):
    """10 + 13 mixes over 60 families in 20 domains, growth `fav` / `reg` points a year plus a shock shared inside each domain."""
    g = random.Random(graine)
    doms = "ABCDEFGHJKLMNPQRSTUV"
    fams = [f"{d}{i}Z00" for d in doms for i in range(3)]
    ass = []
    for i in range(23):
        ch = g.sample(fams[:30] if i < 10 else fams[30:], 4)
        w = [g.random() for _ in ch]
        ass.append({"message": "favorable" if i < 10 else "regarder", "formations": [f"{i}-{q}" for q in range(1 if i else 300)], "diplomes": [f"D{i}"],
                    "familles": {f: x / sum(w) for f, x in zip(ch, w)}})
    choc = {d: g.gauss(0, bruit) for d in doms}
    emploi = {}
    for q, f in enumerate(fams):
        r = ((fav if q < 30 else reg) + choc[f[0]]) / 100
        emploi[f] = {a: 1000 * 2.718281828459045 ** (r * (a - 2023)) for a in range(2004, 2028) if q % 3 or q // 3 >= trous or a < 2025}
    return {"assemblages": ass}, emploi


def codes_publies() -> set:
    with duckdb.connect(str(DB), read_only=True) as w:
        return {x for (x,) in w.execute("SELECT cod_aff_form FROM core.formation_year WHERE session = (SELECT max(session) FROM core.formation_year)").fetchall()}


@check("MS4 tests A and B on crafted data: every verdict, one vote per mix, errors shared inside a Dares domain")
def ms4(c: Ctx):
    t, ra, bad = c.module("t"), c.module("rm").test_a, []
    gel, _ = gel_fictif(1, 0, 0)
    forms = {f: {"message": a["message"]} for a in gel["assemblages"] for f in a["formations"]}
    tot = len(forms)

    def lu(**ch):
        d, publiees = {f: dict(b) for f, b in forms.items()}, set()
        for f, v in ch.items():
            for x in ([y for y in d if y.split("-")[0] == f[1:]]):
                if v is None:
                    d.pop(x)
                elif v == "sans_bloc":                 # still on Parcoursup, no block at all any more (Codex, PR 396)
                    d.pop(x)
                    publiees.add(x)
                elif v == "muet":                      # still on Parcoursup, its score lost
                    d[x] = {"message": None, "score": None}
                else:
                    d[x]["message"] = v
        r = ra(gel, d, publiees)
        return r["reussi"], r["formations"], r["gardees"], r["assemblages_gardes"], r["opposees"], r["parties"]
    for nom, ch, want in (("nothing moved", {}, (True, tot, tot, 23, 0, 0)), ("two small mixes silent", {"_3": "pas_net", "_4": "non_calcule"}, (True, tot, tot - 2, 21, 0, 0)),
                          ("three small mixes silent", {"_3": "pas_net", "_4": "pas_net", "_5": "pas_net"}, (False, tot, tot - 3, 20, 0, 0)),
                          ("the largest mix silent", {"_0": "pas_net"}, (False, tot, tot - 300, 22, 0, 0)), ("one opposite", {"_4": "regarder"}, (False, tot, tot - 1, 22, 1, 0)),
                          ("a mix left Parcoursup", {"_4": None}, (True, tot - 1, tot - 1, 22, 0, 1)),
                          ("the largest mix lost its score, still there", {"_0": "muet"}, (False, tot, tot - 300, 22, 0, 0)),
                          ("the largest mix without a block, still published", {"_0": "sans_bloc"}, (False, tot, tot - 300, 22, 0, 0))):
        if lu(**ch) != want:
            bad.append((nom, lu(**ch), want))
    # one formation of a mix moves: the whole mix is not kept
    d = {f: dict(b) for f, b in forms.items()}
    d["0-7"]["message"] = "pas_net"
    if ra(gel, d)["assemblages_gardes"] != 22:
        bad.append("a mix is kept although one of its formations moved")
    for q in range(45):                                     # 277 of 322: between 80 and 90 %, every other bar passed
        d[f"0-{q}"]["message"] = "pas_net"
    r = ra(gel, d)
    if r["reussi"] or r["gardees"] != tot - 45 or r["assemblages_gardes"] != 22 or r["bouges"] != ["D0"]:
        bad.append(("86 % of the formations kept", r))
    if t.test_a.__code__.co_filename != str(SRC["rm"]):
        bad.append("the command line runs another test A than the build")
    for nom, args, want in (("confirmed", (4, 0, 0.3), "confirmé"), ("refuted", (-1, 1, 0.3), "réfuté"), ("undecided", (1, 0, 6, 2), "indécis"),
                            ("both bounds inside (0, 1)", (0.5, 0, 0.01), "indécis"), ("too few comparable families", (4, 0, 0.3, 3, 13), "indécis")):
        g, emp = gel_fictif(*args)
        r = t.ecart(g, emp)
        # own computation, by hand: growth per family, G, cluster sums by first letter, bounds from other random signs
        import math
        noms = sorted({f for a in g["assemblages"] for f in a["familles"]})
        x = {}
        for f in noms:
            av, ap = ([emp[f][a] for a in ans if a in emp[f]] for ans in ((2022, 2023, 2024), (2025, 2026, 2027)))
            if av and ap:
                x[f] = 100 * (math.log(sum(ap) / len(ap)) - math.log(sum(av) / len(av))) / 3
        part, m = len(x) / len(noms), sum(x.values()) / len(x)
        val = [sum(w * x.get(f, m) for f, w in a["familles"].items()) for a in g["assemblages"]]
        G = sum(val[:10]) / 10 - sum(val[10:]) / 13
        centre, som = sum(val) / 23, {}
        # the frozen text: contributions to G centred on the 23 mixes' mean growth, summed per domain
        moy = {f: sum(a["familles"].get(f, 0) for a in g["assemblages"]) / 23 for f in noms}
        mu = sum(moy[f] * x.get(f, m) for f in noms)
        assert abs(mu - centre) < 1e-9
        for i, a in enumerate(g["assemblages"]):
            for f, w in a["familles"].items():
                som[f[0]] = som.get(f[0], 0) + (1 / 10 if i < 10 else -1 / 13) * w * (x.get(f, m) - centre)
        es = math.sqrt(sum(v * v for v in som.values()))
        s = np.sort((np.random.default_rng(9).choice([-1, 1], (20000, len(som))) * np.array(list(som.values()))).sum(1))
        q = float(s[19000])
        if r["verdict"] != want or abs(r["G"] - G) > 0.006 or abs(r["erreur_type"] - es) > 0.006 or abs(r["comparables"] - part) > 0.001 \
                or abs(r["haut"] - G - q) > 0.02 + 0.05 * q or abs(G - q - r["bas"]) > 0.02 + 0.05 * q:
            bad.append((nom, r, {"G": round(G, 3), "es": round(es, 3), "q": round(q, 3), "part": round(part, 3)}, want))
    return not bad, bad[:3] or "9 cases of test A, 5 of test B"


@check("MS5 the frozen file: its published digest, 10 + 13 mixes and 2,160 formations, shares summing to one, the rule's constants")
def ms5(c: Ctx):
    from suptracker import methode_robustesse as MR
    bad, corps = [], c.src.get("gel", "").encode() or c.module("t").GEL.read_bytes()
    if hashlib.sha256(corps).hexdigest() != MR.EMPREINTE_MESSAGES:
        bad.append("the frozen file is not the published one")
    g, rm = json.loads(corps), c.module("rm")
    n = [sum(a["message"] == m for a in g["assemblages"]) for m in NETS]
    f = [sum(len(a["formations"]) for a in g["assemblages"] if a["message"] == m) for m in NETS]
    if n != [10, 13] or f != [598, 1562] or len({x for a in g["assemblages"] for x in a["formations"]}) != 2160:
        bad.append((n, f))
    bad += [(a["diplomes"][0], "shares") for a in g["assemblages"] if abs(sum(a["familles"].values()) - 1) > 1e-6 or abs(sum(a["metiers"].values()) - 1) > 1e-6]
    bad += [(a["diplomes"][0], m) for a in g["assemblages"] for m in a["metiers"] if m not in g["metiers"]]
    if g["preenregistrement"] != {e[0]: e[3] for e in MR.PREENREGISTREMENT}["62"]:
        bad.append("another pre-registration")
    if (rm.N_REPRISES, rm.TIRAGES_REPRISE, rm.GRAINE_REPRISES, rm.GARDE_MIN, rm.ASSEMBLAGES_MIN) != (500, 100, 5, 0.90, 21):
        bad.append("a number of v63 or of test A moved since the freeze")
    if (rm.PART, rm.TENUE, rm.TIRAGES, rm.GRAINE, rm.MIN_DISTINCTS, rm.MOITIE) != (0.30, 0.80, 2000, 2027, 3, 0.50) or list(rm.LECTURES) != g["regle"]["lectures"] \
            or len(rm.LECTURES) != 6 or rm.CONTROLE in rm.LECTURES:
        bad.append("a number of the rule moved since the freeze")
    texte = (ROOT / "docs" / "robustesse" / "preenregistrement-v62.md").read_text()
    for w in ("messages-v62.json", "598 (4,5 %)", "1 562 (11,8 %)", "sans arbitrage", "90 % des formations nettes", "21 des 23", "graine 2031"):
        if w not in texte:
            bad.append(("the pre-registration no longer says", w))
    return not bad, bad[:5] or f"{len(corps)} bytes, {len(g['assemblages'])} mixes"


# ----------------------------------------------------------------------------------------------------------------- real data
_REEL: dict = {}


def reel():
    """The stored blocks, or a sentence saying why they cannot be read (never a silent pass)."""
    if _REEL:
        return _REEL
    from suptracker import rapports as RP
    from suptracker import robustesse_formation as RF
    p = RP.textes_path(DB)
    if not Path(p).exists():
        raise AssertionError(f"no {p} beside the warehouse")
    c = duckdb.connect(str(p), read_only=True)
    rows = {k: json.loads(d) for k, d in c.execute("SELECT cod_aff_form, data FROM r35_formation").fetchall()}
    jobs = {k: json.loads(d) for k, d in c.execute("SELECT met_id, data FROM r35_metier").fetchall()}
    diag = dict(c.execute("SELECT cle, data FROM r35_diagnostic").fetchall())
    c.close()
    v = {d.get("model_version") for d in rows.values()}
    if v != {RF.MODEL_VERSION} or "debouches_v62" not in diag:
        raise AssertionError(f"the warehouse was built before v62 (versions {sorted(map(str, v))}, code {RF.MODEL_VERSION}): "
                             "run the data workflow on the branch, then `python scripts/entrepot.py recuperer`")
    deb = json.loads(diag.pop("debouches_v62"))
    omega = {f: deb["assemblages"][i] for f, i in deb["formations"].items()}
    con = duckdb.connect(str(DB), read_only=True)
    info = {f: x for f, *x in con.execute("""SELECT cod_aff_form, any_value(fili), any_value(form_lib_voe_acc), any_value(fil_lib_voe_acc)
        FROM core.formation_year GROUP BY 1""").fetchall()}
    con.close()
    r = Regle(jobs, omega)
    _REEL.update(rows=rows, jobs=jobs, omega=omega, info=info, regle=r, lu=r.lire(), messages=json.loads(next(iter(diag.values())))["messages"])
    return _REEL


@check("MS6 real: every message re-derived from the stored jobs alone, with other draws; the counts of the pre-registration")
def ms6(c: Ctx):
    if not c.real:
        return True, "skipped (--real)"
    k, bad, n, bord = reel(), [], {}, 0
    for f, i in k["regle"].de.items():
        d, x, fi = k["rows"][f], k["lu"][i], (k["info"].get(f) or [None])[0]
        cause = ("masters" if fi in ("Licence", "Licence_Las") else "apres_etudes" if d["methode"] == "famille" else
                 "peu_de_metiers" if distincts(k["omega"][f], k["jobs"]) < 3 and not diplome_metier(d) else None)
        w = ("non_calcule", cause, None) if cause else (x["message"], x["cause"], x["ocde_confirme"])
        got = (d["message"], d["cause"], d["ocde_confirme"])
        n[got[0] if got[0] in NETS else got[1]] = n.get(got[0] if got[0] in NETS else got[1], 0) + 1
        if got != w:
            if x["marge"] < 0.03 and not cause:
                bord += 1
            else:
                bad.append((f, got, w))
    if bord > 0.005 * len(k["omega"]):
        bad.append(("too many at the 80 % line", bord))
    memes = empreinte_donnees(k) == DONNEES_V62
    if memes and n != ATTENDU:
        bad.append(("counts", n))
    # one silent formation less: other data, and the counts of v62 no longer apply (the SIES switch must not fail here)
    f = next(x for x in sorted(k["omega"]) if k["rows"][x]["message"] == "non_calcule")
    if empreinte_donnees({**k, "omega": {x: o for x, o in k["omega"].items() if x != f}}) == DONNEES_V62:
        bad.append("the digest does not see a formation leave")
    return not bad, bad[:4] or f"{len(k['omega'])} formations {n}; {bord} at the 80 % line; {'the data of v62, its counts' if memes else 'other data than v62: counts not compared (test A)'}"


def empreinte_donnees(k: dict) -> str:
    """What decides the counts: each own formation's outlets, filière and method, and the measures of the jobs."""
    f = [[x, sorted(o.items()), (k["info"].get(x) or [None])[0], k["rows"][x].get("methode")] for x, o in sorted(k["omega"].items())]
    j = [[m, b["composantes"], b["scenarios"]["S2"], (b.get("arbitrage") or {}).get("source"), (b.get("lift") or {}).get("centile"), (b.get("ocde") or {}).get("exposition")]
         for m, b in sorted(k["jobs"].items()) if b.get("score")]
    return hashlib.sha256(json.dumps([f, j], sort_keys=True).encode()).hexdigest()


def diplome_metier(d: dict) -> bool:
    from suptracker import robustesse_formation as RF              # the closed list itself, not its reader
    m = d["metiers"]
    return m["n"] == 1 and d["methode"] != "poursuite" and bool(m["principaux"]) and m["principaux"][0][0] in RF.METIERS_DIPLOME


@check("MS7 real: a clear message only where allowed, each clause true, in each of the six readings; one message per title")
def ms7(c: Ctx):
    if not c.real:
        return True, "skipped (--real)"
    k, bad, titres, nets = reel(), [], {}, 0
    r = k["regle"]
    for f, d in k["rows"].items():
        fi, a, b = k["info"].get(f) or (None, None, None)
        titre = f"{a or ''} | {b or ''}"
        if d["message"] and f in r.de:
            titres.setdefault((fi, titre), set()).add(d["message"])
        if d["message"] not in NETS:
            continue
        nets += 1
        if any(w in titre.lower() for w in ("professions immobilières", "éducateur de jeunes enfants")):
            bad.append((f, titre))
        if fi in ("Licence", "Licence_Las") or d["methode"] == "famille" or d.get("voisine") or d.get("diplome_offre") or d.get("certification"):
            bad.append((f, titre, "forbidden kind"))
        if f in r.de:
            i, s = r.de[f], 1 if d["message"] == "favorable" else -1
            if r.centre[i] != s or not r.vrai[s][i] or any(r.lect[x][i] != s for x in r.lect if x != "ocde"):
                bad.append((f, titre, "a clause or a reading does not hold"))
            if distincts(k["omega"][f], k["jobs"]) < 3 and not diplome_metier(d):
                bad.append((f, titre, "fewer than 3 distinct jobs"))
    deux = [t for t, m in titres.items() if len(m) > 1]
    return not bad and not deux, (bad + deux)[:5] or f"{nets} clear messages (offers included); {len(titres)} (filière, title) pairs, none with two messages"


@check("MS8 real: another seed under 0.5 %, the build alarms stored, the published re-runs measured a second time, offers complete")
def ms8(c: Ctx):
    if not c.real:
        return True, "skipped (--real)"
    k, bad = reel(), []
    m = k["messages"]
    autre = k["regle"].lire(graine=4242)
    n = sum(autre[i]["message"] != k["rows"][f]["message"] for f, i in k["regle"].de.items() if k["rows"][f]["message"] != "non_calcule")
    k["regle"].lire()
    if n > 0.005 * len(k["omega"]) or m["graine_2"] > 0.005 * m["n"]:
        bad.append(("second seed", n, m["graine_2"]))
    al = m["alarmes"]
    if set(al) != {"confiance_basse", "isco_fragiles", "entrees", "sorties", "admis_a_regarder"}:
        bad.append(("alarms", sorted(al)))
    ring = {x: len(al.get(x) or ()) for x in ("confiance_basse", "isco_fragiles", "entrees", "sorties")}
    if al.get("confiance_basse") != sorted(f for f in k["omega"] if k["rows"][f]["message"] in NETS and k["rows"][f]["confiance"]["valeur"] < 0.5):
        bad.append("low-confidence alarm")
    if set(al["admis_a_regarder"]) != {"general", "techno", "pro"} or not all(0 <= x <= 1 for x in al["admis_a_regarder"].values()):
        bad.append(("admits", al["admis_a_regarder"]))
    for f, d in k["rows"].items():
        if d.get("score") and d["message"] is None or not d.get("score") and d["message"]:
            bad.append((f, "score and message do not go together"))
        if d.get("herite") and d["message"] in NETS and (d["cause"] or d["ocde_confirme"] is None):
            bad.append((f, "an incomplete copy"))
    if m["juges"] != sum(k["rows"][f]["message"] != "non_calcule" for f in k["omega"]) or m["n"] != len(k["omega"]):
        bad.append(("published measures", m["juges"], m["n"]))
    if m["reprises"]["n"] != 500:
        bad.append(("the re-runs of v63", m["reprises"]["n"]))
    bad += compare_mesures(m, k["regle"].mesures(k["rows"], 100, 41), 100)
    from suptracker import robustesse_message as RM
    from suptracker import methode_robustesse as MR
    if m.get("test_a") != RM.test_a(json.loads(RM.GEL.read_bytes()), k["rows"], codes_publies()):
        bad.append(("test A is not stored", m.get("test_a")))
    if empreinte_donnees(k) == DONNEES_V62 and (not m["test_a"]["reussi"] or not set(MR.ASSEMBLAGES_FRAGILES.values()) <= set(m["reprises"]["assemblages"])):
        bad.append(("on the data of v62", m["test_a"], "a fragile mix named on the method page is not measured"))
    return not bad, bad[:5] or f"second seeds {n} and {m['graine_2']} changes; alarms {ring}; re-runs {m['reprises']['meme_juges']} ± {m['reprises']['marge']}; admits « à regarder » {al['admis_a_regarder']}"


@check("MS16 real: the dated figures of the jury (28 December 2026): 7 lists of 21 silent among BTS and BUT alone, three favourable lists with the same measures")
def ms16(c: Ctx):
    if not c.real:
        return True, "skipped (--real)"
    k = reel()
    court = {f: o for f, o in k["omega"].items() if (k["info"].get(f) or [None])[0] in ("BTS", "BUT")}
    r = Regle(k["jobs"], court)
    lu, vues, perdues, noms = r.lire(), set(), set(), set()
    for f, i in r.de.items():
        if k["rows"][f]["message"] in NETS:
            vues.add(i)
            if lu[i]["message"] not in NETS:
                perdues.add(i)
                noms.add(k["info"][f][2])
    gel = json.loads((ROOT / "docs/robustesse/messages-v62.json").read_bytes())
    parts = [json.dumps(a["familles"], sort_keys=True) for a in gel["assemblages"] if a["message"] == "favorable"]
    memes = max(parts.count(x) for x in parts)
    ok = (len(vues), len(perdues), len(parts), memes) == (21, 7, 10, 3) and all(any(x in n for n in noms) for x in ("Management Commercial", "Négociation et digitalisation"))
    return ok or empreinte_donnees(k) != DONNEES_V62, (len(court), len(vues), len(perdues), len(parts), memes, sorted(noms))


# ------------------------------------------------------------------------------------------- the screens (section 2.3 of the decision)
HOSTILE = "<img src=x onerror=alert(1)>\"'&"
# the words a student reads, typed here a second time: a text moved in app.js must be seen
TITRES = {"favorable": "Signaux plutôt favorables pour ses métiers", "regarder": "Métiers à regarder de près",
          "pas_net": "Pas de tendance nette : regardez métier par métier", "non_calcule": "Pas de tendance calculée pour cette formation"}
RAISONS = {
    ("favorable", None): "En moyenne, ses métiers sont moins exposés à l'IA générative que ceux de plus de la moitié des autres formations, et leurs besoins de recrutement sont plus forts.",
    ("regarder", None): "En moyenne, ses métiers sont plus exposés à l'IA générative que ceux de plus de la moitié des autres formations, et leurs besoins de recrutement sont plus faibles.",
    ("pas_net", "milieu"): "Ses métiers se situent au milieu, quels que soient nos réglages.",
    ("pas_net", "partage"): "Nos mesures ne vont pas toutes dans le même sens : nous préférons ne pas trancher.",
    ("non_calcule", "masters"): "Les métiers d'une licence dépendent beaucoup du master choisi ensuite : nous ne donnons pas de tendance d'ensemble.",
    ("non_calcule", "apres_etudes"): "Cette formation mène à des métiers trop divers, ou choisis après d'autres études, pour donner une tendance d'ensemble.",
    ("non_calcule", "peu_de_metiers"): "Trop peu de métiers différents sont reliés à cette formation pour donner une tendance.",
    ("non_calcule", "hors_comparaison"): "Nous lisons ses métiers dans la fiche d'un diplôme du même nom ou d'une formation voisine : ce lien est trop indirect pour donner une tendance."}
# one job, or jobs that share their measures: (message, cause, number of jobs) -> title, reason; the plural sentences are then false
T_UN = "Pas de tendance nette pour ce métier"
R_COMMUNES = "Nos sources donnent les mêmes mesures à plusieurs de ses métiers, ou aucune mesure : c'est trop peu pour donner une tendance."
UN = {("pas_net", "milieu"): (T_UN, "Ce métier se situe au milieu, quels que soient nos réglages."),
      ("pas_net", "partage"): (T_UN, "Pour ce métier, nos mesures ne vont pas toutes dans le même sens. Lisez ses deux réponses ci-dessous."),
      ("non_calcule", "apres_etudes"): (TITRES["non_calcule"], "Notre source relie ce métier à un type de formation, pas à ce diplôme précis : nous ne donnons pas de tendance. Lisez ses deux réponses ci-dessous."),
      ("favorable", None): ("Signaux plutôt favorables pour ce métier", "Ce métier est moins exposé à l'IA générative que ceux de la plupart des autres formations, et ses besoins de recrutement sont un peu plus forts. Nos sources le mesurent avec des métiers voisins.")}
R_PPPE = "Cette licence prépare à un seul métier, après un master et un concours : nous ne donnons pas de tendance d'ensemble."
L_LICENCES = "Nous ne jugeons pas les licences, les prépas et les grandes écoles : cela ne veut pas dire que leurs métiers sont mieux placés."
AJOUTS = {"favorable": "Ce n'est ni une promesse d'emploi, ni une raison suffisante de choisir cette formation. De nos deux messages, c'est le plus fragile. Les robots et les machines ne sont pas comptés.",
          "regarder": "Si la formation vous plaît, gardez-la : demandez-vous surtout lequel de ces métiers vous visez. Exposé veut dire que l'IA peut faire ou aider une partie des tâches, pas que le métier va disparaître. " + L_LICENCES,
          "pas_net": "Ce n'est ni un bon ni un mauvais signe.", "non_calcule": "Ce n'est ni un bon ni un mauvais signe."}
# jury of 28 December 2026: too few jobs is our rule's silence, never « ni un bon ni un mauvais signe » above jobs that all point one way
A_PEU = {True: "Ce silence vient de notre règle, pas des résultats de ce métier : lisez ses deux réponses ci-dessous.", False: "Ce silence vient de notre règle, pas des résultats de ces métiers : lisez les deux réponses de chacun ci-dessous."}
L_AUTRES, L_PLUS = "Ce diplôme peut mener à d'autres métiers.", "Avec un diplôme de plus, d'autres métiers s'ouvrent."
L_NOTE = "Chaque métier mesuré compte autant, même s'il embauche peu de diplômés. Un métier aux données insuffisantes ne compte pas."
L_TAUX = "Les besoins de recrutement sont un taux, pas un nombre de postes. Un grand métier peut avoir un taux faible et offrir beaucoup de postes. La plupart des postes remplacent des départs."
L_UN = "Ce message parle du métier accessible avec ce diplôme seul."
L_ESSAIS = ("La formation doit rester parmi les 30 % les mieux ou les moins bien placées dans au moins 8 tirages de poids sur 10. Elle doit y rester aussi dans six autres calculs, où une source est retirée ou remplacée. "
            "La mesure de l'OCDE n'en fait pas partie : si la formation y perd sa place, nous le disons.")
L_TOUS = "C'est une estimation sur des métiers, pas un avis sur vous, sur la formation ou sur l'établissement."
L_NET = "Nous n'avons pas encore pu vérifier ce message sur l'emploi des diplômés."
L_OCDE = "Une autre mesure de l'IA, celle de l'OCDE, ne confirme pas ce message : prenez-le avec plus de prudence."
L_SEUL = "Ce message parle des métiers accessibles avec ce diplôme seul."
L_ABSENT = "Aucun taux d'emploi publié pour cette formation."
L_SAISON = "Notre méthode a changé pendant l'hiver 2026-2027. Ce n'est pas une nouvelle sur ces métiers."
L_DETAIL = ("postes à pourvoir prévus par rapport au nombre d'emplois du métier (Cedefop 2035, Métiers 2030) et part des recrutements jugés difficiles (enquête BMO 2026). "
            "Un recrutement difficile peut aussi venir du salaire ou des conditions de travail.")
INTERDITS = re.compile(r"(?i)\bprotég|\bsûre?s?\b|sécurité|\bgaranti|à l'abri|\bmenac|grande partie des tâches|\bchances?\b(?! d'(?:admission|emploi))|\bprobabilité")
VIEUX_MOTS = re.compile(r"(?i)très robuste|plus robuste\b|(?<!de )\brobuste\b(?! 2035)|dans la moyenne|très exposée?\b|\bplus exposée\b")
JS_CARTE = ("fmt", "ROB_MANQUE", "robManque", "robManqueHtml", "ROB_MSG", "robMsg", "ROB_SCEN", "ROB_CONF", "robNum", "ROB_POURQUOI", "robPourquoi", "ROB_AJOUT", "robAjout",
            "robDit", "ROB_SAISON", "robSaison", "robSuite", "ownInsertion", "robButChiffre", "robPub", "ROB_EXPO", "ROB_RECRUT", "robDeux", "robMetiers", "ROBF_METHODE", "ROBF_VOISINE", "robVoisine",
            "ROBF_LIEN", "robJobs", "robN", "robfFaits", "pc1d", "promoTxt", "robPc", "robInsPublie", "ROBF_ABSENT", "ROBF_TITRE", "formationRobustesseCard")
JS_VOEUX = ("ROB_MANQUE", "robManque", "ROB_MSG", "robMsg", "robDecode", "robVoeuxCard")


def js_prog(c: "Ctx", noms, corps: str) -> str:
    manque = [n for n in noms if not RB.top(c.src["js"], n)]
    if manque:
        raise AssertionError(f"missing from app.js: {manque}")
    return RB.STUB + "\nconst H = 18; const localIso = () => '2026-12-27';\n" + "\n".join(RB.top(c.src["js"], n) for n in noms) + "\n" + corps


def texte(h: str) -> str:
    t = re.sub(r"</?(?:p|li|ul|h\d|div|summary|details|table|tr|td|th|br)\b[^>]*>", "\n", h)
    t = html.unescape(re.sub(r"<[^>]+>", "", t)).replace("\xa0", " ").replace("\u202f", " ")
    return re.sub(r"[ \t]+", " ", t)


def longues(t: str, borne: int = 30) -> list:
    """Sentences over 30 words (a line break of the page ends one; a colon does not)."""
    return [p.strip()[:90] for bloc in t.split("\n") for p in re.split(r"(?<=[.!?])\s+", bloc)
            if len([w for w in re.split(r"[\s«»:;()]+", p) if re.search(r"\w", w)]) > borne]


def bloc(message, cause=None, **kw) -> dict:
    d = {"model_version": "2027.13-f", "methode": "direct", "score": {"median": 60.0, "min": 57.0, "max": 60.4, "dependance_scenario": True},
         "scenarios": {"S1": 57.0, "S2": 60.0, "S3": 60.4}, "composantes": {"metiers": 65.0, "insertion": None, "diversite": 67.0, "competences": 34.0},
         "confiance": {"niveau": "moyenne", "valeur": 0.62, "fraicheur": 0.9, "donnees_observees": 0.96, "accord_sources": 0.62, "couverture": 0.85},
         "metiers": {"n": 2, "n_notes": 2, "n_haut": 1, "n_bas": 1, "principaux": [
             {"id": "MET.1", "nom": "un métier", "poids": 1, "exposition_ia": "plus_faible", "recrutement": "proches", "confiance_reduite": False},
             {"id": "MET.2", "nom": "deux", "poids": 1, "exposition_ia": None, "recrutement": None, "confiance_reduite": False}]},
         "competences": {"n": 100, "part_portable": 0.34, "numeriques": 6, "ecologiques": 0}, "diplome_seul": {"n": 2, "n_notes": 2, "n_haut": 1, "n_bas": 1, "mediane": 60.0},
         "rncp": {"fiche": "RNCP38362", "lien": "titre", "apprentissage": True, "intitule": "Titre", "blocs": ["Bloc un"]},
         "message": message, "cause": cause, "ocde_confirme": True if message in NETS else None}
    d.update(kw)
    return d


def cartes(c: "Ctx", cas: list) -> list | None:
    """[(block, {"d": page data, "r": record} or None, day)] -> the cards' HTML, built by the page's own functions."""
    prog = js_prog(c, JS_CARTE, """
      const L = JSON.parse(require('fs').readFileSync(0, 'utf8'));
      process.stdout.write(JSON.stringify(L.map(([b, p, j]) => formationRobustesseCard(b, p ? robPub(p.d, p.r) : undefined, j || undefined))));""")
    return RB.node(prog, cas)


BTS = {"d": {"insertion": {"annee": "cumul 2023-2024", "rows": [{"taux_poursuite": 55.0, "taux_emploi_6_mois": 55.0}]}}, "r": {"fili": "BTS"}}
BTS2 = {"d": {"insertion": {"annee": "cumul 2023-2024", "rows": [{"taux_poursuite": 41.0}, {"taux_poursuite": 62.5}, {"taux_poursuite": None}]}}, "r": {"fili": "BTS"}}
BUT_U = {"d": {"but": {"kinds": {"poursuite": {"taux_poursuite": 62.9, "cohort": 2021}}, "national": {"poursuite": {"taux_poursuite": 70.0, "cohort": 2021}}}}, "r": {"fili": "BUT"}}
BUT_F = {"d": {"but": {"kinds": {}, "national": {"poursuite": {"taux_poursuite": 70.0, "cohort": 2021}}}}, "r": {"fili": "BUT"}}
VIDE = {"d": {}, "r": {"fili": "BTS"}}
IFSI = {"d": {}, "r": {"fili": "IFSI"}}


@check("MS10 the card: the four states and their reasons word for word, title and reason first, each fixed line exactly when it is due")
def ms10(c: Ctx):
    bad, cas = [], [(bloc(m, k), VIDE, None) for m, k in RAISONS]
    out = cartes(c, cas)
    if out is None:
        return True, "node absent: not run"
    for (m, k), h in zip(RAISONS, out):
        t = texte(h)
        lead = t.split("Voir ses")[0].split("Les deux métiers reliés à ce diplôme dans nos sources")[0]
        pos = [lead.find(x) for x in ("Les métiers visés d'ici 2035", "Repère Robustesse 2035, estimation de SupCompass.", TITRES[m], RAISONS[m, k], A_PEU[False] if k == "peu_de_metiers" else AJOUTS[m], L_TOUS)]
        if -1 in pos or pos != sorted(pos):
            bad.append((m, k, "a text missing or out of order", pos))
        if re.search(r'class="[^"]*\bech\b|--sec|--cib|--amb|⚠|class="[^"]*(?:warn|alert|badge-)', h.split("<details")[0]):
            bad.append((m, k, "a gauge, a zone colour or a warning on the message"))
        if (L_NET in t) != (m in NETS) or (L_SEUL in t) != (m in NETS) or (L_PLUS in t) != (m in NETS) or (L_NOTE in t) != (m in NETS) or L_OCDE in t or L_ABSENT not in t or L_SAISON in t:
            bad.append((m, k, "a conditional line said or missing out of turn"))
        if L_DETAIL not in t or L_TAUX not in t:
            bad.append((m, k, "the two sources of the recruitment answer are not said"))
        if L_AUTRES not in t or L_ESSAIS not in t or "Ces essais portent sur la place de la formation" not in t:
            bad.append((m, k, "two jobs of ours taken for all of them, or trials said of the whole message"))
        # no trend given: no share of robust jobs nor a score that replaces it, inside the folds either
        if ("2 métiers : 1 parmi les 20 %" in t) == (m == "non_calcule") or ("Score médian de ces métiers" in t) == (m == "non_calcule") or ("ce score ne la remplace pas" in t) != (m == "non_calcule") or "points d'écart" in t:
            bad.append((m, k, "a fold gives the trend the message refuses"))
        if "Exposition à l'IA générative : plus faible. Besoins de recrutement : proches." not in t or "Données insuffisantes." not in t:
            bad.append((m, k, "a job without its two answers, or an unknown one without its reason"))
        if [x for x in TITRES.values() if x in t] != [TITRES[m]]:
            bad.append((m, k, "two messages on one card"))
    # the conditional lines, one by one
    net = lambda **kw: bloc("regarder", **kw)  # noqa: E731
    lignes = [((net(ocde_confirme=False), VIDE, None), [TITRES["regarder"], L_OCDE], []), ((bloc("favorable", ocde_confirme=False), IFSI, None), [TITRES["favorable"], L_OCDE], [L_SEUL]),
              ((bloc("pas_net", "partage", ocde_confirme=False), VIDE, None), [TITRES["pas_net"]], [L_OCDE]), ((net(ocde_confirme=None), VIDE, None), [], [L_OCDE]),
              ((net(), BTS, None), [L_SEUL + " Dans cet établissement, 55 % des élèves de dernière année ont continué leurs études (sortis en 2023-2024, Inserjeunes)."], []),
              ((net(), BTS2, None), ["entre 41 et 62,5 % des élèves de dernière année ont continué leurs études, selon l'option ou la voie (sortis en 2023-2024, Inserjeunes)."], []),
              ((net(), BUT_U, None), [L_SEUL + " Dans cette université, 62,9 % des diplômés de BUT ont continué leurs études l'année suivante (toutes spécialités, entrés en 2021, ministère de l'Enseignement supérieur)."], []),
              ((net(), BUT_F, None), ["En France, 70 % des diplômés de BUT"], ["Dans cette université"]),
              ((bloc("pas_net", "partage"), BTS, None), [], [L_SEUL]),
              ((net(), {"d": {"observee": {"emploi": {"kind": "publie", "taux": 80}}}, "r": {"fili": "IFSI"}}, None), [], [L_ABSENT]),
              ((net(), {"d": {"observee": {"emploi": {"kind": "estime", "taux": 80}}}, "r": {"fili": "IFSI"}}, None), [L_ABSENT], []),
              ((net(), VIDE, "2026-12-31"), [], [L_SAISON]), ((net(), VIDE, "2027-01-01"), [L_SAISON], []), ((bloc("pas_net", "milieu"), VIDE, "2027-08-31"), [L_SAISON], []), ((net(), VIDE, "2027-09-01"), [], [L_SAISON])]
    for (x, voulu, exclu), h in zip(lignes, cartes(c, [x for x, _, _ in lignes])):
        t = re.sub(r"\s*\n\s*", " ", texte(h))
        bad += [(x[0]["message"], x[1]["r"], x[2], "missing", v[:60]) for v in voulu if v not in t] + [(x[0]["message"], x[2], "out of turn", v[:60]) for v in exclu if v in t]
    # a list too long to fold in sight, a borrowed block, no score, an unknown message
    dix = [{"id": f"MET.{i}", "nom": f"m{i}", "exposition_ia": "plus_forte", "recrutement": "plus_faibles", "confiance_reduite": i == 3} for i in range(10)]
    plein, aucun, inconnu, voisin, un = cartes(c, [(net(metiers={"n": 10, "n_notes": 10, "n_haut": 0, "n_bas": 9, "principaux": [], "liste": dix}), VIDE, None),
        (bloc(None, score=None, scenarios=None, manque={"cle": "ia_inconnue"}), VIDE, None), (bloc("constructor"), VIDE, None),
        (bloc("non_calcule", "apres_etudes", voisine={"regle": "bachelor_cycle_ingenieur", "code": "12", "libelle": "x"}), IFSI, None),
        (bloc("favorable", metiers={"n": 1, "n_notes": 1, "n_haut": 0, "n_bas": 0, "principaux": [{"id": "MET.9", "nom": "ortho", "exposition_ia": "plus_faible", "recrutement": "proches"}]}, metier_seul={"id": "MET.9", "nom": "ortho"}), IFSI, None)])
    if "<summary>Voir ses 10 métiers, un par un</summary>" not in plein or plein.count("<li><a href=\"#/metiers/MET.") != 10 or plein.count("(confiance réduite)") != 1:
        bad.append("a long list is not given job by job, folded")
    if any(x in texte(aucun) for x in TITRES.values()) or "Données insuffisantes pour une estimation fiable" not in aucun or L_TOUS in texte(aucun):
        bad.append("a message without a score")
    if "[native code]" in inconnu or "Ce repère n'est pas encore calculé" not in inconnu or "undefined" in inconnu:
        bad.append("an unknown message is not refused")
    if "le passage n'est pas automatique" not in voisin or 'href="#/f/12"' not in voisin:
        bad.append("a borrowed block does not say whose jobs it reads")
    if "<h3>Un seul métier visé</h3>" not in un or L_AUTRES in un or L_TAUX not in re.sub(r"<details.*?</details>", "", plein, flags=re.S) or "les deux peuvent différer" not in un:
        bad.append("a one-profession diploma: its job and the two scales are not said")
    # one job, or several that our sources do not tell apart: never a sentence that the list below contradicts
    un = {"n": 1, "n_notes": 1, "n_haut": 0, "n_bas": 0, "principaux": [{"id": "MET.9", "nom": "ergothérapeute", "exposition_ia": "plus_faible", "recrutement": "proches"}]}
    cinq = {"n": 5, "n_notes": 3, "n_haut": 0, "n_bas": 0, "principaux": dix[:5]}
    speciaux = [(bloc(m, k, metiers=un, methode="famille" if k == "apres_etudes" else "direct"), t, x) for (m, k), (t, x) in UN.items()]
    speciaux += [(bloc("non_calcule", "peu_de_metiers", metiers=cinq), TITRES["non_calcule"], R_COMMUNES), (bloc("non_calcule", "peu_de_metiers", metiers=un), TITRES["non_calcule"], RAISONS["non_calcule", "peu_de_metiers"]),
                 (bloc("non_calcule", "masters", voisine={"regle": "pppe_professeur_ecoles"}, metiers=un), TITRES["non_calcule"], R_PPPE)]
    for (b, titre, raison), h in zip(speciaux, cartes(c, [(b, IFSI, None) for b, _, _ in speciaux])):
        t = texte(h)
        if titre not in t or raison not in t or [x for x in RAISONS.values() if x in t and x != raison]:
            bad.append((b["message"], b["cause"], b["metiers"]["n"], "a reason the card contradicts"))
        seul = (b.get("voisine") or {}).get("regle") == "pppe_professeur_ecoles"
        if b["metiers"]["n"] == 1 and (("Un seul métier visé" in t) != seul or ("Le seul métier relié à ce diplôme dans nos sources" in t) == seul or (L_AUTRES in t) == seul or "Son métier" in t):
            bad.append((b["cause"], "the only job our sources link, said the diploma's only one"))
        if b["cause"] == "peu_de_metiers" and (A_PEU[b["metiers"]["n"] == 1] not in t or AJOUTS["non_calcule"] in t):
            bad.append((b["metiers"]["n"], "too few jobs: the silence said neutral"))
        if b["metiers"]["n"] == 1 and re.search(r"trop divers|métier par métier|souvent après d'autres études|(?<!plusieurs de )ses métiers se", t):
            bad.append((b["cause"], "several jobs said of one"))
    t = texte(cartes(c, [(bloc("favorable", metiers=un), VIDE, None)])[0])
    if L_UN not in t or L_SEUL in t or L_NOTE in t:
        bad.append("a BTS made for one profession: several jobs said")
    # the /100 score is not the message: said before the figure; one job loses the variety's points; never « -0 »
    h = cartes(c, [(bloc("favorable", metiers=un, composantes={"metiers": 65.0, "insertion": None, "diversite": -0.0, "competences": -0.2}), IFSI, None)])[0]
    t = texte(h)
    if not 0 < t.find("Ce score ne donne pas le message, et ne sert pas à comparer deux formations") < t.find("Score : 60 sur 100") or "y perd les points de la diversité" not in t or "-0" in t or "−0" in t:
        bad.append("the /100 score: its warning, its one-job line or its « -0 »")
    if "y perd les points de la diversité" in texte(out[0]):
        bad.append("the one-job line on a diploma of two jobs")
    # a BUT whose rates are masked publishes no employment figure
    lig = {"tx_sortants_en_emploi_sal_fr_18": None, "tx_sortants_en_emploi_stable_18": None}
    for ins, publie in (({"specialite": lig}, False), ({"specialite": lig, "total": {**lig, "tx_sortants_en_emploi_sal_fr_18": 71.0}}, True), ({"specialite": {**lig, "tx_sortants_en_emploi_stable_18": 60.0}}, True), ({"france_specialite": {**lig, "tx_sortants_en_emploi_stable_18": 60.0}}, False)):
        h = cartes(c, [(net(), {"d": {"but": {"insertion": ins}}, "r": {"fili": "BUT"}}, None)])[0]
        vu = ins.get("specialite") or ins.get("total") or ins.get("france_specialite")
        if (L_ABSENT not in texte(h)) != publie or (", insertion publiée</summary>" in h) != any(x is not None for x in vu.values()) or "poursuite d'études publiée" in h:
            bad.append(("a BUT's masked rates", ins))
    # a BTS that publishes only its further study: the fold says so
    for lignes_bts, dit in (([{"taux_poursuite": 41.0}], ", poursuite d'études publiée</summary>"), ([{"taux_poursuite": 41.0, "taux_emploi_6": 60.0}], ", insertion publiée</summary>"), ([{"taux_poursuite": None}], "Débouchés et compétences</summary>")):
        if dit not in cartes(c, [(net(), {"d": {"insertion": {"annee": "cumul 2023-2024", "rows": lignes_bts}}, "r": {"fili": "BTS"}}, None)])[0]:
            bad.append(("a BTS's fold", dit))
    return not bad, bad[:6] or f"{len(cas) + len(lignes) + len(speciaux) + 10} cards"


@check("MS11 the words: at most 30 a sentence, none of the banned ones, no old level word for a formation, nothing hostile unescaped")
def ms11(c: Ctx):
    cas = [(bloc(m, k, ocde_confirme=False if m in NETS else None), p, "2027-02-01") for m, k in RAISONS for p in (BTS2, BUT_U, IFSI)]
    cas += [(bloc("non_calcule", "hors_comparaison", voisine={"regle": r, "code": "12", "libelle": "Licence - X"}), VIDE, None) for r in
            ("cmi_licence", "mise_a_niveau_bts_mhr", "bachelor_cycle_ingenieur", "cupge_cpge", "pppe_professeur_ecoles")]
    cas += [(bloc("non_calcule", "hors_comparaison", methode="certification", certification={"via": "succession", "intitule": "Titre"}), VIDE, None),
            (bloc("non_calcule", "masters", methode="poursuite", master={"n_masters": 2, "n_admis": 26, "insertion_masters": 1, "apres_master": {"n": 8, "n_notes": 7, "n_haut": 1, "n_bas": 0, "mediane": 74.6}}), IFSI, None),
            (bloc("non_calcule", "apres_etudes", methode="famille"), IFSI, None),
            *[(bloc(m, k, metiers={"n": n, "n_notes": n, "n_haut": 0, "n_bas": 0, "principaux": [{"id": f"MET.{i}", "nom": "m", "exposition_ia": "proche", "recrutement": "proches"} for i in range(n)]},
                    voisine={"regle": "pppe_professeur_ecoles"} if k == "masters" else None), IFSI, None)
              for m, k, n in (("pas_net", "milieu", 1), ("pas_net", "partage", 1), ("non_calcule", "apres_etudes", 1), ("non_calcule", "peu_de_metiers", 3), ("non_calcule", "masters", 1), ("favorable", None, 1))], ({"absent": "bachelor_ecole_ingenieur"}, VIDE, None)]
    out = cartes(c, cas)
    if out is None:
        return True, "node absent: not run"
    bad = []
    for (b, _, _), h in zip(cas, out):
        t = texte(h)
        # the skills and the diploma's own titles are quoted from the RNCP; the 20 % shares speak of jobs, said as such
        u = re.sub(r"(?:parmi|dont) les 20 % (?:de métiers )?les (?:plus|moins) robustes|parmi les 20 % de métiers les plus robustes", "", t)
        bad += [(b.get("message"), b.get("cause"), "banned", x.group(0)) for x in INTERDITS.finditer(u)]
        bad += [(b.get("message"), b.get("cause"), "old level", x.group(0)) for x in VIEUX_MOTS.finditer(u)]
        bad += [(b.get("message"), b.get("cause"), "too long", x) for x in longues(t)]
        bad += [(b.get("message"), "tutoiement") for _ in re.finditer(r"(?i)\b(?:tu|ton|ta|tes|toi)\b", t)]
    H = HOSTILE
    m = {"n": 2, "n_notes": 2, "n_haut": 0, "n_bas": 0, "principaux": [{"id": H, "nom": H, "exposition_ia": H, "recrutement": "proches"}, {"id": "MET.1", "nom": None}]}
    mal = [(bloc("regarder", H, metiers=m, model_version=H, methode=H, rncp={"fiche": H, "lien": H, "intitule": H, "blocs": [H]}, voisine={"regle": H, "code": H, "libelle": H},
                 certification={"via": "succession", "intitule": H}), {"d": {"insertion": {"annee": H, "rows": [{"taux_poursuite": 50, "promo": H, "option": H, "voie": H}]}}, "r": {"fili": "BTS"}}, None),
           (bloc(H, H), VIDE, None), (bloc("non_calcule", "toString"), VIDE, None), (bloc("regarder", metiers={**m, "principaux": [], "liste": m["principaux"]}), {"d": {"but": {"kinds": {"poursuite": {"taux_poursuite": 50, "cohort": H}}}}, "r": {"fili": "BUT"}}, None)]
    for h in cartes(c, mal):
        if "<img" in h or "[native code]" in h or re.search(r"=\"[^\"]*\"'&", h):
            bad.append(("hostile", h[max(0, h.find("<img") - 60): h.find("<img") + 40]))
    # the method pages: what is not known is said, in the same plain words; never a claim that the stability test is passed
    mr = c.module("mr")
    # the figures follow the stored block, the seed's noise never chooses the side of the bar, a failed test A is said (v63)
    vrai, dires = mr._messages_mesures, {}
    faux = {"n": 100, "juges": 50, "comptes": {"favorable": 4, "regarder": 9}, "assemblages": {"favorable": 7, "regarder": 9}, "exposition_ocde": {"nets_gardes": 0.41, "favorables_gardes": 0.0, "regarder_gardes": 0.5608}}
    for v, marge in ((0.892, 0.014), (0.903, 0.005), (0.88, 0.005), (0.93, 0.005)):
        a = {"formations": 40, "gardees": 30, "parties": 2, "opposees": 3, "assemblages_gardes": 5, "assemblages": 9, "bouges": ["D"], "reussi": v > 0.9}
        mr._messages_mesures = lambda v=v, marge=marge, a=a: {**faux, "test_a": a, "reprises": {"meme": 0.96, "meme_juges": v, "nets_gardes": 0.77, "favorables_gardes": 0.6, "regarder_gardes": 0.8, "opposes": 0, "n": 500,  # noqa: E731
                                                              "marge": marge, "assemblages": {"10032": 0.61, "10015": 0.52, "11411": 0.33, "10963": 0.44, "23015": 0.66}}}
        dires[v] = [re.sub(r"\s+", " ", texte(x)) for x in (mr.stabilite_simple(), mr.messages_html(), mr.page())]
    mr._messages_mesures = vrai
    for v, simple, detail in ((0.892, "C'est à peu près ce que demande notre propre règle : 90 sur 100.", "cette mesure est à peu près à la barre"), (0.903, "C'est à peu près ce que demande notre propre règle : 90 sur 100.", "cette mesure est à peu près à la barre"),
                              (0.88, "C'est moins que les 90 sur 100 que demande notre propre règle.", "cette mesure est en dessous"), (0.93, "C'est plus que les 90 sur 100 que demande notre propre règle.", "cette mesure est au-dessus")):
        s, d, p = dires[v]
        if simple not in s or detail not in d or simple not in p:
            bad.append(("the bar", v, s[:200]))
        if ("Le test A est raté sur les dernières données. 30 formations sur 40 et 5 listes sur 9 gardent leur message. 3 formations passent au message opposé." in d) != (v < 0.9):
            bad.append(("a failed test A not said, or said for nothing", v))
        if not all(x in d for x in ("il tient dans 61 essais sur 100", "Techniques de commercialisation, c'est 52 essais sur 100", "dans 33 essais sur 100", "dans 44 essais sur 100", "dans quatre cas")):
            bad.append(("the fragile mixes", v))
        if "Il repose sur 7 listes de métiers seulement, et le hasard en donnerait presque autant." not in p or "23 messages nets sur 100 disparaissent" not in p or "les métiers viennent d'une autre fiche que la sienne" not in p:
            bad.append(("the simple page's limits", v))
        bad += [("method, too long", x) for x in longues(s + " " + p)]
        if re.search(r"résiste à nos essais|tient à tous les essais", p + " ".join(x[2] for x in mr.CHANGELOG)):
            bad.append("a clear message said to pass every trial")
        # jury of 28 December 2026: only the PLACE is tried; the rule written after the data; the OECD's zero; the comparison's group
        if "un message que s'il tient" in p or p.count("si la formation garde sa place, parmi les mieux ou les moins bien placées, quand nous changeons un peu le calcul") != 2 \
                or "environ 2 messages sur 10 disparaîtraient" not in p or "Nous avons écrit cette règle après avoir vu les données : seuls des chiffres nouveaux pourront la vérifier." not in s \
                or "Aucun message favorable ne le serait, contre 56 messages « à regarder » sur 100." not in s or "Les licences et les prépas y sont aussi" not in p or "pas que le métier va disparaître" not in p:
            bad.append(("the jury's sentences", v))
        if not all(x in d for x in ("dans 66 essais sur 100", "7 des 21 listes concernées", "dont trois ont exactement les mêmes mesures", "dans 17 % des cas environ : un résultat indécis ne validera donc rien", "perdre une seule grande liste")):
            bad.append(("the jury's figures on the method page", v))
        if "seulement seulement" in p:
            bad.append("words")
    if "Notre méthode a changé pendant l'hiver 2026-2027" not in c.src["js"] or "Depuis l'hiver 2026-2027, une formation ne se lit plus" not in dires[0.93][1] or "remplacés en décembre 2026" in re.sub(r"\s+", " ", c.src["mr"]):
        bad.append("two dates for one change of method")
    t = texte(mr.inconnues_html())
    dit = re.sub(r"\s+", " ", t)
    bad += [("method", x) for x in ("Un message stable n'est pas un message vrai. Personne ne sait encore quels métiers l'IA changera d'ici 2035.", "58 %", "jusqu'à 7,5 %", "350 BTS Management commercial opérationnel",
            "Depuis 2022, les métiers les plus exposés ont moins recruté. Le lien avec l'IA n'est pas prouvé.", "+0,03", "les robots et les machines, les salaires, les conditions de travail, les budgets publics",
            "Tous les BTS « à regarder » sont des BTS de services", "Aucun spécialiste extérieur n'a encore relu cette méthode.") if x not in dit]
    bad += [("method, banned", x.group(0)) for x in INTERDITS.finditer(t)] + [("method, too long", x) for x in longues(re.sub(r"(?<!\n)\n(?!\n)", " ", t))]
    if re.search(r"(?i)test de stabilité est réussi(?! :)", dit) or "test de stabilité est réussi : beaucoup" not in re.sub(r"\s+", " ", texte(mr.messages_html())) and mr._messages_mesures().get("n"):
        bad.append("the stability test claimed")
    return not bad, bad[:8] or f"{len(cas)} cards read, {len(mal)} hostile"


@check("MS12 Mes vœux: the message in muted text beside the zone, no colour nor gauge, the reason when there is none, never merged, never sorted")
def ms12(c: Ctx):
    corps = """
      const D = JSON.parse(require('fs').readFileSync(0, 'utf8')); let robAttente = null; const filiTxt = () => "";
      let RECO = { rob: robDecode(D.k) };
      const plein = robVoeuxCard(D.v, (v) => "ZONE" + v.cod_aff_form), sansZone = robVoeuxCard(D.v, null), vide = robVoeuxCard([{ cod_aff_form: "9" }], null), raison = robVoeuxCard([{ cod_aff_form: "5" }], null);
      const dec = [robDecode({ message: { [D.h]: "1", constructor: "2", favorable: "3,,4" } }), robDecode({}), robDecode(null)];
      RECO = null; const attend = robVoeuxCard(D.v, null);
      process.stdout.write(JSON.stringify({ plein, sansZone, vide, raison, dec, attend }));"""
    v = [{"cod_aff_form": str(i), "etablissement": "E" + str(i) + HOSTILE, "filiere": HOSTILE} for i in (3, 1, 4, 2, 5, 9, 6, 7)]
    o = RB.node(js_prog(c, JS_VOEUX, corps), {"k": {"message": {"favorable": "1", "regarder": "2", "pas_net": "3", "pas_net_un": "6", "favorable_un": "7", "non_calcule": "4"}, "manque": {"ia_inconnue": "5"}}, "v": v, "h": HOSTILE})
    if o is None:
        return True, "node absent: not run"
    bad, h = [], o["plein"]
    cel = re.findall(r"<td data-label=\"Ses métiers d'ici 2035\">(.*?)</td>", h)
    veut = [TITRES["pas_net"], TITRES["favorable"], TITRES["non_calcule"], TITRES["regarder"]]
    if [html.unescape(re.sub(r"<[^>]+>", "", x)) for x in cel[:4]] != veut or not all(x.startswith('<span class="muted small">') and x.count("<") == 2 for x in cel):
        bad.append(("cells", cel))
    if not re.search(r"Données insuffisantes : \w", cel[4]) or "Pas d&#39;estimation" not in cel[5] or T_UN not in cel[6] or UN["favorable", None][0] not in cel[7]:
        bad.append(("no message", cel[4:]))
    if "ech" in re.findall(r'class="([^"]*)"', h) or 'class="ech' in h or "<img" in h or re.search(r"style=|zone-|badge", "".join(cel)):
        bad.append("a gauge, a colour or an unescaped string")
    if [x for x in re.findall(r"ZONE(\d)", h)] != ["3", "1", "4", "2", "5", "9", "6", "7"] or "ZONE" in "".join(cel) or "jamais réunis en une seule note" not in h:
        bad.append("the zone merged with the message, or the list re-ordered")
    dit = texte(h)
    if "« Signaux plutôt favorables » : en moyenne, ses métiers sont moins exposés à l'IA générative que ceux de plus de la moitié des autres formations. Leurs besoins de recrutement sont plus forts." not in dit \
            or "« À regarder de près » : c'est l'inverse. En moyenne, ses métiers sont plus exposés à l'IA générative et leurs besoins de recrutement sont plus faibles." not in dit \
            or not dit.find("c'est l'inverse") < dit.find("Zone pour votre profil") or "la page de la formation dit pourquoi" not in dit or L_LICENCES not in dit or "« Signaux plutôt favorables » n'est pas une raison suffisante d'en ajouter un" not in dit:
        bad.append("the two messages are not explained before the table")
    if "ni un bon ni un mauvais signe" not in h or "ZONE" in o["sansZone"] or o["vide"] != "" or "Données insuffisantes" not in o["raison"] or "data-rob-voeux" not in o["attend"]:
        bad.append("the card's edge cases")
    d = o["dec"]
    if d[0]["message"] != {"3": "favorable", "4": "favorable"} or d[1]["message"] or d[2]["message"]:
        bad.append(("decode", d))
    t = texte(h.replace(html.escape(HOSTILE, quote=True).replace("&#x27;", "&#39;"), ""))
    bad += [("banned", x.group(0)) for x in INTERDITS.finditer(t)] + [("old level", x.group(0)) for x in VIEUX_MOTS.finditer(t)] + [("too long", x) for x in longues(t)]
    return not bad, bad[:5] or "eight vœux"


@check("MS13 the search: no robustesse on a card, in a filter nor in a sort; an old link or a kept filter opens, the filter ignored")
def ms13(c: Ctx):
    js, bad = c.src["js"], []
    for n in ("carteCard", "carteMore", "carteGroups", "carteHas", "CARTE_FGROUPS", "CARTE_TRIS", "planBLocal", "viewCompare", "viewCarte"):
        bad += [(n, x) for x in re.findall(r"\brob[A-Z]\w*|\brobn\b|[Rr]obustesse", re.sub(r"(?m)^\s*//.*$|\s//.*$", "", RB.top(js, n)).replace("delete F.robn", ""))]
    if re.search(r"CARTE_ROB|robLevel|robReady", js):
        bad.append("the filter's code is still there")
    if "delete F.robn;" not in js:
        bad.append("a filter kept from a former visit is not dropped")
    lit = RB.top(js, "carteShareRead")
    if "carteGroups()" not in lit:
        bad.append("the shared link is not read group by group")
    prog = ("const carteGroups = () => [['zones', 'Zone', [['cible', 'Cible']]]], MA_VILLE = 'ma ville', CARTE_KMS = [30], CARTE_KM_DEFAULT = 30, carteSelection = () => ({});\n" + lit +
            "\nprocess.stdout.write(JSON.stringify(carteShareRead('q=BTS&f_robn=tres_robuste,robuste&f_zones=cible', {})));")
    o = RB.node(prog, {})
    if o is not None and (o["q"] != "BTS" or o["F"] != {"zones": ["cible"]}):
        bad.append(("an old link", o))
    return not bad, bad[:6] or "cards, filters, links"


@check("MS14 a job keeps its five levels, headed by its place among the jobs; a formation's page lists every job of its diploma, or none")
def ms14(c: Ctx):
    js, bad = c.src["js"], []
    carte = RB.top(js, "robustesseCard")
    if "Sa place parmi les métiers" not in carte or "echelleJauge(n.niv)" not in js or set(CINQ) != set(re.findall(r"\b(tres_robuste|robuste|moyenne|plus_exposee|tres_exposee):", RB.top(js, "ECHELLE_M"))):
        bad.append("the job's five levels or their heading")
    if re.search(r"ECHELLE_M|echelleJauge|metierNiveau", "".join(RB.top(js, n) for n in ("formationRobustesseCard", "robMetiers", "robDeux", "robVoeuxCard", "apresCard"))):
        bad.append("a job's level on a formation's screen")
    rf, con = c.module("rf"), duckdb.connect()
    con.execute("CREATE SCHEMA core; CREATE TABLE core.onisep_link (cod_aff_form VARCHAR, session INT, for_id VARCHAR); CREATE TABLE core.onisep_formation_metier (for_id VARCHAR, met_id VARCHAR); "
                "INSERT INTO core.onisep_link VALUES ('1', 2025, 'A'), ('1', 2025, 'B'), ('1', 2024, 'C'), ('2', 2025, 'A'); "
                "INSERT INTO core.onisep_formation_metier VALUES ('A', 'MET.1'), ('A', 'MET.2'), ('B', 'MET.2'), ('B', 'MET.3'), ('C', 'MET.9')")
    if rf.fiche_metiers(con, "1", 3) != ["MET.1", "MET.2", "MET.3"] or rf.fiche_metiers(con, "1", 4) != [] or rf.fiche_metiers(con, "7", 0) != [] or rf.fiche_metiers(duckdb.connect(), "1", 3) != []:
        bad.append("the diploma's whole list")
    # an apprenticeship offer inherits its diploma's block: Onisep's sheets are linked to the diploma's formations, never to it (Codex, PR 396)
    con.execute("CREATE TABLE core.r35_formation (cod_aff_form VARCHAR, data VARCHAR); CREATE TABLE core.onisep_metier (met_id VARCHAR, nom VARCHAR); "
                "INSERT INTO core.onisep_metier VALUES ('MET.1', 'a'), ('MET.2', 'b'), ('MET.3', 'c')")
    b0 = {"methode": "direct", "message": "regarder", "metiers": {"n": 3, "principaux": []}}
    con.executemany("INSERT INTO core.r35_formation VALUES (?, ?)", [("1", json.dumps(b0)), ("900", json.dumps({**b0, "herite": {"source": "diplome", "formations": 2}})),
                                                                     ("901", json.dumps(b0))])
    vrai, rf.sources_offres, rf._src = (rf.sources_offres, rf._src), lambda _c: {"900": "1", "901": "1"}, lambda k: (k, "core.")
    lus = {x: [j["id"] for j in rf.for_formation(con, x)["metiers"].get("liste") or []] for x in ("1", "900", "901")}
    rf.sources_offres, rf._src = vrai
    if lus != {"1": ["MET.1", "MET.2", "MET.3"], "900": ["MET.1", "MET.2", "MET.3"], "901": []}:
        bad.append(("an offer's jobs", lus))
    if c.real and DB.exists():
        w = duckdb.connect(str(DB), read_only=True)
        vus = 0
        for cod in ("10032", "10014", "10176", "14353", "10011", "10080"):
            p = rf.for_formation(w, cod)
            if not p:
                continue
            l = p["metiers"]["principaux"] or p["metiers"].get("liste") or []
            vus += 1
            if not l or not any(j["exposition_ia"] and j["recrutement"] for j in l) or any(not j["nom"] for j in l) or (p["metiers"].get("liste") and len(l) != p["metiers"]["n"]):
                bad.append((cod, "« regardez métier par métier » without its jobs"))
        if vus < 4:
            bad.append("too few known formations")
        # every page that says « métier par métier » has the whole list below: the offers read theirs in a formation of the very same block
        lignes, listes, muets, autre, offres = reel()["rows"], {}, [], [], 0
        for f, d in lignes.items():
            if d.get("methode") != "direct" or d["metiers"]["principaux"] or not d["metiers"]["n"] or d.get("cause") == "hors_comparaison" or not d.get("message"):
                continue
            s = rf.code_des_metiers(w, f, d)
            if s not in listes:
                listes[s] = len(rf.fiche_metiers(w, s, d["metiers"]["n"]))
            if listes[s] != d["metiers"]["n"]:
                muets.append(f)
            if s != f:
                offres += 1
                if any(lignes[s].get(x) != d.get(x) for x in ("score", "metiers", "message", "cause", "scenarios")):
                    autre.append((f, s))
        if muets or autre or offres < 2000:
            bad.append(("a formation without its jobs, or with another diploma's", len(muets), muets[:3], autre[:3], offres))
        # every kind of card the stored blocks can give: the sentence never contradicts the number of jobs below it
        k = reel()
        both = [m for m, b in k["jobs"].items() if b.get("regime_ia") == "peu_expose" and rf.reponses(b)["exposition_ia"] == "plus_forte"]
        if both:
            bad.append(("« peu exposé » on the job's page, « plus forte » in the lists", both[:4]))
        genres = {}
        for f, d in sorted(k["rows"].items()):
            if d.get("message"):
                n = d["metiers"]["n"]
                genres.setdefault((d["message"], d["cause"], min(n, 3), d["methode"], (d.get("voisine") or {}).get("regle")), []).append(f)
        ch = [(rf.for_formation(w, v[0]), IFSI, None) for v in genres.values()]
        for (g, v), h in zip(genres.items(), cartes(c, ch) or []):
            t = texte(h).split("Détail du calcul")[0]
            if g[2] == 1 and re.search(r"trop divers|métier par métier|souvent après d'autres études", t) or g[2] == 3 and "Trop peu de métiers différents" in t \
                    or "undefined" in t or "null" in t or sum(x in t for x in (*TITRES.values(), T_UN, UN["favorable", None][0])) != 1:
                bad.append((g, v[0], len(v), "the card contradicts its jobs"))
    return not bad, bad[:5] or "jobs"


@check("MS15 crafted: the published re-runs and each build alarm against the second writing; a failed test A and an alarm reach the owner")
def ms15(c: Ctx):
    k, bad = craft(), []
    rm, rd, r0 = c.module("rm"), c.module("rd"), k["regle"]
    if "mesures" not in k:                                  # a third of the formations not judged: « judged » and « all » must differ
        fili = {f: "Licence" if n % 3 == 0 else "BTS" for n, f in enumerate(sorted(k["omega"]))}
        rows = {f: {**d, "message": "non_calcule", "cause": "masters", "ocde_confirme": None} if fili[f] == "Licence" else {**d, **{x: k["lu"][k["regle"].de[f]][x] for x in ("message", "cause", "ocde_confirme")}}
                for f, d in k["rows"].items()}
        k["lus"], k["mesures"] = rows, k["regle"].mesures(rows, 120, 41)
    rows = k["lus"]
    mod = rd.Model(np, k["jobs"], rows, k["omega"])
    vus, lire, n0 = [], rm.lire, rm.N_REPRISES

    def temoin(np_, mod_, w=POIDS, wd=DEM, **kw):
        lu = lire(np_, mod_, w, wd, **kw)
        vus.append((w, wd, kw, lu["centre"]))
        return lu
    rm.lire, rm.N_REPRISES = temoin, 120                    # as many as here: the test's time, not the published setting (MS5)
    try:
        m = rm.mesures(np, mod, rows)
    finally:
        rm.lire, rm.N_REPRISES = lire, n0
    # the same weights in both writings: every re-run starts from ITS OWN places, never from the stored score
    for w, wd, _, centre in vus[:25]:
        moi = r0.bout(r0.moyenne(r0.score(r0.ia(), r0.demande(w=wd), w)))
        faux = [f for f, i in zip(mod.f_ids, mod.f_map) if {0: 1, 1: 0, 2: -1}[int(centre[i])] != moi[r0.de[f]]]
        if len(faux) > 0.002 * len(mod.f_ids):
            bad.append(("a re-run's own places", len(faux)))
            break
    bad += compare_mesures(m, k["mesures"], 120)
    if m["juges"] != sum(d["message"] != "non_calcule" for d in rows.values()) or m["assemblages"] != {x: len({k["regle"].de[f] for f, d in rows.items() if d["message"] == x}) for x in NETS}:
        bad.append(("counts", m["juges"], m["assemblages"]))
    # the alarms: a mix whose jobs have two ISCO codes far apart; a frozen message gone, one kept, one formation that left
    r, nets = k["regle"], sorted(f for f, d in rows.items() if d["message"] in NETS)
    x = next(f for f in nets if rows[f]["message"] == "favorable")
    jobs = json.loads(json.dumps(k["jobs"]))
    touches = [q for q in k["omega"][x] if jobs[q]["score"]]
    for q in touches:
        jobs[q]["isco"] = [{"poids": 1, "exposition": e, "augmentation": jobs[q]["composantes"]["augmentation"], "cedefop_postes": None} for e in (0.02, 0.95)]
    muet = next(f for f, d in rows.items() if d["message"] == "pas_net")
    fige = {"assemblages": [{"message": "favorable", "diplomes": ["A"], "formations": [x, muet, "PARTIE", "SANSBLOC"]}]}
    import tempfile
    with tempfile.TemporaryDirectory() as t:
        p = Path(t) / "gel.json"
        p.write_text(json.dumps(fige))
        bas = {**rows, x: {**rows[x], "confiance": {"valeur": 0.4}}}
        admis = {x: (10, 0, 0), next(f for f in nets if rows[f]["message"] == "regarder"): (30, 5, 0), muet: (0, 15, 8), "SANSBLOC": (0, 0, 0)}
        calme = rm.alarmes(np, mod, rows, admis, p)
        a = rm.alarmes(np, rd.Model(np, jobs, rows, k["omega"]), bas, None, p)
    if calme["isco_fragiles"] or calme["confiance_basse"] or calme["sorties"] != sorted([muet, "SANSBLOC"]) or calme["entrees"] != [f for f in nets if f != x]:
        bad.append(("alarms that should not ring, or not see", {z: v[:3] for z, v in calme.items() if z != "admis_a_regarder"}))
    if calme["admis_a_regarder"] != {"general": 0.75, "techno": 0.25, "pro": 0.0}:
        bad.append(("admits", calme["admis_a_regarder"]))
    jumeaux = [f for f in nets if r.de[f] == r.de[x]]
    if not set(jumeaux) <= set(a["isco_fragiles"]) or a["confiance_basse"] != [x]:
        bad.append(("a message that depends on the ISCO code, or of low confidence, not seen", len(a["isco_fragiles"]), a["confiance_basse"]))
    # what the owner reads: one workflow warning per alarm, and nothing when all is quiet
    ta = rm.test_a(fige, rows)
    dit = rm.alertes({"alarmes": a, "test_a": ta})
    if len(dit) != 5 or "test A raté" not in dit[0] or rm.alertes({"alarmes": {"entrees": [], "admis_a_regarder": {"pro": 1}}, "test_a": {**ta, "reussi": True}}) or rm.alertes(None):
        bad.append(("alerts", dit))
    import contextlib
    import io
    con, sortie = duckdb.connect(), io.StringIO()
    con.execute("CREATE SCHEMA core; CREATE TABLE core.r35_metier (met_id VARCHAR, data VARCHAR); CREATE TABLE core.r35_formation (cod_aff_form VARCHAR, data VARCHAR); CREATE TABLE core.r35_cedefop (isco2 VARCHAR, postes DOUBLE)")
    rd.compute = lambda *z, **zz: {"messages": {"alarmes": a, "test_a": ta}}
    with contextlib.redirect_stdout(sortie):
        rd.build(con, None, {})
    if sum(ln.startswith("::warning ") for ln in sortie.getvalue().splitlines()) != 5:
        bad.append(("the build warns nobody", sortie.getvalue()[:200]))
    src = c.src["rd"]
    con.execute("CREATE TABLE core.formation_year (cod_aff_form VARCHAR, session INT); INSERT INTO core.formation_year VALUES ('1', 2025), ('2', 2024)")
    if rd.codes_campagne(con) != {"1"} or rd.codes_campagne(duckdb.connect()) != set():
        bad.append("the latest campaign's codes")
    if 'out["messages"]["test_a"] = RM.test_a(json.loads(RM.GEL.read_text(encoding="utf-8")), forms, codes_campagne(con))' not in src:
        bad.append("test A is not run by the build")
    return not bad, bad[:5] or f"{len(rows)} formations, re-runs {m['reprises']['meme_juges']} against {k['mesures']['reprises']['meme_juges'][0]:.4f}; 5 alerts"


# ----------------------------------------------------------------------------------------------------------------- mutants
MUTANTS = (
    ("rm", "five readings of six accepted", "np.all([lect[k] == centre for k in LECTURES], axis=0)", "np.sum([lect[k] == centre for k in LECTURES], axis=0) >= 5", "MS1"),
    ("rm", "the arbitration reading dropped", '"sans_aei", "sans_arbitrage")', '"sans_aei")', "MS1"),
    ("rd", "the arbitration reading keeps the Dares' choice", '"ced": mod.dem["ced_brut"], "m2030": mod.dem["m2030_brut"]', '"ced": mod.dem["ced"], "m2030": mod.dem["m2030"]', "MS1"),
    ("rm", "jobs counted raw, twins included", "return len({json.dumps([", "return len({m + json.dumps([", "MS2"),
    ("rm", "licences let through", 'LICENCES = ("Licence", "Licence_Las")', "LICENCES = ()", "MS2"),
    ("rm", "the L.AS let through", 'LICENCES = ("Licence", "Licence_Las")', 'LICENCES = ("Licence",)', "MS2"),
    ("rm", "the net AI term in place of the raw exposure", "places(np, -np.round(np.round(mod.W @ exp, 9), 4), poids)", "places(np, np.round(np.round(mod.W @ ia, 9), 4), poids)", "MS1"),
    ("t", "test B: an error per family, not per domain", "grappes = np.array([s[[f[0] == q for f in noms]].sum() for q in dom])", "grappes, dom = s, list(noms)", "MS4"),
    ("t", "test B: formations vote, not mixes", "for f in noms] for a in gel[\"assemblages\"]])\n    fav = np.array([a[\"message\"] == \"favorable\" for a in gel[\"assemblages\"]])",
     "for f in noms] for a in gel[\"assemblages\"] for _ in a[\"formations\"]])\n    fav = np.array([a[\"message\"] == \"favorable\" for a in gel[\"assemblages\"] for _ in a[\"formations\"]])", "MS4"),
    ("rm", "one half true is enough", "haut = (mieux_e >= MOITIE) & (mieux_d >= MOITIE)", "haut = (mieux_e >= MOITIE) | (mieux_d >= MOITIE)", "MS1"),
    ("rm", "the draws forgotten", "net = (centre != MILIEU) & poids_ok & sources & moities", "net = (centre != MILIEU) & sources & moities", "MS1"),
    ("rm", "the OECD decides", "& sources & moities\n", "& sources & moities & (lect[CONTROLE] == centre)\n", "MS1"),
    ("rm", "ends of 20 %", "PART = 0.30 ", "PART = 0.20 ", "MS1"),
    ("rm", "a mix counted once, whatever its formations", "poids = np.bincount(mod.f_map, minlength=len(mod.W)).astype(float)\n    exp = mod.exp", "poids = np.ones(len(mod.W))\n    exp = mod.exp", "MS1"),
    ("rm", "« milieu » said without the readings", "& (tient_milieu >= seuil) & sources}", "& (tient_milieu >= seuil)}", "MS1"),
    ("rm", "a borrowed block judged", 'or "hors_comparaison")\n    for cod in herites', 'or "partage")\n    for cod in herites', "MS2"),
    ("rm", "a diploma with two answers copied", "m = lus.pop() if len(lus) == 1 else", "m = lus.pop() if lus else", "MS2"),
    ("rm", "a one-profession diploma silenced", "n < MIN_DISTINCTS and not RF.metier_seul(d)", "n < MIN_DISTINCTS", "MS2"),
    ("rm", "the prépas judged", 'if d.get("methode") == "famille":', 'if d.get("methode") == "rien":', "MS2"),
    ("rm", "a threshold moved after the freeze", "TIRAGES, TENUE, GRAINE = 2000, 0.80, 2027", "TIRAGES, TENUE, GRAINE = 2000, 0.79, 2027", "MS5"),
    ("rf", "the five levels sent to the formation's page", 'for k in ("echelle", "repere",', 'for k in ("repere",', "MS3"),
    ("rf", "the rank in the filière sent again", 'for k in ("echelle", "repere", "repere_national"', 'for k in ("echelle", "repere_national"', "MS3"),
    ("rf", "a list of jobs of another warehouse", "return ids if len(ids) == n else []", "return ids", "MS14"),
    ("rf", "an older campaign's sheets read", "AND l.session = (SELECT max(session) FROM core.onisep_link) ", "", "MS14"),
    ("js", "the OECD line dropped", "r.ocde_confirme === false ?", "r.ocde_confirme === 0 ?", "MS10"),
    ("js", "the OECD line removes the message", "titre = s ? robMsg(", "titre = s && r.ocde_confirme !== false ? robMsg(", "MS10"),
    ("js", "a silence that ignores its cause", "robDit(ROB_POURQUOI, robPourquoi(r))", "robDit(ROB_POURQUOI, net ? m : \"partage\")", "MS10"),
    ("js", "« not verified » forgotten", "net ? \"Nous n'avons pas encore pu vérifier ce message sur l'emploi des diplômés.\" : \"\"", "\"\"", "MS10"),
    ("js", "the diploma-alone line on every diploma", "  if (fili !== \"BUT\") return null;", "  if (fili !== \"BUT\") return \"\";", "MS10"),
    ("js", "the share who go on studying averaged", "const a = Math.min(...t), b = Math.max(...t);", "const a = t.reduce((x, y) => x + y) / t.length, b = a;", "MS10"),
    ("js", "an estimate taken for a published employment figure", "e && e.kind === \"publie\"", "e", "MS10"),
    ("js", "the change of method said for ever", "jour >= ROB_SAISON[0] && jour < ROB_SAISON[1]", "jour >= ROB_SAISON[0]", "MS10"),
    ("js", "a gauge back on the message", "<p class=\"rob-lvl\"><strong>${esc(titre)}</strong></p>", "<p class=\"rob-lvl\"><strong>${esc(titre)}</strong> <span class=\"ech\"></span></p>", "MS10"),
    ("js", "the caveats before the reason", "${sous}\n    ${tete}${suite}${ocde}${reserves}", "${sous}\n    ${reserves}${tete}${suite}${ocde}", "MS10"),
    ("js", "the two answers of a job swapped", "Exposition à l'IA générative : ${e}. Besoins de recrutement : ${b}", "Exposition à l'IA générative : ${b}. Besoins de recrutement : ${e}", "MS10"),
    ("js", "an unknown message read on the prototype", "Object.prototype.hasOwnProperty.call(ROB_MSG, k) ? ROB_MSG[k] : \"\"", "ROB_MSG[k] || \"\"", "MS10"),
    ("js", "a banned word", "favorable: \"En moyenne, ses métiers sont moins exposés à", "favorable: \"En moyenne, ses métiers sont protégés de", "MS11"),
    ("js", "an old level word", "Ses métiers se situent au milieu, quels", "Ses métiers sont dans la moyenne, quels", "MS11"),
    ("js", "a job's name unescaped", "${esc(j.nom || j.id)}</a><br>", "${j.nom || j.id}</a><br>", "MS11"),
    ("js", "the published year unescaped", "${p.suite ? ` ${esc(p.suite)}` : \"\"}", "${p.suite ? ` ${p.suite}` : \"\"}", "MS11"),
    ("js", "a colour in Mes vœux", "<span class=\"muted small\">${esc(dit(v.cod_aff_form))}</span>", "<span class=\"badge zone-cible\">${esc(dit(v.cod_aff_form))}</span>", "MS12"),
    ("js", "the zone and the message in one cell", "<td data-label=\"Ses métiers d'ici 2035\"><span", "<td data-label=\"Ses métiers d'ici 2035\">${zoneOf ? zoneOf(v) : \"\"}<span", "MS12"),
    ("js", "Mes vœux without the reason of a missing message", "return m || (x ? `Données insuffisantes : ${x.court}` : \"Pas d'estimation\");", "return m || \"Pas d'estimation\";", "MS12"),
    ("js", "an unknown message kept from the payload", "    if (k === \"message\" && !robMsg(v)) continue;\n", "", "MS12"),
    ("js", "the filter kept from a former visit not dropped", "delete F.robn;", "", "MS13"),
    ("js", "the filter back in the search", "const CARTE_FGROUPS = [", "const CARTE_FGROUPS = [\"robn\", ", "MS13"),
    ("js", "the job's level without its scale", "<h3>Sa place parmi les métiers</h3>", "", "MS14"),
    ("mr", "the random deal not said", "La règle donnait alors 3,4 % de messages favorables en moyenne, et\njusqu'à 7,5 %.", "", "MS11"),
    ("mr", "the contested message not said", "Il touche les 350 BTS Management commercial opérationnel.", "", "MS11"),
    ("rf", "the message missing from the lists", '            acc["message"].setdefault(f"{d[\'message\']}_un" if un else d["message"], []).append(cod)', "            pass", "MS3"),
    ("rf", "a cut of the two answers moved", "COUPES_EXPOSITION, COUPES_DEMANDE = (0.29, 0.40), (47.2, 54.3)", "COUPES_EXPOSITION, COUPES_DEMANDE = (0.29, 0.41), (47.2, 54.3)", "MS3"),
    ("rm", "test A: a mix kept by one formation", "tenus.append(bool(restent) and ok == len(restent))", "tenus.append(ok > 0)", "MS4"),
    ("rm", "test A: 80 % of the formations are enough", "GARDE_MIN, ASSEMBLAGES_MIN = 0.90, 21", "GARDE_MIN, ASSEMBLAGES_MIN = 0.80, 21", "MS4"),
    ("rm", "test A: a formation that lost its message taken for one that left", 'for c in a["formations"] if c in forms or c in campagne]', 'for c in a["formations"] if (forms.get(c) or {}).get("message")]', "MS4"),
    ("rm", "test A: a published formation without a block taken for one that left", 'if c in forms or c in campagne]', 'if c in forms]', "MS4"),
    ("rd", "test A run without the campaign's codes", "forms, codes_campagne(con))", "forms)", "MS15"),
    ("rf", "an offer's jobs looked for under its own code", 'return sources_offres(con).get(cod, cod) if (bloc.get("herite") or {}).get("source") == "diplome" else cod', "return cod", "MS14"),
    ("rf", "any formation given an offer's jobs", 'if (bloc.get("herite") or {}).get("source") == "diplome" else cod', "", "MS14"),
    ("rm", "step A: the family link before the licence", '    if fili in LICENCES:\n        return "masters"\n    if d.get("methode") == "famille":\n        return "apres_etudes"\n',
     '    if d.get("methode") == "famille":\n        return "apres_etudes"\n    if fili in LICENCES:\n        return "masters"\n', "MS2"),
    ("rm", "distinct jobs without the BMO survey", '"m2030", "tension")])', '"m2030")])', "MS2"),
    ("rm", "re-run read on the stored score", "graine=int(rng.integers(1_000_000_000)), publie=False)", "graine=int(rng.integers(1_000_000_000)), publie=True)", "MS15"),
    ("rm", "re-run with the central weights: nothing moves", "lu = lire(np, mod, w, wd, tirages=TIRAGES_REPRISE", "lu = lire(np, mod, tirages=TIRAGES_REPRISE", "MS15"),
    ("rm", "« judged » measured on every formation", '"meme_juges": part(ok, juge)', '"meme_juges": part(ok, np.ones(len(ref), bool))', "MS15"),
    ("rm", "the OECD's and the LIFT's tables swapped", "exp=RD.substituted(np, mod, cle)", 'exp=RD.substituted(np, mod, "lift_centile" if cle == "ocde_exp" else "ocde_exp")', "MS15"),
    ("rm", "the margin of the published share forgotten", "RD.r4(2 * v.std(ddof=1) / len(v) ** 0.5)", "RD.r4(2 * v.std(ddof=1))", "MS15"),
    ("rm", "a mix's kept share not divided by its formations", "tenus[i] / effectif[i] / N_REPRISES", "tenus[i] / N_REPRISES", "MS15"),
    ("rm", "a silent licence counted among a mix's kept messages", "(y == ref) & net, len(mod.W))", "y == ref, len(mod.W))", "MS15"),
    ("rm", "the ISCO alarm never rings", "if tenu[mod.f_map[i]] < TENUE)", "if tenu[mod.f_map[i]] < 0)", "MS15"),
    ("rm", "a lost message never listed", "if (c in forms or c in (admis or {})) and now.get(c) != fige[c])", "if c not in forms and now.get(c) != fige[c])", "MS15"),
    ("rm", "a published formation without a block missing from the alarm", "(c in forms or c in (admis or {}))", "c in forms", "MS15"),
    ("rm", "a failed test A kept quiet", 'if a and not a["reussi"]:', "if False:", "MS15"),
    ("rd", "the alarm printed where nobody looks", "::warning title=Robustesse, messages des formations::", "ALERTE robustesse : ", "MS15"),
    ("rd", "test A not run by the build", '            out["messages"]["test_a"] = RM.test_a(json.loads(RM.GEL.read_text(encoding="utf-8")), forms, codes_campagne(con))', "            pass", "MS15"),
    ("rf", "a job « peu exposé » said « plus forte »", '.get("regime_ia") == "peu_expose":', '.get("regime_ia") == "rien":', "MS3"),
    ("rf", "Mes vœux: « métier par métier » for one job", 'f"{d[\'message\']}_un" if un else d["message"]', 'd["message"]', "MS3"),
    ("js", "one job: several jobs said", 'if (n === 1 && (k === "milieu"', 'if (n === 0 && (k === "milieu"', "MS10"),
    ("js", "one job: « regardez métier par métier »", 'robMsg(unJob && (m === "pas_net" || m === "favorable") ? `${m}_un` : m)', "robMsg(m)", "MS10"),
    ("js", "« ni un bon ni un mauvais signe » above jobs that all point one way", "robDit(ROB_AJOUT, robAjout(r))", "robDit(ROB_AJOUT, m)", "MS10"),
    ("js", "one linked job said to be the diploma's own", "Le seul métier relié à ce diplôme dans nos sources", "Son métier", "MS10"),
    ("js", "no trend, but the shares that give one", 'r.message === "non_calcule" ? robN(m.n)', 'r.message === "x" ? robN(m.n)', "MS10"),
    ("js", "no trend, but the shares three lines below", 'm === "non_calcule" ? robN(r.diplome_seul.n)', 'm === "x" ? robN(r.diplome_seul.n)', "MS10"),
    ("js", "the score not said to replace nothing", "ce score ne la remplace pas", "voici son score", "MS10"),
    ("js", "the trials said of the message", "Ces essais portent sur la place de la formation, pas sur", "Ces essais portent sur le message et", "MS10"),
    ("js", "the licences' silence not said beside « à regarder »", " Nous ne jugeons pas les licences, les prépas et les grandes écoles : cela ne veut pas dire que leurs métiers sont mieux placés.\",\n", "\",\n", "MS10"),
    ("js", "Mes vœux: the licences' silence not said", "Nous ne jugeons pas les licences, les prépas et les grandes écoles : cela ne veut pas dire que leurs métiers sont mieux placés.</p>", "</p>", "MS12"),
    ("js", "a rate of further study announced as jobs", "x.taux_emploi_6 != null", "x.taux_poursuite != null", "MS10"),
    ("mr", "the zero of the OECD hidden behind a mean", 'autre += f" {fav}, contre', 'autre += "" and f" {fav}, contre', "MS11"),
    ("mr", "the message said to pass the trials", "ne donne un message que si la formation garde sa place, parmi les mieux ou les moins bien placées, quand\nnous changeons", "ne donne un message que s'il tient, quand\nnous changeons", "MS11"),
    ("js", "« trop peu de métiers » above five jobs", 'k === "peu_de_metiers" && n >= 3 ? "mesures_communes" : k', "k", "MS10"),
    ("js", "the preparation for one job said to depend on the master", '=== "pppe_professeur_ecoles") return "pppe";', '=== "x") return "pppe";', "MS10"),
    ("js", "one job « souvent après d'autres études »", 'r.methode === "famille" && m.n === 1 ? "famille_un" : r.methode', "r.methode", "MS10"),
    ("js", "a masked BUT rate taken for a published figure", "robButChiffre(but.specialite) || robButChiffre(but.total)", "!!(but.specialite || but.total)", "MS10"),
    ("js", "a fold that promises figures it does not have", '!publie.includes("<strong>") ? "" : bts', '!publie ? "" : bts', "MS10"),
    ("js", "« -0 »", '.replace(/^-0$/, "0")', "", "MS10"),
    ("js", "the score's warning after the figure dropped", "Ce score ne donne pas le message, et ne sert pas à comparer deux formations : il", "Il", "MS10"),
    ("js", "Mes vœux: the two messages not explained", "« À regarder de près » : c'est l'inverse.", "", "MS12"),
    ("mr", "the seed chooses the side of the bar", "return 0 if abs(e) <=", "return 0 if abs(e) < 0 *", "MS11"),
    ("mr", "a failed test A not said on the page", 'if a and not a.get("reussi") else "")', 'if False else "")', "MS11"),
    ("mr", "the fourth silence not said", "La formation n'est pas jugée dans quatre cas.", "La formation n'est pas jugée dans trois cas.", "MS11"),
    ("mr", "the thin favourable side not said to families", "fragile = (f\"<li>", "fragile = (f\"\" and f\"<li>", "MS11"),
    ("rm", "test A: the opposite message tolerated", " and not opposes}", "}", "MS4"),
    ("t", "test B: missing families not counted", '"indécis" if part < COMPARABLES_MIN or confirme == refute', '"indécis" if confirme == refute', "MS4"),
    ("t", "test B: two verdicts at once", "or confirme == refute else", "or (confirme and False) else", "MS4"),
)


def _ok(fn, c) -> bool:
    try:
        return bool(fn(c)[0])
    except Exception:  # noqa: BLE001  (a mutant that breaks the code is caught too)
        return False


@check("MS9 mutation test: each seeded defect is caught")
def ms9(c: Ctx):
    fns = {f.check_name.split()[0]: f for f in CHECKS}
    base = Ctx(c.src)
    # a mutant is caught by a check that passes without it: a check broken for another reason catches nothing
    rate = [f"{k} fails without a mutant" for k in sorted({m[4] for m in MUTANTS}) if not _ok(fns[k], base)]
    for key, name, old, new, chk in MUTANTS:
        if c.src[key].count(old) != 1:
            rate.append(f"{name}: anchor found {c.src[key].count(old)} times")
        elif _ok(fns[chk], Ctx({**c.src, key: c.src[key].replace(old, new)})):
            rate.append(name)
    return not rate, rate or f"{len(MUTANTS)} / {len(MUTANTS)} caught"


def run(real: bool = False, checks: set | None = None) -> list[dict]:
    c, out = Ctx(real=real), []
    for fn in CHECKS:
        if checks and fn.check_name.split()[0] not in checks:
            continue
        try:
            ok, detail = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, detail = False, f"{type(e).__name__}: {e}"
        out.append({"check": fn.check_name, "ok": bool(ok), "detail": detail})
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--checks", default="")
    a = ap.parse_args()
    res = run(a.real, set(a.checks.split(",")) if a.checks else None)
    for r in res:
        print(f"{'PASS' if r['ok'] else 'FAIL'} {r['check']}\n     {str(r['detail'])[:1200]}")
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    sys.exit(main())
