#!/usr/bin/env python3
"""Red team: the youth hiring fact of a job page is the job's own profession, compared with 2019 (owner, 2026-12-28: « corrige les fiches métier
puis construis le tableau avec 2019 comme année de comparaison sur tout le site »).

EM1 the served file re-derived from the pack by another reading: twelve months against 2019, counted three ways (first 6, 9, 12 months: a
    range), and against November 2022; no short mean; no figure when 2019 does not hold still (3 to 12 months: over 20 printed points); each
    missing figure has its reason
EM8 why 2019 is counted that way: on every series the pack gives BOTH smoothed and in raw counts, January-June understates the change of the
    raw calendar 2019, January-September gives it back within 2 points, the whole year overstates it, January-March is too low every time
EM10 who the figure leaves out: the Dares shares read again from the workbooks by another reader; a row for every profession whose family, by the
    Dares' own matrix, reaches a quarter; the family named on the page is the Dares' one
EM2 the reviewed table: one row per job, professions the pack knows, a closed list of decisions; the known faults cannot come back
    (the architect is no gardener, the hospital director no home help...); a refused job carries no profession
EM9 Insee's own index of titles: a kept profession is one the index gives to that title, or a reviewed exception written here; the index reads a
    third of the titles only, so EM2 also holds the best known jobs written by hand, and a digest of the whole reviewed table
EM3 the page: the word follows the figure at every threshold, both dates, the scope, « estimation »; several professions; stored text escaped;
    a job without a sure profession says so and shows no figure; no exact percentage, no promise
EM11 every job page as printed: who is counted said in the first line, nothing said twice, no sentence over 30 words
EM4 what is served: the old trend (the main profession of the ROME sheet) never leaves the server
EM5 real warehouse: every Onisep job has its row, and the name written in the table is the job's
EM6 (--browser) six job pages, light, dark and phone: the fact is in the detail, no JS error, no sideways scroll, the link lands on its section
EM7 mutants, in memory
Usage: python scripts/redteam_embauches.py [--real] [--browser [http://127.0.0.1:8000]]"""
from __future__ import annotations

import argparse
import csv
import html
import hashlib
import io
import json
import math
import re
import subprocess
import sys
import types
import unicodedata
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
from redteam_clavier_tel import server  # noqa: E402
from redteam_zone_unique import node  # noqa: E402

PACK, TABLE, SORTIE = ROOT / "data/sources/ia-metiers.zip", ROOT / "data/embauches/metier_profession.csv", ROOT / "data/embauches/metiers.json"
FILES = {"gen": ROOT / "scripts" / "embauches_metiers.py", "emb": ROOT / "suptracker" / "embauches.py", "rob": ROOT / "suptracker" / "robustesse.py"}
APP = ROOT / "suptracker" / "static" / "app.js"
DECISIONS = {"retenu", "sans_chiffre"}
RAISONS = {"profession", "concours", "courts", "champ", "serie", "independants"}
# the second reading (28 December 2026) refused them: families, farms and town halls are out of the source's field, a competition, short contracts
REFUS = {"assistant/e maternel/le", "assistant/e familial/e", "ouvrier/ère agricole", "employé/e d'élevage", "berger/ère", "kiosquier/ière", "moniteur/trice de ski",
         "animateur/trice 2D et 3D", "administrateur/trice de réseaux", "pharmacien/ne hospitalier/ère", "agent/e de propreté urbaine"}
# the reason a reader must find: civil servants and soldiers are not « a missing figure »
MOTIFS = {"professeur/e des écoles": "concours", "professeur/e de collège et de lycée": "concours", "gardien/ne de la paix": "concours", "gendarme": "concours",
          "magistrat/e": "concours", "sapeur/euse-pompier/ère": "concours", "inspecteur/trice des finances publiques": "concours", "détecteur/trice": "champ",
          "pilote de chasse": "champ", "officier/ère de l'armée de terre": "champ", "moniteur/trice de ski": "independants",
          "technicien/ne de recherche en biologie": "profession", "cadreur/euse": "courts", "berger/ère": "champ", "chercheur/euse en biologie": "concours"}
# seen on the live pages on 28 December 2026: job -> the profession it must never show again
FAUTES = {"architecte": "631A", "architecte du patrimoine": "631A", "directeur/trice d'hôpital": "563B", "assistant/e dentaire": "526A",
          "puériculteur/trice": "431F", "cordiste": "684A", "gestionnaire du sport": "377A", "directeur/trice de golf": "377A",
          "contrôleur / euse aérien/ne": "389A", "chef/fe de projet informatique": "388A"}
MOTS = {"nettement_moins": "nettement moins", "moins": "moins", "autant_moins": "à peu près autant, ou moins", "autant": "à peu près autant",
        "autant_plus": "à peu près autant, ou plus", "plus": "plus", "nettement_plus": "nettement plus"}
# title -> why the kept profession stands although Insee's index (built on its 2020 list, brought back to the 2003 one) gives another one
INDEX = {"conducteur/trice de train": "654A of the 2003 list is split, 654B is its rail half", "conducteur / trice de métro": "same split",
         "technicien/ne qualité": "one profession per industry, the index gives two of the three", "magasinier/ère cariste": "652A is in the index, 653A is the storekeeper half",
         "guichetier/ère": "Onisep's job is the bank counter", "assistant/e commercial/e": "543D is split, 543F is its sales office half",
         "réceptionniste": "Onisep's job is the hotel desk", "opérateur/trice de raffinerie": "625A names the plants run from a control room",
         "architecte du patrimoine": "an architect with one more diploma, not a curator", "géomètre-topographe": "472B is named after the job",
         "danseur/euse": "354D is split, 354E is dance", "chorégraphe": "354E is dance", "artiste de cirque": "354F is the circus",
         "déménageur/euse": "676B is named after the job", "mécanicien/ne-outilleur/euse": "623F: single parts and moulds, what a toolmaker does",
         "ingénieur/e technico-commercial/e": "one profession per industry", "animateur/trice nature": "group leaders, as Onisep describes the job",
         "technicien/ne en traitement des déchets": "477D is named after the treatment of pollution; the index gives the factory technicians",
         "chargé/e d'études en marketing (mercatique)": "market surveys, as Onisep describes the job: the index gives « Chargé d'études de marché » 372A",
         "ingénieur/e en génie climatique": "a building engineer; the index gives one profession per other industry",
         "responsable du back-office (service d'appui)": "Onisep's job is in a bank: 376B, the managers of bank operations",
         "convoyeur/euse de fonds": "534B of the 2003 list names the job; the 2020 list merges it with the guards",
         "technicien/ne de maintenance en génie climatique": "477C: upkeep of non-industrial equipment"}
# the best known jobs, read in Insee's 2003 list by hand: a change here is a decision, never an accident
CONNUS = {"infirmier/ère": "431F", "aide-soignant/e": "526A", "architecte": "382B", "juriste d'entreprise": "372E", "comptable": "461D", "coiffeur/euse": "562B",
          "boulanger/ère": "636C", "pâtissier/ère": "636C", "plombier/ère": "632F", "menuisier/ère": "632D", "maçon/ne": "632A", "vétérinaire": "311E",
          "chirurgien/ne-dentiste": "311C", "masseur-kinésithérapeute": "432B", "psychologue": "311D", "journaliste": "352A",
          "développeur/euse informatique": "478A", "éducateur/trice spécialisé/e": "434D", "éducateur/trice de jeunes enfants": "434G",
          "assistant/e de service social": "434B", "auxiliaire de puériculture": "526C", "puériculteur/trice": "431C", "pharmacien/ne d'officine": "344D",
          "opticien/ne-lunetier/ère": "433B", "libraire": "554G", "fleuriste": "554D", "secrétaire médical/e": "542A", "assistant/e dentaire": "526B",
          "ambulancier/ère": "526E", "styliste": "465A", "webdesigner/euse": "465A", "ingénieur/e du BTP": "382A 382C", "agent/e de sécurité": "534A",
          "électricien/ne installateur/trice": "633A", "esthéticien/ne-cosméticien/ne": "562A", "animateur/trice socioculturel/le": "435B",
          "chef/fe de projet informatique": "388C", "peintre en bâtiment": "632G", "charpentier/ère bois": "632C", "diététicien/ne": "432D"}
