"""Robustesse 2035, pre-registration v4 in SHADOW (owner, 2026-12-07): classifying the formations rule 3.8 leaves without a class.

`docs/robustesse/preenregistrement-v4.md` (frozen, its SHA-256 in `methode_robustesse.PREENREGISTREMENT`) fixes every rule and
threshold below. A formation is read in ONE way, in this order (v4 6):

1. its own figure (rule 3.8 of version 3, `robustesse_regle38`, unchanged);
2. a school (engineering, business): its OWN InserSup row, of the type its Parcoursup title's « Bac + N » names (v4 2);
3. a BTS with no usable Inserjeunes row: the MEDIAN of >= 3 classed BTS of the same title, académie then region then France,
   each value drawn ± the P90 of the leave-one-out errors (v4 3), if the control of v4 3.4 passes;
4. any formation left with outlet jobs: the Dares « Qualité de l'emploi » CDI share and median salary 2023-2025 of its jobs'
   FAP-2021 posts, mapped onto criteria 1 and 2 by RANKS among the own-figure formations of its exit level (v4 4), if the test of
   v4 4.4 passes for that level and that outlet method.

Routes 3 and 4 are ALWAYS shown « Entre X et Y » (`entre2`). Nothing a student reads changes: the result is stored beside the
warehouse (`r4_ombre`, `r4_detail`) and only the method page reads it. Red team `scripts/redteam_emprunts.py` (EM1-EM14).
"""
from __future__ import annotations

import json
import math
import re
import unicodedata
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

from . import robustesse_regle38 as R

VERSION = "rm4"                          # the shadow model of pre-registration v4
SEED = R.SEED                            # 2027
N_DRAWS = R.N_DRAWS                      # v4 4.4: « les 10 000 tirages de la version 3 »
K_PAIRS = 3                              # v4 3.2: at least 3 peers at a level
P_LARGEUR = 90                           # v4 3.2 / 4.3: the width is the 90th centile of the absolute errors
CONTENANCE = 0.85                        # v4 3.4 / 3.5 / 4.4: « Entre X et Y » contains the own class for >= 85 %
GAIN = 0.05                              # v4 3.4 / 3.5 / 4.4: at least 5 points above the naive label
FOLDS = 5                                # v4 4.4: 5 groups, all formations of a title in one group
MIN_METHODE = 200                        # v4 4.1: a method is read only if its test covers >= 200 classed formations
MIN_NIVEAU = 100                         # v4 4.3: fewer than 100 learning formations for a level = no job reading
MIN_BASE_BAC5 = 100                      # v4 2.4: fewer than 100 base schools = no bac+5 profiles
MIN_CONFIRMATOIRE = 100                  # v4 3.5: fewer than 100 BTS in the next vintage = inconclusive
ABANDON_ECOLE = R.ABANDON                # v4 2.3: the school dropout drawn like a BTS's, uniform in [0, 50 %]
PERIODE = "2023-2025"                    # v4 4.2: the only period read
STATUT_CDI = "CDI"

ECOLE_FILI = {"Ecole d'Ingénieur": "ingenieur", "Ecole de Commerce": "commerce"}
# v4 2.2: the InserSup type(s) a school formation reads, by kind and « Bac + N » (warehouse names; « Diplôme d'ingénieurs » is
# InserSup's « Formation ingénieur »). Two types published by the school = no figure.
ECOLE_TYPES = {
    ("ingenieur", 5): ("Diplôme d'ingénieurs",),
    ("ingenieur", 3): ("Diplôme visé niveau bac + 3 ou bac + 4 grade licence", "Diplôme visé niveau bac + 3"),
    ("commerce", 5): ("Diplôme visé niveau bac + 5 grade master", "Diplôme visé niveau bac + 5"),
    ("commerce", 4): ("Diplôme visé niveau bac + 4", "Diplôme visé niveau bac + 3 ou bac + 4 grade licence"),
    ("commerce", 3): ("Diplôme visé niveau bac + 3 ou bac + 4 grade licence", "Diplôme visé niveau bac + 3"),
}
NIVEAU_N = {2: "bac+2", 3: "bac+3", 4: "bac+3", 5: "bac+5"}     # v4 2.3: Bac + 4 reads the bac+3 threshold and profiles
# exit level of a formation read through its jobs, by filière (fixed); other filières: the « Bac + N » of their title, else none
NIVEAU_FILI = {"BTS": "bac+2", "BUT": "bac+3", "Licence": "bac+3", "Licence_Las": "bac+3", "IFSI": "bac+3", "EFTS": "bac+3"}
BTS_RAISONS = ("inserjeunes_masque", "non_rattachee", "plusieurs_lignes")   # v4 3.1
METHODES = ("direct", "poursuite", "famille")                             # v4 4.1
# v4 5: one rule per licence mention (Parcoursup title, read folded -> B1 discipline), validated by the owner (date below), each
# with its source (LICENCE_SOURCE): « master » = the ministry's discipline of the MonMaster master of the SAME title (disci_lib,
# else the grande discipline disci_master); « licence » = the ministry's own discipline of the licence title in « Principaux
# diplômes et formations préparés » (data/sources/sies_licence_disciplines_2024.json, one discipline for the title). Never a near
# name; a double mention only when the ministry itself gives it one discipline (Droit-Économie: « pluridisciplinaire », none).
LICENCE_DISCIPLINE_VALIDEE = "2026-12-07"      # owner, 2026-12-07 (two rounds the same day)
LICENCE_DISCIPLINE: dict[str, str] = {
    # round 1: the same-title master
    "Tourisme": "eco",          # the master; the licence's own row says SHS: the owner kept économie (2026-12-07)
    "Administration publique": "droit",
    "Etudes européennes et internationales": "alsh",
    "Administration et Echanges internationaux": "eco",
    "Sciences cognitives": "alsh",
    "Sciences de la vigne et du vin": "sciences",
    "Théologie": "alsh",        # amends « theology = no discipline » for the robustesse only (owner)
    "Théologie Catholique": "alsh",
    "Théologie Protestante": "alsh",
    # round 2: the licence's own row in the ministry's table
    "Mathématiques et informatique appliquées aux sciences humaines et sociales": "sciences",
    "Sciences sanitaires et sociales": "sciences",
    "Sciences et Humanités": "sciences",
    "Sciences de la transition écologique et sociétale": "sciences",
    "Sciences, Enseignement, Médiation": "alsh",
    "Pluridisciplinaire": "alsh",
    "Sciences et société": "sciences",
    "Santé et société": "alsh",
    "Économie, Science politique": "droit",
    "Droit, Informatique": "droit",
    "Droit, Sciences et Innovation": "sciences",
    "STAPS, Sciences pour l'ingénieur": "sciences",
    "Economie, Mathématiques": "eco",
}
_PAR_MASTER = ("Tourisme", "Administration publique", "Etudes européennes et internationales", "Administration et Echanges internationaux",
               "Sciences cognitives", "Sciences de la vigne et du vin", "Théologie", "Théologie Catholique", "Théologie Protestante")
