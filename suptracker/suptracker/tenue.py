"""How often a published rate of a « sécurité solide » still held at the next campaign, per bac, type of formation and level of the rate
(owner, 27 December 2026: « afficher la stabilité mesurée par filière »).

One word, « fiabilité : forte », covered very different facts, and the level of the rate decides most: of the licences where the bac
général's rate was 90 % or more in 2025, 97 in 100 were still at 70 % or more in 2026; between 80 and 85 %, 70 in 100. This describes
published rates of formations, never a student's chance. Method and limits: docs/methode-securite-solide.md, 4 quinquies.

Two sources, as the zone reads them: `fiche` (the rate of the whole bac on the fiche Parcoursup) and `ligne` (the student's own pair, series
or specialty in the jury's report, never the pooled « Autres » line; a formation can publish several lines, so the rates are counted, and
the formations beside them). One transition per source, the latest that is complete (see `derniere`), 20 candidates at both ends, 5 admits of the bac at the first.

Bands: 80 to 85, 85 to 90, 90 % and more, and 80 to 90 only when one of its halves is too small. The page takes the first band served that
holds the rate the zone reads; a band under MIN_FORMATIONS is not served, and the page then gives no figure: under 90 % the sécurité is
« moyenne » (`muette`, owner, 30 December 2026).
"""
from __future__ import annotations

import duckdb

from . import journey as J
from . import tables as TB

MIN_FORMATIONS = 50
# not « Autre formation » (too many diplomas), PASS (no transition published) nor L.AS (its lines held 82 in 100, a licence's 91)
FAMILLES = {"Licence": "licence", "BTS": "bts", "BUT": "but", "CPGE": "cpge", "IFSI": "ifsi", "Ecole d'Ingénieur": "ingenieur",
            "Ecole de Commerce": "commerce", "EFTS": "efts"}
# owner, 30 December 2026: « Prépas, écoles d'ingénieurs et de commerce : elles gardent « forte » » where nothing is measured. On the report's
# « Autres » line of the bac général, the largest source without a measure, their rates of 80 to 90 % held 81, 96 and 86 times in 100 from 2025 to 2026 (53, 56 and
# 21 rates), against 31 to 60 for the BTS, BUT and licences. Named, not derived: 21 rates are under MIN_FORMATIONS. redteam_tenue TN10 measures
# them again on every warehouse, and fails when one falls under `tenue_min`
EPARGNEES = ("CPGE", "Ecole d'Ingénieur", "Ecole de Commerce")
SOURCES = {
    "fiche": """SELECT a.cod_aff_form, a.bac, a.annee, a.taux, b.taux FROM core.fiche_profil a JOIN core.fiche_profil b
        ON a.cod_aff_form = b.cod_aff_form AND a.bac = b.bac AND b.annee = a.annee + 1
        WHERE a.candidats >= 20 AND b.candidats >= 20
          AND a.taux IS NOT NULL AND b.taux IS NOT NULL""",
    "ligne": """SELECT a.cod_aff_form, a.bac, a.session, 100.0 * a.en_position / a.confirmes, 100.0 * b.en_position / b.confirmes
        FROM core.rapport_doublette a JOIN core.rapport_doublette b ON a.cod_aff_form = b.cod_aff_form AND b.session = a.session + 1
          AND a.bac = b.bac AND a.libelle = b.libelle
        WHERE NOT a.autres AND NOT b.autres
          AND a.confirmes >= 20 AND b.confirmes >= 20 AND a.en_position <= a.confirmes AND b.en_position <= b.confirmes""",
}


def bandes() -> tuple:
    """(80, 85), (85, 90), (90, 100), then (80, 90): the solid level, the route's, and the middle. The upper end is left out, 100 is in."""
    bas, haut = int(J.ZONE_RULES["solide_access"]), int(J.ZONE_RULES["solide_route"])
    milieu = (bas + haut) // 2
    return (bas, milieu), (milieu, haut), (haut, 100), (bas, haut)


_LIGNES: dict = {}


def lignes(con) -> dict:
    """The bands of `mesure`, once a warehouse; {} when it cannot be measured: every rate is then without a measure (`muette`)."""
    def lire():
        try:
            return (mesure(con) or {}).get("lignes") or {}
        except duckdb.CatalogException:                    # a warehouse without the fiches or the reports; any other error (memory) is
            return {}                                      # raised: kept, it would change every word until the next restart
    return TB.kept(_LIGNES, con, "tenue", lire)


