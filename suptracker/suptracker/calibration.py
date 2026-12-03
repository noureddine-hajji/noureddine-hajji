"""Sprint 5: a calibrated "repère" for the next campaign, back-tested, never a probability.

Open data cannot calibrate a chance of admission: SIES publishes the mentions of ADMITS, not of
CANDIDATES. What can be calibrated honestly is how the published indicators move from one
campaign to the next. For every formation (lineage) this module forecasts, for the next campaign:

* the official access rate (taux_acces_ens), with an 80 % range;
* the share of admits holding each mention or lower (all series), with an 80 % range;

and measures how often a zone of "Mon parcours" (sécurité, cible, ambitieux, hors profil) was
confirmed the next campaign.

Method, fixed before looking at the hold-out year:
* point forecast of the access rate: the predictor (last campaign, mean of the last two, mean of all
  campaigns) with the lowest error on the calibration year (the hold-out minus one); the share of admits: counts pooled
  over all past campaigns, as "Mon parcours" does;
* 80 % range: point + the 10th and 90th percentiles of the errors observed on the calibration
  transitions (the two campaigns before the hold-out), per stratum (selectivity x number of past campaigns for the
  access rate; admits headcount for the share);
* hold-out: the same method forecasts the LATEST campaign without seeing it; the share of its values inside their
  range is the published coverage. The ranges served for the next campaign use the errors of every
  transition, the hold-out included.

Years (PR T3, owner 2026-12-02): every year here is read from config.YEARS, never typed. With YEARS = 2022-2025 the hold-out
is 2025, the calibration transitions 2023 and 2024, the next campaign 2026; adding 2026 to config.YEARS (after the freeze, by
hand) moves them to 2026, (2024, 2025) and 2027 with no other change (tests/test_rehearsal.py builds that case).
"""
from __future__ import annotations

import json
from collections import defaultdict

import duckdb

from . import config
from . import journey as J

LEVEL = 0.80                       # nominal coverage of the ranges
Q_LO, Q_HI = (1 - LEVEL) / 2, 1 - (1 - LEVEL) / 2
HOLDOUT = config.LATEST_YEAR                           # the latest campaign, forecast without being seen
CALIBRATION_TARGETS = (HOLDOUT - 2, HOLDOUT - 1)      # transitions used to set the ranges before the hold-out
PERSISTENCE_TARGETS = (HOLDOUT - 1, HOLDOUT)          # zone stability: the two latest transitions
SIZE_BUCKETS = ((0, 30, "moins de 30 admis"), (30, 100, "30 à 99 admis"), (100, 10 ** 9, "100 admis ou plus"))
MIN_STRATUM = 30                   # fewer errors than this in a stratum: use the pooled errors
PREDICTORS = ("derniere", "moyenne_2", "moyenne")
MENTIONS = J.MENTIONS[:4]          # the mentions a student can choose


