"""Red team of pre-registration v13 in shadow (`suptracker/robustesse_echelle13.py`): the second ladder, up to every formation.

  EK1 wiring: built right after version 12's ladder, with the same inputs; read by the method page only, printed after v12's.
  EK2 constants = the deposited text of pre-registration v13 (one-sided bands, pooled schools, D test), its digest published.
  EK3 the one-sided C verdict on a case table (a band too wide is no longer a refusal; every lower bound still refuses).
  EK4 pooled schools: both school filières in one family « ecoles », discipline = the filière; the C test of every other family
      equals version 12's (same folds, same units).
  EK5 D correction by an own leave-one-out: δ = median of five gaps, r_k against the median of the four others, 4 of 5 within
      10 points, w = max(5, ceil(max |r_k|)); one group = a point minus δ, several = a range; bounds clipped to [0, 100].
  EK6 the ladder by an own oracle on version 12's crafted world, every test forced accepted then forced refused.
  EK7 coverage: every formation once, shares add up, CPGE in « toutes » only.
  EK8 method page: sentences follow the stored tests, say « exploratoire », escaped, <= 30 words, no « vrais chiffres ».
  EK9 real data: stored block of this version; A = version 12's A; C of bts/but/licence = version 12's; D re-derived from
      version 12's stored pairs; coverage re-derived; every level from an accepted test.
  EK10 mutation test: every seeded bug is caught.

Run: python scripts/redteam_echelle13.py [--real]
"""
from __future__ import annotations

import argparse
import hashlib
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import redteam_echelle as RT12  # noqa: E402  (its crafted world, own groups, own median, module loader)

SRC = {"e": ROOT / "suptracker" / "robustesse_echelle13.py", "mr": ROOT / "suptracker" / "methode_robustesse.py",
       "build": ROOT / "suptracker" / "build.py"}
DOC = ROOT / "docs" / "robustesse" / "preenregistrement-v13.md"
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
        self.E = RT12.load(SRC["e"], "suptracker.robustesse_echelle13_rt", self.src["e"])
        self.MR = RT12.load(SRC["mr"], "suptracker.methode_robustesse_rt13", self.src["mr"])
        self.MR.R13 = self.E


def own_verdict(n, c80, c50, mae, naive):
    return n is not None and n >= 30 and None not in (c80, c50, mae, naive) and c80 >= 0.72 and c50 >= 0.42 and mae <= naive


def own_d(gaps):
    s = sorted(gaps)
    delta = s[2]
    res = []
    for i, g in enumerate(gaps):
        o = sorted(gaps[:i] + gaps[i + 1:])
        res.append(g - (o[1] + o[2]) / 2)
    ok = sum(1 for r in res if abs(r) <= 10)
    w = max(5, math.ceil(max(abs(r) for r in res)))
    return delta, res, ok, w


def clip(x):
    return round(min(100.0, max(0.0, x)), 2)


# -------------------------------------------------------------------------------------------------------------- checks
@check("EK1 wiring: built after version 12's ladder with the same inputs; read by the method page only")
def ek1(c: Ctx):
    b = c.src["build"]
    i12 = b.find('robustesse_echelle.build(con, rapports.textes_path(db_path), socle.get("inp"), socle.get("detail"))')
    i13 = b.find('robustesse_echelle13.build(con, rapports.textes_path(db_path), socle.get("inp"), socle.get("detail"))')
    ist = b.find("search.persist(con)")
    if min(i12, i13) < 0 or not i12 < i13 < ist:
        return False, f"build order: v12 {i12}, v13 {i13}"
    if "{echelle_html()}\n{echelle13_html()}" not in c.src["mr"]:
        return False, "the method page does not print version 13 after version 12"
    bad = []
    for p in (ROOT / "suptracker").rglob("*.py"):
        # observee.py (pre-registration v49, owner 2026-12-15): refits version 13's level-C model on the licences' leavers, ONCE, by a
        # script; the page reads only the frozen file
        if p.name in ("robustesse_echelle13.py", "robustesse_echelle14.py", "methode_robustesse.py", "build.py", "observee.py"):
            continue
        t = p.read_text()
        if "robustesse_echelle13" in t or "r13_echelle" in t or "r13_detail" in t:
            bad.append(p.name)
    for p in (ROOT / "suptracker" / "static").glob("*.js"):
        if re.search(r"robustesse_echelle13|r13_", p.read_text()):
            bad.append(p.name)
    return not bad, f"read outside the method page: {bad}" if bad else "after version 12; read only by the method page"


