#!/usr/bin/env python3
"""Red team: « Quels métiers après chaque parcours ? » (owner, 2026-12-28: « construis le tableau avec 2019 comme année de comparaison »).

MA1 the step between the diploma and the job on crafted routes, and the hiring word: the job page's one word when it has one
MA2 (--real) every pair diploma / job re-derived from the job's stored routes by another road, one place per job in a diploma; steps read again from
    the label alone; 30 well-known pairs by hand; never « Avec ce diplôme » for a job above the diploma; names in order, never a figure
MA3 the names: unique, one address each, never the raw type; the words pupils type find their diploma (médecine, STAPS, SIO, IFSI...)
MA4 the page: words beside the gauge, why a figure is missing, no percentage, no promise, sentences of 30 words at most, stored text escaped
MA5 the wiring: two answers without a parameter, shared-cached, warmed, light, the audience route in the closed list, the links that lead here
MA6 (--browser URL) phone light and dark, computer: no JS error, no sideways scroll, controls of 44 px, search, both starting points, « Voir... »,
    a formation's own diploma, a diploma's own address, the way back; what is typed never leaves the browser
MA7 mutants, in memory
Usage: python scripts/redteam_apres.py [--real] [--browser [http://127.0.0.1:8000]] [--shots DIR]"""
from __future__ import annotations

import argparse
import csv
import html as H
import json
import re
import subprocess
import sys
import types
from itertools import accumulate
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import apitext  # noqa: E402  (sprint 8.3: the server, whole)
from redteam_clavier_tel import server  # noqa: E402
from redteam_zone_unique import node, top  # noqa: E402

SRC, APP = ROOT / "suptracker" / "apres.py", ROOT / "suptracker" / "static" / "app.js"
DB = ROOT / "data" / "suptracker.duckdb"
PALIERS = ["nettement_moins", "moins", "autant_moins", "autant", "autant_plus", "plus", "nettement_plus"]
MOTS = ["nettement moins qu'en 2019", "moins qu'en 2019", "à peu près autant qu'en 2019, ou moins", "à peu près autant qu'en 2019", "à peu près autant qu'en 2019, ou plus", "plus qu'en 2019", "nettement plus qu'en 2019"]
CASES = [[0], [1], [1, 2], [2], [2, 3], [3], [4]]          # the boxes each word fills
TITRES = ["Avec ce diplôme", "Après une licence professionnelle", "Après une licence", "Après un diplôme d'ingénieur", "Après une école de commerce", "Après un master",
          "Par concours, dès la troisième année de licence", "Après des études de santé", "Après d'autres études ensuite", "Après une école ou un diplôme spécialisé"]
NOMS = ("foldText", "TITRE_PREFIXES", "TITRE_SIGLES", "TITRE_DOMAINES", "TITRE_VIDES", "titreMots", "titreCourt", "AP_NOMS", "AP_SIGLES", "AP_COURT", "AP_BTSA", "AP_LETTRES", "apNom", "AP_ALIAS", "apAlias", "apCherchable", "mfold", "apCherche", "apTrouve", "AP_TYPES", "apType", "apOrdre", "AP_METIER_ALIAS", "apTitres")
RENDU = ("esc", "fmt", *NOMS, "apSlug", "EMB_MOTS", "embMot", "AP_FIRST", "apDebut", "AP_SANS", "AP_CASES", "apChiffre", "apEmbauche", "apBac", "apMetier", "apIds", "AP_MOTS", "AP_INGE", "AP_COMMERCE", "apTitre", "apEtape", "apEtapes", "apVide", "apFamille", "apLigne", "apFaitPour", "apVoies", "apMiens")


def module(src: str):
    m = types.ModuleType("suptracker.apres_rt")
    m.__package__, m.__file__ = "suptracker", str(SRC)
    import suptracker  # noqa: F401
    exec(compile(src, "apres", "exec"), m.__dict__)
    return m


def r_(*lab, regle=None, comment=None) -> dict:
    return {"entree": "x", "etapes": [{"libelle": x} for x in lab], "regle": regle, "comment": comment}


LIC, BTS, ING, ARCHI, MADE = ("Licence", "Droit"), ("BTS - BTSA - BTSM", "Tourisme"), ("Écoles d'ingénieurs", "x"), ("Formations Bac + 5", "Architecture"), ("Formations d'art et de design", "Graphisme")
# what each route must read, written by hand: (route, family, level of the job, key of apres.CLES)
ETAPES = [(r_(), LIC, 3, "direct"), (r_(), LIC, 5, "suite"), (r_(), BTS, 3, "suite"), (r_(), BTS, None, "direct"), (r_("master mention droit privé"), LIC, 5, "master"),
          (r_("licence mention droit", "master mention droit privé"), LIC, 5, "master"), (r_("licence professionnelle mention métiers de l'immobilier"), LIC, 3, "licpro"),
          (r_("licence mention chimie"), BTS, 3, "licence"), (r_("BUT informatique"), BTS, 3, "licence"), (r_("diplôme d'ingénieur de l'INSA"), LIC, 5, "inge"),
          (r_("autre", regle="ingenieur"), LIC, 5, "inge"), (r_("diplôme d'ingénieur de l'INSA", regle="ingenieur"), ING, 5, "direct"), (r_("autre", regle="commerce"), LIC, 5, "commerce"),
          (r_("diplôme d'État de docteur en médecine"), LIC, 9, "sante"), (r_("diplôme d'État de docteur vétérinaire"), LIC, 6, "sante"),
          (r_("DN MADE mention graphisme", regle="dnmade"), MADE, 3, "direct"), (r_("DN MADE mention objet", regle="dnmade"), MADE, 3, None),
          (r_("DU diplôme de juriste conseil d'entreprise"), LIC, 5, "master"), (r_("master mention sciences et techniques des activités physiques et sportives : activité physique adaptée et santé", regle="master:Physique"), ("Licence", "Physique"), 5, None),
          (r_("master mention sciences et techniques des activités physiques et sportives : activité physique adaptée et santé", regle="master:STAPS"), ("Licence", "Sciences et Techniques des Activités Physiques et Sportives"), 5, "master"),
          (r_("diplôme d'État de docteur en médecine", comment="voisin"), ("Licence Portail Santé (LPS)", None), 9, "sante"), (r_("diplôme d'État de docteur en médecine", comment="voisin"), LIC, 9, None),
          (r_("diplôme d'État d'architecte", regle="architecture"), ARCHI, 5, "direct"), (r_("architecte d'intérieur, designer", regle="architecture"), ARCHI, 5, None),
          (r_("diplôme de l'Institut d'études politiques de Grenoble", regle="iep"), ("Sciences Po", "x"), 5, "direct"), (r_("certificat d'aptitude à la profession d'avocat"), LIC, 7, "autre"),
          (r_("master mention droit privé", comment="voisin"), LIC, 5, None)]
# well-known pairs, by hand: (job, type, group, title of the step; None: must not be there)
CONNUES = [("Comptable", "BTS - BTSA - BTSM", "Comptabilité et gestion", 0), ("Comptable", "DCG", "Diplôme de Comptabilité et de Gestion", 0), ("Expert-comptable / Experte-comptable", "DCG", "Diplôme de Comptabilité et de Gestion", 8),
           ("Orthophoniste", "Études de santé (diplômes d'État)", "Certificat de capacité d'Orthophoniste", 0), ("Architecte", "Formations Bac + 5", "Architecture", 0), ("Architecte", "Formations d'art et de design", None, None),
           ("Notaire", "Licence", "Droit", 9), ("Avocat / Avocate", "Licence", "Droit", 9), ("Masseur-kinésithérapeute", "Licence Portail Santé (LPS)", None, 7),
           ("Masseur-kinésithérapeute", "Licence", "Sciences et Techniques des Activités Physiques et Sportives", 7), ("Chirurgien-dentiste / Chirurgienne-dentiste", "Licence Portail Santé (LPS)", None, 7),
           ("Chirurgien-dentiste / Chirurgienne-dentiste", "Licence", "Droit", None), ("Infirmier / Infirmière", "Études de santé (diplômes d'État)", "D.E Infirmier", 0), ("Vétérinaire", "CPGE scientifique", "BCPST", 7),
           ("Vétérinaire", "Formations des écoles vétérinaires", "Formation Bac+6", 0), ("Vétérinaire", "CPGE scientifique", "MPSI", None), ("Éducateur spécialisé / Éducatrice spécialisée", "Formations du travail social", "D.E Educateur Spécialisé", 0),
           ("Éducateur / Éducatrice de jeunes enfants", "Formations du travail social", "D.E Educateur de Jeunes Enfants", 0), ("Actuaire", "Licence", "Mathématiques", 5), ("Actuaire", "CPGE scientifique", "MPSI", 3),
           ("Actuaire", "Licence", "Droit", None)]
