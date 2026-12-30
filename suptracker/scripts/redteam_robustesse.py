"""Red team, robustesse 2035 per job (owner's PRD, 2026-11-16): an ESTIMATION of the model on each job page.

  RB1 Cedefop: an INDEPENDENT reading of the zip (own code) gives, per ISCO 2-digit group, the French positions to fill 2024-2035
      with the owner's break rule (EU-27 growth when the 2020-2021 jump > 25 % or the gap with the EU-27 growth > 30 points;
      replacement always French); the module's reading equals it on a fixture zip and on the real one.
  RB2 Anthropic Economic Index: augmentation share = augmentation / (augmentation + automation) of the O*NET occupations linked
      to the ISCO code, else the mean of their SOC major groups, flagged; re-derived independently (fixture and real zip).
  RB3 per job: an independent implementation of the PRD formulas (weighted exposure and augmentation, IA, fixed bounds, demand
      0.5/0.3/0.2, R = (0.35 IA + 0.25 Dem) / 0.6, three scenarios, median, min, max, badge > 15, confidence = the lowest of four
      components, levels, « données insuffisantes » below 0.4 or without the three scenarios) equals the module on crafted jobs.
  RB4 PRD invariants: exposure is not replacement (same exposure, more augmentation = a better IA score); S1 never above S2 on
      IA; fixed bounds (a job's normalised terms do not depend on the others); reachability never enters (the module reads no
      Parcoursup admission field); missing terms lower the coverage, never a typed fallback value.
  RB5 page (node): robustesseCard / robustesseTile escape every stored string, say « estimation », the median and the range,
      the confidence and its four components, the sources and the model version; « données insuffisantes » with no number;
      vouvoiement, no alarming word, never a chance or a promise.
  RB6 plumbing: build (beside the warehouse), API, the job page (tile + card first in « Avenir du métier »), source register
      (Cedefop and AEI en ligne), README, CLAUDE.md, tests and durations.
  RB7 real (--real): the stored tables equal the independent readings, 80 jobs re-derived from metiers.detail, coverage printed;
      stability of the order of the scored jobs when the two weights move by 10 points (Spearman, measured, printed).
  RB8 mutation test.
  RB9 OECD (owner, 2026-11-17): an independent reading of the workbook (Data and « +1 cognitive » Scenario sheets, reversed
      normalised gap 1 - total / 23), averaged over the O*NET occupations linked to each ISCO code; RANKS (ties averaged, 0-1)
      among the codes with both the OIT and the OECD measure; the job's rank gap lowers the agreement beyond 15 points (floor 0.5,
      never hides a score alone); S1's exposure x the OECD scenario ratio, else x 1.25; the OECD never enters the exposure.
  RB11 repère (owner, 2026-11-17): the scores form a tight bell, so the page leads with the job's place among the SCORED jobs
      (top / bottom 20 % of the medians, cut points re-derived independently) and three plain facts; the score is only in
      « Détail du calcul »; no repère without a score.
  RB12 AEI usage (owner, 2026-11-17): the share of the Claude.ai conversations per detailed O*NET occupation (« pct », global, May
      2026, level 0 only), the MEAN over the occupations linked to each ISCO code, ranks (ties averaged) among the codes with the OIT
      score; the rank gap lowers the agreement like the OECD one (> 15 points, floor 0.5); never in the exposure, the score or the
      scenarios; the card line in « Détail du calcul »; the real Spearman OIT / usage printed.
  RB13 LIFT (owner, 2026-11-28): an own reading of the pack's raw files (recognised by their exact columns, the derived tables
      never read as the raw ones): each ROME sheet's centile, each sheet's main profession(s), its CDI hiring series (PCS 2003 code,
      then its PCS 2020 codes, directly or through the grouped row), the latest month by age; the RANKS of the OIT exposure and of
      the LIFT centile among the jobs having both; the gap lowers the agreement like the OECD one (> 15 points, floor 0.5) and the
      confidence is recomputed; score, scenarios and components never move; the youth fact before « Détail du calcul » (a range
      when several professions, the caveat), the LIFT line and its limits inside it, escaped; the method page's studies (dated,
      https only, escaped) and its three controls. Real: every youth trend equals the pack's own derived table; stored ranks
      re-derived; Spearman OIT / LIFT printed.
  RB14 LIFT against hiring (owner, 2026-11-29): per Insee profession, the OIT exposure, the LIFT centile and their mix against
      young people's CDI hiring (and young minus 30-49), recomputed by an own implementation on crafted professions (ties, shared
      sheets, a grouped row, a missing series); none under 20 professions; the resampled interval fixed by its seed; the method
      page prints the stored figures and its sentences follow them (three scenarios), escaped; real: stored = recomputed.
  RB15 why no level (owner, 2026-11-29): an own reading of each job's reason (no AI exposure, no demand source, the two demand
      sources disagree, else the lowest component), a text for every key of both modules, sentences under 30 words, escaped,
      an unknown key keeps « données insuffisantes » alone; real: every unscored job has its reason, none for a scored one.
  RB10 ESCO (owner, 2026-11-17): the green-skill share per ISCO-08 4-digit group is re-derived as the mean of ESCO's own
      occupation rows (fixture and real zip; the occupations' shares re-counted from their skills are printed as a diagnostic);
      per job the title-weighted mean, beside the national median; a CONTROL only: score, scenarios and confidence are the same
      with or without it; the card says it does not enter the score.
"""
from __future__ import annotations

import argparse
import copy
import io
import json
import random
import re
import shutil
import statistics
import sys
import tempfile
import time
import types
import zipfile
from pathlib import Path
import os as _os_nf, sys as _sys_nf  # noqa: E401,E402  lot 1, PR 9: Node programs through a file (nodefile.py)
_sys_nf.path.insert(0, _os_nf.path.dirname(_os_nf.path.abspath(__file__)))
import apitext  # noqa: E402  (sprint 8.3: the server, whole)
import nodefile  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import memoire  # noqa: E402  (A5.3: CLAUDE.md + .claude/rules)
CHECKS = []
HOSTILE = "<img src=x onerror=alert(1)>"


MANQUE_NAMES = ("ROB_MANQUE", "robManque", "robManqueHtml")             # owner, 2026-11-29: why a job or a formation has no level
# PR R1 (owner, 2026-12-01): a job is read on five levels among the jobs, the central scenario first (option B)
ECH_NAMES = ("ECH_KEYS", "echelleJauge", "ECHELLE_M", "ROB_SI", "metierNiveau", "ROB_ARB_SRC", "robArbitrage")


def esc_html(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


def load(path: Path, name: str, src: str):
    m = types.ModuleType(name)
    m.__file__, m.__package__ = str(path), "suptracker"
    exec(compile(src, str(path), "exec"), m.__dict__)
    return m


class Ctx:
    def __init__(self, db: Path | None = None, real: bool = False):
        self.db = db if db and db.exists() else None
        self.real = real
        self.src = {"rob": (ROOT / "suptracker" / "robustesse.py").read_text(),
                    "mr": (ROOT / "suptracker" / "methode_robustesse.py").read_text()}
        self.js = (ROOT / "suptracker" / "static" / "app.js").read_text()

    def R(self):
        import suptracker  # noqa: F401
        return load(ROOT / "suptracker" / "robustesse.py", "suptracker.robustesse_rt", self.src["rob"])


# ------------------------------------------------------------------------------------------------------------- fixtures
YEARS = list(range(2015, 2036))


def series(start, g2021=0.0, slope=0.0):
    """Employment by year: flat, a jump in 2021, then a linear trend."""
    out, v = {}, start
    for y in YEARS:
        if y == 2021:
            v = v * (1 + g2021)
        elif y > 2021:
            v = v * (1 + slope)
        out[y] = round(v)
    return out


FIX_EMP = {  # (country, isco2) -> series
    ("France", "21"): series(1000, 0.05, 0.02), ("EU27", "21"): series(20000, 0.02, 0.015),     # no break: French growth
    ("France", "13"): series(900, -0.35, 0.06), ("EU27", "13"): series(15000, -0.05, 0.02),     # 2021 jump: EU growth
    ("France", "12"): series(600, -0.09, -0.06), ("EU27", "12"): series(12000, 0.03, -0.005),   # gap > 30 points: EU growth
    ("France", "Total"): series(10000), ("EU27", "Total"): series(200000),
}
FIX_REP = {("France", k): {y: 30 for y in YEARS} for k in ("21", "13", "12", "Total")}


def fixture_cedefop(path: Path):
    import openpyxl

    def book(rows):
        wb = openpyxl.Workbook()
        wb.active.title = "Info_sheet"
        ws = wb.create_sheet("Data")
        ws.append(["Country", "Occupation", "isco_2d_code", *YEARS])
        for (c, k), v in rows.items():
            ws.append([c, f"occ {k}", int(k) if k.isdigit() else k, *[v[y] for y in YEARS]])
        buf = io.BytesIO()
        wb.save(buf)
        return buf.getvalue()
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("Employment_occupation_detail.xlsx", book(FIX_EMP))
        z.writestr("Replacement_demand_occupation_detail.xlsx", book(FIX_REP))


FIX_AEI = [  # geo, category, level, month, metric, value, node id
    ("GLOBAL", "soc_occupation", "0", "2026-05-01", "collaboration_bucket_augmentation_pct", "30", "15-1252.00"),   # buckets do
    ("GLOBAL", "soc_occupation", "0", "2026-05-01", "collaboration_bucket_automation_pct", "20", "15-1252.00"),     # not sum to 100
    ("GLOBAL", "soc_occupation", "0", "2026-05-01", "collaboration_bucket_augmentation_pct", "10", "15-1253.00"),
    ("GLOBAL", "soc_occupation", "0", "2026-05-01", "collaboration_bucket_automation_pct", "40", "15-1253.00"),
    ("GLOBAL", "soc_occupation", "1", "2026-05-01", "collaboration_bucket_augmentation_pct", "45", "43"),
    ("GLOBAL", "soc_occupation", "1", "2026-05-01", "collaboration_bucket_automation_pct", "55", "43"),
    ("FRA", "soc_occupation", "0", "2026-05-01", "collaboration_bucket_augmentation_pct", "99", "43-9061.00"),   # not global
    ("GLOBAL", "soc_occupation", "0", "2026-04-01", "collaboration_bucket_augmentation_pct", "99", "43-9061.00"),  # April
    # observed usage (owner, 2026-11-17): share of the conversations, detailed occupations only
    ("GLOBAL", "soc_occupation", "0", "2026-05-01", "pct", "0.40", "15-1252.00"),
    ("GLOBAL", "soc_occupation", "0", "2026-05-01", "pct", "0.20", "15-1253.00"),
    ("GLOBAL", "soc_occupation", "0", "2026-05-01", "pct", "0.10", "43-9061.00"),
    ("GLOBAL", "soc_occupation", "0", "2026-05-01", "pct", "0.00", "11-1011.00"),
    ("GLOBAL", "soc_occupation", "0", "2026-05-01", "pct", "0.00", "29-1141.00"),
    ("GLOBAL", "soc_occupation", "0", "2026-05-01", "pct", "0.05", "99-9999.00"),  # 9999: a share, no OIT score, no rank
    ("GLOBAL", "soc_occupation", "1", "2026-05-01", "pct", "9.0", "43"),           # a major group's share: another scale
    ("FRA", "soc_occupation", "0", "2026-05-01", "pct", "5.0", "11-1011.00"),      # not global
    ("GLOBAL", "soc_occupation", "0", "2026-04-01", "pct", "5.0", "29-1141.00"),  # April
]
FIX_LINKS = [("15-1252.00", "2512"), ("15-1253.00", "2512"), ("43-9061.00", "4110"), ("99-9999.00", "9999")]


def fixture_aei(path: Path):
    head = "date_start,date_end,geo_id,geo_level,category_name,hierarchy_level,metric_id,value,node_name,node_external_id\n"
    body = "".join(f"{m},x,{g},global,{c},{lv},{k},{v},n,{node}\n" for g, c, lv, m, k, v, node in FIX_AEI)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("aei_claude_ai_2026-06-26.csv", head + body)


# ------------------------------------------------------------------------------------------------------------ oracles
def oracle_cedefop(path: Path) -> dict:
    import openpyxl
    with zipfile.ZipFile(path) as z:
        def rows(name):
            ws = openpyxl.load_workbook(io.BytesIO(z.read(name)), read_only=True)["Data"]
            it = list(ws.iter_rows(values_only=True))
            years = it[0][3:]
            return {(r[0], str(r[2])): dict(zip(years, r[3:])) for r in it[1:]}
        e, r = rows("Employment_occupation_detail.xlsx"), rows("Replacement_demand_occupation_detail.xlsx")
    out = {}
    for (country, k), v in e.items():
        if country != "France" or not k.isdigit() or not v[2023]:
            continue
        fr = v[2035] / v[2023] - 1
        eu_s = e[("EU27", k)]
        eu = eu_s[2035] / eu_s[2023] - 1
        jumped = abs(v[2021] / v[2020] - 1) > 0.25
        g = eu if (jumped or abs(fr - eu) > 0.30) else fr
        rep = sum(r[("France", k)][y] for y in range(2024, 2036)) / v[2023]
        out[k] = (g + rep, "UE27" if g is eu and (jumped or abs(fr - eu) > 0.30) else "France")
    return out


def oracle_aug(aei_rows: list, links: list) -> dict:
    vals = {}
    for g, c, lv, m, k, v, node in aei_rows:
        if g == "GLOBAL" and c == "soc_occupation" and m == "2026-05-01":
            vals.setdefault(node, {})[k] = float(v)
    share = {n: d["collaboration_bucket_augmentation_pct"] / (d["collaboration_bucket_augmentation_pct"]
             + d["collaboration_bucket_automation_pct"]) for n, d in vals.items()
             if "collaboration_bucket_augmentation_pct" in d and "collaboration_bucket_automation_pct" in d}
    by = {}
    for onet, isco in links:
        by.setdefault(isco, []).append(onet)
    out = {}
    for isco, onets in by.items():
        det = [share[o] for o in onets if o in share]
        if det:
            out[isco] = (sum(det) / len(det), "detail")
        else:
            maj = [share[m] for m in {o[:2] for o in onets} if m in share]
            if maj:
                out[isco] = (sum(maj) / len(maj), "grand_groupe")
    return out


def oracle_usage(aei_rows: list, links: list, ilo: dict) -> dict:
    share = {node: float(v) for g, c, lv, m, k, v, node in aei_rows
             if g == "GLOBAL" and c == "soc_occupation" and lv == "0" and m == "2026-05-01" and k == "pct"}
    by = {}
    for onet, isco in links:
        by.setdefault(isco, set()).add(onet)
    out = {i: {"usage": statistics.fmean([share[o] for o in os if o in share])} for i, os in by.items() if any(o in share for o in os)}
    both = [i for i in out if ilo.get(i) is not None]

    def rk(vals):
        return {i: (sum(vals[j] < vals[i] for j in both) + (sum(vals[j] == vals[i] for j in both) - 1) / 2) / (len(both) - 1)
                for i in both}
    a, b = rk(ilo), rk({i: out[i]["usage"] for i in both})
    for i in both:
        out[i]["rang_oit"], out[i]["rang_usage"] = a[i], b[i]
    return out


def oracle_job(d: dict, aug: dict, ced: dict, oecd: dict | None = None, usage: dict | None = None,
               arbitre: str | None = None) -> dict:
    """The PRD's formulas, written again (with the owner's OECD and AEI usage rules, 2026-11-17). `arbitre` = the source the
    Dares arbitration kept (owner, 2026-12-09): the other one leaves the demand (Métiers 2030's low-carbon variant too) and the
    demand agreement is 0.4."""
    oecd, usage = oecd or {}, usage or {}
    codes = [c for c in ((d.get("ia") or {}).get("isco") or []) if re.fullmatch(r"\d{4}", c.get("code") or "")]
    W = sum(c.get("n_intitules") or 1 for c in codes)
    def mean(pairs):
        s = sum(w for _, w in pairs)
        return sum(v * w for v, w in pairs) / s if s else None
    exp = mean([(c["score"], (c.get("n_intitules") or 1) / W) for c in codes if c.get("score") is not None])
    au = mean([(aug[c["code"]][0], (c.get("n_intitules") or 1) / W) for c in codes if c["code"] in aug])
    cr = mean([(ced[c["code"][:2]], (c.get("n_intitules") or 1) / W) for c in codes if c["code"][:2] in ced])
    ratio = mean([(oecd[c["code"]]["ratio"], (c.get("n_intitules") or 1) / W) for c in codes
                  if c["code"] in oecd and oecd[c["code"]].get("ratio") is not None])
    rk = [(oecd[c["code"]], (c.get("n_intitules") or 1) / W) for c in codes if oecd.get(c["code"], {}).get("rang_oit") is not None]
    gap = abs(mean([(o["rang_oit"], w) for o, w in rk]) - mean([(o["rang_oecd"], w) for o, w in rk])) if rk else None
    ru = [(usage[c["code"]], (c.get("n_intitules") or 1) / W) for c in codes if usage.get(c["code"], {}).get("rang_oit") is not None]
    gap_u = abs(mean([(o["rang_oit"], w) for o, w in ru]) - mean([(o["rang_usage"], w) for o, w in ru])) if ru else None
    clip = lambda x, lo, hi: None if x is None else min(100, max(0, (x - lo) / (hi - lo) * 100))  # noqa: E731
    fam = [f["milliers"] for f in (d.get("emploi2030") or []) if not f.get("absent") and (f.get("milliers") or {}).get("emploi_2019")]
    m = statistics.fmean([x["postes"] / x["emploi_2019"] for x in fam]) if fam else None
    m3 = statistics.fmean([(x["postes"] + x["deseq_bas_carbone"] - x["deseq_ref"]) / x["emploi_2019"] for x in fam]) if fam else None
    bf = [f for f in ((d.get("bmo") or {}).get("familles") or []) if not f.get("absent") and f.get("projets")]
    t = sum(f["part_difficile"] * f["projets"] for f in bf) / sum(f["projets"] for f in bf) if bf else None
    C, M, M3, T = clip(cr, -0.1, 0.9), clip(m, 0, 0.6), clip(m3, 0, 0.6), clip(t, 0, 1)
    agree_c, agree_m = C, M
    if arbitre == "cedefop":
        M = M3 = None
    elif arbitre == "m2030":
        C = None
    def dem(mm):
        p = [(v, w) for v, w in ((C, 0.5), (mm, 0.3), (T, 0.2)) if v is not None]
        return mean(p) if p else None
    def ia(e, a):
        return 100 * (1 - e * (1 - a))
    sc = {}
    if exp is not None and au is not None and dem(M) is not None:
        sc = {"S1": (0.35 * ia(min(1, exp * (1.25 if ratio is None else ratio)), au * 0.8) + 0.25 * dem(M)) / 0.6,
              "S2": (0.35 * ia(exp, au) + 0.25 * dem(M)) / 0.6,
              "S3": (0.35 * ia(exp, au) + 0.25 * dem(M3)) / 0.6}
    acc = (0.4 if arbitre else 1 - abs(agree_c - agree_m) / 50 if agree_c is not None and agree_m is not None else 0.5)
    acc = max(0.0, acc)
    for g in (gap, gap_u):
        if g is not None:
            acc = min(acc, 1.0 if g <= 0.15 else max(0.5, 1 - (g - 0.15)))
    return {"exp": exp, "aug": au, "scen": {k: round(v, 1) for k, v in sc.items()}, "C": C, "M": M, "T": T,
            "accord": acc, "gap": gap}


def fixture_oecd(path: Path, rows: list):
    """rows = (O*NET code, baseline total gap, scenario total gap or None): the workbook's layout (3 heading rows + a units row)."""
    import openpyxl
    wb = openpyxl.Workbook()
    wb.active.title = "README"
    for name, i in (("Data", 1), ("Scenario", 2)):
        ws = wb.create_sheet(name)
        ws.append(["OCCUPATION IDENTIFIERS", None, "AI CAPABILITY GAP INDEX", None])
        ws.append(["Occupation Code (O*NET-SOC Code)", "Occupation Title", "AI Capability Gap Index (Reversed, norm.)", "Total"])
        ws.append(["OCC_Code", "OCC_Title", "AI Capability Gap Index_Rev. norm.", "AI Capability Gap Index_Total"])
        ws.append(["—", "—", "Numeric 0-1 (higher = more exposed)", "Numeric >0"])
        for r in rows:
            if r[i] is not None:
                ws.append([r[0], "t", 1 - r[i] / 23, r[i]])
        ws.append(["Note: a footer line", None, None, None])
    wb.save(path)


def oracle_oecd(path: Path, links: list, ilo: dict) -> dict:
    """Own reading: the total gap column -> 1 - total / 23 (the codebook's definition), mean per ISCO code, ranks with ties."""
    import openpyxl
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)

    def read(name):
        out = {}
        for r in wb[name].iter_rows(values_only=True):
            if r and isinstance(r[0], str) and re.fullmatch(r"\d\d-\d{4}\.\d\d", r[0]) and isinstance(r[3], (int, float)):
                out[r[0]] = 1 - r[3] / 23
        return out
    base, scen = read("Data"), read("Scenario")
    by = {}
    for onet, isco in links:
        by.setdefault(isco, set()).add(onet)
    out = {}
    for isco, onets in by.items():
        b = [base[o] for o in onets if o in base]
        if not b:
            continue
        sc = [scen[o] for o in onets if o in base and o in scen]
        o = {"oecd": sum(b) / len(b), "ratio": None}
        if len(sc) == len(b) and o["oecd"] > 0:
            o["ratio"] = (sum(sc) / len(sc)) / o["oecd"]
        out[isco] = o
    both = [k for k in out if k in ilo]

    def rank(vals):
        r = {}
        for k in both:
            below = sum(1 for j in both if vals[j] < vals[k])
            equal = sum(1 for j in both if vals[j] == vals[k])
            r[k] = (below + (equal - 1) / 2) / (len(both) - 1) if len(both) > 1 else 0.5
        return r
    ri, ro = rank(ilo), rank({k: out[k]["oecd"] for k in both})
    for k in both:
        out[k]["rang_oit"], out[k]["rang_oecd"] = ri[k], ro[k]
    return out