def bande(groupes: dict, serie: str, fili: str | None, source: str | None, taux: float | None) -> list | None:
    """The band a page reads for this rate (twin: app.js tenueOf): the first one served that holds it."""
    fam, src = FAMILLES.get(fili), {"fiche": "fiche", "paire": "ligne", "voie": "ligne"}.get(source)
    if not fam or not src or taux is None:
        return None
    return next((b for b in groupes.get(f"{serie}|{src}|{fam}", []) if b[0] <= taux and (taux < b[1] or b[1] >= 100)), None)


def basse(groupes: dict, serie: str, fili: str | None, source: str | None, taux: float | None) -> bool:
    """Owner, 28 December 2026: do fewer than `tenue_min` in 100 of the comparable rates still hold a year later? On the rounded figure,
    the one the page prints. The sécurité is then « fiabilité : moyenne » at best, so never « solide » (journey, lec.bas)."""
    b = bande(groupes, serie, fili, source, taux)
    return b is not None and int(100 * b[4] / b[3] + 0.5) < J.ZONE_RULES["tenue_min"]


def muette(groupes: dict, serie: str, fili: str | None, source: str | None, taux: float | None) -> bool:
    """Owner, 30 December 2026: from the solid level to `mesure_access` (90 %), no band is measured for this rate (the « Autres » line, a
    family too small or left out, the all-candidates rate): the absence of a measure must not give the best word. « Fiabilité : moyenne » at
    best (journey, lec.muet), but for EPARGNEES. From 90 % nothing changes: 90 such rates in 100 held."""
    z = J.ZONE_RULES
    return (taux is not None and z["solide_access"] <= taux < z["mesure_access"] and fili not in EPARGNEES
            and bande(groupes, serie, fili, source, taux) is None)


def derniere(rows: list) -> int | None:
    """The first campaign of the transition to read: the latest one published by at least half as many formations as the largest. The day the
    harvest starts on a new campaign, a few hundred formations must not replace the measure, nor make it disappear."""
    par_an: dict = {}
    for r in rows:
        par_an.setdefault(r[2], set()).add(r[0])
    return max((a for a, c in par_an.items() if 2 * len(c) >= max(map(len, par_an.values()))), default=None)


def mesure(con) -> dict | None:
    """{annees: {"fiche": [from, to], "ligne": [from, to]}, lignes: {"bt|fiche|bts": [[from, to, formations, rates read, rates that held], ...]}}, the narrow bands first; None without
    two campaigns of either source."""
    groupes, annees = {}, {}
    paliers, repere = bandes(), J.ZONE_RULES["securite_access"]
    for source, sql in SOURCES.items():
        rows = con.execute(f"""SELECT q.*, f.fili, CASE q.bac WHEN 'bg' THEN f.acc_bg WHEN 'bt' THEN f.acc_bt WHEN 'bp' THEN f.acc_bp END
            FROM ({sql}) q(cod, bac, an, t0, t1) JOIN core.formation_year f ON f.cod_aff_form = q.cod AND f.session = q.an""").fetchall()
        an_lu = derniere(rows)
        for cod, bac, an, t0, t1, fili, admis in rows:
            fam = FAMILLES.get(fili)
            if an != an_lu or not fam or (admis or 0) < J.SMALL_COHORT:
                continue
            for b in paliers:
                if b[0] <= t0 and (t0 < b[1] or b[1] == 100):
                    g = groupes.setdefault(f"{bac}|{source}|{fam}", {}).setdefault(b, [set(), 0, 0])
                    g[0].add(cod)
                    g[1] += 1
                    g[2] += t1 >= repere
                    annees[source] = [an, an + 1]
    lignes = {}
    for k, g in sorted(groupes.items()):
        ok = [b for b in paliers if b in g and len(g[b][0]) >= MIN_FORMATIONS]
        if paliers[0] in ok and paliers[1] in ok:
            ok.remove(paliers[3])                          # no rate would read it
        if ok:
            lignes[k] = [[*b, len(g[b][0]), g[b][1], g[b][2]] for b in ok]
    return {"annees": annees, "lignes": lignes} if lignes else None
