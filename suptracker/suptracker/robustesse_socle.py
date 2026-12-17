"""Robustesse 2035, pre-registration v11 (owner, 2026-12-10: « Oui, lance l'étape 1 »), SHADOW ONLY: nothing a student reads changes.
The specification's revision 109 (open data only) starts with its module 3.0, the SOCLE, and the coverage report of its section 2.2.
Every rule below is frozen by `docs/robustesse/preenregistrement-v11.md` (SHA-256 published on /robustesse) before anything was
counted; the method page alone reads what this module stores (`r11_socle`, `r11_detail` beside the warehouse).

1. E1 of a cell (v11 2): the share of the LEAVERS in stable salaried or non-salaried employment in France,
   E1(h) = t_sal(h) x p(h) / 100 + t_ns(h) (InserSup), at 30 months when a class publishes it, else the longest of 24 / 18 / 12;
   the latest single class, a pooled class only when no single one publishes; several rows of one class = no figure.
   InserJeunes (BTS): the salaried employment rate at 24, else 18, else 12 months (no stability published: said).
   Licence: (s E1(L) + c mean E1(masters)) / (s + c), L the university's « Licence générale » row, the masters of the licence's
   discipline weighted by their leavers. BUT: the specialty's row at the university, 18 else 12 months, « provisoire ».
   Schools: version 4's rule (type by the title's « Bac + N »).
2. Crosswalk 1 (formation -> cell): the site's existing links, each named. Coverage = admits of the covered formations / admits of
   the latest campaign except the CPGE, threshold 60 % (v11 4); by filière, by horizon, linked without a figure, the all-BUT variant.
3. 200 pairs checked by hand (v11 5): drawn ONCE (seed 2027) by scripts/socle_paires.py into docs/robustesse/socle-paires.json
   (digest `PAIRES_EMPREINTE`), the owner's answers in data/sources/socle-paires-verifiees.xlsx; >= 190 « Oui » = passed.
4. A national InserSup rate recomputed from the file (v11 6): Master LMD, class 2021, 30 months, within 0.5 point.
5. Crosswalk 2 (formation -> families, v11 7): outlets ω -> ROME -> PCS 2003 -> FAP-2009 -> family (3 characters), LIFT tables.
6. Crosswalk 3 (profession -> family, v11 8), dated copies and schema checks (v11 9), the seven checks of section 6 (v11 10).
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import re
import unicodedata
import zipfile
from datetime import date
from pathlib import Path

VERSION = "rm11"
DOC = "docs/robustesse/preenregistrement-v11.md"
SEED = 2027                                     # v11 5
N_PAIRES = 200                                  # v11 5
PAIRES_OK = 190                                 # v11 5: >= 190 « Oui » of 200 (95 %)
SEUIL_COUVERTURE = 0.60                         # v11 4: share of the admits outside the CPGE
NAT_TOL = 0.5                                   # v11 6: points
NAT_TYPE, NAT_PROMO, NAT_H = "Master LMD", "2021", 30
NAT_PROMOS = ("2019", "2020", "2021", "2022", "2023")   # v11 6: the descriptive recomputations
H_INSERSUP = (30, 24, 18, 12)                   # v11 2.1: never 6 months
H_BUT = (18, 12)                                # v11 2.4
H_IJ = (24, 18, 12)                             # v11 2.2
LIFT_FRAIS_MOIS = 9                             # v11 9
HORS_PERIMETRE = ("CPGE",)                      # v11 1
FILI_ECOLE = {"Ecole d'Ingénieur": "ingenieur", "Ecole de Commerce": "commerce"}
FILI_LICENCE = ("Licence", "Licence_Las")
PAIRES_JSON = "docs/robustesse/socle-paires.json"
PAIRES_XLSX = "docs/robustesse/socle-paires.xlsx"
PAIRES_VERIF = "socle-paires-verifiees.xlsx"    # under data/sources, the owner's answers
PAIRES_EMPREINTE = "1c15bcb18870cd8317d1df1c883554640323384e34ca093037b5764e91c60815"   # SHA-256 of PAIRES_JSON, its own commit (v11 5)
LIFT_ZIP = "ia-metiers.zip"
LIFT_DIR = "ia-metiers/data/lift/"

# v11 9: the schemas read on 10 December 2026 (one column more or less = no socle, said)
SCHEMA_INSERSUP_V11 = (
    "date_jeu", "reg_nom", "aca_nom", "uo_lib", "type_diplome_long", "dom_lib", "discipli_lib", "sectdis_lib", "libelle_diplome",
    "source", "obtention_diplome", "genre", "nationalite", "regime_inscription", "promo",
    *(f"nb_sortants_{h}" for h in (6, 12, 18, 24, 30)), *(f"nb_poursuivants_{h}" for h in (6, 12, 18, 24, 30)),
    *(f"flag_{h}" for h in (6, 12, 18, 24, 30)), *(f"exception_{h}" for h in (6, 12, 18, 24, 30)),
    *(f"nb_sortants_en_emploi_sal_fr_{h}" for h in (12, 18, 24, 30)), *(f"tx_sortants_en_emploi_sal_fr_{h}" for h in (6, 12, 18, 24, 30)),
    *(f"nb_sortants_en_emploi_non_sal_{h}" for h in (6, 12, 18, 24, 30)), *(f"tx_sortants_en_emploi_non_sal_{h}" for h in (6, 12, 18, 24, 30)),
    *(f"nb_sortants_en_emploi_stable_{h}" for h in (6, 12, 18, 24, 30)), *(f"tx_sortants_en_emploi_stable_{h}" for h in (6, 12, 18, 24, 30)),
    *(f"salaire_q{q}_{h}" for q in (1, 2, 3) for h in (6, 12, 18, 24, 30)),
    *(f"tx_sortants_en_emploi_{h}" for h in (6, 12, 18)), *(f"tx_sortants_en_emploi_etranger_{h}" for h in (6, 12, 18)),
    "reg_id", "aca_id", "id_paysage", "id_paysage_actuel", "uo_lib_actuel", "etablissement", "denomination_principale", "type_diplome",
    "dom", "discipli", "sectdis", "diplome", "id", "uai_fresq", "inf", "in_fresq")
# v57 (owner, 2026-12-17: « Adapter la liste »): the 139 columns of the InserSup file republished on 17 December 2026 (2026_S2;
# 38 added, `id` removed, every column read before unchanged); v11's 101 columns stay in `SCHEMA_INSERSUP_V11`. Still EXACT.
SCHEMA_INSERSUP = (
    "date_jeu", "reg_nom", "aca_nom", "dep_nom", "uo_lib", "type_diplome_long", "dom_lib", "discipli_lib", "sectdis_lib",
    "libelle_diplome", "source", "obtention_diplome", "genre", "nationalite", "regime_inscription", "promo", "nb_sortants_6",
    "nb_sortants_12", "nb_sortants_18", "nb_sortants_24", "nb_sortants_30", "nb_poursuivants_6", "nb_poursuivants_12",
    "nb_poursuivants_18", "nb_poursuivants_24", "nb_poursuivants_30", "flag_6", "flag_12", "flag_18", "flag_24", "flag_30",
    "exception_6", "exception_12", "exception_18", "exception_24", "exception_30", "nb_sortants_en_emploi_sal_fr_6",
    "nb_sortants_en_emploi_sal_fr_12", "nb_sortants_en_emploi_sal_fr_18", "nb_sortants_en_emploi_sal_fr_24",
    "nb_sortants_en_emploi_sal_fr_30", "nb_stagiaires_tardifs_6", "tx_sortants_en_emploi_sal_fr_6",
    "tx_sortants_en_emploi_sal_fr_12", "tx_sortants_en_emploi_sal_fr_18", "tx_sortants_en_emploi_sal_fr_24",
    "tx_sortants_en_emploi_sal_fr_30", "nb_sortants_en_emploi_non_sal_6", "nb_sortants_en_emploi_non_sal_12",
    "nb_sortants_en_emploi_non_sal_18", "nb_sortants_en_emploi_non_sal_24", "nb_sortants_en_emploi_non_sal_30",
    "tx_sortants_en_emploi_non_sal_6", "tx_sortants_en_emploi_non_sal_12", "tx_sortants_en_emploi_non_sal_18",
    "tx_sortants_en_emploi_non_sal_24", "tx_sortants_en_emploi_non_sal_30", "nb_sortants_en_emploi_stable_6",
    "nb_sortants_en_emploi_stable_12", "nb_sortants_en_emploi_stable_18", "nb_sortants_en_emploi_stable_24",
    "nb_sortants_en_emploi_stable_30", "tx_sortants_en_emploi_stable_6", "tx_sortants_en_emploi_stable_12",
    "tx_sortants_en_emploi_stable_18", "tx_sortants_en_emploi_stable_24", "tx_sortants_en_emploi_stable_30", "salaire_q1_6",
    "salaire_q1_12", "salaire_q1_18", "salaire_q1_24", "salaire_q1_30", "salaire_q2_6", "salaire_q2_12", "salaire_q2_18",
    "salaire_q2_24", "salaire_q2_30", "salaire_q3_6", "salaire_q3_12", "salaire_q3_18", "salaire_q3_24", "salaire_q3_30",
    "part_cadres_6", "part_cadres_12", "part_cadres_18", "part_cadres_24", "part_cadres_30", "naf_top1_6", "part_top1_6",
    "naf_top2_6", "part_top2_6", "naf_top3_6", "part_top3_6", "naf_top1_12", "part_top1_12", "naf_top2_12", "part_top2_12",
    "naf_top3_12", "part_top3_12", "naf_top1_18", "part_top1_18", "naf_top2_18", "part_top2_18", "naf_top3_18", "part_top3_18",
    "naf_top1_24", "part_top1_24", "naf_top2_24", "part_top2_24", "naf_top3_24", "part_top3_24", "naf_top1_30", "part_top1_30",
    "naf_top2_30", "part_top2_30", "naf_top3_30", "part_top3_30", "tx_sortants_en_emploi_6", "tx_sortants_en_emploi_12",
    "tx_sortants_en_emploi_18", "tx_sortants_en_emploi_etranger_6", "tx_sortants_en_emploi_etranger_12",
    "tx_sortants_en_emploi_etranger_18", "reg_id", "aca_id", "dep_id", "id_paysage", "id_paysage_actuel", "uo_lib_actuel",
    "etablissement", "denomination_principale", "type_diplome", "dom", "discipli", "sectdis", "diplome", "uai_fresq", "inf",
    "in_fresq")
_IJ = ("annee", "uai", "libelle", "region")
_IJ2 = ("type_diplome", "libelle_formation", "duree_formation", "diplome_renove_ou_nouveau", "part_en_poursuite_d_etudes",
        "part_en_emploi_6_mois_apres_la_sortie", "part_des_autres_situations", "taux_poursuite_etudes", "taux_emploi_6_mois",
        "taux_emploi_12_mois", "taux_emploi_18_mois", "taux_emploi_24_mois")
SCHEMA_IJ = {"inserjeunes_lycee": (*_IJ, "code_formation_mefstat11", *_IJ2),
             "inserjeunes_cfa": (*_IJ, "code_formation_apprentissage", *_IJ2, "part_contrats_apprentissage_interrompus")}
SCHEMA_LIFT = {"fap.csv": ("fap", "libelle", "indice", "atlas", "salaries", "pcs"),
               "rome_professions.csv": ("rome", "pcs03", "part_salaries", "pcs_ese", "pcs03_lib"),
               "professions.csv": ("pcs", "pcs03", "libelle", "fap", "libelle_fap", "famille", "indice", "centile", "groupe", "atlas",
                                   "origine", "agregat", "salaries", "part_femmes", "age_moyen", "part_moins_30",
                                   "salaire_horaire_net", "part_cdi", "part_fonctionnaires", "part_temps_partiel", "part_apprentis"),
               "embauches_professions.csv": ("pcs", "mois", "age", "embauches_cdi", "embauches_cdd", "fins_cdi", "fins_cdd")}

# v11 2.5: version 4's school rule, unchanged (a copy of its ECOLE_TYPES table)
ECOLE_TYPES = {
    ("ingenieur", 5): ("Diplôme d'ingénieurs",),
    ("ingenieur", 3): ("Diplôme visé niveau bac + 3 ou bac + 4 grade licence", "Diplôme visé niveau bac + 3"),
    ("commerce", 5): ("Diplôme visé niveau bac + 5 grade master", "Diplôme visé niveau bac + 5"),
    ("commerce", 4): ("Diplôme visé niveau bac + 4", "Diplôme visé niveau bac + 3 ou bac + 4 grade licence"),
    ("commerce", 3): ("Diplôme visé niveau bac + 3 ou bac + 4 grade licence", "Diplôme visé niveau bac + 3"),
}
T_LICENCE, T_MASTER, T_BUT = "Licence générale", "Master LMD", "Bachelor universitaire de technologie"

# what the page says where the public data cannot follow v11 to the letter (found while building, printed, never hidden)
ECARTS = (
    ("bts_12_mois", "InserJeunes ne publie le taux d'emploi des sortants de BTS qu'à 6 et 12 mois : E1 d'un BTS se lit à 12 mois, "
     "pas aux 24 mois du cahier des charges."),
    ("bts_sans_stabilite", "InserJeunes ne publie ni la stabilité de l'emploi ni le salaire : E1 d'un BTS est la part des sortants "
     "en emploi salarié."),
    ("licence_universite", "InserSup ne publie la licence générale que pour l'université entière, toutes disciplines confondues."),
    ("licence_sans_poursuivants", "Quand InserSup ne publie pas le nombre de poursuivants de la licence, E1 d'une licence est celui "
     "de ses sortants seuls, comme quand aucun master n'est publié."),
    ("but_provisoire", "Le BUT n'a qu'une promotion publiée (2024), à 12 et 18 mois : son E1 est provisoire."),
)

SEPT = ("series_dares", "metiers_2030", "api_france_travail", "insee_postes", "indices_dates", "code_reference", "lift_unite_eec")


# ------------------------------------------------------------------------------------------------------------- helpers
def fold(s: str | None) -> str:
    s = unicodedata.normalize("NFKD", s or "")
    return " ".join("".join(ch for ch in s if not unicodedata.combining(ch)).lower().split())


def bac_n(title: str | None) -> int | None:
    """The N of « Bac + N » in a Parcoursup title (version 4, section 2.1), else None."""
    m = re.search(r"bac\s*\+\s*(\d)", fold(title))
    return int(m.group(1)) if m else None


def num(v) -> float | None:
    """A published number, else None (« nd », empty, text)."""
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return None if v != v else float(v)
    t = str(v).strip().replace(",", ".")
    try:
        return float(t)
    except ValueError:
        return None


def years(promo: str | None) -> tuple[int, ...]:
    return tuple(int(x) for x in re.findall(r"\d{4}", promo or ""))


def e1_at(r: dict, h: int) -> float | None:
    """v11 2.1: E1(h) = t_sal x p / 100 + t_ns, all three published, in percent of the leavers."""
    t, p, ns = r.get(f"tx_sal_{h}"), r.get(f"tx_stable_{h}"), r.get(f"tx_ns_{h}")
    if t is None or p is None or ns is None:
        return None
    return t * p / 100 + ns


def cell_e1(rows: list[dict], horizons: tuple = H_INSERSUP) -> dict | None:
    """v11 2.1: the horizon first (the first of `horizons` some class publishes), then the latest single class publishing it (a
    pooled class only when no single one does); several rows of that class = {"raison": "plusieurs_lignes"}. None: no E1."""
    for h in horizons:
        ok = [r for r in rows if e1_at(r, h) is not None]
        if not ok:
            continue
        single = [r for r in ok if len(years(r["promo"])) == 1]
        pool = single or ok
        best = max(max(years(r["promo"]) or (0,)) for r in pool)
        same = [r for r in pool if max(years(r["promo"]) or (0,)) == best]
        # v11 2.1 « plusieurs lignes pour la même promotion »: every source row of that class counts, a masked part too (Codex)
        if len(same) > 1 or sum(1 for x in rows if x["promo"] == same[0]["promo"]) > 1:
            return {"raison": "plusieurs_lignes", "h": h, "promo": same[0]["promo"]}
        r = same[0]
        return {"e1": round(e1_at(r, h), 4), "h": h, "promo": r["promo"], "n": r.get(f"nb_sortants_{h}"),
                "c": r.get(f"nb_poursuivants_{h}"), "cumul": not single, "court": h < 30,
                "ligne": {k: r.get(k) for k in ("pid", "uo_lib", "type", "diplome", "libelle", "uai")}}
    return None


def ij_e1(row: dict) -> dict | None:
    """v11 2.2: InserJeunes salaried employment at 24, else 18, else 12 months."""
    for h in H_IJ:
        v = row.get(f"taux_emploi_{h}")
        if v is not None:
            return {"e1": round(float(v), 4), "h": h, "court": h < 24}
    return None


def wilson(k: int, n: int, z: float = 1.959963984540054) -> tuple[float, float]:
    if not n:
        return (0.0, 1.0)
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    m = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((c - m) / d, (c + m) / d)


def horizon_band(h: int | None) -> str | None:
    """v11 4: 30 months; 18 or 24 months; 12 months."""
    return None if h is None else "30" if h >= 30 else "18_24" if h >= 18 else "12"


# ------------------------------------------------------------------------------------------------------- formations
def formation_cell(cod: str, f: dict, inp: dict) -> dict:
    """{"lien": bool, "e1": float|None, "h", "source", "raison", "parties"...} for one formation (v11 2 and 3)."""
    fili = f["fili"]
    if fili == "BTS":
        return _bts(cod, inp)
    if fili in FILI_LICENCE:
        return _licence(cod, inp)
    if fili == "BUT":
        return _but(cod, inp)
    if fili in FILI_ECOLE:
        return _ecole(cod, f, inp)
    return {"lien": False, "raison": "sans_cellule"}


def _bts(cod: str, inp: dict) -> dict:
    links = inp["links"]["bts"].get(cod) or []
    src = [x for x in links if x[0] == "lycee"] or [x for x in links if x[0] == "apprentissage"]
    if not src:
        return {"lien": False, "raison": "non_rattachee"}
    if len(src) > 1:
        return {"lien": True, "raison": "plusieurs_lignes"}
    rows = inp["ij"].get(tuple(src[0])) or []
    if len(rows) != 1:
        return {"lien": bool(rows), "raison": "plusieurs_lignes" if rows else "non_rattachee"}
    e = ij_e1(rows[0])
    ligne = {"source": src[0][0], "uai": src[0][1], "libelle": src[0][2], "etab": rows[0].get("etab")}
    if e is None:
        return {"lien": True, "raison": "masque", "source": "inserjeunes", "ligne": ligne}
    return {"lien": True, "source": "inserjeunes", **e, "ligne": ligne}


def _ins(inp: dict, pid: str, t: str, diplome_all: bool) -> list[dict]:
    return [r for r in inp["ins_by"].get((pid, t), ()) if (r["diplome"] == "all") == diplome_all]


def _licence(cod: str, inp: dict) -> dict:
    link = inp["links"]["lic"].get(cod)
    if not link or not link[2]:
        return {"lien": False, "raison": "non_rattachee"}
    _, disc, pid = link
    L = _ins(inp, pid, T_LICENCE, True)
    if not L:
        return {"lien": False, "raison": "insersup_absent"}
    cl = cell_e1(L)
    if not cl or "raison" in cl:
        return {"lien": True, "raison": (cl or {}).get("raison", "masque"), "source": "insersup"}
    masters = {}
    if disc:
        for r in _ins(inp, pid, T_MASTER, False):
            if r.get("discipline") == disc:
                masters.setdefault(r["diplome"], []).append(r)
    parts = []
    for dip in sorted(masters):
        cm = cell_e1(masters[dip])
        if cm and "raison" not in cm and cm.get("n"):
            parts.append(cm)
    s, c = cl.get("n"), cl.get("c")
    out = {"lien": True, "source": "insersup", "ligne": cl["ligne"], "promo": cl["promo"], "cumul": cl["cumul"],
           "e1_licence": cl["e1"], "n": s, "c": c, "n_masters": len(parts)}
    hs = [cl["h"]]
    if not parts:
        out.update(e1=cl["e1"], drapeau="sans_master")
    elif not s or c is None:
        out.update(e1=cl["e1"], drapeau="sans_poursuivants")
    else:
        nm = sum(p["n"] for p in parts)
        em = sum(p["e1"] * p["n"] for p in parts) / nm
        out.update(e1=round((s * cl["e1"] + c * em) / (s + c), 4), e1_masters=round(em, 4))
        hs += [p["h"] for p in parts]
        out["h_masters"] = min(p["h"] for p in parts)
    out["h"] = min(hs)
    out["h_licence"] = cl["h"]      # the leavers' own horizon (the page shows e1_licence with it; « h » is the pooled minimum)
    out["court"] = out["h"] < 30
    out["horizons_meles"] = len(set(hs)) > 1
    return out


def _but(cod: str, inp: dict) -> dict:
    link = inp["links"]["but"].get(cod)
    if not link or not link[2] or not link[1]:
        return {"lien": False, "raison": "non_rattachee"}
    _, spe, pid = link
    spe_fn = inp.get("spe") or (lambda s: fold(s))
    rows = [r for r in _ins(inp, pid, T_BUT, False) if spe_fn(r["libelle"]) == spe]
    tot = cell_e1(_ins(inp, pid, T_BUT, True), H_BUT)
    variante = tot["e1"] if tot and "raison" not in tot else None
    if not rows:
        return {"lien": False, "raison": "insersup_absent", "variante_tous_but": variante}
    cb = cell_e1(rows, H_BUT)
    if not cb or "raison" in cb:
        return {"lien": True, "raison": (cb or {}).get("raison", "masque"), "source": "insersup", "variante_tous_but": variante}
    return {"lien": True, "source": "insersup", "provisoire": True, "variante_tous_but": variante,
            **{k: cb[k] for k in ("e1", "h", "promo", "n", "cumul", "court", "ligne")}}


def _ecole(cod: str, f: dict, inp: dict) -> dict:
    types = ECOLE_TYPES.get((FILI_ECOLE[f["fili"]], bac_n(f.get("titre"))))
    if not types:
        return {"lien": False, "raison": "niveau_non_prevu"}
    pid = inp["links"]["ecole"].get(cod)
    if not pid:
        return {"lien": False, "raison": "non_rattachee"}
    present = [t for t in types if _ins(inp, pid, t, True)]
    if len(present) > 1:
        return {"lien": True, "raison": "plusieurs_types"}
    if not present:
        return {"lien": False, "raison": "insersup_absent"}
    ce = cell_e1(_ins(inp, pid, present[0], True))
    if not ce or "raison" in ce:
        return {"lien": True, "raison": (ce or {}).get("raison", "masque"), "source": "insersup"}
    # v32: `c` kept too (the continuers of the same row, horizon and promotion), read by modules 3.3/3.4 for q_pours (v29 3)
    return {"lien": True, "source": "insersup", **{k: ce[k] for k in ("e1", "h", "promo", "n", "c", "cumul", "court", "ligne")}}


# --------------------------------------------------------------------------------------------------------- coverage
def coverage(forms: dict, cells: dict) -> dict:
    """v11 4: shares of the admits (the CPGE out of the denominator)."""
    tot = lien = couv = 0.0
    fil: dict = {}
    hor = {"30": 0.0, "18_24": 0.0, "12": 0.0}
    lien_sans = 0.0
    n_lien_sans = 0
    but_var = 0.0
    for cod, f in forms.items():
        if f["fili"] in HORS_PERIMETRE:
            continue
        a = f.get("admis") or 0
        c = cells.get(cod) or {}
        g = fil.setdefault(f["fili"], {"formations": 0, "admis": 0.0, "admis_lies": 0.0, "admis_couverts": 0.0, "couvertes": 0})
        g["formations"] += 1
        g["admis"] += a
        tot += a
        if c.get("lien"):
            lien += a
            g["admis_lies"] += a
        if c.get("e1") is not None:
            couv += a
            g["admis_couverts"] += a
            g["couvertes"] += 1
            hor[horizon_band(c.get("h"))] += a
            but_var += a
        elif c.get("lien"):
            lien_sans += a
            n_lien_sans += 1
        if f["fili"] == "BUT" and c.get("e1") is None and c.get("variante_tous_but") is not None:
            but_var += a
    share = (lambda x: round(x / tot, 4) if tot else None)
    for g in fil.values():
        g["part"] = round(g["admis_couverts"] / g["admis"], 4) if g["admis"] else None
        for k in ("admis", "admis_lies", "admis_couverts"):
            g[k] = int(g[k])
    c = share(couv)
    return {"admis": int(tot), "admis_couverts": int(couv), "couverture": c, "appariement": share(lien),
            "seuil": SEUIL_COUVERTURE, "edition_possible": None if c is None else c >= SEUIL_COUVERTURE,
            "par_filiere": fil, "par_horizon": {k: share(v) for k, v in hor.items()},
            "lies_sans_chiffre": {"formations": n_lien_sans, "admis": int(lien_sans)},
            "variante_tous_but": share(but_var)}


# ------------------------------------------------------------------------------------------------- national check
def national_check(ins: list[dict], t: str = NAT_TYPE, promo: str = NAT_PROMO, h: int = NAT_H) -> dict | None:
    """v11 6: Σ nb_sal_fr / Σ nb_sortants over the establishment rows (diploma « all », single class) vs the national row."""
    nat = [r for r in ins if r["pid"] == "all" and r["diplome"] == "all" and r["type"] == t and r["promo"] == promo]
    if len(nat) != 1 or nat[0].get(f"tx_sal_{h}") is None:
        return None
    num_ = den = 0.0
    k = 0
    for r in ins:
        if r["pid"] == "all" or r["diplome"] != "all" or r["type"] != t or r["promo"] != promo:
            continue
        a, b = r.get(f"nb_sal_{h}"), r.get(f"nb_sortants_{h}")
        if a is None or b is None or not b:
            continue
        num_ += a
        den += b
        k += 1
    if not den:
        return None
    calc = 100 * num_ / den
    pub = nat[0][f"tx_sal_{h}"]
    return {"type": t, "promo": promo, "h": h, "publie": round(pub, 2), "recalcule": round(calc, 2), "ecart": round(calc - pub, 2),
            "lignes": k, "ok": abs(calc - pub) <= NAT_TOL}


def national_all(ins: list[dict]) -> list[dict]:
    """v11 6: the same recomputation for every type and single class 2019-2023 with a national row (descriptive)."""
    types = sorted({r["type"] for r in ins if r["pid"] == "all" and r["diplome"] == "all"})
    out = []
    for t in types:
        for p in NAT_PROMOS:
            c = national_check(ins, t, p)
            if c:
                out.append(c)
    return out


# --------------------------------------------------------------------------------------------------- crosswalks 2, 3
def lift_tables(lift: dict) -> dict:
    """{rome: [(pcs03, share)]} (part_salaries normalised per ROME) and {pcs03: [(fap, share)]} (professions weighted by their
    salaried), {pcs: fap}, from the LIFT files' rows (lists of dicts)."""
    rp: dict = {}
    for r in lift["rome_professions.csv"]:
        w = num(r.get("part_salaries"))
        if r.get("rome") and r.get("pcs03") and w and w > 0:
            rp.setdefault(r["rome"], []).append((r["pcs03"], w))
    rp = {k: [(p, w / sum(x for _, x in v)) for p, w in v] for k, v in rp.items()}
    pf: dict = {}
    pcs_fap: dict = {}
    for r in lift["professions.csv"]:
        if r.get("fap"):
            pcs_fap[r["pcs"]] = r["fap"]
        w = num(r.get("salaries"))
        if r.get("pcs03") and r.get("fap") and w and w > 0:
            pf.setdefault(r["pcs03"], []).append((r["fap"], w))
    pf = {k: [(f, w / sum(x for _, x in v)) for f, w in v] for k, v in pf.items()}
    return {"rome_pcs": rp, "pcs03_fap": pf, "pcs_fap": pcs_fap}


