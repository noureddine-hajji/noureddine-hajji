"""Robustesse 2035, pre-registration v51: the 2035 projection of the job families and of the formations.

Computed ONCE by `scripts/projection_v51_calcul.py` (never by the site), only when the gate of v50 is open, on the pinned
warehouse. The site reads the two written files (method page only): `demande-offre-projection.json` (families, summaries) is
served; `demande-offre-projection-formations.json` (one row per formation) is not (bundle headroom, v51 8), the page prints its
digest and summary.

Layers:
- inputs (`entrees`): what v51 2 takes as published, recomputes once on the v47 bridge, or reads in the warehouse;
- formations (`prepare_formations`): deterministic arrays (entry-year candidates, G_sort parameters, π support);
- one simulation (`simule`): per block of 500 formations and chunk of draws, m_k, υ, the candidate paths, G_sort, π̃,
  the family inflow deviation (v51 3.2) and the outlook V[k] (v51 5);
- family outputs (`sorties_familles`): stock N39 / NT / Ñ, tension, centiles, E2;
- sensitivities (v51 6), Sobol indices and the « dépendante de la méthode » bootstrap (v51 7).

Precisions taken while writing the code, committed BEFORE the single run (`PRECISIONS`, also written in the output)."""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

import numpy as np

from . import robustesse_demande_offre as D

VERSION = "rm58"
ROOT = D.ROOT
DOC = ROOT / "docs" / "robustesse" / "preenregistrement-v58.md"     # the rerun follows v51 to v58
from .robustesse_projection_gel import (EMPREINTE_PROJECTION, EMPREINTE_PROJECTION_FORMATIONS,  # noqa: E402,F401
                                        PROJECTION, PROJECTION_FORMATIONS, stored)
TENSION_CONCOURS = ROOT / "docs" / "robustesse" / "tension-concours.json"
LIFT_OFFRES = ROOT / "data" / "sources" / "epoque" / "offres_ia_share_2026-12-13.csv"

ENTREPOT_TAG = "entrepot-2026-12-15-587b73b2c012"      # v51 1: the only warehouse the run accepts
ENTREPOT_SHA = "c87cea6e8eeaf5cd62548786dbd85b997867fe3323a34e671cf461766e90c513"

ANNEE_REF = 2024                                       # v51 3.2: N39[2024] = L[2024]; ΔG is measured from G_sort[2024]
SORTIES = tuple(range(2024, 2036))                     # exit years computed (2024 = reference, 2025-2035 published)
PREMIERE_ENTREE = 2019                                 # exit 2024 - the longest duration (5)
UPS_ANNEES = tuple(range(2026, 2036))                  # v51 4 / precision 3: υ columns 2026..2035
BLOC = 500                                             # v29 4: blocks of 500 formations, chunks of 500 draws
PAQUET = 500
N = D.N_TIRAGES                                        # 10,000 (v8)
N_SENS = 2000                                          # v51 6: the first 2,000 draws of the reference
TM_SENS = 2026.0
CONC_SENS = D.CONCENTRATION_SENSIBILITE                # (2, 20)
SIGMA_SENS = D.SIGMA_SENSIBILITE                       # (0.1, 0.2, 0.3)
SOBOL_N = 2048                                         # v51 7
SOBOL_PAQUET = 512
SOBOL_BOOT = 200
SOBOL_SEUIL = 0.90
SOBOL_CLES = (7, 8, 9)                                 # matrices A and B, bootstrap
P_FAMILLES = ("P0Z", "P1Z", "P2Z", "P4Z")             # v51 3.3: levels drawn from v42's calage
CENTILES = D.CENTILES
FENETRE_V = D.E2_FENETRE                               # 2031..2035
GROUPE_CLES = {                                        # v29 4: which drawn arrays belong to which group (Sobol)
    "technologie": ("lambda_ia", "rho", "D", "t_m"),
    "macro": ("s_bc", "s_cr", "erreur_g", "n", "eta"),
    "demographie": (),
    "comportement": ("rho_c", "h", "psi3"),
    "mesure": ("u", "ten_P"),
    "structure": (),                                   # π̃ only, drawn per formation
}
PRECISIONS = (
    "Une formation dont la dernière campagne publiée compte 0 candidat (ou qui en est absente) garde 0 candidat cette année-là "
    "et ensuite ; les années publiées avant gardent leurs candidats (la version 35 garde un 0 publié). Une formation sans "
    "aucune campagne avec des candidats a des sortants nuls toutes les années.",
    "Pour une année d'entrée publiée manquante entre deux campagnes publiées, la dernière valeur publiée avant elle sert ; avant la "
    "première campagne, la première valeur publiée (version 29).",
    "Dans chaque bloc et chaque paquet, m_k est tiré en un tableau (tirages, formations), puis υ en un tableau (tirages, "
    "formations, années 2026 à 2035) ; une formation dont la dernière campagne est 2026 (MonMaster) n'utilise que les colonnes "
    "2027 à 2035 : la loi de chaque année est la même.",
    "Une formation sans part d'accès publiée (p absent) a des sortants nuls, comme dans le code de la version 39.",
    "Une répartition π̃ dont tous les tirages gamma valent 0 (concentration faible) prend la répartition déclarée π.",
    "La perspective d'une formation sans sortie (prépa, PASS, L.AS) lit aussi les métiers de sa fiche ; ses sortants sont nuls.",
    "Le type de ρ_C est « master » pour MonMaster, sinon la filière ; un type sans loi publiée prend « _defaut ».",
    "Une loi de ρ_C dont la probabilité d'être dans [0 ; 0,99] est sous 10⁻³ (les prépas : 7,8 × 10⁻⁷) est tirée par inversion "
    "de sa fonction de répartition : c'est la même loi, le tirage par rejet ne finirait pas.",
    "Un type de formation sans résidu υ publié tire υ avec un écart-type nul.",
    "Version 52 : la dernière campagne d'une formation est la sienne (MonMaster : la dernière session de son code) ; absente de "
    "la dernière campagne de sa source, elle a 0 candidat à partir de l'année qui suit.",
    "Version 54 : chaque formation est rattachée à une ligne de la table validée par la table figée "
    "docs/robustesse/liens-v52-proposes.csv (empreinte dans robustesse_liens) ; la ligne décide pour toutes ses formations, "
    "même quand les codes proposés à l'une d'elles différaient de ceux de la ligne (28 formations).",
    "Version 54 : π d'une formation nouvellement reliée est tiré avec un générateur à part (clé du groupe « structure » suivie "
    "de 54), même loi et même graine ; les tirages des formations déjà reliées restent ceux de la version 53.",
    "Version 54, section 4 : un « DN MADE » (intitulé de la fiche) rangé avec les BPJEPS prend le type « autre_sans_duree » et "
    "τ = 3 ; une formation de la feuille « Sans lien » dont la ligne est une année préparatoire ou un diplôme d'établissement "
    "(« Diplôme d'Etablissement », « Diplôme d'Université ») sans aucune source garde son type et n'a plus de sortie (τ absent).",
    "Version 54 : υ et le résumé comparé à la version 39 sont lus avant les liens et les types corrigés.",
    "Version 55 : le type écrit dans chaque ligne par formation et dans le résumé par type est le type de diplôme classé (celui "
    "du résumé des sortants) ; la loi de ρ_C suit toujours la filière.",
    "Version 56 : une formation du fichier des reprises dont les codes n'atteignent aucune des familles du modèle (B1302 et "
    "B1402 ne mènent qu'aux artisans, K0Z, hors des 81 familles) reste sans lien et garde sa sortie ; elle est comptée.",
    "Version 56 : les liens repris sont appliqués après ceux de la version 54 ; π d'une formation reliée par la version 56 est "
    "tiré avec un générateur à part (clé du groupe « structure » suivie de 56), même loi et même graine.",
    "Version 57 : V d'une formation qui emprunte est, à chaque tirage, la moyenne simple des V de ses formations d'arrivée (ou "
    "Σ Δln L de la famille d'arrivée) ; aucun π n'est tiré pour elle, donc aucun tirage des autres formations ne bouge. Elle "
    "reste sans sortie et hors des résumés (centiles par type, sensibilités, comptes de Sobol) ; ses indices de Sobol et sa "
    "marque « dépendante » lisent ses V empruntées, colonne par colonne.",
)

# v52 2: the only fields the rerun may change against the v51 run kept apart (paths with « * » for any key)
V52_CHAMPS_MOBILES = (
    ("familles", "*", "stock"), ("familles", "*", "niveau_tension"), ("familles", "*", "variation_tension"),
    ("sensibilites", "*", "familles", "*", "stock_2035_median"),
    ("sensibilites", "*", "familles", "*", "variation_tension_2035_mediane"),
    ("preenregistrement",), ("version",), ("precisions",),
)