ANNEES = {"BTS - BTSA - BTSM": 2, "BUT": 3, "Licence": 3, "DCG": 3, "Études de santé (diplômes d'État)": 5, "Formations d'art et de design": 3, "Formations du travail social": 3}
COMMERCE = "Écoles de commerce et de management"
SIMPLES = (("licence pro", "licpro"), ("master", "master"), ("licence ", "licence"), ("but ", "licence"), ("diplome d ingenieur", "inge"))


def ma1(ap) -> list:
    bad = [("step", r["etapes"], f[0], ap.etape(r, f, n), want) for r, f, n, want in ETAPES if ap.etape(r, f, n) != want]
    if [ap.TITRES[k] for k in ap.CLES] != TITRES or sorted(ap.TITRES) != sorted(ap.CLES):
        bad.append(("titles", [ap.TITRES[k] for k in ap.CLES]))
    if list(ap.MOTS) != PALIERS:
        bad.append(("the scale", ap.MOTS))
    if any(ap.etape(r_(), LIC, 3, m) != "direct" for m in ap.CONCOURS):
        bad.append("a direct link")
    vrai = ap.EM.for_metier
    p = lambda pal, pet=False: {"palier": pal, "petite": pet}  # noqa: E731
    e_ = lambda *q, un=None, pub=None, compte=None: {"professions": list(q), "palier": un, "public": pub, "compte": compte, "sans": None}  # noqa: E731
    try:
        for e, want in ((None, None), ({"professions": [], "sans": "covid"}, "covid"), (e_(p("plus"), un="plus"), [[5], 0, 0, 0]),
                        (e_(p("autant", True), p("nettement_moins"), pub={"part": 0.3}), [[0, 3], 1, 1, 0]), (e_(p("moins"), p("autant_moins"), un="autant_moins", compte={"part": 0.4}), [[2], 0, 0, 1])):
            ap.EM.for_metier = lambda m, e=e: e
            if ap._embauche("x") != want:
                bad.append(("hiring", e, ap._embauche("x"), want))
    finally:
        ap.EM.for_metier = vrai
    return bad


RELUS = {"MET.71": "bac, souvent bac + 2 en pratique", "MET.26": "bac + 5 selon l'Onisep, souvent moins en pratique", "MET.878": "bac + 5 selon l'Onisep, parfois bac + 3"}      # the levels the reviewed table corrects


def ma2(ap, con) -> tuple[list, str]:
    """Own road: from each job's stored routes to the formations they start by, then to those formations' diploma groups."""
    from suptracker import diplomes as D, embauches as EM, interets as IN, parcours as PA
    p, bad = ap.payload(con), []
    of, _r, _i, cods = IN._familles(con)
    neuves, rang = PA.carte_codes(con)[0], dict(con.execute("SELECT met_id, niveau_rang FROM core.onisep_metier").fetchall())
    want: dict = {}
    for mid, st, data in con.execute("SELECT met_id, statut, data FROM core.parcours_metier").fetchall():
        for r in PA.servies(st, json.loads(data), neuves)[1]:
            lab = ap.fold(r["etapes"][-1]["libelle"]) if r["etapes"] else ""
            simple = next((k for x, k in SIMPLES if lab.startswith(x)), None) if not r.get("regle") and r.get("comment") != "voisin" else None
            for f in of.get(r["entree"], []):
                k = ap.etape(r, f, rang.get(mid), mid)
                if simple and k != simple:
                    bad.append(("step read from the label", mid, f, lab, k))
                if (r.get("comment") == "voisin") and k is not None and not (f[0].startswith("Licence Portail") and (rang.get(mid) or 0) >= 8):
                    bad.append(("a neighbour's route", mid, f))
                if k is not None:
                    want.setdefault((*f, mid), set()).add(ap.CLES.index(k))
                if "activites physiques et sportives" in lab and lab.startswith("master") and "Sportives" not in (f[1] or "") and k is not None:
                    bad.append(("a master of STAPS", mid, f))
    # the reviewed table has the last word: read here by another road, each row on a real diploma and a real job
    with open(ROOT / "data" / "apres" / "paires.csv", encoding="utf-8", newline="") as h:
        relues = list(csv.DictReader(h))
    with open(ROOT / "data" / "apres" / "acces.csv", encoding="utf-8", newline="") as h:
        acces = {r["met_id"]: r["phrase"] for r in csv.DictReader(h)}
    of_types = {f for fs in of.values() for f in fs}
    cat = {(x["diplome"], x["groupe"] or None) for x in D._cat(con)["pages"].values()} | of_types
    if len({(r["diplome"], r["groupe"], r["met_id"]) for r in relues}) != len(relues) or len(relues) < 60:
        bad.append(("the reviewed table", len(relues)))
    precis: dict = {}
    relues_directes = {(r["diplome"], r["groupe"], r["met_id"]) for r in relues if r["etape"] == "direct"}      # read one by one: Onisep's text names the diploma
    for r in relues:
        c = (r["diplome"], r["groupe"] or None, r["met_id"])
        if c[:2] not in cat or c[2] not in rang or (r["etape"] and r["etape"] not in ap.CLES) or not r["motif"] or (r["precision"] and (not r["etape"] or not r["precision"].endswith(".") or len(r["precision"].split()) > 16)):
            bad.append(("a reviewed row", r))
        want.pop(c, None)
        if r["etape"]:
            want[c] = {ap.CLES.index(r["etape"])}
            precis[c] = r["precision"]
    bad += [("a way in", m, t) for m, t in acces.items() if m not in rang or not t.endswith(".") or len(t.split()) > 26]
    # the schools of commerce, one entry of the job pages: a diploma for each length, and no job of bac + 5 « with » a bachelor
    for (d, g, m) in [k for k in want if k[0] == COMMERCE and k[1] is None]:
        v, mot = min(want.pop((d, g, m))), precis.pop((d, g, m), None)
        for (dd, gg) in cat:
            if dd == COMMERCE and gg:
                want[(d, gg, m)] = {5 if v == 0 and (rang[m] or 0) > int(gg[-1]) else v}
                if mot is not None:
                    precis[(d, gg, m)] = mot
    got: dict = {}
    vus = []
    for d, groupes, lien, n, etapes, mots in p["familles"]:
        ids = [m for _k, l in etapes for m in l]
        if len(ids) != len(set(ids)) or not n or not lien.startswith(("/#/", "#/")) or [k for k, _l in etapes] != sorted({k for k, _l in etapes}) or not all(l for _k, l in etapes):
            bad.append(("line", d, groupes, lien))
        for g in groupes or [None]:
            vus.append((d, g))
            got |= {(d, g, m): k for k, l in etapes for m in l}
            bad += [("precision", d, g, m, mots.get(m), precis[(d, g, m)]) for m in ids if (d, g, m) in precis and mots.get(m, "") != precis[(d, g, m)]]
        bad += [("precision of a missing job", d, m) for m in mots if m not in ids or not mots[m]]
        bad += [("the last diploma unsaid", d, groupes, p["metiers"][m][0]) for k, l in etapes if ap.CLES[k] == "autre" for m in l if m not in mots]
        for k, l in etapes:
            t = [ap.fold(p["metiers"][m][0]) for m in l]
            if t != sorted(t):
                bad.append(("not by name", d, groupes))
            if k == 0 and d in ANNEES:
                bad += [("above the diploma", d, groupes, p["metiers"][m][0]) for m in l if (rang.get(m) or 0) > ANNEES[d] and not any((d, g, m) in relues_directes for g in groupes)]
    if len(vus) != len(set(vus)) or set(got) != set(want):
        bad.append(("pairs", len(got), len(want), list(set(got) ^ set(want))[:4]))
    bad += [("step", k, got[k], v) for k, v in want.items() if k in got and got[k] != min(v)]
    ids = {v[0]: m for m, v in p["metiers"].items()}
    for t, d, g, k in CONNUES:
        x = {v for (a, b, m), v in got.items() if a == d and (g is None or b == g) and m == ids.get(t)}
        if t not in ids or x != (set() if k is None else {k}):
            bad.append(("known pair", t, d, g, x, k))
    # by another road again: the ministry's formations, the new ones of the map and the apprenticeships under each line's groups, counted once
    from urllib.parse import parse_qsl, unquote
    from suptracker import carte as CA
    par: dict = {}
    gone = CA.CS.retirees(con)
    for k, l in D._cat(con)["by_cod"].items():
        for x in l:
            if k not in gone:
                par.setdefault((x["diplome"], x["groupe"]), set()).add(k)
    dom = CA.DOM.groups(con)
    for x in CA.nouvelles(con) + [a for a in CA.apprentissage(con) if not set(a["rattachee"]) - set(gone)]:      # one attached to a listed formation is on its card, not a line
        for g in CA.groupes_of(x["diplome"], x["mention"], dom):
            par.setdefault((x["diplome"], g), set()).add(x["cod_aff_form"])
    pages = {k: len(v) for k, v in par.items()}
    for f in p["familles"]:
        q = parse_qsl(unquote(f[2].partition("/#/recherche/")[2]))
        if [v for a, v in q if a == "d"] != [f[0]] or [v for a, v in q if a == "m"] != [f"{f[0]}::{g}" for g in f[1]]:
            bad.append(("the link opens another list", f[0], f[1], q))
    bad += [("count", f[0], f[1], f[3]) for f in p["familles"] if f[1] and all((f[0], g) in pages for g in f[1]) and f[3] != len(set().union(*(par[(f[0], g)] for g in f[1])))]
    bad += [("codes missing", f[0], f[1]) for f, l in zip(p["familles"], ap.codes(con)["lignes"]) if f[1] and f[4] and f[3] > len(l)]
    niv = dict(con.execute("SELECT met_id, niveau_acces_min FROM core.onisep_metier").fetchall())
    autres: dict = {}
    for m, lab in con.execute("SELECT met_id, libelle FROM core.onisep_metier_libelle").fetchall():
        if "/" not in lab:
            autres.setdefault(m, set()).update(ap.fold(lab).split())
    for m, (titre, niveau, sans, e, conc, ans, mot, noms) in p["metiers"].items():
        if set(noms.split()) != autres.get(m, set()) - set(ap.fold(titre).split()):
            bad.append(("the other names", m, titre, noms))
        x = EM.for_metier(m)
        w = [[PALIERS.index(x["palier"])] if x["palier"] else sorted({PALIERS.index(q["palier"]) for q in x["professions"]}), int(any(q["petite"] for q in x["professions"])), int(x["public"] is not None),
             int(x["compte"] is not None)] if x and x["professions"] else x["sans"] if x else None
        if not titre or titre.count("(") != titre.count(")") or niveau != RELUS.get(m, niv[m]) or sans not in (0, 1) or e != w or conc != (3 if m == "MET.43" else min(conc, 2)) or conc < 0 or ans != (rang[m] or 0):
            bad.append(("job", m, titre, e, w))
        if mot != (acces.get(m, "") if conc < 2 or not any(m == x for _a, _b, x in got) else "") or not mot and not any(m == x for _a, _b, x in got):
            bad.append(("no way in said, or two", m, titre, mot))
    c = [list(accumulate(l)) for l in ap.codes(con)["lignes"]]
    if len(c) != len(p["familles"]) or any(l != sorted(set(l)) for l in c):
        bad.append(("codes", len(c)))
    for i, l in enumerate(c):
        f = p["familles"][i]
        if f[1] and f[4] and l:
            siens = {int(x) for e, fs in of.items() for g in fs if g[0] == f[0] and g[1] in f[1] for x in cods[e]}
            if siens and not set(l) & siens:
                bad.append(("codes of a line", f[0], f[1]))
    tous = {x for l in c for x in l}
    n = sum(isinstance(v[3], list) for v in p["metiers"].values())
    if len(p["familles"]) < 300 or len(p["metiers"]) < 800 or n < 300 or len(tous) < 12000 or p["base"] != "2019":
        bad.append(("coverage", len(p["familles"]), len(p["metiers"]), n, len(tous)))
    import gzip
    ko = [round(len(gzip.compress(json.dumps(x, ensure_ascii=False, separators=(",", ":")).encode())) / 1000) for x in (p, ap.codes(con))]
    if ko[0] > 62 or ko[1] > 32:      # the codes are read only by a student who has saved a formation
        bad.append(("too heavy for a phone", ko))
    return bad, f"{len(p['familles'])} diplomas, {len(p['metiers'])} jobs, {n} with a figure, {len(got)} pairs, {len(tous)} formations, {ko} kB"


