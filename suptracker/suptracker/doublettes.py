"""Sprint "Doublettes": proposal rates by Terminale specialty doublette and by bac route (voie), everywhere a student looks.

What the open data allows (checked on the real warehouse, red team D1):
  - The SIES specialty files publish, per GROUP of formations (e.g. "Licence Sciences juridiques"), NATIONAL, bac général
    only, and per doublette: the candidates (people with at least one vœu in the group; the SIES column is named "voeux"),
    those with at least one proposal and those who accepted. Never per establishment, never per formation.
    Proposal rate of a doublette in a group = candidates with a proposal / candidates, pooled over the campaigns (sums, then
    the ratio).
  - There is no doublette for bac techno or pro. Each formation publishes, per series, its candidates and proposals:
    the per-route ("voie") proposal rate of THIS formation, the sprint-B4 indicator (journey.series_rate_sql).

"Autres doublettes" (owner's rule, 2026-11-08): in a group, a doublette with fewer than 20 candidates over the campaigns
is "rare". The rare doublettes of a group are pooled into one "Autres doublettes" bucket (exact sum of their counts),
shown as an ESTIMATION in place of the student's doublette when that doublette is rare there. A doublette with enough
candidates is never replaced by the bucket.

Never a chance: "parmi les candidats ayant cette doublette, X % ont reçu au moins une proposition dans ce groupe".
"""
from __future__ import annotations

from . import tables as TB

from . import journey as J

THRESHOLD = 20                     # candidates over the campaigns, same rule as the series (journey.MIN_SERIES_CANDIDATES)
# Counting break (found on real data, 2026-11-08): in a few groups the 2023 and 2024 rows count about 2-3x more
# "candidates" while the proposals barely move (Licence L.AS: 96 307 -> 272 454 -> 262 625 -> 103 979 candidates for
# 53 522 -> 55 246 -> 56 058 -> 53 442 proposals): those rows count something else (vœux, most likely). Fixed rule: in
# a group whose proposals are at least BREAK_MIN_PROP every campaign, a campaign with more than BREAK_CAND x the group's
# smallest candidate count while its proposals stay under BREAK_PROP x the smallest is left out of every rate of that
# group (pooled, trend, rare flag, "Autres doublettes"), and the page says so. Small groups are not judged (noise).
BREAK_CAND, BREAK_PROP, BREAK_MIN_PROP = 2.0, 1.5, 2000
VOIES = ("bg", "bt", "bp")


def _has(con, schema: str, table: str) -> bool:
    return TB.has(con, schema, table)          # audit 8 ninth pass (lot W): once per warehouse file


def label(dkey: str | None) -> str:
    if not dkey:
        return ""
    return " + ".join(J.SPECIALTY_SHORT.get(s, s) for s in dkey.split("+"))


def rate(prop, cand) -> float | None:
    return None if not cand else round(100.0 * (prop or 0) / cand, 1)