def ecarts_v52(ancien, nouveau, chemin: tuple = ()) -> list[str]:
    """v52 2: every path where the rerun differs from the v51 run outside V52_CHAMPS_MOBILES (empty = allowed)."""
    def mobile(c):
        return any(len(m) == len(c) and all(a == "*" or a == b for a, b in zip(m, c)) for m in V52_CHAMPS_MOBILES)
    if mobile(chemin):
        return []
    if isinstance(ancien, dict) and isinstance(nouveau, dict):
        out = [".".join(chemin + (k,)) for k in sorted(set(ancien) ^ set(nouveau))]
        for k in sorted(set(ancien) & set(nouveau)):
            out += ecarts_v52(ancien[k], nouveau[k], chemin + (k,))
        return out
    if isinstance(ancien, list) and isinstance(nouveau, list) and len(ancien) == len(nouveau):
        out = []
        for i, (a, b) in enumerate(zip(ancien, nouveau)):
            out += ecarts_v52(a, b, chemin + (str(i),))
        return out
    return [] if ancien == nouveau else [".".join(chemin) or "(racine)"]


def ecarts_v53(ancien, nouveau, absents: set, formations: bool = False) -> list[str]:
    """v53 2: v52's list plus, in the formations file, `G_sort` of the formations absent from their source's latest campaign."""
    if not formations:
        return ecarts_v52(ancien, nouveau)
    out = []
    a_rows, n_rows = ancien.get("formations") or {}, nouveau.get("formations") or {}
    reste_a = {k: v for k, v in ancien.items() if k != "formations"}
    reste_n = {k: v for k, v in nouveau.items() if k != "formations"}
    out += ecarts_v52(reste_a, reste_n)
    out += [f"formations.{k}" for k in sorted(set(a_rows) ^ set(n_rows))]
    for k in sorted(set(a_rows) & set(n_rows)):
        ra, rn = dict(a_rows[k]), dict(n_rows[k])
        if k in absents:
            ra.pop("G_sort", None)
            rn.pop("G_sort", None)
        out += [f"formations.{k}.{e}" for e in ecarts_v52(ra, rn)]
    return out


def absents_derniere(F: list[dict]) -> set:
    """v52 1 / v53 2: the formations whose own last campaign precedes their source's latest campaign."""
    last_src: dict = {}
    for f in F:
        if f["C"]:
            last_src[f["source"]] = max(last_src.get(f["source"], 0), max(int(s) for s in f["C"]))
    return {f["cle"] for f in F if f.get("derniere") is not None and int(f["derniere"]) < last_src.get(f["source"], 0)}


# v54 section 6: the fields the rerun may change against the published v53 run
V54_CHAMPS_MOBILES = V52_CHAMPS_MOBILES + (
    ("formations",), ("sobol", "dependantes"), ("sobol", "formations_reliees"), ("sensibilites", "*", "formations"),
)
V54_NOUVELLES_CLES = ("liens_v54",)
V54_LIGNE_NOUVELLE = ("lie", "variation_metiers", "E2", "trois_groupes", "dependante")
V54_LIGNE_RETYPEE = ("type", "G_sort")


def ecarts_v54(ancien, nouveau, nouvelles: set, retypees: set, formations: bool = False) -> list[str]:
    """v54 6: every difference with the v53 run outside π, the linked list, the corrected types and what follows from them."""
    def ecarts(a, b, mobiles):
        def mobile(c):
            return any(len(m) == len(c) and all(x == "*" or x == y for x, y in zip(m, c)) for m in mobiles)

        def rec(x, y, ch):
            if mobile(ch):
                return []
            if isinstance(x, dict) and isinstance(y, dict):
                out = [".".join(ch + (k,)) for k in sorted(set(x) ^ set(y))]
                for k in sorted(set(x) & set(y)):
                    out += rec(x[k], y[k], ch + (k,))
                return out
            if isinstance(x, list) and isinstance(y, list) and len(x) == len(y):
                out = []
                for i, (u, v) in enumerate(zip(x, y)):
                    out += rec(u, v, ch + (str(i),))
                return out
            return [] if x == y else [".".join(ch) or "(racine)"]
        return rec(a, b, ())
    if not formations:
        b = {k: v for k, v in nouveau.items() if k not in V54_NOUVELLES_CLES}
        return ecarts(ancien, b, V54_CHAMPS_MOBILES)
    out = []
    a_rows, n_rows = ancien.get("formations") or {}, nouveau.get("formations") or {}
    out += ecarts({k: v for k, v in ancien.items() if k != "formations"},
                  {k: v for k, v in nouveau.items() if k != "formations"}, (("preenregistrement",), ("version",)))
    out += [f"formations.{k}" for k in sorted(set(a_rows) ^ set(n_rows))]
    for k in sorted(set(a_rows) & set(n_rows)):
        libres = (V54_LIGNE_NOUVELLE if k in nouvelles else ()) + (V54_LIGNE_RETYPEE if k in retypees else ())
        ra = {c: v for c, v in a_rows[k].items() if c not in libres}
        rn = {c: v for c, v in n_rows[k].items() if c not in libres}
        out += [f"formations.{k}.{e}" for e in ecarts(ra, rn, ())]
    return out


# v55 3: the only fields the rerun may change against the published v54 run
V55_CHAMPS_MOBILES = (("formations", "par_type"), ("preenregistrement",), ("version",), ("precisions",))
V55_LIGNE = ("type",)

# v56 6: the fields the rerun may change against the published v55 run
V56_CHAMPS_MOBILES = V54_CHAMPS_MOBILES
V56_NOUVELLES_CLES = ("liens_v56",)
V56_LIGNE_NOUVELLE = V54_LIGNE_NOUVELLE
V56_LIGNE_SANS_SORTIE = ("G_sort",)


def _ecarts_arbre(a, b, mobiles) -> list[str]:
    """Every path where a and b differ, outside the mobile paths (« * » = any key)."""
    def mobile(c):
        return any(len(m) == len(c) and all(x == "*" or x == y for x, y in zip(m, c)) for m in mobiles)

    def rec(x, y, ch):
        if mobile(ch):
            return []
        if isinstance(x, dict) and isinstance(y, dict):
            out = [".".join(ch + (k,)) for k in sorted(set(x) ^ set(y))]
            for k in sorted(set(x) & set(y)):
                out += rec(x[k], y[k], ch + (k,))
            return out
        if isinstance(x, list) and isinstance(y, list) and len(x) == len(y):
            out = []
            for i, (u, v) in enumerate(zip(x, y)):
                out += rec(u, v, ch + (str(i),))
            return out
        return [] if x == y else [".".join(ch) or "(racine)"]
    return rec(a, b, ())


def ecarts_v56(ancien, nouveau, nouvelles: set, sans_sortie: set, formations: bool = False) -> list[str]:
    """v56 6: every difference with the v55 run outside π and the linked list, the exits removed by section 4 and what follows
    from them (the families' stock and tension, the per-type summary, Sobol's linked list, the new rows' own figures)."""
    if not formations:
        return _ecarts_arbre(ancien, {k: v for k, v in nouveau.items() if k not in V56_NOUVELLES_CLES}, V56_CHAMPS_MOBILES)
    a_rows, n_rows = ancien.get("formations") or {}, nouveau.get("formations") or {}
    out = _ecarts_arbre({k: v for k, v in ancien.items() if k != "formations"},
                        {k: v for k, v in nouveau.items() if k != "formations"}, (("preenregistrement",), ("version",)))
    out += [f"formations.{k}" for k in sorted(set(a_rows) ^ set(n_rows))]
    for k in sorted(set(a_rows) & set(n_rows)):
        libres = (V56_LIGNE_NOUVELLE if k in nouvelles else ()) + (V56_LIGNE_SANS_SORTIE if k in sans_sortie else ())
        out += [f"formations.{k}.{e}" for e in _ecarts_arbre({c: v for c, v in a_rows[k].items() if c not in libres},
                                                             {c: v for c, v in n_rows[k].items() if c not in libres}, ())]
    return out


V57_CHAMPS_MOBILES = (("preenregistrement",), ("version",), ("precisions",), ("formations", "par_type", "*", "sans_lien"))
V57_NOUVELLES_CLES = ("emprunts_v57",)
V57_LIGNE_EMPRUNT = ("lie", "variation_metiers", "E2", "trois_groupes", "dependante", "emprunt")


