"""Red team of pre-registration v12 in shadow (`suptracker/robustesse_echelle.py`): one figure for every formation.

  EC1 wiring: built right after the socle (whose inputs and cells it takes), read by the method page only.
  EC2 constants = the deposited text of pre-registration v12 (thresholds, seed, z values, horizons, pairs, the D table row by
      row), the CPGE patterns = cereq's, and its digest is published.
  EC3 the ladder by an own oracle on crafted data: A when the socle has a figure, then B1 / B2 (scopes académie > région > France,
      >= 3 peers), C (accepted families only), D (one group = point, several = range), else « sans chiffre » with its reason;
      run with every test forced accepted, then forced refused.
  EC4 B test by own loops: leave-one-out, the naive median without the unit, >= 30 units, 0.8 ratio, P80 rounded up.
  EC5 C model by an own numpy backfitting (same passes, same shrinkage, same variance components) and own 5 folds by SHA-256;
      the prediction's variance term by term; the acceptance bands both ways.
  EC6 D: E1_Céreq = taux_emploi x taux_edi / 100 at 3 years; own table of groups written from the text; the national InserSup
      rows (earliest single class at 30 months); 4 of 5 within 10 points; w >= 5, rounded up.
  EC7 coverage: every formation once, shares of the admits add up to 1, CPGE in « toutes » and out of « hors_cpge ».
  EC8 method page: sentences follow the stored tests (retenue / pas retenue, y est / y sont), totals printed, escaped.
  EC9 real data: stored block of this version; level A = the socle's stored cells; every formation of the latest campaign once;
      coverage re-derived; Céreq re-read by an own openpyxl reading; the D pairs re-derived by own SQL on the raw InserSup rows.
  EC10 mutation test: every seeded bug is caught.

Run: python scripts/redteam_echelle.py [--real]
"""
from __future__ import annotations

import argparse
import hashlib
import html
import math
import re
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

SRC = {"e": ROOT / "suptracker" / "robustesse_echelle.py", "mr": ROOT / "suptracker" / "methode_robustesse.py",
       "build": ROOT / "suptracker" / "build.py"}
DOC = ROOT / "docs" / "robustesse" / "preenregistrement-v12.md"
CHECKS = []


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


def load(path: Path, name: str, src: str):
    m = types.ModuleType(name)
    m.__file__, m.__package__ = str(path), "suptracker"
    sys.modules[name] = m
    exec(compile(src, str(path), "exec"), m.__dict__)
    return m


class Ctx:
    def __init__(self, real: bool = False, src: dict | None = None):
        self.real = real
        self.src = {k: p.read_text() for k, p in SRC.items()}
        self.src.update(src or {})
        self.E = load(SRC["e"], "suptracker.robustesse_echelle_rt", self.src["e"])
        self.MR = load(SRC["mr"], "suptracker.methode_robustesse_rt12", self.src["mr"])
        self.MR.R12 = self.E


