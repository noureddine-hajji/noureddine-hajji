"""Robustesse 2035 (owner's PRD, 2026-11-16): for each JOB first (owner: « métiers d'abord »), how well its skills may keep
their value on the labour market between 2030 and 2035, as an ESTIMATION OF THE MODEL, never a forecast for a person, a
promise or a chance.

The owner lifted, for this feature only, the rule « never one composite score » (2026-11-16), with guardrails: the score
is labelled « estimation du modèle », its components are always shown, the MEDIAN of the three scenarios is shown with the
range between the worst and the best one under it, and every figure says where it comes from (source, date, model version).

Per ISCO-08 unit group c of the job (sprint 13's codes, weighted by their count of distinct titles):
  Exp_c  OIT 2025 (WP 140) mean task exposure, 0-1, as published. (The OECD 2026 measure, when the owner uploads it, will
         be crossed with it: a gap > 0.15 lowers the confidence.)
  Aug_c  Anthropic Economic Index (May 2026, Claude.ai, global): augmentation / (augmentation + automation) of the O*NET
         occupations linked to c by official tables (O*NET -> SOC -> BLS ISCO-08); none of them published = the mean of
         their SOC major groups, flagged.
  Sub = Exp x (1 - Aug); IA = 100 x (1 - Sub). Exposure is not replacement: a job where AI mostly helps keeps a high IA.
Demand (per scenario s):
  Ced    Cedefop Skills Forecast 2026, France, ISCO 2 digits: positions to fill 2024-2035 (growth 2023-2035 + replacement
         demand) / employment 2023. The French series carry the 2021 labour-force-survey break: owner's rule (2026-11-16),
         the GROWTH is the EU-27 one when the group moved by more than 25 % between 2020 and 2021 or when its 2023-2035 growth
         differs from the EU-27 one by more than 30 points (« moyenne européenne », confidence lower); replacement stays French.
  M2030  Les métiers en 2030 (Dares / France Stratégie 2022): positions to fill 2019-2030 / employment 2019 of the job's
         families; scenario S3 adds the official low-carbon variant (its imbalance minus the reference one).
  T      BMO 2026: share of hiring projects employers judge difficult (floors, as sprint 14 reads them).
  Dem = 0.5 Ced + 0.3 M2030 + 0.2 T, each brought to 0-100 between FIXED bounds (never min-max: versions stay comparable).
Job score R_s = (0.35 IA_s + 0.25 Dem_s) / 0.60 (the PRD's formation weights of these two terms, the formation adding
insertion and diversity). Scenarios: S1 AI accelerated (Exp x the OECD « +1 cognitive level » ratio of the job, else x 1.25,
capped at 1; Aug x 0.8: owner, 2026-11-17), S2 central, S3 fast transition
(M2030 low-carbon variant). Shown: the median of the three, then min-max; « dépend du scénario » when max - min > 15.
Confidence = the LOWEST of four components (freshness weighted by each source's weight, observed links, agreement of the sources:
the two demand sources and the OIT / OECD RANKS of the job (owner, 2026-11-17: the OECD measure is another notion on another
scale, uncorrelated with the OIT one, so it never enters the exposure), the observed AEI usage ranks and, since model 2027.3
(owner, 2026-11-28), the LIFT index ranks (HEC Paris, per ROME 4.0 sheet, ranked among the jobs: `apply_lift`), coverage); < 0.4 =
« données insuffisantes », no score. The LIFT pack's CDI hiring trends by age (Dares, per Insee profession) are a plain fact of
the job page, never in the score.
"""
from __future__ import annotations

import io
import json
import statistics
import zipfile
from pathlib import Path

import duckdb

MODEL_VERSION = "2027.4"
DIR = Path(__file__).resolve().parent.parent / "data" / "sources"
CEDEFOP_ZIP = "cedefopskillsforecast2026.zip"
OECD_XLSX = "OECD AI Capability Gap Index_public data.xlsx"
ESCO_ZIP = "ESCO dataset - v1.2.1 - classification - fr - csv.zip"
# owner, 2026-11-17: ESCO's green-skill share is a CONTROL printed beside the low-carbon scenario (S3), never in the score or the
# confidence: S3 stays the official low-carbon variant of Métiers 2030
# owner, 2026-11-17: the OECD measure is another notion on another scale (uncorrelated with the OIT one): the score keeps the
# OIT exposure, the two are compared by RANK: a gap of more than RANK_GAP lowers the agreement linearly, down to RANK_FLOOR
# (reached at a gap of RANK_GAP + 1 - RANK_FLOOR). The floor is the value of an unknown agreement: the two measures are
# uncorrelated by construction (other notion, other scale), so a disagreement lowers the confidence but alone never hides a score.
RANK_GAP, RANK_FLOOR = 0.15, 0.5
# owner, 2026-11-17: the scores form a tight bell (80 % between 64 and 75), so the page leads with a REPÈRE in three levels and
# three plain facts; the score itself goes in « Détail du calcul ». The levels are the job's place among the SCORED jobs: the
# top and bottom REPERE_SHARE of their medians (cut points measured at build, never typed)
REPERE_SHARE = 0.20
# owner, 2026-11-28: the LIFT pack (HEC Paris, « Métiers exposés à l'IA générative », CC BY 4.0): its index per ROME 4.0 sheet
# is a THIRD rank cross-check of the OIT exposure (never in the exposure, the score or the scenarios: an index scored by an AI
# model, salaried workers only, April 2026 capabilities); its CDI hiring trends per Insee profession (Dares, by age) are a
# plain fact on the job page, never in the score. Files recognised by their columns (`read_lift`), never by their names.
LIFT_ZIP = "ia-metiers.zip"
LIFT_AGES = {"21-29": "jeunes", "30-49": "age_30_49", "50+": "age_50_plus"}
AEI_ZIP = "data_documentation_claude_ai.zip"
AEI_FILE = "aei_claude_ai_2026-06-26.csv"
AEI_MONTH = "2026-05-01"

# the PRD's default weights (owner: keep them, measure their stability)
W_IA, W_DEM = 0.35, 0.25
W_CED, W_M2030, W_BMO = 0.5, 0.3, 0.2
# fixed bounds -> 0..100 (measured spread 2026-11-17: Cedefop -11..87 %, M2030 5..55 %, BMO 6..84 %)
BOUNDS = {"ced": (-0.10, 0.90), "m2030": (0.0, 0.60), "bmo": (0.0, 1.0)}
# owner's rule for the Cedefop 2021 break
BREAK_JUMP, BREAK_GAP = 0.25, 0.30
S1_EXP, S1_AUG = 1.25, 0.8
BADGE_SPREAD = 15
CONF_HIGH, CONF_LOW = 0.7, 0.4
# owner, 2026-12-09: a job whose two demand sources disagree (agreement under CONF_LOW) is ARBITRATED by the employment the Dares
# OBSERVED in its FAP-2021 families (the families of its ROME codes, every qualification; the employment series is read through
# robustesse_t1.portraits, its one reader): growth between the means of the DARES_ANS first and last years of a window of
# DARES_ECART years ending at the series' latest year, RANKED among the jobs having Cedefop, Métiers 2030 and that growth. The
# demand keeps the source whose rank is nearer to the observed one (by at least ARBITRE_MARGE) with BMO, and leaves the other out;
# the demand agreement becomes ARBITRE_ACCORD (CONF_LOW: the lowest confidence that is shown) and the confidence reads « réduite »
# on every card, with the observed growth, its years and the source kept. ONLY these jobs: the Dares series is never a fourth
# demand source and never enters another job. No family, no series, or a margin under ARBITRE_MARGE = « données insuffisantes ».
DARES_ANS, DARES_ECART = 3, 10
ARBITRE_MARGE = 0.10
ARBITRE_ACCORD = CONF_LOW
# publication year of each source, for the freshness component (1 the year of the model, minus 1/8 per year of age)
SOURCE_YEAR = {"oit": 2025, "aei": 2026, "cedefop": 2026, "m2030": 2022, "bmo": 2026, "ocde": 2026, "esco": 2025, "lift": 2026,
               "dares": 2025}
