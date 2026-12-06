"""Robustesse remodel, module 3.1 start (owner, 2026-12-06): five measures of exposure to AI on ONE unit, compared. SHADOW.

The specification's module 3.1 builds the exposure factor from several published indices. Before any of them enters a calculation,
this module puts five on the same unit, the ISCO-08 4-digit group, and MEASURES how far they agree. Nothing a student reads changes:
the method page (`/robustesse`) prints the comparison, the score keeps the OIT exposure alone (model 2027.3).

- OIT 2025 (Gmyrek et al.): the published mean per ISCO-08 group, as it is (`core.ia_oit_isco`).
- OCDE 2026 (AI Capability Gap Index, reversed and normalised): per O*NET-SOC 2019 occupation (`robustesse.read_oecd`).
- Eloundou et al. (« GPTs are GPTs », Science 2024): the GPT-4 rating β = E1 + 0.5 E2 per O*NET-SOC 2019 occupation (the paper's
  headline measure; the human annotators' β is kept beside it), from the authors' own file (MIT licence).
- Felten, Raj and Seamans (2021), AIOE per SOC 2010 occupation: centred and reduced, so only its RANKS are read (never a level).
- LIFT (HEC Paris, 2026): the index per ROME 4.0 sheet.

Links are the official tables only, never a match on titles: O*NET -> SOC 2018 -> SOC 2010 -> ISCO-08 (`core.ia_theta_lien`, BLS),
SOC 2010 -> ISCO-08 (the same BLS links), ROME -> ISCO-08 (`core.nomen_rome_isco`, 4-digit codes only). An ISCO group takes the MEAN of
the occupations or sheets linked to it (the OECD's rule in robustesse.isco_oecd), with their count. Comparisons are RANKS (Spearman),
every pair on the groups both measures cover, with its count; never a composite, never a « best » index.
"""
from __future__ import annotations

import csv
import json
import statistics
from pathlib import Path

VERSION = "rm1-e"
ELOUNDOU_CSV = "eloundou_gpts_occ_level.csv"
FELTEN_XLSX = "AIOE_DataAppendix.xlsx"
INDICES = ("oit", "ocde", "eloundou", "felten", "lift")
LABELS = {"oit": "OIT 2025 (Gmyrek et al.)", "ocde": "OCDE 2026 (écart de capacités)", "eloundou": "Eloundou et al. 2024 (GPT-4, β)",
          "felten": "Felten, Raj et Seamans 2021 (AIOE)", "lift": "LIFT 2026 (HEC Paris)"}
ACCORD, DESACCORD = 0.7, 0.3       # fixed reading of a Spearman correlation: >= 0.7 « vont dans le même sens », < 0.3 « se contredisent ou s'ignorent »
ECART_RANG = 0.30                  # per pair: a group whose two ranks (0-1) are more than 30 points apart is « classé très différemment »
MIN_PAIR = 30                      # no correlation printed on fewer groups


def _mean_by(links: dict, values: dict) -> dict:
    """{isco: (mean, n)} over the linked keys that carry a value."""
    out = {}
    for isco, keys in links.items():
        v = [values[k] for k in sorted(keys) if k in values]
        if v:
            out[isco] = (statistics.fmean(v), len(v))
    return out


def read_eloundou(path: Path) -> dict:
    """{O*NET-SOC 2019 code: (gpt4_beta, human_beta)} from the authors' occ_level.csv (columns by NAME)."""
    out = {}
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            code = (r.get("O*NET-SOC Code") or "").strip()
            try:
                out[code] = (float(r["dv_rating_beta"]), float(r["human_rating_beta"]))
            except (KeyError, TypeError, ValueError):
                continue
    return out


def read_felten(path: Path) -> dict:
    """{SOC 2010 code: AIOE} from Data Appendix A (header row « SOC Code, Occupation Title, AIOE »)."""
    import openpyxl
    ws = openpyxl.load_workbook(str(path), read_only=True, data_only=True)["Appendix A"]
    rows = list(ws.iter_rows(values_only=True))
    head = [str(x or "").strip() for x in rows[0]]
    i, j = head.index("SOC Code"), head.index("AIOE")
    return {str(r[i]).strip(): float(r[j]) for r in rows[1:] if r and r[i] and isinstance(r[j], (int, float))}


