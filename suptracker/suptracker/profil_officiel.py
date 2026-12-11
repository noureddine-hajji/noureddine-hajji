"""The access figures each Parcoursup fiche publishes per type of bac (owner, 2026-12-11: « au plus proche des chiffres
officiels », step 1: the figures enter the warehouse; no page reads them yet).

The fiche's « selon mon profil » block prints, for the lycéens of terminale of ONE type of bac in the previous campaign's MAIN
phase: the candidates, those ranked, those who received a proposal, the ACCESS RATE (truncated to the unit, printed only from
two proposals) and those who joined. `scripts/fiches_profil.py` harvests it into data/fiches/profil/profil.csv, one row per
formation x year x bac, the three bacs or none.

`build` checks every row again and keeps a (formation, year) WHOLE or not at all, then compares the fiche's candidates with
the ministry's own main-phase count of that bac for that campaign (`nb_voe_pp_<bac>`): `concorde` is true when both are
within `CONCORDE` of each other, false when they are not, NULL when the ministry publishes no count to compare with (campaign
not published yet, formation absent from it). A later page may show a fiche rate only when `concorde` is true: a fiche whose
counts are another population's is not this formation's figure.

Nothing here is computed: the rate is the fiche's, as printed. A row without a printed rate has none.

`niveaux` MEASURES, on the latest campaign, which source can answer a student's « taux pour votre profil », nearest first:
(1) the student's own line of the formation's cross-checked report, (2) the fiche's rate of the bac, (3) the report's total
of the bac, (4) the site's estimate, (5) nothing. It is a measure for the owner, never served.
"""
from __future__ import annotations

import csv
from pathlib import Path

from . import config
from . import journey as J

SRC = Path(__file__).resolve().parents[1] / "data" / "fiches" / "profil"
BACS = ("bg", "bt", "bp")
CONCORDE = 0.05            # fiche candidates vs the ministry's main-phase count: within 5 % of the larger one
MIN_CANDIDATS = J.MIN_SERIES_CANDIDATES   # below: « peu de candidats », no figure put forward


def _int(x):
    """A non-negative integer written in digits, None for an empty cell; anything else raises."""
    x = (x or "").strip()
    if x == "":
        return None
    if not x.isdigit():
        raise ValueError(x)
    return int(x)