FAM = [["Licence", ["Droit"], "/#/r", 1, []], ["Licence", ["Sciences et Techniques des Activités Physiques et Sportives"], "/#/r", 1, []], ["Licence Portail Santé (LPS)", [], "/#/r", 1, []],
       ["BTS - BTSA - BTSM", ["Services informatiques aux organisations"], "/#/r", 1, []], ["Études de santé (diplômes d'État)", ["D.E Infirmier"], "/#/r", 1, []],
       ["Études de santé (diplômes d'État)", ["D.E manipulateur/trice en électroradiologie médicale"], "/#/r", 1, []], ["Formations d'art et de design", ["Animation", "Graphisme"], "/#/r", 1, []],
       ["CPGE scientifique", ["MP2I", "MPSI"], "/#/r", 1, []], ["Formations des écoles vétérinaires", ["Formation Bac+6"], "/#/r", 1, []]]
CHERCHE = {"droit": [0], "STAPS": [1], "médecine": [2], "PASS": [2], "sio": [3], "infirmière": [4], "ifsi": [4], "graphisme": [6], "prépa mpsi": [7], "véto": [8], "le droit": [0], "xyz": [], "": [], "de la": [], "l.as": [2], "kiné": [2], "bts informatique": [3], "avocats": [0], "infirmières": [4], "graphistes": [6], "notaires avocats": [0], "accès": []}
PREMIERS = {"design": "DN MADE", "architecture": "École d'architecture", "droit": "Licence : Droit", "ingénieur": "École d'ingénieurs après le bac", "ingénieurs": "École d'ingénieurs après le bac", "staps": "Licence : STAPS", "sio": "BTS : Services informatiques", "infirmière": "Infirmier", "graphiste": "DN MADE : Graphisme",
            "prof": "Licence : Professorat des écoles", "sport": "Licence : STAPS", "biologie": "BTS : Biologie", "data": "BUT : Science", "médecine": "Licence Portail Santé", "animaux": "École vétérinaire"}      # what a word shows first


USUELS = {"assistante sociale": "MET.64", "graphiste": "MET.5", "instituteur": "MET.557", "drh": None, "bibliothécaire": None, "douanier": None, "jeu vidéo": "MET.885", "jeux vidéo": "MET.885", "jeu video": "MET.885", "journalisme": None, "banquier": "MET.671", "banque": "MET.544", "banquière": "MET.271", "psychologie": "MET.871", "véto": "MET.171", "comptabilité": "MET.11", "notaire": "MET.558", "avocats": "MET.33"}      # the names people use