# --------------------------------------------------------------------------------------------------------------- checks
@check("RB1 Cedefop: an independent reading with the owner's 2021-break rule equals the module (fixture and real zip)")
def rb1(c: Ctx):
    R = c.R()
    tmp = Path(tempfile.mkdtemp())
    try:
        fixture_cedefop(tmp / "c.zip")
        got = R.read_cedefop(tmp / "c.zip")
        exp = oracle_cedefop(tmp / "c.zip")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    bad = [k for k in exp if k not in got or abs(got[k]["postes"] - exp[k][0]) > 1e-9 or got[k]["source_croissance"] != exp[k][1]]
    if {k: v[1] for k, v in exp.items()} != {"21": "France", "13": "UE27", "12": "UE27"}:
        bad.append(f"fixture rule {exp}")
    if "Total" in got:
        bad.append("the Total row is a group")
    real = ROOT / "data" / "sources" / R.CEDEFOP_ZIP
    n_eu = None
    if c.real and real.exists():
        g2, e2 = R.read_cedefop(real), oracle_cedefop(real)
        bad += [f"real {k}" for k in e2 if k not in g2 or abs(g2[k]["postes"] - e2[k][0]) > 1e-9 or g2[k]["source_croissance"] != e2[k][1]]
        n_eu = sum(1 for v in e2.values() if v[1] == "UE27")
    return not bad, f"differences {bad[:4]}; real groups with the EU-27 growth: {n_eu}"


@check("RB2 AEI: augmentation / (augmentation + automation), linked O*NET occupations, else SOC major groups (flagged)")
def rb2(c: Ctx):
    R = c.R()
    import duckdb
    tmp = Path(tempfile.mkdtemp())
    try:
        fixture_aei(tmp / "a.zip")
        aei = R.read_aei(tmp / "a.zip")
        con = duckdb.connect()
        con.execute("CREATE SCHEMA core")
        con.execute("CREATE TABLE core.ia_theta_lien (onet VARCHAR, soc2018 VARCHAR, soc2010 VARCHAR, isco VARCHAR)")
        con.executemany("INSERT INTO core.ia_theta_lien VALUES (?, '', '', ?)", FIX_LINKS)
        got = R.isco_aug(con, aei)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    exp = oracle_aug(FIX_AEI, FIX_LINKS)
    bad = [k for k in set(exp) | set(got) if k not in got or k not in exp or abs(got[k][0] - exp[k][0]) > 1e-9 or got[k][2] != exp[k][1]]
    if not (abs(got["2512"][0] - 0.4) < 1e-9 and got["4110"][2] == "grand_groupe" and "9999" not in got):
        bad.append(f"fixture values {got}")
    return not bad, f"differences {bad[:4]}"


def crafted():
    """Crafted jobs: weights, missing parts, BMO and Métiers 2030 families, a low-carbon variant."""
    fam = lambda e, p, ref, low: {"absent": False, "milliers": {"emploi_2019": e, "postes": p, "deseq_ref": ref, "deseq_bas_carbone": low}}  # noqa: E731
    bmo = lambda *rows: {"familles": [{"absent": False, "projets": p, "part_difficile": d} for p, d in rows]}  # noqa: E731
    return {
        "full": {"ia": {"isco": [{"code": "2512", "n_intitules": 3, "score": 0.6, "origine": ["onisep"]},
                                 {"code": "1330", "n_intitules": 1, "score": 0.4, "origine": ["nom"]}]},
                 "emploi2030": [fam(100, 40, -5, -2), fam(50, 10, 1, 1)], "bmo": bmo((1000, 0.5), (500, 0.2))},
        "no_aug": {"ia": {"isco": [{"code": "9999", "n_intitules": 2, "score": 0.3, "origine": ["onisep"]}]},
                   "emploi2030": [fam(100, 30, 0, 0)], "bmo": bmo((100, 0.4))},
        "no_demand": {"ia": {"isco": [{"code": "2512", "n_intitules": 1, "score": 0.5, "origine": ["onisep"]}]},
                      "emploi2030": [], "bmo": None},
        # the two demand sources disagree completely: confidence 0, no score
        "disagree": {"ia": {"isco": [{"code": "2512", "n_intitules": 1, "score": 0.5, "origine": ["onisep"]}]},
                     "emploi2030": [fam(100, 0, 0, 0)], "bmo": None},
        # a strong AI scenario and a strong low-carbon effect: the scenarios spread by more than 15 points
        "spread": {"ia": {"isco": [{"code": "3333", "n_intitules": 1, "score": 0.8, "origine": ["onisep"]}]},
                   "emploi2030": [fam(100, 10, 0, 50)], "bmo": None},
        "partial_demand": {"ia": {"isco": [{"code": "2512", "n_intitules": 1, "score": 0.5, "origine": ["onisep"]}]},
                           "emploi2030": [{"absent": True}], "bmo": bmo((10, 0.9))},
    }


AUG = {"2512": (0.4, 2, "detail"), "1330": (0.7, 0, "grand_groupe"), "3333": (0.5, 1, "detail")}
CED = {"25": {"postes": 0.5, "source_croissance": "France"}, "13": {"postes": 0.2, "source_croissance": "UE27"},
       "33": {"postes": 0.3, "source_croissance": "France"},
       "99": {"postes": 0.1, "source_croissance": "France"}}
OECD = {"2512": {"oecd": 0.6, "oecd_s1": 0.72, "ratio": 1.2, "rang_oit": 0.9, "rang_oecd": 0.3},
        "1330": {"oecd": 0.5, "oecd_s1": None, "ratio": None, "rang_oit": 0.4, "rang_oecd": 0.45},
        "3333": {"oecd": 0.7, "oecd_s1": 0.7, "ratio": 1.0, "rang_oit": 0.5, "rang_oecd": 0.55},
        "9999": {"oecd": 0.2, "oecd_s1": 0.3, "ratio": 1.5}}                       # no OIT score: no rank
USAGE = {"2512": {"usage": 0.3, "rang_oit": 0.9, "rang_usage": 0.85},          # agree
         "1330": {"usage": 0.0, "rang_oit": 0.4, "rang_usage": 0.05},          # 35 points apart
         "3333": {"usage": 0.2, "rang_oit": 0.5, "rang_usage": 0.5},
         "9999": {"usage": 0.1}}                                                # no OIT score: no rank


@check("RB3 per job: an independent implementation of the PRD formulas equals the module on crafted jobs")
def rb3(c: Ctx):
    R = c.R()
    bad = []
    for (name, d), oe, us in [(x, o, u) for x in crafted().items() for o in (None, OECD) for u in (None, USAGE)]:
        got = R.job(d, AUG, CED, oe, None, us)
        exp = oracle_job(d, AUG, {k: v["postes"] for k, v in CED.items()}, oe, us)
        name = f"{name}{' +OCDE' if oe else ''}{' +usage' if us else ''}"
        if abs(got["confiance"]["accord_sources"] - round(exp["accord"], 3)) > 1e-9:
            bad.append(f"{name}: agreement {got['confiance']['accord_sources']} != {exp['accord']:.3f}")
        if exp["scen"]:
            vals = list(exp["scen"].values())
            if got["scenarios"] is None and got["confiance"]["valeur"] >= 0.4:
                bad.append(f"{name}: no score with a confidence of {got['confiance']['valeur']}")
            if got["scenarios"] is not None:
                if got["scenarios"] != exp["scen"]:
                    bad.append(f"{name}: scenarios {got['scenarios']} != {exp['scen']}")
                s = got["score"]
                if (s["median"], s["min"], s["max"]) != (statistics.median(vals), min(vals), max(vals)) \
                        or s["dependance_scenario"] != (max(vals) - min(vals) > 15):
                    bad.append(f"{name}: score {s}")
        elif got["score"] is not None:
            bad.append(f"{name}: a score without the three scenarios")
        k = got["confiance"]
        comps = [k["fraicheur"], k["donnees_observees"], k["accord_sources"], k["couverture"]]
        if abs(k["valeur"] - min(comps)) > 1e-9 or k["niveau"] != ("faible" if min(comps) < 0.4 else "haute" if min(comps) >= 0.7 else "moyenne"):
            bad.append(f"{name}: confidence {k}")
        if got["score"] is not None and k["valeur"] < 0.4:
            bad.append(f"{name}: a score shown under 0.4")
    if R.job(crafted()["disagree"], AUG, CED)["score"] is not None:
        bad.append("a score shown although the demand sources disagree completely (confidence 0)")
    sp = R.job(crafted()["spread"], AUG, CED)["score"]
    if not sp or not sp["dependance_scenario"]:
        bad.append(f"the spread job is not « dépend du scénario »: {sp}")
    full = R.job(crafted()["full"], AUG, CED)
    if full["isco"][1]["lien"] != "nom" or abs(full["confiance"]["donnees_observees"] - (0.75 * 1 + 0.25 * 0.5 * 0.75)) > 1e-3:
        bad.append(f"observed links {full['confiance']['donnees_observees']}")
    if R.job(crafted()["no_demand"], AUG, {})["score"] is not None:
        bad.append("a job without any demand term has a score")
    far = R.job(crafted()["spread"], AUG, CED, {"3333": {"oecd": 0.1, "ratio": 1.0, "rang_oit": 1.0, "rang_ocde": 0.0, "rang_oecd": 0.0}})
    if far["score"] is None or far["confiance"]["accord_sources"] < 0.5 - 1e-9:
        bad.append(f"a rank disagreement alone hides the score: {far['confiance']}")
    if R.job(crafted()["full"], AUG, CED, OECD)["composantes"] != R.job(crafted()["full"], AUG, CED)["composantes"]:
        bad.append("the OECD measure enters the exposure or a component of the score")
    near = R.job(crafted()["full"], AUG, CED, {"2512": dict(OECD["2512"], rang_oecd=0.8), "1330": OECD["1330"]})
    if near["confiance"]["accord_sources"] != R.job(crafted()["full"], AUG, CED)["confiance"]["accord_sources"]:
        bad.append("a rank gap of at most 15 points lowers the agreement")
    return not bad, f"differences {bad[:4]}"


@check("RB4 PRD invariants: exposure is not replacement, S1 <= S2 on IA, fixed bounds, no reachability, no typed fallback")
def rb4(c: Ctx):
    R = c.R()
    bad = []
    for e in (0.3, 0.5, 0.8, 1.0):
        if not R.ia_score(e, 0.8) > R.ia_score(e, 0.2):
            bad.append(f"exposure {e}: more augmentation is not better")
        for a in (0.0, 0.4, 0.9):
            if R.ia_score(e, a, "S1") > R.ia_score(e, a, "S2") + 1e-9:
                bad.append(f"S1 above S2 at {e}, {a}")
    for key, (lo, hi) in R.BOUNDS.items():
        if R.norm(lo, key) != 0 or R.norm(hi, key) != 100 or R.norm(hi * 10 + 1, key) != 100:
            bad.append(f"bounds {key}")
    a = R.job(crafted()["full"], AUG, CED)
    ced2 = dict(CED, **{"77": {"postes": 50.0, "source_croissance": "France"}})            # an extreme other group
    b = R.job(crafted()["full"], AUG, ced2)
    if a["composantes"] != b["composantes"]:
        bad.append("a job's terms depend on another group (min-max scaling)")
    if re.search(r"formation_year|taux_acces|acc_tot|nb_voe|capa_fin", c.src["rob"]):
        bad.append("the module reads a Parcoursup admission field (reachability must stay apart)")
    pd_ = R.job(crafted()["partial_demand"], AUG, CED)
    if pd_["confiance"]["couverture"] >= 1 or pd_["composantes"]["m2030"] is not None:
        bad.append("a missing term is filled instead of lowering the coverage")
    for e, a_, want in ((0.2, 0.9, "peu_expose"), (0.5, 0.7, "surtout_augmente"), (0.5, 0.2, "surtout_substituable"), (0.5, 0.5, "mixte")):
        if R.regime(e, a_) != want:
            bad.append(f"regime {e} {a_}")
    return not bad, f"differences {bad[:4]}"


def top(js: str, name: str) -> str:
    m = re.search(rf"^(?:async )?function {re.escape(name)}\(|^(?:const|let) {re.escape(name)}\b", js, re.M)
    if not m:
        return ""
    if re.match(r"(?:const|let) ", js[m.start():]):
        end = m.start()
        while True:
            end = js.index("\n", end) + 1
            part = js[m.start():end]
            if part.count("{") == part.count("}") and part.count("(") == part.count(")") and part.rstrip().endswith(";"):
                return part
    return js[m.start(): js.find("\n}", m.start()) + 2]


def node(prog: str, data):
    import subprocess
    n = shutil.which("node")
    if not n:
        return None
    r = nodefile.run([n, "-e", prog], input=json.dumps(data), capture_output=True, text=True, timeout=120)
    if r.returncode:
        raise RuntimeError(r.stderr[-800:])
    return json.loads(r.stdout)


STUB = """const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const fmt2 = (x) => Number(x).toLocaleString("fr-FR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const estimTag = (d) => `<span class="estim">estimation</span> ${d || ""}`;
"""