def quantile(xs: list[float], q: float) -> float:
    """Linear-interpolation quantile (numpy's default), no numpy needed at serving time."""
    s = sorted(xs)
    if not s:
        raise ValueError("empty")
    pos = (len(s) - 1) * q
    lo, hi = int(pos), min(int(pos) + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (pos - lo)


def size_bucket(n: float | None) -> str:
    n = n or 0
    return next(lab for lo, hi, lab in SIZE_BUCKETS if lo <= n < hi)


def load(con) -> dict:
    """{lineage_id: {session: row}} with the official access rate, the mention counts and the
    margins of the mention x series table (for the bac-général zone, as "Mon parcours" reads it)."""
    cols = ", ".join(f"fy.acc_{m}" for m in J.MENTIONS)
    marg = ", ".join(f"fy.{k}" for k in J.BG_KEYS)
    rows = con.execute(f"""SELECT l.lineage_id, fy.session, fy.cod_aff_form, fy.taux_acces_ens, fy.select_form,
                                  fy.acc_neobac, {cols}, {marg}
                           FROM core.formation_year fy JOIN core.lineage l USING (session, cod_aff_form)""").fetchall()
    out = defaultdict(dict)
    nm = len(J.MENTIONS)
    for r in rows:
        lid, s, cod, t, sel, neo, *rest = r
        acc, mg = rest[:nm], rest[nm:]
        counts = dict(zip(J.MENTIONS, [a or 0 for a in acc]))
        out[lid][s] = {"cod": cod, "taux": t, "selective": sel == "formation sélective", "counts": counts,
                       "margins": dict(zip(J.BG_KEYS, mg)), "neobac": neo}
    return out


def taux_point(hist: list[float], predictor: str) -> float:
    if predictor == "derniere":
        return hist[-1]
    if predictor == "moyenne_2":
        return sum(hist[-2:]) / len(hist[-2:])
    return sum(hist) / len(hist)


def cdf_of(counts_list: list[dict], mention: str) -> tuple[float | None, float]:
    upto = J.MENTIONS[: J.MENTIONS.index(mention) + 1]
    known = sum(sum(c[m] for m in J.MENTIONS) for c in counts_list)
    cum = sum(sum(c[m] for m in upto) for c in counts_list)
    return (cum / known if known else None), known


def taux_stratum(selective: bool, n_hist: int) -> str:
    return f"{'sélective' if selective else 'non sélective'} · {min(n_hist, 3)}{'+' if n_hist >= 3 else ''} campagne(s)"


def errors(data: dict, target: int, predictor: str) -> tuple[list, list]:
    """(access-rate errors, share errors) of forecasting `target` from the campaigns before it."""
    te, ce = [], []
    for lid, years in data.items():
        if target not in years:
            continue
        hist = [s for s in sorted(years) if s < target]
        th = [years[s]["taux"] for s in hist if years[s]["taux"] is not None]
        y = years[target]
        if th and y["taux"] is not None:
            te.append((taux_stratum(y["selective"], len(th)), y["taux"] - taux_point(th, predictor)))
        if hist:
            for m in MENTIONS:
                pred, known = cdf_of([years[s]["counts"] for s in hist], m)
                obs, kn_obs = cdf_of([y["counts"]], m)
                if pred is not None and obs is not None:
                    ce.append((size_bucket(known), m, obs - pred))
    return te, ce


def ranges(errs: list, key=lambda e: e[0], val=lambda e: e[-1]) -> dict:
    """Per stratum (and pooled under '*'): (q_lo, q_hi, n) of the errors."""
    by = defaultdict(list)
    for e in errs:
        by[key(e)].append(val(e))
        by["*"].append(val(e))
    return {k: (quantile(v, Q_LO), quantile(v, Q_HI), len(v)) for k, v in by.items() if v}


def pick(r: dict, stratum: str) -> tuple[float, float, int, str]:
    """The stratum's range, or the pooled one when the stratum has too few errors."""
    if stratum in r and r[stratum][2] >= MIN_STRATUM:
        return (*r[stratum], stratum)
    return (*r["*"], "*")


def choose_predictor(data: dict) -> tuple[str, dict]:
    mae = {}
    for p in PREDICTORS:
        te, _ = errors(data, CALIBRATION_TARGETS[-1], p)
        mae[p] = sum(abs(e[-1]) for e in te) / len(te) if te else float("inf")
    return min(PREDICTORS, key=lambda p: (mae[p], PREDICTORS.index(p))), mae


def backtest(data: dict, predictor: str, calib: tuple = CALIBRATION_TARGETS, target: int = HOLDOUT) -> dict:
    """Ranges set on `calib`, applied to forecast `target`; coverage and error per stratum."""
    te, ce = [], []
    for t in calib:
        a, b = errors(data, t, predictor)
        te += a
        ce += b
    rt, rc = ranges(te), ranges(ce)
    ht, hc = errors(data, target, predictor)
    rep = {"taux": defaultdict(lambda: [0, 0, 0.0]), "cdf": defaultdict(lambda: [0, 0, 0.0])}
    for st, e in ht:
        lo, hi, _, _ = pick(rt, st)
        for k in (st, "*"):
            rep["taux"][k][0] += 1
            rep["taux"][k][1] += lo <= e <= hi
            rep["taux"][k][2] += abs(e)
    for st, m, e in hc:
        lo, hi, _, _ = pick(rc, st)
        for k in (st, "*"):
            rep["cdf"][k][0] += 1
            rep["cdf"][k][1] += lo <= e <= hi
            rep["cdf"][k][2] += abs(e)
    return {"ranges_taux": rt, "ranges_cdf": rc,
            "coverage": {m: {k: (n, inside / n, err / n) for k, (n, inside, err) in v.items()} for m, v in rep.items()}}


def zone_of(years: dict, sessions: list[int], mention: str, taux: float | None) -> dict | None:
    """The bac-général zone "Mon parcours" shows (journey.stage2, serie='bg') for a formation whose
    campaigns `sessions` are known and whose latest access rate is `taux`: pooled mention counts,
    projected into the bac-général bounds when they are usable (journey.zone_reading). None when
    stage 2 shows no zone with a repère (no rate, no known mention, closed to bac général in practice)."""
    if taux is None:
        return None
    rows = [years[s] for s in sessions]
    k = sum(sum(r["counts"][x] for x in J.MENTIONS[: J.MENTIONS.index(mention) + 1]) for r in rows)
    n = sum(sum(r["counts"][x] for x in J.MENTIONS) for r in rows)
    if not n:
        return None
    neo = sum(r["neobac"] or 0 for r in rows)
    bg = sum(r["margins"].get("acc_bg") or 0 for r in rows)
    if neo and bg / neo < J.MIN_GENERAL_SHARE:
        return None                       # stage 2 marks it "non ouvert": no repère, no stability
    rd = J.zone_reading("bg", mention, k, n, [r["margins"] for r in rows])
    z = J.classify_zone(taux, rd["cdf_zone"], *rd["ci_zone"])
    return {**z, "large": J.is_large(z["zone"], z["uncertain"], taux, rd["ci_zone"][0])}


def persistence_key(z: dict) -> tuple[str, bool]:
    """The stability row a zone reads: a « sécurité large » (owner, 2026-11-19) has its own, measured apart from the other
    sure safeties; every other zone, its (zone, incertain) row. A zone read on the student's pair rate (its own report,
    owner 2026-11-19) reads the rows measured with that method, prefixed « paire: »."""
    p = "paire:" if z.get("taux_zone_source") else ""
    return (p + "securite_large", False) if z.get("large") else (p + z["zone"], bool(z.get("uncertain")))


def pair_persistence(con, data: dict, targets=PERSISTENCE_TARGETS) -> dict:
    """The same next-campaign confirmation for zones read on a pair rate: per lineage with the formation's own cross-checked
    reports in both campaigns, per pair detailed in either (journey.pick_pair: its line, else the « Autres » line), the zone of
    the campaigns before (the pair rate of the campaign before) against the next campaign's alone (its pair rate)."""
    try:
        rows = con.execute("""SELECT d.cod_aff_form, d.session, d.doublette_key, d.autres, d.confirmes, d.en_position
            FROM core.rapport_doublette d JOIN core.rapport r USING (cod_aff_form, session) WHERE d.bac = 'bg' AND r.recoupe""").fetchall()
    except duckdb.CatalogException:
        return {}
    rep = defaultdict(list)
    for cod, s, key, autres, conf, pos in rows:
        rep[(cod, s)].append((key, bool(autres), conf, pos))
    out = defaultdict(lambda: [0, 0])
    for t in targets:
        for years in data.values():
            if t not in years or (t - 1) not in years:
                continue
            r0, r1 = rep.get((years[t - 1]["cod"], t - 1)), rep.get((years[t]["cod"], t))
            if not r0 or not r1:
                continue
            hist = [s for s in sorted(years) if s < t]
            for key in sorted({k for k, a, _, _ in r0 + r1 if k and not a}):
                p0, p1 = J.pick_pair(r0, key), J.pick_pair(r1, key)
                if p0 is None or p1 is None:
                    continue
                for m in MENTIONS:
                    z = zone_of(years, hist, m, p0["taux"])
                    if z is None or z["zone"] not in ZONES_WITH_REPERE:
                        continue
                    o = zone_of(years, [t], m, p1["taux"])
                    if o is None:
                        continue
                    k = persistence_key({**z, "taux_zone_source": p0})
                    out[k][0] += 1
                    out[k][1] += o["zone"] == z["zone"]
    return {k: (n, c / n) for k, (n, c) in out.items() if n}


def zone_persistence(data: dict, targets=PERSISTENCE_TARGETS) -> dict:
    """How often the bac-général zone of "Mon parcours" (zone_of: the same reading as the page) was
    confirmed by the next campaign alone, per (zone, uncertain)."""
    out = defaultdict(lambda: [0, 0])
    for t in targets:
        for lid, years in data.items():
            if t not in years or (t - 1) not in years:
                continue
            hist = [s for s in sorted(years) if s < t]
            prev, nxt = years[t - 1], years[t]
            for m in MENTIONS:
                z = zone_of(years, hist, m, prev["taux"])
                if z is None or z["zone"] not in ZONES_WITH_REPERE:
                    continue
                o = zone_of(years, [t], m, nxt["taux"])
                if o is None:
                    continue
                key = persistence_key(z)
                out[key][0] += 1
                out[key][1] += o["zone"] == z["zone"]
    return {k: (n, c / n) for k, (n, c) in out.items() if n}


# PR T4 (owner, 2026-12-02): « sécurité solide » = a sécurité read without uncertainty on at least SOLIDE_MIN_ADMIS admits of the
# student's bac (voeux.read_list's sure safety: neither `uncertain` nor journey's `small_cohort`); how often such a bac-général zone
# was confirmed by the next campaign alone is MEASURED here (the page prints it, never a typed figure)
SOLIDE_MIN_ADMIS = J.SMALL_COHORT


def solide_persistence(data: dict, targets=PERSISTENCE_TARGETS) -> tuple[int, float] | None:
    """(n, rate): the bac-général sécurités of "Mon parcours" (zone_of, official-rate reading) neither uncertain nor read on fewer
    than SOLIDE_MIN_ADMIS bac général admits in the campaign before (stage 2's small_cohort), still sécurités in the next campaign
    alone (« large » or not). None when nothing was measured."""
    n = c = 0
    for t in targets:
        for years in data.values():
            if t not in years or (t - 1) not in years:
                continue
            hist = [s for s in sorted(years) if s < t]
            prev, nxt = years[t - 1], years[t]
            if (prev["margins"].get("acc_bg") or 0) < SOLIDE_MIN_ADMIS:
                continue
            for m in MENTIONS:
                z = zone_of(years, hist, m, prev["taux"])
                if z is None or z["zone"] != "securite" or z["uncertain"]:
                    continue
                o = zone_of(years, [t], m, nxt["taux"])
                if o is None:
                    continue
                n += 1
                c += o["zone"] == "securite"
    return (n, c / n) if n else None


def build_calibration(con) -> dict:
    """mart.forecast (next campaign, per formation and mention), mart.calibration_report and
    mart.zone_persistence. Returns the hold-out coverage."""
    con.execute("CREATE SCHEMA IF NOT EXISTS mart")
    data = load(con)
    latest = max((s for y in data.values() for s in y), default=None)
    con.execute("""CREATE OR REPLACE TABLE mart.forecast (lineage_id VARCHAR, cod_aff_form VARCHAR, target INTEGER,
        mention VARCHAR, taux_hat DOUBLE, taux_lo DOUBLE, taux_hi DOUBLE, taux_stratum VARCHAR, cdf_hat DOUBLE,
        cdf_lo DOUBLE, cdf_hi DOUBLE, cdf_stratum VARCHAR, known_hist DOUBLE, n_hist INTEGER, predictor VARCHAR)""")
    con.execute("""CREATE OR REPLACE TABLE mart.calibration_report (phase VARCHAR, metric VARCHAR, stratum VARCHAR,
        target INTEGER, n INTEGER, coverage DOUBLE, mae DOUBLE, q_lo DOUBLE, q_hi DOUBLE, predictor VARCHAR)""")
    con.execute("""CREATE OR REPLACE TABLE mart.zone_persistence (zone VARCHAR, uncertain BOOLEAN, n INTEGER, rate DOUBLE)""")
    con.execute("""CREATE OR REPLACE TABLE mart.solide_persistence (n INTEGER, rate DOUBLE, transitions VARCHAR)""")
    if latest is None or latest < HOLDOUT or not any(len(y) > 1 for y in data.values()):
        return {}
    predictor, mae = choose_predictor(data)
    bt = backtest(data, predictor)
    rows = []
    for metric in ("taux", "cdf"):
        rr = bt[f"ranges_{metric}"]
        for st, (n, cov, err) in bt["coverage"][metric].items():
            lo, hi, _, _ = pick(rr, st)
            rows.append(("holdout", metric, st, HOLDOUT, n, cov, err, lo, hi, predictor))
    for p, v in mae.items():
        rows.append(("predictor", "taux", p, CALIBRATION_TARGETS[-1], None, None, v, None, None, predictor))
    # ranges served for the next campaign: the errors of every transition, the hold-out included
    te, ce = [], []
    for t in (*CALIBRATION_TARGETS, HOLDOUT):
        a, b = errors(data, t, predictor)
        te += a
        ce += b
    rt, rc = ranges(te), ranges(ce)
    for metric, rr in (("taux", rt), ("cdf", rc)):
        for st, (lo, hi, n) in rr.items():
            rows.append(("serving", metric, st, latest + 1, n, None, None, lo, hi, predictor))
    con.executemany("INSERT INTO mart.calibration_report VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", rows)
    fc = []
    for lid, years in data.items():
        if latest not in years:
            continue                  # a formation absent from the latest campaign gets no forecast
        hist = sorted(years)
        th = [years[s]["taux"] for s in hist if years[s]["taux"] is not None]
        cur = years[latest]
        if th:
            st_t = taux_stratum(cur["selective"], len(th))
            t_hat = taux_point(th, predictor)
            lo, hi, _, used_t = pick(rt, st_t)
            t_lo, t_hi = max(0.0, t_hat + lo), min(100.0, t_hat + hi)
        else:
            t_hat = t_lo = t_hi = used_t = None
        for m in MENTIONS:
            c_hat, known = cdf_of([years[s]["counts"] for s in hist], m)
            if c_hat is not None:
                lo, hi, _, used_c = pick(rc, size_bucket(known))
                c_lo, c_hi = max(0.0, c_hat + lo), min(1.0, c_hat + hi)
            else:
                c_lo = c_hi = used_c = None
            fc.append((lid, cur["cod"], latest + 1, m, t_hat, t_lo, t_hi, used_t, c_hat, c_lo, c_hi, used_c, known, len(hist), predictor))
    con.executemany("INSERT INTO mart.forecast VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", fc)
    zp = {**zone_persistence(data), **pair_persistence(con, data)}
    con.executemany("INSERT INTO mart.zone_persistence VALUES (?, ?, ?, ?)", [(z, u, n, r) for (z, u), (n, r) in zp.items()])
    sp = solide_persistence(data)
    if sp:
        con.execute("INSERT INTO mart.solide_persistence VALUES (?, ?, ?)",
                    [sp[0], sp[1], json.dumps([[t - 1, t] for t in PERSISTENCE_TARGETS])])
    return {m: bt["coverage"][m]["*"] for m in ("taux", "cdf")}


# --------------------------------------------------------------------------- serving
ZONES_WITH_REPERE = ("securite", "cible", "ambitieux", "hors_profil")


def solide(con) -> dict | None:
    """PR T4: the measured stability of a « sécurité solide » (bac général), for the page (META.solide). None when not built."""
    try:
        r = con.execute("SELECT n, rate, transitions FROM mart.solide_persistence").fetchone()
    except Exception:  # noqa: BLE001 - warehouse built before PR T4
        return None
    if not r or not r[0] or r[1] is None:
        return None
    return {"n": int(r[0]), "taux": float(r[1]), "transitions": json.loads(r[2] or "[]"), "min_admis": SOLIDE_MIN_ADMIS}


def summary(con) -> dict | None:
    """Hold-out coverage and target campaign, for the page header."""
    try:
        rows = con.execute("""SELECT metric, coverage, n FROM mart.calibration_report
                              WHERE phase = 'holdout' AND stratum = '*'""").fetchall()
        target = con.execute("SELECT max(target) FROM mart.forecast").fetchone()[0]
    except Exception:  # noqa: BLE001 - warehouse built before sprint 5
        return None
    if not rows or target is None:
        return None
    cov = {m: {"coverage": c, "n": n} for m, c, n in rows}
    return {"level": LEVEL, "target": target, "holdout": HOLDOUT, "calibration": list(CALIBRATION_TARGETS), "coverage": cov}


def attach(con, res: dict, mention: str, continuous: bool = False) -> dict:
    """Adds to each stage-2 formation its 'repere' (next-campaign ranges for the student's mention)
    and the confirmation rate of its zone; adds the hold-out summary to the response.
    R5: with an average (`continuous`), the zone is read inside the band, while the ranges of the share and the zone
    stability were measured with the band's reading: only the access-rate range is kept (it does not depend on the mention)."""
    head = summary(con)
    res["calibration"] = head
    if head is None:
        return res
    cods = [f["cod_aff_form"] for f in res.get("formations", [])]
    fc = {}
    if cods:
        q = ", ".join("?" * len(cods))
        for r in con.execute(f"""SELECT cod_aff_form, taux_hat, taux_lo, taux_hi, cdf_hat, cdf_lo, cdf_hi, n_hist
                                 FROM mart.forecast WHERE mention = ? AND cod_aff_form IN ({q})""", [mention, *cods]).fetchall():
            fc[r[0]] = dict(zip(("taux_hat", "taux_lo", "taux_hi", "cdf_hat", "cdf_lo", "cdf_hi", "n_hist"), r[1:]))
    zp = {(z, u): (n, rate) for z, u, n, rate in con.execute("SELECT zone, uncertain, n, rate FROM mart.zone_persistence").fetchall()}
    for f in res.get("formations", []):
        r = fc.get(f["cod_aff_form"])
        if r is None or f.get("zone") not in ZONES_WITH_REPERE:
            f["repere"] = None
            continue
        n, rate = zp.get(persistence_key(f), (None, None))
        f["repere"] = {**r, "zone_confirmed": rate, "zone_n": n}
        if continuous:
            f["repere"].update({"cdf_hat": None, "cdf_lo": None, "cdf_hi": None, "zone_confirmed": None, "zone_n": None,
                                "continu": True})
    return res
