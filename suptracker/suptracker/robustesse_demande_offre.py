"""Modules 3.3 (demand) and 3.4 (supply) of the CDC « Robustesse 2035 » revision 125, in SHADOW.

Pre-registrations v27 (the seven open points), v28 (families, nomenclature passages, sources) and v29 (precisions fixed
before the first real calculation). Version 2 of the robustesse (perspective 2035): its gate is closed (v26), so nothing a
student reads changes; only the method page reads the stored result.

Three layers, as the brief asks (section 7):

- loading (`familles`, `emploi_familles`, `exposition_familles`, `domaines_tension`, `formations`): official tables and the
  owner's frozen deposits, every passage written in v28;
- drawing (`tirer_parametres`, `_gen`): one generator per parameter group, seed 2027, keyed so that a formation block and a
  draw chunk always get the same numbers;
- equations (`choc_ia`, `delta_ln_emploi`, `sortants`, `stock`, `variation_tension`, `e2`, `rayon_spectral`): pure functions
  on arrays (draw, family, year), testable without data.

`scripts/demande_offre_calcul.py` runs the chain ONCE into `docs/robustesse/demande-offre-resultat.json`; the build never
runs it.
"""
from __future__ import annotations

import collections
import hashlib
import json
import math
import re
import unicodedata
from pathlib import Path



class _NumpyAuBesoin:
    """numpy is imported on first use: the method page (a serving route, no numpy on Vercel) reads `stored` only."""

    def __getattr__(self, nom):
        import numpy
        return getattr(numpy, nom)


np = _NumpyAuBesoin()

VERSION = "rm28"
SEED = 2027                                   # v27 section 9 / v8: one seed, one generator per group
N_TIRAGES = 10_000                            # v8: joint draws
ANNEE_BASE = 2024                             # v27 journal: the Dares series ends in 2024 (stock = employment)
ANNEES = tuple(range(2025, 2036))             # projected years
GROUPES = ("technologie", "macro", "demographie", "comportement", "mesure", "structure")   # v27 section 9 / brief 7
E2_FENETRE = (2031, 2035)                     # brief 3.1: Σ(t = 2031..2035) Δln L < ln 0.9
E2_SEUIL = math.log(0.9)
CENTILES = (5, 25, 50, 75, 95)                # v27 section 9

# v27 section 2 / brief 3.3 and 4.3: the CDC's laws
LAMBDA_ET = 0.15                              # λ_IA ~ N(0 ; 0.15) (not updated: T2 not published, v27 section 5)
N_ET = 0.02                                   # n ~ N(0 ; 0.02) per family and year
PSI = {"psi1": (0.30, 0.20), "psi2": (0.40, 0.25), "psi3": (0.05, 0.05)}   # positive normals
SIGMA_CLASSE = 0.0                            # v27 section 6: σ = 0 (no student sees the class)
SIGMA_SENSIBILITE = (0.1, 0.2, 0.3)
CONCENTRATION_PI = 5.0                        # v27 section 8 (sensitivity 2 to 20)
CONCENTRATION_SENSIBILITE = (2.0, 20.0)
# v27 section 5: the adoption curve
ADOPTION_D = (0.2, 0.8)
ADOPTION_TM = (2027.0, 2032.0)
ADOPTION_PENTE = 0.8
ADOPTION_DEBUT = 2026
# v27 section 2: ρ_C
RHO_C_MIN_ET = 0.05
RHO_C_BORNES = (0.0, 0.99)
F_FAIBLE = 10.0
N_BOOT = 1_000
VOEUX_MIN = 20
# v27 section 4: g's error grows after 2030
G_CROISSANCE = 0.1
G_ANNEE = 2030
# v27 section 10: blocking prior checks and criteria
CTRL_EMPLOI = (-0.35, 0.35, 0.95)
CTRL_IA = (-0.15, 0.15, 0.95)
CTRL_RAYON = 0.90
CRIT_LAMBDA = 0.001
CRIT_STOCK = (0.10, 0.80)
STOCK_ANNEES = (2015, 2024)
BOOT_CLE = 6                                  # v29 4: the ρ_C bootstrap keys come after the six groups (0-5)
BRIDGE_TOL = 0.001                            # v28 section 2: the national total is kept within 0.1 %

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ROOT / "data" / "sources"
RESULTAT = ROOT / "docs" / "robustesse" / "demande-offre-resultat.json"
EMPREINTE_RESULTAT = "93518dbe8d9998c71c527f07747f57f22a3e33449982939b20682da06cc3e0a4"   # v39, computed once, 14 December 2026
# The InserSup rows the published result was computed on (main's warehouse of 16 December 2026: 38,874 rows, 101 columns). The
# ministry republished the file on 17 December 2026 (2026_S2, pre-registration v60): the result stands as published, never re-run
# on the new rows (owner, 2026-12-17: « Oui »; IT8's precedent). Red team DO10.
EMPREINTE_INSERSUP = "caa95691adcf561ddd324043bfa6d29f0a9fa717bce710f9f281f3e8ac3d0003"


def empreinte_insersup(con, rel: str | None = None) -> str | None:
    """SHA-256 of the staged InserSup rows, whatever their order: each row's text (column names included) hashed, the hashes
    sorted. None when the warehouse holds no InserSup table."""
    if rel is None:
        from . import staging
        rel = staging.relation(con, "insersup")
    if rel is None:
        return None
    return con.execute(f"SELECT sha256(string_agg(h, ',' ORDER BY h)) FROM (SELECT md5(CAST(r AS VARCHAR)) h FROM {rel} r)").fetchone()[0]
# v29's run (14 December 2026) added « Les métiers en 2030 »'s entrants in THOUSANDS to the Dares employment in PERSONS in the
# stock criterion: kept apart with its digest (v30), read by nothing but the method page's mention
RESULTAT_FAUTIF = ROOT / "docs" / "robustesse" / "demande-offre-resultat-code-fautif.json"
EMPREINTE_FAUTIF = "7a924ae197dc896524e3d37572138b21954aa412339193ede266984e267a24ee"
# v31: the v30 run (υ residuals at the truncated law's location, π weighted per family) kept apart, never read as the result
RESULTAT_FAUTIF_V30 = ROOT / "docs" / "robustesse" / "demande-offre-resultat-code-fautif-v30.json"
EMPREINTE_FAUTIF_V30 = "bd908acae1b1bc0ad7d99b54f5b7c4d0b84f1b46c3282b90fdfc1052e6cfed54"
# v32: the v31 run (every school read its type's national continuation share: the socle's school cell had no `c`) kept apart
RESULTAT_FAUTIF_V31 = ROOT / "docs" / "robustesse" / "demande-offre-resultat-code-fautif-v31.json"
EMPREINTE_FAUTIF_V31 = "073fa840ac34feaafd61602fc3804fcdadccf090385706b7b2983f9ae32f6458"
# v33: the v32 run stopped by its own rule (a master's title read from the last row, in no fixed order) kept apart
RESULTAT_ARRETE_V32 = ROOT / "docs" / "robustesse" / "demande-offre-resultat-arrete-v32.json"
EMPREINTE_ARRETE_V32 = "45095a837d0e747305381b6a6e12d529a20271c602a3d07e063bcfe0fb700d05"
# v34: the v33 run (a capacity published at ZERO read as absent, i.e. unlimited) kept apart, never read as the result
RESULTAT_FAUTIF_V33 = ROOT / "docs" / "robustesse" / "demande-offre-resultat-code-fautif-v33.json"
EMPREINTE_FAUTIF_V33 = "112e8d17dfb89cae8462d3f39576d0fe57dc06d273f9b0e6b879d4cb5128f51e"
# v35: the v34 run (leavers read the latest campaign WITH candidates, a published zero skipped) kept apart
RESULTAT_FAUTIF_V34 = ROOT / "docs" / "robustesse" / "demande-offre-resultat-code-fautif-v34.json"
EMPREINTE_FAUTIF_V34 = "063518a737275c6b0f9b930957ccd92d24d1044c0d31112dd4b369bed7255c5f"
RESULTAT_FAUTIF_V35 = ROOT / "docs" / "robustesse" / "demande-offre-resultat-code-fautif-v35.json"
EMPREINTE_FAUTIF_V35 = "31ded38b8b147ef236362961db5b7be4ed9b8b2f12bf34060dfe5ecadff5802a"   # v35's run, a masked BTS row skipped (v36)
RESULTAT_ARRETE_V36 = ROOT / "docs" / "robustesse" / "demande-offre-resultat-arrete-v36.json"
EMPREINTE_ARRETE_V36 = "ec901499b5fb06eee422fd06d91838dcba4766adbd8301064e94238299119b9c"   # v36's run, stopped by its own rule (v37)
RESULTAT_V37 = ROOT / "docs" / "robustesse" / "demande-offre-resultat-v37.json"
EMPREINTE_V37 = "a5a8a45238908dc1b5adaf88fe14510e657d64af28a6998eeae1871f03e81261"   # v37's run, v28's stock rule (not faulty; replaced by v39)
MILLIERS = 1000.0                             # v30: « Les métiers en 2030 » publishes thousands, the Dares series persons
TENSIONS = "Dares Résultats_données_Les tensions sur le marché du travail en 2025.xlsx"
FACTEUR = ROOT / "docs" / "robustesse" / "facteur-resultat.json"
# v40: each family's 2025 tension level from the France Travail API « Marché du travail » (indicator stat-perspective-employeur,
# component PERSPECTIVE, national), the file downloaded on 14 December 2026 and frozen by its digest; computed ONCE into NIVEAU
TENSION_API = ROOT / "data" / "francetravail" / "tension_rome.csv"
EMPREINTE_TENSION_API = "17e426029b03cb06b919ff3eb04db88288cbe12cd726a4ba62322796aa80e3e5"
TENSION_ANNEE = 2025
TENSION_COMPOSANTE = "PERSPECTIVE"
TENSION_ACCORD_MIN = 0.5                      # v40 section 3: below this rank correlation (or β <= 0) no level is published
DARES_TABLEAUX = (("Tableau 1", "FAP228", "Tension"), ("Tableau A", "Code FAP", "Tension (valeur)"))
NIVEAU = ROOT / "docs" / "robustesse" / "tension-niveau.json"
EMPREINTE_NIVEAU = "e9cda23deb34ce66d9c9440c62b49c52466d2c39191f37e0a3946c0687759ad4"                       # set in its own commit once the level is computed
STOCK_LISSE = ROOT / "docs" / "robustesse" / "stock-lisse-v43.json"
EMPREINTE_STOCK_LISSE = "92fc42f9990bf84863aa1c12dbd51542346f7b584e19b93c85763e90e2249297"                    # v43 4: set in its own commit once the smoothed reading is computed
STOCK_M2022 = ROOT / "docs" / "robustesse" / "stock-m2022-v44.json"
EMPREINTE_STOCK_M2022 = "dfa41d71bb1515a2d289a2f95afbe5544e751863e8fc657f77a8d6add30dfce6"                    # v44 4: set in its own commit once the reading is computed
EMPREINTE_TABLEAU_B = "35d2b47104e1880121d0105bd9dc52fc51c48c65bf1b1b7a34a0fcb863a28349"   # v5 / v44 1: « Les métiers en 2022 »
LISSAGE = 3                                     # v43 2: the trailing mean over t − 2, t − 1, t
STOCK_CRITERES = ROOT / "docs" / "robustesse" / "stock-criteres-v45.json"
EMPREINTE_STOCK_CRITERES = "76683cbac421bd51921af86811a9f8827ec1dfb39074ad469093523e8098da5d"                # v45 6: set in its own commit once the reading is computed
STOCK_CONFIRMATOIRE = ROOT / "docs" / "robustesse" / "stock-criteres-v45-confirmatoire.json"
V45_TIRAGES = 5000                              # v45 3: draws of professional domains (the family code's letter), with replacement
V45_GRAINE = 2027                               # v45 3 (exploratory); the confirmatory judgement uses 2028 (v45 5)
V45_GRAINE_CONF = 2028
V45_A2_MARGE = 1.15                             # v45 4: non-inferiority margin against the trend
V45_D1 = 0.05                                   # v45 4: |weighted median signed log error| of the last year
V45_D2 = 0.01                                   # v45 4: |slope| of the yearly weighted medians, per year
V45_NIVEAU = (0.05, 0.95)                       # v45 3: a 90 % interval = the 5 % and 95 % quantiles of the draws
STOCK_V46 = ROOT / "docs" / "robustesse" / "stock-v46.json"
EMPREINTE_STOCK_V46 = "a25d65c7d549d1840898ef5bdab5753bf97beee194f5f5936d7e9c8a01f320e7"  # v46 2.7: set in its own commit once the reading is computed
STOCK_V46_CONF = ROOT / "docs" / "robustesse" / "stock-v46-confirmatoire.json"
V46_POIDS = 0.5                                 # v46 2.2: equal weights, in logarithm, of v39's reconstitution and the trend
PONT_V47 = ROOT / "docs" / "robustesse" / "pont-v47.json"     # v47 6: the corrected bridge, its adoption and v46's reading on it
PONT_V47_ERREUR = ROOT / "docs" / "robustesse" / "pont-v47-erreur.json"   # v47 first run, anchored on the 2022 projection by mistake
EMPREINTE_PONT_V47_ERREUR = "30fbabcd426ff28e09833cd2cfc35d663f8c1364f129767a85016bd3cbab0a00"
EMPREINTE_PONT_V47 = "ad394be8a38204da6a11aa2413bc24ddfa929e57070356fb79099228ea153df0"                      # v47 6: set in its own commit once computed
V47_PLANCHER = 0.5                              # v47 3: no family under half of its published 2019 employment
V47_MEDIANE_MAX = 0.135                         # v47 3: median relative gap to the published 2019 employment, v28's value
V47_ANNEE_CONTROLE = 2019                       # v47 3: « Les métiers en 2030 » publishes emploi_2019
POIDS_V47 = ROOT / "docs" / "robustesse" / "pont-v47-poids.json"   # v47 5: the sub-code weights frozen at adoption (Codex)
EMPREINTE_POIDS_V47 = "52057ab67c84f09a623ec1ba7eefbd786934803b7ba43d6b9d0d80846eb8147d"                    # v47 5: set in its own commit once written
Z80 = 1.2815515655446004                      # the normal's 90th centile: an 80 % interval is ± Z80 sd