def pi0(omega: dict, job_romes: dict, tabs: dict) -> tuple[dict | None, dict]:
    """v11 7: π0(f, r) over the families r (3 characters of FAP-2009), and what was lost."""
    out: dict = {}
    lost = {"rome_absents": 0, "romes": 0, "metiers_sans_rome": 0}
    tw = sum(omega.values()) or 0
    if not tw:
        return None, lost
    for job, w in omega.items():
        codes = sorted(job_romes.get(job) or ())
        if not codes:
            lost["metiers_sans_rome"] += 1
            continue
        for rome in codes:
            lost["romes"] += 1
            pcs = tabs["rome_pcs"].get(rome)
            if not pcs:
                lost["rome_absents"] += 1
                continue
            for p03, sp in pcs:
                for fap, sf in tabs["pcs03_fap"].get(p03, ()):
                    r = fap[:3]
                    out[r] = out.get(r, 0.0) + (w / tw) * (1 / len(codes)) * sp * sf
    s = sum(out.values())
    if not s:
        return None, lost
    return {r: round(v / s, 6) for r, v in sorted(out.items())}, lost


def profession_families(lift: dict, tabs: dict) -> dict:
    """v11 8: every profession of embauches_professions.csv (« ensemble » aside) -> a family, the missing ones listed."""
    pcs = sorted({r["pcs"] for r in lift["embauches_professions.csv"] if r.get("pcs") and r["pcs"] != "ensemble"})
    fam = {p: tabs["pcs_fap"][p][:3] for p in pcs if tabs["pcs_fap"].get(p)}
    return {"n": len(pcs), "trouvees": len(fam), "sans_famille": [p for p in pcs if p not in fam], "familles": len(set(fam.values())),
            "table": fam}


