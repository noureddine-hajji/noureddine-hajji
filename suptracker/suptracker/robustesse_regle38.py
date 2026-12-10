"""Robustesse 2035, rule 3.8 of the specification in SHADOW (pre-registration v3, sections 4 to 6; owner, 2026-12-07:
« Je suivrais toutes tes recommendations afin de coller au mieux au cahier des charges »).

NOTHING a student reads changes: the levels stay those of robustesse_formation (2027.9-f). The figures are stored beside the
warehouse (`r38_ombre`, one JSON block) and printed on the method page only.

A formation of the latest campaign is judged for its ENTRANTS on three criteria (v3 4.1), all from public data:
  C1 (0.50) stable employment at 30 months of an entrant = sum over exit types k of P(k | formation) x E(k), E(k) a share of the
     LEAVERS (InserSup: salaried-in-France rate x stable share among them; Céreq: EDI share x employment rate);
  C2 (0.25) share of the employed above the national median salary of the exit level (InserSup quartiles, uniform between the
     quartile bounds), exits mixed by P(k) x E(k); withdrawn for the BTS (v3) and the BUT (declared gap: no BUT salary published);
  C3 (0.25) optionality O = sum over the FAP families reachable through the ROME 4.0 mobility (outside the job's own families,
     regulated sheets excluded) of p(F) (Métiers 2030 employment 2019) x w(F) (Insee mean FTE salary, private, relative to the
     national mean); a formation = the mean of its outlets' O (the published model's weights, robustesse_formation's trace).
Five levels by ELECTRE Tri-B (v3 4.3): profiles b1..b4 = P10/P30/P70/P90 of the central values of the BASE formations (own figures
from the 2019-2021 classes; the BTS: the only Inserjeunes vintage, a declared gap), per exit level, FROZEN (`PROFILS_GELES`, digest `PROFILS_EMPREINTE`); q, p, v as written; λ 0.67;
pessimistic assignment; floor; redundancy; geometric variant as a control. 10,000 joint draws (seed 2027): the probabilised class
(alone from 70 %, else « Entre X et Y »), ordered pairs (90 %), stability T3 on the nominal class = the MOST PROBABLE one.

Every place where the public data cannot follow v3 to the letter is in `ECARTS` and printed on the method page.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

VERSION = "rm6"                        # the shadow model's own version (pre-registration v3, amended by v6)
SEED = 2027
N_DRAWS = 10_000                       # v3 5: 10,000 joint draws per formation
N_T3 = 5_000                           # v3 8: T3 keeps version 0's 5,000 draws
N_T3_MESURE = 500                      # T3: the most probable class under each weight draw is read on 500 of the formation's
                                       # own criterion draws, the same 500 for every weight draw and for the reference
CV_T3 = 0.25                           # v3 8: coefficient of variation of the largest weight
T3_SAME, T3_TWO = 0.90, 0.01           # v3 8: same class >= 90 %, two classes or more <= 1 %
W = {"c1": 0.50, "c2": 0.25, "c3": 0.25}
W_SANS_C2 = {"c1": 0.50, "c3": 0.50}   # v6 2: without criterion 2 (BTS, BUT), 0.50 / 0.50 (v3 gave 2/3 and 1/3: C1 alone sat
                                       # 0.003 under λ, so the class turned with the slightest weight draw)
SEED_T3_CONF = 2028                    # v6 4: the confirmatory T3 draws anew
DEPOT_INSERJEUNES = ("cumul 2023-2024",)   # v6 4: the insertion data seen when v6 was deposited (9 December 2026)
DEPOT_INSERSUP = 2024                  # v6 4: the latest InserSup class then
LAMBDA = 0.67
AFFICHE = 0.70                         # a class is shown alone from this probability
AFFICHE_SENS = (0.60, 0.70, 0.80)      # v3 5: sensitivity of that threshold, published
ORDRE = 0.90                           # v3 5: a pair is ordered when P(a above b) reaches 90 %
LARGEUR, LARGEUR_SENS = 15.0, 25.0     # v3 4.1: a component without an own figure: national value ± 15 points (± 25 published)
Q_POINTS = 2.0                         # v3 4.3: indifference of criteria 1 and 2, in points
Q_OPT = 0.02                           # v3 4.3: indifference of criterion 3, share of b4 - b1
CORR_FUSION = 0.7                      # v3 4.3: two criteria correlated above this on the base are merged
PLANCHER = 0.50                        # v3 4.3: P(C2 or C3 under b1) above this caps the class at « Dans la moyenne »
CENTILES = (10, 30, 70, 90)            # v3 4.3: profiles b1..b4
PROMOS_BASE = (2019, 2020, 2021)       # v3 4.3: base formations = own figure from these classes
H, H_BUT = 30, 18                      # InserSup horizons: 30 months; the BUT publishes 18 only (v3: said)
H_BTS = 12                             # Inserjeunes publishes the BTS employment rate at 6 and 12 months only (declared gap)
CEREQ_H = 3                            # Génération 2017 at 3 years
CEREQ_BAC = {"bg": 340, "bt": 330, "bp": 320}   # non-graduates: the exit at bac level of their bac route
CEREQ_BTS = 410                        # BTS-DUT: EDI share among the employed
ABANDON = (0.0, 0.5)                   # v3 4.1: first-year dropout of a BTS, uniform
CLASSES = ("tres_exposee", "plus_exposee", "moyenne", "robuste", "tres_robuste")   # class 1..5
NIVEAU = {"BTS": "bac+2", "BUT": "bac+3", "Licence": "bac+3", "Licence_Las": "bac+3"}
FILIERES = tuple(NIVEAU)
NATIONAL_SEUL = {"Ecole d'Ingénieur": "Diplôme d'ingénieurs", "Ecole de Commerce": "Diplôme visé niveau bac + 5 grade master",
                 "IFSI": "cereq:420", "EFTS": "cereq:420"}     # v3 4.1 « autres formations »: national figure only = no level
TYPES = {"bac+3": ("Licence générale", "Licence professionnelle", "Diplôme visé niveau bac + 3",
                   "Diplôme visé niveau bac + 3 ou bac + 4 grade licence"),
         "bac+5": ("Master LMD", "Master MEEF", "Diplôme d'ingénieurs", "Diplôme visé niveau bac + 5 grade master")}

# The profiles, computed once on the real warehouse (base formations, central values; main b535bda's warehouse, 7 December 2026,
# with a BTS published in several Inserjeunes rows left out) and FROZEN here in value (v3 4.3): the build recomputes them for the
# page (`profils_calcules`) but classifies with these. Their digest is SHA-256 of the sorted JSON (`digest`); red team RG8 fails
# when the values and the digest part ways.
PROFILS_GELES: dict | None = {
    "bac+2": {
        "c1": [48.716364, 51.869738, 55.959046, 58.58317],
        "c3": [0.053769, 0.092381, 0.099954, 0.102939],
    },
    "bac+3": {
        "c1": [33.501195, 36.247665, 39.956672, 42.70969],
        "c2": [25.196486, 27.417693, 34.403084, 40.046632],
        "c3": [0.058304, 0.063187, 0.08135, 0.107131],
    },
}
PROFILS_EMPREINTE: str | None = "28ec8fb4253ab3e56e50cdc806d6b0297ec52182fa7e6976bbd7791f82876d67"

ECARTS = (
    ("licence_universite", "InserSup ne publie l'insertion des diplômés de licence générale que pour l'université entière, toutes "
     "disciplines confondues : la sortie « diplômé » d'une licence lit ce chiffre, pas celui de sa discipline."),
    ("but_sans_salaire", "InserSup ne publie aucun salaire du BUT : le critère 2 est retiré pour les BUT comme pour les BTS, "
     "et les deux autres pèsent autant l'un que l'autre (pré-enregistrement 6)."),
    ("but_poursuites", "Les poursuites publiées après un BUT (master, école de commerce, école d'ingénieurs) sont comptées avec les "
     "masters ; le reste des poursuites avec les licences professionnelles."),
    ("non_diplomes_salaire", "Le Céreq ne publie que la médiane du revenu des non-diplômés (temps partiel compris) : leur part "
     "au-dessus du seuil est bornée à [0 ; 50 %] ou [50 ; 100 %] selon que cette médiane est sous le seuil ou au-dessus."),
    ("rome_parent", "Les fiches du ROME 4.0 sans correspondance FAP-2009 publiée rejoignent leur famille par leur fiche parente, "
     "que France Travail publie."),
    ("bts_12_mois", "Inserjeunes ne publie le taux d'emploi des sortants de BTS qu'à 6 et 12 mois : la sortie d'un BTS lit "
     "12 mois, pas 24."),
    ("bts_voie", "Un BTS lit les chiffres Inserjeunes de sa voie scolaire (lycée), sinon ceux de l'apprentissage du même "
     "établissement."),
    ("bts_base_millesime", "Inserjeunes ne publie qu'un millésime récent, pas les promotions 2019 à 2021 : les profils des BTS "
     "sont calculés sur ce millésime, le même que celui des BTS classés."),
)


# ------------------------------------------------------------------------------------------------------------ components
class Comp:
    """One input of a criterion. `v` central value; `own` an own figure (else national, drawn ± width); `lo`/`hi` a published
    range drawn uniformly (C2 shares, BTS dropout). `src` names it for the page and the red team."""
    __slots__ = ("v", "own", "lo", "hi", "src")

    def __init__(self, v: float, own: bool, src: str, lo: float | None = None, hi: float | None = None):
        self.v, self.own, self.src, self.lo, self.hi = float(v), own, src, lo, hi

    def draw(self, np, rng, n: int, largeur: float, unit: float = 100.0):
        if self.lo is not None:
            return rng.uniform(self.lo, self.hi, n)
        if self.own:
            return np.full(n, self.v)
        lo, hi = max(0.0, self.v - largeur * unit / 100), min(unit, self.v + largeur * unit / 100)
        return rng.uniform(lo, hi, n)

    def as_dict(self) -> dict:
        d = {"v": round(self.v, 4), "propre": self.own, "source": self.src}
        if self.lo is not None:
            d.update(bas=round(self.lo, 4), haut=round(self.hi, 4))
        return d


def share_above(t: float, q1: float, q2: float, q3: float) -> tuple[float, float, float]:
    """Share (percent) of the employed above the threshold t, from the published quartiles (v1 5, v3 4.1): (central, low, high).
    Central = linear interpolation between quartiles; 87.5 % under the first, 12.5 % above the third."""
    if t <= q1:
        return 87.5, 75.0, 100.0
    if t >= q3:
        return 12.5, 0.0, 25.0
    if t <= q2:
        return 75.0 - 25.0 * (t - q1) / (q2 - q1), 50.0, 75.0
    return 50.0 - 25.0 * (t - q2) / (q3 - q2), 25.0, 50.0


def share_median(t: float, med: float) -> tuple[float, float, float]:
    """Only a median is published (Céreq): the share above t is bounded by one quantile (declared gap)."""
    return (25.0, 0.0, 50.0) if med < t else (75.0, 50.0, 100.0)


# ----------------------------------------------------------------------------------------------------------- InserSup
def _year(promo: str | None) -> int:
    from . import insertion as INS
    ys = INS.promo_years(promo) if promo else ()
    return max(ys) if ys else 0


def pick(rows: list[dict], fields: list[str], promos: tuple | None = None) -> dict | None:
    """The row of the latest class carrying every field (a single class before a pooled one); several rows of that class = no
    figure (published in parts). `promos`: only classes whose every year is in it (the base classes)."""
    from . import insertion as INS
    ok = [r for r in rows if all(r.get(f) is not None for f in fields)
          and (promos is None or set(INS.promo_years(r["promo"])) <= set(promos))]
    if not ok:
        return None
    best = max(ok, key=lambda r: (not r["pooled"], _year(r["promo"])))
    same = [r for r in ok if r["promo"] == best["promo"]]
    return best if len(same) == 1 else None


def stable(r: dict, h: int) -> float:
    """E(k) of an InserSup row, in percent of the LEAVERS: salaried-in-France rate x stable share among them (v3 4.1)."""
    return r[f"tx_sortants_en_emploi_sal_fr_{h}"] * r[f"tx_sortants_en_emploi_stable_{h}"] / 100


def emp_fields(h: int) -> list[str]:
    return [f"tx_sortants_en_emploi_sal_fr_{h}", f"tx_sortants_en_emploi_stable_{h}"]


def sal_fields(h: int) -> list[str]:
    return [f"salaire_q1_{h}", f"salaire_q2_{h}", f"salaire_q3_{h}"]


class Data:
    """Everything read once from the warehouse."""

    def __init__(self, con, promos: tuple | None = None):
        from . import success as SU
        self.promos = promos
        q = lambda s, a=(): con.execute(s, list(a)).fetchall()   # noqa: E731
        cur = con.execute("SELECT * FROM core.insersup")
        cols = [d[0] for d in cur.description]
        self.ins = [dict(zip(cols, r)) for r in cur.fetchall()]
        self.nat = {}
        for t in {x for v in TYPES.values() for x in v} | {"Bachelor universitaire de technologie"}:
            self.nat[t] = [r for r in self.ins if r["type_diplome"] == t and r["id_paysage"] == "all" and r["diplome"] == "all"]
        self.cereq = {code: (em, edi, rev) for (code, em, edi, rev) in q(
            "SELECT code, taux_emploi, taux_edi, revenu_travail FROM core.cereq_diplome WHERE horizon = ?", [CEREQ_H])}
        self.session = q("SELECT max(session) FROM core.formation_year")[0][0]
        self.forms = {c: (f, contrat, bg, bt, bp) for c, f, contrat, bg, bt, bp in q(
            """SELECT cod_aff_form, any_value(fili), any_value(contrat_etab), sum(acc_bg), sum(acc_bt), sum(acc_bp)
               FROM core.formation_year WHERE session = ? GROUP BY 1""", [self.session])}
        self.lic_link = {c: (e, d, p or SU.SIES_PAYSAGE.get(e)) for c, e, d, p in q(
            "SELECT cod_aff_form, etab, discipline, id_paysage FROM core.licence_success_link WHERE session = ?", [self.session])}
        self.lic_ok = {(e, d): t for e, d, t in q(
            "SELECT etab, discipline, taux FROM core.licence_success WHERE kind = 'reussite34' AND taux IS NOT NULL")}
        self.master_p = {}
        for code, cohort, taux in q("""SELECT code, cohort, taux FROM core.poursuite_national WHERE source_kind = 'master_nat'
                                       AND tab = 'poursuite_lg' AND dim = 'discipline' AND taux IS NOT NULL ORDER BY cohort"""):
            self.master_p[code] = taux                       # the latest cohort wins
        self.but_link = {c: (e, p or SU.SIES_PAYSAGE.get(e)) for c, e, p in q(
            "SELECT cod_aff_form, etab, id_paysage FROM core.but_success_link WHERE session = ?", [self.session])}
        self.but_ok = {e: t for e, t in q("SELECT etab, taux FROM core.but_success WHERE kind = 'reussite3' AND taux IS NOT NULL")}
        self.but_p = {e: (t, m, co, ing) for e, t, m, co, ing in q(
            """SELECT etab, taux_poursuite, taux_master, taux_commerce, taux_ingenieur FROM core.but_success
               WHERE kind = 'poursuite' AND taux_poursuite IS NOT NULL""")}
        self.bts = {}
        for c, src, uai, lib in q("""SELECT cod_aff_form, ij_source, uai, ij_libelle FROM core.bts_insertion_link
                                     WHERE session = ? AND status = 'ok' AND ij_source IS NOT NULL""", [self.session]):
            self.bts.setdefault(c, []).append((src, uai, lib))
        self.ij: dict = {}                               # several rows under one key (two diploma codes, a renamed BTS): kept
        for s, u, l, pp, e in q(f"SELECT source, uai, libelle_formation, part_poursuite, taux_emploi_{H_BTS} FROM core.inserjeunes_bts"):
            self.ij.setdefault((s, u, l), []).append((pp, e))
        self.mon = {}
        for pid, disc, mention, n in q("""SELECT id_paysage, discipline, mention, sum(n_accept) FROM core.monmaster
                                          WHERE session = (SELECT max(session) FROM core.monmaster) AND n_accept > 0
                                          GROUP BY ALL"""):
            self.mon.setdefault((pid, disc), []).append((mention, n))

    # national figures ---------------------------------------------------------------------------------------------------
    def nat_stable(self, t: str, h: int = H) -> float | None:
        r = pick(self.nat.get(t, []), emp_fields(h), self.promos)
        return stable(r, h) if r else None

    def nat_q(self, t: str, h: int = H):
        r = pick(self.nat.get(t, []), sal_fields(h), self.promos)
        return tuple(r[f] for f in sal_fields(h)) if r else None

    def cereq_e(self, code: int) -> float | None:
        em, edi, _ = self.cereq.get(code, (None, None, None))
        return em * edi / 100 if em is not None and edi is not None else None

    def nondip(self, bg, bt, bp) -> tuple[Comp | None, float | None]:
        """Non-graduates: the Céreq exit at bac level of each route, mixed by the formation's published admits per route."""
        mix = {"bg": bg or 0, "bt": bt or 0, "bp": bp or 0}
        tot = sum(mix.values()) or 0
        if not tot:
            mix, tot = {"bg": 1}, 1
        e = rev = 0.0
        for k, n in mix.items():
            ek = self.cereq_e(CEREQ_BAC[k])
            rk = self.cereq.get(CEREQ_BAC[k], (None, None, None))[2]
            if ek is None or rk is None:
                return None, None
            e += ek * n / tot
            rev += rk * n / tot
        return Comp(e, False, "cereq_non_diplome"), rev


