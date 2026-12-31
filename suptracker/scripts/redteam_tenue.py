"""Red team of « how often a solid sécurité's rate held », per bac, type of formation and level of the rate (owner, 27 December 2026;
tenue.py, META.tenue).

    python scripts/redteam_tenue.py [--real] [--db data/suptracker.duckdb]

TN1 --real: every served band re-derived here in plain Python (80-85, 85-90, 90 and more, 80-90 when a half is too small; floor 70, 20
    candidates at both ends, 5 admits, the latest transition, no pooled « Autres » line, 50 formations at least); within a group the bands
    differ enough to be said apart; no PASS nor L.AS counted; the method note prints these very figures
TN2 a crafted warehouse: only the last transition, small ends, few admits, the pooled line, a bac's rate never counted for another, the
    ends of the bands, the wide band only without its two halves
TN3 the page: a sentence only beside a sécurité of « fiabilité : forte », for the source its zone reads and the band that holds its rate
    (a techno / pro rate of the fiche: 90 %); silent without a measure, and for a PASS or an L.AS
TN4 words: rates, never formations nor a chance; our calculation and its source; at most 30 words a sentence; escaped; the panel gives the
    rates and the formations; the short text carries the figure, once, never « stabilité mesurée » alone
TN5 wiring: META, Mes vœux, the zone tile, « Pourquoi cette zone ? », the type of formation served; the four pages without the sentence;
    every definition says « au moins 50 formations » (the floor of tenue.py)
TN6 mutants, in memory
TN8 owner, 28 December 2026: under 70 in 100 a sécurité is « moyenne », never solid: the server's rule on the printed figure and its ends;
    --real: every solid sécurité of five profiles reads 70 or more, or a silent band; the page's twin (with an average), the map's compact
    answer, the reason and the figure said together; every definition says it
TN9 the rule never goes out by itself: a harvest that starts, two sources a year apart, a memory error; and no page gives another reason
    (« stabilité non mesurée », « pas assez de chiffres publiés », 80 % said to be enough) for a sécurité this measure holds back
TN10 owner, 30 December 2026: from 80 to 90 %, a sécurité no band measures is « moyenne », but for the preparatory classes, the engineering and
    the business schools. The rule and its ends; a measured band keeps its result; the reason said is « no proof », never « did not hold »;
    the exception names whose rates are its proof: the bac général's (a bac pro has next to none, a bac techno a few).
    --real: on eighteen profiles, every sécurité's word derived again from the raw tables, and the same as before outside this case; the proof of
    the exception measured again on the report's « Autres » line (it fails under 70 in 100), beside what the other families do there
TN7 a row of « Où je me situe » as the server sends it still says the figure (the type of formation is served)
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import types
from collections import defaultdict
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import apitext  # noqa: E402  (sprint 8.3: the server, whole)
from redteam_audit8g import node, top  # noqa: E402
from suptracker import journey as J  # noqa: E402

PY = ROOT / "suptracker" / "tenue.py"
APP = ROOT / "suptracker" / "static" / "app.js"
JPY = ROOT / "suptracker" / "journey.py"
NOMS = ("META", "isNum", "fmt", "esc", "ZONE_RULES", "FIAB_ZONES", "presSeuil", "sautDe", "fiabiliteOf", "TENUE_FAM", "TENUE_TAUX", "tenueOf", "tenueHtml")
LIRE = ("isNum", "ZONE_RULES", "FIAB_ZONES", "MIN_BOUNDS_N", "BANDS", "BAND_SIGMA", "erf", "withinBand", "wilsonCI", "zoneOf", "classifyZone", "isLarge", "seriesPos", "lecAt", "lire", "presSeuilDe")
LIGNE = ("zonePublie", "ZONE_BAC_NOM", "pct1", "ficheTxt", "avantTxt", "zonePublieTxt", "zoneOffNote", "routeSolide", "zoneStabTxt", "zoneAxisNote")
NOTE = ROOT / "docs" / "methode-securite-solide.md"
FAM = {"licence": {"Licence"}, "bts": {"BTS"}, "but": {"BUT"}, "cpge": {"CPGE"}, "ifsi": {"IFSI"}, "ingenieur": {"Ecole d'Ingénieur"},
       "commerce": {"Ecole de Commerce"}, "efts": {"EFTS"}}
CHECKS: list = []


def check(name):
    def deco(fn):
        CHECKS.append((name, fn))
        return fn
    return deco


class Ctx:
    def __init__(self, db, real, js=None, py=None, servi=None, journey=None):
        self.db, self.real, self.journey = db, real, journey or JPY.read_text(encoding="utf-8")
        self.js, self.py = js or APP.read_text(encoding="utf-8"), py or PY.read_text(encoding="utf-8")
        self.servi = servi or J.public_stage2

    def mod(self):
        m = types.ModuleType("suptracker.tenue")
        m.__package__, m.__file__ = "suptracker", str(PY)
        exec(compile(self.py, str(PY), "exec"), m.__dict__)  # noqa: S102  (our own source, mutated in memory)
        return m


def bas_de(con):
    """(formation of stage 2, série) -> its rate is in a group where fewer than 70 comparable rates in 100 held, re-derived here
    for the checks that re-read a zone's reliability (redteam_lecture, redteam_zone_paire)."""
    ici = {r[0] for r in con.execute("SELECT table_name FROM information_schema.tables").fetchall()}
    lignes = refait(con)["lignes"] if {"fiche_profil", "rapport_doublette"} <= ici else {}

    def bas(f: dict, serie: str) -> bool:
        z, t = f.get("taux_zone_source") or {}, f["taux_zone"]
        src = {"fiche": "fiche", "paire": "ligne", "voie": "ligne"}.get(z.get("source"))
        fam = next((k for k, v in FAM.items() if f["fili"] in v), None)
        b = next((x for x in lignes.get(f"{serie}|{src}|{fam}", []) if t is not None and x[0] <= t and (t < x[1] or x[1] == 100)), None)
        return b is not None and float(f"{100 * b[4] / b[3]:.0f}") < 70
    return bas


GARDENT = {"CPGE", "Ecole d'Ingénieur", "Ecole de Commerce"}      # the owner's three exceptions, written again here


def muet_de(con):
    """(formation of stage 2, série) -> its rate is from 80 to 90 % and no group measures it, the owner's three exceptions apart (TN10)."""
    ici = {r[0] for r in con.execute("SELECT table_name FROM information_schema.tables").fetchall()}
    lignes = refait(con)["lignes"] if {"fiche_profil", "rapport_doublette"} <= ici else {}

    def muet(f: dict, serie: str) -> bool:
        t = f["taux_zone"]
        if t is None or not 80 <= t < 90 or f["fili"] in GARDENT:
            return False
        src = {"fiche": "fiche", "paire": "ligne", "voie": "ligne"}.get((f.get("taux_zone_source") or {}).get("source"), "none")
        fam = next((k for k, v in FAM.items() if f["fili"] in v), "none")
        return not any(x[0] <= t < x[1] for x in lignes.get(f"{serie}|{src}|{fam}", []))
    return muet


