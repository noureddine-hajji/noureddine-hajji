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
    Owner, 2026-12-25 (« je trouve bizarre le classement des formations », then « Corriger en premier »): absent from the
    ministry's figures is not « nouvelle ». `arrivee` says which it is: first listed by N (« nouvelle »), by a session after the
    ministry's (« ouverte »), earlier (« deja »).
  * `lieux`: a second place of a formation (the CPES of Lyon at the lycée du Parc, of Montpellier at the lycée Joffre) has a code
    on the map and no page on Parcoursup. The two numbers are ONE formation: one line, one page (`principal`), both numbers printed.
  * apprenticeship: the CFA add their offers through the campaign (on 2026-12-22, N listed 54 % of the previous session's).
    Until N lists SUIVI_APP_SHARE of them (`app_actif`), an offer of the session before that N does not list stays, marked
    « pas encore sur la carte N »; from then on the apprenticeship offers follow N like the initial formations.
The shares are counted on codes (meta.carto_suivi), initial formations and apprenticeship offers apart. No table = no rule:
the lists stay as before (never « absente » by default).
"""
from __future__ import annotations

import re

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
    apprenticeship rule is in force), sorted; [] when no rule is in force. The warehouse's own flag alone says what an apprenticeship is: a
    word in a label (« apprentissages à l'école primaire ») is none (owner, 27 December 2026)."""
    e = e or etat(con)
    if not e["actif"]:
        return []
    return list(TB.kept(_KEPT, con, ("retirees", bool(e["app_actif"])), lambda: _retirees(con, e)))


def _retirees(con, e: dict) -> list[str]:
    app = "" if e["app_actif"] else "AND NOT coalesce(f.apprentissage, false)"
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


def premieres(con) -> dict:
    """{code of the newest map: the first session whose map listed it}; {} on a warehouse built before core.carto_origine."""
    if not etat(con)["actif"] or not _has(con, "core", "carto_origine"):
        return {}
    return TB.kept(_KEPT, con, "premieres", lambda: dict(con.execute(
        "SELECT cod_aff_form, premiere_session FROM core.carto_origine WHERE premiere_session IS NOT NULL").fetchall()))


def arrivees(con, cods) -> dict:
    """{code: (« nouvelle » | « ouverte » | « deja », first session)} of formations the latest SIES campaign does not hold."""
    first, s, sies = premieres(con), etat(con)["session"], _latest(con)
    return {c: ("nouvelle" if (y := first.get(c)) is None or y >= s else "ouverte" if y > sies else "deja", y) for c in cods}


def lieux(con) -> dict:
    """{second place: its formation}: an initial code of the newest map absent from the latest SIES campaign, with no page read on
    Parcoursup, when ONE formation of its Parcoursup group (gti) carries the same school and the same title and has a page. Both
    halves are asked: a page missed by the harvest hides nothing, a formation with its own page is never merged."""
    if not etat(con)["actif"] or not (_has(con, "core", "carto_origine") and _has(con, "core", "fiche_identite")):
        return {}
    return TB.kept(_KEPT, con, "lieux", lambda: _lieux(con))


def principal(con, cod: str) -> str:
    """The formation a number opens (owner, 2026-12-25: « les fiches fusionnent [...] la différence est liée au n° Parcoursup seulement »)."""
    return lieux(con).get(cod, cod)


def principaux(con, cods) -> list[str]:
    """A list of numbers as the formations they open, each once, in the list's order."""
    par = lieux(con)
    return list(dict.fromkeys(par.get(c, c) for c in cods))


def _lieux(con) -> dict:
    return dict(con.execute("""
        WITH m AS (SELECT c.cod_aff_form AS cod, o.groupe, c.etab_nom, c.nom_long, c.apprentissage,
                          c.cod_aff_form IN (SELECT cod_aff_form FROM core.fiche_identite) AS page,
                          c.cod_aff_form IN (SELECT cod_aff_form FROM core.formation_year WHERE session = ?) AS sies
                   FROM core.carto_nouvelle c JOIN core.carto_origine o USING (cod_aff_form)
                   WHERE o.groupe IS NOT NULL AND c.etab_nom IS NOT NULL AND c.nom_long IS NOT NULL)
        SELECT a.cod, any_value(b.cod) FROM m a
        JOIN m b ON b.groupe = a.groupe AND b.etab_nom = a.etab_nom AND b.nom_long = a.nom_long AND b.cod <> a.cod AND b.page
                AND coalesce(b.apprentissage, false) = coalesce(a.apprentissage, false)
        WHERE NOT a.page AND NOT a.sies AND NOT coalesce(a.apprentissage, false)
        GROUP BY a.cod HAVING count(*) = 1""", [_latest(con)]).fetchall())


# owner, 2026-12-22 (their sentence) and 2026-12-27: the PASS and the L.AS leave Parcoursup, the Licence Portail Santé replaces them
SANTE_FILI = ("PASS", "Licence_Las")
SANTE_TYPES = ("pass", "licence l as")          # their two rows of « Où je me situe » (core.taxonomy_rule.spe_type_key)


def sante_remplacee(con) -> bool:
    """The newest map leads the lists, holds Licences Portail Santé and none of the latest campaign's PASS and L.AS: only then does
    a page say that the one replaces the others. One PASS still on the map = the ordinary lists, never a sentence it contradicts."""
    if not etat(con)["actif"]:
        return False

    def build():
        n, reste = con.execute("""SELECT count(*), count(*) FILTER (WHERE cod_aff_form IN (SELECT cod_aff_form FROM core.carto_nouvelle))
            FROM (SELECT DISTINCT cod_aff_form FROM core.formation_year WHERE session = ? AND list_contains(?, fili))""",
                               [_latest(con), list(SANTE_FILI)]).fetchone()
        lps = con.execute("SELECT count(*) FROM core.carto_nouvelle WHERE nom_long LIKE 'Licence Portail Santé%' AND NOT coalesce(apprentissage, false)").fetchone()[0]
        return bool(n and lps and not reste)
    return TB.kept(_KEPT, con, "sante", build)


_PARTENAIRE = re.compile(r"^(.*?)\s+/\s+(.*?)\s*(?:\([^()]*\)\s*)*$")


def autres_lieux(con) -> dict:
    """{formation: {"avec": the partner its name on the map adds (« Lycée du Parc ») | None, "villes": [other towns], "codes": [...],
    "noms": the map's own names, "points": [(lat, lon, département)]}}."""
    par = lieux(con)
    if not par:
        return {}

    def build():
        r = {c: x for c, *x in con.execute("SELECT cod_aff_form, etab_nom, commune, nom_long, lat, lon, departement FROM core.carto_nouvelle WHERE list_contains(?, cod_aff_form)",
                                                  [sorted(set(par) | set(par.values()))]).fetchall()}
        out: dict = {}
        for site, cod in sorted(par.items()):
            p = _PARTENAIRE.match(r[cod][0] or "")
            x = out.setdefault(cod, {"avec": re.sub(r"\s+", " ", p.group(2)) if p else None, "villes": [], "codes": [], "noms": f"{r[cod][0]} {r[cod][2]}", "points": []})
            x["codes"].append(site)
            if r[site][3] is not None and r[site][4] is not None:
                x["points"].append((round(r[site][3], 4), round(r[site][4], 4), r[site][5]))
            v = r[site][1]
            if v and v != r[cod][1] and v not in x["villes"]:
                x["villes"].append(v)
        return out
    return TB.kept(_KEPT, con, "autres_lieux", build)


def nouvelles_rows(con, e: dict | None = None) -> list[tuple]:
    """The newest map's initial formations (not apprenticeship) absent from the latest SIES campaign: their map rows, in
    carte._apprentissage's column order."""
    e = e or etat(con)
    if not e["actif"]:
        return []
    seconds = lieux(con)
    return [r for r in _hors_sies(con) if r[0] not in seconds]


def _hors_sies(con) -> list[tuple]:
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