# every kept (job, profession) pair of the reviewed table: a change must be read by someone, who then writes the new digest here
EMPREINTE = "9c3e77af362ffbe68d53b2ba282ed65f7c7baaf950d2839c379a7123bc8b0d80"
# who must be said to be left out, and who must not
A_LEUR_COMPTE = {"architecte", "chirurgien/ne-dentiste", "vétérinaire", "masseur-kinésithérapeute", "coiffeur/euse", "courtier/ère", "diététicien/ne",
                 "psychologue", "plombier/ère", "architecte d'intérieur", "webdesigner/euse", "esthéticien/ne-cosméticien/ne"}
EMPLOI_PUBLIC = {"infirmier/ère", "aide-soignant/e", "psychologue", "animateur/trice socioculturel/le", "auxiliaire de puériculture", "ouvrier/ère paysagiste",
                 "psychomotricien/ne", "diététicien/ne", "assistant/e de direction", "secrétaire juridique", "conseiller/ère agricole"}
SALARIES = {"juriste d'entreprise", "comptable", "développeur/euse informatique", "secrétaire médical/e", "vendeur/euse d'articles de sport", "orthoprothésiste"}
# mostly on their own account, and under the figure of other jobs: never a figure
INDEPENDANTS = {"moniteur/trice de ski", "orthophoniste", "orthoptiste", "pédicure-podologue"}
FAMILLES = ROOT / "data/embauches/famille_dares.csv"
SRC = ROOT / "data" / "sources"
# the Dares workbook misspells it
ORTHO = {"Masseurs-kinésithérapeuthes": "Masseurs-kinésithérapeutes"}


def cinq(x: float) -> int:                      # the printed figure, by another road than embauches.arrondi
    return int(5 * math.floor(abs(x) * 20 + 0.5)) * (1 if x > 0 else -1)


def pas(x: float) -> int:                       # -2..2; the thresholds written here on purpose, never read from the code under test
    n = cinq(x)
    return -2 if n <= -30 else -1 if n < -10 else 0 if n <= 10 else 1 if n < 30 else 2


def dit(m: str) -> str:
    a, _, b = MOTS[m].partition(",")
    return f"{a} qu'en 2019{',' + b if b else ''}"


def mot(bas: float, haut: float) -> str:
    """The word of a range: « nettement » and « à peu près autant » only when both ends agree."""
    a, b = pas(bas), pas(haut)
    if a == b:
        return ("nettement_moins", "moins", "autant", "plus", "nettement_plus")[a + 2]
    if 0 in (a, b):
        return "autant_moins" if a + b < 0 else "autant_plus"
    return "moins" if a + b < 0 else "plus"


def ensemble(e: list) -> str | None:
    """The one word of several ranges, or None: same words, or printed ranges that follow one another within 20 points."""
    if len({mot(*x) for x in e}) == 1:
        return mot(*e[0])
    points = {q for x in e for q in range(cinq(x[0]), cinq(x[1]) + 5, 5)}
    lo, hi = min(points), max(points)
    return mot(min(x[0] for x in e), max(x[1] for x in e)) if hi - lo <= 20 and points == set(range(lo, hi + 5, 5)) else None


def module(src: str, name: str, package: bool = True):
    m = types.ModuleType(("suptracker." if package else "") + name + "_rt")
    m.__package__ = "suptracker" if package else ""
    m.__file__ = str(FILES["gen"])
    import suptracker  # noqa: F401
    exec(compile(src, name, "exec"), m.__dict__)
    return m


