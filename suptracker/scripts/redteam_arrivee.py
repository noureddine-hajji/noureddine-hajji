#!/usr/bin/env python3
"""Red team: what « nouvelle » means (owner, 2026-12-25: « je trouve bizarre le classement des formations », « Corriger en premier »).

AR1 the build, on crafted exports: the first session of each code and Parcoursup's group, whatever the order of the rows, with no gti
    column, with an apprenticeship, before the 2027 map
AR2 the rules, on a crafted warehouse: a second place has no page AND shares group, school and title with ONE formation that has one;
    « nouvelle » only when the newest map is the first to list a code; no table = nothing changes
AR3 the page: each badge and sentence, the 2026 rate, the other places; two numbers are one formation in every list, link and draft;
    hostile text escaped; 30 words at most, never « fermée », never a chance
AR4 --real: every listed formation has a page on Parcoursup or a reason; the owner's examples; the search; the rates recounted
AR6 --real: the other number answers with the formation itself (page, Plan B, projet), its address moves to it
AR5 mutants, in memory
Usage: python scripts/redteam_arrivee.py [--real] [--db path]"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import types
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import apitext  # noqa: E402  (sprint 8.3: the server, whole)
import duckdb  # noqa: E402

import carte_ref as REF  # noqa: E402
import nodefile  # noqa: E402

PKG = ROOT / "suptracker"
APP = PKG / "static" / "app.js"
OWNER = {"36775": "36722", "36776": "36724", "38002": "38000", "38003": "38001", "38004": "37972"}   # the CPES of Lyon and Montpellier


def module(name: str, src: str | None = None):
    m = types.ModuleType(f"suptracker.{name}_ar")
    m.__package__, m.__file__ = "suptracker", str(PKG / f"{name}.py")
    exec(compile(src or apitext.chemin(PKG / f"{name}.py").read_text(encoding="utf-8"), m.__file__, "exec"), m.__dict__)  # noqa: S102
    return m


# ------------------------------------------------------------------ AR1
def ar1(H) -> list:
    rows = [(2027, "A", "A", None), (2022, "A", "Z", None), (2027, "B", "A", None), (2026, "B", "A", None), (2027, "C", "C", None),
            (2024, "D", "D", None), (2027, "E", None, "Formations en apprentissage"), (2025, "E", "A", None), (2026, "F", "F", None), (2027, "F", "F", None)]
    bad = []
    for gti, order, years in ((True, 1, 0), (True, -1, 0), (False, 1, 0), (True, 1, -1)):
        con = duckdb.connect()
        for s in ("core", "meta"):
            con.execute(f"CREATE SCHEMA {s}")
        con.execute("CREATE TABLE meta.schema_audit (session INTEGER, field VARCHAR, src VARCHAR, how VARCHAR)")
        d = Path(tempfile.mkdtemp())
        try:
            con.execute(f"CREATE TABLE x (annee VARCHAR, gta VARCHAR, {'gti' if gti else 'autre'} VARCHAR, app VARCHAR, nm VARCHAR, etab_nom VARCHAR, commune VARCHAR)")
            con.executemany("INSERT INTO x VALUES (?, ?, ?, ?, 'Licence', 'U', 'V')", [(str(y + years), c, g, a) for y, c, g, a in rows[::order]])
            con.execute(f"COPY x TO '{d / 'cartographie.parquet'}' (FORMAT parquet)")
            H.build_cartographie(con, d)
        finally:
            shutil.rmtree(d, ignore_errors=True)
        got = {c: (g, y) for c, g, y in con.execute("SELECT * FROM core.carto_origine").fetchall()}
        want = {c: (next(g for y, k, g, _ in rows if k == c and y == 2027) if gti else None, min(y for y, k, *_ in rows if k == c)) for c in "ABCEF"} if not years else {}
        if got != want:
            bad.append((gti, order, years, got, want))
    return bad


# ------------------------------------------------------------------ AR2
T, U = "CPES - Sciences", "Université d'Ici / Lycée du Parc (Ici  7e  Arrondissement - 69)"
#        code, group, school, title, town, first session, page, apprenticeship, in the ministry's campaign
CASES = [("10", "g1", U, T, "Ici 7e", 2022, True, False, True), ("11", "g1", U, T, "Ici 6e", 2022, False, False, False),        # the CPES of Lyon
         ("20", "g2", "E", T, "V", 2020, True, False, False), ("21", "g2", "E", T, "W", 2021, True, False, False),                # its own page: kept
         ("30", "g3", "E", T, "V", 2024, True, False, True), ("31", "g3", "E", "CPES - Lettres", "W", 2025, False, False, False),   # another title
         ("40", "g4", "E", T, "V", 2026, True, False, True), ("41", "g4", "F", T, "W", 2026, False, False, False),                 # another school
         ("50", "g5", "E", T, "V", 2026, True, False, True), ("51", "g5", "E", T, "W", 2026, True, False, True), ("52", "g5", "E", T, "X", 2027, False, False, False),   # two at once
         ("60", "g6", "E", T, "V", 2027, False, False, False), ("61", "g6", "E", T, "W", 2027, False, False, False),               # neither has a page
         ("70", "g7", "E", T, "V", 2022, True, True, False), ("71", "g7", "E", T, "W", 2022, False, False, False),                 # an apprenticeship offer
         ("80", "g8", "E", T, "V", 2022, True, False, True), ("81", "g8", "E", T, "W", 2022, False, False, True),                  # the ministry knows it
         ("90", None, "E", T, "V", 2022, True, False, True), ("91", None, "E", T, "W", None, False, False, False),                 # no group, no date
         ("14", "g10", "Z", T, "V", 2022, True, False, True), ("15", "g11", "Z", T, "W", 2022, False, False, False),              # another group
         ("12", "g1", U, T, "Ici 7e", 2023, False, False, False), ("99", "g9", "E", T, "V", 2027, True, False, False)]
SITES = {"11": "10", "12": "10"}


def warehouse(origine=True):
    con = duckdb.connect()
    for s in ("core", "meta"):
        con.execute(f"CREATE SCHEMA {s}")
    cols = ("cod_aff_form VARCHAR, etab_nom VARCHAR, nom_long VARCHAR, commune VARCHAR, departement VARCHAR, etab_uai VARCHAR, lat DOUBLE, lon DOUBLE, types_etab VARCHAR, "
            "type_formation VARCHAR, mention_lib VARCHAR, internat VARCHAR, distance VARCHAR, amenag_sport BOOLEAN, amenag_art BOOLEAN, fiche_url VARCHAR, carto_session BIGINT, apprentissage BOOLEAN")
    con.execute(f"CREATE TABLE core.carto_nouvelle ({cols})")
    con.execute("CREATE TABLE core.formation_year (session INTEGER, cod_aff_form VARCHAR)")
    con.execute("CREATE TABLE core.fiche_identite (cod_aff_form VARCHAR)")
    con.execute("CREATE TABLE meta.carto_suivi AS SELECT 2027 a, 2026 b, 10 c, 9 d, 1 e, 1 f")
    con.execute("INSERT INTO core.formation_year VALUES (2024, '21'), (2025, '0')")
    if origine:
        con.execute("CREATE TABLE core.carto_origine (cod_aff_form VARCHAR, groupe VARCHAR, premiere_session BIGINT)")
    for c, g, e, t, v, y, page, app, sies in CASES:
        con.execute("INSERT INTO core.carto_nouvelle (cod_aff_form, etab_nom, nom_long, commune, carto_session, apprentissage, lat, lon, departement) VALUES (?, ?, ?, ?, 2027, ?, ?, 4.123456, ?)", [c, e, t, v, app, None if c == "12" else 45.123456, v])
        if origine:
            con.execute("INSERT INTO core.carto_origine VALUES (?, ?, ?)", [c, g, y])
        if page:
            con.execute("INSERT INTO core.fiche_identite VALUES (?)", [c])
        if sies:
            con.execute("INSERT INTO core.formation_year VALUES (2025, ?)", [c])
    return con


def ar2(CS) -> list:
    bad, con = [], warehouse()
    if CS.lieux(con) != SITES or REF.seconds(con) != SITES:
        bad.append(("second places", CS.lieux(con), REF.seconds(con)))
    listed = [r[0] for r in CS.nouvelles_rows(con)]
    want = {c for c, *_, app, sies in CASES if not app and not sies} - set(SITES)
    if set(listed) != want or len(listed) != len(want) or REF.nouvelles(con) != want:
        bad.append(("listed", sorted(set(listed) ^ want)))
    if [CS.principal(con, c) for c in ("11", "12", "10", "21", "nope")] != ["10", "10", "10", "21", "nope"]:
        bad.append(("a number opens its formation",))
    first = {c: y for c, _, _, _, _, y, *_ in CASES}
    kind = {c: "nouvelle" if y in (None, 2027) else "ouverte" if y == 2026 else "deja" for c, y in first.items()}
    if CS.arrivees(con, list(first)) != {c: (kind[c], first[c]) for c in first}:
        bad.append(("arrivees", CS.arrivees(con, list(first))))
    v11 = next(v for c, _, _, _, v, *_ in CASES if c == "11")
    p = CS.autres_lieux(con)
    if {c: {k: x[k] for k in ("avec", "villes", "codes", "points")} for c, x in p.items()} != {"10": {"avec": "Lycée du Parc", "villes": ["Ici 6e"], "codes": ["11", "12"],
            "points": [(45.1235, 4.1235, v11)]}} or p["10"]["noms"] != " ".join(next((e, t) for c, _, e, t, *_ in CASES if c == "10")):
        bad.append(("other places", p))
    from suptracker import carte as CA
    said = [CA.lieu_dit({"avec": "CY Ecole de Design", "villes": ["Paris 5e", "Paris 12e"], "codes": ["1"], "points": []}, *a) for a in
            (("CY Tech / CY - Ecole de Design", "Paris  5e  Arrondissement"), ("CY Tech", "Lyon", None), ("CY Tech", "Établissement ailleurs", "Paris 12e"))]
    if [(x["avec"], x["villes"]) for x in said] != [(None, ["Paris 12e"]), ("CY Ecole de Design", ["Paris 5e", "Paris 12e"]), ("CY Ecole de Design", ["Paris 5e"])]:
        bad.append(("a town said twice", said))
    old = warehouse(origine=False)
    if CS.lieux(old) or CS.autres_lieux(old) or CS.principal(old, "11") != "11" or CS.arrivees(old, ["11"]) != {"11": ("nouvelle", None)} or "11" not in {r[0] for r in CS.nouvelles_rows(old)}:
        bad.append(("a warehouse built before",))
    return bad


# ------------------------------------------------------------------ AR3
def cut(js: str, a: str, b: str) -> str:
    i = js.index(a)
    return js[i:js.index(b, i)]


X = '<b onclick="x">'
PROG = """let META = null; const PROJET_MAX = 99; const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => "&#" + c.charCodeAt(0) + ";"), metaYears = () => [2024, 2025], pct = (x) => `${x} %`, fmt = String;
const titreHtml = esc, acadDe = esc, narrow = () => false, STATUT_LABEL = {}, paidBadge = () => "", vmNote = () => "", ICONS = { places: "" };
const campagneCard = (c) => c ? "C26" : "", ficheSuivanteCard = () => "", quotasCard = () => "", grilleCard = () => "", criteresCard = () => "", jpoCard = () => "", decouvrirCard = () => "", feedbackBox = () => "", reportLink = () => "", avantHtml = () => "";
const carteFiche = (o) => o.fiche || null, titreCourt = (s) => s, voeuButton = (c) => `[ADD ${esc(c)}]`, bindCriteres = () => {}, bindVoeuButton = () => {}, $view = { innerHTML: "" };
const carteZone = () => "autre", fraisBadge = () => "", carteUI = {}, lasBadge = () => "", avantFold = () => "", carteMentionTail = () => "", carteMore = () => "", carteAppTool = () => "", appParcours = () => "", ZONES = {};
//CODE//
const ks = ["nouvelle", "ouverte", "deja", "code"], mk = (o) => ({ cod_aff_form: "5", session: 2025, etablissement: "E", formation: "F", ville: "V", fiche_url: "https://f", ...o });
const page = (d) => { viewNouvelle(d); return $view.innerHTML; }, card = (o) => carteCard({ stats: false, nouvelle: true, cod_aff_form: "5", etablissement: "E", formation: "F", ville: "V", ...o }, {});
const out = { txt: {}, nu: arriveeTxt({}, 2025) };
for (const a of ks) for (const t of [0, 1]) { const o = { ...(a === "nouvelle" ? {} : { arrivee: a, depuis: a === "deja" ? 2022 : 2026 }), ...(t ? { taux_suivant: { taux: 62.5, session: 2026 } } : {}) };
  out.txt[a + t] = { badge: arriveeBadge(o), txt: arriveeTxt(o, 2025), row: nouvelleHtml(o), page: page({ nouvelle: mk(o) }), card: card(o) }; }