def collect(con, d: Path) -> dict:
    """{index: {isco: (value, n linked)}} for the five measures present (a missing file or table = an absent index)."""
    from . import robustesse as RJ
    have = {t for (t,) in con.execute("SELECT table_name FROM information_schema.tables WHERE table_schema = 'core'").fetchall()}
    out: dict = {}
    if "ia_oit_isco" in have:
        out["oit"] = {k: (float(v), 1) for k, v in con.execute(
            "SELECT isco, moyenne FROM core.ia_oit_isco WHERE moyenne IS NOT NULL").fetchall()}
    onet: dict = {}
    soc: dict = {}
    if "ia_theta_lien" in have:
        for o, s, i in con.execute("SELECT DISTINCT onet, soc2010, isco FROM core.ia_theta_lien").fetchall():
            onet.setdefault(i, set()).add(o)
            soc.setdefault(i, set()).add(s)
    if onet and (d / RJ.OECD_XLSX).exists():
        out["ocde"] = _mean_by(onet, {k: v[0] for k, v in RJ.read_oecd(d / RJ.OECD_XLSX).items()})
    if onet and (d / ELOUNDOU_CSV).exists():
        el = read_eloundou(d / ELOUNDOU_CSV)
        out["eloundou"] = _mean_by(onet, {k: v[0] for k, v in el.items()})
        out["eloundou_humain"] = _mean_by(onet, {k: v[1] for k, v in el.items()})
    if soc and (d / FELTEN_XLSX).exists():
        out["felten"] = _mean_by(soc, read_felten(d / FELTEN_XLSX))
    if "nomen_rome_isco" in have and (d / RJ.LIFT_ZIP).exists():
        rome: dict = {}
        for r, i in con.execute("SELECT DISTINCT rome, isco FROM core.nomen_rome_isco WHERE precision = 4").fetchall():
            rome.setdefault(i, set()).add(r)
        fiches = (RJ.read_lift(d / RJ.LIFT_ZIP) or {}).get("fiches") or {}
        out["lift"] = _mean_by(rome, {k: v["indice"] for k, v in fiches.items() if v.get("indice") is not None})
    return out


def ranks(values: dict) -> dict:
    """{key: rank in 0-1} with ties at their mean rank (0 = least exposed)."""
    keys = sorted(values, key=lambda k: (values[k], k))
    n = len(keys)
    out, i = {}, 0
    while i < n:
        j = i
        while j + 1 < n and values[keys[j + 1]] == values[keys[i]]:
            j += 1
        r = ((i + j) / 2) / (n - 1) if n > 1 else 0.5
        for k in keys[i:j + 1]:
            out[k] = r
        i = j + 1
    return out


def gap_share(a: dict, b: dict) -> float | None:
    """Share of the groups both cover whose ranks (0-1, on that common set) are more than ECART_RANG apart."""
    common = sorted(set(a) & set(b))
    if not common:
        return None
    ra, rb = ranks({k: a[k] for k in common}), ranks({k: b[k] for k in common})
    return sum(1 for k in common if abs(ra[k] - rb[k]) > ECART_RANG + 1e-9) / len(common)


def spearman(a: dict, b: dict) -> tuple[float | None, int]:
    common = sorted(set(a) & set(b))
    if len(common) < 3:
        return None, len(common)
    ra, rb = ranks({k: a[k] for k in common}), ranks({k: b[k] for k in common})
    x, y = [ra[k] for k in common], [rb[k] for k in common]
    mx, my = statistics.fmean(x), statistics.fmean(y)
    sxy = sum((p - mx) * (q - my) for p, q in zip(x, y))
    sx, sy = sum((p - mx) ** 2 for p in x) ** 0.5, sum((q - my) ** 2 for q in y) ** 0.5
    return (sxy / (sx * sy) if sx and sy else None), len(common)


