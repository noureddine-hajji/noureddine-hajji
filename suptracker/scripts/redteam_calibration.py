"""Red team of sprint 5: the next-campaign "repère" (calibrated ranges, back-tested, never a probability).

    python scripts/redteam_calibration.py [--db data/suptracker.duckdb] [--real]

The hold-out back-test is re-implemented independently (numpy, its own strata), the served ranges
and the zone stability are re-derived, the API and the page are checked, and a mutation test
seeds bugs (leakage of the hold-out year, wrong quantiles, predictor chosen on the hold-out,
unclipped ranges, a same-year "persistence", hard-coded coverage...) that must each be caught.
SC-07 (30 December 2026): the ranges of the share of admits are per mention; K10 reads what is served and what the page prints.
"""
from __future__ import annotations

import argparse
import hashlib
import inspect
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

import duckdb
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import nodefile  # noqa: E402
from suptracker import calibration as C  # noqa: E402
from suptracker import journey as J  # noqa: E402

APP_JS = ROOT / "suptracker" / "static" / "app.js"
CHECKS = []
# the red team's own copy of the method; its years from the served campaigns (PR T3): the latest is the hold-out, the two
# before it the calibration transitions (the mention shares; the access rate has its own, below)
from suptracker import config as _CFG  # noqa: E402
LEVEL_REF = 0.80
HOLDOUT_REF = max(_CFG.YEARS)
CALIB_REF = (HOLDOUT_REF - 2, HOLDOUT_REF - 1)
# sprint A3: the access rate changes calculation at the campaigns config.RUPTURES declares. The red team's own reading of the
# declaration: a transition counts only inside one calculation; the rate's hold-out is the latest such transition, its
# calibration the two before it, and zone stability is measured on the two latest
TAUX_BREAKS = tuple(_CFG.RUPTURES.get("taux_acces_ens", ()))


def same_calc(a, b):
    return not any(min(a, b) < y <= max(a, b) for y in TAUX_BREAKS)


TAUX_TR_REF = [t for t in sorted(_CFG.YEARS) if t - 1 in _CFG.YEARS and same_calc(t - 1, t)]
TAUX_HOLD_REF = TAUX_TR_REF[-1]
TAUX_CALIB_REF = tuple(TAUX_TR_REF[:-1][-2:])
PERSIST_REF = tuple(TAUX_TR_REF[-2:])


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self, db: Path, real: bool, sample: int | None = None):
        self.db, self.real = db, real
        con = duckdb.connect(str(db), read_only=True)
        self.data = C.load(con)
        keys = sorted(self.data, key=lambda k: hashlib.blake2b(str(k).encode(), digest_size=6).hexdigest())
        self.small = {k: self.data[k] for k in keys[: sample or 2500]}          # for the mutation runs
        self.report = con.execute("SELECT * FROM mart.calibration_report").df() if self._has(con, "calibration_report") else None
        self.forecast = con.execute("SELECT * FROM mart.forecast").df() if self._has(con, "forecast") else None
        self.persist = con.execute("SELECT * FROM mart.zone_persistence").fetchall() if self._has(con, "zone_persistence") else []
        con.close()

    @staticmethod
    def _has(con, t):
        return bool(con.execute(f"SELECT count(*) FROM information_schema.tables WHERE table_schema='mart' AND table_name='{t}'").fetchone()[0])


# ---------------------------------------------------------------- independent re-implementation
def ref_cdf(counts_list, m):
    ladder = list(J.MENTIONS)
    upto = ladder[: ladder.index(m) + 1]
    known = sum(sum(c[x] for x in ladder) for c in counts_list)
    cum = sum(sum(c[x] for x in upto) for c in counts_list)
    return (cum / known if known else None), known


def ref_bucket(n):
    return 0 if n < 30 else 1 if n < 100 else 2


MENTIONS_REF = ("sansmention", "ab", "b", "tb")
LARGE_REF, WIDE_REF = 0.5, 0.25          # SC-07: withheld over half the scale; said wide over a quarter


def ref_cohort(counts_list):
    """Admits with a known mention in an average past campaign, campaigns without any left out."""
    ns = [sum(c[x] for x in J.MENTIONS) for c in counts_list]
    ns = [n for n in ns if n > 0]
    return float(np.mean(ns)) if ns else None


def ref_range(hat, q_lo, q_hi, cohort):
    """The served range, written another way than calibration.cdf_range: when it is narrower than one admit, the window of one admit
    centred on it and slid inside the scale."""
    lo, hi = max(0.0, hat + q_lo), min(1.0, hat + q_hi)
    w = min(1.0, 1.0 / cohort)
    if hi - lo >= w:
        return lo, hi
    a = min(max((lo + hi) / 2 - w / 2, 0.0), 1.0 - w)
    return a, a + w


def ref_cdf_quantiles(errs, lo_q, hi_q):
    """{(bucket, mention)}: the errors of this size and this mention; fewer than 30 of them = the mention's own over every size."""
    by = defaultdict(list)
    for b, m, _, _, e in errs:
        by[(b, m)].append(e)
        by[("*", m)].append(e)
        by["*"].append(e)
    q = {k: (np.percentile(v, lo_q), np.percentile(v, hi_q), len(v)) for k, v in by.items()}
    return lambda b, m: next((q[k] for k in ((b, m), ("*", m)) if k in q and q[k][2] >= 30), q["*"])


def ref_errors(data, target, predictor):
    te, ce = [], []
    for years in data.values():
        if target not in years:
            continue
        hist = [s for s in sorted(years) if s < target]             # strictly before the target
        th = [years[s]["taux"] for s in hist if years[s]["taux"] is not None and same_calc(s, target - 1)]
        y = years[target]
        if th and y["taux"] is not None and same_calc(target - 1, target):
            p = {"derniere": th[-1], "moyenne_2": float(np.mean(th[-2:])), "moyenne": float(np.mean(th))}[predictor]
            te.append(((y["selective"], min(len(th), 3)), y["taux"] - p))
        if hist:
            for m in J.MENTIONS[:4]:
                pr, kn = ref_cdf([years[s]["counts"] for s in hist], m)
                ob, _ = ref_cdf([y["counts"]], m)
                if pr is not None and ob is not None:
                    ce.append((ref_bucket(kn), m, pr, ref_cohort([years[s]["counts"] for s in hist]), ob - pr))
    return te, ce


def ref_coverage(data, predictor, level=LEVEL_REF):
    lo_q, hi_q = 100 * (1 - level) / 2, 100 * (1 - (1 - level) / 2)
    out = {}
    cal = [x for t in TAUX_CALIB_REF for x in ref_errors(data, t, predictor)[0]]
    by = defaultdict(list)
    for k, e in cal:
        by[k].append(e)
    pooled = [e for _, e in cal]
    rng = {k: (np.percentile(v, lo_q), np.percentile(v, hi_q)) for k, v in by.items() if len(v) >= 30}
    allr = (np.percentile(pooled, lo_q), np.percentile(pooled, hi_q))
    hold = ref_errors(data, TAUX_HOLD_REF, predictor)[0]
    inside = [rng.get(k, allr)[0] <= e <= rng.get(k, allr)[1] for k, e in hold]
    out["taux"] = (len(hold), float(np.mean(inside)) if inside else None)
    out["mention"] = ref_part(data, predictor, CALIB_REF, HOLDOUT_REF, lo_q, hi_q)
    n = sum(v[0] for v in out["mention"].values())
    out["cdf"] = (n, sum(v[0] * v[1] for v in out["mention"].values()) / n if n else None)
    return out


