"""Vœux multiples (audit PR 7, owner 2026-11-25): which formations of the list Parcoursup counts as ONE vœu.

No open data says it: SIES and the cartographie publish one row per formation, and their counts never name a group (an IFSI
row carries its own candidates). The LIVE fiche does: its heading (`h2#libelle-etab-ff`) prints the establishment and its town
on an ordinary fiche, and the NAME OF ITS VŒU MULTIPLE in place of the establishment for a sub-wish of a group Parcoursup fixes
(« Regroupement IFSI Université de Lille », « Réseau ScPo – concours commun », « Concours Geipi Polytech », multi-site schools of
social work). The fiche reader (version 5) keeps that name and the formation line verbatim (data/fiches/identite.csv).

A group = the same name AND the same formation line in the same fiche campaign (Geipi's bac général and bac techno concours
are two vœux), shared by AT LEAST TWO formations: a name printed on one fiche alone is not counted as a group.

Seven families are grouped by a RULE, not by a name on their fiches (owner, 2026-12-27, with Parcoursup's own page
« Formuler ses vœux », kept word for word in data/regles/sous_voeux_2027.txt): BTS, BUT, DN MADE, DCG, CPGE, the four diplomas of
social work (EFTS) and the DNA. One speciality = one vœu for the whole country, each establishment = one sous-vœu, at most 10
sous-vœux per vœu and 20 in all. `familles` reads the speciality where Parcoursup prints it, the newest map of its formations
(`mention_lib`, its LAST item: a BUT lists its parcours first); SIES still files the renamed BTS under their old names. The four
ECG option pairs are one speciality, and one sous-vœu per lycée (same page). This rule comes before a name on the fiche (the
sites of one school of social work are sous-vœux of the national vœu). An apprenticeship offer is counted apart, and a formation
off the newest map is grouped by no rule. The groups the fiches name (IFSI, concours communs, ENSA) have no limit of sous-vœux.
The Licences Portail Santé of Île-de-France are one vœu too, without that limit (same page), and no fiche says so. The same page
allows 5 vœux per paramedical filière (`paramedical`).
Never a « liste valide »: the counter of the student's Parcoursup file prevails.
"""
from __future__ import annotations

import re

from . import tables as TB

MIN_FORMATIONS = 2
# an establishment line ends with its department, « (Pessac - 33) », « (37) », « (Château-Chinon (Ville) - 58) »: never a group's
# name (the reader's own rule, fiche_parse._DEP_END, read again here for rows stored before it handled bracketed towns)
DEP_END = r"(?:\(|-)\s*(?:\d{2,3}|2[AB])\s*\)\s*$"


def build(con) -> int:
    """core.voeu_multiple (cod_aff_form, session, nom, formation, n_formations) from core.fiche_identite."""
    con.execute("CREATE SCHEMA IF NOT EXISTS core")
    con.execute("""CREATE OR REPLACE TABLE core.voeu_multiple (cod_aff_form VARCHAR, session INTEGER, nom VARCHAR,
        formation VARCHAR, n_formations INTEGER)""")
    cols = {c for (c,) in con.execute("""SELECT column_name FROM information_schema.columns WHERE table_schema = 'core'
        AND table_name = 'fiche_identite'""").fetchall()}
    if "voeu_multiple" not in cols:
        return 0
    con.execute(f"""INSERT INTO core.voeu_multiple
        WITH g AS (SELECT cod_aff_form, session, voeu_multiple AS nom, voeu_multiple_formation AS formation
                   FROM core.fiche_identite WHERE voeu_multiple IS NOT NULL AND voeu_multiple_formation IS NOT NULL
                     AND session IS NOT NULL AND NOT regexp_matches(voeu_multiple, '{DEP_END}'))
        SELECT cod_aff_form, session, nom, formation, count(*) OVER (PARTITION BY session, nom, formation) AS n
        FROM g QUALIFY n >= {MIN_FORMATIONS} ORDER BY cod_aff_form""")
    return con.execute("SELECT count(*) FROM core.voeu_multiple").fetchone()[0]


def _has(con) -> bool:
    return TB.has(con, "core", "voeu_multiple")


def of_codes(con, cods: list[str]) -> dict:
    """{code: {"nom", "formation", "session", "n_formations"}} for the given formations that are sub-wishes of a group; the rule of
    the seven families first (`familles`: "limite" and "sous_voeu" too), then the name the fiche prints."""
    par_regle = familles(con, cods)
    if not cods or not _has(con):
        return par_regle
    rows = con.execute("""SELECT cod_aff_form, nom, formation, session, n_formations FROM core.voeu_multiple
        WHERE list_contains(?, cod_aff_form)""", [list(cods)]).fetchall()
    return {**{c: {"nom": n, "formation": f, "session": s, "n_formations": k} for c, n, f, s, k in rows}, **par_regle}


