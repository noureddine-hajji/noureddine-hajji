#!/usr/bin/env python3
"""Red team: « Ce qui existait avant » on a formation new on the newest map (owner, 2026-12-22, step 4 of the plan).

AV1 crafted map: same establishment + same printed name, one to one; a name twice, another establishment, an entry month only one side
    prints, a formation still on the map and an apprenticeship offer link nothing; a health licence gets its university's L.AS of the same
    subject and PASS, those of its town alone when there are some
AV5 the school that changed its number (owner, 2026-12-31): the same title there, or one school's two formations told apart by its printed name;
    another school of the place, the same name far away, another entry month, words in another order link nothing
AV2 real warehouse: every link re-derived by plain loops; the served rates are the ministry's rows, under their own year; no rate for the
    new code; both directions agree
AV3 the page: names, years and rates escaped, « — » without a figure, the change of calculation said, no zone, no chance; the old page
AV4 mutants, in memory
Usage: python scripts/redteam_avant.py [--real] [--db path]"""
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
import jstext  # noqa: E402

from redteam_zone_unique import node, top  # noqa: E402

PY, APP = ROOT / "suptracker" / "avant.py", ROOT / "suptracker" / "static" / "app.js"
HOSTILE = '"><img src=x onerror=1>'


def module(src: str):
    m = types.ModuleType("suptracker.avant_rt")
    m.__package__, m.__file__ = "suptracker", str(PY)
    sys.modules[m.__name__] = m
    try:
        exec(compile(src, str(PY), "exec"), m.__dict__)  # noqa: S102
    finally:
        del sys.modules[m.__name__]
    return m


def crafted():
    con = duckdb.connect(":memory:")
    con.execute("CREATE SCHEMA core; CREATE SCHEMA meta; CREATE SCHEMA ref")
    con.execute("CREATE TABLE meta.carto_suivi AS SELECT 2027 a, 2026 b, 10 c, 9 d, 10 e, 5 f")
    con.execute("""CREATE TABLE core.formation_year (session INT, cod_aff_form VARCHAR, cod_uai VARCHAR, g_ea_lib_vx VARCHAR, ville_etab VARCHAR,
        lib_for_voe_ins VARCHAR, detail_forma VARCHAR, fili VARCHAR, fil_lib_voe_acc VARCHAR, taux_acces_ens DOUBLE, apprentissage BOOLEAN)""")
    cols = """(cod_aff_form VARCHAR, etab_uai VARCHAR, etab_nom VARCHAR, nom_long VARCHAR, commune VARCHAR, type_formation VARCHAR,
        etablissement_id_paysage VARCHAR, apprentissage BOOLEAN, carto_session INT, fiche_url VARCHAR, lat DOUBLE, lon DOUBLE)"""
    con.execute(f"CREATE TABLE core.carto_nouvelle {cols}")
    con.execute(f"CREATE TABLE core.cartographie {cols}")
    con.execute("CREATE TABLE ref.formation_etablissement (session INT, cod_aff_form VARCHAR, id_resolu VARCHAR)")

    def old(cod, uai, nom, fili="X", ville="Lyon", fil=None, pid=None, etab="E", rate=50.0):
        for y in (2024, 2025):
            con.execute("INSERT INTO core.formation_year VALUES (?, ?, ?, ?, ?, ?, NULL, ?, ?, ?, false)", [y, cod, uai, etab, ville, nom, fili, fil, rate + y - 2025])
        if pid:
            con.execute("INSERT INTO ref.formation_etablissement VALUES (2025, ?, ?)", [cod, pid])

    def new(cod, uai, nom, typ="Licence", ville="Lyon", pid=None, app=False, etab="E"):
        con.execute("INSERT INTO core.carto_nouvelle VALUES (?, ?, ?, ?, ?, ?, ?, ?, 2027, 'https://x', 45, 5)", [cod, uai, etab, nom, ville, typ, pid, app])
    old("1", "A", "Licence - Éco"), new("101", "A", "Licence – éco")
    old("2", "B", "Archi"), new("102", "C", "Archi")                                   # another establishment
    old("3", "D", "Bac + 3"), old("4", "D", "Bac + 3"), new("103", "D", "Bac + 3")      # two old ones
    old("5", "F", "DE"), new("105", "F", "DE"), new("106", "F", "DE")                    # two new ones
    old("7", "G", "D.E Infirmier"), new("107", "G", "D.E Infirmier", etab="IFSI - rentrée de février")
    old("8", "H", "Droit"), new("8", "H", "Droit"), new("108", "H", "Droit")             # the old one is still on the map
    old("9", "I", "CAP"), new("109", "I", "CAP", app=True)
    con.execute("INSERT INTO core.cartographie SELECT '25', 'U', 'E', 'Licence - PASS - option Psychologie', 'Dijon', 'Licence', 'p1', false, 2026, NULL, 45, 5")
    lps = "Etudes de santé,Licence,LPS - Licence Portail Santé"
    old("20", "U", "PASS", "PASS", "Dijon", "PASS", "p1"), old("21", "U", "PASS", "PASS", "Nevers", "PASS", "p1")
    old("22", "U", "Licence - Psychologie - Accès Santé", "Licence_Las", "Nevers", "Psychologie", "p1")
    old("23", "U", "Licence - Droit - Accès Santé", "Licence_Las", "Dijon", "Droit", "p1"), old("24", "V", "PASS", "PASS", "Dijon", "PASS", "p2"), old("25", "U", "PASS", "PASS", "Dijon", "PASS", "p1")
    new("120", "U", "Licence Portail Santé - Psychologie", lps, "Dijon", "p1"), new("121", "Z", "Licence Portail Santé - Droit", lps, "Paris", "p9")
    new("122", "U", "Licence - Psychologie", "Licence", "Dijon", "p1")                   # not a health licence
    return con


