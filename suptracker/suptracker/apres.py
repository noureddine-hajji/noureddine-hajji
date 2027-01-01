"""« Quels métiers après chaque parcours ? » (owner, 28 December 2026): the diplomas of Parcoursup, the jobs they lead to, and how the hiring
of young people in those jobs moved since 2019.

Nothing new is measured. A family of diplomas is a page of diplomes.py (as in « Je ne sais pas quoi faire »); its jobs are those whose job
page has a route starting there (parcours.servies); the hiring word is the one of the job page (embauches.py: the job's reviewed Insee
profession, twelve months against 2019). Every route of a job counts here, also the ones its page folds: that page opens the first
entries that gather 80 % of the places, which would leave a PTSI with 23 jobs beside an MPSI with 273.

A route is read here as « what is still to be studied after this diploma », which the job page does not say. So (independent review of 28 December
2026, 54/100): the last diploma of a route may BE the family's own (the orthophonists' certificate, the architects' diploma): « Avec ce diplôme »;
never « Avec ce diplôme » for a job whose level is above the diploma's; a route borrowed from a neighbouring job is left out, but for the doctors;
a target that is another school's own diploma is left out (HORS). A DN MADE is read by its own mention only.

Onisep's links have gaps and odd ends (66/100, same day). data/apres/paires.csv is the reviewed table that corrects them: one row per diploma and
job, with the step (or none), a short precision and the reason. data/apres/acces.csv gives the jobs no diploma of Parcoursup reaches one sentence
on the way in, written from Onisep's own text on the job.

Diplomas of one type leading to the very same jobs by the same steps are one line (the scientific prépas). A diploma Onisep links to no job
keeps a line that says so, and a job without a diploma too. A job without a sure figure stays in the list and says so.

Two parameter-less answers, built once per warehouse; what a student searches never leaves the browser. Families are listed by name and
jobs by title inside each step: never by a hiring figure, a demand or a salary."""
from __future__ import annotations

import csv
import json
import logging
import re
from functools import lru_cache
from urllib.parse import quote, urlencode

from . import carte as CA
from . import config
from . import diplomes as D
from . import embauches as EM
from . import interets as IN
from . import metiers as MT
from . import parcours as PA
from .onisep import fold

# what comes between the family's diploma and the job, read on the LAST Onisep diploma of the route: (key, label regex, words shown)
ETAPES = [
    ("sante", r"docteur en (medecine|pharmacie|chirurgie dentaire)|sage femme|maieutique|veterinaire|masseur kinesitherapeute", "Après des études de santé"),
    ("licpro", r"^licence professionnelle|^licence pro\b", "Après une licence professionnelle"),
    ("master", r"^master|^diplome national de master|^du diplome de juriste conseil d entreprise", "Après un master"),
    ("inge", r"diplome d ingenieur|^ingenieur|^formation d ingenieur", "Après un diplôme d'ingénieur"),
    ("commerce", r"ecole de commerce|management|^programme grande ecole|\bgrade de master\b.*commerce", "Après une école de commerce"),
    ("licence", r"^licence|^but\b|^bachelor", "Après une licence"),
]
FIXES = {"direct": "Avec ce diplôme", "concours": "Par concours, dès la troisième année de licence", "suite": "Après d'autres études ensuite", "autre": "Après une école ou un diplôme spécialisé"}
CLES = ["direct", "licpro", "licence", "inge", "commerce", "master", "concours", "sante", "suite", "autre"]      # the order of the steps on the page
TITRES = {**FIXES, **{k: t for k, _rx, t in ETAPES}}
NIVEAUX = {"licpro": 3, "licence": 3, "inge": 5, "commerce": 5, "master": 5}      # years after the bac: a job open earlier says so
# the last diploma of the route is the one the family itself prepares, by rule of parcours.py: (family's type, label)
PROPRE = {"ingenieur": (r"^ecoles d ingenieurs", r"(?!ingenieur du controle de la navigation|ingenierie des systemes electroniques de la securite)"), "commerce": (r"^ecoles de commerce", r""),
          "veterinaire": (r"veterinaires", r""), "iep": (r"", r""),
          "architecture": (r"", r"^diplome (d etat d architecte|d etudes en architecture|d architecte de l institut national des sciences appliquees)"),
          "comptabilite": (r"", r"^diplome de comptabilite et de gestion"), "art": (r"", r"^diplome national (superieur d arts plastiques|d art\b)")}
