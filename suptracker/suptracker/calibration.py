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
  access rate; admits headcount x the student's mention for the share, SC-07: one width for every mention held 58 times in 100
  without a mention and 98 times in 100 with « très bien », while the page announced 80);
* a range of the share is at least one admit wide, and one that covers more than half of the scale is not shown;
* hold-out: the same method forecasts the LATEST campaign without seeing it; the share of its values inside their
  range is the published coverage. The ranges served for the next campaign use the errors of every
  transition, the hold-out included.

Years (PR T3, owner 2026-12-02): every year here is read from config.YEARS, never typed. With YEARS = 2022-2025 the hold-out
is 2025, the calibration transitions 2023 and 2024, the next campaign 2026; adding 2026 to config.YEARS (after the freeze, by
hand) moves them to 2026, (2024, 2025) and 2027 with no other change (tests/test_rehearsal.py builds that case).
"""
from __future__ import annotations

import json
import math
from collections import defaultdict

import duckdb

from . import config
from . import journey as J

LEVEL = 0.80                       # nominal coverage of the ranges
Q_LO, Q_HI = (1 - LEVEL) / 2, 1 - (1 - LEVEL) / 2
HOLDOUT = config.LATEST_YEAR                           # the latest campaign, forecast without being seen
CALIBRATION_TARGETS = (HOLDOUT - 2, HOLDOUT - 1)      # transitions used to set the ranges before the hold-out
# Sprint A3 (owner, 2026-12-05): the access rate changed calculation (config.RUPTURES). Its forecast, its errors and the zone
# stability never cross the break: only transitions inside one calculation are measured, a forecast reads only the campaigns
# published like the latest one, and the hold-out of the RATE is the latest transition inside one calculation (the share of
# admits by mention is not concerned: it keeps HOLDOUT and CALIBRATION_TARGETS).
TAUX = "taux_acces_ens"
TAUX_TARGETS = config.transitions(TAUX)               # every measurable transition of the access rate
TAUX_HOLDOUT = TAUX_TARGETS[-1] if len(TAUX_TARGETS) > 1 else None      # forecast without being seen
TAUX_CALIB = TAUX_TARGETS[:-1][-2:] if TAUX_HOLDOUT else ()             # set the ranges before the hold-out
PERSISTENCE_TARGETS = TAUX_TARGETS[-2:]               # zone stability: the two latest transitions inside one calculation
SIZE_BUCKETS = ((0, 30, "moins de 30 admis"), (30, 100, "30 à 99 admis"), (100, 10 ** 9, "100 admis ou plus"))
MIN_STRATUM = 30                   # fewer errors than this in a stratum: use the pooled errors
PART_LARGE = 0.5                   # SC-07: a range of the share wider than half the scale says nothing useful, it is withheld
PART_SIGNALEE = 0.25               # over a quarter of the scale (few admits, or few campaigns published), the page says the range is wide
PREDICTORS = ("derniere", "moyenne_2", "moyenne")
MENTIONS = J.MENTIONS[:4]          # the mentions a student can choose
VOIES_EST = ("bt", "bp")           # the routes whose zone reads an ESTIMATED access rate (journey.series_access_sql)
STRATE_MIN = 100                   # sprint A3: a stability printed per stratum needs this many measured zones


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
    # sprint A3: what stage 2 reads for a bac techno / pro student (estimated access of the route, its candidates, the
    # calling groups), so the stability of THEIR zones is measured with the reading the page shows
    voies = ", ".join(f"{J.series_access_sql(v)}, {J.series_candidates_sql(v)}" for v in VOIES_EST)
    rows = con.execute(f"""SELECT l.lineage_id, fy.session, fy.cod_aff_form, fy.taux_acces_ens, fy.select_form,
                                  fy.acc_neobac, fy.lib_grp1, fy.lib_grp2, fy.lib_grp3, {voies}, {cols}, {marg}
                           FROM core.formation_year fy JOIN core.lineage l USING (session, cod_aff_form)""").fetchall()
    out = defaultdict(dict)
    nm = len(J.MENTIONS)
    for r in rows:
        lid, s, cod, t, sel, neo, g1, g2, g3, a_bt, c_bt, a_bp, c_bp, *rest = r
        acc, mg = rest[:nm], rest[nm:]
        counts = dict(zip(J.MENTIONS, [a or 0 for a in acc]))
        out[lid][s] = {"cod": cod, "taux": t, "selective": sel == "formation sélective", "counts": counts,
                       "margins": dict(zip(J.BG_KEYS, mg)), "neobac": neo,
                       "groupes": {"lib_grp1": g1, "lib_grp2": g2, "lib_grp3": g3},
                       "acces": {"bt": a_bt, "bp": a_bp}, "candidats": {"bt": c_bt, "bp": c_bp}}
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


def taux_hist(years: dict, target: int) -> list[float]:
    """The published access rates a forecast of `target` may read: the campaigns before it calculated like the one just
    before it (sprint A3: a rate of another calculation is another indicator)."""
    return [years[s]["taux"] for s in sorted(years)
            if s < target and years[s]["taux"] is not None and config.meme_calcul(TAUX, s, target - 1)]


def errors(data: dict, target: int, predictor: str) -> tuple[list, list]:
    """(access-rate errors (stratum, error), share errors (stratum, mention, forecast, cohort, error)) of forecasting `target` from the
    campaigns before it. No access-rate error when `target` is the first campaign of a new calculation (sprint A3)."""
    te, ce = [], []
    measurable = config.meme_calcul(TAUX, target - 1, target)
    for lid, years in data.items():
        if target not in years:
            continue
        hist = [s for s in sorted(years) if s < target]
        th = taux_hist(years, target) if measurable else []
        y = years[target]
        if th and y["taux"] is not None:
            te.append((taux_stratum(y["selective"], len(th)), y["taux"] - taux_point(th, predictor)))
        if hist:
            for m in MENTIONS:
                pred, known = cdf_of([years[s]["counts"] for s in hist], m)
                obs, kn_obs = cdf_of([y["counts"]], m)
                if pred is not None and obs is not None:
                    ce.append((cdf_stratum(known, m), m, pred, cohorte([years[s]["counts"] for s in hist]), obs - pred))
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


def cdf_stratum(known: float, mention: str) -> str:
    """SC-07: the share's errors are read per cohort size AND mention."""
    return f"{size_bucket(known)}:{mention}"


