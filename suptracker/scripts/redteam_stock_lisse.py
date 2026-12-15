"""Red team of the stock criterion read on the smoothed Dares employment (pre-registration v43; `robustesse_demande_offre.stock_lisse`).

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
  SL5 mutation test: every seeded bug is caught.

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
SRC = {"do": ROOT / "suptracker" / "robustesse_demande_offre.py", "m": ROOT / "suptracker" / "methode_robustesse.py"}
V43 = ROOT / "docs" / "robustesse" / "preenregistrement-v43.md"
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
    if v39["parts"] != st.get("parts") or v39["reperes"] != st.get("reperes"):
        bad.append("v39's unsmoothed reading is not reproduced")
    mod = json.loads(json.dumps(c.D.stock_lisse(fams, emp)))
    own = own_stock(fams, tuple(emp["annees"]), emp["emploi"].tolist())
    for k in ("parts", "reussi", "ecart_median_2024", "reperes"):
        if mod.get(k) != s.get(k):
            bad.append(f"module differs from stored on {k}")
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


@check("SL5 mutation test: every seeded bug is caught")
def sl5(c: Ctx):
    missed = []
    for key, name, old, new, expect in MUTANTS:
        if c.src[key].count(old) != 1:
            missed.append(f"{name}: anchor found {c.src[key].count(old)} times")
            continue
        res = run(c.real and "SL3" in expect and not (expect - {"SL3"}), {**c.src, key: c.src[key].replace(old, new)}, only=expect)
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
