"""How often a published rate of a « sécurité solide » still held at the next campaign, per bac and type of formation (owner, 27
December 2026: « afficher la stabilité mesurée par filière »).

One word, « fiabilité : forte », covered very different facts: of the rates at 80 % or more in 2025, about 94 in 100 licences were still at
70 % or more in 2026 for a bac général, 72 in 100 BTS for a bac technologique. This describes published rates of formations, never a
student's chance. Method and limits: docs/methode-securite-solide.md, 4 quinquies.

Two sources, as the zone reads them: `fiche` (the rate of the whole bac on the fiche Parcoursup) and `ligne` (the student's own pair, series
or specialty in the jury's report, never the pooled « Autres » line). The latest transition only, 20 candidates at both ends, 5 admits of
the bac at the first; a group under MIN_FORMATIONS is not served: the page then says nothing.
"""
from __future__ import annotations

from . import journey as J

MIN_FORMATIONS = 50
FAMILLES = {"Licence": "licence", "Licence_Las": "licence", "PASS": "licence", "BTS": "bts", "BUT": "but", "CPGE": "cpge", "IFSI": "ifsi",
            "Ecole d'Ingénieur": "ingenieur", "Ecole de Commerce": "commerce", "EFTS": "efts"}      # « Autre formation » mixes too many diplomas
SOURCES = {
    "fiche": """SELECT a.cod_aff_form, a.bac, a.annee, a.taux, b.taux FROM core.fiche_profil a JOIN core.fiche_profil b
        ON a.cod_aff_form = b.cod_aff_form AND a.bac = b.bac AND b.annee = a.annee + 1
        WHERE a.annee = (SELECT max(annee) - 1 FROM core.fiche_profil) AND a.candidats >= 20 AND b.candidats >= 20
          AND a.taux IS NOT NULL AND b.taux IS NOT NULL""",
    "ligne": """SELECT a.cod_aff_form, a.bac, a.session, 100.0 * a.en_position / a.confirmes, 100.0 * b.en_position / b.confirmes
        FROM core.rapport_doublette a JOIN core.rapport_doublette b ON a.cod_aff_form = b.cod_aff_form AND b.session = a.session + 1
          AND a.bac = b.bac AND a.libelle = b.libelle
        WHERE a.session = (SELECT max(session) - 1 FROM core.rapport_doublette) AND NOT a.autres AND NOT b.autres
          AND a.confirmes >= 20 AND b.confirmes >= 20 AND a.en_position <= a.confirmes AND b.en_position <= b.confirmes""",
}


def mesure(con) -> dict | None:
    """{de, a, lignes: {"bt|fiche|bts": [formations, rates read, rates that held]}}; None without two campaigns of either source."""
    groupes, annees = {}, set()
    seuil, repere = J.ZONE_RULES["solide_access"], J.ZONE_RULES["securite_access"]
    for source, sql in SOURCES.items():
        rows = con.execute(f"""SELECT q.*, f.fili, CASE q.bac WHEN 'bg' THEN f.acc_bg WHEN 'bt' THEN f.acc_bt WHEN 'bp' THEN f.acc_bp END
            FROM ({sql}) q(cod, bac, an, t0, t1) JOIN core.formation_year f ON f.cod_aff_form = q.cod AND f.session = q.an""").fetchall()
        for cod, bac, an, t0, t1, fili, admis in rows:
            fam = FAMILLES.get(fili)
            if fam and t0 >= seuil and (admis or 0) >= J.SMALL_COHORT:
                g = groupes.setdefault(f"{bac}|{source}|{fam}", [set(), 0, 0])
                g[0].add(cod)
                g[1] += 1
                g[2] += t1 >= repere
                annees.add(an)
    lignes = {k: [len(g[0]), g[1], g[2]] for k, g in sorted(groupes.items()) if len(g[0]) >= MIN_FORMATIONS}
    if not lignes or len(annees) != 1:
        return None
    an = annees.pop()
    return {"de": an, "a": an + 1, "lignes": lignes}