META = { fusions: { 11: "10", 12: "10" } };
const S = {}, garder = (k, v) => { S[k] = JSON.stringify(v); }, lsStore = () => ({ getItem: (k) => S[k] ?? null }), document = { querySelectorAll: () => [] }, profileBar = { render() {} }, track = () => {}, store = { get: (k, d) => (S[k] ? JSON.parse(S[k]) : d) };
//LISTES//
garder("voeux", ["11", "5", "12", "10", "constructor"]); garder("basket", ["12", "5"]);
out.fusion = [voeux.get(), voeux.has("10"), basket.get(), shareCodes("11,10,5"), (voeux.remove("10"), voeux.get()), fusion("constructor"), fusion("5"), (voeux.set([]), voeux.add("11"), voeux.get())];
const br = (t) => ({ coches: [], brouillon: t });
garder("projet", { 11: br("a") }); out.brouillons = [projetLoad()]; garder("projet", { 11: br("a"), 10: br("b") }); out.brouillons.push(projetLoad());
garder("projet", { 11: { coches: [1, 3], brouillon: "a" }, 10: { coches: [0, 3], brouillon: "b" }, 12: { coches: "x", brouillon: "" } }); out.brouillons.push(projetLoad());
garder("projet", { 11: br("a"), 10: {} }); out.brouillons.push(projetLoad()); garder("projet", { 11: br("a"), 10: br("a") }); out.brouillons.push(projetLoad());
META = {}; garder("voeux", ["11"]); out.fusion.push(voeux.get());
out.lieux = [lieuxTxt(null), lieuxTxt({ avec: null, villes: [] }), lieuxTxt({ avec: "Lycée du Parc", villes: ["Lyon 6e"] }), lieuxTxt({ avec: null, villes: ["Paris 5e", "Paris 12e"] })];
const PA = { etablissement: "SP", formation: "Licence", ville: "Paris 7e", dep: "75", region: "IDF", academie: "Paris", lat: 48.85, lon: 2.33, cod_aff_form: "77",
  lieux: { avec: "Fac Ü", villes: ["Reims"], points: [[49.26, 4.04, "51", "Grand-Est", "Reims"]] } }, P0 = { ...PA, cod_aff_form: "78", lieux: undefined };
