"""The rates of the fiche's « égalité d'accès » callout, quoted on the formation page (lot N part 2, owner 2026-12-18).

Each live Parcoursup fiche prints, when the academic authority set them, the rates of its « égalité d'accès » callout: a minimum
share of (lycéens) boursiers, of bacheliers professionnels (BTS) or technologiques (BUT), a maximum share of candidates from
outside the geographic sector or the académie. scripts/fiche_parse.quotas reads them (reader version 6, both the 2026 and the 2027
layouts) into data/fiches/quotas.csv; this module loads them beside the warehouse and serves them per formation.

Rules:
  * The fiche's words VERBATIM (`texte`), the rate as printed, the year the line names; never a rate typed or recomputed here.
  * Only fiches still read (etat.csv status ok / sans_grille / rejetee), at the session the harvest read: a line from a fiche no
    longer read is never shown.
  * A rate outside 0..100 or a line without words is dropped (the reader already skips non-percentages: kept twice on purpose).
  * The card is the same for everyone (shared cache): the page alone marks the line of the student's own bac.
"""
from __future__ import annotations

from pathlib import Path

from . import grilles as GR
from . import rapports as RP

FICHES = GR.FICHES
SENS = ("minimum", "maximum")
# audit 11, PR 2: the cap on candidates from elsewhere, and the académies that count as one for it (a candidate of Créteil is no
# outsider in Paris: the three Île-de-France académies recruit together on Parcoursup)
PLAFOND_LARGE = 50      # a cap this wide rarely bites: in 2025 the admits from elsewhere came within a fifth of it in fewer than one formation in five
#                         outside Île-de-France, against more than half of the formations for the caps under it (measured 25 December 2026)
ILE_DE_FRANCE = ("Paris", "Créteil", "Versailles")


def assemble(src: Path) -> list[tuple]:
    """(code, session, lu_le, url, rang, taux, texte, qui, sens, annee) for each callout line of a fiche still read."""
    etat = {r["cod_aff_form"]: r for r in GR._read(src / "etat.csv")}
    rows, seen = [], set()
    for r in GR._read(src / "quotas.csv"):
        c = r.get("cod_aff_form") or ""
        e = etat.get(c) or {}
        if not c or e.get("status") not in ("ok", "sans_grille", "rejetee"):
            continue
        try:
            taux = float(r.get("taux") or "")
        except ValueError:
            continue
        texte = (r.get("texte") or "").strip()
        if not texte or not (0 <= taux <= 100):
            continue
        rang = GR._int(r.get("rang"))
        if (c, rang) in seen:
            continue
        seen.add((c, rang))
        sens = r.get("sens") if r.get("sens") in SENS else None
        rows.append((c, GR._int(r.get("session")), e.get("lu_le") or "", e.get("url") or "", rang, taux, texte,
                     (r.get("qui") or None), sens, GR._int(r.get("annee"))))
    return rows


def build(con, src: Path | None = FICHES) -> dict:
    """core.fiche_quota: one row per line of the « égalité d'accès » callout of a fiche still read."""
    con.execute("CREATE SCHEMA IF NOT EXISTS core")
    con.execute("""CREATE OR REPLACE TABLE core.fiche_quota (cod_aff_form VARCHAR, session INTEGER, lu_le VARCHAR, url VARCHAR,
        rang INTEGER, taux DOUBLE, texte VARCHAR, qui VARCHAR, sens VARCHAR, annee INTEGER)""")
    rows = assemble(src) if src is not None and (src / "quotas.csv").exists() and (src / "etat.csv").exists() else []
    RP._insert(con, "INSERT INTO core.fiche_quota VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", rows)
    return {"lignes": len(rows), "formations": len({r[0] for r in rows})}


def plafonds(con, cods: list[str]) -> dict:
    """{cod: {"taux", "annee", "qui"}}: the maximum share of candidates from another sector ("secteur") or académie ("academie")
    the fiche prints, when it is under PLAFOND_LARGE. Left out when the newest all-candidates rate is 100 %: everyone was called, whatever the place they live in."""
    if not cods or not RP._has(con, "core", "fiche_quota"):
        return {}
    from . import journey as J
    y = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
    tous = J.tous_next(con, list(cods), y)
    out = {}
    for cod, taux, annee, qui, off in con.execute("""SELECT q.cod_aff_form, q.taux, q.annee, q.qui, f.taux_acces_ens FROM core.fiche_quota q
            LEFT JOIN core.formation_year f ON f.cod_aff_form = q.cod_aff_form AND f.session = ?
            WHERE q.sens = 'maximum' AND q.taux < ? AND list_contains(?, q.cod_aff_form) AND (q.qui ILIKE '%hors du secteur%' OR q.qui ILIKE '%dans l''académie%')
            ORDER BY q.cod_aff_form, q.taux DESC""", [y, PLAFOND_LARGE, list(cods)]).fetchall():
        dernier = tous[cod]["taux"] if cod in tous else off
        if dernier is None or dernier < 100:
            out[cod] = {"taux": taux, "annee": annee, "qui": "secteur" if "secteur" in qui.lower() else "academie"}      # the lowest cap when two are printed
    return out


def ailleurs(formation: str | None, eleve: str | None) -> bool:
    """The student's académie is known, and is not the formation's (Île-de-France counts as one; a lycée abroad has no sector)."""
    if not formation or not eleve or eleve == "Etranger":
        return False
    return formation != eleve and not (formation in ILE_DE_FRANCE and eleve in ILE_DE_FRANCE)


def for_formation(con, cod: str) -> dict | None:
    """The callout's lines of the formation's fiche, in the fiche's order, or None (no callout read)."""
    if not RP._has(con, "core", "fiche_quota"):
        return None
    rs = con.execute("""SELECT session, lu_le, url, taux, texte, qui, sens, annee FROM core.fiche_quota
                        WHERE cod_aff_form = ? ORDER BY rang""", [cod]).fetchall()
    if not rs:
        return None
    s, lu, url = rs[0][0], rs[0][1], rs[0][2]
    return {"session": s, "lu_le": f"{lu[:4]}-{lu[4:6]}-{lu[6:8]}" if len(lu) >= 8 else None,
            "url": url if url.startswith("https://") and "parcoursup.fr/" in url.split("?")[0] else None,
            "lignes": [{"taux": t, "texte": x, "qui": q, "sens": se, "annee": a} for _, _, _, t, x, q, se, a in rs]}