def seuils(data: "Data") -> dict:
    """v3 4.1: the threshold of an exit level = the national median at 30 months of the 2019-2021 classes, weighted by leavers,
    over the InserSup types of that level (single classes only)."""
    out = {}
    for lvl, types in TYPES.items():
        num = den = 0.0
        for t in types:
            for r in data.nat.get(t, []):
                if r["pooled"] or _year(r["promo"]) not in PROMOS_BASE:
                    continue
                n, m = r[f"nb_sortants_{H}"], r[f"salaire_q2_{H}"]
                if n and m:
                    num += n * m
                    den += n
        out[lvl] = round(num / den, 2) if den else None
    return out


# ------------------------------------------------------------------------------------------------------- formations
def _ins_rows(data: "Data", pid: str, t: str, diplome: str = "all") -> list[dict]:
    return [r for r in data.ins if r["id_paysage"] == pid and r["type_diplome"] == t and r["diplome"] == diplome]


def _salary_comp(data: "Data", rows: list[dict], t3: float, h: int = H) -> Comp | None:
    r = pick(rows, sal_fields(h), data.promos)
    if not r:
        return None
    c, lo, hi = share_above(t3, *(r[f] for f in sal_fields(h)))
    return Comp(c, True, "insersup_salaire", lo, hi)