@check("RB5 page: escaped, estimation, median and range, confidence with its components, sources and version, no alarm word")
def rb5(c: Ctx):
    names = ("ROB_REGIME", "ROB_SCEN", "ROB_CONF", "robNum", "ROB_MOIS", "robMois", "EMB_MOTS", "EMB_LUES", "EMB_SANS", "EMB_METHODE", "embCinq", "embMot", "embSigne", "embEcart", "embFourchette", "embDepuis", "embHors", "robEmbauches", "ROB_REPERE", "robFaits",
             "robustesseTile", "ROB_PAS_RISQUE", "robustesseCard") + MANQUE_NAMES + ECH_NAMES
    if not all(top(c.js, n) for n in names):
        return False, "a renderer is missing from app.js"
    R = c.R()
    full = R.job(crafted()["full"], AUG, CED, {"2512": dict(OECD["2512"]), "1330": dict(OECD["2512"])}, {"2512": 0.25, "1330": 0.0})
    full = json.loads(json.dumps(full))
    full["isco"][0]["libelle"] = HOSTILE
    full["model_version"] = HOSTILE
    full["sources_detail"] = [{"id": "oit", "libelle": "OIT " + HOSTILE, "annee": 2025}]
    full["repere"] = {"niveau": "haut", "seuil_bas": 67.2, "seuil_haut": 73.3, "part": 0.2, "n_metiers": 876}
    full["echelle"] = {"central": "tres_robuste", "scenarios": {"S1": "robuste", "S2": "tres_robuste", "S3": "tres_robuste"},
                       "n_metiers": 882, "parts": [0.1, 0.3]}
    none = R.job(crafted()["no_demand"], AUG, {})
    prog = STUB + "\n".join(top(c.js, n) for n in names) + """
      const D = JSON.parse(require('fs').readFileSync(0, 'utf8'));
      process.stdout.write(JSON.stringify([robustesseCard(D.f), robustesseTile(D.f), robustesseCard(D.n), robustesseTile(D.n), robustesseCard(null), robustesseTile(null)]));"""
    out = node(prog, {"f": full, "n": none})
    if out is None:
        return True, "node absent: not run"
    cf, tf, cn, tn, c0, t0 = out
    bad = []
    for i, h in enumerate((cf, tf, cn, tn)):
        txt = re.sub(r"<[^>]+>", " ", h)
        if "<img" in h:
            bad.append(f"output {i}: unescaped")
        if re.search(r"\b(?:tu|ton|ta|tes|toi)\b", txt, re.I):
            bad.append(f"output {i}: tutoiement")
        if re.search(r"(?i)condamn|menac|danger|disparaî|chance|garanti|probabilit|feu rouge", txt):
            bad.append(f"output {i}: an alarming word, a chance or a promise")
    s, k = full["score"], full["composantes"]
    half = lambda x: int(x + 0.5)  # noqa: E731  (toLocaleString rounds half away from zero)
    lead, _, detail = cf.partition("<summary>Détail du calcul</summary>")
    # PR R1 (owner, 2026-12-01, option B): the central scenario's level leads, the scenario that differs in words, the gauge, then
    # three plain lines (ONE about AI: the regime sentence); the score, the 20 % repère and the share of uses in « Détail du calcul »
    if "<h3>Sa place parmi les métiers</h3>" not in lead or "Sa place parmi" in cn:      # v62: five levels for a job only, said as its place
        bad.append("the job's level is not headed by its place among the jobs")
    if "<strong>Très robuste</strong> · seulement robuste si l'IA s'accélère" not in lead.replace("&#39;", "'") or '<span class="estim">' not in lead \
            or lead.count(' on"') != 2:
        bad.append("the central level, the scenario that differs or the gauge does not lead the card")
    if re.search(r"sur 100|/ 100|Score|Parmi les 20 %", lead):
        bad.append("the score or the 20 % repère is shown before « Détail du calcul »")
    for fact in (f"environ {half(k['cedefop_taux'] * 100)} postes à pourvoir pour 100 emplois actuels", f"{half(k['tension'] / 10)} recrutements sur 10",
                 "IA générative : ce métier est "):
        if fact not in lead:
            bad.append(f"fact missing or wrong: « {fact} »")
    if f"dans {half(k['augmentation'] * 10)} usages sur 10" in lead or f"dans {half(k['augmentation'] * 10)} usages sur 10" not in detail:
        bad.append("the share of uses where AI helps is not in « Détail du calcul » (one AI line leads)")
    if f"<strong>{round(s['median'])}</strong> sur 100" not in detail or f"<strong>{round(s['min'])}</strong>" not in detail \
            or f"<strong>{round(s['max'])}</strong>" not in detail:
        bad.append("the score and its range are not in « Détail du calcul »")
    if "73 ou plus" not in detail or "67 ou moins" not in detail or "876 métiers" not in detail:
        bad.append("the repère's cut points are not said")
    if "Très robuste" not in tf or "robuste si l&#39;IA s&#39;accélère" not in tf or re.search(r"/ 100|\d+ sur 100", tf):
        bad.append("the summary tile shows the score instead of the level")
    if "Selon l'OIT, ce métier est plus exposé à l'IA que 90 % des métiers mesurés. Selon l'OCDE, plus exposé que 30 %" not in cf:
        bad.append("the OIT / OECD ranks are not shown side by side")
    if "selon ESCO (Commission européenne), 18,8 % des compétences de ce métier sont « vertes » (médiane de tous les métiers : 12,5 %). Ce chiffre n'entre pas dans le score." not in cf:
        bad.append("the ESCO control is not shown, or not said to stay out of the score")
    if "ESCO" in cn:
        bad.append("an ESCO line without a share")
    if "Selon l'OCDE" in cn:
        bad.append("an OECD line without ranks")
    for w in ("fraîcheur", "liens observés", "accord des sources", "couverture", "D'où vient ce chiffre", "Version du modèle", "OIT &lt;img",
              "« +1 niveau cognitif » de l'OCDE"):
        if w not in cf:
            bad.append(f"card lacks « {w} »")
    if "Données insuffisantes" not in cn or re.search(r"/ 100|sur 100|Parmi les|Dans la moyenne|Très robuste|Score :", cn.partition("<summary>Détail du calcul</summary>")[0]) \
            or re.search(r"Score :|Repère :", cn) or "données insuffisantes" not in tn:
        bad.append("insufficient data still shows a number")
    if c0 or t0:
        bad.append("output without data")
    return not bad, f"differences {bad[:4]}"


@check("RB6 plumbing: build beside the warehouse, API, job page tile and card, sources, README, CLAUDE.md, tests and durations")
def rb6(c: Ctx):
    bad = []
    if "robustesse.build(con, textes=rapports.textes_path(db_path), details=details)" not in (ROOT / "suptracker" / "build.py").read_text():
        bad.append("build")
    if 'd["robustesse"] = ROB.for_metier(' not in apitext.API.read_text():
        bad.append("API")
    if "${robustesseTile(d.robustesse)}" not in c.js or '["avenir", "Avenir du métier", `${robustesseCard(d.robustesse)}' not in c.js:
        bad.append("job page")
    from suptracker import sources as SRC
    st = {s["key"]: s["status"] for s in SRC.SOURCES if "robustesse_2035" in s.get("feeds", ()) and s["status"] == "en_ligne"}
    if st != {"cedefop_skills_forecast_2026": "en_ligne", "anthropic_aei": "en_ligne", "oecd_ai_exposure_2026": "en_ligne",
              "esco_v121_fr": "en_ligne", "rncp_france_competences": "en_ligne", "rome4_competences": "en_ligne",
              "lift_ia_metiers": "en_ligne", "eloundou_gpts": "en_ligne"}:
        bad.append(f"sources {st}")
    if "## Robustesse 2035" not in (ROOT / "README.md").read_text():
        bad.append("README")
    if "Robustesse 2035" not in memoire.texte():
        bad.append("CLAUDE.md")
    if "tests/test_robustesse.py" not in json.loads((ROOT / "tests" / "durations.json").read_text()) \
            or not (ROOT / "tests" / "test_robustesse.py").exists():
        bad.append("tests / durations")
    return not bad, f"missing {bad}"


def spearman(a: list, b: list) -> float:
    def ranks(x):
        order = sorted(range(len(x)), key=lambda i: x[i])
        r = [0.0] * len(x)
        i = 0
        while i < len(order):
            j = i
            while j + 1 < len(order) and x[order[j + 1]] == x[order[i]]:
                j += 1
            for k in range(i, j + 1):
                r[order[k]] = (i + j) / 2
            i = j + 1
        return r
    ra, rb = ranks(a), ranks(b)
    ma, mb = statistics.fmean(ra), statistics.fmean(rb)
    num = sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
    den = (sum((x - ma) ** 2 for x in ra) * sum((y - mb) ** 2 for y in rb)) ** 0.5
    return num / den if den else 1.0


@check("RB7 real: stored tables = independent readings, 80 jobs re-derived, coverage, order stability at ±10 weight points")
def rb7(c: Ctx):
    if not c.real or c.db is None:
        return True, "skipped (no --real)"
    R = c.R()
    import duckdb
    from suptracker import metiers as MT
    con = duckdb.connect(str(c.db), read_only=True)
    src, p = R._src(con)
    if src is None:
        return False, "no r35 tables: rebuild the warehouse"
    if p == "core.":
        return False, "the robustesse tables are in the warehouse, not beside it (95 MB budget)"
    bad = []
    ced = {r[0]: r for r in src.execute("SELECT isco2, postes, source_croissance FROM r35_cedefop").fetchall()}
    exp = oracle_cedefop(ROOT / "data" / "sources" / R.CEDEFOP_ZIP)
    bad += [f"cedefop {k}" for k in exp if k not in ced or abs(ced[k][1] - exp[k][0]) > 1e-9 or ced[k][2] != exp[k][1]]
    rows = src.execute("SELECT isco, augmentation, n_onet, niveau, ocde, ratio_s1, rang_oit, rang_ocde FROM r35_isco").fetchall()
    aug = {r[0]: (r[1], r[2], r[3]) for r in rows if r[1] is not None}
    oecd = {r[0]: {"oecd": r[4], "ratio": r[5], "rang_oit": r[6], "rang_oecd": r[7]} for r in rows if r[4] is not None}
    xl = ROOT / "data" / "sources" / R.OECD_XLSX
    if xl.exists():
        links = con.execute("SELECT DISTINCT onet, isco FROM core.ia_theta_lien").fetchall()
        ilo = dict(con.execute("SELECT isco, moyenne FROM core.ia_oit_isco WHERE moyenne IS NOT NULL").fetchall())
        eo = oracle_oecd(xl, links, ilo)
        for k in set(eo) | set(oecd):
            a, b = eo.get(k), oecd.get(k)
            if not a or not b or abs(a["oecd"] - b["oecd"]) > 1e-6 or (a["ratio"] is None) != (b["ratio"] is None) \
                    or (a["ratio"] is not None and abs(a["ratio"] - b["ratio"]) > 1e-6) \
                    or (a.get("rang_oit") is None) != (b["rang_oit"] is None) \
                    or (b["rang_oit"] is not None and max(abs(a["rang_oit"] - b["rang_oit"]), abs(a["rang_oecd"] - b["rang_oecd"])) > 1e-9):
                bad.append(f"ocde {k}")
    else:
        bad.append("the OECD workbook is missing")
    # the AEI usage cross-check (owner, 2026-11-17), re-derived from the real file with the oracle
    cols = {r[0] for r in src.execute("DESCRIBE r35_isco").fetchall()}
    usage = {}
    if "usage" in cols:
        usage = {r[0]: {"usage": r[1], "rang_oit": r[2], "rang_usage": r[3]}
                 for r in src.execute("SELECT isco, usage, rang_oit_usage, rang_usage FROM r35_isco WHERE usage IS NOT NULL").fetchall()}
        zp = ROOT / "data" / "sources" / R.AEI_ZIP
        with zipfile.ZipFile(zp) as z, z.open(R.AEI_FILE) as f:
            import csv as _csv
            rows_aei = [(r["geo_id"], r["category_name"], r["hierarchy_level"], r["date_start"], r["metric_id"], r["value"], r["node_external_id"])
                        for r in _csv.DictReader(io.TextIOWrapper(f, encoding="utf-8")) if r["metric_id"] == "pct"]
        links = con.execute("SELECT DISTINCT onet, isco FROM core.ia_theta_lien").fetchall()
        ilo = dict(con.execute("SELECT isco, moyenne FROM core.ia_oit_isco WHERE moyenne IS NOT NULL").fetchall())
        eu = oracle_usage(rows_aei, links, ilo)
        for k in set(eu) | set(usage):
            a, b = eu.get(k), usage.get(k)
            if not a or not b or abs(a["usage"] - b["usage"]) > 1e-9 or (a.get("rang_oit") is None) != (b["rang_oit"] is None) \
                    or (b["rang_oit"] is not None and max(abs(a["rang_oit"] - b["rang_oit"]), abs(a["rang_usage"] - b["rang_usage"])) > 1e-9):
                bad.append(f"usage {k}")
    else:
        bad.append("no AEI usage column in r35_isco: rebuild the warehouse")
    stored = {m: json.loads(d) for m, d in src.execute("SELECT met_id, data FROM r35_metier").fetchall()}
    rng = random.Random(7)
    for mid in rng.sample(sorted(stored), min(80, len(stored))):
        d = MT.detail(con, mid)
        s = stored[mid]
        o = oracle_job(d, aug, {k: v[1] for k, v in ced.items()}, oecd, usage, (s.get("arbitrage") or {}).get("source"))
        if s["scenarios"] is not None and s["scenarios"] != o["scen"]:
            bad.append(f"{mid}: {s['scenarios']} != {o['scen']}")
        # since model 2027.3 the LIFT rank agreement (re-derived by RB13 from every stored block) is kept too when lower
        la = (s.get("lift") or {}).get("accord")
        want = min(round(o["accord"], 3), la) if la is not None else round(o["accord"], 3)
        if abs(s["confiance"]["accord_sources"] - want) > 1e-9:
            bad.append(f"{mid}: agreement {s['confiance']['accord_sources']} != {want:.3f}")
    scored = [s for s in stored.values() if s["score"]]
    # stability: the PRD weights (35 / 25) moved by 10 points each way, order of the scored jobs (Spearman)
    base, plus, minus = [], [], []
    for s in scored:
        k = s["composantes"]
        base.append((0.35 * k["ia"] + 0.25 * k["demande"]) / 0.6)
        plus.append((0.45 * k["ia"] + 0.15 * k["demande"]) / 0.6)
        minus.append((0.25 * k["ia"] + 0.35 * k["demande"]) / 0.6)
    rho = (round(spearman(base, plus), 3), round(spearman(base, minus), 3)) if base else None
    esco_jobs = sum(1 for s in stored.values() if (s.get("esco") or {}).get("part_verte") is not None)
    if not esco_jobs:
        bad.append("no job carries the ESCO control: rebuild the warehouse")
    gaps = [s["ocde"]["ecart_rang"] for s in stored.values() if (s.get("ocde") or {}).get("ecart_rang") is not None]
    lv = {x: sum(1 for s in stored.values() if s["confiance"]["niveau"] == x) for x in ("haute", "moyenne", "reduite", "faible")}
    return not bad, (f"{len(scored)}/{len(stored)} jobs scored; {sum(1 for v in ced.values() if v[2] == 'UE27')} groups with the "
                     f"EU-27 growth; Spearman at ±10 points: {rho}; OIT/OECD rank gap > 15 points for {sum(g > 0.15 for g in gaps)}"
                     f"/{len(gaps)} jobs; ESCO green share for {esco_jobs} jobs; confidence {lv}; differences {bad[:3]}")