# ------------------------------------------------------------------------- build
def build(con) -> int:
    """mart.spe_group: per group of formations (not the national row), doublette and campaign; rare flag per (group, doublette)."""
    con.execute("CREATE SCHEMA IF NOT EXISTS mart")
    if not _has(con, "mart", "spe_filiere"):
        con.execute("""CREATE OR REPLACE TABLE mart.spe_group (type_key VARCHAR, type_label VARCHAR, doublette_key VARCHAR,
            session BIGINT, candidats BIGINT, propositions BIGINT, acceptations BIGINT, rare BOOLEAN)""")
        con.execute("CREATE OR REPLACE TABLE mart.spe_break (type_key VARCHAR, session BIGINT, candidats BIGINT, propositions BIGINT)")
        return 0
    con.execute(f"""
    CREATE OR REPLACE TABLE mart.spe_break AS
    WITH t AS (SELECT type_key, session, sum(candidats) c, sum(propositions) p FROM mart.spe_filiere
               WHERE type_key <> '{J.NATIONAL_TYPE}' AND doublette_key IS NOT NULL GROUP BY 1, 2),
    m AS (SELECT type_key, min(c) mc, min(p) mp FROM t GROUP BY 1)
    SELECT t.type_key, t.session, t.c AS candidats, t.p AS propositions FROM t JOIN m USING (type_key)
    WHERE m.mp >= {BREAK_MIN_PROP} AND t.c > {BREAK_CAND} * m.mc AND t.p < {BREAK_PROP} * m.mp
    ORDER BY 1, 2""")
    con.execute(f"""
    CREATE OR REPLACE TABLE mart.spe_group AS
    WITH g AS (
      SELECT f.type_key, any_value(f.type_label ORDER BY f.session DESC) OVER (PARTITION BY f.type_key) AS type_label,
             f.doublette_key, f.session, f.candidats, f.propositions, f.acceptations
      FROM mart.spe_filiere f ANTI JOIN mart.spe_break b USING (type_key, session)
      WHERE f.type_key <> '{J.NATIONAL_TYPE}' AND f.doublette_key IS NOT NULL)
    SELECT g.*, sum(candidats) OVER (PARTITION BY type_key, doublette_key) < {THRESHOLD} AS rare
    FROM g ORDER BY type_key, doublette_key, session""")
    return con.execute("SELECT count(*) FROM mart.spe_group").fetchone()[0]


# ------------------------------------------------------------------------- serving
def _pack(rows: list[tuple]) -> dict:
    """rows = (session, candidats, propositions, acceptations): pooled figures + per-campaign trend."""
    by = {}
    for s, c, p, a in rows:
        x = by.setdefault(s, [0, 0, 0])
        x[0] += c or 0
        x[1] += p or 0
        x[2] += a or 0
    cand = sum(v[0] for v in by.values())
    prop = sum(v[1] for v in by.values())
    acc = sum(v[2] for v in by.values())
    return {"candidats": cand, "propositions": prop, "acceptations": acc, "taux": rate(prop, cand), "campagnes": len(by),
            "trend": [{"session": s, "candidats": v[0], "taux": rate(v[1], v[0])} for s, v in sorted(by.items())]}


def for_group(con, type_key: str | None) -> dict | None:
    """Every doublette of one group (pooled + trend), the rare ones flagged, the 'Autres doublettes' bucket and all candidates."""
    return for_groups(con, [type_key]).get(type_key) if type_key else None


def for_groups(con, type_keys) -> dict:
    """{type_key: its group} for several groups, in one read (audit 10, PR 13: one read per group and per card before)."""
    keys = sorted(set(type_keys) - {None, ""})
    if not keys or not _has(con, "mart", "spe_group"):
        return {}
    q = ", ".join("?" * len(keys))
    par: dict = {}
    for t, *r in con.execute(f"""SELECT type_key, doublette_key, session, candidats, propositions, acceptations, rare, type_label
                                 FROM mart.spe_group WHERE type_key IN ({q}) ORDER BY type_key, doublette_key, session""", keys).fetchall():
        par.setdefault(t, []).append(r)
    breaks: dict = {}
    if par and _has(con, "mart", "spe_break"):
        for t, s in con.execute(f"SELECT type_key, session FROM mart.spe_break WHERE type_key IN ({q}) ORDER BY 1, 2", keys).fetchall():
            breaks.setdefault(t, []).append(s)
    return {t: _groupe(t, rows, breaks.get(t, [])) for t, rows in par.items()}


def _groupe(type_key: str, rows: list, breaks: list) -> dict:
    per, rare = {}, {}
    for d, s, c, p, a, r, _lab in rows:
        per.setdefault(d, []).append((s, c, p, a))
        rare[d] = bool(r)
    doubl = []
    for d, rs in per.items():
        x = _pack(rs)
        doubl.append({"key": d, "label": label(d), "rare": rare[d], **x})
    doubl.sort(key=lambda x: (-x["candidats"], x["key"]))
    autres = _pack([r for d, rs in per.items() if rare[d] for r in rs])
    autres["n_doublettes"] = sum(1 for d in per if rare[d])
    return {"type_key": type_key, "label": rows[0][6], "seuil": THRESHOLD, "campagnes_ecartees": breaks,
            "tous": _pack([r for rs in per.values() for r in rs]), "autres": autres, "doublettes": doubl}