LICENCE_SOURCE: dict[str, str] = {t: "master" if t in _PAR_MASTER else "licence" for t in LICENCE_DISCIPLINE}

# v4 bac+5 profiles: computed once on the real warehouse by version 3's rule (P10/30/70/90 of the base schools' central values),
# FROZEN here in value before any school's class is read (v4 2.4). None = not computed yet (the build then computes them and the
# page says they are not frozen). Their digest is R.digest of the dict.
# Computed on 2026-12-07 on main's warehouse (286 base schools, promotions 2019-2021), frozen before any school class was read.
PROFILS_BAC5: dict | None = {
    "c1": [58.879185, 62.609955, 67.676203, 72.120229],
    "c2": [56.703254, 62.230852, 77.743953, 78.675022],
    "c3": [0.100435, 0.100435, 0.100435, 0.100435],
}
PROFILS_BAC5_EMPREINTE: str | None = "9812f0b0f08ffd4f7bc32c840edb29d191205edbbcd797f062f7b7308f1dca3c"

ECARTS = (
    ("ecole_poursuite_salaire", "La version 4 ne donne pas de salaire à la part des diplômés d'école qui poursuit ses études : "
     "elle n'entre pas dans le critère 2."),
    ("ecole_programmes", "InserSup publie un seul chiffre par école et par type de diplôme : les programmes d'un même type sont "
     "confondus."),
    ("niveau_sortie", "Une formation lue par ses métiers prend le niveau de sortie de sa filière. C'est bac + 2 pour un BTS, "
     "bac + 3 pour une licence, un BUT, un IFSI ou une EFTS. Une autre filière prend le « Bac + N » de son intitulé. Sans l'un ni "
     "l'autre, elle n'a pas de niveau."),
    ("metiers_salaire", "Une formation de niveau bac+3 ou bac+5 lue par ses métiers sans salaire médian publié pour aucun d'eux n'a "
     "pas de niveau : le critère 2 de son niveau ne peut pas être lu."),
    ("metiers_largeur", "Pendant le test, les largeurs d'un groupe sont apprises sur les quatre autres groupes : écarts de leurs "
     "propres formations au passage par les rangs appris sur eux."),
)


# ------------------------------------------------------------------------------------------------------------ helpers
def fold(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "")
    return " ".join("".join(ch for ch in s if not unicodedata.combining(ch)).lower().split())


def bac_n(title: str | None) -> int | None:
    """The N of « Bac + N » in a Parcoursup title (v4 2.1), else None."""
    m = re.search(r"bac\s*\+\s*(\d)", fold(title or ""))
    return int(m.group(1)) if m else None


def entre2(dist: list[float]) -> list[str]:
    """v4 3.3: ALWAYS two classes, the two most probable ones (a tie to the higher class, as `R.label`); when only one class has
    a probability, its neighbour on the side of « Dans la moyenne », and « Plus exposée » for « Dans la moyenne » itself."""
    order = sorted(range(5), key=lambda i: (-dist[i], -i))
    a, b = order[0], order[1]
    if dist[b] <= 0:
        b = a + 1 if a < 2 else a - 1 if a > 2 else 1
    lo, hi = sorted((a, b))
    return [R.CLASSES[lo], R.CLASSES[hi]]


def contains(lbl: list[str], cls: int) -> bool:
    return R.CLASSES[cls - 1] in lbl


def naive(classes: list[int]) -> list[str]:
    """The naive label: the two most frequent classes (a tie to the higher class), in order."""
    cnt = [sum(1 for c in classes if c == i + 1) for i in range(5)]
    return entre2([x / max(1, len(classes)) for x in cnt])


def median(xs: list[float]) -> float:
    return R.percentile(xs, 50)


# --------------------------------------------------------------------------------------------- Dares (v4 4.2, guard)
def _xlsx_rows(path: Path) -> list[list]:
    """The first sheet of an xlsx as rows of values (shared strings resolved). A minimal reader: the Dares workbooks carry a
    drawing reference openpyxl cannot open."""
    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    with zipfile.ZipFile(path) as z:
        shared = []
        if "xl/sharedStrings.xml" in z.namelist():
            for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", ns):
                shared.append("".join(t.text or "" for t in si.iter(f"{{{ns['m']}}}t")))
        root = ET.fromstring(z.read("xl/worksheets/sheet1.xml"))
    rows = []
    for row in root.iter(f"{{{ns['m']}}}row"):
        vals: dict = {}
        for c in row.findall("m:c", ns):
            ref = re.match(r"([A-Z]+)", c.get("r", "")).group(1)
            col = 0
            for ch in ref:
                col = col * 26 + ord(ch) - 64
            v = c.find("m:v", ns)
            if v is None:
                isv = c.find("m:is", ns)
                val = "".join(t.text or "" for t in isv.iter(f"{{{ns['m']}}}t")) if isv is not None else None
            elif c.get("t") == "s":
                val = shared[int(v.text)]
            elif c.get("t") in ("str", "inlineStr"):
                val = v.text
            else:
                val = float(v.text)
            vals[col - 1] = val
        if vals:
            rows.append([vals.get(i) for i in range(max(vals) + 1)])
    return rows