MODEL_YEAR = 2026
SOURCES = {
    "oit": "OIT, Working Paper 140 (2025) : exposition des tâches à l'IA générative",
    "aei": "Anthropic Economic Index (mai 2026) : usage observé, augmentation ou automatisation, et part des conversations (contrôle)",
    "cedefop": "Cedefop, Skills Forecast 2026 (France, ISCO à 2 chiffres)",
    "m2030": "Dares / France Stratégie, Les métiers en 2030 (2022)",
    "bmo": "France Travail, Besoins en main-d'œuvre 2026",
    "ocde": "OCDE (2026), mesure d'exposition à l'IA (écart de capacités) et son scénario « +1 niveau cognitif »",
    "esco": "Commission européenne, ESCO v1.2.1 : part des compétences « vertes » des métiers (contrôle, hors calcul)",
    "lift": ("Bergeaud, Bertheau, Bunel, Degos et Palladino (2026), « Métiers exposés à l'IA générative », tracker du LIFT, "
             "HEC Paris, licence CC BY 4.0 : exposition par fiche ROME (contrôle) et embauches en CDI par âge (Dares, hors calcul)"),
    "dares": ("Dares, emploi observé par famille professionnelle (FAP-2021) : sert seulement à départager le Cedefop et "
              "« Les métiers en 2030 » quand ils se contredisent"),
}
REGIMES = ("peu_expose", "surtout_augmente", "surtout_substituable", "mixte")


def norm(x: float | None, key: str) -> float | None:
    if x is None:
        return None
    lo, hi = BOUNDS[key]
    return max(0.0, min(100.0, 100.0 * (x - lo) / (hi - lo)))


def regime(exp: float | None, aug: float | None) -> str | None:
    """PRD 6.5, on the job's weighted means."""
    if exp is None or aug is None:
        return None
    if exp < 0.40:
        return "peu_expose"
    if aug >= 0.60:
        return "surtout_augmente"
    if aug < 0.40:
        return "surtout_substituable"
    return "mixte"


def ia_score(exp: float, aug: float, scenario: str = "S2", ratio: float | None = None) -> float:
    """S1: the exposure grows as the OECD « +1 cognitive level » scenario says for this job (`ratio` = scenario / current),
    else by the PRD's fixed S1_EXP; the augmentation share x S1_AUG (owner, 2026-11-17)."""
    if scenario == "S1":
        exp, aug = min(1.0, exp * (ratio if ratio is not None else S1_EXP)), aug * S1_AUG
    return 100.0 * (1.0 - exp * (1.0 - aug))


def level(c: float | None) -> str:
    return "faible" if c is None or c < CONF_LOW else "haute" if c >= CONF_HIGH else "moyenne"


# --------------------------------------------------------------------------------------------------------------- Cedefop
def read_cedefop(path: Path) -> dict:
    """{isco2: {...}} for France with the owner's break rule applied."""
    import openpyxl

    def load(z, name):
        ws = openpyxl.load_workbook(io.BytesIO(z.read(name)), read_only=True, data_only=True)["Data"]
        rows = list(ws.iter_rows(values_only=True))
        head = rows[0]
        return {(r[0], str(r[2])): dict(zip(head[3:], r[3:])) for r in rows[1:] if r[0] in ("France", "EU27")}
    with zipfile.ZipFile(path) as z:
        emp = load(z, "Employment_occupation_detail.xlsx")
        rep = load(z, "Replacement_demand_occupation_detail.xlsx")
    out = {}
    for (country, code), v in emp.items():
        if country != "France" or code == "Total" or not v.get(2023):
            continue
        eu = emp.get(("EU27", code)) or {}
        g_fr = v[2035] / v[2023] - 1
        g_eu = eu[2035] / eu[2023] - 1 if eu.get(2023) else None
        jump = abs(v[2021] / v[2020] - 1) if v.get(2020) else None
        use_eu = g_eu is not None and ((jump is None or jump > BREAK_JUMP) or abs(g_fr - g_eu) > BREAK_GAP)
        growth = g_eu if use_eu else g_fr
        replacement = sum((rep.get(("France", code)) or {}).get(y) or 0 for y in range(2024, 2036)) / v[2023]
        out[code] = {"isco2": code, "croissance_fr": g_fr, "croissance_ue": g_eu, "saut_2021": jump,
                     "croissance": growth, "source_croissance": "UE27" if use_eu else "France",
                     "remplacement": replacement, "postes": growth + replacement}
    return out


# ------------------------------------------------------------------------------------------------------------------- AEI
def read_aei(path: Path) -> dict:
    """{soc: aug share 0-1}: O*NET occupations (level 0, « 11-1011.00 ») and SOC major groups (level 1, « 11 »)."""
    import csv
    vals: dict = {}
    with zipfile.ZipFile(path) as z, z.open(AEI_FILE) as f:
        for r in csv.DictReader(io.TextIOWrapper(f, encoding="utf-8")):
            if (r["geo_id"] != "GLOBAL" or r["category_name"] != "soc_occupation" or r["date_start"] != AEI_MONTH
                    or r["metric_id"] not in ("collaboration_bucket_augmentation_pct", "collaboration_bucket_automation_pct")):
                continue
            vals.setdefault(r["node_external_id"], {})[r["metric_id"]] = float(r["value"])
    out = {}
    for soc, v in vals.items():
        a, b = v.get("collaboration_bucket_augmentation_pct"), v.get("collaboration_bucket_automation_pct")
        if a is not None and b is not None and a + b > 0:
            out[soc] = a / (a + b)
    return out


def read_aei_usage(path: Path) -> dict:
    """{O*NET occupation: share of all Claude.ai conversations of the month, in %} (metric « pct », detailed occupations only:
    a major group's share is a sum over its occupations, another scale). Owner, 2026-11-17: a CROSS-CHECK of the OIT exposure
    by rank, never in the exposure, the score or the scenarios."""
    import csv
    out = {}
    with zipfile.ZipFile(path) as z, z.open(AEI_FILE) as f:
        for r in csv.DictReader(io.TextIOWrapper(f, encoding="utf-8")):
            if (r["geo_id"] == "GLOBAL" and r["category_name"] == "soc_occupation" and r["date_start"] == AEI_MONTH
                    and r["hierarchy_level"] == "0" and r["metric_id"] == "pct"):
                out[r["node_external_id"]] = float(r["value"])
    return out


def _ranks(keys: list, values: dict) -> dict:
    """Ranks 0-1 of `keys` by `values`, ties averaged."""
    order = sorted(keys, key=lambda k: values[k])
    n = len(order)
    r, i = {}, 0
    while i < n:
        j = i
        while j + 1 < n and values[order[j + 1]] == values[order[i]]:
            j += 1
        for k in order[i:j + 1]:
            r[k] = ((i + j) / 2) / (n - 1) if n > 1 else 0.5
        i = j + 1
    return r


def isco_usage(con, usage: dict) -> dict:
    """{isco4: {usage, n_onet, rang_oit, rang_usage}}: the mean conversation share of the O*NET occupations linked to the code by
    the official tables (a mean, not a sum: a code linked to many occupations is not « more used »), and both ranks among the
    codes that have the OIT score and a share."""
    links: dict = {}
    for onet, isco in con.execute("SELECT DISTINCT onet, isco FROM core.ia_theta_lien").fetchall():
        links.setdefault(isco, set()).add(onet)
    ilo = dict(con.execute("SELECT isco, moyenne FROM core.ia_oit_isco WHERE moyenne IS NOT NULL").fetchall())
    out = {}
    for isco, onets in links.items():
        vals = [usage[o] for o in sorted(onets) if o in usage]
        if vals:
            out[isco] = {"usage": statistics.fmean(vals), "n_onet": len(vals)}
    scored = sorted(k for k in out if k in ilo)
    r_ilo, r_use = _ranks(scored, ilo), _ranks(scored, {k: out[k]["usage"] for k in scored})
    for k in scored:
        out[k]["rang_oit"], out[k]["rang_usage"] = r_ilo[k], r_use[k]
    return out


