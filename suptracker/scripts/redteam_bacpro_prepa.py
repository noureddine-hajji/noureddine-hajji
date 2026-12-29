"""Red team: the prépas meant for bacs pros can be found (audit 14, pedagogy 1, 28 December 2026).

The CPGE « en 3 ans, destinée aux bacs professionnels » take nearly every bac pro admitted in prépa, but « prépa bac pro » ignored « pro » and
« Où je me situe » said prépas are « peu courant » with no word on them.

  BP1 thirty wordings (any order, any link word, a specialty or a subject beside it, the label's own « réservée aux bacs professionnels ») are one
      concept; --real: they list exactly the classes préparatoires whose official name says « bacs professionnels », the town's own when it has one,
      and all of them, with a sentence, when it has none
  BP2 the other searches do not move: « prépa », « bts bac pro », « prépa commerce », « prépa intégrée bac pro » read as before
  BP3 « Où je me situe »: the line is there for a bac pro only, links to that search with no type of diploma left ticked, and claims nothing the
      figures do not say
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
          "classe prépa bac pro", "classes préparatoires bac pro", "prépa après un bac pro", "prépa après bac pro", "prépa après mon bac pro", "PREPA BAC PRO", "CPGE bac professionnel",
          "prépa réservée aux bacs professionnels", "prépa ouverte aux bacs professionnels", "prépa bacpro", "bac pro prépa", "bac pro cpge", "prépa avec un bac pro", "prépa des bacs pros",
          "prépa en 3 ans pour bac pro", "prépa pour les élèves de bac pro", "classe préparatoire aux grandes écoles bac pro", "prépa accessible aux bacs pro")
# a word beside it is the one ignored: « prépa bac pro maths » listed 289 prépas that admitted one bac pro in 6,772
AVEC = ("prépa bac pro cuisine", "prépa bac pro électrotechnique", "prépa bac pro maths", "prépa bac pro littéraire", "prépa après bac pro commerce", "bac pro cuisine prépa", "prépa bac pro privé")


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


def utiles(m, q: str) -> set:
    """The words the engine must find: stemmed first, then the stop words out, as search() does (« après » is « apre » there)."""
    return {t if t.startswith("t_") else m.stem(t) for t in lire(m, q).split()} - m.STOP


def bp1(src: str, real: bool) -> list:
    m = module(src)
    bad = [(q, lire(m, q)) for q in TOUTES if utiles(m, q) != {"t_prepapro"}]
    bad += [(q, lire(m, q)) for q, t in (("TSI bac pro", "t_tsi"), ("ECT réservée aux bacs professionnels", "t_ect")) if utiles(m, q) != {t, "t_prepapro"}]
    bad += [(q, lire(m, q)) for q in AVEC if "t_prepapro" not in lire(m, q).split() or "pro" in lire(m, q).split()]
    if m._typed_phrases(m.fold("prépa pour bac pro")).get("t_prepapro") != ["prepa bac pro"]:
        bad.append("the chip does not say the typed words")
    noms = {"CPGE - TSI - (en 3 ans, destinée aux bacs professionnels)": True, "Scientifique -  Réservée aux bac Professionnels": True,
            "ECT - Option technologique - (réservée aux bacs technologiques)": False, "BTS - Services": False}
    bad += [n for n, w in noms.items() if bool(m.PREPA_PRO_NOM.search(m.fold(n))) != w]
    if real:
        import duckdb
        from suptracker import search as SE
        con = duckdb.connect(str(DB), read_only=True)
        want = {r[0]: r[1] for r in con.execute("""select cod_aff_form, ville_etab from core.formation_year where session = (select max(session) from core.formation_year)
            and (fili = 'CPGE' or form_lib_voe_acc ilike 'classe préparatoire%') and regexp_matches(lower(lib_for_voe_ins), 'aux? bacs? professionnels?')""").fetchall()}
        for q in (*TOUTES, *AVEC):
            r = SE.search(con, q)
            if {x["cod_aff_form"] for x in r["results"]} != set(want) or len(want) < 8 or (r["partial"] and q in TOUTES):
                bad.append((q, r["total"], len(want), r["partial"]))
        for ville, mot in (("Marseille", "marseille"), ("Rennes", None)):
            r, ici = SE.search(con, f"prépa bac pro {ville}"), {c for c, v in want.items() if mot and v.lower().startswith(mot)}
            if {x["cod_aff_form"] for x in r["results"]} != (ici or set(want)) or bool(ici) == any("Aucune prépa destinée aux bacs professionnels" in n for n in r["notes"]):
                bad.append((ville, r["total"], r["notes"]))
        con.close()
    return bad


# a specialty of a bac pro that is ALSO the short name of a diploma: read as « one or the other », it listed 272 BTS CIEL (Codex, PR 386)
SIGLES = ("prépa bac pro CIEL", "prépa bac pro MCO", "bac pro CIEL prépa", "prépa bac pro STAPS", "prépa bac pro BTS", "prépa bac pro infirmier", "prépa bac pro BTS CIEL")


def bp6(src: str, real: bool) -> list:
    """The prépas only, the other word said « ignoré »; two diplomas without a bac pro prépa stay alternatives."""
    m, bad = module(src), []
    tags = ({"t_cpge", "t_prepapro"}, {"t_bts", "t_ciel"}, {"t_bts", "t_mco"}, {"t_licence", "t_staps"}, {"t_ifsi"}, {"t_cpge", "t_ecg"})
    docs = [{**dict.fromkeys(m.SUMMARY), "cod_aff_form": str(i), "session": 2025, "g_ea_lib_vx": "Lycée", "acad_mies": "Lille", "fili": "x"} for i in range(len(tags))]
    post = {f: {} for f in m.FIELD_W}
    for i, ts in enumerate(tags):
        for t in ts:
            post["tag"].setdefault(t, set()).add(i)
    idx = m.Index(docs=docs, postings=post, vocab={f: sorted(p) for f, p in post.items()}, df=m.Counter(), places={}, label_df=m.Counter())
    m.get_index = lambda con: idx
    for q in SIGLES:
        r = m.search(None, q)
        dit = [x["value"] for x in r["interpretation"] if x["type"] == "ignoré"]
        if [x["cod_aff_form"] for x in r["results"]] != ["0"] or not r["partial"] or not dit or any(x["type"] == "ou" for x in r["interpretation"]):
            bad.append((q, r["total"], r["interpretation"]))
    r = m.search(None, "BTS CIEL MCO")
    if {x["cod_aff_form"] for x in r["results"]} != {"1", "2"} or r["partial"]:
        bad.append(("BTS CIEL MCO", r["total"], r["interpretation"]))
    if real:
        import duckdb
        from suptracker import search as SE
        con = duckdb.connect(str(DB), read_only=True)
        want = {x["cod_aff_form"] for x in SE.search(con, "prépa bac pro")["results"]}
        bad += [(q, r["total"]) for q in SIGLES for r in [SE.search(con, q)] if {x["cod_aff_form"] for x in r["results"]} != want]
        con.close()
    return bad


def bp2(src: str, real: bool) -> list:
    m = module(src)
    return [(q, lire(m, q)) for q, w in (("prépa", "t_cpge"), ("bts bac pro", "t_bts bac pro"), ("prépa commerce", "t_ecg"), ("lycée professionnel", "lycee professionnel"),
                                         ("prépa bac", "t_cpge bac"), ("prépa intégrée bac pro", "t_cpge integree bac pro"), ("ECT bac techno", "t_ect bac techno"), ("bac pro", "bac pro")) if lire(m, q) != w]


def bp3(js: str) -> list:
    bad, m = [], re.search(r"^const BP_PREPAS = '(.*)';$", js, re.M)
    if not m:
        return ["no line"]
    h, txt = m.group(1), re.sub(r"<[^>]+>", " ", m.group(1))
    if 'href="#/s/pr%C3%A9pa%20bac%20pro"' not in h or 'if (bpp) bpp.onclick = () => { store.set("carteSel", { d: [], m: {} }); carteUI.sel = null; };' not in js:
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
    ("BP1", "py", "the concept forgotten", "    if not bac or ", "    if True or "),
    ("BP1", "py", "« après » kept as a word to find", "titulaires?|apres|post", "titulaires?|post"),
    ("BP1", "py", "« bacs professionnels » forgotten", "pros?|professionnels?|professionnelles?", "pros?"),
    ("BP1", "py", "one order only", "    if not bac or ", "    if not bac or (prepa and bac.start() < prepa.start()) or "),
    ("BP1", "py", "the classes reserved for bacs technologiques too", r"s? aux? bacs? prof", r"s? aux? bacs? "),
    ("BP1", "py", "the engine's tag on the chip", "typed = {PREPA_PRO: [dit]} if dit else {}", "typed = {}"),
    ("BP2", "py", "the prépas intégrées swallowed", ' or " prepa integree " in padded', ""),
    ("BP2", "py", "every bac pro search", 'not (prepa or re.search(r" (?:tsi|ect) ", padded))', "False"),
    ("BP6", "py", "a specialty read as another diploma", " and not unmatched and not pro else None", " and not unmatched else None"),
    ("BP6", "py", "the three words required together", "                if pro:\n", "                if False:\n"),
    ("BP3", "js", "said to every bac", '${s1.serie === "bp" ? BP_PREPAS : ""}<div', "${BP_PREPAS}<div"),
    ("BP3", "js", "a link to every prépa", "#/s/pr%C3%A9pa%20bac%20pro", "#/s/CPGE"),
    ("BP3", "js", "the type ticked earlier kept", "if (bpp) bpp.onclick", "if (false) bpp.onclick"),
]


def run(real: bool = False) -> list[dict]:
    src, js, out = PY.read_text(encoding="utf-8"), JS.read_text(encoding="utf-8"), []

    def dit(nom, bad):
        out.append({"check": nom, "ok": not bad, "detail": str(bad)[:900]})
    dit("BP1 thirty wordings find exactly these classes", bp1(src, real))
    dit("BP2 the other searches do not move", bp2(src, real))
    dit("BP6 a bac pro's specialty is never another diploma", bp6(src, real))
    dit("BP3 « Où je me situe »: one line, for a bac pro only, with the right link", bp3(js))
    dit("BP4 most of the bacs pros admitted in CPGE are in these classes" + ("" if real else " (skipped: --real)"), bp4() if real else [])
    manque = []
    for cible, ou, nom, a, b in MUTANTS:
        s = src if ou == "py" else js
        if s.count(a) != 1 or not {"BP1": lambda x: bp1(x, False), "BP2": lambda x: bp2(x, False), "BP3": bp3, "BP6": lambda x: bp6(x, False)}[cible](s.replace(a, b)):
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