def cohorte(counts_list: list[dict]) -> float:
    """Admits with a known mention in an average past campaign (campaigns without any are not counted)."""
    ns = [n for n in (sum(c[m] for m in J.MENTIONS) for c in counts_list) if n]
    return sum(ns) / len(ns) if ns else 0.0


def cdf_ranges(errs: list) -> dict:
    """The error ranges of the share: per size and mention, per mention (« *:mention »), and pooled."""
    by_m = ranges(errs, key=lambda e: f"*:{e[1]}")
    return {**by_m, **ranges(errs)}


def pick_cdf(r: dict, stratum: str, mention: str) -> tuple[float, float, int, str]:
    """The range of the size and mention; too few errors there: the mention's own over every size, never another mention's
    before that."""
    for k in (stratum, f"*:{mention}"):
        if k in r and r[k][2] >= MIN_STRATUM:
            return (*r[k], k)
    return (*r["*"], "*")


def cdf_range(hat: float, q_lo: float, q_hi: float, cohort: float) -> tuple[float, float]:
    """The range served: forecast + errors, inside 0-100 %, and at least one admit wide. Every past error of « très bien » under 30 admits
    can be 0 (nobody above): « 100 % à 100 % » would be a certainty the next campaign cannot give."""
    lo, hi = max(0.0, hat + q_lo), min(1.0, hat + q_hi)
    need = (min(1.0, 1.0 / cohort) if cohort else 1.0) - (hi - lo)
    if need > 0:
        lo, hi = lo - need / 2, hi + need / 2
        lo, hi = max(0.0, lo - max(0.0, hi - 1.0)), min(1.0, hi + max(0.0, -lo))
    return lo, hi


