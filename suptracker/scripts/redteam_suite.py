#!/usr/bin/env python3
"""Red team: « sécurité solide » is confronted with the next campaign's published figure (owner, 2026-12-22).

SU1 journey.rates_after on crafted tables: the same report line first, never a named pair against « Autres », then the fiche of the
    student's bac, then the report's total; 20 candidates; no table with a masked row; the latest campaign itself is never read
SU2 real warehouse: every sécurité's figure re-derived in plain SQL; a figure under the threshold never leaves a solid or wide
    sécurité, never changes a zone, and nothing else moves
SU3 the page's twin: lire, « Pourquoi cette zone ? », the badge (figure, year, escaped), the solid definition; no withdrawn stability
SU4 « Nos chiffres » and the coming-campaign range say no false sentence
SU5 mutants, in memory
Usage: python scripts/redteam_suite.py [--real] [--db path]"""
from __future__ import annotations

import argparse
import json
import re
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import duckdb  # noqa: E402

from redteam_zone_unique import node, top  # noqa: E402

PY, APP = ROOT / "suptracker" / "journey.py", ROOT / "suptracker" / "static" / "app.js"
SEUIL, MIN = 70, 20                       # the owner's rule, written here on purpose (never read from the code under test)


def module(src: str):
    m = types.ModuleType("suptracker.journey_su")
    m.__package__, m.__file__ = "suptracker", str(PY)
    sys.modules[m.__name__] = m
    try:
        exec(compile(src, str(PY), "exec"), m.__dict__)  # noqa: S102
    finally:
        del sys.modules[m.__name__]
    return m


def crafted():
    con = duckdb.connect(":memory:")
    con.execute("CREATE SCHEMA core")
    con.execute("""CREATE TABLE core.rapport_doublette (cod_aff_form VARCHAR, session INT, bac VARCHAR, rang INT, libelle VARCHAR,
        doublette_key VARCHAR, autres BOOLEAN, confirmes INT, classes INT, en_position INT, acceptes INT)""")
    con.execute("""CREATE TABLE core.fiche_profil (cod_aff_form VARCHAR, annee INT, bac VARCHAR, candidats INT, classes INT,
        propositions INT, taux INT, integres INT, ministere INT, concorde BOOLEAN)""")
    rows = [("mine", 2026, "A+B", False, 100, 40), ("mine", 2026, None, True, 100, 90), ("mine", 2025, "A+B", False, 100, 99),
            ("other", 2026, "C+D", False, 100, 90), ("other", 2026, None, True, 200, 100),
            ("thin", 2026, "A+B", False, 19, 1), ("thin", 2026, None, True, 100, 90),
            ("mask", 2026, "C+D", False, 100, 10), ("mask", 2026, None, True, None, None),
            ("old", 2025, "A+B", False, 100, 10), ("named", 2026, "A+B", False, 100, 30), ("named", 2026, None, True, 100, 80),
            ("fpair", 2026, "C+D", False, 100, 80)]
    con.executemany("INSERT INTO core.rapport_doublette VALUES (?, ?, 'bg', 1, 'x', ?, ?, ?, NULL, ?, NULL)", rows)
    con.executemany("INSERT INTO core.fiche_profil VALUES (?, ?, ?, ?, NULL, NULL, ?, NULL, NULL, true)",
                    [("fpair", 2026, "bg", 50, 55), ("ffew", 2026, "bg", 19, 5), ("fbt", 2026, "bt", 50, 5), ("fold", 2025, "bg", 50, 5),
                     ("mine", 2026, "bg", 500, 88), ("named", 2026, "bg", 500, 88)])
    return con


# code, source of the zone -> (rate, source) expected from the tables above, reasoned by hand
CAS = [("mine", "paire", (40.0, "paire")), ("mine", "fiche", (88.0, "fiche")), ("other", "autres", (50.0, "autres")),
       ("thin", "paire", (round(100 * 91 / 119, 6), "rapport_bac")), ("mask", "paire", None), ("old", "paire", None),
       # « Autres » last campaign, the pair now has its own line: the two lines are not the same candidates
       ("named", "autres", (88.0, "fiche")), ("fpair", "paire", (55.0, "fiche")), ("ffew", "fiche", None), ("fbt", "fiche", None),
       ("fold", "fiche", None), ("unknown", None, None)]


def su1(J) -> list:
    con, bad = crafted(), []
    for cod, src, want in CAS:
        got = J.rates_after(con, [cod], 2025, "bg", "A+B", None, {cod: src} if src else {}).get(cod)
        g = got and (got["taux"], got["source"])
        if g != want or (got and got["annee"] != 2026):
            bad.append((cod, src, got, want))
    if J.rates_after(con, [], 2025, "bg", "A+B", None, {}) or J.rates_after(duckdb.connect(":memory:"), ["mine"], 2025, "bg", "A+B", None, {}):
        bad.append("something without a table or a code")
    return bad


PROFILS = [("bg", "MATHS|PC", None, "ab"), ("bg", "HGGSP|SES", None, "b"), ("bt", None, "sti2d", "ab")]