@check("EK2 constants = the deposited text of pre-registration v13; digest published")
def ek2(c: Ctx):
    E = c.E
    from suptracker import methode_robustesse as M
    doc = DOC.read_text()
    got = hashlib.sha256(DOC.read_bytes()).hexdigest()
    pub = [v for v in M.PREENREGISTREMENT if v[0] == "13"]
    errs = []
    if not pub or pub[0][3] != got or pub[0][2] != "docs/robustesse/preenregistrement-v13.md":
        errs.append("digest not published")
    for txt in ("couverture à 80 % **au moins 0,72**", "50 % **au moins 0,42**", "Il n'y a plus de borne haute",
                "discipline = la filière", "Horizon de référence : 30 mois", "δ = la **médiane** des cinq écarts",
                "δ₋k = la médiane des quatre **autres** écarts", "|r_k| ≤ 10 points pour au moins 4 des 5 paires",
                "arrondi au point supérieur, au moins 5 points", "borné à [0, 100]", "version `rm13`",
                "`r13_echelle`", "« en attente de Génération 2021 par diplôme »"):
        if txt not in doc:
            errs.append(f"text lacks {txt!r}")
    want = {"C_COUV80_MIN": 0.72, "C_COUV50_MIN": 0.42, "C_MIN_UNITES": 30, "D_ECART_MAX": 10.0, "D_PAIRES_OK": 4,
            "D_W_MIN": 5.0, "VERSION": "rm13", "CONFIRMATION": "en attente de Génération 2021 par diplôme"}
    for k, v in want.items():
        if getattr(E, k) != v:
            errs.append(f"{k} = {getattr(E, k)!r}, the text says {v!r}")
    if E.C_HORIZON_REF != {"bts": 12, "but": 18, "licence": 30, "ecoles": 30}:
        errs.append("reference horizons")
    if E.DOC != "docs/robustesse/preenregistrement-v13.md":
        errs.append("DOC path")
    return not errs, "; ".join(errs[:6]) or "every frozen number read from the text; digest published"


@check("EK3 one-sided C verdict: a band too wide no longer refuses; every lower bound still does")
def ek3(c: Ctx):
    E = c.E
    cases = [(30, 0.72, 0.42, 5, 5), (29, 0.8, 0.5, 5, 6), (100, 0.95, 0.70, 5, 6), (100, 0.7199, 0.5, 5, 6),
             (100, 0.8, 0.4199, 5, 6), (100, 0.8, 0.5, 6.01, 6), (100, 0.99, 0.99, 1, 2), (100, None, 0.5, 5, 6),
             (0, 0.8, 0.5, 5, 6), (3277, 0.9393, 0.6155, 7.959, 8.695), (304, 0.875, 0.6447, 5.723, 6.729)]
    errs = [f"{x}: {E.c_verdict(*x)} vs {own_verdict(*x)}" for x in cases if bool(E.c_verdict(*x)) != bool(own_verdict(*x))]
    return not errs, "; ".join(errs[:6]) or f"{len(cases)} cases"