# the seven families of the official page, as the map prints their speciality
FAMILLES = re.compile(r"(?:BTS[AM]?|BUT|DN MADE|DCG|CPGE) - .+|D\.E (?:Assistant de Service Social|Educateur Spécialisé|"
                      r"Educateur Technique Spécialisé|Educateur de Jeunes Enfants)|Diplôme National d'Art")
SUITE = re.compile(r",(?=(?:BTS[AM]?|BUT|DN MADE|DCG|CPGE) - |D\.E |Diplôme National d'Art)")
ECG = "CPGE - ECG"
SOUS_PAR_VOEU, SOUS_TOTAL = 10, 20
# one vœu for the whole region, sub-wishes without limit
LPS, LPS_IDF = "L1 - Licence Portail Santé", "Licence Portail Santé en Île-de-France"
IDF = {"Paris", "Seine-et-Marne", "Yvelines", "Essonne", "Hauts-de-Seine", "Seine-Saint-Denis", "Val-de-Marne", "Val-d'Oise"}
# « Pour les formations paramédicales (diplômes d'État et certificats de capacité), vous êtes limité à 5 vœux par filière »
PARAMEDICAL_MAX = 5
PARAMEDICAL = {"D.E Infirmier": "infirmier", "Certificat de capacité d'Orthophoniste": "orthophoniste", "Certificat de capacité d'Orthoptiste": "orthoptiste",
               "D.E Audioprothésiste": "audioprothésiste", "D.E Ergothérapeute": "ergothérapeute", "D.E Pédicure-Podologue": "pédicure-podologue",
               "D.E Psychomotricien": "psychomotricien", "D.E Technicien de Laboratoire Médical": "technicien de laboratoire médical",
               "D.E manipulateur/trice en électroradiologie médicale": "manipulateur en électroradiologie médicale"}


def specialite(mention: str | None) -> str | None:
    """The speciality of one of the seven families in a map's `mention_lib`, None for any other formation."""
    s = SUITE.split(mention or "")[-1].strip()
    if not FAMILLES.fullmatch(s):
        return None
    return ECG if s.startswith(ECG + " - ") else s


def _carte(con, cods: list[str]) -> list[tuple]:
    """(code, map, speciality, establishment, département) of the given formations on the newest map, apprenticeship left out."""
    if not cods or not TB.has(con, "core", "carto_nouvelle"):
        return []
    return con.execute("""SELECT cod_aff_form, carto_session, mention_lib, etab_uai, departement FROM core.carto_nouvelle
            WHERE list_contains(?, cod_aff_form) AND apprentissage IS NOT TRUE
              AND carto_session = (SELECT max(carto_session) FROM core.carto_nouvelle)""", [list(cods)]).fetchall()


def familles(con, cods: list[str]) -> dict:
    """{code: its group by a rule of the official page}. `limite`: one of the seven families; `sous_voeu` = what counts as one
    sous-vœu (the lycée for an ECG, else the formation); `etab` = the establishment, to say « jusqu'à » when it comes twice."""
    out = {}
    for c, session, mention, uai, dep in _carte(con, cods):
        nom = specialite(mention)
        if nom:
            out[c] = {"nom": nom, "formation": nom, "session": session, "n_formations": None, "regle": True, "limite": True,
                      "sous_voeu": f"{ECG} {uai}" if nom == ECG and uai else c, "etab": uai or c}
        elif mention == LPS and dep in IDF:
            out[c] = {"nom": LPS_IDF, "formation": LPS_IDF, "session": session, "n_formations": None, "regle": True, "limite": False}
    return out


def paramedical(con, cods: list[str]) -> dict:
    """{code: the paramedical filière limited to 5 vœux}, in words, on the newest map."""
    return {c: PARAMEDICAL[m] for c, _, m, _, _ in _carte(con, cods) if m in PARAMEDICAL}


def for_formation(con, cod: str) -> dict | None:
    return of_codes(con, [cod]).get(cod)


def compte(voeux: list[dict]) -> int:
    """The number of Parcoursup vœux a list makes: each group once, every other formation once (twin `vxCompte`)."""
    seen, n = set(), 0
    for v in voeux:
        g = v.get("voeu_multiple")
        key = (g["session"], g["nom"], g["formation"]) if g else None
        if key is None or key not in seen:
            n += 1
        if key is not None:
            seen.add(key)
    return n


def sous_voeux(voeux: list[dict]) -> dict:
    """{speciality: its number of limited sous-vœux in the list} (twin `vxSous`): an ECG asked twice in one lycée counts once."""
    seen: dict = {}
    for v in voeux:
        g = v.get("voeu_multiple")
        if g and g.get("limite"):
            seen.setdefault(g["nom"], set()).add(g["sous_voeu"])
    return {k: len(x) for k, x in seen.items()}
