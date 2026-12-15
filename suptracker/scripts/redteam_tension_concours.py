"""Red team of the public-service families' tension read in the DGAFP concours (pre-registration v42; `robustesse_concours`).

  TC1 frozen: v42's text has its registered digest and states the module's numbers (45 / 40 / 15 %, 10 posts, three sessions,
      8 families, 0.5); the DGAFP zip, the corps table and the result have their frozen digests and another file is refused.
  TC2 the table: re-read from the owner's validated workbook by an OWN reader (« Oui » keeps the proposed family, « Non » takes the
      first FAP code of the comment); every non-set-aside row names a reader; the repère families all have a v40 level; the
      four measured families are P0Z, P1Z, P2Z, P4Z.
  TC3 crafted readers: a figure by corps read by its header labels (the TOTAL sub-column), a label read twice gives no figure, a
      series block found despite a footnote star, the H and F rows skipped, the last three published years, a series with no posts
      row takes its admits (no unfilled share), « - » and « nd » are no value.
  TC4 crafted computation: an OWN re-derivation of the components (session means), the centred-reduced index (n − 1, weights
      brought back to 1), the posts-weighted family index, the OLS line, the rank correlation with ties averaged and the residual
      deviation (n − 2); under 10 posts or no présent = set aside; under 8 families, an agreement under 0.5 or β <= 0 = nothing
      published; one concours = « faible ».
  TC5 real data: an OWN reading of the zip (columns found from the « Total » sub-header) and an OWN computation equal the stored
      result within 1e-9; no concours set aside; the four families have a level.
  TC6 the method page follows the stored figures (agreement, families, R², spread, each level and confidence, what is not
      covered); the v41 neutral value is said replaced, never still applied to a family v42 measures; sentences <= 30 words.
  TC7 mutation test: every seeded bug is caught.

Run: python scripts/redteam_tension_concours.py [--real]
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import re
import sys
import tempfile
import types
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
SRC = {"rc": ROOT / "suptracker" / "robustesse_concours.py", "m": ROOT / "suptracker" / "methode_robustesse.py"}
V42 = ROOT / "docs" / "robustesse" / "preenregistrement-v42.md"
VALIDEE = ROOT / "docs" / "robustesse" / "table-concours-familles-validee.xlsx"
CHECKS = []
TOL = 1e-9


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
        self.C = load("rc", self.src["rc"], "suptracker.robustesse_concours_rt")
        msrc = self.src["m"].replace("from . import robustesse_concours as RCO\n", "import suptracker.robustesse_concours_rt as RCO\n")
        self.M = load("m", msrc, "suptracker.methode_robustesse_rt42")


def close(a, b, tol=TOL):
    return a is None and b is None or (a is not None and b is not None and abs(a - b) <= tol * max(1.0, abs(b)))


# ---- own computations -------------------------------------------------------------------------------------------------
W = {"rarete": 0.45, "non_pourvus": 0.40, "absenteisme": 0.15}


def own_comps(sess: list[dict]) -> dict | None:
    if not sess:
        return None
    po = sum(s["postes"] for s in sess) / len(sess)
    if po < 10 or any((s["presents"] or 0) <= 0 for s in sess):
        return None
    out = {"postes": po}
    out["rarete"] = sum(math.log(s["postes"] / s["presents"]) for s in sess) / len(sess)
    d = [max(0.0, (s["postes"] - s["admis"]) / s["postes"]) for s in sess if s.get("admis") is not None]
    out["non_pourvus"] = sum(d) / len(d) if len(d) == len(sess) else None
    a = [(s["inscrits"] - s["presents"]) / s["inscrits"] for s in sess if s.get("inscrits")]
    out["absenteisme"] = sum(a) / len(a) if len(a) == len(sess) else None
    return out


def own_index(comps: dict) -> dict:
    st = {}
    for k in W:
        v = [c[k] for c in comps.values() if c[k] is not None]
        m = sum(v) / len(v)
        st[k] = (m, (sum((x - m) ** 2 for x in v) / (len(v) - 1)) ** 0.5)
    out = {}
    for n, c in comps.items():
        ks = [k for k in W if c[k] is not None]
        out[n] = sum(W[k] * (c[k] - st[k][0]) / st[k][1] for k in ks) / sum(W[k] for k in ks)
    return out


def own_ranks(v):
    s = sorted(v)
    return [sum(i for i, x in enumerate(s) if x == y) / s.count(y) for y in v]


def own_corr(x, y):
    n = len(x)
    mx, my = sum(x) / n, sum(y) / n
    return sum((a - mx) * (b - my) for a, b in zip(x, y)) / math.sqrt(sum((a - mx) ** 2 for a in x) * sum((b - my) ** 2 for b in y))


def own_all(table: list[dict], sessions: dict, niveaux: dict) -> dict:
    """sessions: {n: [session, ...]} for every non-set-aside row."""
    comps = {n: c for n, c in ((n, own_comps(s)) for n, s in sessions.items()) if c}
    idx = own_index(comps)
    fam = {}
    for l in table:
        if l["n"] in idx:
            f = fam.setdefault(l["famille"], {"role": l["role"], "w": 0.0, "s": 0.0, "k": 0})
            f["w"] += comps[l["n"]]["postes"]
            f["s"] += comps[l["n"]]["postes"] * idx[l["n"]]
            f["k"] += 1
    x = {f: v["s"] / v["w"] for f, v in fam.items()}
    rep = sorted(f for f, v in fam.items() if v["role"] == "repère" and f in niveaux)
    xs, ys = [x[f] for f in rep], [niveaux[f] for f in rep]
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    b = sum((a - mx) * (c - my) for a, c in zip(xs, ys)) / sum((a - mx) ** 2 for a in xs)
    a0 = my - b * mx
    res = [c - a0 - b * a for a, c in zip(xs, ys)]
    sd = math.sqrt(sum(r * r for r in res) / (len(rep) - 2))
    rho = own_corr(own_ranks(xs), own_ranks(ys))
    ok = len(rep) >= 8 and rho >= 0.5 and b > 0
    nv = {f: {"niveau": a0 + b * x[f], "ecart_type": sd, "confiance": "faible" if fam[f]["k"] == 1 else "réduite"}
          for f in ("P0Z", "P1Z", "P2Z", "P4Z") if ok and f in fam and fam[f]["role"] == "mesurée"}
    return {"comps": comps, "idx": idx, "x": x, "alpha": a0, "beta": b, "rho": rho, "sd": sd, "publie": ok, "niveaux": nv, "n": len(rep)}


def own_corps(rows: list) -> dict:
    """An own reading of a figure by corps: the header names, then the « Total » sub-header gives each count's column."""
    hi = next(i for i, r in enumerate(rows) if any(isinstance(v, str) and v.strip().startswith("Postes offerts") for v in r))
    head, sub = rows[hi], rows[hi + 1]
    totals = [i for i, v in enumerate(sub) if isinstance(v, str) and v.strip() == "Total"]
    col = {}
    for i, v in enumerate(head):
        t = v.strip() if isinstance(v, str) else ""
        if t.startswith("Postes offerts"):
            col["postes"] = i
        elif t in ("Inscrits", "Présents", "Admis"):
            col[{"Inscrits": "inscrits", "Présents": "presents", "Admis": "admis"}[t]] = min(j for j in totals if j > i)
    seen, out = set(), {}
    for r in rows[hi + 2:]:
        lab = " ".join(r[0].split()) if isinstance(r[0], str) else ""
        if not lab or not isinstance(r[col["postes"]], (int, float)):
            continue
        if lab in seen:
            out[lab] = None
            continue
        seen.add(lab)
        out[lab] = {k: (float(r[c]) if isinstance(r[c], (int, float)) else None) for k, c in col.items()}
    return out