def av1(A) -> list:
    con, bad = crafted(), []
    got = A._liens(con)
    want = {"101": ("meme", ["1"]), "120": ("sante", ["22", "25", "20"])}
    if {k: (g, list(c)) for k, (g, c) in got["avant"].items()} != want or got["apres"] != {"1": "101"}:
        bad.append(got)
    con.execute("DELETE FROM meta.carto_suivi")
    if A._liens(con)["avant"]:
        bad.append("a link while no map leads")
    return bad


DOUBLES = [      # (what, old: [code, uai, school, title, km from the point], new: the same, links wanted)
    ("the university's number changed", [("1", "A", "Université Paris-Saclay, Campus d’Evry", "Licence - Histoire", 0)],
     [("101", "B", "Université Evry Paris-Saclay", "Licence - Histoire", 0.1)], {"101": "1"}),
    ("another school of the place", [("1", "A", "Lycée Jean Moulin", "BTS - Tourisme", 0)], [("101", "B", "Lycée Victor Hugo", "BTS - Tourisme", 0.1)], {}),
    ("part of a name, another district", [("1", "A", "Lycée Jeanne d'Arc", "BTS - Tourisme", 0)], [("101", "B", "Lycée Jeanne d'Arc Sainte Marie", "BTS - Tourisme", 2)], {}),
    ("the whole name, across the town", [("1", "A", "CREPS de Mulhouse", "BPJEPS", 0)], [("101", "B", "Antenne CREPS Mulhouse", "BPJEPS", 2.4)], {"101": "1"}),
    ("the same name, another town", [("1", "A", "Lycée Jean Moulin", "BTS - Tourisme", 0)], [("101", "B", "Lycée Jean Moulin", "BTS - Tourisme", 40)], {}),
    ("no school named", [("1", "A", "Université", "Licence - Droit", 0)], [("101", "B", "Campus", "Licence - Droit", 0)], {}),
    ("a place not known", [("1", "A", "Lycée Hugo", "BTS", None)], [("101", "B", "Lycée Hugo", "BTS", 0)], {}),
    ("a small word", [("1", "A", "IFSI", "D.E Infirmier - rentrée en septembre", 0)], [("101", "A", "IFSI", "D.E Infirmier - rentrée de septembre", 0)], {"101": "1"}),
    ("the month said by the school's name", [("1", "A", "IFSI - rentrée en septembre", "D.E Infirmier", 0)], [("101", "A", "IFSI", "D.E Infirmier - rentrée de septembre", 0)], {"101": "1"}),
    ("another month", [("1", "A", "IFSI", "D.E Infirmier - rentrée en février", 0)], [("101", "A", "IFSI", "D.E Infirmier - rentrée de septembre", 0)], {}),
    ("the month said by the ministry's line only", [("1", "A", "IFSI", "D.E Infirmier", 0, "rentrée de février")], [("101", "A", "IFSI", "D.E Infirmier", 0)], {}),
    ("the month on one map only: left to check", [("1", "A", "IFSI", "D.E Infirmier", 0, "rentrée de février")], [("101", "A", "IFSI", "D.E Infirmier - rentrée en février", 0)], {}),
    ("the words in another order", [("1", "A", "CREPS", "BPJEPS - Activités aquatiques et de la natation", 0)], [("101", "A", "CREPS", "BPJEPS - Natation et activités aquatiques", 0)], {}),
    ("two programmes of one title", [("1", "A", "EBS French Track", "Bac + 5", 0), ("2", "A", "EBS European track", "Bac + 5", 0)],
     [("101", "A", "EBS French Track", "Bac + 5", 0), ("102", "A", "EBS European Track", "Bac + 5", 0)], {"101": "1", "102": "2"}),
    ("two alike, nothing to tell", [("1", "A", "EBS", "Bac + 5", 0), ("2", "A", "EBS", "Bac + 5", 0)], [("101", "A", "EBS", "Bac + 5", 0)], {}),
    ("three variants (owner: never mix them)", [("1", "A", "Lycée Joffre", "CPES - Maths, économie", 0)],
     [("101", "A", "Lycée Joffre", "CPES - Maths, sciences de la vie", 0), ("102", "A", "Lycée Joffre", "CPES - Maths, sciences de la matière", 0)], {}),
    ("one variant for another", [("1", "A", "Lycée Joffre", "CPES - Maths, économie", 0)], [("101", "A", "Lycée Joffre", "CPES - Maths, sciences de la vie", 0)], {}),
    ("two new ones for one", [("1", "A", "Lycée Hugo", "BTS", 0)], [("101", "B", "Lycée Hugo", "BTS", 0.1), ("102", "C", "Lycée Hugo", "BTS", 0.2)], {})]