class DonneeManquante(RuntimeError):
    """A source the pre-registration needs is missing: the module stops and says so (brief section 9)."""


# ------------------------------------------------------------------------------------------------- layer 1: loading

def familles(con) -> list[dict]:
    """v28 section 1: the 81 families of « Les métiers en 2030 » with v27's g, d, β (sections 3-4) and the published entrants."""
    rows = con.execute("""SELECT fap87, libelle, membres, emploi_2019, creations, departs, debutants, deseq_ref,
                                 deseq_bas_carbone, deseq_covid
                          FROM core.m2030_famille ORDER BY fap87""").fetchall()
    if not rows:
        raise DonneeManquante("« Les métiers en 2030 » absent de l'entrepôt")
    out = []
    for code, lib, mem, e19, cr, dep, deb, dref, dbc, dcv in rows:
        if not e19 or e19 <= 0 or None in (cr, dep, deb, dref, dbc, dcv):
            raise DonneeManquante(f"« Les métiers en 2030 » : famille {code} incomplète")
        out.append({"code": code, "libelle": lib, "membres": tuple(m.strip() for m in (mem or code).split(",") if m.strip()),
                    "emploi_2019": e19, "debutants": deb, "departs": dep, "creations": cr,
                    "g": math.log((e19 + cr) / e19) / 11,           # v27 section 4
                    "d": dep / e19 / 11,
                    "beta_bc": (dbc - dref) / e19 / 11,             # v27 section 3
                    "beta_cr": (dcv - dref) / e19 / 11})
    return out


def membre_de(fams: list[dict]) -> dict:
    """{three-character FAP-2009 code: family code} (v28 section 1)."""
    return {m: f["code"] for f in fams for m in f["membres"]}


def famille_de(code: str, membres: dict) -> str | None:
    """v28 section 1: a FAP-2009 code belongs to the family one of whose members is its three-character prefix; else None."""
    return membres.get((code or "")[:3])


def pont_emploi(bascule: list[tuple[str, str, float]], sous_codes: list[str], x: np.ndarray, fam_codes: list[str],
                membres: dict) -> tuple[list[str], np.ndarray, np.ndarray, list[str]]:
    """v28 section 2: share[j, r] of each FAP-2021 family j going to the family r, and share_out[j] going to no family.

    W[j, s] = p(s → j) × x_s; part[j, r] = Σ_{s ∈ r} W[j, s] / Σ_s W[j, s]. Returns (FAP-2021 codes, part, part_hors,
    the sub-codes left out)."""
    si = {s: i for i, s in enumerate(sous_codes)}
    js = sorted({t for _, t, _ in bascule})
    ji = {j: i for i, j in enumerate(js)}
    W = np.zeros((len(js), len(sous_codes)))
    for s, t, p in bascule:
        if s in si:
            W[ji[t], si[s]] += p
    W = W * x
    tot = W.sum(1)
    ri = {c: i for i, c in enumerate(fam_codes)}
    part = np.zeros((len(js), len(fam_codes)))
    hors = np.zeros(len(js))
    ecartes = []
    for s, i in si.items():
        f = famille_de(s, membres)
        col = W[:, i] / np.where(tot > 0, tot, 1.0)
        if f is None:
            hors += col
            ecartes.append(s)
        else:
            part[:, ri[f]] += col
    return js, part, hors, sorted(ecartes)


def derniere_annee_dares(path=None) -> int:
    """The last year the Dares employment file holds (v45 5, v46 2.5: the confirmatory reading takes every year it holds,
    never a year it lacks; Codex P2)."""
    from . import robustesse_t1 as T
    return max(r[0] for r in T.portraits(annee_max=2100, path=path))


def tableau_b_familles(fams: list[dict], tableau_b: list[dict]) -> dict:
    """v47 2: each family's employment in « Les métiers en 2022 » Tableau B at its 2010-2012 base (thousands x 1,000): the sum of
    the rows of its members, a merged row (« D0Z-D3Z ») counted once. Tableau B prints employment IN 2022 (the central projection),
    so the base is `emploi_2022 - creations_central`, as v44 reads it (Codex). A family with a member no row covers raises."""
    rows = [r for r in tableau_b if r.get("niveau") == "famille"]
    out = {}
    for f in fams:
        used = []
        for m in f["membres"]:
            r = next((r for r in rows if r["code"] == m or m in r["code"].split("-")), None)
            if r is None:
                raise DonneeManquante(f"tableau B : aucune ligne pour {m}")
            if r["code"] not in [u["code"] for u in used]:
                used.append(r)
        out[f["code"]] = 1000.0 * sum(float(r["emploi_2022"]) - float(r["creations_central"]) for r in used)
    return out


def poids_souscodes_v47(emp: dict, fams: list[dict], tableau_b: list[dict]) -> tuple[list[str], np.ndarray]:
    """v47 2: x(s) per FAP-2009 sub-code by multiplicative NNLS on two stacked blocks, each row divided by its target: block A
    = v5's rows (FAP-2021 228-post employment, mean of 2014 and 2015); block B = for each family r, the sum of its sub-codes =
    kappa x Tableau B employment, kappa = block A's total / the families' total. Same iterations and uniform start as v5."""
    from . import robustesse_t1 as T
    from . import robustesse_t1p as P
    b = T.bascule(sheet="FAP2009_FAP228")
    src = sorted({a for a, _, _ in b})
    tg = sorted({t for _, t, _ in b})
    si, ti = {s: i for i, s in enumerate(src)}, {t: i for i, t in enumerate(tg)}
    A = np.zeros((len(tg), len(src)))
    for a, t, p in b:
        A[ti[t], si[a]] += p
    y = np.array([(emp[t][2014] + emp[t][2015]) / 2 if 2014 in emp.get(t, {}) and 2015 in emp.get(t, {}) else np.nan
                  for t in tg])
    ok = ~np.isnan(y)
    Ao, yo = A[ok], y[ok]
    m = tableau_b_familles(fams, tableau_b)
    kappa = yo.sum() / sum(m.values())
    membres = membre_de(fams)
    B = np.zeros((len(fams), len(src)))
    for s, i in si.items():
        f = famille_de(s, membres)
        if f is not None:
            B[[g["code"] for g in fams].index(f), i] = 1.0
    yb = np.array([kappa * m[g["code"]] for g in fams])
    return src, nnls_relatif(Ao, yo, B, yb, P.NNLS_ITER)


def nnls_relatif(A: np.ndarray, y: np.ndarray, B: np.ndarray, yb: np.ndarray, iters: int) -> np.ndarray:
    """v47 2: multiplicative NNLS on the stacked rows [A / y ; B / yb] against ones (relative errors), uniform start y.sum() / n."""
    M = np.vstack([A / y[:, None], B / yb[:, None]])
    x = np.full(A.shape[1], y.sum() / A.shape[1])
    aty = M.T @ np.ones(M.shape[0])
    for _ in range(iters):
        x *= aty / np.maximum(M.T @ (M @ x), 1e-12)
    return x


def emploi_familles(fams: list[dict], annee_max: int = ANNEE_BASE, pont: str = "v28") -> dict:
    """v28 section 2: the Dares employment 2004..annee_max on the 81 families. Stops when the bridge loses the total.
    `pont` = « v47 » takes v47's sub-code weights (anchored on Tableau B), « v28 » v5's."""
    from . import robustesse_t1 as T
    from . import robustesse_t1p as P
    rows = T.portraits(annee_max=annee_max)
    emp = collections.defaultdict(dict)
    for y, c, _l, v in rows:
        emp[c][y] = v
    if pont == "v47":
        gel = poids_v47_geles()
        sous, x = gel if gel else poids_souscodes_v47(emp, fams, T.metiers2022())
    elif pont == "v28":
        sous, x = P.poids_souscodes(emp)
    else:
        raise ValueError(f"pont inconnu : {pont!r}")
    codes = [f["code"] for f in fams]
    js, part, hors, ecartes = pont_emploi(T.bascule(), sous, x, codes, membre_de(fams))
    annees = tuple(range(2004, annee_max + 1))
    Y = np.array([[emp.get(j, {}).get(a, np.nan) for a in annees] for j in js])
    if np.isnan(Y).any():
        raise DonneeManquante("série d'emploi de la Dares incomplète pour une famille 2021")
    E = part.T @ Y
    H = hors @ Y
    national = Y.sum(0)
    ecart = np.abs(E.sum(0) + H - national) / national
    if ecart.max() > BRIDGE_TOL:
        raise DonneeManquante(f"passage 2021 → familles : total national perdu ({ecart.max():.4%})")
    return {"annees": annees, "emploi": E, "hors": H, "part_hors": float((H / national).mean()), "ecartes": ecartes,
            "familles_2021": js, "part": part}


def exposition_familles(con, fams: list[dict], facteur: dict | None = None) -> dict:
    """v28 section 4: a[r] and se[r] per family through ROME → ISCO → the common exposure of module 3.1."""
    fac = facteur if facteur is not None else json.loads(FACTEUR.read_text())
    expo = fac.get("exposition") or {}
    if not expo:
        raise DonneeManquante("module 3.1 : exposition absente")
    mem = membre_de(fams)
    rome_fam = collections.defaultdict(set)
    for rome, fap in con.execute("SELECT DISTINCT rome, fap2009 FROM core.nomen_rome_fap2009").fetchall():
        f = famille_de(fap, mem)
        if f:
            rome_fam[f].add(rome)
    rome_isco = collections.defaultdict(set)
    for rome, isco in con.execute("SELECT DISTINCT rome, isco FROM core.nomen_rome_isco WHERE isco IS NOT NULL").fetchall():
        if isco and len(str(isco)) == 4:
            rome_isco[rome].add(str(isco))
    a, se, n_romes, n_groupes = {}, {}, {}, {}
    for f in fams:
        w, e_, s_ = [], [], []
        for rome in sorted(rome_fam.get(f["code"], ())):
            gs = [g for g in sorted(rome_isco.get(rome, ())) if g in expo]
            for g in gs:
                lo, hi = expo[g]["i80"]
                w.append(1.0 / len(gs))
                e_.append(expo[g]["e"])
                s_.append((hi - lo) / (2 * Z80))
        if w:
            w = np.array(w) / sum(w)
            a[f["code"]] = float(w @ np.array(e_))
            se[f["code"]] = float(w @ np.array(s_))
            n_romes[f["code"]] = len(rome_fam.get(f["code"], ()))
            n_groupes[f["code"]] = len({g for rome in rome_fam.get(f["code"], ()) for g in rome_isco.get(rome, ()) if g in expo})
    sans = [f["code"] for f in fams if f["code"] not in a]
    if sans:
        e19 = np.array([f["emploi_2019"] for f in fams if f["code"] in a])
        av = np.array([a[f["code"]] for f in fams if f["code"] in a])
        moy = float(e19 @ av / e19.sum())
        et = float(av.std(ddof=1)) if len(av) > 1 else 1.0
        for c in sans:
            a[c], se[c] = moy, et
    return {"a": a, "se": se, "sans_exposition": sans, "romes": n_romes, "groupes": n_groupes}


def _norm(s: str) -> str:
    """v28 section 3: a label compared to the case, accents and punctuation."""
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(ch for ch in s if not unicodedata.combining(ch)).lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def domaines_tension(path: Path | None = None) -> dict:
    """The Dares tension series per large domain, 2011-2025 (graph 2), the « Industrie » aggregate left out (v28 section 3)."""
    import openpyxl
    p = path or SOURCES / TENSIONS
    if not p.exists():
        raise DonneeManquante("série de tension par domaine de la Dares absente")
    ws = openpyxl.load_workbook(p, read_only=True, data_only=True)["Graphique 2"]
    out, annees = {}, None
    for r in ws.iter_rows(values_only=True):
        if not r or r[0] is None:
            continue
        if str(r[0]).startswith("Grands domaines"):
            annees = [int(v) for v in r[1:] if v is not None and str(v).strip().isdigit()]
            continue
        if annees is None or _norm(str(r[0])) == "industrie":
            continue
        vals = r[1:1 + len(annees)]
        if all(isinstance(v, (int, float)) for v in vals):
            out[str(r[0]).strip()] = dict(zip(annees, (float(v) for v in vals)))
    return out


