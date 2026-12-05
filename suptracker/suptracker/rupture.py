"""Sprint A3 « Chiffres justes » (owner, 2026-12-05): a published indicator whose calculation changed, measured and said.

`config.RUPTURES` names, per indicator, the first campaign of a new calculation. This module MEASURES the break on an
independent source and gives the pages their sentence; nothing here is typed.

The official access rate (`taux_acces_ens`). Each formation's public report (rapports.py: verified, one formation per report)
prints the candidates « en position de recevoir une proposition » and the confirmed candidates, frozen in July. Per campaign
with at least MIN_RAPPORTS such reports:

  * `egal`: the share of formations whose official rate is the report's figure (within TOLERANCE point, the rate is published
    as a whole number);
  * `ecart`: the mean of (official rate - report figure), in points.

Measured on the committed warehouse: 2025 = the report's figure on 99.9 % of formations; 2022-2024 = on about six in ten, the
official rate standing above the report's by 3.7 to 7 points on average. The same formations seen in 2024 and 2025 (`memes`):
their report figure rose while their official rate fell. The ministry announced nothing: the page says it is an observation.

What follows from a break (enforced where each figure is computed, red team CJ): no forecast error, range or zone stability is
measured across it (calibration.py), a forecast reads only the campaigns calculated like the latest one, a chart does not join
the two sides and no sentence compares them.
"""
from __future__ import annotations

from . import config

TAUX = "taux_acces_ens"
RANGS = "rang_dernier_appele"
MIN_RAPPORTS = 100       # verified single-formation reports a campaign needs to be measured
TOLERANCE = 1.0          # points: the official rate is published as a whole number


def _has(con, schema: str, table: str) -> bool:
    return bool(con.execute("SELECT count(*) FROM information_schema.tables WHERE table_schema = ? AND table_name = ?",
                            [schema, table]).fetchone()[0])


def mesure(con) -> list[dict]:
    """Per campaign: reports compared, share equal to the official rate, mean gap (official - report)."""
    if not _has(con, "core", "rapport"):
        return []
    rows = con.execute(f"""
        SELECT r.session, count(*) AS n,
               avg(CASE WHEN abs(f.{TAUX} - 100.0 * r.en_position / r.confirmes) <= {TOLERANCE} THEN 1.0 ELSE 0.0 END) AS egal,
               avg(f.{TAUX} - 100.0 * r.en_position / r.confirmes) AS ecart
        FROM core.rapport r JOIN core.formation_year f USING (session, cod_aff_form)
        WHERE r.recoupe AND r.n_formations = 1 AND r.confirmes > 0 AND r.en_position <= r.confirmes AND f.{TAUX} IS NOT NULL
        GROUP BY 1 ORDER BY 1""").fetchall()
    return [{"session": s, "n": n, "egal": e, "ecart": d} for s, n, e, d in rows if n >= MIN_RAPPORTS]


def mesure_rangs(con) -> list[dict]:
    """A second measure, on every formation of every campaign (no report needed): the share of formations whose official rate
    is the SUM of the published last-called ranks over the confirmed candidates of the main phase (within TOLERANCE), and the
    mean of (that ratio - official rate). 2025: every formation; before: about three in ten, the ranks running past the
    confirmed candidates on one formation in seven."""
    rg = " + ".join(f"coalesce(ran_grp{g}, 0)" for g in (1, 2, 3))
    rows = con.execute(f"""
        SELECT session, count(*) AS n,
               avg(CASE WHEN abs({TAUX} - 100.0 * ({rg}) / nb_voe_pp) <= {TOLERANCE} THEN 1.0 ELSE 0.0 END) AS egal,
               avg(100.0 * ({rg}) / nb_voe_pp - {TAUX}) AS ecart
        FROM core.formation_year WHERE {TAUX} IS NOT NULL AND nb_voe_pp > 0 AND ran_grp1 IS NOT NULL
        GROUP BY 1 ORDER BY 1""").fetchall()
    return [{"session": s, "n": n, "egal": e, "ecart": d} for s, n, e, d in rows if n >= MIN_RAPPORTS]


def memes(con, depuis: int) -> dict | None:
    """The formations (lineages) with a verified report in `depuis` - 1 AND `depuis`: how their report figure and their
    official rate moved between the two campaigns."""
    if not _has(con, "core", "rapport"):
        return None
    r = con.execute(f"""
        WITH a AS (SELECT l.lineage_id, r.session, 100.0 * r.en_position / r.confirmes AS rap, f.{TAUX} AS off
                   FROM core.rapport r JOIN core.formation_year f USING (session, cod_aff_form)
                   JOIN core.lineage l USING (session, cod_aff_form)
                   WHERE r.recoupe AND r.n_formations = 1 AND r.confirmes > 0 AND r.en_position <= r.confirmes AND f.{TAUX} IS NOT NULL)
        SELECT count(*), avg(y.rap - x.rap), avg(y.off - x.off)
        FROM a x JOIN a y USING (lineage_id) WHERE x.session = ? AND y.session = ?""", [depuis - 1, depuis]).fetchone()
    return {"n": r[0], "rapport": r[1], "officiel": r[2]} if r and r[0] >= MIN_RAPPORTS else None