def av5(A) -> list:
    bad = []
    for quoi, vieux, neufs, veut in DOUBLES:
        con = duckdb.connect(":memory:")
        con.execute("CREATE SCHEMA core; CREATE SCHEMA meta; CREATE TABLE meta.carto_suivi AS SELECT 2027 a, 2026 b, 10 c, 9 d, 10 e, 5 f")
        con.execute("""CREATE TABLE core.formation_year (session INT, cod_aff_form VARCHAR, cod_uai VARCHAR, g_ea_lib_vx VARCHAR, ville_etab VARCHAR,
            lib_for_voe_ins VARCHAR, detail_forma VARCHAR, fili VARCHAR, fil_lib_voe_acc VARCHAR, taux_acces_ens DOUBLE, apprentissage BOOLEAN)""")
        for t, rows, y in (("cartographie", vieux, 2026), ("carto_nouvelle", neufs, 2027)):
            con.execute(f"""CREATE TABLE core.{t} (cod_aff_form VARCHAR, etab_uai VARCHAR, etab_nom VARCHAR, nom_long VARCHAR, commune VARCHAR, type_formation VARCHAR,
                etablissement_id_paysage VARCHAR, apprentissage BOOLEAN, carto_session INT, fiche_url VARCHAR, lat DOUBLE, lon DOUBLE)""")
            for cod, uai, ecole, titre, km, *_r in rows:
                con.execute(f"INSERT INTO core.{t} VALUES (?, ?, ?, ?, 'V', 'X', NULL, false, ?, NULL, ?, 5)", [cod, uai, ecole, titre, y, None if km is None else 45 + km / 111.2])
        for cod, _, ecole, _t, _km, *mois in vieux:            # the ministry's own title differs: only the maps can link
            con.execute("INSERT INTO core.formation_year VALUES (2025, ?, 'Z', ?, 'V', 'autre titre', ?, 'X', NULL, 50, false)", [cod, ecole, mois[0] if mois else None])
        got = A._liens(con)
        if {n: o[0] for n, (g, o) in got["avant"].items() if g == "meme" and len(o) == 1} != veut or got["apres"] != {o: n for n, o in veut.items()}:
            bad.append((quoi, got))
    return bad