def _nat_salary(data: "Data", t: str, thr: float) -> Comp | None:
    qq = data.nat_q(t)
    if not qq:
        return None
    c, lo, hi = share_above(thr, *qq)
    return Comp(c, False, "insersup_salaire_national", lo, hi)


def licence(data: "Data", cod: str, f: tuple, thr: dict) -> dict:
    from . import licence_master as LM
    fili, contrat, bg, bt, bp = f
    link = data.lic_link.get(cod)
    if not link or not link[2] or not link[1] or contrat != "Public":
        return {"raison": "non_rattachee"}
    etab, disc, pid = link
    nd, nd_rev = data.nondip(bg, bt, bp)
    if nd is None:
        return {"raison": "cereq_absent"}
    pd = data.lic_ok.get((etab, disc))
    pd_c = Comp(pd, True, "sies_reussite") if pd is not None else None
    if pd_c is None:
        nat = data.lic_ok.get(("__national__", disc))
        if nat is None:
            return {"raison": "reussite_absente"}
        pd_c = Comp(nat, False, "sies_reussite_national")
    pm = data.master_p.get(disc, data.master_p.get("toutes"))
    if pm is None:
        return {"raison": "poursuite_absente"}
    lg = pick(_ins_rows(data, pid, "Licence générale"), emp_fields(H), data.promos)
    if lg:
        el = Comp(stable(lg, H), True, "insersup_licence_universite")
    else:
        v = data.nat_stable("Licence générale")
        if v is None:
            return {"raison": "insersup_absent"}
        el = Comp(v, False, "insersup_licence_national")
    # the university's masters of the discipline, each converted, weighted by MonMaster admits (v3 4.1)
    num = den = 0.0
    snum = slo = shi = 0.0
    sden = 0.0
    mrows = [r for r in data.ins if r["id_paysage"] == pid and r["type_diplome"] == "Master LMD" and r["diplome"] != "all"
             and r["discipline"] == disc]
    by = {}
    for r in mrows:
        by.setdefault(LM.key(r["libelle"]), []).append(r)
    for mention, n in data.mon.get((pid, disc), []):
        rows = by.get(LM.key(mention))
        if not rows:
            continue
        r = pick(rows, emp_fields(H), data.promos)
        if r:
            num += stable(r, H) * n
            den += n
        s = _salary_comp(data, rows, thr["bac+5"]) if thr.get("bac+5") else None
        if s:
            snum += s.v * n
            slo += s.lo * n
            shi += s.hi * n
            sden += n
    if den:
        em = Comp(num / den, True, "insersup_masters_universite")
    else:
        v = data.nat_stable("Master LMD")
        if v is None:
            return {"raison": "insersup_absent"}
        em = Comp(v, False, "insersup_master_national")
    sl = _salary_comp(data, _ins_rows(data, pid, "Licence générale"), thr["bac+3"]) if thr.get("bac+3") else None
    if sl is None and thr.get("bac+3"):
        sl = _nat_salary(data, "Licence générale", thr["bac+3"])
    sm = Comp(snum / sden, True, "insersup_salaire_masters", slo / sden, shi / sden) if sden else (
        _nat_salary(data, "Master LMD", thr["bac+5"]) if thr.get("bac+5") else None)
    snd = None
    if nd_rev is not None and thr.get("bac+3"):
        c, lo, hi = share_median(thr["bac+3"], nd_rev)
        snd = Comp(c, False, "cereq_revenu_non_diplome", lo, hi)
    return {"type": "licence", "pd": pd_c, "pm": Comp(pm, False, "sies_poursuite_master_national"), "el": el, "em": em, "nd": nd,
            "sl": sl, "sm": sm, "snd": snd}