def table() -> list[dict]:
    with open(TABLE, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def lecture() -> tuple[dict, dict, dict]:
    """The pack by another road: {(profession, age): [(month, value)]}, its months sorted as text; the professions' rows."""
    with zipfile.ZipFile(PACK) as z:
        def rows(end):
            n = [x for x in z.namelist() if x.endswith(end)]
            return list(csv.reader(io.StringIO(z.read(n[0]).decode("utf-8"))))
        e, p = rows("lift/embauches_professions.csv"), rows("lift/professions.csv")
    c = {k: i for i, k in enumerate(e[0])}
    s: dict = {}
    for r in e[1:]:
        if r[c["embauches_cdi"]] != "":
            s.setdefault((r[c["pcs"]], r[c["age"]]), []).append((r[c["mois"]], float(r[c["embauches_cdi"]])))
    h = p[0]
    return s, {r[h.index("pcs")]: dict(zip(h, r)) for r in p[1:]}, {"mois": max(r[c["mois"]] for r in e[1:])}


def em1(gen, lu) -> list:
    d, bad = gen.calcule(), []
    if json.loads(SORTIE.read_text(encoding="utf-8")) != json.loads(gen.texte(d)):
        bad.append("metiers.json is not what the sources give: python scripts/embauches_metiers.py")
    s, pros, info = lu
    if (d["mois"], d["base"], d["reference"]) != (info["mois"], "2019", "2022-11") or d["debut"] != f"{int(d['mois'][:4]) - 1}-{int(d['mois'][5:]) + 1:02d}":
        bad.append(("period", d["debut"], d["mois"]))

    def ecarts(x):
        """The changes against 2019 of one series (first 3, 6, 9, 12 months) and against November 2022, whether 2019 ends lower than its
        middle; None when a month is missing."""
        an, new = [1 + v for m, v in x if m.startswith("2019")], [1 + v for m, v in x if d["debut"] <= m]
        return [(sum(new) / 12) / (sum(an[:n]) / n) - 1 for n in (3, 6, 9, 12)] + [sum(new) / 12 - 1, an[11] < an[5]] if len(an) == len(new) == 12 else None
    tous = [ecarts(sorted(v)) for (p, a), v in s.items() if a == "21-29"]
    chutes = [e[4] for e in tous if e]
    if d["ensemble"] != {"professions": len(chutes), "baisses": sum(cinq(x) <= -15 for x in chutes)} or not 250 < len(chutes) < 330:
        bad.append(("the professions that fell since November 2022", d["ensemble"], len(chutes), sum(cinq(x) <= -15 for x in chutes)))
    for r in table():
        want, manque = [], ""
        for p in r["pcs"].split() if r["decision"] == "retenu" else []:
            e = ecarts(sorted(s.get((p, "21-29"), [])))
            if not e:
                manque = manque or "serie"
            elif cinq(max(e[:4])) - cinq(min(e[:4])) > 20:
                manque = manque or "covid"
            else:
                want.append(p)
        if manque:
            want = []
        if (r["met_id"] in d["sans"]) == bool(want) or (manque and d["sans"].get(r["met_id"]) != manque) or (not want and not manque and d["sans"][r["met_id"]] not in RAISONS):
            bad.append(("reason", r["metier"], d["sans"].get(r["met_id"]), manque))
        for p in want:
            e, g = ecarts(sorted(s[(p, "21-29")])), d["professions"].get(p, {})
            if any(abs(x - y) > 6e-4 for x, y in zip(g.get("jeunes", [9] * 4), (min(e[1:4]), max(e[1:4]), e[2], e[4]), strict=True)) or g["chute"] is not e[5] or g["libelle"] != pros[p]["libelle"].strip():
                bad.append((p, g, [round(x, 3) for x in e]))
            m = ecarts(sorted(s.get((p, "30-49"), [])))
            m = m[1:4] if m and cinq(max(m[:4])) - cinq(min(m[:4])) <= 20 else None
            if bool(m) != ("age_30_49" in g) or (m and (abs(g["age_30_49"][0] - min(m)) > 6e-4 or abs(g["age_30_49"][1] - max(m)) > 6e-4)):
                bad.append((p, "30-49"))
        if d["metiers"].get(r["met_id"]) != want:
            bad.append((r["metier"], d["metiers"].get(r["met_id"]), want))
    noms = {r["metier"]: r["met_id"] for r in table()}
    return bad + [("reason", n, d["sans"].get(noms[n]), w) for n, w in MOTIFS.items() if d["sans"].get(noms[n]) != w]


def classeur(debut: str, colonne: str) -> dict:
    """{family: (name, share)} of a Dares workbook, by openpyxl in its read-only mode."""
    import openpyxl
    w = openpyxl.load_workbook(next(p for p in SRC.iterdir() if unicodedata.normalize("NFC", p.name).startswith(debut)), read_only=True, data_only=True).worksheets[0]
    w.reset_dimensions()
    return {r[0]: (r[1].strip(), float(r[4])) for r in w.iter_rows(values_only=True) if r[2] == colonne and r[3] == "2023-2025" and r[4] is not None}


_LUS: dict = {}


def dares() -> tuple[dict, dict, dict]:
    if not _LUS:
        import openpyxl
        _LUS["compte"] = classeur("Qualité de l'emploi - évolution de la structure", "Non-salariés, chefs d'entreprise")
        _LUS["public"] = classeur("Caractéristiques des employeurs - catégories", "Etat, collectivités, hôpitaux publics")
        w = openpyxl.load_workbook(SRC / "Dares_Matrices_bascule_FAP2009_PCS2003_to_FAP2021.xlsx", read_only=True, data_only=True)["PCS2003_FAP228"]
        fam: dict = {}
        for r in list(w.iter_rows(values_only=True))[1:]:
            fam[str(r[0]).upper()] = max(fam.get(str(r[0]).upper(), (0, "")), (float(r[4]), r[2]))
        _LUS["matrice"] = fam
    return _LUS["compte"], _LUS["public"], _LUS["matrice"]


def em10(d: dict, liens: list[dict]) -> list:
    compte, public, matrice = dares()
    noms, bad = {r["met_id"]: r["metier"].strip() for r in table()}, []
    lien = {r["cle"]: r for r in liens}
    if len(lien) != len(liens):
        bad.append("a key twice")
    for r in liens:
        n = {x[r["fap"]][0] for x in (compte, public) if r["fap"] in x}
        if bool(r["fap"]) != bool(r["famille"]) or bool(r["fap"]) == bool(r["motif"]) or (r["fap"] and {ORTHO.get(x, x) for x in n} != {r["famille"]}) \
                or (r["cle"] not in noms and not re.fullmatch(r"\d{3}[A-Z]", r["cle"])):
            bad.append(("row", r))
    for m, v in d["metiers"].items():
        k = [lien[m]] if m in lien else [lien[p] for p in v if p in lien]
        f = [x for x in k if x["fap"]] if v else []
        want = {w: {"famille": f[0]["famille"] if f[0]["fap"] in t else t[f[0]["fap"][:5]][0], "part": round(t.get(f[0]["fap"], t.get(f[0]["fap"][:5]))[1], 3)} for w, t in (("compte", compte), ("public", public))
                if f and t.get(f[0]["fap"], t.get(f[0]["fap"][:5], ("", 0)))[1] >= 0.25}      # no share published for a detailed family: the one above it
        if d["hors_champ"].get(m, {}) != want:
            bad.append((noms[m], d["hors_champ"].get(m), want))
        for p in v:             # the Dares' own matrix says who must have been looked at
            q, fam = matrice.get(p, (0, ""))
            if q >= 0.5 and max(compte.get(fam, ("", 0))[1], public.get(fam, ("", 0))[1]) >= 0.25 and m not in lien and p not in lien:
                bad.append(("no row", noms[m], p, fam))
            if p not in matrice and m not in lien and p not in lien:
                bad.append(("not in the Dares matrix, and no reviewed row", noms[m], p))
    dit = {w: {noms[m] for m, h in d["hors_champ"].items() if w in h} for w in ("compte", "public")}
    if not A_LEUR_COMPTE <= dit["compte"] or not EMPLOI_PUBLIC <= dit["public"] or SALARIES & (dit["compte"] | dit["public"]) or d["periode"] != "2023-2025":
        bad.append(("who is left out", A_LEUR_COMPTE - dit["compte"], EMPLOI_PUBLIC - dit["public"], SALARIES & (dit["compte"] | dit["public"])))
    ko = {noms[m] for m, w in d["sans"].items() if w == "independants"}
    if ko != INDEPENDANTS or any((d["hors_champ"].get(m, {}).get("compte") or {"part": 0})["part"] >= 0.75 and len([1 for w in d["metiers"].values() if w == v]) > 2 for m, v in d["metiers"].items() if v):
        bad.append(("mostly on their own account", ko ^ INDEPENDANTS))
    return bad


def sans_accent(t: str) -> str:
    t = "".join(c for c in unicodedata.normalize("NFD", t.lower().replace("œ", "oe")) if unicodedata.category(c) != "Mn")
    return " ".join(re.findall(r"[a-z0-9]+", t))


def mots(t: str) -> str:
    """The words of a title without its linking words: « ingénieur en génie climatique » is « Ingénieur du génie climatique »."""
    return " ".join(w for w in sans_accent(t).split() if w not in ("de", "du", "des", "d", "en", "la", "le", "l", "les", "a", "au", "aux", "et"))


def formes(titre: str) -> set[str]:
    """« infirmier/ère » -> its masculine form; « chirurgien/ne-dentiste » -> « chirurgien dentiste »."""
    return {mots(re.sub(r"\s*/\s*[^\s/-]+", "", re.sub(r"\s*\(.*?\)", "", titre)))}


def familles() -> list[dict]:
    with open(FAMILLES, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def em9(rows: list[dict]) -> tuple[list, str]:
    with zipfile.ZipFile(PACK) as z:
        ix: dict = {}
        for r in csv.DictReader(io.StringIO(z.read(next(x for x in z.namelist() if x.endswith("lift/intitules_insee.csv"))).decode("utf-8"))):
            if r["statut"] != "public":
                for t in (r["libelle"], r["libelle_f"]):
                    ix.setdefault(mots(t), set()).update(r["pcs"].split("|"))
    lus, bad = 0, []
    for r in rows:
        dits = set().union(*(ix.get(f, set()) for f in formes(r["metier"])))
        if r["decision"] == "retenu" and dits:
            lus += 1
            if not set(r["pcs"].split()) <= dits and r["metier"] not in INDEX:
                bad.append((r["metier"], r["pcs"], sorted(dits)))
    if lus < 100:
        bad.append(("too few titles read", lus))
    noms = {r["metier"]: r["decision"] for r in rows}
    return bad + [("an exception without its job", n) for n in INDEX if noms.get(n) != "retenu"], f"{lus} titles"


def em2(rows: list[dict], lu) -> list:
    bad, vus = [], set()
    for r in rows:
        codes = r["pcs"].split()
        if r["met_id"] in vus or r["decision"] not in DECISIONS or (r["decision"] == "retenu") != bool(codes) or len(codes) > 3 or len(codes) != len(set(codes)):
            bad.append(("row", r))
        vus.add(r["met_id"])
        if any(c not in lu[1] and not re.fullmatch(r"\d{3}[A-Z]", c) for c in codes):
            bad.append(("unknown profession", r))
        if FAUTES.get(r["metier"]) in codes:
            bad.append(("an old fault is back", r))
        if r["metier"] in REFUS and codes:
            bad.append(("refused by the second reading", r))
    noms = {r["metier"] for r in rows}
    bad += [("a job of the known faults is gone", n) for n in [*FAUTES, *REFUS] if n not in noms]
    lus = {r["metier"].strip(): r["pcs"] for r in rows}
    bad += [("a well-known job", n, lus.get(n), w) for n, w in CONNUS.items() if lus.get(n) != w]
    vu = hashlib.sha256("".join(f"{a}:{b}\n" for a, b in sorted((r["met_id"], r["pcs"]) for r in rows if r["decision"] == "retenu")).encode()).hexdigest()
    if vu != EMPREINTE:
        bad.append(("the reviewed pairs changed: read the change, then write the new digest in EMPREINTE", vu))
    ok = sum(r["decision"] == "retenu" for r in rows)
    if len(rows) < 1100 or not 400 <= ok <= 900:
        bad.append(("coverage", len(rows), ok))
    return bad


def em8() -> list:
    """The base of the comparison, measured on the source's own raw counts."""
    with zipfile.ZipFile(PACK) as z:
        def series(end):
            out: dict = {}
            for r in csv.DictReader(io.StringIO(z.read(next(x for x in z.namelist() if x.endswith(end))).decode("utf-8"))):
                if r["embauches_cdi"]:
                    out.setdefault((r["definition"], r["groupe"], r["age"], r["sexe"]), {})[r["mois"]] = float(r["embauches_cdi"])
            return out
        brut, lisse = series("lift/embauches_effectifs.csv"), series("lift/embauches_tendances.csv")

    def moy(s, a, b, plus=0):
        v = [plus + y for m, y in s.items() if a <= m <= b]
        return sum(v) / len(v)
    ec: dict = {n: [] for n in (3, 6, 9, 12)}
    for k in sorted(set(brut) & set(lisse)):
        if len(brut[k]) < 80 or len(lisse[k]) < 80:
            continue
        vrai = moy(brut[k], "2025-04", "2026-03") / moy(brut[k], "2019-01", "2019-12")
        r = moy(lisse[k], "2025-04", "2026-03", 1)
        for n in ec:
            ec[n].append(r / moy(lisse[k], "2019-01", f"2019-{n:02d}", 1) - vrai)
    m = {n: round(100 * sum(v) / len(v), 1) for n, v in ec.items()}
    if len(ec[9]) < 100 or m != {3: -5.6, 6: -2.6, 9: 0.4, 12: 3.5} or max(map(abs, ec[9])) > 0.02 or max(ec[3]) >= 0:
        return [("base", len(ec[9]), m, max(ec[3]))]
    return []


JS = ("esc", "robNum", "ROB_MOIS", "robMois", "EMB_MOTS", "embMot", "EMB_LUES", "EMB_SANS", "EMB_METHODE", "embCinq", "embSigne", "embEcart", "embFourchette", "embDepuis", "embHors", "robEmbauches", "ESTIM_DEF", "estimTag")


def rendu(js: str, cases: list) -> list[str]:
    return node(js, JS, f"{json.dumps(cases)}.map((x) => robEmbauches(x))")


def pro(bas: float, haut: float, **k) -> dict:
    return {"pcs": "1", "libelle": "Boulangers", "palier": mot(bas, haut), "jeunes": {"bas": bas, "haut": haut, "reference": -0.31}, "depuis": None,
            "age_30_49": None, "petite": False, "chute": True, **k}


def fait(pros: list, **k) -> dict:
    return {"base": "2019", "reference": "2022-11", "debut": "2025-04", "mois": "2026-03", "livraison": "2026-11-24", "periode": "2023-2025", "sans": None, "generale": True,
            "palier": ensemble([(p["jeunes"]["bas"], p["jeunes"]["haut"]) for p in pros]) if pros else None, "compte": None, "public": None, "professions": pros, **k}


def signe(n: int) -> str:
    return "0 %" if n == 0 else f"{chr(43) if n > 0 else chr(0x2212)}{abs(n)} %"


def ecart(bas: float, haut: float) -> str:
    """What the page must print, end nearest to zero first when both are falls."""
    a, b = cinq(bas), cinq(haut)
    if a == b:
        return "à peu près autant qu'en 2019" if a == 0 else f"environ {signe(a)} par rapport à 2019"
    if b <= 0:
        a, b = b, a
    return f"entre {signe(a)} et {signe(b)} par rapport à 2019"


def em3(js: str, emb) -> list:
    bad = []
    grille = [i / 40 for i in range(-28, 37)]
    bad += [("word", x, y, emb.mot(x, y)) for x in grille for y in grille if x <= y and cinq(y) - cinq(x) <= 20 and emb.mot(x, y) != mot(x, y)]
    bad += [("rounded", x) for x in [i / 1000 for i in range(-700, 900)] if emb.arrondi(x) != cinq(x)]
    g2 = [(x / 40, (x + w) / 40) for x in range(-24, 25, 2) for w in (0, 2, 6)]
    bad += [("one word for two", x, y, emb.commun([list(x), list(y)])) for x in g2 for y in g2 if emb.commun([list(x), list(y)]) != ensemble([x, y])]
    for b, c, r, w in ((c - 0.05, c, r, w) for c, r, w in ((0.0, -0.3, "baisse"), (0.0, -0.07, None), (0.5, 0.0, "stable"), (0.5, 0.2, "hausse"), (-0.4, -0.31, None), (0.5, -0.15, "baisse"), (0.5, -0.1, "stable"), (0.5, 0.1, "stable"), (0.09, 0.0, None), (-0.18, -0.27, None), (-0.18, -0.3, "baisse"))):
        if emb.depuis(b, c, r) != w:
            bad.append(("since November 2022", b, c, r, emb.depuis(b, c, r)))
    paires = [(-0.55, -0.45), (-0.4, -0.27), (-0.30, -0.30), (-0.27, -0.13), (-0.25, -0.05), (-0.3, -0.1), (-0.124, -0.10), (-0.10, 0.10), (0.0, 0.0), (0.02, 0.02), (0.05, 0.2), (0.15, 0.25), (0.2, 0.4), (0.3, 0.5)]
    dent = {"famille": "Dentistes", "part": 0.73}
    cas = [fait([pro(*x)]) for x in paires]
    k = len(cas)
    cas += [fait([pro(0.5, 0.5, depuis="baisse"), pro(-0.4, -0.4, libelle="Maçons")]),
            fait([pro(0.5, 0.5, depuis="baisse"), pro(0.4, 0.45, libelle="Maçons", depuis="baisse")]),
            None,
            fait([pro(-0.05, 0.0), pro(-0.15, -0.1, libelle="Maçons")]),
            fait([pro(0.2, 0.25, libelle='<img src=x onerror=1>', petite=True, age_30_49="autant_moins", depuis="stable", chute=False)], compte=dent, public={"famille": "<b>Aide</b>", "part": 0.524}),
            fait([pro(0.5, 0.5, depuis="baisse", libelle="Chirurgiens dentistes (libéraux ou salariés)")]),
            fait([pro(0.5, 0.5, depuis="hausse")]),
            fait([pro(0.0, 0.05, depuis="stable")]),
            fait([pro(0.2, 0.2, depuis="stable"), pro(0.25, 0.25, libelle="Maçons", depuis="baisse")], compte=dent, public={"famille": "Dentistes", "part": 0.4}),
            fait([pro(0.2, 0.2)], compte=dent), fait([pro(0.2, 0.2)], public={"famille": "Aides", "part": 0.4}),
            fait([pro(0.2, 0.2, age_30_49="moins", jeunes={"bas": 0.2, "haut": 0.2, "reference": 0.0})])]
    raisons = [*sorted(RAISONS), "covid", None, "<b>x</b>"]
    cas += [fait([], sans=r) for r in raisons]
    out = rendu(js, cas)
    txt = [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", re.sub(r"<button.*?</button>", "", h)).replace("\u00a0", " ")).strip() for h in out]
    for x, t, h in zip(paires, txt, out):
        e = ecart(*x)
        if f"(21-29 ans) : {dit(mot(*x))}." not in t or f"Profession la plus proche dans la liste de l'Insee : « Boulangers ». {e[0].upper() + e[1:]}, environ −30 % par rapport à novembre 2022." not in t:
            bad.append(("sentence", x, t[:300]))
        if any(w not in t for w in ("estimation", "Seul le secteur privé est compté, hors agriculture, intérim et particuliers employeurs.", "Les embauches de jeunes", "Nous comparons les douze mois jusqu'à mars 2026 à l'année 2019.",
                                    "Une profession de l'Insee peut regrouper plusieurs métiers.", "données de la Dares, tendances calculées par le LIFT (HEC Paris)",
                                    "n'entre pas dans le score", "ni une prévision, ni un effet prouvé de l'IA")) or "#/info/robustesse-technique/embauches" not in h:
            bad.append(("scope", x, t[:600]))
        if ("Nous donnons deux chiffres, « entre… et… », car ces données sont lissées : la chute de 2020, due au Covid, y déborde sur la fin de 2019." in t) != (cinq(x[0]) != cinq(x[1])) or "Fin 2022" in t or "leur compte" in t \
                or "seulement" in t or "ne sont pas comptées" in t or "ne veut pas dire moins d'emplois" not in t:
            bad.append(("range explained, or a warning out of place", x, t[-400:]))
    d2, m2, nul, d0, dur, lib, monte, plat, mele, compte, public, trente, *sans = txt[k:]
    if "Chez les 30-49 ans : moins qu'en 2019. " not in trente or "ne veut pas dire moins d'emplois" not in trente:
        bad.append(("a fall of the 30-49 without its caution", trente))
    plupart = "Ces embauches ont baissé dans la plupart des professions depuis fin 2022."
    seul = rendu(js, [fait([pro(-0.3, -0.3)]), fait([pro(-0.3, -0.3)], generale=False), fait([pro(0.5, 0.5, jeunes={"bas": 0.5, "haut": 0.5, "reference": -0.12})]), fait([pro(0.5, 0.5, jeunes={"bas": 0.5, "haut": 0.5, "reference": -0.13})])])
    if [h.count(plupart) for h in seul] != [1, 0, 0, 1]:
        bad.append(("most professions fell: said beside a fall only, and only when it is true", [h.count(plupart) for h in seul]))
    bad += [("long sentence", p) for t in txt for p in re.split(r"[.!?] ", t) if len(p.split()) > 30]
    if "ce métier correspond à deux professions de l'Insee, dont les chiffres diffèrent" not in d2 or "« Boulangers » : nettement plus qu'en 2019" not in d2 \
            or "« Maçons » : nettement moins qu'en 2019" not in d2 or "Fin 2022" in d2:
        bad.append(("two professions", d2))
    if ": nettement plus qu'en 2019." not in m2 or m2.count("nettement plus") != 1 or "Fin 2022, ces embauches étaient plus hautes qu'en 2019. Depuis, elles ont baissé." not in m2 \
            or m2.count("par rapport à novembre 2022") != 2 or "Professions les plus proches dans la liste de l'Insee :« Boulangers »" not in m2:
        bad.append(("two professions, one word", m2))
    if ": à peu près autant qu'en 2019, ou moins." not in d0 or "diffèrent" in d0 or d0.count(", ou moins") != 1:
        bad.append(("ranges that follow one another", d0))
    if nul != "" or any(not t.startswith("Embauches de jeunes : ") or "%" in t or "<" in t or not t.endswith("Notre méthode") for t in sans) or len(set(sans[:len(RAISONS) + 1])) != len(RAISONS) + 1 \
            or sans[-1] != sans[-2] or sans[-1] != sans[raisons.index("profession")] or "pas de chiffre sûr" not in sans[-1] or sum("Dares" in t for t in sans) != 5:
        bad.append(("no figure", nul, sans))
    if "<img" in out[k + 4] or "&lt;img" not in out[k + 4] or "<b>Aide" in out[k + 4] or "Cette profession compte peu de jeunes salariés : le chiffre est fragile." not in dur \
            or "Chez les 30-49 ans : à peu près autant qu'en 2019, ou moins." not in dur or "Depuis, elles sont restées à peu près au même niveau." not in dur \
            or "(21-29 ans), salariés du privé seulement : plus qu'en 2019" not in dur \
            or "Ici, les indépendants ne sont pas comptés. Dans la famille de métiers « Dentistes », environ 73 % travaillent à leur compte (Dares, 2023-2025)." not in dur \
            or "Les embauches de l'État, des collectivités (mairies, départements, régions) et des hôpitaux publics ne sont pas comptées. Ces employeurs publics ont environ 52 % des salariés de la famille de métiers « &lt;b&gt;Aide&lt;/b&gt; » (Dares, 2023-2025)." not in dur \
            or "le résultat change selon les mois de 2019 que l'on compte" not in dur or "Covid" in dur or "novembre 2022" in dur:
        bad.append(("hostile, warnings", dur[:900]))
    if "Depuis, elles ont baissé d'environ 30 %." not in lib or "novembre 2022" in lib or "Ici, les indépendants ne sont pas comptés." not in lib or "moins d'emplois" not in lib or "à leur compte" in lib:
        bad.append(("said once", lib))
    if "Depuis, elles ont encore monté d'environ 30 %." not in monte or "Fin 2022" in plat or "novembre 2022" not in plat:
        bad.append(("after 2022", monte, plat))
    if "(21-29 ans), salariés du privé seulement : plus qu'en 2019." not in mele or "Fin 2022" in mele \
            or "Dans la famille de métiers « Dentistes », environ 73 % travaillent à leur compte. Parmi les salariés, environ 40 % travaillent pour l'État, une collectivité ou un hôpital public (Dares, 2023-2025). Ni les uns ni les autres ne sont comptés ici." not in mele \
            or mele.count("Dentistes") != 1 or "(21-29 ans), salariés seulement :" not in compte or "(21-29 ans), dans le privé seulement :" not in public:
        bad.append(("who is left out, in the first line", mele, compte[:120], public[:120]))
    if any(re.search(r"chance|assur|garanti|débouché", t) for t in txt):
        bad.append("a promise")
    if "robEmbauches(r.embauches)" not in js or not re.search(r"\$\{esco\}\$\{embP\}</details>", js) or re.search(r"\bl\.embauches|jeunes_min", js):
        bad.append("the card does not read the reviewed figure only")
    methode = (ROOT / "suptracker" / "methode_robustesse.py").read_text(encoding="utf-8")
    if not re.search(r'code === "embauches"\) \{[^}]*getElementById\("embauches-jeunes"\);\s*if \(h\) \{ h\.dataset\.arrivee = "1"; h\.scrollIntoView\(\); \}', js) or 'const target = $view.querySelector("[data-arrivee]") || h' not in js or '<h2 id="embauches-jeunes">' not in methode:
        bad.append("the link to the method does not reach its section")
    sec = methode[methode.index('<h2 id="embauches-jeunes">'):]
    sec = " ".join(re.sub(r"<[^>]+>", " ", sec[:sec.index("{formule_html()}")]).split())
    bad += [("the method, a long sentence", p) for p in re.split(r"[.!?] ", sec) if len(p.split()) > 30]
    bad += [("the method lacks", w) for w in ("6, 9 ou 12 premiers mois", "Lisser, c'est", "ne mesure pas toutes les incertitudes", "2 points d'écart au plus", "surtout à son compte", "mois de référence choisi par le LIFT", "portraits", "au moins un quart de la famille de métiers", "10 % d'écart au plus", "30 % d'écart ou plus", "Sous 3 000 salariés", "celle des juristes compte aussi les avocats", "au moins 15 % dans la plupart des professions", "ne publie pas de chiffre propre au métier") if w not in sec]
    return bad


def em11(js: str, emb) -> tuple[list, str]:
    """Every job page as it is printed: said once, true to its own data, readable."""
    d, bad = json.loads(SORTIE.read_text(encoding="utf-8")), []
    ids = [m for m, v in d["metiers"].items() if v]
    faits = [emb.for_metier(m) for m in ids]
    for m, e, h in zip(ids, faits, rendu(js, faits)):
        t = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"<button.*?</button>", "", h))).replace("\u00a0", " ")).strip()
        hors = d["hors_champ"].get(m, {})
        tete = t[:t.index("qu'en 2019")] if e["palier"] else t[:140]
        if ("salariés" in tete) != ("compte" in hors) or ("privé" in tete) != ("public" in hors):
            bad.append((m, "the first line does not say who is counted", tete))
        if any(t.count(f"« {f} »") != 1 for f in {x["famille"] for x in hors.values()} - {p["libelle"] for p in e["professions"]}):
            bad.append((m, "a family said twice", t[:600]))
        if len(e["professions"]) == 1 and ("Fin 2022" in t) == ("par rapport à novembre 2022" in t or "qu'en novembre 2022" in t):
            bad.append((m, "November 2022 said twice, or never", t[:600]))
        bad += [(m, "long sentence", p) for p in re.split(r"[.!?] ", re.sub(r"« [^»]* »", "x", t)) if len(p.split()) > 30]
        # what the sentences say together: a fall printed anywhere has its caution, and « Fin 2022 » agrees with every figure of the page
        baisses = [int(x) for x in re.findall(r"environ −(\d+) % par rapport à novembre 2022", t)] + [int(x) for x in re.findall(r"ont baissé d'environ (\d+) %", t)]
        if ("ne veut pas dire moins d'emplois" in t) != ("moins" in t.split("Nous comparons")[0] or any(x >= 15 for x in baisses)
                                                         or any("moins" in MOTS[p["palier"]] for p in e["professions"])):
            bad.append((m, "a fall without its caution, or the reverse", t[:600]))
        if ("dans la plupart des professions depuis fin 2022" in t) != any(x >= 15 for x in baisses):
            bad.append((m, "most professions fell, away from a fall or missing", t[:600]))
        if "Fin 2022, ces embauches étaient plus hautes" in t and any(cinq(p["jeunes"]["bas"]) <= cinq(p["jeunes"]["reference"]) for p in e["professions"]):
            bad.append((m, "end of 2022 above 2019, against the printed figures", t[:600]))
        if len(e["professions"]) > 1 and "Depuis, elles ont baissé" in t and len([x for x in baisses if x >= 15]) != len(e["professions"]):
            bad.append((m, "a sentence against its figures", t[:600]))
        if re.search(r"undefined|null|NaN|\bmairies\)? emploient|Beaucoup", t):
            bad.append((m, "a raw value", t[:300]))
    return bad, f"{len(ids)} pages read"