const RE = { lat: 49.26, lon: 4.04, km: 25 }, vu = (f, F) => !!carteCommon(f, F, null);
out.campus = [PA, P0].map((f) => [vu(f, { autour: RE }), vu(f, { lieu: { t: "dep", v: "51" } }), vu(f, { lieu: { t: "acad", v: "Reims" } }), vu(f, { lieu: { t: "region", v: "IDF" } }),
  carteHas(f, "acad", "Reims"), carteHas(f, "acad", "Paris"), Math.round(carteKm({ lat: 48.85, lon: 2.33 }, f)), carteOfferMatch(f, { terms: [["reims"], [" fac u "]] }), vu(f, { lieu: { t: "dep", v: "13" } })]);
out.vise = [carteVise(PA, { t: "dep", v: "51" }), carteVise(PA, { t: "region", v: "IDF" }), carteVise(PA, null), carteVise(P0, { t: "dep", v: "75" }), carteVise({ ...PA, lieux: { points: [[52.4, 13.3, "99", null, "Etranger"]] } }, null)];
out.nums = [numerosTxt("5", null), numerosTxt("10", { codes: ["11", "12"] })];
out.dedans = [card({ lieux: { avec: "Lycée du Parc", villes: [] } }), page({ nouvelle: mk({ lieux: { avec: "Lycée du Parc", villes: [] } }) })];
const H = '<b onclick="x">', h = { depuis: H, taux_suivant: { taux: 1, session: H }, lieux: { avec: H, villes: [H] }, codes: [H] };
out.hostile = [...ks, H, "constructor"].map((a) => { try { return page({ nouvelle: mk({ ...h, lieux: { ...h.lieux, codes: [H] }, arrivee: a }) }) + card({ ...h, arrivee: a }) + nouvelleHtml({ ...h, arrivee: a }); } catch (e) { return "<b THROW " + e.message; } }).join("");
process.stdout.write(JSON.stringify(out));"""
BADGE = {"nouvelle": "nouvelle", "ouverte": "ouverte en 2026", "deja": "sans chiffres 2025", "code": "nouveau code"}
WORD = {"nouvelle": "Formation nouvelle", "ouverte": "Formation ouverte en 2026", "deja": "Formation déjà sur Parcoursup", "code": "Formation sous un nouveau code"}
bare = lambda h: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h)).strip()  # noqa: E731


def ar3(js: str) -> list:
    code = "\n".join((*(re.search(rf"(?m)^const {n} = .*$", js)[0] for n in ("isNum", "suivPeu")), cut(js, "const NOUVELLE_TXT = ", "// owner, 2026-12-22 (step 4 of the plan)"), cut(js, "function carteCard(f, ctx, pinned)", "\n}\n") + "\n}\n",
                      cut(js, "function viewNouvelle(d) {", "async function viewFormation("),
                      cut(js, "function haversineKm(", "const carteZone = "), "const ANCIENNES_REGIONS = {}, CARTE_R3 = [], KW = 0;", cut(js, "const lieuTient = ", "// an apprenticeship offer is not in the search"),
                      cut(js, "function carteHas(f, g, o)", "\n}\n") + "\n}\n", cut(js, "const carteFolded = ", "// audit PR 4: the paid private"),
                      "" if "const foldText = " in PROG else cut(js, "const foldText = ", "\n")))
    lists = "\n".join((cut(js, "const fusion = ", "// ---- sprint 11"), cut(js, "const voeux = {", "// ---- PR 18"), cut(js, "function projetLoad()", "function projetSave("), cut(js, "function shareCodes(", "\n}\n") + "\n}\n"))
    r = nodefile.run(["node", "-e", PROG.replace("//CODE//", code).replace("//LISTES//", lists)], capture_output=True, text=True, timeout=60)
    if r.returncode:
        return [("node", re.sub(r"\s+at .*", "", r.stderr)[-300:])]
    o, bad = json.loads(r.stdout), []
    for k, v in o["txt"].items():
        a, rate = k[:-1], k[-1] == "1"
        if bare(v["badge"]) != BADGE[a] or not v["txt"].startswith(WORD[a]) or "2025 du ministère" not in v["txt"]:
            bad.append((k, "said", bare(v["badge"]), v["txt"]))
        if ("taux d'accès officiel" in v["txt"]) == rate or "pas de zone" not in v["txt"].replace("ni zone", "pas de zone"):
            bad.append((k, "the rate denied beside it, or not said", v["txt"]))
        if a != "nouvelle" and "nouvelle" in bare(v["badge"] + v["txt"] + v["card"] + v["page"]).lower():
            bad.append((k, "« nouvelle » said"))
        for w in ("card", "page"):
            if f'<span class="badge">{BADGE[a]}</span>' not in v[w] or "[ADD 5]" not in v[w] or WORD[a] not in bare(v[w]).replace("&#39;", "'"):
                bad.append((k, w, bare(v[w])[:200]))
        if ("Taux d'accès 2026 62.5 % tous candidats" in bare(v["card"])) != rate:
            bad.append((k, "the 2026 rate on the card", bare(v["card"])))
        if BADGE[a] not in v["row"] or "Pas de zone" not in v["row"]:
            bad.append((k, "row", v["row"]))
    if o["fusion"] != [["10", "5"], True, ["10", "5"], ["10", "5"], ["5"], "constructor", "5", ["10"], ["11"]]:
        bad.append(("two numbers, one formation", o["fusion"]))
    if o["brouillons"] != [{"10": {"coches": [], "brouillon": "a"}}, {"10": {"coches": [], "brouillon": "b\n\na"}}, {"10": {"coches": [0, 1, 3], "brouillon": "b\n\na"}},
                           {"10": {"coches": [], "brouillon": "a"}}, {"10": {"coches": [], "brouillon": "a"}}]:      # a student's text is never dropped
        bad.append(("a draft lost", o["brouillons"]))
    if o["campus"] != [[True, True, True, True, True, True, 0, True, False], [False, False, False, True, False, True, 0, False, False]]:
        bad.append(("found from its other campus", o["campus"]))
    if o["vise"] != [[[49.26, 4.04]], [[48.85, 2.33]], [[48.85, 2.33], [49.26, 4.04]], [[48.85, 2.33]], [[48.85, 2.33]]]:
        bad.append(("the map moved to the campus outside the place", o["vise"]))
    if o["nums"] != ["n° Parcoursup 5", "n° Parcoursup 10 et 11 et 12"]:
        bad.append(("both numbers", o["nums"]))
    if o["lieux"] != ["", "", " · avec Lycée du Parc, aussi à Lyon 6e", " · aussi à Paris 5e et Paris 12e"] or not all("avec Lycée du Parc" in x for x in o["dedans"]):
        bad.append(("other places", o["lieux"]))
    m = re.search(r"<b(?!utton\b)", o["hostile"])            # the page's own buttons are not the hostile <b>
    if m:
        bad.append(("escape", o["hostile"][max(0, m.start() - 80):][:200]))
    words = " ".join(re.sub(r"<(?!/?a\b)[^>]+>", " . ", t) for t in [v[w] for v in o["txt"].values() for w in ("txt", "row")])
    words = re.sub(r"<[^>]+>", "", words)
    if re.search(r"fermée|chance|probab|\b(tu|ton|ta|tes)\b", words) or any(len(s.split()) > 30 for s in re.split(r"(?<=[.!?])\s+", words)):
        bad.append(("words", words[:300]))
    wires = {"the draft page": "ids.includes(fusion(cod)) ? fusion(cod) : ids[0]", "the typed town": "carteKm(L, best) > (km || CARTE_KM_DEFAULT)", "numbers": "${numerosTxt(r.cod_aff_form, d.lieux)}", "the map's move": "flatMap((f) => carteVise(f, F.lieu));", "formation page": "${lieuxTxt(d.lieux)}", "first answer": '"precision", "taux_suivant"];', "count": "`${fmt(nNew)} sans chiffres du ministère`",
             "Mes vœux message": "au moins une formation sans chiffres du ministère", "shared list": 'v.status === "nouvelle" ? nouvelleHtml(v) :', "badge of a row": "return nouvelleHtml(f);"}
    bad += [("wiring", k) for k, a in wires.items() if a not in js]
    i, k = js.find('if (a === "f" && fusion(b) !== b) return location.replace(`#/f/${fusion(b)}`);'), js.find('trackView(ROUTE_NAME[a] || "home"')
    if not 0 < i < k:
        bad.append(("an address: opened after the visit was counted, or not at all", i, k))
    if re.search(r"formation est nouvelle|<span class=\"badge\">nouvelle</span>", js):
        bad.append(("« nouvelle » written flat",))
    return bad


# ------------------------------------------------------------------ AR4
def ar4(con) -> list:
    from suptracker import carte as CA
    from suptracker import carte_suivie as CS
    from suptracker import search as SE
    bad, sec = [], REF.seconds(con)
    if CS.lieux(con) != sec or {k: sec.get(k) for k in OWNER} != OWNER:
        bad.append(("second places", len(sec), {k: sec.get(k) for k in OWNER}))
    # owner, 2026-12-25: « attention de ne pas mélanger les formations entre elles »: the CPES of Montpellier are three (économie, matière, vie)
    name = {c: (e, t) for c, e, t in con.execute("SELECT cod_aff_form, etab_nom, nom_long FROM core.carto_nouvelle").fetchall()}
    if mixed := [(a, b) for a, b in CS.lieux(con).items() if name[a] != name[b] or None in name[a]]:
        bad.append(("two formations merged", mixed[:4]))
    for school, cods in (("Montpellier", ("38002", "38003", "38004")), ("ENS de Lyon", ("36775", "36776"))):      # « pareil pour ENS entre ses 2 variantes »
        if len({name[CS.principal(con, c)] for c in cods}) != len(cods):
            bad.append((school, "its CPES merged with one another"))
    rows = {x["cod_aff_form"]: x for x in CA.nouvelles(con)}
    if set(rows) != REF.nouvelles(con):
        bad.append(("listed", len(rows)))
    first = dict(con.execute("SELECT cod_aff_form, premiere_session FROM core.carto_origine").fetchall())
    s, sies = CS.etat(con)["session"], con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
    for c, x in rows.items():
        y, a = first[c], x.get("arrivee", "nouvelle")
        if (a == "nouvelle") != (y == s and a != "code") or a == "ouverte" and not sies < y < s or a == "deja" and y > sies or a == "code" and y <= sies or a not in WORD:
            bad.append((c, a, y))
    pages = {r[0] for r in con.execute("SELECT cod_aff_form FROM core.fiche_identite").fetchall()}
    if lost := set(rows) - pages:
        print(f"  listed without a page read: {len(lost)} {sorted(lost)[:8]}")
    if len(lost) > 0.02 * len(rows):
        bad.append(("listed with no page on Parcoursup", len(lost)))
    n = {c: (k, t) for c, k, t in con.execute("SELECT cod_aff_form, en_position, confirmes FROM core.rapport WHERE session = ?", [sies + 1]).fetchall()}
    for c, x in rows.items():
        k, t = n.get(c, (None, None))
        want = round(100 * k / t, 1) if t and t >= 20 and k is not None and k <= t else None
        if (x.get("taux_suivant") or {}).get("taux") != want:
            bad.append((c, "rate", x.get("taux_suivant"), want))
    for q, want in (("emlyon", {"26203", "31992"}), ("cpes lycée du parc", {"36722", "36724"}), ("cpes lyon 6e", {"36722", "36724"}), ("cpes joffre", {"37972", "38000", "38001"})):
        got = [r["cod_aff_form"] for r in SE.search(con, q)["results"]]
        if set(got) != want:                                     # « parc » matched « Parcours : … »: 14 formations, not one of Lyon
            bad.append((q, got[:6]))
    for q, cod in (("sciences po reims", "32566"), ("sciences po marne", "32566"), ("sciences po grand est", "32566"), ("sciences po champagne ardenne", "32566"),
                   ("emlyon loire", "26203"), ("cy tech yvelines", "31243"), ("double licence histoire seine et marne", "36051")):
        if cod not in {r["cod_aff_form"] for r in SE.search(con, q, limit=100)["results"]}:
            bad.append((q, "not found from its other campus"))
    # a formation without the ministry's figures is matched in the browser, on the words the engine sends (carteOfferMatch)
    if [SE.offer_terms(q) for q in ("lycée du parc", "licence parcours histoire")] != [[[" parc ", " parcs "]], [[" licence "], ["histoire"]]]:
        bad.append(("« parc » inside « parcours »", SE.offer_terms("lycée du parc")))
    pts = {x["cod_aff_form"]: x["lieux"]["points"] for xs in CA._layer(con)[0].values() for x in xs if x.get("lieux")}
    if set(pts) - set(sec.values()) or pts.get("32566") != [[49.2559, 4.0403, "51", "Grand-Est", "Reims"]] or sum(map(len, pts.values())) != len(sec):
        bad.append(("the other campuses' places", len(pts), pts.get("32566")))
    print("  " + ", ".join(f"{k} {v}" for k, v in Counter(x.get("arrivee", "nouvelle") for x in rows.values()).items()) + f", second places {len(sec)}")
    return bad


# ------------------------------------------------------------------ AR6
def ar6(db: Path) -> list:
    """In a process of its own: the API opens the warehouse named by its environment."""
    prog = f"""import json, sys