def tension_api(path: Path | None = None, annee: int = TENSION_ANNEE) -> dict:
    """v40 section 1: {ROME code: the API's tension indicator of `annee`}; a file whose digest is not the frozen one stops."""
    import csv
    p = path or TENSION_API
    if not p.exists():
        raise DonneeManquante("tension de l'API France Travail absente")
    if path is None and hashlib.sha256(p.read_bytes()).hexdigest() != EMPREINTE_TENSION_API:
        raise DonneeManquante("tension de l'API France Travail : fichier différent de celui du pré-enregistrement 40")
    out = {}
    with open(p, newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if (r["type_activite"] == "ROME" and r["composante"] == TENSION_COMPOSANTE and r["annee"] == str(annee)
                    and (r["valeur"] or "").strip() != ""):
                if r["code"] in out:
                    raise DonneeManquante(f"tension de l'API : code {r['code']} en double")
                out[r["code"]] = float(r["valeur"])
    return out


def tension_dares(path: Path | None = None) -> dict:
    """v40 section 3: {FAP-2021 228-level code: tension} of the jobs the Dares publishes for 2025 (tables 1 and A)."""
    import openpyxl
    p = path or SOURCES / TENSIONS
    if not p.exists():
        raise DonneeManquante("publication de la Dares sur les tensions absente")
    wb = openpyxl.load_workbook(p, read_only=True, data_only=True)
    out = {}
    for feuille, col_code, col_val in DARES_TABLEAUX:
        ic = iv = None
        for r in wb[feuille].iter_rows(values_only=True):
            if ic is None:
                cells = [str(v).strip() if v is not None else "" for v in r]
                if col_code in cells and col_val in cells:
                    ic, iv = cells.index(col_code), cells.index(col_val)
                continue
            code, val = r[ic] if ic < len(r) else None, r[iv] if iv < len(r) else None
            if code is None or val is None or str(code).strip() == "":
                continue
            try:
                v = float(val)
            except (TypeError, ValueError):
                continue
            code = str(code).strip()
            if code in out and abs(out[code] - v) > 1e-9:
                raise DonneeManquante(f"publication de la Dares : {code} a deux tensions")
            out[code] = v
        if ic is None:
            raise DonneeManquante(f"publication de la Dares : colonnes de {feuille} introuvables")
    return out


def _rangs_moyens(v: list[float]) -> list[float]:
    o = sorted(range(len(v)), key=lambda i: v[i])
    r = [0.0] * len(v)
    i = 0
    while i < len(o):
        j = i
        while j + 1 < len(o) and v[o[j + 1]] == v[o[i]]:
            j += 1
        for k in o[i:j + 1]:
            r[k] = (i + j) / 2
        i = j + 1
    return r


def _pearson(x: list[float], y: list[float]) -> float:
    mx, my = sum(x) / len(x), sum(y) / len(y)
    sxy = sum((a - mx) * (b - my) for a, b in zip(x, y))
    sx = math.sqrt(sum((a - mx) ** 2 for a in x))
    sy = math.sqrt(sum((b - my) ** 2 for b in y))
    return sxy / (sx * sy)


def droite_dares(api_fap: dict, dares: dict) -> dict:
    """v40 section 3: y = α + β x by ordinary least squares on the published jobs both have; R², rank correlation."""
    codes = sorted(set(api_fap) & set(dares))
    if len(codes) < 3:
        raise DonneeManquante("échelle de la Dares : trop peu de métiers publiés retrouvés")
    x, y = [api_fap[c] for c in codes], [dares[c] for c in codes]
    mx, my = sum(x) / len(x), sum(y) / len(y)
    sxx = sum((a - mx) ** 2 for a in x)
    beta = sum((a - mx) * (b - my) for a, b in zip(x, y)) / sxx
    alpha = my - beta * mx
    res = sum((b - alpha - beta * a) ** 2 for a, b in zip(x, y))
    tot = sum((b - my) ** 2 for b in y)
    rho = _pearson(_rangs_moyens(x), _rangs_moyens(y))
    return {"alpha": alpha, "beta": beta, "r2": 1 - res / tot, "spearman": rho, "n": len(codes),
            "n_publies": len(dares), "absents": sorted(set(dares) - set(api_fap))}


def niveaux_tension(con, fams: list[dict], api: dict | None = None, dares: dict | None = None) -> dict:
    """v40 sections 2-3: each family's raw level = simple mean of its ROME codes' API values (codes of the official Dares
    ROME -> FAP-2009 table only), put on the Dares scale by the line fitted on the Dares' published jobs."""
    api = tension_api() if api is None else api
    dares = tension_dares() if dares is None else dares
    mem = membre_de(fams)
    rome_fam = collections.defaultdict(set)
    for rome, fap in con.execute("SELECT DISTINCT rome, fap2009 FROM core.nomen_rome_fap2009").fetchall():
        f = famille_de(fap, mem)
        if f:
            rome_fam[f].add(rome)
    lus = {r for (r,) in con.execute("SELECT DISTINCT rome FROM core.nomen_rome_fap2009").fetchall()}
    fap_rome = collections.defaultdict(set)
    for rome, fap in con.execute("SELECT DISTINCT rome, fap341 FROM core.nomen_rome_fap2021").fetchall():
        if fap:
            fap_rome[fap[:5]].add(rome)
    api_fap = {}
    for j, romes in fap_rome.items():
        v = [api[r] for r in sorted(romes) if r in api]
        if v:
            api_fap[j] = sum(v) / len(v)
    d = droite_dares(api_fap, dares)
    publie = d["spearman"] >= TENSION_ACCORD_MIN and d["beta"] > 0
    brut, n_codes, sans = {}, {}, []
    for f in fams:
        v = [api[r] for r in sorted(rome_fam.get(f["code"], ())) if r in api]
        if not v:
            sans.append(f["code"])
            continue
        brut[f["code"]] = sum(v) / len(v)
        n_codes[f["code"]] = len(v)
    niveau = {c: d["alpha"] + d["beta"] * b for c, b in brut.items()} if publie else {}
    return {"annee": TENSION_ANNEE, "composante": TENSION_COMPOSANTE, "codes_lus": len(lus & set(api)),
            "codes_api": len(api), "droite": d, "publie": publie, "seuil_accord": TENSION_ACCORD_MIN,
            "brut": brut, "niveau": niveau, "n_codes": n_codes, "sans_code": sans}


def stored_niveau(path: Path | None = None) -> dict | None:
    """v40: the published tension levels; None when absent; a file whose digest is not `EMPREINTE_NIVEAU` raises."""
    p = path or NIVEAU
    if not p.exists():
        return None
    body = p.read_bytes()
    if EMPREINTE_NIVEAU is None or hashlib.sha256(body).hexdigest() != EMPREINTE_NIVEAU:
        raise ValueError("niveau de tension : le fichier publié n'a pas l'empreinte gelée")
    return json.loads(body)


def niveaux_complets(t: dict | None = None) -> dict | None:
    """v41: every family's 2025 tension level. A family v40 left without any code read gets the MEDIAN of the measured levels
    and their standard deviation (n − 1), confidence « faible »; nothing is filled when v40 published no level."""
    t = stored_niveau() if t is None else t
    if not t:
        return None
    mesures = dict(t["niveau"]) if t["publie"] else {}
    vals = sorted(mesures.values())
    if len(vals) < 2:
        return {"niveau": mesures, "imputees": {}, "mediane": None, "ecart_type": None}
    k = len(vals)
    med = vals[k // 2] if k % 2 else (vals[k // 2 - 1] + vals[k // 2]) / 2
    moy = sum(vals) / k
    et = math.sqrt(sum((v - moy) ** 2 for v in vals) / (k - 1))
    imp = {c: {"niveau": med, "ecart_type": et, "confiance": "faible"} for c in t["sans_code"]}
    return {"niveau": mesures | {c: med for c in imp}, "imputees": imp, "mediane": med, "ecart_type": et}


def calibre_h(tension: dict, emploi_dom: dict, annees=tuple(range(2012, 2025))) -> dict:
    """v27 section 1: Δtension on Δln employment by domain, no constant, weighted by employment; laws of h."""
    xs, ys, ws, dom = [], [], [], []
    for lib, ser in sorted(tension.items()):
        e = emploi_dom.get(_norm(lib))
        if e is None:
            continue
        dom.append(lib)
        for a in annees:
            if a in ser and a - 1 in ser and a in e and a - 1 in e:
                xs.append(math.log(e[a]) - math.log(e[a - 1]))
                ys.append(ser[a] - ser[a - 1])
                ws.append(e[a])
    x, y, w = np.array(xs), np.array(ys), np.array(ws)
    if len(x) < 10:
        raise DonneeManquante("calibrage de h : trop peu de domaines rapprochés")
    sxx = float(np.sum(w * x * x))
    h = float(np.sum(w * x * y) / sxx)
    r = y - h * x
    # weighted least squares, no constant: var(ĥ) = Σ w² x² r² / (Σ w x²)²  (heteroskedasticity-robust)
    se = float(math.sqrt(np.sum(w * w * x * x * r * r)) / sxx)
    loi = "normale tronquée" if (h > 0 and h > se) else "demi-normale"
    return {"h": h, "se": se, "loi": loi, "n": int(len(x)), "domaines": dom,
            "ecartes": sorted(set(tension) - set(dom))}


def emploi_domaines(annee_max: int = ANNEE_BASE) -> dict:
    """{normalised domain label: {year: employment}} from the Dares series' one-letter domain codes (v28 section 3)."""
    from . import robustesse_t1 as T
    out: dict = {}
    for y, c, lib, v in T.portraits(annee_max=annee_max):
        if len(c) == 1:
            out.setdefault(_norm(lib), {})[y] = v
    return out


# ------------------------------------------------------------------------------------------- formations (v28 5-6, v29 2-3)

FILI_TAU = {"BTS": 2, "BUT": 3, "Licence": 3, "Licence_Las": None, "PASS": None, "CPGE": None,
            "Ecole d'Ingénieur": 5, "Ecole de Commerce": 5, "IFSI": 3, "EFTS": 3, "master": 2}       # v27 7 / v29 3
Q_DIPL = {"BTS": 0.586, "DTS": 0.586, "master": 0.780, "IFSI": 0.760, "EFTS": 0.89, "DCG": 0.43}     # v28 6 (compilation)
AUTRES = (   # v29 3: the « Autre formation » labels, first rule that applies: (pattern, type, tau)
    (r"ann[ée]e pr[ée]paratoire|classe pr[ée]paratoire|cycle pluridisciplinaire|pr[ée]paration aux concours|mise [àa] niveau",
     "preparatoire", None),
    (r"dipl[ôo]me de comptabilit[ée] et de gestion", "DCG", 3),
    (r"licence professionnelle", "licence professionnelle", 1),
    (r"\bDTS\b", "DTS", 2),
    (r"^sp[ée]cialit[ée]|^animation|bpjeps|certificat de sp[ée]cialisation", "BPJEPS_CS", 1),
    (r"\bFCIL\b", "FCIL", 1),
    (r"sciences po|instituts? d.[ée]tudes politiques|architecture|[ée]coles? sup[ée]rieures? d.art", "ecole", 5),
    (r"^d\.?\s?e\b|certificat de capacit[ée] d.orthoptiste", "DE_paramedical", 3),
    (r"certificat de capacit[ée] d.orthophoniste", "orthophonie", 5),
)
_BACN = re.compile(r"bac\s*\+\s*(\d)", re.I)


def type_autre(libelle: str | None) -> tuple[str, int | None]:
    """v29 3: the type and τ of an « Autre formation » from its label (closed list; a « Bac + N » written; else 3)."""
    lab = (libelle or "").strip()
    for pat, typ, tau in AUTRES:
        if re.search(pat, lab, re.I):
            return typ, tau
    m = _BACN.search(lab)
    if m:
        return "autre", int(m.group(1))
    return "autre_sans_duree", 3


def q_dipl_de(typ: str, licence_rate: float | None = None, but_rate: float | None = None) -> float:
    """v28 6: the share going to the end of the diploma; 1 where no national rate is published."""
    if typ == "Licence":
        return licence_rate
    if typ == "BUT":
        return but_rate
    return Q_DIPL.get(typ, 1.0)


def mention_recente(rows) -> dict:
    """v33: {ifc: the title of its LATEST MonMaster session}, whatever the rows' order (26 masters change title over sessions)."""
    best: dict = {}
    for ifc, s, mention in rows:
        k = int(s)
        if ifc not in best or k > best[ifc][0] or (k == best[ifc][0] and str(mention) > str(best[ifc][1])):
            best[ifc] = (k, mention)
    return {ifc: m for ifc, (_k, m) in best.items()}


def pi_formation(for_ids: list[str], metiers: dict, romes: dict, faps: dict, membres: dict) -> dict:
    """v28 5: {family: share} through the sheet's jobs (equal), their ROME codes (equal), their FAP-2009 codes (equal)."""
    out: dict = collections.defaultdict(float)
    jobs = sorted({m for f in for_ids for m in metiers.get(f, ())})
    for m in jobs:
        rs = sorted(romes.get(m, ()))
        for r in rs:
            fps = sorted(faps.get(r, ()))   # v28 5 / v31: each FAP-2009 code of the ROME code weighs the same, then summed by family
            for fp in fps:
                fam = famille_de(fp, membres)
                if fam is not None:
                    out[fam] += 1.0 / len(jobs) / len(rs) / len(fps)
    tot = sum(out.values())
    return {k: v / tot for k, v in sorted(out.items())} if tot > 0 else {}


def formations(con, fams: list[dict], socle_cells: dict | None = None) -> dict:
    """v28 5-6 / v29 2-3: every Parcoursup formation of the latest campaign and every MonMaster formation, with its panel of
    candidates, K, p, τ, q_dipl, q_pours and π (a list of rows; arrays are built by `tableaux`)."""
    mem = membre_de(fams)
    q = lambda s, a=(): con.execute(s, list(a)).fetchall()   # noqa: E731
    metiers = collections.defaultdict(set)
    for fid, mid in q("SELECT for_id, met_id FROM core.onisep_formation_metier"):
        metiers[fid].add(mid)
    romes = collections.defaultdict(set)
    for mid, rome in q("SELECT met_id, rome FROM core.onisep_metier_rome"):
        romes[mid].add(rome)
    faps = collections.defaultdict(set)
    for rome, fap in q("SELECT DISTINCT rome, fap2009 FROM core.nomen_rome_fap2009"):
        faps[rome].add(fap)
    session = q("SELECT max(session) FROM core.formation_year")[0][0]
    onisep = collections.defaultdict(set)
    for cod, fid in q("SELECT DISTINCT cod_aff_form, for_id FROM core.onisep_link WHERE session = ? AND for_id IS NOT NULL", [session]):
        onisep[cod].add(fid)
    # licence completion (v28 6): reussite in 3 or 4 years, cohort 2020, by establishment and discipline
    lic = {}
    for etab, disc, ins, ok in q("""SELECT etab, discipline, inscrits, n_reussite FROM core.licence_success
                                    WHERE kind = 'reussite34'"""):
        if ins and ok is not None:
            lic[(etab, disc)] = ok / ins
    lic_nat = lic.get((NATIONAL, "toutes"))     # the published national row, never a sum over rows that include it
    lic_link = {c: (e, d) for c, e, d in q("SELECT cod_aff_form, etab, discipline FROM core.licence_success_link WHERE session = ?",
                                            [session])}
    b = q("SELECT n_reussite, inscrits FROM core.but_success WHERE kind = 'reussite3' AND etab = ?", [NATIONAL])
    but_nat = b[0][0] / b[0][1] if b and b[0][1] else None
    but_pours = {e: tp / 100.0 for e, tp in q("""SELECT etab, taux_poursuite FROM core.but_success
                                                 WHERE kind = 'poursuite' AND taux_poursuite IS NOT NULL""")}
    but_link = {c: e for c, e in q("SELECT cod_aff_form, etab FROM core.but_success_link WHERE session = ? AND etab IS NOT NULL",
                                   [session])}
    # continuation shares (v28 6 / v29 3)
    ij_line, ij_voie = lignes_ij(q("SELECT source, uai, libelle_formation, taux_poursuite FROM core.inserjeunes_bts"))
    bts_links = collections.defaultdict(list)
    for c, s, u, lib in q("""SELECT cod_aff_form, ij_source, uai, ij_libelle FROM core.bts_insertion_link
                             WHERE session = ? AND status = 'ok' AND ij_source IS NOT NULL""", [session]):
        bts_links[c].append((s, u, lib))
    nat_pours = _pours_nationale(con)
    cells = socle_cells or {}
    panel = collections.defaultdict(dict)
    meta = {}
    for cod, s, fili, lib, voe, acc, capa in q("""SELECT cod_aff_form, session, any_value(fili), any_value(fil_lib_voe_acc),
                                                       sum(nb_voe_pp), sum(acc_tot), sum(capa_fin)
                                                FROM core.formation_year GROUP BY 1, 2"""):
        panel[cod][int(s)] = (voe, acc, capa)
        if int(s) == session:
            meta[cod] = (fili, lib)
    out = []
    for cod in sorted(meta):
        fili, lib = meta[cod]
        typ, tau = (type_autre(lib) if fili == "Autre formation" else (fili, FILI_TAU.get(fili)))
        ser = panel[cod]
        ps = [ser[s][1] / ser[s][0] for s in sorted(ser) if ser[s][0] and ser[s][1] is not None and ser[s][0] > 0]
        capa = ser.get(session, (None, None, None))[2]
        e_ = lic_link.get(cod)
        qd = q_dipl_de(typ, lic.get(e_, lic_nat) if e_ else lic_nat, but_nat)
        if typ == "BUT":    # v28 6: the BUT's published continuation (its establishment, else the national row)
            e_b = but_link.get(cod)
            qp, qp_src = ((but_pours[e_b], "but_etablissement") if e_b in but_pours else
                          (but_pours[NATIONAL], "but_nationale") if NATIONAL in but_pours else (0.0, "zero"))
        else:
            qp, qp_src = _q_pours(cod, typ, cells.get(cod) or {}, bts_links.get(cod) or [], ij_line, ij_voie, nat_pours)
        out.append({"cle": cod, "source": "parcoursup", "type": typ, "fili": fili, "tau": tau,
                    "C": {s: ser[s][0] for s in sorted(ser) if ser[s][0]}, "p": float(np.mean(ps)) if ps else None,
                    "C_dernier": ser[int(session)][0],   # v35: the latest campaign's count, a published 0 kept
                    "K": capacite(capa), "q_dipl": qd, "q_pours": qp, "q_pours_source": qp_src,
                    "pi": pi_formation(sorted(onisep.get(cod, ())), metiers, romes, faps, mem)})
    # MonMaster (v28 5-6, v29 2): one formation per ifc
    mm_on = collections.defaultdict(set)
    for mention, fid in q("SELECT mention, for_id FROM core.master_onisep WHERE for_id IS NOT NULL"):
        mm_on[mention].add(fid)
    mm = collections.defaultdict(dict)
    rows_mm = [r for r in q("SELECT session, ifc, mention, n_can, n_accept FROM core.monmaster") if r[1] is not None]
    for s, ifc, mention, n_can, n_acc in rows_mm:
        mm[ifc][int(s)] = (n_can, n_acc)
    mm_mention = mention_recente((ifc, s, mention) for s, ifc, mention, _c, _a in rows_mm)
    for ifc in sorted(mm):
        ser = mm[ifc]
        ps = [a / c for c, a in ser.values() if c and a is not None and c > 0]
        out.append({"cle": f"mm:{ifc}", "source": "monmaster", "type": "master", "fili": "master", "tau": 2,
                    "C": {s: ser[s][0] for s in sorted(ser) if ser[s][0]}, "p": float(np.mean(ps)) if ps else None,
                    "C_dernier": ser[max(ser)][0],   # v35: its latest session's count, a published 0 kept
                    "K": None, "q_dipl": Q_DIPL["master"], "q_pours": nat_pours.get("master", 0.0),
                    "q_pours_source": "nationale" if "master" in nat_pours else "zero",
                    "pi": pi_formation(sorted(mm_on.get(mm_mention[ifc], ())), metiers, romes, faps, mem)})
    return {"formations": out, "session": session, "licence_nationale": lic_nat, "but_nationale": but_nat,
            "pours_nationale": nat_pours}


NATIONAL = "__national__"
INSERSUP_TYPE = {"Licence": ("Licence générale",), "Licence_Las": ("Licence générale",),
                 "BUT": ("Bachelor universitaire de technologie",), "licence professionnelle": ("Licence professionnelle",),
                 "master": ("Master LMD", "Master MEEF"), "Ecole d'Ingénieur": ("Diplôme d'ingénieurs",),
                 "Ecole de Commerce": ("Diplôme visé niveau bac + 5 grade master",)}   # the exact InserSup labels (v29 3)


def _pours_nationale(con) -> dict:
    """v29 3: c / (n + c) over every InserSup row of the type, latest class, first horizon published."""
    from . import staging
    rel = staging.relation(con, "insersup")
    if rel is None:
        return {}
    out = {}
    for typ, lib in INSERSUP_TYPE.items():
        rows = con.execute(f"""SELECT promo, sum(TRY_CAST(nb_sortants_6 AS DOUBLE)), sum(TRY_CAST(nb_poursuivants_6 AS DOUBLE))
                               FROM {rel} WHERE list_contains(?, type_diplome_long) AND diplome = 'all' AND genre = 'ensemble'
                               AND nationalite = 'ensemble' AND regime_inscription = 'ensemble' AND obtention_diplome = 'diplômé'
                               GROUP BY 1 HAVING sum(TRY_CAST(nb_sortants_6 AS DOUBLE)) > 0 ORDER BY 1""", [list(lib)]).fetchall()
        rows = [r for r in rows if r[1] and r[2] is not None and len(str(r[0])) == 4]
        if rows:
            _, n, c = rows[-1]
            out[typ] = c / (n + c)
    return out


def lignes_ij(rows) -> tuple[dict, dict]:
    """v36: every InserJeunes row of a (source, UAI, title) link, a masked rate kept as None, so the single-row check is the
    socle's; the voie mean reads the published rates only."""
    ij_line, ij_voie = {}, collections.defaultdict(list)
    for src, uai, libf, tp in rows:
        ij_line.setdefault((src, uai, libf), []).append(None if tp is None else tp / 100.0)
        if tp is not None:
            ij_voie[src].append(tp / 100.0)
    return ij_line, ij_voie


def _q_pours(cod: str, typ: str, cell: dict, links: list, ij_line: dict, ij_voie: dict, nat: dict) -> tuple[float, str]:
    """v28 6 / v29 3: the formation's own continuation share, else its type's national one, else 0 (said)."""
    if typ in ("BTS", "DTS"):
        src = [x for x in links if x[0] == "lycee"] or [x for x in links if x[0] == "apprentissage"]
        rows = ij_line.get(tuple(src[0]), ()) if len(src) == 1 else ()
        if len(rows) == 1 and rows[0] is not None:   # v36: one row in all, masked rows counted, its rate published
            return rows[0], "inserjeunes"
        voie = src[0][0] if src else "lycee"
        if ij_voie.get(voie):
            return float(np.mean(ij_voie[voie])), "inserjeunes_moyenne"
        return 0.0, "zero"
    n, c = cell.get("n"), cell.get("c")
    if n is not None and c is not None and n + c > 0:
        return c / (n + c), "insersup"
    if typ in nat:
        return nat[typ], "nationale"
    return 0.0, "zero"


# ------------------------------------------------------------------------------------------------- estimates (v27 2, v29 2)

def _ah(y: np.ndarray, x: np.ndarray, z: np.ndarray) -> tuple[float, float]:
    """Anderson-Hsiao: y on x instrumented by z, constant in both stages (the inputs are already demeaned by their group).
    Returns (ρ̂, first-stage F = t² of the instrument)."""
    n = len(y)
    szz = float(z @ z)
    if n < 4 or szz <= 0:
        return float("nan"), 0.0
    b = float(z @ x) / szz
    rx = x - b * z
    k = 2   # the constant already removed, plus the slope
    s2 = float(rx @ rx) / max(n - k, 1)
    f = (b * b * szz / s2) if s2 > 0 else float("inf")
    rho = float(z @ y) / float(z @ x) if float(z @ x) != 0 else float("nan")
    return rho, f


def panel_ah(formations: list[dict], annees=(2022, 2023, 2024, 2025)) -> dict:
    """v27 2 / v29 2: per Parcoursup filière, the formations present in the four campaigns with >= 20 vœux each:
    y = Δln C 2024→2025, x = Δln C 2023→2024, z = ln C 2022."""
    out = collections.defaultdict(lambda: {"y": [], "x": [], "z": []})
    for f in formations:
        if f["source"] != "parcoursup":
            continue
        c = {int(s): v for s, v in f["C"].items()}
        if not all(c.get(a) is not None and c[a] >= VOEUX_MIN for a in annees):
            continue
        l = {a: math.log(c[a]) for a in annees}
        d = out[f["fili"]]
        d["y"].append(l[annees[3]] - l[annees[2]])
        d["x"].append(l[annees[2]] - l[annees[1]])
        d["z"].append(l[annees[0]])
    return {k: {kk: np.array(vv) for kk, vv in v.items()} for k, v in sorted(out.items())}


def _dm(v: np.ndarray) -> np.ndarray:
    return v - v.mean()


def estime_rho_c(panel: dict, n_boot: int = N_BOOT, seed: int = SEED) -> dict:
    """v27 2: ρ_C per filière, its bootstrap standard error (by formation, n_boot, seed), the weak-instrument rule, the pooled
    estimate (filière effects in both stages) and every type's law."""
    def boot(y, x, z, rng):
        n = len(y)
        vals = []
        for _ in range(n_boot):
            i = rng.integers(0, n, n)
            r, _f = _ah(_dm(y[i]), _dm(x[i]), _dm(z[i]))
            if math.isfinite(r):
                vals.append(r)
        return float(np.std(vals, ddof=1)) if len(vals) > 1 else float("nan")

    types = sorted(panel)
    par_type = {}
    for i, t in enumerate(types):
        y, x, z = panel[t]["y"], panel[t]["x"], panel[t]["z"]
        rho, f = _ah(_dm(y), _dm(x), _dm(z))
        rng = np.random.Generator(np.random.PCG64(np.random.SeedSequence(seed, spawn_key=(BOOT_CLE, i))))
        se = boot(y, x, z, rng) if len(y) >= 4 else float("nan")
        par_type[t] = {"n": int(len(y)), "rho": rho, "F": f, "se": se}
    # pooled: filière effects in both stages = demean within each filière
    Y = np.concatenate([_dm(panel[t]["y"]) for t in types if len(panel[t]["y"])])
    X = np.concatenate([_dm(panel[t]["x"]) for t in types if len(panel[t]["y"])])
    Z = np.concatenate([_dm(panel[t]["z"]) for t in types if len(panel[t]["y"])])
    rho_c, f_c = _ah(Y, X, Z)
    rng = np.random.Generator(np.random.PCG64(np.random.SeedSequence(seed, spawn_key=(BOOT_CLE, len(types)))))
    raw = [(panel[t]["y"], panel[t]["x"], panel[t]["z"]) for t in types if len(panel[t]["y"])]
    vals = []
    for _ in range(n_boot):   # by formation, inside each filière (the filière effects stay)
        yy, xx, zz = [], [], []
        for y, x, z in raw:
            j = rng.integers(0, len(y), len(y))
            yy.append(_dm(y[j]))
            xx.append(_dm(x[j]))
            zz.append(_dm(z[j]))
        r, _f = _ah(np.concatenate(yy), np.concatenate(xx), np.concatenate(zz))
        if math.isfinite(r):
            vals.append(r)
    se_c = float(np.std(vals, ddof=1)) if len(vals) > 1 else float("nan")
    commune = {"n": int(len(Y)), "rho": rho_c, "F": f_c, "se": se_c}
    lois = {}
    for t, e in par_type.items():
        lois[t] = loi_rho_c(e, commune)
    lois["master"] = loi_rho_c(None, commune)
    lois["_defaut"] = loi_rho_c(None, commune)
    return {"par_type": par_type, "commune": commune, "lois": lois}


def loi_rho_c(e: dict | None, commune: dict) -> dict:
    """v27 2: N(estimate, max(2 se, 0.05)) on [0, 0.99]; weak type → the pooled one, sd doubled; weak pooled → U(0, 0.99)."""
    def normale(rho, se, double=False, source="type"):
        et = max(2 * se, RHO_C_MIN_ET) if math.isfinite(se) else RHO_C_MIN_ET
        return {"loi": "normale tronquée", "moyenne": float(rho), "et": float(2 * et if double else et), "source": source}
    pooled_ok = commune["F"] >= F_FAIBLE and math.isfinite(commune["rho"])
    if e is not None and e["F"] >= F_FAIBLE and math.isfinite(e["rho"]) and math.isfinite(e.get("se", float("nan"))):
        return normale(e["rho"], e["se"])
    if pooled_ok:
        return normale(commune["rho"], commune["se"], double=True, source="commune")
    return {"loi": "uniforme", "bornes": list(RHO_C_BORNES), "source": "instrument faible"}


def esperance_loi(loi: dict) -> float:
    """v29 2 / v31: the mean of a ρ_C law: the uniform's middle, else the expectation of the normal truncated to RHO_C_BORNES."""
    a, b = RHO_C_BORNES
    if loi["loi"] == "uniforme":
        return (a + b) / 2.0
    m, s = float(loi["moyenne"]), float(loi["et"])
    al, be = (a - m) / s, (b - m) / s
    phi = lambda x: math.exp(-x * x / 2.0) / math.sqrt(2.0 * math.pi)   # noqa: E731
    Phi = lambda x: 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))         # noqa: E731
    z = Phi(be) - Phi(al)
    if not z > 0:
        raise ValueError("loi de ρ_C vide sur [0 ; 0,99]")
    return m + s * (phi(al) - phi(be)) / z


