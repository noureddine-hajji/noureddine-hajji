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


def nouvelles(con) -> set:
    """That map's initial formations the latest campaign does not know."""
    if not _newest(con):
        return set()
    return {r[0] for r in con.execute("""SELECT cod_aff_form FROM core.carto_nouvelle WHERE apprentissage IS NOT TRUE EXCEPT
        SELECT cod_aff_form FROM core.formation_year WHERE session = (SELECT max(session) FROM core.formation_year)""").fetchall()}
