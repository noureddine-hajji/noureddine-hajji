"""Red team of the caution on an official rate the ministry's own counts contradict (owner, 2026-12-26).

    python scripts/redteam_taux_bas.py [--db data/suptracker.duckdb] [--real]

TB1 the rule, case by case: the complementary phase is taken off, 10 points exactly is not flagged, a missing count says nothing
TB2 real: the flagged formations are exactly those a plain SQL query finds, every campaign, and they stay rare
TB3 real: the published rate is served as published, on the app's payload and on the page Google reads, with the sentence on both;
    a formation whose rate holds has none
TB4 the sentence: at most 30 words, « semble », no chance, no jargon; the app shows it above « L'essentiel »; the server page escapes it
TB5 the zone never reads the caution
TB6 mutants, in memory
"""
from __future__ import annotations

import argparse
import re
import sys
import types
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import apitext  # noqa: E402  (sprint 8.3: the server, whole)
SRC = ROOT / "suptracker"
CHECKS: list = []


def check(name):
    def deco(fn):
        CHECKS.append((name, fn))
        return fn
    return deco


class Ctx:
    def __init__(self, db, real, regle=None, api=None, seo=None):
        self.real = real
        self.regle = regle or (SRC / "taux_bas.py").read_text(encoding="utf-8")
        self.api = api or apitext.API.read_text(encoding="utf-8")
        self.seo = seo or (SRC / "seo.py").read_text(encoding="utf-8")
        self.con = duckdb.connect(str(db), read_only=True) if real else None
        self.mod = types.ModuleType("taux_bas_lu")
        exec(compile(self.regle, "taux_bas.py", "exec"), self.mod.__dict__)


def rec(taux, voeux, cla_pc, prop, session=2025):
    return {"session": session, "taux_acces_ens": taux, "nb_voe_pp": voeux, "nb_cla_pc": cla_pc, "prop_tot": prop}


@check("TB1 the rule, case by case")
def tb1(c):
    a, bad = c.mod.avis, []
    oui = {"everyone received a proposal": rec(12.0, 8, 0, 8), "11 points": rec(39.0, 100, 0, 50), "both phases": rec(62.0, 29, 2, 26)}
    non = {"the rate holds": rec(98.0, 99, 79, 165), "10 points exactly": rec(40.0, 100, 0, 50), "proposals of the second phase": rec(10.0, 50, 30, 35),
           "no rate": rec(None, 8, 0, 8), "no candidate": rec(12.0, 0, 0, 8), "no count": rec(12.0, 8, 0, None), "full rate": rec(100.0, 10, 0, 30),
           "more proposals than candidates": rec(95.0, 10, 0, 30)}
    bad += [k for k, r in oui.items() if not a(r)] + [k for k, r in non.items() if a(r)]
    if a(rec(12.0, 8, None, 8)) is None:
        bad.append("an unknown complementary phase counts for none")
    if "12,5 %" not in (a(rec(12.5, 8, 0, 8)) or "") or "2023" not in (a(rec(12.5, 8, 0, 8, 2023)) or ""):
        bad.append("the figure or its year")
    return not bad, bad


@check("TB2 real: the same formations as a plain SQL query, and few of them")
def tb2(c):
    if not c.real:
        return True, "skipped: no real warehouse"
    lignes = c.con.execute("SELECT cod_aff_form, session, taux_acces_ens, nb_voe_pp, nb_cla_pc, prop_tot FROM core.formation_year").fetchall()
    dit = {(k, s) for k, s, t, v, p, n in lignes if c.mod.avis(rec(t, v, p, n, s))}
    sql = {tuple(r) for r in c.con.execute("""SELECT cod_aff_form, session FROM core.formation_year WHERE nb_voe_pp > 0 AND
        least(100, 100.0 * greatest(prop_tot - coalesce(nb_cla_pc, 0), 0) / nb_voe_pp) > taux_acces_ens + 10""").fetchall()}
    n = {s: sum(1 for x in dit if x[1] == s) for s in sorted({r[1] for r in lignes})}
    return dit == sql and dit and max(n.values()) <= 60, {"per campaign": n, "differ": sorted(dit ^ sql)[:5]}