# not a way after this diploma, reviewed: the diploma of another school, open to others, or a lower one (rule -> labels KEPT)
HORS = {"art": r"^diplome national (superieur d arts plastiques|d art\b)|^createur industriel|^designer textile|.*superieur de l ecole nationale superieure des arts decoratifs",
        "comptabilite": r"^diplome (de|superieur de) comptabilite|^master", "architecture": r"(?!architecte internet|architecte d interieur|diplome de l ecole superieure d architecture des jardins)",
        "dnmade": r"^dn made"}
# years after the bac of a family's diploma, by type; 3 when it is not written here (licence, BUT, DCG, DN MADE, most health diplomas)
ANNEES = [(r"^bts|^deust", 2), (r"^certificats de specialisation|^formations aux metiers du sport|^formations preparatoires", 1), (r"^ecoles d ingenieurs|^ecoles de commerce|^sciences po|cursus master|bac 5\b", 5), (r"veterinaires", 6)]
STAPS = "activites physiques et sportives"      # a master of STAPS is not a master of physics
# recruited by a competition: Onisep's own « accès » text says it of the job itself, reviewed one by one. 2: a teachers' competition open from the
# third year of a licence
CONCOURS = {**{f"MET.{n}": 1 for n in (1, 122, 136, 164, 277, 361, 423, 427, 431, 44, 441, 472, 474, 515, 518, 59, 615, 634, 687, 688, 691, 692, 71, 712, 72, 769, 776, 786, 7987, 805, 807,
                                       8100, 880, 891, 91, 191)}, **{f"MET.{n}": 2 for n in (51, 557, 85, 890, 278)}, "MET.43": 3}
NIVEAU = {"MET.26": "bac + 5 selon l'Onisep, souvent moins en pratique",      # reviewed: a BTS or a BUT of the building trade leads there (CIDJ)
          "MET.71": "bac, souvent bac + 2 en pratique",                             # reviewed: Onisep's own text opens on it, its level field says CAP
          "MET.878": "bac + 5 selon l'Onisep, parfois bac + 3"}                  # reviewed: Onisep's own text says so for the smaller firms
COMMERCE = "Écoles de commerce et de management"      # one entry of the job pages, three diplomas: in three, four or five years
MOTS = ("nettement_moins", "moins", "autant_moins", "autant", "autant_plus", "plus", "nettement_plus")      # every word of embauches.mot, from less to more
MEMES = 10          # from ten jobs on, two diplomas of one type with the very same jobs are one line
_PAYLOAD: dict = {}


def annees(fam: tuple) -> int:
    t = fold(f"{fam[0]} {fam[1] or ''}")
    return 5 if "orthophoniste" in t else next((n for rx, n in ANNEES if re.search(rx, t)), 3)


def etape(route: dict, fam: tuple, rang: int | None, metier: str = "") -> str | None:
    """The step between a family's diploma and a job (its level: `rang`); None when the route is not one for this diploma."""
    regle, etapes = route.get("regle") or "", route["etapes"]
    if route.get("comment") == "voisin":                       # Onisep links no diploma to this job: borrowed from a neighbour. A doctor's is not
        return "sante" if fam[0].startswith("Licence Portail") and (rang or 0) >= 8 else None
    if not etapes:
        k = "direct"
    else:
        lab, un = fold(etapes[-1]["libelle"]), fold(etapes[0]["libelle"])
        if regle in HORS and not re.match(HORS[regle], un):
            return None
        type_rx, lab_rx = PROPRE.get(regle, (None, None))
        if (regle == "dnmade" and un != f"dn made mention {fold(fam[1] or '')}") or (regle.startswith("master:") and STAPS in un and STAPS not in fold(fam[1] or "")):
            return None
        if lab.startswith("dn made") or regle.startswith("para_") or (type_rx is not None and re.search(type_rx, fold(fam[0])) and re.match(lab_rx, lab)):
            k = "direct"
        elif regle in ("ingenieur", "commerce") and not fold(fam[0]).startswith("ecoles d"):
            k = "inge" if regle == "ingenieur" else "commerce"
        else:
            k = next((k for k, rx, _t in ETAPES if re.search(rx, lab)), "autre")
    if k == "direct" and (rang or 0) > annees(fam):
        return "suite"
    return k