def reference(con, serie: str, key: str | None, voie: str | None, src: dict) -> dict:
    """The same reading in plain SQL, one formation at a time in Python (never journey.rates_after)."""
    from suptracker import voies as VO
    y = con.execute("SELECT max(session) + 1 FROM core.formation_year").fetchone()[0]
    rep: dict = {}
    for c, lab, k, a, n, p in con.execute("SELECT cod_aff_form, libelle, doublette_key, autres, confirmes, en_position FROM core.rapport_doublette WHERE session = ? AND bac = ?", [y, serie]).fetchall():
        rep.setdefault(c, []).append({"k": k if serie == "bg" else (None if a else VO.voie_key(serie, lab, False)), "a": a, "n": n, "p": p})
    fic = dict(con.execute("SELECT cod_aff_form, taux FROM core.fiche_profil WHERE annee = ? AND bac = ? AND candidats >= ? AND taux IS NOT NULL", [y, serie, MIN]).fetchall())
    mine, out = key or voie, {}
    for c, s in src.items():
        rs, r = rep.get(c, []), None
        own = [x for x in rs if not x["a"] and x["k"] == mine]
        if s in ("paire", "voie") and own:
            r = own[0]
        if s == "autres" and not own and all(x["a"] or x["k"] for x in rs):
            r = next((x for x in rs if x["a"]), None)
        if r and r["n"] and r["n"] >= MIN and r["p"] is not None:
            out[c] = 100 * r["p"] / r["n"]
        elif c in fic:
            out[c] = float(fic[c])
        elif rs and not any(x["n"] is None or x["p"] is None for x in rs) and sum(x["n"] for x in rs) >= MIN:
            out[c] = 100 * sum(x["p"] for x in rs) / sum(x["n"] for x in rs)
    return out


def su2(con, J, step: int = 9) -> tuple[list, str]:
    from suptracker import journey as REAL
    bad, seen, hit = [], 0, 0
    codes = [c for (c,) in con.execute("SELECT DISTINCT cod_aff_form FROM core.formation_year WHERE session = (SELECT max(session) FROM core.formation_year) ORDER BY 1").fetchall()][::step]
    types_ = [t for (t,) in con.execute("""SELECT DISTINCT r.spe_type_key FROM core.formation_year f JOIN core.taxonomy_link t USING (session, cod_aff_form)
        JOIN core.taxonomy_rule r USING (rule_id) WHERE f.session = (SELECT max(session) FROM core.formation_year) AND r.spe_type_key IS NOT NULL ORDER BY 1""").fetchall()]
    for serie, pair, voie, m in PROFILS:
        d = REAL.doublette_key(*pair.split("|")) if pair else None
        fs = J.stage2(con, d, m, types_[0], None, serie=serie, types=types_, only=codes, limit=len(codes) + 1, voie=voie, villes=False)["formations"]
        ref = reference(con, serie, d, voie, {f["cod_aff_form"]: (f.get("taux_zone_source") or {}).get("source") for f in fs})
        for f in fs:
            c, s, x = f["cod_aff_form"], f.get("suite"), ref.get(f["cod_aff_form"])
            want = x is not None and x < SEUIL and (f["taux_zone"] or 0) >= SEUIL
            if bool(s) != want or (s and abs(s["taux"] - x) > 1e-4) or s != f["lec"].get("suite"):
                bad.append((serie, c, "figure", s, x))
            if f["zone"] == "securite":
                seen += 1
                if s:
                    hit += 1
                    if not f["uncertain"] or f["large"] or f["fiabilite"] == "forte":
                        bad.append((serie, c, "still solid", f["fiabilite"], f["large"]))
    return bad, f"{seen} sécurités read, {hit} under the threshold the next campaign"


NAMES = ["esc", "fmt", "pct1", "SUITE_SRC", "suiteOf", "suiteTxt", "suiteBadge"]


def su3(js: str) -> list:
    bad = []
    pre = "const ZONE_RULES = { securite_access: 70, securite_cdf: 0.5 };\n"
    s = {"annee": '2026"><img>', "taux": 53.4, "source": "fiche"}
    names = [n for n in NAMES if re.search(rf"(?:function|const) {n}\b", js)]
    out = node(js, names, f"""[suiteBadge({{zone: "securite", suite: {json.dumps(s)}}}), suiteBadge({{zone: "cible", suite: {json.dumps(s)}}}),
        suiteBadge({{zone: "securite"}}), suiteBadge({{zone: "securite", lec: {{suite: {json.dumps({**s, "annee": 2026})}}}}})]""", prelude=pre)
    if "53,4 % en 2026" not in out[0].replace("\u202f", " ").replace("\xa0", " ") or "<img>" in out[0] or "fiche Parcoursup" not in out[0]:
        bad.append(("badge", out[0][:300]))
    if out[1] or out[2] or "53,4" not in out[3]:
        bad.append(("badge on the wrong row", out[1:]))
    if '(L.une || L.route || L.suite) && zone === "securite") uncertain = true;' not in top(js, "lire"):
        bad.append("lire ignores the figure")
    if 'L.suite && c.zone === "securite") unc = "suite"' not in top(js, "zoneWhyData") or "if (x.suite) more.push(suiteTxt(x.suite));" not in js:
        bad.append("« Pourquoi cette zone ? » does not say it")
    if "suiteBadge(f)" not in top(js, "zoneBadgeOf"):
        bad.append("the list's badge does not say it")
    if "chiffre de la campagne suivante" not in top(js, "solideDef") or "le taux est passé sous le repère à la campagne suivante" not in js:
        bad.append("the definition or the reliability help does not say it")
    if re.search(r"solides sur 10|fois sur 100 dans les formations", re.sub(r"(?m)//.*$", "", js)):
        bad.append("a withdrawn stability is printed")
    return bad