def refait(con) -> dict:
    """The same groups, without the module's SQL."""
    adm = {(c, b, s): v for c, s, *x in con.execute("SELECT cod_aff_form, session, acc_bg, acc_bt, acc_bp FROM core.formation_year").fetchall()
           for b, v in zip(("bg", "bt", "bp"), x)}
    fam = {(c, s): next((k for k, v in FAM.items() if f in v), None) for c, s, f in con.execute("SELECT cod_aff_form, session, fili FROM core.formation_year").fetchall()}
    lus = defaultdict(dict)
    for c, a, b, n, t in con.execute("SELECT cod_aff_form, annee, bac, candidats, taux FROM core.fiche_profil").fetchall():
        if n is not None and n >= 20 and t is not None:
            lus["fiche", c, b, ""][a] = t
    for c, a, b, lib, autres, n, k in con.execute("SELECT cod_aff_form, session, bac, libelle, autres, confirmes, en_position FROM core.rapport_doublette").fetchall():
        if not autres and n is not None and n >= 20 and k is not None and k <= n:
            lus["ligne", c, b, lib][a] = 100.0 * k / n
    pub = defaultdict(set)
    for (src, c, _, _), t in lus.items():
        for a in t:
            if a + 1 in t:
                pub[src, a].add(c)
    lu = {}
    for src in ("fiche", "ligne"):
        tailles = {a: len(v) for (s, a), v in pub.items() if s == src}
        if tailles:
            lu[src] = sorted(a for a, k in tailles.items() if k >= max(tailles.values()) / 2)[-1]
    g, vues = defaultdict(lambda: defaultdict(lambda: [set(), 0, 0])), {}
    for (src, c, b, _), t in lus.items():
        an = lu.get(src, 0) + 1
        if an - 1 in t and an in t and t[an - 1] >= 80 and fam.get((c, an - 1)) and (adm.get((c, b, an - 1)) or 0) >= 5:
            v, vues[src] = t[an - 1], [an - 1, an]
            for bande in ([80, 85] if v < 85 else [85, 90] if v < 90 else [90, 100], *([[80, 90]] if v < 90 else [])):
                x = g[f"{b}|{src}|{fam[c, an - 1]}"][tuple(bande)]
                x[0].add(c)
                x[1] += 1
                x[2] += t[an] >= 70
    lignes = {}
    for k, d in g.items():
        out = [[*b, len(d[b][0]), d[b][1], d[b][2]] for b in ((80, 85), (85, 90), (90, 100)) if b in d and len(d[b][0]) >= 50]
        if len([b for b in out if b[1] <= 90]) < 2 and (80, 90) in d and len(d[80, 90][0]) >= 50:
            out.append([80, 90, len(d[80, 90][0]), d[80, 90][1], d[80, 90][2]])
        if out:
            lignes[k] = out
    return {"annees": vues, "lignes": lignes}


def tableau(lignes) -> list[str]:
    """The rows the method note prints, made from the measure (figure, then the rates counted)."""
    noms = {"licence": "Licences", "bts": "BTS", "but": "BUT", "cpge": "Preparatory classes", "ifsi": "Nursing (IFSI)", "ingenieur": "Engineering schools"}
    bacs, out = {"bg": "bac général", "bt": "bac techno", "bp": "bac pro"}, []
    for src in ("fiche", "ligne"):
        for bac in bacs:
            for fam, nom in noms.items():
                d = {(a, b): f"{100 * h / m:.0f} % ({m:,})" for a, b, _, m, h in lignes.get(f"{bac}|{src}|{fam}", [])}
                if d:
                    large = f"{d[80, 90]} from 80 to 90 %" if (80, 90) in d else "too few"
                    out.append(f"| {bacs[bac]} | {nom} | {d.get((80, 85), large)} | {d.get((85, 90), large)} | {d.get((90, 100), 'too few')} |")
    return out


def proche(ligne: str, note: str) -> bool:
    """The note is dated, the fiches are harvested every day: a cell may move by 3 points and 10 % (5 at least) of the rates counted, or pass the
    floor of 50 near it. A row missing, another band or a larger move means the note must be measured again."""
    def cases(x):
        return [(re.sub(r"[\d,]+ % \([\d,]+\)", "#", y), *map(int, (m[1], m[2].replace(",", "")))) if (m := re.search(r"(\d+) % \(([\d,]+)\)", y)) else (y, None, 0)
                for y in x.strip("| ").split(" | ")]
    moi = cases(ligne)
    for x in note.splitlines():
        lui = cases(x)
        if len(lui) == len(moi) and x.startswith("|") and [a[0] for a in lui[:2]] == [a[0] for a in moi[:2]]:
            if all((a[1] is None and b[1] is None and a[0] == b[0]) or (None not in (a[1], b[1]) and abs(a[1] - b[1]) <= 3 and abs(a[2] - b[2]) <= max(5, b[2] / 10)
                                                                        and (a[0] == b[0] or abs(a[2] - 50) <= 5 or abs(b[2] - 50) <= 5))
                   or (None in (a[1], b[1]) and max(a[2], b[2]) <= 55) for a, b in zip(moi[2:], lui[2:])):
                return True
    return False


@check("TN1 --real: every served band re-derived; the bands differ enough to be said apart; the note prints them")
def tn1(c: Ctx):
    if not c.real:
        return True, "needs --real"
    con = duckdb.connect(str(c.db), read_only=True)
    try:
        got, want = c.mod().mesure(con), refait(con)
    finally:
        con.close()
    bad = [] if got == want else [("differs", {k: (got["lignes"].get(k), want["lignes"].get(k)) for k in {*got["lignes"], *want["lignes"]} if got["lignes"].get(k) != want["lignes"].get(k)}, got["annees"], want["annees"])]
    parts = sorted(100 * x[4] / x[3] for g in got["lignes"].values() for x in g)
    if len(parts) < 30 or parts[-1] - parts[0] < 40:
        bad.append(("one figure would do", parts))
    ecarts = {k: 100 * d[90, 100][1] / d[90, 100][0] - 100 * d[80, 85][1] / d[80, 85][0]
              for k, g in got["lignes"].items() if (80, 85) in (d := {(x[0], x[1]): x[3:] for x in g}) and (90, 100) in d}
    if len(ecarts) < 6 or min(ecarts.values()) < 8:
        bad.append(("the level would not matter", ecarts))
    if "PASS" in c.mod().FAMILLES or "Licence_Las" in c.mod().FAMILLES:
        bad.append("a PASS or an L.AS counted as a licence")
    note = NOTE.read_text(encoding="utf-8")
    bad += [("not in the method note", x) for x in tableau(got["lignes"]) if not proche(x, note)]
    return not bad, f"{len(parts)} bands of {len(got['lignes'])} groups, from {parts[0]:.0f} to {parts[-1]:.0f} in 100; {str(bad)[:900]}"


def entrepot() -> duckdb.DuckDBPyConnection:
    k = duckdb.connect()
    k.execute("CREATE SCHEMA core")
    k.execute("CREATE TABLE core.fiche_profil (cod_aff_form VARCHAR, annee INT, bac VARCHAR, candidats INT, taux DOUBLE)")
    k.execute("CREATE TABLE core.rapport_doublette (cod_aff_form VARCHAR, session INT, bac VARCHAR, libelle VARCHAR, autres BOOLEAN, confirmes INT, en_position INT)")
    k.execute("CREATE TABLE core.formation_year (cod_aff_form VARCHAR, session INT, fili VARCHAR, acc_bg INT, acc_bt INT, acc_bp INT)")
    for i in range(60):
        c = f"b{i}"
        k.execute("INSERT INTO core.formation_year VALUES (?, 2025, 'BTS', 9, 9, 9), (?, 2024, 'BTS', 9, 9, 9)", [c, c])
        # 2024 -> 2025 all fall; 2025 -> 2026: 45 of 60 hold
        k.execute("INSERT INTO core.fiche_profil VALUES (?, 2024, 'bt', 50, 95), (?, 2025, 'bt', 50, 80), (?, 2026, 'bt', 50, ?)", [c, c, c, 70 if i < 45 else 69])
        # licences: 55 at 85 (none holds), 55 at 90 (all hold), 30 at 84.9: the wide band stands in for the lower half alone
        for n, (lot, t0, t1) in enumerate((("m", 85, 60), ("h", 90, 70), ("w", 84.9, 70))):
            if i < (55, 55, 30)[n]:
                k.execute("INSERT INTO core.formation_year VALUES (?, 2025, 'Licence', 9, 9, 9)", [f"{lot}{i}"])
                k.execute("INSERT INTO core.fiche_profil VALUES (?, 2025, 'bg', 50, ?), (?, 2026, 'bg', 50, ?)", [f"{lot}{i}", t0, f"{lot}{i}", t1])
        # preparatory classes: both halves large enough, so no wide band; one of them at 100 %
        for lot, t0 in (("p", 80), ("q", 89.9), ("r", 100)):
            k.execute("INSERT INTO core.formation_year VALUES (?, 2025, 'CPGE', 9, 9, 9)", [f"{lot}{i}"])
            k.execute("INSERT INTO core.fiche_profil VALUES (?, 2025, 'bg', 50, ?), (?, 2026, 'bg', 50, 90)", [f"{lot}{i}", t0, f"{lot}{i}"])
        # an L.AS and a PASS: never a licence's figure
        for lot, fili in (("l", "Licence_Las"), ("s", "PASS")):
            k.execute("INSERT INTO core.formation_year VALUES (?, 2025, ?, 9, 9, 9)", [f"{lot}{i}", fili])
            k.execute("INSERT INTO core.fiche_profil VALUES (?, 2025, 'bg', 50, 95), (?, 2026, 'bg', 50, 10)", [f"{lot}{i}", f"{lot}{i}"])
        k.execute("INSERT INTO core.rapport_doublette VALUES (?, 2025, 'bt', 'STI2D', false, 40, 40), (?, 2026, 'bt', 'STI2D', false, 40, ?)", [c, c, 40 if i < 30 else 10])
        k.execute("INSERT INTO core.rapport_doublette VALUES (?, 2025, 'bt', 'Autres', true, 40, 40), (?, 2026, 'bt', 'Autres', true, 40, 40)", [c, c])
    for i, (n0, n1, adm, t0) in enumerate([(19, 50, 9, 80), (50, 19, 9, 80), (50, 50, 4, 80), (50, 50, 9, 79.9)] * 15):       # none may count
        c = f"x{i}"
        k.execute("INSERT INTO core.formation_year VALUES (?, 2025, 'BTS', 9, ?, 9)", [c, adm])
        k.execute("INSERT INTO core.fiche_profil VALUES (?, 2025, 'bt', ?, ?), (?, 2026, 'bt', ?, 10)", [c, n0, t0, c, n1])
    for i in range(49):                                                                                    # one short of the floor
        k.execute("INSERT INTO core.formation_year VALUES (?, 2025, 'BUT', 9, 9, 9)", [f"u{i}"])
        k.execute("INSERT INTO core.fiche_profil VALUES (?, 2025, 'bg', 50, 90), (?, 2026, 'bg', 50, 90)", [f"u{i}", f"u{i}"])
    return k