def but(data: "Data", cod: str, f: tuple, thr: dict) -> dict:
    fili, contrat, bg, bt, bp = f
    link = data.but_link.get(cod)
    if not link or not link[1]:
        return {"raison": "non_rattachee"}
    etab, pid = link
    nd, _ = data.nondip(bg, bt, bp)
    if nd is None:
        return {"raison": "cereq_absent"}
    pd = data.but_ok.get(etab)
    pd_c = Comp(pd, True, "sies_reussite_but") if pd is not None else None
    if pd_c is None:
        nat = data.but_ok.get("__national__")
        if nat is None:
            return {"raison": "reussite_absente"}
        pd_c = Comp(nat, False, "sies_reussite_but_national")
    pp = data.but_p.get(etab)
    own_p = pp is not None
    if pp is None:
        pp = data.but_p.get("__national__")
        if pp is None:
            return {"raison": "poursuite_absente"}
    tp, tm, tc, ti = pp
    bac5 = min(tp, (tm or 0) + (tc or 0) + (ti or 0))
    lp, ma = data.nat_stable("Licence professionnelle"), data.nat_stable("Master LMD")
    if lp is None or ma is None:
        return {"raison": "insersup_absent"}
    ep = (bac5 * ma + (tp - bac5) * lp) / tp if tp else lp
    r = pick(_ins_rows(data, pid, "Bachelor universitaire de technologie"), emp_fields(H_BUT), data.promos) if pid else None
    if r:
        es = Comp(stable(r, H_BUT), True, "insersup_but_universite_18_mois")
    else:
        v = data.nat_stable("Bachelor universitaire de technologie", H_BUT)
        if v is None:
            return {"raison": "insersup_absent"}
        es = Comp(v, False, "insersup_but_national_18_mois")
    return {"type": "but", "pd": pd_c, "pp": Comp(tp, own_p, "sies_poursuite_but"), "es": es,
            "ep": Comp(ep, False, "insersup_poursuites_national"), "nd": nd}


def bts(data: "Data", cod: str, f: tuple) -> dict:
    fili, contrat, bg, bt, bp = f
    links = data.bts.get(cod) or []
    src = [x for x in links if x[0] == "lycee"] or [x for x in links if x[0] == "apprentissage"]
    if len(src) != 1:
        return {"raison": "non_rattachee" if not src else "plusieurs_lignes"}
    rows = data.ij.get(src[0]) or [(None, None)]
    if len(rows) != 1:                                   # never one of them picked arbitrarily (red team RG13)
        return {"raison": "plusieurs_lignes"}
    pp, e12 = rows[0]
    if pp is None or e12 is None:
        return {"raison": "inserjeunes_masque"}
    nd, _ = data.nondip(bg, bt, bp)
    edi = data.cereq.get(CEREQ_BTS, (None, None, None))[1]
    lp = data.nat_stable("Licence professionnelle")
    if nd is None or edi is None or lp is None:
        return {"raison": "national_absent"}
    return {"type": "bts", "pp": Comp(pp, True, "inserjeunes_poursuite"),
            "es": Comp(e12 * edi / 100, True, "inserjeunes_emploi_12_x_cereq_edi"),
            "ep": Comp(lp, False, "insersup_lp_national"), "nd": nd,
            "ab": Comp(sum(ABANDON) / 2 * 100, False, "abandon_premiere_annee", ABANDON[0] * 100, ABANDON[1] * 100)}


def own_count(spec: dict) -> int:
    return sum(1 for k, c in spec.items() if isinstance(c, Comp) and c.own and k in ("pd", "pp", "el", "em", "es"))


# -------------------------------------------------------------------------------------------------------- criteria
def criteria(np, spec: dict, rng, n: int, largeur: float = LARGEUR) -> tuple:
    """(c1, c2 or None) as arrays of n draws; n = 0 gives the central values (arrays of one)."""
    if n == 0:
        g = lambda c: np.array([c.v])                 # noqa: E731
    else:
        g = lambda c: c.draw(np, rng, n, largeur)       # noqa: E731
    t = spec["type"]
    if t == "licence":
        pd, pm, el, em, nd = g(spec["pd"]) / 100, g(spec["pm"]) / 100, g(spec["el"]), g(spec["em"]), g(spec["nd"])
        c1 = pd * (pm * em + (1 - pm) * el) + (1 - pd) * nd
        parts = [(pd * (1 - pm) * el, spec["sl"]), (pd * pm * em, spec["sm"]), ((1 - pd) * nd, spec["snd"])]
        parts = [(w, c) for w, c in parts if c is not None]
        if not parts:
            return c1, None
        num = sum(w * g(c) for w, c in parts)
        den = sum(w for w, _ in parts)
        c2 = np.where(den > 0, num / np.where(den > 0, den, 1), 0.0)
        return c1, c2
    if t == "but":
        pd, pp, es, ep, nd = g(spec["pd"]) / 100, g(spec["pp"]) / 100, g(spec["es"]), g(spec["ep"]), g(spec["nd"])
        return pd * (pp * ep + (1 - pp) * es) + (1 - pd) * nd, None
    ab, pp, es, ep, nd = g(spec["ab"]) / 100, g(spec["pp"]) / 100, g(spec["es"]), g(spec["ep"]), g(spec["nd"])
    return ab * nd + (1 - ab) * (pp * ep + (1 - pp) * es), None


# ------------------------------------------------------------------------------------------------------- optionality
def rome_tables(rome_zip: Path) -> tuple[dict, dict, set]:
    """(parent per fiche, ROME « mobilités » targets per fiche, regulated fiches) from the ROME 4.0 export."""
    import zipfile
    from . import robustesse_formation as RF
    with zipfile.ZipFile(rome_zip) as z:
        ref = {r["code_rome"]: r for r in RF._csv(z, "referentiel_code_rome_v")}
        mob: dict = {}
        for r in RF._csv(z, "rubrique_mobilite"):
            mob.setdefault(r["code_rome"], set()).add(r["code_rome_cible"])
    parent = {k: (r.get("code_rome_parent") or k) for k, r in ref.items()}
    regl = {k for k, r in ref.items() if (r.get("emploi_reglemente") or "").strip().upper() == "O"}
    return parent, mob, regl