def fini(x) -> bool:
    """A real figure: neither missing nor NaN (NaN compares false with every threshold, so it would pass for a narrow range)."""
    return x is not None and math.isfinite(x)


def cdf_etat(lo: float | None, hi: float | None) -> str | None:
    """« trop_large » = withheld, the page says why; « large » = shown and said wide; « ok »; None = no range (a bound missing or not a number)."""
    if not (fini(lo) and fini(hi)):
        return None
    w = hi - lo - 1e-9
    return "trop_large" if w > PART_LARGE else "large" if w > PART_SIGNALEE else "ok"


def choose_predictor(data: dict) -> tuple[str, dict]:
    mae = {}
    for p in PREDICTORS:
        te, _ = errors(data, TAUX_CALIB[-1], p) if TAUX_CALIB else ([], None)
        mae[p] = sum(abs(e[-1]) for e in te) / len(te) if te else float("inf")
    return min(PREDICTORS, key=lambda p: (mae[p], PREDICTORS.index(p))), mae


def backtest(data: dict, predictor: str, calib: tuple = CALIBRATION_TARGETS, target: int = HOLDOUT,
             taux_calib: tuple = TAUX_CALIB, taux_target: int | None = TAUX_HOLDOUT) -> dict:
    """Ranges set on `calib`, applied to forecast `target`; coverage and error per stratum. Sprint A3: the access rate has its
    own transitions (`taux_calib`, `taux_target`), all inside one calculation; none = no range and no coverage for the rate.
    SC-07: the share is tested on the ranges SERVED (cdf_range, by size and mention), the withheld ones left out, as the page shows
    them; `coverage_by_mention` is what the page prints. `coverage_by_mention_pooled` is the former single width, for comparison."""
    te, ce = [], []
    for t in calib:
        ce += errors(data, t, predictor)[1]
    for t in taux_calib:
        te += errors(data, t, predictor)[0]
    rt, rc = ranges(te), cdf_ranges(ce)
    one_width = ranges(ce, key=lambda e: e[0].rsplit(":", 1)[0])            # what was served before SC-07
    hc = errors(data, target, predictor)[1]
    ht = errors(data, taux_target, predictor)[0] if taux_target is not None and rt else []
    rep = {"taux": defaultdict(lambda: [0, 0, 0.0]), "cdf": defaultdict(lambda: [0, 0, 0.0])}
    rep_m, rep_m_pool = defaultdict(lambda: [0, 0, 0.0]), defaultdict(lambda: [0, 0, 0.0])
    withheld = defaultdict(int)

    def ajoute(c, inside, e):
        c[0] += 1
        c[1] += inside
        c[2] += abs(e)
    for st, e in ht:
        lo, hi, _, _ = pick(rt, st)
        for k in (st, "*"):
            ajoute(rep["taux"][k], lo <= e <= hi, e)
    for st, m, hat, coh, e in hc:
        lo, hi, _, _ = pick(one_width, st.rsplit(":", 1)[0])
        ajoute(rep_m_pool[m], lo <= e <= hi, e)
        q_lo, q_hi, _, _ = pick_cdf(rc, st, m)
        lo, hi = cdf_range(hat, q_lo, q_hi, coh)
        if cdf_etat(lo, hi) == "trop_large":
            withheld[m] += 1
            continue
        inside = lo - 1e-9 <= hat + e <= hi + 1e-9
        for c in (rep["cdf"][st], rep["cdf"]["*"], rep_m[m]):
            ajoute(c, inside, e)

    def part(v):
        return {k: (n, inside / n, err / n) for k, (n, inside, err) in v.items()}
    return {"ranges_taux": rt, "ranges_cdf": rc, "coverage": {m: part(v) for m, v in rep.items()},
            "coverage_by_mention": part(rep_m), "coverage_by_mention_pooled": part(rep_m_pool), "withheld": dict(withheld)}


