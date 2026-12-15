"""Red team of the tension level per family (pre-registration v40; `robustesse_demande_offre.niveaux_tension`).

  TN1 the API file read by an OWN parser (csv rows, no shared code): the 2025 PERSPECTIVE values per ROME code equal the module's;
      a code twice is refused; the module refuses a default file whose digest is not the frozen one.
  TN2 the Dares workbook read by an OWN parser (header located by its labels in tables 1 and A): the published values equal the
      module's, 59 jobs on the real file.
  TN3 the line and the rank correlation re-derived by an OWN computation (closed-form OLS, ranks with ties averaged) on crafted
      data, one value checked by hand; a crafted set of three jobs gives the known line.
  TN4 crafted end to end (an in-memory warehouse): an OWN re-derivation of every family's raw value, count and level; a ROME code
      in two families counts in each; a family with no code is named, never given a level; an agreement under 0.5 or a β <= 0
      publishes no level.
  TN5 the stored file: its SHA-256 is `EMPREINTE_NIVEAU`, the module refuses another; it names pre-registration 40 with the
      registered digest and the API file's frozen digest.
  TN6 real data: the stored result equals an OWN re-derivation from the warehouse and the two files; every family without a level
      is a public-service family (P); every 341-level code's first five characters are its 228-level parent.
  TN7 the method page follows the stored figures (agreement, number of jobs, α, β, R², families with a level, each family without
      one named) and never says the level waits for the Dares file; a crafted unpublished result says no level is kept.
  TN9 v41: a family nobody measures gets the median and the standard deviation (n − 1) of the measured levels, confidence
      « faible », odd and even counts, nothing when v40 published no level; the page says it, the v41 digest is registered.
  TN8 mutation test: every seeded bug is caught.

Run: python scripts/redteam_tension_niveau.py [--real]
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import sys
import tempfile
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
SRC = {"do": ROOT / "suptracker" / "robustesse_demande_offre.py", "m": ROOT / "suptracker" / "methode_robustesse.py"}
CHECKS = []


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
        self.D = load("do", self.src["do"], "suptracker.robustesse_demande_offre_rt")
        msrc = self.src["m"].replace("from . import robustesse_demande_offre as DO\n",
                                     "import suptracker.robustesse_demande_offre_rt as DO\n")
        self.M = load("m", msrc, "suptracker.methode_robustesse_rt")


# ---- own computations -------------------------------------------------------------------------------------------------
def own_api(path: Path, annee: int = 2025) -> dict:
    out = {}
    with open(path, newline="", encoding="utf-8") as fh:
        rows = list(csv.reader(fh))
    head = rows[0]
    i = {k: head.index(k) for k in ("type_activite", "code", "annee", "composante", "valeur")}
    for r in rows[1:]:
        if r[i["type_activite"]] == "ROME" and r[i["composante"]] == "PERSPECTIVE" and r[i["annee"]] == str(annee):
            if r[i["valeur"]].strip():
                assert r[i["code"]] not in out, r[i["code"]]
                out[r[i["code"]]] = float(r[i["valeur"]])
    return out


def own_dares(path: Path) -> dict:
    from openpyxl import load_workbook
    wb = load_workbook(path, data_only=True)
    out = {}
    for sheet, kc, kv in (("Tableau 1", "FAP228", "Tension"), ("Tableau A", "Code FAP", "Tension (valeur)")):
        rows = [list(r) for r in wb[sheet].iter_rows(values_only=True)]
        h = next(n for n, r in enumerate(rows) if kc in [str(v).strip() for v in r if v is not None]
                 and kv in [str(v).strip() for v in r if v is not None])
        cells = [str(v).strip() if v is not None else "" for v in rows[h]]
        a, b = cells.index(kc), cells.index(kv)
        for r in rows[h + 1:]:
            if len(r) > max(a, b) and r[a] not in (None, "") and isinstance(r[b], (int, float)):
                out[str(r[a]).strip()] = float(r[b])
    return out


def own_ranks(v):
    srt = sorted(v)
    return [(srt.index(x) + len(srt) - srt[::-1].index(x) - 1) / 2 for x in v]


def own_line(x, y):
    n = len(x)
    sx, sy, sxx, sxy = sum(x), sum(y), sum(a * a for a in x), sum(a * b for a, b in zip(x, y))
    beta = (n * sxy - sx * sy) / (n * sxx - sx * sx)
    alpha = (sy - beta * sx) / n
    syy = sum(b * b for b in y)
    r = (n * sxy - sx * sy) / math.sqrt((n * sxx - sx * sx) * (n * syy - sy * sy))
    rx, ry = own_ranks(x), own_ranks(y)
    mrx, mry = sum(rx) / n, sum(ry) / n
    rho = (sum((a - mrx) * (b - mry) for a, b in zip(rx, ry))
           / math.sqrt(sum((a - mrx) ** 2 for a in rx) * sum((b - mry) ** 2 for b in ry)))
    return alpha, beta, r * r, rho


def own_levels(rome_fap09: list, rome_fap341: list, fams: list, api: dict, dares: dict) -> dict:
    """The whole v40 rule, written again without the module."""
    fam_of = {}
    for f in fams:
        for m in f["membres"]:
            fam_of[m] = f["code"]
    per_fam = {}
    for rome, fap in set(rome_fap09):
        f = fam_of.get((fap or "")[:3])
        if f:
            per_fam.setdefault(f, set()).add(rome)
    per_j = {}
    for rome, fap in set(rome_fap341):
        if fap:
            per_j.setdefault(fap[:5], set()).add(rome)
    xj = {j: sum(api[r] for r in rs if r in api) / sum(1 for r in rs if r in api)
          for j, rs in per_j.items() if any(r in api for r in rs)}
    common = sorted(set(xj) & set(dares))
    a, b, r2, rho = own_line([xj[j] for j in common], [dares[j] for j in common])
    ok = rho >= 0.5 and b > 0
    raw, cnt, none = {}, {}, []
    for f in fams:
        v = [api[r] for r in per_fam.get(f["code"], ()) if r in api]
        if v:
            raw[f["code"]], cnt[f["code"]] = sum(v) / len(v), len(v)
        else:
            none.append(f["code"])
    return {"alpha": a, "beta": b, "r2": r2, "rho": rho, "n": len(common), "ok": ok, "brut": raw, "n_codes": cnt,
            "sans": none, "niveau": {k: a + b * v for k, v in raw.items()} if ok else {}}


def close(a, b, tol=1e-9):
    return abs(a - b) <= tol * max(1.0, abs(a), abs(b))


def same(own: dict, res: dict) -> list:
    bad = []
    d = res["droite"]
    for k, kk in (("alpha", "alpha"), ("beta", "beta"), ("r2", "r2"), ("rho", "spearman")):
        if not close(own[k], d[kk]):
            bad.append(f"{kk} {d[kk]} vs {own[k]}")
    if own["n"] != d["n"] or own["ok"] != res["publie"] or own["sans"] != res["sans_code"]:
        bad.append(f"n/publie/sans {d['n']} {res['publie']} {res['sans_code']} vs {own['n']} {own['ok']} {own['sans']}")
    for key in ("brut", "niveau"):
        if set(own[key]) != set(res[key]) or any(not close(own[key][k], res[key][k]) for k in own[key]):
            bad.append(f"{key} differs")
    if own["n_codes"] != res["n_codes"]:
        bad.append("n_codes differs")
    return bad


# ---- crafted warehouse ------------------------------------------------------------------------------------------------
FAMS = [{"code": "A0Z", "membres": ("A0Z",)}, {"code": "B0Z+B1Z", "membres": ("B0Z", "B1Z")},
        {"code": "C0Z", "membres": ("C0Z",)}, {"code": "P0Z", "membres": ("P0Z",)}]
R09 = [("A1101", "A0Z40"), ("A1102", "A0Z41"), ("B1101", "B0Z20"), ("B1102", "B1Z40"), ("X1101", "B1Z41"),
       ("X1101", "C0Z20"), ("C1101", "C0Z21"), ("P1101", "P0Z60")]
R341 = [("A1101", "A0Z4001"), ("A1102", "A0Z4100"), ("B1101", "B0Z2002"), ("B1102", "B1Z4000"), ("X1101", "B1Z4101"),
        ("C1101", "C0Z2000"), ("C1101", "C0Z2101"), ("P1101", None)]
API = {"A1101": 0.10, "A1102": 0.14, "B1101": 0.20, "B1102": 0.06, "X1101": 0.30, "C1101": 0.02}
DARES = {"A0Z40": 1.1, "A0Z41": 1.6, "B0Z20": 2.4, "B1Z40": 0.5, "B1Z41": 3.9, "C0Z20": -0.2, "C0Z21": 0.1}


def crafted_con(r09=R09, r341=R341):
    import duckdb
    con = duckdb.connect()
    con.execute("CREATE SCHEMA core")
    con.execute("CREATE TABLE core.nomen_rome_fap2009 (rome VARCHAR, fap2009 VARCHAR)")
    con.execute("CREATE TABLE core.nomen_rome_fap2021 (rome VARCHAR, qualif VARCHAR, fap341 VARCHAR)")
    con.executemany("INSERT INTO core.nomen_rome_fap2009 VALUES (?, ?)", r09)
    con.executemany("INSERT INTO core.nomen_rome_fap2021 VALUES (?, 'x', ?)", r341)
    return con


@check("TN1 the API file read by an own parser; a code twice and another digest are refused")
def tn1(c: Ctx):
    bad = []
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "t.csv"
        head = "type_activite,code,libelle,annee,composante,libelle_composante,valeur,niveau,date_maj\n"
        body = ("ROME,A1101,a,2025,PERSPECTIVE,p,0.12,3,x\nROME,A1101,a,2024,PERSPECTIVE,p,0.5,3,x\n"
                "ROME,A1101,a,2025,DUR_EMPL,d,0.9,3,x\nROME,B1101,b,2025,PERSPECTIVE,p,,3,x\nFAP,A1101,a,2025,PERSPECTIVE,p,9,3,x\n"
                "ROME,C1101,c,2025,PERSPECTIVE,p,-0.03,1,x\n")
        p.write_text(head + body, encoding="utf-8")
        got, own = c.D.tension_api(p), own_api(p)
        if got != own or got != {"A1101": 0.12, "C1101": -0.03}:
            bad.append(f"crafted {got} vs {own}")
        p.write_text(head + body + "ROME,C1101,c,2025,PERSPECTIVE,p,0.2,1,x\n", encoding="utf-8")
        try:
            c.D.tension_api(p)
            bad.append("a code twice accepted")
        except c.D.DonneeManquante:
            pass
        real = c.D.TENSION_API
        if real.exists():
            if c.D.tension_api() != own_api(real):
                bad.append("real file differs from the own reading")
            p.write_text(head + body, encoding="utf-8")
            orig = c.D.TENSION_API
            c.D.TENSION_API = p
            try:
                c.D.tension_api()
                bad.append("a file with another digest accepted")
            except c.D.DonneeManquante:
                pass
            finally:
                c.D.TENSION_API = orig
    return not bad, f"{bad or 'crafted rows and the real file read alike; doubles and other digests refused'}"


@check("TN2 the Dares workbook read by an own parser (59 jobs)")
def tn2(c: Ctx):
    p = c.D.SOURCES / c.D.TENSIONS
    if not p.exists():
        return True, "skipped (workbook absent)"
    got, own = c.D.tension_dares(), own_dares(p)
    bad = [k for k in set(got) | set(own) if k not in got or k not in own or not close(got[k], own[k])]
    return not bad and len(own) == 59, f"{len(own)} jobs; differences {bad[:5]}"


@check("TN3 the line and the rank correlation re-derived (one value by hand)")
def tn3(c: Ctx):
    bad = []
    d = c.D.droite_dares({"a": 1.0, "b": 2.0, "c": 3.0}, {"a": 2.0, "b": 4.0, "c": 7.0})
    # by hand: x̄ = 2, ȳ = 13/3, β = Σ(x-x̄)(y-ȳ)/Σ(x-x̄)² = 5/2, α = 13/3 − 5 = −2/3, ranks identical: ρ = 1
    if not (close(d["beta"], 2.5) and close(d["alpha"], -2 / 3) and close(d["spearman"], 1.0)):
        bad.append(f"hand case {d}")
    x = [0.1, 0.3, 0.3, 0.2, 0.5, 0.05, 0.4]
    y = [1.0, 0.2, 2.0, 1.5, 3.0, -0.5, 2.0]
    d = c.D.droite_dares(dict(zip("abcdefg", x)), dict(zip("abcdefg", y)) | {"z": 9.0})
    a, b, r2, rho = own_line(x, y)
    for k, v in (("alpha", a), ("beta", b), ("r2", r2), ("spearman", rho)):
        if not close(d[k], v):
            bad.append(f"{k} {d[k]} vs {v}")
    if d["n"] != 7 or d["n_publies"] != 8 or d["absents"] != ["z"]:
        bad.append(f"counts {d['n']} {d['n_publies']} {d['absents']}")
    return not bad, f"{bad or 'hand case and tied ranks agree'}"


@check("TN4 crafted end to end: own re-derivation, a shared code, a family with no code, the threshold")
def tn4(c: Ctx):
    bad = []
    con = crafted_con()
    res = c.D.niveaux_tension(con, FAMS, api=API, dares=DARES)
    own = own_levels(R09, R341, FAMS, API, DARES)
    bad += same(own, res)
    if res["n_codes"].get("B0Z+B1Z") != 3 or res["n_codes"].get("C0Z") != 2:
        bad.append(f"X1101 must count in both families: {res['n_codes']}")
    if res["sans_code"] != ["P0Z"] or "P0Z" in res["niveau"]:
        bad.append(f"family without code: {res['sans_code']}")
    if not res["publie"]:
        bad.append("the crafted agreement should publish")
    flipped = {k: -v for k, v in DARES.items()}
    res2 = c.D.niveaux_tension(con, FAMS, api=API, dares=flipped)
    if res2["publie"] or res2["niveau"]:
        bad.append("a negative agreement published a level")
    bad += [f"flipped: {b}" for b in same(own_levels(R09, R341, FAMS, API, flipped), res2)]
    # ranks mostly reversed, one outlier pulling the slope up: β > 0 but a weak rank agreement (the threshold alone)
    weak = {"A0Z40": 3.0, "A0Z41": 2.0, "B0Z20": 1.0, "B1Z40": 4.0, "B1Z41": 100.0, "C0Z20": 5.0, "C0Z21": 5.0}
    own3 = own_levels(R09, R341, FAMS, API, weak)
    res3 = c.D.niveaux_tension(con, FAMS, api=API, dares=weak)
    if own3["rho"] >= 0.5 or own3["beta"] <= 0:
        bad.append(f"the weak case is not weak ({own3['rho']}, {own3['beta']})")
    if res3["publie"] or res3["niveau"]:
        bad.append(f"an agreement of {own3['rho']:.2f} published a level")
    orig = c.D.droite_dares
    c.D.droite_dares = lambda x, y: dict(orig(x, y), spearman=0.9, beta=-0.5)
    try:
        if c.D.niveaux_tension(con, FAMS, api=API, dares=DARES)["publie"]:
            bad.append("a negative slope published a level")
    finally:
        c.D.droite_dares = orig
    return not bad, f"{bad or 'levels, counts, shared code, missing family and both refusals agree'}"


@check("TN5 the stored file: frozen digest, pre-registration 40, the API file's digest")
def tn5(c: Ctx):
    p = c.D.NIVEAU
    if not p.exists():
        return False, "tension-niveau.json missing"
    bad = []
    body = p.read_bytes()
    if hashlib.sha256(body).hexdigest() != c.D.EMPREINTE_NIVEAU:
        bad.append("digest differs from EMPREINTE_NIVEAU")
    s = json.loads(body)
    reg = {v[0]: v[3] for v in c.M.PREENREGISTREMENT}
    if s["preenregistrement"] != {"version": "40", "empreinte": reg.get("40")}:
        bad.append(f"pre-registration {s['preenregistrement']}")
    v40 = ROOT / "docs" / "robustesse" / "preenregistrement-v40.md"
    if hashlib.sha256(v40.read_bytes()).hexdigest() != reg.get("40"):
        bad.append("v40 text differs from its registered digest")
    if s["source"]["empreinte"] != c.D.EMPREINTE_TENSION_API:
        bad.append("API digest")
    with tempfile.TemporaryDirectory() as d:
        q = Path(d) / "n.json"
        q.write_bytes(body.replace(b'"annee": 2025', b'"annee": 2024'))
        try:
            c.D.stored_niveau(q)
            bad.append("an altered file accepted")
        except ValueError:
            pass
    return not bad, f"{bad or 'digests and registration agree; an altered file is refused'}"


@check("TN6 real data: the stored result equals an own re-derivation; families without level are public service")
def tn6(c: Ctx):
    if not c.real:
        return True, "skipped (crafted mode)"
    import duckdb
    from suptracker import config
    con = duckdb.connect(str(config.DB_PATH), read_only=True)
    s = c.D.stored_niveau()
    fams = c.D.familles(con)
    own = own_levels(con.execute("SELECT DISTINCT rome, fap2009 FROM core.nomen_rome_fap2009").fetchall(),
                     con.execute("SELECT DISTINCT rome, fap341 FROM core.nomen_rome_fap2021").fetchall(),
                     fams, own_api(c.D.TENSION_API), own_dares(c.D.SOURCES / c.D.TENSIONS))
    bad = same(own, s)
    if [x for x in s["sans_code"] if not x.startswith("P")]:
        bad.append(f"non public families without level {s['sans_code']}")
    par = con.execute("SELECT fap341, fap228 FROM core.nomen_fap2021").fetchall()
    wrong = [a for a, b in par if a and b and a[:5] != b]
    if wrong:
        bad.append(f"341 codes whose prefix is not the parent: {wrong[:5]}")
    return not bad, f"{len(s['niveau'])} families, agreement {s['droite']['spearman']:.3f}; {bad or 'identical'}"


@check("TN7 the method page follows the stored figures")
def tn7(c: Ctx):
    s = c.D.stored_niveau()
    page = c.M.demande_offre_html()
    fr, nb = c.M.fr, c.M.nb
    d = s["droite"]
    need = [f"corrélation de rang de {fr(d['spearman'], 2)} sur {nb(d['n'])} métiers publiés", fr(d["alpha"], 3), fr(d["beta"], 2), fr(d["r2"], 2),
            f"{nb(len(s['niveau']))} familles ont un niveau", "pré-enregistrement 40"]
    miss = [n for n in need if n not in page]
    # the v40 card's own sentence names each family without a level (v42's concours table names them too: read the sentence only)
    sans = page.split("Sans mesure : ", 1)[1].split(". France", 1)[0] if "Sans mesure : " in page else ""
    miss += [f"({x}) not in the v40 sentence" for x in s["sans_code"] if f"({x})" not in sans]
    if "attend le fichier complet" in page:
        miss.append("still says the level waits for the Dares file")
    orig = c.D.stored_niveau
    c.D.stored_niveau = lambda path=None: dict(s, publie=False, niveau={})
    try:
        p2 = c.M.tension_niveau_html()
        if "aucun niveau n'est retenu" not in p2 or "Une droite" in p2 or "n'est pas retenu" not in c.M.tension_niveau_phrase():
            miss.append("an unpublished result is not said")
    finally:
        c.D.stored_niveau = orig
    return not miss, f"{miss or 'every figure and family on the page'}"


def own_fill(t: dict) -> dict:
    vals = sorted(t["niveau"].values()) if t["publie"] else []
    if len(vals) < 2:
        return {}
    n = len(vals)
    med = (vals[(n - 1) // 2] + vals[n // 2]) / 2
    sd = math.sqrt(sum((v - sum(vals) / n) ** 2 for v in vals) / (n - 1))
    return {c: (med, sd) for c in t["sans_code"]}


@check("TN9 v41: a family nobody measures gets the median and the spread of the measured ones, low confidence, said")
def tn9(c: Ctx):
    bad = []
    cases = [{"publie": True, "niveau": {"A": 1.0, "B": 3.0, "C": -2.0}, "sans_code": ["P"]},
             {"publie": True, "niveau": {"A": 1.0, "B": 3.0, "C": -2.0, "D": 0.5}, "sans_code": ["P", "Q"]},
             {"publie": False, "niveau": {}, "sans_code": ["P"]}]
    for t in cases:
        got, own = c.D.niveaux_complets(t), own_fill(t)
        imp = got["imputees"]
        if set(imp) != set(own) or any(not close(imp[k]["niveau"], own[k][0]) or not close(imp[k]["ecart_type"], own[k][1])
                                       or imp[k]["confiance"] != "faible" for k in own):
            bad.append(f"case {t}: {imp} vs {own}")
        if any(got["niveau"][k] != v for k, v in t["niveau"].items()):
            bad.append("a measured level was changed")
    s = c.D.stored_niveau()
    full = c.D.niveaux_complets()
    own = own_fill(s)
    if set(full["imputees"]) != set(s["sans_code"]) or len(full["niveau"]) != len(s["niveau"]) + len(s["sans_code"]):
        bad.append("real: imputed families")
    page = c.M.demande_offre_html()
    k = next(iter(own))
    for need in (f"médiane des familles mesurées ({c.M.fr(own[k][0], 2)})", f"({c.M.fr(own[k][1], 2)})", "pré-enregistrement 41",
                 "non mesurée"):
        if need not in page:
            bad.append(f"page lacks {need!r}")
    reg = {v[0]: v[3] for v in c.M.PREENREGISTREMENT}
    v41 = ROOT / "docs" / "robustesse" / "preenregistrement-v41.md"
    if hashlib.sha256(v41.read_bytes()).hexdigest() != reg.get("41"):
        bad.append("v41 text differs from its registered digest")
    return not bad, f"{bad or 'odd, even and unpublished cases, the real families and the page agree'}"


MUTANTS = [  # (key, name, old, new, checks expected to catch it)
    ("do", "another component read", 'r["composante"] == TENSION_COMPOSANTE', 'r["composante"] != "DUR_EMPL"', {"TN1"}),
    ("do", "a code twice kept", 'if r["code"] in out:\n                    raise', 'if False:\n                    raise', {"TN1"}),
    ("do", "digest not enforced", "if path is None and hashlib.sha256(p.read_bytes()).hexdigest() != EMPREINTE_TENSION_API:",
     "if False:", {"TN1"}),
    ("do", "ranks without ties averaged", "r[k] = (i + j) / 2", "r[k] = i", {"TN3"}),
    ("do", "slope over the wrong sum", "beta = sum((a - mx) * (b - my) for a, b in zip(x, y)) / sxx",
     "beta = sum((a - mx) * (b - my) for a, b in zip(x, y)) / (sxx + 1)", {"TN3", "TN4"}),
    ("do", "threshold ignored", 'publie = d["spearman"] >= TENSION_ACCORD_MIN and d["beta"] > 0', "publie = True", {"TN4"}),
    ("do", "beta sign ignored", 'publie = d["spearman"] >= TENSION_ACCORD_MIN and d["beta"] > 0',
     'publie = d["spearman"] >= TENSION_ACCORD_MIN', {"TN4"}),
    ("do", "341 level used instead of 228", "fap_rome[fap[:5]].add(rome)", "fap_rome[fap].add(rome)", {"TN4"}),
    ("do", "a family without code given zero", "sans.append(f[\"code\"])\n            continue",
     "sans.append(f[\"code\"])\n            v = [0.0]", {"TN4"}),
    ("do", "stored digest not checked", "if EMPREINTE_NIVEAU is None or hashlib.sha256(body).hexdigest() != EMPREINTE_NIVEAU:",
     "if EMPREINTE_NIVEAU is None:", {"TN5"}),
    ("m", "agreement typed", "corrélation de rang de \"\n              f\"{fr(d['spearman'], 2)}",
     "corrélation de rang de \"\n              f\"0,8", {"TN7"}),
    ("m", "families without level not named", 'sans = ", ".join(f"{esc(noms.get(c, c))} ({esc(c)})" for c in t["sans_code"])',
     'sans = "quelques familles"', {"TN7"}),
    ("do", "median of an even count taken high", "med = vals[k // 2] if k % 2 else (vals[k // 2 - 1] + vals[k // 2]) / 2",
     "med = vals[k // 2]", {"TN9"}),
    ("do", "spread over n", "et = math.sqrt(sum((v - moy) ** 2 for v in vals) / (k - 1))",
     "et = math.sqrt(sum((v - moy) ** 2 for v in vals) / k)", {"TN9"}),
    ("do", "filled although nothing was published", "mesures = dict(t[\"niveau\"]) if t[\"publie\"] else {}",
     "mesures = dict(t[\"niveau\"]) if t[\"publie\"] else {\"Z\": 0.0, \"Y\": 1.0}", {"TN9"}),
    ("do", "confidence not lowered", '"confiance": "faible"}', '"confiance": "normale"}', {"TN9"}),
    ("m", "median not said on the page", "v41 = (f\"la médiane des familles mesurées ({fr(c['mediane'], 2)}), avec pour incertitude",
     "v41 = (f\"une valeur ({fr(c['mediane'], 2)}), avec pour incertitude", {"TN9"}),
    ("m", "unpublished result shown as kept", '    if not t["publie"]:\n        return ("Le niveau de tension lu',
     '    if False:\n        return ("Le niveau de tension lu', {"TN7"}),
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


@check("TN8 mutation test: every seeded bug is caught")
def tn8(c: Ctx):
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