def em4(rob_src: str, emb_src: str) -> list:
    """for_metier on a crafted store: the stored trend is dropped, the reviewed one put in; served rows follow the file."""
    import duckdb
    rob, emb, bad = module(rob_src, "robustesse"), module(emb_src, "embauches"), []
    d = json.loads(SORTIE.read_text(encoding="utf-8"))
    con = duckdb.connect()
    con.execute("CREATE SCHEMA core")
    con.execute("CREATE TABLE core.r35_metier (met_id VARCHAR, data VARCHAR)")
    vieux = {"lift": {"rang_oit": 0.5, "fiches": [], "mois": "2026-03", "reference": "2022-11", "livraison": "x", "jeunes_min": -0.1, "jeunes_max": -0.1,
                      "embauches": [{"pcs": "631A", "libelle": "Jardiniers", "jeunes": -0.1}]}, "sources": []}
    avec = next(m for m, v in d["metiers"].items() if v)
    con.executemany("INSERT INTO core.r35_metier VALUES (?, ?)", [(avec, json.dumps(vieux)), ("X", json.dumps({"lift": None, "sources": []}))])
    rob._src = lambda c: (con, "core.")
    rob.echelles = lambda c: {}
    a, x = rob.for_metier(con, avec), rob.for_metier(con, "X")
    if "Jardiniers" in json.dumps(a) or "jeunes_min" in json.dumps(a) or a["lift"].get("rang_oit") != 0.5 or [p["pcs"] for p in a["embauches"]["professions"]] != d["metiers"][avec]:
        bad.append(("served", str(a)[:300]))
    arch = next(r["met_id"] for r in table() if r["metier"] == "architecte")
    con.execute("INSERT INTO core.r35_metier VALUES (?, ?)", [arch, json.dumps(vieux)])
    if [y["id"] for y in rob.for_metier(con, arch)["sources_detail"]] != ["lift", "portraits"]:
        bad.append("the source of the Dares shares is not listed")
    if "lift" not in [y["id"] for y in a["sources_detail"]] or x["sources_detail"]:
        bad.append(("the source of the figure is not listed", a["sources_detail"], x["sources_detail"]))
    if x["embauches"] is not None or x["lift"] is not None:
        bad.append(("a job the table does not know", x))
    for m, v in d["metiers"].items():
        g = emb.for_metier(m)
        if g["generale"] is not (d["ensemble"]["baisses"] / d["ensemble"]["professions"] > 0.5):
            bad.append((m, "most professions", g["generale"]))
        if (g["sans"] in emb.SANS) == bool(v) or {w: g[w] for w in ("compte", "public") if g[w]} != d["hors_champ"].get(m, {}) \
                or g["palier"] != (ensemble([d["professions"][p]["jeunes"][:2] for p in v]) if v else None):
            bad.append((m, "reason", g["sans"]))
        for p, q in zip(v, g["professions"], strict=True):
            o = d["professions"][p]
            if q["palier"] != mot(*o["jeunes"][:2]) or q["age_30_49"] != (mot(*o["age_30_49"]) if "age_30_49" in o else None) or q["libelle"] != o["libelle"] or q["petite"] != (o["moins_30"] is not None and o["moins_30"] < 3_000) \
                    or q["chute"] != o["chute"] or q["jeunes"] != dict(zip(("bas", "haut", "reference"), (o["jeunes"][0], o["jeunes"][1], o["jeunes"][3]))):
                bad.append((m, q))
    return bad