def rho_moyens(lois: dict) -> dict:
    """v29 2 / v31: the ρ_C the υ residuals read, per type = its law's mean (`esperance_loi`), also stored beside the law."""
    for loi in lois.values():
        loi["esperance"] = esperance_loi(loi)
    return {t: loi["esperance"] for t, loi in lois.items()}


def m_k(c: dict) -> tuple[float | None, float]:
    """v29 2: the mean of ln C over the formation's published campaigns, its standard error (within sd / √n; 0 with one)."""
    v = [math.log(x) for x in c.values() if x and x > 0]
    if not v:
        return None, 0.0
    if len(v) == 1:
        return v[0], 0.0
    return float(np.mean(v)), float(np.std(v, ddof=1) / math.sqrt(len(v)))


def residus_upsilon(formations: list[dict], rho_moyen: dict) -> dict:
    """v27 2: per type, the sd of ln C[k,t] − ρ ln C[k,t−1] − (1 − ρ) m_k over the years having a previous one."""
    res = collections.defaultdict(list)
    for f in formations:
        typ = "master" if f["source"] == "monmaster" else f["fili"]
        rho = rho_moyen.get(typ, rho_moyen.get("_defaut"))
        c = {int(s): v for s, v in f["C"].items() if v and v > 0}
        m, _ = m_k(c)
        if m is None:
            continue
        for a in sorted(c):
            if a - 1 in c:
                res[typ].append(math.log(c[a]) - rho * math.log(c[a - 1]) - (1 - rho) * m)
    return {t: {"n": len(v), "et": float(np.std(v, ddof=1)) if len(v) > 1 else 0.0} for t, v in sorted(res.items())}