def su4(js: str) -> list:
    from suptracker import calibration as CAL, chiffres as CH, prevision as PV
    import inspect
    bad, t = [], " ".join(inspect.getsource(CH.nouvelle_campagne).split())
    if "Ils ne reprennent pas le calcul de ce bloc" in t or "Les chiffres \" f\"de SupCompass s'arrêtent" in t:
        bad.append("a false sentence is back")
    if '"passee": passee(target)' not in inspect.getsource(CAL) or js.count("s2.calibration && !s2.calibration.passee") != 2 \
            or "if (!cal || cal.passee)" not in js:
        bad.append("the range of a campaign already over is shown")
    import datetime as dt
    if not PV.passee(2026, dt.date(2026, 12, 22)) or PV.passee(2027, dt.date(2026, 12, 22)):
        bad.append("passee")
    return bad


MPY = [("the threshold ignored", 'if nx and nx["taux"] < ZONE_RULES["securite_access"] and', "if nx and False and"),
       ("any figure withdraws", 'if nx and nx["taux"] < ZONE_RULES["securite_access"] and', "if nx and"),
       ("the zone stays solid", 'or x["lec"].get("suite")) and x["zone"]', ') and x["zone"]'),
       ("the same campaign read twice", "y, cods, out = int(session) + 1,", "y, cods, out = int(session),"),
       ("« Autres » against a named line", 'elif src == "autres" and not any(not r[1] and (r[0] is None or r[0] == mine) for r in rs):', 'elif src == "autres":'),
       ("fewer than 20 candidates", "bool(conf) and conf >= PAIR_MIN_CONFIRMED and", "bool(conf) and"),
       ("a masked row summed", "elif rs and all(r[2] is not None and r[3] is not None for r in rs):", "elif rs:\n            rs = [r for r in rs if r[2] is not None]"),
       ("a thin fiche", "y, serie, PO.MIN_CANDIDATS, cods]", "y, serie, 0, cods]")]
MJS = [("page twin forgets it", "(L.une || L.route || L.suite)", "(L.une || L.route)"),
       ("badge on every zone", 'f && f.zone === "securite" ? f.suite', "f ? f.suite"),
       ("badge gone", "${suiteBadge(f)}`;", "`;"),
       ("badge unescaped", "en ${esc(s.annee)}</span>", "en ${s.annee}</span>"),
       ("why silent", "  if (x.suite) more.push(suiteTxt(x.suite));\n", ""),
       ("past range shown", "if (!cal || cal.passee)", "if (!cal)")]


def run(db: Path, real: bool) -> list[dict]:
    py, js = PY.read_text(encoding="utf-8"), APP.read_text(encoding="utf-8")
    con = duckdb.connect(str(db), read_only=True) if real else None
    try:
        J = module(py)
        res = {"SU1": su1(J), "SU3": su3(js), "SU4": su4(js)}
        out = [{"check": k, "ok": not v, "detail": str(v[:3])} for k, v in res.items()]
        if real:
            bad, txt = su2(con, J)
            out.append({"check": "SU2", "ok": not bad, "detail": f"{txt}; {bad[:3]}"})
        missed, n = [], 0
        for name, a, b in MPY + MJS:
            src = py if (name, a, b) in MPY else js
            if src.count(a) != 1:
                missed.append((name, f"anchor ×{src.count(a)}"))
                continue
            if not real and name in ("the threshold ignored", "any figure withdraws", "the zone stays solid"):
                continue                                       # only the real rows (SU2) exercise stage2's own lines
            n += 1
            try:
                if src is py:
                    m = module(src.replace(a, b))
                    caught = bool(su1(m)) or (real and bool(su2(con, m, 60)[0]))
                else:
                    m = src.replace(a, b)
                    caught = bool(su3(m)) or bool(su4(m))
            except Exception:  # noqa: BLE001 - a crash is a catch
                caught = True
            if not caught:
                missed.append((name, "missed"))
        out.append({"check": "SU5 mutants", "ok": not missed, "detail": f"{n} tried, missed {missed}"})
        return out
    finally:
        if con:
            con.close()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--db", type=Path, default=ROOT / "data" / "suptracker.duckdb")
    a = ap.parse_args()
    res = run(a.db, a.real)
    for r in res:
        print("PASS" if r["ok"] else "FAIL", r["check"], "|", r["detail"][:900])
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    raise SystemExit(main())