def isco_aug(con, aei: dict) -> dict:
    """{isco4: (aug, n_onet_read, 'detail' | 'grand_groupe')} through the official O*NET -> ISCO-08 links (sprint 15)."""
    links: dict = {}
    for onet, isco in con.execute("SELECT DISTINCT onet, isco FROM core.ia_theta_lien").fetchall():
        links.setdefault(isco, set()).add(onet)
    out = {}
    for isco, onets in links.items():
        detail = [aei[o] for o in sorted(onets) if o in aei]
        if detail:
            out[isco] = (statistics.fmean(detail), len(detail), "detail")
            continue
        majors = [aei[m] for m in sorted({o[:2] for o in onets}) if m in aei]
        if majors:
            out[isco] = (statistics.fmean(majors), 0, "grand_groupe")
    return out


# ------------------------------------------------------------------------------------------------------------------- ESCO
def read_esco(path: Path) -> dict:
    """{ISCO-08 4-digit code: ESCO's published green-skill share (0-1)}, the « ISCO level 4 » rows of greenShareOcc."""
    import csv
    with zipfile.ZipFile(path) as z:
        name = next(n for n in z.namelist() if n.rsplit("/", 1)[-1].startswith("greenShareOcc"))
        rows = csv.DictReader(io.TextIOWrapper(z.open(name), encoding="utf-8"))
        return {r["code"]: float(r["greenShare"]) for r in rows
                if r.get("conceptType") == "ISCO level 4" and len(r.get("code") or "") == 4 and r["code"].isdigit()
                and (r.get("greenShare") or "").strip()}


# ------------------------------------------------------------------------------------------------------------------- OECD
def read_oecd(path: Path) -> dict:
    """{O*NET code: (reversed normalised gap now, the same in the « +1 cognitive » scenario)}: higher = more exposed."""
    import openpyxl
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)

    def sheet(name):
        rows = list(wb[name].iter_rows(values_only=True))
        head = [str(x or "") for x in rows[2]]
        i_code, i_val = head.index("OCC_Code"), head.index("AI Capability Gap Index_Rev. norm.")
        return {r[i_code]: float(r[i_val]) for r in rows[3:] if r and isinstance(r[i_code], str)
                and re_onet(r[i_code]) and isinstance(r[i_val], (int, float))}
    now, scen = sheet("Data"), sheet("Scenario")
    return {k: (v, scen.get(k)) for k, v in now.items()}


def re_onet(code: str) -> bool:
    import re
    return bool(re.fullmatch(r"\d{2}-\d{4}\.\d{2}", code))


def isco_oecd(con, oecd: dict) -> dict:
    """{isco4: {oecd, oecd_s1, ratio, rang_oit, rang_oecd}}: the OECD values averaged over the O*NET occupations linked to the
    code by the official tables; ranks (0-1) among the ISCO codes that have both the OIT and the OECD measure."""
    links: dict = {}
    for onet, isco in con.execute("SELECT DISTINCT onet, isco FROM core.ia_theta_lien").fetchall():
        links.setdefault(isco, set()).add(onet)
    ilo = dict(con.execute("SELECT isco, moyenne FROM core.ia_oit_isco WHERE moyenne IS NOT NULL").fetchall())
    out = {}
    for isco, onets in links.items():
        vals = [oecd[o] for o in sorted(onets) if o in oecd]
        if not vals:
            continue
        base = statistics.fmean(v[0] for v in vals)
        sc = [v[1] for v in vals if v[1] is not None]
        s1 = statistics.fmean(sc) if len(sc) == len(vals) else None
        out[isco] = {"oecd": base, "oecd_s1": s1, "ratio": (s1 / base) if s1 is not None and base > 0 else None}
    both = sorted(k for k in out if k in ilo)
    r_ilo, r_oecd = _ranks(both, ilo), _ranks(both, {k: out[k]["oecd"] for k in both})
    for k in both:
        out[k]["rang_oit"], out[k]["rang_oecd"] = r_ilo[k], r_oecd[k]
    return out


def rank_agreement(gap: float | None) -> float | None:
    """1 up to RANK_GAP, then 1 point less per point of gap, never under RANK_FLOOR."""
    if gap is None:
        return None
    return max(RANK_FLOOR, min(1.0, 1 - (gap - RANK_GAP)))


# ------------------------------------------------------------------------------------------------------------------ LIFT
LIFT_FILES = {
    "fiches": {"rome", "intitule", "domaine", "n_savoir_faire", "s", "rang_pct", "voie", "fiche_parente"},
    "rome_pros": {"rome", "pcs03", "part_salaries", "pcs_ese", "pcs03_lib"},
    "professions": {"pcs", "pcs03", "libelle", "fap", "libelle_fap", "famille", "indice", "centile", "groupe", "atlas", "origine",
                    "agregat", "salaries", "part_femmes", "age_moyen", "part_moins_30", "salaire_horaire_net", "part_cdi",
                    "part_fonctionnaires", "part_temps_partiel", "part_apprentis"},
    "embauches": {"pcs", "mois", "age", "embauches_cdi", "embauches_cdd", "fins_cdi", "fins_cdd"},
}


def _num(x: str) -> float | None:
    x = (x or "").strip()
    return float(x) if x else None


def read_lift(path: Path) -> dict:
    """The LIFT pack's raw files, recognised by their EXACT columns (the pack's derived tables carry more columns and are only
    the red team's cross-check): {'fiches': {rome: {indice, centile, intitule}}, 'principales': {rome: [(pcs03, pcs_ese, part)]},
    'series': {pcs: {age_key: value}}, 'libelles': {pcs: libelle}, 'agregat': {code: pcs}, 'mois', 'reference', 'livraison'}.
    Empty when a file is missing."""
    import csv
    raw: dict = {}
    meta: dict = {}
    with zipfile.ZipFile(path) as z:
        for n in sorted(z.namelist()):
            if n.endswith(".json"):
                try:
                    j = json.loads(z.read(n).decode("utf-8"))
                except ValueError:
                    continue
                if isinstance(j, dict) and j.get("tracker") == "metiers-exposes":
                    meta = j
            if not n.endswith(".csv"):
                continue
            with z.open(n) as f:
                rows = list(csv.DictReader(io.TextIOWrapper(f, encoding="utf-8")))
            if not rows:
                continue
            for k, cols in LIFT_FILES.items():
                if set(rows[0]) == cols and k not in raw:
                    raw[k] = rows
    if set(raw) != set(LIFT_FILES):
        return {}
    fiches = {r["rome"]: {"indice": float(r["s"]), "centile": float(r["rang_pct"]), "intitule": r["intitule"]}
              for r in raw["fiches"] if r["rang_pct"]}
    by: dict = {}
    for r in raw["rome_pros"]:
        by.setdefault(r["rome"], []).append((r["pcs03"], r["pcs_ese"], float(r["part_salaries"])))
    # the profession weighing the most among the sheet's employees (ties: every one of them)
    principales = {k: sorted(x for x in v if x[2] == max(y[2] for y in v)) for k, v in by.items()}
    last = max(r["mois"] for r in raw["embauches"])
    series: dict = {}
    for r in raw["embauches"]:
        if r["mois"] == last and r["age"] in LIFT_AGES:
            series.setdefault(r["pcs"], {})[LIFT_AGES[r["age"]]] = _num(r["embauches_cdi"])
    agregat = {}
    for r in raw["professions"]:
        for c in (r["agregat"] or "").split("|"):
            if c:
                agregat.setdefault(c, r["pcs"])
    return {"fiches": fiches, "principales": principales, "series": series,
            "libelles": {r["pcs"]: r["libelle"] for r in raw["professions"]}, "agregat": agregat, "mois": last,
            "reference": "2022-11", "livraison": meta.get("livraison"), "donnees_au": meta.get("donnees_au")}


ETUDES_COLS = {"date", "organisme", "titre", "zone", "type", "url", "apport", "date_verifiee"}


def read_etudes(path: Path) -> list[dict]:
    """The pack's register of recent studies (owner, 2026-11-28), recognised by its exact columns: every row as written, an https
    link only; the method page lists the rows whose date was checked (`date_verifiee` = oui)."""
    import csv
    with zipfile.ZipFile(path) as z:
        for n in sorted(z.namelist()):
            if not n.endswith(".csv"):
                continue
            with z.open(n) as f:
                rows = list(csv.DictReader(io.TextIOWrapper(f, encoding="utf-8")))
            if rows and set(rows[0]) == ETUDES_COLS:
                return [{k: (r[k] or "").strip() for k in ETUDES_COLS} for r in rows if (r["url"] or "").startswith("https://")]
    return []