def _csv(nom: str) -> list[dict]:
    with open(config.REPO_DATA / "apres" / nom, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


@lru_cache(maxsize=1)
def paires() -> dict:
    """{(type, group, job): (step or None, precision)}: the reviewed table, which has the last word."""
    return {(r["diplome"], r["groupe"] or None, r["met_id"]): (r["etape"] or None, r["precision"]) for r in _csv("paires.csv")}


@lru_cache(maxsize=1)
def acces() -> dict:
    return {r["met_id"]: r["phrase"] for r in _csv("acces.csv")}


def _embauche(mid: str) -> list | str | None:
    """[words in the order of the scale, fragile, public employers left out, own account left out] of a job (the shares are said by the job page),
    or why it has no figure (embauches.SANS)."""
    e = EM.for_metier(mid)
    if not e or not e["professions"]:
        return e["sans"] if e else None
    mots = [MOTS.index(e["palier"])] if e["palier"] else sorted({MOTS.index(p["palier"]) for p in e["professions"]})      # the job page's one word
    return [mots, int(any(p["petite"] for p in e["professions"])), int(bool(e["public"])), int(bool(e["compte"]))]


def _mots(r) -> str:
    """The words of the job's other names (Onisep's synonyms) that its title does not hold: « assistante sociale », « instituteur »."""
    titre = set(fold(r[6]).split())
    return " ".join(dict.fromkeys(w for lab in r[5] if "/" not in lab for w in fold(lab).split() if w not in titre))


def _formations(con) -> dict:
    """{(type, group): the formation codes the search page lists under it}: the ministry's campaign, the new ones of the map and the
    apprenticeships, so that the number of a line is the number its link opens. (type, None): the whole type."""
    out: dict = {}
    for d, rows in CA.once(CA._LAYER, CA._fingerprint(con), lambda: CA._layer(con))[0].items():
        for x in rows:
            for g in {x["groupe"], x.get("groupe2")} - {None} | {None}:
                out.setdefault((d, g), set()).add(int(x["cod_aff_form"]))
    return out


def _lien(d: str, groupes: list) -> str:
    """The search page with every group of a line ticked, and no other."""
    return "/#/recherche/" + quote(urlencode([("d", d)] + [("m", f"{d}::{g}") for g in groupes]), safe="") if groupes else IN.type_link(d)


def _commerce(con, fam: dict, notes: dict, rang: dict) -> None:
    """The one entry « Écoles de commerce » as its diplomas: a job above the years of a bachelor is after a master (85/100, 28 December 2026:
    « Trader » was « directly » after a school of which three formations in four stop at bac + 4)."""
    tous = fam.get((COMMERCE, None))
    ans = {p["groupe"]: int(m[1]) for p in D._cat(con)["pages"].values() if p["diplome"] == COMMERCE and (m := re.search(r"Bac \+ (\d)$", p["groupe"]))}
    if not tous or not ans:
        return
    del fam[(COMMERCE, None)]
    for g, n in ans.items():
        fam[(COMMERCE, g)] = {m: CLES.index("master") if CLES[k] == "direct" and (rang.get(m) or 0) > n else k for m, k in tous.items()}
        notes.update({((COMMERCE, g), m): notes[((COMMERCE, None), m)] for m in tous if ((COMMERCE, None), m) in notes})


def _lignes(con) -> tuple[dict, dict, dict, dict]:
    """({family: {job: step}}, {family: its row}, {job: its row}, {(family, job): precision}): what the page shows, before it is laid out."""
    of, frows = IN._familles(con)[:2]
    rows = {r[0]: r for r in MT.catalogue(con)["rows"]}
    rang = dict(con.execute("SELECT met_id, niveau_rang FROM core.onisep_metier").fetchall())
    neuves = PA.carte_codes(con)[0]
    fam: dict = {}
    notes: dict = {}
    for mid, st, data in con.execute("SELECT met_id, statut, data FROM core.parcours_metier ORDER BY met_id").fetchall():
        for r in PA.servies(st, json.loads(data), neuves)[1]:
            for f in of.get(r["entree"], []):
                k = etape(r, f, rang.get(mid), mid)
                if k is not None:
                    j, n = fam.setdefault(f, {}), CLES.index(k)
                    if n < j.get(mid, 99):                                    # the shortest way
                        j[mid] = n
                        notes[(f, mid)] = f"Diplôme ensuite : {r['etapes'][-1]['libelle'].strip()}." if k == "autre" else ""
    for (d, g, mid), (k, mot) in paires().items():
        f = (d, g)
        if k is None:
            fam.get(f, {}).pop(mid, None)
        elif mid in rows:
            fam.setdefault(f, {})[mid] = CLES.index(k)
            notes[(f, mid)] = mot
    _commerce(con, fam, notes, rang)
    return {f: j for f, j in fam.items() if j}, frows, rows, {k: v for k, v in notes.items() if v}


def _vides(con, fam: dict) -> dict:
    """{(type, group): formations} of the diplomas Onisep links to no job (khâgnes, « FCIL »...)."""
    out = {}
    for p in D._cat(con)["pages"].values():
        k = (p["diplome"], p["groupe"])
        if k not in fam and (k[0], None) not in fam and _simple(k, fam) == k:
            out[k] = p["n"]
    return out


def _simple(k: tuple, fam: dict) -> tuple:
    """A double licence leads where its licence leads: the line of that licence, when there is one."""
    if k[0] == "Double licence":
        return next((f for f in fam if f[0] == "Licence" and f[1] and fold(f[1]) == fold(k[1] or "")), k)
    return k


def _build(con) -> dict:
    cat = MT.catalogue(con)
    if not cat.get("rows") or not PA.ON._has(con, "parcours_metier"):
        return {"familles": [], "metiers": {}}
    (fam, frows, rows, notes), forms = _lignes(con), _formations(con)
    for p in D._cat(con)["pages"].values():                # a diploma only the reviewed table links to a job
        frows.setdefault((p["diplome"], p["groupe"]), {"n_formations": p["n"]})
    # the reviewed table may name a diploma the data no longer hold (30 December 2026: the newest map lost, the whole page answered 500)
    absents = [f for f in fam if f not in frows and f not in forms]
    # the jobs a diploma leads to, in the table or in Onisep's routes: « l'Onisep ne relie aucun parcours » would be false of them, whatever the data lost
    relies = {m for f in absents for m in fam[f]} | {m for (m,) in con.execute("SELECT met_id FROM core.parcours_metier WHERE statut = 'postbac'").fetchall()}
    for f in absents:
        logging.getLogger("suptracker").error("jobs after a diploma: %s is not in the data, left out of the page", " / ".join(x for x in f if x))
        del fam[f]
    rang = dict(con.execute("SELECT met_id, niveau_rang FROM core.onisep_metier").fetchall())
    used = {m for j in fam.values() for m in j}
    # a job that needs studies and that no diploma reaches here still answers to its name: « l'Onisep ne relie aucun diplôme »
    sans = {m for m, n in rang.items() if (n or 0) >= 2 and m in rows} - used
    sans -= {m for m in relies if m not in acces()}
    metiers = {m: [rows[m][6], NIVEAU.get(m, rows[m][2]), int(rows[m][7] == "sans_postbac"), _embauche(m), CONCOURS.get(m, 0), rang.get(m) or 0, acces().get(m, "") if m in sans or CONCOURS.get(m, 0) < 2 else "", _mots(rows[m])] for m in sorted(used | sans)}
    lignes: dict = {}
    for f in fam:
        g: dict = {}
        for m, k in fam[f].items():
            g.setdefault(k, []).append(m)
        e = [[k, sorted(g[k], key=lambda m: (fold(rows[m][6]), m))] for k in sorted(g)]
        mots = {m: notes[(f, m)] for m in sorted(fam[f]) if (f, m) in notes}
        lignes.setdefault((f[0], json.dumps([e, mots])) if len(fam[f]) >= MEMES else f, []).append((f, e, mots))
    familles = []
    combien = lambda d, gs, defaut: len(set().union(*(forms.get((d, g), set()) for g in gs or [None]))) or defaut  # noqa: E731
    for fs in lignes.values():
        fs.sort(key=lambda x: (CA.sort_key(x[0][1] or ""), x[0][1] or ""))
        f, e, mots = fs[0]
        gs = [g[0][1] for g in fs if g[0][1]]
        familles.append([f[0], gs, _lien(f[0], gs), combien(f[0], gs, sum(frows[g[0]]["n_formations"] for g in fs if g[0] in frows)), e, mots])
    familles += [[d, [g], _lien(d, [g]), combien(d, [g], n), [], {}] for (d, g), n in _vides(con, fam).items()]
    familles.sort(key=lambda f: (CA.sort_key(f[0]), CA.sort_key((f[1] or [""])[0]), f[1]))
    return {**EM.dates(), "cles": CLES, "etapes": [TITRES[k] for k in CLES], "niveaux": [NIVEAUX.get(k, 0) for k in CLES], "familles": familles, "metiers": metiers,
            "fields": {"familles": ["diplome", "groupes", "recherche", "n_formations", "etapes", "precisions"],
                       "metiers": ["titre", "niveau", "sans_postbac", "embauche", "concours", "annees", "acces", "mots"]}}


def payload(con) -> dict:
    return CA.once(_PAYLOAD, CA._fingerprint(con), lambda: _build(con))


_CODES: dict = {}


def codes(con) -> dict:
    """{'lignes': [[formation codes, each as the gap to the one before], ...]}, one list per line of payload(), sent whole: the page finds the
    student's own vœux without sending them. PASS and L.AS lead to the health studies' line as well (the LPS replaces them)."""
    def build():
        fams = payload(con)["familles"]
        pos = {(f[0], g): i for i, f in enumerate(fams) for g in f[1] or [None]}
        pleines = {k for k, i in pos.items() if fams[i][4]}      # a double licence with its own jobs keeps its formations
        cat, neuves = D._cat(con), PA.carte_codes(con)[0]
        out: list = [set() for _ in fams]
        for c, pages in cat["by_cod"].items():
            for p in pages:
                k = _simple((p["diplome"], p["groupe"]), pos) if (p["diplome"], p["groupe"]) not in pleines else (p["diplome"], p["groupe"])
                i = pos.get(k, pos.get((k[0], None)))
                if i is not None:
                    out[i].add(int(c))
        for k, cods in _formations(con).items():           # the new formations of the map and the apprenticeships, which a student saves too
            i = pos.get(k if k in pleines else _simple(k, pos), pos.get((k[0], None)))
            if i is not None:
                out[i] |= cods
        par = [(PA.CARTE_ENTREES[e], cods) for e, cods in neuves.items()]
        lps = PA.CARTE_ENTREES[PA.LPS_KEY]
        for e in PA.LPS_REMPLACEES:
            sql, args = PA.entry_codes_sql(e)
            par.append((lps, [r[0] for r in con.execute(sql, [cat["session"]] + args).fetchall()]))
        for e, cods in par:
            i = pos.get((e["diplome"], e["groupe"]))
            if i is not None:
                out[i].update(int(c) for c in cods)
        return {"lignes": [[b - a for a, b in zip([0] + v, v)] for v in (sorted(x) for x in out)]}
    return CA.once(_CODES, CA._fingerprint(con), build)