@check("EK4 pooled schools: one family, discipline = filière; the other families' C test = version 12's")
def ek4(c: Ctx):
    E = c.E
    from suptracker import robustesse_echelle as E12
    errs = []
    if E.C_FAMILLES.get("Ecole d'Ingénieur") != "ecoles" or E.C_FAMILLES.get("Ecole de Commerce") != "ecoles":
        errs.append("schools not pooled")
    for fi, fam in E12.C_FAMILLES.items():
        if fi not in ("Ecole d'Ingénieur", "Ecole de Commerce") and E.C_FAMILLES.get(fi) != fam:
            errs.append(f"{fi}: family {E.C_FAMILLES.get(fi)} vs v12 {fam}")
    for fi in ("Ecole d'Ingénieur", "Ecole de Commerce"):
        if E.discipline({"fili": fi, "discipline": "autre"}) != fi:
            errs.append(f"{fi}: discipline not the filière")
    if E.discipline({"fili": "BTS", "discipline": "x"}) != "x":
        errs.append("a BTS loses its discipline")
    # a crafted world with schools: other families' tests equal v12's
    inp = RT12.world()
    import random
    rng = random.Random(7)
    for i in range(60):
        fi = "Ecole d'Ingénieur" if i % 3 else "Ecole de Commerce"
        code = f"Q{i:03d}"
        inp["forms"][code] = {"fili": fi, "admis": 40, "titre": fi, "libelle": fi, "type": fi, "academie": "Aca1", "region": f"R{i % 2}",
                              "uai": f"S{i % 12}", "etab_cle": f"S{i % 12}", "cle": None, "discipline": None}
        inp["cells"][code] = {"e1": (78 if fi == "Ecole d'Ingénieur" else 70) + rng.uniform(-6, 6), "h": 30}
    r13, d13 = E.compute(inp)
    r12, _ = E12.compute(inp)
    for fam in ("bts", "but", "licence"):
        a, b = r13["tests"]["C"].get(fam, {}), r12["tests"]["C"].get(fam, {})
        for k in ("n", "couv80", "couv50", "eam", "eam_naive"):
            if a.get(k) != b.get(k):
                errs.append(f"{fam} {k}: {a.get(k)} vs v12 {b.get(k)}")
    ec = r13["tests"]["C"].get("ecoles", {})
    if ec.get("n") != 61:  # 60 crafted + I001
        errs.append(f"ecoles tested on {ec.get('n')} units, want 61")
    if "ingenieur" in r13["tests"]["C"] or "commerce" in r13["tests"]["C"]:
        errs.append("a separate school family remains")
    want = own_verdict(ec.get("n"), ec.get("couv80"), ec.get("couv50"), ec.get("eam"), ec.get("eam_naive"))
    if bool(ec.get("accepte")) != bool(want):
        errs.append("ecoles verdict")
    for code in ("I002",):
        g = d13["formations"][code]
        if ec.get("accepte") and (g.get("niveau") != "C" or g.get("famille") != "ecoles"):
            errs.append(f"{code}: {g.get('niveau')} {g.get('famille')}")
    return not errs, "; ".join(errs[:6]) or f"schools pooled ({ec.get('n')} units); bts, but, licence = version 12"


def gaps_world(gaps):
    """A crafted national table whose five pairs have the given Céreq - InserSup gaps (Céreq fixed, InserSup moved)."""
    from suptracker import robustesse_echelle as E12
    inp = RT12.world()
    cer = E12.cereq_e1(inp["cereq"])
    ins = []
    for (t, g), gap in zip(dict(E12.D_PAIRES).items(), gaps):
        ins.append({"pid": "all", "diplome": "all", "type": t, "promo": "2019", "tx_sal_30": cer[g] - gap, "tx_stable_30": 100.0,
                    "tx_ns_30": 0.0})
    inp["ins"] = ins
    return inp, cer