SOURCE_MUTANTS = [
    ("rob", "families read at the 341 level", 'f["fap228"] for c in (d.get("codes")', 'f["code"] for c in (d.get("codes")', "RB16"),
    ("rob", "arbitration margin dropped", "ARBITRE_MARGE = 0.10", "ARBITRE_MARGE = 0.0", "RB16"),
    ("rob", "arbitration window of 5 years", "DARES_ANS, DARES_ECART = 3, 10", "DARES_ANS, DARES_ECART = 3, 5", "RB16"),
    ("rob", "arbitration picks the farther source", '"source": "cedefop" if gc < gm else "m2030"', '"source": "m2030" if gc < gm else "cedefop"', "RB16"),
    ("rob", "arbitration of agreeing jobs", '        if blocks[m].get("manque") != "demande_desaccord":\n            continue\n        gc, gm',
     '        if False:\n            continue\n        gc, gm', "RB16"),
    ("rob", "arbitrated demand keeps both sources", 'if v is not None and k not in drop]', 'if v is not None]', "RB16"),
    ("rob", "low-carbon variant kept when Cedefop wins", '"cedefop": ("m2030", "m2030_s3")', '"cedefop": ("m2030",)', "RB16"),
    ("rob", "arbitrated agreement left at 1", "accord_dem = (ARBITRE_ACCORD if arbitrage", "accord_dem = (1.0 if arbitrage", "RB16"),
    ("rob", "arbitrated confidence not said", '"niveau": "reduite" if arbitrage and shown else level(conf)', '"niveau": level(conf)', "RB16"),
    ("rob", "family lacking a year kept", "if f in emp and all(y in emp[f] for y in debut + fin))", "if f in emp)", "RB16"),
    ("js", "the card hides the arbitration", '    + (n ? robArbitrage(r.arbitrage) : "")', '    + ""', "RB16"),
    ("js", "the tile hides « confiance réduite »", 'const reduite = n && r.arbitrage ?', 'const reduite = false ?', "RB16"),
    ("js", "both sources marked as left out", 'r.arbitrage && r.arbitrage.source !== src', 'r.arbitrage', "RB16"),
    ("js", "an unknown source is named", 'if (!a || !Object.prototype.hasOwnProperty.call(ROB_ARB_SRC, a.source)) return "";', 'if (!a) return "";', "RB16"),
    ("rob", "demand disagreement not named", '    if accord_dem is not None and accord_dem < CONF_LOW:\n        return "demande_desaccord"',
     '    if False:\n        return "demande_desaccord"', "RB15"),
    ("rob", "reasons in another order", '    if ia is None:\n        return "ia_inconnue"\n    if demande is None:\n        return "demande_inconnue"',
     '    if demande is None:\n        return "demande_inconnue"\n    if ia is None:\n        return "ia_inconnue"', "RB15"),
    ("rob", "no reason stored", '        "manque": None if shown else manque(', '        "manque": None if True else manque(', "RB15"),
    ("js", "reason text loses its sources", "Ce sont le Cedefop, une agence européenne, et « Les métiers en 2030 », de France Stratégie et de la Dares.",
     "Ce sont deux sources.", "RB15"),
    ("js", "inherited keys read as reasons", "cle && Object.prototype.hasOwnProperty.call(ROB_MANQUE, cle) ? ROB_MANQUE[cle] : null",
     "(cle && ROB_MANQUE[cle]) || null", "RB15"),
    ("js", "the job tile keeps the bare words",
     'esc(robManque(r.manque, "metier") ? `données insuffisantes : ${robManque(r.manque, "metier").court}` : "données insuffisantes")',
     '"données insuffisantes"', "RB15"),
    ("js", "reason text unescaped", '<li>${esc(d)}</li>', '<li>${d}</li>', "RB15"),
    ("rob", "break threshold loosened", "BREAK_JUMP, BREAK_GAP = 0.25, 0.30", "BREAK_JUMP, BREAK_GAP = 0.25, 3.0", "RB1"),
    ("rob", "French growth kept for a broken group", "growth = g_eu if use_eu else g_fr", "growth = g_fr", "RB1"),
    ("rob", "replacement from the EU", 'replacement = sum((rep.get(("France", code))', 'replacement = sum((rep.get(("EU27", code))', "RB1"),
    ("rob", "other month read", 'AEI_MONTH = "2026-05-01"', 'AEI_MONTH = "2026-04-01"', "RB2"),
    ("rob", "augmentation over all usage", "out[soc] = a / (a + b)", "out[soc] = a / 100", "RB2"),
    ("rob", "no major-group fallback", '            out[isco] = (statistics.fmean(majors), 0, "grand_groupe")', "            pass", "RB2"),
    ("rob", "exposure x augmentation", "return 100.0 * (1.0 - exp * (1.0 - aug))", "return 100.0 * (1.0 - exp * aug)", "RB4"),
    ("rob", "S1 softer", "exp, aug = min(1.0, exp * (ratio if ratio is not None else S1_EXP)), aug * S1_AUG", "exp, aug = exp, aug", "RB3"),
    ("rob", "demand weights swapped", "W_CED, W_M2030, W_BMO = 0.5, 0.3, 0.2", "W_CED, W_M2030, W_BMO = 0.3, 0.5, 0.2", "RB3"),
    ("rob", "other fixed bounds", '"ced": (-0.10, 0.90)', '"ced": (-0.10, 1.90)', "RB3"),
    ("rob", "median replaced by the worst case", '"median": statistics.median(vals)', '"median": min(vals)', "RB3"),
    ("rob", "confidence = mean", "conf = min(comps.values())", "conf = statistics.fmean(comps.values())", "RB3"),
    ("rob", "score shown at low confidence", "shown = len(vals) == 3 and conf >= CONF_LOW", "shown = len(vals) == 3", "RB3"),
    ("rob", "name links counted as observed", "observed += w * (1.0 if onisep else 0.5)", "observed += w * (1.0 if True else 0.5)", "RB3"),
    ("rob", "badge threshold", "max(vals) - min(vals) > BADGE_SPREAD", "max(vals) - min(vals) > 50", "RB3"),
    ("rob", "S1 ignores the OECD scenario", "exp * (ratio if ratio is not None else S1_EXP)", "exp * S1_EXP", "RB3"),
    ("rob", "rank gap threshold", "RANK_GAP, RANK_FLOOR = 0.15, 0.5", "RANK_GAP, RANK_FLOOR = 0.30, 0.5", "RB3"),
    ("rob", "no floor: a rank gap hides scores", "RANK_GAP, RANK_FLOOR = 0.15, 0.5", "RANK_GAP, RANK_FLOOR = 0.15, 0.0", "RB3"),
    ("rob", "rank gap ignored", "accord = min([accord_dem] + [a for a in (accord_ia, accord_use) if a is not None])", "accord = accord_dem", "RB3"),
    ("rob", "OECD exposure mixed into the exposure", "        if c.get(\"score\") is not None:\n            exp_p.append((c[\"score\"], w))",
     "        if c.get(\"score\") is not None:\n            exp_p.append(((c[\"score\"] + oe[\"oecd\"]) / 2 if oe else c[\"score\"], w))", "RB3"),
    ("rob", "OECD column misread", 'head.index("AI Capability Gap Index_Rev. norm.")', 'head.index("AI Capability Gap Index_Total")', "RB9"),
    ("rob", "baseline read from the scenario sheet", 'now, scen = sheet("Data"), sheet("Scenario")', 'now, scen = sheet("Scenario"), sheet("Scenario")', "RB9"),
    ("rob", "ties not averaged", "while j + 1 < n and values[order[j + 1]] == values[order[i]]:", "while False:", "RB9"),
    ("rob", "ranks over every OECD code", "both = sorted(k for k in out if k in ilo)", "both = sorted(k for k in out if k in ilo or True)", "RB9"),
    ("rob", "partial scenario averaged", "s1 = statistics.fmean(sc) if len(sc) == len(vals) else None", "s1 = statistics.fmean(sc) if sc else None", "RB9"),
    ("js", "no OECD comparison", "${conf}${ocde}${usage}${lift}${esco}${embP}</details>", "${conf}${usage}${lift}${esco}${embP}</details>", "RB5"),
    ("rob", "repère tails of 10 %", "REPERE_SHARE = 0.20", "REPERE_SHARE = 0.10", "RB11"),
    ("rob", "repère levels swapped", 'return "haut" if median >= hi else "bas" if median <= lo else "moyen"',
     'return "bas" if median >= hi else "haut" if median <= lo else "moyen"', "RB11"),
    ("rob", "repère given without a score", '        if d["score"] and cuts:', '        if cuts:', "RB11"),
    ("js", "the level without its scale", "<h3>Sa place parmi les métiers</h3>", "", "RB5"),
    ("js", "score leads the card", "${head}<details class=\"more-card\"><summary>Détail du calcul</summary>${score}",
     "${score}${head}<details class=\"more-card\"><summary>Détail du calcul</summary>", "RB5"),
    ("js", "the extreme scenario leads (not the central one)", "return { mot: ECHELLE_M[e.central][0]", "return { mot: ECHELLE_M[e.scenarios.S1][0]", "RB5"),
    ("js", "the scenario that differs not said", ".filter((k) => ECHELLE_M[e.scenarios[k]] && e.scenarios[k] !== e.central)", ".filter((k) => false)", "RB5"),
    ("js", "the share of uses leads again", "  if (c.tension != null) out.push(`En 2026",
     "  if (c.augmentation != null) out.push(`dans ${robNum(c.augmentation * 10)} usages sur 10`);\n  if (c.tension != null) out.push(`En 2026", "RB5"),
    ("js", "fact on the wrong scale", "${robNum(c.tension / 10)} recrutements sur 10", "${robNum(c.tension)} recrutements sur 10", "RB5"),
    ("js", "tile shows the score", '<span class="sum-value sum-words">${n ? esc(n.mot) : "—"}</span>', '<span class="sum-value sum-words">${robNum(r.score.median)} / 100</span>', "RB5"),
    ("js", "no ESCO control", "${conf}${ocde}${usage}${lift}${esco}${embP}</details>", "${conf}${ocde}${usage}${lift}${embP}</details>", "RB5"),
    ("rob", "ESCO rows of every level read", 'r.get("conceptType") == "ISCO level 4" and len(r.get("code") or "") == 4 and r["code"].isdigit()',
     "True", "RB10"),
    ("rob", "ESCO enters the confidence", "accord = min([accord_dem] + [a for a in (accord_ia, accord_use) if a is not None])",
     "accord = min([accord_dem] + [a for a in (accord_ia, accord_use) if a is not None])\n    accord = min(accord, vert if vert is not None else 1)", "RB10"),
    ("rob", "ESCO share not weighted", "            esco_p.append((esco[code], w))", "            esco_p.append((esco[code], 1.0))", "RB10"),
    ("js", "label unescaped", '<li>${esc(x.libelle)}</li>', '<li>${x.libelle}</li>', "RB5"),
    ("js", "no estimation label", '${estimTag(`place du métier parmi ${robNum(r.echelle.n_metiers)} métiers que le modèle peut estimer`)}', "", "RB5"),
    ("js", "no confidence detail", "fraîcheur des sources ${fmt2(k.fraicheur)}", "${fmt2(k.fraicheur)}", "RB5"),
    ("rob", "usage summed over occupations", 'out[isco] = {"usage": statistics.fmean(vals), "n_onet": len(vals)}',
     'out[isco] = {"usage": sum(vals), "n_onet": len(vals)}', "RB12"),
    ("rob", "usage major groups read", 'and r["hierarchy_level"] == "0" and r["metric_id"] == "pct"', 'and r["metric_id"] == "pct"', "RB12"),
    ("rob", "usage gap ignored", "accord = min([accord_dem] + [a for a in (accord_ia, accord_use) if a is not None])",
     "accord = min([accord_dem] + [a for a in (accord_ia,) if a is not None])", "RB12"),
    ("rob", "usage enters the exposure", "        if c.get(\"score\") is not None:\n            exp_p.append((c[\"score\"], w))",
     "        if c.get(\"score\") is not None:\n            exp_p.append((c[\"score\"] * (1 + us[\"usage\"]) if us else c[\"score\"], w))", "RB12"),
    ("rob", "usage ranks over every code", "scored = sorted(k for k in out if k in ilo)", "scored = sorted(out)", "RB12"),
    ("js", "no usage line", "${conf}${ocde}${usage}${lift}${esco}${embP}</details>", "${conf}${ocde}${lift}${esco}${embP}</details>", "RB12"),
    ("rob", "LIFT agreement not kept", '            if acc < k["accord_sources"]:', "            if False:", "RB13"),
    ("rob", "LIFT ranks over jobs without the OIT exposure", '                  and (b.get("composantes") or {}).get("exposition") is not None)', "                  and True)", "RB13"),
    ("rob", "LIFT derived table read as the raw one", "if set(rows[0]) == cols and k not in raw:", "if cols <= set(rows[0]) and k not in raw:", "RB13"),
    ("rob", "LIFT main profession = the first row", "principales = {k: sorted(x for x in v if x[2] == max(y[2] for y in v)) for k, v in by.items()}",
     "principales = {k: v[:1] for k, v in by.items()}", "RB13"),
    ("rob", "LIFT grouped row not read", '        for k in (c, lift["agregat"].get(c)):', "        for k in (c,):", "RB13"),
    ("rob", "LIFT oldest month read", 'last = max(r["mois"] for r in raw["embauches"])', 'last = min(r["mois"] for r in raw["embauches"])', "RB13"),
    ("rob", "LIFT ages swapped", 'LIFT_AGES = {"21-29": "jeunes", "30-49": "age_30_49"', 'LIFT_AGES = {"30-49": "jeunes", "21-29": "age_30_49"', "RB13"),
    ("rob", "LIFT confidence not recomputed", '            k["valeur"], k["niveau"] = round(conf, 3), "reduite" if b.get("arbitrage") and conf >= CONF_LOW else level(conf)',
     "            pass", "RB13"),
    ("rob", "LIFT moves the scores", '        b["lift"] = lb\n', '        b["lift"] = lb\n        b["composantes"] = dict(b["composantes"], exposition=lb["centile"])\n', "RB13"),
    ("rob", "LIFT pack read without every file", "    if set(raw) != set(LIFT_FILES):\n        return {}", "    if not raw:\n        return {}", "RB13"),
    ("rob", "undated studies on the method page", "WHERE date_verifiee = 'oui' AND date <> ''", "WHERE true", "RB13"),
    ("rob", "studies without an https link kept", 'for r in rows if (r["url"] or "").startswith("https://")]', "for r in rows]", "RB13"),
    ("mr", "studies unescaped", "f\" ({esc(r['zone'])}). {esc(r['apport'])}.</li>\"", "f\" ({esc(r['zone'])}). {r['apport']}.</li>\"", "RB13"),
    ("mr", "any link scheme", """return u if isinstance(u, str) and u.startswith("https://") and not any(c in u for c in '"<> ') else None""",
     "return u", "RB13"),
    ("mr", "two controls only", "Trois contrôles ne changent jamais le score.", "Deux contrôles ne changent jamais le score.", "RB13"),
    ("js", "no youth hiring fact", "${esco}${embP}</details>", "${esco}</details>", "RB13"),
    ("js", "no LIFT line", "${usage}${lift}${esco}", "${usage}${esco}", "RB13"),
    ("js", "profession unescaped", "«\\u00a0${esc(p.libelle)}\\u00a0»", "«\\u00a0${p.libelle}\\u00a0»", "RB13"),
    ("js", "LIFT limits not said", "Limites de cet indice : les notes ont été données par un modèle d'IA, pas par des experts des métiers. ",
     "", "RB13"),
    ("rob", "VAL ties not averaged", "        for k in order[i:j + 1]:\n            r[k] = (i + j) / 2", "        for k in order[i:j + 1]:\n            r[k] = k", "RB14"),
    ("rob", "VAL other fifths", "VAL_SHARE = 0.20", "VAL_SHARE = 0.10", "RB14"),
    ("rob", "VAL mix weighted otherwise", "mix = [0.5 * o + 0.5 * _quantile(so,", "mix = [0.75 * o + 0.25 * _quantile(so,", "RB14"),
    ("rob", "VAL ages swapped", "rel = [y - m for y, m in zip(young, mid)]", "rel = [m - y for y, m in zip(young, mid)]", "RB14"),
    ("rob", "VAL one job per sheet", "acc.setdefault(k, []).append((statistics.fmean(ex),", "acc.setdefault(k, []).append((ex[0],", "RB14"),
    ("rob", "VAL from too few professions", "    if len(rows) < 20:\n        return None", "    if len(rows) < 2:\n        return None", "RB14"),
    ("rob", "VAL the 30-49 fifths by OIT", "mid_hi = fifths(lc, mid)", "mid_hi = fifths(oit, mid)", "RB14"),
    ("mr", "VAL same wording whatever the interval", "meme = ic[0] is not None and ic[0] <= 0 <= ic[1]", "meme = True", "RB14"),
    ("mr", "VAL all ages whatever the figures", "if abs(r[\"oit\"]) < VAL_AGE and abs(r[\"lift\"]) < VAL_AGE else", "if True else", "RB14"),
    ("mr", "VAL the mix always « guère mieux »", "abs(j[\"mix\"]) - max(abs(j[\"oit\"]), abs(j[\"lift\"])) < VAL_MIX", "True", "RB14"),
    ("mr", "VAL a positive link read as weak", 'baisse = so == sl == -1', 'baisse = so == sl == -1\n    so = sl = 0 if so == sl == 1 else so', "RB14"),
    ("mr", "VAL a divergent pair read as weak", '"Le lien entre l\'exposition et les embauches des jeunes est faible." if so == sl == 0 else',
     '"Le lien entre l\'exposition et les embauches des jeunes est faible." if True else', "RB14"),
    ("mr", "VAL the recul sentence whatever the direction", 'moins marqué chez les jeunes que chez les 30-49 ans.")) if baisse else',
     'moins marqué chez les jeunes que chez les 30-49 ans.")) if True else', "RB14"),
    ("mr", "VAL month unescaped", "and y.isdigit() else esc(m)", "and y.isdigit() else m", "RB14"),
    ("mr", "VAL a typed figure", "{_corr(j['lift'])} avec LIFT, sur une échelle", "\u22120,36 avec LIFT, sur une échelle", "RB14"),
    ("js", "number with insufficient data", '`<p class="muted">Données insuffisantes pour une estimation fiable : nous préférons ne pas situer ce métier.</p>${',
     '`<p>Dans la moyenne des métiers</p>${', "RB5"),
]


FIX_OECD = [("15-1252.00", 4.6, 2.3), ("15-1253.00", 9.2, 6.9), ("43-9061.00", 11.5, None), ("11-1011.00", 4.6, 4.6),
            ("29-1141.00", 13.8, 9.2), ("99-9999.00", 0.0, 0.0),
            ("43-9071.00", 6.9, 4.6)]                                  # 4110: one of its two occupations has no scenario
FIX_OECD_LINKS = FIX_LINKS + [("11-1011.00", "1120"), ("29-1141.00", "2221"), ("43-9061.00", "4110"), ("43-9071.00", "4110")]
FIX_ILO = {"2512": 0.6, "4110": 0.6, "1120": 0.2, "2221": 0.3}          # 9999: no OIT score, no rank


@check("RB9 OECD: own reading of the workbook, mean per ISCO code, ranks with ties, scenario ratio, never in the exposure")
def rb9(c: Ctx):
    R = c.R()
    import duckdb
    tmp = Path(tempfile.mkdtemp())
    try:
        fixture_oecd(tmp / "o.xlsx", FIX_OECD)
        raw = R.read_oecd(tmp / "o.xlsx")
        con = duckdb.connect()
        con.execute("CREATE SCHEMA core")
        con.execute("CREATE TABLE core.ia_theta_lien (onet VARCHAR, soc2018 VARCHAR, soc2010 VARCHAR, isco VARCHAR)")
        con.executemany("INSERT INTO core.ia_theta_lien VALUES (?, '', '', ?)", sorted(set(FIX_OECD_LINKS)))
        con.execute("CREATE TABLE core.ia_oit_isco (isco VARCHAR, moyenne DOUBLE)")
        con.executemany("INSERT INTO core.ia_oit_isco VALUES (?, ?)", list(FIX_ILO.items()) + [("9999", None)])
        got = R.isco_oecd(con, raw)
        exp = oracle_oecd(tmp / "o.xlsx", sorted(set(FIX_OECD_LINKS)), FIX_ILO)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    bad = []
    for k in set(exp) | set(got):
        a, b = exp.get(k), got.get(k)
        if not a or not b or abs(a["oecd"] - b["oecd"]) > 1e-9 or (a["ratio"] is None) != (b["ratio"] is None) \
                or (a["ratio"] is not None and abs(a["ratio"] - b["ratio"]) > 1e-9) \
                or (a.get("rang_oit") is None) != (b.get("rang_oit") is None) \
                or (a.get("rang_oit") is not None and (abs(a["rang_oit"] - b["rang_oit"]) > 1e-9 or abs(a["rang_oecd"] - b["rang_oecd"]) > 1e-9)):
            bad.append(f"{k}: {b} != {a}")
    # fixture expectations: 4110's scenario is missing -> no ratio; 2512 and 4110 tie on the OIT score -> same rank
    if got.get("4110", {}).get("ratio") is not None or "rang_oit" in got.get("9999", {}) \
            or abs(got["2512"]["rang_oit"] - got["4110"]["rang_oit"]) > 1e-12:
        bad.append(f"fixture rules {got}")
    if R.rank_agreement(0.15) != 1 or abs(R.rank_agreement(0.35) - 0.8) > 1e-9 or R.rank_agreement(1.0) != 0.5 or R.rank_agreement(None) is not None:
        bad.append("rank agreement rule")
    if re.search(r"oe\[\"oecd\"\][^\n]*exp_p|exp_p[^\n]*oe\[", c.src["rob"]):
        bad.append("the OECD exposure enters the exposure")
    real = ROOT / "data" / "sources" / R.OECD_XLSX
    n = None
    if real.exists():
        rr = R.read_oecd(real)
        n = len(rr)
        import openpyxl
        wb = openpyxl.load_workbook(real, read_only=True, data_only=True)
        tot = {r[0]: 1 - r[3] / 23 for r in wb["Data"].iter_rows(values_only=True)
               if r and isinstance(r[0], str) and re.fullmatch(r"\d\d-\d{4}\.\d\d", r[0]) and isinstance(r[3], (int, float))}
        diff = [k for k in tot if k not in rr or abs(rr[k][0] - tot[k]) > 1e-6]
        if diff or n != 879:
            bad.append(f"real workbook: {n} occupations, reversed index != 1 - total / 23 for {diff[:3]}")
    return not bad, f"differences {bad[:4]}; real occupations read: {n}"