def pick(group: dict | None, dkey: str | None) -> dict | None:
    """The figure to show for a student's doublette in a group: its own, or the 'Autres doublettes' estimation when rare.
    Python twin of the page's pickDoublette (red team D3/D6)."""
    if not group or not dkey:
        return None
    mine = next((d for d in group["doublettes"] if d["key"] == dkey), None)
    if mine and not mine["rare"]:
        return {"source": "doublette", "key": dkey, "label": mine["label"], "taux": mine["taux"], "candidats": mine["candidats"],
                "trend": mine["trend"]}
    a = group["autres"]
    if not a["candidats"]:
        return None
    return {"source": "autres", "key": dkey, "label": label(dkey), "taux": a["taux"], "candidats": a["candidats"],
            "n_doublettes": a["n_doublettes"], "trend": a["trend"], "estimation": True}


def type_of(con, cod: str, session: int | None = None) -> str | None:
    if not (_has(con, "core", "taxonomy_link") and _has(con, "core", "taxonomy_rule")):
        return None
    r = con.execute("""SELECT r.spe_type_key FROM core.taxonomy_link t JOIN core.taxonomy_rule r USING (rule_id)
                       WHERE t.cod_aff_form = ? AND (? IS NULL OR t.session = ?) ORDER BY t.session DESC LIMIT 1""",
                    [cod, session, session]).fetchone()
    return r[0] if r else None


def series(con, cod: str, session: int | None = None) -> dict:
    """Per-route proposal rate of THIS formation, each campaign of its lineage (the sprint-B4 indicator). A code can belong to
    several lineages over the campaigns (812 codes do): the lineage is the one of (cod, session), the record the page shows (Codex)."""
    return series_many(con, [cod], session)[cod]


def series_many(con, cods: list[str], session: int | None = None) -> dict:
    """{code: `series`} for several formations, in two reads (audit 10, PR 13: two reads per card before)."""
    if not cods:
        return {}
    lin = dict(con.execute(f"""SELECT cod_aff_form, lineage_id FROM core.lineage WHERE cod_aff_form IN ({', '.join('?' * len(cods))})
        AND (? IS NULL OR session = ?) QUALIFY row_number() OVER (PARTITION BY cod_aff_form ORDER BY session DESC) = 1""",
                           [*cods, session, session]).fetchall())
    # sprint A3 (owner, 2026-12-05): beside the route's PROPOSAL rate (proposals sent, every phase), its ESTIMATED ACCESS
    # (journey.series_access_sql: the official access rate scaled to the route, the figure the zones and the search card read).
    # The estimates per pair start from the access scale: started from the proposal rate they stood 11 points under the
    # report figures they stand in for (measured on the 2025 reports, red team CJ3)
    cols = ", ".join(f"{J.series_candidates_sql(s)} AS c_{s}, fy.prop_tot_{s} AS p_{s}, {_acces_sql(s)} AS a_{s}" for s in VOIES)
    par: dict = {}
    for col, args in (("l.lineage_id", sorted({x for x in lin.values() if x is not None})), ("fy.cod_aff_form", [c for c in cods if c not in lin])):
        if args:
            for k, *r in con.execute(f"""SELECT {col}, fy.session, {cols} FROM core.formation_year fy JOIN core.lineage l USING (session, cod_aff_form)
                                         WHERE {col} IN ({', '.join('?' * len(args))}) ORDER BY fy.session""", args).fetchall():
                par.setdefault((col, k), []).append(r)
    return {c: _voies(par.get(("l.lineage_id", lin[c]) if c in lin else ("fy.cod_aff_form", c), [])) for c in cods}


# owner, 2026-12-27 (« si cela est proche de 100 % de le redresser et se caler à 100 % comme dans la formation 8590 »): up to one tenth
# more proposals than candidates (55 for 53) reads 100 %, and the page says so; beyond, the counts say nothing
PROCHE = 11                                    # proposals for 10 candidates