@check("EK5 D correction by an own leave-one-out (δ, residuals, 4 of 5, w), points and ranges, clipped")
def ek5(c: Ctx):
    E = c.E
    errs = []
    for gaps in ([6.236, 19.241, 16.86, 12.607, 21.228], [10, 10, 10, 10, 10], [0, 30, 1, 2, 3], [5, 40, 50, 60, 6],
                 [-3, 2, 8, 1, 4], [12, 1, 23, 9, 15]):
        inp, cer = gaps_world(gaps)
        t = E.d_test(inp["ins"], cer)
        got_gaps = [p["ecart"] for p in t["paires"]]
        if any(abs(a - b) > 1e-3 for a, b in zip(got_gaps, gaps)):
            errs.append(f"gaps {got_gaps} vs {gaps}")
            continue
        delta, res, ok, w = own_d(gaps)
        if abs(t["delta"] - delta) > 1e-3 or t["dans_marge"] != ok or t["demi_largeur"] != w or t["accepte"] != (ok >= 4):
            errs.append(f"{gaps}: {t['delta']},{t['dans_marge']},{t['demi_largeur']},{t['accepte']} vs {delta},{ok},{w},{ok >= 4}")
        for p, r in zip(t["paires"], res):
            if abs(p["residu"] - r) > 1e-3:
                errs.append(f"{gaps}: residual {p['residu']} vs {r}")
        if t["confirmation"] != "en attente de Génération 2021 par diplôme":
            errs.append("confirmation")
        # the levels D: point / range minus δ, clipped
        if t["accepte"]:
            res13, det = E.compute(inp)
            for code, g in det["formations"].items():
                if g.get("niveau") != "D":
                    continue
                gs = RT12.own_groups(inp["forms"][code])
                vals = [clip(cer[x] - delta) for x in gs]
                if len(gs) == 1 and abs(g["e1"] - vals[0]) > 0.011:
                    errs.append(f"{code}: D {g['e1']} vs {vals[0]}")
                if len(gs) > 1 and g.get("e1") is not None:
                    errs.append(f"{code}: a range has a point")
                if abs(g["bas"] - clip(min(vals) - w)) > 0.011 or abs(g["haut"] - clip(max(vals) + w)) > 0.011:
                    errs.append(f"{code}: D [{g['bas']}, {g['haut']}] vs [{clip(min(vals) - w)}, {clip(max(vals) + w)}]")
                if g.get("confiance") != "faible":
                    errs.append(f"{code}: confidence {g.get('confiance')}")
    # a missing pair refuses
    inp, cer = gaps_world([1, 2, 3, 4, 5])
    inp["ins"] = inp["ins"][:4]
    if E.d_test(inp["ins"], cer)["accepte"]:
        errs.append("accepted with a missing pair")
    return not errs, "; ".join(errs[:6]) or "six gap tables and a missing pair"


def oracle(E, inp, tests, delta):
    forms, cells = inp["forms"], inp["cells"]
    cer = {r["code"]: r["taux_emploi"] * r["taux_edi"] / 100 for r in inp["cereq"] if r["horizon"] == 3}
    a = {k for k in forms if (cells.get(k) or {}).get("e1") is not None}
    bts = [k for k in a if forms[k]["fili"] == "BTS"]
    out = {}
    for k, f in forms.items():
        cell = cells.get(k) or {}
        if k in a:
            out[k] = ("A", round(cell["e1"], 2))
            continue
        if f["fili"] == "BUT" and tests["B1"]["accepte"] and cell.get("variante_tous_but") is not None:
            out[k] = ("B", round(cell["variante_tous_but"], 2))
            continue
        if f["fili"] == "BTS" and tests["B2"]["accepte"]:
            got = None
            for scope in ("academie", "region", None):
                vals = [cells[x]["e1"] for x in bts if forms[x]["cle"] == f["cle"]
                        and (scope is None or (forms[x][scope] is not None and forms[x][scope] == f[scope]))]
                if len(vals) >= 3:
                    got = RT12.own_median(vals)
                    break
            if got is not None:
                out[k] = ("B", round(got, 2))
                continue
        fam = {"BTS": "bts", "BUT": "but", "Licence": "licence", "Licence_Las": "licence", "Ecole d'Ingénieur": "ecoles",
               "Ecole de Commerce": "ecoles"}.get(f["fili"])
        if fam and tests["C"].get(fam, {}).get("accepte"):
            out[k] = ("C", None)
            continue
        gs = RT12.own_groups(f)
        if tests["D"]["accepte"] and all(g in cer for g in gs):
            out[k] = ("D", clip(cer[gs[0]] - delta) if len(gs) == 1 else None)
            continue
        out[k] = (None, None)
    return out