def compare(vals: dict, perimetre: set | None = None) -> dict:
    """The comparison: coverage of each index over the groups the site's jobs reach (`perimetre`), Spearman per pair, the groups
    every index covers, the first principal component of their ranks, and the groups ranked far apart."""
    from .robustesse_diagnostics import pca_first
    v = {k: {i: x[0] for i, x in vals[k].items()} for k in INDICES if vals.get(k)}
    per = sorted(perimetre) if perimetre else sorted(set().union(*[set(x) for x in v.values()]) if v else set())
    couverture = {k: {"n": sum(1 for i in per if i in x), "part": round(sum(1 for i in per if i in x) / len(per), 4) if per else None}
                  for k, x in v.items()}
    paires = []
    ks = [k for k in INDICES if k in v]
    for a in range(len(ks)):
        for b in range(a + 1, len(ks)):
            xa, xb = {i: v[ks[a]][i] for i in per if i in v[ks[a]]}, {i: v[ks[b]][i] for i in per if i in v[ks[b]]}
            rho, n = spearman(xa, xb)
            g = gap_share(xa, xb)
            ok = rho is not None and n >= MIN_PAIR
            paires.append({"a": ks[a], "b": ks[b], "n": n, "spearman": round(rho, 4) if ok else None,
                           "ecart_30": round(g, 4) if ok and g is not None else None})
    commun = [i for i in per if all(i in v[k] for k in ks)]
    rk = {k: ranks({i: v[k][i] for i in commun}) for k in ks} if commun else {}
    cp = pca_first([tuple(rk[k][i] for k in ks) for i in commun]) if len(commun) >= MIN_PAIR and len(ks) >= 2 else None
    return {"indices": ks, "perimetre": len(per), "couverture": couverture, "paires": paires, "commun": len(commun),
            "premiere_composante": round(cp, 4) if cp is not None else None}


def perimetre(textes: Path | None, con=None) -> set:
    """The ISCO-08 groups the site's scored jobs reach (r35_metier's isco lines)."""
    rows = []
    try:
        if textes is not None and Path(textes).exists():
            import duckdb
            c = duckdb.connect(str(textes), read_only=True)
            try:
                rows = c.execute("SELECT data FROM r35_metier").fetchall()
            finally:
                c.close()
        elif con is not None:
            rows = con.execute("SELECT data FROM core.r35_metier").fetchall()
    except Exception:  # noqa: BLE001
        return set()
    out = set()
    for (d,) in rows:
        for line in (json.loads(d).get("isco") or []):
            code = str(line.get("code") or line.get("isco") or "")
            if len(code) == 4 and code.isdigit():
                out.add(code)
    return out


def build(con, textes: Path | None, d: Path) -> dict:
    """r35_indices (one JSON block, key `indices_<VERSION>`) beside the warehouse; never read by a student-facing page."""
    vals = collect(con, d)
    per = perimetre(textes, con)
    res = {"version": VERSION, "comparaison": compare(vals, per or None),
           "humain": ({"spearman_gpt4_humain": round(spearman(*(
               {i: x[0] for i, x in vals[k].items() if not per or i in per} for k in ("eloundou", "eloundou_humain")))[0] or 0, 4)}
               if vals.get("eloundou") and vals.get("eloundou_humain") else None)}
    blob = json.dumps(res, ensure_ascii=False, sort_keys=True)
    if textes is not None and Path(textes).exists():
        import duckdb
        from . import rapports as RP
        RP._texts_con.cache_clear()
        tc = duckdb.connect(str(textes))
        try:
            tc.execute("CREATE OR REPLACE TABLE r35_indices (cle VARCHAR, data VARCHAR)")
            tc.execute("INSERT INTO r35_indices VALUES (?, ?)", [f"indices_{VERSION}", blob])
        finally:
            tc.close()
        RP._texts_con.cache_clear()
    else:
        con.execute("CREATE OR REPLACE TABLE core.r35_indices (cle VARCHAR, data VARCHAR)")
        con.execute("INSERT INTO core.r35_indices VALUES (?, ?)", [f"indices_{VERSION}", blob])
    return {"indices": res["comparaison"]["indices"], "commun": res["comparaison"]["commun"]}


def stored(con=None) -> dict | None:
    """The stored comparison, read like robustesse_diagnostics.stored (None before the first build that computed it)."""
    import os
    from . import robustesse as RJ
    try:
        if con is None:
            from . import config
            from . import rapports as RP
            f = RP.textes_path(Path(os.environ.get("SUPTRACKER_DB", config.DB_PATH)))
            if not f.exists():
                return None
            c, p = RP._texts_con(str(f), f.stat().st_mtime_ns).cursor(), ""
        else:
            c, p = RJ._src(con)
            if c is None:
                return None
        row = c.execute(f"SELECT data FROM {p}r35_indices WHERE cle = ?", [f"indices_{VERSION}"]).fetchone()
    except Exception:  # noqa: BLE001
        return None
    return json.loads(row[0]) if row else None