def coherent(r: dict) -> bool:
    """The fiche's own arithmetic, checked again at build (the reader's rules, `profil_parse`)."""
    n, cl, p, t, g = r["candidats"], r["classes"], r["propositions"], r["taux"], r["integres"]
    if n is None:
        return False
    if n == 0:
        return cl is None and p is None and t is None and g is None
    if p is None or g is None or p > n or g > p:
        return False
    if cl is not None and (cl > n or p > cl):
        return False
    if t is not None and (p < 2 or t != 100 * p // n):
        return False
    return True


def lire(src: Path | None = SRC) -> tuple[list[dict], dict]:
    """(rows kept, {reason: number of (formation, year) dropped}). A (formation, year) is kept only with its three bacs,
    each once and coherent; a code or a year that is not digits drops it."""
    path = None if src is None else Path(src) / "profil.csv"
    if path is None or not path.exists():
        return [], {}
    groups: dict = {}
    bad: dict = {}
    with open(path, encoding="utf-8", newline="") as f:
        for raw in csv.DictReader(f):
            key = ((raw.get("cod_aff_form") or "").strip(), (raw.get("annee") or "").strip())
            try:
                row = {k: _int(raw.get(k)) for k in ("candidats", "classes", "propositions", "taux", "integres")}
            except ValueError:
                bad[key] = "cellule illisible"
                continue
            row["bac"] = (raw.get("bac") or "").strip()
            groups.setdefault(key, []).append(row)
    kept, drops = [], {}

    def drop(reason):
        drops[reason] = drops.get(reason, 0) + 1

    for key in sorted(set(groups) | set(bad)):
        cod, annee = key
        rows = groups.get(key, [])
        if key in bad:
            drop(bad[key])
        elif not (cod.isdigit() and annee.isdigit() and len(annee) == 4):
            drop("code ou année illisible")
        elif sorted(r["bac"] for r in rows) != sorted(BACS):
            drop("pas les trois bacs, chacun une fois")
        elif not all(coherent(r) for r in rows):
            drop("comptes incohérents")
        else:
            kept += [{"cod_aff_form": cod, "annee": int(annee), **r} for r in rows]
    return kept, drops


def concorde(fiche: int | None, ministere: int | None) -> bool | None:
    """Do the fiche's candidates and the ministry's main-phase count describe the same candidates? None = nothing to compare."""
    if fiche is None or ministere is None:
        return None
    return abs(fiche - ministere) <= CONCORDE * max(fiche, ministere)


def build(con, src: Path | None = SRC) -> dict:
    """core.fiche_profil (cod_aff_form, annee, bac, candidats, classes, propositions, taux, integres, ministere, concorde)."""
    con.execute("CREATE SCHEMA IF NOT EXISTS core")
    con.execute("""CREATE OR REPLACE TABLE core.fiche_profil (cod_aff_form VARCHAR, annee INTEGER, bac VARCHAR,
        candidats INTEGER, classes INTEGER, propositions INTEGER, taux INTEGER, integres INTEGER, ministere INTEGER,
        concorde BOOLEAN)""")
    rows, drops = lire(src)
    sies = {}
    if rows:
        years = sorted({r["annee"] for r in rows})
        for cod, session, bg, bt, bp in con.execute("""SELECT cod_aff_form, session, nb_voe_pp_bg, nb_voe_pp_bt, nb_voe_pp_bp
                FROM core.formation_year WHERE list_contains(?, session)""", [years]).fetchall():
            sies[(str(cod), int(session))] = {"bg": bg, "bt": bt, "bp": bp}
    out = []
    for r in rows:
        m = sies.get((r["cod_aff_form"], r["annee"]), {}).get(r["bac"])
        m = None if m is None else int(m)
        out.append((r["cod_aff_form"], r["annee"], r["bac"], r["candidats"], r["classes"], r["propositions"], r["taux"],
                    r["integres"], m, concorde(r["candidats"], m)))
    if out:
        con.executemany("INSERT INTO core.fiche_profil VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", out)
    return {"lignes": len(out), "formations": len({(o[0], o[1]) for o in out}), "ecartees": drops}


def _has(con) -> bool:
    return bool(con.execute("""SELECT count(*) FROM information_schema.tables WHERE table_schema = 'core'
        AND table_name = 'fiche_profil'""").fetchone()[0])


def usable(row: dict | None) -> bool:
    """A fiche rate a page may put forward: printed, the ministry's candidates, at least MIN_CANDIDATS of them."""
    return bool(row and row.get("taux") is not None and row.get("concorde") is True
                and (row.get("candidats") or 0) >= MIN_CANDIDATS)


def of_codes(con, cods: list[str], annee: int | None = None) -> dict:
    """{code: {bac: row}} of the campaign `annee` (default: the latest campaign the site serves)."""
    if not cods or not _has(con):
        return {}
    annee = config.YEARS[-1] if annee is None else annee
    cols = ("candidats", "classes", "propositions", "taux", "integres", "ministere", "concorde")
    out: dict = {}
    for cod, bac, *vals in con.execute(f"""SELECT cod_aff_form, bac, {", ".join(cols)} FROM core.fiche_profil
            WHERE annee = ? AND list_contains(?, cod_aff_form)""", [annee, list(cods)]).fetchall():
        out.setdefault(cod, {})[bac] = dict(zip(cols, vals))
    return out


def route(con, cods, serie: str, annee: int | None = None) -> dict:
    """PR 2 (owner, 2026-12-11): {code: {"taux", "candidats", "annee"}} for the formations whose fiche publishes a USABLE
    rate of the bac route `serie` (usable(): rate printed, candidates as the ministry counts them, at least MIN_CANDIDATS),
    campaign `annee` (default: the latest), never where the ministry publishes no proposal to the route. The rate is the fiche's, as printed (truncated), never recomputed. The page puts
    it after the student's own report line and before the report's total of the route and every estimate."""
    if serie not in BACS:
        return {}
    annee = config.YEARS[-1] if annee is None else annee
    rows = {c: r[serie] for c, r in of_codes(con, list(cods), annee).items() if serie in r and usable(r[serie])}
    if not rows:
        return {}
    # PR T4's rule stays: a route whose candidates received NO proposal in the ministry's counts keeps « aucune proposition »
    # (the fiche's rate counts candidates ranked high enough, some of whom had left: 103 rows of 2025 print a small rate there)
    zero = {c for (c,) in con.execute(f"""SELECT cod_aff_form FROM core.formation_year
        WHERE session = ? AND prop_tot_{serie} = 0 AND list_contains(?, cod_aff_form)""", [annee, list(rows)]).fetchall()}
    return {c: {"taux": r["taux"], "candidats": r["candidats"], "annee": annee} for c, r in rows.items() if c not in zero}


def niveaux(con, annee: int | None = None) -> dict:
    """Per bac, the share of the ministry's main-phase candidates of the campaign each source can answer, nearest first.

    The unit is a candidate of the bac in a formation (a vœu, not a person). Level 1's share inside a formation is the share
    of its report's confirmed candidates sitting on a line of at least MIN_CANDIDATS (the report counts a wider population:
    an approximation, said)."""
    annee = config.YEARS[-1] if annee is None else annee
    out = {}
    for bac in BACS:
        rows = con.execute(f"""
            WITH f AS (SELECT fy.cod_aff_form, fy.nb_voe_pp_{bac} AS n, {J.series_candidates_sql(bac)} AS n_est,
                              {J.series_access_sql(bac)} AS est
                       FROM core.formation_year fy WHERE fy.session = {int(annee)} AND fy.nb_voe_pp_{bac} > 0),
                 r AS (SELECT d.cod_aff_form,
                              sum(d.confirmes) AS tot,
                              sum(CASE WHEN NOT d.autres AND d.confirmes >= {MIN_CANDIDATS} AND d.en_position <= d.confirmes
                                       THEN d.confirmes ELSE 0 END) AS own,
                              sum(CASE WHEN d.autres AND d.confirmes >= {MIN_CANDIDATS} AND d.en_position <= d.confirmes
                                       THEN d.confirmes ELSE 0 END) AS autres,
                              sum(d.en_position) AS pos
                       FROM core.rapport_doublette d JOIN core.rapport p USING (cod_aff_form, session)
                       WHERE d.session = {int(annee)} AND d.bac = '{bac}' AND p.recoupe GROUP BY 1),
                 p AS (SELECT cod_aff_form, taux, concorde, candidats FROM core.fiche_profil
                       WHERE annee = {int(annee)} AND bac = '{bac}')
            SELECT f.n, f.n_est, f.est IS NOT NULL, r.tot, r.own, r.autres, r.pos,
                   p.taux IS NOT NULL AND p.concorde IS TRUE AND p.candidats >= {MIN_CANDIDATS}
            FROM f LEFT JOIN r USING (cod_aff_form) LEFT JOIN p USING (cod_aff_form)""").fetchall()
        keys = ("ligne", "autres", "fiche", "rapport_bac", "estimation", "rien")
        acc = dict.fromkeys(keys, 0.0)
        forms = dict.fromkeys(keys, 0)
        total = 0
        for n, n_est, has_est, tot, own, autres, pos, fiche in rows:
            total += n
            rest = float(n)
            if tot:
                a, b = n * (own or 0) / tot, n * (autres or 0) / tot
                acc["ligne"] += a
                acc["autres"] += b
                rest -= a + b
            if fiche:
                k = "fiche"
            elif tot and tot >= MIN_CANDIDATS and (pos or 0) <= tot:
                k = "rapport_bac"
            elif has_est and (n_est or 0) >= MIN_CANDIDATS:
                k = "estimation"
            else:
                k = "rien"
            acc[k] += rest
            if rest > 1e-9:  # Codex, PR #208: a formation whose report lines answer every candidate uses no fallback
                forms[k] += 1
        out[bac] = {"candidats": total, "formations": len(rows),
                    "parts": {k: (round(100 * v / total, 1) if total else None) for k, v in acc.items()},
                    "formations_reste": forms}  # formations with candidates LEFT to that source
    return out