def own_serie(rows: list, bloc: str) -> list[dict]:
    yr = next(r for r in rows if sum(1 for v in r[1:] if (isinstance(v, int) and 1990 < v < 2100)
                                     or (isinstance(v, str) and re.match(r"\d{4}", v))) >= 5)
    years = {i: int(str(v)[:4]) for i, v in enumerate(yr) if i and v is not None and re.match(r"\d{4}", str(v))}
    start = next(i for i, r in enumerate(rows) if isinstance(r[0], str) and r[0].strip().rstrip("*").strip() == bloc
                 and all(not isinstance(v, (int, float)) for v in r[1:]))
    got = {}
    for r in rows[start + 1:]:
        name = r[0].strip() if isinstance(r[0], str) else ""
        if name and all(v is None or (isinstance(v, str) and v.strip() == "") for v in r[1:]):
            break
        key = {"Inscrits": "inscrits", "Présents": "presents", "Admis": "admis"}.get(name)
        if name.startswith("Postes"):
            key = "postes"
        if key and key not in got:
            got[key] = {y: (float(r[i]) if i < len(r) and isinstance(r[i], (int, float)) else None) for i, y in years.items()}
    no_posts = "postes" not in got or all(v is None for v in got["postes"].values())
    out = []
    for y in sorted(set(years.values())):
        p = got["admis"][y] if no_posts else got["postes"][y]
        pr = got["presents"][y]
        if pr and pr > 0 and p and p > 0:
            out.append({"annee": y, "postes": p, "presents": pr, "inscrits": got.get("inscrits", {}).get(y),
                        "admis": None if no_posts else got["admis"][y]})
    return out[-3:]