ALLOWED = {"contrats": ("Code FAP", "Statut", "Période", "Pourcentage"), "salaire": ("Code FAP", "Année", "Salaire médian")}


def read_dares(path: Path, kind: str) -> dict:
    """{FAP-2021 code: value} for PERIODE only (v4 4.2). Only the ALLOWED columns are kept: the headcounts (« Effectif ») and the
    2003-2005 period are NEVER returned (T1-p's guard, v3 2). kind « contrats »: the CDI share in percent; « salaire »: the
    median net monthly salary in euros."""
    rows = _xlsx_rows(path)
    head = [str(h or "").strip() for h in rows[0]]
    keep = ALLOWED[kind]
    if any(k not in head for k in keep):
        raise ValueError(f"{path.name}: columns {keep} expected, found {head}")
    idx = {k: head.index(k) for k in keep}
    per = "Période" if kind == "contrats" else "Année"
    out = {}
    for r in rows[1:]:
        g = lambda k: r[idx[k]] if idx[k] < len(r) else None   # noqa: E731
        if str(g(per) or "").strip() != PERIODE:
            continue
        code = str(g("Code FAP") or "").strip()
        if not code:
            continue
        if kind == "contrats":
            if str(g("Statut") or "").strip() != STATUT_CDI or g("Pourcentage") is None:
                continue
            out[code] = float(g("Pourcentage")) * 100
        elif g("Salaire médian") is not None:
            out[code] = float(g("Salaire médian"))
    return out


def dares_files(src: Path) -> dict:
    """The two « Qualité de l'emploi » workbooks under data/sources (by name), or {} when absent."""
    out = {}
    for f in sorted(src.glob("Qualité de l*emploi - *.xlsx")):
        n = fold(f.name)
        if "type de contrat" in n:
            out["contrats"] = f
        elif "salaire" in n and "median" in n:
            out["salaire"] = f
    return out


def fap_value(d: dict, code: str):
    """The code's value, else its parent's the Dares publishes (5, then 3 characters; v4 4.2)."""
    for c in (code, code[:5], code[:3]):
        if c in d:
            return d[c]
    return None


def job_values(con, rome_zip: Path, cdi: dict, sal: dict) -> dict:
    """{job: {"j1": CDI share, "j2": median salary or None, "faps": n}}: the job's ROME codes (Onisep's, else ALL its fallback
    codes by name, as rule 3.8's optionality), each through the Dares ROME x qualification -> FAP-2021 table (a code without a
    row through its parent sheet), every family at equal weight, none picked (v4 4.2)."""
    from . import robustesse_formation as RF
    parent: dict = {}
    if rome_zip.exists():
        with zipfile.ZipFile(rome_zip) as z:
            parent = {r["code_rome"]: (r.get("code_rome_parent") or r["code_rome"])
                      for r in RF._csv(z, "referentiel_code_rome_v")}
    fap: dict = {}
    for rome, code in con.execute("SELECT rome, fap341 FROM core.nomen_rome_fap2021 WHERE fap341 IS NOT NULL").fetchall():
        fap.setdefault(rome, set()).add(code)
    romes: dict = {}
    for mid, rome in con.execute("SELECT met_id, rome FROM core.onisep_metier_rome").fetchall():
        romes.setdefault(mid, set()).add(rome)
    primary = set(romes)
    try:
        for mid, rome in con.execute("SELECT met_id, rome FROM core.nomen_metier_rome_titre WHERE rome IS NOT NULL").fetchall():
            if mid not in primary:
                romes.setdefault(mid, set()).add(rome)
    except Exception:  # noqa: BLE001 - warehouse without the name links
        pass
    out = {}
    for mid, codes in sorted(romes.items()):
        faps = set()
        for c in codes:
            faps |= fap.get(c) or fap.get(parent.get(c, c)) or set()
        v1 = [fap_value(cdi, f) for f in sorted(faps)]
        v1 = [x for x in v1 if x is not None]
        if not v1:
            continue
        v2 = [x for x in (fap_value(sal, f) for f in sorted(faps)) if x is not None]
        out[mid] = {"j1": sum(v1) / len(v1), "j2": sum(v2) / len(v2) if v2 else None, "faps": len(faps)}
    return out


def formation_j(omega: dict, jobs: dict, key: str):
    """The outlets' value, weighted by ω (jobs without a value left out)."""
    pairs = [(w, jobs[j][key]) for j, w in (omega or {}).items() if j in jobs and jobs[j].get(key) is not None]
    tot = sum(w for w, _ in pairs)
    return sum(w * v for w, v in pairs) / tot if tot else None


# ------------------------------------------------------------------------------------------------- ranks (v4 4.3)
class RankMap:
    """J -> criterion by ranks among the learning formations: the mid-rank fraction of J among them (ties share their mean
    position, linear between distinct values, clipped to [0, 1]) gives the same centile of their criterion's central values
    (`R.percentile`, linear)."""

    def __init__(self, js: list[float], cs: list[float]):
        s = sorted(js)
        n = len(s)
        pos: dict = {}
        for i, x in enumerate(s):
            pos.setdefault(x, []).append(i)
        self.xs = sorted(pos)
        self.us = [(sum(pos[x]) / len(pos[x])) / (n - 1) if n > 1 else 0.5 for x in self.xs]
        self.cs = sorted(cs)

    def u(self, x: float) -> float:
        xs, us = self.xs, self.us
        if x <= xs[0]:
            return us[0]
        if x >= xs[-1]:
            return us[-1]
        lo, hi = 0, len(xs) - 1
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if xs[mid] <= x:
                lo = mid
            else:
                hi = mid
        return us[lo] + (us[hi] - us[lo]) * (x - xs[lo]) / (xs[hi] - xs[lo])

    def __call__(self, x: float) -> float:
        return R.percentile(self.cs, 100 * self.u(x))