def et_eta(emp: dict, annees=STOCK_ANNEES) -> dict:
    """v27 2 / v29: sd of the annual Δln employment 2016..2024 (within 2015-2024), each minus its family's mean."""
    ys = list(emp["annees"])
    i0, i1 = ys.index(annees[0]), ys.index(annees[1])
    L = np.log(emp["emploi"][:, i0:i1 + 1])
    d = np.diff(L, axis=1)
    d = d - d.mean(axis=1, keepdims=True)
    return {"et": float(np.std(d.ravel(), ddof=1)), "n": int(d.size)}


def sigma_g(fams: list[dict], emp: dict, m2020: list[dict], debut: int = 2012, fin: int = 2020) -> dict:
    """v27 4 / v29: sd over families of (Métiers 2020's annual growth − the Dares observed annual growth 2012-2020)."""
    mem = membre_de(fams)
    pred_e, pred_b = collections.defaultdict(float), collections.defaultdict(float)
    for r in m2020:
        if r.get("niveau") != "famille" or r.get("emploi_2020") is None or r.get("creations_2010_2020") is None:
            continue
        fam = famille_de(r["code"], mem)
        if fam:
            pred_e[fam] += r["emploi_2020"]
            pred_b[fam] += r["emploi_2020"] - r["creations_2010_2020"]
    ys = list(emp["annees"])
    i0, i1 = ys.index(debut), ys.index(fin)
    ecarts, codes = [], []
    for j, f in enumerate(fams):
        c = f["code"]
        if c in pred_e and pred_b[c] > 0:
            g_pred = math.log(pred_e[c] / pred_b[c]) / 10
            g_obs = math.log(emp["emploi"][j, i1] / emp["emploi"][j, i0]) / (fin - debut)
            ecarts.append(g_pred - g_obs)
            codes.append(c)
    return {"sigma_g": float(np.std(ecarts, ddof=1)), "n": len(ecarts),
            "sans_prevision": sorted({f["code"] for f in fams} - set(codes))}


# ------------------------------------------------------------------------------------------------- layer 2: drawing (v29 4)

def _gen(groupe: str, *cle: int) -> np.random.Generator:
    """v29 4: SeedSequence(2027).spawn(6)[groupe], or a key under it (block of 500 formations, chunk of 500 draws)."""
    return np.random.Generator(np.random.PCG64(np.random.SeedSequence(SEED, spawn_key=(GROUPES.index(groupe),) + tuple(cle))))


def _tronquee(rng: np.random.Generator, moyenne, et, bas: float, haut: float, size) -> np.ndarray:
    """A normal truncated to [bas, haut], drawn by rejection (v29 4)."""
    m = np.broadcast_to(np.asarray(moyenne, dtype=float), size).copy()
    e = np.broadcast_to(np.asarray(et, dtype=float), size).copy()
    out = rng.normal(m, e)
    bad = (out < bas) | (out > haut)
    for _ in range(10_000):
        if not bad.any():
            return out
        out[bad] = rng.normal(m[bad], e[bad])
        bad = (out < bas) | (out > haut)
    raise RuntimeError("tirage par rejet : loi presque vide")


RHO_C_INVERSION = 1e-3      # v51 precision: below this acceptance a ρ_C law is drawn by inversion (same law, rejection never ends)


def _acceptation(m: float, s: float, bas: float, haut: float) -> float:
    Q = lambda x: 0.5 * math.erfc(x / math.sqrt(2.0))                     # noqa: E731
    return Q((bas - m) / s) - Q((haut - m) / s)


def _tronquee_inverse(rng: np.random.Generator, m: float, s: float, bas: float, haut: float, n: int) -> np.ndarray:
    """The SAME truncated normal drawn by inverting its distribution function, on the far tail's side (survival function
    when the interval lies above the mean), so a law with almost no mass on [bas, haut] is drawn exactly."""
    from statistics import NormalDist
    nd = NormalDist()
    a, b = (bas - m) / s, (haut - m) / s
    Q = lambda x: 0.5 * math.erfc(x / math.sqrt(2.0))                     # noqa: E731
    if a > 0:
        u = rng.uniform(Q(b), Q(a), n)
        z = np.array([-nd.inv_cdf(x) for x in u])
    else:
        P = lambda x: 0.5 * math.erfc(-x / math.sqrt(2.0))                # noqa: E731
        u = rng.uniform(P(a), P(b), n)
        z = np.array([nd.inv_cdf(x) for x in u])
    return np.clip(m + s * z, bas, haut)


def tire_rho_c(rng: np.random.Generator, loi: dict, n: int) -> np.ndarray:
    if loi["loi"] == "uniforme":
        return rng.uniform(*loi["bornes"], n)
    m, s = float(loi["moyenne"]), float(loi["et"])
    if _acceptation(m, s, *RHO_C_BORNES) < RHO_C_INVERSION:
        return _tronquee_inverse(rng, m, s, *RHO_C_BORNES, n)
    return _tronquee(rng, loi["moyenne"], loi["et"], *RHO_C_BORNES, n)


def tire_h(rng: np.random.Generator, loi: dict, n: int) -> np.ndarray:
    """v27 1: N(ĥ, 2 se) truncated at zero when ĥ > se > 0, else a half-normal of scale 1."""
    if loi.get("loi") == "normale tronquée":
        return _tronquee(rng, loi["h"], 2 * loi["se"], 0.0, np.inf, n)
    return np.abs(rng.normal(0.0, 1.0, n))


def tire_familles(fams: list[dict], expo: dict, n: int, sigma_g_: float, et_eta_: float, lois_rho_c: dict,
                  loi_h: dict, annees=ANNEES, gen=None, extra: dict | None = None) -> dict:
    """The family-level parameters of n draws, each group from its own generator, in a FIXED order (v29 4).

    technologie: λ_IA, ρ, D, t_m; macro: s_bc, s_cr, g's error, n, η; comportement: ρ_C per type (sorted types), h;
    mesure: u. Démographie is empty (d as published).
    v51 4: `gen` replaces the generator of a group (Sobol's matrices A and B); `extra` = {"ten_P": (means, sds)} appends,
    AFTER every existing draw of its group, ψ3 (comportement) and the four drawn 2025 tension levels (mesure): nothing drawn
    before them changes, so the published prior checks stay as they are."""
    F, T = len(fams), len(annees)
    g_ = gen or _gen
    tech, mac, comp, mes = g_("technologie"), g_("macro"), g_("comportement"), g_("mesure")
    out = {"lambda_ia": tech.normal(0.0, LAMBDA_ET, n), "rho": tech.uniform(0.0, 1.0, n),
           "D": tech.uniform(*ADOPTION_D, n), "t_m": tech.uniform(*ADOPTION_TM, n)}
    out["s_bc"] = mac.uniform(0.0, 1.0, n)
    out["s_cr"] = mac.uniform(0.0, 1.0, n)
    mult = np.array([1 + G_CROISSANCE * max(0, a - G_ANNEE) for a in annees])
    out["erreur_g"] = mac.normal(0.0, 1.0, (n, F, T)) * (sigma_g_ * mult)[None, None, :]
    out["n"] = mac.normal(0.0, N_ET, (n, F, T))
    out["eta"] = mac.normal(0.0, et_eta_, (n, F, T))
    types = sorted(lois_rho_c)
    out["rho_c"] = {t: tire_rho_c(comp, lois_rho_c[t], n) for t in types}
    out["h"] = tire_h(comp, loi_h, n)
    if extra is not None:
        out["psi3"] = _tronquee(comp, PSI["psi3"][0], PSI["psi3"][1], 0.0, np.inf, n)
    se = np.array([expo["se"][f["code"]] for f in fams])
    out["u"] = mes.normal(0.0, 1.0, (n, F)) * se[None, :]
    if extra is not None:
        mu, et = (np.asarray(x, dtype=float) for x in extra["ten_P"])
        out["ten_P"] = mu[None, :] + mes.normal(0.0, 1.0, (n, len(mu))) * et[None, :]
    return out


def lois_a_priori(types: list[str]) -> tuple[dict, dict]:
    """v29 5: the laws « before any estimate »: ρ_C ~ U(0, 0.99) for every type, h a half-normal of scale 1."""
    return ({t: {"loi": "uniforme", "bornes": list(RHO_C_BORNES), "source": "a priori"} for t in types},
            {"loi": "demi-normale"})


# ------------------------------------------------------------------------------------------------- layer 3: equations

def delta_A(D: np.ndarray, t_m: np.ndarray, annees=ANNEES) -> np.ndarray:
    """v27 5: ΔA[t] = D (F(t) − F(t − 1)) / (F(2035) − F(2025)) from 2026, 0 before; F a logistic of slope 0.8 centred on t_m."""
    D, t_m = np.atleast_1d(D).astype(float), np.atleast_1d(t_m).astype(float)
    F = lambda t: 1.0 / (1.0 + np.exp(-ADOPTION_PENTE * (t - t_m)))   # noqa: E731
    den = F(annees[-1]) - F(2025)
    return np.stack([np.zeros_like(D) if a < ADOPTION_DEBUT else D * (F(a) - F(a - 1)) / den for a in annees], axis=1)


def lambda_familles(lambda_ia: np.ndarray, R: np.ndarray, a: np.ndarray, u: np.ndarray) -> np.ndarray:
    """Brief 3.1: Λ[r] = λ_IA (1 − R[r]) (a[r] + u[r]); shape (draw, family)."""
    return np.asarray(lambda_ia)[:, None] * (1.0 - np.asarray(R))[None, :] * (np.asarray(a)[None, :] + u)


def lambda_moyen(L: np.ndarray, poids: np.ndarray) -> np.ndarray:
    """Λ̄ weighted by the base-year employment (v29 1); shape (draw,)."""
    w = np.asarray(poids, dtype=float)
    return L @ w / w.sum()


def choc_ia(L: np.ndarray, Lbar: np.ndarray, rho: np.ndarray, dA: np.ndarray) -> np.ndarray:
    """[(Λ − Λ̄) + (1 − ρ) Λ̄] ΔA[t]; shape (draw, family, year)."""
    coef = (L - Lbar[:, None]) + (1.0 - np.asarray(rho))[:, None] * Lbar[:, None]
    return coef[:, :, None] * dA[:, None, :]


