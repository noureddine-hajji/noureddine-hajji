"""PR S1 (owner, 2026-12-01): « Combien gagnent les diplômés ? » on a formation page.

What the official data really publish (checked on the warehouse before the design):

* InserSup (higher-education ministry, SIES, Licence Ouverte): the NET MONTHLY salary of the graduates in SALARIED employment
  in France, converted to a FULL-TIME equivalent, as three published values (1st quartile, median, 3rd quartile), per
  establishment (Paysage id) and diploma, at 12 to 30 months. The salary is published for older classes only: in the
  2026-07 release the latest class with an 18-month salary is 2022 (the employment rates go to 2024). The BUT has no salary.
  Small cells are masked (`nd`): masked = no figure, never 0.
* Céreq Génération 2017 (already on the page, `cereq.py`): the median monthly labour income, net and bonuses included, of the
  young people IN EMPLOYMENT 3 and 6 years after leaving, by group of HIGHEST diploma, France as a whole. It is not converted
  to a full time. Read by the page from the Céreq block (one figure, one place: the Céreq card no longer prints it).

Rules: the three values are served AS PUBLISHED, never recomputed, averaged or merged; each row names its class, its
population and its horizon; a diploma published in several parts that year has no single figure (counted, not shown);
the list is never sorted by a salary (masters by leavers, as the insertion card); never a promise (« ce que gagnaient … »).

Which rows, per filière (fixed rules):
* licence (and LAS): the masters of the licence's university in its B1 discipline (the sprint-7 link, as the insertion card;
  none when the discipline is unknown), the university's « all masters » and the national one; then « si vous arrêtez après la licence »: the university's « toute
  licence générale » row, else France's.
* « Ecole d'Ingénieur »: the school's own « Diplôme d'ingénieurs » total (its Paysage id), and France's.
* « Ecole de Commerce »: the school's own totals of each « Diplôme visé … » type, and France's of the same type.
* BUT: none published (said). Every other filière: the Céreq national figure only.
"""
from __future__ import annotations

import json

import duckdb

from . import success as SU

HORIZON = 18
QS = ("salaire_q1", "salaire_q2", "salaire_q3")
MASTER = "Master LMD"
LICENCE = "Licence générale"
INGE = "Diplôme d'ingénieurs"
VISE = ("Diplôme visé niveau bac + 3", "Diplôme visé niveau bac + 3 ou bac + 4 grade licence", "Diplôme visé niveau bac + 4",
        "Diplôme visé niveau bac + 5", "Diplôme visé niveau bac + 5 grade master")
FILI_ECOLE = {"Ecole d'Ingénieur": (INGE,), "Ecole de Commerce": VISE}
SOURCE = "InserSup (ministère de l'Enseignement supérieur, SIES)"
MAX_MASTERS = 10


def _ready(con) -> bool:
    try:
        return con.execute("SELECT count(*) FROM core.insersup").fetchone()[0] > 0
    except duckdb.OutOfMemoryException:
        raise
    except Exception:  # noqa: BLE001 - warehouse built before sprint 8
        return False


def _rows(con, where: str, args: list) -> list[dict]:
    cur = con.execute(f"SELECT * FROM core.insersup WHERE {where}", args)
    cols = [d[0] for d in cur.description]
    out = []
    for r in cur.fetchall():
        d = dict(zip(cols, r))
        d["masked"] = json.loads(d.get("masked") or "{}")
        out.append(d)
    return out


def salary_year(con, type_diplome: str) -> int | None:
    """The latest graduating class whose NATIONAL row of this diploma type publishes an 18-month median salary."""
    r = con.execute(f"""SELECT max(last_year) FROM core.insersup WHERE id_paysage = 'all' AND diplome = 'all' AND type_diplome = ?
                        AND salaire_q2_{HORIZON} IS NOT NULL""", [type_diplome]).fetchone()
    return r[0] if r else None


def view(r: dict | None) -> dict | None:
    """The served shape of one InserSup row: the three values as published, its class, its leavers and who is counted."""
    if r is None:
        return None
    h = HORIZON
    vals = {q: r.get(f"{q}_{h}") for q in QS}
    return {"libelle": r.get("libelle"), "type_diplome": r.get("type_diplome"), "secteur": r.get("sectdis_lib"),
            "promo": r.get("promo"), "annee": r.get("last_year"), "pooled": bool(r.get("pooled")),
            "q1": vals["salaire_q1"], "mediane": vals["salaire_q2"], "q3": vals["salaire_q3"],
            "masque": vals["salaire_q2"] is None and r["masked"].get(f"salaire_q2_{h}") is not None,
            "sortants": r.get(f"nb_sortants_{h}"), "en_emploi": r.get(f"nb_sortants_en_emploi_sal_fr_{h}")}