def text(h: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", h))).strip()


# ----------------------------------------------------------------------------------------------------------- own oracles
def own_median(xs):
    s = sorted(xs)
    n = len(s)
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2


def own_q(xs, p):
    import numpy as np
    return float(np.quantile(np.array(xs, dtype=float), p))


def own_b_test(units):
    errs, naive = [], []
    for i, (_, e, p) in enumerate(units):
        if p is None:
            continue
        others = [x for j, (_, x, _) in enumerate(units) if j != i]
        if not others:
            continue
        errs.append(abs(p - e))
        naive.append(abs(own_median(others) - e))
    n = len(errs)
    if not n:
        return {"n": 0, "accepte": False}
    mae, man = sum(errs) / n, sum(naive) / n
    return {"n": n, "eam": round(mae, 3), "eam_naive": round(man, 3), "accepte": n >= 30 and mae <= 0.8 * man,
            "demi_largeur": math.ceil(own_q(errs, 0.8))}


def own_fit(units, effets, passes=200, tol=1e-8, tmin=1e-4):
    """The same backfitting, vectorised with numpy (level indices, bincount sums)."""
    import numpy as np
    y = np.array([u["y"] for u in units])
    hs = sorted({u["h"] for u in units})
    hi = np.array([hs.index(u["h"]) for u in units])
    idx, levels = {}, {}
    for k in effets:
        lv = sorted({u[k] for u in units if u.get(k) is not None})
        levels[k] = lv
        pos = {v: i for i, v in enumerate(lv)}
        idx[k] = np.array([pos.get(u.get(k), -1) for u in units])
    ue = {k: np.zeros(len(levels[k])) for k in effets}
    tau2 = {k: 1.0 for k in effets}
    sigma2 = max(float(((y - y.mean()) ** 2).mean()), tmin)
    mu = np.zeros(len(hs))

    def eff(skip=None):
        tot = np.zeros(len(y))
        for k in effets:
            if k == skip:
                continue
            m = idx[k] >= 0
            tot[m] += ue[k][idx[k][m]]
        return tot

    for _ in range(passes):
        r = y - eff()
        new = np.bincount(hi, r, len(hs)) / np.bincount(hi, minlength=len(hs))
        delta = float(np.abs(new - mu).max())
        mu = new
        for k in effets:
            m = idx[k] >= 0
            part = (y - mu[hi] - eff(k))[m]
            s = np.bincount(idx[k][m], part, len(levels[k]))
            c = np.bincount(idx[k][m], minlength=len(levels[k])).astype(float)
            lam = sigma2 / tau2[k]
            new = s / (c + lam)
            delta = max(delta, float(np.abs(new - ue[k]).max())) if len(new) else delta
            ue[k] = new
            if len(s) > 1:
                means = s / c
                tau2[k] = max(tmin, float(means.var()) - sigma2 * float((1 / c).mean()))
            else:
                tau2[k] = tmin
        res = y - mu[hi] - eff()
        sigma2 = max(float((res ** 2).mean()), tmin)
        if delta < tol:
            break
    return {"mu": {h: float(mu[i]) for i, h in enumerate(hs)}, "u": {k: dict(zip(levels[k], ue[k].tolist())) for k in effets},
            "tau2": tau2, "sigma2": sigma2}


def own_groups(f):
    """v12 6.2, typed again from the deposited table."""
    fili, titre = f.get("fili"), f.get("titre") or ""
    t = re.sub(r"\s+", " ", titre.lower())
    if fili == "CPGE":
        if re.match(r"(pcsi|mpsi|ptsi|bcpst|tsi|mp2i|tb|tpc)\b", t):
            return (523,)
        if re.match(r"(ecg|ect)\b", t):
            return (522,)
        return (512,)
    by_fili = {"BTS": (411,), "BUT": (411, 441), "Licence": (441,), "Licence_Las": (441,), "Ecole d'Ingénieur": (523,),
               "Ecole de Commerce": (522,), "IFSI": (420,), "EFTS": (420,), "PASS": (532, 441)}
    if fili in by_fili:
        return by_fili[fili]
    full = " ".join(x for x in (titre, f.get("libelle") or "") if x).lower()
    m = re.search(r"bac\s*\+\s*(\d)", full)
    n = int(m.group(1)) if m else None
    ty = f.get("type")
    level = (lambda d: d if n is None else (411,) if n <= 2 else (441,) if n <= 4 else (511,))
    table = {"Études de santé (diplômes d'État)": (420,), "DCG": (442,), "Formations préparatoires à l'enseignement supérieur": (400, 500),
             "Formations Bac + 5": (521,), "Sciences Po - Instituts d'études politiques": (512,), "DEUST": (411,),
             "Formation valant grade de licence": (441,), "Formations Bac + 3": (441,), "CPES": (441,),
             "C.M.I - Cursus Master en Ingénierie": (513,), "CUPGE": (523,), "Licence professionnelle": (431,),
             "Formations des écoles vétérinaires": (532,), "Diplôme de spécialisation professionnelle": (411,),
             "Certificats de spécialisation et FCIL": (321, 411)}
    if ty == "Formations d'art et de design":
        return (512,) if (n is not None and n >= 5) or "dnsep" in full else (442,)
    if ty == "Diplômes d'université ou d'établissement":
        return level((400, 500))
    if ty == "Formations aux métiers de l'hôtellerie restauration":
        return level((413,))
    if ty == "Formations aux métiers du sport":
        return (411,) if re.search(r"\bdes?jeps\b", full) else (321,)
    return table.get(ty, (400, 500))


# ------------------------------------------------------------------------------------------------------------ crafted data
def world(seed: int = 3):
    """Crafted formations: 60 BTS with 6 titles (E1 driven by the title), 40 BUT, licences, schools, CPGE, PASS, IFSI, others."""
    import random
    rng = random.Random(seed)
    forms, cells = {}, {}
    acads = ["Aca1", "Aca2", "Aca3"]
    regs = {"Aca1": "R1", "Aca2": "R1", "Aca3": "R2"}
    for i in range(70):
        key = f"titre{i % 6}"
        aca = acads[(i // 6) % 3]
        c = f"T{i:03d}"
        forms[c] = {"fili": "BTS", "admis": 20 + i % 7, "titre": key, "libelle": "BTS", "type": "BTS", "academie": aca,
                    "region": regs[aca], "uai": f"U{i % 25}", "etab_cle": f"U{i % 25}", "cle": key, "discipline": key}
        if i < 60:
            cells[c] = {"e1": 40 + 7 * (i % 6) + 9 * acads.index(aca) + rng.uniform(-2, 2), "h": 12}
        else:
            cells[c] = {"lien": True, "raison": "masque"}
    for i in range(45):
        c = f"B{i:03d}"
        forms[c] = {"fili": "BUT", "admis": 30, "titre": "BUT", "libelle": "BUT", "type": "BUT", "academie": acads[i % 3],
                    "region": regs[acads[i % 3]], "uai": None, "etab_cle": f"P{i % 9}", "cle": None, "discipline": f"spe{i % 4}"}
        var = 50 + 3 * (i % 9)
        if i < 40:
            cells[c] = {"e1": var + 5 * (i % 4) - 7 + rng.uniform(-1, 1), "h": 18, "variante_tous_but": var}
        else:
            cells[c] = {"lien": True, "raison": "masque", "variante_tous_but": var}
    extra = [("L001", "Licence", "Licence - Droit", None, {"e1": 40.0, "h": 30}),
             ("L003", "Licence", "Licence - Chimie", None, {"e1": 52.0, "h": 24}),
             ("L002", "Licence", "Licence - Histoire", None, {"lien": False, "raison": "non_rattachee"}),
             ("I001", "Ecole d'Ingénieur", "Ingénieur Bac + 5", None, {"e1": 75.0, "h": 30}),
             ("I002", "Ecole d'Ingénieur", "Ingénieur Bac + 5", None, {"lien": False, "raison": "non_rattachee"}),
             ("P001", "CPGE", "MPSI", None, {}), ("P002", "CPGE", "ECG - Mathématiques appliquées + ESH", None, {}),
             ("P003", "CPGE", "Lettres", None, {}), ("S001", "PASS", "PASS", None, {}), ("N001", "IFSI", "D.E Infirmier", None, {}),
             ("X001", "Autre formation", "Diplôme de Comptabilité et de Gestion", "DCG", {}),
             ("X002", "Autre formation", "Diplôme d'Université - PAREO", "Diplômes d'université ou d'établissement", {}),
             ("X003", "Autre formation", "Bachelor Bac + 3 hôtellerie", "Formations aux métiers de l'hôtellerie restauration", {}),
             ("X004", "Autre formation", "DEJEPS animation", "Formations aux métiers du sport", {}),
             ("X005", "Autre formation", "Truc inconnu", "Type nouveau", {})]
    for c, fili, titre, ty, cell in extra:
        forms[c] = {"fili": fili, "admis": 50, "titre": titre, "libelle": titre, "type": ty or fili, "academie": "Aca1", "region": "R1",
                    "uai": "Z", "etab_cle": "Z", "cle": None, "discipline": None}
        cells[c] = cell
    ins = []
    for t, (e_ins, promo) in {"Licence professionnelle": (65.0, "2019"), "Licence générale": (45.0, "2019"),
                              "Master LMD": (63.0, "2019"), "Diplôme d'ingénieurs": (76.0, "2019"),
                              "Diplôme visé niveau bac + 5 grade master": (70.0, "2019")}.items():
        for p, val in ((promo, e_ins), ("2021", e_ins + 30)):
            ins.append({"pid": "all", "diplome": "all", "type": t, "promo": p, "tx_sal_30": val, "tx_stable_30": 100.0, "tx_ns_30": 0.0})
        ins.append({"pid": "all", "diplome": "all", "type": t, "promo": "2018&2019", "tx_sal_30": 1.0, "tx_stable_30": 100.0,
                    "tx_ns_30": 0.0})
        ins.append({"pid": "X", "diplome": "all", "type": t, "promo": "2017", "tx_sal_30": 5.0, "tx_stable_30": 100.0, "tx_ns_30": 0.0})
    cer_vals = {431: (80, 85), 441: (60, 80), 511: (80, 85), 523: (90, 90), 522: (85, 90), 420: (90, 95), 512: (75, 80),
                532: (95, 95), 442: (70, 75), 411: (75, 70), 413: (70, 65), 321: (70, 60), 400: (70, 70), 500: (80, 85), 513: (80, 90),
                521: (85, 85)}
    cereq = [{"horizon": 3, "code": k, "taux_emploi": float(a), "taux_edi": float(b)} for k, (a, b) in cer_vals.items()]
    cereq.append({"horizon": 6, "code": 431, "taux_emploi": 1.0, "taux_edi": 1.0})
    return {"campagne": 2025, "forms": forms, "cells": cells, "ins": ins, "cereq": cereq}


def oracle(E, inp, tests):
    """The ladder (v12 2-6) given the tests' verdicts."""
    forms, cells = inp["forms"], inp["cells"]
    cer = {r["code"]: r["taux_emploi"] * r["taux_edi"] / 100 for r in inp["cereq"] if r["horizon"] == 3}
    a = {c for c in forms if (cells.get(c) or {}).get("e1") is not None}
    bts = [c for c in a if forms[c]["fili"] == "BTS"]
    out = {}
    for c, f in forms.items():
        cell = cells.get(c) or {}
        if c in a:
            out[c] = ("A", round(cell["e1"], 2))
            continue
        if f["fili"] == "BUT" and tests["B1"]["accepte"] and cell.get("variante_tous_but") is not None:
            out[c] = ("B", round(cell["variante_tous_but"], 2))
            continue
        if f["fili"] == "BTS" and tests["B2"]["accepte"]:
            got = None
            for scope in ("academie", "region", None):
                vals = [cells[x]["e1"] for x in bts if forms[x]["cle"] == f["cle"]
                        and (scope is None or (forms[x][scope] is not None and forms[x][scope] == f[scope]))]
                if len(vals) >= 3:
                    got = own_median(vals)
                    break
            if got is not None:
                out[c] = ("B", round(got, 2))
                continue
        fam = E.C_FAMILLES.get(f["fili"])
        if fam and tests["C"].get(fam, {}).get("accepte"):
            out[c] = ("C", None)
            continue
        gs = own_groups(f)
        if tests["D"]["accepte"] and all(g in cer for g in gs):
            out[c] = ("D", round(cer[gs[0]], 2) if len(gs) == 1 else None)
            continue
        out[c] = (None, None)
    return out


# -------------------------------------------------------------------------------------------------------------- checks
@check("EC1 wiring: built right after the socle with its inputs and cells; read by the method page only")
def ec1(c: Ctx):
    b = c.src["build"]
    i_s = b.find("robustesse_socle.build(con, rapports.textes_path(db_path), outlets, robustesse.DIR, keep=socle)")
    i_e = b.find('robustesse_echelle.build(con, rapports.textes_path(db_path), socle.get("inp"), socle.get("detail"))')
    i_st = b.find("search.persist(con)")
    if min(i_s, i_e) < 0 or not i_s < i_e < i_st:
        return False, f"build order: socle {i_s}, ladder {i_e}"
    if "{socle_html()}\n{echelle_html()}" not in c.src["mr"]:
        return False, "the method page does not print the ladder after the socle"
    bad = []
    for p in (ROOT / "suptracker").rglob("*.py"):
        # robustesse_v16.py reads the ladder (level E, else D) as its source 3, in shadow too (redteam_v16 VK1)
        # observee.py (pre-registration v48, owner 2026-12-15) serves the « version observée » on the formation page: the ONE student-facing reader
        if p.name in ("robustesse_echelle.py", "robustesse_echelle13.py", "robustesse_echelle14.py", "methode_robustesse.py", "build.py",
                      "robustesse_v16.py", "observee.py"):
            continue
        t = p.read_text()
        if "robustesse_echelle" in t or "r12_echelle" in t or "r12_detail" in t:
            bad.append(p.name)
    for p in (ROOT / "suptracker" / "static").glob("*.js"):
        if re.search(r"robustesse_echelle|r12_", p.read_text()):
            bad.append(p.name)
    return not bad, f"read outside the method page: {bad}" if bad else "after the socle; read only by the method page"


@check("EC2 constants = the deposited text of pre-registration v12; CPGE patterns = cereq's; digest published")
def ec2(c: Ctx):
    E = c.E
    from suptracker import cereq, methode_robustesse as M
    doc = DOC.read_text()
    got = hashlib.sha256(DOC.read_bytes()).hexdigest()
    pub = [v for v in M.PREENREGISTREMENT if v[0] == "12"]
    errs = []
    if not pub or pub[0][3] != got:
        errs.append("digest not published")
    for txt in ("au moins 30 unités prédites et EAM_B ≤ 0,8 × EAM_N", "80ᵉ centile", "au moins 3", "200 passes au plus",
                "10⁻⁸", "max(10⁻⁴", "5 plis par établissement", "« 2027: »", "[0,72 ; 0,88]", "[0,42 ; 0,58]",
                "z = 0,6745 pour 50 %, 1,2816 pour 80 %", "BTS 12 mois, BUT 18 mois, autres 30 mois", "logit(E1 / 100), E1 borné à [1, 99]",
                "|écart| ≤ 10 points pour au moins 4 des 5 paires", "au moins 5 points", "trois ans après la sortie"):
        if txt not in doc:
            errs.append(f"text lacks {txt!r}")
    want = {"B_MIN_UNITES": 30, "B_RATIO": 0.8, "B_PAIRS_MIN": 3, "B_CENTILE": 0.80, "C_PASSES": 200, "C_TOL": 1e-8,
            "C_TAU_MIN": 1e-4, "C_PLIS": 5, "C_GRAINE": "2027:", "C_MIN_UNITES": 30, "C_COUV80": (0.72, 0.88),
            "C_COUV50": (0.42, 0.58), "Z50": 0.6745, "Z80": 1.2816, "C_BORNES": (1.0, 99.0), "D_HORIZON": 3, "D_ECART_MAX": 10.0,
            "D_PAIRES_OK": 4, "D_W_MIN": 5.0, "D_DEFAUT": (400, 500)}
    for k, v in want.items():
        if getattr(E, k) != v:
            errs.append(f"{k} = {getattr(E, k)!r}, the text says {v!r}")
    if E.C_HORIZON_REF != {"bts": 12, "but": 18, "licence": 30, "ingenieur": 30, "commerce": 30}:
        errs.append("reference horizons")
    if dict(E.D_PAIRES) != {"Licence professionnelle": 431, "Licence générale": 441, "Master LMD": 511, "Diplôme d'ingénieurs": 523,
                            "Diplôme visé niveau bac + 5 grade master": 522}:
        errs.append("D pairs")
    if E.CPGE_SCI.pattern != cereq.CPGE_SCI.pattern or E.CPGE_ECO.pattern != cereq.CPGE_ECO.pattern:
        errs.append("CPGE patterns differ from cereq's")
    # the D table, row by row, against the text
    rows = {}
    for line in doc.splitlines():
        m = re.match(r"\| (.+?) \| (.+?) \|$", line)
        if m and re.search(r"\d{3}", m.group(2)):
            rows[m.group(1)] = tuple(int(x) for x in re.findall(r"\b(\d{3})\b", m.group(2)) if not x.startswith("0"))
    for ty, gs in E.D_TYPES.items():
        hit = [k for k in rows if ty in k.split(" ; ")]
        if not hit or rows[hit[0]] != gs:
            errs.append(f"D table {ty}: {gs} vs text {rows.get(hit[0]) if hit else None}")
    names = {"BTS": "BTS", "BUT": "BUT", "Licence": "Licence, L.AS", "Licence_Las": "Licence, L.AS", "Ecole d'Ingénieur": "École d'ingénieurs",
             "Ecole de Commerce": "École de commerce", "IFSI": "IFSI, EFTS", "EFTS": "IFSI, EFTS", "PASS": "PASS"}
    for fi, gs in E.D_PAR_FILI.items():
        if rows.get(names[fi]) != gs:
            errs.append(f"D table {fi}: {gs} vs text {rows.get(names[fi])}")
    return not errs, "; ".join(errs[:6]) or "every frozen number and the D table read from the text"


@check("EC3 the ladder by an own oracle, every test forced accepted then forced refused")
def ec3(c: Ctx):
    E = c.E
    errs = []
    for acc in (True, False):
        inp = world()
        saved = (E.b_test, E.c_test, E.d_test)
        E.b_test = lambda units, a=acc: {"n": 99, "accepte": a, "demi_largeur": 7, "eam": 1, "eam_naive": 2}
        E.c_test = lambda units, eff, a=acc: {"n": 99, "accepte": a}
        real_d = saved[2]
        E.d_test = lambda ins, cer, a=acc, f=real_d: {**f(ins, cer), "accepte": a, "demi_largeur": 6}
        try:
            res, det = E.compute(inp)
        finally:
            E.b_test, E.c_test, E.d_test = saved
        tests = res["tests"]
        want = oracle(E, inp, tests)
        got = det["formations"]
        for code, (lv, val) in want.items():
            g = got.get(code) or {}
            if g.get("niveau") != lv:
                errs.append(f"{'acc' if acc else 'ref'} {code}: level {g.get('niveau')} vs {lv}")
                continue
            if val is not None and abs((g.get("e1") or -1) - val) > 0.011:
                errs.append(f"{code}: {g.get('e1')} vs {val}")
            if lv == "D":
                lo = min(round(r["taux_emploi"] * r["taux_edi"] / 100, 4) for r in inp["cereq"] if r["horizon"] == 3
                         and r["code"] in own_groups(inp["forms"][code]))
                if abs(g["bas"] - max(0, lo - 6)) > 0.011:
                    errs.append(f"{code}: D low {g['bas']} vs {max(0, lo - 6)}")
                if len(own_groups(inp["forms"][code])) > 1 and g.get("e1") is not None:
                    errs.append(f"{code}: a range of groups has a point")
            if lv == "C" and not (g["bas"] <= g["e1"] <= g["haut"]):
                errs.append(f"{code}: C point outside its interval")
            if lv is None and not g.get("raison"):
                errs.append(f"{code}: no reason")
            conf = {"A": None, "B": "moyenne", "C": "réduite", "D": "faible"}.get(lv)
            if lv == "A":
                h = inp["cells"][code]["h"]
                conf = "élevée" if h >= 30 else "moyenne" if h >= 18 else "réduite"
            if lv and g.get("confiance") != conf:
                errs.append(f"{code}: confidence {g.get('confiance')} vs {conf}")
        if acc and not any(v[0] == "B" for v in want.values()):
            errs.append("the crafted world never reaches level B")
    return not errs, "; ".join(errs[:6]) or "levels, values, ranges and confidence words = the oracle, both ways"


@check("EC4 B test: own leave-one-out, naive median without the unit, 30 units, 0.8 ratio, P80 rounded up")
def ec4(c: Ctx):
    E = c.E
    import random
    errs = []
    rng = random.Random(11)
    for trial in range(6):
        n = (25, 30, 40, 80, 31, 50)[trial]
        units = []
        for i in range(n):
            e = rng.uniform(20, 90)
            p = None if i % 7 == 0 else (e + rng.gauss(0, (2, 6, 20, 3, 30, 4)[trial]))
            units.append((f"u{i}", e, p))
        a, b = E.b_test(units), own_b_test(units)
        for k in ("n", "eam", "eam_naive", "accepte", "demi_largeur"):
            if a.get(k) != b.get(k):
                errs.append(f"trial {trial} {k}: {a.get(k)} vs {b.get(k)}")
    both = {E.b_test([(f"u{i}", float(i), float(i)) for i in range(30)])["accepte"],
            E.b_test([(f"u{i}", float(i), float(i)) for i in range(29)])["accepte"]}
    if both != {True, False}:
        errs.append("29 / 30 units do not flip")
    return not errs, "; ".join(errs[:6]) or "6 trials identical; 29 units refused, 30 accepted"


@check("EC5 C model: own numpy backfitting, own folds, variance term by term, bands both ways")
def ec5(c: Ctx):
    E = c.E
    import random
    errs = []
    rng = random.Random(5)
    D = {f"d{i}": rng.gauss(0, .5) for i in range(12)}
    T = {f"e{i}": rng.gauss(0, .4) for i in range(60)}
    units = []
    for i in range(400):
        d, e = rng.choice(list(D)), rng.choice(list(T))
        h = (30, 18)[i % 4 == 0]
        y = 0.4 + (0.2 if h == 18 else 0) + D[d] + T[e] + rng.gauss(0, .3)
        units.append({"y": y, "e1": E.expit(y), "h": h, "discipline": d if i % 9 else None, "etab": e, "region": f"r{int(e[1:]) % 5}"})
    eff = ("discipline", "etab", "region")
    m, o = E.c_fit(units, eff), own_fit(units, eff)
    for h in o["mu"]:
        if abs(m["mu"][h] - o["mu"][h]) > 1e-6:
            errs.append(f"mu[{h}]")
    for k in eff:
        if abs(m["tau2"][k] - o["tau2"][k]) > 1e-6:
            errs.append(f"tau2[{k}] {m['tau2'][k]} vs {o['tau2'][k]}")
        for lv, v in o["u"][k].items():
            if abs(m["u"][k][lv] - v) > 1e-6:
                errs.append(f"u[{k}][{lv}]")
                break
    if abs(m["sigma2"] - o["sigma2"]) > 1e-6:
        errs.append("sigma2")
    # one prediction, term by term (a known discipline, an unseen establishment)
    u = {"discipline": "d1", "etab": "nouveau", "region": "r2"}
    p = E.c_predict(m, u, 30)
    lam = {k: m["sigma2"] / m["tau2"][k] for k in eff}
    v = m["sigma2"] + m["tau2"]["etab"]
    for k in ("discipline", "region"):
        v += m["tau2"][k] * lam[k] / (m["n"][k][u[k]] + lam[k])
    yhat = m["mu"][30] + m["u"]["discipline"]["d1"] + m["u"]["region"]["r2"]
    want80 = (100 / (1 + math.exp(-(yhat - 1.2816 * math.sqrt(v)))), 100 / (1 + math.exp(-(yhat + 1.2816 * math.sqrt(v)))))
    if abs(p["b80"][0] - want80[0]) > 1e-9 or abs(p["b80"][1] - want80[1]) > 1e-9:
        errs.append("prediction interval")
    if E.c_predict(m, u, 24)["h"] != 30:
        errs.append("an unknown horizon is not read at the most frequent one")
    # folds by SHA-256 of « 2027: » + establishment
    for e in ("e1", "U0750001A", "", "x y"):
        if E.fold_of(e) != int(hashlib.sha256(("2027:" + e).encode()).hexdigest(), 16) % 5:
            errs.append(f"fold of {e!r}")
    # the verdict rule, case by case (v12 5.4)
    for args, want in (((30, 0.80, 0.50, 5.0, 6.0), True), ((29, 0.80, 0.50, 5.0, 6.0), False), ((30, 0.89, 0.50, 5.0, 6.0), False),
                       ((30, 0.71, 0.50, 5.0, 6.0), False), ((30, 0.80, 0.59, 5.0, 6.0), False), ((30, 0.80, 0.41, 5.0, 6.0), False),
                       ((30, 0.80, 0.50, 6.1, 6.0), False), ((30, 0.72, 0.42, 6.0, 6.0), True), ((30, 0.88, 0.58, 5.0, 6.0), True)):
        if E.c_verdict(*args) != want:
            errs.append(f"verdict {args}: {not want}")
    # the test's verdict follows its measures
    t = E.c_test(units, eff)
    ok = t["n"] >= 30 and 0.72 <= t["couv80"] <= 0.88 and 0.42 <= t["couv50"] <= 0.58 and t["eam"] <= t["eam_naive"]
    if t["accepte"] != ok:
        errs.append("C verdict does not follow its measures")
    wide = [{**x, "y": x["y"] * 0.01, "e1": E.expit(x["y"] * 0.01)} for x in units]
    if E.c_test(wide, eff)["accepte"] and E.c_test(wide, eff)["couv80"] > 0.88:
        errs.append("an over-covering model is accepted")
    return not errs, "; ".join(errs[:6]) or f"backfitting = own numpy fit to 1e-6; test {t}"


@check("EC6 D: Céreq formula at 3 years, own groups from the text, national rows, 4 of 5, w")
def ec6(c: Ctx):
    E = c.E
    inp = world()
    errs = []
    cer = E.cereq_e1(inp["cereq"])
    if cer.get(431) != round(80 * 85 / 100, 4) or len(cer) != 16:
        errs.append(f"Céreq E1 {cer.get(431)} / {len(cer)} groups (the 6-year row must be left out)")
    for code, f in inp["forms"].items():
        if E.d_groups(f)[0] != own_groups(f):
            errs.append(f"{code}: groups {E.d_groups(f)[0]} vs {own_groups(f)}")
    t = E.d_test(inp["ins"], cer)
    want = {"Licence professionnelle": 68.0 - 65.0, "Licence générale": 48.0 - 45.0, "Master LMD": 68.0 - 63.0,
            "Diplôme d'ingénieurs": 81.0 - 76.0, "Diplôme visé niveau bac + 5 grade master": 76.5 - 70.0}
    for p in t["paires"]:
        if p["promo"] != "2019" or abs(p["ecart"] - want[p["type"]]) > 1e-6:
            errs.append(f"{p['type']}: promo {p['promo']} gap {p['ecart']} vs {want[p['type']]}")
    if not t["accepte"] or t["demi_largeur"] != 7:
        errs.append(f"D verdict {t['accepte']} w {t['demi_largeur']} (want accepted, 7)")
    ins2 = [dict(r) for r in inp["ins"]]
    for r in ins2:
        if r["type"] in ("Licence générale", "Master LMD") and r["promo"] == "2019":
            r["tx_sal_30"] -= 20
    t2 = E.d_test(ins2, cer)
    if t2["accepte"] or t2["dans_marge"] != 3:
        errs.append(f"3 of 5 within 10 points accepted ({t2['dans_marge']})")
    small = E.d_test([r for r in inp["ins"] if r["type"] != "Master LMD" or r["promo"] != "2019"], cer)
    if [p for p in small["paires"] if p["type"] == "Master LMD"][0]["promo"] != "2021":
        errs.append("the earliest class publishing is not taken")
    return not errs, "; ".join(errs[:6]) or "formula, groups, national rows, verdict and w"


@check("EC7 coverage: every formation once, shares add up, CPGE in « toutes », out of « hors_cpge »")
def ec7(c: Ctx):
    E = c.E
    inp = world()
    res, det = E.compute(inp)
    out = det["formations"]
    errs = []
    if set(out) != set(inp["forms"]):
        errs.append("a formation missing or added")
    for key, keep in (("toutes", lambda f: True), ("hors_cpge", lambda f: f["fili"] != "CPGE")):
        cv = res["couverture"][key]
        tot = sum(f["admis"] for f in inp["forms"].values() if keep(f))
        if cv["admis"] != tot:
            errs.append(f"{key} admits {cv['admis']} vs {tot}")
        for lv in ("A", "B", "C", "D"):
            s = sum(f["admis"] for k, f in inp["forms"].items() if keep(f) and out[k]["niveau"] == lv) / tot
            if abs((cv[lv] or 0) - s) > 1e-4:
                errs.append(f"{key} {lv}: {cv[lv]} vs {s:.4f}")
        if abs(sum(cv[k] or 0 for k in ("A", "B", "C", "D", "sans")) - 1) > 2e-4:
            errs.append(f"{key}: shares do not add up")
    n_sans = sum(1 for o in out.values() if o["niveau"] is None)
    if sum(res["couverture"]["sans_chiffre"].values()) != n_sans:
        errs.append("reasons do not count every formation without a figure")
    return not errs, "; ".join(errs[:6]) or "accounting closes"


def stored_like(E, acc=True):
    inp = world()
    res, _ = E.compute(inp)
    for k in ("B1", "B2"):
        res["tests"][k]["accepte"] = acc
    res["tests"]["D"]["accepte"] = acc
    return res


@check("EC8 method page: sentences follow the stored tests; totals printed; escaped")
def ec8(c: Ctx):
    E, MR = c.E, c.MR
    errs = []
    saved = E.stored
    try:
        _ec8(E, MR, errs)
    finally:
        E.stored = saved  # a later check reads the real stored block
    return not errs, "; ".join(errs[:6]) or "verdicts, counts, total, escaping"


def _ec8(E, MR, errs):
    for acc in (True, False):
        r = stored_like(E, acc)
        r["tests"]["D"]["paires"][0]["type"] = "<b>x</b>"
        E.stored = lambda con=None, r=r: r
        t = text(MR.echelle_html())
        h = MR.echelle_html()
        n_ret = t.count("La règle est retenue.")
        n_not = t.count("La règle n'est pas retenue.")
        if (n_ret, n_not) != ((2, 0) if acc else (0, 2)):
            errs.append(f"B verdicts {n_ret}/{n_not} for accepted={acc}")
        d = r["tests"]["D"]
        if ("Le niveau D est retenu." in t) != d["accepte"]:
            errs.append("D verdict")
        if f"{d['dans_marge']} sur 5 {'y est' if d['dans_marge'] < 2 else 'y sont'}" not in t:
            errs.append("D count sentence")
        if "<b>x</b>" in h:
            errs.append("not escaped")
        tot = MR.pct(r["couverture"]["toutes"]["total"])
        if f"Au total, {tot}" not in t:
            errs.append("total not printed")
        for fam, ct in r["tests"]["C"].items():
            if ct.get("n") and MR.ECHELLE_FAMILLES[fam] not in t:
                errs.append(f"family {fam} missing")
        if re.search(r"chances?|probabilit", t, re.I):
            errs.append("a chance named")
        if "vrais chiffres" in t:  # the old tagline's words (red team QC8)
            errs.append("« vrais chiffres »")
        prose = re.sub(r"<[^>]+>", " ", re.sub(r"(?i)</(?:summary|h[1-6])>", " . ", re.sub(r"(?s)<table\b.*?</table>", " ", h)))
        long = [x for x in re.split(r"(?<=[.!?:])\s+", " ".join(prose.split())) if len(x.split()) > 30]
        if long:  # the method page's 30-word rule (red team RF10)
            errs.append(f"sentence over 30 words: {long[0][:60]}")


@check("EC9 real data: stored block; A = the socle's cells; every formation once; coverage; Céreq and D pairs re-derived")
def ec9(c: Ctx):
    if not c.real:
        return True, "skipped (crafted mode)"
    import duckdb
    import openpyxl
    from suptracker import config, robustesse_socle as R11, cereq, staging
    E = c.E
    r, d, sd = E.stored(), E.detail(), R11.detail()
    if not r or not d or not sd:
        return False, "no stored block (run the data workflow on the branch)"
    if r.get("version") != E.VERSION:
        return False, f"stored version {r.get('version')}"
    out, cells = d["formations"], sd["cellules"]
    con = duckdb.connect(str(config.DB_PATH), read_only=True)
    s = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
    adm = dict(con.execute("SELECT cod_aff_form, sum(acc_tot) FROM core.formation_year WHERE session = ? GROUP BY 1", [s]).fetchall())
    fil = dict(con.execute("SELECT cod_aff_form, any_value(fili) FROM core.formation_year WHERE session = ? GROUP BY 1", [s]).fetchall())
    errs = []
    if set(out) != set(adm):
        errs.append(f"{len(set(adm) ^ set(out))} formations differ from the latest campaign")
    for k, o in out.items():
        e = (cells.get(k) or {}).get("e1")
        if (e is not None) != (o["niveau"] == "A"):
            errs.append(f"{k}: level {o['niveau']} vs socle figure {e}")
        elif e is not None and abs(o["e1"] - round(e, 2)) > 0.006:
            errs.append(f"{k}: A {o['e1']} vs {e}")
        if o["niveau"] in ("B", "C", "D") and not (o["bas"] <= (o["e1"] if o["e1"] is not None else o["bas"]) <= o["haut"]):
            errs.append(f"{k}: point outside its interval")
        if o["niveau"] == "B" and not r["tests"][o["regle"]]["accepte"]:
            errs.append(f"{k}: B from a refused rule")
        if o["niveau"] == "C" and not r["tests"]["C"][o["famille"]]["accepte"]:
            errs.append(f"{k}: C from a refused family")
        if o["niveau"] == "D" and not r["tests"]["D"]["accepte"]:
            errs.append(f"{k}: D while refused")
    tot = sum(v or 0 for v in adm.values())
    for lv in ("A", "B", "C", "D"):
        share = sum(adm[k] or 0 for k, o in out.items() if o["niveau"] == lv and k in adm) / tot
        if abs(share - (r["couverture"]["toutes"][lv] or 0)) > 1e-4:
            errs.append(f"coverage {lv}: {r['couverture']['toutes'][lv]} vs {share:.4f}")
    hc = sum(adm[k] or 0 for k in adm if fil[k] != "CPGE")
    if r["couverture"]["hors_cpge"]["admis"] != int(hc):
        errs.append("admits outside CPGE")
    # Céreq by an own openpyxl reading
    p = cereq.source_path()
    wb = openpyxl.load_workbook(p, read_only=True, data_only=True)
    rows = list(wb["Données_3ans"].iter_rows(values_only=True))
    head = [str(x) for x in rows[0]]
    ic, ie, idx = head.index("Code"), head.index("taux_emploi"), head.index("taux_edi")
    own = {str(int(x[ic])): round(x[ie] * x[idx] / 100, 4) for x in rows[1:] if isinstance(x[ic], (int, float))
           and isinstance(x[ie], (int, float)) and isinstance(x[idx], (int, float))}
    if own != r["cereq"]:
        errs.append(f"Céreq: {len(set(own.items()) ^ set(r['cereq'].items()))} values differ")
    # D pairs by own SQL on the raw rows
    rel = staging.relation(con, "insersup")
    for pr in r["tests"]["D"]["paires"]:
        q = con.execute(f"""SELECT promo, CAST(tx_sortants_en_emploi_sal_fr_30 AS VARCHAR), CAST(tx_sortants_en_emploi_stable_30 AS VARCHAR),
                           CAST(tx_sortants_en_emploi_non_sal_30 AS VARCHAR) FROM {rel}
                           WHERE coalesce(id_paysage_actuel, id_paysage) = 'all' AND diplome = 'all' AND type_diplome_long = ?""",
                        [pr["type"]]).fetchall()
        vals = []
        for promo, a, b, n in q:
            try:
                if re.fullmatch(r"\d{4}", promo or ""):
                    vals.append((int(promo), float(a) * float(b) / 100 + float(n)))
            except (TypeError, ValueError):
                continue
        vals.sort()
        if not vals or abs(vals[0][1] - pr["insersup"]) > 1e-3 or str(vals[0][0]) != pr["promo"]:
            errs.append(f"D pair {pr['type']}: {pr['insersup']} ({pr['promo']}) vs {vals[:1]}")
        if pr["cereq"] != own.get(str(pr["groupe"])):
            errs.append(f"D pair {pr['type']}: Céreq {pr['cereq']}")
    return not errs, "; ".join(errs[:6]) or (f"{len(out)} formations; {r['couverture']['toutes']['total']} of the admits "
                                             f"(CPGE included) have a figure")


MUTANTS = [  # (file, name, old, new, checks expected to catch it)
    ("e", "B ratio 0.9", "B_RATIO = 0.8", "B_RATIO = 0.9", {"EC2", "EC4"}),
    ("e", "B 20 units", "B_MIN_UNITES = 30", "B_MIN_UNITES = 20", {"EC2", "EC4"}),
    ("e", "B naive with the unit", "        others = own[:i] + own[i + 1:]", "        others = own", {"EC4"}),
    ("e", "B P90", "B_CENTILE = 0.80", "B_CENTILE = 0.90", {"EC2", "EC4"}),
    ("e", "B2 France first", 'for scope in ("academie", "region", "france"):', 'for scope in ("france", "academie", "region"):', {"EC3"}),
    ("e", "B2 two peers", "B_PAIRS_MIN = 3", "B_PAIRS_MIN = 2", {"EC2", "EC3"}),
    ("e", "C 80 % band widened", "C_COUV80 = (0.72, 0.88)", "C_COUV80 = (0.72, 0.95)", {"EC2", "EC5"}),
    ("e", "C no naive comparison", "                and mae <= mae_n)", "                and True)", {"EC5"}),
    ("e", "C no shrinkage", "            new = {lv: s[lv] / (c[lv] + lam) for lv in s}", "            new = {lv: s[lv] / c[lv] for lv in s}", {"EC5"}),
    ("e", "C variance without the unseen term", "        else:\n            v += t2", "        else:\n            v += 0", {"EC5"}),
    ("e", "C seed", 'C_GRAINE = "2027:"', 'C_GRAINE = "2028:"', {"EC2", "EC5"}),
    ("e", "D 15 points", "D_ECART_MAX = 10.0", "D_ECART_MAX = 15.0", {"EC2", "EC6"}),
    ("e", "D 3 of 5", "D_PAIRES_OK = 4", "D_PAIRES_OK = 3", {"EC2", "EC6"}),
    ("e", "D w unrounded", "w = max(D_W_MIN, math.ceil(max(gaps)))", "w = max(D_W_MIN, max(gaps))", {"EC6"}),
    ("e", "D latest class", "        nat.sort(key=lambda r: years(r[\"promo\"])[0])", "        nat.sort(key=lambda r: -years(r[\"promo\"])[0])", {"EC6"}),
    ("e", "D six years", "D_HORIZON = 3", "D_HORIZON = 6", {"EC2", "EC6"}),
    ("e", "Céreq without stability", 'out[int(r["code"])] = round(r["taux_emploi"] * r["taux_edi"] / 100, 4)',
     'out[int(r["code"])] = round(r["taux_emploi"], 4)', {"EC6"}),
    ("e", "PASS reads the licence only", '"PASS": (532, 441)}', '"PASS": (441,)}', {"EC2", "EC6"}),
    ("e", "DCG as a bac+2", '"DCG": (442,),', '"DCG": (411,),', {"EC2", "EC6"}),
    ("e", "range given a point", '"e1": round(vals[0], 2) if len(gs) == 1 else None,', '"e1": round(vals[0], 2),', {"EC3"}),
    ("e", "A confidence by 24 months", 'return CONFIANCE["A30" if (h or 0) >= 30 else', 'return CONFIANCE["A30" if (h or 0) >= 24 else', {"EC3"}),
    ("e", "C before B", '        if f["fili"] == "BTS" and t_b2["accepte"]:', '        if False:', {"EC3"}),
    ("e", "coverage drops the CPGE", '    return {"toutes": share(lambda f: True),', '    return {"toutes": share(lambda f: f["fili"] != "CPGE"),', {"EC7"}),
    ("mr", "D verdict fixed", 'verdict = ("Le niveau D est retenu." if d["accepte"] else', 'verdict = ("Le niveau D est retenu." if True else', {"EC8"}),
    ("mr", "not escaped", '<td data-label=\\"Diplôme\\">{esc(ECHELLE_CEREQ.get(p_[\'type\'], p_[\'type\']))}',
     '<td data-label=\\"Diplôme\\">{ECHELLE_CEREQ.get(p_[\'type\'], p_[\'type\'])}', {"EC8"}),
    ("mr", "one long sentence", "de la même région. On le teste", "de la même région, et on le teste", {"EC8"}),
    ("mr", "the old tagline's words", "des valeurs publiées. Celle", "des vrais chiffres. Celle", {"EC8"}),
    ("mr", "section not printed", "{socle_html()}\n{echelle_html()}", "{socle_html()}", {"EC1"}),
    ("build", "not built", '        robustesse_echelle.build(con,', '        (lambda *a: None)(con,', {"EC1"}),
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


@check("EC10 mutation test: every seeded bug is caught")
def ec10(c: Ctx):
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