TAILLES_REF = ("moins de 30 admis", "30 à 99 admis", "100 admis ou plus")


def ref_servis(data, predictor):
    """What is served for the next campaign, derived again from the campaigns: the errors of EVERY transition, the latest one included.
    ({(metric, stratum): (q_lo, q_hi, n)}, the share's picker by size and mention)."""
    te, ce = defaultdict(list), []
    for t in (*CALIB_REF, HOLDOUT_REF):
        ce += ref_errors(data, t, predictor)[1]
    if same_calc(HOLDOUT_REF, HOLDOUT_REF + 1):
        for t in TAUX_TR_REF:
            for (sel, n), e in ref_errors(data, t, predictor)[0]:
                te[f"{'sélective' if sel else 'non sélective'} · {n}{'+' if n == 3 else ''} campagne(s)"].append(e)
                te["*"].append(e)
    part = defaultdict(list)
    for b, m, _, _, e in ce:
        for k in (f"{TAILLES_REF[b]}:{m}", f"*:{m}", "*"):
            part[k].append(e)
    return ({(metric, k): (float(np.percentile(v, 10)), float(np.percentile(v, 90)), len(v)) for metric, d in (("taux", te), ("cdf", part)) for k, v in d.items()},
            ref_cdf_quantiles(ce, 10, 90))


def ref_part(data, predictor, calib, target, lo_q=10, hi_q=90):
    """SC-07: {mention: (n, coverage)} of the ranges a page would show for `target`: at least one admit wide, those over half
    the scale left out."""
    pick = ref_cdf_quantiles([x for t in calib for x in ref_errors(data, t, predictor)[1]], lo_q, hi_q)
    seen = defaultdict(list)
    for b, m, pr, coh, e in ref_errors(data, target, predictor)[1]:
        lo, hi = ref_range(pr, *pick(b, m)[:2], coh)
        if hi - lo <= LARGE_REF + 1e-9:
            seen[m].append(lo - 1e-9 <= pr + e <= hi + 1e-9)
    return {m: (len(v), float(np.mean(v))) for m, v in seen.items()}


def ref_predictor(data):
    mae = {}
    for p in ("derniere", "moyenne_2", "moyenne"):
        te, _ = ref_errors(data, TAUX_CALIB_REF[-1], p)
        mae[p] = float(np.mean([abs(e) for _, e in te]))
    best = min(mae.values())
    return [p for p in ("derniere", "moyenne_2", "moyenne") if abs(mae[p] - best) < 1e-12][0], mae


# ---------------------------------------------------------------- checks
@check("K1 the hold-out coverage is re-derived independently and equals the published one")
def k1(c: Ctx):
    pred, _ = ref_predictor(c.data)
    ref = ref_coverage(c.data, pred)
    pub = {r.metric: (r.n, r.coverage) for r in c.report.itertuples() if r.phase == "holdout" and r.stratum == "*"}
    par = {r.stratum: (r.n, r.coverage) for r in c.report.itertuples() if r.phase == "holdout" and r.metric == "cdf_mention"}
    ref_m = ref.pop("mention")
    diff = {m: (a[m], b.get(m)) for a, b in ((ref, pub), (ref_m, par)) for m in a
            if b.get(m) is None or a[m][0] != b[m][0] or abs(a[m][1] - b[m][1]) > 1e-9}
    # the two years that can be tested: no mention under 70 times in 100 for a range announced at 80
    y24 = ref_part(c.data, pred, CALIB_REF[:1], CALIB_REF[1])
    sane = all(0.6 <= pub[m][1] <= 0.95 for m in pub) and set(par) == set(MENTIONS_REF) and all(
        0.70 <= v[1] <= 0.95 for v in (*par.values(), *y24.values())) if c.real else True
    return not diff and sane and len(pub) == 2, f"published {pub}, per mention {par}; {CALIB_REF[1]} per mention {y24}; differ {diff}"


@check("K2 the access-rate predictor is chosen on the calibration year only, never on the hold-out")
def k2(c: Ctx):
    pred, mae = ref_predictor(c.data)
    used = set(c.report.predictor.dropna())
    rows = c.report[c.report.phase == "predictor"]
    on_cal = set(rows.target) == {TAUX_CALIB_REF[-1]}
    return used == {pred} and on_cal, f"chosen {used}, independent choice {pred} (MAE on {TAUX_CALIB_REF[-1]}: {mae}); predictor rows target {set(rows.target)}"


def part_servie(data, forecast, report) -> list:
    """SC-07: every served range of the share is its own mention's, at least one admit wide, and rests on quantiles derived again from
    the campaigns: never on the published ones alone (ranges built without the latest campaign's errors would agree with those)."""
    ref, pick = ref_servis(data, ref_predictor(data)[0])
    pub = {(r.metric, r.stratum): (r.q_lo, r.q_hi, r.n) for r in report.itertuples() if r.phase == "serving"}
    bad = [("served quantiles", k, pub.get(k), ref.get(k)) for k in sorted(set(ref) | set(pub))
           if k not in ref or k not in pub or pub[k][2] != ref[k][2] or max(abs(a - b) for a, b in zip(pub[k][:2], ref[k][:2])) > 1e-9]
    seen = set()
    for r in forecast.dropna(subset=["cdf_hat"]).itertuples():
        counts = [y["counts"] for y in data[r.lineage_id].values()]
        kn, coh = sum(ref_cdf([x], "tb")[1] for x in counts), ref_cohort(counts)
        size = TAILLES_REF[ref_bucket(kn)]
        if r.cdf_stratum not in (f"{size}:{r.mention}", f"*:{r.mention}"):
            bad.append(("another stratum", r.cod_aff_form, r.mention, r.cdf_stratum))
            continue
        seen.add(r.cdf_stratum)
        lo, hi = ref_range(r.cdf_hat, *pick(ref_bucket(kn), r.mention)[:2], coh)
        if abs(lo - r.cdf_lo) > 1e-9 or abs(hi - r.cdf_hi) > 1e-9:
            bad.append(("another range", r.cod_aff_form, r.mention, (r.cdf_lo, r.cdf_hi), (lo, hi)))
        if r.cdf_hi - r.cdf_lo < min(1.0, 1 / coh) - 1e-9:
            bad.append(("narrower than one admit", r.cod_aff_form, r.mention))
    return bad if seen else ["no range served"]