def zone_of(years: dict, sessions: list[int], mention: str, taux: float | None, serie: str = "bg") -> dict | None:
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
    if serie == "bg" and neo and bg / neo < J.MIN_GENERAL_SHARE:
        return None                       # stage 2 marks it "non ouvert": no repère, no stability
    if serie != "bg":
        # sprint A3: stage 2's rules for a bac techno / pro row, read on the campaign the zone is shown for (the last of
        # `sessions`): every calling group closed to the route = "non ouvert"; fewer than 20 candidates of the route = no zone
        last = rows[-1]
        if J.open_to_series(last["groupes"], None, serie) is False:
            return None
        if (last["candidats"][serie] or 0) < J.MIN_SERIES_CANDIDATES:
            return None
    rd = J.zone_reading(serie, mention, k, n, [r["margins"] for r in rows])
    z = J.classify_zone(taux, rd["cdf_zone"], *rd["ci_zone"])
    return {**z, "large": serie == "bg" and J.is_large(z["zone"], z["uncertain"], taux, rd["ci_zone"][0])}


def persistence_key(z: dict) -> tuple[str, bool]:
    """The stability row a zone reads: a « sécurité large » (owner, 2026-11-19) has its own, measured apart from the other
    sure safeties; every other zone, its (zone, incertain) row. A zone read on the student's pair rate (its own report,
    owner 2026-11-19) reads the rows measured with that method, prefixed « paire: »."""
    src = z.get("taux_zone_source")
    # PR 3 (owner, 2026-12-12): a zone read on the fiche's rate or the report's route total has NO measured stability (the
    # fiche exists for one campaign): its key has no row, the page says « non mesurée », never the official-rate figure.
    # Wave 1 PR G (SC-08): the residual « Autres doublettes » bucket is also separated (« autres: ») from named pairs.
    src_kind = src.get("source") if src else None
    p = "publie:" if src_kind in J.OFFICIEL_SOURCES else "autres:" if src_kind == "autres" else "paire:" if src else ""
    # owner, 2026-12-24: a net sécurité under the « solide » level has no measured row: the back-test counts it with the net ones
    # audit 10, PR 5: nor one held back only by its previous campaign (`lec.une`), or by the comparable rates that did not hold (`lec.bas`)
    # or were not measured (`lec.muet`, 30 December 2026)
    if z["zone"] == "securite" and z.get("uncertain") and not z.get("hesite") and (
            J.ZONE_RULES["solide_access"] > (z.get("taux_zone") or 100.0) or (z.get("lec") or {}).get("une") or (z.get("lec") or {}).get("bas")
            or (z.get("lec") or {}).get("muet")):
        p = "sous_solide:"
    return (p + "securite_large", False) if z.get("large") else (p + z["zone"], bool(z.get("uncertain")))


# a pair-read zone's axis is the report's own figure (classés assez haut / confirmés), one calculation over every campaign:
# its stability is measured on the two latest transitions, whatever the official rate's breaks (sprint A3)
PAIR_TARGETS = tuple(t for t in config.YEARS[-2:] if t - 1 in config.YEARS)


HORS_LISTE = "(aucune ligne)"          # never a pair key: journey.pick_pair falls to the « Autres » line