def etudes(con=None) -> list[dict]:
    """The studies stored at build (r35_etudes, beside the warehouse), dated ones only, newest first; [] without a warehouse."""
    import os
    try:
        if con is None:
            from . import config
            from . import rapports as RP
            db = Path(os.environ.get("SUPTRACKER_DB", config.DB_PATH))
            f = RP.textes_path(db)
            if not f.exists():
                return []
            c, p = RP._texts_con(str(f), f.stat().st_mtime_ns).cursor(), ""
        else:
            c, p = _src(con)
            if c is None:
                return []
        rows = c.execute(f"""SELECT date, organisme, titre, zone, type, url, apport FROM {p}r35_etudes
                             WHERE date_verifiee = 'oui' AND date <> '' ORDER BY date DESC, organisme, titre""").fetchall()
    except duckdb.OutOfMemoryException:
        raise
    except Exception:  # noqa: BLE001
        return []
    keys = ("date", "organisme", "titre", "zone", "type", "url", "apport")
    return [dict(zip(keys, r)) for r in rows]


# ------------------------------------------------------------------------------------------- LIFT checked against hiring
# owner, 2026-11-29: which exposure measure goes with the observed fall of young people's CDI hiring? The decision it backed (LIFT
# stays a control, never in the score) is the owner's; the page prints the figures MEASURED at build, never typed, and its
# sentences follow them. Unit = Insee profession (the hiring series are per profession: jobs sharing one would count twice).
VAL_SHARE = 0.20              # the most and least exposed fifths of the professions, compared
VAL_BOOT, VAL_SEED = 1000, 2026


def _rank_list(x: list[float]) -> list[float]:
    order = sorted(range(len(x)), key=lambda i: x[i])
    r = [0.0] * len(x)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and x[order[j + 1]] == x[order[i]]:
            j += 1
        for k in order[i:j + 1]:
            r[k] = (i + j) / 2
        i = j + 1
    return r


def spearman(a: list[float], b: list[float]) -> float | None:
    """Rank correlation, ties averaged (Pearson on the ranks)."""
    if len(a) < 3:
        return None
    ra, rb = _rank_list(a), _rank_list(b)
    ma, mb = statistics.fmean(ra), statistics.fmean(rb)
    num = sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
    den = (sum((x - ma) ** 2 for x in ra) * sum((y - mb) ** 2 for y in rb)) ** 0.5
    return num / den if den else None


def _quantile(sorted_vals: list[float], p: float) -> float:
    x = (len(sorted_vals) - 1) * p
    i = int(x)
    return sorted_vals[i] + (sorted_vals[min(i + 1, len(sorted_vals) - 1)] - sorted_vals[i]) * (x - i)


def lift_validation(blocks: dict, lift: dict) -> dict | None:
    """Per Insee profession: the mean OIT exposure and the mean LIFT centile of the ROME sheets of the jobs whose main profession it
    is, against that profession's CDI hiring trend (21-29, and 21-29 minus 30-49). The mix is the simulation's: the LIFT rank
    mapped onto the OIT distribution, half and half. Medians of the trends in the most and least exposed fifths (by LIFT, by OIT).
    The 95 % interval of the LIFT-minus-OIT difference by resampling the professions (fixed seed: the page does not move)."""
    import random
    sheets: dict = {}
    for b in blocks.values():
        e = (b.get("composantes") or {}).get("exposition")
        if e is None:
            continue
        for f in (b.get("lift") or {}).get("fiches") or []:
            sheets.setdefault(f["rome"], []).append(e)
    acc: dict = {}
    for rome, ex in sheets.items():
        if rome not in lift["fiches"]:
            continue
        for p03, ese, _ in lift["principales"].get(rome, []):
            k = lift_serie(lift, p03, ese)
            if k:
                acc.setdefault(k, []).append((statistics.fmean(ex), lift["fiches"][rome]["centile"]))
    rows = []
    for k in sorted(acc):
        s = lift["series"][k]
        if s.get("jeunes") is None or s.get("age_30_49") is None:
            continue
        rows.append((statistics.fmean(a for a, _ in acc[k]), statistics.fmean(b for _, b in acc[k]), s["jeunes"], s["age_30_49"]))
    if len(rows) < 20:
        return None
    oit, lc, young, mid = ([r[i] for r in rows] for i in range(4))
    rel = [y - m for y, m in zip(young, mid)]
    so = sorted(oit)
    mix = [0.5 * o + 0.5 * _quantile(so, r / (len(rows) - 1)) for o, r in zip(oit, _rank_list(lc))]

    def fifths(x, y):
        lo, hi = _quantile(sorted(x), VAL_SHARE), _quantile(sorted(x), 1 - VAL_SHARE)
        return (statistics.median([b for a, b in zip(x, y) if a >= hi]), statistics.median([b for a, b in zip(x, y) if a <= lo]))
    rnd = random.Random(VAL_SEED)
    diffs = []
    n = len(rows)
    for _ in range(VAL_BOOT):
        i = [rnd.randrange(n) for _ in range(n)]
        a = spearman([lc[j] for j in i], [young[j] for j in i])
        b = spearman([oit[j] for j in i], [young[j] for j in i])
        if a is not None and b is not None:
            diffs.append(a - b)
    diffs.sort()
    r4 = lambda v: round(v, 4) if v is not None else None  # noqa: E731
    lift_hi = fifths(lc, young)
    oit_hi = fifths(oit, young)
    mid_hi = fifths(lc, mid)
    return {"n_professions": n, "mois": lift["mois"], "reference": lift["reference"], "part": VAL_SHARE,
            "jeunes": {"oit": r4(spearman(oit, young)), "lift": r4(spearman(lc, young)), "mix": r4(spearman(mix, young))},
            "jeunes_moins_30_49": {"oit": r4(spearman(oit, rel)), "lift": r4(spearman(lc, rel))},
            "ecart_lift_oit_ic95": [r4(_quantile(diffs, 0.025)), r4(_quantile(diffs, 0.975))] if diffs else None,
            "jeunes_plus_exposes": {"lift": r4(lift_hi[0]), "oit": r4(oit_hi[0])},
            "jeunes_moins_exposes": {"lift": r4(lift_hi[1]), "oit": r4(oit_hi[1])},
            "age_30_49_plus_exposes": r4(mid_hi[0]), "age_30_49_moins_exposes": r4(mid_hi[1])}


def validation(con=None, cle: str = "lift_embauches") -> dict | None:
    """A figure stored at build (r35_validation, beside the warehouse: `lift_embauches`, `arbitrage_dares`); None without one."""
    import os
    try:
        if con is None:
            from . import config
            from . import rapports as RP
            f = RP.textes_path(Path(os.environ.get("SUPTRACKER_DB", config.DB_PATH)))
            if not f.exists():
                return None
            c, p = RP._texts_con(str(f), f.stat().st_mtime_ns).cursor(), ""
        else:
            c, p = _src(con)
            if c is None:
                return None
        r = c.execute(f"SELECT data FROM {p}r35_validation WHERE cle = ?", [cle]).fetchone()
    except duckdb.OutOfMemoryException:
        raise
    except Exception:  # noqa: BLE001
        return None
    return json.loads(r[0]) if r else None


def lift_serie(lift: dict, pcs03: str, pcs_ese: str) -> str | None:
    """The hiring series of a sheet's profession: its PCS 2003 code, then the PCS 2020 codes it splits into, each read directly
    or through the professions file's grouped row (`agregat`); the first one the file publishes."""
    for c in [pcs03, *pcs_ese.split()]:
        for k in (c, lift["agregat"].get(c)):
            if k and k in lift["series"]:
                return k
    return None


