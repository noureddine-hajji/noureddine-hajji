"""Red team: the prépas meant for bacs pros can be found (audit 14, pedagogy 1, 28 December 2026).

The CPGE « en 3 ans, destinée aux bacs professionnels » take nearly every bac pro admitted in prépa, but « prépa bac pro » ignored « pro » and
« Où je me situe » said prépas are « peu courant » with no word on them.

  BP1 every way a student writes it finds exactly the CPGE whose official name says « bacs professionnels » (an oracle on the warehouse's labels)
  BP2 the other searches do not move: « prépa », « bts bac pro », « prépa commerce » read as before
  BP3 « Où je me situe »: the line is there for a bac pro only, links to that search, and claims nothing the figures do not say
  BP4 (--real) the claim behind the line: these classes hold most of the bacs pros admitted in CPGE in the latest campaign
  BP5 mutation test

Run: python scripts/redteam_bacpro_prepa.py [--real]
"""
from __future__ import annotations

import argparse
import re
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
from redteam_chiffres import top  # noqa: E402

DB = ROOT / "data" / "suptracker.duckdb"
JS = ROOT / "suptracker" / "static" / "app.js"
PY = ROOT / "suptracker" / "search.py"
TOUTES = ("prépa bac pro", "prépas bac pro", "prépa pour bac pro", "prépa pour les bacs pros", "prépa réservée aux bacs pros", "CPGE bac pro", "cpge destinée aux bacs pros",
          "classe prépa bac pro", "classes préparatoires bac pro", "prépa après un bac pro", "PREPA BAC PRO", "CPGE bac professionnel")


def module(src: str):
    m = types.ModuleType("suptracker.search_mut")
    m.__package__, m.__file__ = "suptracker", str(PY)
    sys.modules[m.__name__] = m
    try:
        exec(compile(src, str(PY), "exec"), m.__dict__)
    finally:
        sys.modules.pop(m.__name__, None)
    return m


def lire(m, q: str) -> str:
    return m._apply_phrases(m.fold(q))


def bp1(src: str, real: bool) -> list:
    m = module(src)
    bad = [(q, lire(m, q)) for q in TOUTES[:-1] if set(lire(m, q).split()) - m.STOP != {"t_cpge", "professionnel"}]
    for q, tag in (("TSI bac pro", "t_tsi"), ("ECT réservée aux bacs pros", "t_ect")):
        if set(lire(m, q).split()) - m.STOP != {tag, "professionnel"}:
            bad.append((q, lire(m, q)))
    if real:
        import duckdb
        from suptracker import search as SE
        con = duckdb.connect(str(DB), read_only=True)
        want = {r[0] for r in con.execute("""select cod_aff_form from core.formation_year where session = (select max(session) from core.formation_year)
            and fili = 'CPGE' and lower(lib_for_voe_ins) like '%bacs professionnels%'""").fetchall()}
        for q in TOUTES:
            r = SE.search(con, q)
            got = {x["cod_aff_form"] for x in r["results"]}
            if got != want or r["partial"] or len(want) < 5:
                bad.append((q, len(got), len(want), r["partial"]))
        con.close()
    return bad


def bp2(src: str, real: bool) -> list:
    m = module(src)
    return [(q, lire(m, q)) for q, w in (("prépa", "t_cpge"), ("bts bac pro", "t_bts bac pro"), ("prépa commerce", "t_ecg"), ("lycée professionnel", "lycee professionnel"),
                                         ("prépa bac", "t_cpge bac")) if lire(m, q) != w]


def bp3(js: str) -> list:
    bad, m = [], re.search(r"^const BP_PREPAS = '(.*)';$", js, re.M)
    if not m:
        return ["no line"]
    h, txt = m.group(1), re.sub(r"<[^>]+>", " ", m.group(1))
    if 'href="#/s/CPGE%20professionnel"' not in h:
        bad.append("the link")
    if re.search(r"\d+ %|chance|garanti|réservé|\btu\b", txt) or any(len(s.split()) > 30 for s in re.split(r"[.?!]", txt)):
        bad.append(("the words", txt))
    if '${s1.serie === "bp" ? BP_PREPAS : ""}<div class="legend">' not in top(js, "stage1SeriesMatrix"):
        bad.append("not for a bac pro only, above the table")
    return bad


def bp4() -> list:
    import duckdb
    con = duckdb.connect(str(DB), read_only=True)
    a, b = con.execute("""select sum(acc_bp) filter (lower(lib_for_voe_ins) like '%bacs professionnels%'), sum(acc_bp) from core.formation_year
        where session = (select max(session) from core.formation_year) and fili = 'CPGE' and fil_lib_voe_acc is not null""").fetchone()
    con.close()
    return [] if a and a / b > 0.8 else [(a, b)]


MUTANTS = [
    ("BP1", "py", "the phrase forgotten", '        PHRASES[f"{_p} {_m}bac pro"] = f"{_t} professionnel"', "        pass"),
    ("BP1", "py", "« réservée aux » forgotten", '"reservee aux ", ', ""),
    ("BP1", "py", "every prépa again", 'f"{_t} professionnel"', "_t"),
    ("BP2", "py", "« bac » alone read as bac pro", '{_m}bac pro"]', '{_m}bac"]'),
    ("BP3", "js", "said to every bac", '${s1.serie === "bp" ? BP_PREPAS : ""}<div', "${BP_PREPAS}<div"),
    ("BP3", "js", "a link to every prépa", "#/s/CPGE%20professionnel", "#/s/CPGE"),
]


def run(real: bool = False) -> list[dict]:
    src, js, out = PY.read_text(encoding="utf-8"), JS.read_text(encoding="utf-8"), []

    def dit(nom, bad):
        out.append({"check": nom, "ok": not bad, "detail": str(bad)[:900]})
    dit("BP1 every way a student writes it finds exactly these CPGE", bp1(src, real))
    dit("BP2 the other searches do not move", bp2(src, real))
    dit("BP3 « Où je me situe »: one line, for a bac pro only, with the right link", bp3(js))
    dit("BP4 most of the bacs pros admitted in CPGE are in these classes" + ("" if real else " (skipped: --real)"), bp4() if real else [])
    manque = []
    for cible, ou, nom, a, b in MUTANTS:
        s = src if ou == "py" else js
        if s.count(a) != 1 or not {"BP1": lambda x: bp1(x, False), "BP2": lambda x: bp2(x, False), "BP3": bp3}[cible](s.replace(a, b)):
            manque.append((nom, s.count(a)))
    dit(f"BP5 mutation test: {len(MUTANTS) - len(manque)}/{len(MUTANTS)} caught", manque)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--real", action="store_true")
    res = run(ap.parse_args().real)
    for x in res:
        print("PASS" if x["ok"] else "FAIL", x["check"], "" if x["ok"] else "\n       " + x["detail"])
    sys.exit(0 if all(x["ok"] for x in res) else 1)