def family_tables(con) -> tuple[dict, dict, dict, dict]:
    """(FAP-2009 codes per ROME, FAP-87 group per FAP-2009 3-character code, employment 2019 per group, relative wage w per
    group): the families of criterion 3 (v3 4.1), shared with pre-registration v8's passerelles and inflow."""
    fam09: dict = {}
    for rome, fap in con.execute("SELECT rome, fap2009 FROM core.nomen_rome_fap2009").fetchall():
        fam09.setdefault(rome, set()).add(fap)
    groups, emp = {}, {}
    for code, membres, e in con.execute("SELECT fap87, membres, emploi_2019 FROM core.m2030_famille").fetchall():
        if e is None:
            continue
        emp[code] = e
        for m in (membres or code).split(","):
            groups[m.strip()] = code
    # w(F): mean FTE salary (private) of F's professions, weighted by FTE headcount, relative to the national mean
    sal = {p: (m, n) for p, m, n in con.execute(
        "SELECT pcs, moyenne, eqtp FROM core.salaire_pcs WHERE secteur = 'prive' AND moyenne IS NOT NULL AND eqtp > 0").fetchall()}
    split: dict = {}
    try:
        for a, b in con.execute("SELECT pcs2003, pcs FROM core.salaire_pcs_split").fetchall():
            split.setdefault(a, []).append(b)
    except Exception:  # noqa: BLE001 - warehouse built before PR S4
        pass
    nat = sum(m * n for m, n in sal.values()) / sum(n for _, n in sal.values())
    acc: dict = {}
    for fap, pcs in con.execute("SELECT fap2009, pcs FROM core.salaire_fap_pcs").fetchall():
        g = groups.get(fap[:3])
        if g is None:
            continue
        for p in split.get(pcs.upper(), [pcs.upper()]):
            if p in sal:
                acc.setdefault(g, {})[p] = sal[p]
    w = {g: (sum(m * n for m, n in d.values()) / sum(n for _, n in d.values())) / nat for g, d in acc.items()}
    return fam09, groups, emp, w


def job_romes(con) -> dict:
    """{job: ROME codes}: a job linked by Onisep keeps its own codes; a job linked by name keeps ALL its fallback codes (MET.942:
    H3402 and H3403; Codex, PR #181)."""
    romes: dict = {}
    for mid, rome in con.execute("SELECT met_id, rome FROM core.onisep_metier_rome").fetchall():
        romes.setdefault(mid, set()).add(rome)
    primary = set(romes)
    try:
        for mid, rome in con.execute("SELECT met_id, rome FROM core.nomen_metier_rome_titre WHERE rome IS NOT NULL").fetchall():
            if mid not in primary:
                romes.setdefault(f"{mid}", set()).add(rome)
    except Exception:  # noqa: BLE001
        pass
    return romes


def optionality(con, rome_zip: Path) -> dict:
    """{job: {"o": O, "familles": n, "cibles": n, "reglementees": n}} (v3 4.1, criterion 3)."""
    parent, mob, regl = rome_tables(rome_zip)
    fam09, groups, emp, w = family_tables(con)
    tot_emp = sum(emp.values())

    def fams(code: str) -> set:
        return {groups[f[:3]] for f in fam09.get(parent.get(code, code), set()) if f[:3] in groups}

    romes = job_romes(con)
    out = {}
    for mid, codes in romes.items():
        own = set().union(*(fams(c) for c in codes))
        cibles = set().union(*(mob.get(c, set()) for c in codes)) - set(codes)
        ok = cibles - regl
        reach = set().union(*(fams(c) for c in ok)) - own if ok else set()
        if not own and not reach:
            continue
        o = sum((emp[F] / tot_emp) * w[F] for F in reach if F in w and F in emp)
        out[mid] = {"o": round(o, 6), "familles": len(reach), "cibles": len(cibles), "reglementees": len(cibles & regl),
                    "sans_salaire": sum(1 for F in reach if F not in w)}
    return out


def formation_o(omega: dict, opt: dict) -> float | None:
    """The outlets' O, weighted as the published model weighs them (ω normalised; jobs without O left out, said)."""
    pairs = [(wt, opt[j]["o"]) for j, wt in omega.items() if j in opt]
    tot = sum(wt for wt, _ in pairs)
    return sum(wt * o for wt, o in pairs) / tot if tot else None


# ----------------------------------------------------------------------------------------------------------- ELECTRE
def percentile(xs: list[float], p: float) -> float:
    """Linear interpolation between order statistics (numpy's default), written out for the red team."""
    s = sorted(xs)
    k = (len(s) - 1) * p / 100
    lo, hi = math.floor(k), math.ceil(k)
    return s[lo] + (s[hi] - s[lo]) * (k - lo)


def profiles(values: dict) -> dict:
    """{criterion: [b1, b2, b3, b4]} from the base formations' central values of one exit level."""
    return {k: [round(percentile(v, p), 6) for p in CENTILES] for k, v in values.items() if len(v) >= 5}


def thresholds(b: list[float], crit: str) -> list[tuple[float, float, float]]:
    """(q, p, v) per profile b1..b4 (v3 4.3)."""
    out = []
    for h in range(4):
        q = Q_POINTS if crit in ("c1", "c2") else Q_OPT * (b[3] - b[0])
        v = (b[1] - b[0]) if h == 0 else (b[h] - b[h - 1])
        p = min(2 * q, v / 2)
        if p == v / 2 and p < 2 * q:
            q = p / 2
        out.append((q, p, v))
    return out


def digest(prof: dict) -> str:
    return hashlib.sha256(json.dumps(prof, sort_keys=True).encode()).hexdigest()


def credibility(np, g: dict, prof: dict, thr: dict, w: dict, h: int):
    """σ(a, b_h) for arrays of draws g {crit: array}."""
    conc = 0.0
    disc = []
    for k, wk in w.items():
        b = prof[k][h]
        q, p, v = thr[k][h]
        x = g[k]
        c = np.clip((x - (b - p)) / (p - q), 0, 1) if p > q else (x >= b - q).astype(float)
        d = np.clip(((b - p) - x) / (v - p), 0, 1) if v > p else (x < b - p).astype(float)
        conc = conc + wk * c
        disc.append(d)
    sigma = conc.copy()
    for d in disc:
        f = np.where(d > conc, (1 - d) / np.where(conc < 1, 1 - conc, 1), 1.0)
        sigma = sigma * f
    return sigma


def assign(np, g: dict, prof: dict, thr: dict, w: dict, lam: float = LAMBDA):
    """Pessimistic ELECTRE Tri-B: the highest class whose lower profile is outranked (class 1..5)."""
    n = len(next(iter(g.values())))
    cls = np.ones(n, dtype=np.int8)
    done = np.zeros(n, dtype=bool)
    for h in (3, 2, 1, 0):
        s = credibility(np, g, prof, thr, w, h) >= lam
        hit = s & ~done
        cls[hit] = h + 2
        done |= s
    return cls


def probable(dist) -> int:
    """The most probable class (1..5) of a distribution over the five classes; a tie goes to the higher class (v3 5: the
    nominal class is the most probable one)."""
    return max(range(5), key=lambda i: (dist[i], i)) + 1


def label(dist: list[float], seuil: float = AFFICHE) -> dict:
    """The probabilised class: alone from `seuil`, else the two most probable classes, in order."""
    best = probable(dist) - 1
    if dist[best] >= seuil:
        return {"classe": CLASSES[best]}
    two = sorted(sorted(range(5), key=lambda i: (-dist[i], -i))[:2])
    return {"entre": [CLASSES[two[0]], CLASSES[two[1]]]}


def pearson(a: list[float], b: list[float]) -> float | None:
    n = len(a)
    if n < 3:
        return None
    ma, mb = sum(a) / n, sum(b) / n
    sa = math.sqrt(sum((x - ma) ** 2 for x in a))
    sb = math.sqrt(sum((y - mb) ** 2 for y in b))
    return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / (sa * sb) if sa and sb else None