@check("K3 served ranges: inside bounds, contain the point, width = the stratum's error range, only current formations")
def k3(c: Ctx):
    f, rep = c.forecast, c.report
    latest = max(s for y in c.data.values() for s in y)
    serv = {(r.metric, r.stratum): (r.q_lo, r.q_hi) for r in rep.itertuples() if r.phase == "serving"}
    bad = []
    t = f.dropna(subset=["taux_hat"])
    bad += list(t[(t.taux_lo < -1e-9) | (t.taux_hi > 100 + 1e-9) | (t.taux_lo > t.taux_hat + 1e-9) | (t.taux_hi < t.taux_hat - 1e-9)].cod_aff_form[:3])
    d = f.dropna(subset=["cdf_hat"])
    bad += list(d[(d.cdf_lo < -1e-9) | (d.cdf_hi > 1 + 1e-9) | (d.cdf_lo > d.cdf_hat + 1e-9) | (d.cdf_hi < d.cdf_hat - 1e-9)].cod_aff_form[:3])
    width = []
    for r in t.itertuples():
        qlo, qhi = serv[("taux", r.taux_stratum)]
        if r.taux_hat + qlo >= 0 and r.taux_hat + qhi <= 100 and abs((r.taux_hi - r.taux_lo) - (qhi - qlo)) > 1e-6:
            width.append(r.cod_aff_form)
    part = part_servie(c.data, f, rep)
    targets = set(f.target)
    current = {y[latest]["cod"] for y in c.data.values() if latest in y}
    stray = set(f.cod_aff_form) - current
    return not bad and not width and not part and targets == {latest + 1} and not stray, f"share per mention {len(part)} wrong {part[:2]}; out of bounds {bad}; wrong width {width[:3]}; targets {targets}; formations not in {latest} {list(stray)[:3]}"


@check("K4 the point forecast of the share pools every past campaign's counts (as Mon parcours does)")
def k4(c: Ctx):
    f = c.forecast.set_index(["lineage_id", "mention"])
    bad, n = [], 0
    for lid in list(c.small)[:800]:
        years = c.data[lid]
        for m in J.MENTIONS[:4]:
            if (lid, m) not in f.index:
                continue
            want, _ = ref_cdf([years[s]["counts"] for s in sorted(years)], m)
            got = f.loc[(lid, m), "cdf_hat"]
            n += 1
            if (want is None) != (got is None or got != got) or (want is not None and abs(want - got) > 1e-9):
                bad.append((lid, m))
    return not bad and n > 0, f"{n} forecasts checked, {len(bad)} differ {bad[:2]}"


def ref_zone(years, sessions, m, taux):
    """Independent re-derivation of the bac-général zone stage 2 shows: pooled mention share,
    per-campaign series bounds summed, Wilson at each end, all-series share clipped into the bounds."""
    if taux is None:
        return None
    rows = [years[s] for s in sessions]
    p, n = ref_cdf([r["counts"] for r in rows], m)
    if not n:
        return None
    neo = sum(r["neobac"] or 0 for r in rows)
    if neo and sum(r["margins"]["acc_bg"] or 0 for r in rows) / neo < 0.05:
        return None
    lo, hi = J.wilson(p * n, n)
    k_lo = k_hi = g = 0
    for r in rows:
        b = J.series_cdf_bounds("bg", m, r["margins"])
        if b is not None:
            k_lo, k_hi, g = k_lo + b[0], k_hi + b[1], g + r["margins"]["acc_bg"]
    if g >= 10:
        p = min(max(p, k_lo / g), k_hi / g)
        lo, hi = J.wilson(k_lo, g)[0], J.wilson(k_hi, g)[1]
    z = J.classify_zone(taux, p, lo, hi)
    # owner, 2026-11-19: « sécurité large », re-derived here from its stated rule (a sure sécurité, access >= 85 %, the LOWER
    # bound of the share >= 60 %), not by calling journey.is_large
    z["large"] = z["zone"] == "securite" and not z["uncertain"] and taux >= 85.0 and lo is not None and lo >= 0.60
    return z


def ref_persistence(data):
    out = defaultdict(lambda: [0, 0])
    for t in PERSIST_REF:
        for years in data.values():
            if t not in years or t - 1 not in years:
                continue
            hist = [s for s in sorted(years) if s < t]
            for m in J.MENTIONS[:4]:
                z = ref_zone(years, hist, m, years[t - 1]["taux"])
                if z is None or z["zone"] not in ("securite", "cible", "ambitieux", "hors_profil"):
                    continue
                o = ref_zone(years, [t], m, years[t]["taux"])
                if o is None:
                    continue
                k = ("securite_large", False) if z["large"] else (z["zone"], bool(z["uncertain"]))
                out[k][0] += 1
                out[k][1] += o["zone"] == z["zone"]
    return {k: (n, cc / n) for k, (n, cc) in out.items()}


@check("K5 zone stability re-derived independently (bac-général reading): next campaign alone, never the same year")
def k5(c: Ctx):
    ref = ref_persistence(c.small)
    got = C.zone_persistence(c.small)
    diff = {k: (ref.get(k), got.get(k)) for k in set(ref) | set(got) if ref.get(k) is None or got.get(k) is None
            or ref[k][0] != got[k][0] or abs(ref[k][1] - got[k][1]) > 1e-9}
    pub = {(z, u): r for z, u, n, r in c.persist}
    sure_lt_unsure = all(pub[(z, False)] > pub[(z, True)] for z in ("securite", "cible", "ambitieux") if (z, False) in pub and (z, True) in pub) if c.real else True
    # the « sécurité large » nuance must be measured, and (real data) more stable than the other sure safeties: else it says nothing
    large_ok = (("securite_large", False) in pub and pub[("securite_large", False)] > pub.get(("securite", False), 1.0)) if c.real else True
    return not diff and sure_lt_unsure and large_ok, (f"differ {list(diff.items())[:2]}; published {pub}; uncertain zones less stable "
                                                      f"{sure_lt_unsure}; sécurité large measured and more stable {large_ok}")


def sous_solide(x: dict) -> bool:
    """Owner, 2026-12-24: a sécurité read on a rate under 80 % is not solid, nor one whose previous campaign was published under 70 %
    for the student's bac (`lec.une`, re-derived by redteam_solide80 SO8 and redteam_lecture LE1), nor one whose comparable rates held under 70 times in 100
    (`lec.bas`, redteam_tenue TN8) or were not measured from 80 to 90 % (`lec.muet`, TN10)."""
    return x["zone"] == "securite" and (x["taux_zone"] < 80 or any((x.get("lec") or {}).get(k) for k in ("une", "bas", "muet")))


def own_key(x: dict) -> tuple:
    """The stability row of a displayed zone: « sécurité large » apart, and a zone read on the pair rate (owner, 2026-11-19)
    on the rows measured with that method (« paire: » for a named pair, « autres: » for the residual bucket). A zone read on the route's published rate (fiche, report total;
    step 3, 2026-12-12) has no measured stability: its key has no row."""
    src = x.get("taux_zone_source")
    p = "publie:" if src and src.get("source") in ("fiche", "rapport_bac", "tous") else "autres:" if src and src.get("source") == "autres" else "paire:" if src else ""
    return (p + "securite_large", False) if x.get("large") else (p + x["zone"], bool(x["uncertain"]))


def etat_ok(r, row) -> bool:
    """The share as sent: the served range, or nothing and why when it covers more than half of the scale."""
    if row.cdf_lo != row.cdf_lo:                                   # no forecast
        return r["cdf_lo"] is None and r["cdf_etat"] is None
    w = row.cdf_hi - row.cdf_lo - 1e-9
    if w > LARGE_REF:
        return r["cdf_etat"] == "trop_large" and r["cdf_lo"] is None and r["cdf_hi"] is None
    return r["cdf_etat"] == ("large" if w > WIDE_REF else "ok") and abs(r["cdf_lo"] - row.cdf_lo) < 1e-9 and abs(r["cdf_hi"] - row.cdf_hi) < 1e-9