# ------------------------------------------------------------------------------------------------------- criteria
def criteria(np, s: dict, rng, n: int, largeur: float = R.LARGEUR) -> tuple:
    """(c1, c2 or None): version 3's criteria, plus a school (v4 2.3) and a formation read through its jobs (v4 4.3)."""
    if s["type"] not in ("ecole", "metiers"):
        return R.criteria(np, s, rng, n, largeur)
    g = (lambda c: np.array([c.v])) if n == 0 else (lambda c: c.draw(np, rng, n, largeur))   # noqa: E731
    if s["type"] == "metiers":
        return g(s["m1"]), (g(s["m2"]) if s.get("m2") is not None else None)
    ab, pp, es, ep, nd = g(s["ab"]) / 100, g(s["pp"]) / 100, g(s["es"]), g(s["ep"]), g(s["nd"])
    c1 = ab * nd + (1 - ab) * (pp * ep + (1 - pp) * es)
    parts = [((1 - ab) * (1 - pp) * es, s.get("se")), (ab * nd, s.get("snd"))]
    parts = [(w, c) for w, c in parts if c is not None]
    if not parts:
        return c1, None
    num = sum(w * g(c) for w, c in parts)
    den = sum(w for w, _ in parts)
    return c1, np.where(den > 0, num / np.where(den > 0, den, 1), 0.0)


def weights_of(s: dict) -> dict:
    if s["type"] == "ecole":
        return R.W if s.get("se") is not None or s.get("snd") is not None else R.W_SANS_C2
    if s["type"] == "metiers":
        return R.W if s.get("m2") is not None else R.W_SANS_C2
    return R.weights_of(s)


def run(np, sp: dict, prof: dict, draws: int = N_DRAWS, seed: int = SEED) -> dict:
    """Version 3's probabilised class (`R.run`), over these criteria: {cod: {"dist", "nominale", "plancher"}}."""
    rng = np.random.default_rng(seed)
    out = {}
    thr = {lvl: {k: R.thresholds(b, k) for k, b in p.items()} for lvl, p in prof.items() if p}
    for cod in sorted(sp):
        s = sp[cod]
        if "raison" in s or s["niveau"] not in thr:
            continue
        w = weights_of(s)
        p, t = prof[s["niveau"]], thr[s["niveau"]]
        if any(k not in p for k in w):
            continue
        c1, c2 = criteria(np, s, rng, draws)
        g = {"c1": c1, "c3": np.full(draws, s["c3"])}
        if "c2" in w:
            g["c2"] = c2
        cls = R.assign(np, g, p, t, w)
        low = (g["c3"] < p["c3"][0]) | ((g["c2"] < p["c2"][0]) if "c2" in w else False)
        floor = bool(low.mean() > R.PLANCHER)
        if floor:
            cls = np.minimum(cls, 3)
        dist = [float((cls == i + 1).mean()) for i in range(5)]
        out[cod] = {"dist": dist, "nominale": R.probable(dist), "plancher": floor}
    return out


def centrals(np, sp: dict) -> dict:
    out = {}
    for cod, s in sp.items():
        if "raison" in s:
            continue
        c1, c2 = criteria(np, s, None, 0)
        out[cod] = {"c1": float(c1[0]), "c3": s["c3"], **({"c2": float(c2[0])} if c2 is not None else {})}
    return out


# ---------------------------------------------------------------------------------------------------- schools (v4 2)
def bac5_national(data) -> float | None:
    """E of the bac+5 types of version 3 (InserSup national rows, converted), weighted by leavers (v4 2.3, E(poursuite))."""
    num = den = 0.0
    for t in R.TYPES["bac+5"]:
        r = R.pick(data.nat.get(t, []), R.emp_fields(R.H) + [f"nb_sortants_{R.H}"], data.promos)
        if r:
            num += R.stable(r, R.H) * r[f"nb_sortants_{R.H}"]
            den += r[f"nb_sortants_{R.H}"]
    return num / den if den else None


def ecole(data, f: tuple, title: str, pid: str | None, thr: dict, ep: float | None) -> dict:
    """A school formation's spec (v4 2), or {"raison"}."""
    fili, contrat, bg, bt, bp = f
    n = bac_n(title)
    types = ECOLE_TYPES.get((ECOLE_FILI[fili], n))
    if not types:
        return {"raison": "niveau_non_prevu"}
    if not pid:
        return {"raison": "non_rattachee"}
    present = [t for t in types if R._ins_rows(data, pid, t)]
    if len(present) > 1:
        return {"raison": "plusieurs_lignes"}
    if not present:
        return {"raison": "insersup_absent"}
    rows = R._ins_rows(data, pid, present[0])
    h = R.H
    r = R.pick(rows, R.emp_fields(h) + [f"nb_sortants_{h}", f"nb_poursuivants_{h}"], data.promos)
    if not r:
        return {"raison": "insersup_masque"}
    s, p = r[f"nb_sortants_{h}"], r[f"nb_poursuivants_{h}"]
    if not (s + p):
        return {"raison": "insersup_masque"}
    lvl = NIVEAU_N[n]
    nd, nd_rev = data.nondip(bg, bt, bp)
    if nd is None or ep is None:
        return {"raison": "national_absent"}
    se = R._salary_comp(data, rows, thr[lvl]) if thr.get(lvl) else None
    snd = None
    if nd_rev is not None and thr.get(lvl):
        c, lo, hi = R.share_median(thr[lvl], nd_rev)
        snd = R.Comp(c, False, "cereq_revenu_non_diplome", lo, hi)
    return {"type": "ecole", "niveau": lvl, "insersup_type": present[0], "promo": r["promo"],
            "ab": R.Comp(sum(ABANDON_ECOLE) / 2 * 100, False, "abandon_ecole", ABANDON_ECOLE[0] * 100, ABANDON_ECOLE[1] * 100),
            "pp": R.Comp(100 * p / (s + p), True, "insersup_ecole_poursuite"), "es": R.Comp(R.stable(r, h), True, "insersup_ecole"),
            "ep": R.Comp(ep, False, "insersup_bac5_national"), "nd": nd, "se": se, "snd": snd}