def em5(db: Path) -> tuple[list, str]:
    import duckdb
    con = duckdb.connect(str(db), read_only=True)
    jobs = dict(con.execute("SELECT met_id, nom FROM core.onisep_metier").fetchall())
    con.close()
    t = {r["met_id"]: r["metier"] for r in table()}
    bad = [("no row", m, n) for m, n in jobs.items() if m not in t] + [("name", m, t[m], n) for m, n in jobs.items() if m in t and t[m] != n.strip()]
    return bad, f"{len(jobs)} jobs"


MPY = [("gen", "the last month alone", "    return sorted(mois)[-12:]", "    return sorted(mois)[-1:] * 12"),
       ("gen", "2018 for 2019", 'BASE = "2019"', 'BASE = "2020"'),
       ("gen", "a short mean kept", "            if any(m not in s for m in derniers + annee):\n                continue", "            s = {**{m: 0.0 for m in derniers + annee}, **s}"),
       ("gen", "ages swapped", '"21-29": "jeunes", "30-49": "age_30_49"', '"30-49": "jeunes", "21-29": "age_30_49"'),
       ("gen", "a refused job keeps its profession", '([], raison(r["motif"]))', '(["631A"], "")'),
       ("gen", "the first months dropped from the range", "FENETRES = (6, 9, 12) ", "FENETRES = (9, 12) "),
       ("gen", "the end of 2019 dropped from the range", "FENETRES = (6, 9, 12) ", "FENETRES = (6, 9) "),
       ("gen", "the range turned round", "return min(v.values()), max(v.values())", "return max(v.values()), min(v.values())"),
       ("gen", "a year that halves kept as a base", "if instable(s, recent):", "if False:"),
       ("gen", "the first months not asked", "for n in (TEMOIN, *FENETRES)]", "for n in FENETRES]"),
       ("gen", "the Covid blamed for a rise", 's[f"{BASE}-12"] < s[f"{BASE}-06"]', "True"),
       ("gen", "half of the self-employed unsaid", "PART = 0.25 ", "PART = 0.50 "),
       ("gen", "the old shares of the Dares", 'PERIODE = "2023-2025"', 'PERIODE = "2003-2005"'),
       ("gen", "the profession before the job", "cles = [m] if m in liens else", "cles = [] if m in liens else"),
       ("gen", "half a job shown", "v if v and all(p in professions for p in v) else []", "[p for p in v if p in professions]"),
       ("gen", "a wrong reason", 'manque[p] = "covid"', 'manque[p] = "serie"'),
       ("emb", "« autant » up to 20 %", "AUTANT, NET = 10, 30", "AUTANT, NET = 20, 30"),
       ("emb", "« nettement » from 40 %", "AUTANT, NET = 10, 30", "AUTANT, NET = 10, 40"),
       ("emb", "the word of the exact figure", "n = abs(arrondi(x))", "n = abs(x) * 100"),
       ("emb", "the strongest end makes the word", "a, b = PALIERS.index(palier(bas)), PALIERS.index(palier(haut))", "a = b = PALIERS.index(palier(bas))"),
       ("emb", "« autant » for « autant ou moins »", 'return "autant_moins"', 'return "autant"'),
       ("emb", "« moins » when one end is « autant »", "    if b == 2:\n", "    if b == 2 and a == 1:\n"),
       ("emb", "one word for ranges far apart", "        if b > haut + 5:\n            return None\n", ""),
       ("emb", "one word for a very wide range", "if haut - x[0][0] <= LARGE else None", "if True else None"),
       ("emb", "the reason unsaid", 'd["sans"].get(met_id)', "None"),
       ("gen", "a tenth counted as a fall", "x <= BAISSE", "x <= -0.05"), ("gen", "the served professions only", "for s in toutes.values() if", "for s in list(toutes.values())[:100] if"),
       ("emb", "most, for a tenth of the professions", "2 * d[\"ensemble\"][\"baisses\"]", "0 * d[\"ensemble\"][\"baisses\"]"),
       ("emb", "the sign of the word", '"plus" if x > 0 else "moins"', '"plus" if x < 0 else "moins"'),
       ("emb", "a fall since 2022 called stable", '"baisse" if n < -AUTANT', '"baisse" if n < -99'),
       ("emb", "a tenth called a fall", '"baisse" if n < -AUTANT', '"baisse" if n <= -AUTANT'),
       ("emb", "« fin 2022 » for every profession", "    if 1 + centre < 1.1 * (1 + reference):\n        return None\n", ""),
       ("emb", "« fin 2022 » against the printed figures", "    if arrondi(bas) <= arrondi(reference):\n        return None\n", ""),
       ("emb", "a small profession unsaid", 'x["moins_30"] < PETITE', "False"),
       ("emb", "public employers unsaid", '"public": hors.get("public")', '"public": None'),
       ("emb", "the self-employed unsaid", '"compte": hors.get("compte")', '"compte": None'),
       ("emb", "the two ends swapped", '{"bas": bas, "haut": haut,', '{"bas": haut, "haut": bas,'),
       ("rob", "the old trend served", 'if k not in ("embauches", "jeunes_min", "jeunes_max")', "if True"),
       ("rob", "the source of the shares unlisted", '(out["embauches"]["compte"] or out["embauches"]["public"])', "False"),
       ("rob", "the source unlisted", '"lift" not in out.get("sources", [])', "False"),
       ("rob", "the reviewed figure not served", 'out["embauches"] = embauches.for_metier(met_id)', 'out["embauches"] = None')]