@check("EK6 the ladder by an own oracle, every test forced accepted then forced refused")
def ek6(c: Ctx):
    E = c.E
    from suptracker import robustesse_echelle as E12
    errs = []
    for acc in (True, False):
        inp = RT12.world()
        saved_b, saved_c, saved_d = E12.b_test, E.c_test, E.d_test
        E12.b_test = lambda units, a=acc: {"n": 99, "accepte": a, "demi_largeur": 7, "eam": 1, "eam_naive": 2}
        E.c_test = lambda units, eff, a=acc: {"n": 99, "accepte": a}
        E.d_test = lambda ins, cer, a=acc, f=saved_d: {**f(ins, cer), "accepte": a, "demi_largeur": 6}
        try:
            res, det = E.compute(inp)
        finally:
            E12.b_test, E.c_test, E.d_test = saved_b, saved_c, saved_d
        tests = res["tests"]
        want = oracle(E, inp, tests, tests["D"]["delta"])
        got = det["formations"]
        for code, (lv, val) in want.items():
            g = got.get(code) or {}
            if g.get("niveau") != lv:
                errs.append(f"{'acc' if acc else 'ref'} {code}: level {g.get('niveau')} vs {lv}")
                continue
            if val is not None and abs((g.get("e1") if g.get("e1") is not None else -1) - val) > 0.011:
                errs.append(f"{code}: {g.get('e1')} vs {val}")
            if lv == "C" and not (g["bas"] <= g["e1"] <= g["haut"]):
                errs.append(f"{code}: C point outside its interval")
            if lv is None and not g.get("raison"):
                errs.append(f"{code}: no reason")
            conf = {"B": "moyenne", "C": "réduite", "D": "faible"}.get(lv)
            if lv == "A":
                h = inp["cells"][code]["h"]
                conf = "élevée" if h >= 30 else "moyenne" if h >= 18 else "réduite"
            if lv and g.get("confiance") != conf:
                errs.append(f"{code}: confidence {g.get('confiance')} vs {conf}")
        if acc and not any(v[0] == "D" for v in want.values()):
            errs.append("the crafted world never reaches level D")
    return not errs, "; ".join(errs[:6]) or "levels, values and confidence words = the oracle, both ways"


@check("EK7 coverage: every formation once, shares add up, CPGE in « toutes » only")
def ek7(c: Ctx):
    E = c.E
    inp = RT12.world()
    res, det = E.compute(inp)
    out, forms = det["formations"], inp["forms"]
    errs = []
    if set(out) != set(forms):
        errs.append("formations differ")
    cv = res["couverture"]
    tot = sum(f["admis"] for f in forms.values())
    for lv in ("A", "B", "C", "D"):
        s = sum(forms[k]["admis"] for k, o in out.items() if o["niveau"] == lv) / tot
        if abs(s - cv["toutes"][lv]) > 1e-4:
            errs.append(f"{lv}: {cv['toutes'][lv]} vs {s:.4f}")
    if abs(sum(cv["toutes"][lv] for lv in ("A", "B", "C", "D")) + cv["toutes"]["sans"] - 1) > 2e-4:
        errs.append("shares do not add up")
    hc = sum(f["admis"] for f in forms.values() if f["fili"] != "CPGE")
    if cv["hors_cpge"]["admis"] != hc:
        errs.append("admits outside CPGE")
    return not errs, "; ".join(errs[:6]) or f"{len(out)} formations, shares add up"