def z_familles(s_bc: np.ndarray, s_cr: np.ndarray, beta_bc: np.ndarray, beta_cr: np.ndarray) -> np.ndarray:
    """v27 3: z[r] = s_bc β_bc[r] + s_cr β_cr[r], the same each year; shape (draw, family)."""
    return np.asarray(s_bc)[:, None] * np.asarray(beta_bc)[None, :] + np.asarray(s_cr)[:, None] * np.asarray(beta_cr)[None, :]


def delta_ln_emploi(g: np.ndarray, erreur_g: np.ndarray, z: np.ndarray, choc: np.ndarray, n: np.ndarray) -> np.ndarray:
    """Brief 3.1: Δln L = g + z + choc + n, g with its error (v27 4); shape (draw, family, year)."""
    return np.asarray(g)[None, :, None] + erreur_g + z[:, :, None] + choc + n


def capacite(capa) -> float | None:
    """v34: the latest campaign's published capacity; only an UNPUBLISHED one (None) is absent, a published 0 limits to 0."""
    return None if capa is None else float(capa)


def sortants(K, p, C, q_dipl, q_pours, tau=1) -> np.ndarray:
    """v28 6: G_sort = min(K, p C) q_dipl (1 − q_pours); a formation « sans sortie » (τ None) has none."""
    if tau is None:
        return np.zeros_like(np.asarray(C, dtype=float))
    K = np.inf if K is None else K
    return np.minimum(K, np.asarray(p) * np.asarray(C)) * q_dipl * (1.0 - q_pours)


def stock(N0: np.ndarray, d: np.ndarray, flux: np.ndarray, eta: np.ndarray) -> np.ndarray:
    """v29 1: N[t + 1] = N[t] (1 − d) + flux[t] + η[t] N[t]; flux and η (draw, family, step); returns (draw, family, step + 1)."""
    steps = flux.shape[-1]
    N = np.empty(flux.shape[:-1] + (steps + 1,))
    N[..., 0] = N0
    for t in range(steps):
        N[..., t + 1] = N[..., t] * (1.0 - d) + flux[..., t] + eta[..., t] * N[..., t]
    return N


def variation_tension(h: np.ndarray, dln_L: np.ndarray, dln_N: np.ndarray, annees=ANNEES) -> np.ndarray:
    """v28 3 / v29 1: ten[t] − ten[2025] = h Σ(τ = 2026..t) (Δln L − Δln N); shape (draw, family, year)."""
    m = np.array([a >= ADOPTION_DEBUT for a in annees], dtype=float)
    return np.asarray(h)[:, None, None] * np.cumsum((dln_L - dln_N) * m[None, None, :], axis=-1)


def e2(dln_L: np.ndarray, annees=ANNEES) -> np.ndarray:
    """Brief 3.1: E2[r] = P(Σ(t = 2031..2035) Δln L < ln 0.9) over the draws; shape (family,)."""
    m = np.array([E2_FENETRE[0] <= a <= E2_FENETRE[1] for a in annees])
    return (dln_L[:, :, m].sum(-1) < E2_SEUIL).mean(0)


def rayon_spectral(rho_c: np.ndarray, d: np.ndarray) -> np.ndarray:
    """v28 9: max(max ρ_C, max_r(1 − d[r])) per draw; rho_c (draw, type)."""
    return np.maximum(np.asarray(rho_c).max(axis=1), float(np.max(1.0 - np.asarray(d))))


# ------------------------------------------------------------------------------------------------- checks (v27 10, v29 5-6)

def _fenetre(x: np.ndarray, debut: int, fin: int, annees=ANNEES) -> np.ndarray:
    m = np.array([debut <= a <= fin for a in annees])
    return np.expm1(x[:, :, m].sum(-1))


def controles_prealables(fams: list[dict], expo: dict, R: dict, poids: np.ndarray, sigma_g_: float, et_eta_: float,
                         types: list[str], n: int = N_TIRAGES) -> dict:
    """v29 5: 10,000 draws of the prior laws only; the three blocking checks."""
    lois_rc, loi_h = lois_a_priori(types)
    tp = tire_familles(fams, expo, n, sigma_g_, et_eta_, lois_rc, loi_h)
    a = np.array([expo["a"][f["code"]] for f in fams])
    Rv = np.array([R[f["code"]] for f in fams])
    L = lambda_familles(tp["lambda_ia"], Rv, a, tp["u"])
    Lb = lambda_moyen(L, poids)
    dA = delta_A(tp["D"], tp["t_m"])
    ch = choc_ia(L, Lb, tp["rho"], dA)
    z = z_familles(tp["s_bc"], tp["s_cr"], np.array([f["beta_bc"] for f in fams]), np.array([f["beta_cr"] for f in fams]))
    dl = delta_ln_emploi(np.array([f["g"] for f in fams]), tp["erreur_g"], z, ch, tp["n"])
    lo, hi, part = CTRL_EMPLOI
    fen = {}
    for deb, fin in ((2026, 2030), (2031, 2035)):
        v = _fenetre(dl, deb, fin)
        fen[f"{deb}-{fin}"] = float(((v >= lo) & (v <= hi)).mean())
    ia = _fenetre(ch, ADOPTION_DEBUT, ANNEES[-1])
    ia_part = float(((ia >= CTRL_IA[0]) & (ia <= CTRL_IA[1])).mean())
    rc = np.stack([tp["rho_c"][t] for t in sorted(tp["rho_c"])], axis=1)
    ray = rayon_spectral(rc, np.array([f["d"] for f in fams]))
    ray_part = float((ray < 1).mean())
    ok_e = all(v >= part for v in fen.values())
    ok_i = ia_part >= CTRL_IA[2]
    ok_r = ray_part >= CTRL_RAYON
    dev = L - Lb[:, None]
    moy, se_mc = dev.mean(0), dev.std(0, ddof=1) / math.sqrt(n)
    return {"tirages": n, "emploi": {"parts": fen, "seuil": part, "bornes": [lo, hi], "reussi": ok_e},
            "ia": {"part": ia_part, "seuil": CTRL_IA[2], "bornes": [CTRL_IA[0], CTRL_IA[1]], "reussi": ok_i},
            "rayon": {"part": ray_part, "seuil": CTRL_RAYON, "reussi": ok_r},
            "reussis": bool(ok_e and ok_i and ok_r),
            "esperance_lambda": {"max_abs_moyenne": float(np.abs(moy).max()), "max_z": float(np.max(np.divide(np.abs(moy), se_mc, out=np.zeros_like(moy), where=se_mc > 0))),
                                  "reussi": bool(np.all(np.abs(moy) < 3 * se_mc))}}


def postes_a_pourvoir(fams: list[dict]) -> np.ndarray:
    """v39 1: the yearly inflow of each family's stock = (departures + net creations) of « Les métiers en 2030 » / 11, in persons
    (published in thousands, v30): the posts are filled by the entrants AND by other entrants."""
    return np.array([(f["departs"] + f["creations"]) for f in fams]) * MILLIERS / 11


def autres_entrants(fams: list[dict]) -> np.ndarray:
    """v39 1: what the projection adds to the formations' leavers each year: (departures + creations − entrants) / 11, persons."""
    return np.array([(f["departs"] + f["creations"] - f["debutants"]) for f in fams]) * MILLIERS / 11


def _parts(M: np.ndarray, obs: np.ndarray, annees) -> dict:
    e = np.abs(M - obs) / obs
    return {str(annees[0] + t): float((e[:, t] <= CRIT_STOCK[0]).mean()) for t in range(obs.shape[1])}


def reconstitue_stock(fams: list[dict], emp: dict, annees=STOCK_ANNEES) -> dict:
    """v28 8 / v30 / v39: N[t + 1] = N[t] (1 − d) + (départs + créations) / 11 from the Dares 2015 employment, η = 0; within 10 %
    for >= 80 % each year (the criterion unchanged). Published in thousands, the employment in persons (v30). Two references,
    published for information and in no verdict (v39 3): the 2015 employment held, and the 2015 employment carried by each
    family's 2005-2015 trend."""
    ys = list(emp["annees"])
    i0 = ys.index(annees[0])
    steps = annees[1] - annees[0]
    obs = emp["emploi"][:, i0:i0 + steps + 1]
    d = np.array([f["d"] for f in fams])
    flux = np.repeat(postes_a_pourvoir(fams)[None, :, None], steps, axis=2)   # v39
    N = stock(obs[:, 0][None, :], d, flux, np.zeros_like(flux))[0]
    ecart = np.abs(N - obs) / obs
    parts = _parts(N, obs, annees)
    E = emp["emploi"]
    j0 = ys.index(annees[0] - 10)
    pente = np.log(E[:, i0] / E[:, j0]) / 10
    t = np.arange(steps + 1)[None, :]
    return {"parts": parts, "seuil": CRIT_STOCK[1], "tolerance": CRIT_STOCK[0],
            "reussi": all(v >= CRIT_STOCK[1] for v in parts.values()),
            "ecart_median_2024": float(np.median(ecart[:, -1])),
            "reperes": {"emploi_initial": _parts(np.repeat(obs[:, [0]], steps + 1, axis=1), obs, annees),
                        "tendance_passee": _parts(obs[:, [0]] * np.exp(pente[:, None] * t), obs, annees),
                        "tendance_annees": [annees[0] - 10, annees[0]]}}


def lisse(E: np.ndarray, fenetre: int = LISSAGE) -> np.ndarray:
    """v43 2: the trailing mean over `fenetre` consecutive years (columns), NaN where the window is not complete."""
    E = np.asarray(E, dtype=float)
    out = np.full(E.shape, np.nan)
    for j in range(fenetre - 1, E.shape[1]):
        out[:, j] = E[:, j - fenetre + 1:j + 1].mean(axis=1)
    return out


def stock_lisse(fams: list[dict], emp: dict, annees=STOCK_ANNEES) -> dict:
    """v43 2-3: v39's equation started from the smoothed 2015 employment and compared, year by year, with the smoothed employment
    (three-year trailing mean); the criterion unchanged (10 %, 80 %, every year 2015-2024). References for information: the
    smoothed 2015 held, and carried by each family's trend from the smoothed 2006 to the smoothed 2015 (nine years)."""
    ys = list(emp["annees"])
    S = lisse(emp["emploi"])
    i0 = ys.index(annees[0])
    steps = annees[1] - annees[0]
    obs = S[:, i0:i0 + steps + 1]
    if np.isnan(obs).any():
        raise DonneeManquante("emploi lissé incomplet sur 2015-2024")
    d = np.array([f["d"] for f in fams])
    flux = np.repeat(postes_a_pourvoir(fams)[None, :, None], steps, axis=2)
    N = stock(obs[:, 0][None, :], d, flux, np.zeros_like(flux))[0]
    parts = _parts(N, obs, annees)
    a_tend = annees[0] - 9
    j0 = ys.index(a_tend)
    if np.isnan(S[:, j0]).any():
        raise DonneeManquante(f"emploi lissé de {a_tend} absent")
    pente = np.log(S[:, i0] / S[:, j0]) / 9
    t = np.arange(steps + 1)[None, :]
    return {"parts": parts, "seuil": CRIT_STOCK[1], "tolerance": CRIT_STOCK[0], "fenetre": LISSAGE,
            "reussi": all(v >= CRIT_STOCK[1] for v in parts.values()),
            "ecart_median_2024": float(np.median(np.abs(N[:, -1] - obs[:, -1]) / obs[:, -1])),
            "reperes": {"emploi_initial": _parts(np.repeat(obs[:, [0]], steps + 1, axis=1), obs, annees),
                        "tendance_passee": _parts(obs[:, [0]] * np.exp(pente[:, None] * t), obs, annees),
                        "tendance_annees": [a_tend, annees[0]]}}


def flux_m2022(fams: list[dict], tableau_b: list[dict]) -> dict:
    """v44 2: per family of the 81, the central scenario of « Les métiers en 2022 » (2012-2022, thousands) summed over its Tableau B
    rows (a pair « X-Y » is X and Y; every code must be a member); departures = posts − creations, employment 2012 = employment
    2022 − creations, d = departures / employment 2012 / 10. A family with no row, or a row read twice, stops."""
    lignes = [r for r in tableau_b if r["niveau"] == "famille" and r["code"] != "AUTRES"]
    mem = membre_de(fams)
    par = collections.defaultdict(list)
    for r in lignes:
        codes = r["code"].split("-")
        fs = {mem.get(c) for c in codes}
        if len(fs) != 1 or None in fs:
            raise DonneeManquante(f"« Les métiers en 2022 » : {r['code']} ne tombe pas dans une seule famille")
        par[fs.pop()].append(r)
    out = {}
    for f in fams:
        rs = par.get(f["code"])
        if not rs:
            raise DonneeManquante(f"« Les métiers en 2022 » : aucune ligne pour {f['code']}")
        lus = [c for r in rs for c in r["code"].split("-")]
        if len(lus) != len(set(lus)) or set(lus) != set(f["membres"]):
            raise DonneeManquante(f"« Les métiers en 2022 » : {f['code']} lu {lus}, membres {f['membres']}")
        postes = sum(r["postes_central"] for r in rs)
        creations = sum(r["creations_central"] for r in rs)
        emploi_2012 = sum(r["emploi_2022"] for r in rs) - creations
        if emploi_2012 <= 0:
            raise DonneeManquante(f"« Les métiers en 2022 » : emploi 2012 non positif pour {f['code']}")
        out[f["code"]] = {"postes": postes, "creations": creations, "departs": postes - creations, "emploi_2012": emploi_2012,
                          "d": (postes - creations) / emploi_2012 / 10, "lignes": sorted(r["code"] for r in rs)}
    return out