PETITS_RT = {"a", "au", "aux", "d", "de", "des", "du", "en", "et", "l", "la", "le", "les", "ou", "rentree", "janvier", "fevrier", "mars", "septembre", "octobre"}
VAGUES_RT = PETITS_RT | {"antenne", "arrondissement", "campus", "ecole", "institut", "lycee", "site", "universite"}


def meme_lieu(n, o) -> bool:
    """AV2's own reading of the second rule, (uai, school, title, lat, lon) each: same title but small words, same school there."""
    import math
    n, o = ([y.replace("’", " ") if isinstance(y, str) else y for y in x] for x in (n, o))
    titre = [[m for m in fold(x[2]).split() if m not in PETITS_RT] for x in (n, o)]
    mois = [sorted(set(re.findall(r"janvier|fevrier|mars|septembre|octobre", " ".join(re.findall(r"rentree (?:\w+ )?\w+", fold(f"{x[1]} {x[2]}")))))) for x in (n, o)]
    e = [set(fold(x[1]).split()) - VAGUES_RT for x in (n, o)]
    if not titre[0] or titre[0] != titre[1] or mois[0] != mois[1]:
        return False
    if n[0] and n[0] == o[0]:
        return True
    if None in (*n[3:], *o[3:]) or not e[0] or not e[1] or not (e[0] <= e[1] or e[1] <= e[0]):
        return False
    km = math.dist((n[3] * 111.2, n[4] * 111.2 * math.cos(math.radians(n[3]))), (o[3] * 111.2, o[4] * 111.2 * math.cos(math.radians(n[3]))))
    return km <= (3 if e[0] == e[1] else 1)


def fold(s) -> str:
    import unicodedata
    return " ".join(re.findall(r"[a-z0-9]+", "".join(ch for ch in unicodedata.normalize("NFKD", s or "") if ord(ch) < 128).lower()))