def stored_like(E, acc=True):
    inp, _ = gaps_world([6.236, 19.241, 16.86, 12.607, 21.228] if acc else [0, 30, 1, 40, 3])
    res, _ = E.compute(inp)
    return res


@check("EK8 method page: sentences follow the stored tests; exploratory said; escaped; <= 30 words")
def ek8(c: Ctx):
    E, MR = c.E, c.MR
    errs = []
    saved = E.stored
    try:
        for acc in (True, False):
            r = stored_like(E, acc)
            r["tests"]["D"]["paires"][0]["type"] = "<b>x</b>"
            E.stored = lambda con=None, r=r: r
            h = MR.echelle13_html()
            t = text(h)
            d = r["tests"]["D"]
            if d["accepte"] != acc:
                errs.append(f"crafted D verdict {d['accepte']} for acc={acc}")
            if ("Le niveau D est retenu." in t) != d["accepte"] or ("Le niveau D n'est pas retenu." in t) == d["accepte"]:
                errs.append("D verdict sentence")
            if f"{d['dans_marge']} {'y est' if d['dans_marge'] < 2 else 'y sont'}." not in t:
                errs.append("D count sentence")
            if MR.fr(d["delta"]) + " points" not in t:
                errs.append("δ not printed")
            if d["accepte"] and f"s'étend de {MR.fr(d['demi_largeur'], 0)} points" not in t:
                errs.append("w not printed")
            if d["accepte"] and "Génération 2021" not in t:
                errs.append("confirmation not said")
            if "exploratoire" not in t:
                errs.append("exploratory not said")
            if "<b>x</b>" in h:
                errs.append("not escaped")
            if f"Au total, {MR.pct(r['couverture']['toutes']['total'])}" not in t:
                errs.append("total")
            for fam, ct in r["tests"]["C"].items():
                if ct.get("n") and MR.ECHELLE_FAMILLES[fam] not in t:
                    errs.append(f"family {fam} missing")
            if f"au moins {MR.pct(E.C_COUV80_MIN)}" not in t or f"au moins {MR.pct(E.C_COUV50_MIN)}" not in t:
                errs.append("C lower bounds not printed")
            if re.search(r"chances?|probabilit", t, re.I):
                errs.append("a chance named")
            if "vrais chiffres" in t:
                errs.append("« vrais chiffres »")
            prose = re.sub(r"<[^>]+>", " ", re.sub(r"(?i)</(?:summary|h[1-6])>", " . ", re.sub(r"(?s)<table\b.*?</table>", " ", h)))
            long = [x for x in re.split(r"(?<=[.!?:])\s+", " ".join(prose.split())) if len(x.split()) > 30]
            if long:
                errs.append(f"sentence over 30 words: {long[0][:60]}")
    finally:
        E.stored = saved
    return not errs, "; ".join(errs[:6]) or "verdicts, δ, w, exploratory, confirmation, escaping, sentence length"