@check("TN2 a crafted warehouse: the last transition alone, the floors, the bands, no pooled line")
def tn2(c: Ctx):
    k = entrepot()
    got = c.mod().mesure(k)
    k.execute("DELETE FROM core.fiche_profil WHERE annee = 2026")
    k.execute("DELETE FROM core.rapport_doublette")
    k.execute("DELETE FROM core.fiche_profil WHERE annee = 2024")
    vide = c.mod().mesure(k)
    k.close()
    want = {"annees": {"fiche": [2025, 2026], "ligne": [2025, 2026]}, "lignes": {"bg|fiche|cpge": [[80, 85, 60, 60, 60], [85, 90, 60, 60, 60], [90, 100, 60, 60, 60]],
                                           "bg|fiche|licence": [[85, 90, 55, 55, 0], [90, 100, 55, 55, 55], [80, 90, 85, 85, 30]],
                                           "bt|fiche|bts": [[80, 85, 60, 60, 45], [80, 90, 60, 60, 45]], "bt|ligne|bts": [[90, 100, 60, 60, 30]]}}
    return got == want and vide is None, f"{got}; one campaign alone: {vide}"


# the figures of the warehouse on 27 December 2026, and an invented one (bp|fiche|bts: none held)
META = {"tenue": {"annees": {"fiche": [2025, 2026], "ligne": [2025, 2026]}, "lignes": {
    "bt|fiche|bts": [[80, 85, 165, 165, 98], [85, 90, 141, 141, 92], [90, 100, 461, 461, 362]], "bt|ligne|bts": [[80, 85, 154, 160, 87], [90, 100, 352, 386, 297]],
    "bg|ligne|cpge": [[80, 85, 86, 104, 89], [90, 100, 200, 366, 361]], "bg|fiche|licence": [[80, 85, 86, 86, 60], [85, 90, 76, 76, 57], [90, 100, 1159, 1159, 1120]],
    "bg|ligne|ifsi": [[80, 85, 73, 97, 39], [85, 90, 77, 118, 76]], "bg|fiche|but": [[85, 90, 52, 52, 35], [90, 100, 95, 95, 84], [80, 90, 88, 88, 59]], "bp|fiche|bts": [[90, 100, 60, 60, 0]]}}}


def page(js, meta, expr, data, noms=NOMS):
    """The page's own functions, run apart with the answer of /api/meta they would read."""
    return node(f"const META = {json.dumps(meta)};\n" + js, noms, expr, data)


def vue(**kw) -> dict:
    return {"serie": "bt", "fili": "BTS", "zone": "securite", "uncertain": False, "hesite": False, "small_cohort": False, "taux_zone": 92, "taux_acces_ens": 92,
            "taux_zone_source": {"source": "fiche", "taux": 92, "session": 2026}, "lec": {}, **kw}


@check("TN3 the page: only beside a solid sécurité, for the source and the level its zone reads; silent without a measure")
def tn3(c: Ctx):
    src = lambda s: {"source": s, "taux": 92, "session": 2026}  # noqa: E731
    bg = lambda t, fili="Licence", s="fiche": vue(serie="bg", fili=fili, taux_zone=t, taux_acces_ens=t, taux_zone_source=src(s))  # noqa: E731
    dits = [(vue(), "79 sur 100", "des bacs technologiques", "d'au moins 90 %"), (vue(taux_zone_source=src("voie")), "77 sur 100", "de séries technologiques", "d'au moins 90 %"),
            (vue(serie="bg", fili="CPGE", taux_zone_source=src("paire")), "99 sur 100", "de paires de spécialités", "d'au moins 90 %"),
            (vue(serie="bp"), "0 sur 100", "des bacs professionnels", "d'au moins 90 %"),
            # tn1: the band of the rate read, its ends, the wide band when the narrow one is too small (formations 23925 and 23113 of the review)
            (bg(83), "70 sur 100", "du bac général", "entre 80 et 85 %"), (bg(84.99), "70 sur 100", "du bac général", "entre 80 et 85 %"), (bg(85), "75 sur 100", "du bac général", "entre 85 et 90 %"),
            (bg(90), "97 sur 100", "du bac général", "d'au moins 90 %"), (bg(100), "97 sur 100", "du bac général", "d'au moins 90 %"),
            (bg(82.2, "IFSI", "paire"), "40 sur 100", "de paires de spécialités", "entre 80 et 85 %"),
            (bg(82, "BUT"), "67 sur 100", "du bac général", "entre 80 et 90 %"), (bg(87, "BUT"), "67 sur 100", "du bac général", "entre 85 et 90 %")]
    muets = [vue(zone="cible"), vue(uncertain=True), vue(small_cohort=True), vue(hors_carte=2027), vue(absente_carte=True), vue(fili="Autre formation"), vue(fili=None),
             vue(serie="bg"), vue(taux_zone_source=None), vue(taux_zone_source=src("autres")), vue(taux_zone_source=src("tous")), vue(taux_zone_source=src("rapport_bac")), vue(hors_secteur=True),
             bg(95, "IFSI", "paire"), bg(95, "PASS"), bg(95, "Licence_Las"), bg(79), bg(None), vue(taux_zone_source=src("voie"), taux_zone=87)]
    out = page(c.js, META, "[...IN.map((f) => tenueHtml(f)), tenueHtml(null)]", [x[0] for x in dits] + muets)
    bad = [(d[1:], h) for d, h in zip(dits, out) if any(x.replace("'", "&#39;") not in h for x in (*d[1:], "en 2025", "en 2026", "70 %"))]
    bad += [("not silent", m.get("zone"), m.get("fili"), h) for m, h in zip([*muets, {}], out[len(dits):]) if h]
    sans = page(c.js, None, "[tenueHtml(IN)]", vue())
    if sans != [""]:
        bad.append(("no measure served", sans))
    return not bad, str(bad)[:500]


@check("TN7 « Où je me situe »: a row as the server sends it still carries what the figure is read by")
def tn7(c: Ctx):
    rows = [vue(), vue(serie="bg", fili="Licence", taux_zone=83, taux_zone_source={"source": "fiche", "taux": 83, "session": 2026}), vue(fili="PASS")]
    servies = c.servi({"formations": rows, "calibration": {"passee": True}})["formations"]
    avant, apres = (page(c.js, META, "IN.map((f) => tenueHtml(f))", x) for x in (rows, servies))
    return avant == apres and "79 sur 100" in apres[0] and "70 sur 100" in apres[1] and apres[2] == "", str(apres)[:400]


BAS = '''        x["lec"]["bas"] = TE.basse(tenues, serie, x["fili"], (x["taux_zone_source"] or {}).get("source"), x["taux_zone"])
        if x["lec"]["bas"] and x["zone"] == "securite":
            x["uncertain"] = True
'''
PROFILS = (("bg", "MATHS+PC", "b", None), ("bg", "HGGSP+SES", "ab", None), ("bg", "HGGSP+HLP", "sansmention", None), ("bt", None, "ab", "sti2d"), ("bp", None, "ab", None))