def lift_block(romes: list[str], lift: dict) -> dict | None:
    """A job's LIFT facts from its ROME codes (sprint 13's codes, `metiers.detail` `codes`): each sheet's index and centile, and
    the CDI hiring trend of each sheet's main profession by age (as published: the change since November 2022)."""
    if not lift:
        return None
    fiches = [{"rome": r, "intitule": lift["fiches"][r]["intitule"], "centile": round(lift["fiches"][r]["centile"], 1),
               "indice": lift["fiches"][r]["indice"]} for r in sorted(set(romes)) if r in lift["fiches"]]
    pros: dict = {}
    for r in sorted(set(romes)):
        for p03, ese, part in lift["principales"].get(r, []):
            k = lift_serie(lift, p03, ese)
            if k is None:
                continue
            e = pros.setdefault(k, {"pcs": k, "libelle": lift["libelles"].get(k), "romes": [], **lift["series"][k]})
            e["romes"].append(r)
    emb = [p for _, p in sorted(pros.items())]
    young = [p["jeunes"] for p in emb if p.get("jeunes") is not None]
    if not fiches and not emb:
        return None
    cent = [f["centile"] for f in fiches]
    return {"fiches": fiches, "centile": round(statistics.fmean(cent), 3) if cent else None,
            "centile_min": min(cent) if cent else None, "centile_max": max(cent) if cent else None,
            "embauches": emb, "jeunes_min": min(young) if young else None, "jeunes_max": max(young) if young else None,
            "mois": lift["mois"], "reference": lift["reference"], "livraison": lift.get("livraison")}


def apply_lift(blocks: dict, romes: dict, lift: dict) -> int:
    """Second pass over every job's block (owner, 2026-11-28): the LIFT index is a THIRD rank cross-check of the OIT exposure.
    Both ranks are taken among the jobs that have the OIT exposure AND a LIFT centile (the LIFT index is per ROME sheet, the OIT
    one per ISCO code: the job is the common unit); a gap > RANK_GAP lowers the agreement (floor RANK_FLOOR), the lowest
    agreement is kept, the confidence is recomputed. The score, the scenarios and the components never change. Returns the
    number of jobs whose agreement was lowered."""
    lifted = {m: lift_block(romes.get(m) or [], lift) for m in blocks}
    both = sorted(m for m, b in blocks.items() if lifted[m] and lifted[m]["centile"] is not None
                  and (b.get("composantes") or {}).get("exposition") is not None)
    r_oit = _ranks(both, {m: blocks[m]["composantes"]["exposition"] for m in both})
    r_lift = _ranks(both, {m: lifted[m]["centile"] for m in both})
    lowered = 0
    for m, b in blocks.items():
        lb = lifted[m]
        if lb is None:
            b["lift"] = None
            continue
        if m in r_oit:
            gap = abs(r_oit[m] - r_lift[m])
            acc = rank_agreement(gap)
            lb.update({"rang_oit": round(r_oit[m], 3), "rang_lift": round(r_lift[m], 3), "ecart_rang": round(gap, 3),
                       "accord": round(acc, 3), "n_metiers": len(both)})
            k = b["confiance"]
            if acc < k["accord_sources"]:
                lowered += 1
                k["accord_sources"] = round(acc, 3)
            conf = min(k[x] for x in ("fraicheur", "donnees_observees", "accord_sources", "couverture"))
            k["valeur"], k["niveau"] = round(conf, 3), "reduite" if b.get("arbitrage") and conf >= CONF_LOW else level(conf)
            if conf < CONF_LOW:
                b["score"], b["scenarios"] = None, None
                b["manque"] = b.get("manque") or "rangs_desaccord"
        else:
            lb.update({"rang_oit": None, "rang_lift": None, "ecart_rang": None, "accord": None, "n_metiers": len(both)})
        b["lift"] = lb
        if "lift" not in b["sources"]:
            b["sources"].append("lift")
    return lowered


# --------------------------------------------------------------------------------------------- Dares arbitration (2026-12-09)
def dares_emploi(path: Path | None = None) -> dict:
    """{FAP-2021 228-level code: {year: employment}} from the Dares series (robustesse_t1.portraits, its one reader)."""
    from . import robustesse_t1 as T1
    out: dict = {}
    path = path or T1.portraits_path()
    if not path.exists():
        return out
    for year, code, _lib, emp in T1.portraits(annee_max=9999, path=path):
        if len(code) == 5:
            out.setdefault(code, {})[year] = emp
    return out


def dares_fenetre(emp: dict) -> tuple[tuple[int, ...], tuple[int, ...]] | None:
    """(first years, last years): DARES_ANS years at each end of a DARES_ECART-year window ending at the series' latest year."""
    years = {y for v in emp.values() for y in v}
    if not years:
        return None
    last = max(years)
    fin = tuple(range(last - DARES_ANS + 1, last + 1))
    debut = tuple(y - DARES_ECART for y in fin)
    return debut, fin


def dares_croissance(fams: list[str], emp: dict, fenetre) -> tuple[float, list[str]] | None:
    """(growth, families read): the families' summed employment, mean of the last years / mean of the first years - 1; a family
    lacking a year of the window is left out; none left = None."""
    if not fenetre:
        return None
    debut, fin = fenetre
    used = sorted(f for f in set(fams) if f in emp and all(y in emp[f] for y in debut + fin))
    if not used:
        return None
    a = sum(statistics.fmean(emp[f][y] for y in debut) for f in used)
    b = sum(statistics.fmean(emp[f][y] for y in fin) for f in used)
    return (b / a - 1, used) if a > 0 else None


def job_fams(d: dict) -> list[str]:
    """Every FAP-2021 family (228 level) of the job's ROME codes, every qualification (none is picked). The ROME tables give the
    341 level (« R4X90b »): its 228 parent is the nomenclature's own `fap228` column, never the code cut (Codex, PR #192)."""
    return sorted({f["fap228"] for c in (d.get("codes") or []) for f in (c.get("fap2021") or []) if f.get("fap228")})


def arbitrages(blocks: dict, fams: dict, emp: dict) -> dict:
    """{job: arbitrage block} for the jobs whose demand sources disagree and whose observed growth ranks clearly nearer one of
    them. Ranks (0-1, ties averaged) among the jobs having Cedefop, Métiers 2030 and an observed growth."""
    fen = dares_fenetre(emp)
    gr = {}
    for m, b in blocks.items():
        k = b.get("composantes") or {}
        if k.get("cedefop") is None or k.get("m2030") is None:
            continue
        g = dares_croissance(fams.get(m) or [], emp, fen)
        if g is not None:
            gr[m] = g
    keys = sorted(gr)
    if len(keys) < 3:
        return {}
    r_obs = _ranks(keys, {m: gr[m][0] for m in keys})
    r_ced = _ranks(keys, {m: blocks[m]["composantes"]["cedefop"] for m in keys})
    r_m30 = _ranks(keys, {m: blocks[m]["composantes"]["m2030"] for m in keys})
    out = {}
    for m in keys:
        if blocks[m].get("manque") != "demande_desaccord":
            continue
        gc, gm = abs(r_obs[m] - r_ced[m]), abs(r_obs[m] - r_m30[m])
        if abs(gc - gm) < ARBITRE_MARGE:
            continue
        out[m] = {"source": "cedefop" if gc < gm else "m2030", "croissance_observee": round(gr[m][0], 4),
                  "familles": gr[m][1], "annees_debut": list(fen[0]), "annees_fin": list(fen[1]),
                  "rang_observe": round(r_obs[m], 3), "rang_cedefop": round(r_ced[m], 3), "rang_m2030": round(r_m30[m], 3),
                  "n_metiers": len(keys)}
    return out


# owner, 2026-11-29: a job with no level says WHY, by one fixed rule in this order, read on its own figures; never a figure.
# The two demand sources disagree (Cedefop and Métiers 2030, agreement under CONF_LOW) is the one case measured to hide
# 74 jobs; showing a level anyway was measured and declined (it would move about 2,000 to 4,000 other formations' levels).
MANQUE = ("ia_inconnue", "demande_inconnue", "demande_desaccord", "couverture", "liens_indirects", "sources_anciennes",
          "rangs_desaccord")