def ma3(js: str, fams: list | None = None, metiers: dict | None = None) -> list:
    r = node(js, (*NOMS, "apSlug"), f"(() => {{ const F = {json.dumps(FAM)}, G = {json.dumps(fams or [])}, m = F.map(apCherchable); "
                       f"return {{ n: F.map(apNom), g: G.map(apNom), s: G.map((f) => apSlug(apNom(f))), q: {json.dumps(list(CHERCHE))}.map((x) => apTrouve(x, m)), p: G.length ? {json.dumps(list(PREMIERS))}.map((x) => apNom(G[apOrdre({{ familles: G }}, G.map(apNom), x, apTrouve(x, G.map(apCherchable)))[0]] || ['', []])) : [] }}; }})()")
    bad = [("search", q, a, b) for (q, a), b in zip(CHERCHE.items(), r["q"]) if a != b]
    bad += [("shown first", q, a, b) for (q, a), b in zip(PREMIERS.items(), r["p"]) if not b.replace("\u00a0", " ").startswith(a)]
    t = node(js, ("AP_TYPES", "apType"), 'JSON.stringify(["BTS - BTSA - BTSM", "BUT", "Licence Portail Santé (LPS)", "CPGE ECG", "DEUST", "DCG", "Écoles d\'ingénieurs", "Sciences Po - Instituts d\'études politiques", "Formations d\'art et de design"].map(apType))')
    if (json.loads(t) if isinstance(t, str) else t) != ["bts", "but", "sante", "prepa", "autres", "autres", "ecoles", "ecoles", "ecoles"]:
        bad.append(("types", t))      # twenty DEUST came before the first licence
    x = node(js, (*NOMS,), """[["Aménagements paysagers", "Métiers de l'élevage: développement, production et conseil", "Tourisme", "Gestion et maitrise de l'eau"].map((g) => apNom(["BTS - BTSA - BTSM", [g]])),
        [["Médecin du travail", "Chirurgien / Chirurgienne", "Notaire"], ["Concepteur de jeux vidéo", "Niveaux de jeu Web"], ["Guichetier / Guichetière", "Maçon"]].map((t, i) => apTrouve(["médecine", "jeu vidéo", "banquier"][i], t.map((m) => apTitres({ metiers: { a: [m] } }, "a"))))]""")
    if x != [["BTSA\u00a0: Aménagements paysagers", "BTSA\u00a0: Métiers de l'élevage\u00a0: développement, production et conseil", "BTS\u00a0: Tourisme", "BTSA\u00a0: Gestion et maîtrise de l'eau"], [[0, 1], [0], [0]]]:
        bad.append(("BTSA, medicine, video games", x))
    n = [x.replace("\u00a0", " ") for x in r["n"]]
    if n != ["Licence : Droit", "Licence : STAPS", "Licence Portail Santé (LPS) : médecine, pharmacie, dentaire, sage-femme, kiné", "BTS : Services informatiques aux organisations (SIO)", "Infirmier (diplôme d'État)",
             "Manipulateur/trice en électroradiologie médicale (diplôme d'État)", "DN MADE : Animation, Graphisme", "Prépa scientifique : MP2I, MPSI", "École vétérinaire après le bac"]:
        bad.append(("names", n))
    g = r["g"]
    bad += [("real name", x) for x in g if g.count(x) > 1 or re.search(r"BTS - BTSA|\bBTSM|ENS Cachan|\w: |1ère année|D\.E|\bE(?:co|du|tu|le)|^(?:BTS|BUT|Licence) : .*[a-zé,] [A-ZÉ][a-zé]{2,}|undefined|CPGE|\s,|: $", x) or len(x) > 160 or x.count("(") != x.count(")")][:6]
    if fams:                # a label the source renames must not lose its name, its hint or its words in silence
        t = [f"{f[0]} · {', '.join(f[1])}" for f in fams] + [f"{f[0]} · {' · '.join(f[1])}" for f in fams]
        bad += [("matches no diploma", x) for x in node(js, (*NOMS, "apSlug", "AP_MOTS"), f"(() => {{ const t = {json.dumps(t)}; return [AP_NOMS, AP_SIGLES, AP_MOTS, AP_ALIAS].flat().filter((x) => !t.some((y) => x[0].test(y))).map((x) => String(x[0])); }})()")]
    if metiers:
        u = node(js, (*NOMS,), f"(() => {{ const p = {{ metiers: {json.dumps(metiers)} }}, ids = Object.keys(p.metiers), t = ids.map((i) => apTitres(p, i)); return {json.dumps(list(USUELS))}.map((q) => apTrouve(q, t).map((i) => ids[i])); }})()")
        med = node(js, (*NOMS,), f"(() => {{ const p = {{ metiers: {json.dumps(metiers)} }}, t = Object.keys(p.metiers).map((i) => apTitres(p, i)); return apTrouve('médecine', t).length; }})()")
        bad += [("medicine is two jobs", med)] if med < 10 else []
        bad += [("a job unknown by its usual name", q, l[:4]) for (q, m), l in zip(USUELS.items(), u) if not l or (m and m not in l)]
    bad += [("address", x) for x in r["s"] if r["s"].count(x) > 1 or not re.fullmatch(r"[a-z0-9-]{2,160}", x) or re.fullmatch(r"\d{1,9}", x)][:6]
    return bad