# ------------------------------------------------------------------------------------------------------ BTS (v4 3)
def peers_of(cod: str, meta: dict, pool: dict) -> tuple[str | None, list[str]]:
    """(level, peers) among `pool` {cod: ...} (classed BTS), never cod itself: académie >= K_PAIRS, else region, else France."""
    t, aca, reg = meta[cod]
    same = [c for c in pool if c != cod and meta.get(c, (None,))[0] == t]
    for lvl, pick in (("academie", lambda c: meta[c][1] == aca and aca), ("region", lambda c: meta[c][2] == reg and reg),
                      ("national", lambda c: True)):
        ps = sorted(c for c in same if pick(c))
        if len(ps) >= K_PAIRS:
            return lvl, ps
    return None, []


def bts_values(sp: dict, cods) -> dict:
    """{cod: (pp, es)} own central values of classed BTS."""
    return {c: (sp[c]["pp"].v, sp[c]["es"].v) for c in cods}


def borrowed(template: dict, pp: float, es: float, L: tuple[float, float], src: str) -> dict:
    """A BTS spec whose continuation share and stable employment are the peers' medians drawn ± L (bounded to 0 and 100)."""
    s = {k: v for k, v in template.items() if k not in ("pp", "es")}
    s["pp"] = R.Comp(pp, False, src, max(0.0, pp - L[0]), min(100.0, pp + L[0]))
    s["es"] = R.Comp(es, False, src, max(0.0, es - L[1]), min(100.0, es + L[1]))
    return s


def bts_template(data, cod: str, f: tuple) -> dict | None:
    """The components of a BTS that do not come from Inserjeunes (version 3): poursuite in LP (national), non-graduates, dropout."""
    fili, contrat, bg, bt, bp = f
    nd, _ = data.nondip(bg, bt, bp)
    lp = data.nat_stable("Licence professionnelle")
    if nd is None or lp is None:
        return None
    return {"type": "bts", "ep": R.Comp(lp, False, "insersup_lp_national"), "nd": nd,
            "ab": R.Comp(sum(R.ABANDON) / 2 * 100, False, "abandon_premiere_annee", R.ABANDON[0] * 100, R.ABANDON[1] * 100)}


def bts_spec(tpl: dict | None, o: float | None, peer_vals: list, L: tuple | None, lvl: str, raison_v3: str) -> dict:
    """A masked or unlinked BTS's borrowed spec from its peers' (pp, es), or {"raison"}. No control width (no classed BTS has
    peers of its own, Codex PR #183) = the borrowing cannot be validated: no spec, never a build error."""
    if L is None:
        return {"raison": "bts_emprunt_non_valide"}
    if tpl is None or o is None:
        return {"raison": "bts_incomplet"}
    b = borrowed(tpl, median([v[0] for v in peer_vals]), median([v[1] for v in peer_vals]), L, "emprunt_pairs")
    b.update(c3=o, niveau="bac+2", fili="BTS", pairs_niveau=lvl, pairs=len(peer_vals), raison_v3=raison_v3)
    return b


# ------------------------------------------------------------------------------------------------ jobs (v4 4)
def title_folds(titles: dict, seed: int = SEED) -> dict:
    """{title: fold 0..FOLDS-1}: the distinct titles in a seeded random order, dealt in turn (v4 4.4)."""
    import numpy as np
    ts = sorted(set(titles.values()))
    order = np.random.default_rng(seed).permutation(len(ts))
    return {ts[j]: i % FOLDS for i, j in enumerate(order)}


def exit_level(fili: str, title: str) -> str | None:
    if fili in NIVEAU_FILI:
        return NIVEAU_FILI[fili]
    n = bac_n(title)
    return NIVEAU_N.get(min(n, 5)) if n is not None and n >= 2 else None


def metiers_spec(m1: float, m2: float | None, L: dict, c3: float, lvl: str) -> dict:
    def comp(v, w, src):
        return R.Comp(v, False, src, max(0.0, v - w), min(100.0, v + w))
    return {"type": "metiers", "niveau": lvl, "c3": c3, "m1": comp(m1, L["c1"], "metiers_c1"),
            "m2": comp(m2, L["c2"], "metiers_c2") if m2 is not None else None}


def has_c2(prof: dict, lvl: str) -> bool:
    return "c2" in (prof.get(lvl) or {})


def fit(cods: list[str], J: dict, cen: dict, lvl_c2: bool) -> tuple[dict, dict]:
    """The rank maps of a set of learning formations and their in-sample widths (P90 of |map(J) - c|), per criterion."""
    maps, L = {}, {}
    for k, jk in (("c1", "j1"), ("c2", "j2")):
        if k == "c2" and not lvl_c2:
            continue
        xs = [c for c in cods if J[c].get(jk) is not None and k in cen[c]]
        if len(xs) < 2:
            continue
        m = RankMap([J[c][jk] for c in xs], [cen[c][k] for c in xs])
        maps[k] = m
        L[k] = R.percentile([abs(m(J[c][jk]) - cen[c][k]) for c in xs], P_LARGEUR)
    return maps, L


def score_label(np, sp_one: dict, prof: dict, draws: int) -> list[str] | None:
    r = run(np, sp_one, prof, draws)
    return entre2(next(iter(r.values()))["dist"]) if r else None


# ------------------------------------------------------------------------------------------------------- compute
def methodes(con, textes: Path | None) -> dict:
    """{cod: outlet method} of the published model (r35_formation)."""
    from . import robustesse as RJ
    try:
        if textes is not None and Path(textes).exists():
            import duckdb
            c = duckdb.connect(str(textes), read_only=True)
            rows = c.execute("SELECT cod_aff_form, data FROM r35_formation").fetchall()
            c.close()
        else:
            c, p = RJ._src(con)
            rows = c.execute(f"SELECT cod_aff_form, data FROM {p}r35_formation").fetchall() if c is not None else []
    except Exception:  # noqa: BLE001
        return {}
    return {cod: json.loads(d).get("methode") for cod, d in rows}