def own_sessions(table: list[dict], zpath: Path) -> dict:
    import openpyxl
    z = zipfile.ZipFile(zpath)
    wb = lambda n: openpyxl.load_workbook(io.BytesIO(z.read(n)), read_only=True, data_only=True)
    fpt = wb("RA2026_Recrutements_externes_donnees_comp_FPT.xlsx")
    ser = wb("RA2026_Recrutements_externes_donnees_comp_indicateurs_pour_certains_concours.xlsx")
    corps = {"fpt4": own_corps([list(r) for r in fpt["Figure 4"].iter_rows(values_only=True)]),
             "vdp7": own_corps([list(r) for r in fpt["Figure 7"].iter_rows(values_only=True)])}
    out = {}
    for l in table:
        if l["role"] == "écarté":
            continue
        if l["lecteur"] == "serie":
            out[l["n"]] = own_serie([list(r) for r in ser[l["figure"]].iter_rows(values_only=True)], l["cle"])
        else:
            v = corps[l["lecteur"]].get(l["cle"])
            out[l["n"]] = [v] if v else []
    return out


# ---- crafted material -------------------------------------------------------------------------------------------------
def corps_rows(lines: list[tuple]) -> list[tuple]:
    """A figure by corps laid out like figure 4: label, posts, inscrits H F T, présents H F T, admissibles H F T, admis H F T."""
    rows = [("Figure 4 : test",) + (None,) * 14, (None,) * 15,
            (None, "Postes offerts ", "Inscrits", None, None, "Présents", None, None, "Admissibles", None, None, "Admis", None, None, None),
            (None, None, "H", "F", "Total", "H", "F", "Total", "H", "F", "Total", "H", "F", "Total", "% femmes ")]
    for lab, po, ins, pr, adm in lines:
        rows.append((lab, po, 1, 1, ins, 1, 1, pr, 9, 9, 999, 1, 1, adm, 50))
    return rows


def serie_rows(bloc_name: str, years: list, postes: list | None, ins: list | None, pres: list, adm: list) -> list[tuple]:
    rows = [("Figure 9 : test",) + (None,) * len(years), (None,) + tuple(years), (bloc_name,) + (None,) * len(years)]
    if postes is not None:
        rows.append(("Postes ouverts",) + tuple(postes))
    if ins is not None:
        rows.append(("Inscrits",) + tuple(ins))
    rows += [("Présents",) + tuple(pres), ("H",) + tuple(1 for _ in years), ("Admissibles",) + tuple(999 for _ in years),
             ("Admis",) + tuple(adm), ("Sélectivité",) + tuple(1.0 for _ in years),
             ("Troisième concours",) + (None,) * len(years), ("Postes ouverts",) + tuple(7 for _ in years)]
    return rows


