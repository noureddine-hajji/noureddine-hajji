"""Employment evidence for school bachelors. Serve the published populations separately."""
from __future__ import annotations

import re

import duckdb

DIRECT_TYPES = {
    3: "Diplôme visé niveau bac + 3",
    4: "Diplôme visé niveau bac + 4",
}
BAC5_TYPES = {
    "Ecole de Commerce": "Diplôme visé niveau bac + 5 grade master",
    "Ecole d'Ingénieur": "Diplôme d'ingénieurs",
}

# The admissions page documents entry at bac + 3 by concours Passerelle 2.
# The same school's general admissions criteria are not used to recommend a route for unrelated bachelors.
BSB_MANAGEMENT_CODES = {"259", "25368"}
BSB_SOURCE = "https://www.bsb-education.com/fr/formation/admissions"
INSERSUP_SOURCE = "https://data.enseignementsup-recherche.gouv.fr/explore/dataset/fr-esr-insersup/"


def niveau(fili: str | None, titre: str | None) -> int | None:
    if fili not in BAC5_TYPES:
        return None
    m = re.search(r"bac\s*\+\s*(\d)", titre or "", re.I)       # read here: never through the shadow model
    n = int(m.group(1)) if m else None
    return n if n in DIRECT_TYPES else None


def _published(rows: list[tuple], diploma: str) -> dict | None:
    eligible = [r for r in rows if r[1] == diploma]
    usable = [r for r in eligible if r[5] is not None and 0 <= r[5] <= 100 and r[4] and r[4] > 0]
    if not usable:
        return None
    school, _, promotion, _, count, rate = usable[0]
    if not promotion or sum(r[2] == promotion for r in eligible) != 1:
        return None
    return {"ecole": school, "promotion": promotion, "sortants": int(count), "taux": rate,
            "source": INSERSUP_SOURCE}


def for_formation(con, cod: str, fili: str | None, n: int, observation: dict | None) -> dict:
    """A same-school aggregate never identifies an observed transition from this bachelor."""
    observed_job = (observation or {}).get("emploi") or {}
    own = observed_job if observed_job.get("kind") == "publie" and observed_job.get("source") == "insersup" else None
    out = {"niveau": n, "emploi_observe": own, "emploi_publie": None, "bac5": None, "poursuites": []}
    try:
        # Keep the latest mapping only. A missing or ambiguous identity provides no school statistic.
        resolved = con.execute("""
            SELECT DISTINCT id_resolu FROM ref.formation_etablissement
            WHERE cod_aff_form = ? AND session = (
                SELECT max(session) FROM ref.formation_etablissement WHERE cod_aff_form = ?
            )
        """, [cod, cod]).fetchall()
        if len(resolved) != 1 or not resolved[0][0] or resolved[0][0] == "all":
            return out
        pid = resolved[0][0]
        rows = con.execute("""
            SELECT uo_lib, type_diplome, promo, last_year, nb_sortants_30, tx_sortants_en_emploi_sal_fr_30
            FROM core.insersup
            WHERE id_paysage = ? AND diplome = 'all' AND type_diplome IN (?, ?)
            ORDER BY last_year DESC NULLS LAST, promo DESC
        """, [pid, DIRECT_TYPES[n], BAC5_TYPES[fili]]).fetchall()
    except duckdb.CatalogException:
        return out
    out["emploi_publie"] = _published(rows, DIRECT_TYPES[n])
    out["bac5"] = _published(rows, BAC5_TYPES[fili])
    if cod in BSB_MANAGEMENT_CODES and pid == "fZmTP" and n == 3:
        out["poursuites"] = [{"titre": "Programme Grande École de BSB", "url": BSB_SOURCE,
                              "condition": "Entrée en première année de master par le concours Passerelle 2."}]
    return out