@check("TN8 under 70 in 100 a sécurité is « moyenne », never solid: the server, the page's twin, the map, the words")
def tn8(c: Ctx):
    M, bad = c.mod(), []
    g = META["tenue"]["lignes"] | {"bg|ligne|bts": [[80, 90, 60, 1000, 695]], "bg|ligne|licence": [[80, 90, 60, 1000, 694]],
                                         **{f"bg|ligne|{t}": [[80, 85, 60, 100, 69], [85, 90, 60, 100, 70]] for t in ("cpge", "ingenieur", "commerce")}}
    #       serie, type, source, rate -> low?   (60 of 86 prints 70: solid; 69.5 prints 70; 69.4 prints 69)
    for args, want in ((("bg", "Licence", "fiche", 80), False), (("bg", "IFSI", "paire", 80), True), (("bg", "IFSI", "paire", 89.99), True), (("bg", "IFSI", "paire", 90), False),
                       (("bg", "IFSI", "fiche", 82), False), (("bt", "BTS", "voie", 84), True), (("bt", "BTS", "voie", 86), False), (("bg", "BUT", "fiche", 82), True), (("bg", "BUT", "fiche", 100), False),
                       (("bg", "PASS", "fiche", 82), False), (("bg", "IFSI", "autres", 82), False), (("bg", "IFSI", None, 82), False), (("bg", "IFSI", "paire", None), False),
                       (("bg", "BTS", "paire", 85), False), (("bg", "Licence", "paire", 85), True),
                       # the three types spared where nothing is measured (TN10) are not spared by a measure of their own (independent review, 31 December 2026)
                       *((("bg", t, "paire", 82), True) for t in GARDENT), *((("bg", t, "paire", 87), False) for t in GARDENT)):
        if M.basse(g, *args) is not want:
            bad.append((args, "low expected" if want else "not low expected"))
    if BAS not in c.journey or c.journey.index(BAS) > c.journey.index('x["fiabilite"] = fiabilite('):
        bad.append("the server does not hold back such a sécurité before its reliability is read")
    # the page: with an average the zone is read again; the map's compact answer carries the mark; the reason, then its figure
    lec = {"n": 400, "kt": 380, "kb": 40, "s": None, "ferme": False, "rare": False, "une": False, "route": False, "spe": False, "sect": False, "ouv": False, "bac": False, "chez": False, "fragile": False}
    lu = node(c.js, LIRE, "IN.map((L) => { const r = lire(L, 82, 'ab', 13, true); return [r.zone, r.uncertain, r.hesite]; })", [{**lec, "bas": False}, {**lec, "bas": True}])
    if lu != [["securite", False, False], ["securite", True, False]]:
        bad.append(("the page's twin", lu))
    from suptracker import carte as CA
    i = CA.LEC_DRAPEAUX.index("bas")
    col = {"col": {"c": [7, 1], "acces": [82, 82], "tz": [82, 82], "n": [9, 9], "kt": [9, 9], "kb": [1, 1], "s": [None, None], "o": [1 << i, 0]}, "petites": [], "sans_chiffres": [], "tous": {}, "zeros": {}}
    dec = node(c.js, ("LEC_DRAPEAUX", "lecturesDe"), "Object.values(lecturesDe(IN).lectures || lecturesDe(IN)).map((x) => x.lec && [x.lec.bas, x.lec.bac])", col)
    if [x for x in dec if x] != [[True, False], [False, False]]:
        bad.append(("the map's compact answer", dec))
    f = vue(serie="bg", fili="IFSI", taux_zone=82, taux_acces_ens=82, taux_zone_source={"source": "paire", "taux": 82, "session": 2026}, uncertain=True, lec={**lec, "bas": True})
    dit = page(c.js, META, "IN.map((f) => [fiabiliteOf(f), tenueHtml(f)])", [f, *({**f, **k} for k in ({"hesite": True}, {"small_cohort": True}, {"hors_secteur": True})), *({**f, "lec": {**f["lec"], k: True}} for k in ("une", "route", "sect"))])
    if dit[0][0] != "moyenne" or "40 sur 100" not in dit[0][1] or any(h for _, h in dit[1:]):
        bad.append(("the figure beside the « moyenne » it causes, and that one only", dit))
    zw = top(c.js, "zoneWhyHtml")
    if 'if (!unc && L.bas && c.zone === "securite") unc = "tenue";' not in top(c.js, "zoneWhyData") or "moins de ${fmt(R.tenue_min)} sur 100 sont restés à" not in zw:
        bad.append("« Pourquoi cette zone ? » does not say it")
    for nom, ok in (("solideDef", top(c.js, "solideDef").count("R.tenue_min") == 2), ("FIAB_HELP", "moins de 70 taux comparables sur 100 ont tenu" in top(c.js, "FIAB_HELP")),
                    ("METHODOLOGY", "moins de 70 taux comparables sur 100 (même" in apitext.API.read_text(encoding="utf-8")),
                    ("the rule", J.ZONE_RULES["tenue_min"] == 70 and "tenue_min: 70.0" in top(c.js, "ZONE_RULES"))):
        if not ok:
            bad.append(("a definition without it", nom))
    vus = [0, 0]
    if c.real:
        con = duckdb.connect(str(c.db), read_only=True)
        try:
            lignes = refait(con)["lignes"]
            types_ = [r[0] for r in con.execute("SELECT DISTINCT spe_type_key FROM core.taxonomy_rule WHERE spe_type_key IS NOT NULL").fetchall()] + [J.SANS_TYPE]
            cods = [r[0] for r in con.execute("SELECT cod_aff_form FROM core.formation_year WHERE session = (SELECT max(session) FROM core.formation_year)").fetchall()]
            for serie, dkey, mention, voie in PROFILS:
                for x in J.stage2(con, dkey, mention, types_[0], None, serie=serie, only=cods, types=types_, limit=40000, villes=False, voie=voie)["formations"]:
                    if x["zone"] != "securite":
                        continue
                    s = {"fiche": "fiche", "paire": "ligne", "voie": "ligne"}.get((x["taux_zone_source"] or {}).get("source"))
                    fam = next((k for k, v in FAM.items() if x["fili"] in v), None)
                    b = next((b for b in lignes.get(f"{serie}|{s}|{fam}", []) if b[0] <= x["taux_zone"] and (x["taux_zone"] < b[1] or b[1] == 100)), None)
                    part = None if b is None else float(f"{100 * b[4] / b[3]:.0f}")
                    if x["fiabilite"] == "forte":
                        vus[0] += 1
                        if x["taux_zone"] < 80 or (part is not None and part < 70) or (part is None and x["taux_zone"] < 90 and x["fili"] not in GARDENT):
                            bad.append(("solid at", part, x["cod_aff_form"]))
                    elif part is not None and part < 70:
                        vus[1] += 1
                        if not x["lec"]["bas"] or not x["uncertain"]:
                            bad.append(("not marked", part, x["cod_aff_form"]))
        finally:
            con.close()
        if vus[0] < 2000 or vus[1] < 200:
            bad.append(("too few read", vus))
    return not bad, f"{vus[0]} solid sécurités read, {vus[1]} held back; {str(bad)[:800]}"


MUET = '''        x["lec"]["muet"] = TE.muette(tenues, serie, x["fili"], (x["taux_zone_source"] or {}).get("source"), x["taux_zone"])
        if x["lec"]["muet"] and x["zone"] == "securite":
            x["uncertain"] = True
'''
PROFILS10 = (*PROFILS, ("bg", "MATHS+PC", "sansmention", None), ("bg", "HGGSP+SES", "sansmention", None), ("bg", "MATHS+SES", "ab", None), ("bg", "HGGSP+HLP", "b", None),
             ("bg", "PC+SVT", "tb", None), ("bg", "LLCER+SVT", "ab", None), ("bg", "ART+SES", "ab", None), ("bg", "HLP+SI", "b", None), ("bt", None, "sansmention", "stmg_merc"),
             ("bt", None, "ab", "st2s"), ("bt", None, "b", None), ("bp", None, "sansmention", None), ("bg", "MATHS+NSI", "ab", None))