def ecarts_v57(ancien, nouveau, emprunteuses: set, formations: bool = False) -> list[str]:
    """v57 4: every difference with the v56 run outside the borrowers' own rows (section 2), the per-type count of formations
    without link nor exit, and the new `emprunts_v57` counts."""
    if not formations:
        return _ecarts_arbre(ancien, {k: v for k, v in nouveau.items() if k not in V57_NOUVELLES_CLES}, V57_CHAMPS_MOBILES)
    a_rows, n_rows = ancien.get("formations") or {}, nouveau.get("formations") or {}
    out = _ecarts_arbre({k: v for k, v in ancien.items() if k != "formations"},
                        {k: v for k, v in nouveau.items() if k != "formations"}, (("preenregistrement",), ("version",)))
    out += [f"formations.{k}" for k in sorted(set(a_rows) ^ set(n_rows))]
    for k in sorted(set(a_rows) & set(n_rows)):
        libres = V57_LIGNE_EMPRUNT if k in emprunteuses else ()
        out += [f"formations.{k}.{e}" for e in _ecarts_arbre({c: v for c, v in a_rows[k].items() if c not in libres},
                                                             {c: v for c, v in n_rows[k].items() if c not in libres}, ())]
    return out


def ecarts_v55(ancien, nouveau, formations: bool = False) -> list[str]:
    """v55 3: every difference with the v54 run outside `par_type` (families file) and each row's `type` (formations file)."""
    def rec(x, y, ch, mobiles):
        if any(len(m) == len(ch) and all(a == "*" or a == b for a, b in zip(m, ch)) for m in mobiles):
            return []
        if isinstance(x, dict) and isinstance(y, dict):
            out = [".".join(ch + (k,)) for k in sorted(set(x) ^ set(y))]
            for k in sorted(set(x) & set(y)):
                out += rec(x[k], y[k], ch + (k,), mobiles)
            return out
        if isinstance(x, list) and isinstance(y, list) and len(x) == len(y):
            out = []
            for i, (u, v) in enumerate(zip(x, y)):
                out += rec(u, v, ch + (str(i),), mobiles)
            return out
        return [] if x == y else [".".join(ch) or "(racine)"]
    if not formations:
        return rec(ancien, nouveau, (), V55_CHAMPS_MOBILES)
    mob = (("preenregistrement",), ("version",), ("formations", "*", "type"))
    return rec(ancien, nouveau, (), mob)


def applique_liens_v54(con, fams: list[dict], F: list[dict], liens: dict | None = None,
                       sans_sortie: set | None = None, props: dict | None = None,
                       labels: dict | None = None) -> tuple[list[dict], dict]:
    """v54 3-5: copies of the formations with the validated links (π of a formation without one, rules 1-4) and the corrected
    types of section 4. Returns (formations, counts); `nouveau` marks a newly linked formation, `retype` a corrected one."""
    from . import robustesse_liens as LI
    liens = LI.liens(con, fams) if liens is None else liens
    sans_sortie = LI.sans_sortie() if sans_sortie is None else sans_sortie
    props = LI.proposes() if props is None else props
    lab = labels if labels is not None else dict(con.execute(
        "SELECT cod_aff_form, any_value(lib_for_voe_ins) FROM core.formation_year GROUP BY 1").fetchall())
    out, cpt = [], {"statuts": {}, "nouvelles": 0, "dn_made": 0, "sans_sortie": 0,
                    "codes_sans_famille": 0, "cibles_non_atteintes": {}}
    for f in F:
        g = dict(f)
        k = str(f["cle"])
        li = liens.get(k)
        if li is not None:
            cpt["statuts"][li["statut"]] = cpt["statuts"].get(li["statut"], 0) + 1
            cpt["codes_sans_famille"] += int(li.get("codes_sans_famille") or 0)
            for c in li.get("cibles_non_atteintes") or ():
                cpt["cibles_non_atteintes"][c] = cpt["cibles_non_atteintes"].get(c, 0) + 1
            if li["pi"] and not f.get("pi"):
                g["pi"] = dict(li["pi"])
                g["nouveau"] = True
                cpt["nouvelles"] += 1
        if f["source"] == "parcoursup" and f["type"] == "BPJEPS_CS" and "DN MADE" in str(lab.get(f["cle"]) or ""):
            g["type"], g["tau"], g["retype"] = "autre_sans_duree", 3, True
            cpt["dn_made"] += 1
        pr = props.get(k)
        if pr is not None and pr[0] == LI.SANS_LIEN_FEUILLE and tuple(pr[1:3]) in sans_sortie:
            g["tau"], g["retype"] = None, True
            cpt["sans_sortie"] += 1
        out.append(g)
    cpt["cibles_non_atteintes"] = dict(sorted(cpt["cibles_non_atteintes"].items()))
    cpt["statuts"] = dict(sorted(cpt["statuts"].items()))
    return out, cpt


def applique_liens_v56(con, fams: list[dict], F: list[dict], liens: dict | None = None,
                       verifier: str | None = None) -> tuple[list[dict], dict]:
    """v56 2-4: copies of the formations with the owner's reprised links (π where it was empty) and the « sans double compte »
    formations without an exit. Every key of the file must be a formation without a link, else nothing is read. Returns
    (formations, counts); `nouveau56` marks a formation linked here, `retype56` one that loses its exit."""
    from . import robustesse_liens as LI
    liens = LI.liens_v56(con, fams) if liens is None else liens
    par_cle = {str(f["cle"]): f for f in F}
    absentes = sorted(k for k in liens if k not in par_cle)
    if absentes:
        raise Refus(f"version 56 : formation absente de la projection : {absentes[0]}")
    deja = sorted(k for k in liens if par_cle[k].get("pi"))
    if deja:
        raise Refus(f"version 56 : formation déjà reliée : {deja[0]}")
    cpt = {"statuts": {}, "par_feuille": {}, "confiance": {}, "nouvelles": 0, "sans_sortie": 0, "codes": 0,
           "codes_sans_famille": 0, "replis_niveau": 0, "niveau_lu": 0}
    out = []
    for f in F:
        g = dict(f)
        li = liens.get(str(f["cle"]))
        if li is not None:
            st = li["statut"]
            cpt["statuts"][st] = cpt["statuts"].get(st, 0) + 1
            fe = cpt["par_feuille"].setdefault(li["feuille"], {})
            fe[st] = fe.get(st, 0) + 1
            c = li.get("confiance") or "non dite"
            cpt["confiance"][c] = cpt["confiance"].get(c, 0) + 1
            for k in ("codes", "codes_sans_famille", "replis_niveau"):
                cpt[k] += int(li.get(k) or 0)
            cpt["niveau_lu"] += int(bool(li.get("niveau_lu")))
            if st == "relie":
                g["pi"], g["nouveau56"] = dict(li["pi"]), True
                cpt["nouvelles"] += 1
            elif st == "sans_sortie":
                g["tau"], g["retype56"] = None, True
                cpt["sans_sortie"] += 1
        out.append(g)
    for k in ("statuts", "confiance"):
        cpt[k] = dict(sorted(cpt[k].items()))
    cpt["a_verifier"] = LI.lignes_a_verifier() if verifier is None else verifier
    cpt["par_feuille"] = {k: dict(sorted(v.items())) for k, v in sorted(cpt["par_feuille"].items())}
    return out, cpt


# v57 3: the arrival of each formation that borrows (section 3), fixed before the run
V57_MHR = ("Mise à niveau", "Hôtellerie restauration")              # (form_lib_voe_acc, fil_lib_voe_acc) of the borrowers
V57_BTS_MHR = ("BTS - Services", "Management en hôtellerie restauration")
V57_CUPGE = "36350"
V57_CUPGE_ARRIVEES = ("35541", "35543", "36346")
V57_CUPGE_MOTS = ("informatique", "mathematiques")
V57_PPPE = ("36321", "45906")
V57_PPPE_FAMILLE = "W0Z"                                          # ROME K2106 « Enseignement des écoles » -> W0Z80
V57_CONFIANCE = "faible"


def _pli(x) -> str:
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", str(x or "")) if unicodedata.category(c) != "Mn").lower()