# ------------------------------------------------------------------------------------------------------------- build
def specs(con, omega: dict, rome_zip: Path, promos: tuple | None = None) -> tuple[dict, dict, dict]:
    """({cod: spec or {raison}}, thresholds, optionality per job)."""
    data = Data(con, promos)
    thr = seuils(Data(con, PROMOS_BASE) if promos is None else data)
    opt = optionality(con, rome_zip) if rome_zip.exists() else {}
    out = {}
    for cod, f in data.forms.items():
        fili = f[0]
        if fili not in FILIERES:
            out[cod] = {"raison": "chiffres_nationaux" if fili in NATIONAL_SEUL else "aucun_chiffre"}
            continue
        s = licence(data, cod, f, thr) if fili in ("Licence", "Licence_Las") else but(data, cod, f, thr) if fili == "BUT" \
            else bts(data, cod, f)
        if "raison" in s:
            out[cod] = s
            continue
        if not own_count(s):
            out[cod] = {"raison": "chiffres_nationaux"}
            continue
        o = formation_o(omega.get(cod) or {}, opt)
        if o is None:
            out[cod] = {"raison": "sans_metiers"}
            continue
        s["c3"], s["niveau"], s["fili"] = o, NIVEAU[fili], fili
        out[cod] = s
    return out, thr, opt


def centrals(np, sp: dict) -> dict:
    """{cod: {c1, c2?, c3}} central values of the formations with a spec."""
    out = {}
    for cod, s in sp.items():
        if "raison" in s:
            continue
        c1, c2 = criteria(np, s, None, 0)
        out[cod] = {"c1": float(c1[0]), "c3": s["c3"], **({"c2": float(c2[0])} if c2 is not None else {})}
    return out


def base_profiles(np, con, omega: dict, rome_zip: Path) -> dict:
    """Profiles per exit level from the BASE formations (own figures from the 2019-2021 classes), central values."""
    sp, _, _ = specs(con, omega, rome_zip, PROMOS_BASE)
    cen = centrals(np, sp)
    by: dict = {}
    for cod, v in cen.items():
        lvl = sp[cod]["niveau"]
        for k, x in v.items():
            by.setdefault(lvl, {}).setdefault(k, []).append(x)
    return {lvl: profiles(v) for lvl, v in sorted(by.items())}


def weights_of(s: dict) -> dict:
    return W if s.get("sl") is not None or s.get("sm") is not None or s.get("snd") is not None else W_SANS_C2


def run(np, sp: dict, prof: dict, draws: int = N_DRAWS, seed: int = SEED, largeur: float = LARGEUR) -> dict:
    """{cod: {"dist": [p1..p5], "nominale": class, "plancher": bool}} for every formation with a spec and profiles."""
    rng = np.random.default_rng(seed)
    out = {}
    thr = {lvl: {k: thresholds(b, k) for k, b in p.items()} for lvl, p in prof.items()}
    for cod in sorted(sp):
        s = sp[cod]
        if "raison" in s or s["niveau"] not in prof:
            continue
        w = weights_of(s)
        p, t = prof[s["niveau"]], thr[s["niveau"]]
        if any(k not in p for k in w):
            continue
        c1, c2 = criteria(np, s, rng, draws, largeur)
        g = {"c1": c1, "c3": np.full(draws, s["c3"])}
        if "c2" in w:
            g["c2"] = c2
        cls = assign(np, g, p, t, w)
        low = (g["c3"] < p["c3"][0]) | ((g["c2"] < p["c2"][0]) if "c2" in w else False)
        floor = bool(low.mean() > PLANCHER)
        lowered = floor and bool((cls > 3).any())        # measured: the veto usually classes them lower already
        if floor:
            cls = np.minimum(cls, 3)
        dist = [float((cls == i + 1).mean()) for i in range(5)]
        nom = probable(dist)                             # v3 5: the nominal class is the MOST PROBABLE one (Codex, PR #181)
        out[cod] = {"dist": dist, "nominale": nom, "plancher": floor, "abaisse": lowered}
    return out


def nationale(s: dict) -> bool:
    """A formation with at least one component drawn ± the width (a national figure without a published range)."""
    return any(isinstance(c, Comp) and not c.own and c.lo is None for c in s.values())


def largeur_sens(sp: dict, res: dict, res_l: dict) -> dict:
    """v3 4.1: the same frozen profiles with the national components drawn ± LARGEUR_SENS instead of ± LARGEUR. Shares among the
    formations classed in both runs, and among those with a national component (the only ones the width moves)."""
    cods = [c for c in res if c in res_l]
    nat = [c for c in cods if nationale(sp[c])]

    def share(xs, f):
        return round(sum(1 for c in xs if f(c)) / len(xs), 4) if xs else None

    return {"largeur": LARGEUR, "largeur_sens": LARGEUR_SENS, "formations": len(cods), "nationales": len(nat),
            "meme_nominale": share(cods, lambda c: res_l[c]["nominale"] == res[c]["nominale"]),
            "meme_nominale_nationales": share(nat, lambda c: res_l[c]["nominale"] == res[c]["nominale"]),
            "deux_niveaux": share(cods, lambda c: abs(res_l[c]["nominale"] - res[c]["nominale"]) >= 2),
            "entre": share(cods, lambda c: "classe" not in label(res_l[c]["dist"])),
            "entre_nominal": share(cods, lambda c: "classe" not in label(res[c]["dist"]))}


def ordered_pairs(np, dists: list[list[float]], seuil: float = ORDRE, chunk: int = 400) -> dict:
    """Share of pairs (a, b) with P(class a > class b) >= seuil or the reverse, draws independent between formations."""
    D = np.asarray(dists, dtype=float)
    n = len(D)
    if n < 2:
        return {"paires": 0, "ordonnees": None}
    below = np.cumsum(D, axis=1) - D                     # P(class < i)
    count = 0
    for i in range(0, n, chunk):
        above = D[i:i + chunk] @ below.T                 # P(a > b) for a in the chunk, every b
        under = below[i:i + chunk] @ D.T                 # P(b > a)
        idx = np.arange(i, min(i + chunk, n))[:, None]
        mask = np.arange(n)[None, :] > idx               # each unordered pair once
        count += int((((above >= seuil) | (under >= seuil)) & mask).sum())
    pairs = n * (n - 1) // 2
    return {"paires": pairs, "ordonnees": round(count / pairs, 4)}


def classes_under(np, g: dict, prof: dict, thr: dict, keys: list, ws, lam: float = LAMBDA):
    """Pessimistic ELECTRE Tri-B for M criterion draws (g {crit: (M,)}) under Wd weight vectors (ws (Wd, J), columns in `keys`
    order): classes (M, Wd), the same arithmetic as `credibility` / `assign`."""
    m, wd = len(g[keys[0]]), ws.shape[0]
    cls = np.ones((m, wd), dtype=np.int8)
    done = np.zeros((m, wd), dtype=bool)
    for h in (3, 2, 1, 0):
        cc, dd = [], []
        for k in keys:
            b = prof[k][h]
            q, p, v = thr[k][h]
            x = g[k]
            cc.append(np.clip((x - (b - p)) / (p - q), 0, 1) if p > q else (x >= b - q).astype(float))
            dd.append(np.clip(((b - p) - x) / (v - p), 0, 1) if v > p else (x < b - p).astype(float))
        conc = np.stack(cc, 1) @ ws.T
        sig = conc.copy()
        for d in dd:
            if d.any():
                d2 = d[:, None]
                sig = sig * np.where(d2 > conc, (1 - d2) / np.where(conc < 1, 1 - conc, 1), 1.0)
        s = sig >= lam
        cls[s & ~done] = h + 2
        done |= s
    return cls


def most_probable(np, cls):
    """The most probable class of each column of (M, Wd) classes, a tie to the higher class (`probable`)."""
    cnt = np.stack([(cls == c).sum(0) for c in range(5, 0, -1)])     # rows: classes 5..1
    return 5 - np.argmax(cnt, axis=0)