# ------------------------------------------------------------------------------------------------------ checks
def schema_failures(schemas: dict) -> list[str]:
    """v11 9: every read file must have exactly the frozen columns."""
    bad = []
    if tuple(schemas.get("insersup") or ()) != SCHEMA_INSERSUP:
        bad.append("insersup")
    for k, cols in SCHEMA_IJ.items():
        if tuple(schemas.get(k) or ()) != cols:
            bad.append(k)
    for k, cols in SCHEMA_LIFT.items():
        if tuple((schemas.get("lift") or {}).get(k) or ()) != cols:
            bad.append(f"lift:{k}")
    return bad


def lift_alert(livraison: str | None, today: date) -> bool | None:
    """v11 9: True when the LIFT delivery is more than nine months old at `today`."""
    if not livraison:
        return None
    y, m, d = (int(x) for x in livraison[:10].split("-"))
    months = (today.year - y) * 12 + (today.month - m) - (1 if today.day < d else 0)
    return months >= LIFT_FRAIS_MOIS and not (months == LIFT_FRAIS_MOIS and today.day == d)


def sept(src: Path, readme: str | None) -> dict:
    """v11 10: the state of the seven checks of the specification's section 6, each by a fixed rule."""
    from . import robustesse_t1 as T1
    has = (lambda *names: all((src / n).exists() for n in names))
    out = {
        "series_dares": "faite" if T1.portraits_path(src).exists() else "a_faire",
        "metiers_2030": "faite" if has("Les métiers en 2030 - Les données.xlsx") else "a_faire",
        "api_france_travail": "a_faire",
        "insee_postes": "a_faire",
        "indices_dates": "faite" if has("eloundou_gpts_occ_level.csv", "AIOE_DataAppendix.xlsx",
                                         "aei_2026-06-26_taches_onet_detail.csv") else "a_faire",
        "code_reference": "faite",
        "lift_unite_eec": "a_faire",
    }
    unit = None
    if readme and "écart relatif" in readme:
        unit = "ecart_relatif"
    elif readme and "logarithme" in readme:
        unit = "logarithme"
    return {"etats": out, "lift_unite": unit}


