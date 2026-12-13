"""Red team of pre-registration v15 (`suptracker/robustesse_t4.py`): the short-term insertion model and test T4.

  IT1 wiring: nothing a student reads uses the module; the build never estimates; the method page prints T4 after test B/C; the
      21 MB forecasts stay out of the Vercel bundle; the three scripts refuse to run twice (and the test before its MDE digest);
      NumPy is imported on the first calculation only and the API starts without it (Codex, PR #203).
  IT2 constants = the deposited text of pre-registration v15; its digest published.
  IT3 reader: an own reading of crafted staging tables (pooled promotions, whole-establishment rows, < 20 leavers, « nd »,
      comma decimals, non-BTS rows, a malformed cumul) equals the module's cells.
  IT4 the model by an own oracle (ridge on its own design, the lambda rule, year shocks, moments, the formation posterior): every
      predictive mean and variance equal to 1e-9.
  IT5 scores by own oracles: CRPS (pairwise), PIT, coverage, the point gains, the year rule, the competitors' error pools.
  IT6 the published files: digests; the MDE below or above 15 % = the verdict's « non concluant »; the verdict follows the years;
      the frozen forecasts hold quantiles 1..99, non-decreasing, of the targets and seed of the text.
  IT7 method page: sentences follow the files; exploratory said; pending sentences without files; a verdict that disagrees
      raises; escaped; <= 30 words a sentence.
  IT8 real data: on the cells the files were computed from (`EMPREINTE_CELLULES`), the MDE, the retrospective result and the
      forecasts' digest are reproduced exactly; revised cells are said, not failed. The retrospective result depends on the order the
      warehouse returns the rows (`ORDRE_AMBIGU`: 300 units published once per region; `ORDRE_COMPLET`: every row): exact in the
      order it was reproduced on, within `within`'s tolerance otherwise (verdicts and flags exact).
  IT9 mutation test: every seeded bug is caught.

Run: python scripts/redteam_t4.py [--real]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import redteam_echelle as RT12  # noqa: E402  (module loader, text)

SRC = {"t": ROOT / "suptracker" / "robustesse_t4.py", "mr": ROOT / "suptracker" / "methode_robustesse.py",
       "build": ROOT / "suptracker" / "build.py"}
DOC = ROOT / "docs" / "robustesse" / "preenregistrement-v15.md"
SCRIPTS = {n: ROOT / "scripts" / f"{n}.py" for n in ("t4_edm", "t4_essai", "t4_previsions")}
CHECKS = []
text = RT12.text


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self, real: bool = False, src: dict | None = None):
        self.real = real
        self.src = {k: p.read_text() for k, p in SRC.items()}
        self.src.update(src or {})
        self.T = RT12.load(SRC["t"], "suptracker.robustesse_t4_rt", self.src["t"])
        self.MR = RT12.load(SRC["mr"], "suptracker.methode_robustesse_rt15", self.src["mr"])
        self.MR.T4 = self.T


# ----------------------------------------------------------------------------------------------------------- crafted world
def world(seed: int = 7, units: int = 120) -> list[dict]:
    rng = np.random.default_rng(seed)
    out = []
    for u in range(units):
        a = rng.normal(0, 0.5)
        typ = ("Master LMD", "Licence professionnelle", "Diplôme d'ingénieurs")[u % 3]
        for t in range(2019, 2025):
            b = rng.normal(0, 0.2)
            for h in (6, 12, 18):
                z = 0.2 + 0.15 * h / 6 + a + b + (0.15 if t == 2021 else 0.0)
                n = int(rng.integers(20, 150))
                p = 100.0 * rng.binomial(n, 1 / (1 + math.exp(-z))) / n
                out.append({"source": "insersup", "unite": f"S|E{u % 17}|{typ}|d{u}|lib {u}|s{u % 5}", "etab": f"P:E{u % 17}",
                            "type": typ, "disc": f"S:s{u % 5}", "region": f"R{u % 4}", "t": t, "h": h, "p": p, "n": n})
        if u % 2:
            for t in range(2019, 2025):
                for h in (6, 12):
                    p = float(np.clip(60 + 10 * a + rng.normal(0, 5), 1, 99))
                    out.append({"source": "inserjeunes", "unite": f"J|lycee|U{u}|3203{u % 9}000", "etab": f"U:U{u % 11}",
                                "type": "BTS lycee", "disc": f"N:{u % 9}00", "region": f"R{u % 4}", "t": t, "h": h, "p": p,
                                "n": None})
    return out


# ----------------------------------------------------------------------------------------------------------- own oracles
def own_logit(p):
    p = min(99.5, max(0.5, p))
    return math.log(p / (100 - p))


def own_s2(c):
    if not c.get("n"):
        return 0.0
    q = min(0.98, max(0.02, c["p"] / 100))
    return 1 / (c["n"] * q * (1 - q))


def own_design(rows, levels):
    cols = [(k, v) for k in ("type", "disc", "etab", "region") for v in levels[k]]
    X = np.array([[1.0 if r[k] == v else 0.0 for k, v in cols] for r in rows])
    pen = np.array([0.0 if k == "type" else 1.0 for k, _ in cols])
    return X, pen


def own_ridge(X, y, pen, lam):
    # augmented least squares: the penalty as extra rows, solved by lstsq (another route than the module's solve)
    A = np.vstack([X, np.diag(np.sqrt(lam * pen + 1e-9))])
    b = np.concatenate([y, np.zeros(X.shape[1])])
    return np.linalg.lstsq(A, b, rcond=None)[0]


def own_law(train, cell):
    y = np.array([own_logit(r["p"]) for r in train])
    lev = lambda rows: {k: sorted({r[k] for r in rows}) for k in ("type", "disc", "etab", "region")}  # noqa: E731
    last = max(r["t"] for r in train)
    fi = [i for i, r in enumerate(train) if r["t"] < last]
    vi = [i for i, r in enumerate(train) if r["t"] == last]
    lam = 100.0
    if fi and vi:
        L = lev([train[i] for i in fi])
        Xs, ps = own_design([train[i] for i in fi], L)
        Xv, _ = own_design([train[i] for i in vi], L)
        errs = {l: float(np.mean((Xv @ own_ridge(Xs, y[fi], ps, l) - y[vi]) ** 2)) for l in (1.0, 3.0, 10.0, 30.0, 100.0)}
        best = min(errs.values())
        lam = max(l for l, e in errs.items() if e <= best + 1e-12)
    L = lev(train)
    X, pen = own_design(train, L)
    beta = own_ridge(X, y, pen, lam)
    res = y - X @ beta
    groups = {}
    for r, e in zip(train, res):
        groups.setdefault((r["type"], r["t"]), []).append(e)
    delta = {k: sum(v) / len(v) for k, v in groups.items()}
    r2 = np.array([e - delta[(r["type"], r["t"])] for r, e in zip(train, res)])
    s2v = np.array([own_s2(r) for r in train])
    units = {}
    for i, r in enumerate(train):
        units.setdefault(r["unite"], []).append(i)
    ss = sum(float(((r2[ix] - r2[ix].mean()) ** 2).sum()) for ix in units.values() if len(ix) > 1)
    dof = sum(len(ix) - 1 for ix in units.values() if len(ix) > 1)
    sigma2 = max(0.001, (ss / dof if dof else 0.0) - s2v.mean())
    means = np.array([r2[ix].mean() for ix in units.values()])
    corr = np.array([np.mean(sigma2 + s2v[ix]) / len(ix) for ix in units.values()])
    tau2 = max(0.001, float(means.var()) - float(corr.mean()))
    ix = units.get(cell["unite"])
    if ix is None:
        return None
    w = 1 / (sigma2 + s2v[ix])
    P = 1 / tau2 + w.sum()
    a = float((r2[ix] * w).sum() / P)
    dts = [d for (typ, _), d in delta.items() if typ == cell["type"]]
    alld = list(delta.values())
    vall = float(np.var(alld, ddof=1)) if len(alld) > 1 else 0.0
    dm = float(np.mean(dts)) if dts else 0.0
    dv = float(np.var(dts, ddof=1)) if len(dts) > 1 else vall
    lastc = [train[i] for i in sorted(ix, key=lambda i: train[i]["t"]) if train[i].get("n")]
    s2t = own_s2(lastc[-1]) if lastc else 0.0
    Xc, _ = own_design([cell], L)
    return float((Xc @ beta)[0]) + dm + a, 1 / P + sigma2 + s2t + dv


def own_crps(draws, y):
    x = np.asarray(draws)
    return float(np.mean(np.abs(x - y)) - 0.5 * np.mean(np.abs(x[:, None] - x[None, :])))


# ----------------------------------------------------------------------------------------------------------------- checks
@check("IT1 wiring: shadow only, nothing estimated at build, page after test B/C, forecasts out of the bundle, scripts run once")
def it1(c: Ctx):
    bad = []
    if "robustesse_t4" in c.src["build"]:
        bad.append("the build imports the T4 module (it must never estimate)")
    mr = c.src["mr"]
    if "{t1r_html()}\n{t4_html()}" not in mr:
        bad.append("the method page does not print T4 right after test B/C")
    for p in sorted((ROOT / "suptracker").rglob("*.py")):
        # robustesse_v16.py reuses T4's scoring helpers in shadow (pre-registrations v16-v18; redteam_v16 VK1 keeps it there)
        if p.name in ("robustesse_t4.py", "methode_robustesse.py", "robustesse_v16.py"):
            continue
        if "robustesse_t4" in p.read_text():
            bad.append(f"{p.name} reads the T4 module")
    for p in (ROOT / "suptracker" / "static").glob("*.js"):
        if re.search(r"t4-|robustesse_t4", p.read_text()):
            bad.append(f"{p.name} reads T4")
    vi = (ROOT / ".vercelignore").read_text()
    if "**/docs/robustesse/t4-previsions-*.json" not in vi.splitlines():
        bad.append("the frozen forecasts are not kept out of the Vercel bundle")
    s = {k: p.read_text() for k, p in SCRIPTS.items()}
    if "EMPREINTE_EDM is None" not in s["t4_essai"] or "R.digest(edm_file) != R.EMPREINTE_EDM" not in s["t4_essai"]:
        bad.append("t4_essai does not refuse the test before the MDE's digest")
    for k in SCRIPTS:
        if "out.exists()" not in s[k]:
            bad.append(f"{k} could overwrite its published file")
    if "c[\"t\"] >= R.CONF[c[\"source\"]]" not in s["t4_previsions"]:
        bad.append("t4_previsions would freeze a 'forecast' of a promotion already published")
    if "c[\"t\"] < min(" not in s["t4_edm"]:
        bad.append("t4_edm reads the target promotions")
    if "{socle_html()}" in mr and mr.find("{t4_html()}") < mr.find("{socle_html()}"):
        bad.append("page order")
    # NumPy is not in the site's requirements and the method page imports this module (Codex, PR #203)
    if re.search(r"^(import numpy|from numpy)", c.src["t"], re.M) or "np = _NumpyOnFirstUse()" not in c.src["t"]:
        bad.append("the T4 module imports NumPy when the site loads it")
    if c.src["t"] == SRC["t"].read_text() and c.src["mr"] == SRC["mr"].read_text():
        prog = ("import sys; sys.modules['numpy'] = None; sys.modules['pandas'] = None\n"
                "import suptracker.api\nfrom suptracker import robustesse_t4 as T4\nT4.stored()\n")
        r = subprocess.run([sys.executable, "-c", prog], cwd=ROOT, capture_output=True, text=True, timeout=300)
        if r.returncode:
            bad.append("the site does not start without NumPy: " + (r.stderr.strip().splitlines() or ["?"])[-1])
    return not bad, "; ".join(bad) or "build never estimates; page after B/C; bundle kept light; scripts guarded; site starts without NumPy"


@check("IT2 constants = the deposited text of pre-registration v15; digest published")
def it2(c: Ctx):
    T, doc, bad = c.T, " ".join(DOC.read_text().split()), []
    want = {"HORIZONS": {"insersup": (6, 12, 18), "inserjeunes": (6, 12)}, "SEUIL_SORTANTS": 20, "P_MIN": 0.5, "P_MAX": 99.5,
            "Q_MIN": 0.02, "Q_MAX": 0.98, "LAMBDAS": (1.0, 3.0, 10.0, 30.0, 100.0), "VAR_MIN": 0.001, "N_TIRAGES": 2000,
            "GRAINE": 2027, "GRAINE_CONF": 2028, "N_BOOT": 2000, "MIN_ERREURS": 30, "MIN_RANGS": 30, "EDM_FACTEUR": 2.486,
            "EDM_MAX": 0.15, "QUANTILES": tuple(range(1, 100)), "CONF": {"insersup": 2025, "inserjeunes": 2025}}
    for k, v in want.items():
        if getattr(T, k) != v:
            bad.append(f"{k} = {getattr(T, k)!r}, the text says {v!r}")
    if [(y["insersup"], y["inserjeunes"]) for y in T.RETRO] != [(2023, 2023), (2024, 2024)]:
        bad.append("retrospective years differ from the text")
    for s in ("au moins 20 sortants", "[0,5 ; 99,5]", "[0,02 ; 0,98]", "{1 ; 3 ; 10 ; 30 ; 100}", "0,001", "2 000 tirages",
              "graine 2027", "graine 2028", "2 000 rééchantillonnages", "au moins 30 erreurs", "Moins de 30 cellules",
              "2,486", "15 %", "quantiles 1 à 99", "promotion 2025", "cumul 2024-2025", "laissant de côté la dernière promotion",
              "égalité = la plus grande", "5e centile"):
        if s not in doc:
            bad.append(f"the text no longer says {s!r}")
    row = [r for r in c.MR.PREENREGISTREMENT if r[0] == "15"]
    dig = hashlib.sha256(DOC.read_bytes()).hexdigest()
    if not row or row[0][2] != "docs/robustesse/preenregistrement-v15.md" or row[0][3] != dig:
        bad.append("the published digest is not the file's")
    return not bad, "; ".join(bad) or "every constant is the text's; digest published"


def crafted_db(path: Path):
    import duckdb
    con = duckdb.connect(str(path))
    con.execute("CREATE SCHEMA ref")
    hs = (6, 12, 18)
    cols = ["id_paysage_actuel VARCHAR", "id_paysage VARCHAR", "type_diplome_long VARCHAR", "diplome VARCHAR",
            "libelle_diplome VARCHAR", "sectdis VARCHAR", "reg_nom VARCHAR", "promo VARCHAR"]
    for h in hs:
        cols += [f"nb_sortants_{h} VARCHAR", f"tx_sortants_en_emploi_sal_fr_{h} VARCHAR", f"tx_sortants_en_emploi_non_sal_{h} VARCHAR"]
    con.execute(f"CREATE TABLE ref.insersup ({', '.join(cols)})")
    rows = [
        ("A1", "A0", "Master LMD", "d1", "Lib 1", "s1", "R1", "2022", "30", "60.5", "2,5", "30", "70", "3", "19", "80", "1"),
        (None, "B0", "Master LMD", "d2", "Lib 2", "s2", "R2", "2023", "25", "nd", "1", "25", "71", "0", "25", "72", "0"),
        ("C1", "C0", "Licence professionnelle", "d3", "Lib 3", "s3", "R3", "2022&2023", "40", "50", "1", "40", "50", "1", "40", "50", "1"),
        ("all", "X", "Master LMD", "all", "Tout", "all", "R1", "2023", "900", "60", "1", "900", "61", "1", "900", "62", "1"),
        ("D1", "D0", "Licence générale", "all", "Toute licence", "all", "R4", "2024", "20", "33", "0.0", "", "", "", "200", "40", "2"),
    ]
    con.executemany(f"INSERT INTO ref.insersup VALUES ({', '.join(['?'] * 17)})", rows)
    base = "annee VARCHAR, uai VARCHAR, region VARCHAR, {} VARCHAR, type_diplome VARCHAR, taux_emploi_6_mois VARCHAR, taux_emploi_12_mois VARCHAR"
    con.execute(f"CREATE TABLE ref.inserjeunes_lycee ({base.format('code_formation_mefstat11')})")
    con.execute(f"CREATE TABLE ref.inserjeunes_cfa ({base.format('code_formation_apprentissage')})")
    con.executemany("INSERT INTO ref.inserjeunes_lycee VALUES (?, ?, ?, ?, ?, ?, ?)", [
        ("cumul 2022-2023", "0750001A", "IDF", "32031234567", "BTS", "61", "66"),
        ("cumul 2022-2024", "0750002A", "IDF", "32031234567", "BTS", "61", "66"),
        ("cumul 2023-2024", "0750003A", "IDF", "40031234567", "CAP", "61", "66"),
        ("cumul 2023-2024", "0750004A", "IDF", "32031234567", "BTS", "", "55,5"),
    ])
    con.executemany("INSERT INTO ref.inserjeunes_cfa VALUES (?, ?, ?, ?, ?, ?, ?)", [
        ("cumul 2021-2022", "0690001B", "ARA", "32032099", "BTS", "70", None),
    ])
    con.close()


OWN_CELLS = sorted([
    ("insersup", "S|A1|Master LMD|d1|Lib 1|s1", 2022, 6, 63.0, 30.0), ("insersup", "S|A1|Master LMD|d1|Lib 1|s1", 2022, 12, 73.0, 30.0),
    ("insersup", "S|B0|Master LMD|d2|Lib 2|s2", 2023, 12, 71.0, 25.0), ("insersup", "S|B0|Master LMD|d2|Lib 2|s2", 2023, 18, 72.0, 25.0),
    ("insersup", "S|D1|Licence générale|all|Toute licence|all", 2024, 6, 33.0, 20.0),
    ("insersup", "S|D1|Licence générale|all|Toute licence|all", 2024, 18, 42.0, 200.0),
    ("inserjeunes", "J|lycee|0750001A|32031234567", 2023, 6, 61.0, None),
    ("inserjeunes", "J|lycee|0750001A|32031234567", 2023, 12, 66.0, None),
    ("inserjeunes", "J|lycee|0750004A|32031234567", 2024, 12, 55.5, None),
    ("inserjeunes", "J|cfa|0690001B|32032099", 2022, 6, 70.0, None)], key=str)


@check("IT3 reader: an own reading of crafted staging tables equals the module's cells")
def it3(c: Ctx):
    import duckdb
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "w.duckdb"
        crafted_db(f)
        con = duckdb.connect(str(f), read_only=True)
        got = sorted(((x["source"], x["unite"], x["t"], x["h"], round(x["p"], 6), x["n"]) for x in c.T.cells(con)), key=str)
        types = {x["unite"]: (x["type"], x["etab"], x["disc"]) for x in c.T.cells(con)}
    bad = []
    if got != OWN_CELLS:
        bad.append(f"cells differ: missing {sorted(set(OWN_CELLS) - set(got), key=str)[:3]}, extra {sorted(set(got) - set(OWN_CELLS), key=str)[:3]}")
    if types.get("J|cfa|0690001B|32032099") != ("BTS cfa", "U:0690001B", "N:320"):
        bad.append(f"InserJeunes type / establishment / NSF group wrong: {types.get('J|cfa|0690001B|32032099')}")
    if types.get("S|B0|Master LMD|d2|Lib 2|s2", (None, None))[1] != "P:B0":
        bad.append("the Paysage id does not fall back on id_paysage")
    return not bad, "; ".join(bad) or f"{len(got)} cells, every rule of section 1"


@check("IT4 the model by an own oracle: every predictive mean and variance")
def it4(c: Ctx):
    cells = world()
    bad, n = [], 0
    for src, year in (("insersup", 2023), ("inserjeunes", 2024)):
        for h in c.T.HORIZONS[src]:
            ch = [x for x in cells if x["source"] == src and x["h"] == h]
            train = [x for x in ch if x["t"] < year]
            m = c.T.fit(train)
            for cell in [x for x in ch if x["t"] == year][:40]:
                got = c.T.law(m, cell)
                own = own_law(train, cell)
                n += 1
                if (got is None) != (own is None) or (got and (abs(got[0] - own[0]) > 1e-6 or abs(got[1] - own[1]) > 1e-6)):
                    bad.append(f"{src} h{h} {cell['unite']}: {got} vs {own}")
    new = {"source": "insersup", "unite": "S|new", "etab": "P:E1", "type": "Master LMD", "disc": "S:s1", "region": "R1",
           "t": 2023, "h": 6, "p": 50.0, "n": 30}
    tr = [x for x in cells if x["source"] == "insersup" and x["h"] == 6 and x["t"] < 2023]
    if c.T.law(c.T.fit(tr), new) is not None:
        bad.append("a unit with no training promotion got a law")
    return not bad, "; ".join(bad[:3]) or f"{n} laws equal to the own oracle"


@check("IT5 scores by own oracles: CRPS, PIT, coverage, gains, the year rule, the competitors' error pools")
def it5(c: Ctx):
    T, bad = c.T, []
    rng = np.random.default_rng(3)
    for _ in range(20):
        d = rng.normal(50, 10, 300)
        y = float(rng.normal(50, 15))
        if abs(T.crps(d, y) - own_crps(d, y)) > 1e-9:
            bad.append("CRPS differs from the pairwise formula")
            break
    d = np.array([10.0, 20.0, 30.0, 40.0])
    if T.pit(d, 25.0) != 0.5 or T.pit(d, 20.0) != 0.375:
        bad.append("PIT (ties counted half)")
    rows = T.predict(world(), {"insersup": 2023, "inserjeunes": 2023}, T.GRAINE)
    sc = T.score_rows(rows)
    g = T.gains(sc, T.GRAINE)
    tot = {k: sum(s[f"crps_{k}"] for s in sc) for k in ("modele", "C1", "C2")}
    for k in ("C1", "C2"):
        if abs(g[k]["gain"] - round(1 - tot["modele"] / tot[k], 4)) > 1e-9:
            bad.append(f"point gain against {k}")
    for r, s in list(zip(rows, sc))[:200]:
        q = np.percentile(r["modele"], [10, 25, 75, 90])
        if s["in80"] != float(q[0] <= r["y"] <= q[3]) or s["in50"] != float(q[1] <= r["y"] <= q[2]):
            bad.append("80 % coverage")
            break
    if g["reussie"] != (g["C1"]["p5"] > 0 and g["C2"]["p5"] > 0):
        bad.append("a year passes only when the 5th percentile beats both competitors")
    fake = [{"source": "insersup", "h": 6, "etab": f"E{i % 40}", "y": 50.0, "crps_modele": 1.0, "crps_C1": 2.0,
             "crps_C2": 0.5, "log_modele": 0.0, "log_C1": 0.0, "log_C2": 0.0, "in50": 1.0, "in80": 1.0, "pit": 0.5}
            for i in range(200)]
    gf = T.gains(fake, T.GRAINE)
    if gf["reussie"] or gf["C1"]["gain"] != 0.5 or gf["C2"]["gain"] != -1.0:
        bad.append("a year that beats the last rate but loses to the type mean passes")
    if g["cellules"] != len(sc) or g["etablissements"] != len({s["etab"] for s in sc}):
        bad.append("counts")
    # error pools: a type with < 30 errors takes the source x horizon pool
    ch = [x for x in world() if x["source"] == "insersup" and x["h"] == 6]
    ch += [{**ch[0], "unite": f"S|rare{i}", "type": "Rare", "t": t, "p": 40.0 + i} for i in range(15) for t in (2021, 2022)]
    e = T.competitor_errors(ch, 2023)
    if len(e["C1"]["Rare"]) != len(e["C1"]["*"]) or not np.array_equal(e["C1"]["Rare"], e["C1"]["*"]):
        bad.append("a type with fewer than 30 errors does not take the pooled errors")
    own = [x["p"] - max((y for y in ch if y["unite"] == x["unite"] and y["t"] < 2022), key=lambda y: y["t"])["p"]
           for x in ch if x["t"] == 2022 and x["type"] == "Master LMD"]
    if sorted(np.round(e["C1"]["Master LMD"], 9)) != sorted(np.round(own, 9)):
        bad.append("C1 errors are not the previous transition's")
    return not bad, "; ".join(bad) or f"{len(sc)} scored cells; every formula equal to its oracle"


def _files(root: Path):
    out = {}
    for k, rel in (("edm", "docs/robustesse/edm-t4.json"), ("res", "docs/robustesse/t4-resultat.json"),
                   ("prev", "docs/robustesse/t4-previsions-2025.json")):
        p = root / rel
        out[k] = (p, json.loads(p.read_text()) if p.exists() else None)
    return out


@check("IT6 the published files: digests, the MDE's verdict, the years' verdict, the frozen forecasts' shape")
def it6(c: Ctx):
    T, F, bad = c.T, _files(ROOT), []
    p, e = F["edm"]
    if e is None:
        return False, "edm-t4.json is missing"
    if T.digest(p) != T.EMPREINTE_EDM:
        bad.append("edm-t4.json differs from its published digest")
    if e["non_concluant"] != (e["edm"] > T.EDM_MAX) or abs(e["edm"] - round(T.EDM_FACTEUR * e["et_gain_C1"], 4)) > 1e-4:
        bad.append("the MDE is not 2.486 x SE, or its « non concluant » flag is wrong")
    if e["transition"] != {"insersup": 2022, "inserjeunes": 2022}:
        bad.append("the MDE was not measured on the 2022 transition")
    _, r = F["res"]
    if r is not None:
        ok = all(a["reussie"] for a in r["annees"])
        want = "non concluant" if e["non_concluant"] else ("réussi" if ok else "raté")
        if r["verdict"] != want or r["statut"] != "exploratoire" or r["edm"] != e["edm"]:
            bad.append(f"the verdict {r['verdict']!r} is not the rule's {want!r}")
        for a in r["annees"]:
            if a["reussie"] != (a["C1"]["p5"] > 0 and a["C2"]["p5"] > 0):
                bad.append(f"year {a['annee']}: « réussie » does not follow its 5th percentiles")
    pp, pv = F["prev"]
    if pv is None or T.digest(pp) != T.EMPREINTE_PREVISIONS:
        bad.append("the frozen forecasts differ from their published digest")
    elif pv["visees"] != T.CONF or pv["graine"] != T.GRAINE or pv["quantiles"] != list(T.QUANTILES):
        bad.append("the frozen forecasts are not those of the text")
    else:
        for cell in pv["cellules"]:
            q = cell["q"]
            if len(q) != 99 or any(b < a for a, b in zip(q, q[1:])) or q[0] < 0 or q[-1] > 100:
                bad.append(f"forecast {cell['unite']} h{cell['h']}: quantiles malformed")
                break
    return not bad, "; ".join(bad) or f"digests match; verdict « {r and r['verdict']} » follows the rule; {pv and len(pv['cellules'])} frozen laws"


def _page(c: Ctx, st: dict) -> str:
    old = c.T.stored
    c.T.stored = lambda root=None: st
    try:
        return c.MR.t4_html()
    finally:
        c.T.stored = old


@check("IT7 method page: sentences follow the files, exploratory said, pending without files, escaped, <= 30 words")
def it7(c: Ctx):
    F, bad = _files(ROOT), []
    e, r = F["edm"][1], F["res"][1]
    st = {"edm": e, "resultat": r, "previsions": {"visees": c.T.CONF, "empreinte": c.T.EMPREINTE_PREVISIONS}}
    h = _page(c, st)
    t = text(h)
    for s in ("exploratoire", f"Résultat : {r['verdict']}", "dernier taux publié", "moyenne du type de diplôme",
              c.T.EMPREINTE_PREVISIONS, "2025", "Le groupe NSF y est aux chiffres 7 à 9"):
        if s not in t:
            bad.append(f"the page does not say {s!r}")
    for a in r["annees"]:
        for k in ("C1", "C2"):
            if f"{a[k]['gain'] * 100:.1f}".replace(".", ",") not in t:
                bad.append(f"the page does not print the gain {a[k]['gain']}")
    if f"{e['edm'] * 100:.1f}".replace(".", ",") + " %" not in t:
        bad.append("the page does not print the MDE")
    blocks = [text(b) for _, b in re.findall(r"<(p|li)[^>]*>(.*?)</\1>", h, re.S)]
    for sent in (x for b in blocks for x in re.split(r"(?<=[.!?])\s+", b)):
        if len(sent.split()) > 30 and "SHA-256" not in sent:
            bad.append(f"sentence over 30 words: {sent[:60]}")
    if "<script" in h:
        bad.append("unescaped markup")
    t0 = text(_page(c, {"edm": None, "resultat": None, "previsions": None}))
    if "en cours de calcul" not in t0:
        bad.append("no pending sentence without the MDE")
    t1 = text(_page(c, {"edm": e, "resultat": None, "previsions": None}))
    if "pas encore calculé" not in t1 or "pas encore gelées" not in t1:
        bad.append("no pending sentences without the result or the forecasts")
    other = "réussi" if r["verdict"] != "réussi" else "raté"
    try:
        _page(c, {**st, "resultat": {**r, "verdict": other}})
        bad.append("a verdict that disagrees with the years is printed")
    except ValueError:
        pass
    hostile = {**r, "annees": [{**a, "visees": {"insersup": "<script>x</script>", "inserjeunes": 1}} for a in r["annees"]]}
    if "<script>" in _page(c, {**st, "resultat": hostile}):
        bad.append("a stored string is not escaped")
    return not bad, "; ".join(bad[:4]) or "every figure printed from the files; pending, refusal and escaping checked"


@check("IT8 real data: the MDE, the retrospective result and the forecasts' digest reproduce on the same cells")
def it8(c: Ctx):
    probe = {"annees": [{"rangs": {"spearman_reference": 0.5, "spearman_modele": 0.9}, "gain": 0.1}]}
    if sans_reference(probe) != {"annees": [{"rangs": {"spearman_modele": 0.9}, "gain": 0.1}]} or "spearman_reference" \
            not in probe["annees"][0]["rangs"]:
        return False, "sans_reference drops more than the reference's correlation, or edits its input"
    if not c.real:
        return True, "skipped (crafted mode)"
    import duckdb
    from suptracker import config
    if not Path(config.DB_PATH).exists():
        return False, "no warehouse"
    con = duckdb.connect(str(config.DB_PATH), read_only=True)
    cells = c.T.cells(con)
    if c.T.empreinte_cellules(cells) != c.T.EMPREINTE_CELLULES:
        return True, "the ministry's rows changed since 11 December 2026: the published files stand as computed (said, not re-run)"
    bad = []
    F = _files(ROOT)
    first = min(y[s] for y in c.T.RETRO for s in c.T.HORIZONS)
    if c.T.edm([x for x in cells if x["t"] < first]) != F["edm"][1]:
        bad.append("the MDE does not reproduce")
    links = c.T.reference_links(con)
    res = json.loads(json.dumps(c.T.essai(cells, F["edm"][1], links), ensure_ascii=False, default=float))
    frozen = F["res"][1]
    ref_note = ""
    if empreinte_reference(links) != EMPREINTE_REFERENCE:
        # the published model was revised since (its scores read the live data): only its rank correlation moves
        res, frozen = sans_reference(res), sans_reference(frozen)
        ref_note = ("; the published model's scores were revised since the result was computed: its rank correlation stands "
                    "as published (said, not re-read)")
    same_order = ordre_ambigu(cells) == ORDRE_AMBIGU and ordre_complet(cells) == ORDRE_COMPLET
    if same_order and res != frozen:
        bad.append("the retrospective result does not reproduce")
    elif not same_order:
        gaps = within(res, frozen)
        if gaps:
            bad.append(f"the retrospective result does not reproduce within the order tolerance: {gaps[:5]}")
    prev = c.T.previsions([x for x in cells if x["t"] < c.T.CONF[x["source"]]])
    body = json.dumps(prev, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
    if hashlib.sha256(body.encode()).hexdigest() != c.T.EMPREINTE_PREVISIONS:
        bad.append("the frozen forecasts do not reproduce")
    note = "" if same_order else ("; the rows came back in another order: the result agrees within the tolerance "
                                  "(counts ±1, figures ±0.002 or 0.5 %), verdicts exact")
    what = "MDE, result and forecasts reproduce exactly" if same_order else "MDE and forecasts reproduce exactly"
    return not bad, "; ".join(bad) or f"{len(cells)} cells; {what}{note}{ref_note}"


# The reference competitor (v15 4, C3 on ranks only) reads the PUBLISHED model's national scores (r35_formation), which move
# whenever that model reads newer data: 13 December 2026, MonMaster 2026 moved the licences' scores and the reference's Spearman
# from 0.6803 / 0.5664 to 0.6885 / 0.588. This digest is the reference the result was computed on (reproduced on main's warehouse
# of 13 December 2026, 359 units): with it every figure reproduces; with another, every figure but the reference's correlation.
EMPREINTE_REFERENCE = "d5b39730dd93158795ae7f5b44cf730206bf553cbba81956673787bd1dda1ff3"


def empreinte_reference(links: dict) -> str:
    return hashlib.sha256(json.dumps(links, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def sans_reference(res: dict) -> dict:
    """The result without the reference's rank correlation (the only figure the published model's revision moves)."""
    out = json.loads(json.dumps(res))
    for a in out.get("annees") or []:
        (a.get("rangs") or {}).pop("spearman_reference", None)
    return out


# 300 InserSup units are published twice or more the same promotion and horizon (an establishment's « all » row, once per region:
# the v15 unit has no region, a gap of the frozen model that version 16 closes). The retrospective result depends on the order the
# warehouse returns them, which a rebuild may change (the merge with main on PR #203 did): this digest is the order of the day the
# result was computed (11 December 2026); with it the result must reproduce exactly, with another order within `within`'s tolerance.
ORDRE_AMBIGU = "6d130091b02674a4e449219388719131760d6405799f36c2102be983600324ad"


# 13 December 2026 (PR #214): a rebuild returned the same 85,041 cells with the InserJeunes rows in another order (the cells
# query has no ORDER BY) and the competitors' figures moved in the fourth decimal, the ambiguous InserSup rows unmoved. The
# exact reproduction therefore needs the WHOLE order of the warehouse the result reproduced on (12 December 2026, the same
# ambiguous order as 11 December); any other order is read within the tolerance, verdicts and flags exact.
ORDRE_COMPLET = "30bd734cbf7ca5531136069374314cacb3f11a12b3ac0bb6dea96fa1c95dd9a3"


def ordre_complet(cells: list) -> str:
    rows = [(x["source"], x["unite"], x["t"], x["h"], x["region"]) for x in cells]
    return hashlib.sha256(json.dumps(rows, ensure_ascii=False).encode()).hexdigest()


def ordre_ambigu(cells: list) -> str:
    import collections
    k = collections.Counter((x["source"], x["unite"], x["t"], x["h"]) for x in cells)
    rows = [(x["source"], x["unite"], x["t"], x["h"], x["region"], round(x["p"], 4), x["n"]) for x in cells
            if k[(x["source"], x["unite"], x["t"], x["h"])] > 1]
    return hashlib.sha256(json.dumps(rows, ensure_ascii=False).encode()).hexdigest()


def within(a, b, path: str = "") -> list:
    """Where a differs from b beyond the order tolerance: every key and string, flag and verdict exact; an integer ±1 (or 0.1 %),
    a number ±0.002 (or 0.5 %)."""
    if isinstance(a, dict) and isinstance(b, dict):
        if set(a) != set(b):
            return [(path, "keys")]
        return [g for k in a for g in within(a[k], b[k], f"{path}/{k}")]
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return [(path, "length")]
        return [g for i, (x, y) in enumerate(zip(a, b)) for g in within(x, y, f"{path}[{i}]")]
    if isinstance(a, bool) or isinstance(b, bool) or not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        return [] if a == b else [(path, a, b)]
    if isinstance(a, int) and isinstance(b, int):
        return [] if abs(a - b) <= max(1, 0.001 * abs(b)) else [(path, a, b)]
    return [] if abs(a - b) <= max(0.002, 0.005 * abs(b)) else [(path, a, b)]


MUTANTS = [  # (file, name, old, new, checks expected to catch it)
    ("t", "threshold 10 leavers", "SEUIL_SORTANTS = 20", "SEUIL_SORTANTS = 10", {"IT2", "IT3"}),
    ("t", "pooled promotions read", 'if not re.fullmatch(r"\\d{4}", str(promo or "")) or not etab:', "if not etab:", {"IT3"}),
    ("t", "whole establishment kept", "WHERE coalesce(id_paysage_actuel, id_paysage) <> 'all'\")", "\")", {"IT3"}),
    ("t", "non-salaried dropped", "\"p\": a + b, \"n\": n})", "\"p\": a, \"n\": n})", {"IT3"}),
    ("t", "cumul first year", "return int(m.group(2)) if m", "return int(m.group(1)) if m", {"IT3"}),
    ("t", "no year shock variance", "    return mu + dm + post[0], post[1] + model[\"sigma2\"] + s2t + dv",
     "    return mu + dm + post[0], post[1] + model[\"sigma2\"] + s2t", {"IT4"}),
    ("t", "sigma2 keeps sampling noise", "sigma2 = max(VAR_MIN, (within / wn if wn else 0.0) - float(s2v.mean()))",
     "sigma2 = max(VAR_MIN, (within / wn if wn else 0.0))", {"IT4"}),
    ("t", "no shrinkage", "P = 1.0 / tau2 + float(w.sum())", "P = 1e-9 + float(w.sum())", {"IT4"}),
    ("t", "crps without spread term", "    return a - 0.5 * b", "    return a", {"IT5"}),
    ("t", "year passes on C1 only", 'out["reussie"] = bool(out["C1"]["p5"] > 0 and out["C2"]["p5"] > 0)',
     'out["reussie"] = bool(out["C1"]["p5"] > 0)', {"IT5"}),
    ("t", "pool below 10", "if len(v) >= MIN_ERREURS else pooled", "if len(v) >= 10 else pooled", {"IT5"}),
    ("t", "errors of the target transition", "    prev = target - 1\n", "    prev = target\n", {"IT5"}),
    ("t", "MDE factor 1.645", "EDM_FACTEUR = 2.486", "EDM_FACTEUR = 1.645", {"IT2", "IT6"}),
    ("t", "seed 2028 retro", "GRAINE, GRAINE_CONF = 2027, 2028", "GRAINE, GRAINE_CONF = 2028, 2028", {"IT2", "IT6"}),
    ("mr", "verdict unchecked", '        if (v == "réussi") != (ok and not e["non_concluant"]):\n            raise ValueError("T4: verdict disagrees with the years")\n',
     "", {"IT7"}),
    ("mr", "exploratory hidden", "Il est <strong>exploratoire</strong> : ces promotions", "Il est <strong>publié</strong> : ces promotions",
     {"IT7"}),
    ("mr", "years unescaped", '            vis = esc(str(a["visees"]["insersup"]))', '            vis = str(a["visees"]["insersup"])', {"IT7"}),
    ("mr", "page not printed", "{t1r_html()}\n{t4_html()}", "{t1r_html()}", {"IT1"}),
    ("t", "NumPy at import", "np = _NumpyOnFirstUse()", "import numpy as np", {"IT1"}),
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


@check("IT9 mutation test: every seeded bug is caught")
def it9(c: Ctx):
    missed = []
    for key, name, old, new, expect in MUTANTS:
        if c.src[key].count(old) != 1:
            missed.append(f"{name}: anchor found {c.src[key].count(old)} times")
            continue
        res = run(False, {**c.src, key: c.src[key].replace(old, new)}, only=expect)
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