def t3(np, sp: dict, prof: dict, res: dict | None = None, draws: int = N_T3, mesure: int = N_T3_MESURE,
       seed: int = SEED) -> dict:
    """Stability T3 on the NOMINAL class, the most probable one (v3 5 and 8): weights from a Dirichlet law centred on the nominal
    weights (the largest weight's coefficient of variation CV_T3), and each criterion removed in turn (weights renormalised). The
    most probable class under every weight vector is read on `mesure` of the formation's own criterion draws, the SAME draws for
    every weight vector and for the reference (common draws: the comparison measures the weights, not the sampling); the floor
    of `run` applies."""
    from . import robustesse_diagnostics as RD
    rng = np.random.default_rng(seed)
    rmes = np.random.default_rng(seed + 1)
    thr = {lvl: {k: thresholds(b, k) for k, b in p.items()} for lvl, p in prof.items()}
    same = two = tot = 0
    accord = n_ref = 0
    removed: dict = {}
    for cod in sorted(sp):
        s = sp[cod]
        if "raison" in s or s["niveau"] not in prof:
            continue
        w = weights_of(s)
        p, t = prof[s["niveau"]], thr[s["niveau"]]
        if any(k not in p for k in w):
            continue
        keys = list(w)
        c1, c2 = criteria(np, s, rmes, mesure)
        g = {"c1": c1, "c3": np.full(mesure, s["c3"])}
        if "c2" in w:
            g["c2"] = c2
        floor = bool((res or {}).get(cod, {}).get("plancher"))

        def mode(ws, ks=keys):
            cl = classes_under(np, g, p, t, ks, ws)
            if floor:
                cl = np.minimum(cl, 3)
            return most_probable(np, cl)

        nom = int(mode(np.array([[w[k] for k in keys]]))[0])
        if res and cod in res:
            n_ref += 1
            accord += int(nom == res[cod]["nominale"])
        c = RD.concentration(tuple(w.values()), CV_T3)
        ws = rng.dirichlet([c * w[k] for k in keys], draws)
        diff = np.abs(mode(ws).astype(int) - nom)
        same += int((diff == 0).sum())
        two += int((diff >= 2).sum())
        tot += draws
        for k in keys:                                   # the removed criterion leaves the concordance AND the veto
            rest = [j for j in keys if j != k]
            sw = sum(w[j] for j in rest)
            r = removed.setdefault(k, [0, 0])
            r[0] += int(int(mode(np.array([[w[j] / sw for j in rest]]), rest)[0]) == nom)
            r[1] += 1
    if not tot:
        return {}
    res_ = {"tirages": draws, "tirages_mesure": mesure, "graine": seed, "cv": CV_T3, "meme_classe": round(same / tot, 4),
            "deux_classes": round(two / tot, 4)}
    res_["critere"] = res_["meme_classe"] >= T3_SAME and res_["deux_classes"] <= T3_TWO
    res_["retrait"] = {k: round(a / b, 4) for k, (a, b) in removed.items()}
    if n_ref:
        res_["accord_nominale"] = round(accord / n_ref, 4)    # the reference read on `mesure` draws = run's nominal class
    return res_


def _fin(label) -> int | None:
    """The last year a label prints (« cumul 2023-2024 » -> 2024, « 2025 » -> 2025), None without one."""
    import re
    ys = re.findall(r"(?<!\d)(?:19|20)\d{2}(?!\d)", str(label or ""))
    return int(ys[-1]) if ys else None


def t3_statut(inserjeunes: list, promos: list) -> str:
    """v6 4: T3 is confirmatory on the first warehouse whose insertion data are NEWER than v6's deposit (an Inserjeunes vintage
    ending after « cumul 2023-2024 », or an InserSup class after 2024), exploratory otherwise: the same data, missing data or
    older data are not new (Codex, PR #194)."""
    depot_ij = max(_fin(a) for a in DEPOT_INSERJEUNES)
    ij = [y for y in (_fin(a) for a in inserjeunes) if y is not None]
    years = [y for y in (_fin(p) for p in promos) if y is not None]
    new = (bool(ij) and max(ij) > depot_ij) or (bool(years) and max(years) > DEPOT_INSERSUP)
    return "confirmatoire" if new else "exploratoire"


def t3_blocs(statut: str, prev: dict | None, calc) -> tuple:
    """v6 4: (exploratory T3, confirmatory T3). The exploratory one is measured on the deposit's data (seed 2027) and stays
    published once the data are new; the confirmatory one is the FIRST computed on new data (seed 2028), never recomputed by a
    later warehouse. `prev`: the block stored by the previous build of the same version; `calc(seed)`: the T3 on this warehouse."""
    prev = prev if (prev or {}).get("version") == VERSION else {}
    exp = (prev or {}).get("t3")
    exp = exp if (exp or {}).get("statut") == "exploratoire" else None
    conf = (prev or {}).get("t3_confirmatoire")
    conf = conf if (conf or {}).get("statut") == "confirmatoire" else None
    if statut == "exploratoire":
        r = calc(SEED)
        exp = dict(r, statut="exploratoire") if r else r
    elif conf is None:
        r = calc(SEED_T3_CONF)
        conf = dict(r, statut="confirmatoire") if r else None
    return exp, conf