def exception(con) -> dict:
    """{type: [rates of 80 to 90 % in 2025 on the report's « Autres » line of the bac général, still at 70 % or more a year later]}, from the raw
    lines: the latest transition the reports publish, 20 candidates at both ends (the three figures the owner was told count every formation)."""
    fili = {(c, s): f for c, s, f in con.execute("SELECT cod_aff_form, session, fili FROM core.formation_year").fetchall()}
    t = defaultdict(dict)
    for c, s, lib, n, k in con.execute("SELECT cod_aff_form, session, libelle, confirmes, en_position FROM core.rapport_doublette WHERE bac = 'bg' AND autres").fetchall():
        if n is not None and n >= 20 and k is not None and k <= n:
            t[c, lib][s] = 100.0 * k / n
    par = defaultdict(set)
    for (c, _), x in t.items():
        for s in x:
            if s + 1 in x:
                par[s].add(c)
    an = max((s for s, v in par.items() if 2 * len(v) >= max(map(len, par.values()))), default=None)
    out = defaultdict(lambda: [0, 0])
    for (c, _), x in t.items():
        if an in x and an + 1 in x and 80 <= x[an] < 90:
            out[fili.get((c, an))][0] += 1
            out[fili.get((c, an))][1] += x[an + 1] >= 70
    return dict(out)


@check("TN10 from 80 to 90 % without a measure: « moyenne », three types apart; 90 % and a measured band unchanged; the reason honest")
def tn10(c: Ctx):
    M, bad, g = c.mod(), [], META["tenue"]["lignes"]
    for args, want in ((("bg", "Licence", "autres", 80), True), (("bg", "Licence", "autres", 89.99), True), (("bg", "Licence", "autres", 90), False), (("bg", "Licence", "autres", 79.99), False),
                       (("bg", "IFSI", "autres", 85), True), (("bg", "Licence", None, 85), True), (("bg", "BUT", "rapport_bac", 85), True), (("bg", "PASS", "paire", 85), True),
                       (("bg", "Licence_Las", "fiche", 85), True), (("bg", "Autre formation", "fiche", 85), True), (("bg", None, "fiche", 85), True), (("bp", "BTS", "voie", 85), True),
                       (("bt", "Licence", "voie", 88), True), (("bt", "Licence", "voie", 95), False), (("bg", "Licence", "fiche", None), False),
                       # measured: whatever the band says, `basse` answers alone
                       (("bg", "Licence", "fiche", 83), False), (("bg", "BUT", "fiche", 82), False), (("bg", "IFSI", "paire", 82), False), (("bt", "BTS", "fiche", 84), False),
                       # the owner's three exceptions, every source and every bac
                       *(((s, f, src, 85), False) for f in GARDENT for s, src in (("bg", "autres"), ("bg", None), ("bg", "fiche"), ("bt", "voie"), ("bp", "voie")))):
        if M.muette(g, *args) is not want:
            bad.append((args, "without a measure expected" if want else "not expected"))
    if M.muette({}, "bg", "Licence", "fiche", 85) is not True or M.basse({}, "bg", "Licence", "fiche", 85):
        bad.append("a warehouse without any measure")
    if set(M.EPARGNEES) != GARDENT or J.ZONE_RULES.get("mesure_access") != 90 or "mesure_access: 90.0" not in top(c.js, "ZONE_RULES"):
        bad.append(("the exceptions, or the level", M.EPARGNEES))
    if MUET not in c.journey or not c.journey.index(BAS) < c.journey.index(MUET) < c.journey.index('x["fiabilite"] = fiabilite('):
        bad.append("the server does not hold back such a sécurité before its reliability is read")
    # the page: its twin with an average, the map's compact answer, no figure beside it
    lec = {"n": 400, "kt": 380, "kb": 40, "s": None, "ferme": False, "rare": False, "une": False, "route": False, "spe": False, "sect": False, "ouv": False, "bac": False, "chez": False, "fragile": False, "bas": False}
    lu = node(c.js, LIRE, "IN.map((L) => { const r = lire(L, 82, 'ab', 13, true); return [r.zone, r.uncertain, r.hesite]; })", [{**lec, "muet": False}, {**lec, "muet": True}])
    if lu != [["securite", False, False], ["securite", True, False]]:
        bad.append(("the page's twin", lu))
    # a bac techno or pro with an average: the last argument of `lire` is false (independent review, 31 December 2026)
    lu = node(c.js, LIRE, "IN.map((L) => { const r = lire(L, 82, 'ab', 13, false); return [r.zone, r.uncertain, r.hesite]; })", [{**lec, "muet": False}, {**lec, "muet": True}])
    if lu != [["securite", False, False], ["securite", True, False]]:
        bad.append(("the page's twin, bac techno or pro", lu))
    from suptracker import carte as CA
    i = CA.LEC_DRAPEAUX.index("muet")
    col = {"col": {"c": [7, 1], "acces": [82, 82], "tz": [82, 82], "n": [9, 9], "kt": [9, 9], "kb": [1, 1], "s": [None, None], "o": [1 << i, 0]}, "petites": [], "sans_chiffres": [], "tous": {}, "zeros": {}}
    dec = node(c.js, ("LEC_DRAPEAUX", "lecturesDe"), "Object.values(lecturesDe(IN).lectures || lecturesDe(IN)).map((x) => x.lec && [x.lec.muet, x.lec.saut])", col)
    if [x for x in dec if x] != [[True, False], [False, False]]:
        bad.append(("the map's compact answer", dec))
    # the words: the site has no proof (not « no measure »: the method note measures the « Autres » line). Never « ont peu tenu », never a figure, never a chance; the rule, wherever a definition is given
    zw, wd = top(c.js, "zoneWhyHtml"), top(c.js, "zoneWhyData")
    ligne = next((x for x in zw.splitlines() if 'x.unc === "muet"' in x), "")
    dit = node(c.js, ("ZONE_RULES",), f"IN.map((unc) => {{ const R = ZONE_RULES, fmt = String, more = [], x = {{ unc }}; {ligne} return more; }})", ["muet", "tenue"]) if ligne else []
    if dit != [["Incertaine : ce taux est entre 80 et 90 %. Pour ce cas, nous n'avons pas la preuve que des taux comparables tiennent un an après. La fiabilité est donc au mieux moyenne."], []]:
        bad.append(("« Pourquoi cette zone ? »", dit))
    if 'if (!unc && L.muet && c.zone === "securite") unc = "muet";' not in wd or wd.index('unc = "tenue"') > wd.index('unc = "muet"'):
        bad.append("the reason is not read")
    exc = "Exception : les classes préparatoires et les écoles d'ingénieurs et de commerce, dont les taux ont mieux tenu pour le bac général."
    preuve = "Entre 80 et 90 %, il nous faut aussi la preuve que des taux comparables tiennent un an après. Sinon, la sécurité n'est pas solide. "
    defs = node(c.js, ("ZONE_RULES", "SMALL_COHORT", "solideDef"), "['bg', 'bt', 'bp'].map(solideDef)", None)
    api = re.sub(r'"\n\s+"', "", apitext.API.read_text(encoding="utf-8"))
    for nom, ok in (*((f"solideDef {s}", preuve + exc in d) for s, d in zip(("bg", "bt", "bp"), defs)),
                    ("METHODOLOGY", preuve + exc in api),
                    ("FIAB_HELP", "Entre 80 et 90 %, ce peut être aussi que nous n'avons pas la preuve que des taux comparables tiennent." in top(c.js, "FIAB_HELP")),
                    ("the alert", "<li>entre ${fmt(R.solide_access)} et ${fmt(R.mesure_access)} %, nous n'avons pas la preuve que des taux comparables tiennent un an après ;</li>" in top(c.js, "vxPourquoi"))):
        if not ok:
            bad.append(("a definition without it", nom))
    vus = {"moyenne": 0, "gardent": 0, "mesurees": 0, "90": 0}
    if c.real:
        from suptracker import tenue as TE
        con = duckdb.connect(str(c.db), read_only=True)
        try:
            proof = exception(con)
            for f in GARDENT:
                n, k = proof.get(f, [0, 0])
                if n < 15 or float(f"{100 * k / n:.0f}") < 70:
                    bad.append(("the exception is no longer proven: ask the owner", f, n, k))
            vus["preuve"] = {f: f"{100 * k / n:.0f} % of {n}" for f, (n, k) in sorted(proof.items(), key=lambda x: str(x[0]))}
            muet, bas = muet_de(con), bas_de(con)
            types_ = [r[0] for r in con.execute("SELECT DISTINCT spe_type_key FROM core.taxonomy_rule WHERE spe_type_key IS NOT NULL").fetchall()] + [J.SANS_TYPE]
            cods = [r[0] for r in con.execute("SELECT cod_aff_form FROM core.formation_year WHERE session = (SELECT max(session) FROM core.formation_year)").fetchall()]
            for serie, dkey, mention, voie in PROFILS10:
                for x in J.stage2(con, dkey, mention, types_[0], None, serie=serie, only=cods, types=types_, limit=40000, villes=False, voie=voie)["formations"]:
                    m, L, t = muet(x, serie), x["lec"], x["taux_zone"]
                    if L["muet"] is not m:
                        bad.append(("the mark", serie, dkey, x["cod_aff_form"], t, L["muet"]))
                    if x["zone"] != "securite":
                        continue
                    avant = x["hesite"] or L["une"] or L["route"] or t < 80 or bas(x, serie)      # what held it back before 30 December
                    mot = "faible" if x["hesite"] else "moyenne" if avant or m or x["small_cohort"] else "forte"
                    if x["uncertain"] is not bool(avant or m) or x["fiabilite"] != mot:
                        bad.append(("the word", serie, dkey, x["cod_aff_form"], t, x["fiabilite"], mot))
                    if not avant and not x["small_cohort"]:
                        vus["moyenne" if m else "90" if t >= 90 else "gardent" if TE.bande(TE.lignes(con), serie, x["fili"], (x["taux_zone_source"] or {}).get("source"), t) is None else "mesurees"] += 1
        finally:
            con.close()
        if min(vus["moyenne"], vus["gardent"], vus["mesurees"], vus["90"]) < 100:
            bad.append("too few read")
    return not bad, f"{vus}; {str(bad)[:800]}"


