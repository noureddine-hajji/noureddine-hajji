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
from redteam_audit8g import node, top  # noqa: E402
from suptracker import journey as J  # noqa: E402

PY = ROOT / "suptracker" / "tenue.py"
APP = ROOT / "suptracker" / "static" / "app.js"
NOMS = ("META", "isNum", "fmt", "esc", "ZONE_RULES", "FIAB_ZONES", "presSeuil", "fiabiliteOf", "TENUE_FAM", "TENUE_TAUX", "tenueOf", "tenueHtml")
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
    def __init__(self, db, real, js=None, py=None, servi=None):
        self.db, self.real = db, real
        self.js, self.py = js or APP.read_text(encoding="utf-8"), py or PY.read_text(encoding="utf-8")
        self.servi = servi or J.public_stage2

    def mod(self):
        m = types.ModuleType("suptracker.tenue")
        m.__package__, m.__file__ = "suptracker", str(PY)
        exec(compile(self.py, str(PY), "exec"), m.__dict__)  # noqa: S102  (our own source, mutated in memory)
        return m


def refait(con) -> dict:
    """The same groups, without the module's SQL."""
    an = con.execute("SELECT max(annee) FROM core.fiche_profil").fetchone()[0]
    adm = {(c, b): v for c, *x in con.execute("SELECT cod_aff_form, acc_bg, acc_bt, acc_bp FROM core.formation_year WHERE session = ?", [an - 1]).fetchall()
           for b, v in zip(("bg", "bt", "bp"), x)}
    fam = {c: next((k for k, v in FAM.items() if f in v), None) for c, f in con.execute("SELECT cod_aff_form, fili FROM core.formation_year WHERE session = ?", [an - 1]).fetchall()}
    lus = defaultdict(dict)
    for c, a, b, n, t in con.execute("SELECT cod_aff_form, annee, bac, candidats, taux FROM core.fiche_profil").fetchall():
        if n is not None and n >= 20 and t is not None:
            lus["fiche", c, b, ""][a] = t
    for c, a, b, lib, autres, n, k in con.execute("SELECT cod_aff_form, session, bac, libelle, autres, confirmes, en_position FROM core.rapport_doublette").fetchall():
        if not autres and n is not None and n >= 20 and k is not None and k <= n:
            lus["ligne", c, b, lib][a] = 100.0 * k / n
    g = defaultdict(lambda: defaultdict(lambda: [set(), 0, 0]))
    for (src, c, b, _), t in lus.items():
        if an - 1 in t and an in t and t[an - 1] >= 80 and fam.get(c) and (adm.get((c, b)) or 0) >= 5:
            v = t[an - 1]
            for bande in ([80, 85] if v < 85 else [85, 90] if v < 90 else [90, 100], *([[80, 90]] if v < 90 else [])):
                x = g[f"{b}|{src}|{fam[c]}"][tuple(bande)]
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
    return {"de": an - 1, "a": an, "lignes": lignes}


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


@check("TN1 --real: every served band re-derived; the bands differ enough to be said apart; the note prints them")
def tn1(c: Ctx):
    if not c.real:
        return True, "needs --real"
    con = duckdb.connect(str(c.db), read_only=True)
    try:
        got, want = c.mod().mesure(con), refait(con)
    finally:
        con.close()
    bad = [] if got == want else [("differs", {k: (got["lignes"].get(k), want["lignes"].get(k)) for k in {*got["lignes"], *want["lignes"]} if got["lignes"].get(k) != want["lignes"].get(k)}, got["de"], want["de"])]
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
    bad += [("not in the method note", x) for x in tableau(got["lignes"]) if x not in note]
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
    want = {"de": 2025, "a": 2026, "lignes": {"bg|fiche|cpge": [[80, 85, 60, 60, 60], [85, 90, 60, 60, 60], [90, 100, 60, 60, 60]],
                                           "bg|fiche|licence": [[85, 90, 55, 55, 0], [90, 100, 55, 55, 55], [80, 90, 85, 85, 30]],
                                           "bt|fiche|bts": [[80, 85, 60, 60, 45], [80, 90, 60, 60, 45]], "bt|ligne|bts": [[90, 100, 60, 60, 30]]}}
    return got == want and vide is None, f"{got}; one campaign alone: {vide}"


# the figures of the warehouse on 27 December 2026, and an invented one (bp|fiche|bts: none held)
META = {"tenue": {"de": 2025, "a": 2026, "lignes": {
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
    out = page(c.js, {"tenue": {**META["tenue"], "a": "<b>2026"}}, "[tenueHtml(IN[0]), tenueHtml(IN[0], 'a\"b'), zoneAxisNote(IN[0]), zoneAxisNote(IN[1])]", [fiche, techno], NOMS + LIGNE)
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
    api, pb, bad = (ROOT / "suptracker/api.py").read_text(encoding="utf-8"), (ROOT / "suptracker/planb.py").read_text(encoding="utf-8"), []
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
    yield "TN2", "an older transition", {"py": m_(py, "max(annee) - 1 FROM core.fiche_profil", "max(annee) - 2 FROM core.fiche_profil")}
    yield "TN2", "the pooled line counted", {"py": m_(py, " AND NOT a.autres AND NOT b.autres", "")}
    yield "TN2", "few admits counted", {"py": m_(py, "if not fam or (admis or 0) < J.SMALL_COHORT:", "if not fam:")}
    yield "TN2", "a small end counted", {"py": m_(py, "a.candidats >= 20 AND b.candidats >= 20", "a.candidats >= 20")}
    yield "TN2", "a small group served", {"py": m_(py, "MIN_FORMATIONS = 50", "MIN_FORMATIONS = 40")}
    yield "TN2", "held at 80", {"py": m_(py, "g[2] += t1 >= repere", "g[2] += t1 >= 80")}
    yield "TN2", "from 70", {"py": m_(py, "    bas, haut = int(J.ZONE_RULES[\"solide_access\"])", "    bas, haut = int(J.ZONE_RULES[\"securite_access\"])")}
    yield "TN2", "tn1: one figure from 80 to 100", {"py": m_(py, "return (bas, milieu), (milieu, haut), (haut, 100), (bas, haut)", "return (bas, 100), (bas, 100), (bas, 100), (bas, 100)")}
    yield "TN2", "a rate of 85 in the lower band", {"py": m_(py, "b[0] <= t0 and (t0 < b[1] or b[1] == 100)", "b[0] < t0 <= b[1]")}
    yield "TN2", "100 % left out", {"py": m_(py, "(t0 < b[1] or b[1] == 100)", "t0 < b[1]")}
    yield "TN2", "the wide band first", {"py": m_(py, "return (bas, milieu), (milieu, haut), (haut, 100), (bas, haut)", "return (bas, haut), (bas, milieu), (milieu, haut), (haut, 100)")}
    yield "TN2", "tn6: an L.AS counted as a licence", {"py": m_(py, '{"Licence": "licence", ', '{"Licence": "licence", "Licence_Las": "licence", ')}
    yield "TN3", "said beside a moyenne", {"js": m_(js, ' || fiabiliteOf(f) !== "forte") return null;', ") return null;")}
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
            ok = fns[cible](Ctx(c.db, False, **{"js": c.js, "py": c.py, **over}))[0]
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