@check("K6 the API attaches the forecast of the student's mention and the stability of the row's own zone")
def k6(c: Ctx):
    con = duckdb.connect(str(c.db), read_only=True)
    t = con.execute("""SELECT r.spe_type_key FROM core.taxonomy_link l JOIN core.taxonomy_rule r USING (rule_id)
        WHERE l.session = (SELECT max(session) FROM core.formation_year) GROUP BY 1 ORDER BY count(*) DESC LIMIT 1""").fetchone()[0]
    res = J.stage2(con, "MATHS+SES", "b", t)
    C.attach(con, res, "b")
    f = c.forecast[c.forecast.mention == "b"].set_index("cod_aff_form")
    pub = {(z, u): r for z, u, n, r in c.persist}
    bad, n = [], 0
    etats = defaultdict(int)
    for x in res["formations"]:
        r = x.get("repere")
        if x["zone"] not in C.ZONES_WITH_REPERE:
            bad += [x["cod_aff_form"]] if r else []
            continue
        if r is None:
            continue
        n += 1
        row = f.loc[x["cod_aff_form"]]
        if abs(r["taux_lo"] - row.taux_lo) > 1e-9 or not etat_ok(r, row) or r["zone_confirmed"] != (None if sous_solide(x) and not x["hesite"] else pub.get(own_key(x))):
            bad.append(x["cod_aff_form"])
        etats[r["cdf_etat"]] += 1
    head = res.get("calibration") or {}
    con.close()
    return n > 0 and not bad and head.get("target") is not None, f"{n} rows checked on '{t}', {len(bad)} wrong {bad[:3]}; states {dict(etats)}; header {head}"


def ui(js: str) -> tuple[bool, str]:
    i = js.index("// ---- Sprint 5: the next-campaign")
    blk = js[i: js.index("function mathsExpertesNote", i)]
    dyn = "c[m].coverage" in blk and not re.search(r"\d\d ?% des taux d'accès", blk)
    esc_t = "${esc(cal.target)}" in blk and "${esc(cal.holdout)}" in blk and "Repère ${esc(s2.calibration.target)}" in js
    words = "pas des chances d'admission" in blk and "testées sur" in blk and "(tous bacs)" in blk
    shown = re.sub(r"(?m)^\s*//.*$", "", blk)          # what the page can print, comments excluded
    promise = re.findall(r"probabilit|chances? d['’]être admis|tu seras admis", shown, re.I)
    gated = 'serie === "bg" && r.zone_confirmed != null' in blk and 'serie === "bg" && r.cdf_lo != null' in blk
    ok = dyn and esc_t and words and not promise and gated
    return ok, f"coverage read from the API {dyn}; target escaped {esc_t}; wording {words}; promises {promise}; series-gated {gated}"


@check("K7 the page reads the coverage from the data, says it is not a chance, and gates what is series-specific")
def k7(c: Ctx):
    from suptracker import glossary as G
    from suptracker.api import METHODOLOGY
    ok, detail = ui(APP_JS.read_text())
    m = METHODOLOGY.get("repere", "")
    meth = all(w in m for w in ("80 %", f"testée sur {HOLDOUT_REF}", "pas des chances", "mentions des candidats")) and "repere" in G.GLOSSARY
    return ok and meth, f"{detail}; methodology and glossary {meth}"


# ---------------------------------------------------------------- mutation test
UI_MUTANTS = [
    ("hard-coded coverage", "${cv(\"taux\")} des taux d'accès", "77 % des taux d'accès"),
    ("zone stability shown to bac techno and pro", 'serie === "bg" && r.zone_confirmed != null', "r.zone_confirmed != null"),
    ("target unescaped", "${esc(cal.target)}", "${cal.target}"),
    ("share range shown to bac techno and pro", 'serie === "bg" && r.cdf_lo != null', "r.cdf_lo != null"),
    ("promise wording", "Ce ne sont pas des chances d'admission.", "Ta probabilité d'admission."),
]


@check("K8 mutation test: leakage, wrong quantiles, predictor on the hold-out, unclipped ranges, same-year or all-series stability and UI bugs are caught")
def k8(c: Ctx):
    missed = []
    js = APP_JS.read_text()
    for name, old, new in UI_MUTANTS:
        if old not in js or ui(js.replace(old, new, 1))[0]:
            missed.append(name)
    saved = {"errors": C.errors, "qlo": C.Q_LO, "qhi": C.Q_HI, "choose": C.choose_predictor, "persist": C.zone_persistence,
             "zone_of": C.zone_of}
    pred, _ = ref_predictor(c.small)
    ref = ref_coverage(c.small, pred)

    def leak(data, target, predictor):           # the hold-out year leaks into its own history
        te, ce = [], []
        for lid, years in data.items():
            if target not in years:
                continue
            hist = sorted(years)
            th = [years[s]["taux"] for s in hist if years[s]["taux"] is not None]
            y = years[target]
            if th and y["taux"] is not None:
                te.append((C.taux_stratum(y["selective"], len(th)), y["taux"] - C.taux_point(th, predictor)))
            for m in C.MENTIONS:
                p, kn = C.cdf_of([years[s]["counts"] for s in hist], m)
                o, _ = C.cdf_of([y["counts"]], m)
                if p is not None and o is not None:
                    ce.append((C.cdf_stratum(kn, m), m, p, C.cohorte([years[s]["counts"] for s in hist]), o - p))
        return te, ce

    def choose_on_holdout(data):
        mae = {p: float(np.mean([abs(e[-1]) for e in saved["errors"](data, C.TAUX_HOLDOUT, p)[0]])) for p in C.PREDICTORS}
        legit = saved["choose"](data)[0]         # sprint A3: with one campaign of history every predictor ties on the
        return max((p for p in mae if p != legit), key=mae.get), mae   # calibration year, so the mutant must pick another one

    def same_year(data, targets=PERSIST_REF):
        out = saved["persist"](data, targets)
        return {k: (n, 1.0) for k, (n, r) in out.items()}

    def all_series(years, sessions, m, taux):     # Codex finding: the all-series reading, not the page's
        if taux is None:
            return None
        p, n = C.cdf_of([years[x]["counts"] for x in sessions], m)
        if p is None:
            return None
        return J.classify_zone(taux, p, *J.wilson(p * n, n))

    def coverage_of(bt):
        return {m: bt["coverage"][m]["*"][1] for m in ("taux", "cdf")}

    data_mutants = [
        ("hold-out year leaks into its history", lambda: setattr(C, "errors", leak), "coverage"),
        ("90 % quantiles announced as 80 %", lambda: (setattr(C, "Q_LO", 0.05), setattr(C, "Q_HI", 0.95)), "coverage"),
        ("predictor chosen on the hold-out", lambda: setattr(C, "choose_predictor", choose_on_holdout), "predictor"),
        ("stability measured on the same year", lambda: setattr(C, "zone_persistence", same_year), "persistence"),
        ("stability measured on the all-series zone", lambda: setattr(C, "zone_of", all_series), "displayed"),
    ]
    for name, apply, what in data_mutants:
        try:
            apply()
            if what == "coverage":
                p, _ = C.choose_predictor(c.small)
                got = coverage_of(C.backtest(c.small, p))
                caught = any(abs(got[m] - ref[m][1]) > 1e-9 for m in got)
            elif what == "displayed":
                caught = not k9(c)[0]
            elif what == "predictor":
                caught = C.choose_predictor(c.small)[0] != ref_predictor(c.small)[0]
            else:
                rp = ref_persistence(c.small)
                got = C.zone_persistence(c.small)
                caught = any(abs(got[k][1] - rp[k][1]) > 1e-9 for k in rp if k in got)
        except Exception:  # noqa: BLE001
            caught = True
        finally:
            C.errors, C.Q_LO, C.Q_HI, C.choose_predictor, C.zone_persistence = (saved["errors"], saved["qlo"], saved["qhi"],
                                                                                 saved["choose"], saved["persist"])
            C.zone_of = saved["zone_of"]
        if not caught:
            missed.append(name)
    # unclipped ranges: K3's bound check must reject a served table with a negative lower bound
    f0 = c.forecast
    try:
        mut = f0.copy()
        i = mut.taux_hat.idxmin()
        mut.loc[i, "taux_lo"] = mut.loc[i, "taux_hat"] - 30
        c.forecast = mut
        if k3(c)[0]:
            missed.append("unclipped range")
    finally:
        c.forecast = f0
    n = len(UI_MUTANTS) + len(data_mutants) + 1
    return not missed, f"{n - len(missed)}/{n} mutants caught" + (f"; missed {missed}" if missed else "")