def pair_persistence(con, data: dict, targets=PAIR_TARGETS) -> dict:
    """The same next-campaign confirmation for zones read on a pair rate: per lineage with the formation's own cross-checked
    reports in both campaigns, per pair detailed in either (journey.pick_pair: its line, else the « Autres » line; the SAME
    kind of line both years), the zone of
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
            # HORS_LISTE: a pair named in neither report reads the « Autres » line both years: counted once per formation
            for key in [*sorted({k for k, a, _, _ in r0 + r1 if k and not a}), HORS_LISTE]:
                p0, p1 = J.pick_pair(r0, key), J.pick_pair(r1, key)
                if p0 is None or p1 is None or p0["source"] != p1["source"]:
                    # SC-08: a pair named one year and inside « Autres » the other is two populations, not one confirmed zone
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


def solide_strates(data: dict, targets=PERSISTENCE_TARGETS) -> dict:
    """Sprint A3 (owner, 2026-12-05): the same measure per stratum {(bac route, selective formation): (n, rate)}. A « sécurité
    solide » of the campaign before (the zone stage 2 shows that route: official rate for bac général, the route's estimated
    access for bac techno / pro; not uncertain, at least SOLIDE_MIN_ADMIS admits of the route) still a sécurité in the next
    campaign alone. A next campaign with no readable zone for the route (no rate, fewer than 20 candidates) is not counted."""
    out = defaultdict(lambda: [0, 0])
    for t in targets:
        for years in data.values():
            if t not in years or (t - 1) not in years:
                continue
            hist = [s for s in sorted(years) if s < t]
            prev, nxt = years[t - 1], years[t]
            for serie in J.SERIES:
                if (prev["margins"].get(f"acc_{serie}") or 0) < SOLIDE_MIN_ADMIS:
                    continue
                t0 = prev["taux"] if serie == "bg" else prev["acces"][serie]
                t1 = nxt["taux"] if serie == "bg" else nxt["acces"][serie]
                for m in MENTIONS:
                    z = zone_of(years, hist, m, t0, serie)
                    if z is None or z["zone"] != "securite" or z["uncertain"]:
                        continue
                    o = zone_of(years, [t], m, t1, serie)
                    if o is None:
                        continue
                    k = (serie, bool(prev["selective"]))
                    out[k][0] += 1
                    out[k][1] += o["zone"] == "securite"
    return {k: (n, c / n) for k, (n, c) in out.items() if n}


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
    con.execute("""CREATE OR REPLACE TABLE mart.solide_strate (serie VARCHAR, selective BOOLEAN, n INTEGER, rate DOUBLE)""")
    if latest is None or latest < HOLDOUT or not any(len(y) > 1 for y in data.values()):
        return {}
    predictor, mae = choose_predictor(data)
    bt = backtest(data, predictor)
    rows = []
    for metric in ("taux", "cdf"):
        rr = bt[f"ranges_{metric}"]
        for st, (n, cov, err) in bt["coverage"][metric].items():
            lo, hi, _, _ = pick(rr, st) if metric == "taux" else pick_cdf(rr, st, st.rsplit(":", 1)[-1])
            rows.append(("holdout", metric, st, TAUX_HOLDOUT if metric == "taux" else HOLDOUT, n, cov, err, lo, hi, predictor))
    for m, (n, cov, err) in bt.get("coverage_by_mention", {}).items():
        rows.append(("holdout", "cdf_mention", m, HOLDOUT, n, cov, err, None, None, predictor))
    for p, v in mae.items():
        rows.append(("predictor", "taux", p, TAUX_CALIB[-1] if TAUX_CALIB else None, None, None,
                     None if v == float("inf") else v, None, None, predictor))
    # ranges served for the next campaign: the errors of every transition, the hold-out included (sprint A3: for the access
    # rate, every transition inside one calculation; a forecast across a break is not served)
    te, ce = [], []
    for t in (*CALIBRATION_TARGETS, HOLDOUT):
        ce += errors(data, t, predictor)[1]
    if config.meme_calcul(TAUX, latest, latest + 1):
        for t in TAUX_TARGETS:
            te += errors(data, t, predictor)[0]
    rt, rc = ranges(te), cdf_ranges(ce)
    for metric, rr in (("taux", rt), ("cdf", rc)):
        for st, (lo, hi, n) in rr.items():
            rows.append(("serving", metric, st, latest + 1, n, None, None, lo, hi, predictor))
    con.executemany("INSERT INTO mart.calibration_report VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", rows)
    fc = []
    for lid, years in data.items():
        if latest not in years:
            continue                  # a formation absent from the latest campaign gets no forecast
        hist = sorted(years)
        th = taux_hist(years, latest + 1) if rt else []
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
                q_lo, q_hi, _, used_c = pick_cdf(rc, cdf_stratum(known, m), m)
                c_lo, c_hi = cdf_range(c_hat, q_lo, q_hi, cohorte([years[s]["counts"] for s in hist]))
            else:
                c_lo = c_hi = used_c = None
            fc.append((lid, cur["cod"], latest + 1, m, t_hat, t_lo, t_hi, used_t, c_hat, c_lo, c_hi, used_c, known, len(hist), predictor))
    if fc:                                # 57,000 rows: a registered frame, as prevision.py (executemany took over a minute)
        import pandas as pd
        con.register("_fc", pd.DataFrame(fc))
        con.execute("INSERT INTO mart.forecast SELECT * FROM _fc")
        con.unregister("_fc")
    zp = {**zone_persistence(data), **pair_persistence(con, data)}
    con.executemany("INSERT INTO mart.zone_persistence VALUES (?, ?, ?, ?)", [(z, u, n, r) for (z, u), (n, r) in zp.items()])
    sp = solide_persistence(data)
    if sp:
        con.execute("INSERT INTO mart.solide_persistence VALUES (?, ?, ?)",
                    [sp[0], sp[1], json.dumps([[t - 1, t] for t in PERSISTENCE_TARGETS])])
    con.executemany("INSERT INTO mart.solide_strate VALUES (?, ?, ?, ?)",
                    [(v, sel, n, r) for (v, sel), (n, r) in sorted(solide_strates(data).items())] or [(None, None, None, None)])
    con.execute("DELETE FROM mart.solide_strate WHERE serie IS NULL")
    return {m: bt["coverage"][m]["*"] for m in ("taux", "cdf") if "*" in bt["coverage"][m]}


# --------------------------------------------------------------------------- serving
ZONES_WITH_REPERE = ("securite", "cible", "ambitieux", "hors_profil")


def solide(con) -> dict | None:
    """PR T4: the measured stability of a « sécurité solide » (bac général), for the page (META.solide). None when not built."""
    try:
        r = con.execute("SELECT n, rate, transitions FROM mart.solide_persistence").fetchone()
    except duckdb.OutOfMemoryException:
        raise
    except Exception:  # noqa: BLE001 - warehouse built before PR T4
        return None
    if not r or not r[0] or r[1] is None:
        return None
    try:
        st = con.execute("SELECT serie, selective, n, rate FROM mart.solide_strate ORDER BY 1, 2").fetchall()
    except duckdb.OutOfMemoryException:
        raise
    except Exception:  # noqa: BLE001 - warehouse built before sprint A3
        st = []
    return {"n": int(r[0]), "taux": float(r[1]), "transitions": json.loads(r[2] or "[]"), "min_admis": SOLIDE_MIN_ADMIS,
            # sprint A3: per bac route and selectivity, only the strata measured on at least STRATE_MIN zones
            "strates": [{"serie": v, "selective": bool(sel), "n": int(n), "taux": float(rate)} for v, sel, n, rate in st
                        if n and n >= STRATE_MIN and rate is not None]}


def taux_phrase() -> str:
    """Sprint A3 (elite red team): what the method texts say about the access rate's OWN calibration when it is not the other
    indicators' (a change of calculation inside the campaigns served). Every year is read from the constants."""
    inside = [y for y in config.RUPTURES.get(TAUX, ()) if min(config.YEARS) < y <= max(config.YEARS)]
    if not inside or TAUX_HOLDOUT is None or (TAUX_HOLDOUT == HOLDOUT and tuple(TAUX_CALIB) == tuple(CALIBRATION_TARGETS)):
        return ""
    r = max(inside)
    return (f"Le taux d'accès a changé de calcul en {r} : sa fourchette part des seuls taux publiés depuis {r}. Sa largeur a "
            f"été réglée sur {' et '.join(str(y) for y in TAUX_CALIB)}, puis testée sur {TAUX_HOLDOUT}"
            + (", deux campagnes d'avant ce changement" if TAUX_HOLDOUT < r else "") + ". ")