sys.path[:0] = [{str(ROOT)!r}]
from fastapi.testclient import TestClient
from suptracker.api import app
c, out, q = TestClient(app, follow_redirects=False), {{}}, "mention=ab&spe1=MATHS&spe2=PC"
strip = lambda d: {{k: v for k, v in d.items() if k != "moyenne"}}
for t, m in {OWNER!r}.items():
    a, b, h = c.get(f"/api/formation/{{t}}"), c.get(f"/api/formation/{{m}}"), c.get(f"/formation/{{t}}")
    out[t] = [a.status_code, a.json() == b.json(), a.json()["record"]["cod_aff_form"], t in a.json()["lieux"]["codes"], h.status_code, h.headers.get("location"),
              c.get(f"/api/planb/{{t}}?{{q}}").json() == c.get(f"/api/planb/{{m}}?{{q}}").json(), c.get(f"/api/projet/{{t}}").json() == c.get(f"/api/projet/{{m}}").json()]
    un = lambda p: c.get(p.replace("@", t)).content == c.get(p.replace("@", m)).content
    lst = "serie=bg&spe1=MATHS&spe2=PC&mention=ab"
    out[t].append([p for p in ("/api/voeux?ids=@&" + lst, "/api/voeux/completer?ids=@&" + lst, "/api/compare?ids=@", "/api/projet/liste?ids=@", "/api/carte/avant?cod=@", "/api/reorientation/voeux?ids=@",
                               "/api/liste/verifier?ids=@", "/api/jpo/liste?ids=@", "/api/apres-juin/voeux?ids=@") if not un(p) or c.get(p.replace("@", t)).status_code != 200])
    out[t].append([c.get("/api/search/codes", params={{"q": x}}).json()["codes"][:1] == [m] and {{r["cod_aff_form"] for r in c.get("/api/search", params={{"q": x}}).json()["results"]}} == {{m}}
                   for x in (t, f"https://dossierappel.parcoursup.fr/Candidat/public/fiches/afficherFicheFormation?g_ta_cod={{t}}&typeBac=0")])