# ---- checks -----------------------------------------------------------------------------------------------------------
@check("TC1 frozen: v42 registered and states the numbers; zip, table and result digests enforced")
def tc1(c: Ctx):
    bad = []
    reg = {v[0]: v[3] for v in c.M.PREENREGISTREMENT}
    txt = V42.read_text(encoding="utf-8")
    if hashlib.sha256(V42.read_bytes()).hexdigest() != reg.get("42"):
        bad.append("v42 digest not registered")
    for need in ("45 %", "40 %", "15 %", "moins de 10 postes", "trois dernières années", "au moins 8 familles", "d'au moins 0,5",
                 "β strictement positif", "pondérée par leurs postes", "n − 2", "n − 1", "« faible » quand la famille ne repose que sur un seul concours"):
        if need not in txt:
            bad.append(f"v42 lacks {need!r}")
    C = c.C
    if (C.POIDS != {"rarete": 0.45, "non_pourvus": 0.40, "absenteisme": 0.15} or C.POSTES_MIN != 10 or C.SESSIONS_SERIE != 3
            or C.FAMILLES_MIN != 8 or C.ACCORD_MIN != 0.5 or set(C.MESUREES) != {"P0Z", "P1Z", "P2Z", "P4Z"}):
        bad.append("module constants differ from v42")
    for p, h in ((C.SOURCE, C.EMPREINTE_SOURCE), (C.TABLE, C.EMPREINTE_TABLE), (C.RESULTAT, C.EMPREINTE_RESULTAT)):
        if hashlib.sha256(p.read_bytes()).hexdigest() != h:
            bad.append(f"{p.name}: digest")
    with tempfile.TemporaryDirectory() as d:
        t = Path(d) / "t.csv"
        t.write_text(C.TABLE.read_text(encoding="utf-8").replace("P2Z", "P1Z", 1), encoding="utf-8")
        try:
            C.table(t)
            bad.append("another table accepted")
        except ValueError:
            pass
        r = Path(d) / "r.json"
        r.write_text(C.RESULTAT.read_text(encoding="utf-8") + " ", encoding="utf-8")
        try:
            C.stored(r)
            bad.append("another result accepted")
        except ValueError:
            pass
        try:
            C.lire_source(r, empreinte=C.EMPREINTE_SOURCE)
            bad.append("another zip accepted")
        except ValueError:
            pass
    return not bad, f"{bad or 'frozen text, constants and three digests agree'}"


@check("TC2 the table re-read from the owner's workbook; readers named; repère families measured by v40")
def tc2(c: Ctx):
    import openpyxl
    bad = []
    wb = openpyxl.load_workbook(VALIDEE, data_only=True)
    rows = [r for r in wb.worksheets[0].iter_rows(min_row=2, values_only=True) if r[0] is not None]
    t = {l["n"]: l for l in c.C.table()}
    if len(rows) != len(t) or len(rows) != 62:
        bad.append(f"{len(rows)} workbook rows vs {len(t)} table rows")
    for r in rows:
        n, ok, com = int(r[0]), str(r[11]).strip(), str(r[12] or "")
        want = r[7] or ""
        if ok == "Non":
            m = re.match(r"\s*([A-Z]\d[A-Z])\b", com)
            want = m.group(1) if m else None
        role = str(r[9]).split(" ")[0]
        l = t.get(n)
        if not l or l["famille"] != want or l["role"] != role or l["corps"] != r[1]:
            bad.append(f"row {n}: {l and (l['famille'], l['role'])} vs {(want, role)}")
        if l and role != "écarté" and l["lecteur"] not in ("fpt4", "vdp7", "serie"):
            bad.append(f"row {n}: no reader")
    meas = {l["famille"] for l in t.values() if l["role"] == "mesurée"}
    if meas != {"P0Z", "P1Z", "P2Z", "P4Z"}:
        bad.append(f"measured families {meas}")
    from suptracker import robustesse_demande_offre as D
    lv = D.stored_niveau()["niveau"]
    miss = sorted({l["famille"] for l in t.values() if l["role"] == "repère"} - set(lv))
    if miss:
        bad.append(f"repère families without a v40 level {miss}")
    return not bad, f"{bad or '62 rows agree with the owner workbook (7 corrections), 15 repère families measured'}"