# ---------------------------------------------------------------- SC-07: what is served per mention, and what the page says
def page_part(js: str) -> list:
    """Node: the student reads the coverage of THEIR mention, a plain sentence when the range is withheld, two different ends."""
    import redteam_lecture as RL
    if not RL.shutil.which("node"):
        return []
    cal = {"target": 2027, "passee": False, "level": 0.8, "holdout": 2026, "calibration": [2024, 2025],
           "coverage": {"taux": {"coverage": 0.81}, "cdf": {"coverage": 0.79}},
           "cdf_by_mention": {"sansmention": {"coverage": 0.741}, "ab": {"coverage": 0.752}, "b": {"coverage": 0.768}, "tb": {"coverage": 0.898}}}
    cells = [{"cdf_lo": 0.986, "cdf_hi": 0.9895, "cdf_etat": "ok"}, {"cdf_lo": 0.3, "cdf_hi": 0.6, "cdf_etat": "large"}, {"cdf_lo": None, "cdf_hi": None, "cdf_etat": "trop_large"},
             {"cdf_lo": None, "cdf_hi": None, "cdf_etat": None}]
    names = ("isNum", "pct0", "MENTION_SHORT", "repereNote", "repereCell", "relire")
    # an average given: the page reads the row again itself (relire), and no word of the share's range may stay, not even « trop peu d'élèves »
    prog = ("const lire = () => ({ zone: 'cible', w: 1 }), fiabiliteOf = () => null, tauxZone = () => 50;\nconst esc = (x) => String(x), fmt = (v, d = 0) => Number(v).toFixed(d).replace('.', ','), tip = () => '', zonePublie = () => false;\n"
            + "\n".join(RL.top(js, n) for n in names) + f"""
const cal = {json.dumps(cal)}, cells = {json.dumps(cells)};
process.stdout.write(JSON.stringify({{ notes: ["sansmention", "ab", "b", "tb", null, "x"].map((m) => repereNote(cal, m)),
  old: repereNote({{ ...cal, cdf_by_mention: undefined }}, "b"),
  bg: cells.map((r) => repereCell({{ repere: {{ ...r, taux_lo: 40, taux_hi: 60 }} }}, "bg", "ab")),
  moy: cells.map((r) => repereCell(relire({{ lec: {{}}, serie: "bg", repere: {{ ...r, taux_lo: 40, taux_hi: 60 }} }}, "ab", 13), "bg", "ab")),
  sans: cells.map((r) => repereCell({{ repere: {{ ...r, taux_lo: 40, taux_hi: 60 }} }}, "bg", "sansmention")), bt: cells.map((r) => repereCell({{ repere: {{ ...r, taux_lo: 40, taux_hi: 60 }} }}, "bt")) }}));""")
    p = nodefile.run([RL.shutil.which("node"), "-e", prog], capture_output=True, text=True, timeout=60)
    if p.returncode:
        return [("node", p.stderr[-300:])]
    o, bad = json.loads(p.stdout), []
    txt = lambda h: re.sub(r"\s+", " ", re.sub(r"<[^>]*>", "", h)).replace("\u202f", " ").replace("\xa0", " ").strip()  # noqa: E731
    for note, want in zip(o["notes"], ("Sans mention, 74 % des parts d'admis", "Avec la mention « assez bien », 75 % des parts d'admis", "Avec la mention « bien », 77 % des parts d'admis",
                                       "Avec la mention « très bien », 90 % des parts d'admis", None, None)):
        t = txt(note)
        if (want not in t or t.count("parts d'admis") != 1) if want else "parts d'admis" in t:
            bad.append(("coverage printed", want, t[:200]))
        if "79 %" in t or "81 % des taux d'accès" not in t or "Ce ne sont pas des chances d'admission" not in t:
            bad.append(("note", t[:200]))
        bad += [("sentence over 30 words", x) for x in re.split(r"(?<=\.) ", t.split(" : ", 1)[1]) if len(x.split()) > 30]
    if "parts d'admis" in txt(o["old"]):
        bad.append(("a coverage without a measure per mention", txt(o["old"])))
    c0, c1, c2, c3 = (txt(x) for x in o["bg"])
    ends = re.search(r"ou moins : (\d+) %–(\d+) %", c0)
    if not ends or ends.groups() != ("98", "99"):
        bad.append(("a narrow range printed as one figure", c0))
    if "30 %–60 %" not in c1 or "fourchette large, car peu d'élèves ou peu d'années publiées" not in c1 or "fourchette large" in c0:
        bad.append(("wide range not said", c1))
    if "trop peu d'élèves ou d'années publiées pour une fourchette utile" not in c2 or re.search(r"ou moins : \d", c2):
        bad.append(("withheld range", c2))
    if not re.search(r'<span class="nowrap">98[^<]*–99[^<]*</span>', o["bg"][0]):
        bad.append(("a range that can break over two lines", o["bg"][0]))
    # a student without a mention: « votre mention » means nothing to them
    s0, s1, s2, s3 = (txt(x) for x in o["sans"])
    if any("votre mention" in x for x in (s0, s1, s2, s3)) or not re.search(r"part des admis sans mention : 98 %–99 %", s0) \
            or "part des admis sans mention : 30 %–60 %" not in s1 or "part des admis sans mention : trop peu" not in s2 or "part des admis" in s3:
        bad.append(("a student without a mention reads « votre mention »", s0, s2))
    if "part des admis" in c3 or any("part des admis" in txt(x) for x in o["bt"]):
        bad.append(("shown without a measure, or outside bac général", c3))
    if any(re.sub(r"\s", "", txt(x)) != "accès40%–60%" for x in o["moy"]):
        bad.append(("with an average, a word of the share's range stays", [txt(x) for x in o["moy"]]))
    all_txt = " ".join(txt(x) for x in (*o["notes"], *o["bg"], *o["sans"], *o["moy"]))
    bad += [("wording", w) for w in re.findall(r"probabilit\w*|vos chances|chance d['’]être|sera admis|serez admis", all_txt, re.I)]
    # the call: the student's band only when the table shows the range (bac général, no average)
    if 'repereNote(s2.calibration, serie === "bg" && localAverage(vp) === null ? vp.mention : null)' not in js:
        bad.append("the note is not given the student's own mention")
    if "${repereCell(f, serie, vp.mention)}" not in js:
        bad.append("the cell is not given the student's own mention")
    return bad