@check("TN9 the rule never goes out by itself: a campaign being harvested, two sources a year apart, a memory error; no false reason")
def tn9(c: Ctx):
    M, bad, k = c.mod(), [], entrepot()
    try:
        avant = M.mesure(k)
        for i in range(5):                                     # five reports of the next campaign: the harvest has just started
            k.execute("INSERT INTO core.rapport_doublette VALUES (?, 2027, 'bt', 'STI2D', false, 40, 40)", [f"b{i}"])
            k.execute("INSERT INTO core.formation_year VALUES (?, 2026, 'BTS', 9, 9, 9)", [f"b{i}"])
        if M.mesure(k) != avant or refait(k) != avant:
            bad.append("a few new reports change the measure")
        for i in range(5, 60):                                 # then all of them, the fiches being a year behind
            k.execute("INSERT INTO core.rapport_doublette VALUES (?, 2027, 'bt', 'STI2D', false, 40, 40)", [f"b{i}"])
            k.execute("INSERT INTO core.formation_year VALUES (?, 2026, 'BTS', 9, 9, 9)", [f"b{i}"])
        k.execute("UPDATE core.rapport_doublette SET en_position = 40 WHERE session = 2026")
        apres = M.mesure(k) or {"lignes": {}}
        if apres.get("annees") != {"fiche": [2025, 2026], "ligne": [2026, 2027]} or apres["lignes"].get("bt|ligne|bts") != [[90, 100, 60, 60, 60]]:
            bad.append(("two sources a year apart", apres.get("annees"), (apres.get("lignes") or {}).get("bt|ligne|bts")))
        if any(apres["lignes"].get(x) != v for x, v in avant["lignes"].items() if "|fiche|" in x):
            bad.append("the fiches' groups lost")
        k.execute("DROP TABLE core.rapport_doublette")
        if M.lignes(k) != {}:
            bad.append("a warehouse without the reports")
    finally:
        k.close()

    class Pleine:
        def execute(self, *a):
            raise duckdb.OutOfMemoryException("full")
    M.TB = types.SimpleNamespace(kept=lambda cache, con, key, f: f())
    try:
        M.lignes(Pleine())
        bad.append("a memory error read as « no measure », and kept")
    except duckdb.OutOfMemoryException:
        pass
    # a sécurité of a small cohort held back by the measure too: not « non mesurée » beside a panel that gives the measure
    f = vue(serie="bg", fili="Licence", taux_zone=83, taux_zone_source={"source": "fiche", "taux": 83, "session": 2026}, uncertain=True, small_cohort=True)
    out = page(c.js, META, "IN.map((f) => zoneAxisNote(f))", [{**f, "lec": {"bas": True}}, {**f, "lec": {"bas": False}}], NOMS + LIGNE)
    if "non mesurée" in out[0] or "non mesurée" not in out[1]:
        bad.append(("said not measured", out))
    v = {"zone": "securite", "serie": "bt", "taux_zone": 88, "taux_acces_ens": 88}
    n = node(c.js, ("isNum", "isReo", "tauxZone", "ZONE_RULES", "vxPeuPublie"), "IN.map((v) => vxPeuPublie([v], { serie: 'bt', voie: 'stmg_merc' }))",
             [{**v, "lec": {"route": True, "bas": False}}, {**v, "lec": {"route": True, "bas": True}}])
    if n != [1, 0]:
        bad.append(("« pas assez de chiffres publiés » for a measured one", n))
    msg = top(c.js, "vxPourquoi")      # sprint 13.1: under « Pourquoi ? »
    if "<li>des chiffres qui hésitent ou des taux comparables qui ont peu tenu ;</li>" not in msg:
        bad.append("the alert of Mes vœux leaves the reason out")
    if "Sous ${fmt(R.solide_access)} %, une sécurité n'est jamais comptée solide." not in top(c.js, "zoneWhyHtml") or "comptée solide à partir de ${fmt(R.solide_access)}" in c.js:
        bad.append("80 % promised as enough")
    return not bad, str(bad)[:900]


def phrases(t) -> list[str]:
    return [x for x in re.split(r"(?<=\.)\s+", t) if x]


def mots(t) -> int:
    return len([x for x in t.split() if re.search(r"[\wÀ-ÿ]", x)])


@check("TN4 words: rates, never a chance; our calculation, its source; short; escaped; the figure once")
def tn4(c: Ctx):
    src = lambda s, t: {"source": s, "taux": t, "session": 2026}  # noqa: E731
    fiche = vue(serie="bg", fili="Licence", taux_zone=83, taux_zone_source=src("fiche", 83))
    paire = vue(serie="bg", fili="IFSI", taux_zone=82, taux_zone_source=src("paire", 82))
    techno = vue(lec={"route": False, "une": False})
    out = page(c.js, {"tenue": {**META["tenue"], "annees": {"fiche": [2025, "<b>2026"]}}}, "[tenueHtml(IN[0]), tenueHtml(IN[0], 'a\"b'), zoneAxisNote(IN[0]), zoneAxisNote(IN[1])]", [fiche, techno], NOMS + LIGNE)
    bad = [h for h in out if "<b>" in h or 'a"b' in h]
    vus = page(c.js, META, "IN.map((f) => { const t = tenueOf(f); return [t.txt, t.n, t.m, zoneAxisNote(f), zoneAxisNote(f, null, false, true), tenueHtml(f, 'sum-tenue')]; })", [fiche, paire, techno], NOMS + LIGNE)
    for (txt, n, m, seule, avec, tuile), (source, nm) in zip(vus, (("des fiches Parcoursup", [86, 86]), ("des rapports publics des formations", [73, 97]), ("des fiches Parcoursup", [461, 461]))):
        # tn3: the rates are the subject; tn7: ours, and from what
        if not txt.startswith("Taux ") or f"Notre calcul, à partir {source}." not in txt or [n, m] != nm:
            bad.append((txt, n, m))
        lus = [txt, *(re.sub(r"<[^>]+>", "", h).split(" · ")[-1] for h in (seule, avec)), re.sub(r"<[^>]+>", "", tuile)]
        # the tile of the formation page: two lines of a phone (redteam_mobile MB5), ours, the same figure
        if len(lus[-1]) > 88 or not re.fullmatch(r"Notre calcul : \d+ taux comparables sur 100 étaient encore à 70 % ou plus un an après\.", lus[-1]) or lus[-1].split()[3] != re.search(r"(\d+) sur 100", txt).group(1):
            bad.append(("the tile", lus[-1]))
        for t in lus:
            if any(mots(x) > 30 for x in phrases(t)) or re.search(r"chance|probabilit|garanti|risque|doublette|votre ligne|\b(tu|ton|ta|tes)\b", t):
                bad.append(t)
        if "stabilité mesurée" in seule + avec or "étaient encore" in avec or avec.endswith("· </div>"):
            bad.append(("beside the sentence", avec))
    # tn4: the four pages without the sentence print the figure in the « lue sur » line, once, said to be ours
    for h, part in ((vus[0][3], "70"), (vus[2][3], "79")):
        if h.count("étaient encore") != 1 or f"2025, {part} étaient encore" not in h or "notre calcul" not in h or "non mesurée" in h:
            bad.append(("the short text", h))
    if "au moins 90 % aussi à la campagne précédente" not in vus[2][3] or "au moins 90 % aussi à la campagne précédente" not in vus[2][4]:
        bad.append(("the two campaigns of a techno", vus[2][3:]))
    muet = page(c.js, None, "[zoneAxisNote(IN), zoneAxisNote(IN, null, false, true)]", fiche, NOMS + LIGNE)
    if not all("stabilité non mesurée" in h for h in muet):
        bad.append(("no measure served", muet))
    zw = top(c.js, "zoneWhyHtml")
    ligne = next(x for x in zw.splitlines() if "if (tn) more.push(" in x)
    panneau = node("", (), f"IN.map((tn) => {{ const fmt = String, more = []; {ligne} return more[0]; }})", [{"txt": "T.", "n": 73, "m": 97}, {"txt": "T.", "n": 86, "m": 86}])
    if "const tn = tenueOf(f);" not in zw or panneau != [f"T. Mesuré sur {x} formations. C'est la tenue des taux publiés, pas une chance d'admission." for x in ("97 taux de 73", "86")]:
        bad.append(("« Pourquoi cette zone ? »: the figure, the rates, the formations, no chance", panneau))
    return not bad, str(bad)[:900]