@check("TC3 crafted readers: header labels, total column, a label twice, a starred block, last three years, admits as posts")
def tc3(c: Ctx):
    C, bad = c.C, []
    rows = corps_rows([("Alpha", 20, 100, 60, 18), ("Beta ", 30, 50, 40, 30), ("Twice", 10, 5, 5, 5), ("Twice", 11, 5, 5, 5),
                       ("Sans", "-", 5, 5, 5)])
    got = C.lire_figure_corps(rows)
    if got.get("Alpha") != {"postes": 20.0, "inscrits": 100.0, "presents": 60.0, "admis": 18.0}:
        bad.append(f"Alpha {got.get('Alpha')}")
    if got.get("Beta") is None or got["Beta"]["admis"] != 30.0:
        bad.append("trailing space in a label")
    if got.get("Twice", "absent") is not None:
        bad.append("a label read twice kept")
    if "Sans" in got:
        bad.append("a row without posts read")
    if got != own_corps([list(r) for r in rows]):
        bad.append("the module and the own reader disagree")
    sr = serie_rows("Concours externe*", [2020, 2021, "2022(1)", 2023, 2024, 2025], [10, 11, 12, "-", 14, "nd"],
                    [100, 110, 120, 130, 140, 150], [50, 55, 60, 65, 70, 75], [9, 10, 11, 12, 13, 14])
    s = C.sessions_serie(C.lire_serie(sr, "Concours externe"))
    if [x["annee"] for x in s] != [2021, 2022, 2024] or s[-1]["postes"] != 14.0 or s[0]["admis"] != 10.0:
        bad.append(f"series sessions {s}")
    keep = lambda v: [{k: x[k] for k in ("annee", "postes", "presents", "inscrits", "admis")} for x in v]
    if keep(s) != keep(own_serie([list(r) for r in sr], "Concours externe")):
        bad.append("series: module and own reader disagree")
    sr2 = serie_rows("Concours externe ", [2019, 2020, 2021, 2022, 2023], None, [100] * 5, [40] * 5, [8, 9, 10, 11, 12])
    s2 = C.sessions_serie(C.lire_serie(sr2, "Concours externe"))
    if [x["postes"] for x in s2] != [10.0, 11.0, 12.0] or any(x["admis"] is not None for x in s2):
        bad.append(f"no posts row: {s2}")
    if C.composantes(s2)["non_pourvus"] is not None:
        bad.append("an unfilled share computed without posts")
    try:
        C.lire_serie(sr2, "Externe")
        bad.append("a missing block read")
    except C.DonneeManquante:
        pass
    return not bad, f"{bad or 'labels, totals, duplicates, stars, years and admits-as-posts read as frozen'}"


def crafted_case(nrep: int = 9, flip: bool = False, flat: bool = False):
    import random
    rnd = random.Random(42)
    table, sess, niv = [], {}, {}
    n = 0
    for k in range(nrep):
        f = f"R{k}Z"
        niv[f] = (-1 if flip else 1) * (0.2 * min(k, 7)) + (0.5 if flat and k % 2 else 0.0)    # R7Z and R8Z tie
        for j in range(2):
            n += 1
            table.append({"n": n, "corps": f"c{n}", "role": "repère", "famille": f})
            po = 20 + 5 * j + k
            sess[n] = [{"postes": po, "inscrits": po * (3 + rnd.random()), "presents": po * (2.5 - 0.15 * k + 0.1 * j),
                        "admis": po * (1 - 0.05 * k)}]
            if k == 1 and j == 0:               # no inscrits: no absentéisme, the other weights brought back to 1
                sess[n][0]["inscrits"] = None
            if k == 2 and j == 1:               # three sessions, one without inscrits: no absentéisme at all
                sess[n] = [dict(sess[n][0], annee=a) for a in (2023, 2024, 2025)]
                sess[n][1]["inscrits"] = None
    for f, m in (("P0Z", 1), ("P2Z", 3)):
        for j in range(m):
            n += 1
            table.append({"n": n, "corps": f"c{n}", "role": "mesurée", "famille": f})
            sess[n] = [{"postes": 30 + 10 * j, "inscrits": 200, "presents": 90 + j, "admis": 28}]
    n += 1
    table.append({"n": n, "corps": "small", "role": "mesurée", "famille": "P4Z"})
    sess[n] = [{"postes": 9, "inscrits": 30, "presents": 20, "admis": 9}]
    n += 1
    table.append({"n": n, "corps": "none", "role": "mesurée", "famille": "P1Z"})
    sess[n] = [{"postes": 40, "inscrits": 30, "presents": 0, "admis": 0}]
    return table, sess, niv