def av2(con, A) -> tuple[list, str]:
    from suptracker import carte_suivie as CS
    bad, L = [], A._liens(con)
    latest = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
    onmap = {c for (c,) in con.execute("SELECT cod_aff_form FROM core.carto_nouvelle").fetchall()}
    sies = {r[0]: r for r in con.execute("SELECT cod_aff_form, cod_uai, lib_for_voe_ins, detail_forma, fili, ville_etab, fil_lib_voe_acc FROM core.formation_year WHERE session = ?", [latest]).fetchall()}
    k26 = {r[0]: r for r in con.execute("SELECT cod_aff_form, etab_uai, nom_long FROM core.cartographie WHERE carto_session = ?", [CS.etat(con)["session_precedente"]]).fetchall()}
    new = {r[0]: r for r in con.execute("SELECT cod_aff_form, etab_uai, nom_long, type_formation, commune, etab_nom FROM core.carto_nouvelle WHERE NOT apprentissage").fetchall() if r[0] not in sies}
    olds = {c for _, cs in L["avant"].values() for c in cs}
    if olds & onmap:
        bad.append(("an older formation still on the map", sorted(olds & onmap)[:3]))
    lieu = {t: {r[0]: r[1:] for r in con.execute(f"SELECT cod_aff_form, etab_uai, etab_nom, nom_long, lat, lon FROM core.{t} WHERE carto_session = ? AND NOT coalesce(apprentissage, false)", [y]).fetchall()}
            for t, y in (("carto_nouvelle", CS.etat(con)["session"]), ("cartographie", CS.etat(con)["session_precedente"]))}
    seuls = {c for c in new if c not in L["avant"] and c not in CS.lieux(con)}
    partis = [o for o in lieu["cartographie"] if o in sies and o not in onmap and o not in olds]
    for c in seuls:                          # nothing left aside: a formation called new has no lone twin among those that left
        j = [o for o in partis if meme_lieu(lieu["carto_nouvelle"][c], lieu["cartographie"][o])]
        if len(j) == 1 and sum(meme_lieu(lieu["carto_nouvelle"][x], lieu["cartographie"][j[0]]) for x in seuls) == 1:
            bad.append((c, j, "its older number not found"))
    n = {"meme": 0, "sante": 0, "mention": 0, "lieu": 0}
    ids = dict(con.execute("SELECT cod_aff_form, id_resolu FROM ref.formation_etablissement WHERE session = ?", [latest]).fetchall())
    pid = dict(con.execute("SELECT cod_aff_form, etablissement_id_paysage FROM core.carto_nouvelle").fetchall())
    for c, (g, cs) in L["avant"].items():
        n[g] += 1
        if c not in new:
            bad.append((c, "not a new formation"))
            continue
        if g == "meme":
            o = sies[cs[0]]
            k = k26.get(cs[0], (None, None, None))
            names = {fold(o[2]), fold(f"{o[2]} {o[3] or ''}"), fold(k[2])}
            twins = [x for x in new.values() if x[1] == new[c][1] and fold(x[2]) == fold(new[c][2])]
            if cs[0] in lieu["cartographie"] and meme_lieu(lieu["carto_nouvelle"][c], lieu["cartographie"][cs[0]]) and L["apres"].get(cs[0]) == c and len(cs) == 1 \
                    and (fold(new[c][2]) not in names or new[c][1] not in (o[1], k[1]) or len(twins) != 1):
                n["lieu"] += 1
                e = [set(fold(lieu[t][x][1]).split()) - VAGUES_RT for t, x in (("carto_nouvelle", c), ("cartographie", cs[0]))]
                if len(twins) != 1 and e[0] != e[1]:
                    bad.append((c, cs, "one of several, and not by its name"))
                continue
            if len(cs) != 1 or fold(new[c][2]) not in names or new[c][1] not in (o[1], k[1]) or len(twins) != 1 or L["apres"].get(cs[0]) != c:
                bad.append((c, cs, "same name"))
        elif g == "mention":        # audit 10, PR 12: the licences of the same mention there (names re-read with this file's own fold)
            ment = [fold(x) for x in re.split(r"\s+-\s+", new[c][2])]
            for x in cs:
                om = [fold(y) for y in re.split(r"\s+-\s+", sies[x][2])]
                if new[c][1] not in (sies[x][1], k26.get(x, (0, None))[1]) or sies[x][4] != "Licence" or "LPS" in new[c][3] or ment[:2] != om[:2] or ment[0] != "licence":
                    bad.append((c, x, "mention"))
        else:
            sujet = fold(new[c][2]).replace("licence portail sante", "", 1).strip()
            for x in cs:
                o = sies[x]
                if "LPS" not in new[c][3] or ids.get(x) != pid[c] or o[4] not in ("PASS", "Licence_Las") or (o[4] == "Licence_Las" and not f"{sujet} ".startswith(fold(o[6]) + " ")):
                    bad.append((c, x, "health"))
            for f in ("PASS", "Licence_Las"):
                v = {fold(sies[x][5]) == fold(new[c][4]) for x in cs if sies[x][4] == f}
                if len(v) == 2:
                    bad.append((c, "other towns beside its own"))
    for c in list(L["avant"])[:: max(1, len(L["avant"]) // 25)]:
        d = A.lire(con, c)
        for f in d["formations"]:
            w = [[y, t] for y, t in con.execute("SELECT session, taux_acces_ens FROM core.formation_year WHERE cod_aff_form = ? ORDER BY 1", [f["cod_aff_form"]]).fetchall()]
            opt = re.search(r"option (.+)$", (k26.get(f["cod_aff_form"]) or (0, 0, ""))[2] or "")
            if f["sigle"] == "PASS" and f["precision"] != (f"option {opt.group(1).strip()}" if opt else sies[f["cod_aff_form"]][3]):
                bad.append((c, f["cod_aff_form"], "option", f["precision"]))
            if f["annees"] != w:
                bad.append((c, f["cod_aff_form"], "rates"))
        if len(d["formations"]) + d["autres"] != len(L["avant"][c][1]) or len(d["formations"]) > 6 or set(d) != {"cod_aff_form", "genre", "formations", "autres"}:
            bad.append((c, "count or an extra field", list(d)))
    if not n["meme"] or not n["sante"] or not n["mention"] or A.lire(con, "0") is not None:
        bad.append(n)
    return bad, str(n)


def av3(js: str) -> list:
    bad = []
    names = [x for x in ("esc", "isNum", "fmt", "pct0", "RUPT_TAUX", "ruptureOf", "ruptureCut", "ruptureTxt", "RUPT_WHAT", "ruptureNote", "LPS_URL", "lpsText", "LPS_PHRASE",
                         "AVANT_TXT", "avantFold", "avantHtml", "carteFiche", "apresHtml") if re.search(rf"(?:function|const) {x}\b", js)]
    d = {"genre": "sante", "autres": 2, "formations": [
        {"cod_aff_form": "1", "sigle": "PASS", "formation": HOSTILE, "etablissement": HOSTILE, "ville": "Lyon", "precision": None, "annees": [[2024, 40.4], [2025, None]]},
        {"cod_aff_form": "2", "sigle": None, "formation": "B", "etablissement": "E", "ville": "V", "precision": "P", "annees": [[2025, 61.0]]}]}
    url = "https://dossierappel.parcoursup.fr/Candidats/public/fiches/afficherFicheFormation?g_ta_cod=9"
    out = node(js, names, f"""[avantHtml({json.dumps(d)}), avantHtml({json.dumps({**d, "genre": "meme", "autres": 0})}), avantFold("7"), avantFold("8"),
        apresHtml({json.dumps({"session": 2027, "formation": HOSTILE, "fiche_url": url})}), apresHtml({json.dumps({"session": 2027, "formation": "x", "fiche_url": "javascript:1"})}), apresHtml(null)]""",
               meta={"ruptures": {"taux_acces_ens": {"depuis": 2025}}}, prelude='const ABS = { avant: new Set(["7"]) };\n' + jstext.titre_defs(js))
    a, m, f7, f8, ap, js_, nul = out
    t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", a)).replace("\u202f", " ").replace("\xa0", " ")
    if "<img" in a + ap or "2024 40 %" not in t or "2025 —" not in t or "2025 61 %" not in t or "2024 —" not in t:
        bad.append(("card", t[:400]))
    if "n'est plus calculé comme avant" not in t or 'class="av-cut"' not in a or "Et 2 autres" not in t or "remplace le PASS et les L.AS" not in t:
        bad.append(("notes", t[-500:]))
    if "Parcoursup ↗" not in a or "sans doute la même" not in m or "Et 0" in m:
        bad.append("the two kinds are not told apart")
    if re.search(r"\bchance|\bzone\b|\bvous serez\b", t, re.I) or "pas la nouvelle" not in t:
        bad.append("a promise, or whose figures they are is not said")
    if 'data-avant="7"' not in f7 or f8 or js_ or nul or "sans doute la même" not in ap:
        bad.append(("wiring", f7, f8, js_))
    if "${avantFold(f.cod_aff_form)}" not in top(js, "carteCard") or "${apresHtml(d.carte.apres)}" not in js or 'matches("details[data-avant]")' not in js:
        bad.append("not on the card or on the old page")
    return bad


MPY = [("two old ones", "len(b.get(k, ())) == 1:", "len(b.get(k, ())) >= 1:"), ("two new ones", "if len(a[k]) == 1 and", "if"),
       ("any establishment", "a.setdefault((uai, norm(nom)), set())", 'a.setdefault(("B", norm(nom)), set())'),
       ("an entry month ignored", "if n_old[o] == 1 and ren[n] == ren[o]:", "if n_old[o] == 1:"),
       ("apprenticeship linked", "FROM core.carto_nouvelle WHERE NOT coalesce(apprentissage, false)\n", "FROM core.carto_nouvelle WHERE true\n"),
       ("every type is a health licence", 'if "LPS - Licence Portail Santé" not in (typ or ""):', 'if "Licence" not in (typ or ""):'),
       ("any subject", '(f == "PASS" or (r[2] and (sujet == r[2] or sujet.startswith(r[2] + " "))))', "True"),
       ("other towns too", "in sorted(here or rows,", "in sorted(rows,"),
       ("the option of the subject last", "f == \"PASS\" and not (opts", "f == \"PASS\" and bool(opts"), ("any university", "for r in by.get(pid, [])", "for v in by.values() for r in v")]
MLI = [("a neighbour's formation", "(e <= eo or eo <= e) and", "True and"), ("the same name anywhere", "<= loin:", "< math.inf:"),
       ("part of a name as far as the whole", "PLACE_KM if e != eo else ECOLE_KM", "ECOLE_KM"), ("the whole name in its street only", "PLACE_KM if e != eo else ECOLE_KM", "PLACE_KM"),
       ("no name at all", "e and eo and (", "("), ("the order of the words forgotten", "return tuple(m for m in _mots(nom) if m not in PETITS)", "return tuple(sorted(m for m in _mots(nom) if m not in PETITS))"),
       ("small words kept", "return tuple(m for m in _mots(nom) if m not in PETITS)", "return tuple(_mots(nom))"),
       ("the month forgotten", "par.get((t, _rentree(n[2], n[3])), ())", "[o for k, v in par.items() if k[0] == t for o in v]"),
       ("one of several at random", "if len(os) == 1 and len(deux[os[0]]) == 1}", "}"), ("two new ones for one old", "if len(os) == 1 and len(deux[os[0]]) == 1}", "if len(os) == 1}"),
       ("the programmes not told apart", "            got = [g for g in got if g[1]]\n", "            pass\n"),
       ("the old page not told", """            out["avant"][n] = ("meme", [o])\n            out["apres"][o] = n\n    if not TB""", """            out["avant"][n] = ("meme", [o])\n    if not TB"""),
       ("the ministry's month forgotten", "        if ren[n] == ren[o]:              # the month", "        if True:              # the month"),
       ("the variants of a title mixed", "return tuple(m for m in _mots(nom) if m not in PETITS)", "return tuple(m for m in _mots(nom) if m not in PETITS)[:2]")]
MJS = [("name unescaped", '">${titreHtml(f.formation)}</a><div', '">${f.formation || ""}</a><div'), ("a missing rate reads 0", 'pct0(a[1]) : "—"', 'pct0(a[1]) : "0 %"'),
       ("the break unsaid", "${ruptureNote(years, RUPT_TAUX)}\n    <p class=\"muted\">Ces chiffres", "\n    <p class=\"muted\">Ces chiffres"),
       ("whose figures unsaid", "Ces chiffres décrivent les anciennes formations, pas la nouvelle", "Ces chiffres décrivent la formation"),
       ("fold gone", "${avantFold(f.cod_aff_form)}`", "`"), ("any address", "(a && carteFiche({ fiche: a.fiche_url }) ?", "(a ?")]


def run(db: Path, real: bool) -> list[dict]:
    py, js = PY.read_text(encoding="utf-8"), APP.read_text(encoding="utf-8")
    A = module(py)
    out = [{"check": k, "ok": not v, "detail": str(v[:3])} for k, v in (("AV1", av1(A)), ("AV5", av5(A)), ("AV3", av3(js)))]
    if real:
        con = duckdb.connect(str(db), read_only=True)
        try:
            bad, txt = av2(con, A)
        finally:
            con.close()
        out.append({"check": "AV2", "ok": not bad, "detail": f"{txt}; {bad[:3]}"})
    missed = []
    for name, a, b in MPY + MLI + MJS:
        src = js if (name, a, b) in MJS else py
        if src.count(a) != 1:
            missed.append((name, f"anchor ×{src.count(a)}"))
            continue
        try:
            caught = bool((av5 if (name, a, b) in MLI else av1)(module(src.replace(a, b))) if src is py else av3(src.replace(a, b)))
        except Exception:  # noqa: BLE001 - a crash is a catch
            caught = True
        if not caught:
            missed.append((name, "missed"))
    out.append({"check": "AV4 mutants", "ok": not missed, "detail": f"{len(MPY + MLI + MJS)} tried, missed {missed}"})
    return out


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