f = c.get("/api/meta").json()["fusions"]
print(json.dumps([out, f, [c.get("/api/formation/99999998").status_code, c.get("/formation/99999998").status_code]]))"""
    r = subprocess.run([sys.executable, "-c", prog], capture_output=True, text=True, timeout=240, env={**os.environ, "SUPTRACKER_DB": str(db), "SUPTRACKER_ANALYTICS": "off"})
    if r.returncode:
        return [("api", r.stderr[-400:])]
    out, f, unknown = json.loads(r.stdout.strip().splitlines()[-1])
    bad = [(t, out[t]) for t, m in OWNER.items() if out[t] != [200, True, m, True, 301, f"/formation/{m}", True, True, [], [True, True]]]
    con = duckdb.connect(str(db), read_only=True)
    try:
        if f != REF.seconds(con):
            bad.append(("meta", len(f)))
    finally:
        con.close()
    return bad + ([("an unknown number", unknown)] if unknown != [404, 404] else [])


# ------------------------------------------------------------------ AR5
PY_M = [("harmonize", "the last session, not the first", "min(s)\n        FROM (SELECT", "max(s)\n        FROM (SELECT", ar1),
        ("harmonize", "the group of any year", "any_value(g) FILTER (WHERE s = {int(s_new)})", "max(g)", ar1),
        ("carte_suivie", "a formation with its page merged", "WHERE NOT a.page AND NOT a.sies", "WHERE NOT a.sies", ar2),
        ("carte_suivie", "merged with a code without a page", "b.cod <> a.cod AND b.page\n", "b.cod <> a.cod\n", ar2),
        ("carte_suivie", "another school merged", "AND b.etab_nom = a.etab_nom ", "", ar2),
        ("carte_suivie", "another title merged", "AND b.nom_long = a.nom_long ", "", ar2),
        ("carte_suivie", "another group merged", "ON b.groupe = a.groupe AND", "ON", ar2),
        ("carte_suivie", "one of two taken", " HAVING count(*) = 1", "", ar2),
        ("carte_suivie", "an apprenticeship offer as the formation", "AND coalesce(b.apprentissage, false) = coalesce(a.apprentissage, false)\n", "\n", ar2),
        ("carte_suivie", "a published formation hidden", "AND NOT a.sies ", "", ar2),
        ("carte_suivie", "second places still listed", "if r[0] not in seconds]", "]", ar2),
        ("carte_suivie", "2026 called new", "or y >= s else", "or y >= s - 1 else", ar2),
        ("carte_suivie", "old ones said opened", 'if y > sies else "deja"', 'if y > sies - 9 else "deja"', ar2),
        ("carte_suivie", "its own town repeated", "if v and v != r[cod][1] and v not in", "if v and v not in", ar2)]
JS_M = [("everything new again", "const arriveeBadge = (x) => `<span class=\"badge\">${esc((ARRIVEE_BADGE[(x || {}).arrivee] ||", "const arriveeBadge = (x) => `<span class=\"badge\">${esc((ARRIVEE_BADGE[\"\"] ||"),
        ("the rate denied", 'x.taux_suivant ? "Elle n\'a donc pas de zone."', 'false ? "Elle n\'a donc pas de zone."'),
        ("the rate not shown", '${f.taux_suivant ? `<div class="crates">', '${false ? `<div class="crates">'),
        ("the other number stays another formation", "return Object.prototype.hasOwnProperty.call(f, c) ? f[c] : c; };", "return c; };"),
        ("a prototype's word read as a number", "Object.prototype.hasOwnProperty.call(f, c) ? f[c] : c", "f[c] ? f[c] : c"),
        ("its address opens nothing", 'if (a === "f" && fusion(b) !== b)', "if (false)"),
        ("a draft overwritten", "out[c] = !o ? v : {", "out[c] = true ? v : {"),
        ("the other draft dropped", "[o.brouillon, v.brouillon].filter(Boolean)", "[o.brouillon].filter(Boolean)"),
        ("the draft page opens another vœu", "ids.includes(fusion(cod)) ? fusion(cod) : ids[0]", "ids.includes(cod) ? cod : ids[0]"),
        ("the typed town judged on the first campus", "carteKm(L, best) > (km", "haversineKm(L.lat, L.lon, best.lat, best.lon) > (km"),
        ("the map moved to Tokyo", 'p[2] && p[2] !== "99"', "p[2]"),
        ("one number printed", "[cod, ...((l && l.codes) || [])]", "[cod]"),
        ("partner unescaped", "` · ${esc([l.avec", "` · ${String([l.avec"),
        ("badge unescaped", '`<span class="badge">${esc((ARRIVEE_BADGE', '`<span class="badge">${String((ARRIVEE_BADGE'),
        ("the distance to its first campus only", "Math.min(k, haversineKm(o.lat, o.lon, p[0], p[1]))", "k"),
        ("the map moved to the first campus only", "const carteVise = (f, L) => [...(!L || lieuTient(f, L) ? [[f.lat, f.lon]] : [])", "const carteVise = (f, L) => [...[[f.lat, f.lon]]"),
        ("not in its other département", "lieuTient(f, L) || autresLieux(f).some(", "lieuTient(f, L) || [].some("),
        ("its other town not in its name", "${f.lieux.villes.join(\" \")}", ""),
        ("a number unescaped", "`n° Parcoursup ${esc([cod", "`n° Parcoursup ${String([cod"),
        ("other places dropped from the card", "${lieuxTxt(f.lieux)}", ""),
        ("other places dropped from the page", "${lieuxTxt(d.lieux)}", "")]


def run(db: Path, real: bool) -> list[dict]:
    js = APP.read_text(encoding="utf-8")
    out = [("AR1 the first session and the group of each code, from crafted exports", ar1(module("harmonize"))),
           ("AR2 second places and « nouvelle », on a crafted warehouse, twice derived", ar2(module("carte_suivie"))),
           ("AR3 the page says which it is, in true words, escaped", ar3(js))]
    if real:
        con = duckdb.connect(str(db), read_only=True)
        try:
            built = con.execute("SELECT count(*) FROM information_schema.tables WHERE table_schema = 'core' AND table_name = 'carto_origine'").fetchone()[0]
            out.append(("AR6 the routes: the other number answers with the formation, its address moves to it" if built else "AR6 the routes: nothing to read", ar6(db) if built else []))
            out.append(("AR4 the real map" if built else "AR4 the real map: this warehouse was built before core.carto_origine, nothing to read", ar4(con) if built else []))
        finally:
            con.close()
    missed = []
    for name, lab, a, b, f in PY_M:
        src = apitext.chemin(PKG / f"{name}.py").read_text(encoding="utf-8")
        if src.count(a) != 1:
            missed.append(f"{lab}: anchor found {src.count(a)} times")
            continue
        try:
            if not f(module(name, src.replace(a, b))):
                missed.append(lab)
        except Exception:  # noqa: BLE001  a crash is a catch
            pass
    for lab, a, b in JS_M:
        if js.count(a) != 1:
            missed.append(f"{lab}: anchor found {js.count(a)} times")
        elif not ar3(js.replace(a, b)):
            missed.append(lab)
    n = len(PY_M) + len(JS_M)
    out.append((f"AR5 mutants: {n - len(missed)}/{n} caught", missed))
    return [{"check": k, "ok": not v, "detail": str(v[:3])} for k, v in out]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--db", type=Path, default=ROOT / "data" / "suptracker.duckdb")
    a = ap.parse_args()
    res = run(a.db, a.real)
    for r in res:
        print("PASS" if r["ok"] else "FAIL", r["check"], "" if r["ok"] else f"\n    {r['detail'][:1500]}")
    sys.exit(0 if all(r["ok"] for r in res) else 1)


if __name__ == "__main__":
    main()
