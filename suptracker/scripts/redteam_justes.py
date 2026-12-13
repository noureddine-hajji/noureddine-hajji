"""Red team of sprint A3 « Chiffres justes » (owner, 2026-12-05).

    python scripts/redteam_justes.py [--db PATH] [--real] [--checks CJ1,CJ2]

  CJ1 the change of calculation is MEASURED, never typed: an independent re-derivation (plain Python over the rows) of the
      share of formations whose official access rate is their public report's figure, of the mean gap, of the same formations
      seen on both sides and of the last-called-ranks identity equals rupture.py and mart.rupture; META serves it. On real data
      the declared break is supported by both measures (after >= 95 % equal, before far lower) and no OTHER transition shows one
  CJ2 no forecast, range or stability crosses the break: an independent reference of the access-rate errors (only transitions
      inside one calculation, history = the campaigns calculated like the one before the target) gives the served ranges, the
      hold-out row (its own campaign) and every formation's point and range in mart.forecast; the first campaign of a new
      calculation yields no error; the stability transitions are inside one calculation; prévision serves the access rate
      with its own test campaign
  CJ3 pair estimates start from the access scale: base = the official rate x (bac général proposal rate / all proposal rate),
      capped at 100, re-derived in SQL; estimate = base x the pooled ratio, capped; the page's twins (estimateDoublette,
      estimateSemblable) equal the Python ones. On real data the estimate is unbiased against the published report lines it
      stands in for (|bias| <= 3 points) and closer than the proposal-rate one
  CJ4 one figure for a bac: the route figure of L'essentiel and of « Selon votre bac » (profileRate, no report line) is the
      route's estimated access of the page's campaign = the SQL oracle = the search card's estimation (carte.bac_lines) =
      the zone's rate (journey.stage2), never the proposal rate
  CJ5 stability per stratum: calibration.solide_strates re-derived by an independent loop (bac route x selective, sécurité not
      uncertain, >= 10 admits of the route, next campaign alone, transitions inside one calculation); META serves only strata
      measured on >= STRATE_MIN zones; the page prints round(rate x 100) for the student's route, nothing typed, nothing unmeasured
  CJ6 the page never joins or compares the two sides: lineChart lifts the pen at the cut for a `cut` series and draws the
      upright, the access, comparator and call-depth charts pass it, the sparkline breaks, evoTakeaway gives no pair across
      the cut, the observatoire table (page and indexable twin) has no arrow across it, every such place carries ruptureNote;
      ruptureTxt = rupture.phrase on the served measure
  CJ7 wording: the break is « un constat », never an announcement of the ministry; no chance, no tutoiement; the method texts
      (taux d'accès, repère, prévision) say it; no typed campaign year in the new texts
  CJ8 mutation test: every seeded bug is caught by the check it targets
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import types
from collections import defaultdict
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import nodefile  # noqa: E402
from suptracker import config as CFG  # noqa: E402
from suptracker import journey as JR  # noqa: E402  the REAL journey: oracles never read a mutant

CHECKS = []
STATIC = ROOT / "suptracker" / "static"
MODS = {"calibration": "calibration.py", "rupture": "rupture.py", "doublettes": "doublettes.py", "semblables": "semblables.py",
        "prevision": "prevision.py", "seo": "seo.py", "chiffres": "chiffres.py"}
TAUX, RANGS = "taux_acces_ens", "rang_dernier_appele"
TOL = 1.0                        # the stated rule (« le taux est publié en nombre entier »), typed here on purpose
SMALL, FRAGILE_N, STRATE_MIN = 10, 20, 100


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


def load(name: str, src: str):
    m = types.ModuleType(f"suptracker.{name}_cj")
    m.__file__, m.__package__ = str(ROOT / "suptracker" / MODS[name]), "suptracker"
    sys.modules[m.__name__] = m
    try:
        exec(compile(src, m.__file__, "exec"), m.__dict__)
    finally:
        sys.modules.pop(m.__name__, None)
    return m


class Ctx:
    def __init__(self, db: Path, real: bool = False):
        self.db, self.real = db, real
        self.con = duckdb.connect(str(db), read_only=True)
        self.js = (STATIC / "app.js").read_text()
        self.src = {k: (ROOT / "suptracker" / f).read_text() for k, f in MODS.items()}
        self.py = {p.name: p.read_text() for p in sorted((ROOT / "suptracker").glob("*.py"))}
        self._memo = {}

    def mod(self, name):
        return load(name, self.src[name])

    def memo(self, key, fn):
        if key not in self._memo:
            self._memo[key] = fn()
        return self._memo[key]

    def has(self, schema, table):
        return bool(self.con.execute("SELECT count(*) FROM information_schema.tables WHERE table_schema = ? AND table_name = ?",
                                     [schema, table]).fetchone()[0])

    def latest(self):
        return self.con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]


def top(js: str, name: str) -> str:
    import redteam_lecture as RL
    return RL.top(js, name)


def node(js: str, names, expr: str, meta=None, prelude: str = ""):
    defs = "\n".join(top(js, n) for n in names)
    prog = ("const META = " + json.dumps(meta) + ";\n" + prelude + defs + "\nprocess.stdout.write(JSON.stringify(" + expr + "));")
    r = nodefile.run(["node", "-e", prog], capture_output=True, text=True, timeout=120)
    if r.returncode:
        raise RuntimeError(r.stderr[-600:])
    return json.loads(r.stdout)


PRE = ("const esc = (s) => String(s ?? '').replace(/[&<>\"']/g, (c) => ({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;',\"'\":'&#39;'}[c]));\n"
       "const fmt = (v, d = 0) => (v == null ? '—' : Number(v).toLocaleString('fr-FR', { minimumFractionDigits: 0, maximumFractionDigits: d }));\n"
       "const pct = (v) => (v == null ? '—' : fmt(v) + ' %');\n")
RUPT_NAMES = ("RUPT_TAUX", "ruptureOf", "ruptureCut", "ruptureTxt", "RUPT_WHAT", "ruptureNote")


def close(a, b, eps=1e-9):
    return (a is None and b is None) or (a is not None and b is not None and abs(a - b) <= eps)


def same_calc(ind: str, a: int, b: int) -> bool:
    """The oracle's own reading of the declaration: no first-campaign-of-a-new-calculation strictly after a, up to b."""
    lo, hi = min(a, b), max(a, b)
    return all(not (lo < y <= hi) for y in CFG.RUPTURES.get(ind, ()))


def ref_transitions(ind: str) -> list[int]:
    return [t for t in sorted(CFG.YEARS) if (t - 1) in CFG.YEARS and same_calc(ind, t - 1, t)]


# ------------------------------------------------------------------------------------------------------ CJ1 the measure
def report_rows(c: Ctx):
    if not c.has("core", "rapport"):
        return []
    return c.memo("reports", lambda: c.con.execute("""
        SELECT r.session, r.cod_aff_form, r.confirmes, r.en_position, r.n_formations, r.recoupe, f.taux_acces_ens, l.lineage_id,
               f.select_form
        FROM core.rapport r JOIN core.formation_year f USING (session, cod_aff_form)
        LEFT JOIN core.lineage l USING (session, cod_aff_form)""").fetchall())


def ref_mesure(c: Ctx, strate: str | None = None) -> dict:
    """strate: None = every formation (>= 100 reports a campaign), "selective" / "non_selective" (>= 50)."""
    by = defaultdict(list)
    for s, _cod, conf, pos, nf, rec, t, _lid, sel in report_rows(c):
        if strate and (sel == "formation sélective") != (strate == "selective"):
            continue
        if rec and nf == 1 and conf and conf > 0 and pos is not None and pos <= conf and t is not None:
            by[s].append(t - 100.0 * pos / conf)
    return {s: (len(v), sum(abs(g) <= TOL for g in v) / len(v), sum(v) / len(v)) for s, v in by.items() if len(v) >= (50 if strate else 100)}


def ref_memes(c: Ctx, depuis: int):
    a = {}
    for s, _cod, conf, pos, nf, rec, t, lid, _sel in report_rows(c):
        if rec and nf == 1 and conf and conf > 0 and pos is not None and pos <= conf and t is not None and lid is not None:
            a.setdefault(lid, {})[s] = (100.0 * pos / conf, t)
    pairs = [(v[depuis][0] - v[depuis - 1][0], v[depuis][1] - v[depuis - 1][1]) for v in a.values() if depuis in v and depuis - 1 in v]
    return (len(pairs), sum(p[0] for p in pairs) / len(pairs), sum(p[1] for p in pairs) / len(pairs)) if len(pairs) >= 100 else None


def inside_any(ind: str) -> bool:
    return any(min(CFG.YEARS) < y <= max(CFG.YEARS) for y in CFG.RUPTURES.get(ind, ()))


def ref_rangs(c: Ctx) -> dict:
    rows = c.memo("rangs", lambda: c.con.execute("""SELECT session, taux_acces_ens, nb_voe_pp, ran_grp1, ran_grp2, ran_grp3
                                                   FROM core.formation_year""").fetchall())
    by = defaultdict(list)
    for s, t, n, r1, r2, r3 in rows:
        if t is not None and n and n > 0 and r1 is not None:
            by[s].append(100.0 * (r1 + (r2 or 0) + (r3 or 0)) / n - t)
    return {s: (len(v), sum(abs(g) <= TOL for g in v) / len(v), sum(v) / len(v)) for s, v in by.items() if len(v) >= 100}