@check("TC4 crafted computation: own re-derivation, set-aside rules, the gate, one concours = faible")
def tc4(c: Ctx):
    C, bad = c.C, []
    for case in ({}, {"nrep": 7}, {"flip": True}, {"nrep": 9, "flat": True}):
        table, sess, niv = crafted_case(**case)
        comps = {n: C.composantes(s) for n, s in sess.items()}
        comps = {n: v for n, v in comps.items() if v}
        if set(comps) != {n for n, s in sess.items() if own_comps(s)}:
            bad.append(f"{case}: retained concours")
            continue
        idx = C.indices(comps)
        fams = C.familles(table, comps, idx)
        cal = C.calage(fams, niv)
        own = own_all(table, sess, niv)
        for n in comps:
            for k in W:
                if not close(comps[n][k], own["comps"][n][k]):
                    bad.append(f"{case} {n} {k}")
            if not close(idx[n], own["idx"][n]):
                bad.append(f"{case} index {n}")
        for f, x in own["x"].items():
            if not close(fams[f]["indice"], x):
                bad.append(f"{case} family {f}")
        if cal["publie"] != own["publie"] or not close(cal["spearman"], own["rho"]) or not close(cal["beta"], own["beta"]):
            bad.append(f"{case} gate {cal['publie']} {cal['spearman']} vs {own['publie']} {own['rho']}")
        if set(cal["niveaux"]) != set(own["niveaux"]) or any(
                not close(cal["niveaux"][f]["niveau"], v["niveau"]) or not close(cal["niveaux"][f]["ecart_type"], v["ecart_type"])
                or cal["niveaux"][f]["confiance"] != v["confiance"] for f, v in own["niveaux"].items()):
            bad.append(f"{case} levels {cal['niveaux']} vs {own['niveaux']}")
    # a rank agreement >= 0.5 with a negative slope (one far point): nothing published
    xs = list(range(1, 12)) + [100.0]
    ys = [float(v) for v in range(1, 12)] + [-1000.0]
    fams = {f"F{i}": {"role": "repère", "indice": x, "postes": 10, "concours": [i]} for i, x in enumerate(xs)}
    fams["P2Z"] = {"role": "mesurée", "indice": 1.0, "postes": 10, "concours": [99, 98]}
    cal = C.calage(fams, {f"F{i}": y for i, y in enumerate(ys)})
    if own_corr(own_ranks(xs), own_ranks(ys)) < 0.5 or cal["beta"] >= 0 or cal["publie"] or cal["niveaux"]:
        bad.append(f"negative slope case published {cal['publie']} rho {cal['spearman']}")
    t, s, n = crafted_case()
    o = own_all(t, s, n)
    if not o["publie"] or o["niveaux"]["P0Z"]["confiance"] != "faible" or o["niveaux"]["P2Z"]["confiance"] != "réduite":
        bad.append("own case: expected a publication with P0Z faible, P2Z réduite")
    if "P4Z" in o["niveaux"] or "P1Z" in o["niveaux"]:
        bad.append("own case: a set-aside family got a level")
    if own_all(*crafted_case(nrep=7))["publie"] or own_all(*crafted_case(flip=True))["publie"]:
        bad.append("own case: the gate let through 7 families or β < 0")
    # one value by hand: rareté of 20 posts and 60 présents = ln 3, unfilled share of 18 admits = 0.1, absentéisme 0.4
    h = C.composantes([{"postes": 20, "inscrits": 100, "presents": 60, "admis": 18}])
    if not (close(h["rarete"], -math.log(3)) and close(h["non_pourvus"], 0.1) and close(h["absenteisme"], 0.4)):
        bad.append(f"hand case {h}")
    try:
        C.familles([{"n": 1, "role": "repère", "famille": "X"}, {"n": 2, "role": "mesurée", "famille": "X"}],
                   {1: {"postes": 10}, 2: {"postes": 10}}, {1: 0.0, 2: 1.0})
        bad.append("two roles in one family accepted")
    except ValueError:
        pass
    return not bad, f"{bad or 'four crafted worlds re-derived; set-aside, gate and confidence rules hold'}"