MJS = [("most professions, beside a rise", "e.generale && pros.some((p) => embCinq(p.jeunes.reference) <= -15)", "e.generale"), ("most professions, always", "e.generale && pros", "pros"),
       ("the complement far from its word", "` qu'en ${an}${fin}`", "`${fin} qu'en ${an}`"), ("a word of the wrong side", 'nettement_moins: "nettement moins"', 'nettement_moins: "nettement plus"'),
       ("the sign lost", '${n > 0 ? "+" : "\\u2212"}${Math.abs(n)}', '${Math.abs(n)}'),
       ("exact figures", "Math.round(Math.abs(x) * 20) * 5", "Math.round(Math.abs(x) * 100)"),
       ("one end of the range printed", "return b === h ? embEcart(j.bas, an)", "return true ? embEcart(j.bas, an)"),
       ("the range unexplained", "embCinq(p.jeunes.bas) !== embCinq(p.jeunes.haut)", "false"),
       ("the Covid blamed for every range", "large.every((p) => p.chute)", "true"),
       ("profession unescaped", "«\\u00a0${esc(p.libelle)}\\u00a0»", "«\\u00a0${p.libelle}\\u00a0»"),
       ("family unescaped", "«\\u00a0${esc(x.famille)}\\u00a0»", "«\\u00a0${x.famille}\\u00a0»"),
       ("no estimate label", 'dont les chiffres diffèrent`}. ${estimTag("", false, true)}', "dont les chiffres diffèrent`}."),
       ("the scope dropped", "Seul le secteur privé est compté, hors agriculture, intérim et particuliers employeurs", "Seul le secteur privé est compté"),
       ("« not in the score » dropped", " Ce chiffre n'entre pas dans le score. Ce n'est ni", " Ce n'est ni"),
       ("November 2022 dropped", "embEcart(p.jeunes.reference, robMois(e.reference))]", '""]'),
       ("November 2022 said twice", 'n === 1 && dep ? "" : embEcart', "embEcart"),
       ("the first line silent on the self-employed", ': e.compte ? ", salariés seulement"', ': e.compte ? ""'), ("the first line silent on both", 'e.compte && e.public ? ", salariés du privé seulement"', 'e.compte && e.public ? ""'),
       ("two shares, the family said twice", "e.compte.famille === e.public.famille", "false"), ("the caution for a fall since 2022 lost", ' || p.depuis === "baisse" || embCinq(p.jeunes.reference) <= -15', ""), ("the caution for a fall of the 30-49 lost", ' || /moins/.test(p.age_30_49 || "")', ""),
       ("few young people, for few young employees", "Cette profession compte peu de jeunes salariés", "Peu de jeunes travaillent dans cette profession"),
       ("the first « fin 2022 » for every profession", "!d || pros.some((p) => p.depuis !== d)", "!d"),
       ("« fin 2022 » beside « autant »", 'd === "stable" && /^autant/', "false && /^autant/"),
       ("the first word for every profession", "e.palier ? `<strong>${mot(e.palier)}</strong>`", "true ? `<strong>${mot(pros[0].palier)}</strong>`"),
       ("the self-employed unsaid on the page", "if (e.compte) out", "if (false) out"),
       ("the salaried unsaid", "/ind[ée]pendant|lib[ée]ra/i", "/zzz/"),
       ("public hiring unsaid", "if (e.public) out", "if (false) out"),
       ("« dans le privé » unsaid on the page", 'e.public ? ", dans', 'false ? ", dans'),
       ("fewer jobs suggested", " Moins d'embauches ne veut pas dire moins d'emplois.", ""),
       ("the link to the top of the method", 'getElementById("embauches-jeunes")', 'getElementById("x")'),
       ("the focus lost", 'if (h) { h.dataset.arrivee = "1"; h.scrollIntoView(); }', "if (h) { h.scrollIntoView(); }"),
       ("one reason for every job", "EMB_SANS[e.sans] || EMB_SANS.profession", "EMB_SANS.profession"),
       ("an unknown reason printed", "EMB_SANS[e.sans] || EMB_SANS.profession", "EMB_SANS[e.sans] || e.sans"),
       ("fragile unsaid", "le chiffre est fragile", "voilà"),
       ("the card without the fact", "${esco}${embP}</details>", "${esco}</details>")]