def stock_m2022(fams: list[dict], emp: dict, tableau_b: list[dict], annees=STOCK_ANNEES) -> dict:
    """v44 2: N[t + 1] = N[t] (1 − d) + posts / 10 (persons) with « Les métiers en 2022 »'s central flows, from the Dares 2015
    employment, compared with the observed employment (the verdict) and, for information, the same from and to the smoothed one."""
    fx = flux_m2022(fams, tableau_b)
    ys = list(emp["annees"])
    i0 = ys.index(annees[0])
    steps = annees[1] - annees[0]
    d = np.array([fx[f["code"]]["d"] for f in fams])
    flux = np.repeat((np.array([fx[f["code"]]["postes"] for f in fams]) * MILLIERS / 10)[:, None], steps, axis=1)[None]
    lectures = {}
    for nom, E in (("observe", emp["emploi"]), ("lisse", lisse(emp["emploi"]))):
        obs = E[:, i0:i0 + steps + 1]
        if np.isnan(obs).any():
            raise DonneeManquante(f"emploi {nom} incomplet sur 2015-2024")
        N = stock(obs[:, 0][None, :], d, flux, np.zeros_like(flux))[0]
        parts = _parts(N, obs, annees)
        lectures[nom] = {"parts": parts, "reussi": all(v >= CRIT_STOCK[1] for v in parts.values()),
                         "ecart_median_2024": float(np.median(np.abs(N[:, -1] - obs[:, -1]) / obs[:, -1]))}
    return {"seuil": CRIT_STOCK[1], "tolerance": CRIT_STOCK[0], "scenario": "central", "reussi": lectures["observe"]["reussi"],
            "lectures": lectures,
            "flux": {k: {"postes": v["postes"], "departs": v["departs"], "d": v["d"], "lignes": v["lignes"]} for k, v in fx.items()}}


def mediane_ponderee(x, w) -> float:
    """v45 3: the weighted median = the smallest value whose cumulative weight reaches half the total (lower median)."""
    x = np.asarray(x, dtype=float)
    w = np.asarray(w, dtype=float)
    o = np.argsort(x, kind="stable")
    c = np.cumsum(w[o])
    return float(x[o][np.searchsorted(c, 0.5 * c[-1])])


def pente_ols(y) -> float:
    """v45 4: the least-squares slope of y on the horizon h = 1 … len(y)."""
    y = np.asarray(y, dtype=float)
    h = np.arange(1, len(y) + 1, dtype=float)
    hc = h - h.mean()
    return float((hc * (y - y.mean())).sum() / (hc * hc).sum())


def _juge(traj: dict, obs, poids, domaines, graine: int, tirages: int = V45_TIRAGES, colonnes=None) -> dict:
    """v45 3-4 on one reading: `traj` = {"module", "P", "T"} -> families x years (from the origin), `obs` the same shape, `poids`
    the origin weights, `domaines` the family's domain letter; `colonnes` the years scored (default every year after the origin).
    Point figures on all families, intervals over domain draws with weights renormalised in each draw."""
    obs = np.asarray(obs, dtype=float)
    cols = list(range(1, obs.shape[1])) if colonnes is None else list(colonnes)
    E = {k: np.log(np.asarray(v, dtype=float) / obs)[:, cols] for k, v in traj.items()}
    w = np.asarray(poids, dtype=float)
    noms = sorted(set(domaines))
    idx = {n: np.array([i for i, d in enumerate(domaines) if d == n]) for n in noms}

    def mesure(sel):
        ws = w[sel] / w[sel].sum()
        S = {k: float((ws[:, None] * np.abs(e[sel])).sum(0).mean()) for k, e in E.items()}
        m = [mediane_ponderee(E["module"][sel, j], ws) for j in range(len(cols))]
        return {"S": S, "R_P": S["module"] / S["P"], "R_T": S["module"] / S["T"], "m": m, "m_fin": m[-1],
                "pente": pente_ols(m) if len(m) > 1 else 0.0}

    tout = mesure(np.arange(len(w)))
    rng = np.random.default_rng(graine)
    R_P, R_T, m_fin, pentes = [], [], [], []
    for _ in range(tirages):
        sel = np.concatenate([idx[noms[k]] for k in rng.integers(0, len(noms), len(noms))])
        r = mesure(sel)
        R_P.append(r["R_P"]); R_T.append(r["R_T"]); m_fin.append(r["m_fin"]); pentes.append(r["pente"])
    q = lambda v: [float(np.quantile(v, V45_NIVEAU[0])), float(np.quantile(v, V45_NIVEAU[1]))]
    iv = {"R_P": q(R_P), "R_T": q(R_T), "m_fin": q(m_fin), "pente": q(pentes)}
    regles = {"A1": iv["R_P"][1] < 1.0,
              "A2": iv["R_T"][1] <= V45_A2_MARGE,
              "D1": abs(tout["m_fin"]) <= V45_D1,
              "D2": abs(tout["pente"]) <= V45_D2 and iv["pente"][0] <= 0.0 <= iv["pente"][1]}
    return {"scores": tout["S"], "R_P": tout["R_P"], "R_T": tout["R_T"], "medianes": tout["m"], "m_fin": tout["m_fin"],
            "pente": tout["pente"], "intervalles": iv, "regles": regles, "reussi": all(regles.values())}


def part_emploi(N, obs, tolerance: float = CRIT_STOCK[0]) -> list[float]:
    """v45 4 (C): per year, the share of the year's observed employment in the families within `tolerance`."""
    N = np.asarray(N, dtype=float)
    obs = np.asarray(obs, dtype=float)
    ok = np.abs(N - obs) / obs <= tolerance
    return [float((obs[:, t] * ok[:, t]).sum() / obs[:, t].sum()) for t in range(obs.shape[1])]


def _trajectoires(N0, d, flux_par_an, E, ys, i0, steps, pente):
    """The module and the two simple methods from the origin column `obs[:, 0]` of E."""
    obs = E[:, i0:i0 + steps + 1]
    flux = np.repeat(np.asarray(flux_par_an, dtype=float)[None, :, None], steps, axis=2)
    N = stock(obs[:, 0][None, :], d, flux, np.zeros_like(flux))[0]
    t = np.arange(steps + 1)[None, :]
    return {"module": N, "P": np.repeat(obs[:, [0]], steps + 1, axis=1), "T": obs[:, [0]] * np.exp(pente[:, None] * t)}, obs


def criteres_v45(fams: list[dict], emp: dict, tableau_b: list[dict], annees=STOCK_ANNEES, graine: int = V45_GRAINE,
                 tirages: int = V45_TIRAGES) -> dict:
    """v45 2-4: v39's reconstitution (observed employment) judged by A1, A2, D1, D2 against the 2015 employment held (P) and
    the 2005-2015 trend (T); C and v27's family shares published beside; v44's and v43's reconstitutions read the same way for
    information (v43 on the smoothed employment with its own references)."""
    ys = list(emp["annees"])
    i0 = ys.index(annees[0])
    steps = annees[1] - annees[0]
    E = np.asarray(emp["emploi"], dtype=float)
    dom = [f["code"][0] for f in fams]
    d39 = np.array([f["d"] for f in fams])
    pente = np.log(E[:, i0] / E[:, ys.index(annees[0] - 10)]) / 10

    def lecture(traj, obs):
        j = _juge(traj, obs, obs[:, 0], dom, graine, tirages)
        j["C"] = {k: dict(zip((str(annees[0] + t) for t in range(steps + 1)), part_emploi(v, obs))) for k, v in traj.items()}
        j["parts_familles"] = {k: _parts(v, obs, annees) for k, v in traj.items()}
        return j

    traj, obs = _trajectoires(None, d39, postes_a_pourvoir(fams), E, ys, i0, steps, pente)
    module = lecture(traj, obs)
    fx = flux_m2022(fams, tableau_b)
    d44 = np.array([fx[f["code"]]["d"] for f in fams])
    t44, o44 = _trajectoires(None, d44, np.array([fx[f["code"]]["postes"] for f in fams]) * MILLIERS / 10, E, ys, i0, steps, pente)
    S = lisse(E)
    if np.isnan(S[:, i0:i0 + steps + 1]).any() or np.isnan(S[:, ys.index(annees[0] - 9)]).any():
        raise DonneeManquante("emploi lissé incomplet")
    p43 = np.log(S[:, i0] / S[:, ys.index(annees[0] - 9)]) / 9
    t43, o43 = _trajectoires(None, d39, postes_a_pourvoir(fams), S, ys, i0, steps, p43)
    return {"module": module, "reussi": module["reussi"], "annees": list(annees), "tirages": tirages, "graine": graine,
            "regles": {"A2_marge": V45_A2_MARGE, "D1": V45_D1, "D2": V45_D2, "niveau": list(V45_NIVEAU),
                       "tolerance_C": CRIT_STOCK[0]},
            "information": {"version_44": lecture(t44, o44), "version_43": lecture(t43, o43)}}


def confirmatoire_v45(fams: list[dict], emp: dict, annees=STOCK_ANNEES, graine: int = V45_GRAINE_CONF,
                      tirages: int = V45_TIRAGES) -> dict | None:
    """v45 5: at the first warehouse whose Dares series has a year a after 2024, the same reconstitution carried one more step
    with the same flow and P and T carried, judged on year a alone (A1, A2, D1) and on the slope of the yearly medians from 2016
    to a (D2); seed 2028. None while no year after 2024 exists."""
    ys = list(emp["annees"])
    apres = [a for a in ys if a > annees[1]]
    if not apres:
        return None
    a = apres[0]
    i0 = ys.index(annees[0])
    steps = a - annees[0]
    E = np.asarray(emp["emploi"], dtype=float)
    if np.isnan(E[:, i0:i0 + steps + 1]).any():
        raise DonneeManquante(f"série d'emploi de la Dares incomplète jusqu'en {a}")
    dom = [f["code"][0] for f in fams]
    pente = np.log(E[:, i0] / E[:, ys.index(annees[0] - 10)]) / 10
    traj, obs = _trajectoires(None, np.array([f["d"] for f in fams]), postes_a_pourvoir(fams), E, ys, i0, steps, pente)
    seul = _juge(traj, obs, obs[:, 0], dom, graine, tirages, colonnes=[steps])
    serie = _juge(traj, obs, obs[:, 0], dom, graine, tirages)
    regles = {"A1": seul["regles"]["A1"], "A2": seul["regles"]["A2"], "D1": seul["regles"]["D1"], "D2": serie["regles"]["D2"]}
    return {"annee": a, "annee_seule": seul, "serie": serie, "regles": regles, "reussi": all(regles.values()),
            "graine": graine, "tirages": tirages}


def combine_v46(n39, nt, poids: float = V46_POIDS):
    """v46 2.2: ln Ñ = 0.5 ln N39 + 0.5 ln NT, so the combined log error is the mean of the two (v46 2.4)."""
    return np.exp(poids * np.log(np.asarray(n39, dtype=float)) + (1 - poids) * np.log(np.asarray(nt, dtype=float)))


def _v46_traj(fams: list[dict], emp: dict, annees, steps: int):
    ys = list(emp["annees"])
    i0 = ys.index(annees[0])
    E = np.asarray(emp["emploi"], dtype=float)
    if np.isnan(E[:, i0:i0 + steps + 1]).any() or np.isnan(E[:, ys.index(annees[0] - 10)]).any():
        raise DonneeManquante("série d'emploi de la Dares incomplète")
    pente = np.log(E[:, i0] / E[:, ys.index(annees[0] - 10)]) / 10
    t39, obs = _trajectoires(None, np.array([f["d"] for f in fams]), postes_a_pourvoir(fams), E, ys, i0, steps, pente)
    return {"module": combine_v46(t39["module"], t39["T"]), "P": t39["P"], "T": t39["T"]}, t39, obs


def stock_v46(fams: list[dict], emp: dict, annees=STOCK_ANNEES, graine: int = V45_GRAINE, tirages: int = V45_TIRAGES) -> dict:
    """v46 2.2-2.4: the combined stock judged by v45's rules A1, A2, D1, D2 as they stand (same measures, weights, domain draws,
    references, seed 2027); C and v27's family shares published beside; v39's own reading redone on the SAME draws (it must equal
    the published v45 reading) and the bound A2 has by construction, (upper R_T of v39 + 1) / 2."""
    steps = annees[1] - annees[0]
    traj, t39, obs = _v46_traj(fams, emp, annees, steps)
    dom = [f["code"][0] for f in fams]
    j = _juge(traj, obs, obs[:, 0], dom, graine, tirages)
    j["C"] = {k: dict(zip((str(annees[0] + t) for t in range(steps + 1)), part_emploi(v, obs))) for k, v in traj.items()}
    j["parts_familles"] = {k: _parts(v, obs, annees) for k, v in traj.items()}
    v39 = _juge(t39, obs, obs[:, 0], dom, graine, tirages)
    return {"module": j, "reussi": j["reussi"], "poids": V46_POIDS, "annees": list(annees), "tirages": tirages, "graine": graine,
            "version_39": v39, "borne_A2_construction": (v39["intervalles"]["R_T"][1] + 1) / 2,
            "regles": {"A2_marge": V45_A2_MARGE, "D1": V45_D1, "D2": V45_D2, "niveau": list(V45_NIVEAU),
                       "tolerance_C": CRIT_STOCK[0]}}