def par_mention(con) -> bool:
    """SC-07: whether the ranges of the share in this warehouse are per mention. A warehouse built before serves one width for all: its
    ranges are not shown, since the coverage measured per mention is not theirs."""
    try:
        return con.execute("SELECT 1 FROM mart.forecast WHERE contains(cdf_stratum, ':') LIMIT 1").fetchone() is not None
    except duckdb.BinderException:
        return False


def summary(con) -> dict | None:
    """Hold-out coverage and target campaign, for the page header."""
    try:
        rows = con.execute("""SELECT metric, coverage, n FROM mart.calibration_report
                              WHERE phase = 'holdout' AND stratum = '*'""").fetchall()
        mrows = con.execute("""SELECT stratum, coverage, n FROM mart.calibration_report
                               WHERE phase = 'holdout' AND metric = 'cdf_mention'""").fetchall()
        target = con.execute("SELECT max(target) FROM mart.forecast").fetchone()[0]
        servie = par_mention(con)
    except duckdb.OutOfMemoryException:
        raise
    except Exception:  # noqa: BLE001 - warehouse built before sprint 5
        return None
    rows, mrows = ([r for r in rr if fini(r[1])] for rr in (rows, mrows))      # a coverage missing or NaN was not measured
    if not rows or target is None:
        return None
    cov = {m: {"coverage": c, "n": n} for m, c, n in rows}
    from .prevision import passee             # owner's D3, 2026-12-14: a range for a campaign already over is not shown (one rule)
    out = {"level": LEVEL, "target": target, "passee": passee(target), "holdout": HOLDOUT, "calibration": list(CALIBRATION_TARGETS), "coverage": cov,
           # sprint A3: the access rate is tested on its own campaigns, inside one calculation
           "taux": {"holdout": TAUX_HOLDOUT, "calibration": list(TAUX_CALIB), "ruptures": list(config.RUPTURES.get(TAUX, ()))}}
    if mrows and servie:
        out["cdf_by_mention"] = {m: {"coverage": c, "n": n} for m, c, n in mrows}
    return out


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
            r = [r[0], *(x if fini(x) else None for x in r[1:])]              # a NaN is no figure: it would read « NaN % »
            for k in (1, 4):                                                 # one bound missing: no range at all, never half of one
                if None in r[k + 1: k + 3]:
                    r[k + 1: k + 3] = None, None
            fc[r[0]] = dict(zip(("taux_hat", "taux_lo", "taux_hi", "cdf_hat", "cdf_lo", "cdf_hi", "n_hist"), r[1:]))
    zp = {(z, u): (n, rate) for z, u, n, rate in con.execute("SELECT zone, uncertain, n, rate FROM mart.zone_persistence").fetchall()}
    # SC-07: a range of the share is shown only with the coverage measured for the student's own mention
    mesuree = mention in (head.get("cdf_by_mention") or {})
    for f in res.get("formations", []):
        r = fc.get(f["cod_aff_form"])
        if r is None or f.get("zone") not in ZONES_WITH_REPERE:
            f["repere"] = None
            continue
        n, rate = zp.get(persistence_key(f), (None, None))
        etat = cdf_etat(r["cdf_lo"], r["cdf_hi"]) if mesuree else None
        if etat not in ("ok", "large"):                          # withheld (over half the scale: the page says so) or not measured (nothing)
            r = {**r, "cdf_lo": None, "cdf_hi": None}
        f["repere"] = {**r, "cdf_etat": etat, "zone_confirmed": rate, "zone_n": n}
        if continuous:
            f["repere"].update({"cdf_hat": None, "cdf_lo": None, "cdf_hi": None, "cdf_etat": None, "zone_confirmed": None, "zone_n": None,
                                "continu": True})
    return res
