"""Robustesse 2035, pre-registration v12 (owner, 2026-12-10: « oui, vas-y avec les prépas au niveau D »), SHADOW ONLY: nothing a
student reads changes. One figure E1 for EVERY formation of the latest campaign (CPGE included), each with its level and its
confidence word. Every rule is frozen by `docs/robustesse/preenregistrement-v12.md` (SHA-256 on /robustesse) before anything was
measured; only the method page reads what this module stores (`r12_echelle`, `r12_detail` beside the warehouse).

The ladder (v12 2), the first level that gives a figure wins, one source per formation:
  A  the formation's own cell (version 11, unchanged); confidence by horizon: 30 months « élevée », 18-24 « moyenne », 12 « réduite».
  B  B1 a BUT takes its university's « all BUT » row; B2 a BTS the median of same-title BTS (académie, else région, else France,
     >= 3 each); each rule only when its leave-one-out test passes (>= 30 units, MAE <= 0.8 x the naive MAE); ± P80 of the errors.
  C  the reduced hierarchical model of module 3.6 per family (horizon fixed effect; discipline, establishment and region random
     effects, deterministic backfitting); only when its 5-fold test by establishment passes (coverage 80 % in [0.72, 0.88], 50 % in
     [0.42, 0.58], MAE <= naive); its 80 % interval.
  D  the Céreq (Génération 2017, 3 years) national group the formation prepares or leads to, E1 = taux_emploi x taux_edi / 100;
     several groups = a range without a point; only when 4 of the 5 Céreq / InserSup national pairs are within 10 points;
     half-width w = the largest gap, at least 5 points.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from pathlib import Path

VERSION = "rm12"
DOC = "docs/robustesse/preenregistrement-v12.md"
NIVEAUX = ("A", "B", "C", "D")
CONFIANCE = {"A30": "élevée", "A18": "moyenne", "A12": "réduite", "B": "moyenne", "C": "réduite", "D": "faible"}

# v12 4
B_MIN_UNITES = 30
B_RATIO = 0.8
B_PAIRS_MIN = 3
B_CENTILE = 0.80
# v12 5
C_FAMILLES = {"BTS": "bts", "BUT": "but", "Licence": "licence", "Licence_Las": "licence",
              "Ecole d'Ingénieur": "ingenieur", "Ecole de Commerce": "commerce"}
C_HORIZON_REF = {"bts": 12, "but": 18, "licence": 30, "ingenieur": 30, "commerce": 30}
C_EFFETS = {"bts": ("discipline", "etab", "region"), "but": ("discipline", "etab", "region"),
            "licence": ("discipline", "etab", "region"), "ingenieur": ("etab", "region"), "commerce": ("etab", "region")}
C_BORNES = (1.0, 99.0)
C_PASSES = 200
C_TOL = 1e-8
C_TAU_MIN = 1e-4
C_PLIS = 5
C_GRAINE = "2027:"
C_MIN_UNITES = 30
C_COUV80 = (0.72, 0.88)
C_COUV50 = (0.42, 0.58)
Z50, Z80 = 0.6745, 1.2816
# v12 6
D_HORIZON = 3
D_PAIRES = (("Licence professionnelle", 431), ("Licence générale", 441), ("Master LMD", 511),
            ("Diplôme d'ingénieurs", 523), ("Diplôme visé niveau bac + 5 grade master", 522))
D_ECART_MAX = 10.0
D_PAIRES_OK = 4
D_W_MIN = 5.0
CPGE_SCI = re.compile(r"^(pcsi|mpsi|ptsi|bcpst|tsi|mp2i|tb|tpc)\b")      # = cereq.CPGE_SCI (red team EC6)
CPGE_ECO = re.compile(r"^(ecg|ect)\b")                                  # = cereq.CPGE_ECO
D_TYPES = {                                                             # v12 6.2, « autres formations » by the map's type
    "Études de santé (diplômes d'État)": (420,),
    "DCG": (442,),
    "Formations préparatoires à l'enseignement supérieur": (400, 500),
    "Formations Bac + 5": (521,),
    "Sciences Po - Instituts d'études politiques": (512,),
    "DEUST": (411,),
    "Formation valant grade de licence": (441,),
    "Formations Bac + 3": (441,),
    "CPES": (441,),
    "C.M.I - Cursus Master en Ingénierie": (513,),
    "CUPGE": (523,),
    "Licence professionnelle": (431,),
    "Formations des écoles vétérinaires": (532,),
    "Diplôme de spécialisation professionnelle": (411,),
    "Certificats de spécialisation et FCIL": (321, 411),
}
D_PAR_FILI = {"BTS": (411,), "BUT": (411, 441), "Licence": (441,), "Licence_Las": (441,), "Ecole d'Ingénieur": (523,),
              "Ecole de Commerce": (522,), "IFSI": (420,), "EFTS": (420,), "PASS": (532, 441)}
D_DEFAUT = (400, 500)


def fold(s: str | None) -> str:
    from .robustesse_socle import fold as f
    return f(s)


def bac_n(title: str | None) -> int | None:
    from .robustesse_socle import bac_n as b
    return b(title)


def _q(xs: list[float], p: float) -> float:
    """The p-quantile by linear interpolation (numpy's default)."""
    s = sorted(xs)
    if len(s) == 1:
        return s[0]
    k = (len(s) - 1) * p
    i = int(math.floor(k))
    j = min(i + 1, len(s) - 1)
    return s[i] + (s[j] - s[i]) * (k - i)


def median(xs: list[float]) -> float:
    return _q(xs, 0.5)


def logit(e1: float) -> float:
    p = min(max(e1, C_BORNES[0]), C_BORNES[1]) / 100
    return math.log(p / (1 - p))


def expit(x: float) -> float:
    return 100 / (1 + math.exp(-x))


def conf_a(h: int | None) -> str:
    return CONFIANCE["A30" if (h or 0) >= 30 else "A18" if (h or 0) >= 18 else "A12"]


# ------------------------------------------------------------------------------------------------------------ level B
def _peers_value(f: dict, peers: list[tuple]) -> tuple[float, str] | None:
    for scope in ("academie", "region", "france"):
        if scope == "france":
            vals = [e for (key, e, aca, reg) in peers if key == f["cle"]]
        elif scope == "academie":
            vals = [e for (key, e, aca, reg) in peers if key == f["cle"] and aca is not None and aca == f.get("academie")]
        else:
            vals = [e for (key, e, aca, reg) in peers if key == f["cle"] and reg is not None and reg == f.get("region")]
        if len(vals) >= B_PAIRS_MIN:
            return median(vals), scope
    return None


def b_test(units: list[tuple[str, float, float | None]]) -> dict:
    """v12 4.2: units = (code, own E1, the rule's prediction or None) of one filière's A formations; the naive rule is the median
    of the OTHER units' own figures."""
    own = [e for _, e, _ in units]
    errs, naive = [], []
    for i, (_, e, p) in enumerate(units):
        if p is None:
            continue
        others = own[:i] + own[i + 1:]
        if not others:
            continue
        errs.append(abs(p - e))
        naive.append(abs(median(others) - e))
    n = len(errs)
    mae = sum(errs) / n if n else None
    mae_n = sum(naive) / n if n else None
    ok = bool(n >= B_MIN_UNITES and mae is not None and mae <= B_RATIO * mae_n)
    w = math.ceil(_q(errs, B_CENTILE)) if errs else None
    return {"n": n, "eam": None if mae is None else round(mae, 3), "eam_naive": None if mae_n is None else round(mae_n, 3),
            "accepte": ok, "demi_largeur": w}


# ------------------------------------------------------------------------------------------------------------ level C
def c_fit(units: list[dict], effets: tuple[str, ...]) -> dict:
    """v12 5.2: deterministic backfitting. units: {"y": logit E1, "h": horizon, <effect>: level or None}."""
    mu: dict = {}
    ue = {k: {} for k in effets}
    n_lv = {k: {} for k in effets}
    tau2 = {k: 1.0 for k in effets}
    ys = [u["y"] for u in units]
    m0 = sum(ys) / len(ys)
    sigma2 = max(sum((y - m0) ** 2 for y in ys) / len(ys), C_TAU_MIN)
    eff = lambda u, skip=None: sum(ue[k].get(u.get(k), 0.0) for k in effets if k != skip and u.get(k) is not None)  # noqa: E731
    for _ in range(C_PASSES):
        delta = 0.0
        acc: dict = {}
        for u in units:
            acc.setdefault(u["h"], []).append(u["y"] - eff(u))
        new = {h: sum(v) / len(v) for h, v in acc.items()}
        delta = max([delta] + [abs(new[h] - mu.get(h, 0.0)) for h in new])
        mu = new
        for k in effets:
            s: dict = {}
            c: dict = {}
            for u in units:
                lv = u.get(k)
                if lv is None:
                    continue
                s[lv] = s.get(lv, 0.0) + u["y"] - mu[u["h"]] - eff(u, k)
                c[lv] = c.get(lv, 0) + 1
            lam = sigma2 / tau2[k]
            new = {lv: s[lv] / (c[lv] + lam) for lv in s}
            delta = max([delta] + [abs(new[lv] - ue[k].get(lv, 0.0)) for lv in new])
            ue[k], n_lv[k] = new, c
            if len(s) > 1:
                means = [s[lv] / c[lv] for lv in s]
                mm = sum(means) / len(means)
                var = sum((x - mm) ** 2 for x in means) / len(means)
                tau2[k] = max(C_TAU_MIN, var - sigma2 * sum(1 / c[lv] for lv in s) / len(s))
            else:
                tau2[k] = C_TAU_MIN
        res = [u["y"] - mu[u["h"]] - eff(u) for u in units]
        sigma2 = max(sum(r * r for r in res) / len(res), C_TAU_MIN)
        if delta < C_TOL:
            break
    hcount: dict = {}
    for u in units:
        hcount[u["h"]] = hcount.get(u["h"], 0) + 1
    return {"mu": mu, "u": ue, "n": n_lv, "tau2": tau2, "sigma2": sigma2, "effets": effets, "hcount": hcount}


def c_predict(m: dict, u: dict, h: int | None = None) -> dict:
    """v12 5.3: point and intervals on the logit scale, back in percent."""
    mu = m["mu"]
    if h is None or h not in mu:
        h = max(sorted(mu), key=lambda x: (m["hcount"][x], -x))
    y = mu[h]
    v = m["sigma2"]
    for k in m["effets"]:
        lv = u.get(k)
        t2 = m["tau2"][k]
        if lv is not None and lv in m["u"][k]:
            y += m["u"][k][lv]
            lam = m["sigma2"] / t2
            v += t2 * lam / (m["n"][k][lv] + lam)
        else:
            v += t2
    sd = math.sqrt(v)
    return {"e1": expit(y), "b50": (expit(y - Z50 * sd), expit(y + Z50 * sd)), "b80": (expit(y - Z80 * sd), expit(y + Z80 * sd)),
            "h": h}


def ref_horizon(fam: str, units: list[dict]) -> int:
    hs = [u["h"] for u in units]
    if C_HORIZON_REF[fam] in hs:
        return C_HORIZON_REF[fam]
    return max(sorted(set(hs)), key=lambda x: (hs.count(x), -x))


def fold_of(etab: str | None) -> int:
    return int(hashlib.sha256((C_GRAINE + str(etab or "")).encode()).hexdigest(), 16) % C_PLIS


def c_verdict(n: int, cov80: float | None, cov50: float | None, mae: float | None, mae_n: float | None) -> bool:
    """v12 5.4: >= 30 units, both coverages in their bands, no worse than the naive median."""
    if not n or None in (cov80, cov50, mae, mae_n):
        return False
    return bool(n >= C_MIN_UNITES and C_COUV80[0] <= cov80 <= C_COUV80[1] and C_COUV50[0] <= cov50 <= C_COUV50[1]
                and mae <= mae_n)


def c_test(units: list[dict], effets: tuple[str, ...]) -> dict:
    """v12 5.4: 5 folds by establishment; each fold predicted by the model fitted without it, at the unit's own horizon."""
    n = c80 = c50 = 0
    errs, naive = [], []
    for k in range(C_PLIS):
        train = [u for u in units if fold_of(u.get("etab")) != k]
        test = [u for u in units if fold_of(u.get("etab")) == k]
        if not train or not test:
            continue
        m = c_fit(train, effets)
        med = median([u["e1"] for u in train])
        for u in test:
            p = c_predict(m, u, u["h"])
            n += 1
            c80 += p["b80"][0] <= u["e1"] <= p["b80"][1]
            c50 += p["b50"][0] <= u["e1"] <= p["b50"][1]
            errs.append(abs(p["e1"] - u["e1"]))
            naive.append(abs(med - u["e1"]))
    cov80 = c80 / n if n else None
    cov50 = c50 / n if n else None
    mae = sum(errs) / n if n else None
    mae_n = sum(naive) / n if n else None
    ok = c_verdict(n, cov80, cov50, mae, mae_n)
    r = (lambda x, d=4: None if x is None else round(x, d))  # noqa: E731
    return {"n": n, "couv80": r(cov80), "couv50": r(cov50), "eam": r(mae, 3), "eam_naive": r(mae_n, 3), "accepte": ok}


# ------------------------------------------------------------------------------------------------------------ level D
def cereq_e1(rows: list[dict]) -> dict[int, float]:
    """v12 6.1: E1_Céreq(g) = taux_emploi x taux_edi / 100 at 3 years, per group code (both published)."""
    out = {}
    for r in rows:
        if r.get("horizon") == D_HORIZON and r.get("taux_emploi") is not None and r.get("taux_edi") is not None:
            out[int(r["code"])] = round(r["taux_emploi"] * r["taux_edi"] / 100, 4)
    return out


def d_groups(f: dict) -> tuple[tuple[int, ...], str]:
    """v12 6.2: (Céreq groups, the rule's name)."""
    fili = f.get("fili")
    titre = fold(f.get("titre"))
    if fili == "CPGE":
        if CPGE_SCI.search(titre):
            return (523,), "cpge_scientifique"
        if CPGE_ECO.search(titre):
            return (522,), "cpge_eco"
        return (512,), "cpge_autre"
    if fili in D_PAR_FILI:
        return D_PAR_FILI[fili], f"filiere_{fold(fili).replace(' ', '_')}"
    t = f.get("type")
    texte = " ".join(fold(x) for x in (f.get("titre"), f.get("libelle")) if x)
    n = bac_n(texte)

    def by_n(default):
        if n is None:
            return default
        return (411,) if n <= 2 else (441,) if n <= 4 else (511,)

    if t == "Formations d'art et de design":
        return ((512,) if (n is not None and n >= 5) or "dnsep" in texte else (442,)), "art_design"
    if t == "Diplômes d'université ou d'établissement":
        return by_n(D_DEFAUT), "du_de"
    if t == "Formations aux métiers de l'hôtellerie restauration":
        return by_n((413,)), "hotellerie"
    if t == "Formations aux métiers du sport":
        return ((411,) if re.search(r"\bdes?jeps\b", texte) else (321,)), "sport"
    if t in D_TYPES:
        return D_TYPES[t], "type"
    return D_DEFAUT, "niveau_seulement"


def d_test(ins: list[dict], cer: dict[int, float]) -> dict:
    """v12 6.3: the national InserSup row of five types (E1 at 30 months, earliest class publishing it) vs the Céreq group."""
    from .robustesse_socle import e1_at, years
    paires = []
    for t, g in D_PAIRES:
        nat = [r for r in ins if r.get("pid") == "all" and r.get("diplome") == "all" and r.get("type") == t
               and len(years(r.get("promo"))) == 1 and e1_at(r, 30) is not None]
        nat.sort(key=lambda r: years(r["promo"])[0])
        e_ins = round(e1_at(nat[0], 30), 4) if nat else None
        e_cer = cer.get(g)
        ecart = None if e_ins is None or e_cer is None else round(e_cer - e_ins, 3)
        paires.append({"type": t, "groupe": g, "promo": nat[0]["promo"] if nat else None, "insersup": e_ins, "cereq": e_cer,
                       "ecart": ecart})
    ok_n = sum(1 for p in paires if p["ecart"] is not None and abs(p["ecart"]) <= D_ECART_MAX)
    gaps = [abs(p["ecart"]) for p in paires if p["ecart"] is not None]
    w = max(D_W_MIN, math.ceil(max(gaps))) if len(gaps) == len(paires) else None
    return {"paires": paires, "dans_marge": ok_n, "accepte": ok_n >= D_PAIRES_OK and w is not None, "demi_largeur": w}


def _clip(x: float) -> float:
    return round(min(100.0, max(0.0, x)), 2)


# ------------------------------------------------------------------------------------------------------------ ladder
def compute(inp: dict) -> tuple[dict, dict]:
    """inp: {"forms": {code: {fili, admis, titre, libelle, type, academie, region, uai, pid, cle, discipline}},
             "cells": the socle's cells, "ins": the socle's InserSup rows, "cereq": cereq.read rows}."""
    forms, cells = inp["forms"], inp["cells"]
    out: dict = {}
    # A
    a_codes = {c for c in forms if (cells.get(c) or {}).get("e1") is not None}
    # B1 (BUT, the university's « all BUT » row)
    but_units = [(c, cells[c]["e1"], cells[c].get("variante_tous_but")) for c in sorted(a_codes) if forms[c]["fili"] == "BUT"]
    t_b1 = b_test(but_units)
    # B2 (BTS, same-title peers)
    bts_a = sorted(c for c in a_codes if forms[c]["fili"] == "BTS")
    peers_all = [(forms[c]["cle"], cells[c]["e1"], forms[c].get("academie"), forms[c].get("region"), c) for c in bts_a]
    b2_units = []
    for c in bts_a:
        peers = [(k, e, a, r) for (k, e, a, r, cc) in peers_all if cc != c]
        v = _peers_value(forms[c], peers)
        b2_units.append((c, cells[c]["e1"], None if v is None else v[0]))
    t_b2 = b_test(b2_units)
    peers_b = [(k, e, a, r) for (k, e, a, r, _) in peers_all]
    # C
    fam_units: dict = {}
    for c in sorted(a_codes):
        fam = C_FAMILLES.get(forms[c]["fili"])
        if not fam:
            continue
        f = forms[c]
        fam_units.setdefault(fam, []).append({"code": c, "e1": cells[c]["e1"], "y": logit(cells[c]["e1"]), "h": cells[c]["h"],
                                              "discipline": f.get("discipline"), "etab": f.get("etab_cle"),
                                              "region": f.get("region")})
    t_c, models, hrefs = {}, {}, {}
    for fam in sorted(set(C_FAMILLES.values())):
        us = fam_units.get(fam) or []
        if len(us) < 2:
            t_c[fam] = {"n": 0, "accepte": False}
            continue
        t_c[fam] = c_test(us, C_EFFETS[fam])
        models[fam] = c_fit(us, C_EFFETS[fam])
        hrefs[fam] = ref_horizon(fam, us)
    # D
    cer = cereq_e1(inp.get("cereq") or [])
    t_d = d_test(inp["ins"], cer)
    w = t_d["demi_largeur"]
    for c in sorted(forms):
        f = forms[c]
        cell = cells.get(c) or {}
        if c in a_codes:
            out[c] = {"niveau": "A", "e1": round(cell["e1"], 2), "h": cell.get("h"), "confiance": conf_a(cell.get("h"))}
            continue
        if f["fili"] == "BUT" and t_b1["accepte"] and cell.get("variante_tous_but") is not None:
            e = cell["variante_tous_but"]
            out[c] = {"niveau": "B", "regle": "B1", "e1": round(e, 2), "bas": _clip(e - t_b1["demi_largeur"]),
                      "haut": _clip(e + t_b1["demi_largeur"]), "confiance": CONFIANCE["B"]}
            continue
        if f["fili"] == "BTS" and t_b2["accepte"]:
            v = _peers_value(f, peers_b)
            if v is not None:
                out[c] = {"niveau": "B", "regle": "B2", "portee": v[1], "e1": round(v[0], 2), "bas": _clip(v[0] - t_b2["demi_largeur"]),
                          "haut": _clip(v[0] + t_b2["demi_largeur"]), "confiance": CONFIANCE["B"]}
                continue
        fam = C_FAMILLES.get(f["fili"])
        if fam and fam in models and t_c[fam]["accepte"]:
            p = c_predict(models[fam], {"discipline": f.get("discipline"), "etab": f.get("etab_cle"), "region": f.get("region")},
                          hrefs[fam])
            out[c] = {"niveau": "C", "famille": fam, "e1": round(p["e1"], 2), "bas": round(p["b80"][0], 2),
                      "haut": round(p["b80"][1], 2), "h": p["h"], "confiance": CONFIANCE["C"]}
            continue
        gs, rule = d_groups(f)
        vals = [cer.get(g) for g in gs]
        if t_d["accepte"] and all(v is not None for v in vals):
            lo, hi = min(vals), max(vals)
            out[c] = {"niveau": "D", "groupes": list(gs), "regle": rule, "e1": round(vals[0], 2) if len(gs) == 1 else None,
                      "bas": _clip(lo - w), "haut": _clip(hi + w), "confiance": CONFIANCE["D"]}
            continue
        why = ("d_refuse" if not t_d["accepte"] else "groupe_sans_chiffre")
        out[c] = {"niveau": None, "raison": why, "groupes": list(gs)}
    res = {"version": VERSION, "campagne": inp.get("campagne"),
           "tests": {"B1": t_b1, "B2": t_b2, "C": t_c, "D": t_d},
           "couverture": coverage(forms, out),
           "cereq": {str(k): v for k, v in sorted(cer.items())}}
    return res, {"formations": out}


def coverage(forms: dict, out: dict) -> dict:
    """v12 7: shares of the admits by level, all formations (CPGE included) and without the CPGE, by filière; reasons."""
    def share(keep):
        tot = 0.0
        lv = {k: 0.0 for k in (*NIVEAUX, "sans")}
        for c, f in forms.items():
            if not keep(f):
                continue
            a = f.get("admis") or 0
            tot += a
            lv[out[c]["niveau"] or "sans"] += a
        return {"admis": int(tot), **{k: (round(v / tot, 4) if tot else None) for k, v in lv.items()},
                "total": round(sum(v for k, v in lv.items() if k != "sans") / tot, 4) if tot else None}
    fil: dict = {}
    for c, f in forms.items():
        g = fil.setdefault(f["fili"], {"formations": 0, **{k: 0 for k in (*NIVEAUX, "sans")}})
        g["formations"] += 1
        g[out[c]["niveau"] or "sans"] += 1
    raisons: dict = {}
    for c, o in out.items():
        if o["niveau"] is None:
            k = f"{forms[c]['fili']}:{o['raison']}"
            raisons[k] = raisons.get(k, 0) + 1
    return {"toutes": share(lambda f: True), "hors_cpge": share(lambda f: f["fili"] != "CPGE"),
            "par_filiere": dict(sorted(fil.items())), "sans_chiffre": dict(sorted(raisons.items()))}


# ------------------------------------------------------------------------------------------------------------ inputs
def inputs(con, socle_inp: dict, socle_detail: dict) -> dict | None:
    """The socle's own inputs and cells (v12 3: level A IS version 11's cell), plus what the ladder needs per formation."""
    from . import carte, cereq
    from . import insertion as INS
    if not socle_inp or not socle_detail or "forms" not in socle_inp:
        return None
    session = socle_inp["campagne"]
    q = lambda s, a=(): con.execute(s, list(a)).fetchall()   # noqa: E731
    extra = {c: (form, fil, lib, uai, pid, aca, reg) for c, form, fil, lib, uai, pid, aca, reg in q(
        """SELECT cod_aff_form, any_value(form_lib_voe_acc), any_value(fil_lib_voe_acc), any_value(lib_for_voe_ins),
                  any_value(cod_uai), any_value(etablissement_id_paysage), any_value(acad_mies), any_value(region_etab_aff)
           FROM core.formation_year WHERE session = ? GROUP BY 1""", [session])}
    links = socle_inp["links"]
    forms = {}
    for c, f in socle_inp["forms"].items():
        form, fil, lib, uai, pid, aca, reg = extra.get(c, (None,) * 7)
        fili = f["fili"]
        disc = None
        if fili == "BTS":
            disc = INS.bts_key(fil)
        elif fili == "BUT":
            disc = (links["but"].get(c) or (None, None, None))[1]
        elif fili in ("Licence", "Licence_Las"):
            disc = (links["lic"].get(c) or (None, None, None))[1]
        lk_pid = ((links["lic"].get(c) or links["but"].get(c) or (None, None, None))[2]) or links["ecole"].get(c)
        forms[c] = {"fili": fili, "admis": f.get("admis") or 0, "titre": fil, "libelle": lib,
                    "type": carte.diplome_of(fili, form, fil, lib)[0], "academie": aca, "region": reg, "uai": uai,
                    "etab_cle": uai if fili == "BTS" else (pid or lk_pid), "cle": INS.bts_key(fil) if fili == "BTS" else None,
                    "discipline": disc}
    p = cereq.source_path()
    return {"campagne": session, "forms": forms, "cells": socle_detail["cellules"], "ins": socle_inp["ins"],
            "cereq": cereq.read(p) if p else []}


def build(con, textes: Path | None, socle_inp: dict | None, socle_detail: dict | None) -> dict:
    """r12_echelle (page figures) and r12_detail (zlib JSON) beside the warehouse."""
    import zlib
    inp = inputs(con, socle_inp or {}, socle_detail or {})
    if inp is None:
        res, det = {"version": VERSION, "absent": True}, {}
    else:
        res, det = compute(inp)
    blob = json.dumps(res, ensure_ascii=False, sort_keys=True)
    packed = zlib.compress(json.dumps(det, ensure_ascii=False, sort_keys=True).encode(), 9)
    key = f"v12_{VERSION}"

    def write(c, pfx):
        c.execute(f"CREATE OR REPLACE TABLE {pfx}r12_echelle (cle VARCHAR, data VARCHAR)")
        c.execute(f"INSERT INTO {pfx}r12_echelle VALUES (?, ?)", [key, blob])
        c.execute(f"CREATE OR REPLACE TABLE {pfx}r12_detail (cle VARCHAR, data BLOB)")
        c.execute(f"INSERT INTO {pfx}r12_detail VALUES (?, ?)", [key, packed])

    if textes is not None and Path(textes).exists():
        import duckdb
        from . import rapports as RP
        for t in ("r12_echelle", "r12_detail"):
            con.execute(f"DROP TABLE IF EXISTS core.{t}")
        RP._texts_con.cache_clear()
        tc = duckdb.connect(str(textes))
        try:
            write(tc, "")
            tc.execute("CHECKPOINT")
        finally:
            tc.close()
    else:
        write(con, "core.")
    return {"v12": not res.get("absent")}


def _read(table: str, con=None):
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
            from . import robustesse as RJ
            c, p = RJ._src(con)
            if c is None:
                return None
        row = c.execute(f"SELECT data FROM {p}{table} WHERE cle = ?", [f"v12_{VERSION}"]).fetchone()
    except Exception:  # noqa: BLE001
        return None
    return row[0] if row else None


def stored(con=None) -> dict | None:
    d = _read("r12_echelle", con)
    return json.loads(d) if d else None


def detail(con=None) -> dict | None:
    import zlib
    d = _read("r12_detail", con)
    return json.loads(zlib.decompress(d)) if d else None