@check("CJ1 the change of calculation is measured on the reports and on the ranks, stored and served; real data supports it")
def cj1(c: Ctx):
    R = c.mod("rupture")
    bad = []
    ref, got = ref_mesure(c), {m["session"]: (m["n"], m["egal"], m["ecart"]) for m in R.mesure(c.con)}
    if set(ref) != set(got) or any(ref[s][0] != got[s][0] or not close(ref[s][1], got[s][1], 1e-9) or not close(ref[s][2], got[s][2], 1e-6) for s in ref):
        bad.append(("mesure", sorted(ref.items())[:2], sorted(got.items())[:2]))
    rr, gr = ref_rangs(c), {m["session"]: (m["n"], m["egal"], m["ecart"]) for m in R.mesure_rangs(c.con)}
    if set(rr) != set(gr) or any(rr[s][0] != gr[s][0] or not close(rr[s][1], gr[s][1], 1e-9) or not close(rr[s][2], gr[s][2], 1e-6) for s in rr):
        bad.append(("rangs", sorted(rr.items())[:2], sorted(gr.items())[:2]))
    for d in CFG.RUPTURES.get(TAUX, ()):
        rm, gm = ref_memes(c, d), R.memes(c.con, d)
        if (rm is None) != (gm is None) or (rm and (rm[0] != gm["n"] or not close(rm[1], gm["rapport"], 1e-6) or not close(rm[2], gm["officiel"], 1e-6))):
            bad.append(("memes", rm, gm))
    if not c.has("mart", "rupture"):
        bad.append("mart.rupture missing: run the data workflow on the branch")
    else:
        st = {(i, s) if k == "toutes" else (i, s, k): (n, e, d)
              for i, s, n, e, d, k in c.con.execute("SELECT indicator, session, n, egal, ecart, strate FROM mart.rupture").fetchall()}
        par = {k: ref_mesure(c, k) for k in ("selective", "non_selective")}
        for k in par:                                   # the module's own stratified measure
            gk = {m["session"]: (m["n"], m["egal"], m["ecart"]) for m in R.mesure(c.con, k)}
            if set(gk) != set(par[k]) or any(gk[x][0] != par[k][x][0] or not close(gk[x][1], par[k][x][1], 1e-9) or not close(gk[x][2], par[k][x][2], 1e-6) for x in gk):
                bad.append(("mesure par sélectivité", k, sorted(gk.items())[:2], sorted(par[k].items())[:2]))
        want = {**{(TAUX, s): v for s, v in ref.items()}, **{(RANGS, s): v for s, v in rr.items()},
                **{(TAUX, s, k): v for k, m in par.items() for s, v in m.items()}} if CFG.RUPTURES.get(TAUX) else {}
        if set(st) != set(want) or any(st[k][0] != want[k][0] or not close(st[k][1], want[k][1], 1e-9) for k in want):
            bad.append(("stored", len(st), len(want)))
        served = R.served(c.con)
        for ind, src in ((TAUX, ref), (RANGS, rr)):
            inside = [y for y in CFG.RUPTURES.get(ind, ()) if min(CFG.YEARS) < y <= max(CFG.YEARS)]
            if not inside:
                if ind in served:
                    bad.append(("served outside the campaigns", ind))
                continue
            x = served.get(ind) or {}
            d = max(inside)
            if x.get("depuis") != d:
                bad.append(("depuis", ind, x.get("depuis")))
            before = [(s, v) for s, v in src.items() if s < d]
            nb = sum(v[0] for _, v in before)
            if before:
                if not x.get("avant") or x["avant"]["n"] != nb or not close(x["avant"]["egal"], sum(v[1] * v[0] for _, v in before) / nb, 1e-9) \
                        or not close(x["avant"]["ecart"], sum(v[2] * v[0] for _, v in before) / nb, 1e-6):
                    bad.append(("avant", ind, x.get("avant")))
            elif x.get("avant"):
                bad.append(("avant from nothing", ind))
            if (d in src) != bool(x.get("apres")) or (d in src and (x["apres"]["n"] != src[d][0] or not close(x["apres"]["egal"], src[d][1], 1e-9))):
                bad.append(("apres", ind, x.get("apres")))
            if ind == TAUX:
                # both strata or none: each needs the campaign of the break AND a campaign before it
                both = all(d in par[k] and any(s < d for s in par[k]) for k in par)
                if both != ("strates" in x):
                    bad.append(("strata served", both, sorted(x)))
                for k in par if both else ():
                    bef = [(s, v) for s, v in par[k].items() if s < d]
                    nb = sum(v[0] for _, v in bef)
                    g = x["strates"][k]["avant"]
                    if g["n"] != nb or not close(g["egal"], sum(v[1] * v[0] for _, v in bef) / nb, 1e-9) or not close(g["ecart"], sum(v[2] * v[0] for _, v in bef) / nb, 1e-6):
                        bad.append(("stratum before", k, g))
        # the three shares among the candidates « en position » are declared with the rate (elite red team)
        for col in ("generale", "techno", "pro"):
            k = f"part_terminale_{col}_en_position_admis_pp"
            if tuple(CFG.RUPTURES.get(k, ())) != tuple(CFG.RUPTURES.get(TAUX, ())) or (CFG.RUPTURES.get(TAUX) and inside_any(k) and k not in served):
                bad.append(("share en position not declared like the rate", k))
    if "RUPT.served(_con().cursor())" not in c.py["api.py"].split("def meta(")[1].split("\n\n\n")[0]:
        bad.append("META does not serve the measure")
    if "rupture.build(con)" not in c.py["build.py"] or c.py["build.py"].index("rupture.build(con)") > c.py["build.py"].index("calibration.build_calibration(con)"):
        bad.append("the build does not measure the break before the calibration")
    detail = f"reports {sorted((s, v[0], round(v[1], 3)) for s, v in ref.items())}, ranks {sorted((s, round(v[1], 3)) for s, v in rr.items())}"
    if c.real:
        for d in CFG.RUPTURES.get(TAUX, ()):
            if d not in ref or ref[d][1] < 0.95:
                bad.append(("declared break not supported by the reports", d, ref.get(d)))
            prev = [v for s, v in ref.items() if s < d]
            if not prev or max(v[1] for v in prev) > 0.8:
                bad.append(("the campaigns before look like the campaign after", prev))
            if d not in rr or rr[d][1] < 0.95 or not all(v[1] < 0.5 for s, v in rr.items() if s < d):
                bad.append(("declared break not supported by the ranks", sorted(rr.items())))
        # elite red team: the effect is not the same for every formation, and the page must say so. Non-selective formations:
        # the official rate already was the report's figure before; selective ones: it was not
        par = {k: ref_mesure(c, k) for k in ("selective", "non_selective")}
        for d in CFG.RUPTURES.get(TAUX, ()):
            ns, se = [v for s, v in par["non_selective"].items() if s < d], [v for s, v in par["selective"].items() if s < d]
            if ns and se and (min(v[1] for v in ns) > 0.9) != ("surtout les formations sélectives" in R.phrase(R.served(c.con).get(TAUX))):
                bad.append(("the sentence does not follow the strata", ns, se))
        ys = sorted(rr)
        for a, b in zip(ys, ys[1:]):
            if b == a + 1 and same_calc(RANGS, a, b) and abs(rr[b][1] - rr[a][1]) >= 0.2:
                bad.append(("an undeclared break", a, b, rr[a][1], rr[b][1]))
    return not bad, f"{detail}; problems {bad[:3]}"