def ma4(js: str) -> list:
    X = '<img src=x onerror=1>"'
    p = {"base": "2019", "cles": ["direct", "licpro", "master", "concours"], "etapes": ["Avec ce diplôme", "Après une licence professionnelle", "Après un master", "Par concours"], "niveaux": [0, 3, 5, 0],
         "metiers": {"MET.1": ["Avocat", "bac + 7", 0, [[1], 0, 0, 1], 0, 7, ""], "MET.2": ["Banquier", None, 0, [[0, 3], 1, 1, 0], 0, 0, ""], "MET.3": [X, X, 0, "covid", 1, 5, X], "MET.4": ["Maçon", "CAP", 1, None, 0, 0, ""],
                     "MET.5": ["Greffier", "bac + 2", 0, "concours", 1, 2, ""], "MET.6": ["Professeur", "bac + 5", 0, "concours", 2, 5, "Commencez par une licence."],
                     **{f"MET.{i}": [f"Métier {i}", "bac + 5", 0, "serie", 0, 5, ""] for i in range(10, 60)}}}
    f = ["Licence", ["Droit" + X], "/#/recherche/x" + X, 1203, [[0, ["MET.1", "MET.4"]], [2, ["MET.2", "MET.3", "MET.5"] + [f"MET.{i}" for i in range(10, 60)]]], {"MET.1": "Une école en plus" + X + "."}]
    vide = ["CPGE littéraire", ["Lettres"], "/#/x", 1, [], {}]
    lp = ["Licence", ["Chimie"], "/#/x", 45, [[1, ["MET.5"]], [3, ["MET.6"]]], {}]
    co = ["Écoles de commerce et de management", ["Formation des écoles de commerce et de management Bac + 5"], "/#/x", 9, [[0, ["MET.2"]]], {}]
    gea = ["BUT", ["Gestion des entreprises et des administrations"], "/#/x", 9, [[0, ["MET.2"]]], {}]
    ecole = ["Écoles d'ingénieurs", ["Formation d'ingénieur Bac + 5"], "/#/x", 9, [[0, ["MET.2"]]], {}]
    p["metiers"]["MET.7"] = ["Professeur d'EPS", "bac + 5", 0, "concours", 3, 5, ""]
    muette = ["BUT", ["Chimie"], "/#/x", 9, [[0, ["MET.10", "MET.11"]]], {}]
    p["familles"] = [f, vide, lp, ecole, co, gea, vide]
    o = lambda e, q="", v="{}": f"{{ etapes: new Set({e}), vus: {v}, q: {json.dumps(q)}, seul: false }}"  # noqa: E731
    out = node(js, RENDU, f"(() => {{ const p = {json.dumps(p)}, f = {json.dumps(f)}, v = {json.dumps(vide)}, n = ['Licence\\u00a0: Droit', {json.dumps(X)}, 'A', 'B', 'C', 'D', 'E']; return [apFamille(p, f, {o('[0, 2]')}), apLigne(p, f, 3, null), "
                          f"apLigne(p, f, 3, {o('[0]')}), apFamille(p, f, {o('[]', 'metier 11')}), apFamille(p, f, {o('[]', 'zzz')}), apFamille(p, v, {o('[]')}), apFamille(p, f, {o('[2]', '', '{ 2: 46 }')}), "
                          f"apVoies(p, n, [[2, 0], [0, 1], [1, 2]], new Set(), 'MET.1'), apVoies(p, n, [[2, 0], [2, 2], [2, 3], [2, 4], [2, 5], [2, 6]], new Set(['MET.1:2']), 'MET.1'), apVoies(p, n, undefined, new Set(), 'MET.1'), apVoies(p, n, undefined, new Set(), 'MET.6'), "
                          f"apMetier(p, 'MET.6'), JSON.stringify(apMiens([[5, 2], [9], []], new Set(['7', '9', '12']))), "
                          f"apFamille(p, {json.dumps(lp)}, {o('[1, 3]')}), apFamille(p, {json.dumps(ecole)}, {o('[0]')}), apVoies(p, n, [[3, 2]], new Set(), 'MET.6'), apLigne(p, {json.dumps(ecole)}, 3, null, 'c'), apVoies(p, n, undefined, new Set(), 'MET.3'), apFamille(p, {json.dumps(gea)}, {o('[0]')}), "
                          f"...['serie','concours','courts','champ','independants','covid','profession',null,'toString',5].map((e) => apEmbauche(e, '2019')), ...[0,1,2,3,4,5,6].map((i) => apEmbauche([[i],0,0,0], '2019')), apEmbauche([[0,4],0,0,0], '2019'), apEmbauche([[0,1],0,0,0], '2019'), apMetier(p, 'MET.7'), apFamille(p, {json.dumps(muette)}, {o('[0]')})]; }})()")
    s = {**p, "cles": ["sante"], "etapes": ["Par les études de santé"], "familles": [["Licence", [g], "/#/x", 9, [[0, ["MET.1"]]], {}] for g in "ABCDE"] + [["Licence Portail Santé (LPS)", [], "/#/x", 9, [[0, ["MET.1"]]], {}]]}
    n2 = {**p, "cles": ["concours", "suite", "autre"], "etapes": ["Par concours", "Après d'autres études", "Après une école"], "familles": [["Licence", ["Histoire"], "/#/x", 9, [], {}], ["Licence", ["Professorat des Ecoles"], "/#/x", 9, [], {}], ["Licence", ["Sciences de l'éducation et de la formation"], "/#/x", 9, [], {}], ["Licence", ["Droit"], "/#/x", 9, [], {}]]}
    n2["metiers"]["MET.8"] = ["Notaire", "bac + 7", 0, "profession", 0, 7, "Une phrase d'accès.", ""]
    ordre = node(js, RENDU, f"[apVoies({json.dumps(n2)}, ['Hist', 'Ecoles', 'Educ', 'Droit'], [[0, 0], [0, 1], [0, 2]], new Set(), 'MET.1'), apVoies({json.dumps(n2)}, ['Hist', 'Ecoles', 'Educ', 'Droit'], [[1, 0], [2, 3]], new Set(), 'MET.8')]")
    sante = node(js, RENDU, f"apVoies({json.dumps(s)}, ['A', 'B', 'C', 'D', 'E', 'LPS'], [[0, 0], [0, 1], [0, 2], [0, 3], [0, 4], [0, 5]], new Set(), 'MET.1')")
    clair = [re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", x))).replace("\u00a0", " ").replace(" .", ".").strip() for x in out]
    fam, ferme, ouvert, bad = clair[0], clair[1], out[2], []
    if not 0 < ordre[0].find("Ecoles<") < ordre[0].find("Educ<") < ordre[0].find("Hist<"):
        bad.append(("the licence made for the job is folded", ordre[0][:400]))
    if not 0 < ordre[1].find("Droit<") < ordre[1].find("Hist<") or "accès.</p>" not in ordre[1] :
        bad.append(("the usual way after the detour, or no sentence", ordre[1][:500]))
    if not 0 < sante.find("LPS") < sante.find(">A<"):
        bad.append(("the health licence folded", sante[:400]))
    if any("<img" in x for x in out) or X not in H.unescape(out[0]):
        bad.append("not escaped")
    for i, w in ((0, "Avec ce diplôme 2 métiers, 1 avec un repère d'embauche Avocat Niveau minimum : bac + 7. Une école en plus" + X + ". moins comme en 2019 plus Embauches de jeunes en CDI : moins qu'en 2019. Indépendants non comptés."), (0, "Aussi accessibles sans études après le bac Maçon"),
                 (0, "Après un master 53 métiers, 1 avec un repère d'embauche Banquier Niveau non précisé."), (0, "Embauches de jeunes en CDI : très variables selon le poste, de « nettement moins » à « à peu près autant » qu'en 2019. Embauches du public non comptées. Chiffre fragile."),
                 (0, "Voir 40 métiers de plus, sur 47"), (0, "Greffier Aussi accessible dès bac + 2, par une autre voie. Recrutement surtout par concours. Pas de chiffre d'embauche."),
                 (0, "Niveau minimum : bac + 5. Embauches de jeunes : aucun chiffre publié."), (0, "Niveau minimum : CAP. Embauches de jeunes : pas de chiffre sûr pour ce métier."), (0, "Une licence permet aussi de passer les concours de professeur des écoles, de professeur et de CPE (vie scolaire)."),
                 (0, "Voir les 1 203 formations dans la recherche"), (1, "55 métiers, 2 avec un repère d'embauche"), (3, "Après un master 1 métier Métier 11"), (4, "Aucun métier de ce nom après ce parcours."),
                 (5, "les métiers dépendent des études choisies ensuite. Voir la formation dans la recherche"), (6, "Voir les 7 autres métiers"), (7, "Parcours qui y mènent directement"), (7, "Après un master, en partant de Licence : Droit"),
                 (8, "et 2 autres D E"), (9, "L'Onisep ne relie aucun parcours de Parcoursup à ce métier."), (10, "Commencez par une licence."), (11, "Concours ouvert à toutes les licences, dès la troisième année. Pas de chiffre d'embauche."),
                 (13, "Avec une licence professionnelle, après deux ans de licence 1 métier Greffier"), (13, "Après ce parcours, on peut aussi demander une école d'ingénieurs. Voir les métiers après une école d'ingénieurs"), (13, "Par concours 1 métier La réussite ouvre un master de deux ans, rémunéré. Professeur Niveau minimum : bac + 5. Pas de chiffre d'embauche."),
                 (13, "L'Onisep relie très peu de métiers à ce parcours. Il mène aussi à d'autres métiers."), (18, "Ces métiers dépendent aussi du parcours choisi dans le BUT."), (18, "on peut aussi demander une école de commerce. Voir les métiers après une école de commerce"), (14, "Chaque école prépare à une partie de ces métiers, selon sa spécialité."), (15, "Licences les plus proches de ce concours A"), (16, "1 métier, avec un repère d'embauche"), (7, "Licence : Droit Une école en plus")):
        if w not in clair[i].replace("\u202f", " "):
            bad.append(("sentence", i, w, clair[i][:500]))
    k = {n: x for n, x in zip(("large", "etroit", "eps", "muet"), out[-4:])}
    if "ap-jauge" in k["large"] or "ap-jauge" not in k["etroit"] or "selon le poste" not in k["etroit"] or k["etroit"].count('class="on"') != 2:
        bad.append(("a wide range drawn as a score", k["large"][:200], k["etroit"][:200]))
    ecoles = node(js, RENDU, f"apFamille({{ ...{json.dumps(p)}, cles: ['concours'], etapes: ['Par concours'] }}, ['Licence', ['Professorat des Ecoles'], '/#/x', 9, [[0, ['MET.1']]], {{}}], {o('[0]')})")
    if "La réussite ouvre" not in ecoles or "permet aussi de passer" in ecoles:
        bad.append(("the competition said twice", ecoles[-500:]))
    mots = node(js, RENDU, "[[3, 4], [2, 3], [0, 2], [4, 6], [0, 1]].map((m) => apEmbauche([m, 0, 0, 0], '2019').split('<strong>')[1].split('</strong>')[0].replace(/\\u00a0/g, ' '))")
    if mots != [MOTS[4], MOTS[2], "de « nettement moins » à « à peu près autant »", "de « à peu près autant » à « nettement plus »", "de « nettement moins » à « moins »"]:
        bad.append(("a range hard to read", mots))
    if "aux licences STAPS" not in k["eps"] or "toutes les licences" in k["eps"]:
        bad.append(("the competition of EPS", k["eps"][:300]))
    if k["muet"].count("Pas de chiffre d'embauche sûr pour ces métiers.") != 1 or "aucun chiffre publié" in k["muet"]:
        bad.append(("the absence said on every line", k["muet"][:300]))
    if "rémunéré" in fam or "école d'ingénieurs" in clair[14] or "ecole-de-commerce" not in out[18] or "très peu" in clair[14]  or 'data-ap-f="c"' not in out[16] or 'href="#/metiers-apres/ecole-d-ingenieurs-apres-le-bac"' not in out[13]:
        bad.append(("a sentence out of place", clair[13][:300], clair[14][:300]))
    if fam.index("Avocat") > fam.index("Maçon") or 'href="#/metiers/MET.1"' not in out[0] or 'href="#/metiers-apres/licence-droit"' not in out[7]:
        bad.append(("the order or a link", fam[:300]))
    if "ap-m" in out[1] or "ap-m" not in ouvert or 'data-ap-f="3"' not in out[1] or len(re.findall(r"<details[^>]* open>", ouvert)) != 2 or len(re.findall(r"<details[^>]* open>", out[8])) != 1:
        bad.append(("folded lines", ferme[:300]))
    if json.loads(out[12]) != {"lignes": [0, 1], "sans": 1}:
        bad.append(("the student's own formations", out[12]))
    sans = clair[19:29]
    if len(set(sans[:7])) != 7 or len(set(sans[6:])) != 1 or any("chiffre" not in x or "undefined" in x for x in sans):
        bad.append(("why no figure", sans))
    for i, (h, t) in enumerate(zip(out[29:36], clair[29:36])):
        on = [k for k, c in enumerate(re.findall(r"<i( class=\"on\")?></i>", h)) if c]
        if on != CASES[i] or f": {MOTS[i]}" not in t or 'aria-hidden="true"' not in h:
            bad.append(("gauge", i, on, t))
    if any(re.search(r"\d\s?%|chance|garanti|débouché|undefined|null|NaN", x) for x in clair):
        bad.append("a percentage, a promise or a raw value")
    view = top(js, "viewMetiersApres")
    from suptracker import embauches as EM
    if f"{EM.AUTANT}\\u00a0% d'écart au plus" not in view or f"{EM.NET}\\u00a0% ou plus" not in view or set(EM.SANS) - {"profession"} != set(re.findall(r"(\w+): \"", js[js.index("const AP_SANS"):js.index("const AP_CASES")])):
        bad.append("the page's thresholds or reasons are not those of the job page")
    phrases = [re.sub(r"\$\{[^{}]*\}|<[^>]+>", " x ", x) for x in re.findall(r"<p class=\"small(?: muted)?\">(.*?)</p>", view)] + clair
    bad += [("long sentence", s) for x in phrases for s in re.split(r"[.!?](?:\s|$)", x) if len(s.split()) > 30 and x not in clair[:19]]
    for w in ("Ce sont des faits passés, pas une prévision ni des chances d'embauche", "jamais par niveau d'embauche", "CC BY 4.0", "ODbL", "hors agriculture, intérim et particuliers employeurs", 'estimTag("", false, true)',
              "un repère compare les embauches de jeunes à celles de ${esc(p.base)}", "vaut pour un groupe de métiers proches", 'href="#/info/robustesse-technique/embauches"'):
        if w not in view:
            bad.append(("the page lost", w))
    if 'if (cod && !code && !/^[a-z0-9-]{2,160}$/.test(cod)) return viewIntrouvable();' not in view or "const perdu = !!cod && !code && choisi < 0;" not in view or "Ce parcours a changé d'adresse, ou n'existe pas." not in view:
        bad.append("any address accepted")
    return bad


def ma5(js: str) -> list:
    from suptracker import analytics as AN, cache as C
    bad, api, ch = [], apitext.API.read_text(encoding="utf-8"), (ROOT / "scripts" / "chauffe.py").read_text(encoding="utf-8")
    pol = dict((a, b) for a, b, _c in C.POLICY)
    for r, fn in (("/api/metiers-apres", "metiers_apres"), ("/api/metiers-apres/codes", "metiers_apres_codes")):
        if f'@app.get("{r}")\ndef {fn}():' not in api or pol.get(r) != C.PUBLIC or f'"{r}"' not in ch:
            bad.append(("route", r))
    if "metiersapres" not in AN.ROUTES or '"metiers-apres": "metiersapres"' not in js or 'if (a === "metiers-apres") return await viewMetiersApres(b || "");' not in js or '"metiers-apres": "home"' not in js:
        bad.append("page not wired")
    if js.count('href="#/metiers-apres"') < 2 or 'href="#/metiers-apres/${esc(m.cod)}"' not in js:
        bad.append("nothing leads to the page")
    if re.search(r"api\(`?[\"'`]/api/metiers-apres[^\"]*[?$]", js):
        bad.append("a parameter")
    return bad


MPY = [("a direct job after a step", "    if not etapes:\n", "    if False:\n"), ("the first step read, not the last", 'fold(etapes[-1]["libelle"])', 'fold(etapes[0]["libelle"])'),
       ("the engineer's rule lost", 'k = "inge" if regle == "ingenieur"', 'k = "autre" if regle == "ingenieur"'), ("a neighbour's route kept", 'if route.get("comment") == "voisin":', "if False:"),
       ("a licence pro is a licence", '("licpro", r"^licence professionnelle|^licence pro\\b"', '("licpro", r"^jamais$"'), ("the first profession alone", 'for p in e["professions"]})', 'for p in e["professions"][:1]})'),
       ("a job above the diploma", 'if k == "direct" and (rang or 0) > annees(fam):', "if False:"), ("the other mentions as one's own", 'if (regle == "dnmade" and', 'if (False and'), ("a master of STAPS after physics", "STAPS in un and STAPS not in fold", "False and STAPS not in fold"), ("another school's diploma kept", "if regle in HORS and", "if False and"),
       ("the family's own diploma as a step", 'if lab.startswith("dn made") or', "if False and"), ("the doctors lost", 'return "sante" if fam[0]', "return None if fam[0]"), ("the lawyers' master a school", "|^du diplome de juriste conseil d entreprise", ""),
       ("the page's one word lost", '[MOTS.index(e["palier"])] if e["palier"] else ', ""), ("own account unsaid", 'int(bool(e["compte"]))', "0"), ("public employers unsaid", 'int(bool(e["public"]))', "0"),
       ("why there is no figure lost", 'return e["sans"] if e else None', "return None"), ("fragile lost", 'p["petite"]', "False")]
MREAL = [("the other names lost", "for lab in r[5] if \"/\" not in lab", "for lab in []"),
         ("the schools of commerce in one", "    _commerce(con, fam, notes, rang)\n", ""), ("the apprenticeships uncounted", "len(set().union(*(forms.get((d, g), set()) for g in gs or [None]))) or defaut", "defaut"),
         ("the longest way", "if n < j.get(mid, 99):", "if n > j.get(mid, -1):"), ("jobs by id", 'key=lambda m: (fold(rows[m][6]), m))] for k', 'key=lambda m: m)] for k'),
         ("a diploma hidden behind another", "lignes.setdefault((f[0], json.dumps([e, mots])) if len(fam[f]) >= MEMES else f, [])", "lignes.setdefault(f[0], [])"),
         ("the orthophonists' diploma is three years", 'return 5 if "orthophoniste" in t else', "return"), ("a refused pair kept", "            fam.get(f, {}).pop(mid, None)\n", "            pass\n"), ("a reviewed pair lost", "fam.setdefault(f, {})[mid] = CLES.index(k)\n", "pass\n"), ("a precision lost", "notes[(f, mid)] = mot", "pass"),
         ("the last diploma lost", 'if k == "autre" else ""', 'if False else ""'), ("the way in lost", 'acces().get(m, "") if m in sans or CONCOURS.get(m, 0) < 2 else ""', '""'), ("the codes one line off", "return {\"lignes\": [[b - a", "return {\"lignes\": [[]] + [[b - a")]
MJS = [("two names for one word", "a === 3 && z === 4 ? 4", "a === 9 && z === 4 ? 4"), ("a range ending on a double word", "(i === z && a < 2 && i === 2)", "false"),
       ("the competitions said twice", ' && !f[4].some(([k]) => p.cles[k] === "concours")', ""), ("banker is one odd job", '"banquier banquière banque"', '""'),
       ("a short word whole or nothing", "!libre && x.length", "x.length"),
       ("the marks of a step uncounted", "${reperes ? `, ${fmt(reperes)}", "${false ? `, ${fmt(reperes)}"), ("medicine is two jobs", '"médecine"], [/^Journaliste/', '""], [/^Journaliste/'), ("a BTSA called BTS", 'btsa ? "BTSA\\u00a0: " : ', ""),
       ("the gauge from the first word alone", "i <= AP_CASES[z][1]", "i <= AP_CASES[a][0]"), ("the job's name raw", '">${esc(m[0])}</a>', '">${m[0]}</a>'),
       ("the level raw", "Niveau minimum\\u00a0: ${esc(m[1])}`", "Niveau minimum\\u00a0: ${m[1]}`"), ("the link raw", '<a href="${esc(f[2])}">', '<a href="${f[2]}">'), ("no reason", "AP_SANS[e]) ||", "false) ||"),
       ("an inherited name as a reason", "Object.prototype.hasOwnProperty.call(AP_SANS, e)", "true"), ("jobs without studies unsaid", "sans = ids.filter((i) => p.metiers[i][2])", "sans = []"),
       ("jobs cut without a word", "${reste > 0 ? `<button type=\"button\" class=\"btn-sec\" data-ap-plus", "${false ? `<button type=\"button\" class=\"btn-sec\" data-ap-plus"), ("public hiring unsaid", 'publics ? " Embauches du public non comptées."', 'false ? ""'),
       ("own account unsaid", 'seuls ? " Indépendants', 'false ? " Indépendants'), ("fragile unsaid", 'petite ? " Chiffre fragile."', 'false ? ""'), ("aliases lost", "return [apNom(f), t, apAlias(f)]", "return [apNom(f), t]"),
       ("any part of a word", "y.startsWith(x)", "y.includes(x[0])"), ("the count of figures", "ids.filter((x) => apChiffre(p.metiers[x][3])).length", "ids.length"), ("not a forecast unsaid", "Ce sont des faits passés, pas une prévision ni des chances d'embauche.", ""),
       ("the estimate unsaid", "à celles de ${esc(p.base)}. ${estimTag(\"\", false, true)}</p>", "à celles de ${esc(p.base)}.</p>"), ("open earlier unsaid", "k !== null && p.niveaux[k] > m[5] && m[1]", "false"),
       ("the competition unsaid", 'm[3] === "concours" ? " Recrutement surtout par concours."', 'false ? ""'), ("the formations without a job", "sans: codes.size - vus.size", "sans: 0"), ("the gaps read as codes", "String(c += e)", "String(e)"),
       ("the diploma's name raw", '${esc(apSlug(noms[i]))}">${esc(noms[i])}</a>', '${esc(apSlug(noms[i]))}">${noms[i]}</a>'), ("the precision unsaid", '${mot ? `<p class="small">${esc(mot)}</p>` : ""}', ""), ("the precision raw", '${mot ? `<p class="small">${esc(mot)}</p>`', '${mot ? `<p class="small">${mot}</p>`'), ("the way in raw", "${esc(acces || ", "${(acces || "),
       ("a fourth year after the licence", 'p.cles[k] === "licpro" ?', "false ?"), ("the schools after it unsaid", "ecole = suite &&", "ecole = false &&"), ("one school for the other", "AP_INGE.test(tout) ?", "true ?"), ("few jobs as many", "n <= 3 && f[3] >= 20", "false"), ("a school for every job", "mot = AP_MOTS.find((x) => x[0].test(tout))", "mot = null"),
       ("the chosen line as another", 'data-ap-f="${cle}"', 'data-ap-f="${i}"'),
       ("a wide range drawn", "const large = AP_CASES[z][1] - AP_CASES[a][0] > 1;", "const large = false;"), ("EPS open to all", "m[4] === 3 ?", "false ?"), ("the absence said six times", "muet ? \"\" : m[3]", "false ? \"\" : m[3]"),
       ("no plural", "[un, false], [un, true]]", "]"), ("the health licence folded", "Number(/Portail Santé/.test(t))", "0"), ("the licence of the teachers folded", "/Professorat des [EÉ]coles/i.test(t) ? 2 : Number(/Sciences de l'éducation/.test(t))", "0"), ("the detour before the usual way", '(p.cles[k] === "suite" ? p.cles.length : k)', "k"),
       ("the way in hidden", "${acces ? `<p class=\"small\">${esc(acces)}</p>` : \"\"}", ""), ("the bachelor for the school in five years", "/^Écoles de commerce.*Bac\\s?\\+\\s?5/] : null", "/^Écoles de commerce.*3/] : null"),
       ("a prépa with no job", "Cette classe prépare à des écoles ou à l'université", "Aucun débouché"), ("any address", "const perdu = !!cod && !code && choisi < 0;", "const perdu = false;")]


def ma7(js: str, src: str, con) -> list:
    bad = []
    lots = [("py", x) for x in MPY] + [("js", x) for x in MJS] + [("real", x) for x in (MREAL if con is not None else [])]
    for kind, (name, a, b) in lots:
        s = js if kind == "js" else src
        if s.count(a) != 1:
            bad.append((name, f"anchor ×{s.count(a)}"))
            continue
        try:
            m = s.replace(a, b)
            pris = bool(ma3(m, None)) or bool(ma4(m)) if kind == "js" else bool(ma1(module(m))) if kind == "py" else bool(ma2(module(m), con)[0])
        except Exception:  # noqa: BLE001 - a crash is a catch
            pris = True
        if not pris:
            bad.append((name, "missed"))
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
  const [base, cod, shots] = process.argv.slice(2); const b = await chromium.launch(); const out = [];
  for (const [w, h, dark] of [[390, 844, false], [390, 844, true], [1280, 900, false]]) {
    const c = await b.newContext({ viewport: { width: w, height: h }, colorScheme: dark ? 'dark' : 'light' }); const p = await c.newPage(); const err = [], req = [], bad = [];
    p.on('pageerror', (e) => err.push(e.message)); p.on('request', (r) => req.push(r.url() + ' ' + (r.postData() || '')));
    const look = async (n) => {
      const x = await p.evaluate(() => ({ over: document.documentElement.scrollWidth - document.documentElement.clientWidth, petit: [...document.querySelectorAll('#ap button, #ap summary, #ap input, #ap .ap-t, #ap .ap-b > p > a, #ap-out > p > a, #ap .ap-v a')].filter((e) => e.offsetParent && !e.matches('.tip') && e.getBoundingClientRect().height < 43.5).map((e) => e.textContent.slice(0, 40)) }));
      x.muets = await p.evaluate(() => [...document.querySelectorAll('#ap summary')].filter((e) => e.offsetParent && getComputedStyle(e).display !== 'list-item' && getComputedStyle(e, '::after').content === 'none' && getComputedStyle(e).textDecorationLine !== 'underline').map((e) => e.textContent.slice(0, 40)));
      if (x.over > 0 || x.petit.length || x.muets.length) bad.push([n, x]);
      if (shots) await p.screenshot({ path: `${shots}/${n}-${w}-${dark ? 'sombre' : 'clair'}.png`, fullPage: true });
    };
    const n = (s) => p.locator(s).count(), exige = (q, v) => { if (!v) bad.push(q); };
    await p.goto(`${base}/#/metiers-apres`); await p.waitForSelector('#ap-out', { state: 'attached', timeout: 25000 }); await look('vide');
    exige('nothing listed before a choice', await n('.ap-f') === 0);
    await p.fill('#ap-q', 'zqmedecine'); exige('no result said', /Aucun parcours/.test(await p.textContent('#ap-out')));
    await p.fill('#ap-q', 'médecine'); exige('one diploma opened', await n('.ap-f[open] .ap-m') > 0);
    await p.fill('#ap-q', 'droit'); await p.locator('.ap-f > summary').first().click(); await p.waitForSelector('.ap-f[open] .ap-m'); await look('droit');
    await p.evaluate(() => document.querySelectorAll('.ap-e:not([open]) > summary').forEach((e) => e.click()));
    await p.waitForTimeout(200); await look('etapes'); await p.fill('#ap-q', 'mpsi'); await p.waitForSelector('.ap-f'); if (!await n('.ap-f[open]')) await p.locator('.ap-f > summary').first().click(); await p.evaluate(() => document.querySelectorAll('.ap-e:not([open]) > summary').forEach((e) => e.click())); await p.waitForTimeout(200); const avant = await n('.ap-m'); await p.locator('[data-ap-plus]:visible').first().click(); exige('more jobs', await n('.ap-m') > avant);
    exige('the focus on the first new job', await p.evaluate(() => document.activeElement.matches('.ap-t')));
    await p.fill('#ap-q', 'boulanger'); exige('a job without studies', /parmi tous les métiers/.test(await p.textContent('#ap-out'))); await look('vers-les-metiers'); await p.fill('#ap-q', 'architecte'); exige('the school of architecture', /École d.architecture/.test(await p.textContent('#ap-out')) && await n('[data-ap-metiers]') === 1); await p.fill('#ap-q', 'psychologue'); exige('a word spelled right', /Psychologie/.test(await p.textContent('#ap-out')));
    await p.click('[data-ap-mode="metier"]'); exige('the word kept', await p.inputValue('#ap-q') === 'psychologue' && await n('.ap-m') > 0); await p.click('[data-ap-mode="parcours"]'); await p.fill('#ap-q', 'actuaire'); exige('the jobs offered', await n('[data-ap-metiers]') === 1); await p.click('[data-ap-metiers]'); exige('the job found', await n('.ap-m') > 0); await p.click('[data-ap-mode="parcours"]');
    await p.fill('#ap-q', ''); await p.click('[data-ap-type="licence"]'); exige('twenty at a time', await n('.ap-f') === 20); await look('licences');
    await p.click('[data-ap-suite]'); exige('forty', await n('.ap-f') === 40); await p.click('[data-ap-type="ecoles"]'); exige('a school first', /École d.ingénieurs/.test(await p.textContent('#ap-out'))); await p.fill('#ap-q', 'droit'); await p.locator('#ap-out [data-ap-type]').click(); exige('focus kept', await p.evaluate(() => document.activeElement !== document.body)); exige('out of the type', await n('.ap-f') > 1 && await p.locator('#ap-types').isHidden());
    await p.click('[data-ap-mode="metier"]'); await p.fill('#ap-q', 'architecte'); exige('jobs and their diplomas', await n('.ap-m') > 0 && await n('.ap-v a') > 0); await look('metier');
    await p.goto(`${base}/#/metiers-apres/${cod}`); await p.waitForSelector('.ap-f', { timeout: 20000 }); exige('the formation’s own diploma', /Le parcours de cette formation/.test(await p.textContent('#ap-seul'))); await look('formation');
    await p.goto(`${base}/#/metiers-apres/licence-droit`); await p.waitForSelector('.ap-f[open] .ap-m', { timeout: 20000 }); exige('its own address', /Le parcours choisi/.test(await p.textContent('#ap-seul')) && /Droit/.test(await p.title())); exige('a job above the tab bar', await p.evaluate(() => document.querySelector('.ap-m').getBoundingClientRect().top < 776)); await look('choisi');
    await p.fill('[data-ap-filtre]', 'zzz'); await p.waitForTimeout(600); exige('nothing found, said aloud', /Aucun métier/.test(await p.textContent('#ap-dit')));
    await p.fill('[data-ap-filtre]', 'notaire'); exige('the search inside', await n('.ap-m') > 0 && await n('.ap-m') < 5); await p.locator('.ap-m > .ap-t').first().click(); await p.waitForFunction(() => location.hash.startsWith('#/metiers/')); await p.waitForTimeout(700);
    await p.goBack(); await p.waitForSelector('[data-ap-filtre]', { timeout: 15000 }); exige('the way back', await p.inputValue('[data-ap-filtre]') === 'notaire' && await n('.ap-m') < 5);
    await p.goto(`${base}/#/metiers-apres/%3Cimg%3E`); await p.waitForTimeout(400); exige('a wrong address', await n('#ap') === 0);
    await p.goto(`${base}/#/metiers-apres/licence-droit-ancien-nom`); await p.waitForSelector('#ap'); exige('an address that changed', /a changé d.adresse/.test(await p.textContent('#ap')) && await p.inputValue('#ap-q') === '');
    await p.goto(`${base}/#/metiers-apres/droit-licence`); await p.waitForFunction(() => /a changé d.adresse/.test(document.querySelector('#ap')?.textContent || '') && document.querySelector('#ap-q').value === 'droit licence', null, { timeout: 8000 }).catch(() => bad.push('the words of a lost address that find something'));
    await p.goto(`${base}/#/metiers-apres`); await p.waitForSelector('#ap-out', { state: 'attached' }); await p.fill('#ap-q', 'boulanger'); await p.click('[data-ap-tout]'); await p.waitForSelector('#mq'); exige('the word follows', await p.inputValue('#mq') === 'boulanger');
    const d = await c.newPage(); await d.addInitScript(() => { localStorage.setItem('voeux', '["2010","999999999"]'); localStorage.setItem('voeuxApp', '["2037"]'); }); await d.goto(`${base}/#/metiers-apres`); await d.waitForSelector('.ap-f', { timeout: 20000 });
    const mes = await d.textContent('#ap-out'); exige('the diplomas of the vœux, apprenticeships included', /Les parcours de vos vœux/.test(mes) && await d.locator('#ap-out .ap-f').count() === 2 && /Une formation de vos vœux n.est pas dans cette page/.test(mes)); await d.close();
    const v = await c.newPage(); await v.addInitScript((x) => localStorage.setItem('voeux', x), JSON.stringify([cod])); await v.route('**/api/metiers-apres/codes', (r) => r.fulfill({ status: 503, body: '{}' }));
    await v.goto(`${base}/#/metiers-apres/${cod}`); await v.waitForSelector('#ap-out', { state: 'attached', timeout: 20000 }); const panne = await v.textContent('#ap-out'); exige('a failure is not an absence', /n.a pas pu être chargé/.test(panne) && !/ne relions pas/.test(panne)); await v.close();
    await p.goto(`${base}/#/metiers-apres/licence-droit`); await p.waitForSelector('#ap-seul .ap-f'); await p.click('[data-ap-mode="metier"]'); await p.fill('#ap-q', 'notaire'); exige('the list said whole', (await p.textContent('#ap-out')).split('incomplète').length === 2);
    await p.locator('#ap-out .ap-v a[href="#/metiers-apres/licence-droit"]').first().click(); await p.waitForTimeout(300); exige('a tap on the diploma already shown does nothing', await p.evaluate(() => { const s = document.querySelector('#ap-seul summary'), b = s.getBoundingClientRect(); return document.activeElement === s && b.top > 0 && b.bottom < innerHeight; }));
    await p.goto(`${base}/#/metiers-apres`); await p.waitForSelector('#ap-out', { state: 'attached' }); await p.click('[data-ap-mode="metier"]'); await p.fill('#ap-q', 'notaire'); await p.locator('#ap-out .ap-m', { has: p.locator('a[href="#/metiers/MET.558"]') }).locator('.ap-v a[href="#/metiers-apres/licence-droit"]').click(); await p.waitForSelector('#ap-seul .ap-e'); exige('the job looked for is in the step shown open', await p.locator('#ap-seul .ap-e[open] a[href="#/metiers/MET.558"]').count() === 1 && await p.locator('#ap-seul .ap-e[open]').count() === 1);
    await p.goto(`${base}/#/metiers-apres`); await p.waitForSelector('#ap-out', { state: 'attached' }); await p.click('[data-ap-type="licence"]'); await p.waitForTimeout(600); await p.click('[data-ap-mode="metier"]'); await p.waitForTimeout(600);
    exige('an old count said aloud', await p.textContent('#ap-dit') === ''); exige('a way on for who has no idea', await n('#ap-out a[href="#/metiers"]') === 1); await p.fill('#ap-q', 'graphiste'); exige('the usual name of a job', await n('.ap-m') > 0 && /proches de ce mot/.test(await p.textContent('#ap-out'))); await look('graphiste');
    if (req.some((u) => /boulanger|graphiste|architecte|zqmedecine|actuaire|droit/i.test(decodeURIComponent(u)))) bad.push('what is typed left the browser');
    out.push({ w, dark, err, bad }); await c.close(); }
  await b.close(); console.log(JSON.stringify(out)); })();