@check("TC5 real data: an own reading of the zip and an own computation equal the stored result")
def tc5(c: Ctx):
    from suptracker import robustesse_demande_offre as D
    bad = []
    r = c.C.stored()
    table = c.C.table()
    sess = own_sessions(table, c.C.SOURCE)
    o = own_all(table, sess, D.stored_niveau()["niveau"])
    if set(map(int, r["concours"])) != set(o["comps"]) or r["ecartes"]:
        bad.append(f"retained {len(r['concours'])} vs {len(o['comps'])}; set aside {r['ecartes']}")
    for n, v in r["concours"].items():
        oc = o["comps"].get(int(n))
        if not oc or any(not close(v[k], oc[k]) for k in ("postes", *W)) or not close(v["indice"], o["idx"][int(n)]):
            bad.append(f"concours {n}")
    cal = r["calage"]
    if not (close(cal["alpha"], o["alpha"]) and close(cal["beta"], o["beta"]) and close(cal["spearman"], o["rho"])
            and close(cal["ecart_type"], o["sd"]) and cal["publie"] == o["publie"] and cal["n"] == o["n"]):
        bad.append("line or gate")
    live = c.C.calage(c.C.familles(table, {int(k): v for k, v in r["concours"].items()},
                                   {int(k): v["indice"] for k, v in r["concours"].items()}), D.stored_niveau()["niveau"])
    redo = c.C.calcule(table, c.C.lire_source(), D.stored_niveau()["niveau"])
    if any(not close(redo["concours"][k]["indice"], o["idx"][int(k)]) for k in redo["concours"]) or \
            not close(redo["calage"]["beta"], o["beta"]) or not close(live["beta"], o["beta"]):
        bad.append("the module's computation on the real zip differs from the own one")
    if set(cal["niveaux"]) != set(o["niveaux"]) or any(not close(cal["niveaux"][f]["niveau"], v["niveau"])
                                                       or cal["niveaux"][f]["confiance"] != v["confiance"]
                                                       for f, v in o["niveaux"].items()):
        bad.append("levels")
    if r["calage"]["publie"] and set(cal["niveaux"]) != {"P0Z", "P1Z", "P2Z", "P4Z"}:
        bad.append(f"families with a level {sorted(cal['niveaux'])}")
    if r["preenregistrement"]["empreinte"] != {v[0]: v[3] for v in c.M.PREENREGISTREMENT}.get("42"):
        bad.append("the result names another v42")
    ok = f"{len(r['concours'])} concours re-derived, agreement {cal['spearman']:.3f} on {cal['n']} families"
    return not bad, f"{bad or ok}"


def sentences(html: str) -> list[str]:
    t = re.sub(r"<[^>]+>", " ", html)
    t = re.sub(r"\s+", " ", t)
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-ZÉÈÀÇ])", t) if s.strip()]


@check("TC6 the method page follows the stored figures; v41's neutral value said replaced; short sentences")
def tc6(c: Ctx):
    bad = []
    r = c.C.stored()
    cal = r["calage"]
    M = c.M
    page = M.imputees_html()
    plain = " ".join(sentences(page))
    for need in (f"corrélation de rang de {M.fr(cal['spearman'], 2)}", f"R² {M.fr(cal['r2'], 2)}", f"{M.fr(cal['ecart_type'], 2)}",
                 f"Des concours de {cal['n']} familles", "la remplace", "pondérée par leurs postes", "45 %", "40 %", "15 %",
                 "la police nationale"):
        if need not in plain:
            bad.append(f"page lacks {need!r}")
    for f, v in cal["niveaux"].items():
        row = re.search(rf'\({f}\)</th><td data-label="Niveau">([^<]+)</td><td data-label="Concours">(\d+)</td>'
                        rf'<td data-label="Confiance">([^<]+)</td>', page)
        if not row or row.group(1) != M.fr(v["niveau"], 2) or int(row.group(2)) != len(r["familles"][f]["concours"]) \
                or row.group(3) != v["confiance"]:
            bad.append(f"row {f}")
    if cal["publie"] and "C'est encore le cas" in page:
        bad.append("a family v42 measures still said neutral")
    long = [s for s in sentences(re.sub(r"<table.*?</table>", " ", page, flags=re.S)) if len(s.split()) > 30]
    if long:
        bad.append(f"sentences over 30 words {long[:2]}")
    if "tension-concours" not in M.demande_offre_html() and "concours" not in M.demande_offre_html():
        bad.append("the section is not on the method page")
    return not bad, f"{bad or 'figures, levels, confidence, coverage and wording follow the stored result'}"


