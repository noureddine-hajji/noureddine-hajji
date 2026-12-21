"""Robustesse 2035, the version 1 chain of the specification's revision 125 (pre-registrations v16 and v17, SHA-256 in
`methode_robustesse.PREENREGISTREMENT`), SHADOW ONLY: nothing a student reads changes; the method page alone reads the files.

- `rows(con)` (v16 2 and 4, v17 1): every published InserSup line (key = Paysage id, type, diploma, label, sector, region, UAI;
  read sorted; a key carried twice stops the calculation) and every InserJeunes BTS cell (source, UAI, code, cumul).
- `cells(rows, outcome)`: model cells for one outcome: "e1" (stable employment, v16 2), "emploi" (v15's employment rate, the T4
  outcome), "salaire" (log median salary, nominal euros, v17 2.6).
- `fit(cells)` (v16 4, v17 2.1-2.2): ridge fixed part, shocks per type x promotion, then sigma_k, sigma_alpha, rho_y, rho_m,
  omega at the MAP of the marginal normal likelihood (Nelder-Mead), then exact normal laws of the effects per formation.
- T4 (v16 5): `edm`, `essai`, `previsions`, with v15's competitors and scores (`robustesse_t4`).
- `profils(con)` (v16 6, v17 2.5, 2.8): weighted centiles of the 2019-2021 observed values, written ONCE by a script.
- `classes(con, prof)` (v16 6-7): every formation of the latest campaign classed draw by draw (ELECTRE Tri-B, pessimistic), and
  the T3 stability test.

Files are written ONCE by scripts in this order: `scripts/v16_profils.py`, `scripts/v16_edm.py`, `scripts/v16_essai.py`,
`scripts/v16_previsions.py`; `scripts/v16_classes.py` writes the classes and T3 for the inputs it read (their digest).
The build estimates nothing. Red team `scripts/redteam_v16.py`.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import re
import statistics
import zipfile
from pathlib import Path


class _NumpyOnFirstUse:
    """NumPy is a pipeline dependency: the method page imports this module for `stored()` and its constants only."""

    def __getattr__(self, name):
        import numpy
        globals()["np"] = numpy
        return getattr(numpy, name)


np = _NumpyOnFirstUse()

VERSION = "rm16"
DOC = "docs/robustesse/preenregistrement-v16.md"
DOC17 = "docs/robustesse/preenregistrement-v17.md"
# v19 1: profils-v16.json read one promotion per unit (code fault); it stays with its digest and nothing reads it any more
PROFILS_V16_JSON = "docs/robustesse/profils-v16.json"
EMPREINTE_PROFILS_V16 = "3e3e69fa347ad68583840176c19819b4ebc076213096199f8dce0d0bc589d993"
PROFILS_JSON = "docs/robustesse/profils-v19.json"
# v19 4: the first T3, measured on the faulty code, kept apart (replaced; the gate never reads it)
T3_FAUTIF_JSON = "docs/robustesse/v16-t3-code-fautif.json"
EMPREINTE_T3_FAUTIF = "59db9483d0ca377cb5e93bad254440f4824d96e06256ff5fe8ebd00d6af0bb2a"
EDM_JSON = "docs/robustesse/edm-t4-v16.json"
RESULTAT_JSON = "docs/robustesse/t4-v16-resultat.json"
# v20 3: the v16 forecasts were fitted without the admits' composition; kept with their digest, never judged
PREVISIONS_V16_JSON = "docs/robustesse/t4-v16-previsions-2025.json"
EMPREINTE_PREVISIONS_V16 = "8d72873c3ef04bf0447a5ce4e96c42864e00d949b6d891aa04edcbdbb34e61eb"
PREVISIONS_JSON = "docs/robustesse/t4-v20-previsions-2025.json"
CLASSES_JSON = "docs/robustesse/v16-classes.json"
CLASSES_RESUME_JSON = "docs/robustesse/v16-classes-resume.json"
EMPREINTE_CLASSES_RESUME = "cbd539e1f1222ede905e4461f876096224da11880a373e15e5b4669392c04150"
T3_V46_JSON = "docs/robustesse/t3-v46.json"           # v46 1.5: the exploratory T3 judged on the reading shown, written once
EMPREINTE_T3_V46 = "a6779267c4675cbf46767b12b358c2fdb65bc9b38b3d495e33bb714d41b078d6"  # v46 1.5
# v50: today's public data, the open gate and the confidence index (written once by scripts/porte_v50_calcul.py)
DOC50 = "docs/robustesse/preenregistrement-v50.md"
PORTE_V50_JSON = "docs/robustesse/porte-v50.json"
EMPREINTE_PORTE_V50: str | None = "7c97a20895932aaf7bcc62d9a3cf1cf1e6850187c5384655e56b69fc86c9cc15"
PORTE_V50_RESUME_JSON = "docs/robustesse/porte-v50-resume.json"
EMPREINTE_PORTE_V50_RESUME = "ef67b5c99eb49d62f741dab6e4ca84623f85002d7cf09dd192774eb65e4c63ae"
PORTE_V61_RESUME_JSON = "docs/robustesse/porte-v61-resume.json"
EMPREINTE_PORTE_V61_RESUME = "a5ec3df0477c7c3eec14dd02add981fa295f62f28e1b1d336a04b441aa83165a"
SESSION_PROFILS_V19 = "2025"                          # v50 6.1: the MonMaster session the published profiles were written with
PROMO_MIN_V50 = 2019                                   # v50 2: every promotion published from 2019 on
GRAINE_V50, GRAINE_CONTROLE_V50 = 2028, 2029           # v50 3 and 5
CONF_ENSEMBLE_V50 = ((0.90, 0.01, "élevée"), (0.85, 0.02, "moyenne"))     # v50 4.2: (stables >=, two apart <=, level)
CONF_FORMATION_V50 = ((0.90, 0.01, "élevée"), (0.70, 0.05, "moyenne"))    # v50 4.3
NIVEAUX_CONF_V50 = ("faible", "moyenne", "élevée")
# SHA-256 of each file, set in its own commit after the file is written (v16 6, 5); a later step refuses to run before
EMPREINTE_PROFILS: str | None = "60f2b0cb62c1e231a77781d2d216b2a4eb08d58fa5ffa202c41bbe1ee1789d03"
EMPREINTE_EDM: str | None = "e82b542272c2f267418e9d91530a9798808fc361c49aa8a134707ece39ad891c"
EMPREINTE_PREVISIONS: str | None = "90d17f08d832666debc94990ced3d5e5854ed1fb9a86cb50132e55c0caaa1327"

_IPC_L = "Indice des prix à la consommation - Base 2025 - {}Ensemble des ménages - France métropolitaine - Nomenclature Coicop : 00 - Ensemble"
IPC = {"indice": ("serie_011814612_rev_11122026.zip", "011814612", _IPC_L.format("")),
       "variation": ("serie_011814613_rev_11122026.zip", "011814613", _IPC_L.format("Variation mensuelle - ")),
       "glissement": ("serie_011814614_rev_11122026.zip", "011814614", _IPC_L.format("Glissement annuel - "))}
IPC_ANNEE_EUROS = 2021                    # v16 2: constant 2021 euros
MESURE_DECALAGE = 2                       # v16 2: year of the measure = promotion + 2

HORIZONS = {"insersup": (6, 12, 18, 24, 30), "inserjeunes": (6, 12, 18, 24)}
JUGES = {"insersup": (6, 12, 18), "inserjeunes": (6, 12)}       # v17 2.4: v15's horizons
H_PROFILS = (12, 18, 24, 30)              # v16 6
H_LECTURE = (30, 24, 18, 12)              # v16 2: 30 months, else the longest published from 12
H_BUT = (18, 12)
H_IJ = (24, 18, 12)
SEUIL_SORTANTS = 20
P_MIN, P_MAX = 0.5, 99.5
Q_MIN, Q_MAX = 0.02, 0.98
LAMBDAS = (1.0, 3.0, 10.0, 30.0, 100.0)
N_TIRAGES = 2000
GRAINE, GRAINE_CONF = 2027, 2028
RETRO = ({"annee": 1, "insersup": 2023, "inserjeunes": 2023}, {"annee": 2, "insersup": 2024, "inserjeunes": 2024})
CONF = {"insersup": 2025, "inserjeunes": 2025}
E1_JUGE = {"promo": 2023, "h": 30}        # v17 2.4
QUANTILES = tuple(range(1, 100))
# priors (v16 8): rho ~ Beta(8, 2), sigma ~ half-normal(1)
BETA_A, BETA_B = 8.0, 2.0
NM_START = (0.3, 0.3, 0.8, 0.8, 0.3)      # v17 2.1: sigma_k, sigma_alpha, rho_y, rho_m, omega
NM_TOL, NM_MAX = 1e-6, 2000
# classes (v16 6)
POIDS = (0.60, 0.40)
LAMBDA = 0.67
SEUIL_SEUL = 0.70
Q_E1, Q_SAL = 2.0, 0.02
CENTILES = (0.10, 0.30, 0.70, 0.90)
PROMOS_PROFILS = (2019, 2020, 2021)
PROMOS_SALAIRE_COURT = (2020, 2021, 2022)            # v18 1: salary at 12 and 18 months, 2019 being « nd » there
H_SALAIRE_COURT = (12, 18)
CLASSES = ("Très exposée", "Plus exposée", "Dans la moyenne", "Robuste", "Très robuste")
CLASSE_PLAFOND = 3
DEMI_LARGEUR_Z = 1.645                    # v16 6: a half-width read as a 90 % interval
# T3 (v16 7, v17 2.10)
N_T3, N_T3_TIRAGES = 5000, 500
T3_CV = 0.25
T3_TABLES = 0.10
T3_SEUIL = (0.9, 1.1)
T3_MEME, T3_DEUX = 0.90, 0.01
T3_REF_CLES = ("poids", "correspondances")
# v26 1: the salary replacement law's adoption test (5 groups by establishment); 2: classement B (E1 alone in the concordance)
ADOPTION_GROUPES = 5
POIDS_B = (1.0, 0.0)
REGLES_AB = ("A", "B")
# v26 3: the insertion data already seen (latest promotion / vintage read when v26 was written); newer = the confirmatory T3
DONNEES_VUES = {"insersup": 2024, "inserjeunes": 2024}
# the gate (v16 9)
PORTE_COUVERTURE = 0.60
# school types (version 4's rule, as the socle)
ECOLE_TYPES = {
    ("ingenieur", 5): ("Diplôme d'ingénieurs",),
    ("ingenieur", 3): ("Diplôme visé niveau bac + 3 ou bac + 4 grade licence", "Diplôme visé niveau bac + 3"),
    ("commerce", 5): ("Diplôme visé niveau bac + 5 grade master", "Diplôme visé niveau bac + 5"),
    ("commerce", 4): ("Diplôme visé niveau bac + 4", "Diplôme visé niveau bac + 3 ou bac + 4 grade licence"),
    ("commerce", 3): ("Diplôme visé niveau bac + 3 ou bac + 4 grade licence", "Diplôme visé niveau bac + 3"),
}
T_LICENCE, T_MASTER, T_BUT, T_LP = ("Licence générale", "Master LMD", "Bachelor universitaire de technologie",
                                    "Licence professionnelle")
SEUIL_SUBSTITUT = {T_BUT: T_LP}           # v17 2.5
DUREE = {T_LICENCE: 3, T_BUT: 3, "BTS lycee": 2, "BTS cfa": 2}   # v17 2.3 (schools: their « Bac + N »)
COMPO = ("pct_bg", "pct_bt", "pct_bp", "pct_mention_bien", "pct_bours")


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
    m = re.fullmatch(r"\s*cumul\s+(\d{4})\s*-\s*(\d{4})\s*", annee or "")
    return int(m.group(2)) if m and int(m.group(2)) == int(m.group(1)) + 1 else None


def nsf(code: str | None) -> str | None:
    c = (code or "").strip()
    return c[3:6] if len(c) >= 6 and c[3:6].isdigit() else None


def e1_of(tx_sal: float | None, tx_stable: float | None, tx_ns: float | None) -> float | None:
    """v16 2: E1 = 100 x (t_sal x p_stable + t_ns), every rate published in percent: = t_sal x p / 100 + t_ns."""
    if tx_sal is None or tx_stable is None or tx_ns is None:
        return None
    return tx_sal * tx_stable / 100.0 + tx_ns


def rows(con) -> dict:
    """{"insersup": [...], "inserjeunes": [...]} (v16 4, v17 1). A key carried twice for one promotion raises."""
    from suptracker import staging
    out = {"insersup": [], "inserjeunes": []}
    ins = staging.relation(con, "insersup")
    if ins:
        hs = HORIZONS["insersup"]
        metr = ("nb_sortants", "nb_poursuivants", "tx_sortants_en_emploi_sal_fr", "tx_sortants_en_emploi_stable",
                "tx_sortants_en_emploi_non_sal", "nb_sortants_en_emploi_sal_fr", "salaire_q1", "salaire_q2", "salaire_q3")
        cols = [f"CAST({m}_{h} AS VARCHAR)" for m in metr for h in hs if not (m == "nb_sortants_en_emploi_sal_fr" and h == 6)]
        names = [f"{m}_{h}" for m in metr for h in hs if not (m == "nb_sortants_en_emploi_sal_fr" and h == 6)]
        key = ("coalesce(id_paysage_actuel, id_paysage)", "type_diplome_long", "diplome", "libelle_diplome", "sectdis", "reg_nom",
               "etablissement")
        q = (f"SELECT {', '.join(key)}, promo, discipli_lib, {', '.join(cols)} FROM {ins} "
             f"ORDER BY {', '.join(f'{k} NULLS FIRST' for k in key)}, promo")
        seen = set()
        for r in con.execute(q).fetchall():
            pid, typ, dip, lib, sect, reg, uai, promo, disc = r[:9]
            if not re.fullmatch(r"\d{4}", str(promo or "")) or not pid or pid == "all" and dip != "all":
                continue
            k = (pid, typ, dip, lib, sect, reg, uai, promo)
            if k in seen:
                raise ValueError(f"v16 4 / v17 1: two InserSup lines share the key {k}")
            seen.add(k)
            d = {"pid": pid, "type": typ, "diplome": dip, "libelle": lib, "sect": sect, "region": reg or "", "uai": uai,
                 "t": int(promo), "discipli_lib": disc,
                 "unite": f"S|{pid}|{typ}|{dip}|{lib}|{sect}|{reg}|{uai}"}
            for nme, v in zip(names, r[9:]):
                d[nme] = num(v)
            out["insersup"].append(d)
    for table, tag, code_col in (("inserjeunes_lycee", "lycee", "code_formation_mefstat11"),
                                 ("inserjeunes_cfa", "cfa", "code_formation_apprentissage")):
        rel = staging.relation(con, table)
        if not rel:
            continue
        q = (f"SELECT annee, uai, region, {code_col}, libelle_formation, taux_emploi_6_mois, taux_emploi_12_mois, "
             f"taux_emploi_18_mois, taux_emploi_24_mois FROM {rel} WHERE type_diplome = 'BTS' "
             f"ORDER BY uai, {code_col}, annee")
        seen = set()
        for annee, uai, reg, code, lib, *tx in con.execute(q).fetchall():
            y = cumul_year(annee)
            if y is None or not uai or not code:
                continue
            k = (tag, uai, code, y)
            if k in seen:
                raise ValueError(f"v17 1: two InserJeunes lines share the key {k}")
            seen.add(k)
            d = {"tag": tag, "uai": uai, "code": code, "libelle_formation": lib, "region": reg or "", "t": y,
                 "type": f"BTS {tag}", "unite": f"J|{tag}|{uai}|{code}"}
            for h, v in zip(HORIZONS["inserjeunes"], tx):
                d[f"taux_emploi_{h}"] = num(v)
            out["inserjeunes"].append(d)
    return out


def logit(p: float) -> float:
    p = min(P_MAX, max(P_MIN, p))
    return math.log(p / (100.0 - p))


def expit100(z):
    return 100.0 / (1.0 + np.exp(-z))


def s2_rate(p: float, n: float | None) -> float:
    if not n:
        return 0.0
    q = min(Q_MAX, max(Q_MIN, p / 100.0))
    return 1.0 / (n * q * (1.0 - q))


def s2_salaire(q1: float, q2: float, q3: float, n_sal: float | None) -> float:
    """v16 4: (pi / 2) x ((q3 - q1) / 1.349)^2 / (n_sal x q2^2)."""
    if not n_sal or not q2 or q3 is None or q1 is None:
        return 0.0
    return (math.pi / 2.0) * ((q3 - q1) / 1.349) ** 2 / (n_sal * q2 * q2)


def cells(r: dict, outcome: str, compo: dict | None = None) -> list[dict]:
    """Model cells of one outcome (v16 2 and 4). Promotions are single years; a cell under 20 leavers is not read."""
    out = []
    compo = compo or {}
    for d in r["insersup"]:
        if d["pid"] == "all":
            continue
        for h in HORIZONS["insersup"]:
            n = d.get(f"nb_sortants_{h}")
            if n is None or n < SEUIL_SORTANTS:
                continue
            sal, st, ns = (d.get(f"tx_sortants_en_emploi_sal_fr_{h}"), d.get(f"tx_sortants_en_emploi_stable_{h}"),
                           d.get(f"tx_sortants_en_emploi_non_sal_{h}"))
            if outcome == "e1":
                p = e1_of(sal, st, ns)
                if p is None:
                    continue
                y, s2 = logit(p), s2_rate(p, n)
            elif outcome == "emploi":
                if sal is None or ns is None:
                    continue
                p = sal + ns
                y, s2 = logit(p), s2_rate(p, n)
            else:
                q1, q2, q3 = (d.get(f"salaire_q{i}_{h}") for i in (1, 2, 3))
                if not q2 or q2 <= 0:
                    continue
                p = q2
                y, s2 = math.log(q2), s2_salaire(q1, q2, q3, d.get(f"nb_sortants_en_emploi_sal_fr_{h}"))
            out.append({"source": "insersup", "unite": d["unite"], "etab": f"P:{d['pid']}", "type": d["type"],
                        "disc": f"S:{d['sect']}", "region": d["region"], "t": d["t"], "h": h, "p": p, "y": y, "s2": s2,
                        "n": n, "x": compo.get(("insersup", d["unite"], d["t"]))})
    if outcome != "salaire":
        for d in r["inserjeunes"]:
            for h in HORIZONS["inserjeunes"]:
                v = d.get(f"taux_emploi_{h}")
                if v is None:
                    continue
                out.append({"source": "inserjeunes", "unite": d["unite"], "etab": f"U:{d['uai']}", "type": d["type"],
                            "disc": f"N:{nsf(d['code'])}", "region": d["region"], "t": d["t"], "h": h, "p": v, "y": logit(v),
                            "s2": 0.0, "n": None, "x": compo.get(("inserjeunes", d["unite"], d["t"]))})
    out.sort(key=lambda c: (c["source"], c["unite"], c["t"], c["h"]))
    return out


# ------------------------------------------------------------------------------------------------------------ prices
def ipc(src: Path) -> dict:
    """{"annuel": {year: mean of its 12 months}, "controle": {...}} (v16 2). Exact headers, else ValueError."""
    def series(name: str, idbank: str, label: str) -> dict:
        p = Path(src) / "epoque" / name
        with zipfile.ZipFile(p) as z:
            txt = z.read("valeurs_mensuelles.csv").decode("utf-8-sig")
        rd = list(csv.reader(io.StringIO(txt), delimiter=";"))
        if not rd or rd[0][0] != "Libellé" or rd[0][1] != label:
            raise ValueError(f"{name}: unexpected label row")
        if rd[1][0] != "idBank" or rd[1][1] != idbank:
            raise ValueError(f"{name}: unexpected idBank")
        out = {}
        for row in rd[2:]:
            if len(row) > 1 and re.fullmatch(r"\d{4}-\d{2}", row[0] or "") and row[1].strip():
                out[row[0]] = float(row[1])
        return out
    m = series(*IPC["indice"])
    years: dict = {}
    for k, v in m.items():
        years.setdefault(int(k[:4]), {})[int(k[5:])] = v
    annual = {y: sum(v.values()) / 12.0 for y, v in years.items() if sorted(v) == list(range(1, 13))}
    # v16 2: the two other series follow from the first, to the published rounding
    var, gl = series(*IPC["variation"]), series(*IPC["glissement"])
    worst_v = worst_g = 0.0
    for k, v in var.items():
        y, mo = int(k[:4]), int(k[5:])
        prev = f"{y - 1}-12" if mo == 1 else f"{y}-{mo - 1:02d}"
        if prev in m and k in m:
            worst_v = max(worst_v, abs(100 * (m[k] / m[prev] - 1) - v))
    for k, v in gl.items():
        prev = f"{int(k[:4]) - 1}-{k[5:]}"
        if prev in m and k in m:
            worst_g = max(worst_g, abs(100 * (m[k] / m[prev] - 1) - v))
    ok = worst_v <= 0.051 and worst_g <= 0.051     # published to one decimal: at most half a unit + index rounding
    return {"annuel": annual, "controle": {"ecart_variation": round(worst_v, 4), "ecart_glissement": round(worst_g, 4), "ok": ok},
            "mois": len(m)}


def en_2021(valeur: float, promo: int, annual: dict) -> float | None:
    """v16 2: euros of the measure year (promotion + 2) -> euros of 2021; None when that year is incomplete."""
    y = promo + MESURE_DECALAGE
    if y not in annual or IPC_ANNEE_EUROS not in annual:
        return None
    return valeur * annual[IPC_ANNEE_EUROS] / annual[y]


# --------------------------------------------------------------------------------------------------------- the model
def nelder_mead(f, x0, tol: float = NM_TOL, maxev: int = NM_MAX):
    """Plain Nelder-Mead (v17 2.1): reflection 1, expansion 2, contraction 0.5, shrink 0.5; deterministic."""
    n = len(x0)
    pts = [np.array(x0, dtype=float)]
    for i in range(n):
        p = np.array(x0, dtype=float)
        p[i] += 0.5
        pts.append(p)
    vals = [f(p) for p in pts]
    ev = n + 1
    while ev < maxev:
        order = np.argsort(vals, kind="stable")
        pts = [pts[i] for i in order]
        vals = [vals[i] for i in order]
        if abs(vals[-1] - vals[0]) < tol:
            break
        c = np.mean(pts[:-1], axis=0)
        xr = c + (c - pts[-1])
        fr = f(xr); ev += 1
        if fr < vals[0]:
            xe = c + 2.0 * (c - pts[-1])
            fe = f(xe); ev += 1
            pts[-1], vals[-1] = (xe, fe) if fe < fr else (xr, fr)
        elif fr < vals[-2]:
            pts[-1], vals[-1] = xr, fr
        else:
            xc = c + 0.5 * (pts[-1] - c) if fr >= vals[-1] else c + 0.5 * (xr - c)
            fc = f(xc); ev += 1
            if fc < min(fr, vals[-1]):
                pts[-1], vals[-1] = xc, fc
            else:
                for i in range(1, n + 1):
                    pts[i] = pts[0] + 0.5 * (pts[i] - pts[0])
                    vals[i] = f(pts[i]); ev += 1
    i = int(np.argmin(vals))
    return pts[i], float(vals[i]), ev


def _corr(a: tuple, b: tuple, ry: float, rm: float) -> float:
    """v17 2.2: same promotion rho_m^(|m-m'|/6); else rho_y^|y-y'| x rho_m^((m-6)/6) x rho_m^((m'-6)/6)."""
    (t1, h1), (t2, h2) = a, b
    if t1 == t2:
        return rm ** (abs(h1 - h2) / 6.0)
    return ry ** abs(t1 - t2) * rm ** ((h1 - 6) / 6.0) * rm ** ((h2 - 6) / 6.0)


def _corr_matrix(pat: tuple, ry: float, rm: float):
    n = len(pat)
    C = np.empty((n, n))
    for i in range(n):
        for j in range(i, n):
            C[i, j] = C[j, i] = _corr(pat[i], pat[j], ry, rm)
    return C


def _levels(train: list[dict]) -> dict:
    lv = {"th": sorted({(r["type"], r["h"]) for r in train}),
          "disc": sorted({r["disc"] for r in train}), "etab": sorted({r["etab"] for r in train}),
          "region": sorted({r["region"] for r in train}),
          "absent": sorted({r["type"] for r in train})}
    idx, pen, j = {}, [], 0
    for (t, h) in lv["th"]:
        idx[("th", (t, h))] = j; pen.append(0.0); j += 1
    for t in lv["absent"]:
        idx[("absent", t)] = j; pen.append(0.0); j += 1
    for k in range(len(COMPO)):
        idx[("x", k)] = j; pen.append(0.0); j += 1
    for key in ("disc", "etab", "region"):
        for v in lv[key]:
            idx[(key, v)] = j; pen.append(1.0); j += 1
    lv["idx"], lv["pen"], lv["p"] = idx, pen, j
    return lv


def _row_cols(r: dict, lv: dict) -> tuple[list, list]:
    idx = lv["idx"]
    cols, vals = [], []
    for key, v in ((("th", (r["type"], r["h"]))), ("disc", r["disc"]), ("etab", r["etab"]), ("region", r["region"])):
        c = idx.get((key, v))
        if c is not None:
            cols.append(c); vals.append(1.0)
    x = r.get("x")
    if x is None:
        c = idx.get(("absent", r["type"]))
        if c is not None:
            cols.append(c); vals.append(1.0)
    else:
        for k, v in enumerate(x):
            cols.append(idx[("x", k)]); vals.append(float(v))
    return cols, vals


def _normal_eq(rows_: list[dict], lv: dict, ys):
    p = lv["p"]
    A = np.zeros((p, p))
    b = np.zeros(p)
    for r, y in zip(rows_, ys):
        cols, vals = _row_cols(r, lv)
        cv = np.array(vals)
        ci = np.array(cols)
        A[np.ix_(ci, ci)] += np.outer(cv, cv)
        b[ci] += cv * y
    return A, b


def _solve(A, b, pen, lam):
    return np.linalg.solve(A + lam * np.diag(pen) + 1e-9 * np.eye(len(b)), b)


def _xb(r: dict, lv: dict, beta) -> float:
    cols, vals = _row_cols(r, lv)
    return float(sum(beta[c] * v for c, v in zip(cols, vals)))


def _units(train: list[dict], resid) -> dict:
    by: dict = {}
    for r, e in zip(train, resid):
        by.setdefault(r["unite"], []).append(((r["t"], r["h"]), float(e), r["s2"]))
    return by


def neg_log_post(theta, groups) -> float:
    """- log posterior of (sigma_k, sigma_alpha, rho_y, rho_m, omega) (v16 4 and 8), marginal over the effects."""
    sk, sa, om = math.exp(theta[0]), math.exp(theta[1]), math.exp(theta[4])
    ry, rm = 1.0 / (1.0 + math.exp(-theta[2])), 1.0 / (1.0 + math.exp(-theta[3]))
    tot = 0.0
    for pat, (R, S2) in groups.items():
        C = _corr_matrix(pat, ry, rm)
        V = sk * sk + sa * sa * C
        Vb = np.broadcast_to(V, (R.shape[0],) + V.shape).copy()
        idx = np.arange(len(pat))
        Vb[:, idx, idx] += S2 + om * om
        try:
            L = np.linalg.cholesky(Vb)
        except np.linalg.LinAlgError:
            return 1e30
        z = np.linalg.solve(L, R[..., None])[..., 0]
        tot += float(np.sum(np.log(np.diagonal(L, axis1=1, axis2=2)))) + 0.5 * float(np.sum(z * z))
    prior = 0.5 * (sk * sk + sa * sa + om * om) - ((BETA_A - 1) * math.log(ry) + (BETA_B - 1) * math.log(1 - ry)) \
        - ((BETA_A - 1) * math.log(rm) + (BETA_B - 1) * math.log(1 - rm))
    return tot + prior


def _groups(units: dict) -> dict:
    g: dict = {}
    for cells_ in units.values():
        cs = sorted(cells_)
        pat = tuple(c[0] for c in cs)
        if len(set(pat)) != len(pat):
            raise ValueError("a unit carries two cells for one promotion and horizon")
        g.setdefault(pat, ([], []))
        g[pat][0].append([c[1] for c in cs]); g[pat][1].append([c[2] for c in cs])
    return {k: (np.array(v[0]), np.array(v[1])) for k, v in g.items()}


def sans_x(rows_: list[dict], fitted: list[dict]) -> list[dict]:
    """v20 1: a composition is read only where the fitted cells identify it: when none of them has one, `rows_` are read
    « composition absente » (copies with x = None); otherwise they are returned as they are."""
    if any(r.get("x") is not None for r in fitted):
        return rows_
    return [{**r, "x": None} for r in rows_]


def fit(train: list[dict]) -> dict:
    """v16 4 and v17 2.1 on the training cells of one source and outcome."""
    ys = np.array([r["y"] for r in train])
    last = max(r["t"] for r in train)
    lam = LAMBDAS[-1]
    fit_i = [i for i, r in enumerate(train) if r["t"] < last]
    val_i = [i for i, r in enumerate(train) if r["t"] == last]
    if fit_i and val_i:
        sub = [train[i] for i in fit_i]
        lv = _levels(sub)
        A, b = _normal_eq(sub, lv, ys[fit_i])
        val = sans_x([train[i] for i in val_i], sub)
        best = None
        for l in LAMBDAS:
            beta = _solve(A, b, lv["pen"], l)
            err = float(np.mean([(_xb(v, lv, beta) - ys[i]) ** 2 for v, i in zip(val, val_i)]))
            if best is None or err <= best[0]:
                best = (err, l)
        lam = best[1]
    lv = _levels(train)
    A, b = _normal_eq(train, lv, ys)
    beta = _solve(A, b, lv["pen"], lam)
    res = ys - np.array([_xb(r, lv, beta) for r in train])
    shocks: dict = {}
    for r, e in zip(train, res):
        shocks.setdefault((r["type"], r["t"]), []).append(float(e))
    xi = {k: float(np.mean(v)) for k, v in shocks.items()}
    r2 = res - np.array([xi[(r["type"], r["t"])] for r in train])
    units = _units(train, r2)
    groups = _groups(units)
    x0 = [math.log(NM_START[0]), math.log(NM_START[1]), math.log(NM_START[2] / (1 - NM_START[2])),
          math.log(NM_START[3] / (1 - NM_START[3])), math.log(NM_START[4])]
    th, val, ev = nelder_mead(lambda t: neg_log_post(t, groups), x0)
    hyper = {"sk": math.exp(th[0]), "sa": math.exp(th[1]), "ry": 1 / (1 + math.exp(-th[2])),
             "rm": 1 / (1 + math.exp(-th[3])), "om": math.exp(th[4])}
    by_type: dict = {}
    for (typ, t), d in xi.items():
        by_type.setdefault(typ, []).append(d)
    all_d = list(xi.values())
    v_all = float(np.var(all_d, ddof=1)) if len(all_d) >= 2 else 0.0
    xi_law = {typ: (float(np.mean(v)), float(np.var(v, ddof=1)) if len(v) >= 2 else v_all) for typ, v in by_type.items()}
    return {"beta": beta, "levels": lv, "lam": lam, "xi": xi, "xi_law": xi_law, "v_all": v_all, "hyper": hyper,
            "units": units, "neg_log_post": val, "evaluations": ev, "cellules": len(train)}


def effect_law(model: dict, unite: str | None, target: tuple) -> tuple[float, float]:
    """Mean and variance of alpha(k) + alpha(k, y, m) at `target` = (y, m) given the unit's training cells (exact normal)."""
    h = model["hyper"]
    prior_v = h["sk"] ** 2 + h["sa"] ** 2
    cs = model["units"].get(unite) if unite else None
    if not cs:
        return 0.0, prior_v
    cs = sorted(cs)
    pat = [c[0] for c in cs]
    r = np.array([c[1] for c in cs])
    C = _corr_matrix(tuple(pat), h["ry"], h["rm"])
    V = h["sk"] ** 2 + h["sa"] ** 2 * C + np.diag(np.array([c[2] for c in cs]) + h["om"] ** 2)
    c = np.array([h["sk"] ** 2 + h["sa"] ** 2 * _corr(target, p, h["ry"], h["rm"]) for p in pat])
    w = np.linalg.solve(V, c)
    return float(w @ r), max(1e-9, prior_v - float(w @ c))


def law(model: dict, spec: dict, target: tuple, *, shock: str = "futur", bruit: bool = False,
        s2_cible: float = 0.0) -> tuple[float, float]:
    """Mean and variance of the outcome (model scale) of `spec` (type, disc, etab, region, x, unite) at target (y, m).
    shock: "futur" = unknown xi (mean and variance of the type's past shocks), "connu" = the estimated xi(type, y)."""
    r = {**spec, "h": target[1], "t": target[0]}
    mu = _xb(r, model["levels"], model["beta"])
    if shock == "connu" and (spec["type"], target[0]) in model["xi"]:
        dm, dv = model["xi"][(spec["type"], target[0])], 0.0
    else:
        dm, dv = model["xi_law"].get(spec["type"], (0.0, model["v_all"]))
    em, ev = effect_law(model, spec.get("unite"), target)
    v = ev + dv
    if bruit:
        v += model["hyper"]["om"] ** 2 + s2_cible
    return mu + dm + em, v


# ------------------------------------------------------------------------------------------------------------- T4
def _t4():
    from suptracker import robustesse_t4 as T4
    return T4


def predict(all_cells: list[dict], targets: dict, seed: int, with_competitors: bool = True,
            juges: dict | None = None, xs: dict | None = None) -> list[dict]:
    """v16 5: the model fitted on every horizon of the training promotions; laws at the judged horizons; v15's competitors."""
    T4 = _t4()
    juges = juges or JUGES
    rng = np.random.default_rng(seed)
    out = []
    for source, year in sorted(targets.items()):
        src_cells = [c for c in all_cells if c["source"] == source]
        train = [c for c in src_cells if c["t"] < year]
        if not train:
            continue
        model = fit(train)
        for h in juges[source]:
            ch = [{**c, "p": c["p"]} for c in src_cells if c["h"] == h]
            tr_h = [c for c in ch if c["t"] < year]
            if not tr_h:
                continue
            errs = T4.competitor_errors(ch, year) if with_competitors else None
            last = {}
            for r in sorted(tr_h, key=lambda r: r["t"]):
                last[r["unite"]] = r
            tmean: dict = {}
            for r in tr_h:
                tmean.setdefault(r["type"], []).append(r["p"])
            # v20 1 and 3: a future target carries the composition of its own entry session (xs), never its last cell's;
            # every target is read « composition absente » when no training cell of the source has one
            tgt = {c["unite"]: c for c in ch if c["t"] == year} if with_competitors else {
                u: {**r, "t": year, "p": None, "x": (xs or {}).get((source, u, year))} for u, r in last.items()}
            tgt = {c["unite"]: c for c in sans_x(list(tgt.values()), train)}
            for u, cell in sorted(tgt.items()):
                if u not in last:
                    continue
                m, v = law(model, cell, (year, h), bruit=True, s2_cible=last[u]["s2"])
                draws = expit100(rng.normal(m, math.sqrt(v), N_TIRAGES))
                row = {"source": source, "h": h, "unite": u, "etab": cell["etab"], "type": cell["type"],
                       "y": cell["p"] if with_competitors else None, "modele": draws}
                if with_competitors:
                    e1 = errs["C1"].get(cell["type"], errs["C1"]["*"])
                    e2 = errs["C2"].get(cell["type"], errs["C2"]["*"])
                    row["C1"] = T4.kernel_draws(last[u]["p"], e1, rng)
                    row["C2"] = T4.kernel_draws(float(np.mean(tmean[cell["type"]])), e2, rng)
                out.append(row)
    return out


def edm(emploi_cells: list[dict]) -> dict:
    """v16 5: the MDE on the 2022 transition, for this model, before any target law."""
    T4 = _t4()
    tg = {s: RETRO[0][s] - 1 for s in HORIZONS}
    rows_ = predict(emploi_cells, tg, GRAINE)
    g = T4.gains(T4.score_rows(rows_), GRAINE)
    et = g["C1"]["et"]
    v = T4.EDM_FACTEUR * et
    return {"version": VERSION, "transition": tg, "cellules": g["cellules"], "etablissements": g["etablissements"],
            "et_gain_C1": et, "edm": round(v, 4), "non_concluant": v > T4.EDM_MAX}


def essai(emploi_cells: list[dict], e1_cells: list[dict], edm_res: dict, links: dict | None = None) -> dict:
    """v16 5: the two retrospective years (v15's verdict) + the gate's year (gain > 0 at the 5 % one-sided level against C1 on
    promotion 2023) + E1 base at 30 months on promotion 2023 (v17 2.4). Run once."""
    T4 = _t4()
    ans = []
    for yr in RETRO:
        tg = {s: yr[s] for s in HORIZONS}
        rows_ = predict(emploi_cells, tg, GRAINE)
        sc = T4.score_rows(rows_)
        ans.append({"annee": yr["annee"], "visees": tg, **T4.gains(sc, GRAINE), "detail": T4.detail(sc),
                    "rangs": T4.rangs(rows_, links or {})})
    if edm_res["non_concluant"]:
        verdict = "non concluant"
    elif all(a["reussie"] for a in ans):
        verdict = "réussi"
    else:
        verdict = "raté"
    porte = ans[0]["C1"]["p5"] > 0
    e1 = predict(e1_cells, {"insersup": E1_JUGE["promo"]}, GRAINE, juges={"insersup": (E1_JUGE["h"],)})
    e1g = T4.gains(T4.score_rows(e1), GRAINE) if e1 else None
    return {"version": VERSION, "statut": "exploratoire", "edm": edm_res["edm"], "annees": ans, "verdict": verdict,
            "porte_t4": {"promotion": RETRO[0]["insersup"], "gain_C1": ans[0]["C1"]["gain"], "p5": ans[0]["C1"]["p5"],
                         "reussie": bool(porte)},
            "e1_base_30": {"promotion": E1_JUGE["promo"], "h": E1_JUGE["h"], **(e1g or {"cellules": 0})}}


def previsions(emploi_cells: list[dict], xs: dict | None = None) -> dict:
    """v16 5 and v20 3: the frozen laws of promotion 2025, the training cells with their composition, each target with the
    composition of its own entry session (`xs`, centred like the classes' model)."""
    rows_ = predict(emploi_cells, CONF, GRAINE, with_competitors=False, xs=xs)
    out = [{"source": r["source"], "h": r["h"], "unite": r["unite"], "etab": r["etab"], "type": r["type"],
            "q": [round(float(x), 3) for x in np.percentile(r["modele"], QUANTILES)]} for r in rows_]
    return {"version": VERSION, "visees": CONF, "graine": GRAINE, "quantiles": list(QUANTILES), "cellules": out}


def empreinte_cellules(all_cells: list[dict]) -> str:
    rows_ = sorted((c["source"], c["unite"], c["t"], c["h"], round(c["p"], 4), c["n"]) for c in all_cells
                   if c["t"] < CONF[c["source"]])
    return hashlib.sha256(json.dumps(rows_, ensure_ascii=False).encode()).hexdigest()


# ------------------------------------------------------------------------------------------------------- the socle
def socle_inputs(con, src: Path) -> dict | None:
    from suptracker import robustesse_socle as S
    inp = S.inputs(con, {}, Path(src))
    if not inp or "forms" not in inp:
        return None
    by: dict = {}
    for r in inp["ins"]:
        by.setdefault((r["pid"], r["type"]), []).append(r)
    inp["ins_by"] = by
    return inp


def master_weights(con, session: str | None = None) -> dict:
    """v17 2.7: {(Paysage id, discipline, normalised title): MonMaster admits of the latest session}; `session` reads another one
    (v50 6.1: the profiles of v19 were written on 11 December 2026 with session 2025, the latest then)."""
    from suptracker import licence_master as LM
    from suptracker import passerelles as PA
    s = session or PA.latest_session(con)
    out = {}
    for pid, disc, mention, acc in con.execute("""SELECT id_paysage, discipline, mention, sum(n_accept) FROM core.monmaster
                                                 WHERE session = ? GROUP BY 1, 2, 3""", [s]).fetchall():
        if pid and disc and mention and acc:
            out[(pid, disc, LM.key(mention))] = float(acc)
    return out


def weighted_centile(values: list[float], weights: list[float], share: float) -> float:
    """v16 6: the smallest value whose cumulative weight reaches the share."""
    pairs = sorted(zip(values, weights))
    tot = sum(w for _, w in pairs)
    acc = 0.0
    for v, w in pairs:
        acc += w
        if acc >= share * tot - 1e-12:
            return v
    return pairs[-1][0]


def promos_salaire(h: int) -> tuple:
    """v18 1: the salary threshold and profiles read 2020-2022 at 12 and 18 months (2019 is « nd » there), else 2019-2021."""
    return PROMOS_SALAIRE_COURT if h in H_SALAIRE_COURT else PROMOS_PROFILS


def thresholds(r: dict, annual: dict) -> dict:
    """v17 2.5 and v18 1: {(type, h): middle of the three national medians in 2021 euros}."""
    out: dict = {}
    nat: dict = {}
    for d in r["insersup"]:
        if d["pid"] != "all" or d["diplome"] != "all" or d["sect"] != "all":
            continue
        for h in HORIZONS["insersup"]:
            if d["t"] not in promos_salaire(h):
                continue
            q2 = d.get(f"salaire_q2_{h}")
            v = en_2021(q2, d["t"], annual) if q2 else None
            if v:
                nat.setdefault((d["type"], h), []).append(v)
    for k, v in nat.items():
        if len(v) == len(promos_salaire(k[1])):
            out[k] = sorted(v)[1]
    for typ, sub in SEUIL_SUBSTITUT.items():
        for h in HORIZONS["insersup"]:
            if (typ, h) not in out and (sub, h) in out:
                out[(typ, h)] = out[(sub, h)]
    return out


def _mix(parts_l, parts_m, s, c):
    """v16 3: p_pours x masters + (1 - p_pours) x L3 leavers; masters absent or c unknown = L3 alone."""
    if parts_l is None:
        return None
    if parts_m is None or c is None or s is None or s + c <= 0:
        return parts_l
    return (s * parts_l + c * parts_m) / (s + c)


def observed_units(inp: dict) -> dict:
    """{cod: description of its own cell(s)} for every formation the socle links to its own cell, BTS apart (v16 6)."""
    from suptracker import robustesse_socle as S
    out = {}
    for cod, f in inp["forms"].items():
        c = S.formation_cell(cod, f, inp)
        if not c.get("lien") or c.get("raison") or c.get("e1") is None:
            continue
        if f["fili"] in S.FILI_LICENCE:
            _, disc, pid = inp["links"]["lic"][cod]
            out[cod] = {"kind": "licence", "pid": pid, "disc": disc}
        elif f["fili"] == "BTS":
            out[cod] = {"kind": "bts", "ligne": c.get("ligne")}
        else:
            ln = c.get("ligne") or {}
            out[cod] = {"kind": "but" if f["fili"] == "BUT" else "ecole", "pid": ln.get("pid"), "type": ln.get("type"),
                        "diplome": ln.get("diplome"), "libelle": ln.get("libelle"), "uai": ln.get("uai")}
    return out


def fenetres_v50(r: dict) -> dict:
    """v50 2: every promotion from 2019 on that the warehouse holds (InserSup for E1 and the salary at every horizon, Inserjeunes
    for the BTS); a cell the source does not publish is skipped as before."""
    ins = tuple(sorted({d["t"] for d in r["insersup"] if d["t"] is not None and d["t"] >= PROMO_MIN_V50}))
    ij = tuple(sorted({d["t"] for d in r["inserjeunes"] if d["t"] is not None and d["t"] >= PROMO_MIN_V50}))
    return {"e1": {h: ins for h in H_PROFILS}, "salaire": {h: ins for h in H_PROFILS}, "bts": ij}


def profils(r: dict, inp: dict, annual: dict, mweights: dict, fenetres: dict | None = None) -> dict:
    """v16 6 and v17 2.5, 2.8: frozen profiles per horizon for E1 (points) and the salary ratio, and the BTS scale.
    v50 2: `fenetres` ({"e1": {h: promos}, "salaire": {h: promos}, "bts": promos}) widens the promotions read; the salary
    threshold is never widened (it reads v17/v18's promotions whatever the window)."""
    fen_e1 = (lambda h: fenetres["e1"][h]) if fenetres else (lambda h: PROMOS_PROFILS)
    fen_sal = (lambda h: fenetres["salaire"][h]) if fenetres else promos_salaire
    fen_bts = fenetres["bts"] if fenetres else PROMOS_PROFILS
    seuils = thresholds(r, annual)
    by_line: dict = {}
    for d in r["insersup"]:
        by_line.setdefault((d["pid"], d["type"], d["diplome"], d["libelle"], d["uai"]), []).append(d)
    masters: dict = {}
    from suptracker import licence_master as LM
    from suptracker import passerelles as PA
    from suptracker import success as SU
    disc_of = {}
    for d in r["insersup"]:
        if d["type"] == T_MASTER and d["diplome"] != "all":
            if d["discipli_lib"] not in disc_of:
                disc_of[d["discipli_lib"]] = PA.MASTER_DISCIPLINE.get(SU.fold(d["discipli_lib"] or ""))
            masters.setdefault((d["pid"], disc_of[d["discipli_lib"]]), []).append(d)
    obs = observed_units(inp)
    vals: dict = {}
    vals_s: dict = {}

    def add(key, h, t, e1, ratio, w):
        # v17 2.8 + v19 1: a cell is (unit, promotion) and counts once, however many Parcoursup formations read it; every
        # promotion of the window counts (v16 6); v18 1: E1 and the salary read their own promotions
        if not w:
            return
        if t in fen_e1(h) and e1 is not None:
            vals.setdefault(h, {}).setdefault(key + (t,), (e1, w))
        if t in fen_sal(h) and ratio is not None:
            vals_s.setdefault(h, {}).setdefault(key + (t,), (ratio, w))

    for cod, u in sorted(obs.items()):
        if u["kind"] == "bts":
            continue
        for t in sorted({x for h_ in H_PROFILS for x in (*fen_e1(h_), *fen_sal(h_))}):
            for h in H_PROFILS:
                if u["kind"] == "licence":
                    L = [d for d in r["insersup"] if d["pid"] == u["pid"] and d["type"] == T_LICENCE and d["diplome"] == "all"
                         and d["t"] == t]
                    if len(L) != 1:
                        continue
                    d = L[0]
                    s, c = d.get(f"nb_sortants_{h}"), d.get(f"nb_poursuivants_{h}")
                    el = e1_of(d.get(f"tx_sortants_en_emploi_sal_fr_{h}"), d.get(f"tx_sortants_en_emploi_stable_{h}"),
                               d.get(f"tx_sortants_en_emploi_non_sal_{h}"))
                    if not s:
                        continue
                    rl = _ratio(d, h, t, annual, seuils)
                    me, mr, mw, rw = 0.0, 0.0, 0.0, 0.0
                    for m in masters.get((u["pid"], u["disc"]), ()):
                        if m["t"] != t:
                            continue
                        em = e1_of(m.get(f"tx_sortants_en_emploi_sal_fr_{h}"), m.get(f"tx_sortants_en_emploi_stable_{h}"),
                                   m.get(f"tx_sortants_en_emploi_non_sal_{h}"))
                        n = m.get(f"nb_sortants_{h}")
                        if em is None or not n:
                            continue
                        w = mweights.get((m["pid"], u["disc"], LM.key(m["libelle"])), n)
                        me += w * em; mw += w
                        rm_ = _ratio(m, h, t, annual, seuils)
                        if rm_ is not None:
                            mr += w * rm_; rw += w
                    e1 = _mix(el, me / mw if mw else None, s, c)
                    ra = _mix(rl, mr / rw if rw else None, s, c) if rl is not None else None
                    add(("L", u["pid"], u["disc"]), h, t, e1, ra, s)
                else:
                    ln = by_line.get((u["pid"], u["type"], u["diplome"], u["libelle"], u["uai"])) or []
                    d = [x for x in ln if x["t"] == t]
                    if len(d) != 1:
                        continue
                    d = d[0]
                    e1 = e1_of(d.get(f"tx_sortants_en_emploi_sal_fr_{h}"), d.get(f"tx_sortants_en_emploi_stable_{h}"),
                               d.get(f"tx_sortants_en_emploi_non_sal_{h}"))
                    n = d.get(f"nb_sortants_{h}")
                    if not n:
                        continue
                    add(("U", d["unite"]), h, t, e1, _ratio(d, h, t, annual, seuils), n)
    prof = {}
    for h in H_PROFILS:
        e = list(vals.get(h, {}).values())
        s_ = list(vals_s.get(h, {}).values())
        if not e:
            continue
        prof[str(h)] = {"e1": [round(weighted_centile([a for a, _ in e], [b for _, b in e], c), 4) for c in CENTILES],
                        "salaire": [round(weighted_centile([a for a, _ in s_], [b for _, b in s_], c), 4) for c in CENTILES]
                        if s_ else None, "valeurs": len(e), "valeurs_salaire": len(s_)}
    bts = [d.get("taux_emploi_24") for d in r["inserjeunes"] if d["t"] in fen_bts and d.get("taux_emploi_24") is not None]
    prof_bts = {"e1": [round(weighted_centile(bts, [1.0] * len(bts), c), 4) for c in CENTILES], "valeurs": len(bts), "h": 24}
    return {"version": VERSION, "promotions": list(PROMOS_PROFILS) if not fenetres else
            {str(h): list(fen_e1(h)) for h in H_PROFILS},
            "promotions_salaire": {str(h): list(fen_sal(h)) for h in H_PROFILS},
            **({"promotions_bts": list(fen_bts)} if fenetres else {}),
            "centiles": list(CENTILES), "profils": prof, "bts": prof_bts,
            "seuils_salaire": {f"{t}|{h}": round(v, 2) for (t, h), v in sorted(seuils.items())},
            "ipc": {str(y): round(v, 4) for y, v in sorted(annual.items())}}


def _ratio(d: dict, h: int, t: int, annual: dict, seuils: dict) -> float | None:
    q2 = d.get(f"salaire_q2_{h}")
    s = seuils.get((d["type"], h))
    v = en_2021(q2, t, annual) if q2 else None
    return v / s if v and s else None


# ------------------------------------------------------------------------------------------------- ELECTRE Tri-B
def seuils_electre(b: list[float], q0: float) -> list[tuple[float, float, float]]:
    """v16 6: per profile (q, p, v): v(b^h) = b^h - b^(h-1), v(b^1) = b^2 - b^1; p = min(2q, v/2), q = p/2 when p = v/2."""
    out = []
    for i in range(4):
        v = b[i] - b[i - 1] if i else b[1] - b[0]
        v = max(v, 1e-9)
        p = min(2 * q0, v / 2)
        q = p / 2 if p == v / 2 else q0
        out.append((q, p, v))
    return out


def classe_draws(g, prof: list[list[float]], thr: list[list[tuple]], w: tuple[float, ...], lam: float = LAMBDA,
                 veto: tuple | None = None):
    """v16 6, draw by draw: g = criteria x draws array; returns the class 1..5 of each draw (pessimistic assignment).
    veto (v61 2.3): one bool per criterion, whether its veto applies (None = every criterion, as before v61)."""
    n = g.shape[1]
    veto_on = veto
    cls = np.ones(n, dtype=np.int8)
    done = np.zeros(n, dtype=bool)
    for hgt in range(3, -1, -1):
        C = np.zeros(n)
        veto = np.zeros(n, dtype=bool)
        for j in range(g.shape[0]):
            b = prof[j][hgt]
            q, p, v = thr[j][hgt]
            x = g[j]
            c = np.clip((x - (b - p)) / (p - q), 0.0, 1.0)
            c[x >= b - q] = 1.0
            C += w[j] * c
            if veto_on is None or veto_on[j]:
                veto |= x < b - v
        ok = (C >= lam - 1e-12) & ~veto & ~done
        cls[ok] = hgt + 2
        done |= ok
    return cls


def stored(root: Path | None = None) -> dict:
    """What the method page reads: each file only when its digest is published (EDM, profiles, forecasts) or, for the result and
    the classes, when present."""
    root = root or Path(__file__).resolve().parent.parent

    def load(rel, dg):
        p = root / rel
        if not p.exists() or (dg is not None and hashlib.sha256(p.read_bytes()).hexdigest() != dg):
            return None
        return json.loads(p.read_text(encoding="utf-8"))
    prof = load(PROFILS_JSON, EMPREINTE_PROFILS) if EMPREINTE_PROFILS else None
    e = load(EDM_JSON, EMPREINTE_EDM) if EMPREINTE_EDM else None
    return {"profils": prof, "edm": e, "resultat": load(RESULTAT_JSON, None) if e else None,
            "previsions": {"visees": CONF, "empreinte": EMPREINTE_PREVISIONS} if EMPREINTE_PREVISIONS else None,
            "classes": (load(CLASSES_JSON, None) or load(CLASSES_RESUME_JSON, EMPREINTE_CLASSES_RESUME)) if prof else None,
            "t3_fautif": load(T3_FAUTIF_JSON, EMPREINTE_T3_FAUTIF),
            "t3_v46": load(T3_V46_JSON, EMPREINTE_T3_V46) if EMPREINTE_T3_V46 else None,
            "porte_v50": (load(PORTE_V50_JSON, EMPREINTE_PORTE_V50) or load(PORTE_V50_RESUME_JSON, EMPREINTE_PORTE_V50_RESUME)) if EMPREINTE_PORTE_V50 else None,
            "porte_v61": (load(PORTE_V61_JSON, EMPREINTE_PORTE_V61) or load(PORTE_V61_RESUME_JSON, EMPREINTE_PORTE_V61_RESUME)) if EMPREINTE_PORTE_V61 else None}


# ----------------------------------------------------------------------------------------------- classes (v16 6)
FILI_SANS_SOURCE_TYPE = {"Licence": T_LICENCE, "Licence_Las": T_LICENCE, "BUT": T_BUT}
CONFIANCE_H = {30: "élevée", 24: "moyenne", 18: "moyenne", 12: "réduite"}


def _bac_n(title: str | None) -> int | None:
    from suptracker import robustesse_socle as S
    return S.bac_n(title)


def unit_specs(cells_: list[dict]) -> dict:
    """{unite: spec (type, disc, etab, region, x, unite, source)} from a unit's latest cell."""
    out = {}
    for c in cells_:
        out[c["unite"]] = {k: c[k] for k in ("type", "disc", "etab", "region", "x", "unite", "source")}
    return out


def composition_map(cells_: list[dict]) -> dict:
    """v21 1: {(source, unite, promotion): x} of the model cells (x may be None)."""
    return {(c["source"], c["unite"], c["t"]): c.get("x") for c in cells_}


def spec_at(sp: dict, t: int, xmap: dict) -> dict:
    """v21 1: a unit's spec read at promotion t carries THAT promotion's composition (none = « composition absente »); a
    type-level spec (no unit) is returned unchanged."""
    if not sp.get("unite"):
        return sp
    return {**sp, "x": xmap.get((sp.get("source"), sp["unite"], t))}


def remplacement_salaire(sp_type: dict, sp_own: dict | None) -> dict:
    """v26 1: the type-level spec of the salary replacement law with the line's discipline and region only (no establishment,
    unit, composition or figure); without a line, the type-level spec unchanged."""
    if not sp_own:
        return sp_type
    return {**sp_type, "disc": sp_own.get("disc"), "region": sp_own.get("region"), "etab": None, "x": None, "unite": None}


def groupe_adoption(etab: str) -> int:
    """v26 1: the group of a cell = the first byte of the SHA-256 of its establishment key, modulo 5."""
    return hashlib.sha256(str(etab).encode()).digest()[0] % ADOPTION_GROUPES


def adoption_salaire(cells_sal: list[dict], lam: float) -> dict:
    """v26 1: 5 groups by establishment; the fixed part refitted on four (ridge at the fitted model's lambda), the type x
    promotion shock = the four groups' mean residual (0 if none); per held-out cell the log-salary error of (a) type and horizon
    alone, (b) with the discipline and the region; (b) adopted only if its mean absolute error is strictly smaller."""
    ys = np.array([c["y"] for c in cells_sal])
    err: dict = {"a": [], "b": []}
    grp = [groupe_adoption(c["etab"]) for c in cells_sal]
    for g in range(ADOPTION_GROUPES):
        tr = [i for i, x in enumerate(grp) if x != g]
        te = [i for i, x in enumerate(grp) if x == g]
        if not tr or not te:
            continue
        sub = [cells_sal[i] for i in tr]
        lv = _levels(sub)
        A, b = _normal_eq(sub, lv, ys[tr])
        beta = _solve(A, b, lv["pen"], lam)
        by: dict = {}
        for c, y in zip(sub, ys[tr]):
            by.setdefault((c["type"], c["t"]), []).append(float(y) - _xb(c, lv, beta))
        xi = {k: float(np.mean(v)) for k, v in by.items()}
        for i in te:
            c = cells_sal[i]
            base = {"type": c["type"], "h": c["h"], "t": c["t"], "x": None, "unite": None, "etab": None}
            d = xi.get((c["type"], c["t"]), 0.0)
            err["a"].append(abs(_xb({**base, "disc": None, "region": None}, lv, beta) + d - ys[i]))
            err["b"].append(abs(_xb({**base, "disc": c["disc"], "region": c["region"]}, lv, beta) + d - ys[i]))
    ea = float(np.mean(err["a"])) if err["a"] else None
    eb = float(np.mean(err["b"])) if err["b"] else None
    ok = bool(ea is not None and eb is not None and eb < ea)       # strictly smaller, never on a tie
    return {"cellules": len(err["a"]), "groupes": ADOPTION_GROUPES, "erreur_type": None if ea is None else round(ea, 5),
            "erreur_discipline_region": None if eb is None else round(eb, 5), "adoptee": ok, "loi": "b" if ok else "a"}


def types_salaire(cells_sal: list[dict], conv: int) -> set:
    """v21 2 (v17 2.6): the types with a salary cell at a convertible promotion (at most `conv`)."""
    return {c["type"] for c in cells_sal if c["t"] <= conv}


def sal_publie(hz_sal: dict, unite: str | None, h: int, t: int) -> bool:
    """v21 3: a formation's salary counts as published only at the horizon AND the promotion read."""
    return t in (hz_sal.get(unite or "", {}).get(h) or [])


def unit_horizons(cells_: list[dict]) -> dict:
    """{unite: {h: [promotions publishing it]}}."""
    out: dict = {}
    for c in cells_:
        out.setdefault(c["unite"], {}).setdefault(c["h"], []).append(c["t"])
    return out


def pick(hz: dict, order: tuple) -> tuple[int, int] | None:
    """v17 2.6: the horizon first, then the latest promotion publishing it."""
    for h in order:
        if hz.get(h):
            return h, max(hz[h])
    return None


def bts_tag(ligne: dict) -> str:
    """v19 2 (v17 2.10): the BTS type a formation's predictive law reads: its linked InserJeunes cell's own type (« cfa » for an
    apprenticeship line, else « lycee »); no linked cell = « lycee »."""
    return "cfa" if (ligne or {}).get("source") == "apprentissage" else "lycee"


def formation_laws(inp: dict, r: dict, models: dict, seuils: dict, annual: dict, mweights: dict, ech: dict,
                   n: int = N_TIRAGES, seed: int = GRAINE, loi_salaire: str = "a", v61: bool = False) -> dict:
    """{cod: {"src", "h", ... "e1": draws, "sal": draws|None, "e1_pub", "sal_pub", "pred_e1", "pred_sal", "alt24"}} (v16 6).
    v61 = the rules of pre-registration v61: a salary only from the formation's own published one or from the same type and
    level (at least 5 published salaries), never drawn nor from another type, its veto only when published; a business-school
    bachelor (bac + 3 / + 4) also read on the following diploma (key "suite", or as its only reading when it has no own cell).
    Every draw the v61 rules discard is still drawn, and the « suite » readings use their own stream: the records shared with
    the control run (same inputs, v61 False) read the same draws."""
    from suptracker import licence_master as LM
    from suptracker import robustesse_socle as S
    rng = np.random.default_rng(seed)
    me1, msal, mij = models["e1"], models["salaire"], models["e1_ij"]
    spec = {**unit_specs(models["cells_e1"]), **unit_specs(models["cells_sal"])}
    hz = unit_horizons(models["cells_e1"])
    hz_sal = unit_horizons(models["cells_sal"])
    conv = max([y - MESURE_DECALAGE for y in annual if y - MESURE_DECALAGE >= 2000] or [0])
    by_line = {}
    for d in r["insersup"]:
        by_line.setdefault((d["pid"], d["type"], d["diplome"], d["libelle"], d["uai"]), []).append(d)
    ij_units: dict = {}
    for d in r["inserjeunes"]:
        ij_units.setdefault((d["tag"], d["uai"], d["libelle_formation"]), set()).add(d["unite"])
    masters: dict = {}
    from suptracker import passerelles as PA
    from suptracker import success as SU
    for d in r["insersup"]:
        if d["type"] == T_MASTER and d["diplome"] != "all":
            # v25: every promotion of a master unit is kept (its fallback weight is read at the promotion classified)
            masters.setdefault((d["pid"], PA.MASTER_DISCIPLINE.get(SU.fold(d["discipli_lib"] or ""))), {}).setdefault(
                d["unite"], {})[d["t"]] = d
    type_last = {}
    for c in models["cells_e1"]:
        k = (c["type"], c["h"])
        type_last[k] = max(type_last.get(k, 0), c["t"])

    xmap = composition_map(models["cells_e1"] + models["cells_sal"])
    sal_types = types_salaire(models["cells_sal"], conv)

    sal_count = sal_counts(models["cells_sal"], conv)

    def draws_of(model, sp, t, h, *, logscale=False, gen=None):
        sp = spec_at(sp, t, xmap)
        m, v = law(model, sp, (t, h), shock="connu" if (sp["type"], t) in model["xi"] else "futur")
        z = (gen or rng).normal(m, math.sqrt(v), n)
        return z if logscale else expit100(z)

    def sal_ratio(sp, t, h, typ_seuil, gen=None):
        tt = min(t, conv)
        s = seuils.get((typ_seuil, h))
        if s is None:
            return None, False
        pub = sal_publie(hz_sal, sp.get("unite"), h, tt)
        autre_type = sp["type"] not in sal_types
        if autre_type:
            sp = {"type": T_LP, "disc": None, "etab": None, "region": sp.get("region"), "x": None, "unite": None}
            pub = False
        z = draws_of(msal, sp, tt, h, logscale=True, gen=gen)
        if v61 and not pub and (autre_type or sal_count.get((sp["type"], h), 0) < V61_MIN_SALAIRES):
            # v61 2.1-2.2: no salary from another type, nor from a type with fewer than 5 published salaries at this horizon
            return None, False
        return np.exp(z) * annual[IPC_ANNEE_EUROS] / annual[tt + MESURE_DECALAGE] / s, pub

    def predictive(typ, source_model, h, region=None, sp_own=None, gen=None):
        sp = {"type": typ, "disc": None, "etab": None, "region": region, "x": None, "unite": None}
        t = type_last.get((typ, h))
        if t is None:
            return None
        e = draws_of(source_model, sp, t, h, gen=gen)
        # v26 1: the salary replacement law of a formation with its own cell reads its line's discipline and region (never its
        # establishment, unit effect, composition or figures) when the adoption test kept that law
        sp_s = remplacement_salaire(sp, sp_own) if loi_salaire == "b" else sp
        sal, _ = (None, False) if source_model is mij else sal_ratio(sp_s, t, h, typ, gen=gen)
        return {"e1": e, "sal": sal, "t": t}

    out = {}
    for cod in sorted(inp["forms"]):
        f = inp["forms"][cod]
        fili = f["fili"]
        c = S.formation_cell(cod, f, inp)
        own = c.get("lien") and not c.get("raison") and c.get("e1") is not None
        rec = {"fili": fili, "admis": f.get("admis") or 0}
        if fili == "BTS":
            ln = (c.get("ligne") or {}) if own else {}
            tag = bts_tag(ln)
            pr = predictive(f"BTS {tag}", mij, 24)
            rec.update(echelle="bts", h=24, pred_e1=pr["e1"] if pr else None, type_predictif=f"BTS {tag}")
            units = set()
            if own:
                units = ij_units.get((tag, ln.get("uai"), ln.get("libelle")), set())
            if len(units) == 1:
                u = next(iter(units))
                sp = spec[u]
                hh = hz.get(u, {})
                t = max(hh[24]) if hh.get(24) else max(t for ts in hh.values() for t in ts)
                # v23 1: published only when the promotion read publishes its 24-month rate; extrapolated = not published
                rec.update(src=1, e1=draws_of(mij, sp, t, 24), e1_pub=bts_pub(hh, t), t=t, confiance="moyenne",
                           lu_par_modele=not bts_pub(hh, t))
            elif pr:
                rec.update(src=2, e1=pr["e1"], e1_pub=False, t=pr["t"], confiance="réduite")
            out[cod] = rec
            continue
        if own and fili in S.FILI_LICENCE:
            _, disc, pid = inp["links"]["lic"][cod]
            L = [d for d in r["insersup"] if d["pid"] == pid and d["type"] == T_LICENCE and d["diplome"] == "all"]
            us = sorted({d["unite"] for d in L})
            if len(us) == 1 and us[0] in hz:
                u = us[0]
                hp = pick(hz[u], H_LECTURE)
                if hp:
                    def licence_at(t, h):
                        row = [d for d in L if d["t"] == t]
                        s_, c_ = ((row[0].get(f"nb_sortants_{h}"), row[0].get(f"nb_poursuivants_{h}")) if len(row) == 1
                                  else (None, None))
                        eL = draws_of(me1, spec[u], t, h)
                        rL, pubL = sal_ratio(spec[u], t, h, T_LICENCE)
                        me, mr, mw, mrw = 0.0, 0.0, 0.0, 0.0
                        for mu, mrows in sorted(masters.get((pid, disc), {}).items()):
                            if mu not in spec:
                                continue
                            w = master_weight(mweights, pid, disc, mrows, t, h)
                            me = me + w * draws_of(me1, spec[mu], t, h)
                            mw += w
                            rr, _ = sal_ratio(spec[mu], t, h, T_MASTER)
                            if rr is not None:
                                mr = mr + w * rr
                                mrw += w
                        e1 = _mix(eL, me / mw if mw else None, s_, c_)
                        sal = _mix(rL, mr / mrw if mrw else None, s_, c_) if rL is not None else None
                        return e1, sal, pubL
                    h, t = hp
                    e1, sal, pubL = licence_at(t, h)
                    pr = predictive(T_LICENCE, me1, h, sp_own=spec[u])   # v23 2: at the classified horizon (v26 1)
                    rec.update(src=1, echelle=str(h), h=h, t=t, e1=e1, e1_pub=True, sal=sal, sal_pub=pubL,
                               confiance=CONFIANCE_H[h], pred_e1=pr["e1"] if pr else None, pred_sal=pr["sal"] if pr else None)
                    if h == 30 and hz[u].get(24):
                        a_e1, a_sal, a_pub = licence_at(max(hz[u][24]), 24)
                        rec["alt24"] = alt_entry(a_e1, a_sal, predictive(T_LICENCE, me1, 24, sp_own=spec[u]), a_pub)
                    out[cod] = rec
                    continue
        if own and fili not in S.FILI_LICENCE:
            ln = c.get("ligne") or {}
            ds = by_line.get((ln.get("pid"), ln.get("type"), ln.get("diplome"), ln.get("libelle"), ln.get("uai"))) or []
            us = sorted({d["unite"] for d in ds})
            if len(us) == 1 and us[0] in hz:
                u = us[0]
                hp = pick(hz[u], H_BUT if fili == "BUT" else H_LECTURE)
                if hp:
                    h, t = hp
                    typ = spec[u]["type"]
                    e1 = draws_of(me1, spec[u], t, h)
                    sal, pub = sal_ratio(spec[u], t, h, typ)
                    pr = predictive(typ, me1, h, sp_own=spec[u])   # v23 2: at the classified horizon (v26 1)
                    rec.update(src=1, echelle=str(h), h=h, t=t, e1=e1, e1_pub=True, sal=sal, sal_pub=pub,
                               confiance=CONFIANCE_H[h], provisoire=fili == "BUT",
                               pred_e1=pr["e1"] if pr else None, pred_sal=pr["sal"] if pr else None)
                    if h == 30 and hz[u].get(24):
                        t24 = max(hz[u][24])
                        a_sal, a_pub = sal_ratio(spec[u], t24, 24, typ)
                        rec["alt24"] = alt_entry(draws_of(me1, spec[u], t24, 24), a_sal,
                                                 predictive(typ, me1, 24, sp_own=spec[u]), a_pub)
                    out[cod] = rec
                    continue
        # source 2: a covered type without its own cell
        typ = FILI_SANS_SOURCE_TYPE.get(fili)
        if typ is None and fili in S.FILI_ECOLE:
            ts = ECOLE_TYPES.get((S.FILI_ECOLE[fili], _bac_n(f.get("titre"))))
            typ = ts[0] if ts else None
        if typ is not None:
            h = 18 if typ == T_BUT else 30
            pr = predictive(typ, me1, h)
            if pr:
                rec.update(src=2, echelle=str(h), h=h, t=pr["t"], e1=pr["e1"], e1_pub=False, sal=pr["sal"], sal_pub=False,
                           confiance="réduite", pred_e1=pr["e1"], pred_sal=pr["sal"], provisoire=typ == T_BUT)
                out[cod] = rec
                continue
        # source 3: the ladder's level E, else D (v16 6, v17 2.9), else C as the last resort (v22 1)
        e = ech.get(cod) or ech.get(str(cod))
        if e and e.get("niveau") in ECHELLE_LUE and e.get("bas") is not None and e.get("haut") is not None:
            centre, sd = echelle_loi(e)
            rec.update(src=3, niveau=e["niveau"], echelle="30", h=30, e1=np.clip(rng.normal(centre, sd, n), 0, 100),
                       e1_pub=False, sal=None, sal_pub=False, confiance=ECHELLE_LUE[e["niveau"]])
        else:
            rec.update(src=None, raison="aucune source")
        out[cod] = rec
    if not v61:
        return out
    # v61 3: a business-school bachelor is also read « sous condition de poursuite d'études », on its school's bac + 5 grade master
    # cell, else on France's bac + 5 grade master type law at 30 months; its own stream, so the shared records keep their draws
    gen = np.random.default_rng([seed, V61_FLUX_SUITE])
    t5 = ECOLE_TYPES[("commerce", 5)][0]
    for cod in sorted(out):
        rec = out[cod]
        rec["v61"] = True
        f = inp["forms"][cod]
        if not est_bachelor_commerce(f.get("fili"), f.get("titre")):
            continue
        suite = {"fili": rec["fili"], "admis": rec["admis"], "v61": True, "condition": "poursuite", "e1_pub": False,
                 "sal_pub": False, "confiance": "réduite", "echelle": "30", "h": 30}
        c5 = cellule_bac5_master(cod, inp)
        u = None
        if c5:
            ln = c5.get("ligne") or {}
            ds = by_line.get((ln.get("pid"), ln.get("type"), ln.get("diplome"), ln.get("libelle"), ln.get("uai"))) or []
            us = sorted({d["unite"] for d in ds})
            u = us[0] if len(us) == 1 and us[0] in hz else None
        hp = pick(hz[u], H_LECTURE) if u else None
        if hp:
            h, t = hp
            sal, _ = sal_ratio(spec[u], t, h, spec[u]["type"], gen=gen)
            suite.update(src=2, lecture="ecole_bac5", echelle=str(h), h=h, t=t, e1=draws_of(me1, spec[u], t, h, gen=gen),
                         sal=sal)
        else:
            pr = predictive(t5, me1, 30, gen=gen)
            if not pr:
                continue
            suite.update(src=2, lecture="national_bac5", t=pr["t"], e1=pr["e1"], sal=pr["sal"])
        suite.update(pred_e1=suite["e1"], pred_sal=suite["sal"])
        if rec.get("src") == 1:
            rec["suite"] = suite                       # v61 3.3-3.5: the own reading counts, the « suite » is published beside it
        else:
            out[cod] = suite                           # v61 3.5: no own reading, the « suite » is the formation's reading
    return out


V61_MIN_SALAIRES = 5        # v61 2.1: a type's model law gives a salary only with at least 5 published salaries at the horizon
V61_FLUX_SUITE = 61         # v61 3: the « suite » readings' own random stream ([seed, 61])
GRAINE_V61 = 2030           # v61 5.4: the T3 of v61
DOC61 = "docs/robustesse/preenregistrement-v61.md"
PORTE_V61_JSON = "docs/robustesse/porte-v61.json"
EMPREINTE_PORTE_V61: str | None = "7a8a89fc936effe910b2836c8a8d4727b11a8252238a6ae23174db6bd51cefdd"
# v61's first run (18 December 2026) capped classement B by an unpublished salary's uncertainty, against v61 2.4 (Codex, PR #251):
# kept published apart, never read as the result
PORTE_V61_FAUTIF_JSON = "docs/robustesse/porte-v61-code-fautif.json"
EMPREINTE_PORTE_V61_FAUTIF = "86501fc1aeb4dd09ae0b54983c93b3b8ceb6ea61132bedeeb4366c69d54a2e64"
# the T3 code then kept a published salary it withdrew without a replacement law (Codex, PR #251); fixed and the run redone
# once: byte-identical result (no real formation was concerned). That run still read 21 business-school bachelors nationally,
# their school having both bac + 5 cells, instead of the school's grade master cell (v61 3.2, Codex, PR #251): kept apart too
PORTE_V61_FAUTIF2_JSON = "docs/robustesse/porte-v61-code-fautif-2.json"
EMPREINTE_PORTE_V61_FAUTIF2 = "5cf3745e86a5e33cd1524f1dac57302619481d34cd550eeb4a4792bd35be7d7b"


def sal_counts(cells_sal: list[dict], conv: int) -> dict:
    """v61 2.1: {(type, horizon): number of distinct units publishing a salary at a convertible promotion}."""
    units: dict = {}
    for c in cells_sal:
        if c["t"] <= conv:
            units.setdefault((c["type"], c["h"]), set()).add(c["unite"])
    return {k: len(v) for k, v in units.items()}


def est_bachelor_commerce(fili: str | None, titre: str | None) -> bool:
    """v61 3.1: a « Ecole de Commerce » formation whose title says « Bac + 3 » or « Bac + 4 »."""
    from suptracker import robustesse_socle as S
    return fili == "Ecole de Commerce" and S.bac_n(titre) in (3, 4)


def cellule_bac5_master(cod: str, inp: dict) -> dict | None:
    """v61 3.2: the school's own « Diplôme visé niveau bac + 5 grade master » cell (version 4's school link), never its plain
    bac + 5 one (Codex, PR #251); None = read on the national grade master law."""
    from suptracker import robustesse_socle as S
    pid = inp["links"]["ecole"].get(cod)
    if not pid:
        return None
    ce = S.cell_e1(S._ins(inp, pid, ECOLE_TYPES[("commerce", 5)][0], True))
    if not ce or "raison" in ce or ce.get("e1") is None:
        return None
    return ce


def titre_bac5(titre: str | None) -> str:
    """v61 3.2: the same title at bac + 5, to find the school's own bac + 5 grade master cell (version 4's school match)."""
    return re.sub(r"(?i)bac\s*\+\s*[34]", "Bac + 5", titre or "")


# v16 6, v17 2.9, v22 1: the ladder levels the chain reads when it has no own cell and no covered type, with their confidence
# (A is never read here: a formation with its own figure has its cell; C comes last only because E and D are read first by
# the ladder itself, one level per formation).
ECHELLE_LUE = {"E": "réduite", "D": "faible", "C": "réduite"}


def master_weight(mweights: dict, pid, disc, mrows: dict, t: int, h: int) -> float:
    """v16, v25: a licence's master weighs its MonMaster admits, else its leavers at horizon h of the promotion t classified
    (as in the profiles), else 1. mrows = {promotion: InserSup row} of that master unit; the label is the latest row's."""
    from suptracker import licence_master as LM
    lib = mrows[max(mrows)]["libelle"]
    return mweights.get((pid, disc, LM.key(lib))) or (mrows.get(t) or {}).get(f"nb_sortants_{h}") or 1.0


def bts_pub(hh: dict, t: int) -> bool:
    """v23 1: a BTS's 24-month criterion is published only when its promotion read t publishes the 24-month rate."""
    return t in (hh.get(24) or [])


def alt_entry(e1, sal, pr, sal_pub: bool = False) -> dict:
    """v17 2.10, v23 2, v24 1: the 24-month alternative with its own salary status and 24-month replacement laws."""
    return {"e1": e1, "sal": sal, "sal_pub": bool(sal_pub and sal is not None),
            "pred_e1": pr["e1"] if pr else None, "pred_sal": pr["sal"] if pr else None}


def echelle_loi(e: dict) -> tuple[float, float]:
    """v16 6, v17 2.9, v18 2: a ladder figure's normal law: centre = middle of [bas, haut] (= its figure wherever it has one),
    sd = half-width / 1.645."""
    return (e["haut"] + e["bas"]) / 2.0, ((e["haut"] - e["bas"]) / 2.0) / DEMI_LARGEUR_Z


def cap_needed(draws, b: list[float]) -> bool:
    """v16 6: a non-published criterion caps the class at « dans la moyenne » when its sd exceeds (b4 - b1) / 3."""
    return bool(draws is not None and float(np.std(draws)) > (b[3] - b[0]) / 3.0)


def classify(rec: dict, prof: dict, sd_sal: float, rng, k: int | None = None, w: tuple | None = None,
             facteur: float = 1.0, h_alt: bool = False, sans_sal: bool = False, e1_pred: bool = False, regle: str = "A"):
    """The class of each draw of one formation (v16 6); k = the first k draws (T3); w, facteur, h_alt, sans_sal, e1_pred = the
    T3 perturbations; regle = classement A (v16) or B (v26 2: E1 alone in the concordance, the salary by its veto only, no weight
    to perturb). Returns (classes array, capped)."""
    if rec.get("src") is None:
        return None, False
    sl = slice(0, k)
    if rec["echelle"] == "bts":
        e1 = rec["pred_e1"] if e1_pred and rec.get("pred_e1") is not None else rec["e1"]
        b = prof["bts"]["e1"]
        thr = [seuils_electre(b, Q_E1)]
        g = np.array([e1[sl]])
        cls = classe_draws(g, [b], thr, (1.0,))
        cap = (e1_pred or not rec["e1_pub"]) and cap_needed(e1, b)
        return (np.minimum(cls, CLASSE_PLAFOND) if cap else cls), cap
    ech = rec["echelle"]
    e1, sal = rec["e1"], rec.get("sal")
    pub_e1, pub_sal = rec["e1_pub"], rec.get("sal_pub", False)
    pred_e1, pred_sal = rec.get("pred_e1"), rec.get("pred_sal")
    if h_alt and rec.get("alt24"):
        ech = "24"
        # v24: the alternative's own salary and status; none at 24 months = the N(1, sd) law below, never the 30-month draws
        e1, sal, pub_sal = rec["alt24"]["e1"], rec["alt24"]["sal"], rec["alt24"].get("sal_pub", False)
        # v23 2: the replacements of the 24-month alternative are the 24-month laws
        pred_e1, pred_sal = rec["alt24"].get("pred_e1"), rec["alt24"].get("pred_sal")
    v61 = rec.get("v61")
    if e1_pred and pred_e1 is not None:
        e1, pub_e1 = pred_e1, False
        if pred_sal is not None or v61:
            # v61 2.1-2.2: a withdrawn salary without a replacement law leaves no salary (E1 alone), never the withdrawn one
            # (Codex, PR #251)
            sal, pub_sal = pred_sal, False
    if sans_sal:
        # v17 2.10: the salary is replaced by its predictive law; a type without one already reads the N(1, sd) law (v16 6);
        # v61: without one, no salary at all (E1 alone)
        sal, pub_sal = (pred_sal if (pred_sal is not None or v61) else sal), False
    p = prof["profils"].get(ech)
    if p is None or p.get("salaire") is None:
        return None, False
    if sal is None and v61:
        # v61 2.1-2.5: no salary at all (never a drawn one) = classed on the stable employment alone, A and B alike
        be = p["e1"]
        cls = classe_draws(np.array([e1[sl]]), [be], [seuils_electre(be, Q_E1)], (1.0,))
        cap = not pub_e1 and cap_needed(e1, be)
        return (np.minimum(cls, CLASSE_PLAFOND) if cap else cls), cap
    if sal is None:
        sal = rng.normal(1.0, sd_sal, len(e1))
        pub_sal = False
    sal = sal / facteur
    be, bs = p["e1"], p["salaire"]
    thr = [seuils_electre(be, Q_E1), seuils_electre(bs, Q_SAL)]
    g = np.array([e1[sl], sal[sl]])
    # v61 2.3: the salary's veto applies only to the formation's own published salary
    cls = classe_draws(g, [be, bs], thr, POIDS_B if regle == "B" else (w or POIDS),
                       veto=(True, bool(pub_sal)) if rec.get("v61") else None)
    # v61 2.4 (Codex, PR #251): without a published salary, classement B reads the stable employment alone, so neither the
    # salary's veto nor its uncertainty (the cap) touches it
    sal_cap = not pub_sal and cap_needed(sal, bs) and not (rec.get("v61") and regle == "B")
    cap = (not pub_e1 and cap_needed(e1, be)) or sal_cap
    return (np.minimum(cls, CLASSE_PLAFOND) if cap else cls), cap


def probable(cls) -> int:
    """The most probable class (a tie goes to the higher one: v3's rule)."""
    cnt = np.bincount(cls, minlength=6)[1:]
    return int(len(cnt) - np.argmax(cnt[::-1]))


def affichee(p: list[float]) -> list[int]:
    """v16 6: one class from 70 %, else the two most probable (classes numbered 1..5)."""
    order = sorted(range(5), key=lambda i: (-p[i], -i))
    if p[order[0]] >= SEUIL_SEUL - 1e-12:
        return [order[0] + 1]
    return sorted([order[0] + 1, order[1] + 1])


def lecture(cls) -> list[int]:
    """v46 1.2: the reading shown, from a formation's draws (v16 6's rule on these draws)."""
    return affichee(list(np.bincount(cls, minlength=6)[1:] / len(cls)))


def ecart_lecture(c: int, lu: list[int]) -> int:
    """v46 1.2: the distance from a class to the nearest class of a reading."""
    return min(abs(c - x) for x in lu)


_G: dict = {}


def _t3_one(i: int) -> tuple:
    """One T3 perturbation (v16 7, v17 2.10), for classements A and B on the SAME perturbation and draws (v26 3):
    (A same class, A two apart, formations, B same class, B two apart, then v46 1.2's reading measure: A stable, A two apart,
    B stable, B two apart)."""
    laws, prof, ref, ref_b = _G["laws"], _G["prof"], _G["ref"], _G["ref_b"]
    ref_l, ref_lb = _G["ref_l"], _G["ref_lb"]
    rng = np.random.default_rng([_G.get("graine", GRAINE), i])
    a = (1 - POIDS[0]) / (POIDS[0] * T3_CV ** 2) - 1          # CV of the largest weight = 25 %
    w = tuple(rng.dirichlet([a * x for x in POIDS]))
    retrait = "inserjeunes" if rng.random() < 0.5 else "salaire"
    facteur = float(rng.uniform(*T3_SEUIL))
    h_alt = bool(rng.random() < 0.5)
    same = deux = tot = same_b = deux_b = stab = deux_l = stab_b = deux_lb = 0
    pf = _G.get("par_formation")
    if pf:
        # v50 3.4: per formation, whether its perturbed class stays in its reading and whether it is two classes away (A, B)
        f_st, f_dx, f_stb, f_dxb = (np.zeros(len(_G["codes"]), dtype=np.uint8) for _ in range(4))
    for j, cod in enumerate(_G["codes"]):
        rec = laws[cod]
        tbl = rec.get("src") == 1 and rng.random() < T3_TABLES
        e1_pred = tbl or (retrait == "inserjeunes" and rec.get("echelle") == "bts" and rec.get("src") == 1)
        kw = dict(k=N_T3_TIRAGES, w=w, facteur=facteur, h_alt=h_alt, sans_sal=retrait == "salaire", e1_pred=e1_pred)
        cls, _ = classify(rec, prof, _G["sd_sal"], None, **kw)
        if cls is None:
            continue
        c = probable(cls)
        cb = probable(classify(rec, prof, _G["sd_sal"], None, regle="B", **kw)[0])
        tot += 1
        same += c == ref[cod]
        deux += abs(c - ref[cod]) >= 2
        same_b += cb == ref_b[cod]
        deux_b += abs(cb - ref_b[cod]) >= 2
        stab += c in ref_l[cod]
        deux_l += ecart_lecture(c, ref_l[cod]) >= 2
        stab_b += cb in ref_lb[cod]
        deux_lb += ecart_lecture(cb, ref_lb[cod]) >= 2
        if pf:
            f_st[j], f_dx[j] = c in ref_l[cod], ecart_lecture(c, ref_l[cod]) >= 2
            f_stb[j], f_dxb[j] = cb in ref_lb[cod], ecart_lecture(cb, ref_lb[cod]) >= 2
    out = (same / tot, deux / tot, tot, same_b / tot, deux_b / tot,
           stab / tot, deux_l / tot, stab_b / tot, deux_lb / tot)
    return out + ((f_st, f_dx, f_stb, f_dxb),) if pf else out


def t3(laws: dict, prof: dict, sd_sal: float, ref_change: float | None, n: int = N_T3, procs: int = 4,
       graine: int = GRAINE, statut: str = "exploratoire", par_formation: bool = False) -> dict:
    """v16 7: 5,000 perturbations on the formations' first 500 draws (common draws), against the unperturbed most probable class;
    v26 3: classement B on the same perturbations (key "B"), the status said (exploratoire / confirmatoire, seed 2027 / 2028);
    v46 1.2-1.3: the reading measure (key "lecture", for A and in "B") on the same perturbations and draws."""
    import multiprocessing as mp
    ref, ref_b, ref_l, ref_lb = {}, {}, {}, {}
    for cod, rec in laws.items():
        cls, _ = classify(rec, prof, sd_sal, None, k=N_T3_TIRAGES)
        if cls is not None:
            cls_b = classify(rec, prof, sd_sal, None, k=N_T3_TIRAGES, regle="B")[0]
            ref[cod], ref_b[cod] = probable(cls), probable(cls_b)
            ref_l[cod], ref_lb[cod] = lecture(cls), lecture(cls_b)
    _G.update(laws=laws, prof=prof, ref=ref, ref_b=ref_b, ref_l=ref_l, ref_lb=ref_lb, sd_sal=sd_sal, codes=sorted(ref),
              graine=graine, par_formation=par_formation)
    acc = None
    if par_formation:
        # v50 3.4: the per-formation counts are summed as the perturbations arrive (never 5,000 arrays held at once)
        acc = [np.zeros(len(_G["codes"]), dtype=np.int64) for _ in range(4)]
        res = []

        def take(x):
            for a, b in zip(acc, x[9]):
                a += b
            res.append(x[:9])
        if procs > 1:
            with mp.get_context("fork").Pool(procs) as pool:
                for x in pool.imap(_t3_one, range(n), chunksize=max(1, n // (procs * 8))):
                    take(x)
        else:
            for i in range(n):
                take(_t3_one(i))
    elif procs > 1:
        with mp.get_context("fork").Pool(procs) as pool:
            res = pool.map(_t3_one, range(n), chunksize=max(1, n // (procs * 8)))
    else:
        res = [_t3_one(i) for i in range(n)]
    _G["par_formation"] = False
    def verdict(same, deux) -> dict:
        o = {"meme_classe": round(float(same.mean()), 4), "meme_classe_p5": round(float(np.percentile(same, 5)), 4),
             "deux_classes": round(float(deux.mean()), 4)}
        o["reussi"] = bool(o["meme_classe"] >= T3_MEME and o["deux_classes"] <= T3_DEUX
                           and ref_change is not None and 1 - o["meme_classe"] <= ref_change / 2)
        return o
    def lecture_v46(stab, deux, refs) -> dict:
        o = {"stables": round(float(stab.mean()), 4), "stables_p5": round(float(np.percentile(stab, 5)), 4),
             "deux_classes": round(float(deux.mean()), 4),
             "classe_seule": round(sum(1 for v in refs.values() if len(v) == 1) / len(refs), 4)}
        o["reussi"] = bool(o["stables"] >= T3_MEME and o["deux_classes"] <= T3_DEUX
                           and ref_change is not None and 1 - o["stables"] <= ref_change / 2)
        return o
    col = lambda j: np.array([x[j] for x in res])
    out = {"perturbations": n, "tirages": N_T3_TIRAGES, "graine": graine, "formations": len(ref), "statut": statut,
           "reference_changements": ref_change,
           **verdict(col(0), col(1)),
           "B": verdict(col(3), col(4))}
    out["lecture"] = lecture_v46(col(5), col(6), ref_l)
    out["B"]["lecture"] = lecture_v46(col(7), col(8), ref_lb)
    if acc is not None:
        codes = _G["codes"]
        out["par_formation"] = {k: {cod: [round(float(st[j]) / n, 4), round(float(dx[j]) / n, 4)] for j, cod in enumerate(codes)}
                                for k, st, dx in (("A", acc[0], acc[1]), ("B", acc[2], acc[3]))}
    return out


def confiance_ensemble_v50(lec: dict) -> str:
    """v50 4.2: élevée when v46's rule passes (>= 90 % stable, <= 1 % two apart), moyenne from 85 % / 2 %, else faible."""
    for st, dx, niveau in CONF_ENSEMBLE_V50:
        if lec["stables"] >= st - 1e-12 and lec["deux_classes"] <= dx + 1e-12:
            return niveau
    return "faible"


def confiance_formation_v50(stab: float, deux: float, ensemble: str) -> str:
    """v50 4.3: per formation, élevée from 90 % / 1 %, moyenne from 70 % / 5 %, else faible; never above the overall index."""
    niveau = "faible"
    for st, dx, n_ in CONF_FORMATION_V50:
        if stab >= st - 1e-12 and deux <= dx + 1e-12:
            niveau = n_
            break
    return min(niveau, ensemble, key=NIVEAUX_CONF_V50.index)


def porte_v50(couverture: float | None, resultat: dict | None, t3_jour: dict | None) -> dict:
    """v50 4.1: coverage >= 60 % and v16's T4 open the gate; the T3 of the day no longer closes it. Classement A when A passes
    v46's rule, else B (v26's order, no other choice); the overall confidence index of the classement kept (4.2)."""
    c1 = couverture is not None and couverture >= PORTE_COUVERTURE
    c2 = bool(resultat and resultat.get("porte_t4", {}).get("reussie"))
    if not t3_jour:
        return {"couverture": couverture, "couverture_ok": c1, "t4_ok": c2, "classement": None, "confiance": None,
                "franchie": False, "raison": "pas de test de stabilité du jour"}
    a_ok = bool((t3_jour.get("lecture") or {}).get("reussi"))
    classement = "A" if a_ok else "B"
    lec = t3_jour["lecture"] if classement == "A" else t3_jour["B"]["lecture"]
    return {"couverture": couverture, "couverture_ok": c1, "t4_ok": c2, "classement": classement,
            "t3_reussi": bool(lec.get("reussi")), "confiance": confiance_ensemble_v50(lec), "franchie": c1 and c2}


def reference_change() -> float | None:
    """v17 2.10: the mean share of formations changing class under the reference's two 5,000-draw perturbations."""
    from suptracker import robustesse_diagnostics as D
    st = ((D.stored() or {}).get("stabilite") or {}).get("perturbations") or {}
    v = [1 - st[k]["formations"]["meme_classe"] for k in T3_REF_CLES if k in st and st[k].get("formations")]
    return round(sum(v) / len(v), 4) if len(v) == len(T3_REF_CLES) else None


def summarise(laws: dict, prof: dict, sd_sal: float) -> dict:
    """Per formation: source, confidence, horizon, the five class probabilities, the class shown, the cap, the medians, decile."""
    rows_ = {}
    for cod, rec in sorted(laws.items()):
        cls, cap = classify(rec, prof, sd_sal, None)
        if cls is None:
            rows_[cod] = {"fili": rec["fili"], "admis": rec["admis"], "classe": None,
                          "raison": rec.get("raison") or "pas de profil à cet horizon"}
            continue
        p = [round(float(x), 4) for x in np.bincount(cls, minlength=6)[1:] / len(cls)]
        cls_b, _ = classify(rec, prof, sd_sal, None, regle="B")          # v26 2: classement B beside A
        p_b = [round(float(x), 4) for x in np.bincount(cls_b, minlength=6)[1:] / len(cls_b)]
        rows_[cod] = {"pB": p_b, "classeB": affichee(p_b), "fili": rec["fili"], "admis": rec["admis"], "source": rec["src"], "niveau": rec.get("niveau"),
                      "confiance": rec["confiance"], "echelle": rec["echelle"], "h": rec["h"], "promo": rec.get("t"),
                      "p": p, "classe": affichee(p), "plafond": cap, "provisoire": bool(rec.get("provisoire")),
                      "e1": round(float(np.median(rec["e1"])), 2),
                      "ratio": round(float(np.median(rec["sal"])), 3) if rec.get("sal") is not None else None,
                      "lu_par_modele": bool(rec.get("lu_par_modele"))}
    by: dict = {}
    for cod, x in rows_.items():
        if x.get("classe"):
            by.setdefault(x["fili"], []).append((x["e1"], cod))
    for fili, lst in by.items():
        lst.sort()
        n = len(lst)
        for i, (_, cod) in enumerate(lst):
            rows_[cod]["decile"] = min(10, 1 + (10 * i) // n)
    return rows_


def fill_salaries(laws: dict, seed: int = GRAINE) -> float:
    """v17 2.9: the sd of the formations' own salary ratios (medians, 30 months); draws N(1, sd) where no salary law exists."""
    med = [float(np.median(r["sal"])) for r in laws.values() if r.get("src") == 1 and r.get("sal") is not None
           and r.get("sal_pub") and r.get("h") == 30]
    sd = float(np.std(med, ddof=1)) if len(med) >= 2 else 0.0
    rng = np.random.default_rng([seed, 1])
    for cod in sorted(laws):
        r = laws[cod]
        if r.get("src") and r.get("echelle") != "bts" and r.get("sal") is None:
            z = rng.normal(1.0, sd, len(r["e1"]))        # drawn for every record: the control and v61 streams stay aligned
            if not r.get("v61"):
                r["sal"], r["sal_pub"] = z, False
    # v24 2: the 24-month alternative without a salary reads the same N(1, sd) law, drawn here so T3 reuses common draws (its
    # own stream: the main records' draws above never move)
    rng_alt = np.random.default_rng([seed, 2])
    for cod in sorted(laws):
        a = laws[cod].get("alt24")
        if a and a.get("sal") is None:
            z = rng_alt.normal(1.0, sd, len(a["e1"]))
            if not laws[cod].get("v61"):
                a["sal"], a["sal_pub"] = z, False
    return sd


def counts(rows_: dict, cle: str = "classe") -> dict:
    """Coverage and class counts of classement A (cle "classe") or B (cle "classeB", v26 2)."""
    rows_ = {c: {**x, "classe": x.get(cle)} for c, x in rows_.items()}
    tot = sum(x["admis"] for x in rows_.values())
    cl = sum(x["admis"] for x in rows_.values() if x.get("classe"))
    out = {"formations": len(rows_), "classees": sum(1 for x in rows_.values() if x.get("classe")),
           "part_admis_classes": round(cl / tot, 4) if tot else None,
           "par_source": {}, "par_classe": {}, "seules": sum(1 for x in rows_.values() if x.get("classe") and len(x["classe"]) == 1),
           "plafonnees": sum(1 for x in rows_.values() if x.get("plafond"))}
    for x in rows_.values():
        if x.get("classe"):
            k = str(x["source"]) + (x.get("niveau") or "")
            out["par_source"][k] = out["par_source"].get(k, 0) + 1
            kk = "-".join(map(str, x["classe"]))
            out["par_classe"][kk] = out["par_classe"].get(kk, 0) + 1
    out["sans_classe"] = sorted(c for c, x in rows_.items() if not x.get("classe"))
    return out


def porte(couverture: float | None, resultat: dict | None, t3_conf: dict | None) -> dict:
    """v16 9, v26 3 and v46 1.4: coverage and T4 as v16; the T3 condition reads only the CONFIRMATORY T3's reading measure (an
    exploratory one never opens the gate): A passes -> open with A; else B passes -> open with B (the CDC gap recalled); else closed."""
    c1 = couverture is not None and couverture >= PORTE_COUVERTURE
    c2 = bool(resultat and resultat.get("porte_t4", {}).get("reussie"))
    conf = t3_conf if (t3_conf and t3_conf.get("statut") == "confirmatoire") else None
    # v46 1.4: the gate reads the reading measure of the confirmatory T3; v16's measure no longer decides (a confirmatory T3
    # stored without it cannot open the gate)
    a_ok = bool(conf and (conf.get("lecture") or {}).get("reussi"))
    b_ok = bool(conf and ((conf.get("B") or {}).get("lecture") or {}).get("reussi"))
    classement = "A" if a_ok else "B" if b_ok else None
    return {"couverture": couverture, "couverture_ok": c1, "t4_ok": c2, "t3_ok": classement is not None,
            "t3_statut": "confirmatoire" if conf else "en attente", "classement": classement,
            "franchie": c1 and c2 and classement is not None}


def donnees_nouvelles(cellules: list[dict]) -> bool:
    """v26 3: the MODEL CELLS (E1 and salary, as `cells` keeps them: >= 20 leavers, an outcome published, never a national row)
    include a promotion / vintage after those already seen. A raw row the models do not read never counts (Codex, PR #210)."""
    return any(c["t"] > DONNEES_VUES[c["source"]] for c in cellules if c.get("source") in DONNEES_VUES)


# ------------------------------------------------------------------------------------------ composition (v17 2.3)
def own_units(inp: dict, r: dict) -> dict:
    """{unite: [Parcoursup codes whose own cell it is]} (licence: the university's « Licence générale » row)."""
    from suptracker import robustesse_socle as S
    by_line, ij_units, lic = {}, {}, {}
    for d in r["insersup"]:
        by_line.setdefault((d["pid"], d["type"], d["diplome"], d["libelle"], d["uai"]), set()).add(d["unite"])
        if d["type"] == T_LICENCE and d["diplome"] == "all":
            lic.setdefault(d["pid"], set()).add(d["unite"])
    for d in r["inserjeunes"]:
        ij_units.setdefault((d["tag"], d["uai"], d["libelle_formation"]), set()).add(d["unite"])
    out: dict = {}
    for cod, f in inp["forms"].items():
        c = S.formation_cell(cod, f, inp)
        if not c.get("lien") or c.get("raison") or c.get("e1") is None:
            continue
        ln = c.get("ligne") or {}
        if f["fili"] == "BTS":
            us = ij_units.get(("cfa" if ln.get("source") == "apprentissage" else "lycee", ln.get("uai"), ln.get("libelle")), set())
        elif f["fili"] in S.FILI_LICENCE:
            us = lic.get(inp["links"]["lic"][cod][2], set())
        else:
            us = by_line.get((ln.get("pid"), ln.get("type"), ln.get("diplome"), ln.get("libelle"), ln.get("uai")), set())
        if len(us) == 1:
            out.setdefault(next(iter(us)), []).append(cod)
    return out


COMPO_SQL = """SELECT cod_aff_form, session, sum(acc_tot), avg(pct_bg), avg(pct_bt), avg(pct_bp), avg(pct_b), avg(pct_tb),
                    avg(pct_tbf), avg(pct_bours) FROM core.formation_year GROUP BY 1, 2"""


def composition(con, r: dict, inp: dict, cibles: dict | None = None) -> tuple[dict, dict]:
    """({(source, unite, promotion): centred x}, report) from the admits of the entering session (v16 4, v17 2.3).
    v20 3: `cibles` {source: promotion} adds, for every observed unit of that source, the composition of that future promotion
    (its own entry session), centred by the mean of the OBSERVED cells only; the observed cells' values never change."""
    from suptracker import robustesse_socle as S
    sessions = {s for (s,) in con.execute("SELECT DISTINCT session FROM core.formation_year").fetchall()}
    fy = {}
    for cod, s, a, bg, bt, bp, b, tb, tbf, bo in con.execute(COMPO_SQL).fetchall():
        if a and None not in (bg, bt, bp, b, tb, tbf, bo):
            fy[(str(cod), int(s))] = (float(a), (bg / 100, bt / 100, bp / 100, (b + tb + tbf) / 100, bo / 100))
    units = own_units(inp, r)
    meta = {}
    for d in r["insersup"]:
        meta[d["unite"]] = ("insersup", d["type"])
    for d in r["inserjeunes"]:
        meta[d["unite"]] = ("inserjeunes", d["type"])
    titles = {cod: f.get("titre") for cod, f in inp["forms"].items()}
    def comp(u, t):
        src, typ = meta[u]
        dur = DUREE.get(typ) or S.bac_n(titles.get(units[u][0]))
        if not dur or (t - dur) not in sessions:
            return None
        acc = [fy[(str(c), t - dur)] for c in units[u] if (str(c), t - dur) in fy]
        tot = sum(a for a, _ in acc)
        if not tot:
            return None
        return tuple(sum(a * x[k] for a, x in acc) / tot for k in range(len(COMPO)))
    raw = {}
    for d in r["insersup"] + r["inserjeunes"]:
        u = d["unite"]
        if u not in units:
            continue
        v = comp(u, d["t"])
        if v is not None:
            raw[(meta[u][0], u, d["t"])] = v
    if not raw:
        return {}, {"cellules": 0}
    mean = [sum(v[k] for v in raw.values()) / len(raw) for k in range(len(COMPO))]
    out = {k: tuple(v[i] - mean[i] for i in range(len(COMPO))) for k, v in raw.items()}
    for source, t in sorted((cibles or {}).items()):
        for u in sorted({d["unite"] for d in r[source] if d["unite"] in units}):
            v = comp(u, t)
            if v is not None:
                out[(source, u, t)] = tuple(v[i] - mean[i] for i in range(len(COMPO)))
    rep = {"cellules": len(raw), "par_source": {s: sum(1 for k in raw if k[0] == s) for s in ("insersup", "inserjeunes")}}
    return out, rep


def build_models(con, src: Path) -> dict:
    """Everything the classes need: rows, socle inputs, composition, the E1 models (InserSup, InserJeunes) and the salary model,
    fitted on every published promotion (v16 6)."""
    r = rows(con)
    inp = socle_inputs(con, src)
    compo, rep = composition(con, r, inp)
    ce = cells(r, "e1", compo)
    cs = cells(r, "salaire", compo)
    return {"rows": r, "inp": inp, "compo": rep,
            "e1": fit([c for c in ce if c["source"] == "insersup"]),
            "e1_ij": fit([c for c in ce if c["source"] == "inserjeunes"]),
            "salaire": fit(cs), "cells_e1": ce, "cells_sal": cs}


# The pre-registration whose rules the classes follow: a rule change makes the stored classes stale, like a data change
REGLES_CLASSES = "v26"


def inputs_digest(con, src: Path) -> str:
    """SHA-256 of what the classes read: the cells, the MonMaster weights and the admits' composition (v19 3), the IPC file,
    the ladder's v14 detail and the profiles file."""
    from suptracker import robustesse_echelle14 as E14
    r = rows(con)
    h = hashlib.sha256(REGLES_CLASSES.encode())
    for k in ("insersup", "inserjeunes"):
        for d in r[k]:
            h.update(json.dumps(d, sort_keys=True, ensure_ascii=False, default=str).encode())
    h.update(json.dumps(sorted([list(k), v] for k, v in master_weights(con).items()), ensure_ascii=False).encode())
    for row in con.execute(COMPO_SQL + " ORDER BY 1, 2").fetchall():
        h.update(json.dumps([str(x) for x in row]).encode())
    h.update((Path(src) / "epoque" / IPC["indice"][0]).read_bytes())
    h.update(json.dumps(E14.detail() or {}, sort_keys=True, ensure_ascii=False).encode())
    p = Path(__file__).resolve().parent.parent / PROFILS_JSON
    if p.exists():
        h.update(p.read_bytes())
    return h.hexdigest()