def emprunts_v57(con, F: list[dict], codes: list[str], session=None) -> tuple[dict, dict]:
    """v57 2-3: {key: {"vers": [keys] | "famille": code, "regle", "confiance"}} for the 60 formations v56 left without exit,
    and their counts. Every « retype56 » formation must be one of the three groups; an arrival absent, unlinked or without
    exit stops the run (Refus)."""
    q = "SELECT CAST(cod_aff_form AS VARCHAR), cod_uai, form_lib_voe_acc, fil_lib_voe_acc FROM core.formation_year WHERE session = "
    q += "?" if session is not None else "(SELECT max(session) FROM core.formation_year)"
    info = {r[0]: r[1:] for r in con.execute(q, [session] if session is not None else []).fetchall()}
    par_cle = {str(f["cle"]): f for f in F}
    relie = {c for c, f in par_cle.items() if f.get("pi")}             # v58 2: linked; no exit of its own needed
    out, cpt = {}, {"formations": 0, "par_regle": {}, "arrivees": 0}
    for c in sorted(c for c, f in par_cle.items() if f.get("retype56")):
        uai, form, fil = info.get(c, (None, None, None))
        if (form, fil) == V57_MHR:
            vers = sorted(k for k, (u, fo, fl) in info.items() if u == uai and (fo, fl) == V57_BTS_MHR and k in par_cle)
            e = {"vers": vers, "regle": "mise_a_niveau_bts_mhr"}
        elif c == V57_CUPGE:
            vers = sorted(k for k, (u, fo, fl) in info.items() if u == uai and k != c and k in par_cle
                          and any(m in _pli(fl).split() for m in V57_CUPGE_MOTS))
            if tuple(vers) != V57_CUPGE_ARRIVEES:
                raise Refus(f"version 57 : arrivées du CUPGE {c} : {vers}, attendues {list(V57_CUPGE_ARRIVEES)}")
            e = {"vers": vers, "regle": "cupge_licence"}
        elif c in V57_PPPE:
            if V57_PPPE_FAMILLE not in codes:
                raise Refus(f"version 57 : famille {V57_PPPE_FAMILLE} absente")
            e = {"famille": V57_PPPE_FAMILLE, "regle": "pppe_professeur_ecoles"}
        else:
            raise Refus(f"version 57 : formation sans sortie hors des trois groupes : {c}")
        if "vers" in e:
            if not e["vers"]:
                raise Refus(f"version 57 : aucune formation d'arrivée pour {c}")
            bad = [k for k in e["vers"] if k not in relie]
            if bad:
                raise Refus(f"version 58 : formation d'arrivée sans lien : {bad[0]}")
            cpt["arrivees"] += len(e["vers"])
        e["confiance"] = V57_CONFIANCE
        out[c] = e
        cpt["formations"] += 1
        cpt["par_regle"][e["regle"]] = cpt["par_regle"].get(e["regle"], 0) + 1
    cpt["par_regle"] = dict(sorted(cpt["par_regle"].items()))
    return out, cpt


def resume_par_type(types: list, cles: list, lie, emp: dict) -> dict:
    """Formations and those without link per type; a v57 borrower has a (borrowed) outlook, so it is not « sans lien »."""
    out: dict = {}
    for t, c, ok in zip(types, cles, lie):
        d = out.setdefault(t, {"n": 0, "sans_lien": 0})
        d["n"] += 1
        d["sans_lien"] += int(not ok and str(c) not in emp)
    return out


def emprunte(V: np.ndarray, cles: list, S: np.ndarray, codes: list[str], emp: dict) -> np.ndarray:
    """v57 2: the borrowed V per (draw, borrower), borrowers in sorted key order: the mean of the arrivals' V columns, or the
    arrival family's Σ Δln L (S). An arrival whose V is missing in a draw stops the run."""
    pos = {str(c): i for i, c in enumerate(cles)}
    out = np.empty((V.shape[0], len(emp)), dtype=np.float32)
    for j, c in enumerate(sorted(emp)):
        e = emp[c]
        if "famille" in e:
            out[:, j] = S[:, codes.index(e["famille"])]
        else:
            cols = V[:, [pos[k] for k in e["vers"]]].astype(float)
            if not np.isfinite(cols).all():
                raise Refus(f"version 57 : V absente pour une arrivée de {c}")
            out[:, j] = cols.mean(1)
    return out


class Refus(RuntimeError):
    """A v51 precondition is not met: nothing is written."""


# ------------------------------------------------------------------------------------------------- the gate and the pins

def porte_v50() -> dict:
    """v51 1: the v50 result, its digest checked; its gate must be open."""
    from . import robustesse_v16 as V
    p = Path(V.PORTE_V50_JSON)
    if not p.exists():
        raise Refus("porte de la version 50 : fichier absent")
    body = p.read_bytes()
    if V.EMPREINTE_PORTE_V50 is None or hashlib.sha256(body).hexdigest() != V.EMPREINTE_PORTE_V50:
        raise Refus("porte de la version 50 : empreinte différente de celle enregistrée")
    out = json.loads(body)
    if not (out.get("porte") or {}).get("franchie"):
        raise Refus("porte de la version 50 fermée : aucune projection")
    return out