@check("TN5 wiring: META, Mes vœux, the zone tile, the panel, the type served; nothing promised that is absent")
def tn5(c: Ctx):
    api, pb, bad = apitext.API.read_text(encoding="utf-8"), (ROOT / "suptracker/planb.py").read_text(encoding="utf-8"), []
    for ok, w in (('"tenue": _tenue(),' in api, "META"), ('"" : `${tenueHtml(v)}' in c.js, "Mes vœux"), ('tenueHtml(target, "sum-tenue")' in top(c.js, "fillZoneTile"), "the zone tile"),
                  ('"apprentissage", "fili",' in pb, "the type of formation of the page's target"), ("n'est pas encore mesurée" not in c.js, "« pas encore mesurée »"),
                  ("La stabilité d'une zone lue sur la fiche n'est pas mesurée" not in c.js + api, "« n'est pas mesurée »"),
                  ("4 quinquies" in NOTE.read_text(encoding="utf-8"), "the method note"),
                  ("stabilité mesurée" not in c.js, "« stabilité mesurée » without its figure"),
                  ('zoneAxisNote(v, serie === "bg" ? v.rapport : null, false, true) : ""}${flags}' in top(c.js, "viewVoeux"), "Mes vœux: the figure once"),
                  ("${zoneAxisNote(d.target, null, false, true)}" in top(c.js, "loadPlanB"), "the formation page: the figure once"),
                  *((x in c.js, f"the short text of {p}") for p, x in (("Plan B", "${zoneBadgeOf(a)}${zoneAxisNote(a)}"), ("Mon parcours", "${zoneBadgeOf(f)}${zoneAxisNote(f)}"), ("a shared list", "${zoneShareLine(v, prof)}${zoneAxisNote(v)}"),
                                                                       ("the comparator", '${zoneAxisNote(v, prof.serie === "bg" ? v.rapport : null)}`'))),
                  # tn5: a definition never promises a measure without its condition
                  *((f"quand au moins {c.mod().MIN_FORMATIONS} formations comparables" in x, f"the condition in {p}") for p, x in (
                      ("solideDef", top(c.js, "solideDef")), ("ZONE_AXIS", top(c.js, "ZONE_AXIS")), ("ZONE_AXIS_VOIE", top(c.js, "ZONE_AXIS_VOIE")),
                      ("Compléter", c.js[c.js.index('<details class="cp-regles">'):][:1600]), ("METHODOLOGY", api)))):
        if not ok:
            bad.append(w)
    return not bad, str(bad)


def m_(s, a, b):
    assert s.count(a) == 1, (a, s.count(a))
    return s.replace(a, b)