@check("EK9 real data: stored block; A, C (bts, but, licence) and D pairs = version 12's; coverage re-derived")
def ek9(c: Ctx):
    if not c.real:
        return True, "skipped (crafted mode)"
    import duckdb
    from suptracker import config, robustesse_echelle as E12
    E = c.E
    r, d, r12, d12 = E.stored(), E.detail(), E12.stored(), E12.detail()
    if not r or not d or not r12 or not d12:
        return False, "no stored block (run the data workflow on the branch)"
    if r.get("version") != E.VERSION:
        return False, f"stored version {r.get('version')}"
    out, o12 = d["formations"], d12["formations"]
    errs = []
    if set(out) != set(o12):
        errs.append(f"{len(set(out) ^ set(o12))} formations differ from version 12")
    for k, o in out.items():
        a = o12.get(k) or {}
        if (o["niveau"] == "A") != (a.get("niveau") == "A") or (o["niveau"] == "A" and o["e1"] != a.get("e1")):
            errs.append(f"{k}: A differs from version 12")
        if o["niveau"] in ("C", "D") and not (o["bas"] <= (o["e1"] if o["e1"] is not None else o["bas"]) <= o["haut"]):
            errs.append(f"{k}: point outside its interval")
        if o["niveau"] == "B" and not r["tests"][o["regle"]]["accepte"]:
            errs.append(f"{k}: B from a refused rule")
        if o["niveau"] == "C" and not r["tests"]["C"][o["famille"]]["accepte"]:
            errs.append(f"{k}: C from a refused family")
        if o["niveau"] == "D" and not r["tests"]["D"]["accepte"]:
            errs.append(f"{k}: D while refused")
    for fam in ("bts", "but", "licence"):
        a, b = r["tests"]["C"].get(fam, {}), r12["tests"]["C"].get(fam, {})
        if any(a.get(x) != b.get(x) for x in ("n", "couv80", "couv50", "eam", "eam_naive")):
            errs.append(f"C {fam} differs from version 12")
        if bool(a.get("accepte")) != bool(own_verdict(a.get("n"), a.get("couv80"), a.get("couv50"), a.get("eam"), a.get("eam_naive"))):
            errs.append(f"C {fam} verdict")
    ec = r["tests"]["C"].get("ecoles", {})
    n12 = sum(r12["tests"]["C"].get(f, {}).get("n") or 0 for f in ("ingenieur", "commerce"))
    if ec.get("n") is None or ec["n"] < n12:
        errs.append(f"ecoles tested on {ec.get('n')} units, fewer than v12's {n12}")
    gaps = [p["ecart"] for p in r12["tests"]["D"]["paires"]]
    if [p["ecart"] for p in r["tests"]["D"]["paires"]] != gaps:
        errs.append("D pairs differ from version 12")
    elif None not in gaps:
        delta, res, ok, w = own_d(gaps)
        t = r["tests"]["D"]
        if abs(t["delta"] - delta) > 1e-3 or t["dans_marge"] != ok or t["demi_largeur"] != w or t["accepte"] != (ok >= 4):
            errs.append(f"D test: {t['delta']},{t['dans_marge']},{t['demi_largeur']} vs {delta},{ok},{w}")
    con = duckdb.connect(str(config.DB_PATH), read_only=True)
    s = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
    adm = dict(con.execute("SELECT cod_aff_form, sum(acc_tot) FROM core.formation_year WHERE session = ? GROUP BY 1", [s]).fetchall())
    tot = sum(v or 0 for v in adm.values())
    for lv in ("A", "B", "C", "D"):
        share = sum(adm[k] or 0 for k, o in out.items() if o["niveau"] == lv and k in adm) / tot
        if abs(share - (r["couverture"]["toutes"][lv] or 0)) > 1e-4:
            errs.append(f"coverage {lv}: {r['couverture']['toutes'][lv]} vs {share:.4f}")
    return not errs, "; ".join(errs[:6]) or (f"{len(out)} formations; {r['couverture']['toutes']['total']} of the admits "
                                             f"(CPGE included) have a figure; D δ {r['tests']['D']['delta']}")


