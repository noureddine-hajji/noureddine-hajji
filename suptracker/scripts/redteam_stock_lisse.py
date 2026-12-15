"""Red team of the stock criterion's later readings: smoothed employment (pre-registration v43, `stock_lisse`) and flows of
« Les métiers en 2022 » (pre-registration v44, `flux_m2022` / `stock_m2022`), both in `robustesse_demande_offre`.

  SL1 frozen: v43's text has its registered digest and states its rule (three years, « en arrière », 10 % / 80 %, one attempt);
      the result carries v43's digest and its own frozen digest, and another file is refused.
  SL2 crafted: an OWN pure-Python re-derivation (trailing mean, start from the smoothed 2015, v39's equation, shares within 10 %,
      the two references, the 2006-2015 trend over nine years) equals the module on hand cases (constant, geometric, noisy,
      a family exactly at 10 %); a missing year stops it.
  SL3 real data: the module and the own re-derivation on the real families and Dares series equal the stored result; v39's
      unsmoothed reading is reproduced exactly (the script's own guard).
  SL4 the method page follows the stored figures (2024 share, threshold, median gap, verdict, both references, a table row per
      year with both readings), says « exploratoire » and that no other window will be tried; a passed reading says so;
      sentences <= 30 words.
  SL6 v44 frozen and crafted: v44 registered and states its rule (central scenario, pairs, 2023-2024 flux, one attempt); an OWN
      reading of a crafted Tableau B (a pair split, « AUTRES » skipped, a missing family and a code read twice stop it) and an OWN
      reconstitution (d = departures / employment 2012 / 10, posts / 10, observed and smoothed) equal the module.
  SL7 v44 real data: the module and the own re-derivation on the real families, Tableau B (its frozen digest) and Dares series
      equal the stored result; the earlier readings copied are v39's and v43's.
  SL8 the method page's v44 block follows the stored figures (2024 share, threshold, median gap, verdict, smoothed share, one row
      per year with the three readings) and says « exploratoire » and the one attempt; sentences <= 30 words.
  SL9 mutation test: every seeded bug is caught.

Run: python scripts/redteam_stock_lisse.py [--real]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
SRC = {"do": ROOT / "suptracker" / "robustesse_demande_offre.py", "m": ROOT / "suptracker" / "methode_robustesse.py",
       "s45": ROOT / "scripts" / "stock_criteres_calcul.py", "s46": ROOT / "scripts" / "stock_v46_calcul.py"}
V43 = ROOT / "docs" / "robustesse" / "preenregistrement-v43.md"
V45 = ROOT / "docs" / "robustesse" / "preenregistrement-v45.md"
V46 = ROOT / "docs" / "robustesse" / "preenregistrement-v46.md"
CHECKS = []
TOL = 1e-12


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


def load(key: str, src: str, name: str):
    m = types.ModuleType(name)
    m.__file__, m.__package__ = str(SRC[key]), "suptracker"
    sys.modules[name] = m
    exec(compile(src, str(SRC[key]), "exec"), m.__dict__)
    return m


class Ctx:
    def __init__(self, real: bool, src: dict | None = None):
        self.real = real
        self.src = src or {k: p.read_text(encoding="utf-8") for k, p in SRC.items()}
        self.D = load("do", self.src["do"], "suptracker.robustesse_demande_offre_rt43")
        msrc = self.src["m"].replace("from . import robustesse_demande_offre as DO\n",
                                     "import suptracker.robustesse_demande_offre_rt43 as DO\n")
        self.M = load("m", msrc, "suptracker.methode_robustesse_rt43")


# ---- own computation (pure Python) ------------------------------------------------------------------------------------
def own_lisse(row: list[float], w: int = 3) -> list:
    return [None if j < w - 1 else sum(row[j - w + 1:j + 1]) / w for j in range(len(row))]


def own_parts(model: list[list[float]], obs: list[list[float]], a0: int) -> dict:
    n = len(obs)
    return {str(a0 + t): sum(1 for i in range(n) if abs(model[i][t] - obs[i][t]) / obs[i][t] <= 0.10) / n
            for t in range(len(obs[0]))}


def own_stock(fams: list[dict], annees: tuple, E: list[list[float]], a0: int = 2015, a1: int = 2024) -> dict:
    S = [own_lisse(r) for r in E]
    i0 = annees.index(a0)
    steps = a1 - a0
    obs = [r[i0:i0 + steps + 1] for r in S]
    if any(v is None for r in obs for v in r):
        raise ValueError("incomplete")
    model = []
    for f, o in zip(fams, obs):
        n, row = o[0], [o[0]]
        flux = (f["departs"] + f["creations"]) * 1000 / 11
        for _ in range(steps):
            n = n * (1 - f["d"]) + flux
            row.append(n)
        model.append(row)
    j0 = annees.index(a0 - 9)
    held = [[o[0]] * (steps + 1) for o in obs]
    trend = []
    for r, o in zip(S, obs):
        p = math.log(r[i0] / r[j0]) / 9
        trend.append([o[0] * math.exp(p * t) for t in range(steps + 1)])
    parts = own_parts(model, obs, a0)
    gaps = sorted(abs(m[-1] - o[-1]) / o[-1] for m, o in zip(model, obs))
    k = len(gaps)
    med = gaps[k // 2] if k % 2 else (gaps[k // 2 - 1] + gaps[k // 2]) / 2
    return {"parts": parts, "reussi": all(v >= 0.80 for v in parts.values()), "ecart_median_2024": med,
            "reperes": {"emploi_initial": own_parts(held, obs, a0), "tendance_passee": own_parts(trend, obs, a0),
                        "tendance_annees": [a0 - 9, a0]}}


def same(a, b) -> bool:
    if isinstance(a, dict) and isinstance(b, dict):
        return set(a) == set(b) and all(same(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool):
        return abs(a - b) <= TOL * max(1.0, abs(b))
    return a == b


def crafted():
    annees = tuple(range(2004, 2025))
    n = len(annees)
    E = [[1000.0] * n,                                                         # constant
         [2000.0 * 1.02 ** i for i in range(n)],                               # geometric
         [1500.0 * (1 + (0.03 if i % 2 else -0.03)) for i in range(n)],         # noisy around a level
         [800.0 + 10 * i for i in range(n)],                                   # linear
         [1200.0 * (1.05 if i == n - 1 else 1.0) for i in range(n)],           # a jump in the last year
         [300.0 * 1.15 ** i for i in range(n)]]                                # fast growth: the trend's length matters
    fams = [{"code": c, "d": d, "departs": dep, "creations": cr, "debutants": dep}
            for c, d, dep, cr in (("A", 0.03, 0.03, 0.0), ("B", 0.03, 0.06, 0.4), ("C", 0.02, 0.03, 0.0),
                                  ("D", 0.025, 0.02, 0.1), ("E", 0.03, 0.036, 0.0), ("F", 0.02, 0.01, 1.5))]
    return fams, annees, E


# ---- checks -----------------------------------------------------------------------------------------------------------
@check("SL1 frozen: v43 registered and states its rule; the result's digests enforced")
def sl1(c: Ctx):
    bad = []
    pub = {e[0]: e[3] for e in c.M.PREENREGISTREMENT}
    dig = hashlib.sha256(V43.read_bytes()).hexdigest()
    if pub.get("43") != dig:
        bad.append("v43 digest not registered")
    t = V43.read_text(encoding="utf-8")
    for need in ("t − 2, t − 1 et t", "en arrière", "10 % près", "80 % des familles", "Une seule tentative", "exploratoire",
                 "2004-2006", "neuf ans"):
        if need not in t:
            bad.append(f"v43 lacks {need!r}")
    if c.D.LISSAGE != 3 or tuple(c.D.CRIT_STOCK) != (0.10, 0.80) or tuple(c.D.STOCK_ANNEES) != (2015, 2024):
        bad.append("constants differ from v43")
    s = c.D.stored_stock_lisse()
    if not s:
        bad.append("no stored result")
    else:
        if s.get("preenregistrement") != {"version": "43", "empreinte": dig}:
            bad.append("result not tied to v43's digest")
        if hashlib.sha256(c.D.STOCK_LISSE.read_bytes()).hexdigest() != c.D.EMPREINTE_STOCK_LISSE:
            bad.append("result digest")
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.json"
            p.write_text(c.D.STOCK_LISSE.read_text() + " ")
            try:
                c.D.stored_stock_lisse(p)
                bad.append("an altered file is accepted")
            except ValueError:
                pass
    return not bad, f"{bad or 'v43 registered, rule stated, result tied and digest enforced'}"


@check("SL2 crafted: an own re-derivation equals the module; a missing year stops it")
def sl2(c: Ctx):
    import numpy as np
    bad = []
    fams, annees, E = crafted()
    bumped = [r[:-1] + [r[-1] * 1.04] for r in E]                  # every family's last year moves: raw and smoothed differ
    for case in (E, bumped):
        own = own_stock(fams, annees, case)
        mod = json.loads(json.dumps(c.D.stock_lisse(fams, {"annees": annees, "emploi": np.array(case)})))
        for k in ("parts", "reussi", "ecart_median_2024", "reperes"):
            if not same(mod.get(k), own[k]):
                bad.append(f"{k}: module {mod.get(k)} own {own[k]}")
    own = own_stock(fams, annees, E)
    if own["reperes"]["tendance_passee"]["2024"] < 0.6:
        bad.append("the crafted geometric and constant families must follow their trend")
    sm = c.D.lisse(np.array(E))
    if not (np.isnan(sm[0, 1]) and abs(sm[1, 2] - sum(E[1][:3]) / 3) < 1e-9):
        bad.append("trailing window")
    short = {"annees": tuple(range(2005, 2025)), "emploi": np.array([r[1:] for r in E])}   # 2006 smoothed needs 2004
    try:
        c.D.stock_lisse(fams, short)
        bad.append("a series without 2006 smoothed is accepted")
    except c.D.DonneeManquante:
        pass
    return not bad, f"{bad or 'shares, references, median gap and the trailing window agree; a short series stops'}"


@check("SL3 real data: module and own re-derivation equal the stored result; v39 reproduced")
def sl3(c: Ctx):
    if not c.real:
        return True, "skipped (crafted mode)"
    import duckdb
    from suptracker import config
    if not Path(config.DB_PATH).exists():
        return True, "skipped (no warehouse)"
    bad = []
    s = c.D.stored_stock_lisse()
    con = duckdb.connect(str(config.DB_PATH), read_only=True)
    fams = c.D.familles(con)
    emp = c.D.emploi_familles(fams)
    v39 = json.loads(json.dumps(c.D.reconstitue_stock(fams, emp)))
    st = (c.D.stored() or {}).get("criteres", {}).get("stock", {})
    if not same(v39["parts"], st.get("parts")) or not same(v39["reperes"], st.get("reperes")):
        bad.append("v39's unsmoothed reading is not reproduced")
    mod = json.loads(json.dumps(c.D.stock_lisse(fams, emp)))
    own = own_stock(fams, tuple(emp["annees"]), emp["emploi"].tolist())
    for k in ("parts", "reussi", "ecart_median_2024", "reperes"):
        if not same(mod.get(k), s.get(k)):
            bad.append(f"module differs from stored on {k}: {str(mod.get(k))[:200]} vs {str(s.get(k))[:200]}")
        if not same(own[k], s.get(k)):
            bad.append(f"own differs from stored on {k}")
    if s.get("version_39", {}).get("parts") != st.get("parts"):
        bad.append("the stored v39 shares are not v39's")
    return not bad, f"{bad or f'{len(fams)} families: stored = module = own; v39 reproduced'}"


def sentences(html: str) -> list[str]:
    t = re.sub(r"<[^>]+>", " ", html)
    t = re.sub(r"\s+", " ", t)
    return [x.strip() for x in re.split(r"(?<=[.!?])\s+(?=[A-ZÉÈÀÇ])", t) if x.strip()]


@check("SL4 the method page follows the stored figures; exploratory and one attempt said; short sentences")
def sl4(c: Ctx):
    bad = []
    M = c.M
    s = c.D.stored_stock_lisse()
    page = M.stock_lisse_html()
    plain = " ".join(sentences(page))
    fin = max(s["parts"])
    for need in (f"En {fin}, {M.pct(s['parts'][fin])} des familles", f"pour {M.pct(s['seuil'])} demandés",
                 f"écart médian {M.pct(s['ecart_median_2024'])}", "exploratoire", "Aucune autre fenêtre",
                 f"laisse {M.pct(s['reperes']['emploi_initial'][fin])}", f"en laisse {M.pct(s['reperes']['tendance_passee'][fin])}",
                 "pré-enregistrement 43"):
        if need not in plain:
            bad.append(f"page lacks {need!r}")
    if ("reste non accepté" in plain) == bool(s["reussi"]):
        bad.append("verdict wording")
    for a in s["parts"]:
        row = re.search(rf'data-label="Année">{a}</th><td data-label="Emploi d\'une année">([^<]+)</td>'
                        rf'<td data-label="Emploi lissé">([^<]+)</td>', page)
        if not row or row.group(1) != M.pct(s["version_39"]["parts"][a]) or row.group(2) != M.pct(s["parts"][a]):
            bad.append(f"row {a}")
    if "stock lissé" not in M.demande_offre_html() and "pré-enregistrement 43" not in M.demande_offre_html():
        bad.append("the block is not on the method page")
    long = [x for x in sentences(re.sub(r"<table.*?</table>", " ", page, flags=re.S)) if len(x.split()) > 30]
    if long:
        bad.append(f"sentences over 30 words {long[:2]}")
    orig = c.D.stored_stock_lisse
    c.D.stored_stock_lisse = lambda path=None: dict(s, reussi=True, parts={k: 0.9 for k in s["parts"]})
    try:
        p2 = " ".join(sentences(M.stock_lisse_html()))
        if "accepté en lecture lissée" not in p2 or "reste non accepté" in p2:
            bad.append("a passed reading is not said")
        c.D.stored_stock_lisse = lambda path=None: dict(s, parts={**s["parts"], fin: 0.37}, ecart_median_2024=0.2345)
        p3 = " ".join(sentences(M.stock_lisse_html()))
        if f"En {fin}, 37 % des familles" not in p3 or "écart médian 23 %" not in p3:
            bad.append("the figures are not read from the stored result")
    finally:
        c.D.stored_stock_lisse = orig
    return not bad, f"{bad or 'figures, rows, verdict, references and wording follow the stored result'}"


V44 = ROOT / "docs" / "robustesse" / "preenregistrement-v44.md"


def own_flux(fams: list[dict], rows: list[dict]) -> dict:
    mem = {m: f["code"] for f in fams for m in f["membres"]}
    got = {}
    for r in rows:
        if r["niveau"] != "famille" or r["code"] == "AUTRES":
            continue
        fs = {mem.get(c) for c in r["code"].split("-")}
        if len(fs) != 1 or None in fs:
            raise ValueError(r["code"])
        got.setdefault(fs.pop(), []).append(r)
    out = {}
    for f in fams:
        rs = got.get(f["code"])
        if not rs:
            raise ValueError("missing " + f["code"])
        codes = [c for r in rs for c in r["code"].split("-")]
        if sorted(codes) != sorted(f["membres"]):
            raise ValueError("members " + f["code"])
        po = sum(r["postes_central"] for r in rs)
        cr = sum(r["creations_central"] for r in rs)
        e12 = sum(r["emploi_2022"] for r in rs) - cr
        out[f["code"]] = (po, (po - cr) / e12 / 10)
    return out


def own_m2022(fams, annees, E, rows, a0=2015, a1=2024) -> dict:
    fx = own_flux(fams, rows)
    i0 = annees.index(a0)
    steps = a1 - a0
    res = {}
    for nom, M_ in (("observe", E), ("lisse", [own_lisse(r) for r in E])):
        obs = [r[i0:i0 + steps + 1] for r in M_]
        model = []
        for f, o in zip(fams, obs):
            po, d = fx[f["code"]]
            n, row = o[0], [o[0]]
            for _ in range(steps):
                n = n * (1 - d) + po * 1000 / 10
                row.append(n)
            model.append(row)
        parts = own_parts(model, obs, a0)
        gaps = sorted(abs(m[-1] - o[-1]) / o[-1] for m, o in zip(model, obs))
        k = len(gaps)
        med = gaps[k // 2] if k % 2 else (gaps[k // 2 - 1] + gaps[k // 2]) / 2
        res[nom] = {"parts": parts, "reussi": all(v >= 0.80 for v in parts.values()), "ecart_median_2024": med}
    return res


def crafted_b(fams):
    rows = [{"niveau": "domaine", "code": "A", "postes_central": 999, "creations_central": 9, "emploi_2022": 9999},
            {"niveau": "famille", "code": "AUTRES", "postes_central": 5, "creations_central": 1, "emploi_2022": 50}]
    vals = {"A": (30, 5, 1000), "B": (60, 40, 2400), "C": (36, -10, 1500), "D": (30, 10, 1000), "E": (40, 8, 1200), "F": (80, 60, 1500)}
    for f in fams:
        po, cr, e = vals[f["code"]]
        if f["code"] == "F":     # a family published as two pairs
            rows += [{"niveau": "famille", "code": "F1-F2", "postes_central": po // 2, "creations_central": cr // 2, "emploi_2022": e // 2},
                     {"niveau": "famille", "code": "F3-F4", "postes_central": po - po // 2, "creations_central": cr - cr // 2,
                      "emploi_2022": e - e // 2}]
        else:
            rows.append({"niveau": "famille", "code": f["membres"][0], "postes_central": po, "creations_central": cr, "emploi_2022": e})
    return rows


def crafted_fams():
    fams, annees, E = crafted()
    for f in fams:
        f["membres"] = ("F1", "F2", "F3", "F4") if f["code"] == "F" else (f["code"] + "0Z",)
    return fams, annees, E


@check("SL6 v44 frozen and crafted: registered, rule stated; own Tableau B reading and reconstitution equal the module")
def sl6(c: Ctx):
    import numpy as np
    bad = []
    pub = {e[0]: e[3] for e in c.M.PREENREGISTREMENT}
    dig = hashlib.sha256(V44.read_bytes()).hexdigest()
    if pub.get("44") != dig:
        bad.append("v44 digest not registered")
    t = V44.read_text(encoding="utf-8")
    for need in ("scénario central", "D0Z+D3Z", "« AUTRES » n'est pas lue", "2023 et 2024", "Une seule tentative", "exploratoire",
                 "emploi_2012 / 10", "postes[r] / 10", c.D.EMPREINTE_TABLEAU_B):
        if need not in t:
            bad.append(f"v44 lacks {need!r}")
    fams, annees, E = crafted_fams()
    rows = crafted_b(fams)
    own = own_m2022(fams, annees, E, rows)
    mod = json.loads(json.dumps(c.D.stock_m2022(fams, {"annees": annees, "emploi": np.array(E)}, rows)))
    for nom in ("observe", "lisse"):
        for k in ("parts", "reussi", "ecart_median_2024"):
            if not same(mod["lectures"][nom][k], own[nom][k]):
                bad.append(f"{nom} {k}: module {mod['lectures'][nom][k]} own {own[nom][k]}")
    if mod["reussi"] != own["observe"]["reussi"]:
        bad.append("the verdict is not the observed reading's")
    # a steady world where the observed reading passes and the smoothed one fails (a spike in 2014 inflates the smoothed start)
    flat = [{"niveau": "famille", "code": f["membres"][0] if f["code"] != "F" else k, "postes_central": 30 if f["code"] != "F" else 15,
             "creations_central": 0, "emploi_2022": 1000 if f["code"] != "F" else 500}
            for f in fams for k in (["F1-F2", "F3-F4"] if f["code"] == "F" else [None])]
    Es = [[1000.0 * 1000 * (1.6 if a == 2014 else 1.0) for a in annees] for _ in fams]
    m2 = c.D.stock_m2022(fams, {"annees": annees, "emploi": np.array(Es)}, flat)
    if not (m2["lectures"]["observe"]["reussi"] and not m2["lectures"]["lisse"]["reussi"] and m2["reussi"]):
        bad.append("the verdict is not the observed reading's (steady world)")
    if mod["flux"]["F"]["lignes"] != ["F1-F2", "F3-F4"]:
        bad.append("pairs not summed")
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        q = Path(d) / "x.json"
        q.write_text(c.D.STOCK_M2022.read_text() + " ")
        try:
            c.D.stored_stock_m2022(q)
            bad.append("an altered v44 file is accepted")
        except ValueError:
            pass
    for name, rr in (("a missing family", [r for r in rows if r["code"] != "A0Z"]),
                     ("a code read twice", rows + [dict(rows[2])]),
                     ("a pair across two families", rows + [{"niveau": "famille", "code": "A0Z-B0Z", "postes_central": 1,
                                                             "creations_central": 0, "emploi_2022": 10}])):
        try:
            c.D.flux_m2022(fams, rr)
            bad.append(f"{name} accepted")
        except c.D.DonneeManquante:
            pass
    return not bad, f"{bad or 'v44 registered; pairs, AUTRES, gaps and both readings agree with the own re-derivation'}"


@check("SL7 v44 real data: module and own re-derivation equal the stored result")
def sl7(c: Ctx):
    if not c.real:
        return True, "skipped (crafted mode)"
    import duckdb
    from suptracker import config
    from suptracker import robustesse_t1 as T
    if not Path(config.DB_PATH).exists():
        return True, "skipped (no warehouse)"
    bad = []
    s = c.D.stored_stock_m2022()
    if hashlib.sha256(T.M2022_CSV.read_bytes()).hexdigest() != c.D.EMPREINTE_TABLEAU_B:
        bad.append("Tableau B is not the frozen file")
    if s.get("preenregistrement") != {"version": "44", "empreinte": hashlib.sha256(V44.read_bytes()).hexdigest()}:
        bad.append("result not tied to v44")
    con = duckdb.connect(str(config.DB_PATH), read_only=True)
    fams = c.D.familles(con)
    emp = c.D.emploi_familles(fams)
    rows = T.metiers2022()
    mod = json.loads(json.dumps(c.D.stock_m2022(fams, emp, rows)))
    own = own_m2022(fams, tuple(emp["annees"]), emp["emploi"].tolist(), rows)
    for nom in ("observe", "lisse"):
        if not same(mod["lectures"][nom], s["lectures"][nom]):
            bad.append(f"module differs from stored ({nom}): {str(mod['lectures'][nom])[:200]} vs {str(s['lectures'][nom])[:200]}")
        for k in ("parts", "reussi", "ecart_median_2024"):
            if not same(own[nom][k], s["lectures"][nom][k]):
                bad.append(f"own differs from stored ({nom} {k})")
    if s["precedentes"]["version_39"] != (c.D.stored() or {})["criteres"]["stock"]["parts"] \
            or s["precedentes"]["version_43"] != c.D.stored_stock_lisse()["parts"]:
        bad.append("the earlier readings copied are not v39's and v43's")
    return not bad, f"{bad or f'{len(fams)} families: stored = module = own'}"


@check("SL8 the method page's v44 block follows the stored figures; exploratory and one attempt said")
def sl8(c: Ctx):
    bad = []
    M = c.M
    s = c.D.stored_stock_m2022()
    ob = s["lectures"]["observe"]
    page = M.stock_m2022_html()
    plain = " ".join(sentences(page))
    fin = max(ob["parts"])
    for need in (f"En {fin}, {M.pct(ob['parts'][fin])} des familles", f"pour {M.pct(s['seuil'])} demandés",
                 f"écart médian {M.pct(ob['ecart_median_2024'])}", f"en garde {M.pct(s['lectures']['lisse']['parts'][fin])}",
                 "exploratoire", "Aucun autre scénario", "pré-enregistrement 44"):
        if need not in plain:
            bad.append(f"page lacks {need!r}")
    if ("reste non accepté" in plain) == bool(s["reussi"]):
        bad.append("verdict wording")
    for a in ob["parts"]:
        row = re.search(rf'data-label="Année">{a}</th><td data-label="Version 39">([^<]+)</td><td data-label="Version 43">([^<]+)</td>'
                        rf'<td data-label="Version 44">([^<]+)</td>', page)
        if not row or row.groups() != (M.pct(s["precedentes"]["version_39"][a]), M.pct(s["precedentes"]["version_43"][a]),
                                       M.pct(ob["parts"][a])):
            bad.append(f"row {a}")
    if "pré-enregistrement 44" not in M.demande_offre_html():
        bad.append("the block is not on the method page")
    long = [x for x in sentences(re.sub(r"<table.*?</table>", " ", page, flags=re.S)) if len(x.split()) > 30]
    if long:
        bad.append(f"sentences over 30 words {long[:2]}")
    orig = c.D.stored_stock_m2022
    lect = {**s["lectures"], "observe": {**ob, "parts": {**ob["parts"], fin: 0.37}}}
    c.D.stored_stock_m2022 = lambda path=None: dict(s, lectures=lect)
    try:
        if f"En {fin}, 37 % des familles" not in " ".join(sentences(M.stock_m2022_html())):
            bad.append("the figures are not read from the stored result")
        c.D.stored_stock_m2022 = lambda path=None: dict(s, reussi=True)
        if "est accepté" not in " ".join(sentences(M.stock_m2022_html())):
            bad.append("a passed reading is not said")
    finally:
        c.D.stored_stock_m2022 = orig
    return not bad, f"{bad or 'figures, rows, verdict and wording follow the stored result'}"


# ---- v45: the stock judged against two simple methods (A) and on its drift (D) ---------------------------------------------
def own_wmedian(x: list[float], w: list[float]) -> float:
    o = sorted(range(len(x)), key=lambda i: x[i])
    tot, acc = sum(w), 0.0
    for i in o:
        acc += w[i]
        if acc >= 0.5 * tot:
            return x[i]
    return x[o[-1]]


def own_slope(y: list[float]) -> float:
    h = list(range(1, len(y) + 1))
    hm, ym = sum(h) / len(h), sum(y) / len(y)
    return sum((a - hm) * (b - ym) for a, b in zip(h, y)) / sum((a - hm) ** 2 for a in h)


def own_quantile(v: list[float], q: float) -> float:
    v = sorted(v)
    pos = q * (len(v) - 1)
    lo = math.floor(pos)
    hi = min(lo + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (pos - lo)


def own_traj(obs: list[list[float]], d: list[float], flux: list[float], pente: list[float]) -> dict:
    steps = len(obs[0]) - 1
    mod = []
    for o, di, fi in zip(obs, d, flux):
        n, row = o[0], [o[0]]
        for _ in range(steps):
            n = n * (1 - di) + fi
            row.append(n)
        mod.append(row)
    return {"module": mod, "P": [[o[0]] * (steps + 1) for o in obs],
            "T": [[o[0] * math.exp(p * t) for t in range(steps + 1)] for o, p in zip(obs, pente)]}


def own_juge(traj: dict, obs, dom: list[str], seed: int, tirages: int, cols=None) -> dict:
    import numpy as np
    n = len(obs)
    cols = list(range(1, len(obs[0]))) if cols is None else cols
    e = {k: [[math.log(v[i][t] / obs[i][t]) for t in cols] for i in range(n)] for k, v in traj.items()}
    w0 = [o[0] for o in obs]
    noms = sorted(set(dom))

    def mes(sel):
        tw = sum(w0[i] for i in sel)
        ws = [w0[i] / tw for i in sel]
        S = {k: sum(sum(ws[j] * abs(e[k][i][t]) for j, i in enumerate(sel)) for t in range(len(cols))) / len(cols) for k in e}
        m = [own_wmedian([e["module"][i][t] for i in sel], ws) for t in range(len(cols))]
        return S, m

    S, m = mes(list(range(n)))
    rng = np.random.default_rng(seed)
    rp, rt, mf, pe = [], [], [], []
    for _ in range(tirages):
        pick = rng.integers(0, len(noms), len(noms))
        sel = [i for k in pick for i in range(n) if dom[i] == noms[int(k)]]
        Sb, mb = mes(sel)
        rp.append(Sb["module"] / Sb["P"]); rt.append(Sb["module"] / Sb["T"]); mf.append(mb[-1])
        pe.append(own_slope(mb) if len(mb) > 1 else 0.0)
    iv = {k: [own_quantile(v, 0.05), own_quantile(v, 0.95)] for k, v in (("R_P", rp), ("R_T", rt), ("m_fin", mf), ("pente", pe))}
    pente = own_slope(m) if len(m) > 1 else 0.0
    regles = {"A1": iv["R_P"][1] < 1.0, "A2": iv["R_T"][1] <= 1.15, "D1": abs(m[-1]) <= 0.05,
              "D2": abs(pente) <= 0.01 and iv["pente"][0] <= 0.0 <= iv["pente"][1]}
    return {"scores": S, "R_P": S["module"] / S["P"], "R_T": S["module"] / S["T"], "medianes": m, "m_fin": m[-1],
            "pente": pente, "intervalles": iv, "regles": regles, "reussi": all(regles.values())}


def own_v45(fams, annees, E, rows, seed=2027, tirages=200, a0=2015, a1=2024) -> dict:
    i0 = annees.index(a0)
    steps = a1 - a0
    dom = [f["code"][0] for f in fams]

    def lecture(M_, d, flux, recul):
        obs = [r[i0:i0 + steps + 1] for r in M_]
        pente = [math.log(r[i0] / r[i0 - recul]) / recul for r in M_]
        tr = own_traj(obs, d, flux, pente)
        j = own_juge(tr, obs, dom, seed, tirages)
        j["C"] = {k: {str(a0 + t): sum(obs[i][t] for i in range(len(obs)) if abs(v[i][t] - obs[i][t]) / obs[i][t] <= 0.10)
                      / sum(o[t] for o in obs) for t in range(steps + 1)} for k, v in tr.items()}
        j["parts_familles"] = {k: own_parts(v, obs, a0) for k, v in tr.items()}
        return j

    d39 = [f["d"] for f in fams]
    f39 = [(f["departs"] + f["creations"]) * 1000 / 11 for f in fams]
    fx = own_flux(fams, rows)
    S = [own_lisse(r) for r in E]
    return {"module": lecture(E, d39, f39, 10),
            "version_44": lecture(E, [fx[f["code"]][1] for f in fams], [fx[f["code"]][0] * 1000 / 10 for f in fams], 10),
            "version_43": lecture(S, d39, f39, 9)}


JUGE_KEYS = ("scores", "R_P", "R_T", "medianes", "m_fin", "pente", "intervalles", "regles", "reussi")


def compare_v45(mod: dict, own: dict, keys=JUGE_KEYS + ("C", "parts_familles")) -> list[str]:
    bad = []
    for k in keys:
        if not same(json.loads(json.dumps(mod[k])), json.loads(json.dumps(own[k]))):
            bad.append(k)
    return bad


@check("SL10 v45 frozen: registered, its rules stated, constants equal to the text; the result's digest enforced")
def sl10(c: Ctx):
    bad = []
    D = c.D
    pub = {e[0]: e[3] for e in c.M.PREENREGISTREMENT}
    dig = hashlib.sha256(V45.read_bytes()).hexdigest()
    if pub.get("45") != dig:
        bad.append("v45 digest not registered")
    t = V45.read_text(encoding="utf-8")
    for need in ("A1", "A2", "D1", "D2", "sous 1", "au plus 1,15", "≤ 0,05", "≤ 0,01", "5 000 tirages, graine 2027", "graine 2028",
                 "domaine professionnel", "E[r, 2015] / Σ E[2015]", "ln(E[r, 2015] / E[r, 2005]) / 10", "Une seule tentative",
                 "exploratoire", "confirmatoire", "après lecture", "2016 à 2024"):
        if need not in t:
            bad.append(f"v45 lacks {need!r}")
    if (D.V45_TIRAGES, D.V45_GRAINE, D.V45_GRAINE_CONF, D.V45_A2_MARGE, D.V45_D1, D.V45_D2, tuple(D.V45_NIVEAU)) != \
            (5000, 2027, 2028, 1.15, 0.05, 0.01, (0.05, 0.95)):
        bad.append("constants differ from v45")
    s = D.stored_stock_criteres()
    if not s:
        bad.append("no stored result")
    else:
        if s.get("preenregistrement") != {"version": "45", "empreinte": dig}:
            bad.append("result not tied to v45's digest")
        if s.get("tirages") != 5000 or s.get("graine") != 2027:
            bad.append("result not drawn as frozen")
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.json"
            p.write_text(D.STOCK_CRITERES.read_text().replace('"reussi": false', '"reussi": true', 1))
            try:
                D.stored_stock_criteres(p)
                bad.append("a doctored result is read")
            except ValueError:
                pass
    return not bad, f"{bad or 'v45 frozen, constants and result digest enforced'}"


@check("SL11 v45 crafted: an own re-derivation equals the module (scores, ratios, medians, slope, intervals, rules, C)")
def sl11(c: Ctx):
    import numpy as np
    bad = []
    fams, annees, E = crafted_fams()
    rows = crafted_b(fams)
    emp = {"annees": annees, "emploi": np.array(E)}
    mod = c.D.criteres_v45(fams, emp, rows, tirages=200)
    own = own_v45(fams, annees, E, rows, tirages=200)
    bad += [f"module {k}" for k in compare_v45(mod["module"], own["module"])]
    for v in ("version_44", "version_43"):
        bad += [f"{v} {k}" for k in compare_v45(mod["information"][v], own[v])]
    if mod["reussi"] is not mod["module"]["reussi"]:
        bad.append("the verdict is not the module's")
    # a steady drift of 0.5 point a year in every family: |slope| <= 0.01 but the interval excludes 0, so D2 fails
    o = [[1000.0] * 10 for _ in range(4)]
    drift = c.D._juge({"module": [[1000.0 * math.exp(0.005 * h) for h in range(10)] for _ in range(4)],
                       "P": [[1100.0] * 10 for _ in range(4)], "T": [[1100.0] * 10 for _ in range(4)]},
                      o, [1000.0] * 4, ["A", "B", "C", "D"], 2027, 50)
    if drift["regles"]["D2"] or not drift["regles"]["D1"] or not drift["regles"]["A1"]:
        bad.append(f"a steady drift is not refused by D2 alone ({drift['regles']})")
    if c.D.mediane_ponderee([1, 2, 3, 4], [1, 1, 1, 1]) != 2.0 or c.D.mediane_ponderee([1, 2, 3], [1, 1, 5]) != 3.0:
        bad.append("weighted median is not the lower one")
    E2 = [row + [row[-1] * 1.01] for row in E]
    conf = c.D.confirmatoire_v45(fams, {"annees": tuple(range(2004, 2026)), "emploi": np.array(E2)}, tirages=50)
    if not conf or conf["annee"] != 2025 or conf["graine"] != 2028:
        bad.append("the confirmatory judgement does not read 2025 with seed 2028")
    else:
        i0 = 11
        obs = [r[i0:] for r in E2]
        tr = own_traj(obs, [f["d"] for f in fams], [(f["departs"] + f["creations"]) * 1000 / 11 for f in fams],
                      [math.log(r[i0] / r[i0 - 10]) / 10 for r in E2])
        seul = own_juge(tr, obs, [f["code"][0] for f in fams], 2028, 50, cols=[10])
        serie = own_juge(tr, obs, [f["code"][0] for f in fams], 2028, 50)
        if compare_v45(conf["annee_seule"], seul, JUGE_KEYS) or compare_v45(conf["serie"], serie, JUGE_KEYS):
            bad.append("confirmatory differs from the own re-derivation")
        want = {"A1": seul["regles"]["A1"], "A2": seul["regles"]["A2"], "D1": seul["regles"]["D1"], "D2": serie["regles"]["D2"]}
        if conf["regles"] != want or conf["reussi"] != all(want.values()):
            bad.append("confirmatory rules")
    if c.D.confirmatoire_v45(fams, emp, tirages=5) is not None:
        bad.append("a series ending in 2024 gives a confirmatory judgement")
    return not bad, f"{bad or 'crafted: module = own re-derivation, a steady drift refused, confirmatory reads 2025'}"


@check("SL12 v45 real data: module and own re-derivation equal the stored result; v39's shares reproduced")
def sl12(c: Ctx):
    if not c.real:
        return True, "skipped (crafted mode)"
    import duckdb
    from suptracker import config
    from suptracker import robustesse_t1 as T
    if not Path(config.DB_PATH).exists():
        return True, "skipped (no warehouse)"
    bad = []
    s = c.D.stored_stock_criteres()
    con = duckdb.connect(str(config.DB_PATH), read_only=True)
    fams = c.D.familles(con)
    emp = c.D.emploi_familles(fams)
    rows = T.metiers2022()
    mod = json.loads(json.dumps(c.D.criteres_v45(fams, emp, rows)))
    for k in ("module", "information", "reussi", "regles", "annees"):
        if not same(mod[k], s[k]):
            bad.append(f"module differs from stored ({k})")
    own = own_v45(fams, tuple(emp["annees"]), emp["emploi"].tolist(), rows, tirages=5000)
    bad += [f"own module {k}" for k in compare_v45(s["module"], own["module"])]
    for v in ("version_44", "version_43"):
        bad += [f"own {v} {k}" for k in compare_v45(s["information"][v], own[v])]
    v39 = (c.D.stored() or {})["criteres"]["stock"]
    pf = s["module"]["parts_familles"]
    if pf["module"] != v39["parts"] or pf["P"] != v39["reperes"]["emploi_initial"] or pf["T"] != v39["reperes"]["tendance_passee"]:
        bad.append("v39's published shares are not reproduced")
    if c.D.confirmatoire_v45(fams, emp) is not None:
        bad.append("a confirmatory judgement on a series ending in 2024")
    return not bad, f"{bad or f'{len(fams)} families: stored = module = own (5,000 draws)'}"


@check("SL13 the method page's v45 block follows the stored figures; exploratory, the confirmatory year and short sentences")
def sl13(c: Ctx):
    bad = []
    M = c.M
    s = c.D.stored_stock_criteres()
    m = s["module"]
    page = M.stock_criteres_html()
    plain = " ".join(sentences(page))
    fin = str(s["annees"][1])
    for need in ("pré-enregistrement 45", "exploratoire", "graine 2028", f"{M.fr(m['scores']['module'], 3)} pour le module",
                 f"{M.fr(m['scores']['P'], 3)} pour l'emploi gardé", f"{M.fr(m['scores']['T'], 3)} pour la tendance",
                 f"{M.pct(m['C']['module'][fin])} pour le module", "5 000 fois"):
        if need not in plain:
            bad.append(f"page lacks {need!r}")
    for cle, val in (("A1", M.fr(m["R_P"])), ("A2", M.fr(m["R_T"])), ("D1", M.pct1(m["m_fin"])),
                     ("D2", f"{M.fr(100 * m['pente'])} point par an")):
        row = re.search(rf'data-label="Règle">{cle}\.[^<]*</th><td data-label="Mesuré">([^<]+)</td>.*?'
                        rf'<td data-label="Verdict">(\w+)</td>', page)
        if not row or row.group(1) != val or row.group(2) != ("réussi" if m["regles"][cle] else "raté"):
            bad.append(f"row {cle}")
    if ("reste non accepté" in plain) == bool(s["reussi"]):
        bad.append("verdict wording")
    if "Le pré-enregistrement 45 change la règle" not in M.demande_offre_html():
        bad.append("the block is not on the method page")
    long = [x for x in sentences(re.sub(r"<table.*?</table>", " ", page, flags=re.S)) if len(x.split()) > 30]
    if long:
        bad.append(f"sentences over 30 words {long[:2]}")
    orig = c.D.stored_stock_criteres
    try:
        c.D.stored_stock_criteres = lambda path=None: dict(s, module=dict(m, scores={**m["scores"], "module": 0.5}))
        if "0,500 pour le module" not in " ".join(sentences(M.stock_criteres_html())):
            bad.append("the scores are not read from the stored result")
        c.D.stored_stock_criteres = lambda path=None: dict(s, reussi=True, module=dict(m, regles={k: True for k in m["regles"]}))
        p2 = " ".join(sentences(M.stock_criteres_html()))
        if "est atteint" not in p2 or "raté" in M.stock_criteres_html():
            bad.append("a passed reading is not said")
    finally:
        c.D.stored_stock_criteres = orig
    return not bad, f"{bad or 'figures, rules, verdict and wording follow the stored result'}"


def own_v46(fams, annees, E, seed=2027, tirages=200, a0=2015, a1=2024) -> dict:
    i0 = annees.index(a0)
    steps = a1 - a0
    dom = [f["code"][0] for f in fams]
    obs = [r[i0:i0 + steps + 1] for r in E]
    pente = [math.log(r[i0] / r[i0 - 10]) / 10 for r in E]
    t39 = own_traj(obs, [f["d"] for f in fams], [(f["departs"] + f["creations"]) * 1000 / 11 for f in fams], pente)
    comb = [[math.exp(0.5 * (math.log(a) + math.log(b))) for a, b in zip(ra, rb)] for ra, rb in zip(t39["module"], t39["T"])]
    tr = {"module": comb, "P": t39["P"], "T": t39["T"]}
    j = own_juge(tr, obs, dom, seed, tirages)
    j["C"] = {k: {str(a0 + t): sum(obs[i][t] for i in range(len(obs)) if abs(v[i][t] - obs[i][t]) / obs[i][t] <= 0.10)
                  / sum(o[t] for o in obs) for t in range(steps + 1)} for k, v in tr.items()}
    j["parts_familles"] = {k: own_parts(v, obs, a0) for k, v in tr.items()}
    v39 = own_juge(t39, obs, dom, seed, tirages)
    return {"module": j, "version_39": v39, "borne": (v39["intervalles"]["R_T"][1] + 1) / 2}


@check("SL14 v46 frozen and crafted: the combined stock = an own re-derivation; v39 read on the same draws; A2's bound holds")
def sl14(c: Ctx):
    import numpy as np
    bad = []
    D = c.D
    pub = {e[0]: e[3] for e in c.M.PREENREGISTREMENT}
    dig = hashlib.sha256(V46.read_bytes()).hexdigest()
    if pub.get("46") != dig:
        bad.append("v46 digest not registered")
    t = V46.read_text(encoding="utf-8")
    for need in ("ln Ñ[r, t] = 0,5 × ln N39[r, t] + 0,5 × ln NT[r, t]", "A2 est atteinte par construction", "(R + 1) / 2",
                 "règles A1, A2, D1 et D2 de la version 45", "Une seule tentative", "graine 2028", "après lecture",
                 "`c′` appartient à `L`", "au moins **90 %**", "au plus **1 %**", "500 tirages communs"):
        if need not in t:
            bad.append(f"v46 lacks {need!r}")
    if D.V46_POIDS != 0.5:
        bad.append("weight differs from v46")
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "x.json"
        p.write_text(D.STOCK_V46.read_text().replace('"reussi": false', '"reussi": true', 1))
        try:
            D.stored_stock_v46(p)
            bad.append("a doctored v46 result is read")
        except ValueError:
            pass
    fams, annees, E = crafted_fams()
    emp = {"annees": annees, "emploi": np.array(E)}
    mod = D.stock_v46(fams, emp, tirages=200)
    own = own_v46(fams, annees, E, tirages=200)
    bad += [f"module {k}" for k in compare_v45(mod["module"], own["module"])]
    bad += [f"v39 {k}" for k in compare_v45(mod["version_39"], own["version_39"], JUGE_KEYS)]
    ref = D.criteres_v45(fams, emp, crafted_b(fams), tirages=200)["module"]
    bad += [f"v39 on v45's draws {k}" for k in compare_v45(mod["version_39"], ref, JUGE_KEYS)]
    if not same(mod["borne_A2_construction"], own["borne"]):
        bad.append("bound")
    if mod["module"]["intervalles"]["R_T"][1] > mod["borne_A2_construction"] + 1e-12:
        bad.append("A2's upper bound exceeds the construction bound")
    if mod["reussi"] is not mod["module"]["reussi"] or (mod["tirages"], mod["graine"], mod["poids"]) != (200, 2027, 0.5):
        bad.append("verdict or settings")
    E2 = [row + [row[-1] * 1.01] for row in E]
    conf = D.confirmatoire_v46(fams, {"annees": tuple(range(2004, 2026)), "emploi": np.array(E2)}, tirages=50)
    if not conf or conf["annee"] != 2025 or conf["graine"] != 2028:
        bad.append("the confirmatory judgement does not read 2025 with seed 2028")
    else:
        i0 = 11
        obs = [r[i0:] for r in E2]
        t39 = own_traj(obs, [f["d"] for f in fams], [(f["departs"] + f["creations"]) * 1000 / 11 for f in fams],
                       [math.log(r[i0] / r[i0 - 10]) / 10 for r in E2])
        tr = {"module": [[math.exp(0.5 * (math.log(a) + math.log(b))) for a, b in zip(ra, rb)] for ra, rb in zip(t39["module"], t39["T"])],
              "P": t39["P"], "T": t39["T"]}
        seul = own_juge(tr, obs, [f["code"][0] for f in fams], 2028, 50, cols=[10])
        serie = own_juge(tr, obs, [f["code"][0] for f in fams], 2028, 50)
        if compare_v45(conf["annee_seule"], seul, JUGE_KEYS) or compare_v45(conf["serie"], serie, JUGE_KEYS):
            bad.append("confirmatory differs from the own re-derivation")
        want = {"A1": seul["regles"]["A1"], "A2": seul["regles"]["A2"], "D1": seul["regles"]["D1"], "D2": serie["regles"]["D2"]}
        if conf["regles"] != want:
            bad.append("confirmatory rules")
    if D.confirmatoire_v46(fams, emp, tirages=5) is not None:
        bad.append("a series ending in 2024 gives a confirmatory judgement")
    return not bad, f"{bad or 'v46 frozen; crafted: combined = own, v39 on the same draws, bound holds, confirmatory reads 2025'}"


@check("SL15 v46 real data: the stored reading = the module = an own re-derivation; v39 equals v45's published reading")
def sl15(c: Ctx):
    if not c.real:
        return True, "skipped (crafted mode)"
    import duckdb
    from suptracker import config
    if not Path(config.DB_PATH).exists():
        return True, "skipped (no warehouse)"
    bad = []
    s = c.D.stored_stock_v46()
    if s.get("preenregistrement") != {"version": "46", "empreinte": hashlib.sha256(V46.read_bytes()).hexdigest()}:
        bad.append("result not tied to v46's digest")
    con = duckdb.connect(str(config.DB_PATH), read_only=True)
    fams = c.D.familles(con)
    emp = c.D.emploi_familles(fams)
    mod = json.loads(json.dumps(c.D.stock_v46(fams, emp)))
    for k in ("module", "version_39", "reussi", "borne_A2_construction", "regles", "annees", "poids", "graine", "tirages"):
        if not same(mod[k], s[k]):
            bad.append(f"module differs from stored ({k})")
    own = own_v46(fams, tuple(emp["annees"]), emp["emploi"].tolist(), tirages=5000)
    bad += [f"own {k}" for k in compare_v45(s["module"], own["module"])]
    v45 = c.D.stored_stock_criteres()["module"]
    bad += [f"v39 vs v45 {k}" for k in compare_v45(s["version_39"], v45, JUGE_KEYS)]
    if s["module"]["intervalles"]["R_T"][1] > s["borne_A2_construction"] + 1e-12:
        bad.append("A2's bound does not hold")
    if c.D.confirmatoire_v46(fams, emp) is not None:
        bad.append("a confirmatory judgement on a series ending in 2024")
    return not bad, f"{bad or 'stored = module = own (5,000 draws); v39 = v45 published'}"


@check("SL16 the method page's v46 stock block follows the stored figures; A2 said decided in advance; short sentences")
def sl16(c: Ctx):
    bad = []
    M = c.M
    s = c.D.stored_stock_v46()
    m = s["module"]
    page = M.stock_v46_html()
    plain = " ".join(sentences(page))
    fin = str(s["annees"][1])
    for need in ("pré-enregistrement 46", "exploratoire", "graine 2028", "atteinte d'avance",
                 f"{M.fr(m['scores']['module'], 3)} pour ce stock combiné", f"{M.fr(m['scores']['T'], 3)} pour la tendance",
                 f"ne pouvait pas dépasser {M.fr(s['borne_A2_construction'])}", f"{M.pct(m['C']['module'][fin])} pour le stock combiné"):
        if need not in plain:
            bad.append(f"page lacks {need!r}")
    if ("fait mieux que la tendance seule" in plain) != (m["scores"]["module"] < m["scores"]["T"]):
        bad.append("better-than-trend wording")
    for cle, val in (("A1", M.fr(m["R_P"])), ("A2", M.fr(m["R_T"])), ("D1", M.pct1(m["m_fin"])),
                     ("D2", f"{M.fr(100 * m['pente'])} point par an")):
        row = re.search(rf'data-label="Règle">{cle}\.[^<]*</th><td data-label="Mesuré">([^<]+)</td>.*?'
                        rf'<td data-label="Verdict">(\w+)</td>', page)
        if not row or row.group(1) != val or row.group(2) != ("réussi" if m["regles"][cle] else "raté"):
            bad.append(f"row {cle}")
    if ("reste non accepté" in plain) == bool(s["reussi"]):
        bad.append("verdict wording")
    if "Le pré-enregistrement 46 prend un autre stock" not in M.demande_offre_html():
        bad.append("the block is not on the method page")
    long = [x for x in sentences(re.sub(r"<table.*?</table>", " ", page, flags=re.S)) if len(x.split()) > 30]
    if long:
        bad.append(f"sentences over 30 words {long[:2]}")
    orig = c.D.stored_stock_v46
    try:
        c.D.stored_stock_v46 = lambda path=None: dict(s, reussi=True, module=dict(m, regles={k: True for k in m["regles"]}))
        if "est atteint" not in " ".join(sentences(M.stock_v46_html())):
            bad.append("a passed reading is not said")
        c.D.stored_stock_v46 = lambda path=None: dict(s, module=dict(m, scores={**m["scores"], "module": 0.5}))
        p3 = " ".join(sentences(M.stock_v46_html()))
        if "0,500 pour ce stock combiné" not in p3 or "ne fait pas mieux que la tendance seule" not in p3:
            bad.append("the scores and the comparison are not read from the stored result")
    finally:
        c.D.stored_stock_v46 = orig
    return not bad, f"{bad or 'figures, rules, verdict and wording follow the stored result'}"


def _run_confirmatoire(c: Ctx, key: str, fin: int) -> tuple[int, list, bool]:
    """Run a script's --confirmatoire branch against a fake data module whose Dares file ends in `fin`: (exit code, the
    annee_max values asked of emploi_familles, whether a judgement was written). emploi_familles refuses a year past `fin`,
    as the real one does (it builds every year up to annee_max)."""
    import tempfile
    asked, tmp = [], Path(tempfile.mkdtemp())

    def emploi(fams, annee_max=2024, pont="v28"):
        asked.append(annee_max)
        if pont != "v47":
            raise AssertionError("the confirmatory run does not read the adopted bridge (v47 5)")
        if annee_max > fin:
            raise c.D.DonneeManquante(f"no Dares year {annee_max}")
        return {"annees": tuple(range(2004, annee_max + 1))}

    def conf(fams, emp, *a, **k):
        return None if emp["annees"][-1] <= 2024 else {"annee": 2025, "regles": {}, "reussi": False}
    fake = types.SimpleNamespace(
        ANNEE_BASE=c.D.ANNEE_BASE, DonneeManquante=c.D.DonneeManquante, familles=lambda con: [],
        STOCK_CONFIRMATOIRE=tmp / "c45.json", STOCK_V46_CONF=tmp / "c46.json", STOCK_CRITERES=tmp / "x45.json",
        STOCK_V46=tmp / "x46.json", stored_stock_criteres=lambda: {"ok": 1}, stored_stock_v46=lambda: {"ok": 1},
        derniere_annee_dares=lambda path=None: fin, emploi_familles=emploi, pont_adopte=lambda: "v47", confirmatoire_v45=conf, confirmatoire_v46=conf)
    g = {"__name__": f"rt_{key}", "__file__": str(SRC[key])}
    exec(compile(c.src[key], str(SRC[key]), "exec"), g)
    g["D"], g["duckdb"] = fake, types.SimpleNamespace(connect=lambda *a, **k: None)
    import contextlib
    import io
    with contextlib.redirect_stdout(io.StringIO()):
        code = g["main"](["--confirmatoire"])
    return code, asked, any(p.exists() for p in (fake.STOCK_CONFIRMATOIRE, fake.STOCK_V46_CONF))


@check("SL17 the confirmatory runs (v45, v46) read only the years the Dares file holds: 2024 writes nothing, 2026 judges")
def sl17(c: Ctx):
    from suptracker import robustesse_t1 as T
    keep = T.portraits
    try:
        T.portraits = lambda annee_max=2015, path=None: [(2023, "A0Z", "x", 1.0), (2026, "A0Z", "x", 1.0)]
        if c.D.derniere_annee_dares() != 2026:
            return False, "derniere_annee_dares does not read the file's last year"
    finally:
        T.portraits = keep
    for key in ("s45", "s46"):
        code, asked, wrote = _run_confirmatoire(c, key, 2024)
        if code != 1 or wrote or any(a > 2024 for a in asked):
            return False, f"{key}: with a series ending in 2024 (code {code}, asked {asked}, wrote {wrote})"
        code, asked, wrote = _run_confirmatoire(c, key, 2026)
        if code != 0 or not wrote or asked != [2026]:
            return False, f"{key}: with a series ending in 2026 (code {code}, asked {asked}, wrote {wrote})"
    return True, "2024: nothing asked past it, nothing written; 2026: the years to 2026 read and the judgement written"


def own_nnls(M: list[list[float]], iters: int = 200000) -> list[float]:
    """Own coordinate descent for min ||M x - 1||^2, x >= 0 (pure Python)."""
    n, rows = len(M[0]), len(M)
    H = [[sum(M[r][i] * M[r][j] for r in range(rows)) for j in range(n)] for i in range(n)]
    b = [sum(M[r][i] for r in range(rows)) for i in range(n)]
    x = [1.0] * n
    for _ in range(iters):
        moved = 0.0
        for j in range(n):
            g = sum(H[j][k] * x[k] for k in range(n)) - b[j]
            new = max(0.0, x[j] - g / H[j][j])
            moved = max(moved, abs(new - x[j]))
            x[j] = new
        if moved < 1e-13:
            break
    return x


@check("SL18 v47 bridge: Tableau B per family (merged rows once, a missing member raises), relative stacked NNLS = an own solver")
def sl18(c: Ctx):
    import numpy as np
    D, bad = c.D, []
    tb = [{"niveau": "famille", "code": "D0Z-D3Z", "emploi_2022": 100, "creations_central": 10},
          {"niveau": "famille", "code": "A0Z", "emploi_2022": 40, "creations_central": -5},
          {"niveau": "domaine", "code": "A", "emploi_2022": 999, "creations_central": 0}]
    got = D.tableau_b_familles([{"code": "D0Z+D3Z", "membres": ("D0Z", "D3Z")}, {"code": "A0Z", "membres": ("A0Z",)}], tb)
    if got != {"D0Z+D3Z": 90000.0, "A0Z": 45000.0}:
        bad.append(f"Tableau B per family is not the 2010-2012 base (2022 projection minus central creations): {got}")
    from suptracker import robustesse_t1 as T
    # the printed Tableau B (data/sources/epoque/metiers2022_tableau_b.txt): A0Z 443 thousand in 2022, central creations −90
    reel = D.tableau_b_familles([{"code": "A0Z", "membres": ("A0Z",)}], T.metiers2022())
    if reel != {"A0Z": 533000.0}:
        bad.append(f"real Tableau B: A0Z base {reel}, the printed table gives 443 − (−90) = 533 thousand")
    try:
        D.tableau_b_familles([{"code": "Q9Z", "membres": ("Q9Z",)}], tb)
        bad.append("a family no Tableau B row covers does not raise")
    except D.DonneeManquante:
        pass
    # four sub-codes, block A alone leaves one degree of freedom; families F1 = {s1}, F2 = {s2}, F3 = {s3, s4}
    A = np.array([[1.0, 1.0, 0, 0], [0, 0, 1.0, 0], [0, 1.0, 0, 1.0]])
    y = np.array([100.0, 50.0, 60.0])
    B = np.array([[1.0, 0, 0, 0], [0, 1.0, 0, 0], [0, 0, 1.0, 1.0]])
    m = np.array([70.0, 30.0, 80.0])
    kappa = y.sum() / m.sum()
    x = D.nnls_relatif(A, y, B, kappa * m, 20000)
    M = [list(r / t) for r, t in zip(A, y)] + [list(r / t) for r, t in zip(B, kappa * m)]
    own = own_nnls(M)
    if any(abs(a - b) > 1e-3 * max(1.0, abs(b)) for a, b in zip(x, own)):
        bad.append(f"stacked NNLS {list(np.round(x, 3))} != own {[round(v, 3) for v in own]}")
    if min(x) <= 0:
        bad.append("a sub-code anchored by its family gets no weight")
    return not bad, "; ".join(bad) or "Tableau B per family, the relative stacked NNLS = an own coordinate descent"


@check("SL19 v47 adoption: floor at half the published 2019 employment, median gap <= 0.135, share within 10 % beside")
def sl19(c: Ctx):
    import numpy as np
    D, bad = c.D, []
    fams = [{"code": k} for k in ("A", "B", "C", "D")]

    def emp(vals):
        return {"annees": (2018, 2019, 2020), "emploi": np.array([[0, v, 0] for v in vals], dtype=float)}
    pub = {"A": 100, "B": 100, "C": 100, "D": 100}
    r = D.adoption_v47(fams, emp([100000, 105000, 113500, 92000]), pub)
    if not r["adopte"] or abs(r["mediane"] - 0.065) > 1e-12 or r["part_10"] != 0.75:
        bad.append(f"a fine bridge is not adopted or misread ({r['mediane']}, {r['part_10']})")
    r = D.adoption_v47(fams, emp([100000, 100000, 100000, 49000]), pub)
    if r["adopte"] or r["sous_plancher"] != ["D"]:
        bad.append("a family under half of its published employment does not refuse the bridge")
    r = D.adoption_v47(fams, emp([100000, 100000, 100000, 50000]), pub)
    if r["sous_plancher"]:
        bad.append("exactly half is under the floor")
    r = D.adoption_v47(fams, emp([114000, 114000, 114000, 114000]), pub)
    if r["adopte"]:
        bad.append("a median gap above 0.135 adopts the bridge")
    r = D.adoption_v47(fams, emp([113500, 113500, 113500, 113500]), pub)
    if not r["adopte"]:
        bad.append("a median gap of exactly 0.135 refuses the bridge")
    return not bad, "; ".join(bad) or "floor, median boundary and the share within 10 % follow the frozen rule"


@check("SL20 v47 published bridge: digest, its own verdict, the bridge the confirmatory runs read, v46 redone only if adopted")
def sl20(c: Ctx):
    import tempfile
    D, bad = c.D, []
    tmp = Path(tempfile.mkdtemp()) / "pont.json"
    tmp.write_text('{"adoption": {"adopte": true}}')
    keep = D.EMPREINTE_PONT_V47
    try:
        D.EMPREINTE_PONT_V47 = "00" * 32
        try:
            D.stored_pont_v47(tmp)
            bad.append("a bridge file without the frozen digest is read")
        except ValueError:
            pass
    finally:
        D.EMPREINTE_PONT_V47 = keep
    st = D.stored_pont_v47() if D.PONT_V47.exists() else None
    if c.real and D.PONT_V47.exists() and st is None:
        bad.append("the published bridge is not read")
    if st:
        a = st["adoption"]
        fam = a["familles"]
        ec = sorted(abs(v["pont"] - v["publie"]) / v["publie"] for v in fam.values())
        n = len(ec)
        med = ec[n // 2] if n % 2 else (ec[n // 2 - 1] + ec[n // 2]) / 2
        sous = sorted(k for k, v in fam.items() if v["pont"] / v["publie"] < 0.5)
        if abs(med - a["mediane"]) > 1e-12 or sous != a["sous_plancher"] or a["adopte"] != (not sous and med <= 0.135 + 1e-12):
            bad.append("the published adoption disagrees with its own families")
        if (st["lecture_v46"] is not None) != a["adopte"]:
            bad.append("v46's reading is redone without adoption, or missing with it")
        if st["lecture_v46"] and st["lecture_v46"]["reussi"] != all(st["lecture_v46"]["module"]["regles"].values()):
            bad.append("the redone reading's verdict disagrees with its rules")
        if D.pont_adopte() != ("v47" if a["adopte"] else "v28"):
            bad.append("the confirmatory runs do not read the adopted bridge")
    return not bad, "; ".join(bad) or ("the published bridge follows its own figures" if st else "digest refused; nothing published yet")


@check("SL21 the method page's v47 block follows the stored bridge: both medians, counts under half, adoption, v46 redone")
def sl21(c: Ctx):
    M, D, bad = c.M, c.D, []
    fam = lambda k, x: {"mediane": x[0], "part_10": x[1], "sous_plancher": x[2], "annee": 2019, "adopte": x[3]}
    lect = {"module": {"scores": {"module": 0.0587, "T": 0.0649}, "pente": -0.0038, "intervalles": {"pente": [-0.0074, -0.0001]},
                       "regles": {"A1": True, "A2": True, "D1": True, "D2": False}}, "regles": {"D2": 0.01}, "reussi": False}
    cas = {"adopted": {"adoption": fam("a", (0.0929, 0.568, [], True)), "adoption_v28": fam("v", (0.1348, 0.432, ["B3Z", "C1Z"], False)),
                       "lecture_v46": lect},
           "refused": {"adoption": fam("a", (0.2, 0.3, ["X"], False)), "adoption_v28": fam("v", (0.1348, 0.432, ["B3Z"], False)),
                       "lecture_v46": None}}
    orig = D.stored_pont_v47
    try:
        D.stored_pont_v47 = lambda path=None: cas["adopted"]
        p = " ".join(sentences(M.pont_v47_html()))
        page = M.pont_v47_html()
        for need in ("pré-enregistrement 47", "« Les métiers en 2022 »", "« Les métiers en 2030 »", "Adopté", "exploratoire",
                     "0,059, contre 0,065 pour la tendance seule", "−0,38 point par an", "entre −0,74 et −0,01",
                     "Raté (D2)", "reste non accepté"):
            if need not in p:
                bad.append(f"adopted page lacks {need!r}")
        for nom, med, part, sous in (("version 28", "13,5 %", "43 %", "2 familles"), ("version 47", "9,3 %", "57 %", "aucune")):
            row = re.search(rf"{nom}\)</th><td[^>]*>([^<]+)</td><td[^>]*>([^<]+)</td><td[^>]*>([^<]+)</td>", page)
            if not row or row.groups() != (med, part, sous):
                bad.append(f"row {nom}: {row.groups() if row else None}")
        if re.search(r"\b[A-Z]\d[A-Z]\b", page):
            bad.append("a raw family code is printed")
        D.stored_pont_v47 = lambda path=None: dict(cas["adopted"], lecture_v46=dict(lect, reussi=True))
        if "le module de l'offre est accepté" not in " ".join(sentences(M.pont_v47_html())):
            bad.append("a passed redone reading is not said")
        D.stored_pont_v47 = lambda path=None: cas["refused"]
        p2 = " ".join(sentences(M.pont_v47_html()))
        if "Non adopté" not in p2 or "l'ancien calcul reste en place" not in p2 or "relu une fois" in p2:
            bad.append("a refused bridge is not said, or v46 is said redone")
        D.stored_pont_v47 = lambda path=None: None
        if M.pont_v47_html():
            bad.append("a block without a published bridge")
    finally:
        D.stored_pont_v47 = orig
    st = D.stored_pont_v47() if D.PONT_V47.exists() else None
    err = D.stored_pont_v47_erreur()
    if st and err:
        p3 = " ".join(sentences(M.pont_v47_html()))
        if st.get("premier_calcul", {}).get("empreinte") != D.EMPREINTE_PONT_V47_ERREUR:
            bad.append("the corrected bridge does not name the first run")
        if "Un premier calcul avait pris par erreur" not in p3 or M.pct1(err["adoption"]["mediane"]).lstrip("+") not in p3:
            bad.append("the first run's error and its median are not said")
    if st:
        page = M.pont_v47_html()
        if page not in M.demande_offre_html():
            bad.append("the block is not on the method page")
        if M.pct1(st["adoption"]["mediane"]).lstrip("+") not in page:
            bad.append("the stored median is not printed")
        long = [x for x in sentences(re.sub(r"<table.*?</table>", " ", page, flags=re.S)) if len(x.split()) > 30]
        if long:
            bad.append(f"sentences over 30 words {long[:2]}")
    return not bad, "; ".join(bad) or "the v47 block follows the stored bridge in every case"


@check("SL22 v47 weights frozen at adoption (Codex): digest enforced, the bridge reads them, they give the published adoption")
def sl22(c: Ctx):
    import tempfile
    import numpy as np
    D, bad = c.D, []
    tmp = Path(tempfile.mkdtemp()) / "poids.json"
    tmp.write_text('{"souscodes": ["A"], "x": [1.0]}')
    keep = D.EMPREINTE_POIDS_V47
    try:
        D.EMPREINTE_POIDS_V47 = "00" * 32
        try:
            D.poids_v47_geles(tmp)
            bad.append("weights without the frozen digest are read")
        except ValueError:
            pass
    finally:
        D.EMPREINTE_POIDS_V47 = keep
    if D.poids_v47_geles(Path(tempfile.mkdtemp()) / "absent.json") is not None:
        bad.append("absent weights are not None")
    class Stop(Exception):
        pass
    saved = (D.poids_v47_geles, D.poids_souscodes_v47, D.pont_emploi)
    seen = []
    try:
        def refit(*a, **k):
            seen.append("refit")
            return ["S"], np.array([2.0])

        def stop(b, sous, x, *a, **k):
            seen.append((list(sous), list(x)))
            raise Stop
        D.poids_souscodes_v47, D.pont_emploi = refit, stop
        for gel, want in (((["S"], np.array([1.0])), (["S"], [1.0])), (None, "refit")):
            seen.clear()
            D.poids_v47_geles = lambda path=None, g=gel: g
            try:
                D.emploi_familles([{"code": "A", "membres": ["A"]}], pont="v47")
            except Stop:
                pass
            if want == "refit" and seen[:1] != ["refit"]:
                bad.append("without frozen weights the bridge does not refit")
            if want != "refit" and (not seen or seen[0] != want):
                bad.append("the v47 bridge does not read the frozen weights first")
    finally:
        D.poids_v47_geles, D.poids_souscodes_v47, D.pont_emploi = saved
    if D.POIDS_V47.exists():
        g = D.poids_v47_geles()
        d = json.loads(D.POIDS_V47.read_text())
        if d.get("pont_v47") != D.EMPREINTE_PONT_V47:
            bad.append("the weights are not tied to the published bridge")
        if not g or len(g[0]) != len(g[1]) or not np.all(g[1] > 0):
            bad.append("weights missing or not all positive")
        if c.real:
            import duckdb
            from suptracker import config
            if Path(config.DB_PATH).exists():
                con = duckdb.connect(str(config.DB_PATH), read_only=True)
                fams = D.familles(con)
                pub = {k: e for k, e in con.execute("SELECT fap87, emploi_2019 FROM core.m2030_famille").fetchall()}
                orig = D.poids_souscodes_v47
                try:
                    def refuse(*a, **k):
                        raise AssertionError("refit")
                    D.poids_souscodes_v47 = refuse
                    try:
                        emp = D.emploi_familles(fams, pont="v47")
                    except AssertionError:
                        emp = None
                        bad.append("the v47 bridge refits instead of reading the frozen weights")
                finally:
                    D.poids_souscodes_v47 = orig
                if emp is not None:
                    a = json.loads(json.dumps(D.adoption_v47(fams, emp, pub), default=float))
                    if not same(a, D.stored_pont_v47()["adoption"]):
                        bad.append("the frozen weights do not give the published adoption")
    return not bad, "; ".join(bad) or "frozen weights read first, digest enforced, published adoption reproduced"


MUTANTS = [  # (key, name, old, new, checks expected to catch it)
    ("do", "window of two years", "LISSAGE = 3 ", "LISSAGE = 2 ", {"SL1", "SL2"}),
    ("do", "centred window", "out[:, j] = E[:, j - fenetre + 1:j + 1].mean(axis=1)",
     "out[:, j - 1] = E[:, j - fenetre + 1:j + 1].mean(axis=1)", {"SL2"}),
    ("do", "start from the raw 2015", "N = stock(obs[:, 0][None, :], d, flux, np.zeros_like(flux))[0]\n    parts = _parts(N, obs, annees)\n    a_tend",
     "N = stock(emp[\"emploi\"][:, i0][None, :], d, flux, np.zeros_like(flux))[0]\n    parts = _parts(N, obs, annees)\n    a_tend",
     {"SL2", "SL3"}),
    ("do", "trend over ten years", "pente = np.log(S[:, i0] / S[:, j0]) / 9", "pente = np.log(S[:, i0] / S[:, j0]) / 10", {"SL2", "SL3"}),
    ("do", "entrants only", "flux = np.repeat(postes_a_pourvoir(fams)[None, :, None], steps, axis=2)\n    N = stock(obs[:, 0]",
     "flux = np.repeat((np.array([f['debutants'] for f in fams]) * MILLIERS / 11)[None, :, None], steps, axis=2)\n    N = stock(obs[:, 0]",
     {"SL2", "SL3"}),
    ("do", "median gap on the raw series", '"ecart_median_2024": float(np.median(np.abs(N[:, -1] - obs[:, -1]) / obs[:, -1])),',
     '"ecart_median_2024": float(np.median(np.abs(N[:, -1] - obs[:, -1]) / emp["emploi"][:, -1])),', {"SL2", "SL3"}),
    ("do", "result digest not checked", "if EMPREINTE_STOCK_LISSE is None or hashlib.sha256(body).hexdigest() != EMPREINTE_STOCK_LISSE:",
     "if EMPREINTE_STOCK_LISSE is None:", {"SL1"}),
    ("do", "missing smoothed year accepted", '        raise DonneeManquante(f"emploi lissé de {a_tend} absent")', "        pass", {"SL2"}),
    ("m", "2024 share typed", 'En {fin}, {pct(sl["parts"][fin])} des familles restent', "En {fin}, 48 % des familles restent", {"SL4"}),
    ("m", "verdict always failed", 'verdict = ("Réussi : le module de l\'offre est accepté en lecture lissée, à titre exploratoire." if sl["reussi"]',
     'verdict = ("Réussi : le module de l\'offre est accepté en lecture lissée, à titre exploratoire." if False', {"SL4"}),
    ("m", "v39 column shows the smoothed share", '{pct(sl["version_39"]["parts"][a])}', '{pct(sl["parts"][a])}', {"SL4"}),
    ("m", "block not on the page", "    out += stock_lisse_html()\n", "", {"SL4"}),
    ("do", "v44 crisis scenario", 'postes = sum(r["postes_central"] for r in rs)', 'postes = sum(r["postes_crise"] for r in rs)', {"SL6", "SL7"}),
    ("do", "v44 departures as posts", '"d": (postes - creations) / emploi_2012 / 10', '"d": postes / emploi_2012 / 10', {"SL6", "SL7"}),
    ("do", "v44 posts over 11 years", "* MILLIERS / 10)[:, None], steps, axis=1)[None]", "* MILLIERS / 11)[:, None], steps, axis=1)[None]",
     {"SL6", "SL7"}),
    ("do", "v44 employment 2012 = 2022", "emploi_2012 = sum(r[\"emploi_2022\"] for r in rs) - creations",
     "emploi_2012 = sum(r[\"emploi_2022\"] for r in rs)", {"SL6", "SL7"}),
    ("do", "v44 a missing family skipped", '            raise DonneeManquante(f"« Les métiers en 2022 » : aucune ligne pour {f[\'code\']}")',
     "            continue", {"SL6"}),
    ("do", "v44 a code read twice kept", "if len(lus) != len(set(lus)) or set(lus) != set(f[\"membres\"]):",
     "if set(lus) != set(f[\"membres\"]):", {"SL6"}),
    ("do", "v44 verdict on the smoothed reading", '"reussi": lectures["observe"]["reussi"],', '"reussi": lectures["lisse"]["reussi"],',
     {"SL6"}),
    ("do", "v44 digest not checked", "if EMPREINTE_STOCK_M2022 is None or hashlib.sha256(body).hexdigest() != EMPREINTE_STOCK_M2022:",
     "if EMPREINTE_STOCK_M2022 is None:", {"SL6"}),
    ("m", "v44 2024 share typed", 'En {fin}, {pct(ob["parts"][fin])} des familles', "En {fin}, 42 % des familles", {"SL8"}),
    ("m", "v44 v39 column shows v44", '<td data-label="Version 39">{pct(pr["version_39"][a])}</td>',
     '<td data-label="Version 39">{pct(ob["parts"][a])}</td>', {"SL8"}),
    ("m", "v44 block not on the page", "    out += stock_m2022_html()\n", "", {"SL8"}),
    ("m", "v47 first run not said", '    if err and r.get("premier_calcul"):\n', '    if False:\n', {"SL21"}),
    ("do", "v47 Tableau B read at its 2022 projection", 'float(r["emploi_2022"]) - float(r["creations_central"]) for r in used',
     'float(r["emploi_2022"]) for r in used', {"SL18"}),
    ("do", "v47 frozen weights ignored", "        gel = poids_v47_geles()\n", "        gel = None\n", {"SL22"}),
    ("do", "v47 weights digest not checked", 'if EMPREINTE_POIDS_V47 is None or hashlib.sha256(body).hexdigest() != EMPREINTE_POIDS_V47:',
     'if False:', {"SL22"}),
    ("m", "v47 block not on the page", "    out += pont_v47_html()\n", "", {"SL21"}),
    ("m", "v47 columns swapped", 'for nom, x in (("Ancien calcul (version 28)", v), ("Nouveau calcul (version 47)", a)))',
     'for nom, x in (("Ancien calcul (version 28)", a), ("Nouveau calcul (version 47)", v)))', {"SL21"}),
    ("m", "v47 adoption always said", '<p><strong>{"Adopté" if adopte else "Non adopté"} :</strong>', "<p><strong>Adopté :</strong>", {"SL21"}),
    ("m", "v47 redone reading shown without adoption", "    if adopte and l:\n", "    if l or True:\n", {"SL21"}),
    ("m", "v47 redone verdict always failed", 'verdict = ("Réussi : le module de l\'offre est accepté, à titre exploratoire." if l["reussi"]',
     'verdict = ("Réussi : le module de l\'offre est accepté, à titre exploratoire." if False', {"SL21"}),
    ("m", "v47 trend score instead of the module", '{fr(m["scores"]["module"], 3)}, contre', '{fr(m["scores"]["T"], 3)}, contre', {"SL21"}),
    ("do", "v45 A2 margin 1.25", "V45_A2_MARGE = 1.15 ", "V45_A2_MARGE = 1.25 ", {"SL10"}),
    ("do", "v45 upper bound of A1 at or under 1", '"A1": iv["R_P"][1] < 1.0,', '"A1": iv["R_P"][0] < 1.0,', {"SL11", "SL12"}),
    ("do", "v45 A2 on the point ratio", '"A2": iv["R_T"][1] <= V45_A2_MARGE,', '"A2": tout["R_T"] <= V45_A2_MARGE,', {"SL12"}),
    ("do", "v45 D2 without the interval", 'abs(tout["pente"]) <= V45_D2 and iv["pente"][0] <= 0.0 <= iv["pente"][1]',
     'abs(tout["pente"]) <= V45_D2', {"SL11"}),
    ("do", "v45 unweighted median", "return float(x[o][np.searchsorted(c, 0.5 * c[-1])])", "return float(np.median(x))",
     {"SL11", "SL12"}),
    ("do", "v45 draws by family, not domain", "sel = np.concatenate([idx[noms[k]] for k in rng.integers(0, len(noms), len(noms))])",
     "sel = rng.integers(0, len(w), len(w))", {"SL12"}),
    ("do", "v45 relative instead of log error", "E = {k: np.log(np.asarray(v, dtype=float) / obs)[:, cols] for k, v in traj.items()}",
     "E = {k: (np.asarray(v, dtype=float) / obs - 1)[:, cols] for k, v in traj.items()}", {"SL11", "SL12"}),
    ("do", "v45 the origin year scored", "cols = list(range(1, obs.shape[1])) if colonnes is None else list(colonnes)",
     "cols = list(range(0, obs.shape[1])) if colonnes is None else list(colonnes)", {"SL11", "SL12"}),
    ("do", "v45 trend over five years", "pente = np.log(E[:, i0] / E[:, ys.index(annees[0] - 10)]) / 10\n\n    def lecture",
     "pente = np.log(E[:, i0] / E[:, ys.index(annees[0] - 5)]) / 5\n\n    def lecture", {"SL11", "SL12"}),
    ("do", "v45 C weighted by the origin", "return [float((obs[:, t] * ok[:, t]).sum() / obs[:, t].sum()) for t in range(obs.shape[1])]",
     "return [float((obs[:, 0] * ok[:, t]).sum() / obs[:, 0].sum()) for t in range(obs.shape[1])]", {"SL11", "SL12"}),
    ("do", "v45 confirmatory with seed 2027", "V45_GRAINE_CONF = 2028", "V45_GRAINE_CONF = 2027", {"SL10", "SL11"}),
    ("do", "v45 confirmatory D2 on the last year alone",
     '"D2": serie["regles"]["D2"]}\n    return {"annee": a, "annee_seule": seul, "serie": serie, "regles": regles, "reussi": all(regles.values()),\n            "graine": graine, "tirages": tirages}\n\n\ndef combine_v46',
     '"D2": seul["regles"]["D2"]}\n    return {"annee": a, "annee_seule": seul, "serie": serie, "regles": regles, "reussi": all(regles.values()),\n            "graine": graine, "tirages": tirages}\n\n\ndef combine_v46', {"SL11"}),
    ("do", "v45 digest not checked", "if EMPREINTE_STOCK_CRITERES is None or hashlib.sha256(body).hexdigest() != EMPREINTE_STOCK_CRITERES:",
     "if EMPREINTE_STOCK_CRITERES is None:", {"SL10"}),
    ("m", "v45 A2 verdict typed", '<td data-label="Verdict">{oui(m["regles"][cle])}</td>', '<td data-label="Verdict">réussi</td>', {"SL13"}),
    ("m", "v45 module score typed", '{fr(m["scores"]["module"], 3)} pour le module', "0,068 pour le module", {"SL13"}),
    ("m", "v45 verdict always failed", 'verdict = ("Réussi : le critère du stock est atteint, à titre exploratoire." if r["reussi"]',
     'verdict = ("Réussi : le critère du stock est atteint, à titre exploratoire." if False', {"SL13"}),
    ("m", "v45 block not on the page", "    out += stock_criteres_html()\n", "", {"SL13"}),
    ("do", "v46 weight 0.6", "V46_POIDS = 0.5 ", "V46_POIDS = 0.6 ", {"SL14"}),
    ("do", "v46 arithmetic mean", "return np.exp(poids * np.log(np.asarray(n39, dtype=float)) + (1 - poids) * np.log(np.asarray(nt, dtype=float)))",
     "return poids * np.asarray(n39, dtype=float) + (1 - poids) * np.asarray(nt, dtype=float)", {"SL14"}),
    ("do", "v46 combined with the held employment", 'return {"module": combine_v46(t39["module"], t39["T"]), "P": t39["P"], "T": t39["T"]}, t39, obs',
     'return {"module": combine_v46(t39["module"], t39["P"]), "P": t39["P"], "T": t39["T"]}, t39, obs', {"SL14"}),
    ("do", "v46 v39 read with another seed", "v39 = _juge(t39, obs, obs[:, 0], dom, graine, tirages)",
     "v39 = _juge(t39, obs, obs[:, 0], dom, graine + 1, tirages)", {"SL14"}),
    ("do", "v46 bound on the point ratio", '"borne_A2_construction": (v39["intervalles"]["R_T"][1] + 1) / 2,',
     '"borne_A2_construction": (v39["R_T"] + 1) / 2,', {"SL14"}),
    ("do", "v46 confirmatory D2 on the year alone", 'regles = {"A1": seul["regles"]["A1"], "A2": seul["regles"]["A2"], "D1": seul["regles"]["D1"], "D2": serie["regles"]["D2"]}\n    return {"annee": a, "annee_seule": seul, "serie": serie, "regles": regles, "reussi": all(regles.values()),\n            "graine": graine, "tirages": tirages}\n\n\ndef adoption_v47',
     'regles = {"A1": seul["regles"]["A1"], "A2": seul["regles"]["A2"], "D1": seul["regles"]["D1"], "D2": seul["regles"]["D2"]}\n    return {"annee": a, "annee_seule": seul, "serie": serie, "regles": regles, "reussi": all(regles.values()),\n            "graine": graine, "tirages": tirages}\n\n\ndef adoption_v47', {"SL14"}),
    ("do", "v46 digest not checked", "if EMPREINTE_STOCK_V46 is None or hashlib.sha256(body).hexdigest() != EMPREINTE_STOCK_V46:",
     "if EMPREINTE_STOCK_V46 is None:", {"SL14"}),
    ("do", "v46 trend over five years", 'pente = np.log(E[:, i0] / E[:, ys.index(annees[0] - 10)]) / 10\n    t39, obs',
     'pente = np.log(E[:, i0] / E[:, ys.index(annees[0] - 5)]) / 5\n    t39, obs', {"SL14", "SL15"}),
    ("m", "v46 combined score typed", '{fr(m["scores"]["module"], 3)} pour ce stock combiné', "0,062 pour ce stock combiné", {"SL16"}),
    ("m", "v46 better-than-trend always", 'mieux = "fait mieux" if m["scores"]["module"] < m["scores"]["T"] else "ne fait pas mieux"',
     'mieux = "fait mieux"', {"SL16"}),
    ("m", "v46 bound not said", "La règle A2 était atteinte d'avance : la borne de la combinaison\nne pouvait pas dépasser {fr(r[\"borne_A2_construction\"])}. ",
     "", {"SL16"}),
    ("m", "v46 block not on the page", "    out += stock_v46_html()\n", "", {"SL16"}),
    ("s45", "v45 confirmatory asks a year past the file", "D.emploi_familles(fams, annee_max=fin, pont=D.pont_adopte())",
     "D.emploi_familles(fams, annee_max=2100, pont=D.pont_adopte())", {"SL17"}),
    ("s46", "v46 confirmatory asks a year past the file", "D.emploi_familles(fams, annee_max=fin, pont=D.pont_adopte())",
     "D.emploi_familles(fams, annee_max=2100, pont=D.pont_adopte())", {"SL17"}),
    ("s46", "v46 confirmatory never judges", "res = None if fin <= D.ANNEE_BASE else", "res = None if True else", {"SL17"}),
    ("do", "v47 merged Tableau B row counted twice", '            if r["code"] not in [u["code"] for u in used]:\n                used.append(r)',
     "            used.append(r)", {"SL18"}),
    ("do", "v47 absolute rows", "    M = np.vstack([A / y[:, None], B / yb[:, None]])", "    M = np.vstack([A, B])", {"SL18"}),
    ("do", "v47 block B dropped", "    M = np.vstack([A / y[:, None], B / yb[:, None]])", "    M = A / y[:, None]", {"SL18"}),
    ("do", "v47 floor inverted", "sous = sorted(c for c in pont if ratio[c] < V47_PLANCHER)",
     "sous = sorted(c for c in pont if ratio[c] <= V47_PLANCHER)", {"SL19"}),
    ("do", "v47 median rule dropped", '"adopte": (not sous) and med <= V47_MEDIANE_MAX + 1e-12}', '"adopte": not sous}', {"SL19"}),
    ("do", "v47 bridge file read without digest", "    if EMPREINTE_PONT_V47 is None or hashlib.sha256(body).hexdigest() != EMPREINTE_PONT_V47:\n        raise ValueError(\"pont",
     "    if False:\n        raise ValueError(\"pont", {"SL20"}),
    ("do", "last Dares year typed", "    return max(r[0] for r in T.portraits(annee_max=2100, path=path))",
     "    return 2024", {"SL17"}),
]


def run(real: bool = False, src: dict | None = None, only: set | None = None) -> list[tuple[str, bool, str]]:
    c = Ctx(real, src)
    out = []
    for fn in CHECKS:
        tag = fn.check_name.split()[0]
        if only and tag not in only:
            continue
        try:
            ok, msg = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, msg = False, f"crash: {type(e).__name__}: {e}"
        out.append((fn.check_name, ok, msg))
    return out


@check("SL9 mutation test: every seeded bug is caught")
def sl9(c: Ctx):
    missed = []
    for key, name, old, new, expect in MUTANTS:
        if c.src[key].count(old) != 1:
            missed.append(f"{name}: anchor found {c.src[key].count(old)} times")
            continue
        res = run(c.real and expect <= {"SL3", "SL7", "SL12", "SL15"}, {**c.src, key: c.src[key].replace(old, new)}, only=expect)
        if all(ok for _, ok, _ in res):
            missed.append(name)
    return not missed, f"{len(MUTANTS) - len(missed)}/{len(MUTANTS)} caught; missed {missed}"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--real", action="store_true")
    a = ap.parse_args()
    res = run(a.real)
    for name, ok, msg in res:
        print(("PASS " if ok else "FAIL ") + name + "\n     " + msg)
    return 0 if all(ok for _, ok, _ in res) else 1


if __name__ == "__main__":
    sys.exit(main())