def mutants(c: Ctx):
    js, py = c.js, c.py
    yield "TN9", "an older transition", {"py": m_(py, "return max((a for a, c in par_an", "return min((a for a, c in par_an")}
    yield "TN9", "a harvest that starts replaces the measure", {"py": m_(py, "if 2 * len(c) >= max(map(len, par_an.values()))", "if c")}
    yield "TN9", "a memory error kept as no measure", {"py": m_(py, "except duckdb.CatalogException:", "except duckdb.Error:")}
    yield "TN9", "« non mesurée » beside its measure", {"js": m_(js, 'L && L.bas && f.zone === "securite" ? "" : "stabilité non mesurée"', '"stabilité non mesurée"')}
    yield "TN9", "« pas assez de chiffres » for a measured one", {"js": m_(js, "&& !v.lec.une && !v.lec.bas &&", "&& !v.lec.une &&")}
    yield "TN9", "the reason left out of the alert", {"js": m_(js, " ou des taux comparables qui ont peu tenu ;", " ou autre chose ;")}
    yield "TN2", "the pooled line counted", {"py": m_(py, "NOT a.autres AND NOT b.autres", "true")}
    yield "TN2", "few admits counted", {"py": m_(py, "not fam or (admis or 0) < J.SMALL_COHORT:", "not fam:")}
    yield "TN2", "a small end counted", {"py": m_(py, "a.candidats >= 20 AND b.candidats >= 20", "a.candidats >= 20")}
    yield "TN2", "a small group served", {"py": m_(py, "MIN_FORMATIONS = 50", "MIN_FORMATIONS = 40")}
    yield "TN2", "held at 80", {"py": m_(py, "g[2] += t1 >= repere", "g[2] += t1 >= 80")}
    yield "TN2", "from 70", {"py": m_(py, "    bas, haut = int(J.ZONE_RULES[\"solide_access\"])", "    bas, haut = int(J.ZONE_RULES[\"securite_access\"])")}
    yield "TN2", "tn1: one figure from 80 to 100", {"py": m_(py, "return (bas, milieu), (milieu, haut), (haut, 100), (bas, haut)", "return (bas, 100), (bas, 100), (bas, 100), (bas, 100)")}
    yield "TN2", "a rate of 85 in the lower band", {"py": m_(py, "b[0] <= t0 and (t0 < b[1] or b[1] == 100)", "b[0] < t0 <= b[1]")}
    yield "TN2", "100 % left out", {"py": m_(py, "(t0 < b[1] or b[1] == 100)", "t0 < b[1]")}
    yield "TN2", "the wide band first", {"py": m_(py, "return (bas, milieu), (milieu, haut), (haut, 100), (bas, haut)", "return (bas, haut), (bas, milieu), (milieu, haut), (haut, 100)")}
    yield "TN2", "tn6: an L.AS counted as a licence", {"py": m_(py, '{"Licence": "licence", ', '{"Licence": "licence", "Licence_Las": "licence", ')}
    yield "TN3", "said beside a moyenne", {"js": m_(js, '  if (!bas && fiabiliteOf(f) !== "forte") return null;', "")}
    yield "TN8", "the raw figure, not the printed one", {"py": m_(py, "int(100 * b[4] / b[3] + 0.5)", "100 * b[4] / b[3]")}
    yield "TN8", "the spared types spared by a low measure too", {"py": m_(py, "    return b is not None and int", "    return fili not in EPARGNEES and b is not None and int")}
    yield "TN8", "at 70 too", {"py": m_(py, '< J.ZONE_RULES["tenue_min"]', '<= J.ZONE_RULES["tenue_min"]')}
    yield "TN8", "a silent band counted as low", {"py": m_(py, "return b is not None and int", "return b is None or int")}
    yield "TN8", "the pooled line read", {"py": m_(py, '"voie": "ligne"}.get(source)', '"voie": "ligne", "autres": "ligne"}.get(source)')}
    yield "TN10", "every missing measure gives « forte » again", {"py": m_(py, "            and bande(groupes, serie, fili, source, taux) is None)", "            and False)")}
    yield "TN10", "a measured band held back too", {"py": m_(py, "            and bande(groupes, serie, fili, source, taux) is None)", "            )")}
    yield "TN10", "the three types not spared", {"py": m_(py, " and fili not in EPARGNEES\n", "\n")}
    yield "TN10", "the BUT spared too", {"py": m_(py, 'EPARGNEES = ("CPGE", ', 'EPARGNEES = ("BUT", "CPGE", ')}
    yield "TN10", "the business schools forgotten", {"py": m_(py, ', "Ecole de Commerce")\nSOURCES', ")\nSOURCES")}
    yield "TN10", "90 % held back", {"py": m_(py, '<= taux < z["mesure_access"]', '<= taux <= z["mesure_access"]')}
    yield "TN10", "every level held back", {"py": m_(py, ' < z["mesure_access"]', "")}
    yield "TN10", "80 % left out", {"py": m_(py, 'z["solide_access"] <= taux', 'z["solide_access"] < taux')}
    yield "TN10", "the server ignores it", {"journey": m_(c.journey, MUET, "")}
    yield "TN10", "marked, never applied", {"journey": m_(c.journey, 'if x["lec"]["muet"] and x["zone"] == "securite":', 'if False and x["zone"] == "securite":')}
    yield "TN10", "the page's twin ignores it", {"js": m_(js, '  if (zone === "securite" && L.muet) uncertain = true;', "")}
    yield "TN10", "the page's twin ignores it for a bac techno or pro", {"js": m_(js, '  if (zone === "securite" && L.muet) uncertain = true;', '  if (zone === "securite" && L.muet && bg) uncertain = true;')}
    yield "TN10", "the map loses the mark", {"js": m_(js, "muet: !!(f & 1024)", "muet: !!(f & 2048)")}
    yield "TN10", "the panel silent", {"js": m_(js, 'if (!unc && L.muet && c.zone === "securite") unc = "muet";', "")}
    yield "TN10", "a missing measure told as a bad one", {"js": m_(js, "Pour ce cas, nous n'avons pas la preuve que des taux comparables tiennent un an après.", "Peu de taux comparables tiennent un an après.")}
    yield "TN10", "the exception's proof claimed for every bac", {"js": js.replace("dont les taux ont mieux tenu pour le bac général.", "dont les taux ont mieux tenu.")}
    yield "TN10", "the page says « not measured » where the project measured it", {"js": m_(js, "Pour ce cas, nous n'avons pas la preuve que des", "Nous n'avons pas mesuré si des")}
    yield "TN10", "a definition without it", {"js": m_(js, " Entre 80 et 90 %, ce peut être aussi que nous n'avons pas la preuve que des taux comparables tiennent.", "")}
    yield "TN10", "the alert without it", {"js": m_(js, "<li>entre ${fmt(R.solide_access)} et ${fmt(R.mesure_access)} %, nous n'avons pas la preuve que des taux comparables tiennent un an après ;</li>", "")}
    yield "TN10", "another level in the page", {"js": m_(js, "mesure_access: 90.0", "mesure_access: 95.0")}
    yield "TN8", "the server ignores it", {"journey": m_(c.journey, BAS, "")}
    yield "TN8", "the page's twin ignores it", {"js": m_(js, '  if (zone === "securite" && L.bas) uncertain = true;', "")}
    yield "TN8", "the map loses the mark", {"js": m_(js, "bas: !!(f & 256)", "bas: !!(f & 128)")}
    yield "TN8", "the figure hidden where it is the reason", {"js": m_(js, "bas = !!L.bas && !(", "bas = false && !(")}
    yield "TN8", "the figure given as the reason of another mark", {"js": m_(js, "f.hors_secteur || L.une || L.route || L.sect)", "f.hors_secteur)")}
    yield "TN8", "the panel silent", {"js": m_(js, 'if (!unc && L.bas && c.zone === "securite") unc = "tenue";', "")}
    yield "TN8", "a definition without it", {"js": m_(js, "ou moins de 70 taux comparables sur 100 ont tenu l'année suivante.", "")}
    yield "TN3", "the bac's figure for a series", {"js": m_(js, 's.source === "paire" || s.source === "voie" ? "ligne" : null', 's.source === "paire" || s.source === "voie" ? "fiche" : null')}
    yield "TN3", "the pooled line's zone", {"js": m_(js, 's.source === "paire" || s.source === "voie" ? "ligne" : null', '"ligne"')}
    yield "TN3", "tn1: the first band, whatever the rate", {"js": m_(js, ".find((x) => t >= x[0] && (t < x[1] || x[1] >= 100))", "[0]")}
    yield "TN3", "tn1: the highest band", {"js": m_(js, ".find((x) => t >= x[0] && (t < x[1] || x[1] >= 100))", ".find((x) => x[1] >= 100)")}
    yield "TN3", "tn2: 80 % said for a 90 % measure", {"js": m_(js, "`d'au moins ${fmt(r[0])} %`", "`d'au moins ${fmt(ZONE_RULES.solide_access)} %`")}
    yield "TN3", "tn6: a PASS on the licences' figure", {"js": m_(js, 'const TENUE_FAM = { "Licence": ["licence", "en licence"],', 'const TENUE_FAM = { "Licence": ["licence", "en licence"], "PASS": ["licence", "en PASS"],')}
    yield "TN4", "tn3: formations as the subject", {"js": m_(js, "txt: `Taux ${TENUE_TAUX[src][f.serie]}", "txt: `Formations où le taux ${TENUE_TAUX[src][f.serie]}")}
    yield "TN4", "tn3: the rates left out of the panel", {"js": m_(js, "${tn.m > tn.n ? `${fmt(tn.m)} taux de ` : \"\"}", "")}
    yield "TN4", "tn4: « stabilité mesurée » alone", {"js": m_(js, ": tn ? mesure :", ': tn ? "stabilité mesurée" :')}
    yield "TN4", "tn4: the figure twice", {"js": m_(js, "mesure = tn && !dit ?", "mesure = tn ?")}
    yield "TN4", "raw year in the short text", {"js": m_(js, "esc(tn.court)", "tn.court")}
    yield "TN4", "tn7: the tile's figure not said to be ours", {"js": m_(js, "mini: `Notre calcul : ${part}", "mini: `${part}")}
    yield "TN4", "the whole sentence in the tile", {"js": m_(js, "esc(id ? t.mini : t.txt)", "esc(t.txt)")}
    yield "TN4", "tn7: no source", {"js": m_(js, " Notre calcul, à partir ${src === \"fiche\" ? \"des fiches Parcoursup\" : \"des rapports publics des formations\"}.", "")}
    yield "TN4", "tn7: the reports' figure from the fiches", {"js": m_(js, '"des rapports publics des formations"}.', '"des fiches Parcoursup"}.')}
    yield "TN5", "tn4: Mes vœux says it twice", {"js": m_(js, "v.rapport : null, false, true)", "v.rapport : null)")}
    yield "TN5", "tn5: a promise without its condition", {"js": m_(js, ", quand au moins 50 formations comparables permettent de le mesurer.", ".")}
    yield "TN4", "raw year", {"js": m_(js, "${esc(id ? t.mini : t.txt)}</div>` : \"\"; };", "${id ? t.mini : t.txt}</div>` : \"\"; };")}
    yield "TN4", "a chance", {"js": m_(js, " C'est la tenue des taux publiés, pas une chance d'admission.", "")}
    yield "TN5", "Mes vœux silent", {"js": m_(js, '"" : `${tenueHtml(v)}', '"" : `')}


def sans_fili(res: dict) -> dict:
    return {**res, "formations": [{k: v for k, v in f.items() if k != "fili"} for f in J.public_stage2(res)["formations"]]}


@check("TN6 every mutant is caught by the check it targets")
def tn6(c: Ctx):
    fns, n, rates = {x.split()[0]: f for x, f in CHECKS}, 0, []
    for cible, nom, over in [*mutants(c), ("TN7", "the type of formation dropped from the answer", {"servi": sans_fili})]:
        n += 1
        try:
            ok = fns[cible](Ctx(c.db, False, **{"js": c.js, "py": c.py, "journey": c.journey, **over}))[0]
        except Exception:  # noqa: BLE001  (a mutant that breaks the code is caught)
            ok = False
        if ok:
            rates.append((cible, nom))
    return not rates, f"{n} mutants; survivors {rates}"


def run(db=ROOT / "data" / "suptracker.duckdb", real=False) -> list[dict]:
    c, out = Ctx(db, real), []
    for name, fn in CHECKS:
        try:
            ok, d = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, d = False, f"{type(e).__name__}: {e}"
        out.append({"check": name, "ok": bool(ok), "detail": str(d)})
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", type=Path, default=ROOT / "data" / "suptracker.duckdb")
    ap.add_argument("--real", action="store_true")
    a = ap.parse_args()
    res = run(a.db, a.real)
    for r in res:
        print("PASS" if r["ok"] else "FAIL", r["check"], "|", r["detail"][:900])
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    raise SystemExit(main())