def em7(js: str, src: dict, lu) -> list:
    bad = []
    for f, name, a, b in MPY:
        if src[f].count(a) != 1:
            bad.append((name, f"anchor ×{src[f].count(a)}"))
            continue
        try:
            m = src[f].replace(a, b)
            g = module(m, "gen", False) if f == "gen" else None
            pris = bool(em1(g, lu)) or bool(em10(g.calcule(), familles())) if f == "gen" else bool(em4(m, src["emb"])) if f == "rob" else bool(em3(js, module(m, "embauches"))) or bool(em4(src["rob"], m))
        except Exception:  # noqa: BLE001 - a crash is a catch
            pris = True
        if not pris:
            bad.append((name, "missed"))
    emb = module(src["emb"], "embauches")
    for name, a, b in MJS:
        if js.count(a) != 1:
            bad.append((name, f"anchor ×{js.count(a)}"))
            continue
        try:
            pris = bool(em3(js.replace(a, b), emb))
        except Exception:  # noqa: BLE001
            pris = True
        if not pris:
            bad.append((name, "missed"))
    rows = table()
    k = next(i for i, r in enumerate(rows) if r["metier"] == "architecte")
    for name, new in (("the architect a gardener again", {"decision": "retenu", "pcs": "631A"}), ("a refused job with a profession", {"decision": "sans_chiffre", "pcs": "382B"}),
                      ("an unknown decision", {"decision": "peut-être"})):
        if not em2(rows[:k] + [{**rows[k], **new}] + rows[k + 1:], lu):
            bad.append((name, "missed"))
    b = next(i for i, r in enumerate(rows) if r["metier"] == "infirmier/ère")
    if not em9(rows[:b] + [{**rows[b], "pcs": "632F"}] + rows[b + 1:])[0]:
        bad.append(("the nurse a plumber", "missed"))
    for metier, code in (("architecte", "382A"), ("chef/fe de rang", "561D"), ("juriste d'entreprise", "632F")):     # the first and the last escape Insee's index
        i = next(i for i, r in enumerate(rows) if r["metier"] == metier)
        if not em2(rows[:i] + [{**rows[i], "pcs": code}] + rows[i + 1:], lu):
            bad.append((f"{metier} read as {code}", "missed"))
    d, liens = json.loads(SORTIE.read_text(encoding="utf-8")), familles()
    for name, new in (("a family of another job", [{**r, "fap": "S0X41"} if r["cle"] == "562B" else r for r in liens]), ("a profession never looked at", [r for r in liens if r["cle"] != "372E"]),
                      ("a silent row", [{**r, "motif": ""} if r["cle"] == "372E" else r for r in liens])):
        if not em10(d, new):
            bad.append((name, "missed"))
    if not em2(rows + [rows[0]], lu):
        bad.append(("a job twice", "missed"))
    return bad