def rebuilt(c: Ctx):
    """calibration.build_calibration on a sample of lineages, in memory: what the code would serve now."""
    if not getattr(c, "_mini", None):
        keep = sorted(c.small)[:1500]
        m = duckdb.connect()
        m.execute(f"ATTACH '{c.db}' AS src (READ_ONLY)")
        m.execute("CREATE SCHEMA core")
        m.execute("CREATE TABLE core.lineage AS SELECT * FROM src.core.lineage WHERE lineage_id IN (SELECT unnest(?))", [keep])
        m.execute("CREATE TABLE core.formation_year AS SELECT f.* FROM src.core.formation_year f JOIN core.lineage USING (session, cod_aff_form)")
        m.execute("DETACH src")
        c._mini = m
    C.build_calibration(c._mini)
    return c._mini


def servi(c: Ctx) -> list:
    """SC-07 on a rebuilt sample: the table, the coverage announced, what the API sends, and a warehouse built before."""
    con = rebuilt(c)
    data, fc, rep = C.load(con), con.execute("SELECT * FROM mart.forecast").df(), con.execute("SELECT * FROM mart.calibration_report").df()
    bad = part_servie(data, fc, rep)
    # few errors of a size and mention: the same mention's over every size, never the other mentions'
    few = C.cdf_ranges([("petit:tb", "tb", 1.0, 10, 0.0)] * 5 + [("grand:tb", "tb", 1.0, 200, 0.01)] * 40 + [("petit:ab", "ab", 0.5, 10, 0.3)] * 90)
    if C.pick_cdf(few, "petit:tb", "tb")[1] > 0.02 or C.pick_cdf(few, "petit:ab", "ab")[0] != 0.3:
        bad.append(("fallback", C.pick_cdf(few, "petit:tb", "tb")))
    # the width rules on crafted forecasts (the fixture has neither a tiny cohort nor a perfect share)
    for hat, q_lo, q_hi, coh in ((1.0, 0.0, 0.0, 12), (0.0, 0.0, 0.0, 12), (0.98, 0.0, 0.0, 9), (0.5, -0.01, 0.0, 20), (0.6, -0.2, 0.1, 40), (0.7, 0.0, 0.0, 1)):
        if max(abs(x - y) for x, y in zip(C.cdf_range(hat, q_lo, q_hi, coh), ref_range(hat, q_lo, q_hi, coh))) > 1e-9:
            bad.append(("width", hat, coh, C.cdf_range(hat, q_lo, q_hi, coh)))
    if [C.cdf_etat(0.1, x) for x in (0.3, 0.5, 0.7, float("nan"), None)] != ["ok", "large", "trop_large", None, None]:
        bad.append("states")
    pred, _ = ref_predictor(data)
    ref = ref_part(data, pred, CALIB_REF, HOLDOUT_REF)
    head = C.summary(con) or {}
    got = {m: (v["n"], v["coverage"]) for m, v in (head.get("cdf_by_mention") or {}).items()}
    if set(got) != set(ref) or any(got[m][0] != ref[m][0] or abs(got[m][1] - ref[m][1]) > 1e-9 for m in ref):
        bad.append(("coverage announced", got, ref))
    states = defaultdict(int)
    for m in MENTIONS_REF:
        rows = fc[fc.mention == m].drop_duplicates("cod_aff_form").set_index("cod_aff_form")
        for cont in (False, True):
            res = C.attach(con, {"formations": [{"cod_aff_form": k, "zone": "cible", "uncertain": False} for k in rows.index]}, m, continuous=cont)
            for x in res["formations"]:
                r = x["repere"]
                states[r["cdf_etat"]] += not cont
                if (r["cdf_lo"], r["cdf_hi"], r["cdf_etat"]) != (None, None, None) if cont else m in ref and not etat_ok(r, rows.loc[x["cod_aff_form"]]):
                    bad.append(("sent", m, cont, x["cod_aff_form"], r))
    # a warehouse built before SC-07: one width for every mention, its ranges and the coverage per mention are not shown
    con.execute("UPDATE mart.forecast SET cdf_stratum = split_part(cdf_stratum, ':', 1)")
    res = C.attach(con, {"formations": [{"cod_aff_form": k, "zone": "cible", "uncertain": False} for k in rows.index[:50]]}, "tb")
    if "cdf_by_mention" in res["calibration"] or any(x["repere"]["cdf_lo"] is not None or x["repere"]["cdf_etat"] for x in res["formations"]):
        bad.append("a former warehouse's single width shown")
    c.etats = dict(states)
    return bad


PART_JS_MUTANTS = [
    ("the overall coverage printed", "Math.round(100 * pm.coverage)", "Math.round(100 * cal.coverage.cdf.coverage)"),
    ("another mention's coverage", "cal.cdf_by_mention && cal.cdf_by_mention[mention]", "cal.cdf_by_mention && cal.cdf_by_mention.tb"),
    ("one figure printed twice", "Math.floor(100 * r.cdf_lo + 1e-3)", "100 * r.cdf_lo"),
    ("a range broken over two lines", '${part} <span class="nowrap">', "${part} <span>"),
    ("the withheld range unexplained", 'r.cdf_etat === "trop_large"', "false"),
    ("the wide range not said", 'r.cdf_etat === "large"', "false"),
    ("« votre mention » said to a student without one", '${mention === "sansmention" ? "sans mention" : "avec votre mention ou moins"}', "avec votre mention ou moins"),
    ("the cell not told the mention", "repereCell(f, serie, vp.mention)", "repereCell(f, serie)"),
    ("few pupils given as the only reason", "peu d'élèves ou peu d'années publiées", "peu d'élèves"),
    ("a coverage printed beside an average", 'serie === "bg" && localAverage(vp) === null ? vp.mention : null)', "vp.mention)"),
    ("« trop peu d'élèves » said to a student who gave an average", "zone_n: null, cdf_etat: null, continu", "zone_n: null, continu"),
]


ANCRE_CSS = "table.stack .stack-head th:has(> .sr-only) { position: relative; }"


def colonne(css: str) -> list:
    """The Repère column is wide enough for its sentences, and the table it widens never widens the page (measured: 1043 px at 1024)."""
    return [x for x in ('@media (min-width: 721px) { table.stack td[data-label="Repère"] { min-width: 13rem; } }', ANCRE_CSS) if x not in css]


def construit(old: str, new: str):
    """calibration.build_calibration with one piece of its text replaced, reading the module as it is."""
    src = inspect.getsource(C.build_calibration)
    if src.count(old) != 1:
        raise LookupError(f"pattern gone: {old}")
    ns = {}
    exec(compile(src.replace(old, new), "<mutant>", "exec"), C.__dict__, ns)  # noqa: S102 - our own source, one word changed
    return ns["build_calibration"]