# ------------------------------------------------------------------------------------------------------------ pairs
def tirage(covered: list[str], n: int = N_PAIRES, seed: int = SEED) -> list[str]:
    """v11 5: n codes without replacement among the SORTED covered codes, numpy.random.default_rng(seed)."""
    import numpy as np
    codes = sorted(covered)
    if len(codes) < n:
        return codes
    idx = np.random.default_rng(seed).choice(len(codes), size=n, replace=False)
    return [codes[int(i)] for i in idx]


def paires_digest(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def verdict_paires(paires: list[dict] | None, answers: dict | None) -> dict:
    """v11 5: >= PAIRES_OK « Oui » on the drawn pairs; an answer for a code outside the draw is refused."""
    if not paires:
        return {"etat": "pas_de_tirage"}
    codes = [p["cod"] for p in paires]
    if answers is None:
        return {"etat": "en_attente", "n": len(codes)}
    hors = sorted(set(answers) - set(codes))
    if hors:
        return {"etat": "refuse", "hors_tirage": hors[:20]}
    rep = {c: answers[c] for c in codes if answers.get(c) in ("oui", "non")}
    if len(rep) < len(codes):
        return {"etat": "incomplet", "repondues": len(rep), "n": len(codes)}
    k = sum(1 for v in rep.values() if v == "oui")
    lo, hi = wilson(k, len(codes))
    return {"etat": "reussi" if k >= PAIRES_OK else "echoue", "oui": k, "n": len(codes), "ic": [round(lo, 4), round(hi, 4)],
            "non": sorted(c for c, v in rep.items() if v == "non")}


def read_answers(path: Path) -> dict | None:
    """The owner's workbook: the columns « Code Parcoursup » and « Correct ? » (Oui / Non), any order."""
    if not path.exists():
        return None
    import openpyxl
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    ws = wb.worksheets[0]
    rows = list(ws.iter_rows(values_only=True))
    head = [fold(str(x or "")) for x in rows[0]]
    try:
        ic = next(i for i, h in enumerate(head) if h.startswith("code parcoursup"))
        ia = next(i for i, h in enumerate(head) if h.startswith("correct"))
    except StopIteration:
        return {}
    out = {}
    for r in rows[1:]:
        if r[ic] is None:
            continue
        a = fold(str(r[ia] or ""))
        out[str(r[ic]).strip()] = "oui" if a == "oui" else "non" if a == "non" else ""
    return out


# ---------------------------------------------------------------------------------------------------------- compute
def compute(inp: dict, today: date | None = None) -> tuple[dict, dict]:
    """(page figures, detail) from plain inputs (the red team crafts them). See `inputs` for their shape."""
    bad = schema_failures(inp["schemas"])
    if bad:
        return {"version": VERSION, "schema": bad}, {}
    inp = dict(inp)
    by: dict = {}
    for r in inp["ins"]:
        by.setdefault((r["pid"], r["type"]), []).append(r)
    inp["ins_by"] = by
    cells = {cod: formation_cell(cod, f, inp) for cod, f in inp["forms"].items()}
    cov = coverage(inp["forms"], cells)
    tabs = lift_tables(inp["lift"])
    pis, lost = {}, {"rome_absents": 0, "romes": 0, "metiers_sans_rome": 0}
    with_pi = tot = 0.0
    for cod, f in inp["forms"].items():
        if f["fili"] in HORS_PERIMETRE:
            continue
        tot += f.get("admis") or 0
        om = inp["omega"].get(cod)
        if not om:
            continue
        p, l_ = pi0(om, inp["job_romes"], tabs)
        for k in lost:
            lost[k] += l_[k]
        if p:
            pis[cod] = p
            with_pi += f.get("admis") or 0
    prof = profession_families(inp["lift"], tabs)
    nat = national_check(inp["ins"])
    paires = inp.get("paires")
    res = {"version": VERSION, "campagne": inp.get("campagne"), "dates": inp.get("dates") or {},
           "lift_empreinte": inp.get("lift_empreinte"),
           "lift_alerte": lift_alert((inp.get("dates") or {}).get("lift"), today or date.today()),
           "couverture": cov,
           "national": nat, "national_tous": national_all(inp["ins"]),
           "passage2": {"formations": len(pis), "part_admis": round(with_pi / tot, 4) if tot else None, **lost,
                        "familles": len({r for p in pis.values() for r in p})},
           "passage3": {k: v for k, v in prof.items() if k != "table"},
           "paires": verdict_paires(paires, inp.get("reponses")),
           "sept": sept(Path(inp["src"]), inp.get("lift_readme")) if inp.get("src") else None,
           "raisons": _count(cells, inp["forms"]),
           "drapeaux": {k: sum(1 for c in cells.values() if c.get("drapeau") == k) for k in ("sans_master", "sans_poursuivants")},
           "ecarts": [k for k, _ in ECARTS]}
    detail = {"cellules": cells, "pi0": pis, "professions": prof["table"]}
    return res, detail


def _count(cells: dict, forms: dict) -> dict:
    out: dict = {}
    for cod, c in cells.items():
        if forms[cod]["fili"] in HORS_PERIMETRE or c.get("e1") is not None:
            continue
        k = f"{forms[cod]['fili']}:{c.get('raison', 'inconnue')}"
        out[k] = out.get(k, 0) + 1
    return dict(sorted(out.items()))


# ------------------------------------------------------------------------------------------------------------ inputs
def _lift_read(path: Path) -> tuple[dict, dict, str | None, str | None]:
    """{file: rows}, {file: header}, the README text, the delivery date (tracker.json)."""
    rows, heads = {}, {}
    with zipfile.ZipFile(path) as z:
        for f in SCHEMA_LIFT:
            text = z.read(LIFT_DIR + f).decode("utf-8")
            rd = csv.DictReader(io.StringIO(text))
            heads[f] = tuple(rd.fieldnames or ())
            rows[f] = list(rd)
        readme = z.read("ia-metiers/README.md").decode("utf-8")
        liv = json.loads(z.read(LIFT_DIR + "tracker.json").decode("utf-8")).get("livraison")
    return rows, heads, readme, liv


def inputs(con, omega: dict, src: Path) -> dict | None:
    """Read everything once from the warehouse being built (raw staging included) and the LIFT pack; None when an input lacks."""
    from . import insertion as INS
    from . import passerelles as PA
    from . import robustesse_regle38 as R38
    from . import staging
    from . import success as SU
    rel = {k: staging.relation(con, k) for k in ("insersup", "inserjeunes_lycee", "inserjeunes_cfa")}
    lift_zip = Path(src) / LIFT_ZIP
    if None in rel.values() or not lift_zip.exists():
        return None
    q = lambda s, a=(): con.execute(s, list(a)).fetchall()   # noqa: E731
    schemas = {k: tuple(r[0] for r in q(f"DESCRIBE SELECT * FROM {v}")) for k, v in rel.items()}
    lift_rows, lift_heads, readme, liv = _lift_read(lift_zip)
    schemas["lift"] = lift_heads
    inp = {"schemas": schemas, "lift": lift_rows, "lift_readme": readme, "src": str(src),
           "lift_empreinte": hashlib.sha256(lift_zip.read_bytes()).hexdigest()}
    if schema_failures(schemas):
        return inp
    session = q("SELECT max(session) FROM core.formation_year")[0][0]
    inp["campagne"] = session
    inp["forms"] = {c: {"fili": fi, "admis": a or 0, "titre": t, "etab": e, "ville": v, "contrat": k} for c, fi, a, t, e, v, k in q(
        """SELECT cod_aff_form, any_value(fili), sum(acc_tot), any_value(fil_lib_voe_acc), any_value(g_ea_lib_vx),
                  any_value(ville_etab), any_value(contrat_etab) FROM core.formation_year WHERE session = ? GROUP BY 1""", [session])}
    disc = {d: PA.MASTER_DISCIPLINE.get(SU.fold(d)) for (d,) in q(f"SELECT DISTINCT discipli_lib FROM {rel['insersup']} WHERE discipli_lib IS NOT NULL")}
    ins = []
    metrics = {"nb_sortants": "nb_sortants", "nb_poursuivants": "nb_poursuivants", "tx_sal": "tx_sortants_en_emploi_sal_fr",
               "tx_stable": "tx_sortants_en_emploi_stable", "tx_ns": "tx_sortants_en_emploi_non_sal", "nb_sal": "nb_sortants_en_emploi_sal_fr"}
    cols = [f"{v}_{h}" for v in metrics.values() for h in (12, 18, 24, 30)]
    keys = [f"{k}_{h}" for k in metrics for h in (12, 18, 24, 30)]
    for r in q(f"""SELECT coalesce(id_paysage_actuel, id_paysage), coalesce(uo_lib_actuel, uo_lib), type_diplome_long, diplome,
                          libelle_diplome, etablissement, discipli_lib, promo, {", ".join(f"CAST({c} AS VARCHAR)" for c in cols)}
                   FROM {rel['insersup']}"""):
        d = {"pid": r[0], "uo_lib": r[1], "type": r[2], "diplome": r[3], "libelle": r[4], "uai": r[5],
             "discipline": "meef" if r[2] == "Master MEEF" else disc.get(r[6]), "promo": r[7]}
        for k, v in zip(keys, r[8:]):
            d[k] = num(v)
        ins.append(d)
    inp["ins"] = ins
    ij: dict = {}
    for s, u, lib, etab, t12, t18, t24 in q("""SELECT source, uai, libelle_formation, libelle, taux_emploi_12, taux_emploi_18,
                                                   taux_emploi_24 FROM core.inserjeunes_bts"""):
        ij.setdefault((s, u, lib), []).append({"etab": etab, "taux_emploi_12": t12, "taux_emploi_18": t18, "taux_emploi_24": t24})
    inp["ij"] = ij
    bts: dict = {}
    for c, s, u, lib in q("""SELECT cod_aff_form, ij_source, uai, ij_libelle FROM core.bts_insertion_link
                             WHERE session = ? AND status = 'ok' AND ij_source IS NOT NULL""", [session]):
        bts.setdefault(c, []).append((s, u, lib))
    inp["links"] = {
        "bts": bts,
        "lic": {c: (e, d, p or SU.SIES_PAYSAGE.get(e)) for c, e, d, p in q(
            "SELECT cod_aff_form, etab, discipline, id_paysage FROM core.licence_success_link WHERE session = ?", [session])},
        "but": {c: (e, s, p or SU.SIES_PAYSAGE.get(e)) for c, e, s, p in q(
            "SELECT cod_aff_form, etab, specialite, id_paysage FROM core.but_success_link WHERE session = ?", [session])},
        "ecole": dict(q("SELECT cod_aff_form, id_resolu FROM ref.formation_etablissement")),
    }
    inp["spe"] = INS._spe
    inp["omega"] = omega
    inp["job_romes"] = R38.job_romes(con)
    inp["dates"] = {"insersup": (q(f"SELECT max(date_jeu) FROM {rel['insersup']}")[0][0]),
                    "inserjeunes": (q("SELECT max(annee) FROM core.inserjeunes_bts")[0][0]), "lift": liv}
    p = Path(__file__).resolve().parents[1] / PAIRES_JSON
    if p.exists() and PAIRES_EMPREINTE and paires_digest(p.read_text()) == PAIRES_EMPREINTE:
        inp["paires"] = json.loads(p.read_text())["paires"]
        inp["reponses"] = read_answers(Path(src) / PAIRES_VERIF)
    return inp


def build(con, textes: Path | None, omega: dict, src: Path, keep: dict | None = None) -> dict:
    """r11_socle (page figures) and r11_detail (zlib JSON) beside the warehouse; a missing input stores what lacks."""
    import zlib
    inp = inputs(con, omega, Path(src))
    if inp is None:
        res, detail = {"version": VERSION, "absent": True}, {}
    else:
        res, detail = compute(inp)
    if keep is not None:                         # v12 3: the ladder's level A is this socle's cell
        keep.update(inp=inp, detail=detail)
    blob = json.dumps(res, ensure_ascii=False, sort_keys=True)
    packed = zlib.compress(json.dumps(detail, ensure_ascii=False, sort_keys=True, default=list).encode(), 9)
    key = f"v11_{VERSION}"

    def write(c, p):
        c.execute(f"CREATE OR REPLACE TABLE {p}r11_socle (cle VARCHAR, data VARCHAR)")
        c.execute(f"INSERT INTO {p}r11_socle VALUES (?, ?)", [key, blob])
        c.execute(f"CREATE OR REPLACE TABLE {p}r11_detail (cle VARCHAR, data BLOB)")
        c.execute(f"INSERT INTO {p}r11_detail VALUES (?, ?)", [key, packed])

    if textes is not None and Path(textes).exists():
        import duckdb
        from . import rapports as RP
        for t in ("r11_socle", "r11_detail"):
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
    return {"v11": not (res.get("absent") or res.get("schema"))}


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
            from . import robustesse as RJ
            c, p = RJ._src(con)
            if c is None:
                return None
        row = c.execute(f"SELECT data FROM {p}{table} WHERE cle = ?", [f"v11_{VERSION}"]).fetchone()
    except Exception:  # noqa: BLE001
        return None
    return row[0] if row else None


def stored(con=None) -> dict | None:
    d = _read("r11_socle", con)
    return json.loads(d) if d else None


def detail(con=None) -> dict | None:
    import zlib
    d = _read("r11_detail", con)
    return json.loads(zlib.decompress(d)) if d else None