def compute(np, con, omega: dict, rome_zip: Path, meth: dict, dares: dict, draws: int = N_DRAWS, prof_v3="module",
            bac5="module") -> dict:
    """The whole v4 shadow result. `prof_v3` / `bac5`: frozen profiles ("module") or given (a red team's crafted data; None for
    bac5 = computed on this warehouse)."""
    from . import robustesse_formation as RF  # noqa: F401
    sp, thr, opt = R.specs(con, omega, rome_zip)
    data = R.Data(con)
    prof = dict(R.PROFILS_GELES if prof_v3 == "module" else prof_v3)
    session = data.session
    meta, titles, fil = {}, {}, {}
    for cod, t, aca, reg, fili in con.execute(
            """SELECT cod_aff_form, any_value(fil_lib_voe_acc), any_value(acad_mies), any_value(region_etab_aff), any_value(fili)
               FROM core.formation_year WHERE session = ? GROUP BY 1""", [session]).fetchall():
        meta[cod], titles[cod], fil[cod] = (t, aca, reg), t, fili
    pids = dict(con.execute("SELECT cod_aff_form, id_resolu FROM ref.formation_etablissement").fetchall())
    own = run(np, sp, prof, draws)                                   # route 1: version 3's own figures
    route = {c: "propre" for c in own}
    res = dict(own)
    specs4: dict = {}
    why: dict = {}                                                  # {cod: the reason it has no class}

    # v4 5: licences linked by an owner-validated rule per mention (none until the owner validates)
    for cod, s in sp.items():
        if s.get("raison") == "non_rattachee" and data.forms[cod][0] in ("Licence", "Licence_Las") and LICENCE_DISCIPLINE:
            link = data.lic_link.get(cod)
            disc = {fold(k): v for k, v in LICENCE_DISCIPLINE.items()}.get(fold(titles.get(cod, "")))
            if link and link[0] and link[2] and not link[1] and disc:
                data.lic_link[cod] = (link[0], disc, link[2])
                s2 = R.licence(data, cod, data.forms[cod], thr)
                if "raison" not in s2 and R.own_count(s2):
                    o = R.formation_o(omega.get(cod) or {}, opt)
                    if o is not None:
                        s2.update(c3=o, niveau="bac+3", fili=data.forms[cod][0], regle_licence=disc)
                        specs4[cod] = s2

    # route 2: schools (v4 2)
    ep = bac5_national(data)
    ecoles = {}
    base5 = {}
    data_base = R.Data(con, R.PROMOS_BASE)
    ep_base = bac5_national(data_base)
    for cod, f in data.forms.items():
        if f[0] not in ECOLE_FILI:
            continue
        o = R.formation_o(omega.get(cod) or {}, opt)
        s = ecole(data, f, titles.get(cod), pids.get(cod), thr, ep)
        if "raison" not in s:
            s = {"raison": "sans_metiers"} if o is None else {**s, "c3": o}
        ecoles[cod] = s
        if o is not None and NIVEAU_N.get(bac_n(titles.get(cod)) or 0) == "bac+5":
            sb = ecole(data_base, f, titles.get(cod), pids.get(cod), thr, ep_base)
            if "raison" not in sb:
                base5[cod] = {**sb, "c3": o}
    cen5 = centrals(np, base5)
    vals: dict = {}
    for v in cen5.values():
        for k, x in v.items():
            vals.setdefault(k, []).append(x)
    computed5 = R.profiles(vals) if len(cen5) >= MIN_BASE_BAC5 else None
    if bac5 == "module":
        p5 = PROFILS_BAC5 if PROFILS_BAC5 is not None else computed5
    else:
        p5 = bac5 if bac5 is not None else computed5
    if p5:
        prof["bac+5"] = p5
    for cod, s in ecoles.items():
        if "raison" in s:
            continue
        specs4[cod] = s
    lic_res = run(np, specs4, prof, draws)
    for cod in lic_res:
        route[cod] = "ecole" if specs4[cod]["type"] == "ecole" else "licence_regle"
    res.update(lic_res)
    for cod, s in ecoles.items():
        if cod not in res:
            why[cod] = f"ecole_{s.get('raison') or 'sans_profils'}"

    # route 3: BTS borrowing (v4 3)
    classed_bts = sorted(c for c in own if sp[c]["type"] == "bts")
    bv = bts_values(sp, classed_bts)
    loo = {}
    for c in classed_bts:
        lvl, ps = peers_of(c, meta, bv)
        if lvl:
            loo[c] = (lvl, ps, median([bv[p][0] for p in ps]), median([bv[p][1] for p in ps]))
    errs_pp = [abs(v[2] - bv[c][0]) for c, v in loo.items()]
    errs_es = [abs(v[3] - bv[c][1]) for c, v in loo.items()]
    L_bts = (R.percentile(errs_pp, P_LARGEUR), R.percentile(errs_es, P_LARGEUR)) if loo else None
    ctrl = {"bts": len(classed_bts), "avec_pairs": len(loo)}
    bts_hits: dict = {}
    if L_bts:
        test_sp = {c: borrowed(sp[c], loo[c][2], loo[c][3], L_bts, "emprunt_pairs") for c in loo}
        test_res = run(np, test_sp, prof, draws)
        nv = naive([own[c]["nominale"] for c in classed_bts])
        for c in test_res:
            bts_hits[c] = (contains(entre2(test_res[c]["dist"]), own[c]["nominale"]), contains(nv, own[c]["nominale"]))
        hit = [h for h, _ in bts_hits.values()]
        base = [b for _, b in bts_hits.values()]
        ctrl.update(testes=len(hit), contenance=round(sum(hit) / len(hit), 4) if hit else None,
                    naive=nv, contenance_naive=round(sum(base) / len(base), 4) if base else None,
                    largeur_poursuite=round(L_bts[0], 4), largeur_emploi=round(L_bts[1], 4),
                    par_niveau={lvl: sum(1 for v in loo.values() if v[0] == lvl) for lvl in ("academie", "region", "national")})
        ctrl["passe"] = bool(hit) and ctrl["contenance"] >= CONTENANCE and ctrl["contenance"] >= ctrl["contenance_naive"] + GAIN
    else:
        ctrl["passe"] = False
    bts_sp = {}
    for cod, s in sp.items():
        if s.get("raison") not in BTS_RAISONS or data.forms[cod][0] != "BTS" or cod in res:
            continue
        lvl, ps = peers_of(cod, meta, bv)
        if not lvl:
            why[cod] = "bts_sans_pairs"
            continue
        b = bts_spec(bts_template(data, cod, data.forms[cod]), R.formation_o(omega.get(cod) or {}, opt),
                     [bv[p] for p in ps], L_bts, lvl, s["raison"])
        if "raison" in b:
            why[cod] = b["raison"]
            continue
        bts_sp[cod] = b
    if ctrl["passe"]:
        r3 = run(np, bts_sp, prof, draws)
        for c in r3:
            route[c] = "emprunt_bts"
        res.update(r3)
    else:
        why.update({c: "bts_emprunt_non_valide" for c in bts_sp})

    # route 4: outlet jobs (v4 4)
    J: dict = {}
    jobs = job_values(con, rome_zip, dares.get("contrats") or {}, dares.get("salaire") or {}) if dares else {}
    for cod in data.forms:
        j1 = formation_j(omega.get(cod) or {}, jobs, "j1")
        if j1 is not None:
            J[cod] = {"j1": j1, "j2": formation_j(omega.get(cod) or {}, jobs, "j2")}
    learn_sp = {**sp, **specs4}
    learn = [c for c in own] + [c for c in lic_res if route.get(c) == "ecole"]   # own figures only, never a borrowing
    cen = centrals(np, {c: learn_sp[c] for c in learn})
    lvl_of = {c: learn_sp[c]["niveau"] for c in learn}
    folds = title_folds({c: titles.get(c, "") for c in learn})
    test: dict = {}
    test_det: dict = {}
    accepted: dict = {}
    widths: dict = {}
    maps: dict = {}
    for lvl in sorted(set(lvl_of.values())):
        if lvl not in prof:
            continue
        cods = sorted(c for c in learn if lvl_of[c] == lvl and c in J)
        c2 = has_c2(prof, lvl)
        if c2:
            cods = [c for c in cods if J[c].get("j2") is not None and "c2" in cen[c]]
        if len(cods) < MIN_NIVEAU:
            test[lvl] = {"formations": len(cods), "passe": False, "raison": "apprentissage_insuffisant"}
            continue
        pred, hit, base, errs = {}, {}, {}, {"c1": [], "c2": []}
        for k in range(FOLDS):
            train = [c for c in cods if folds[titles.get(c, "")] != k]
            held = [c for c in cods if folds[titles.get(c, "")] == k]
            if not held or len(train) < 2:
                continue
            mp, L = fit(train, J, cen, c2)
            nv = naive([res[c]["nominale"] for c in train])
            one = {}
            for c in held:
                m1 = mp["c1"](J[c]["j1"])
                m2 = mp["c2"](J[c]["j2"]) if c2 else None
                errs["c1"].append(abs(m1 - cen[c]["c1"]))
                if c2:
                    errs["c2"].append(abs(m2 - cen[c]["c2"]))
                one[c] = metiers_spec(m1, m2, L, learn_sp[c]["c3"], lvl)
                pred[c] = (m1, m2)
            r = run(np, one, prof, draws)
            for c in r:
                hit[c] = contains(entre2(r[c]["dist"]), res[c]["nominale"])
                base[c] = contains(nv, res[c]["nominale"])
                test_det[c] = [lvl, k, round(pred[c][0], 4), None if pred[c][1] is None else round(pred[c][1], 4),
                               hit[c], base[c], meth.get(c), res[c]["nominale"]]
        n = len(hit)
        cont = sum(hit.values()) / n if n else None
        contn = sum(base.values()) / n if n else None
        t = {"formations": n, "contenance": round(cont, 4) if n else None, "contenance_naive": round(contn, 4) if n else None,
             "passe": bool(n) and cont >= CONTENANCE and cont >= contn + GAIN, "methodes": {}}
        for mth in METHODES:
            cs = [c for c in hit if meth.get(c) == mth]
            if not cs:
                continue
            a = sum(hit[c] for c in cs) / len(cs)
            b = sum(base[c] for c in cs) / len(cs)
            t["methodes"][mth] = {"formations": len(cs), "contenance": round(a, 4), "contenance_naive": round(b, 4),
                                  "lue": len(cs) >= MIN_METHODE and a >= CONTENANCE and a >= b + GAIN}
        test[lvl] = t
        widths[lvl] = {k: round(R.percentile(v, P_LARGEUR), 4) for k, v in errs.items() if v}
        maps[lvl], _ = fit(cods, J, cen, c2)
        if t["passe"]:
            accepted[lvl] = {m for m, v in t["methodes"].items() if v["lue"]}
    job_sp = {}
    for cod, f in data.forms.items():
        if cod in res:
            continue
        lvl = exit_level(f[0], titles.get(cod, ""))
        w = None
        if not (omega.get(cod)):
            w = "sans_metiers"
        elif lvl is None:
            w = "niveau_sortie_inconnu"
        elif cod not in J:
            w = "metiers_sans_chiffre"
        elif lvl not in accepted:
            w = "test_niveau_non_passe"
        elif meth.get(cod) not in accepted[lvl]:
            w = "methode_non_lue"
        elif has_c2(prof, lvl) and J[cod].get("j2") is None:
            w = "metiers_salaire"
        o = R.formation_o(omega.get(cod) or {}, opt)
        if not w and o is None:
            w = "sans_metiers"
        if w:
            # the last route tried names the reason; a school or a BTS keeps its own reason when the jobs cannot read it either
            why[cod] = why.get(cod) if why.get(cod) and w in ("sans_metiers", "niveau_sortie_inconnu") else w
            continue
        mp = maps[lvl]
        job_sp[cod] = metiers_spec(mp["c1"](J[cod]["j1"]), mp["c2"](J[cod]["j2"]) if has_c2(prof, lvl) else None,
                                   widths[lvl], o, lvl)
        job_sp[cod]["methode"] = meth.get(cod)
    r4 = run(np, job_sp, prof, draws)
    for c in r4:
        route[c] = "metiers"
    res.update(r4)

    raisons: dict = {}
    for c in data.forms:
        if c not in res:
            k = why.get(c) or (sp.get(c) or {}).get("raison") or "autre"
            raisons[k] = raisons.get(k, 0) + 1
    by_route: dict = {}
    for c, rt in route.items():
        by_route[rt] = by_route.get(rt, 0) + 1
    out = {"version": VERSION, "tirages": draws, "graine": SEED, "formations": len(data.forms), "avec_classe": len(res),
           "par_voie": dict(sorted(by_route.items())), "raisons": dict(sorted(raisons.items())),
           "controle_bts": ctrl, "test_metiers": test, "largeurs_metiers": widths,
           "profils_bac5": p5, "profils_bac5_empreinte": R.digest(p5) if p5 else None,
           "profils_bac5_geles": bac5 == "module" and PROFILS_BAC5 is not None, "base_bac5": len(cen5),
           "profils_bac5_calcules": computed5, "licence_regles": dict(sorted(LICENCE_DISCIPLINE.items())), "licence_regles_sources": dict(sorted(LICENCE_SOURCE.items())), "licence_regles_validees": LICENCE_DISCIPLINE_VALIDEE,
           "ecarts": [k for k, _ in ECARTS], "metiers_lus": len(jobs), "confirmatoire": "en_attente"}
    det = {}
    allsp = {**sp, **specs4, **bts_sp, **job_sp}
    for c in sorted(res):
        if route[c] == "propre":
            continue
        s = allsp[c]
        det[c] = {"voie": route[c], "dist": [round(x, 4) for x in res[c]["dist"]], "entre": entre2(res[c]["dist"]),
                  "nominale": R.CLASSES[res[c]["nominale"] - 1], "niveau": s["niveau"], "type": s["type"],
                  "composantes": {k: v.as_dict() for k, v in sorted(s.items()) if isinstance(v, R.Comp)},
                  **{k: s[k] for k in ("pairs_niveau", "pairs", "raison_v3", "methode", "insersup_type", "promo", "regle_licence")
                     if k in s}}
    out["formations_detail"] = det
    out["bts_test_detail"] = {c: [loo[c][0], len(loo[c][1]), round(loo[c][2], 4), round(loo[c][3], 4),
                                  *bts_hits.get(c, (None, None)), own[c]["nominale"]] for c in sorted(loo)}
    out["metiers_test_detail"] = dict(sorted(test_det.items()))
    return out