@check("TB3 real: the published rate is untouched, the sentence is on both pages")
def tb3(c):
    if not c.real:
        return True, "skipped: no real warehouse"
    from suptracker import seo
    last = c.con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
    lignes = c.con.execute("""SELECT cod_aff_form, taux_acces_ens, nb_voe_pp, nb_cla_pc, prop_tot FROM core.formation_year
                              WHERE session = ? AND taux_acces_ens IS NOT NULL ORDER BY cod_aff_form""", [last]).fetchall()
    vus = [r for r in lignes if c.mod.avis(rec(*r[1:], last))]
    bad = []
    for cod, taux, *reste in vus + lignes[::3000]:
        phrase = c.mod.avis(rec(taux, *reste, last))
        page = seo.formation(c.con.cursor(), cod)
        corps = seo.formation_body(page)
        if page["taux_acces_ens"] != taux or seo.esc(seo.pct(taux)) not in corps:
            bad.append((cod, "rate"))
        if (seo.esc(phrase) in corps) if phrase else ("semble trop bas" not in corps):
            continue
        bad.append((cod, "sentence"))
    return not bad and bool(vus), {"flagged": len(vus), "bad": bad[:5]}


@check("TB4 the sentence, and where it shows")
def tb4(c):
    t, bad = c.mod.avis(rec(12.0, 8, 0, 8)) or "", []
    if not t or len(t.split()) > 30 or "semble" not in t or "officiel" not in t:
        bad.append(t)
    if re.search(r"chance|probabilit|garanti|SIES|rang|phase", t, re.I):
        bad.append("wording")
    if 'w.append({"code": "taux_bas", "text": TBAS.avis(rec)})' not in c.api:
        bad.append("the app's warning")
    js = (SRC / "static" / "app.js").read_text(encoding="utf-8")
    haut = re.search(r'\$\{d\.warnings\.filter\(\(w\) => w\.code !== "low_n"\)\.map\(.*?esc\(w\.text\)', js)
    if not haut or not haut.start() < js.index("${summaryBand(r, d)}", haut.start()) < haut.start() + 1500:
        bad.append("not above « L'essentiel »")
    if "{esc(texte)}</p>' if texte" not in c.seo or "</div>{taux_bas_html(r)}" not in c.seo:
        bad.append("the server page")
    return not bad, bad


@check("TB5 the zone never reads the caution")
def tb5(c):
    lit = [f for f in ("journey", "voeux", "calibration", "planb", "carte", "liste", "precomp")
           if "taux_bas" in (SRC / f"{f}.py").read_text(encoding="utf-8")]
    return not lit, lit


MUTANTS = [
    ("regle", "ECART = 10 ", "ECART = 20 "), ("regle", "<= ECART", "< ECART"), ("regle", "bas - taux", "taux - bas"),
    ("regle", '(rec.get("nb_cla_pc") or 0)', "0"), ("regle", "min(100.0, 100.0", "min(200.0, 100.0"),
    ("regle", "if not voeux or props is None:", "if voeux is None or props is None:"), ("regle", "if taux is None or bas is None", "if bas is None"),
    ("regle", ".replace('.', ',')", ""), ("regle", "{rec['session']}", "2025"), ("regle", "semble trop bas", "est faux"),
    ("api", '"text": TBAS.avis(rec)', '"text": "?"'), ("seo", "{esc(texte)}</p>' if texte", "{texte}</p>' if texte"),
    ("seo", "</div>{taux_bas_html(r)}", "</div>"),
]


@check("TB6 mutants")
def tb6(c):
    rate = []
    for i, (ou, a, b) in enumerate(MUTANTS):
        src = getattr(c, ou)
        if src.count(a) < 1:
            rate.append((i, "anchor"))
            continue
        m = Ctx(None, False, **{ou: src.replace(a, b)})
        vu = False
        for _, fn in (x for x in CHECKS if x[0][:3] in ("TB1", "TB4")):
            try:
                vu = vu or not fn(m)[0]
            except Exception:
                vu = True
        if not vu:
            rate.append((i, a))
    return not rate, {"mutants": len(MUTANTS), "survive": rate}


def run(db, real=False):
    c, out = Ctx(db, real), []
    for name, fn in CHECKS:
        try:
            ok, detail = fn(c)
        except Exception as exc:
            ok, detail = False, f"{type(exc).__name__}: {exc}"
        out.append({"check": name, "ok": bool(ok), "detail": detail})
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(ROOT / "data" / "suptracker.duckdb"))
    ap.add_argument("--real", action="store_true")
    a = ap.parse_args()
    res = run(a.db, a.real)
    for r in res:
        print("PASS" if r["ok"] else "FAIL", r["check"], "" if r["detail"] in ([], "") else r["detail"])
    sys.exit(0 if all(r["ok"] for r in res) else 1)