def check(nom: str):
    """The name of a browser check beside its body: browser_nightly.py and red team BN1 read it."""
    def pose(f):
        f.nom = nom
        return f
    return pose


BROWSER = r"""
const { chromium } = require('playwright');
(async () => {
  const [base, ids] = [process.argv[2], JSON.parse(process.argv[3])]; const b = await chromium.launch(); const out = [];
  for (const [w, h, dark] of [[390, 844, false], [390, 844, true], [1280, 900, false]]) for (const id of ids) {
    const c = await b.newContext({ viewport: { width: w, height: h }, colorScheme: dark ? 'dark' : 'light' }); const p = await c.newPage(); const err = [];
    p.on('pageerror', (e) => err.push(e.message));
    await p.goto(`${base}/#/metiers/${id}`); await p.waitForSelector('#robustesse', { state: 'attached', timeout: 20000 });
    const lien = await p.evaluate(() => (document.querySelector('#robustesse a[href="#/info/robustesse-technique/embauches"]') || {}).href || '');
    await p.click('.sum-rob'); await p.waitForTimeout(150);
    const t = await p.evaluate((large) => { document.querySelectorAll('details').forEach((d) => { d.open = true; }); const r = document.querySelector('#robustesse'), e = [...r.querySelectorAll('p')].find((x) => /^Embauches de jeunes/.test(x.textContent)); if (large) e.style.width = '1400px'; return { txt: r.textContent, haut: e.getBoundingClientRect().height, over: document.documentElement.scrollWidth - innerWidth }; }, process.argv[5] === 'large');
    if (process.argv[4]) { await p.evaluate(() => { const e = [...document.querySelectorAll('#robustesse p')].find((x) => /Embauches de jeunes/.test(x.textContent)); if (e) e.scrollIntoView({ block: 'center' }); }); await p.screenshot({ path: `${process.argv[4]}/${id}-${w}-${dark ? 'sombre' : 'clair'}.png` }); }
    let vise = '';
    if (id === ids[0]) { await p.evaluate(() => document.querySelectorAll('details').forEach((d) => { d.open = false; })); await p.focus('.sum-rob'); await p.keyboard.press('Enter'); await p.waitForTimeout(400); await p.locator('#robustesse summary', { hasText: 'Détail du calcul' }).focus(); await p.keyboard.press('Enter'); for (let i = 0; i < 40 && !(await p.evaluate(() => /robustesse-technique\/embauches/.test(document.activeElement.getAttribute('href') || ''))); i++) await p.keyboard.press('Tab'); await p.keyboard.press('Enter'); await p.waitForFunction(() => document.activeElement && document.activeElement.id === 'embauches-jeunes', null, { timeout: 20000 }).catch(() => {}); vise = await p.evaluate(() => { const r = document.activeElement.getBoundingClientRect(); return `${document.activeElement.id} ${r.top >= -5 && r.top < innerHeight}`; }); }
    out.push({ id, w, dark, err, lien, vise, ...t }); await c.close(); }
  await b.close(); console.log(JSON.stringify(out)); })();
"""


@check("EM6 six job pages in a browser: the fact in the detail, the link to the method; light, dark and phone, no JS error, no sideways scroll")
def em6(url: str | bool, shots: str = "", large: str = "", db: Path = ROOT / "data" / "suptracker.duckdb") -> tuple[list, str]:
    if not url:
        return [], "skipped (no --browser)"
    if url is True:      # the night's run and the pull request's job: no address given, the red team starts the site itself
        srv, base = server(db)
        try:
            bad, txt = em6(base, shots)
            return (bad, txt) if bad or em6(base, "", "large")[0] else (["a block wider than the screen is missed"], txt)
        finally:
            srv.terminate()
    d, t = json.loads(SORTIE.read_text(encoding="utf-8")), {r["metier"]: r["met_id"] for r in table()}
    ids = [t["architecte"], t["psychologue"], t["infirmier/ère"], t["chirurgien/ne-dentiste"], next(m for m, v in d["metiers"].items() if not v), next(m for m, v in d["metiers"].items() if len(v) > 1)]
    probe = ROOT / ".embauches_probe.js"
    probe.write_text(BROWSER, encoding="utf-8")
    try:
        r = subprocess.run(["node", str(probe), url, json.dumps(ids), shots, large], capture_output=True, text=True, timeout=240)
    finally:
        probe.unlink()
    if r.returncode:
        return [r.stderr[-600:]], "crash"
    bad = []
    for x in json.loads(r.stdout):
        want = [" ".join(d["professions"][p]["libelle"].split()) for p in d["metiers"][x["id"]]] or ["Embauches de jeunes"]
        x["txt"] = " ".join(x["txt"].split())                    # the page glues its French spaces (redteam_insecables), and a name may hold two spaces
        if x["err"] or x["over"] > 0 or x["haut"] < 10 or any(w not in x["txt"] for w in want) or "Jardiniers" in x["txt"] or not x["lien"] \
                or (x["id"] == ids[0] and x["vise"] != "embauches-jeunes true") or ("à leur compte" in x["txt"]) != ("compte" in d["hors_champ"].get(x["id"], {})) \
                or ("privé seulement" in x["txt"]) != ("public" in d["hors_champ"].get(x["id"], {})):
            bad.append({k: str(v)[:200] for k, v in x.items()})
    return bad, "18 pages, and the link to the method followed with the keyboard"


def run(real: bool = False, browser: str | bool = "", db: Path = ROOT / "data" / "suptracker.duckdb", shots: str = "") -> list[dict]:
    src, js, lu = {k: p.read_text(encoding="utf-8") for k, p in FILES.items()}, APP.read_text(encoding="utf-8"), lecture()
    out = []

    def add(name, bad, detail=""):
        out.append({"check": name, "ok": not bad, "detail": f"{detail} {bad[:3] if bad else ''}".strip()})
    add("EM1 the file is what the sources give", em1(module(src["gen"], "gen", False), lu))
    add("EM8 January-September 2019 gives back the raw counts", em8())
    add("EM2 the reviewed table", em2(table(), lu), f"{sum(r['decision'] == 'retenu' for r in table())} jobs with a profession of {len(table())}")
    bad, txt = em9(table())
    add("EM9 Insee's index of titles", bad, txt)
    add("EM10 who the figure leaves out", em10(module(src["gen"], "gen", False).calcule(), familles()), f"{len(familles())} rows")
    add("EM3 the page", em3(js, module(src["emb"], "embauches")))
    bad, txt = em11(js, module(src["emb"], "embauches"))
    add("EM11 every page read", bad, txt)
    add("EM4 what is served", em4(src["rob"], src["emb"]))
    if real:
        bad, txt = em5(db)
        add("EM5 every job of the site has its row", bad, txt)
    bad, txt = em6(browser, shots, db=db)
    add(em6.nom, bad, txt)
    add("EM7 mutants", em7(js, src, lu), f"{len(MPY) + len(MJS) + 11} tried")
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--browser", nargs="?", const=True, default="")
    ap.add_argument("--shots", default="")
    ap.add_argument("--db", type=Path, default=ROOT / "data" / "suptracker.duckdb")
    a = ap.parse_args()
    res = run(a.real, a.browser, a.db, a.shots)
    for r in res:
        print("PASS" if r["ok"] else "FAIL", r["check"], "|", r["detail"][:1500])
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    raise SystemExit(main())