FIX_ESCO = [("ISCO level 4", "2512", "0.25"), ("ISCO level 4", "1330", "0.0"), ("ISCO level 3", "251", "0.9"),
            ("ISCO level 4", "3333", "0.5"), ("Occupation", "2512.1", "0.2"), ("Occupation", "2512.2", "0.3"),
            ("Occupation", "1330.1", "0.0"), ("Occupation", "3333.4", "0.5")]


def fixture_esco(path: Path):
    body = "conceptType,conceptUri,code,preferredLabel,greenShare\n" + "".join(f"{t},u{i},{c},l,{v}\n" for i, (t, c, v) in enumerate(FIX_ESCO))
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("greenShareOcc_fr.csv", body)
        z.writestr("occupations_fr.csv", "conceptType\n")


def oracle_esco(path: Path) -> dict:
    """Own reading: the mean of the OCCUPATION rows per 4-digit prefix of their code."""
    import csv
    by = {}
    with zipfile.ZipFile(path) as z:
        for r in csv.DictReader(io.TextIOWrapper(z.open("greenShareOcc_fr.csv"), encoding="utf-8")):
            if r["conceptType"] == "Occupation":
                by.setdefault(r["code"][:4], []).append(float(r["greenShare"]))
    return {k: sum(v) / len(v) for k, v in by.items()}


@check("RB10 ESCO: green share per ISCO group re-derived from the occupation rows, weighted per job, control only")
def rb10(c: Ctx):
    R = c.R()
    tmp = Path(tempfile.mkdtemp())
    try:
        fixture_esco(tmp / "e.zip")
        got, exp = R.read_esco(tmp / "e.zip"), oracle_esco(tmp / "e.zip")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    bad = [k for k in set(got) | set(exp) if k not in got or k not in exp or abs(got[k] - exp[k]) > 1e-9]
    if "251" in got:
        bad.append("an ISCO level 3 row read")
    d = crafted()["full"]
    a, b = R.job(d, AUG, CED, OECD), R.job(d, AUG, CED, OECD, got)
    for key in ("score", "scenarios", "composantes", "confiance", "ocde"):
        if a[key] != b[key]:
            bad.append(f"ESCO changes « {key} »")
    want = (0.25 * 3 + 0.0 * 1) / 4
    e = b.get("esco") or {}
    if e.get("part_verte") is None or abs(e["part_verte"] - round(want, 4)) > 1e-9 or e.get("n_codes") != 2 \
            or abs(e.get("mediane", -1) - statistics.median(got.values())) > 1e-4:
        bad.append(f"job ESCO block {e}")
    if (a.get("esco") or {}).get("part_verte") is not None:
        bad.append("a green share without ESCO")
    real = ROOT / "data" / "sources" / R.ESCO_ZIP
    info = None
    if real.exists():
        g2, e2 = R.read_esco(real), oracle_esco(real)
        diff = [k for k in set(g2) | set(e2) if k not in g2 or k not in e2 or abs(g2[k] - e2[k]) > 1e-9]
        if diff or len(g2) < 400:
            bad.append(f"real zip: {len(g2)} groups, differences {sorted(diff)[:4]}")
        if c.real:
            import csv
            with zipfile.ZipFile(real) as z:
                rd = lambda n: csv.DictReader(io.TextIOWrapper(z.open(n), encoding="utf-8"))  # noqa: E731
                occ = {r["conceptUri"]: float(r["greenShare"]) for r in rd("greenShareOcc_fr.csv") if r["conceptType"] == "Occupation"}
                green = {r["conceptUri"] for r in rd("greenSkillsCollection_fr.csv")}
                tot, gr = {}, {}
                for r in rd("occupationSkillRelations_fr.csv"):
                    o = r["occupationUri"]
                    tot[o] = tot.get(o, 0) + 1
                    gr[o] = gr.get(o, 0) + (r["skillUri"] in green)
            same = sum(1 for o, v in occ.items() if tot.get(o) and abs(gr[o] / tot[o] - v) < 1e-9)
            info = f"{len(g2)} groups; occupations whose published share = green skills / skills: {same}/{len(occ)}"
        else:
            info = f"{len(g2)} groups"
    return not bad, f"differences {bad[:4]}; real: {info}"


def oracle_cuts(medians: list) -> tuple:
    """Own quantiles (inclusive, linear): position (n - 1) * q in the sorted list."""
    v = sorted(medians)
    def q(p):
        x = (len(v) - 1) * p
        i = int(x)
        return v[i] + (v[min(i + 1, len(v) - 1)] - v[i]) * (x - i)
    return q(0.2), q(0.8)


@check("RB11 repère: the top and bottom 20 % of the scored jobs, cut points re-derived, levels per job, none without a score")
def rb11(c: Ctx):
    R = c.R()
    bad = []
    rng = random.Random(11)
    meds = [round(rng.gauss(70, 4.5), 1) for _ in range(500)] + [70.0] * 20
    jobs = [(f"M{i}", json.dumps({"score": {"median": m}})) for i, m in enumerate(meds)] + [("X", json.dumps({"score": None}))]
    out, cuts = R.with_repere(jobs)
    lo, hi = oracle_cuts(meds)
    if cuts is None or abs(cuts[0] - lo) > 1e-9 or abs(cuts[1] - hi) > 1e-9:
        bad.append(f"cut points {cuts} != {(lo, hi)}")
    lv = {m: json.loads(j)["repere"] for m, j in out}
    for (m, j), med in zip(jobs, meds):
        want = "haut" if med >= hi else "bas" if med <= lo else "moyen"
        if (lv[m] or {}).get("niveau") != want:
            bad.append(f"{m} {med}: {lv[m]} != {want}")
            break
    if lv["X"] is not None:
        bad.append("a repère without a score")
    share = {x: sum(1 for v in lv.values() if v and v["niveau"] == x) / len(meds) for x in ("haut", "bas")}
    if not all(0.17 <= v <= 0.25 for v in share.values()):
        bad.append(f"tails {share}")
    if R.with_repere([("A", json.dumps({"score": {"median": 70}}))])[1] is not None:
        bad.append("a repère from fewer than 5 scored jobs")
    real = None
    if c.real and c.db is not None:
        import duckdb
        con = duckdb.connect(str(c.db), read_only=True)
        src, p = R._src(con)
        if src is not None:
            stored = [json.loads(d) for _, d in src.execute(f"SELECT met_id, data FROM {p}r35_metier").fetchall()]
            sm = [d["score"]["median"] for d in stored if d["score"]]
            lo2, hi2 = oracle_cuts(sm)
            wrong = sum(1 for d in stored if d["score"] and (d.get("repere") or {}).get("niveau")
                        != ("haut" if d["score"]["median"] >= hi2 else "bas" if d["score"]["median"] <= lo2 else "moyen"))
            if wrong or any(d.get("repere") for d in stored if not d["score"]):
                bad.append(f"real: {wrong} stored levels differ")
            real = {x: sum(1 for d in stored if (d.get("repere") or {}).get("niveau") == x) for x in ("haut", "moyen", "bas")}
            real["seuils"] = (round(lo2, 1), round(hi2, 1))
    return not bad, f"differences {bad[:4]}; real {real}"


@check("RB12 AEI usage: share of the conversations per ISCO code (mean), ranks against the OIT, agreement only, never in the score")
def rb12(c: Ctx):
    R = c.R()
    import duckdb
    tmp = Path(tempfile.mkdtemp())
    bad = []
    try:
        fixture_aei(tmp / "a.zip")
        raw = R.read_aei_usage(tmp / "a.zip")
        links = sorted(set(FIX_OECD_LINKS))
        con = duckdb.connect()
        con.execute("CREATE SCHEMA core")
        con.execute("CREATE TABLE core.ia_theta_lien (onet VARCHAR, soc2018 VARCHAR, soc2010 VARCHAR, isco VARCHAR)")
        con.executemany("INSERT INTO core.ia_theta_lien VALUES (?, '', '', ?)", links)
        con.execute("CREATE TABLE core.ia_oit_isco (isco VARCHAR, moyenne DOUBLE)")
        con.executemany("INSERT INTO core.ia_oit_isco VALUES (?, ?)", list(FIX_ILO.items()) + [("9999", None)])
        got = R.isco_usage(con, raw)
        exp = oracle_usage(FIX_AEI, links, FIX_ILO)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    for k in set(exp) | set(got):
        a, b = exp.get(k), got.get(k)
        if not a or not b or abs(a["usage"] - b["usage"]) > 1e-12 or (a.get("rang_oit") is None) != (b.get("rang_oit") is None) \
                or (a.get("rang_oit") is not None and (abs(a["rang_oit"] - b["rang_oit"]) > 1e-12 or abs(a["rang_usage"] - b["rang_usage"]) > 1e-12)):
            bad.append(f"{k}: {b} != {a}")
    if "43" in raw or raw.get("11-1011.00") != 0.0 or raw.get("29-1141.00") != 0.0:
        bad.append(f"filters (major group, other country, other month): {raw}")
    if abs(got.get("2512", {}).get("usage", 0) - 0.3) > 1e-12:
        bad.append("a code's share is not the MEAN of its occupations")
    # never in the score: the same job with and without the usage table keeps its components and scenarios
    for name, d in crafted().items():
        a, b = R.job(d, AUG, CED, None, None, None), R.job(d, AUG, CED, None, None, USAGE)
        if a["composantes"] != b["composantes"] or a["scenarios"] not in (b["scenarios"], None) or a["regime_ia"] != b["regime_ia"]:
            bad.append(f"{name}: the usage share changes the score or its components")
    far = R.job(crafted()["spread"], AUG, CED, None, None, {"3333": {"usage": 0.0, "rang_oit": 1.0, "rang_usage": 0.0}})
    if far["score"] is None or abs(far["confiance"]["accord_sources"] - 0.5) > 1e-9 or far["usage"]["accord"] != 0.5:
        bad.append(f"a full rank disagreement: agreement {far['confiance']} (floor 0.5, score kept)")
    near = R.job(crafted()["full"], AUG, CED, None, None, {"2512": dict(USAGE["2512"]), "1330": dict(USAGE["1330"], rang_usage=0.4)})
    if near["confiance"]["accord_sources"] != R.job(crafted()["full"], AUG, CED)["confiance"]["accord_sources"]:
        bad.append("a rank gap of at most 15 points lowers the agreement")
    # page: the line is in « Détail du calcul », says it stays out of the score; none without both ranks
    prog = STUB + "\n".join(top(c.js, n) for n in ("ROB_REGIME", "ROB_SCEN", "ROB_CONF", "robNum", "ROB_MOIS", "robMois", "EMB_MOTS", "EMB_LUES", "EMB_SANS", "EMB_METHODE", "embCinq", "embMot", "embSigne", "embEcart", "embFourchette", "embDepuis", "embHors", "robEmbauches", "ROB_REPERE", "robFaits", "robustesseCard") + MANQUE_NAMES + ECH_NAMES) + """
      const D = JSON.parse(require('fs').readFileSync(0, 'utf8'));
      process.stdout.write(JSON.stringify([robustesseCard(D.a), robustesseCard(D.b)]));"""
    ja = json.loads(json.dumps(R.job(crafted()["full"], AUG, CED, None, None, USAGE)))
    jb = json.loads(json.dumps(R.job(crafted()["full"], AUG, CED)))
    out = node(prog, {"a": ja, "b": jb})
    if out is not None:
        ca, cb = out
        u = ja["usage"]
        line = (f"plus exposé que {round(u['rang_oit'] * 100)} % des métiers mesurés. Ses tâches reviennent dans plus de conversations avec "
                f"l'IA que celles de {round(u['rang_usage'] * 100)} % des métiers")
        detail = ca.partition("<summary>Détail du calcul</summary>")[2]
        if line not in detail or "Ce chiffre n'entre pas dans le score" not in detail.split("Anthropic Economic Index, mai 2026")[-1]:
            bad.append("the usage line is missing from « Détail du calcul » or does not say it stays out of the score")
        if "usage réel de l'IA" in cb:
            bad.append("a usage line without ranks")
    real = ROOT / "data" / "sources" / R.AEI_ZIP
    info = ""
    if real.exists():
        rr = R.read_aei_usage(real)
        if len(rr) != 718 or any(not re.fullmatch(r"\d\d-\d{4}\.\d\d", k) for k in rr):
            bad.append(f"real file: {len(rr)} detailed occupations")
        info = f"; real: {len(rr)} occupations, {sum(1 for v in rr.values() if v == 0)} at 0.00 %, total {sum(rr.values()):.1f} %"
        if c.real and c.db:
            con = duckdb.connect(str(c.db), read_only=True)
            try:
                us = R.isco_usage(con, rr)
            finally:
                con.close()
            both = [k for k, v in us.items() if v.get("rang_oit") is not None]
            if both:
                xs, ys = [us[k]["rang_oit"] for k in both], [us[k]["rang_usage"] for k in both]
                mx, my = statistics.fmean(xs), statistics.fmean(ys)
                rho = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / (sum((x - mx) ** 2 for x in xs) * sum((y - my) ** 2 for y in ys)) ** 0.5
                info += (f"; {len(both)} ISCO codes ranked, Spearman OIT/usage {rho:.2f}, "
                         f"{sum(1 for k in both if abs(us[k]['rang_oit'] - us[k]['rang_usage']) > 0.15)} codes more than 15 points apart")
    return not bad, f"differences {bad[:4]}{info}"


# ---------------------------------------------------------------------------------------------------------------- LIFT
LIFT_HEAD = {
    "rome_metiers.csv": "rome,intitule,domaine,n_savoir_faire,s,rang_pct,voie,fiche_parente",
    "rome_professions.csv": "rome,pcs03,part_salaries,pcs_ese,pcs03_lib",
    "professions.csv": ("pcs,pcs03,libelle,fap,libelle_fap,famille,indice,centile,groupe,atlas,origine,agregat,salaries,part_femmes,"
                        "age_moyen,part_moins_30,salaire_horaire_net,part_cdi,part_fonctionnaires,part_temps_partiel,part_apprentis"),
    "embauches_professions.csv": "pcs,mois,age,embauches_cdi,embauches_cdd,fins_cdi,fins_cdd",
}
FIX_FICHES = [("A1", "Comptable", 1.2, 90.0), ("A2", "Couvreur", 0.1, 10.0), ("A3", "Infirmier", 0.3, 50.0), ("A4", "Fiche fille", 0.2, 30.0)]
FIX_ROME_PROS = [("A1", "111A", "111A", 0.3), ("A1", "222B", "222B 222C", 0.7),          # main = the SECOND row
                 ("A2", "333A", "333A", 1.0),                                           # read through the grouped row 330X
                 ("A3", "444A", "444B 444C", 0.5), ("A3", "555A", "555A", 0.5),         # tie: both, 444A through its PCS 2020 code
                 ("A4", "666A", "666A", 1.0)]                                           # no 21-29 series
FIX_PROS = [("111A", "", "Pro un"), ("222B", "", HOSTILE), ("330X", "333A|333B", "Pro groupée"), ("444B", "", "Pro quatre"),
            ("555A", "", "Pro cinq"), ("666A", "", "Pro six")]
FIX_EMB = [("222B", "2026-03", "21-29", "-0.2"), ("222B", "2026-02", "21-29", "-0.9"), ("222B", "2026-03", "30-49", "-0.1"),
           ("222B", "2026-03", "50+", "0.05"), ("330X", "2026-03", "21-29", "0.1"), ("444B", "2026-03", "21-29", "-0.3"),
           ("555A", "2026-03", "21-29", "-0.05"), ("666A", "2026-03", "30-49", "-0.4"), ("111A", "2026-03", "21-29", "0.9"),
           ("ensemble", "2026-03", "21-29", "-0.1")]
FIX_ETUDES = [("2026-11-24", "Org A", "Titre <b>A</b>", "France", "indice", "https://a.example/x", "Apport A", "oui"),
              ("2026-10-01", "Org B", "Titre B", "France", "rapport", "http://b.example/", "Apport B", "oui"),   # not https: dropped
              ("", "Org C", "Titre C", "Europe", "rapport", "https://c.example/", "Apport C", "non")]              # undated


def fixture_lift(path: Path, drop: str | None = None):
    import csv as _csv
    def body(head, rows):
        f = io.StringIO()
        w = _csv.writer(f, lineterminator="\n")
        w.writerow(head.split(","))
        w.writerows(rows)
        return f.getvalue()
    n_pro = len(LIFT_HEAD["professions.csv"].split(","))
    files = {
        "rome_metiers.csv": [(r, t, "Dom", 10, s, c, "code_v3", "") for r, t, s, c in FIX_FICHES],
        "rome_professions.csv": [(r, p, part, ese, "lib") for r, p, ese, part in FIX_ROME_PROS],
        "professions.csv": [(p, p, lib, "F", "lf", "fam", 1, 50, 3, 1, "direct", ag) + ("",) * (n_pro - 12) for p, ag, lib in FIX_PROS],
        "embauches_professions.csv": [(p, m, a, v, "", "", "") for p, m, a, v in FIX_EMB],
    }
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("ia-metiers/data/lift/tracker.json", json.dumps({"tracker": "metiers-exposes", "livraison": "2026-11-24", "donnees_au": "2026-03"}))
        for n, rows in files.items():
            if n != drop:
                z.writestr(f"ia-metiers/data/lift/{n}", body(LIFT_HEAD[n], rows))
        # decoys: the pack's derived tables carry MORE columns (and other values): never read as the raw files
        z.writestr("ia-metiers/data/derived/professions_exposition.csv",
                   body(LIFT_HEAD["professions.csv"] + ",tendance_cdi_21_29_2026-03",
                        [(p, p, "Décoy", "F", "lf", "fam", 1, 50, 3, 1, "direct", "") + ("",) * (n_pro - 12) + ("0.5",) for p, _, _ in FIX_PROS]))
        z.writestr("ia-metiers/data/sources_etudes.csv", body("date,organisme,titre,zone,type,url,apport,date_verifiee", FIX_ETUDES))