def part_mutants():
    """(name, attribute of calibration, value): the bugs SC-07 repairs, and those of the repair."""
    rng, attach, pick = C.cdf_range, C.attach, C.pick_cdf
    return [
        ("one width for every mention again", "cdf_stratum", lambda known, m: C.size_bucket(known)),
        ("a range of zero width served", "cdf_range", lambda hat, lo, hi, coh: (max(0.0, hat + lo), min(1.0, hat + hi))),
        ("one admit of every campaign pooled", "cdf_range", lambda hat, lo, hi, coh: rng(hat, lo, hi, 4 * coh)),
        ("a range over half the scale served", "PART_LARGE", 2.0),
        ("the width not said", "PART_SIGNALEE", 1.0),
        ("another mention's errors when few", "pick_cdf", lambda r, st, m: pick(r, st, m) if st in r and r[st][2] >= 30 else (*r["*"], "*")),
        ("the single width of a former warehouse shown", "par_mention", lambda con: True),
        ("the student's average ignored", "attach", lambda con, res, m, continuous=False: attach(con, res, m)),
        ("90 % quantiles announced as 80 %", "Q_HI", 0.95),
        (f"the ranges served without the errors of {HOLDOUT_REF}", "build_calibration", construit("(*CALIBRATION_TARGETS, HOLDOUT)", "CALIBRATION_TARGETS")),
        ("the access rate's ranges served without the latest transition", "build_calibration", construit("for t in TAUX_TARGETS:", "for t in TAUX_TARGETS[:-1]:")),
        ("a bound that is not a number read as a range", "fini", lambda x: x is not None),
    ]


@check("K10 SC-07: the range of the share is the student's own mention's, never one figure, withheld when too wide, with its own measured coverage")
def k10(c: Ctx):
    js = APP_JS.read_text()
    css = APP_JS.with_name("style.css").read_text()
    bad = page_part(js) + servi(c) + colonne(css)
    detail = f"states on the rebuilt sample {c.etats}"
    alive = [] if colonne(css.replace(ANCRE_CSS, "")) else ["the hidden heading widens the page"]
    for name, old, new in PART_JS_MUTANTS:
        if js.count(old) != 1:
            alive.append(f"{name} (pattern gone)")
        elif not page_part(js.replace(old, new)):
            alive.append(name)
    muts = part_mutants()
    for name, attr, value in muts:
        keep = getattr(C, attr)
        try:
            setattr(C, attr, value)
            if not servi(c):
                alive.append(name)
        except Exception:  # noqa: BLE001 - a crash is seen too
            pass
        finally:
            setattr(C, attr, keep)
    n = len(PART_JS_MUTANTS) + len(muts) + 1
    return not bad and not alive, f"{detail}; problems {bad[:3]}; {n - len(alive)}/{n} seeded bugs caught{'; alive ' + str(alive) if alive else ''}"


def ref_largeurs(data, predictor) -> dict:
    """What the README says of the widths, re-derived: {"tenues": {mention: 6 figures}, "largeurs": {mention: 4 figures}, "scores": ...}."""
    def bornes(target, calib):
        """One row per mention and formation: mention, admits in all, forecast, before SC-07 (lo, hi), as served (lo, hi), the value."""
        errs = [x for t in calib for x in ref_errors(data, t, predictor)[1]]
        one, own = defaultdict(list), ref_cdf_quantiles(errs, 10, 90)
        for b, _, _, _, e in errs:
            one[b].append(e)
        one = {b: np.percentile(v, (10, 90)) for b, v in one.items()}
        if target > HOLDOUT_REF:                             # the ranges served: formations of the latest campaign, value unknown
            lignes = []
            for years in data.values():
                if HOLDOUT_REF in years:
                    for m in MENTIONS_REF:
                        hist = [y["counts"] for y in years.values()]
                        pr, kn = ref_cdf(hist, m)
                        if pr is not None:
                            lignes.append((ref_bucket(kn), m, pr, ref_cohort(hist), float("nan")))
        else:
            lignes = ref_errors(data, target, predictor)[1]
        out = []
        for b, m, pr, coh, e in lignes:
            lo, hi, _ = own(b, m)
            out.append((MENTIONS_REF.index(m), b, max(0, pr + one[b][0]), min(1, pr + one[b][1]), *ref_range(pr, lo, hi, coh), pr + e,
                        one[b][0] - 1e-12 <= e <= one[b][1] + 1e-12, lo - 1e-12 <= e <= hi + 1e-12))
        return np.array(out, dtype=float)

    def score(lo, hi, v):
        return 100 * float(np.mean(hi - lo + 10 * np.maximum(lo - v, 0) + 10 * np.maximum(v - hi, 0)))
    t25, t26, t24 = bornes(HOLDOUT_REF, CALIB_REF), bornes(HOLDOUT_REF + 1, (*CALIB_REF, HOLDOUT_REF)), bornes(CALIB_REF[1], CALIB_REF[:1])
    tenues, largeurs, retenues, larges, montrees, retenues_test = {}, {}, {}, {}, {}, {}
    for i, m in enumerate((*MENTIONS_REF, "all")):
        a, z = (t if m == "all" else t[t[:, 0] == i] for t in (t25, t26))
        largeurs[m] = [100 * float(np.mean(t[:, k + 1] - t[:, k])) for t in (a, z) for k in (2, 4)]
        if m == "all":
            continue
        vu = a[a[:, 5] - a[:, 4] <= LARGE_REF + 1e-9]
        dans = (vu[:, 4] - 1e-9 <= vu[:, 6]) & (vu[:, 6] <= vu[:, 5] + 1e-9)
        tenues[m] = [100 * float(x) for x in (a[:, 7].mean(), a[:, 8].mean(), dans.mean(), *(dans[vu[:, 1] == b].mean() for b in range(3)))]
        montrees[m] = [100 * float(np.mean(vu[:, k + 1] - vu[:, k])) for k in (4, 2)]           # the ranges really shown: now, and before
        retenues_test[m] = 100 * (1 - len(vu) / len(a))
        w = z[:, 5] - z[:, 4]
        retenues[m] = [100 * float(np.mean(w > LARGE_REF + 1e-9)), 100 * float(np.mean(w[z[:, 1] == 0] > LARGE_REF + 1e-9)),
                       int(np.sum(w[z[:, 1] > 0] > LARGE_REF + 1e-9))]
        larges[m] = 100 * float(np.mean(w[w <= LARGE_REF + 1e-9] > WIDE_REF + 1e-9))
    return {"tenues": tenues, "largeurs": largeurs, "retenues": retenues, "larges": larges, "montrees": montrees, "retenues_test": retenues_test,
            "scores": [score(t[:, k], t[:, k + 1], t[:, 6]) for t in (t25, t24) for k in (2, 4)]}