def compute(np, con, omega: dict, rome_zip: Path, old: dict | None = None, draws: int = N_DRAWS, geles="module",
            prev: dict | None = None) -> dict:
    """The whole shadow result (one JSON block). `geles`: the frozen profiles ("module" = PROFILS_GELES; None = classify with the
    profiles computed on this warehouse, a red team's crafted data)."""
    sp, thr, opt = specs(con, omega, rome_zip)
    computed = base_profiles(np, con, omega, rome_zip)
    frozen = PROFILS_GELES if geles == "module" else geles
    gele = frozen is not None
    prof = frozen if gele else computed
    res = run(np, sp, prof, draws)
    res_l = run(np, sp, prof, draws, largeur=LARGEUR_SENS)     # v3 4.1: the sensitivity to ± 25 points is published (Codex)
    raisons: dict = {}
    for s in sp.values():
        if "raison" in s:
            raisons[s["raison"]] = raisons.get(s["raison"], 0) + 1
    shown = {}
    for cod, r in res.items():
        shown[cod] = label(r["dist"])
    n = len(res)
    parts = {c: 0 for c in CLASSES}
    entre = 0
    for v in shown.values():
        if "classe" in v:
            parts[v["classe"]] += 1
        else:
            entre += 1
    sens = {str(s): round(sum(1 for r in res.values() if max(r["dist"]) >= s) / n, 4) if n else None for s in AFFICHE_SENS}
    # redundancy and the geometric control, on the base formations' central values (v3 4.3)
    base_sp, _, _ = specs(con, omega, rome_zip, PROMOS_BASE)
    cen = centrals(np, base_sp)
    ij_ = [a for (a,) in con.execute("SELECT DISTINCT annee FROM core.inserjeunes_bts WHERE annee IS NOT NULL ORDER BY 1").fetchall()]
    pr_ = [str(p) for (p,) in con.execute("SELECT DISTINCT promo FROM core.insersup WHERE promo IS NOT NULL ORDER BY 1").fetchall()]
    statut = t3_statut(ij_, pr_)
    t3x, t3c = t3_blocs(statut, prev, lambda seed: t3(np, sp, prof, res, seed=seed))
    if t3c is not None and "millesimes" not in t3c:
        t3c = dict(t3c, millesimes=ij_, promos=pr_)       # the new data it was read on, printed
    corr = {}
    for a, b in (("c1", "c2"), ("c1", "c3"), ("c2", "c3")):
        pairs = [(v[a], v[b]) for v in cen.values() if a in v and b in v]
        r = pearson([x for x, _ in pairs], [y for _, y in pairs])
        corr[f"{a}_{b}"] = round(r, 4) if r is not None else None
    fusion = [k for k, r in corr.items() if r is not None and r > CORR_FUSION]
    # the old level (2027.9-f, central scenario's word) x the new nominal class
    croise: dict = {}
    for cod, r in res.items():
        o = (old or {}).get(cod)
        if o is None:
            continue
        key = f"{o}|{CLASSES[r['nominale'] - 1]}"
        croise[key] = croise.get(key, 0) + 1
    out = {
        "version": VERSION, "tirages": draws, "graine": SEED, "lambda": LAMBDA, "poids": W, "poids_sans_c2": W_SANS_C2,
        "seuils_salaire": thr, "profils": prof, "profils_geles": gele, "profils_empreinte": digest(prof),
        "profils_calcules": computed, "profils_calcules_empreinte": digest(computed),
        "formations": len(sp), "avec_classe": n, "raisons": dict(sorted(raisons.items())),
        "parts": {c: round(x / n, 4) for c, x in parts.items()} if n else {}, "entre": round(entre / n, 4) if n else None,
        "plancher": sum(1 for r in res.values() if r["plancher"]),
        "plancher_abaisse": sum(1 for r in res.values() if r["abaisse"]),
        "sensibilite_affichage": sens, "sensibilite_largeur": largeur_sens(sp, res, res_l), "correlations": corr, "fusion": fusion,
        "paires": ordered_pairs(np, [r["dist"] for r in res.values()]),
        "t3": t3x, "t3_confirmatoire": t3c, "t3_statut": statut,
        "croise": dict(sorted(croise.items())),
        "metiers_o": len(opt), "ecarts": [k for k, _ in ECARTS],
        # the BTS base reads the Inserjeunes vintage(s) of the warehouse, not the 2019-2021 classes (gap bts_base_millesime; Codex)
        "base_bts_millesimes": [a for (a,) in con.execute(
            "SELECT DISTINCT annee FROM core.inserjeunes_bts WHERE annee IS NOT NULL ORDER BY 1").fetchall()],
        "par_niveau": {lvl: sum(1 for c in res if sp[c]["niveau"] == lvl) for lvl in sorted(set(NIVEAU.values()))},
    }
    cen = centrals(np, sp)
    det = {}
    for cod, r in sorted(res.items()):
        s = sp[cod]
        om = omega.get(cod) or {}
        tot = sum(om.values()) or 1
        det[cod] = {"dist": [round(x, 4) for x in r["dist"]], "nominale": CLASSES[r["nominale"] - 1], "plancher": r["plancher"],
                    "abaisse": r["abaisse"], "dist_large": [round(x, 4) for x in res_l[cod]["dist"]],
                    "nominale_large": CLASSES[res_l[cod]["nominale"] - 1], "nationale": nationale(s),
                    **shown[cod], "type": s["type"], "niveau": s["niveau"],
                    "criteres": {k: round(v, 6) for k, v in cen[cod].items()},
                    "composantes": {k: c.as_dict() for k, c in sorted(s.items()) if isinstance(c, Comp)},
                    "metiers": [[j, round(w / tot, 6)] for j, w in sorted(om.items()) if j in opt]}
    out["formations_detail"] = det
    out["metiers_detail"] = {j: v for j, v in sorted(opt.items())}
    return out


def old_levels(textes: Path | None, con=None) -> dict:
    """{cod: the published level word of the central scenario} from r35_formation (2027.9-f)."""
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
    out = {}
    for cod, d in rows:
        e = (json.loads(d).get("echelle") or {}).get("niveaux") or []
        if len(e) == 1:
            out[cod] = e[0]
        elif e:
            out[cod] = "entre"
    return out


NEEDED = ("insersup", "cereq_diplome", "formation_year", "licence_success_link", "licence_success", "poursuite_national",
          "but_success_link", "but_success", "bts_insertion_link", "inserjeunes_bts", "monmaster", "nomen_rome_fap2009",
          "m2030_famille", "salaire_pcs", "salaire_fap_pcs", "onisep_metier_rome")


def build(con, textes: Path | None, omega: dict, rome_zip: Path, draws: int = N_DRAWS) -> dict:
    """r38_ombre (cle, data: the page's figures) and r38_detail (cle, data: zlib JSON of every formation's draws, components and
    outlets, for the red team) beside the warehouse, or in core. without the texts file; after robustesse_formation.build. A
    warehouse missing an input stores what is missing, never a partial result."""
    import zlib
    import numpy as np
    have = {t for (t,) in con.execute("SELECT table_name FROM information_schema.tables WHERE table_schema = 'core'").fetchall()}
    absent = [t for t in NEEDED if t not in have] + ([] if rome_zip.exists() else [rome_zip.name])
    res = {"version": VERSION, "absent": absent} if absent else compute(np, con, omega, rome_zip, old_levels(textes, con), draws,
                                                                       prev=previous(textes))
    detail = {k: res.pop(k) for k in ("formations_detail", "metiers_detail") if k in res}
    blob = json.dumps(res, ensure_ascii=False, sort_keys=True)
    packed = zlib.compress(json.dumps(detail, ensure_ascii=False, sort_keys=True).encode(), 9)
    key = f"regle38_{VERSION}"

    def write(c, p):
        c.execute(f"CREATE OR REPLACE TABLE {p}r38_ombre (cle VARCHAR, data VARCHAR)")
        c.execute(f"INSERT INTO {p}r38_ombre VALUES (?, ?)", [key, blob])
        c.execute(f"CREATE OR REPLACE TABLE {p}r38_detail (cle VARCHAR, data BLOB)")
        c.execute(f"INSERT INTO {p}r38_detail VALUES (?, ?)", [key, packed])

    if textes is not None and Path(textes).exists():
        import duckdb
        from . import rapports as RP
        for t in ("r38_ombre", "r38_detail"):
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
    return {"absent": absent} if absent else {"formations": res["formations"], "avec_classe": res["avec_classe"], "entre": res["entre"]}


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
        row = c.execute(f"SELECT data FROM {p}{table} WHERE cle = ?", [f"regle38_{VERSION}"]).fetchone()
    except Exception:  # noqa: BLE001
        return None
    return row[0] if row else None


def previous(textes: Path | None) -> dict | None:
    """The block the previous build stored beside the warehouse (v6 4: the published T3 measures are kept, never redrawn)."""
    if textes is None or not Path(textes).exists():
        return None
    import duckdb
    try:
        c = duckdb.connect(str(textes), read_only=True)
    except Exception:
        return None
    try:
        row = c.execute("SELECT data FROM r38_ombre WHERE cle = ?", [f"regle38_{VERSION}"]).fetchone()
    except Exception:
        row = None
    finally:
        c.close()
    return json.loads(row[0]) if row else None


def stored(con=None) -> dict | None:
    """The page's figures, read like the other shadow blocks of the method page (None before the first build that computed them)."""
    d = _read("r38_ombre", con)
    return json.loads(d) if d else None


def stored_detail(con=None) -> dict | None:
    """Every formation's draws, components and outlets, and every job's optionality (the red team's input)."""
    import zlib
    d = _read("r38_detail", con)
    return json.loads(zlib.decompress(bytes(d))) if d else None