def oracle_lift(romes: list) -> dict:
    """Own reading of the fixture: each sheet's centile, the main profession(s) (largest share, ties kept), the series of each
    (PCS 2003 code, then its PCS 2020 codes, each directly or through the grouped row), the LATEST month, by age."""
    series = {}
    last = max(m for _, m, _, _ in FIX_EMB)
    for p, m, a, v in FIX_EMB:
        if m == last:
            series.setdefault(p, {})[{"21-29": "jeunes", "30-49": "age_30_49", "50+": "age_50_plus"}[a]] = float(v)
    grouped = {c: p for p, ag, _ in FIX_PROS for c in ag.split("|") if c}
    lib = {p: l for p, _, l in FIX_PROS}
    cent = {r: c for r, _, _, c in FIX_FICHES}
    pros = {}
    for r in sorted(set(romes)):
        rows = [x for x in FIX_ROME_PROS if x[0] == r]
        if not rows:
            continue
        top_share = max(x[3] for x in rows)
        for _, p03, ese, part in sorted(x for x in rows if x[3] == top_share):
            key = next((k for code in [p03, *ese.split()] for k in (code, grouped.get(code)) if k in series), None)
            if key:
                pros.setdefault(key, {"pcs": key, "libelle": lib.get(key), "romes": [], **series[key]})["romes"].append(r)
    cs = [cent[r] for r in sorted(set(romes)) if r in cent]
    young = [p["jeunes"] for p in pros.values() if p.get("jeunes") is not None]
    return {"centile": statistics.fmean(cs) if cs else None, "fiches": [r for r in sorted(set(romes)) if r in cent],
            "embauches": [pros[k] for k in sorted(pros)], "jeunes": (min(young), max(young)) if young else (None, None)}


def oracle_ranks(vals: dict) -> dict:
    keys = sorted(vals, key=lambda k: (vals[k], k))
    out = {}
    for k in keys:
        same = [i for i, x in enumerate(keys) if vals[x] == vals[k]]
        out[k] = statistics.fmean(same) / (len(keys) - 1)
    return out


LIFT_ROMES = {"full": ["A1"], "no_aug": ["A2"], "no_demand": ["A3", "A4"], "disagree": ["Z9"], "spread": ["A2"], "partial_demand": ["A3"],
              "no_isco": ["A1"]}


@check("RB13 LIFT (owner, 2026-11-28): own reading of the pack, ranks among the jobs, agreement only, hiring trend and studies shown")
def rb13(c: Ctx):
    R = c.R()
    bad = []
    tmp = Path(tempfile.mkdtemp())
    try:
        fixture_lift(tmp / "l.zip")
        lift = R.read_lift(tmp / "l.zip")
        etu = R.read_etudes(tmp / "l.zip")
        fixture_lift(tmp / "m.zip", drop="embauches_professions.csv")
        if R.read_lift(tmp / "m.zip"):
            bad.append("a pack missing a file is read")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if not lift:
        return False, "the fixture pack is not read"
    base = {n: R.job(d, AUG, CED) for n, d in crafted().items()}
    base["no_isco"] = R.job({"ia": {"isco": []}, "emploi2030": [], "bmo": None}, AUG, CED)     # LIFT rows, no OIT exposure: not ranked
    blocks = copy.deepcopy(base)
    R.apply_lift(blocks, LIFT_ROMES, lift)
    ex = {n: oracle_lift(r) for n, r in LIFT_ROMES.items()}
    both = {n: (base[n]["composantes"]["exposition"], ex[n]["centile"]) for n in base
            if base[n]["composantes"]["exposition"] is not None and ex[n]["centile"] is not None}
    ro, rl = oracle_ranks({n: v[0] for n, v in both.items()}), oracle_ranks({n: v[1] for n, v in both.items()})
    for n, b in blocks.items():
        a, lb, o = base[n], b.get("lift"), ex[n]
        for key in ("score", "scenarios", "composantes", "regime_ia", "ocde", "usage", "esco", "isco"):
            if a[key] != b[key] and not (key in ("score", "scenarios") and b[key] is None and b["confiance"]["valeur"] < R.CONF_LOW):
                bad.append(f"{n}: LIFT changes « {key} »")
        if not o["fiches"] and not o["embauches"]:
            if lb is not None or b["confiance"] != a["confiance"]:
                bad.append(f"{n}: a block without any LIFT row")
            continue
        if lb is None:
            bad.append(f"{n}: no LIFT block")
            continue
        if [f["rome"] for f in lb["fiches"]] != o["fiches"] or (o["centile"] is None) != (lb["centile"] is None) \
                or (o["centile"] is not None and abs(lb["centile"] - o["centile"]) > 1e-3):
            bad.append(f"{n}: sheets {lb['fiches']} centile {lb['centile']} != {o}")
        got_emb = [{k: e.get(k) for k in ("pcs", "libelle", "romes", "jeunes", "age_30_49", "age_50_plus")} for e in lb["embauches"]]
        want_emb = [{k: e.get(k) for k in ("pcs", "libelle", "romes", "jeunes", "age_30_49", "age_50_plus")} for e in o["embauches"]]
        if got_emb != want_emb or (lb["jeunes_min"], lb["jeunes_max"]) != o["jeunes"] or lb["mois"] != "2026-03":
            bad.append(f"{n}: hiring {got_emb} != {want_emb}")
        if n in both:
            gap = abs(ro[n] - rl[n])
            acc = max(0.5, min(1.0, 1 - (gap - 0.15)))
            want_acc = min(a["confiance"]["accord_sources"], round(acc, 3))
            k = b["confiance"]
            want_conf = min(k["fraicheur"], k["donnees_observees"], want_acc, k["couverture"])
            if abs(lb["rang_oit"] - ro[n]) > 1e-3 or abs(lb["rang_lift"] - rl[n]) > 1e-3 or abs(lb["accord"] - acc) > 1e-3 \
                    or abs(k["accord_sources"] - want_acc) > 1e-9 or abs(k["valeur"] - want_conf) > 1e-3 or k["niveau"] != R.level(want_conf) \
                    or lb["n_metiers"] != len(both):
                bad.append(f"{n}: ranks {lb.get('rang_oit')}/{lb.get('rang_lift')} accord {lb.get('accord')} conf {k} != {ro[n]:.3f}/{rl[n]:.3f} {acc:.3f}")
        elif lb.get("rang_oit") is not None or b["confiance"] != a["confiance"]:
            bad.append(f"{n}: ranked without both measures")
        if "lift" not in b["sources"]:
            bad.append(f"{n}: LIFT not listed among the sources")
    if blocks["spread"]["lift"]["accord"] != 0.5 or blocks["spread"]["score"] is None:
        bad.append(f"a full rank disagreement must reach the floor and keep the score: {blocks['spread']['lift']} {blocks['spread']['score']}")
    # studies: https rows only, every column kept
    if [e["titre"] for e in etu] != ["Titre <b>A</b>", "Titre C"]:
        bad.append(f"studies read {[e['titre'] for e in etu]}")
    import duckdb
    con = duckdb.connect()
    con.execute("CREATE SCHEMA core")
    con.execute("CREATE TABLE core.r35_metier (met_id VARCHAR, data VARCHAR)")
    con.execute(f"CREATE TABLE core.r35_etudes ({', '.join(k + ' VARCHAR' for k in sorted(R.ETUDES_COLS))})")
    con.executemany(f"INSERT INTO core.r35_etudes VALUES ({', '.join('?' * len(R.ETUDES_COLS))})", [[e[k] for k in sorted(R.ETUDES_COLS)] for e in etu])
    shown = R.etudes(con)
    if [e["titre"] for e in shown] != ["Titre <b>A</b>"]:
        bad.append(f"the method page lists {[e['titre'] for e in shown]} (dated and checked rows only)")
    # method page: escaped, https links only, the synthesis and the three controls
    import suptracker.robustesse as RJm
    mr = load(ROOT / "suptracker" / "methode_robustesse.py", "suptracker.methode_robustesse_rt", c.src["mr"])
    keep = RJm.etudes
    try:
        rows = [dict(shown[0]), dict(shown[0], titre="Sans lien", url="javascript:alert(1)"), dict(shown[0], apport=HOSTILE)]
        RJm.etudes = lambda con=None: rows  # noqa: E731
        mr.RJ = RJm
        h = mr.etudes_html()
        page = mr.technique()   # owner, 2026-12-15: the controls live on the technical page
    finally:
        RJm.etudes = keep
    if HOSTILE in h or "<b>A</b>" in h or "javascript:" in h or 'href="https://a.example/x"' not in h \
            or "Ce que disent les études récentes" not in h or h not in page or not all(mr.esc(x) in h for x in mr.SYNTHESE):
        bad.append("method page: studies unescaped, a non-https link, or the section missing")
    if "Trois contrôles" not in page or "LIFT" not in page or "modèle d'IA" not in page:
        bad.append("method page: the LIFT control or its limits are not said")
    # page: the youth fact and the LIFT line with its limits, inside « Détail du calcul ». Since 28 December 2026 the fact is the
    # job's reviewed profession (embauches.py, its own red team redteam_embauches.py), never the block's own « embauches »
    names = ("ROB_REGIME", "ROB_SCEN", "ROB_CONF", "robNum", "ROB_MOIS", "robMois", "EMB_MOTS", "EMB_LUES", "EMB_SANS", "EMB_METHODE", "embCinq", "embMot", "embSigne", "embEcart", "embFourchette", "embDepuis", "embHors", "robEmbauches", "ROB_REPERE",
             "robFaits", "robustesseCard") + MANQUE_NAMES + ECH_NAMES
    prog = STUB + "\n".join(top(c.js, n) for n in names) + """
      const D = JSON.parse(require('fs').readFileSync(0, 'utf8'));
      process.stdout.write(JSON.stringify(D.map((x) => robustesseCard(x))));"""
    fait = {"palier": "moins", "base": "2019", "reference": "2022-11", "debut": "2025-04", "mois": "2026-03",
            "professions": [{"pcs": "1", "libelle": HOSTILE, "palier": "moins", "depuis": "baisse", "jeunes": {"bas": -0.25, "haut": -0.2, "reference": -0.4}}]}
    cards = node(prog, [json.loads(json.dumps(b)) for b in ({**blocks["full"], "embauches": fait}, blocks["no_demand"], blocks["disagree"])])
    if cards is not None:
        full, two, none = cards
        head, _, det = full.partition("<summary>Détail du calcul</summary>")
        if "Embauches de jeunes en CDI (21-29 ans)\u00a0: <strong>moins qu'en 2019</strong>" not in det or "un effet prouvé de l'IA" not in det or "Embauches" in head:
            bad.append("the youth hiring fact is missing from « Détail du calcul » (PR R1: three plain lines lead the card) (word, year, caveat)")
        lb = blocks["full"]["lift"]
        liftp = det.partition("Contrôle avec l'indice du LIFT")[2].partition("</p>")[0]    # PR R1: other lines name the LIFT too
        if f"Selon le LIFT, plus exposé que {round(lb['rang_lift'] * 100)} %" not in det or "n'entre pas dans le score" not in liftp \
                or not all(x in det for x in ("modèle d'IA", "avril 2026", "salariés")):
            bad.append("the LIFT line or its limits are missing from « Détail du calcul »")
        if HOSTILE in full or esc_html(HOSTILE) not in det:
            bad.append("the profession is unescaped")
        if "Embauches" in two:
            bad.append("the ROME sheet's own profession is still shown")
        if "LIFT" in none:
            bad.append("a LIFT line without a LIFT block")
    info = ""
    real = ROOT / "data" / "sources" / R.LIFT_ZIP
    if real.exists():
        rl_ = R.read_lift(real)
        import csv as _csv
        with zipfile.ZipFile(real) as z:
            def rd(name):
                n = next(x for x in z.namelist() if x.endswith(name))
                return list(_csv.DictReader(io.TextIOWrapper(z.open(n), encoding="utf-8")))
            der = rd("derived/metiers_rome_exposition.csv")
            pe = {r["pcs"]: r for r in rd("derived/professions_exposition.csv")}
        # the pack's own derived table (built by its author, independently) as the oracle of the series picked per sheet
        diff = []
        for r in der:
            keys = [k for k in (R.lift_serie(rl_, a, b) for a, b, _ in rl_["principales"].get(r["rome"], [])) if k]
            mine = rl_["series"][keys[0]].get("jeunes") if keys else None
            th = pe.get(r["pcs_tableau"], {}).get("tendance_cdi_21_29_2026-03")
            th = float(th) if th else None
            if (mine is None) != (th is None) or (mine is not None and abs(mine - th) > 1e-9) \
                    or abs(rl_["fiches"][r["rome"]]["centile"] - float(r["centile_fiche"])) > 1e-6:
                diff.append(r["rome"])
        if len(rl_["fiches"]) != 1584 or diff:
            bad.append(f"real pack: {len(rl_['fiches'])} sheets, {len(diff)} sheets differ from the pack's derived table {diff[:3]}")
        info = f"; real pack: {len(rl_['fiches'])} sheets, {len(der) - len(diff)}/{len(der)} youth trends equal to the pack's derived table"
        if c.real and c.db:
            src, p = R._src(duckdb.connect(str(c.db), read_only=True))
            if src is not None:
                stored = {m: json.loads(d) for m, d in src.execute(f"SELECT met_id, data FROM {p}r35_metier").fetchall()}
                withl = {m: d for m, d in stored.items() if d.get("lift")}
                rk = {m: d for m, d in withl.items() if d["lift"].get("centile") is not None and (d.get("composantes") or {}).get("exposition") is not None}
                ro2 = oracle_ranks({m: d["composantes"]["exposition"] for m, d in rk.items()})
                rl2 = oracle_ranks({m: d["lift"]["centile"] for m, d in rk.items()})
                wrong = [m for m, d in rk.items() if abs(d["lift"]["rang_oit"] - ro2[m]) > 1e-3 or abs(d["lift"]["rang_lift"] - rl2[m]) > 1e-3
                         or d["confiance"]["accord_sources"] > d["lift"]["accord"] + 1e-9
                         or any(abs(f["centile"] - round(rl_["fiches"][f["rome"]]["centile"], 1)) > 1e-9 for f in d["lift"]["fiches"])]
                if wrong or not rk:
                    bad.append(f"real: {len(wrong)} stored LIFT blocks differ {wrong[:3]}" if rk else "real: no LIFT block stored: rebuild the warehouse")
                xs, ys = [ro2[m] for m in rk], [rl2[m] for m in rk]
                rho = 0.0
                if len(rk) > 1:          # a warehouse built before model 2027.3 has no LIFT block: said above, never a crash
                    mx, my = statistics.fmean(xs), statistics.fmean(ys)
                    rho = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / (sum((x - mx) ** 2 for x in xs) * sum((y - my) ** 2 for y in ys)) ** 0.5
                young = sum(1 for d in withl.values() if d["lift"].get("jeunes_min") is not None)
                info += (f"; stored: {len(withl)} jobs with LIFT rows, {len(rk)} ranked, Spearman OIT/LIFT {rho:.2f}, "
                         f"{sum(1 for d in rk.values() if d['lift']['ecart_rang'] > 0.15)} more than 15 points apart, "
                         f"{young} with a youth hiring trend; studies on the method page: {len(R.etudes(duckdb.connect(str(c.db), read_only=True)))}")
    return not bad, f"differences {bad[:4]}{info}"


# ---------------------------------------------------------------------------------------- LIFT checked against hiring
def own_spearman(a, b):
    def rk(x):
        pos = {}
        for i, v in enumerate(sorted(x)):
            pos.setdefault(v, []).append(i)
        return [statistics.fmean(pos[v]) for v in x]
    ra, rb = rk(a), rk(b)
    n = len(a)
    ma, mb = sum(ra) / n, sum(rb) / n
    cov = sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
    return cov / (sum((x - ma) ** 2 for x in ra) * sum((y - mb) ** 2 for y in rb)) ** 0.5


def own_quantile(v, p):
    v = sorted(v)
    x = (len(v) - 1) * p
    i = int(x)
    return v[i] + (v[min(i + 1, len(v) - 1)] - v[i]) * (x - i)


def own_validation(blocks, lift):
    """Own reading: each sheet's exposure = the mean over the jobs listing it; a profession = the sheets whose main profession it is."""
    sheet = {}
    for b in blocks.values():
        e = (b.get("composantes") or {}).get("exposition")
        for f in ((b.get("lift") or {}).get("fiches") or []) if e is not None else []:
            sheet.setdefault(f["rome"], []).append(e)
    prof = {}
    for rome, ex in sheet.items():
        for p03, ese, _part in lift["principales"].get(rome, []):
            k = next((c for c in [p03, *ese.split()] for c in (c, lift["agregat"].get(c)) if c in lift["series"]), None)
            if k and rome in lift["fiches"]:
                prof.setdefault(k, []).append((sum(ex) / len(ex), lift["fiches"][rome]["centile"]))
    rows = [(sum(a for a, _ in v) / len(v), sum(b for _, b in v) / len(v), lift["series"][k]["jeunes"], lift["series"][k]["age_30_49"])
            for k, v in sorted(prof.items()) if lift["series"][k].get("jeunes") is not None and lift["series"][k].get("age_30_49") is not None]
    if len(rows) < 20:
        return None
    oit, lc, y, m = (list(t) for t in zip(*rows))
    order = sorted(range(len(lc)), key=lambda i: lc[i])
    rl = [0.0] * len(lc)
    for v in set(lc):                                 # LIFT ranks, ties averaged, 0 .. n-1
        idx = [p for p, i in enumerate(order) if lc[i] == v]
        for i in (i for i in range(len(lc)) if lc[i] == v):
            rl[i] = statistics.fmean(idx)
    mix = [(o + own_quantile(oit, r / (len(lc) - 1))) / 2 for o, r in zip(oit, rl)]
    top = lambda x, z: statistics.median([b for a, b in zip(x, z) if a >= own_quantile(x, 0.8)])  # noqa: E731
    bot = lambda x, z: statistics.median([b for a, b in zip(x, z) if a <= own_quantile(x, 0.2)])  # noqa: E731
    return {"n": len(rows), "oit": own_spearman(oit, y), "lift": own_spearman(lc, y), "mix": own_spearman(mix, y),
            "rel_oit": own_spearman(oit, [a - b for a, b in zip(y, m)]), "rel_lift": own_spearman(lc, [a - b for a, b in zip(y, m)]),
            "top_l": top(lc, y), "bot_l": bot(lc, y), "top_o": top(oit, y), "bot_o": bot(oit, y), "mid_top": top(lc, m), "mid_bot": bot(lc, m)}