MANQUE_COMPOSANTE = (("couverture", "couverture"), ("donnees_observees", "liens_indirects"), ("fraicheur", "sources_anciennes"),
                     ("accord_sources", "rangs_desaccord"))


def manque(ia: float | None, demande: float | None, accord_dem: float | None, comps: dict) -> str | None:
    """Why a job has no level: no AI exposure, no demand source, the two demand sources disagree, else its lowest confidence
    component under CONF_LOW (fixed order). None when nothing explains it (the caller only asks for an unscored job)."""
    if ia is None:
        return "ia_inconnue"
    if demande is None:
        return "demande_inconnue"
    if accord_dem is not None and accord_dem < CONF_LOW:
        return "demande_desaccord"
    return next((name for key, name in MANQUE_COMPOSANTE if comps.get(key, 1.0) < CONF_LOW), None)


# ----------------------------------------------------------------------------------------------------------- per job
def _wmean(pairs: list[tuple[float, float]]) -> float | None:
    tot = sum(w for _, w in pairs)
    return sum(v * w for v, w in pairs) / tot if tot else None


def job(d: dict, aug: dict, ced: dict, oecd: dict | None = None, esco: dict | None = None, usage: dict | None = None,
        arbitrage: dict | None = None) -> dict:
    """One job's block from metiers.detail's answer `d`, the ISCO augmentation, Cedefop, OECD, ESCO and AEI usage tables.
    `arbitrage` (apply_dares only): {"source": "cedefop" | "m2030", ...}: the demand leaves the other source out, the demand
    agreement is ARBITRE_ACCORD and the block carries it."""
    drop = {"cedefop": ("m2030", "m2030_s3"), "m2030": ("ced",)}[arbitrage["source"]] if arbitrage else ()
    oecd, esco, usage = oecd or {}, esco or {}, usage or {}
    rk_oit_u, rk_use, use_p = [], [], []
    esco_p = []
    codes = (d.get("ia") or {}).get("isco") or []
    weights = {c["code"]: (c.get("n_intitules") or 1) for c in codes if len(c.get("code") or "") == 4 and c["code"].isdigit()}
    tot_w = sum(weights.values())
    exp_p, aug_p, ced_p, lignes = [], [], [], []
    rk_oit, rk_oecd, ratio_p, oecd_p = [], [], [], []
    observed = 0.0
    for c in codes:
        code = c.get("code")
        if code not in weights:
            continue
        w = weights[code] / tot_w
        a = aug.get(code)
        cd = ced.get(code[:2])
        oe = oecd.get(code)
        if code in esco:
            esco_p.append((esco[code], w))
        us = usage.get(code)
        if us:
            use_p.append((us["usage"], w))
            if us.get("rang_oit") is not None:
                rk_oit_u.append((us["rang_oit"], w))
                rk_use.append((us["rang_usage"], w))
        if oe:
            oecd_p.append((oe["oecd"], w))
            if oe.get("ratio") is not None:
                ratio_p.append((oe["ratio"], w))
            if oe.get("rang_oit") is not None:
                rk_oit.append((oe["rang_oit"], w))
                rk_oecd.append((oe["rang_oecd"], w))
        if c.get("score") is not None:
            exp_p.append((c["score"], w))
        if a:
            aug_p.append((a[0], w))
        if cd:
            ced_p.append((cd["postes"], w))
        onisep = "onisep" in (c.get("origine") or [])
        observed += w * (1.0 if onisep else 0.5) * (1.0 if a and a[2] == "detail" else 0.75)
        lignes.append({"isco": code, "libelle": c.get("libelle"), "poids": round(w, 4), "exposition": c.get("score"),
                       "augmentation": round(a[0], 4) if a else None, "augmentation_niveau": a[2] if a else None,
                       "cedefop_isco2": code[:2], "cedefop_postes": round(cd["postes"], 4) if cd else None,
                       "cedefop_croissance_source": cd["source_croissance"] if cd else None, "lien": "onisep" if onisep else "nom",
                       "ocde": round(oe["oecd"], 4) if oe else None,
                       "esco_vert": round(esco[code], 4) if code in esco else None})
    exp, augm, ced_rate = _wmean(exp_p), _wmean(aug_p), _wmean(ced_p)
    ratio, oecd_v, vert = _wmean(ratio_p), _wmean(oecd_p), _wmean(esco_p)
    r_oit, r_oecd = _wmean(rk_oit), _wmean(rk_oecd)
    rank_gap = abs(r_oit - r_oecd) if r_oit is not None and r_oecd is not None else None
    r_oit_u, r_use, use_v = _wmean(rk_oit_u), _wmean(rk_use), _wmean(use_p)
    use_gap = abs(r_oit_u - r_use) if r_oit_u is not None and r_use is not None else None
    fams = [f for f in (d.get("emploi2030") or []) if not f.get("absent") and (f.get("milliers") or {}).get("emploi_2019")]
    m_central, m_low = [], []
    for f in fams:
        m = f["milliers"]
        base = m["postes"] / m["emploi_2019"]
        m_central.append(base)
        if m.get("deseq_bas_carbone") is not None and m.get("deseq_ref") is not None:
            m_low.append(base + (m["deseq_bas_carbone"] - m["deseq_ref"]) / m["emploi_2019"])
    m2030 = statistics.fmean(m_central) if m_central else None
    m2030_low = statistics.fmean(m_low) if len(m_low) == len(m_central) and m_low else m2030
    bmo_f = [f for f in ((d.get("bmo") or {}).get("familles") or []) if not f.get("absent") and f.get("projets")]
    t = (sum(f["part_difficile"] * f["projets"] for f in bmo_f) / sum(f["projets"] for f in bmo_f)) if bmo_f else None

    terms = {"ced": norm(ced_rate, "ced"), "m2030": norm(m2030, "m2030"), "m2030_s3": norm(m2030_low, "m2030"),
             "bmo": norm(t, "bmo")}

    def dem(scenario):
        parts = [(terms["ced"], W_CED), (terms["m2030_s3" if scenario == "S3" else "m2030"], W_M2030), (terms["bmo"], W_BMO)]
        parts = [(v, w) for (v, w), k in zip(parts, ("ced", "m2030_s3" if scenario == "S3" else "m2030", "bmo"))
                 if v is not None and k not in drop]
        return _wmean(parts) if parts else None

    scen = {}
    for s in ("S1", "S2", "S3"):
        ia = ia_score(exp, augm, s, ratio) if exp is not None and augm is not None else None
        de = dem(s)
        if ia is None or de is None:
            scen[s] = None
            continue
        scen[s] = round((W_IA * ia + W_DEM * de) / (W_IA + W_DEM), 1)
    vals = [v for v in scen.values() if v is not None]
    # confidence: four components, the lowest one is kept
    used = [k for k, v in (("oit", exp), ("aei", augm), ("cedefop", ced_rate), ("m2030", m2030), ("bmo", t), ("ocde", oecd_v), ("esco", vert))
            if v is not None]
    # freshness: each source's age weighted by its weight in the score (the oldest source alone would cap every job)
    fw = {"oit": W_IA / 2, "aei": W_IA / 2, "cedefop": W_DEM * W_CED, "m2030": W_DEM * W_M2030, "bmo": W_DEM * W_BMO}
    fresh = _wmean([(max(0.0, 1 - (MODEL_YEAR - SOURCE_YEAR[k]) / 8), fw[k]) for k in used if k in fw]) or 0.0
    accord_dem = (ARBITRE_ACCORD if arbitrage
                  else max(0.0, 1 - abs(terms["ced"] - terms["m2030"]) / 50) if terms["ced"] is not None and terms["m2030"] is not None
                  else 0.5)
    accord_ia = rank_agreement(rank_gap)
    accord_use = rank_agreement(use_gap)
    # agreement of the sources: the two demand sources, the OIT and OECD ranks, the OIT exposure and the observed AEI usage ranks
    # (owner, 2026-11-17); the lowest one is kept
    accord = min([accord_dem] + [a for a in (accord_ia, accord_use) if a is not None])
    cover = ((W_IA if exp is not None and augm is not None else 0)
             + W_DEM * sum(w for k, w in (("ced", W_CED), ("m2030", W_M2030), ("bmo", W_BMO)) if terms[k] is not None)) / (W_IA + W_DEM)
    comps = {"fraicheur": round(fresh, 3), "donnees_observees": round(observed, 3) if lignes else 0.0,
             "accord_sources": round(accord, 3), "couverture": round(cover, 3)}
    conf = min(comps.values())
    shown = len(vals) == 3 and conf >= CONF_LOW
    if arbitrage:
        used.append("dares")
    return {
        "model_version": MODEL_VERSION,
        "manque": None if shown else manque(ia_score(exp, augm) if exp is not None and augm is not None else None, dem("S2"),
                                            accord_dem if terms["ced"] is not None and terms["m2030"] is not None else None, comps),
        "score": {"median": statistics.median(vals), "min": min(vals), "max": max(vals),
                  "dependance_scenario": max(vals) - min(vals) > BADGE_SPREAD} if shown else None,
        "scenarios": scen if shown else None,
        "composantes": {"exposition": round(exp, 4) if exp is not None else None,
                        "augmentation": round(augm, 4) if augm is not None else None,
                        "ia": round(ia_score(exp, augm), 1) if exp is not None and augm is not None else None,
                        "demande": round(dem("S2"), 1) if dem("S2") is not None else None,
                        "cedefop": round(terms["ced"], 1) if terms["ced"] is not None else None,
                        "cedefop_taux": round(ced_rate, 4) if ced_rate is not None else None,
                        "m2030": round(terms["m2030"], 1) if terms["m2030"] is not None else None,
                        "m2030_taux": round(m2030, 4) if m2030 is not None else None,
                        "m2030_bas_carbone_taux": round(m2030_low, 4) if m2030_low is not None else None,
                        "tension": round(terms["bmo"], 1) if terms["bmo"] is not None else None},
        "regime_ia": regime(exp, augm),
        "ocde": {"exposition": round(oecd_v, 4) if oecd_v is not None else None,
                 "rang_oit": round(r_oit, 3) if r_oit is not None else None,
                 "rang_ocde": round(r_oecd, 3) if r_oecd is not None else None,
                 "ecart_rang": round(rank_gap, 3) if rank_gap is not None else None,
                 "accord": round(accord_ia, 3) if accord_ia is not None else None,
                 "ratio_s1": round(ratio, 4) if ratio is not None else None},
        "usage": {"part": round(use_v, 4) if use_v is not None else None,
                  "rang_oit": round(r_oit_u, 3) if r_oit_u is not None else None,
                  "rang_usage": round(r_use, 3) if r_use is not None else None,
                  "ecart_rang": round(use_gap, 3) if use_gap is not None else None,
                  "accord": round(accord_use, 3) if accord_use is not None else None},
        "esco": {"part_verte": round(vert, 4) if vert is not None else None,
                 "mediane": round(statistics.median(esco.values()), 4) if esco else None,
                 "n_codes": len(esco_p)},
        "confiance": {"niveau": "reduite" if arbitrage and shown else level(conf), "valeur": round(conf, 3), **comps},
        "arbitrage": arbitrage,
        "isco": lignes,
        "sources": [k for k in SOURCES if k in used],
    }