def build(con) -> dict:
    """mart.rupture (one row per indicator and measured campaign) and mart.rupture_memes."""
    con.execute("CREATE SCHEMA IF NOT EXISTS mart")
    con.execute("""CREATE OR REPLACE TABLE mart.rupture (indicator VARCHAR, depuis INTEGER, session INTEGER, n INTEGER,
        egal DOUBLE, ecart DOUBLE)""")
    con.execute("""CREATE OR REPLACE TABLE mart.rupture_memes (indicator VARCHAR, depuis INTEGER, n INTEGER, rapport DOUBLE,
        officiel DOUBLE)""")
    out = {}
    for depuis in config.RUPTURES.get(TAUX, ()):
        ms = mesure(con)
        con.executemany("INSERT INTO mart.rupture VALUES (?, ?, ?, ?, ?, ?)",
                        [(TAUX, depuis, m["session"], m["n"], m["egal"], m["ecart"]) for m in ms] or [(None,) * 6])
        con.execute("DELETE FROM mart.rupture WHERE indicator IS NULL")
        mm = memes(con, depuis)
        if mm:
            con.execute("INSERT INTO mart.rupture_memes VALUES (?, ?, ?, ?, ?)", [TAUX, depuis, mm["n"], mm["rapport"], mm["officiel"]])
        out[depuis] = {"mesure": ms, "memes": mm}
    for depuis in config.RUPTURES.get(RANGS, ()):
        rs = mesure_rangs(con)
        if rs:
            con.executemany("INSERT INTO mart.rupture VALUES (?, ?, ?, ?, ?, ?)",
                            [(RANGS, depuis, m["session"], m["n"], m["egal"], m["ecart"]) for m in rs])
        out.setdefault(depuis, {})["rangs"] = rs
    return out


def served(con) -> dict:
    """{indicator: {depuis, mesure: [...], memes, avant, apres}} for the pages (META.ruptures): the breaks of config.RUPTURES
    inside the campaigns served, with what was measured (possibly nothing: the break is still said, without a figure)."""
    out = {}
    for ind, years in config.RUPTURES.items():
        inside = [y for y in years if min(config.YEARS) < y <= max(config.YEARS)]
        if not inside:
            continue
        depuis = max(inside)
        ms, mm = [], None
        try:
            ms = [{"session": s, "n": n, "egal": e, "ecart": d} for s, n, e, d in con.execute(
                "SELECT session, n, egal, ecart FROM mart.rupture WHERE indicator = ? AND depuis = ? ORDER BY 1", [ind, depuis]).fetchall()]
            r = con.execute("SELECT n, rapport, officiel FROM mart.rupture_memes WHERE indicator = ? AND depuis = ?", [ind, depuis]).fetchone()
            mm = {"n": r[0], "rapport": r[1], "officiel": r[2]} if r else None
        except Exception:  # noqa: BLE001 - warehouse built before sprint A3: the break is said without its measure
            pass
        apres = next((m for m in ms if m["session"] == depuis), None)
        avant = [m for m in ms if m["session"] < depuis]
        out[ind] = {"depuis": depuis, "mesure": ms, "memes": mm, "apres": apres,
                    # the campaigns before, pooled by their reports: the mean gap the page prints
                    "avant": ({"n": sum(m["n"] for m in avant), "sessions": [m["session"] for m in avant],
                               "egal": sum(m["egal"] * m["n"] for m in avant) / sum(m["n"] for m in avant),
                               "ecart": sum(m["ecart"] * m["n"] for m in avant) / sum(m["n"] for m in avant)} if avant else None)}
    return out


def phrase(r: dict | None) -> str:
    """The method sentence about the access rate's break, written from the measure (twin of the page's ruptureTxt)."""
    if not r:
        return ""
    d = r["depuis"]
    fr = lambda v, n=0: f"{v:.{n}f}".replace(".", ",")   # noqa: E731
    nb = lambda v: f"{v:,}".replace(",", "\u202f")         # noqa: E731
    s = (f"À partir de {d}, le taux d'accès publié par le ministère n'est plus calculé comme avant : les taux de {d} et ceux "
         f"des campagnes précédentes ne se comparent pas.")
    a, b = r.get("apres"), r.get("avant")
    if a and b:
        s += (f" Constat fait sur les rapports publics des formations (le ministère ne l'a pas annoncé) : en {d}, le taux "
              f"officiel est le chiffre du rapport pour {fr(100 * a['egal'], 1)} % des {nb(a['n'])} formations comparées ; avant, "
              f"il l'était pour {fr(100 * b['egal'])} % des {nb(b['n'])} formations comparées et le dépassait de "
              f"{fr(b['ecart'], 1)} points en moyenne.")
    return s