MUTANTS = [  # (key, name, old, new, checks expected to catch it)
    ("rc", "weights swapped", 'POIDS = {"rarete": 0.45, "non_pourvus": 0.40, "absenteisme": 0.15}',
     'POIDS = {"rarete": 0.40, "non_pourvus": 0.45, "absenteisme": 0.15}', {"TC1", "TC4"}),
    ("rc", "posts threshold lowered", "POSTES_MIN = 10", "POSTES_MIN = 1", {"TC1", "TC4"}),
    ("rc", "gate on 5 families", "FAMILLES_MIN = 8", "FAMILLES_MIN = 5", {"TC1", "TC4"}),
    ("rc", "beta sign ignored", "publie = len(rep) >= FAMILLES_MIN and rho >= ACCORD_MIN and beta > 0",
     "publie = len(rep) >= FAMILLES_MIN and rho >= ACCORD_MIN", {"TC4"}),
    ("rc", "family mean not weighted", 'a["num"] += comps[n]["postes"] * idx[n]\n        a["postes"] += comps[n]["postes"]',
     'a["num"] += idx[n]\n        a["postes"] += 1', {"TC4", "TC5"}),
    ("rc", "spread over n − 1", "et = math.sqrt(ssr / (len(rep) - 2))", "et = math.sqrt(ssr / (len(rep) - 1))", {"TC4", "TC5"}),
    ("rc", "z-scores over n", "s = math.sqrt(sum((x - m) ** 2 for x in v) / (len(v) - 1))",
     "s = math.sqrt(sum((x - m) ** 2 for x in v) / len(v))", {"TC4", "TC5"}),
    ("rc", "weights not renormalised", "        out[n] = num / den", "        out[n] = num", {"TC4", "TC5"}),
    ("rc", "ranks without ties averaged", "r[k] = (i + j) / 2", "r[k] = i", {"TC4"}),
    ("rc", "first three sessions", "    return bons[-n:]", "    return bons[:n]", {"TC3", "TC5"}),
    ("rc", "footnote star not ignored", '_txt(r[0]).rstrip("*").strip() == bloc', "_txt(r[0]) == bloc", {"TC3", "TC5"}),
    ("rc", "admissibles read as admits", "    ca = adm[0] + 2", "    ca = adm[0] - 1", {"TC3", "TC5"}),
    ("rc", "a label twice kept", "            out[lab] = None                     # a label read twice: no figure\n            continue",
     "            continue", {"TC3"}),
    ("rc", "unfilled share from admits as posts", '"admis": None if sans_postes else v["admis"]', '"admis": v["admis"]', {"TC3", "TC5"}),
    ("rc", "a component kept when one session lacks it", "moy = lambda v: sum(v) / len(v) if len(v) == len(sessions) else None",
     "moy = lambda v: sum(v) / len(v) if v else None", {"TC4"}),
    ("rc", "one concours not lowered", '"confiance": "faible" if len(fams[f]["concours"]) == 1 else "réduite"',
     '"confiance": "réduite"', {"TC4", "TC5"}),
    ("rc", "absent présents kept", "if postes < POSTES_MIN or any(not s[\"presents\"] or s[\"presents\"] <= 0 for s in sessions):",
     "if postes < POSTES_MIN:", {"TC4"}),
    ("rc", "result digest not checked", "if EMPREINTE_RESULTAT is None or hashlib.sha256(body).hexdigest() != EMPREINTE_RESULTAT:",
     "if EMPREINTE_RESULTAT is None:", {"TC1"}),
    ("m", "agreement typed", "corrélation de rang de {fr(cal['spearman'], 2)}", "corrélation de rang de 0,8", {"TC6"}),
    ("m", "v41 said still applied", "    if not reste:\n", "    if False:\n", {"TC6"}),
    ("m", "confidence not printed", '<td data-label="Confiance">{esc(v["confiance"])}</td>', '<td data-label="Confiance">réduite</td>',
     {"TC6"}),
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


@check("TC7 mutation test: every seeded bug is caught")
def tc7(c: Ctx):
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