def depasse(prop, cand) -> str | None:
    """More proposals than candidates in the ministry's own counts (2023 and 2024 only):
    "cale" = close to 100 %, read as 100 %; "trop" = too far, or proposals for no candidate at all: no rate."""
    if cand is None or prop is None or prop <= cand:
        return None
    return "cale" if 10 * prop <= PROCHE * cand else "trop"


def _acces_sql(s: str) -> str:
    """The estimated access with both proposal rates, the route's and that of all candidates, never above 100 %."""
    part, tous = J.series_rate_sql(s), "1.0 * fy.prop_tot / nullif(fy.nb_voe_pp + coalesce(fy.nb_voe_pc, 0), 0)"
    return (J.series_access_sql(s).replace(part, f"CASE WHEN {part} > 100 THEN 100.0 ELSE {part} END")
            .replace(tous, f"CASE WHEN {tous} > 1 THEN 1.0 ELSE {tous} END"))


def _voies(rows: list) -> dict:
    out = {}
    for i, s in enumerate(VOIES):
        # owner, 2026-12-27: no rate is drawn above 100 %; the campaign is marked (`cale`: 100 %; `trop`: no point) and the page says
        # why. The estimated access (the official rate scaled by the same two counts) reads the same 100 % when they are `cale`
        # (_acces_sql), and goes with the rate when they are `trop`
        d = [depasse(r[2 + 3 * i], r[1 + 3 * i]) for r in rows]
        trend = [{"session": r[0], "candidats": r[1 + 3 * i], "taux": {"trop": None, "cale": 100.0}[m] if m else rate(r[2 + 3 * i], r[1 + 3 * i]),
                  "acces": None if r[3 + 3 * i] is None or m == "trop" else round(r[3 + 3 * i], 1),
                  **({m: True} if m else {})} for r, m in zip(rows, d)]
        last = trend[-1] if trend else {"candidats": None, "taux": None, "acces": None}
        out[s] = {"label": J.SERIES_LABEL[s], "candidats": last["candidats"], "taux": last["taux"], "acces": last["acces"],
                  "fragile": (last["candidats"] or 0) < THRESHOLD, "trend": trend}
    return out


def for_formation(con, cod: str, session: int | None = None) -> dict:
    """The block of the formation page: per route for this formation, per doublette for its group (national)."""
    t = type_of(con, cod, session)
    g = for_group(con, t)
    return {"series": series(con, cod, session), "groupe": g, "status": "ok" if g else "sans_groupe"}


def autres_by_type(con) -> dict:
    """{type_key: pooled 'Autres doublettes' bucket} for every group (stage 1 of Mon parcours)."""
    if not _has(con, "mart", "spe_group"):
        return {}
    out = {}
    for t, s, c, p, a in con.execute("""SELECT type_key, session, sum(candidats), sum(propositions), sum(acceptations)
                                        FROM mart.spe_group WHERE rare GROUP BY 1, 2 ORDER BY 1, 2""").fetchall():
        out.setdefault(t, []).append((s, c, p, a))
    res = {}
    for t, rs in out.items():
        res[t] = _pack(rs)
        res[t]["n_doublettes"] = con.execute("SELECT count(DISTINCT doublette_key) FROM mart.spe_group WHERE type_key = ? AND rare",
                                             [t]).fetchone()[0]
    return res


# ------------------------------------------------------------------------- per-formation estimate: removed (owner, 2026-12-13)
# No open data crosses doublette x formation x establishment. Until 2026-12-13 the site estimated it as the formation's bac
# général access x the doublette's NATIONAL ratio in its group. Measured on 2025's published pair lines (3,000 formations,
# 8 pairs), that estimate was no nearer than the bac général access alone (7 pairs of 8; pairs under 5 % of a formation's
# candidates: 9.7 points against 8.6) while moving the figure by up to 20 points: it is gone. With no published figure and no
# similar formations, the pages show the formation's bac général figure, named so. The group's figures stay national figures.