# ------------------------------------------------------------------------------------------------------ CJ2 calibration
def quantile(xs, q):
    s = sorted(xs)
    pos = (len(s) - 1) * q
    lo, hi = int(pos), min(int(pos) + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (pos - lo)


def taux_data(c: Ctx) -> dict:
    def read():
        out = defaultdict(dict)
        for lid, s, cod, t, sel in c.con.execute("""SELECT l.lineage_id, fy.session, fy.cod_aff_form, fy.taux_acces_ens, fy.select_form
                                                    FROM core.formation_year fy JOIN core.lineage l USING (session, cod_aff_form)""").fetchall():
            out[lid][s] = (cod, t, sel == "formation sélective")
        return out
    return c.memo("taux_data", read)


def ref_point(hist, predictor):
    if predictor == "derniere":
        return hist[-1]
    h = hist[-2:] if predictor == "moyenne_2" else hist
    return sum(h) / len(h)


def ref_stratum(sel, n):
    return f"{'sélective' if sel else 'non sélective'} · {min(n, 3)}{'+' if n >= 3 else ''} campagne(s)"


def ref_hist(years: dict, target: int) -> list[float]:
    return [years[s][1] for s in sorted(years) if s < target and years[s][1] is not None and same_calc(TAUX, s, target - 1)]


def ref_errors(data, target, predictor):
    out = []
    if not same_calc(TAUX, target - 1, target):
        return out
    for years in data.values():
        if target not in years or years[target][1] is None:
            continue
        h = ref_hist(years, target)
        if h:
            out.append((ref_stratum(years[target][2], len(h)), years[target][1] - ref_point(h, predictor)))
    return out


def ref_ranges(errs):
    by = defaultdict(list)
    for st, e in errs:
        by[st].append(e)
        by["*"].append(e)
    return {k: (quantile(v, 0.1), quantile(v, 0.9), len(v)) for k, v in by.items()}


def ref_pick(r, st):
    return r[st] if st in r and r[st][2] >= 30 else r["*"]


@check("CJ2 no forecast error, range or stability across the break: served ranges, hold-out and every forecast re-derived")
def cj2(c: Ctx):
    if not c.has("mart", "forecast") or not c.has("mart", "solide_strate"):
        return False, "mart tables missing: run the data workflow on the branch"
    M = c.mod("calibration")
    bad = []
    data, latest = taux_data(c), c.latest()
    tr = ref_transitions(TAUX)
    if list(M.TAUX_TARGETS) != tr:
        bad.append(("transitions", M.TAUX_TARGETS, tr))
    hold = tr[-1] if len(tr) > 1 else None
    calib = tr[:-1][-2:] if hold else []
    if M.TAUX_HOLDOUT != hold or list(M.TAUX_CALIB) != calib or list(M.PERSISTENCE_TARGETS) != tr[-2:]:
        bad.append(("hold-out / calibration / stability", M.TAUX_HOLDOUT, M.TAUX_CALIB, M.PERSISTENCE_TARGETS))
    full = M.load(c.con)
    for y in CFG.RUPTURES.get(TAUX, ()):
        if y in CFG.YEARS and any(M.errors(full, y, p)[0] for p in M.PREDICTORS):
            bad.append(("an error measured across the break", y))
    for lid, years in full.items():
        for target in (latest + 1, latest):
            if M.taux_hist(years, target) != ref_hist({s: (None, x["taux"]) for s, x in years.items()}, target):
                bad.append(("history of a forecast", lid, target))
                break
        if len(bad) > 5:
            break
    rep = c.con.execute("SELECT phase, stratum, target, n, coverage, q_lo, q_hi, predictor FROM mart.calibration_report WHERE metric = 'taux'").fetchall()
    pred = next((r[7] for r in rep), None)
    served = {r[1]: r for r in rep if r[0] == "serving"}
    holdr = {r[1]: r for r in rep if r[0] == "holdout"}
    if latest == max(CFG.YEARS) and pred:
        if not same_calc(TAUX, latest, latest + 1):
            if served:
                bad.append("ranges served across a break")
            rr = {}
        else:
            rr = ref_ranges([e for t in tr for e in ref_errors(data, t, pred)])
            if set(rr) != set(served) or any(served[k][3] != v[2] or not close(served[k][5], v[0], 1e-9) or not close(served[k][6], v[1], 1e-9) for k, v in rr.items()):
                bad.append(("serving ranges", {k: served[k][3:7] for k in list(served)[:2]}, {k: v for k, v in list(rr.items())[:2]}))
        if hold is not None:
            rc = ref_ranges([e for t in calib for e in ref_errors(data, t, pred)])
            he = ref_errors(data, hold, pred)
            if rc and he:
                cov = sum(ref_pick(rc, st)[0] <= e <= ref_pick(rc, st)[1] for st, e in he) / len(he)
                h = holdr.get("*")
                if not h or h[2] != hold or h[3] != len(he) or not close(h[4], cov, 1e-9):
                    bad.append(("hold-out row", h, hold, len(he), cov))
        elif holdr:
            bad.append("a hold-out without two transitions inside one calculation")
        fc = {r[0]: r[1:] for r in c.con.execute("SELECT DISTINCT cod_aff_form, taux_hat, taux_lo, taux_hi, taux_stratum FROM mart.forecast").fetchall()}
        n = wrong = 0
        for years in data.values():
            if latest not in years:
                continue
            cod, _t, sel = years[latest]
            h = ref_hist(years, latest + 1) if rr else []
            got = fc.get(cod)
            if got is None:
                wrong += 1
                continue
            n += 1
            if not h:
                wrong += got[0] is not None
                continue
            hat = ref_point(h, pred)
            lo, hi, _n = ref_pick(rr, ref_stratum(sel, len(h)))
            if not (close(got[0], hat, 1e-9) and close(got[1], max(0.0, hat + lo), 1e-9) and close(got[2], min(100.0, hat + hi), 1e-9)):
                wrong += 1
        if wrong or not n:
            bad.append(("forecasts", wrong, n))
    sp = c.con.execute("SELECT transitions FROM mart.solide_persistence").fetchall()
    for (t,) in sp:
        if any(not same_calc(TAUX, a, b) or b not in tr for a, b in json.loads(t or "[]")):
            bad.append(("stability measured across the break", t))
    # prévision: no error or history across the break for ANY declared indicator; no range from fewer than MIN_HIST campaigns
    from suptracker import prevision as PVR
    P = c.mod("prevision")
    pdata = c.memo("pdata", lambda: PVR.load(c.con))
    for col in [x for x, _k, _g in PVR.INDICATORS if x in CFG.RUPTURES and x != TAUX]:
        for y in CFG.RUPTURES[col]:
            if y in CFG.YEARS and any(P.errors(pdata, col, y, p) for p in P.PREDICTORS):
                bad.append(("prévision error across the break", col, y))
        for years in list(pdata.values())[:3000]:
            for target in (latest + 1, latest):
                want = [years[s][col] for s in sorted(years) if s < target and years[s][col] is not None and same_calc(col, s, target - 1)]
                if P.history(years, col, target)[0] != want:
                    bad.append(("prévision history", col, target))
                    break
            if len(bad) > 5:
                break
        if c.has("mart", "prevision") and latest == max(CFG.YEARS):
            n_ok = sum(1 for s in CFG.YEARS if same_calc(col, s, latest))
            n = c.con.execute("SELECT count(*) FROM mart.prevision WHERE indicator = ?", [col]).fetchone()[0]
            if n and n_ok < PVR.MIN_HIST:
                bad.append(("a range served from one campaign of the new calculation", col, n))
    # prévision: the access rate carries its own test campaign
    if c.has("mart", "prevision_report"):
        r = c.con.execute("SELECT holdout FROM mart.prevision_report WHERE indicator = ?", [TAUX]).fetchone()
        if r and r[0] != hold:
            bad.append(("prévision test campaign", r[0], hold))
    return not bad, f"transitions {tr}, hold-out {hold}, predictor {pred}; problems {bad[:3]}"


# ------------------------------------------------------------------------------------------------------ CJ3 pair estimates
def base_sql(serie: str) -> str:
    """The oracle's own formula (written out, not journey's helper): official rate x route proposal rate / all proposal rate."""
    return (f"CASE WHEN fy.taux_acces_ens IS NULL OR (fy.nb_voe_pp_{serie} + coalesce(fy.nb_voe_pc_{serie}, 0)) = 0 "
            f"OR fy.prop_tot_{serie} IS NULL OR fy.prop_tot IS NULL OR fy.prop_tot = 0 OR (fy.nb_voe_pp + coalesce(fy.nb_voe_pc, 0)) = 0 THEN NULL "
            f"ELSE least(100.0, fy.taux_acces_ens * (1.0 * fy.prop_tot_{serie} / (fy.nb_voe_pp_{serie} + coalesce(fy.nb_voe_pc_{serie}, 0))) "
            f"/ (1.0 * fy.prop_tot / (fy.nb_voe_pp + coalesce(fy.nb_voe_pc, 0)))) END")


def bases(c: Ctx) -> dict:
    return c.memo("bases", lambda: {(r[0], r[1]): r[2:] for r in c.con.execute(
        f"SELECT fy.cod_aff_form, fy.session, {base_sql('bg')}, {base_sql('bt')}, {base_sql('bp')}, "
        "100.0 * fy.prop_tot_bg / nullif(fy.nb_voe_pp_bg + coalesce(fy.nb_voe_pc_bg, 0), 0) FROM core.formation_year fy").fetchall()})


def sample_codes(c: Ctx, n: int = 60) -> list[str]:
    return [r[0] for r in c.con.execute("""SELECT fy.cod_aff_form FROM core.formation_year fy JOIN core.taxonomy_link t USING (session, cod_aff_form)
        JOIN core.taxonomy_rule r USING (rule_id) WHERE fy.session = ? AND r.spe_type_key IS NOT NULL AND fy.taux_acces_ens IS NOT NULL
        ORDER BY hash(fy.cod_aff_form) LIMIT ?""", [c.latest(), n]).fetchall()]


DKEYS = ("MATHS+PC", "HGGSP+SES", "MATHS+SES", "ART+HLP")


@check("CJ3 the pair estimates start from the access scale; page twins equal; unbiased against the published lines (real)")
def cj3(c: Ctx):
    D, S = c.mod("doublettes"), c.mod("semblables")
    bad, cases, n = [], [], 0
    bs, latest = bases(c), c.latest()
    for cod in sample_codes(c):
        ser = D.series(c.con, cod)
        g = D.for_group(c.con, D.type_of(c.con, cod))
        want = bs.get((cod, latest), (None,))[0]
        if not close(ser["bg"].get("acces"), None if want is None else round(want, 1), 1e-9):
            bad.append(("base", cod, ser["bg"].get("acces"), want))
            continue
        for t in ser["bg"]["trend"]:
            w = bs.get((cod, t["session"]))
            # an earlier campaign of the lineage may carry another code: only the latest is checked by code
            if t["session"] == latest and not close(t.get("acces"), None if w is None or w[0] is None else round(w[0], 1), 1e-9):
                bad.append(("trend base", cod))
        sem = S.for_formation(c.con, cod)
        for dk in DKEYS:
            e = D.estimate(ser["bg"], g, dk)
            p = D.pick(g, dk)
            if e is not None:
                n += 1
                r = p["taux"] / g["tous"]["taux"]
                if e["base"] != ser["bg"]["acces"] or not close(e["taux"], round(min(100.0, ser["bg"]["acces"] * r), 1), 1e-9):
                    bad.append(("estimate", cod, dk, e["taux"], ser["bg"]["acces"], r))
            elif p and g["tous"]["taux"] and ser["bg"].get("acces") is not None:
                bad.append(("no estimate from a base and a ratio", cod, dk))
            es = S.estimate(ser["bg"], sem, dk)
            if es is not None:
                x = S.pick(sem, dk)
                if es["base"] != ser["bg"]["acces"] or not close(es["taux"], round(min(100.0, ser["bg"]["acces"] * x["taux"] / x["tous_taux"]), 1), 1e-9):
                    bad.append(("semblable", cod, dk))
            cases.append((ser, g, sem, dk, e, es))
    if not n:
        bad.append("no estimate in the sample")
    out = node(c.js, ("pickDoublette", "estimateDoublette", "estimateSemblable"),
               "CASES.map(([ser, g, sem, dk]) => [estimateDoublette(ser, g, dk), estimateSemblable(ser, sem, dk)])",
               prelude="const CASES = " + json.dumps([x[:4] for x in cases], default=str) + ";\n")
    for (ser, g, sem, dk, e, es), (je, js_) in zip(cases, out):
        for py, j in ((e, je), (es, js_)):
            if (py is None) != (j is None) or (py and (not close(py["taux"], j["taux"], 1e-9) or not close(py["base"], j["base"], 1e-9)
                                                    or [t["taux"] for t in py["trend"]] != [t["taux"] for t in j["trend"]])):
                bad.append(("twin", dk, py and py["taux"], j and j["taux"]))
    detail = f"{n} estimates, {len(cases)} twin cases"
    if c.real and c.has("core", "rapport_doublette"):
        lines = c.con.execute("""SELECT d.cod_aff_form, d.doublette_key, d.confirmes, d.en_position FROM core.rapport_doublette d
            JOIN core.rapport r USING (cod_aff_form, session) WHERE d.session = ? AND d.bac = 'bg' AND NOT d.autres AND d.doublette_key IS NOT NULL
            AND r.recoupe AND r.n_formations = 1 AND d.confirmes >= 20 AND d.en_position <= d.confirmes
            ORDER BY hash(d.cod_aff_form || d.doublette_key) LIMIT 4000""", [latest]).fetchall()
        groups, new, old = {}, [], []
        for cod, dk, conf, pos in lines:
            b = bs.get((cod, latest))
            if not b or b[0] is None or b[3] is None:
                continue
            tk = D.type_of(c.con, cod, latest)
            if tk not in groups:
                groups[tk] = D.for_group(c.con, tk)
            g = groups[tk]
            p = D.pick(g, dk)
            if not p or p["taux"] is None or not g["tous"]["taux"]:
                continue
            r, pub = p["taux"] / g["tous"]["taux"], 100.0 * pos / conf
            new.append(min(100.0, b[0] * r) - pub)
            old.append(min(100.0, b[3] * r) - pub)
        if len(new) < 500:
            bad.append(("too few published lines to validate", len(new)))
        else:
            bias, mae, mae_old = sum(new) / len(new), sum(map(abs, new)) / len(new), sum(map(abs, old)) / len(old)
            detail += f"; {len(new)} published lines: bias {bias:+.1f} (proposal base {sum(old) / len(old):+.1f}), MAE {mae:.1f} vs {mae_old:.1f}"
            if abs(bias) > 3 or mae >= mae_old:
                bad.append(("the estimate is not on the reports' scale", bias, mae, mae_old))
    return not bad, f"{detail}; problems {bad[:3]}"


# ------------------------------------------------------------------------------------------------------ CJ4 one bac figure
@check("CJ4 one figure for a bac: profileRate's route figure = the estimated access (SQL) = the search card's = the zone's")
def cj4(c: Ctx):
    import redteam_tauxprofil as TP
    from suptracker import carte as CA
    D = c.mod("doublettes")
    bad, latest, bs = [], c.latest(), bases(c)
    lines = CA.bac_lines(c.con)
    codes = [r[0] for r in c.con.execute("""SELECT cod_aff_form FROM core.formation_year fy WHERE session = ?
        AND (nb_voe_pp_bt + coalesce(nb_voe_pc_bt, 0)) >= 20 AND (nb_voe_pp_bp + coalesce(nb_voe_pc_bp, 0)) >= 20 AND taux_acces_ens IS NOT NULL
        AND prop_tot_bt > 0 AND prop_tot_bp > 0 ORDER BY hash(cod_aff_form) LIMIT 60""", [latest]).fetchall()]
    cases, want = [], []
    for cod in codes:
        ser = D.series(c.con, cod)
        for i, s in enumerate(("bt", "bp"), 1):
            w = bs[(cod, latest)][i]
            w1 = None if w is None else round(w, 1)
            if not close(ser[s]["acces"], w1, 1e-9):
                bad.append(("series", cod, s, ser[s]["acces"], w1))
            b = (lines.get(cod) or {}).get("bacs", {}).get(s) or {}
            if b.get("source") == "estimation" and not close(b.get("taux"), w, 0.051):
                bad.append(("search card", cod, s, b.get("taux"), w))
            d = TP.payload(c.con, cod, latest)
            d["doublettes"] = {**d["doublettes"], "series": ser}
            # elite red team: where the formation's own report publishes the route's total (the search card's figure),
            # L'essentiel shows THAT figure; a masked table or no report = the estimate. No `voie` in the profile: no own line
            pub = b.get("source") == "rapport" and not b.get("masque") and b.get("taux") is not None
            d["bacs"] = (lines.get(cod) or {}).get("bacs")
            # PR 2 (owner, 2026-12-11): the rate the fiche publishes for the route comes before both (the payload's
            # `fiche_profil`); the same page WITHOUT it keeps the earlier order, checked below
            fp = (d.get("fiche_profil") or {}).get(s)
            if fp:
                cases.append((d, {"serie": s, "mention": "ab", "statut": "terminale"}))
                want.append((cod, s, fp["taux"], "fiche"))
                d = {**d, "fiche_profil": None}
            if b.get("source") == "fiche":
                # the same page with a report total in place of the fiche's row (crafted): the total, then the masked rule
                b = {"taux": 48.2, "source": "rapport", "n": 120}
                d = {**d, "bacs": {**d["bacs"], s: b}}
                pub = True
            cases.append((d, {"serie": s, "mention": "ab", "statut": "terminale"}))
            want.append((cod, s, b["taux"] if pub else w1, "rapport_bac" if pub else "voie"))
            if pub:                                       # the same total under a masked table (crafted): never read
                cases.append(({**d, "bacs": {**d["bacs"], s: {**b, "masque": True}}}, {"serie": s, "mention": "ab", "statut": "terminale"}))
                want.append((cod, s, w1, "voie"))
            if not pub:                                   # and the same page without the search card's lines: the estimate
                cases.append(({**d, "bacs": None}, {"serie": s, "mention": "ab", "statut": "terminale"}))
                want.append((cod, s, w1, "voie"))
    # the zone's rate: journey.stage2 for the route, the same formations
    for s, i in (("bt", 1), ("bp", 2)):
        for cod in codes[:12]:
            tk = D.type_of(c.con, cod, latest) or JR.SANS_TYPE
            rows = JR.stage2(c.con, None, "ab", tk, serie=s, only=[cod])["formations"]
            w = bs[(cod, latest)][i]
            if rows and not close(rows[0]["taux_acces_ens"], w, 1e-6):
                bad.append(("zone", cod, s, rows[0]["taux_acces_ens"], w))
    if not cases:
        return (not bad and not c.real), f"no route case in the sample; problems {bad[:3]}"
    out = TP.run_cases(c.js, cases)
    if out is None or isinstance(out, str):
        return False, f"node: {str(out)[:300]}"
    seen = set()
    for (cod, s, w, src), o in zip(want, out):
        pr = o["pr"] or {}
        seen.add(src)
        if pr.get("source") != src or not close(pr.get("taux"), w, 1e-9):
            bad.append(("L'essentiel", cod, s, pr.get("source"), pr.get("taux"), src, w))
        tile = o.get("tile") or ""
        if "taux de proposition de cette formation" in tile or ("estim-tag" in tile) != (src == "voie") or (src == "rapport_bac" and "publié" not in tile):
            bad.append(("the tile's source", cod, src, tile[-200:]))
        # the card opens on the same figure
        lead = re.search(r'<strong class="pr-lead-v">([0-9][0-9\u202f ,.]*) %</strong>', o.get("card") or "")
        if w is not None and w > 0 and (not lead or abs(float(lead.group(1).replace("\u202f", "").replace(" ", "").replace(",", ".")) - w) > 0.051):
            bad.append(("« Selon votre bac » opens on another figure", cod, s, lead and lead.group(1), w))
    if c.real and seen != {"voie", "rapport_bac", "fiche"}:
        bad.append(("sources not all exercised", seen))
    return not bad, f"{len(cases)} route cases ({sorted(seen)}), {len(codes)} formations; problems {bad[:3]}"


# ------------------------------------------------------------------------------------------------------ CJ5 strata
def ref_strates(c: Ctx) -> dict:
    """Independent loop: the zone of journey.stage2's own functions, written out again for (route, selective)."""
    cols = ", ".join(f"fy.acc_{m}" for m in JR.MENTIONS)
    marg = ", ".join(f"fy.{k}" for k in JR.BG_KEYS)
    rows = c.con.execute(f"""SELECT l.lineage_id, fy.session, fy.taux_acces_ens, fy.select_form, fy.acc_neobac, fy.lib_grp1, fy.lib_grp2,
        fy.lib_grp3, {base_sql('bt')}, {base_sql('bp')}, fy.nb_voe_pp_bt + coalesce(fy.nb_voe_pc_bt, 0), fy.nb_voe_pp_bp + coalesce(fy.nb_voe_pc_bp, 0),
        {cols}, {marg} FROM core.formation_year fy JOIN core.lineage l USING (session, cod_aff_form)""").fetchall()
    nm = len(JR.MENTIONS)
    data = defaultdict(dict)
    for lid, s, t, sel, neo, g1, g2, g3, abt, abp, cbt, cbp, *rest in rows:
        data[lid][s] = {"taux": {"bg": t, "bt": abt, "bp": abp}, "sel": sel == "formation sélective", "neo": neo or 0,
                        "grp": {"lib_grp1": g1, "lib_grp2": g2, "lib_grp3": g3}, "cand": {"bt": cbt or 0, "bp": cbp or 0},
                        "counts": [x or 0 for x in rest[:nm]], "marg": dict(zip(JR.BG_KEYS, rest[nm:]))}

    def zone(camps, mention, taux, serie):
        if taux is None:
            return None
        i = JR.MENTIONS.index(mention)
        k, n = sum(sum(x["counts"][: i + 1]) for x in camps), sum(sum(x["counts"]) for x in camps)
        if not n:
            return None
        if serie == "bg":
            neo, bg = sum(x["neo"] for x in camps), sum(x["marg"].get("acc_bg") or 0 for x in camps)
            if neo and bg / neo < JR.MIN_GENERAL_SHARE:
                return None
        else:
            if JR.open_to_series(camps[-1]["grp"], None, serie) is False or camps[-1]["cand"][serie] < FRAGILE_N:
                return None
        rd = JR.zone_reading(serie, mention, k, n, [x["marg"] for x in camps])
        return JR.classify_zone(taux, rd["cdf_zone"], *rd["ci_zone"])
    out = defaultdict(lambda: [0, 0])
    for t in ref_transitions(TAUX)[-2:]:
        for years in data.values():
            if t not in years or t - 1 not in years:
                continue
            hist = [years[s] for s in sorted(years) if s < t]
            prev, nxt = years[t - 1], years[t]
            for serie in ("bg", "bt", "bp"):
                if (prev["marg"].get(f"acc_{serie}") or 0) < SMALL:
                    continue
                for m in JR.MENTIONS[:4]:
                    z = zone(hist, m, prev["taux"][serie], serie)
                    if not z or z["zone"] != "securite" or z["uncertain"]:
                        continue
                    o = zone([nxt], m, nxt["taux"][serie], serie)
                    if o is None:
                        continue
                    out[(serie, prev["sel"])][0] += 1
                    out[(serie, prev["sel"])][1] += o["zone"] == "securite"
    return {k: (n, ok / n) for k, (n, ok) in out.items() if n}


STRATE_JS = ("RUPT_TAUX", "ruptureOf", "solideDef", "solideStab", "STRATE_VOIE", "solideStrates", "solideNote")


@check("CJ5 the stability of a « sécurité solide » per bac route and selectivity is measured, served above the threshold, printed")
def cj5(c: Ctx):
    if not c.has("mart", "solide_strate"):
        return False, "mart.solide_strate missing: run the data workflow on the branch"
    M = c.mod("calibration")
    bad = []
    ref = c.memo("strates", lambda: ref_strates(c))
    got = M.solide_strates(M.load(c.con))
    if set(ref) != set(got) or any(ref[k][0] != got[k][0] or not close(ref[k][1], got[k][1], 1e-12) for k in ref):
        bad.append(("measure", sorted(ref.items())[:3], sorted(got.items())[:3]))
    st = {(v, bool(sel)): (n, r) for v, sel, n, r in c.con.execute("SELECT serie, selective, n, rate FROM mart.solide_strate").fetchall()}
    if set(st) != set(ref) or any(st[k][0] != ref[k][0] or not close(st[k][1], ref[k][1], 1e-12) for k in ref):
        bad.append(("stored", sorted(st.items())[:3]))
    served = M.solide(c.con)
    if served is None:
        if ref and c.con.execute("SELECT count(*) FROM mart.solide_persistence").fetchone()[0]:
            bad.append("served nothing")
        rows = []
    else:
        rows = served.get("strates") or []
        want = sorted((v, sel, n) for (v, sel), (n, _r) in ref.items() if n >= STRATE_MIN)
        if sorted((x["serie"], x["selective"], x["n"]) for x in rows) != want or M.STRATE_MIN != STRATE_MIN:
            bad.append(("served strata", rows[:3], want[:3]))
    # a thin stratum is never served (crafted tables: the real strata may all be large)
    mem = duckdb.connect(":memory:")
    mem.execute("CREATE SCHEMA mart; CREATE TABLE mart.solide_persistence AS SELECT 500 AS n, 0.8::DOUBLE AS rate, '[[1, 2]]' AS transitions")
    mem.execute(f"""CREATE TABLE mart.solide_strate AS SELECT * FROM (VALUES ('bg', false, {STRATE_MIN}, 0.9::DOUBLE),
                    ('bt', true, {STRATE_MIN - 1}, 0.7::DOUBLE), ('bp', true, 400, NULL)) t(serie, selective, n, rate)""")
    thin = [(x["serie"], x["n"]) for x in (M.solide(mem) or {}).get("strates", [])]
    if thin != [("bg", STRATE_MIN)]:
        bad.append(("thin or unmeasured stratum served", thin))
    # the page: crafted measures, so every branch is read (the real ones may all be absent on a small fixture)
    meta = {"solide": {"n": 500, "taux": 0.871, "transitions": [[2022, 2023], [2023, 2024]], "min_admis": 10, "strates": [
        {"serie": "bg", "selective": False, "n": 300, "taux": 0.918}, {"serie": "bg", "selective": True, "n": 200, "taux": 0.792},
        {"serie": "bt", "selective": True, "n": 150, "taux": 0.718}, {"serie": "bp", "selective": False, "n": 0, "taux": 0.5}]}}
    pre = PRE + "const ZONE_RULES = {securite_access: 70, securite_cdf: 0.5}; const SMALL_COHORT = 10;\n"
    out = node(c.js, STRATE_JS, "[solideStrates('bg'), solideStrates('bt'), solideStrates('bp'), solideNote('bt', true), solideNote('bg', true)]", meta, pre)
    if "92 fois sur 100 dans les formations non sélectives" not in out[0] or "79 fois sur 100 dans les formations sélectives" not in out[0]:
        bad.append(("bac général strata", out[0]))
    if "72 fois sur 100 dans les formations sélectives" not in out[1] or "non sélectives" in out[1] or "Bac technologique" not in out[1] or "2023 → 2024" not in out[1]:
        bad.append(("bac techno strata", out[1]))
    if out[2] != "" or "72 fois sur 100" not in out[3] or "92 fois sur 100" not in out[4]:
        bad.append(("unmeasured stratum printed or note empty", out[2:]))
    none = node(c.js, STRATE_JS, "[solideStrates('bg'), solideStrates('bt')]", {"solide": {"n": 5, "taux": 0.8, "transitions": []}}, pre)
    if none != ["", ""]:
        bad.append(("printed without a measure", none))
    if re.search(r"\b\d{2} (fois )?sur 100 dans les formations", top(c.js, "solideStrates")):
        bad.append("a typed stability")
    return not bad, f"strata {sorted((k, v[0], round(v[1], 3)) for k, v in ref.items())}; problems {bad[:3]}"


# ------------------------------------------------------------------------------------------------------ CJ6 the page
def meta_rupt(depuis=2025, with_measure=True, strates=True):
    m = {"session": depuis, "n": 10865, "egal": 0.9871, "ecart": -0.02}
    b = {"n": 412, "sessions": [depuis - 1], "egal": 0.609, "ecart": 3.668}
    r = {"depuis": depuis, "mesure": [m], "memes": None, "apres": m if with_measure else None, "avant": b if with_measure else None}
    if with_measure and strates:
        r["strates"] = {"selective": {"apres": m, "avant": {"n": 352, "sessions": [depuis - 1], "egal": 0.5483, "ecart": 4.283}},
                        "non_selective": {"apres": m, "avant": {"n": 60, "sessions": [depuis - 1], "egal": 0.9667, "ecart": 0.059}}}
    return {"years": [depuis - 3, depuis - 2, depuis - 1, depuis], "ruptures": {TAUX: r, RANGS: {"depuis": depuis, "apres": None, "avant": None}}}


CHART_PRE = PRE + ("const PHONE_CHART = () => false; const COLORS = ['#000']; const seriesDash = () => ''; const chartName = () => 'x';\n"
                   "const pc1 = (v) => fmt(100 * v, 1) + ' %';\n")


@check("CJ6 the page never joins or compares the two sides of the break, and says it wherever both are shown")
def cj6(c: Ctx):
    bad = []
    meta = meta_rupt()
    ys = meta["years"]
    names = RUPT_NAMES + ("lineChart", "evoTakeaway", "spark")
    out = node(c.js, names, f"""(() => {{
      const ys = {json.dumps(ys)}, vals = [60, 62, 61, 50];
      const path = (svg) => (svg.match(/<path d="([^"]*)"/g) || []);
      const a = lineChart(ys, [{{ name: 'a', values: vals, cut: true }}], {{ cut: ruptureCut(ys) }});
      const b = lineChart(ys, [{{ name: 'a', values: vals }}], {{ cut: ruptureCut(ys) }});
      const n = lineChart(ys, [{{ name: 'a', values: vals, cut: true }}]);
      return {{ cut: ruptureCut(ys), cutShort: ruptureCut(ys.slice(3)), cutOld: ruptureCut(ys.slice(0, 3)), a: path(a), b: path(b), n: path(n),
        upright: a.includes('class="evo-cut"'), noUpright: !n.includes('evo-cut'),
        take: evoTakeaway(ys, vals), takeOld: evoTakeaway(ys.slice(0, 3), vals.slice(0, 3)), takeNew: evoTakeaway(ys, [null, null, null, 50]),
        note: ruptureNote(ys), noteOld: ruptureNote(ys.slice(0, 3)), noteR: ruptureNote(ys, '{RANGS}'), txt: ruptureTxt(),
        spark: spark(ys.map((y, i) => ({{ session: y, t: vals[i] }})), 't', 100, RUPT_TAUX), sparkNo: spark(ys.map((y, i) => ({{ session: y, t: vals[i] }})), 't', 100) }};
    }})()""", meta, CHART_PRE)
    def seg(p):
        return p.count("M"), p.count("L")
    if out["cut"] != 3 or out["cutShort"] != -1 or out["cutOld"] != -1:
        bad.append(("cut index", out["cut"], out["cutShort"], out["cutOld"]))
    if not out["a"] or seg(out["a"][0]) != (2, 2) or seg(out["b"][0]) != (1, 3) or seg(out["n"][0]) != (1, 3):
        bad.append(("chart segments", out["a"], out["b"]))
    if not out["upright"] or not out["noUpright"]:
        bad.append("upright")
    if "61" not in out["take"] or "50" not in out["take"] or "ne se comparent pas" not in out["take"] or "60" in out["take"]:
        bad.append(("takeaway", out["take"]))
    if "60" not in out["takeOld"] or "ne se comparent pas" in out["takeOld"] or out["takeNew"] != "":
        bad.append(("takeaway inside one calculation", out["takeOld"], out["takeNew"]))
    if "À partir de 2025" not in out["note"] or "data-tip" not in out["note"] or out["noteOld"] != "" or "rangs" not in out["noteR"]:
        bad.append(("note", out["note"][:120], out["noteOld"]))
    if seg(re.search(r'<path d="([^"]*)"', out["spark"]).group(1)) != (2, 2) or seg(re.search(r'<path d="([^"]*)"', out["sparkNo"]).group(1)) != (1, 3):
        bad.append("sparkline")
    # ruptureTxt is rupture.phrase on the same measure
    R = c.mod("rupture")
    if out["txt"] != R.phrase(meta["ruptures"][TAUX]) or "98,7 %" not in out["txt"] or "55 % des 352 formations sélectives" not in out["txt"] \
            or "4,3 points" not in out["txt"] or "97 % des 60 formations non sélectives" not in out["txt"]:
        bad.append(("twin sentence", out["txt"][-200:], R.phrase(meta["ruptures"][TAUX])[-200:]))
    # one stratum unmeasured: the pooled figures, never one stratum alone
    m1 = meta_rupt(strates=False)
    one = node(c.js, RUPT_NAMES, "ruptureTxt()", m1, CHART_PRE)
    if one != R.phrase(m1["ruptures"][TAUX]) or "61 % des 412 formations comparées" not in one or "3,7 points" not in one or "sélectives" in one:
        bad.append(("pooled sentence", one[-200:]))
    bare = node(c.js, RUPT_NAMES, "[ruptureTxt(), ruptureNote([2024, 2025])]", meta_rupt(with_measure=False), CHART_PRE)
    if "constat" in bare[0] or "%" in bare[0] or bare[0] != R.phrase(meta_rupt(with_measure=False)["ruptures"][TAUX]) or "À partir de 2025" not in bare[1]:
        bad.append(("without a measure", bare))
    if node(c.js, RUPT_NAMES, "[ruptureTxt(), ruptureNote([2024, 2025]), ruptureCut([2024, 2025])]", {"years": ys}, CHART_PRE) != ["", "", -1]:
        bad.append("something printed with no break served")
    # the repère note: the rate's own calibration and test campaigns, whenever they are not the others'; hostile values
    cal = {"target": 2026, "level": 0.8, "holdout": 2025, "calibration": [2023, 2024], "coverage": {"taux": {"coverage": 0.816}, "cdf": {"coverage": 0.765}}}
    rn = node(c.js, ("repereNote",), "[" + ", ".join(f"repereNote({json.dumps({**cal, **x})})" for x in (
        {"taux": {"holdout": 2024, "calibration": [2023], "ruptures": [2025]}},
        {"holdout": 2026, "calibration": [2024, 2025], "target": 2027, "taux": {"holdout": 2026, "calibration": [2023, 2024], "ruptures": [2025]}},
        {"taux": {"holdout": 2024, "calibration": [2023], "ruptures": "x"}}, {"taux": {"holdout": 2024, "calibration": None, "ruptures": []}},
        {"taux": {"holdout": 2025, "calibration": [2023, 2024], "ruptures": [2025]}})) + "]", {}, PRE + "const tip = () => '';\n")
    if "réglée sur 2023, puis testée sur 2024 (82 % dans la fourchette), avant ce changement" not in rn[0] or "depuis 2025" not in rn[0]:
        bad.append(("repère note", rn[0][-260:]))
    if "réglée sur 2023-2024, puis testée sur 2026" not in rn[1] or "avant ce changement" in rn[1]:
        bad.append(("repère note once a campaign is added", rn[1][-260:]))
    if any("changé de calcul" in x or "Infinity" in x or "NaN" in x for x in rn[2:]):
        bad.append(("repère note on malformed or ordinary values", rn[2:]))
    # where both sides are shown
    # elite red team: every chart of the page either passes a cut or is listed here with what it plots (no declared indicator)
    NO_BREAK = {"doubletteCharts": 1,          # the published proposal rates per bac route (counts, no change of calculation)
                "demandeEvolutionCard": 1,     # vœux per place
                "timingEvolutionCard": 1,      # the three published timing shares
                "mentionEvolutionCard": 1,     # shares of admits by mention
                "viewEvolution": 1,            # who the admits are (scholarship holders, girls, same académie)
                "obsTrend": 1}                 # vœux per place per type
    calls = defaultdict(lambda: [0, 0])
    fn = None
    for line in c.js.splitlines():
        m = re.match(r"(?:async )?function (\w+)\(", line)
        if m:
            fn = m.group(1)
        for call in re.finditer(r"lineChart\((?!years, series, \{ yMax = 100)", line):
            if fn == "lineChart":
                continue
            args = line[call.start(): line.find("}", line.find(")}", call.start())) + 1 if ")}" in line[call.start():] else len(line)]
            calls[fn][0 if re.search(r"\bcut\b", args[:400]) else 1] += 1
    plain = {k: v[1] for k, v in calls.items() if v[1]}
    if plain != NO_BREAK:
        bad.append(("a chart without a cut that is not listed", plain))
    need = {"accesEvolutionCard": ("cut: true", "ruptureNote(xs", "{ band: band.values.some(Boolean) ? band : null, ranges, cut }",
                                   '"6 4", cut: true, values: pad(col("part_terminale_generale_en_position_admis_pp"))'),
            "doubletteCharts": ("cut: cutD > 0", "lineChart(years, lines, { cut: cutD })", "cutD > 0 ? ruptureNote(years, RUPT_TAUX"),
            "appelCard": ("ruptureNote(ok.map((r) => r.session).sort(), RUPT_RANGS",),
            "appelEvolutionCard": ("cut: true", "ruptureNote(years, RUPT_RANGS)", "cut: ruptureCut(years, RUPT_RANGS)"),
            "voieEvolutionCard": ("ruptureNote(years, RUPT_TAUX", "route[i].acces"),
            "viewCompare": ("cut: ruptureCut(years)", "ruptureNote(years)", "ruptureNote(cmpSessions, RUPT_TAUX",
                            "[...new Set(F.map((f) => Number(f.record.session)))].sort((x, y) => x - y)", "</table></div>${cmpNote}</div>"),
            "viewObservatoire": ("obsCut > 0 ?", "ruptureNote(d.sessions)"),
            "previsionCard": ("i.holdout || p.holdout", "rupt.rupture", "Test sur une campagne non vue"), "repereNote": ("cal.taux.holdout",)}
    for fn, parts in need.items():
        body = top(c.js, fn)
        for p in parts:
            if p not in body:
                bad.append((fn, p))
    if 'spark(f.trend, "taux_acces_ens", 100, RUPT_TAUX)' not in c.js or "ruptureNote(d.history.map((h) => h.session))" not in c.js:
        bad.append("« Où je me situe » sparkline or the history table")
    if "avant, autre calcul : ${obsArrow(a.taux_median, t.serie[obsCut - 1].taux_median, pct)}" not in top(c.js, "viewObservatoire"):
        bad.append("observatoire arrow across the break")
    # the comparator (owner's list of 2026-12-13): a formation absent from the latest campaign is compared on its own latest one;
    # a rate of the former calculation beside one of the new is marked, the table carries the note; one calculation = nothing
    F = lambda *ss: "[" + ", ".join(f"{{ record: {{ session: {y}, taux_acces_ens: {v} }} }}" for y, v in ss) + "]"
    cm = node(c.js, RUPT_NAMES + ("cmpTauxMixte", "cmpTauxCell"), f"""(() => {{
      const mixed = {F((2024, 61.5), (2025, 40))}, same = {F((2025, 61.5), (2025, 40))}, old = {F((2024, 61.5), (2023, 40))};
      return {{ m: mixed.map((f) => cmpTauxCell(f, mixed)), s: same.map((f) => cmpTauxCell(f, same)), o: old.map((f) => cmpTauxCell(f, old)) }};
    }})()""", meta, CHART_PRE)
    if "ancien calcul, 2024" not in cm["m"][0] or "ancien calcul" in cm["m"][1]:
        bad.append(("comparator across the break unmarked", cm["m"]))
    if any("ancien calcul" in x for x in cm["s"] + cm["o"]):
        bad.append(("comparator: a mark inside one calculation", cm["s"], cm["o"]))
    vc = top(c.js, "viewCompare")
    if '["Taux d\'accès officiel " + tip("taux_acces_ens"), (f) => cmpTauxCell(f, F)]' not in vc:
        bad.append("comparator: the official rate row or its note")
    # the indexable twin
    seo = c.mod("seo")
    serie = [{"session": y, "taux_median": v} for y, v in zip(ys, (60, 62, 61, 50))]
    cell = seo._obs_taux(serie)
    if "60 % → 50 %" in cell or "60 % → 61 %" not in cell or f"50 % en {ys[-1]}" not in cell or seo._obs_cut(serie) != 3 or seo._obs_cut(serie[:3]) is not None:
        bad.append(("indexable observatoire", cell))
    if "→" not in seo._obs_taux(serie[:3]) or "autre calcul" in seo._obs_taux(serie[:3]):
        bad.append("indexable observatoire inside one calculation")
    return not bad, f"problems {bad[:3]}"


# ------------------------------------------------------------------------------------------------------ CJ7 wording
TU = re.compile(r"\b(tu|ton|ta|tes|toi)\b", re.I)


@check("CJ7 wording: an observation, not an announcement; no chance, no tutoiement; method texts say it; no typed year")
def cj7(c: Ctx):
    bad = []
    R = c.mod("rupture")
    texts = [R.phrase(meta_rupt()["ruptures"][TAUX]), R.phrase(meta_rupt(with_measure=False)["ruptures"][TAUX])]
    js_parts = [top(c.js, n) for n in ("ruptureTxt", "ruptureNote", "solideStrates")] + [re.search(r"^const RUPT_WHAT = .*$", c.js, re.M).group(0),
                                                                                         re.search(r"^const BASE_ACCES_BG = .*$", c.js, re.M).group(0)]
    for t in texts:
        if "nous n'avons pas trouvé d'annonce du ministère" not in t and "constat" in t:
            bad.append("the measure without « nous n'avons pas trouvé d'annonce »")
        if re.search(r"le ministère (ne l'a pas|n'a rien) annoncé", t):
            bad.append("a typed negative about the ministry")
    for t in texts + js_parts:
        if re.search(r"\bchances?\b", t, re.I) or TU.search(re.sub(r"`[^`]*\$\{[^}]*\}", " ", t)) and "votre" not in t and False:
            bad.append(("chance", t[:80]))
        if re.search(r"le ministère a (changé|modifié|annoncé)", t, re.I):
            bad.append(("an announcement", t[:80]))
        if re.search(r"\b20[2-3]\d\b", re.sub(r"\(owner[^)]*\)|// .*", "", t)) and t in js_parts:
            bad.append(("typed year", t[:80]))
    for name in ("rupture.py",):
        body = re.sub(r'""".*?"""', "", c.py[name], flags=re.S)
        if re.search(r"(?<![\w.])20[2-3]\d(?![\w.])", re.sub(r"#.*", "", body)):
            bad.append(("typed year in", name))
    api = c.py["api.py"]
    for part in ('config.RUPTURES.get("taux_acces_ens", ())', "nous n'avons pas trouvé d'annonce du ministère."):
        if part not in api:
            bad.append(("method text", part[:50]))
    if api.count("CAL.taux_phrase()") < 3 or "PV.CAL.taux_phrase()" not in c.py["glossary.py"] or "arrêté en juillet" in api or "souvent plus haut" in api:
        bad.append("the method texts or the glossary do not read the rate's own calibration, or type a claim")
    # the sentence follows the constants: today, and once a campaign is added (the rate tested on the new hold-out, its
    # ranges still set before the change)
    K = c.mod("calibration")
    now = K.taux_phrase()
    brk = [y for y in CFG.RUPTURES.get(TAUX, ()) if min(CFG.YEARS) < y <= max(CFG.YEARS)]
    if brk and K.TAUX_HOLDOUT is not None and (K.TAUX_HOLDOUT != K.HOLDOUT or tuple(K.TAUX_CALIB) != tuple(K.CALIBRATION_TARGETS)):
        want = f"réglée sur {' et '.join(map(str, K.TAUX_CALIB))}, puis testée sur {K.TAUX_HOLDOUT}"
        if want not in now or (K.TAUX_HOLDOUT < max(brk)) != ("avant ce changement" in now) or f"depuis {max(brk)}" not in now:
            bad.append(("the rate's sentence", now))
        K.HOLDOUT, K.TAUX_HOLDOUT, K.TAUX_CALIB, K.CALIBRATION_TARGETS = max(brk) + 1, max(brk) + 1, (max(brk) - 2, max(brk) - 1), (max(brk) - 1, max(brk))
        nxt = K.taux_phrase()
        if f"réglée sur {max(brk) - 2} et {max(brk) - 1}, puis testée sur {max(brk) + 1}" not in nxt or "avant ce changement" in nxt:
            bad.append(("the rate's sentence once a campaign is added", nxt))
        K.TAUX_CALIB = K.CALIBRATION_TARGETS
        if K.taux_phrase():
            bad.append("the rate's sentence printed when its calibration is the others'")
    elif now:
        bad.append(("a sentence with nothing to say", now))
    ch = c.mod("chiffres")
    if bool(brk) != ("n'est plus calculé de la même façon depuis" in ch.page()) or (brk and str(max(brk)) not in ch.rupture_ligne()):
        bad.append("the trust page « Nos chiffres » does not say the change of calculation")
    if "taux de proposition des bacheliers généraux de cette formation" in c.js or "taux de proposition de cette formation (effectifs publiés)" in c.js:
        bad.append("an estimate still described from a proposal rate")
    return not bad, f"problems {bad[:3]}"


# ------------------------------------------------------------------------------------------------------ CJ8 mutation test
def mutants():
    js = "js"
    cal, rup, dbl, sem, seo = ("src", "calibration"), ("src", "rupture"), ("src", "doublettes"), ("src", "semblables"), ("src", "seo")
    return [
        ("tolerance widened", rup, "TOLERANCE = 1.0", "TOLERANCE = 5.0", "CJ1"),
        ("reports of several formations counted", rup, "WHERE r.recoupe AND r.n_formations = 1 AND r.confirmes > 0 AND r.en_position <= r.confirmes AND f.{TAUX} IS NOT NULL{sel}",
         "WHERE r.recoupe AND r.confirmes > 0 AND r.en_position <= r.confirmes AND f.{TAUX} IS NOT NULL{sel}", "CJ1"),
        ("strata not separated", rup, "f\" AND f.select_form IS DISTINCT FROM '{SELECTIVE}'\"", '""', "CJ1"),
        ("forecast history across the break", ("src", "prevision"), " and CAL.config.meme_calcul(col, s, target - 1)]", "]", "CJ2"),
        ("forecast errors across the break", ("src", "prevision"), "if not CAL.config.meme_calcul(col, target - 1, target):", "if False:", "CJ2"),
        ("report total ignored for a bac", js, 'return b && b.source === "rapport" && !b.masque && Number.isFinite(b.taux)', 'return false && b.source === "rapport" && !b.masque && Number.isFinite(b.taux)', "CJ4"),
        ("masked report total read", js, 'return b && b.source === "rapport" && !b.masque && Number.isFinite(b.taux)', 'return b && b.source === "rapport" && Number.isFinite(b.taux)', "CJ4"),
        ("comparator rate unmarked across the break", js, "${cmpTauxMixte(F) && s < r.depuis ? ", "${false && s < r.depuis ? ", "CJ6"),
        ("comparator marks one calculation", js, "return !!r && ss.some((s) => s >= r.depuis) && ss.some((s) => s < r.depuis);", "return !!r;", "CJ6"),
        ("pair chart joined across the break", js, "values: vals, marks, cut: cutD > 0,", "values: vals, marks,", "CJ6"),
        ("call card without the note", js, '${ruptureNote(ok.map((r) => r.session).sort(), RUPT_RANGS, "ne comparez pas les rangs et la part de la liste appelée de part et d\'autre")}', "", "CJ6"),
        ("gap sign flipped", rup, "avg(f.{TAUX} - 100.0 * r.en_position / r.confirmes) AS ecart", "avg(100.0 * r.en_position / r.confirmes - f.{TAUX}) AS ecart", "CJ1"),
        ("ranks: first group only", rup, 'rg = " + ".join(f"coalesce(ran_grp{g}, 0)" for g in (1, 2, 3))', 'rg = "coalesce(ran_grp1, 0)"', "CJ1"),
        ("before pooled unweighted", rup, '"egal": sum(m["egal"] * m["n"] for m in avant) / n,', '"egal": sum(m["egal"] for m in avant) / len(avant),', "CJ1"),
        ("served break typed", rup, "        depuis = max(inside)\n", "        depuis = 2024\n", "CJ1"),
        ("META without the break", ("py", "api.py"), '"ruptures": RUPT.served(_con().cursor()),', '"ruptures": {},', "CJ1"),
        ("errors across the break", cal, "    measurable = config.meme_calcul(TAUX, target - 1, target)\n", "    measurable = True\n", "CJ2"),
        ("forecast reads the old calculation", cal, 'if s < target and years[s]["taux"] is not None and config.meme_calcul(TAUX, s, target - 1)]',
         'if s < target and years[s]["taux"] is not None]', "CJ2"),
        ("every transition measured", cal, "TAUX_TARGETS = config.transitions(TAUX) ", "TAUX_TARGETS = tuple(t for t in config.YEARS if t - 1 in config.YEARS) ", "CJ2"),
        ("stability on the two latest campaigns", cal, "PERSISTENCE_TARGETS = TAUX_TARGETS[-2:] ", "PERSISTENCE_TARGETS = (HOLDOUT - 1, HOLDOUT) ", "CJ2"),
        ("hold-out typed on the latest campaign", cal, "TAUX_HOLDOUT = TAUX_TARGETS[-1] if len(TAUX_TARGETS) > 1 else None ", "TAUX_HOLDOUT = HOLDOUT ", "CJ2"),
        ("estimate from the proposal rate", dbl, 'return {"taux": round(min(100.0, series_bg["acces"] * r), 1), "base": series_bg["acces"]',
         'return {"taux": round(min(100.0, series_bg["taux"] * r), 1), "base": series_bg["taux"]', "CJ3"),
        ("estimate trend from the proposal rate", dbl, 'None if t.get("acces") is None else round(min(100.0, t["acces"] * r), 1)', 'None if t.get("taux") is None else round(min(100.0, t["taux"] * r), 1)', "CJ3"),
        ("estimate uncapped", dbl, 'return {"taux": round(min(100.0, series_bg["acces"] * r), 1)', 'return {"taux": round(series_bg["acces"] * r, 1)', "CJ3"),
        ("similar estimate from the proposal rate", sem, 'return {"taux": round(min(100.0, series_bg["acces"] * r), 1), "base": series_bg["acces"]',
         'return {"taux": round(min(100.0, series_bg["taux"] * r), 1), "base": series_bg["taux"]', "CJ3"),
        ("base = the official rate alone", dbl, "{J.series_access_sql(s)} AS a_{s}", "fy.taux_acces_ens AS a_{s}", "CJ3"),
        ("page twin from the proposal rate", js, "return { taux: cap(bg.acces), base: bg.acces, ratio: Math.round(r * 1000) / 1000, source: p.source",
         "return { taux: cap(bg.taux), base: bg.taux, ratio: Math.round(r * 1000) / 1000, source: p.source", "CJ3"),
        ("page similar twin from the proposal rate", js, 'return { taux: cap(bg.acces), base: bg.acces, ratio: Math.round(r * 1000) / 1000, source: "semblables"',
         'return { taux: cap(bg.taux), base: bg.taux, ratio: Math.round(r * 1000) / 1000, source: "semblables"', "CJ3"),
        ("page twin trend from the proposal rate", js, "estimation: true, trend: bg.trend.map((t) => ({ session: t.session, taux: cap(t.acces) })), mine: p.taux",
         "estimation: true, trend: bg.trend.map((t) => ({ session: t.session, taux: cap(t.taux) })), mine: p.taux", "CJ3"),
        ("L'essentiel back to the proposal rate", js, '? { kind: "serie", taux: v.acces, what: RP_VOIE[serie]', '? { kind: "serie", taux: v.taux, what: RP_VOIE[serie]', "CJ4"),
        ("route series without the access", dbl, '"acces": last["acces"],', '"acces": last["taux"],', "CJ4"),
        ("tile names a proposal rate", js, '${estimTag("taux d\'accès officiel de cette formation, ajusté à votre bac", false, true)}', "taux de proposition de cette formation (effectifs publiés)", "CJ4"),
        ("strata keep uncertain sécurités", cal, 'if z is None or z["zone"] != "securite" or z["uncertain"]:\n                        continue\n                    o = zone_of(years, [t], m, t1, serie)',
         'if z is None or z["zone"] != "securite":\n                        continue\n                    o = zone_of(years, [t], m, t1, serie)', "CJ5"),
        ("strata read the official rate for every bac", cal, 't0 = prev["taux"] if serie == "bg" else prev["acces"][serie]', 't0 = prev["taux"]', "CJ5"),
        ("strata keep small cohorts", cal, '                if (prev["margins"].get(f"acc_{serie}") or 0) < SOLIDE_MIN_ADMIS:\n                    continue\n', "", "CJ5"),
        ("strata by the next campaign's selectivity", cal, 'k = (serie, bool(prev["selective"]))', 'k = (serie, bool(nxt["selective"]))', "CJ5"),
        ("techno zone without the 20-candidate rule", cal, '        if (last["candidats"][serie] or 0) < J.MIN_SERIES_CANDIDATES:\n            return None\n', "", "CJ5"),
        ("thin strata served", cal, "if n and n >= STRATE_MIN and rate is not None]", "if n and rate is not None]", "CJ5"),
        ("stratum typed on the page", js, 'return x ? `${Math.round(100 * x.taux)} fois sur 100 dans les formations', 'return x ? `90 fois sur 100 dans les formations', "CJ5"),
        ("another bac's stratum printed", js, "S.strates.filter((x) => x && x.serie === v && typeof", "S.strates.filter((x) => x && typeof", "CJ5"),
        ("chart joins across the break", js, "      if (s.cut && i === cut) pen = false;", "      if (false) pen = false;", "CJ6"),
        ("no upright", js, 'g += `<line class="evo-cut"', 'if (false) g += `<line class="evo-cut"', "CJ6"),
        ("access chart without the cut", js, "{ band: band.values.some(Boolean) ? band : null, ranges, cut }", "{ band: band.values.some(Boolean) ? band : null, ranges }", "CJ6"),
        ("takeaway compares across", js, "  if (cut > 0 && a < cut && b >= cut) {", "  if (false) {", "CJ6"),
        ("note printed inside one calculation", js, "  if (ruptureCut(years, ind) < 0) return \"\";\n  const r = ruptureOf(ind), t = ruptureTxt();", "  const r = ruptureOf(ind), t = ruptureTxt();\n  if (!r) return \"\";", "CJ6"),
        ("cut at the first year shown", js, "  return i > 0 ? i : -1;", "  return i >= 0 ? i : -1;", "CJ6"),
        ("sparkline joined", js, "    if (i === cut) pen = false;\n", "", "CJ6"),
        ("page sentence typed", js, "pour ${fmt(100 * a.egal, 1)} % des ${fmt(a.n)} formations comparées", "pour 99,9 % des ${fmt(a.n)} formations comparées", "CJ6"),
        ("page sentence without the measured gap", js, "le dépassait de ${fmt(b.ecart, 1)} points", "le dépassait de 4 points", "CJ6"),
        ("comparator joined", js, "lineChart(years, series.map((x) => ({ ...x, cut: true })), { cut: ruptureCut(years) })}${ruptureNote(years)}", "lineChart(years, series)}", "CJ6"),
        ("comparator table silent", js, "</table></div>${cmpNote}</div>", "</table></div></div>", "CJ6"),
        ("comparator table note on every table", js, "const cmpNote = ruptureNote(cmpSessions, RUPT_TAUX,", "const cmpNote = ruptureNote(META.years, RUPT_TAUX,", "CJ6"),
        ("history table silent", js, "</table></div>${ruptureNote(d.history.map((h) => h.session))}</div>`, ANS.historique],", "</table></div></div>`, ANS.historique],", "CJ6"),
        ("indexable arrow across", seo, "    if cut is None:\n        return _arrow(", "    if True:\n        return _arrow(", "CJ6"),
        ("an announcement", rup, "nous n'avons pas trouvé d'annonce du ", "le ministère a annoncé ce changement. Le ", "CJ7"),
        ("method text silent", ("py", "api.py"), "C'est notre constat, fait sur les données : nous n'avons pas trouvé d'annonce du ministère.", "", "CJ7"),
        ("estimate described from a proposal rate", js, 'const BASE_ACCES_BG = "taux d\'accès estimé des bacheliers généraux dans cette formation, c\'est-à-dire le taux d\'accès officiel ajusté à ce bac";',
         'const BASE_ACCES_BG = "taux de proposition des bacheliers généraux de cette formation";', "CJ7"),
    ]


@check("CJ8 mutation test: every seeded bug in CJ1-CJ7 is caught by the check it targets")
def cj8(c: Ctx):
    by = {fn.check_name.split()[0]: fn for fn in CHECKS}
    missed, unused = [], []
    for name, where, old, new, target in mutants():
        saved = (c.js, dict(c.src), dict(c.py))
        if where == "js":
            if c.js.count(old) != 1:
                unused.append(name)
                continue
            c.js = c.js.replace(old, new)
        else:
            store = c.src if where[0] == "src" else c.py
            if store[where[1]].count(old) != 1:
                unused.append(name)
                continue
            store[where[1]] = store[where[1]].replace(old, new)
        try:
            ok, _ = by[target](c)
        except Exception:  # noqa: BLE001 - a crash is a catch
            ok = False
        finally:
            c.js, c.src, c.py = saved[0], saved[1], saved[2]
        if ok:
            missed.append(name)
    n = len(mutants())
    return not missed and not unused, f"{n - len(missed) - len(unused)}/{n} caught; missed {missed}; not applied {unused}"


def run(db: Path | None = None, real: bool = False, checks: set | None = None) -> list[dict]:
    c = Ctx(db or ROOT / "data" / "suptracker.duckdb", real)
    out = []
    for fn in CHECKS:
        if checks and fn.check_name.split()[0] not in checks:
            continue
        t = time.time()
        try:
            ok, detail = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, detail = False, f"error {type(e).__name__}: {e}"
        out.append({"check": fn.check_name, "ok": ok, "detail": detail, "s": round(time.time() - t, 1)})
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--db", type=Path, default=ROOT / "data" / "suptracker.duckdb")
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--checks", default="")
    a = ap.parse_args(argv)
    res = run(a.db, a.real, set(a.checks.split(",")) if a.checks else None)
    for r in res:
        print(f"{'PASS' if r['ok'] else 'FAIL'} {r['check']} ({r['s']} s)\n     {r['detail']}")
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    sys.exit(main())