def crafted_validation(n_prof=60, seed=14):
    """Professions with 1-3 sheets, sheets shared by jobs of different exposures, tied centiles and exposures, a profession
    without a 30-49 series (left out), a sheet read through a grouped profession row."""
    rnd = random.Random(seed)
    lift = {"fiches": {}, "principales": {}, "series": {}, "agregat": {"9X": "P0"}, "mois": "2026-03", "reference": "2022-11"}
    blocks = {}
    for p in range(n_prof):
        pcs = f"P{p}"
        lift["series"][pcs] = {"jeunes": round(rnd.uniform(-0.5, 0.3), 3), "age_30_49": round(rnd.uniform(-0.5, 0.3), 3)}
        for s in range(rnd.randint(1, 3)):
            rome = f"R{p}_{s}"
            lift["fiches"][rome] = {"centile": float(rnd.choice([10, 25, 50, 50, 75, 90]) + p % 7), "indice": 0.1, "intitule": rome}
            lift["principales"][rome] = [("9X" if p == 0 else pcs, "", 1.0)]
            for j in range(rnd.randint(1, 2)):
                blocks[f"M{p}_{s}_{j}"] = {"composantes": {"exposition": round(rnd.choice([0.2, 0.35, 0.5, 0.5, 0.65]) + p / 1000, 3)},
                                           "lift": {"fiches": [{"rome": rome, "centile": lift["fiches"][rome]["centile"]}]}}
    lift["series"]["P1"].pop("age_30_49")
    blocks["no_exposure"] = {"composantes": {"exposition": None}, "lift": {"fiches": [{"rome": "R2_0", "centile": 1.0}]}}
    return blocks, lift


VAL_CASES = [  # (name, validation dict, expected sentence parts, forbidden parts)
    ("pareil", {"n_professions": 115, "mois": "2026-03", "reference": "2022-11", "part": 0.2,
                "jeunes": {"oit": -0.3425, "lift": -0.3601, "mix": -0.3691}, "jeunes_moins_30_49": {"oit": -0.0047, "lift": -0.0205},
                "ecart_lift_oit_ic95": [-0.13, 0.098], "jeunes_plus_exposes": {"lift": -0.2693, "oit": -0.2693},
                "jeunes_moins_exposes": {"lift": -0.1398, "oit": -0.159}, "age_30_49_plus_exposes": -0.2849, "age_30_49_moins_exposes": -0.1189},
     ["de novembre 2022 à mars 2026, dans 115 professions", "plus ses embauches de jeunes ont baissé", "presque le même",
      "−0,34 avec l'OIT, −0,36 avec LIFT", "ne fait guère mieux (−0,37)", "ont perdu 27 % de leurs embauches de jeunes",
      "en ont perdu 14 %", "une baisse de 28 % contre une baisse de 12 %", "touche donc tous les âges", "LIFT reste un contrôle"],
     ["plus net avec", "plus marqué chez les jeunes"]),
    ("lift_mieux", {"n_professions": 90, "mois": "2026-09", "reference": "2022-11", "part": 0.2,
                    "jeunes": {"oit": -0.12, "lift": -0.51, "mix": -0.60}, "jeunes_moins_30_49": {"oit": -0.05, "lift": -0.31},
                    "ecart_lift_oit_ic95": [-0.55, -0.2], "jeunes_plus_exposes": {"lift": -0.4, "oit": -0.2},
                    "jeunes_moins_exposes": {"lift": 0.05, "oit": -0.1}, "age_30_49_plus_exposes": -0.1, "age_30_49_moins_exposes": -0.08},
     ["septembre 2026", "plus net avec LIFT", "fait un peu mieux (\u22120,60)", "en ont gagné 5 %", "plus marqué chez les jeunes"],
     ["presque le même", "tous les âges", "ne fait guère mieux"]),
    ("faible", {"n_professions": 40, "mois": "<b>x</b>", "reference": "2022-11", "part": 0.2,
                "jeunes": {"oit": -0.02, "lift": 0.04, "mix": 0.01}, "jeunes_moins_30_49": {"oit": 0.2, "lift": 0.25},
                "ecart_lift_oit_ic95": [-0.2, 0.3], "jeunes_plus_exposes": {"lift": -0.1, "oit": -0.1},
                "jeunes_moins_exposes": {"lift": -0.1, "oit": -0.1}, "age_30_49_plus_exposes": 0.02, "age_30_49_moins_exposes": -0.03},
     ["Le lien entre l'exposition et les embauches des jeunes est faible", "&lt;b&gt;x&lt;/b&gt;", "ne suivent pas la même tendance",
      "\u22120,02 avec l'OIT, 0,04 avec LIFT",
      "une hausse de 2 % contre une baisse de 3 %"],
     ["<b>x</b>", "plus ses embauches de jeunes ont baissé", "Le recul", "sens contraire"]),
    # Codex (PR 134): a strong POSITIVE pair of links is said as such, never « faible »
    ("positif", {"n_professions": 60, "mois": "2027-03", "reference": "2022-11", "part": 0.2,
                 "jeunes": {"oit": 0.65, "lift": 0.70, "mix": 0.71}, "jeunes_moins_30_49": {"oit": 0.02, "lift": 0.03},
                 "ecart_lift_oit_ic95": [-0.1, 0.2], "jeunes_plus_exposes": {"lift": 0.2, "oit": 0.18},
                 "jeunes_moins_exposes": {"lift": -0.05, "oit": -0.04}, "age_30_49_plus_exposes": 0.15, "age_30_49_moins_exposes": -0.02},
     ["plus ses embauches de jeunes ont augmenté", "presque le même", "suivent la même tendance"],
     ["faible", "Le recul", "ont baissé", "sens contraire"]),
    # ... and a divergent pair (one measure down, the other up) as a contradiction
    ("divergent", {"n_professions": 60, "mois": "2027-03", "reference": "2022-11", "part": 0.2,
                   "jeunes": {"oit": -0.40, "lift": 0.30, "mix": -0.05}, "jeunes_moins_30_49": {"oit": -0.3, "lift": 0.2},
                   "ecart_lift_oit_ic95": [0.4, 0.9], "jeunes_plus_exposes": {"lift": 0.1, "oit": -0.3},
                   "jeunes_moins_exposes": {"lift": -0.1, "oit": 0.05}, "age_30_49_plus_exposes": -0.1, "age_30_49_moins_exposes": -0.1},
     ["ne disent pas la même chose", "Elles vont en sens contraire : \u22120,40 avec l'OIT, 0,30 avec LIFT", "ne suivent pas la même tendance"],
     ["faible", "Le recul", "plus net avec", "ont baissé"]),
]


@check("RB14 LIFT against hiring (owner, 2026-11-29): own recomputation per profession, the page's figures read and its sentences follow them")
def rb14(c: Ctx):
    R = c.R()
    bad = []
    blocks, lift = crafted_validation()
    v, o = R.lift_validation(blocks, lift), own_validation(blocks, lift)
    if v is None or o is None:
        return False, f"no validation on the crafted data: {v} {o}"
    pairs = [("n", v["n_professions"]), ("oit", v["jeunes"]["oit"]), ("lift", v["jeunes"]["lift"]), ("mix", v["jeunes"]["mix"]),
             ("rel_oit", v["jeunes_moins_30_49"]["oit"]), ("rel_lift", v["jeunes_moins_30_49"]["lift"]),
             ("top_l", v["jeunes_plus_exposes"]["lift"]), ("bot_l", v["jeunes_moins_exposes"]["lift"]), ("top_o", v["jeunes_plus_exposes"]["oit"]),
             ("bot_o", v["jeunes_moins_exposes"]["oit"]), ("mid_top", v["age_30_49_plus_exposes"]), ("mid_bot", v["age_30_49_moins_exposes"])]
    for k, got in pairs:
        if got is None or abs(got - o[k]) > 6e-5:
            bad.append(f"{k}: {got} != {o[k]:.4f}")
    if o["n"] != 59:
        bad.append(f"crafted professions {o['n']} (60 minus the one without a 30-49 series)")
    ic = v["ecart_lift_oit_ic95"]
    if not ic or not ic[0] <= v["jeunes"]["lift"] - v["jeunes"]["oit"] + 0.02 or ic[0] > ic[1] or R.lift_validation(blocks, lift) != v:
        bad.append(f"resampled interval {ic} (bounds, order, same seed = same answer)")
    small, slift = crafted_validation(n_prof=15)
    if R.lift_validation(small, slift) is not None:
        bad.append("a figure from fewer than 20 professions")
    # the page: figures read, sentences that follow them, escaped
    import suptracker.robustesse as RJm
    mr = load(ROOT / "suptracker" / "methode_robustesse.py", "suptracker.methode_robustesse_rt", c.src["mr"])
    keep = RJm.validation
    try:
        for name, val, want, never in VAL_CASES:
            RJm.validation = lambda con=None, cle="lift_embauches", _v=val: _v if cle == "lift_embauches" else None  # noqa: E731
            mr.RJ = RJm
            h = mr.validation_html()
            miss = [w for w in want if w not in h]
            extra = [w for w in never if w in h]
            if miss or extra or re.search(r"chance", h, re.I):
                bad.append(f"page « {name} »: missing {miss}, unexpected {extra}")
        RJm.validation = lambda con=None, cle="lift_embauches": None  # noqa: E731
        if mr.validation_html() != "":
            bad.append("a section without a stored check")
        RJm.validation = lambda con=None, cle="lift_embauches": VAL_CASES[0][1] if cle == "lift_embauches" else None  # noqa: E731
        if mr.validation_html() not in mr.technique() or "Notre vérification avec les embauches" not in mr.technique():
            bad.append("the section is not on the method page")
    finally:
        RJm.validation = keep
    info = ""
    if c.real and c.db:
        import duckdb
        src, p = R._src(duckdb.connect(str(c.db), read_only=True))
        stored = R.validation(duckdb.connect(str(c.db), read_only=True))
        if src is None or stored is None:
            bad.append("real: no stored check: rebuild the warehouse")
        else:
            blk = {m: json.loads(d) for m, d in src.execute(f"SELECT met_id, data FROM {p}r35_metier").fetchall()}
            rl = R.read_lift(ROOT / "data" / "sources" / R.LIFT_ZIP)
            again, own = R.lift_validation(blk, rl), own_validation(blk, rl)
            if json.loads(json.dumps(again, sort_keys=True)) != stored:
                bad.append("real: the stored check is not the one the stored blocks give")
            if abs(stored["jeunes"]["oit"] - own["oit"]) > 6e-5 or abs(stored["jeunes"]["lift"] - own["lift"]) > 6e-5:
                bad.append(f"real: correlations {stored['jeunes']} != own {own['oit']:.4f} {own['lift']:.4f}")
            info = (f"; real: {stored['n_professions']} professions, young hiring vs OIT {stored['jeunes']['oit']}, LIFT {stored['jeunes']['lift']}, "
                    f"mix {stored['jeunes']['mix']}, LIFT-OIT interval {stored['ecart_lift_oit_ic95']}, young minus 30-49: {stored['jeunes_moins_30_49']}")
    return not bad, f"differences {bad[:4]}{info}"


def own_manque(b: dict) -> str | None:
    """The red team's own reading of why a job has no level (owner, 2026-11-29), from its stored figures only."""
    if b.get("score"):
        return None
    k, cf = b.get("composantes") or {}, b.get("confiance") or {}
    if k.get("ia") is None:
        return "ia_inconnue"
    if k.get("demande") is None:
        return "demande_inconnue"
    if not b.get("arbitrage") and k.get("cedefop") is not None and k.get("m2030") is not None \
            and 1 - abs(k["cedefop"] - k["m2030"]) / 50 < 0.4:
        return "demande_desaccord"
    for key, name in (("couverture", "couverture"), ("donnees_observees", "liens_indirects"), ("fraicheur", "sources_anciennes"),
                      ("accord_sources", "rangs_desaccord")):
        if cf.get(key, 1.0) < 0.4:
            return name
    return None


def words_over(text: str, limit: int = 30) -> list[str]:
    return [x.strip() for x in re.split(r"(?<=[.!?])\s+", text) if len(re.findall(r"[\wÀ-ÿ'’]+", x)) > limit]


@check("RB15 why no level (owner, 2026-11-29): own reading of each job's reason, texts for every key, short sentences, escaped")
def rb15(c: Ctx):
    R = c.R()
    bad = []
    for (name, d), oe, us in [(x, o, u) for x in crafted().items() for o in (None, OECD) for u in (None, USAGE)]:
        for ced in (CED, {}):
            got = R.job(d, AUG, ced, oe, None, us)
            exp = own_manque(got)
            if (got["score"] is None) != (got.get("manque") is not None) or got.get("manque") != exp:
                bad.append(f"{name}: reason {got.get('manque')} vs {exp} (score {got['score']})")
    for name, ced, want in (("disagree", CED, "demande_desaccord"), ("no_demand", {}, "demande_inconnue"), ("no_aug", CED, "ia_inconnue")):
        if R.job(crafted()[name], AUG, ced).get("manque") != want:
            bad.append(f"{name}: not « {want} »")
    # neither an AI exposure nor a demand source: the AI comes first in the fixed order
    if R.job({"ia": crafted()["no_aug"]["ia"], "emploi2030": [], "bmo": None}, AUG, {}).get("manque") != "ia_inconnue":
        bad.append("with nothing known, the reason is not the first one of the fixed order")
    if R.job(crafted()["full"], AUG, CED).get("manque") is not None:
        bad.append("a scored job carries a reason")
    if list(R.MANQUE) != ["ia_inconnue", "demande_inconnue", "demande_desaccord", "couverture", "liens_indirects",
                          "sources_anciennes", "rangs_desaccord"]:
        bad.append(f"the job reasons changed: {R.MANQUE}")
    # the page: a text for every key of both modules, a short line in the tile, a sentence on the card, never a figure; an
    # unknown or inherited key (constructor) says nothing more than « données insuffisantes »
    from suptracker import robustesse_formation as RF
    keys = sorted(set(R.MANQUE) | set(RF.MANQUE))
    names = ("ROB_REGIME", "ROB_SCEN", "ROB_CONF", "robNum", "ROB_MOIS", "robMois", "EMB_MOTS", "EMB_LUES", "EMB_SANS", "EMB_METHODE", "embCinq", "embMot", "embSigne", "embEcart", "embFourchette", "embDepuis", "embHors", "robEmbauches", "ROB_REPERE",
             "robFaits", "robustesseTile", "ROB_PAS_RISQUE", "robustesseCard") + MANQUE_NAMES + ECH_NAMES
    if not all(top(c.js, n) for n in names):
        return False, "a renderer is missing from app.js"
    prog = STUB + "\n".join(top(c.js, n) for n in names) + """
      const D = JSON.parse(require('fs').readFileSync(0, 'utf8'));
      const texts = D.keys.map((k) => [k, robManque(k, "metier"), robManque({ cle: k, metiers: {} }, "formation")]);
      const plus = robManque({ cle: "plusieurs", metiers: { demande_desaccord: 2, ia_inconnue: 1, "x<b>": 3 } }, "formation");
      process.stdout.write(JSON.stringify({ texts, plus, html: robManqueHtml(plus),
        tile: robustesseTile(D.n), card: robustesseCard(D.n), tileH: robustesseTile(D.h), cardH: robustesseCard(D.h),
        tileC: robustesseTile(D.k), cardC: robustesseCard(D.k), none: robManque(null, "metier") }));"""
    none = json.loads(json.dumps(R.job(crafted()["disagree"], AUG, CED)))
    out = node(prog, {"keys": keys, "n": none, "h": dict(none, manque=HOSTILE), "k": dict(none, manque="constructor")})
    if out is None:
        return not bad, f"node absent: page not checked; differences {bad[:4]}"
    for k, m, f in out["texts"]:
        if not m or not f:
            bad.append(f"no text for « {k} »")
            continue
        for t in (m["long"], f["long"], m["court"]):
            if words_over(t) or re.search(r"\d", t.replace("2030", "")) or re.search(r"\b(?:tu|ton|ta|tes|toi)\b|chance|garanti|probabilit", t, re.I):
                bad.append(f"« {k} »: a long sentence, a figure or a forbidden word: {t}")
        if not m["long"].startswith("Pour ce métier, ") or not f["long"].startswith("Pour les métiers de cette formation, ") \
                or not m["long"].endswith("Nous préférons ne pas donner de niveau.") or not f["long"].endswith("Nous préférons ne pas donner de message."):
            bad.append(f"« {k} »: the sentence does not name its subject or the decision")
    p = out["plus"]
    if p["detail"] != ["2 métiers : les deux sources sur l'emploi de demain se contredisent",
                       "1 métier : pas de mesure publiée de l'exposition à l'IA"] or "<b>" in out["html"] \
            or "<li>2 métiers : les deux sources sur l&#39;emploi de demain se contredisent</li>" not in out["html"]:
        bad.append(f"« plusieurs » does not list each reason's count, or leaks: {p['detail']}")
    tile, card = out["tile"].replace("&#39;", "'"), out["card"].replace("&#39;", "'")
    if "données insuffisantes : les deux sources sur l'emploi de demain se contredisent" not in tile:
        bad.append("the tile does not say why")
    if "Cedefop" not in card or "Les métiers en 2030" not in card or "Données insuffisantes" not in card:
        bad.append("the card does not name the two sources")
    for h in (out["tileH"], out["cardH"], out["tileC"], out["cardC"]):
        if "<img" in h or "undefined" in h or "Pour ce métier" in h or "données insuffisantes :" in h:
            bad.append("an unknown reason is shown or leaks")
        if "onnées insuffisantes" not in h:
            bad.append("an unknown reason hides « données insuffisantes »")
    if out["none"] is not None:
        bad.append("a reason without a key")
    real = ""
    if c.real and c.db:
        import duckdb
        from suptracker import rapports as RP
        tc = duckdb.connect(str(RP.textes_path(c.db)), read_only=True)
        try:
            jobs = {m: json.loads(d) for m, d in tc.execute("SELECT met_id, data FROM r35_metier").fetchall()}
        finally:
            tc.close()
        if all("manque" not in b for b in jobs.values()):
            return not bad, f"differences {bad[:4]}; real: stored before the reason existed (rebuild the warehouse)"
        n: dict = {}
        for m, b in jobs.items():
            k = b.get("composantes") or {}
            near = k.get("cedefop") is not None and k.get("m2030") is not None and abs(abs(k["cedefop"] - k["m2030"]) - 30) < 0.15
            if (b.get("score") is None) != (b.get("manque") is not None) or (not near and b.get("manque") != own_manque(b)):
                bad.append(f"real {m}: {b.get('manque')} vs {own_manque(b)}")
            if b.get("manque"):
                n[b["manque"]] = n.get(b["manque"], 0) + 1
        real = f"; real: {n}"
    return not bad, f"differences {bad[:4]}{real}"


