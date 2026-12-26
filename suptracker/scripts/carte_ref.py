"""The Parcoursup map a red team must compare the site with (owner, 2026-12-22, PR 288), read from the warehouse in plain SQL:
independent of carte_suivie.py on purpose. While the 2027 map rule is not in force: the latest stored session, as before."""
from __future__ import annotations


def _newest(con):
    """(newest session, session before, apprenticeship rule on) when the rule is in force, else None."""
    n = con.execute("""SELECT count(*) FROM information_schema.tables WHERE (table_schema, table_name) IN
                       (('meta', 'carto_suivi'), ('core', 'carto_nouvelle'))""").fetchone()[0]
    r = con.execute("SELECT * FROM meta.carto_suivi").fetchone() if n == 2 else None
    if not r or r[0] is None or not con.execute("SELECT count(*) FROM core.carto_nouvelle").fetchone()[0]:
        return None
    return r[0], r[1], bool(r[4]) and r[5] / r[4] >= 0.90


def session(con) -> int:
    e = _newest(con)
    return e[0] if e else con.execute("SELECT max(carto_session) FROM core.cartographie").fetchone()[0]


def codes(con) -> set:
    """Every code of that map."""
    if _newest(con):
        return {r[0] for r in con.execute("SELECT cod_aff_form FROM core.carto_nouvelle").fetchall()}
    return {r[0] for r in con.execute("SELECT cod_aff_form FROM core.cartographie WHERE carto_session = ?", [session(con)]).fetchall()}


def offers(con) -> list[tuple]:
    """[(code, etab_uai, type_formation, mention_lib)] of the apprenticeship offers listed: that map's, plus, while the
    apprenticeship rule waits, the session before's it does not carry yet; never a formation SIES publishes."""
    cols, latest = "cod_aff_form, etab_uai, type_formation, mention_lib", con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
    sies = {r[0] for r in con.execute("SELECT cod_aff_form FROM core.formation_year WHERE session = ?", [latest]).fetchall()}
    old = lambda s: con.execute(f"SELECT {cols} FROM core.cartographie WHERE apprentissage IS TRUE AND carto_session = ?", [s]).fetchall()  # noqa: E731
    e = _newest(con)
    if not e:
        return [r for r in old(session(con)) if r[0] not in sies]
    rows = con.execute(f"SELECT {cols} FROM core.carto_nouvelle WHERE apprentissage IS TRUE").fetchall()
    if not e[2]:
        on = codes(con)
        rows += [r for r in old(e[1]) if r[0] not in on]
    return [r for r in rows if r[0] not in sies]


def partis(con) -> set:
    """The latest campaign's formations that left the lists: off that map (apprenticeship ones once their rule is on)."""
    e = _newest(con)
    if not e:
        return set()
    on = codes(con)
    return {c for c, app, nom in con.execute("""SELECT cod_aff_form, apprentissage, lib_for_voe_ins FROM core.formation_year
            WHERE session = (SELECT max(session) FROM core.formation_year)""").fetchall()
            if c not in on and (e[2] or not (app or "apprentissage" in (nom or "").lower()))}


def _tables(con) -> set:
    return {f"{s}.{t}" for s, t in con.execute("SELECT table_schema, table_name FROM information_schema.tables").fetchall()}


def seconds(con) -> dict:
    """{second place: its formation} (owner, 2026-12-25), read here row by row: a code of that map with no page read, unknown to
    the latest campaign, whose Parcoursup group holds exactly one formation of the same school and title that has a page."""
    if not _newest(con) or not {"core.carto_origine", "core.fiche_identite"} <= _tables(con):
        return {}
    pages = {r[0] for r in con.execute("SELECT cod_aff_form FROM core.fiche_identite").fetchall()}
    sies = {r[0] for r in con.execute("SELECT cod_aff_form FROM core.formation_year WHERE session = (SELECT max(session) FROM core.formation_year)").fetchall()}
    group = dict(con.execute("SELECT cod_aff_form, groupe FROM core.carto_origine").fetchall())
    names = {c: (e, n) for c, e, n, a in con.execute("SELECT cod_aff_form, etab_nom, nom_long, apprentissage FROM core.carto_nouvelle").fetchall()
             if e and n and not a and group.get(c)}
    alike: dict = {}
    for c in names:
        if c in pages:
            alike.setdefault((group[c], *names[c]), []).append(c)
    out = {}
    for c in names:
        same = alike.get((group[c], *names[c]), [])
        if c not in pages and c not in sies and len(same) == 1:
            out[c] = same[0]
    return out


def lps(con) -> set:
    """That map's Licences Portail Santé, by their official name (none in a warehouse without the 2027 map)."""
    if not _newest(con):
        return set()
    return {r[0] for r in con.execute("""SELECT cod_aff_form FROM core.carto_nouvelle WHERE nom_long ILIKE 'Licence Portail Santé%'""").fetchall()}


def nouvelles(con) -> set:
    """That map's initial formations the latest campaign does not know, a second place of a formation left out."""
    if not _newest(con):
        return set()
    return {r[0] for r in con.execute("""SELECT cod_aff_form FROM core.carto_nouvelle WHERE apprentissage IS NOT TRUE EXCEPT
        SELECT cod_aff_form FROM core.formation_year WHERE session = (SELECT max(session) FROM core.formation_year)""").fetchall()} - set(seconds(con))