def repere_cuts(medians: list[float]) -> tuple[float, float] | None:
    """(low cut, high cut): the REPERE_SHARE and 1 - REPERE_SHARE quantiles of the scored jobs' medians (inclusive method)."""
    if len(medians) < 5:
        return None
    k = round(1 / REPERE_SHARE)
    q = statistics.quantiles(sorted(medians), n=k, method="inclusive")
    return q[0], q[-1]


def repere_level(median: float, cuts: tuple[float, float]) -> str:
    lo, hi = cuts
    return "haut" if median >= hi else "bas" if median <= lo else "moyen"


def with_repere(jobs: list[tuple[str, str]]) -> tuple[list[tuple[str, str]], tuple[float, float] | None]:
    """Adds `repere` (level, the two cut points, the number of scored jobs) to every scored job."""
    parsed = [(m, json.loads(j)) for m, j in jobs]
    cuts = repere_cuts([d["score"]["median"] for _, d in parsed if d["score"]])
    out = []
    for m, d in parsed:
        if d["score"] and cuts:
            d["repere"] = {"niveau": repere_level(d["score"]["median"], cuts), "seuil_bas": round(cuts[0], 1),
                           "seuil_haut": round(cuts[1], 1), "part": REPERE_SHARE,
                           "n_metiers": sum(1 for _, x in parsed if x["score"])}
        else:
            d["repere"] = None
        out.append((m, json.dumps(d, ensure_ascii=False, sort_keys=True)))
    return out, cuts


