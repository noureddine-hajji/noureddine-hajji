"""The site follows the newest Parcoursup map (owner, 2026-12-22: « n'afficher et rendre accessible seulement les formations
disponibles depuis cette référence », then « Oui, applique tes recommandations » and « Oui, ajoute les nouvelles formations dans
la même PR »).

From session harmonize.CARTO_GUARD_FROM (2027) on, the NEWEST map session N (core.carto_nouvelle, built even while the 80 %
guard holds the map back) decides what the lists show:
  * `retirees`: the latest SIES campaign's initial formations absent from N leave the lists (search, map, Plan B, Compléter
    ma liste). Their page stays reachable by a link and says « absente de la carte N : formation sans doute fermée ou renommée »
    (the owner's words); a vœu already on a student's list stays there with that note.
  * `nouvelles`: N's initial formations the latest SIES campaign does not publish (new codes: the « Licence Portail Santé »
    that replace PASS and L.AS, new licences, schools, BTS) are listed with their name, place and Parcoursup fiche, and NO figure
    (no zone, no rate: none is published).
  * apprenticeship: the CFA add their offers through the campaign (on 2026-12-22, N listed 54 % of the previous session's).
    Until N lists SUIVI_APP_SHARE of them (`app_actif`), an offer of the session before that N does not list stays, marked
    « pas encore sur la carte N »; from then on the apprenticeship offers follow N like the initial formations.
The shares are counted on codes (meta.carto_suivi), initial formations and apprenticeship offers apart. No table = no rule:
the lists stay as before (never « absente » by default).
"""
from __future__ import annotations

from . import tables as TB

SUIVI_APP_SHARE = 0.90


def _has(con, schema: str, table: str) -> bool:
    # the connection's own database: a red team attaches a warehouse beside a copy
    return bool(con.execute("SELECT count(*) FROM information_schema.tables WHERE table_catalog = current_database() AND table_schema = ? AND table_name = ?",
                            [schema, table]).fetchone()[0])


_KEPT: dict = {}          # the map's state and the formations off it: read once per warehouse (tables.kept)


def etat(con) -> dict:
    return dict(TB.kept(_KEPT, con, ("etat", SUIVI_APP_SHARE), lambda: _etat(con)))


def _etat(con) -> dict:
    """{"actif", "session", "session_precedente", "initiales": share, "apprentissage": share, "app_actif", "seuil_app"}."""
    out = {"actif": False, "session": None, "session_precedente": None, "initiales": None, "apprentissage": None,
           "app_actif": False, "seuil_app": SUIVI_APP_SHARE}
    if not (_has(con, "meta", "carto_suivi") and _has(con, "core", "carto_nouvelle")):
        return out
    r = con.execute("SELECT * FROM meta.carto_suivi").fetchone()
    if not r or r[0] is None:
        return out
    s_new, s_prev, ic, ir, ac, ar = r
    if not con.execute("SELECT count(*) FROM core.carto_nouvelle WHERE carto_session = ?", [s_new]).fetchone()[0]:
        return out
    ini = ir / ic if ic else None
    app = ar / ac if ac else None
    return {**out, "actif": True, "session": s_new, "session_precedente": s_prev, "initiales": ini, "apprentissage": app,
            "app_actif": app is None or app >= SUIVI_APP_SHARE}


def _latest(con):
    return con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]


def retirees(con, e: dict | None = None) -> list[str]:
    """The latest SIES campaign's formations absent from the newest map (its apprenticeship formations only once the
    apprenticeship rule is in force), sorted; [] when no rule is in force."""
    e = e or etat(con)
    if not e["actif"]:
        return []
    return list(TB.kept(_KEPT, con, ("retirees", bool(e["app_actif"])), lambda: _retirees(con, e)))


def _retirees(con, e: dict) -> list[str]:
    app = "" if e["app_actif"] else "AND NOT coalesce(f.apprentissage, false) AND f.lib_for_voe_ins NOT ILIKE '%apprentissage%'"
    return [r[0] for r in con.execute(f"""SELECT DISTINCT f.cod_aff_form FROM core.formation_year f WHERE f.session = ? {app}
        AND f.cod_aff_form NOT IN (SELECT cod_aff_form FROM core.carto_nouvelle) ORDER BY 1""", [_latest(con)]).fetchall()]


def dans(con, cod: str, e: dict | None = None) -> bool | None:
    """Is the code on the newest map? None when no rule is in force."""
    e = e or etat(con)
    if not e["actif"]:
        return None
    return bool(con.execute("SELECT count(*) FROM core.carto_nouvelle WHERE cod_aff_form = ?", [cod]).fetchone()[0])


def pas_encore(con, cod: str, e: dict | None = None) -> bool:
    """An apprenticeship offer of the session before, not (yet) on the newest map, while the apprenticeship rule waits."""
    e = e or etat(con)
    if not e["actif"] or e["app_actif"] or dans(con, cod, e):
        return False
    return bool(con.execute("""SELECT count(*) FROM core.cartographie WHERE cod_aff_form = ? AND apprentissage
                               AND carto_session = ?""", [cod, e["session_precedente"]]).fetchone()[0])


def nouvelles_rows(con, e: dict | None = None) -> list[tuple]:
    """The newest map's initial formations (not apprenticeship) absent from the latest SIES campaign: their map rows, in
    carte._apprentissage's column order."""
    e = e or etat(con)
    if not e["actif"]:
        return []
    return con.execute("""
        SELECT c.cod_aff_form, c.etab_nom, c.nom_long, c.commune, c.departement, c.etab_uai, c.lat, c.lon, c.types_etab,
               c.type_formation, c.mention_lib, c.internat, c.distance, c.amenag_sport, c.amenag_art, c.fiche_url, c.carto_session
        FROM core.carto_nouvelle c
        WHERE NOT coalesce(c.apprentissage, false)
          AND c.cod_aff_form NOT IN (SELECT cod_aff_form FROM core.formation_year WHERE session = ?)
        ORDER BY c.etab_nom, c.cod_aff_form""", [_latest(con)]).fetchall()


def app_rows_sql(e: dict) -> str:
    """The apprenticeship offers' rows (carte._apprentissage's columns plus `pas_encore`): the newest map's, and, while the
    apprenticeship rule waits, the session before's that the newest map does not list (marked)."""
    cols = """c.cod_aff_form, c.etab_nom, c.nom_long, c.commune, c.departement, c.etab_uai, c.lat, c.lon, c.types_etab,
               c.type_formation, c.mention_lib, c.internat, c.distance, c.amenag_sport, c.amenag_art, c.fiche_url, c.carto_session"""
    sies = "c.cod_aff_form NOT IN (SELECT cod_aff_form FROM core.formation_year WHERE session = (SELECT max(session) FROM core.formation_year))"
    new = f"SELECT {cols}, false AS pas_encore FROM core.carto_nouvelle c WHERE c.apprentissage AND {sies}"
    if e["app_actif"]:
        return f"{new} ORDER BY 2, 1"
    old = (f"SELECT {cols}, true AS pas_encore FROM core.cartographie c WHERE c.apprentissage AND {sies} "
           f"AND c.carto_session = {int(e['session_precedente'])} AND c.cod_aff_form NOT IN (SELECT cod_aff_form FROM core.carto_nouvelle)")
    return f"{new} UNION ALL {old} ORDER BY 2, 1"