def confirmatoire_v46(fams: list[dict], emp: dict, annees=STOCK_ANNEES, graine: int = V45_GRAINE_CONF,
                      tirages: int = V45_TIRAGES) -> dict | None:
    """v46 2.5: v45 section 5 applied to the combined stock (year a alone for A1, A2, D1; slope 2016..a for D2; seed 2028).
    None while the Dares series ends in 2024."""
    apres = [a for a in emp["annees"] if a > annees[1]]
    if not apres:
        return None
    a = apres[0]
    steps = a - annees[0]
    traj, _, obs = _v46_traj(fams, emp, annees, steps)
    dom = [f["code"][0] for f in fams]
    seul = _juge(traj, obs, obs[:, 0], dom, graine, tirages, colonnes=[steps])
    serie = _juge(traj, obs, obs[:, 0], dom, graine, tirages)
    regles = {"A1": seul["regles"]["A1"], "A2": seul["regles"]["A2"], "D1": seul["regles"]["D1"], "D2": serie["regles"]["D2"]}
    return {"annee": a, "annee_seule": seul, "serie": serie, "regles": regles, "reussi": all(regles.values()),
            "graine": graine, "tirages": tirages}


def adoption_v47(fams: list[dict], emp: dict, publie_2019: dict) -> dict:
    """v47 3: the bridge's 2019 employment per family against « Les métiers en 2030 » (thousands): adopted when no family is
    under V47_PLANCHER of it and the median relative gap is at most V47_MEDIANE_MAX; the share within 10 % published beside."""
    ys = list(emp["annees"])
    i = ys.index(V47_ANNEE_CONTROLE)
    pont = {f["code"]: float(emp["emploi"][k][i]) for k, f in enumerate(fams)}
    ref = {c: 1000.0 * float(publie_2019[c]) for c in pont}
    ecart = {c: abs(pont[c] - ref[c]) / ref[c] for c in pont}
    ratio = {c: pont[c] / ref[c] for c in pont}
    med = float(np.median(list(ecart.values())))
    sous = sorted(c for c in pont if ratio[c] < V47_PLANCHER)
    return {"annee": V47_ANNEE_CONTROLE, "mediane": med, "sous_plancher": sous, "part_10": float(np.mean([e <= 0.10 for e in ecart.values()])),
            "familles": {c: {"pont": pont[c], "publie": ref[c]} for c in sorted(pont)},
            "adopte": (not sous) and med <= V47_MEDIANE_MAX + 1e-12}


def stored_pont_v47(path: Path | None = None) -> dict | None:
    """v47 6: the published bridge result; None when absent; a file whose digest is not `EMPREINTE_PONT_V47` raises."""
    p = path or PONT_V47
    if not p.exists():
        return None
    body = p.read_bytes()
    if EMPREINTE_PONT_V47 is None or hashlib.sha256(body).hexdigest() != EMPREINTE_PONT_V47:
        raise ValueError("pont corrigé, version 47 : le fichier publié n'a pas l'empreinte gelée")
    return json.loads(body)


def poids_v47_geles(path: Path | None = None) -> tuple[list[str], np.ndarray] | None:
    """v47 5: the sub-code weights frozen at adoption (Codex), which the confirmatory runs read instead of a refit on a revised
    Dares history. None when not yet frozen; a file whose digest is not `EMPREINTE_POIDS_V47` raises."""
    p = path or POIDS_V47
    if not p.exists():
        return None
    body = p.read_bytes()
    if EMPREINTE_POIDS_V47 is None or hashlib.sha256(body).hexdigest() != EMPREINTE_POIDS_V47:
        raise ValueError("pont corrigé, version 47 : les poids publiés n'ont pas l'empreinte gelée")
    d = json.loads(body)
    return list(d["souscodes"]), np.array(d["x"], dtype=float)


def stored_pont_v47_erreur() -> dict | None:
    """The first v47 run (block B anchored on Tableau B's 2022 projection instead of its 2010-2012 base), kept as published and
    said on the method page; never read by any judgement."""
    if not PONT_V47_ERREUR.exists():
        return None
    body = PONT_V47_ERREUR.read_bytes()
    if hashlib.sha256(body).hexdigest() != EMPREINTE_PONT_V47_ERREUR:
        raise ValueError("pont corrigé, version 47 : le premier calcul publié n'a pas son empreinte")
    return json.loads(body)


def pont_adopte() -> str:
    """v47 5: the bridge the confirmatory judgements read: « v47 » once v47's bridge is published and adopted, else « v28 »."""
    st = stored_pont_v47()
    return "v47" if st and st.get("adoption", {}).get("adopte") else "v28"


def stored_stock_v46(path: Path | None = None) -> dict | None:
    """v46 2.7: the published reading; None when absent; a file whose digest is not `EMPREINTE_STOCK_V46` raises."""
    p = path or STOCK_V46
    if not p.exists():
        return None
    body = p.read_bytes()
    if EMPREINTE_STOCK_V46 is None or hashlib.sha256(body).hexdigest() != EMPREINTE_STOCK_V46:
        raise ValueError("stock combiné, version 46 : le fichier publié n'a pas l'empreinte gelée")
    return json.loads(body)


def stored_stock_criteres(path: Path | None = None) -> dict | None:
    """v45 6: the published reading; None when absent; a file whose digest is not `EMPREINTE_STOCK_CRITERES` raises."""
    p = path or STOCK_CRITERES
    if not p.exists():
        return None
    body = p.read_bytes()
    if EMPREINTE_STOCK_CRITERES is None or hashlib.sha256(body).hexdigest() != EMPREINTE_STOCK_CRITERES:
        raise ValueError("stock, version 45 : le fichier publié n'a pas l'empreinte gelée")
    return json.loads(body)


def stored_stock_m2022(path: Path | None = None) -> dict | None:
    """v44 4: the published reading; None when absent; a file whose digest is not `EMPREINTE_STOCK_M2022` raises."""
    p = path or STOCK_M2022
    if not p.exists():
        return None
    body = p.read_bytes()
    if EMPREINTE_STOCK_M2022 is None or hashlib.sha256(body).hexdigest() != EMPREINTE_STOCK_M2022:
        raise ValueError("stock « Les métiers en 2022 » : le fichier publié n'a pas l'empreinte gelée")
    return json.loads(body)


def stored_stock_lisse(path: Path | None = None) -> dict | None:
    """v43 4: the published smoothed reading; None when absent; a file whose digest is not `EMPREINTE_STOCK_LISSE` raises."""
    p = path or STOCK_LISSE
    if not p.exists():
        return None
    body = p.read_bytes()
    if EMPREINTE_STOCK_LISSE is None or hashlib.sha256(body).hexdigest() != EMPREINTE_STOCK_LISSE:
        raise ValueError("stock lissé : le fichier publié n'a pas l'empreinte gelée")
    return json.loads(body)


def verdicts_t1(dossier: Path | None = None) -> dict:
    """v29 6: the published T1 verdicts, never redone; the criterion fails when one is « raté »."""
    d = dossier or ROOT / "docs" / "robustesse"
    out = {}
    for f in ("t1p-resultat.json", "t1o-2012-resultat.json", "t1r-b-resultat.json"):
        p = d / f
        if not p.exists():
            raise DonneeManquante(f"verdict T1 absent : {f}")
        out[f] = json.loads(p.read_text()).get("verdict")
    return {"verdicts": out, "reussi": all(v is not None and v != "raté" for v in out.values())}


def porte_ouverte(path: Path | None = None) -> bool:
    """v27 13 / v29 7: the version-2 gate (`porte.franchie` of v16-classes.json)."""
    p = path or ROOT / "docs" / "robustesse" / "v16-classes.json"
    if not p.exists():
        return False
    return bool((json.loads(p.read_text()).get("porte") or {}).get("franchie"))


def projection(*_a, **_k):
    """v29 7: the 10,000 joint draws and their quantiles, ONLY once the gate is open."""
    if not porte_ouverte():
        raise PermissionError("porte de la version 2 fermée : aucune projection 2035 (version 27, section 13)")
    raise NotImplementedError("projection : à écrire à l'ouverture de la porte, par une nouvelle version")


# ------------------------------------------------------------------------------------------------- the calculation (v29 7)

def double_compte(formations: list[dict]) -> dict:
    """v29 6: a formation « sans sortie » has no leavers; a formation's leavers never include its continuers."""
    sans = [f for f in formations if f["tau"] is None]
    bad_sans = [f["cle"] for f in sans if float(np.sum(sortants(f["K"], f["p"] or 0.0, max(f["C"].values(), default=0.0),
                                                                    f["q_dipl"] or 0.0, f["q_pours"], f["tau"]))) != 0.0]
    bad_pours = [f["cle"] for f in formations if f["tau"] is not None and not (0.0 <= f["q_pours"] < 1.0)]
    return {"sans_sortie": len(sans), "erreurs": bad_sans + bad_pours, "reussi": not bad_sans and not bad_pours}


def derniers_candidats(f: dict) -> float:
    """v35: the candidates of the formation's latest published campaign, a published 0 kept (never the campaign before);
    `C` (the ln C panel) keeps positive counts only, a log of 0 does not exist."""
    c = f.get("C_dernier")
    return 0.0 if c is None else float(c)


def resume_formations(F: list[dict]) -> dict:
    """Counts per type: formations, τ, q_dipl, q_pours sources, the leavers' share with no family link (v28 5)."""
    out: dict = {}
    for f in F:
        t = out.setdefault(f["type"], {"n": 0, "tau": f["tau"], "q_dipl": set(), "q_pours": collections.Counter(),
                                       "sans_lien": 0, "sortants": 0.0, "sortants_sans_lien": 0.0})
        t["n"] += 1
        t["q_dipl"].add(round(f["q_dipl"], 4) if f["q_dipl"] is not None else None)
        t["q_pours"][f["q_pours_source"]] += 1
        last = derniers_candidats(f)
        g = float(sortants(f["K"], f["p"] or 0.0, last, f["q_dipl"] or 0.0, f["q_pours"], f["tau"]))
        t["sortants"] += g
        if not f["pi"]:
            t["sans_lien"] += 1
            t["sortants_sans_lien"] += g
    for t in out.values():
        q = sorted(x for x in t["q_dipl"] if x is not None)
        t["q_dipl"] = q if len(q) <= 3 else [q[0], q[-1]]
        t["q_pours"] = dict(t["q_pours"])
        t["part_sortants_sans_lien"] = (t["sortants_sans_lien"] / t["sortants"]) if t["sortants"] else None
        t["sortants"] = round(t["sortants"], 1)
        t["sortants_sans_lien"] = round(t["sortants_sans_lien"], 1)
    return dict(sorted(out.items()))


def calcule(con, facteur: dict | None = None) -> dict:
    """v29 7, « maintenant »: estimates and calibrations, the three prior checks, the criteria that project nothing."""
    from . import robustesse_barriere as B
    from . import robustesse_socle as S
    from . import robustesse_t1 as T
    fams = familles(con)
    emp = emploi_familles(fams)
    expo = exposition_familles(con, fams, facteur)
    Rt = {c: float(v["R"]) for c, v in B.table().items()}
    if set(Rt) != {f["code"] for f in fams}:
        raise DonneeManquante("table R : familles différentes de « Les métiers en 2030 »")
    poids = emp["emploi"][:, list(emp["annees"]).index(ANNEE_BASE)]
    h = calibre_h(domaines_tension(), emploi_domaines())
    eta = et_eta(emp)
    sg = sigma_g(fams, emp, T.metiers2020())
    det = S.detail() or {}
    fo = formations(con, fams, det.get("cellules") or {})
    F = fo["formations"]
    pan = panel_ah(F)
    rc = estime_rho_c(pan)
    ups = residus_upsilon(F, rho_moyens(rc["lois"]))
    mks = [m_k(f["C"]) for f in F]
    types = sorted({("master" if f["source"] == "monmaster" else f["fili"]) for f in F})
    prior = controles_prealables(fams, expo, Rt, poids, sg["sigma_g"], eta["et"], types)
    stock_ = reconstitue_stock(fams, emp)
    t1 = verdicts_t1()
    dc = double_compte(F)
    return {
        "version": VERSION, "graine": SEED, "tirages_controles": N_TIRAGES, "annee_base": ANNEE_BASE,
        "porte_ouverte": porte_ouverte(),
        "familles": {"n": len(fams), "pont": {"part_hors": emp["part_hors"], "ecartes": emp["ecartes"]},
                     "exposition": {"sans": expo["sans_exposition"],
                                    "a": {k: round(v, 4) for k, v in expo["a"].items()},
                                    "se": {k: round(v, 4) for k, v in expo["se"].items()}},
                     "R": Rt},
        "h": {**{k: v for k, v in h.items() if k != "domaines"}, "domaines": len(h["domaines"])},
        "eta": eta, "sigma_g": sg,
        "rho_c": {"par_type": rc["par_type"], "commune": rc["commune"], "lois": rc["lois"]},
        "upsilon": ups,
        "m_k": {"n": sum(1 for m, _ in mks if m is not None), "une_campagne": sum(1 for f in F if len(f["C"]) == 1),
                "se_median": float(np.median([s for m, s in mks if m is not None]))},
        "formations": {"session": fo["session"], "n": len(F), "licence_nationale": fo["licence_nationale"],
                       "but_nationale": fo["but_nationale"], "pours_nationale": fo["pours_nationale"],
                       "par_type": resume_formations(F)},
        "controles_prealables": prior,
        "criteres": {"esperance_lambda": prior["esperance_lambda"], "t1": t1, "double_compte": dc, "stock": stock_,
                     "rayon": prior["rayon"]},
        "projection": None,
    }


def stored(path: Path | None = None) -> dict | None:
    """The published result for the method page: None when absent; a file whose digest is not `EMPREINTE_RESULTAT` raises."""
    p = path or RESULTAT
    if not p.exists():
        return None
    body = p.read_bytes()
    if EMPREINTE_RESULTAT is None or hashlib.sha256(body).hexdigest() != EMPREINTE_RESULTAT:
        raise ValueError("modules 3.3 et 3.4 : le résultat publié n'a pas l'empreinte gelée")
    return json.loads(body)
