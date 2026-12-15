"""Red team of pre-registration v50 (owner 2026-12-15: today's public data, the gate kept open, a confidence index).

PV1  the confidence index (v50 4.2, 4.3), re-derived by hand on a grid with its edges; a formation never above the overall index.
PV2  the gate (v50 4.1): coverage >= 60 % and T4 open it, the T3 of the day never closes it; A when A passes v46's rule, else B;
     the overall index is the retained classement's.
PV3  the windows (v50 2): every promotion from 2019 the warehouse holds, InserSup for E1 and the salary, Inserjeunes for the BTS
     (crafted rows; the real warehouse with --real).
PV4  the frozen file: its digest the frozen one, v50's digest inside; each formation's index re-derived from its stability; the
     counts per level; the gate re-derived from the stored T3; the per-formation stabilities average to the overall measure.
PV5  the page: the v50 block says « données déjà vues », the open gate, the retained classement and the index; nothing a stored
     string could inject; no chance, no probability of admission.
Mutants: each seeded bug must be caught.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from suptracker import methode_robustesse as M          # noqa: E402
from suptracker import robustesse_v16 as V              # noqa: E402

CHECKS = []
NIV = ("faible", "moyenne", "élevée")


def check(name):
    def deco(f):
        CHECKS.append((name, f))
        return f
    return deco


def ens_hand(st, dx):
    if st >= 0.90 and dx <= 0.01:
        return "élevée"
    if st >= 0.85 and dx <= 0.02:
        return "moyenne"
    return "faible"


def form_hand(st, dx, ens):
    n = "élevée" if (st >= 0.90 and dx <= 0.01) else "moyenne" if (st >= 0.70 and dx <= 0.05) else "faible"
    return NIV[min(NIV.index(n), NIV.index(ens))]


@check("PV1 confidence index: overall and per formation, edges included, never above the overall index")
def pv1(c):
    bad = []
    grid_st = (0.0, 0.69, 0.70, 0.8499, 0.85, 0.8999, 0.90, 0.95, 1.0)
    grid_dx = (0.0, 0.01, 0.0101, 0.02, 0.0201, 0.05, 0.0501, 0.2)
    for st in grid_st:
        for dx in grid_dx:
            e = V.confiance_ensemble_v50({"stables": st, "deux_classes": dx})
            if e != ens_hand(st, dx):
                bad.append(("ensemble", st, dx, e))
            for ens in NIV:
                f = V.confiance_formation_v50(st, dx, ens)
                if f != form_hand(st, dx, ens):
                    bad.append(("formation", st, dx, ens, f))
    return not bad, f"{len(grid_st) * len(grid_dx)} points; {bad[:4]}"


def t3_fake(a_st, a_dx, b_st, b_dx):
    lec = lambda st, dx: {"stables": st, "deux_classes": dx, "reussi": st >= 0.9 and dx <= 0.01}  # noqa: E731
    return {"lecture": lec(a_st, a_dx), "B": {"lecture": lec(b_st, b_dx)}}


@check("PV2 gate: coverage and T4 open it, T3 never closes it; A if A passes else B; the kept classement's index")
def pv2(c):
    bad = []
    t4 = {"porte_t4": {"reussie": True}}
    cases = [  # (coverage, t4, t3, open, classement, confiance)
        (0.60, t4, t3_fake(0.95, 0.0, 0.80, 0.03), True, "A", "élevée"),
        (0.60, t4, t3_fake(0.88, 0.022, 0.9125, 0.0132), True, "B", "moyenne"),
        (0.61, t4, t3_fake(0.50, 0.3, 0.60, 0.2), True, "B", "faible"),
        (0.59, t4, t3_fake(0.95, 0.0, 0.95, 0.0), False, "A", "élevée"),
        (0.80, {"porte_t4": {"reussie": False}}, t3_fake(0.95, 0.0, 0.95, 0.0), False, "A", "élevée"),
        (None, t4, t3_fake(0.95, 0.0, 0.95, 0.0), False, "A", "élevée"),
    ]
    for cov, res, t3, ouv, cl, conf in cases:
        p = V.porte_v50(cov, res, t3)
        if (p["franchie"], p["classement"], p["confiance"]) != (ouv, cl, conf):
            bad.append((cov, p))
    if V.porte_v50(0.9, t4, None)["franchie"]:
        bad.append("open without a T3 of the day")
    return not bad, f"{len(cases)} cases; {bad[:3]}"


@check("PV3 windows: every promotion from 2019 held, InserSup for E1 and salary, Inserjeunes for the BTS")
def pv3(c):
    r = {"insersup": [{"t": t} for t in (2017, 2018, 2019, 2021, 2024, None)],
         "inserjeunes": [{"t": t} for t in (2018, 2020, 2023)]}
    f = V.fenetres_v50(r)
    bad = []
    if any(f["e1"][h] != (2019, 2021, 2024) or f["salaire"][h] != (2019, 2021, 2024) for h in V.H_PROFILS):
        bad.append(("insersup", f["e1"]))
    if f["bts"] != (2020, 2023):
        bad.append(("bts", f["bts"]))
    info = ""
    if c.real:
        import duckdb
        from suptracker import config
        con = duckdb.connect(str(config.DB_PATH), read_only=True)
        rr = V.rows(con)
        fr_ = V.fenetres_v50(rr)
        held = sorted({d["t"] for d in rr["insersup"] if d["t"] and d["t"] >= 2019})
        if list(fr_["e1"][30]) != held or min(fr_["e1"][30]) != 2019:
            bad.append(("real", fr_["e1"][30], held))
        info = f" real E1 window {fr_['e1'][30]}, BTS {fr_['bts']}"
    return not bad, f"{bad[:3]}{info}"


def stored_file():
    p = ROOT / V.PORTE_V50_JSON
    if V.EMPREINTE_PORTE_V50 is None:
        return None, "not computed yet (no digest)"
    if not p.exists() or hashlib.sha256(p.read_bytes()).hexdigest() != V.EMPREINTE_PORTE_V50:
        return False, "the frozen file is missing or differs from its digest"
    return json.loads(p.read_text()), ""


@check("PV4 frozen file: digests, each index re-derived, counts, gate re-derived, stabilities average to the overall measure")
def pv4(c):
    d, why = stored_file()
    if d is None:
        return True, why
    if d is False:
        return False, why
    bad = []
    publies = {e[0]: e[3] for e in M.PREENREGISTREMENT}
    if d["preenregistrement"] != {"version": "50", "empreinte": publies.get("50")}:
        bad.append("pre-registration digest inside")
    pt = d["porte"]
    again = V.porte_v50(pt["couverture"], {"porte_t4": {"reussie": pt["t4_ok"]}}, d["t3"])
    if {k: again[k] for k in ("franchie", "classement", "confiance")} != {k: pt[k] for k in ("franchie", "classement", "confiance")}:
        bad.append(("gate", again, pt))
    lec = d["t3"]["lecture"] if pt["classement"] == "A" else d["t3"]["B"]["lecture"]
    fo = d["formations"]
    cnt = {n: 0 for n in NIV}
    for cod, (ca, cb, st, dx, conf) in fo.items():
        want = form_hand(st, dx, pt["confiance"])
        if conf != want:
            bad.append((cod, st, dx, conf, want))
        cnt[conf] += 1
    if cnt != d["confiance_formations"]:
        bad.append(("counts", cnt, d["confiance_formations"]))
    n = len(fo)
    m_st = sum(v[2] for v in fo.values()) / n
    m_dx = sum(v[3] for v in fo.values()) / n
    if abs(m_st - lec["stables"]) > 0.0006 or abs(m_dx - lec["deux_classes"]) > 0.0006:
        bad.append(("average", round(m_st, 4), lec["stables"], round(m_dx, 4), lec["deux_classes"]))
    if n != d["t3"]["formations"]:
        bad.append(("formations", n, d["t3"]["formations"]))
    return not bad, f"{n} formations, {cnt}; {bad[:3]}"


def page_fake():
    t3 = t3_fake(0.8827, 0.022, 0.9125, 0.0132)
    t3.update({"perturbations": 5000, "graine": 2028})
    return {"t3": t3, "fenetres": {"e1": {"30": [2019, 2023]}, "bts": [2019, 2023]},
            "porte": {"franchie": True, "couverture": 0.6006, "classement": "B", "confiance": "<b>moyenne</b>", "t4_ok": True},
            "confiance_formations": {"élevée": 0, "moyenne": 10, "faible": 5}}


@check("PV5 page: data already seen said, open gate, kept classement, index; escaped; no chance or probability")
def pv5(c):
    h = M.porte_v50_html(page_fake())
    bad = []
    for want in ("données déjà vues", "<strong>ouverte</strong>", "classement B", "&lt;b&gt;moyenne&lt;/b&gt;", "graine 2028",
                 "ne ferme plus la porte"):
        if want not in h:
            bad.append(want)
    if "<b>moyenne</b>" in h:
        bad.append("unescaped")
    # sentences <= 30 words, read like RF10 (the suite's page check caught a 33-word one on PR #238)
    prose = re.sub(r"<[^>]+>", " ", re.sub(r"(?i)</(?:summary|h[1-6]|li)>", " . ", h))
    long = [x for x in re.split(r"(?<=[.!?:])\s+", " ".join(prose.split())) if len(x.split()) > 30]
    if long:
        bad.append(f"sentence over 30 words: {long[0][:80]}")
    low = h.lower()
    for w in ("chance", "probabilité d'admission"):
        if w in low:
            bad.append(w)
    p = page_fake()
    p["porte"]["franchie"] = False
    if "<strong>fermée</strong>" not in M.porte_v50_html(p):
        bad.append("closed gate not said")
    d, _ = stored_file()
    if c.real and d:
        page = M.v16_html()
        if "pré-enregistrement 50" not in page:
            bad.append("real page lacks the v50 block")
    return not bad, f"{bad[:4]}"


# ------------------------------------------------------------------------------------------------------------- mutants
def mutants():
    def ens_shift(lec):
        return "élevée" if lec["stables"] >= 0.85 else "faible"

    def form_nocap(st, dx, ens):
        return "élevée" if (st >= 0.90 and dx <= 0.01) else "moyenne" if (st >= 0.70 and dx <= 0.05) else "faible"

    def form_70(st, dx, ens):
        n = "élevée" if (st >= 0.90 and dx <= 0.01) else "moyenne" if st >= 0.60 else "faible"
        return min(n, ens, key=NIV.index)
    orig = V.porte_v50

    def porte_closes(cov, res, t3):
        p = orig(cov, res, t3)
        if t3 and p["franchie"] and not p.get("t3_reussi"):
            p["franchie"] = False
        return p

    def porte_b_first(cov, res, t3):
        p = orig(cov, res, t3)
        if t3:
            p["classement"] = "B"
            p["confiance"] = V.confiance_ensemble_v50(t3["B"]["lecture"])
        return p

    def porte_a_index(cov, res, t3):
        p = orig(cov, res, t3)
        if t3:
            p["confiance"] = V.confiance_ensemble_v50(t3["lecture"])
        return p

    def fen_all(r):
        ins = tuple(sorted({d["t"] for d in r["insersup"] if d["t"] is not None}))
        ij = tuple(sorted({d["t"] for d in r["inserjeunes"] if d["t"] is not None}))
        return {"e1": {h: ins for h in V.H_PROFILS}, "salaire": {h: ins for h in V.H_PROFILS}, "bts": ij}
    orig_html = M.porte_v50_html

    def html_noescape(p):
        q = json.loads(json.dumps(p))
        q["porte"]["confiance"] = "moyenne"
        return orig_html(q).replace("moyenne</strong>", "<b>moyenne</b></strong>")
    def html_long(p):
        return orig_html(p).replace("est réussie. Il est\n« moyenne »", "est réussie, « moyenne »")
    return {"overall index thresholds moved": (V, "confiance_ensemble_v50", ens_shift),
            "page: a sentence over 30 words": (M, "porte_v50_html", html_long),
            "formation index not capped by the overall one": (V, "confiance_formation_v50", form_nocap),
            "formation index: two-apart bound dropped, 60 %": (V, "confiance_formation_v50", form_70),
            "a failed T3 closes the gate": (V, "porte_v50", porte_closes),
            "B kept although A passes": (V, "porte_v50", porte_b_first),
            "index of A although B kept": (V, "porte_v50", porte_a_index),
            "windows read promotions before 2019": (V, "fenetres_v50", fen_all),
            "page: the index unescaped": (M, "porte_v50_html", html_noescape)}


def run_mutants(c) -> list[str]:
    missed = []
    for name, (mod, attr, val) in mutants().items():
        old = getattr(mod, attr)
        setattr(mod, attr, val)
        try:
            ok = all(f(c)[0] for n, f in CHECKS if n.startswith(("PV1", "PV2", "PV3", "PV5")))
        except Exception:  # noqa: BLE001 - a crash is a catch
            ok = False
        finally:
            setattr(mod, attr, old)
        if ok:
            missed.append(name)
    return missed


class Ctx:
    def __init__(self, real: bool):
        self.real = real


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--no-mutants", action="store_true")
    a = ap.parse_args(argv)
    c = Ctx(a.real)
    fails = 0
    for name, f in CHECKS:
        ok, info = f(c)
        print(("PASS " if ok else "FAIL ") + name)
        print("     ", info)
        fails += not ok
    if not a.no_mutants:
        missed = run_mutants(Ctx(False))
        n = len(mutants())
        print(("PASS " if not missed else "FAIL ") + f"mutants: {n - len(missed)} of {n} caught; missed {missed}")
        fails += bool(missed)
    print(f"{len(CHECKS)} checks passed" if not fails else f"{fails} failure(s)")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