def _one(rows: list[dict], year: int | None) -> tuple[list[dict], list[dict]]:
    """Per diploma (Paysage id, diploma, label, sector: never the UAI), the row of class `year`; a diploma published in
    several parts that year has no single figure: (single rows, parts)."""
    groups: dict = {}
    for r in rows:
        if year is not None and r.get("last_year") == year:
            groups.setdefault((r["id_paysage"], r["diplome"], r["libelle"], r["sectdis_lib"]), []).append(r)
    one, parts = [], []
    for g in groups.values():
        (one if len(g) == 1 else parts).append(g[0])
    return one, parts


def _total(con, pid: str, type_diplome: str, year: int | None) -> dict | None:
    one, _ = _one(_rows(con, "id_paysage = ? AND type_diplome = ? AND diplome = 'all'", [pid, type_diplome]), year)
    return view(one[0]) if len(one) == 1 else None


def _paysage(con, cod: str) -> str | None:
    try:
        r = con.execute("""SELECT id_resolu FROM ref.formation_etablissement WHERE cod_aff_form = ? AND id_resolu IS NOT NULL
                           ORDER BY session DESC LIMIT 1""", [cod]).fetchone()
    except duckdb.OutOfMemoryException:
        raise
    except Exception:  # noqa: BLE001 - no register
        r = None
    return r[0] if r else None


def for_licence(con, cod: str, contrat: str | None, paysage: dict | None = None) -> dict:
    try:
        link = con.execute("""SELECT etab, discipline FROM core.licence_success_link WHERE cod_aff_form = ?
                              ORDER BY session DESC LIMIT 1""", [cod]).fetchone()
    except duckdb.OutOfMemoryException:
        raise
    except Exception:  # noqa: BLE001
        link = None
    etab, disc = link if link else (None, None)
    year = salary_year(con, MASTER)
    out = {"kind": "licence", "annee": year, "etab_label": SU.UNIVERSITY_LABEL.get(etab, etab) if etab else None,
           "discipline_label": SU.DISCIPLINES[disc][1] if disc else None, "masters": [], "sans_salaire": 0, "en_parties": [],
           "total": None, "france": _total(con, "all", MASTER, year), "licence": None, "licence_france": None,
           "annee_licence": salary_year(con, LICENCE)}
    out["licence_france"] = _total(con, "all", LICENCE, out["annee_licence"])
    pid = (SU.SIES_PAYSAGE if paysage is None else paysage).get(etab) if etab else None
    if contrat != "Public" or pid is None:
        out["status"] = "non_rattachee"
        return out
    # the university is known even when the licence's discipline is not: its totals stand, its masters need the discipline
    rows = _rows(con, "id_paysage = ? AND type_diplome = ? AND diplome <> 'all' AND discipline = ?", [pid, MASTER, disc]) if disc else []
    one, parts = _one(rows, year)
    ms = [view(r) for r in one]
    shown = [m for m in ms if m["mediane"] is not None]
    shown.sort(key=lambda m: (-(m["sortants"] or 0), m["libelle"] or ""))   # never by a salary
    out["masters"] = shown
    out["sans_salaire"] = len(ms) - len(shown)
    out["en_parties"] = sorted({r["libelle"] or "" for r in parts})
    out["total"] = _total(con, pid, MASTER, year)
    lic = _total(con, pid, LICENCE, out["annee_licence"])
    out["licence"] = lic if lic and lic["mediane"] is not None else None
    out["status"] = "ok" if shown or out["total"] else "non_publie"
    return out


def for_ecole(con, cod: str, fili: str) -> dict:
    pid = _paysage(con, cod)
    lines = []
    for t in FILI_ECOLE[fili]:
        year = salary_year(con, t)
        own = _total(con, pid, t, year) if pid else None
        if own is not None and own["mediane"] is not None:
            lines.append({"type_diplome": t, "annee": year, "ecole": own, "france": _total(con, "all", t, year)})
    return {"kind": "ecole", "status": "ok" if lines else ("non_rattachee" if pid is None else "non_publie"), "lignes": lines}


def for_formation(con, cod: str, fili: str | None, contrat: str | None) -> dict | None:
    """The salary block of a formation page, or None (the page then shows the Céreq national figure alone)."""
    if not _ready(con):
        return None
    if fili in SU.LICENCE_FILI:
        return for_licence(con, cod, contrat)
    if fili in FILI_ECOLE:
        return for_ecole(con, cod, fili)
    if fili == "BUT":
        return {"kind": "but", "status": "non_publie"}
    return None