def readme_sc07(md: str, ref: dict) -> list:
    """The figures the README gives of SC-07 against the data (within half a point: the file is dated, SIES may revise a line)."""
    sec = md[md.index("**SC-07: a range per mention"):md.index("**Zone stability.**")]
    flat, bad = re.sub(r"\s+", " ", sec), []
    noms = {"sans mention": "sansmention", "assez bien": "ab", "bien": "b", "très bien": "tb", "all": "all"}
    lu = {"tenues": {}, "largeurs": {}}
    for ligne in sec.splitlines():
        cel = [x.strip() for x in ligne.strip().strip("|").split("|")]
        if cel[0] in noms:
            lu["tenues" if "%" in cel[1] else "largeurs"][noms[cel[0]]] = [float(x.rstrip(" %")) for x in cel[1:]]
    for k in lu:
        for m, want in ref[k].items():
            got = lu[k].get(m) or []
            if len(got) != len(want) or any(abs(a - b) > 0.5 for a, b in zip(got, want)):
                bad.append((k, m, got, [round(x, 1) for x in want]))
    def dit(motif, *want):
        g = re.search(motif, flat)
        if not g or any(abs(float(a) - b) > 0.5 for a, b in zip(g.groups(), want)):
            bad.append((motif[:50], g and g.groups(), [round(x, 1) for x in want]))
    r = ref["retenues"]
    dit(r"goes from ([\d.]+) to ([\d.]+) in 2025 and from ([\d.]+) to ([\d.]+) in 2024", *ref["scores"])
    dit(r"that is ([\d.]+) % of the formations for a student without a mention, ([\d.]+) % for the other mentions", r["sansmention"][0], r["ab"][0])
    dit(r"All of them have fewer than 30 admits in all since 2022.{0,60}?, ([\d.]+) % are withheld for a student without a mention", r["sansmention"][1])
    dit(r"It is common: ([\d.]+) % of the 2026 ranges shown sans mention, ([\d.]+) %", ref["larges"]["sansmention"], ref["larges"]["ab"])
    dit(r"really shown in the 2025 test \(([\d.]+) % withheld sans mention, ([\d.]+) % for each other mention\)", ref["retenues_test"]["sansmention"], ref["retenues_test"]["ab"])
    v = [ref["montrees"][m] for m in MENTIONS_REF]
    dit(r"the average width is ([\d.]+) points sans mention, ([\d.]+) for « assez bien », ([\d.]+) for « bien » and ([\d.]+) for « très bien »", *(x[0] for x in v))
    dit(r"the former width over the same formations was ([\d.]+), ([\d.]+), ([\d.]+) and ([\d.]+)\.", *(x[1] for x in v))
    if any(v[2] for v in r.values()):
        bad.append(("withheld over 30 admits in all", r))
    larg = ref["largeurs"]
    if larg["all"][1] > larg["all"][0] and (re.search(r"width falls|narrower ranges", flat) or "The ranges are not narrower" not in flat):
        bad.append("the README says the ranges got narrower")
    return bad


README_MUTANTS = [
    ("the widths said to fall", "**The ranges are not narrower.**", "The average width falls from 21.9 to 19.8 points."),
    ("the widths before the cut to 0-100 %", "| all | 16.6 | 19.8 |", "| all | 21.9 | 19.8 |"),
    ("the wider range of a student without a mention hidden", "| sans mention | 20.5 | 30.9 |", "| sans mention | 20.5 | 19.9 |"),
    ("admits a year taken for admits in all", "fewer than 30 admits\n  in all since 2022", "fewer than 30 admits\n  a year"),
    ("the overall withheld share wrong", "that is 14.6 % of the formations", "that is 73 % of the formations"),
    ("the width of every range said to be the shown ones'", "the average width is 25.6 points", "the average width is 30.9 points"),
    ("« très bien » said even over the sizes", "| 96.9 % | 92.5 % | 77.1 % |", "| 89.9 % | 89.9 % | 89.9 % |"),
]


@check("K11 SC-07: the README's widths, coverages and withheld shares are those of the data")
def k11(c: Ctx):
    if not c.real or HOLDOUT_REF != 2025:
        return True, "dated figures: read on the real data while 2025 is the hold-out"
    md, ref = (ROOT / "README.md").read_text(), ref_largeurs(c.data, ref_predictor(c.data)[0])
    bad = readme_sc07(md, ref)
    alive = [n for n, a, b in README_MUTANTS if md.count(a) != 1 or not readme_sc07(md.replace(a, b), ref)]
    return not bad and not alive, f"problems {bad[:4]}; widths {ref['largeurs']['all']}; {len(README_MUTANTS) - len(alive)}/{len(README_MUTANTS)} false READMEs caught{'; alive ' + str(alive) if alive else ''}"


@check("K9 the stability is measured on the zone the page shows (bac-général reading of stage 2)")
def k9(c: Ctx):
    con = duckdb.connect(str(c.db), read_only=True)
    types = [r[0] for r in con.execute("""SELECT r.spe_type_key FROM core.taxonomy_link l JOIN core.taxonomy_rule r USING (rule_id)
        WHERE l.session = (SELECT max(session) FROM core.formation_year) GROUP BY 1 ORDER BY count(*) DESC LIMIT 3""").fetchall()]
    latest = max(s for y in c.data.values() for s in y)
    by_cod = {y[latest]["cod"]: y for y in c.data.values() if latest in y}
    bad, n = [], 0
    for t in types:
        for m in ("sansmention", "b"):
            for x in J.stage2(con, "MATHS+SES", m, t)["formations"]:
                if x["zone"] not in C.ZONES_WITH_REPERE:
                    continue
                years = by_cod[x["cod_aff_form"]]
                # the rate the zone is read on: the pair line of the formation's own report when served (checked by ZP1), else official
                src = x.get("taux_zone_source")
                z = C.zone_of(years, sorted(years), m, src["taux"] if src else years[latest]["taux"])
                n += 1
                # owner, 2026-12-24: the page never calls a sécurité under the « solide » level sure
                if z is None or (z["zone"], z["uncertain"] or sous_solide(x)) != (x["zone"], x["uncertain"]):
                    bad.append((x["cod_aff_form"], m, x["zone"], z and z["zone"]))
    con.close()
    return n > 0 and not bad, f"{n} displayed zones re-read by the back-test classifier, {len(bad)} differ {bad[:3]}"


def recalibre(db: Path) -> Path:
    """A copy of the warehouse with its calibration tables rebuilt by the code (never written back)."""
    import atexit
    import shutil
    import tempfile
    d = Path(tempfile.mkdtemp())
    atexit.register(shutil.rmtree, d, ignore_errors=True)
    shutil.copy(db, d / "w.duckdb")
    con = duckdb.connect(str(d / "w.duckdb"))
    C.build_calibration(con)
    con.close()
    return d / "w.duckdb"


def run(db: Path, real: bool = False) -> list[dict]:
    c = Ctx(db, real)
    if real and c.forecast is not None and not c.forecast.cdf_stratum.dropna().str.contains(":").any():
        # a warehouse built before SC-07 (between the merge and the next data build): rebuild its calibration in a copy
        c = Ctx(recalibre(db), real)
    out = []
    for fn in CHECKS:
        try:
            ok, detail = fn(c)
        except Exception as exc:  # noqa: BLE001
            ok, detail = False, f"crash: {type(exc).__name__}: {exc}"
        out.append({"check": fn.check_name, "ok": bool(ok), "detail": detail})
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--db", type=Path, default=ROOT / "data" / "suptracker.duckdb")
    ap.add_argument("--real", action="store_true")
    a = ap.parse_args(argv)
    res = run(a.db, a.real)
    for r in res:
        print(("PASS " if r["ok"] else "FAIL ") + f"{r['check']}\n       {r['detail']}")
    bad = [r for r in res if not r["ok"]]
    print(f"\n{len(res) - len(bad)}/{len(res)} checks passed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