NEEDED = R.NEEDED + ("nomen_rome_fap2021",)


def build(con, textes: Path | None, omega: dict, rome_zip: Path, src: Path | None = None, draws: int = N_DRAWS) -> dict:
    """r4_ombre (cle, data: the page's figures) and r4_detail (zlib JSON per formation) beside the warehouse, after
    robustesse_regle38.build. A missing input stores what is missing, never a partial result."""
    import zlib
    import numpy as np
    from . import config
    src = src or (config.DATA_DIR / "sources")
    have = {t for (t,) in con.execute("SELECT table_name FROM information_schema.tables WHERE table_schema = 'core'").fetchall()}
    files = dares_files(src)
    absent = [t for t in NEEDED if t not in have] + ([] if rome_zip.exists() else [rome_zip.name]) + \
        [f"dares_{k}" for k in ("contrats", "salaire") if k not in files]
    if absent:
        res = {"version": VERSION, "absent": absent}
    else:
        dares = {k: read_dares(f, k) for k, f in files.items()}
        res = compute(np, con, omega, rome_zip, methodes(con, textes), dares, draws)
    detail = {k: res.pop(k) for k in ("formations_detail", "bts_test_detail", "metiers_test_detail") if k in res}
    blob = json.dumps(res, ensure_ascii=False, sort_keys=True)
    packed = zlib.compress(json.dumps(detail, ensure_ascii=False, sort_keys=True).encode(), 9)
    key = f"emprunts_{VERSION}"

    def write(c, p):
        c.execute(f"CREATE OR REPLACE TABLE {p}r4_ombre (cle VARCHAR, data VARCHAR)")
        c.execute(f"INSERT INTO {p}r4_ombre VALUES (?, ?)", [key, blob])
        c.execute(f"CREATE OR REPLACE TABLE {p}r4_detail (cle VARCHAR, data BLOB)")
        c.execute(f"INSERT INTO {p}r4_detail VALUES (?, ?)", [key, packed])

    if textes is not None and Path(textes).exists():
        import duckdb
        from . import rapports as RP
        for t in ("r4_ombre", "r4_detail"):
            con.execute(f"DROP TABLE IF EXISTS core.{t}")
        RP._texts_con.cache_clear()
        tc = duckdb.connect(str(textes))
        try:
            write(tc, "")
        finally:
            tc.close()
        RP._texts_con.cache_clear()
    else:
        write(con, "core.")
    return {"absent": absent} if absent else {"formations": res["formations"], "avec_classe": res["avec_classe"],
                                              "par_voie": res["par_voie"]}


def _read(table: str, con=None):
    import os
    from . import robustesse as RJ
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
        row = c.execute(f"SELECT data FROM {p}{table} WHERE cle = ?", [f"emprunts_{VERSION}"]).fetchone()
    except Exception:  # noqa: BLE001
        return None
    return row[0] if row else None


def ombre(con=None) -> dict | None:
    d = _read("r4_ombre", con)
    return json.loads(d) if d else None


def detail(con=None) -> dict | None:
    import zlib
    d = _read("r4_detail", con)
    return json.loads(zlib.decompress(d)) if d else None