def entrepot_ok(pointer: Path | None = None, db: Path | None = None) -> None:
    """v51 1: the pinned warehouse only (tag in the pointer AND the file's own digest)."""
    from . import config
    ptr = json.loads((pointer or ROOT / "data" / "entrepot.json").read_text())
    if ptr.get("tag") != ENTREPOT_TAG:
        raise Refus(f"entrepôt {ptr.get('tag')} : la version 51 n'accepte que {ENTREPOT_TAG}")
    h = hashlib.sha256()
    with open(db or config.DB_PATH, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    if h.hexdigest() != ENTREPOT_SHA:
        raise Refus("entrepôt : empreinte de suptracker.duckdb différente de celle gelée par la version 51")


# ------------------------------------------------------------------------------------------------- inputs (v51 2)

def niveaux_p(path: Path | None = None) -> tuple[np.ndarray, np.ndarray]:
    """v51 3.3: the four public-service families' 2025 level (mean, sd) from tension-concours.json, calage.niveaux."""
    c = json.loads((path or TENSION_CONCOURS).read_text())["calage"]["niveaux"]
    return (np.array([c[k]["niveau"] for k in P_FAMILLES], dtype=float),
            np.array([c[k]["ecart_type"] for k in P_FAMILLES], dtype=float))


def entrees(con) -> dict:
    """Everything the projection reads (v51 2), checked against the published v39 result where v51 says so."""
    from . import robustesse_socle as S
    from . import robustesse_t1 as T
    r = D.stored()
    if r is None:
        raise Refus("modules 3.3 et 3.4 : résultat de la version 39 absent")
    if D.stored_pont_v47() is None or D.pont_adopte() != "v47":
        raise Refus("pont de la version 47 absent ou non adopté")
    fams = D.familles(con)
    codes = [f["code"] for f in fams]
    emp47 = D.emploi_familles(fams, pont="v47")
    ys = list(emp47["annees"])
    E = np.asarray(emp47["emploi"], dtype=float)
    L0 = E[:, ys.index(ANNEE_REF)]
    g10 = np.log(L0 / E[:, ys.index(ANNEE_REF - 10)]) / 10
    eta47, sg47 = D.et_eta(emp47), D.sigma_g(fams, emp47, T.metiers2020())
    expo = {"a": dict(r["familles"]["exposition"]["a"]), "se": dict(r["familles"]["exposition"]["se"])}
    nv = D.niveaux_complets() or {}
    niv = nv.get("niveau") or {}
    mu_p, et_p = niveaux_p()
    lois = r["rho_c"]["lois"]
    fo = D.formations(con, fams, (S.detail() or {}).get("cellules") or {})
    F = fo["formations"]
    ups = D.residus_upsilon(F, D.rho_moyens({t: dict(v) for t, v in lois.items()}))
    resume_ok = json.dumps(D.resume_formations(F), sort_keys=True) == json.dumps(r["formations"]["par_type"], sort_keys=True)
    F = avec_derniere(con, F, fo["session"])
    F, liens_v54 = applique_liens_v54(con, fams, F)            # v54: after υ and the v39 summary (precision)
    F, liens_v56 = applique_liens_v56(con, fams, F)            # v56: after v54's links
    emp, emp_cpt = emprunts_v57(con, F, codes, fo["session"])  # v57: who borrows from whom (no π, no draw)
    return {
        "r": r, "fams": fams, "codes": codes, "L0": L0, "g10": g10, "poids": L0,
        "d": np.array([f["d"] for f in fams]), "P": D.postes_a_pourvoir(fams),
        "g": np.array([f["g"] for f in fams]), "beta_bc": np.array([f["beta_bc"] for f in fams]),
        "beta_cr": np.array([f["beta_cr"] for f in fams]),
        "a": np.array([expo["a"][c] for c in codes]), "expo": expo,
        "R": np.array([r["familles"]["R"][c] for c in codes]),
        "eta47": eta47, "sg47": sg47, "eta39": r["eta"], "sg39": r["sigma_g"],
        "lois": lois, "loi_h": r["h"], "ten_P": (mu_p, et_p),
        "niveau2025": np.array([niv.get(c, np.nan) if c not in P_FAMILLES else np.nan for c in codes]),
        "formations": F, "session": fo["session"], "upsilon": ups,
        "upsilon_identique": json.dumps(ups, sort_keys=True) == json.dumps(r["upsilon"], sort_keys=True),
        "resume_identique": resume_ok, "liens_v54": liens_v54, "liens_v56": liens_v56,
        "emprunts_v57": emp, "emprunts_v57_comptes": emp_cpt,
    }


def controles(con, e: dict) -> dict:
    """v51 9 steps 2-3: the prior checks with v39's values must equal the published ones; with v47's, they must pass."""
    from . import robustesse_barriere as B
    fams = e["fams"]
    emp28 = D.emploi_familles(fams)
    poids28 = emp28["emploi"][:, list(emp28["annees"]).index(D.ANNEE_BASE)]
    expo = D.exposition_familles(con, fams)
    Rt = {c: float(v["R"]) for c, v in B.table().items()}
    types = sorted({("master" if f["source"] == "monmaster" else f["fili"]) for f in e["formations"]})
    v39 = D.controles_prealables(fams, expo, Rt, poids28, e["sg39"]["sigma_g"], e["eta39"]["et"], types)
    publie = e["r"]["controles_prealables"]
    if json.dumps(v39, sort_keys=True) != json.dumps(publie, sort_keys=True):
        raise Refus("contrôles préalables : les valeurs de la version 39 ne retrouvent pas le résultat publié")
    rounded = {k: {c: round(v, 4) for c, v in expo[k].items()} for k in ("a", "se")}
    if rounded != e["expo"]:
        raise Refus("exposition : les valeurs publiées ne sont pas l'arrondi du calcul")
    v47 = D.controles_prealables(fams, expo, Rt, e["poids"], e["sg47"]["sigma_g"], e["eta47"]["et"], types)
    return {"version_39": v39, "version_47": v47, "reussis": bool(v47["reussis"])}


# ------------------------------------------------------------------------------------------------- formations (deterministic)

def _type(f: dict) -> str:
    return "master" if f["source"] == "monmaster" else f["fili"]


def derniere_session_masters(con) -> dict:
    """v52 1: each MonMaster code's OWN latest published session (a session published with 0 candidates counts)."""
    return {f"mm:{ifc}": int(s) for ifc, s in con.execute(
        "SELECT ifc, max(CAST(session AS INTEGER)) FROM core.monmaster WHERE ifc IS NOT NULL GROUP BY ifc").fetchall()}


def avec_derniere(con, F: list[dict], session) -> list[dict]:
    """v52 1: copies of the formations with `derniere`, their own latest campaign (Parcoursup: the latest campaign, every
    formation read is in it; MonMaster: its code's latest session). Read by `prepare_formations`, never by version 39."""
    mm = derniere_session_masters(con)
    out = []
    for f in F:
        g = dict(f)
        g["derniere"] = mm[f["cle"]] if f["source"] == "monmaster" else int(session)
        out.append(g)
    return out


def prepare_formations(F: list[dict], codes: list[str], lois: dict, ups: dict, classes: dict | None = None) -> dict:
    """Arrays over the formations sorted by key (v51 4): observed ln C per entry year, start year, type index, G_sort
    parameters, the π support (family index, declared share) padded with -1 / 0, and the B class coded −2..+2 (v51 6)."""
    F = sorted(F, key=lambda f: f["cle"])
    idx = {c: i for i, c in enumerate(codes)}
    last_src: dict = {}
    for f in F:
        if f["C"]:
            last_src[f["source"]] = max(last_src.get(f["source"], 0), max(int(s) for s in f["C"]))
    types = sorted(lois)
    years = list(range(PREMIERE_ENTREE, SORTIES[-1]))           # entry years 2019..2034
    n = len(F)
    lnC = np.full((n, len(years)), np.nan)
    zero = np.zeros(n, dtype=bool)
    zfrom = np.full(n, len(years), dtype=int)
    last = np.zeros(n, dtype=int)
    mk = np.zeros(n)
    mse = np.zeros(n)
    kmax = max([len(f["pi"]) for f in F if f.get("pi")] + [1])
    sup = np.full((n, kmax), -1, dtype=int)
    pis = np.zeros((n, kmax))
    nouveau = np.array([bool(f.get("nouveau")) for f in F], dtype=bool)
    nouveau56 = np.array([bool(f.get("nouveau56")) for f in F], dtype=bool)
    tau = np.zeros(n, dtype=int)
    sortie = np.zeros(n, dtype=bool)
    K = np.full(n, np.inf)
    p = np.zeros(n)
    qd = np.zeros(n)
    qp = np.zeros(n)
    typ = np.zeros(n, dtype=int)
    sd = np.zeros(n)
    cl = np.zeros(n)
    for i, f in enumerate(F):
        t = _type(f)
        t = t if t in lois else "_defaut"
        typ[i] = types.index(t)
        sd[i] = (ups.get(_type(f)) or {}).get("et", 0.0)
        c = {int(s): v for s, v in f["C"].items() if v and v > 0}
        m, s = D.m_k(c)
        src_last = last_src.get(f["source"], max(c) if c else PREMIERE_ENTREE)
        lastc = int(f["derniere"]) if f.get("derniere") is not None else src_last   # v52 1: its OWN latest campaign
        last[i] = lastc
        if m is None:
            zero[i] = True                                       # precision 1: no positive campaign
        else:
            mk[i], mse[i] = m, s
            first = min(c)
            prev = math.log(c[first])
            for j, y in enumerate(years):
                if y > lastc:
                    break
                if y in c:
                    prev = math.log(c[y])
                lnC[i, j] = prev                                 # precision 2 (and v29's back-fill before the first)
            dc = D.derniers_candidats(f)
            if dc > 0:
                lnC[i, years.index(lastc)] = math.log(dc)
            else:
                zfrom[i] = years.index(lastc)                    # precision 1: 0 at the last campaign and after
            if lastc < src_last:                                 # v52 1: absent from the source's latest campaign
                zfrom[i] = min(zfrom[i], years.index(lastc + 1))
        if f["tau"] is not None:
            sortie[i] = True
            tau[i] = int(f["tau"])
        K[i] = np.inf if f["K"] is None else float(f["K"])
        p[i] = float(f["p"] or 0.0)                              # precision 4
        qd[i] = float(f["q_dipl"] or 0.0)
        qp[i] = float(f["q_pours"] or 0.0)
        for j, (fam, w) in enumerate(sorted((f.get("pi") or {}).items())):
            sup[i, j] = idx[fam]
            pis[i, j] = w
        if classes is not None and f["source"] != "monmaster":
            v = classes.get(str(f["cle"]))
            if v:
                cl[i] = float(np.mean([int(ch) for ch in str(v)])) - 3.0
    return {"cles": [f["cle"] for f in F], "types": types, "typ": typ, "sd": sd, "years": years, "lnC": lnC, "zero": zero,
            "last": last, "zfrom": zfrom, "mk": mk, "mse": mse, "sup": sup, "pi": pis, "lie": sup[:, 0] >= 0, "tau": tau, "sortie": sortie,
            "nouveau": nouveau, "nouveau56": nouveau56, "pi_ancien": np.where((nouveau | nouveau56)[:, None], 0.0, pis),
            "K": K, "p": p, "qd": qd, "qp": qp, "cl": cl, "n": n,
            "type_nom": [f["type"] for f in F]}                  # v55 2: the classified diploma type, never `_type`


V54_FLUX = 54                                          # v54 precision: the newly linked formations' π stream
V56_FLUX = 56                                          # v56 6: the formations linked by v56 draw on their own stream


def _gen_formation(groupe: str, bloc: int, paquet: int, cle: int | None = None, v54: bool = False,
                   v56: bool = False) -> np.random.Generator:
    """v29 4 / v51 4: the reference keys (g, bloc, paquet); Sobol's (7 | 8, g, bloc, paquet); v54's new links add 54, v56's 56."""
    g = D.GROUPES.index(groupe)
    key = (g, bloc, paquet) if cle is None else (cle, g, bloc, paquet)
    key = key + (V54_FLUX,) if v54 else key
    key = key + (V56_FLUX,) if v56 else key
    return np.random.Generator(np.random.PCG64(np.random.SeedSequence(D.SEED, spawn_key=key)))


def tire_pi(rng: np.random.Generator, pis: np.ndarray, nd: int, conc: float) -> np.ndarray:
    """v51 4: one Dirichlet π̃ per (draw, formation) on the support π > 0, by normalised gammas; precision 5."""
    alpha = conc * pis
    gam = rng.standard_gamma(alpha[None, :, :], size=(nd,) + alpha.shape)
    s = gam.sum(-1, keepdims=True)
    out = np.divide(gam, s, out=np.broadcast_to(pis, gam.shape).copy(), where=s > 0)
    return out


def chemins_candidats(fp: dict, sl: slice, rc: np.ndarray, m: np.ndarray, ups: np.ndarray,
                      choc_c: np.ndarray | None = None) -> np.ndarray:
    """Candidates C per (draw, formation, entry year 2019..2034): observed up to the last campaign, then
    ln C[s] = (1 − ρ) m + ρ ln C[s − 1] (+ ψ3 σ cl) + υ[s] (v29 2); 0 for a « zero » formation (precision 1)."""
    years = fp["years"]
    nd = m.shape[0]
    obs = fp["lnC"][sl]
    out = np.broadcast_to(obs[None], (nd,) + obs.shape).copy()
    last = fp["last"][sl]
    for j, y in enumerate(years):
        proj = y > last
        if not proj.any() or j == 0:
            continue
        col = UPS_ANNEES.index(y) if y in UPS_ANNEES else None
        u = ups[:, :, col] if col is not None else 0.0
        new = (1.0 - rc) * m + rc * out[:, :, j - 1] + u
        if choc_c is not None:
            new = new + choc_c
        out[:, :, j] = np.where(proj[None, :], new, out[:, :, j])
    C = np.exp(out)
    C[:, fp["zero"][sl], :] = 0.0
    zf = fp["zfrom"][sl]
    C[:, np.arange(C.shape[2])[None, :] >= zf[:, None]] = 0.0
    return np.nan_to_num(C, nan=0.0)


def sortants_annees(fp: dict, sl: slice, C: np.ndarray) -> np.ndarray:
    """G_sort[k, t] for the exit years 2024..2035: entry t − τ (v28 6), min(K, p C) q_dipl (1 − q_pours); 0 without exit."""
    years = fp["years"]
    tau = fp["tau"][sl]
    out = np.zeros(C.shape[:2] + (len(SORTIES),))
    for j, t in enumerate(SORTIES):
        e = t - tau
        col = np.clip(e - years[0], 0, len(years) - 1)
        c = np.take_along_axis(C, col[None, :, None].repeat(C.shape[0], 0), axis=2)[:, :, 0]
        g = np.minimum(fp["K"][sl][None, :], fp["p"][sl][None, :] * c) * fp["qd"][sl][None, :] * (1.0 - fp["qp"][sl][None, :])
        out[:, :, j] = np.where(fp["sortie"][sl][None, :], g, 0.0)
    return out


def simule(fp: dict, tp: dict, S_v: np.ndarray, nF: int, nd: int, conc: float = D.CONCENTRATION_PI, sigma: float = 0.0,
           paquet: int = PAQUET, cle: int | None = None, garder: bool = True, pi_only: bool = False):
    """One pass over every block of formations and chunk of draws (v51 4): returns the family inflow deviation
    Σ π̃ (G_sort[t] − G_sort[2024]) for the steps t = 2024..2034 (draw, family, 11), and, when `garder`, per-formation
    centiles of G_sort (2025..2035) and the outlook V[k] per draw. `pi_only`: only V (Sobol)."""
    n = fp["n"]
    flux = np.zeros((nd, nF, len(SORTIES) - 1))
    Vs = np.full((nd, n), np.nan, dtype=np.float32) if (garder or pi_only) else None
    Gq = np.zeros((n, len(SORTIES) - 1, len(CENTILES)), dtype=np.float32) if (garder and not pi_only) else None
    nb = math.ceil(n / BLOC)
    npq = math.ceil(nd / paquet)
    rho_types = np.stack([tp["rho_c"][t] for t in fp["types"]], axis=1) if not pi_only else None
    for b in range(nb):
        sl = slice(b * BLOC, min(n, (b + 1) * BLOC))
        nf = sl.stop - sl.start
        G_all = np.zeros((nd, nf, len(SORTIES) - 1), dtype=np.float32) if Gq is not None else None
        for q in range(npq):
            d0, d1 = q * paquet, min(nd, (q + 1) * paquet)
            k = d1 - d0
            if not pi_only:
                rngc = _gen_formation("comportement", b, q, cle)
                m = rngc.normal(fp["mk"][sl][None, :], fp["mse"][sl][None, :], (k, nf))
                ups = rngc.normal(0.0, 1.0, (k, nf, len(UPS_ANNEES))) * fp["sd"][sl][None, :, None]
                rc = rho_types[d0:d1][:, fp["typ"][sl]]
                choc = None
                if sigma:
                    choc = tp["psi3"][d0:d1][:, None] * sigma * fp["cl"][sl][None, :]
                C = chemins_candidats(fp, sl, rc, m, ups, choc)
                G = sortants_annees(fp, sl, C)
            rngs = _gen_formation("structure", b, q, cle)
            nv = fp["nouveau"][sl] if "nouveau" in fp else None
            pt = tire_pi(rngs, fp["pi_ancien"][sl] if nv is not None else fp["pi"][sl], k, conc)
            if nv is not None and nv.any():                       # v54: the new links on their own stream
                pn = tire_pi(_gen_formation("structure", b, q, cle, v54=True),
                             np.where(nv[:, None], fp["pi"][sl], 0.0), k, conc)
                pt = np.where(nv[None, :, None], pn, pt)
            n56 = fp["nouveau56"][sl] if "nouveau56" in fp else None
            if n56 is not None and n56.any():                     # v56: the reprised links on their own stream
                pn = tire_pi(_gen_formation("structure", b, q, cle, v56=True),
                             np.where(n56[:, None], fp["pi"][sl], 0.0), k, conc)
                pt = np.where(n56[None, :, None], pn, pt)
            sup = fp["sup"][sl]
            lie = sup >= 0
            supc = np.where(lie, sup, 0)
            if not pi_only:
                dG = G[:, :, :-1] - G[:, :, [0]]                   # steps 2024..2034, deviation to 2024
                W = np.zeros((k, nf, nF))
                for j in range(sup.shape[1]):
                    np.add.at(W, (slice(None), np.arange(nf)[lie[:, j]], supc[lie[:, j], j]),
                              pt[:, lie[:, j], j])
                flux[d0:d1] += np.einsum("dnf,dnt->dft", W, dG, optimize=True)
                if G_all is not None:
                    G_all[d0:d1] = G[:, :, 1:]
            if Vs is not None:
                v = (S_v[d0:d1][:, supc] * np.where(lie[None], pt, 0.0)).sum(-1)
                v[:, ~lie[:, 0]] = np.nan
                Vs[d0:d1, sl] = v
        if G_all is not None:
            Gq[sl] = np.percentile(G_all, CENTILES, axis=0).transpose(1, 2, 0)
    return flux, Gq, Vs


# ------------------------------------------------------------------------------------------------- families

def trajectoires(e: dict, tp: dict) -> tuple[np.ndarray, np.ndarray]:
    """Δln L and the AI shock per (draw, family, year 2025..2035) (brief 3.1, v27-v29)."""
    L = D.lambda_familles(tp["lambda_ia"], e["R"], e["a"], tp["u"])
    Lb = D.lambda_moyen(L, e["poids"])
    dA = D.delta_A(tp["D"], tp["t_m"])
    ch = D.choc_ia(L, Lb, tp["rho"], dA)
    z = D.z_familles(tp["s_bc"], tp["s_cr"], e["beta_bc"], e["beta_cr"])
    return D.delta_ln_emploi(e["g"], tp["erreur_g"], z, ch, tp["n"]), ch


def somme_fenetre(dl: np.ndarray) -> np.ndarray:
    """Σ(2031..2035) Δln L per (draw, family)."""
    m = np.array([FENETRE_V[0] <= a <= FENETRE_V[1] for a in D.ANNEES])
    return dl[:, :, m].sum(-1)


def stock_v51(e: dict, flux: np.ndarray, eta: np.ndarray) -> dict:
    """v51 3.2: N39 from L[2024] with the posts P and the formations' deviation; NT the 2014-2024 trend; Ñ their log mean."""
    nd = flux.shape[0]
    inflow = e["P"][None, :, None] + flux
    N39 = D.stock(np.broadcast_to(e["L0"], (nd, len(e["L0"]))), e["d"], inflow, eta[:, :, :inflow.shape[-1]])
    if not np.all(N39 > 0):
        raise Refus("stock N39 nul ou négatif dans un tirage : la version 51 arrête le calcul")
    t = np.arange(len(SORTIES))[None, :]
    NT = e["L0"][:, None] * np.exp(e["g10"][:, None] * t)
    Nt = D.combine_v46(N39, NT[None])
    return {"N39": N39, "NT": NT, "N": Nt}


def niveau_2025(e: dict, tp: dict) -> np.ndarray:
    """v51 3.3: the 2025 level per (draw, family): v40-v43 for 77 families, the four public-service families drawn."""
    nd = tp["h"].shape[0]
    lv = np.broadcast_to(e["niveau2025"], (nd, len(e["codes"]))).copy()
    for j, c in enumerate(P_FAMILLES):
        lv[:, e["codes"].index(c)] = tp["ten_P"][:, j]
    return lv


def _q(x: np.ndarray, axis: int = 0) -> np.ndarray:
    return np.percentile(x, CENTILES, axis=axis)


def sorties_familles(e: dict, tp: dict, dl: np.ndarray, ch: np.ndarray, flux: np.ndarray) -> tuple[dict, dict]:
    """v51 5: per family and year 2025..2035, the centiles of L, the cumulated AI shock, Ñ, the tension change and level;
    E2. Returns (published block, the raw arrays a sensitivity summary reads)."""
    st = stock_v51(e, flux, tp["eta"])
    Lp = e["L0"][None, :, None] * np.exp(np.cumsum(dl, axis=-1))
    choc_cum = np.expm1(np.cumsum(ch, axis=-1))
    lnN = np.log(st["N"])
    dlnN = np.diff(lnN, axis=-1)                               # 2025..2035
    var_t = D.variation_tension(tp["h"], dl, dlnN)
    lvl = niveau_2025(e, tp)[:, :, None] + var_t
    e2 = D.e2(dl)
    fam = {}
    for i, c in enumerate(e["codes"]):
        fam[c] = {"emploi": _r(_q(Lp[:, i, :]).T, 0), "choc_ia_cumule": _r(_q(choc_cum[:, i, :]).T, 5),
                  "stock": _r(_q(st["N"][:, i, 1:]).T, 0), "variation_tension": _r(_q(var_t[:, i, :]).T, 4),
                  "niveau_tension": _r(_q(lvl[:, i, :]).T, 4), "E2": round(float(e2[i]), 4),
                  "tendance_g10": round(float(e["g10"][i]), 5)}
    return fam, {"L2035": Lp[:, :, -1], "N2035": st["N"][:, :, -1], "var2035": var_t[:, :, -1], "E2": e2}


def _r(a, nd: int):
    a = np.asarray(a, dtype=float)
    return np.round(a, nd).tolist()


# ------------------------------------------------------------------------------------------------- Sobol (v51 7)

def _gen_sobol(cle: int):
    def g(groupe: str) -> np.random.Generator:
        return np.random.Generator(np.random.PCG64(np.random.SeedSequence(D.SEED, spawn_key=(cle, D.GROUPES.index(groupe)))))
    return g


def melange(tpA: dict, tpB: dict, groupe: str) -> dict:
    """AB_g: A with group g's family numbers taken from B."""
    out = dict(tpA)
    for k in GROUPE_CLES[groupe]:
        out[k] = tpB[k]
    return out


def indices(fA: np.ndarray, fB: np.ndarray, fAB: dict) -> dict:
    """Saltelli (2010) first order, Jansen total, per column; None where the variance is 0 (« non défini »)."""
    var = np.var(np.concatenate([fA, fB], 0), axis=0, ddof=1)
    ok = var > 0
    out = {}
    for g, f in fAB.items():
        s1 = np.where(ok, np.mean(fB * (f - fA), 0) / np.where(ok, var, 1), np.nan)
        st = np.where(ok, np.mean((fA - f) ** 2, 0) / (2 * np.where(ok, var, 1)), np.nan)
        out[g] = (s1, st)
    return out


def trois_groupes(tot: dict, j: int) -> list[str] | None:
    vals = [(g, float(v[j])) for g, v in tot.items() if np.isfinite(v[j])]
    if not vals:
        return None
    return [g for g, _ in sorted(vals, key=lambda x: (-x[1], D.GROUPES.index(x[0])))[:3]]


def dependante(VA: np.ndarray, VB: np.ndarray, VAB: dict, boot: int = SOBOL_BOOT, seuil: float = SOBOL_SEUIL,
               chunk: int = 2000) -> np.ndarray:
    """v51 7: True where the structure group's total index exceeds every other group's in >= 90 % of 200 bootstraps."""
    rng = np.random.Generator(np.random.PCG64(np.random.SeedSequence(D.SEED, spawn_key=(SOBOL_CLES[2],))))
    idx = rng.integers(0, VA.shape[0], (boot, VA.shape[0]))
    n = VA.shape[1]
    wins = np.zeros(n)
    autres = [g for g in VAB if g != "structure"]
    for c0 in range(0, n, chunk):
        c1 = min(n, c0 + chunk)
        a, b = VA[:, c0:c1].astype(float), VB[:, c0:c1].astype(float)
        ab = {g: v[:, c0:c1].astype(float) for g, v in VAB.items()}
        for i in idx:
            ai, bi = a[i], b[i]
            var = np.var(np.concatenate([ai, bi], 0), axis=0, ddof=1)
            ok = var > 0
            tot = {g: np.mean((ai - v[i]) ** 2, 0) / (2 * np.where(ok, var, 1)) for g, v in ab.items()}
            best_other = np.max(np.stack([tot[g] for g in autres]), axis=0)
            wins[c0:c1] += (ok & (tot["structure"] > best_other))
    return wins / boot >= seuil


def sobol(e: dict, fp: dict, n: int = SOBOL_N) -> dict:
    """v51 7: 2,048 base points, A and B, the six AB_g; family Σ Δln L and formation V[k]."""
    extra = {"ten_P": e["ten_P"]}
    args = (e["fams"], e["expo"], n, e["sg47"]["sigma_g"], e["eta47"]["et"], e["lois"], e["loi_h"])
    tpA = D.tire_familles(*args, gen=_gen_sobol(SOBOL_CLES[0]), extra=extra)
    tpB = D.tire_familles(*args, gen=_gen_sobol(SOBOL_CLES[1]), extra=extra)
    nF = len(e["codes"])
    yA, yB = somme_fenetre(trajectoires(e, tpA)[0]), somme_fenetre(trajectoires(e, tpB)[0])
    yAB = {}
    for g in D.GROUPES:
        yAB[g] = yA if g in ("demographie", "structure") else somme_fenetre(trajectoires(e, melange(tpA, tpB, g))[0])

    def V(S, cle):
        return simule(fp, {}, S, nF, n, paquet=SOBOL_PAQUET, cle=cle, garder=False, pi_only=True)[2]

    VA, VB = V(yA, SOBOL_CLES[0]), V(yB, SOBOL_CLES[1])
    VAB = {}
    for g in D.GROUPES:
        VAB[g] = V(yA, SOBOL_CLES[1]) if g == "structure" else (VA if g in ("demographie",) else V(yAB[g], SOBOL_CLES[0]))
    lie = fp["lie"]
    fam_ix = indices(yA, yB, yAB)
    VAl, VBl = VA[:, lie].astype(float), VB[:, lie].astype(float)
    form_ix = indices(VAl, VBl, {g: v[:, lie].astype(float) for g, v in VAB.items()})
    dep = dependante(VAl, VBl, {g: v[:, lie] for g, v in VAB.items()})
    emp = e.get("emprunts_v57") or {}
    emprunts = {}
    if emp:                                                     # v57: the borrowers' columns, read apart (precision)
        SAB = {g: (yA if g in ("structure", "demographie") else yAB[g]) for g in D.GROUPES}
        bA = emprunte(VA, fp["cles"], yA, e["codes"], emp).astype(float)
        bB = emprunte(VB, fp["cles"], yB, e["codes"], emp).astype(float)
        bAB = {g: emprunte(VAB[g], fp["cles"], SAB[g], e["codes"], emp).astype(float) for g in D.GROUPES}
        ixb = indices(bA, bB, bAB)
        depb = dependante(bA, bB, bAB)
        totb = {g: v[1] for g, v in ixb.items()}
        emprunts = {c: {"trois_groupes": trois_groupes(totb, j), "dependante": bool(depb[j])} for j, c in enumerate(sorted(emp))}
    fam = {}
    tot_f = {g: v[1] for g, v in fam_ix.items()}
    for i, c in enumerate(e["codes"]):
        fam[c] = {"premier_ordre": {g: _nan(v[0][i]) for g, v in fam_ix.items()},
                  "total": {g: _nan(v[1][i]) for g, v in fam_ix.items()}, "trois_groupes": trois_groupes(tot_f, i)}
    tot_k = {g: v[1] for g, v in form_ix.items()}
    cles_l = [c for c, ok in zip(fp["cles"], lie) if ok]
    form = {c: {"trois_groupes": trois_groupes(tot_k, j), "dependante": bool(dep[j])} for j, c in enumerate(cles_l)}
    return {"points": n, "evaluations": n * (len(D.GROUPES) + 2), "familles": fam, "formations": form,
            "dependantes": int(dep.sum()), "formations_reliees": int(lie.sum()), "emprunts": emprunts}


def _nan(x) -> float | None:
    x = float(x)
    return round(x, 4) if math.isfinite(x) else None


# ------------------------------------------------------------------------------------------------- the LIFT control (v27 5)

def controle_lift(path: Path | None = None) -> dict:
    """v27 5 / v51 5: the yearly mean of the generative-AI share of offers, 2023-2025 (published months); does it rise?"""
    import csv
    rows = list(csv.DictReader(open(path or LIFT_OFFRES, encoding="utf-8")))
    moy = {}
    for y in (2023, 2024, 2025):
        v = [float(r["IA Générative"]) for r in rows if r["Date"].startswith(str(y)) and r["IA Générative"] not in ("", "NaN")]
        v = [x for x in v if math.isfinite(x)]
        moy[str(y)] = {"moyenne": sum(v) / len(v) if v else None, "mois": len(v)}
    vals = [moy[str(y)]["moyenne"] for y in (2023, 2024, 2025)]
    return {"moyennes": moy, "monte": all(a is not None and b is not None and b > a for a, b in zip(vals, vals[1:]))}


# ------------------------------------------------------------------------------------------------- the single run

def _resume_sens(e: dict, tp: dict, fam_raw: dict, Vs: np.ndarray, lie: np.ndarray) -> dict:
    e2k = (Vs[:, lie] < D.E2_SEUIL).mean(0)
    med = np.nanmedian(np.expm1(Vs[:, lie].astype(float)), axis=0)
    return {"familles": {c: {"emploi_2035_median": round(float(np.median(fam_raw["L2035"][:, i])), 0),
                             "stock_2035_median": round(float(np.median(fam_raw["N2035"][:, i])), 0),
                             "variation_tension_2035_mediane": round(float(np.median(fam_raw["var2035"][:, i])), 4),
                             "E2": round(float(fam_raw["E2"][i]), 4)} for i, c in enumerate(e["codes"])},
            "formations": {"E2_centiles": _r(np.percentile(e2k, CENTILES), 4),
                           "variation_mediane_centiles": _r(np.percentile(med, CENTILES), 4)}}


def _cut(tp: dict, n: int, **over) -> dict:
    out = {}
    for k, v in tp.items():
        out[k] = {t: a[:n] for t, a in v.items()} if isinstance(v, dict) else v[:n]
    out.update(over)
    return out


def calcule(con, sobol_n: int = SOBOL_N, n: int = N, n_sens: int = N_SENS, verifier_entrepot: bool = True,
            log=print) -> tuple[dict, dict]:
    """v51 9: checks, then the single run. Returns (families file, formations file)."""
    pv = porte_v50()
    if verifier_entrepot:
        entrepot_ok()
    e = entrees(con)
    if not e["resume_identique"]:
        raise Refus("formations : le résumé n'est pas celui de la version 39")
    ctrl = controles(con, e)
    if not ctrl["reussis"]:
        return ({"version": VERSION, "preenregistrement": doc_sha(), "controles": ctrl, "projection": None,
                 "raison": "contrôles préalables ratés avec les valeurs du pont de la version 47"}, {})
    classes = {k: v[1] for k, v in pv["formations"].items()}
    fp = prepare_formations(e["formations"], e["codes"], e["lois"], e["upsilon"], classes)
    nF = len(e["codes"])
    extra = {"ten_P": e["ten_P"]}
    log("tirages des familles")
    tp = D.tire_familles(e["fams"], e["expo"], n, e["sg47"]["sigma_g"], e["eta47"]["et"], e["lois"], e["loi_h"], extra=extra)
    dl, ch = trajectoires(e, tp)
    Sv = somme_fenetre(dl)
    log("formations")
    flux, Gq, Vs = simule(fp, tp, Sv, nF, n)
    log("familles")
    fam, raw = sorties_familles(e, tp, dl, ch, flux)
    rc = np.stack([tp["rho_c"][t] for t in fp["types"]], axis=1)
    rayon = float((D.rayon_spectral(rc, e["d"]) < 1).mean())
    lie = fp["lie"]
    e2k = (Vs[:, lie] < D.E2_SEUIL).mean(0)
    Vq = np.percentile(np.expm1(Vs[:, lie].astype(float)), CENTILES, axis=0)
    emp = e.get("emprunts_v57") or {}
    Vemp = emprunte(Vs, fp["cles"], Sv, e["codes"], emp) if emp else np.zeros((n, 0))
    e2b = (Vemp < D.E2_SEUIL).mean(0)
    Vqb = np.percentile(np.expm1(Vemp.astype(float)), CENTILES, axis=0) if emp else None
    log("sensibilités")
    sens = {}
    base = _cut(tp, n_sens)
    variantes = [("t_m_2026", dict(tp=_cut(tp, n_sens, t_m=np.full(n_sens, TM_SENS)), conc=D.CONCENTRATION_PI, sigma=0.0))]
    variantes += [(f"concentration_{int(c)}", dict(tp=base, conc=c, sigma=0.0)) for c in CONC_SENS]
    variantes += [(f"sigma_{s}", dict(tp=base, conc=D.CONCENTRATION_PI, sigma=s)) for s in SIGMA_SENS]
    for nom, v in variantes:
        dls, chs = trajectoires(e, v["tp"])
        fl, _, Vss = simule(fp, v["tp"], somme_fenetre(dls), nF, n_sens, conc=v["conc"], sigma=v["sigma"], garder=True)
        _, rw = sorties_familles(e, v["tp"], dls, chs, fl)
        sens[nom] = _resume_sens(e, v["tp"], rw, Vss, lie)
    dlb, chb = trajectoires(e, base)
    flb, _, Vb = simule(fp, base, somme_fenetre(dlb), nF, n_sens)
    _, rwb = sorties_familles(e, base, dlb, chb, flb)
    sens["reference_2000"] = _resume_sens(e, base, rwb, Vb, lie)
    log("Sobol")
    sob = sobol(e, fp, sobol_n)
    # formations file
    rows = {}
    jl = 0
    for i, c in enumerate(fp["cles"]):
        row = {"type": fp["type_nom"][i], "lie": bool(lie[i]),
               "G_sort": _r(Gq[i], 1) if fp["sortie"][i] else None}
        if lie[i]:
            row.update({"variation_metiers": _r(Vq[:, jl], 4), "E2": round(float(e2k[jl]), 4),
                        **sob["formations"].get(c, {})})
            jl += 1
        rows[c] = row
    for j, c in enumerate(sorted(emp)):                     # v57 2: a borrowed outlook, still without exit (G_sort null)
        rows[c].update({"lie": True, "variation_metiers": _r(Vqb[:, j], 4), "E2": round(float(e2b[j]), 4),
                        **sob["emprunts"].get(c, {}), "emprunt": dict(emp[c])})
    par_type = resume_par_type(fp["type_nom"], fp["cles"], lie, emp)
    resume = {"formations": fp["n"], "reliees": int(lie.sum()), "par_type": par_type,
              "sortants_par_type": D.resume_formations(e["formations"]),
              "E2_centiles": _r(np.percentile(e2k, CENTILES), 4),
              "variation_mediane_centiles": _r(np.percentile(Vq[2], CENTILES), 4),
              "dependantes": sob["dependantes"]}
    conf = pv["comptes"] if "comptes" in pv else None
    fam_file = {
        "version": VERSION, "preenregistrement": doc_sha(), "entrepot": ENTREPOT_TAG, "graine": D.SEED, "tirages": n,
        "annees": list(D.ANNEES), "centiles": list(CENTILES), "precisions": list(PRECISIONS),
        "porte": pv["porte"], "confiance_formations": pv.get("confiance_formations"), "comptes_v50": conf,
        "controles": ctrl, "rayon_spectral": {"part_sous_1": rayon, "seuil": D.CTRL_RAYON},
        "controle_lift": controle_lift(),
        "calibrages": {"eta_v47": e["eta47"], "sigma_g_v47": e["sg47"], "eta_v39": e["eta39"], "sigma_g_v39": e["sg39"]},
        "upsilon_identique_v39": e["upsilon_identique"], "liens_v54": e.get("liens_v54"),
        "liens_v56": e.get("liens_v56"), "emprunts_v57": e.get("emprunts_v57_comptes"),
        "familles": {c: {**fam[c], "sobol": sob["familles"][c]} for c in e["codes"]},
        "formations": resume, "sensibilites": sens,
        "sobol": {k: v for k, v in sob.items() if k not in ("familles", "formations", "emprunts")},
    }
    return fam_file, {"version": VERSION, "preenregistrement": doc_sha(), "centiles": list(CENTILES),
                      "sorties": list(SORTIES[1:]), "formations": rows}


def doc_sha() -> str:
    return hashlib.sha256(DOC.read_bytes()).hexdigest()