"""


@check("MA6 the page in a browser: phone light and dark, computer; search, both starting points, what is typed never leaves the browser, no JS error")
def ma6(url: str | bool, con, shots: str = "", db: Path = ROOT / "data" / "suptracker.duckdb") -> tuple[list, str]:
    if not url:
        return [], "skipped (no --browser)"
    if url is True:      # the night's run and the pull request's job: no address given, the red team starts the site itself
        srv, base = server(db)
        try:
            return ma6(base, con, shots)
        finally:
            srv.terminate()
    cod = "1"
    if con is not None:
        ap = module(SRC.read_text(encoding="utf-8"))
        i = next(k for k, f in enumerate(ap.payload(con)["familles"]) if f[0] == "Licence" and "Droit" in f[1])
        cod = ap.codes(con)["lignes"][i][0]
    probe = ROOT / ".apres_probe.js"
    probe.write_text(BROWSER, encoding="utf-8")
    try:
        r = subprocess.run(["node", str(probe), url, str(cod), shots], capture_output=True, text=True, timeout=240)
    finally:
        probe.unlink()
    if r.returncode:
        return [r.stderr[-700:]], "crash"
    return [x for x in json.loads(r.stdout) if x["err"] or x["bad"]], "3 screens"


def run(real: bool = False, browser: str | bool = "", db: Path = DB, shots: str = "", checks: set | None = None) -> list[dict]:
    js, src, out, con = APP.read_text(encoding="utf-8"), SRC.read_text(encoding="utf-8"), [], None

    def add(name, bad, detail=""):
        out.append({"check": name, "ok": not bad, "detail": f"{detail} {bad[:3] if bad else ''}".strip()})
    ap = module(src)
    if real:
        import duckdb
        con = duckdb.connect(str(db), read_only=True)
    if checks == {"MA6"}:      # the browser job asks for its own check only: the others run in the test shards
        add(ma6.nom, *ma6(browser, con, shots, db=db))
        return out
    add("MA1 the step and the word", ma1(ap))
    if con is not None:
        add("MA2 every pair re-derived", *ma2(ap, con))
    add("MA3 the names and the search", ma3(js, *((ap.payload(con)["familles"], ap.payload(con)["metiers"]) if con is not None else ())))
    add("MA4 the page", ma4(js))
    add("MA5 the wiring", ma5(js))
    add(ma6.nom, *ma6(browser, con, shots, db=db))
    add("MA7 mutants", ma7(js, src, con), f"{len(MPY) + len(MJS) + (len(MREAL) if con is not None else 0)} tried")
    return out


def main() -> int:
    a = argparse.ArgumentParser()
    a.add_argument("--real", action="store_true")
    a.add_argument("--browser", nargs="?", const=True, default="")
    a.add_argument("--shots", default="")
    a.add_argument("--db", type=Path, default=DB)
    a = a.parse_args()
    res = run(a.real, a.browser, a.db, a.shots)
    for r in res:
        print("PASS" if r["ok"] else "FAIL", r["check"], "|", r["detail"][:1800])
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    raise SystemExit(main())