# ------------------------------------------------------------------------------------------------------------------ build
def build(con, d: Path = DIR, textes: Path | None = None, details: dict | None = None) -> dict:
    """r35_cedefop, r35_isco and r35_metier (one JSON per job), beside the warehouse when the file exists (95 MB budget)."""
    from . import metiers as MT
    from . import robustesse_t1 as T1
    have = {t for (t,) in con.execute("SELECT table_name FROM information_schema.tables WHERE table_schema = 'core'").fetchall()}
    ced = read_cedefop(d / CEDEFOP_ZIP) if (d / CEDEFOP_ZIP).exists() else {}
    aei = read_aei(d / AEI_ZIP) if (d / AEI_ZIP).exists() else {}
    aug = isco_aug(con, aei) if "ia_theta_lien" in have else {}
    oe = read_oecd(d / OECD_XLSX) if (d / OECD_XLSX).exists() else {}
    oecd = isco_oecd(con, oe) if oe and {"ia_theta_lien", "ia_oit_isco"} <= have else {}
    esco = read_esco(d / ESCO_ZIP) if (d / ESCO_ZIP).exists() else {}
    use = read_aei_usage(d / AEI_ZIP) if (d / AEI_ZIP).exists() else {}
    usage = isco_usage(con, use) if use and {"ia_theta_lien", "ia_oit_isco"} <= have else {}
    lift = read_lift(d / LIFT_ZIP) if (d / LIFT_ZIP).exists() else {}
    erows = [[r[k] for k in sorted(ETUDES_COLS)] for r in (read_etudes(d / LIFT_ZIP) if (d / LIFT_ZIP).exists() else [])]
    blocks, romes, fams, apart = {}, {}, {}, {}
    if "onisep_metier" in have:
        for (mid,) in con.execute("SELECT met_id FROM core.onisep_metier ORDER BY 1").fetchall():
            dt = details[mid] if details and mid in details else MT.detail(con, mid)
            blocks[mid] = job(dt, aug, ced, oecd, esco, usage)
            romes[mid] = [c["rome"] for c in (dt.get("codes") or []) if c.get("rome")]
            fams[mid] = job_fams(dt)
            if blocks[mid].get("manque") == "demande_desaccord":
                apart[mid] = dt
    # owner, 2026-12-09: the jobs whose demand sources disagree, arbitrated by the observed employment (before LIFT, which may
    # still lower their agreement)
    emp = dares_emploi(T1.portraits_path(d)) if apart else {}
    arb = arbitrages(blocks, fams, emp) if emp else {}
    for mid, a in arb.items():
        blocks[mid] = job(apart[mid], aug, ced, oecd, esco, usage, arbitrage=a)
    fen = dares_fenetre(emp)
    arb_stat = {"desaccord": len(apart), "arbitres": len(arb), "notes": sum(1 for m in arb if blocks[m]["score"]),
                "cedefop": sum(1 for a in arb.values() if a["source"] == "cedefop"),
                "m2030": sum(1 for a in arb.values() if a["source"] == "m2030"),
                "annees_debut": list(fen[0]) if fen else None, "annees_fin": list(fen[1]) if fen else None,
                "marge": ARBITRE_MARGE} if apart else None
    lowered = apply_lift(blocks, romes, lift) if lift else 0
    val = lift_validation(blocks, lift) if lift else None
    jobs = [(m, json.dumps(b, ensure_ascii=False, sort_keys=True)) for m, b in blocks.items()]
    jobs, cuts = with_repere(jobs)
    crows = [[k, v["croissance_fr"], v["croissance_ue"], v["saut_2021"], v["croissance"], v["source_croissance"],
              v["remplacement"], v["postes"]] for k, v in sorted(ced.items())]
    irows = [[k, *(aug[k] if k in aug else (None, None, None)), *((oecd[k].get(x) for x in ("oecd", "oecd_s1", "ratio", "rang_oit", "rang_oecd"))
              if k in oecd else (None,) * 5), esco.get(k), *((usage[k].get(x) for x in ("usage", "rang_oit", "rang_usage")) if k in usage else (None,) * 3)]
             for k in sorted(set(aug) | set(oecd) | set(esco) | set(usage))]

    def write(c, p):
        c.execute(f"""CREATE OR REPLACE TABLE {p}r35_cedefop (isco2 VARCHAR, croissance_fr DOUBLE, croissance_ue DOUBLE,
                      saut_2021 DOUBLE, croissance DOUBLE, source_croissance VARCHAR, remplacement DOUBLE, postes DOUBLE)""")
        if crows:
            c.executemany(f"INSERT INTO {p}r35_cedefop VALUES (?, ?, ?, ?, ?, ?, ?, ?)", crows)
        c.execute(f"""CREATE OR REPLACE TABLE {p}r35_isco (isco VARCHAR, augmentation DOUBLE, n_onet INTEGER, niveau VARCHAR,
                      ocde DOUBLE, ocde_s1 DOUBLE, ratio_s1 DOUBLE, rang_oit DOUBLE, rang_ocde DOUBLE, esco_vert DOUBLE,
                      usage DOUBLE, rang_oit_usage DOUBLE, rang_usage DOUBLE)""")
        if irows:
            c.executemany(f"INSERT INTO {p}r35_isco VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", irows)
        c.execute(f"CREATE OR REPLACE TABLE {p}r35_etudes ({', '.join(f'{k} VARCHAR' for k in sorted(ETUDES_COLS))})")
        if erows:
            c.executemany(f"INSERT INTO {p}r35_etudes VALUES ({', '.join('?' * len(ETUDES_COLS))})", erows)
        c.execute(f"CREATE OR REPLACE TABLE {p}r35_validation (cle VARCHAR, data VARCHAR)")
        if val:
            c.execute(f"INSERT INTO {p}r35_validation VALUES ('lift_embauches', ?)", [json.dumps(val, sort_keys=True)])
        if arb_stat:
            c.execute(f"INSERT INTO {p}r35_validation VALUES ('arbitrage_dares', ?)", [json.dumps(arb_stat, sort_keys=True)])
        c.execute(f"CREATE OR REPLACE TABLE {p}r35_metier (met_id VARCHAR, data VARCHAR)")
        if jobs:
            c.executemany(f"INSERT INTO {p}r35_metier VALUES (?, ?)", jobs)

    if textes is None or not Path(textes).exists():
        write(con, "core.")
    else:
        import duckdb
        from . import rapports as RP
        for t in ("r35_cedefop", "r35_isco", "r35_etudes", "r35_validation", "r35_metier"):
            con.execute(f"DROP TABLE IF EXISTS core.{t}")
        RP._texts_con.cache_clear()
        tc = duckdb.connect(str(textes))
        try:
            write(tc, "")
            tc.execute("CHECKPOINT")
        finally:
            tc.close()
    shown = sum(1 for _, j in jobs if json.loads(j)["score"])
    return {"cedefop_groupes": len(crows), "cedefop_ue": sum(1 for r in crows if r[5] == "UE27"),
            "isco_aug": len(aug), "isco_ocde": len(oecd), "isco_esco": len(esco), "isco_usage": len(usage),
            "metiers": len(jobs), "metiers_score": shown, "repere": cuts,
            "arbitrage_dares": len(arb), "arbitrage_dares_score": (arb_stat or {}).get("notes", 0),
            "lift_metiers": sum(1 for _, j in jobs if json.loads(j).get("lift")), "lift_accord_abaisse": lowered,
            "etudes": len(erows), "validation_professions": (val or {}).get("n_professions")}


def _src(con):
    try:
        con.execute("SELECT 1 FROM core.r35_metier LIMIT 0")
        return con, "core."
    except duckdb.OutOfMemoryException:
        raise
    except Exception:  # noqa: BLE001
        pass
    try:
        from . import rapports as RP
        db = con.execute("SELECT path FROM duckdb_databases() WHERE database_name = current_database()").fetchone()
        f = RP.textes_path(Path(db[0])) if db and db[0] else None
        if f is None or not f.exists():
            return None, None
        c = RP._texts_con(str(f), f.stat().st_mtime_ns).cursor()
        c.execute("SELECT 1 FROM r35_metier LIMIT 0")
        return c, ""
    except duckdb.OutOfMemoryException:
        raise
    except Exception:  # noqa: BLE001
        return None, None


# owner, 2026-12-01 (PR R1, option B): a job is READ like a formation, on five levels among the scored jobs (the best 10 %, the
# next 20 %, the 40 % in the middle, then 20 % and 10 %), placed scenario by scenario with the formations' own rule
# (robustesse_formation.niveau5: ties never above or below). The page leads with the CENTRAL scenario's level and says, in words,
# each other scenario that gives another level (« plus exposé si l'IA s'accélère »). Computed once per warehouse from the stored
# scenarios: no new build step, the score and the 20 % repère unchanged.
ECHELLE_SCENARIOS = ("S1", "S2", "S3")
ECHELLE_CENTRAL = "S2"
_ECH: dict = {}


def echelle_levels(blocks: dict) -> dict:
    """{job: level block} from {job: stored block}: every scored job with its three scenarios, placed among them (pure)."""
    from . import robustesse_formation as RF
    sc = {m: x["scenarios"] for m, x in blocks.items()
          if x.get("score") and x.get("scenarios") and all(x["scenarios"].get(s) is not None for s in ECHELLE_SCENARIOS)}
    if len(sc) < RF.MIN_ECHELLE:
        return {}
    refs = {s: sorted(v[s] for v in sc.values()) for s in ECHELLE_SCENARIOS}
    return {m: {"central": RF.niveau5(v[ECHELLE_CENTRAL], refs[ECHELLE_CENTRAL]),
                "scenarios": {s: RF.niveau5(v[s], refs[s]) for s in ECHELLE_SCENARIOS},
                "n_metiers": len(sc), "parts": list(RF.ECHELLE_PARTS)} for m, v in sc.items()}


def echelles(con) -> dict:
    """{job: {"central": level, "scenarios": {S1, S2, S3: level}, "n_metiers", "parts"}} for every scored job, once per warehouse."""
    c, p = _src(con)
    if c is None:
        return {}
    from . import carte
    return carte.once(_ECH, carte._fingerprint(con), lambda: echelle_levels(
        {m: json.loads(d) for m, d in c.execute(f"SELECT met_id, data FROM {p}r35_metier").fetchall()}))


def for_metier(con, met_id: str) -> dict | None:
    c, p = _src(con)
    if c is None:
        return None
    r = c.execute(f"SELECT data FROM {p}r35_metier WHERE met_id = ?", [met_id]).fetchone()
    if not r:
        return None
    out = json.loads(r[0])
    # owner, 2026-12-28: the hiring trend stored at build is the main profession of the ROME sheet, often another occupation than
    # the job's (the gardeners' for an architect). It is never served: the page reads the reviewed table (embauches.py)
    if out.get("lift"):
        out["lift"] = {k: v for k, v in out["lift"].items() if k not in ("embauches", "jeunes_min", "jeunes_max")}
    from . import embauches
    out["embauches"] = embauches.for_metier(met_id)
    if out["embauches"] and out["embauches"]["professions"] and "lift" not in out.get("sources", []):
        out["sources"] = [*out.get("sources", []), "lift"]
    out["sources_detail"] = [{"id": k, "libelle": SOURCES[k], "annee": SOURCE_YEAR[k]} for k in out.get("sources", [])]
    if out["embauches"] and (out["embauches"]["compte"] or out["embauches"]["public"]):     # quoted beside the hiring figure, never in the score
        out["sources_detail"].append({"id": "portraits", "libelle": embauches.SOURCE_PARTS, "annee": 2025})
    out["echelle"] = echelles(con).get(met_id)
    return out