# ------------------------------------------------------------------------------- RB16 Dares arbitration (owner, 2026-12-09)
def own_ranks(vals: dict) -> dict:
    """0-1 ranks, ties at the mean of their positions: (number strictly below + (number equal - 1) / 2) / (n - 1)."""
    v = list(vals.values())
    n = len(v)
    return {k: (sum(1 for y in v if y < x) + (sum(1 for y in v if y == x) - 1) / 2) / (n - 1) if n > 1 else 0.5
            for k, x in vals.items()}


def own_window(emp: dict):
    last = max(y for s in emp.values() for y in s)
    fin = [last - 2, last - 1, last]
    return [y - 10 for y in fin], fin


def own_growth(fams, emp, debut, fin):
    used = [f for f in sorted(set(fams)) if f in emp and all(y in emp[f] for y in debut + fin)]
    if not used:
        return None
    a = sum(sum(emp[f][y] for y in debut) / len(debut) for f in used)
    b = sum(sum(emp[f][y] for y in fin) / len(fin) for f in used)
    return (b / a - 1, used) if a > 0 else None


def own_arbitrages(blocks: dict, fams: dict, emp: dict) -> dict:
    """The red team's own reading of the rule: growth over the window, ranks among the jobs having both demand sources and a
    growth, the source whose rank is nearer the observed one by at least 0.10, only for the jobs whose sources disagree."""
    debut, fin = own_window(emp)
    gr = {}
    for m, b in blocks.items():
        k = b.get("composantes") or {}
        if k.get("cedefop") is not None and k.get("m2030") is not None:
            g = own_growth(fams.get(m, []), emp, debut, fin)
            if g:
                gr[m] = g
    if len(gr) < 3:
        return {}
    ro, rc = own_ranks({m: g[0] for m, g in gr.items()}), own_ranks({m: blocks[m]["composantes"]["cedefop"] for m in gr})
    rm = own_ranks({m: blocks[m]["composantes"]["m2030"] for m in gr})
    out = {}
    for m in gr:
        if blocks[m].get("manque") != "demande_desaccord":
            continue
        dc, dm = abs(ro[m] - rc[m]), abs(ro[m] - rm[m])
        if abs(dc - dm) >= 0.10:
            out[m] = ("cedefop" if dc < dm else "m2030", round(gr[m][0], 4), gr[m][1], debut, fin)
        else:
            out.setdefault("_marge", []).append(m)
    return out


def crafted_arbitrage(n=40, seed=16):
    rnd = random.Random(seed)
    emp = {}
    for i in range(30):
        f = f"F{i:02d}Z"
        base, slope = rnd.uniform(5, 300), rnd.uniform(-0.04, 0.05)
        emp[f] = {y: round(base * (1 + slope) ** (y - 2004), 3) for y in range(2004, 2025)}
    emp["F05Z"].pop(2013)                                   # a family lacking a year of the window: left out
    emp["F06Z"] = {y: 10.0 for y in range(2004, 2020)}      # a series stopping before the window's end: left out
    blocks, fams = {}, {}
    for j in range(n):
        ced, m30 = round(rnd.uniform(0, 100), 1), round(rnd.choice([rnd.uniform(0, 100), 50.0]), 1)
        if j == 0:
            ced = m30 = None                                  # no demand pair: not in the ranks
        blocks[f"M{j}"] = {"composantes": {"cedefop": ced, "m2030": m30},
                           "manque": "demande_desaccord" if ced is not None and abs(ced - m30) > 30 else None}
        fams[f"M{j}"] = rnd.sample(sorted(emp), rnd.randint(0, 3))
    fams["M1"] = ["F05Z", "F06Z"]                             # only unusable families: no growth
    return blocks, fams, emp


def own_demand(k: dict, src: str | None) -> float | None:
    parts = [(k.get("cedefop"), 0.5, "cedefop"), (k.get("m2030"), 0.3, "m2030"), (k.get("tension"), 0.2, "bmo")]
    parts = [(v, w) for v, w, n in parts if v is not None and not (src and n == {"cedefop": "m2030", "m2030": "cedefop"}[src])]
    return sum(v * w for v, w in parts) / sum(w for _, w in parts) if parts else None


@check("RB16 Dares arbitration (owner, 2026-12-09): own re-derivation, the other source left out, confidence « réduite » said")
def rb16(c: Ctx):
    R = c.R()
    bad = []
    blocks, fams, emp = crafted_arbitrage()
    got, exp = R.arbitrages(blocks, fams, emp), own_arbitrages(blocks, fams, emp)
    if not exp.pop("_marge", None):
        bad.append("the fixture has no job left out by the margin")
    if set(got) != set(exp):
        bad.append(f"arbitrated jobs {sorted(got)} vs {sorted(exp)}")
    for m in set(got) & set(exp):
        a, (src, g, used, debut, fin) = got[m], exp[m]
        if (a["source"], a["croissance_observee"], a["familles"], a["annees_debut"], a["annees_fin"]) != (src, g, used, debut, fin):
            bad.append(f"{m}: {a['source']} {a['croissance_observee']} {a['familles']} vs {src} {g} {used}")
    if not exp or not any(e[0] == "cedefop" for e in exp.values()) or not any(e[0] == "m2030" for e in exp.values()):
        bad.append("the fixture does not exercise both sources")
    d341 = {"codes": [{"rome": "M1707", "fap2021": [{"code": "R4X90b", "fap228": "R4X90"}, {"code": "R4X90a", "fap228": "R4X90"},
                                                    {"code": "R2Z80", "fap228": "R2Z80"}, {"code": "X0Z00", "fap228": None}]}]}
    if R.job_fams(d341) != ["R2Z80", "R4X90"]:
        bad.append(f"families read at the 341 level: {R.job_fams(d341)}")
    if R.arbitrages(blocks, fams, {}) or R.arbitrages({m: blocks[m] for m in ("M2", "M3")}, fams, emp):
        bad.append("an arbitration with no series or fewer than three ranked jobs")
    # per job: the other source out of the demand (S2 and S3), agreement 0.4, « reduite » only when shown, Dares among the sources
    d = crafted()["disagree"]
    d3 = dict(d, emploi2030=[{"absent": False, "milliers": {"emploi_2019": 100, "postes": 0, "deseq_ref": 0, "deseq_bas_carbone": 40}}])
    base = R.job(d, AUG, CED)
    if base.get("manque") != "demande_desaccord" or base.get("arbitrage") or "dares" in base["sources"]:
        bad.append("a job not arbitrated changed")
    for src in ("cedefop", "m2030"):
        for dd in (d, d3):
            b = R.job(dd, AUG, CED, arbitrage={"source": src})
            k, cf = b["composantes"], b["confiance"]
            want = own_demand(k, src)
            if want is None or k["demande"] is None or abs(k["demande"] - want) > 0.15:
                bad.append(f"{src}: demand {k['demande']} vs own {want}")
            if cf["accord_sources"] != 0.4 or (b["score"] is not None) != (cf["niveau"] == "reduite") or b.get("manque"):
                bad.append(f"{src}: confidence {cf} manque {b.get('manque')}")
            if "dares" not in b["sources"] or (b.get("arbitrage") or {}).get("source") != src:
                bad.append(f"{src}: the block does not carry the arbitration")
            if src == "cedefop" and b["scenarios"] and b["scenarios"]["S3"] != b["scenarios"]["S2"]:
                bad.append("Cedefop kept: the low-carbon variant of Métiers 2030 still moves S3")
    # the page: the card says « Confiance réduite », the source kept, the observed growth and years; the other row « écartée »;
    # the tile carries « confiance réduite »; hostile fields leak nothing; a job not arbitrated says none of it
    names = ("ROB_REGIME", "ROB_SCEN", "ROB_CONF", "robNum", "ROB_MOIS", "robMois", "EMB_MOTS", "EMB_LUES", "EMB_SANS", "EMB_METHODE", "embCinq", "embMot", "embSigne", "embEcart", "embFourchette", "embDepuis", "embHors", "robEmbauches", "ROB_REPERE",
             "robFaits", "robustesseTile", "ROB_PAS_RISQUE", "robustesseCard") + MANQUE_NAMES + ECH_NAMES
    if not all(top(c.js, n) for n in names):
        return False, "a renderer is missing from app.js"
    prog = STUB + "\n".join(top(c.js, n) for n in names) + """
      const D = JSON.parse(require('fs').readFileSync(0, 'utf8'));
      const r = (b) => ({ card: robustesseCard(b), tile: robustesseTile(b) });
      process.stdout.write(JSON.stringify({ c: r(D.c), m: r(D.m), plain: r(D.p), h1: robArbitrage(D.h1), h2: robArbitrage(D.h2) }));"""
    ech = {"central": "robuste", "scenarios": {"S1": "robuste", "S2": "robuste", "S3": "robuste"}, "n_metiers": 900}
    arb = {"croissance_observee": 0.123, "annees_debut": [2012, 2013, 2014], "annees_fin": [2022, 2023, 2024]}
    bc = dict(R.job(d, AUG, CED, arbitrage=dict(arb, source="cedefop")), echelle=ech)
    bm = dict(R.job(d, AUG, CED, arbitrage=dict(arb, source="m2030", croissance_observee=-0.05)), echelle=ech)
    plain = dict(R.job(crafted()["full"], AUG, CED), echelle=ech)
    out = node(prog, {"c": json.loads(json.dumps(bc)), "m": json.loads(json.dumps(bm)), "p": json.loads(json.dumps(plain)),
                      "h1": dict(arb, source=HOSTILE), "h2": dict(arb, source="cedefop", annees_debut=[HOSTILE], annees_fin=[HOSTILE])})
    if out is None:
        return not bad, f"node absent: page not checked; differences {bad[:4]}"
    for key, kept, other, g in (("c", "celle du Cedefop", "Métiers 2030 (30 %)", "+12 %"), ("m", "celle de « Les métiers en 2030 »", "Cedefop (50 %)", "−5 %")):
        card, tile = out[key]["card"].replace("&#39;", "'"), out[key]["tile"]
        if "Confiance réduite." not in card or f"Nous avons gardé {kept}" not in card or "emploi observé par la Dares" not in card \
                or f"{g} d'emploi entre 2012-2014 et 2022-2024" not in card or "L'autre source est écartée." not in card:
            bad.append(f"{key}: the card does not say the arbitration")
        rows = [x for x in card.split("<tr>") if "écartée : contredite par l'emploi observé" in x]
        if len(rows) != 1 or other not in rows[0]:
            bad.append(f"{key}: the left-out source's row is not the one marked")
        if "confiance réduite" not in tile:
            bad.append(f"{key}: the tile does not say « confiance réduite »")
        if words_over(re.sub(r"<[^>]+>", " ", card.split("rob-arb")[1].split("</p>")[0])):
            bad.append(f"{key}: a sentence over 30 words")
    if any(x in out["plain"]["card"] + out["plain"]["tile"] for x in ("onfiance réduite", "écartée")):
        bad.append("a job not arbitrated says « réduite » or « écartée »")
    if out["h1"] or "<img" in out["h2"] or "undefined" in out["h2"]:
        bad.append("a hostile arbitration leaks")
    real = ""
    if c.real and c.db:
        import duckdb
        from suptracker import rapports as RP
        tc = duckdb.connect(str(RP.textes_path(c.db)), read_only=True)
        try:
            jobs = {m: json.loads(d) for m, d in tc.execute("SELECT met_id, data FROM r35_metier").fetchall()}
            st = tc.execute("SELECT data FROM r35_validation WHERE cle = 'arbitrage_dares'").fetchone()
        except Exception:  # noqa: BLE001
            jobs, st = {}, None
        finally:
            tc.close()
        arbd = {m: b for m, b in jobs.items() if b.get("arbitrage")}
        if not st:
            return not bad, f"differences {bad[:4]}; real: stored before the arbitration existed (rebuild the warehouse)"
        st = json.loads(st[0])
        emp = R.dares_emploi()
        # the families, read again from the nomenclature tables: the 228-level parent of every 341-level family of the job's ROME
        # codes (Codex, PR #192: the 341 codes were read as they are and « R4X90b » found no series)
        from suptracker import metiers as MT
        wc = duckdb.connect(str(c.db), read_only=True)
        try:
            for m, b in arbd.items():
                romes = [x.get("rome") for x in (MT.detail(wc, m) or {}).get("codes") or [] if x.get("rome")]
                own = {r[0] for r in wc.execute(
                    f"""SELECT DISTINCT f.fap228 FROM core.nomen_rome_fap2021 r JOIN core.nomen_fap2021 f USING (fap341)
                        WHERE r.rome IN ({", ".join("?" * len(romes))}) AND f.fap228 IS NOT NULL""", romes).fetchall()} if romes else set()
                a = b["arbitrage"]
                want = sorted(f for f in own if f in emp and all(y in emp[f] for y in a["annees_debut"] + a["annees_fin"]))
                if want != a["familles"]:
                    bad.append(f"real {m}: families {a['familles']} vs own {want}")
        finally:
            wc.close()
        for m, b in arbd.items():
            a, k = b["arbitrage"], b["composantes"]
            g = own_growth(a["familles"], emp, a["annees_debut"], a["annees_fin"]) if emp else None
            if emp and (g is None or round(g[0], 4) != a["croissance_observee"] or g[1] != a["familles"]):
                bad.append(f"real {m}: growth {a['croissance_observee']} vs own {g}")
            dc, dm = abs(a["rang_observe"] - a["rang_cedefop"]), abs(a["rang_observe"] - a["rang_m2030"])
            if abs(dc - dm) < 0.10 or a["source"] != ("cedefop" if dc < dm else "m2030"):
                bad.append(f"real {m}: source {a['source']} against its own ranks")
            want = own_demand(k, a["source"])
            if k.get("demande") is not None and want is not None and abs(k["demande"] - want) > 0.15:
                bad.append(f"real {m}: demand {k['demande']} vs own {want}")
            if (b["score"] is not None) != (b["confiance"]["niveau"] == "reduite") or b["confiance"]["accord_sources"] > 0.4:
                bad.append(f"real {m}: confidence {b['confiance']}")
        left = sum(1 for b in jobs.values() if b.get("manque") == "demande_desaccord")
        if st["arbitres"] != len(arbd) or st["notes"] != sum(1 for b in arbd.values() if b["score"]) \
                or st["cedefop"] + st["m2030"] != len(arbd) or st["desaccord"] != len(arbd) + left:
            bad.append(f"real: stored counts {st} vs {len(arbd)} arbitrated, {left} still disagreeing")
        if any(b["confiance"]["niveau"] == "reduite" for m, b in jobs.items() if m not in arbd):
            bad.append("real: « réduite » outside the arbitrated jobs")
        real = f"; real: {st}"
    return not bad, f"differences {bad[:4]}{real}"


@check("RB8 mutation test: every seeded bug is caught")
def rb8(c: Ctx):
    targets = {m[4] for m in SOURCE_MUTANTS}
    base_bad = [fn.check_name.split()[0] for fn in CHECKS if fn.check_name.split()[0] in targets and not fn(c)[0]]
    if base_bad:
        return False, f"the unmutated code fails {base_bad}: mutants not counted"
    caught, missed = 0, []
    for kind, name, old, new, target in SOURCE_MUTANTS:
        m = copy.copy(c)
        src = c.js if kind == "js" else c.src[kind]
        if old not in src:
            missed.append(f"{name} (anchor gone)")
            continue
        if kind == "js":
            m.js = src.replace(old, new, 1)
        else:
            m.src = dict(c.src, **{kind: src.replace(old, new, 1)})
        fn = next(f for f in CHECKS if f.check_name.startswith(target + " "))
        try:
            ok = fn(m)[0]
        except Exception:  # noqa: BLE001
            ok = False
        caught += not ok
        if ok:
            missed.append(name)
    return not missed, f"{caught}/{len(SOURCE_MUTANTS)} caught; missed {missed}"


def run(db: Path | None = None, real: bool = False) -> list[dict]:
    c = Ctx(db or ROOT / "data" / "suptracker.duckdb", real)
    out = []
    for fn in CHECKS:
        t = time.time()
        try:
            ok, detail = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, detail = False, f"error {type(e).__name__}: {e}"
        out.append({"check": fn.check_name, "ok": ok, "detail": detail, "s": round(time.time() - t, 1)})
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--db", type=Path, default=ROOT / "data" / "suptracker.duckdb")
    a = ap.parse_args(argv)
    res = run(db=a.db, real=a.real)
    for r in res:
        print(f"{'PASS' if r['ok'] else 'FAIL'} {r['check']} ({r['s']} s)\n     {r['detail']}")
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    sys.exit(main())