MUTANTS = [  # (file, name, old, new, checks expected to catch it)
    ("e", "C upper band back", "cov80 >= C_COUV80_MIN and cov50 >= C_COUV50_MIN",
     "C_COUV80_MIN <= cov80 <= 0.88 and C_COUV50_MIN <= cov50 <= 0.58", {"EK3"}),
    ("e", "C 80 % bound 0.70", "C_COUV80_MIN = 0.72", "C_COUV80_MIN = 0.70", {"EK2", "EK3"}),
    ("e", "C 50 % bound 0.45", "C_COUV50_MIN = 0.42", "C_COUV50_MIN = 0.45", {"EK2", "EK3"}),
    ("e", "C no naive comparison", " and mae <= mae_n)", ")", {"EK3"}),
    ("e", "schools apart", '"Ecole de Commerce": "ecoles"}', '"Ecole de Commerce": "commerce"}', {"EK4"}),
    ("e", "schools keep v12's discipline", 'return f["fili"] if f["fili"] in FILI_ECOLES else f.get("discipline")',
     'return f.get("discipline")', {"EK4"}),
    ("e", "school horizon 24", '"licence": 30, "ecoles": 30}', '"licence": 30, "ecoles": 24}', {"EK2"}),
    ("e", "δ mean", "    delta = E12.median(gaps)", "    delta = sum(gaps) / len(gaps)", {"EK5"}),
    ("e", "residual against all five", '        others = gaps[:i] + gaps[i + 1:]', '        others = gaps', {"EK5"}),
    ("e", "w unrounded", "w = max(D_W_MIN, math.ceil(max(res)))", "w = max(D_W_MIN, max(res))", {"EK5"}),
    ("e", "D 3 of 5", '"accepte": ok_n >= D_PAIRES_OK', '"accepte": ok_n >= 3', {"EK5"}),
    ("e", "D uncorrected", "corr = [E12._clip(v - delta) for v in vals]", "corr = [E12._clip(v) for v in vals]", {"EK5", "EK6"}),
    ("e", "range given a point", '"e1": corr[0] if len(gs) == 1 else None,', '"e1": corr[0],', {"EK5"}),
    ("e", "D range without w", '"bas": E12._clip(min(corr) - w), "haut": E12._clip(max(corr) + w)',
     '"bas": E12._clip(min(corr)), "haut": E12._clip(max(corr))', {"EK5"}),
    ("e", "C before B", '        if f["fili"] == "BTS" and t_b2["accepte"]:', '        if False:', {"EK6"}),
    ("e", "D before C", '        if fam and fam in models and t_c[fam]["accepte"]:', '        if False:', {"EK6"}),
    ("e", "confirmation dropped", 'CONFIRMATION = "en attente de Génération 2021 par diplôme"', 'CONFIRMATION = ""', {"EK2", "EK5", "EK8"}),
    ("mr", "D verdict fixed", 'verdict = "Le niveau D est retenu." if d["accepte"] else "Le niveau D n\'est pas retenu."',
     'verdict = "Le niveau D est retenu."', {"EK8"}),
    ("mr", "exploratory not said", "Il est donc exploratoire.", "Il est donc confirmé.", {"EK8"}),
    ("mr", "v13 not escaped", 'f"<tr><td data-label=\\"Diplôme\\">{esc(ECHELLE_CEREQ.get(q_[\'type\'], q_[\'type\']))}</td>"\n'
     '                        f"<td data-label=\\"Écart\\">',
     'f"<tr><td data-label=\\"Diplôme\\">{ECHELLE_CEREQ.get(q_[\'type\'], q_[\'type\'])}</td>"\n'
     '                        f"<td data-label=\\"Écart\\">', {"EK8"}),
    ("mr", "one long sentence", "Le type d'école y joue le rôle de la \"\n               \"discipline.",
     "Le type d'école, qu'il s'agisse d'une école d'ingénieurs ou d'une école de commerce, publique ou \"\n               \"privée, grande ou petite, ancienne ou récente, y joue exactement le même rôle que la discipline dans le modèle.", {"EK8"}),
    ("mr", "section not printed", "{echelle_html()}\n{echelle13_html()}", "{echelle_html()}", {"EK1"}),
    ("build", "not built", '        robustesse_echelle13.build(con,', '        (lambda *a: None)(con,', {"EK1"}),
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


@check("EK10 mutation test: every seeded bug is caught")
def ek10(c: Ctx):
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
