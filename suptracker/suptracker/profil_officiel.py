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

Owner, 2026-12-12 (« commence par l'affichage des moyennes des admis », step 1: display only, no zone reads them): the same
block prints the terminale GENERAL AVERAGES of the lycéens of that bac who JOINED the formation, in tenths of pupils (« 8
élèves sur 10 avaient entre 15 et 17,99 de moyenne générale »), computed over the last one to three years. `build` keeps
them in `core.fiche_moyennes` exactly as printed (`tranches`: closed shapes, ordered, inside 0-20; a (formation, year) with
one unreadable cell loses ALL its bands, never half), `moyennes` serves them for a page: only beside a bac's row whose
candidates are the ministry's (`concorde`). They describe who joined, never a required level or a chance.
"""
from __future__ import annotations

from . import tables as TB

import csv
import json
from pathlib import Path

from . import config
from . import journey as J
from . import rapports as RP

SRC = Path(__file__).resolve().parents[1] / "data" / "fiches" / "profil"
BACS = ("bg", "bt", "bp")
CONCORDE = 0.05            # fiche candidates vs the ministry's main-phase count: within 5 % of the larger one
MIN_CANDIDATS = J.MIN_SERIES_CANDIDATES   # below: « peu de candidats », no figure put forward
FORMES = ((1, 8, 1), (1, 9), (9, 1), (10,))   # the only ways the fiche splits ten pupils into bands of averages
BASES = (1, 2, 3)                              # « calculé à partir des données des N dernières années »
JOINT = 0.011                                  # two bands touch (15 then 15) or follow at the hundredth (17,99 then 18)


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


def tranches(cell: str | None, base: str | None) -> tuple[int, list] | None:
    """(years covered, [[pupils out of ten, lowest average, highest average], …]) of one harvested cell, None when the fiche
    prints no band for that bac. Anything but the fiche's own closed shapes raises ValueError: the caller then drops every
    band of the formation, never keeps half of them."""
    cell, base = (cell or "").strip(), (base or "").strip()
    if cell == "":
        if base != "":
            raise ValueError("years without bands")
        return None
    if not base.isdigit() or int(base) not in BASES:
        raise ValueError(f"years {base!r}")
    try:
        data = json.loads(cell)
    except ValueError as e:
        raise ValueError("not JSON") from e
    if not isinstance(data, list) or not all(isinstance(t, list) and len(t) == 3 for t in data):
        raise ValueError("shape")
    out = []
    for n, a, b in data:
        if type(n) is not int or any(type(x) not in (int, float) for x in (a, b)):
            raise ValueError("cell types")
        a, b = float(a), float(b)
        if not (a == a and b == b and 0 <= a <= b <= 20):
            raise ValueError("bounds")
        out.append([n, a, b])
    if tuple(t[0] for t in out) not in FORMES:
        raise ValueError("pupils out of ten")
    for (_, _, hi), (_, lo, _) in zip(out, out[1:]):
        if not (hi <= lo <= hi + JOINT):
            raise ValueError("bands out of order or apart")
    return int(base), out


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
            row["base_ans"], row["moyennes"] = raw.get("base_ans"), raw.get("moyennes")   # checked by `tranches` at build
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
    """core.fiche_profil (cod_aff_form, annee, bac, candidats, classes, propositions, taux, integres, ministere, concorde)
    and core.fiche_moyennes (cod_aff_form, annee, bac, base_ans, tranches): the bands of averages of the rows kept above."""
    con.execute("CREATE SCHEMA IF NOT EXISTS core")
    con.execute("""CREATE OR REPLACE TABLE core.fiche_profil (cod_aff_form VARCHAR, annee INTEGER, bac VARCHAR,
        candidats INTEGER, classes INTEGER, propositions INTEGER, taux INTEGER, integres INTEGER, ministere INTEGER,
        concorde BOOLEAN)""")
    con.execute("""CREATE OR REPLACE TABLE core.fiche_moyennes (cod_aff_form VARCHAR, annee INTEGER, bac VARCHAR,
        base_ans INTEGER, tranches VARCHAR)""")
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
        RP._insert(con, "INSERT INTO core.fiche_profil VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", out)
    groups: dict = {}
    for r in rows:
        groups.setdefault((r["cod_aff_form"], r["annee"]), []).append(r)
    bands, illisibles = [], 0
    for (cod, annee), rs in sorted(groups.items()):
        try:
            read = [(r["bac"], tranches(r.get("moyennes"), r.get("base_ans"))) for r in rs]
        except ValueError:
            illisibles += 1                       # one unreadable cell: no band of this formation is kept
            continue
        bands += [(cod, annee, bac, t[0], json.dumps(t[1])) for bac, t in sorted(read) if t]
    if bands:
        RP._insert(con, "INSERT INTO core.fiche_moyennes VALUES (?, ?, ?, ?, ?)", bands)
    return {"lignes": len(out), "formations": len({(o[0], o[1]) for o in out}), "ecartees": drops,
            "moyennes": len(bands), "moyennes_illisibles": illisibles}


def _has(con, table: str = "fiche_profil") -> bool:
    return TB.has(con, "core", table)


def moyennes(con, cod: str, annee: int) -> dict | None:
    """What a formation page shows of the fiche's averages for the campaign `annee`: None when no fiche figure of that campaign
    is in the warehouse (an older campaign's page, a warehouse built before); else {"annee", "lue", "bacs"}: `lue` = this
    formation's fiche block was read and kept, `bacs` = {bac: {"tranches", "base_ans", "integres"}} for each bac whose bands
    are printed AND whose candidates are the ministry's (`concorde`: another population's averages are not this formation's).
    Bands exactly as printed; nothing is computed."""
    if not (_has(con) and _has(con, "fiche_moyennes")):
        return None
    if not con.execute("SELECT 1 FROM core.fiche_profil WHERE annee = ? LIMIT 1", [annee]).fetchone():
        return None
    rows = con.execute("""SELECT p.bac, p.integres, m.base_ans, m.tranches FROM core.fiche_profil p
        LEFT JOIN core.fiche_moyennes m USING (cod_aff_form, annee, bac)
        WHERE p.cod_aff_form = ? AND p.annee = ? AND p.concorde IS TRUE ORDER BY p.bac""", [str(cod), annee]).fetchall()
    lue = bool(con.execute("SELECT 1 FROM core.fiche_profil WHERE cod_aff_form = ? AND annee = ? LIMIT 1",
                           [str(cod), annee]).fetchone())
    return {"annee": annee, "lue": lue,
            "bacs": {bac: {"tranches": json.loads(tr), "base_ans": base, "integres": g} for bac, g, base, tr in rows if tr}}


def usable(row: dict | None) -> bool:
    """A fiche rate a page may put forward: printed, the ministry's candidates, at least MIN_CANDIDATS of them."""
    return bool(row and row.get("taux") is not None and row.get("concorde") is True
                and (row.get("candidats") or 0) >= MIN_CANDIDATS)


def recente(con) -> int | None:
    """The campaign the fiches already publish AFTER the ministry's latest one (2026 today), None when there is none: the home, the
    search pages and « À propos » say it, never a typed year (audit 10, PR 10)."""
    if not _has(con):
        return None
    return con.execute("SELECT max(annee) FROM core.fiche_profil WHERE annee > (SELECT max(session) FROM core.formation_year)").fetchone()[0]


def suivante(con, cod: str, session: int | None) -> dict | None:
    """Rule 6 (owner, 2026-12-18): the « selon mon profil » figures the formation's Parcoursup fiche publishes for a campaign
    AFTER the ministry's latest one, quoted as printed, on the page of the ministry's latest campaign only; None elsewhere.
    {"annee", "bacs": {bac: {"candidats", "classes", "propositions", "taux"}}}: a bac without any lycéen candidate is left out.
    Display only: no zone, estimate or check reads it (they keep the ministry's campaign)."""
    if session is None or not _has(con):
        return None
    latest = TB.lire(con, "SELECT max(session) FROM core.formation_year")[0][0]
    if latest is None or int(session) != int(latest):
        return None
    r = con.execute("SELECT max(annee) FROM core.fiche_profil WHERE cod_aff_form = ? AND annee > ?", [str(cod), int(latest)]).fetchone()
    if not r or r[0] is None:
        return None
    bacs = {}
    for bac, cand, cla, prop, taux in con.execute("""SELECT bac, candidats, classes, propositions, taux FROM core.fiche_profil
            WHERE cod_aff_form = ? AND annee = ? ORDER BY bac""", [str(cod), r[0]]).fetchall():
        if cand:
            bacs[bac] = {"candidats": cand, "classes": cla, "propositions": prop, "taux": taux}
    return {"annee": int(r[0]), "bacs": bacs} if bacs else None


def sans_proposition(con, cods: list[str], bac: str) -> set[str]:
    """The formations of `cods` whose fiche says that no candidate of the bac route `bac` received a proposal in the newest campaign
    the fiches publish (2026 today), out of one candidate at least: the fiche's own count, whatever the number of candidates. A
    formation without that count is not in the set: no figure is not a zero."""
    if bac not in BACS or not cods or not _has(con):
        return set()
    return {c for (c,) in con.execute("""SELECT cod_aff_form FROM core.fiche_profil
        WHERE annee = (SELECT max(annee) FROM core.fiche_profil) AND bac = ? AND propositions = 0 AND candidats > 0
          AND list_contains(?, cod_aff_form)""", [bac, list(cods)]).fetchall()}


def of_codes(con, cods: list[str], annee: int | None = None) -> dict:
    """{code: {bac: row}} of the campaign `annee` (default: the latest campaign the site serves)."""
    if not cods or not _has(con):
        return {}
    annee = config.YEARS[-1] if annee is None else annee
    cols = ("candidats", "classes", "propositions", "taux", "integres", "ministere", "concorde")
    out: dict = {}
    for cod, bac, *vals in TB.lire(con, f"""SELECT cod_aff_form, bac, {", ".join(cols)} FROM core.fiche_profil
            WHERE annee = ? AND list_contains(?, cod_aff_form)""", [annee, list(cods)]):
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
