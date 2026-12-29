"""Student-grade formation search.

An in-memory index over the latest campaign of every lineage (about 15k documents),
built once per warehouse. A query goes through five steps:

1. Normalisation, applied identically to documents and queries: accents and case are
   folded, dotted acronyms are collapsed ("I.U.T" -> "iut"), "st"/"ste" become
   "saint"/"sainte", and plurals and feminine forms are lightly stemmed
   ("infirmières" -> "infirmier").
2. Phrases: student phrasings ("sciences po", "prépa HEC", "école d'ingé") become
   single tag tokens. Documents carry the same tags, derived deterministically from
   their official labels (NDRC, GEA, MPSI, hypokhâgne, ...).
3. Place: the longest town / département / académie / region name in the query
   becomes a filter instead of a free-text word.
4. Matching: every remaining term must match (exact, then prefix, then one or two
   typos). Terms are weighted by field (tag > label > establishment > place) and by
   IDF. If nothing matches all terms, the weakest term is dropped and the results are
   flagged as partial.
5. Notes: professions entered through another programme (médecine, kiné,
   sage-femme, ...) return those programmes with an explanation, never a fabricated
   "kiné" formation.

Ranking never uses selectivity or prestige; ties break on the label, then the
establishment name.
"""
from __future__ import annotations

import bisect
import hashlib
from pathlib import Path
import math
import re
import threading
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from functools import lru_cache

import duckdb

from . import carte_suivie as CS

MAX_QUERY_CHARS = 200
MAX_TERMS = 12

# --------------------------------------------------------------------------- normalisation
STOP = {"de", "la", "le", "les", "des", "du", "d", "l", "en", "et", "a", "au", "aux", "pour", "par",
        "sur", "un", "une", "avec", "dans", "ou", "je", "j", "veux", "voudrais", "faire", "aller",
        "post", "bac", "apres", "the", "of", "in", "or", "and", "to", "for"}
SOFT = {"formation", "ecole", "universite", "lycee", "etude", "cursus", "diplome", "filiere",
        "campus", "site", "institut", "faculte", "fac", "school", "university", "college",
        "parcour"}   # boost only; « Parcours : … » heads the options of 1 formation in 6, never its subject
TOKEN_SYNONYMS = {"st": "saint", "ste": "sainte", "inge": "ingenieur", "ingenieurs": "ingenieur",
                  "fac": "universite", "univ": "universite", "psy": "psycho", "eco": "economie",
                  "infos": "informatique", "idf": "ile de france"}


# Product audit (2026-11-10): the index was built in ~2 s at the first search of each instance (4 s measured on the live
# site, where the background warm-up gets no CPU between requests). Labels repeat across formations, so the pure text
# functions are memoised: the same results, an index built several times faster.
@lru_cache(maxsize=200_000)
def fold(s: str | None) -> str:
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\b((?:[a-z]\.){2,}[a-z]?)", lambda m: m.group(1).replace(".", ""), s)  # I.U.T -> iut
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return " ".join(TOKEN_SYNONYMS.get(t, t) for t in s.split())


@lru_cache(maxsize=200_000)
def stem(t: str) -> str:
    if len(t) > 5 and t.endswith("ieres"):
        return t[:-5] + "ier"          # infirmieres -> infirmier
    if len(t) > 4 and t.endswith("iere"):
        return t[:-4] + "ier"          # infirmiere -> infirmier
    if len(t) > 4 and t.endswith(("s", "x")) and not t.endswith("ss"):
        return t[:-1]
    return t


@lru_cache(maxsize=200_000)
def _tokens(s: str | None) -> tuple[str, ...]:
    return tuple(stem(t) for t in fold(s).split())


def tokens(s: str | None) -> list[str]:
    return list(_tokens(s))


# --------------------------------------------------------------------------- phrases & tags
# Query phrases -> tag token (applied on the folded query, longest first).
PHRASES = {
    "sciences po": "t_scpo", "science po": "t_scpo", "sc po": "t_scpo", "iep": "t_scpo",
    "institut d etudes politiques": "t_scpo",
    "prepa hec": "t_ecg", "prepa ecg": "t_ecg", "prepa commerce": "t_ecg", "prepa eco": "t_ecg",
    "prepa ece": "t_ecg", "prepa ecs": "t_ecg", "hec": "t_ecg", "ecg": "t_ecg",
    "prepa litteraire": "t_cpgel", "hypokhagne": "t_cpgel", "khagne": "t_cpgel", "hypokhagnes": "t_cpgel",
    "prepa veto": "t_bcpst", "prepa veterinaire": "t_bcpst", "prepa agro": "t_bcpst", "prepa bio": "t_bcpst",
    "prepa scientifique": "t_cpges", "prepa science": "t_cpges", "prepa": "t_cpge", "cpge": "t_cpge",
    "ecole de commerce": "t_ecom", "ecole commerce": "t_ecom", "business school": "t_ecom",
    "ecole d ingenieur": "t_eing", "ecole ingenieur": "t_eing", "ingenieur post bac": "t_eing",
    "sage femme": "t_maieutique", "sages femmes": "t_maieutique", "maieutique": "t_maieutique",
    "medecine": "t_mmopk", "pharmacie": "t_mmopk", "dentaire": "t_mmopk", "odontologie": "t_mmopk",
    # audit 10, PR 3: the job's usual names lead to the licence that prepares it (« Licence - Professorat des Ecoles »)
    "professeur des ecoles": "professorat ecoles", "professeure des ecoles": "professorat ecoles", "prof des ecoles": "professorat ecoles",
    "professeur d ecole": "professorat ecoles", "instituteur": "professorat ecoles", "institutrice": "professorat ecoles",
    "instit": "professorat ecoles", "maitre d ecole": "professorat ecoles", "maitresse d ecole": "professorat ecoles",
    "lps": "t_lps", "licence portail sante": "t_lps", "l as": "t_las",
    "kine": "t_kine", "kinesitherapie": "t_kine", "kinesitherapeute": "t_kine", "masseur kinesitherapeute": "t_kine",
    "infirmier": "t_ifsi", "infirmiere": "t_ifsi", "ifsi": "t_ifsi", "soins infirmiers": "t_ifsi",
    "info com": "t_infocom", "infocom": "t_infocom",
    "dn made": "t_dnmade", "dnmade": "t_dnmade",
    "veterinaire": "t_veto", "veto": "t_veto",
    "orthophonie": "t_ortho", "orthophoniste": "t_ortho",
    "archi": "t_archi",
    # a few English queries from international students
    "law": "droit", "computer science": "informatique", "business school": "t_ecom", "business": "t_ecom",
    "nursing": "t_ifsi", "nurse": "t_ifsi", "medicine": "t_mmopk", "psychology": "psychologie",
    "engineering": "t_eing", "engineering school": "t_eing", "economics": "economie", "mathematics": "mathematiques", "maths": "mathematiques",
    "math": "mathematiques", "physics": "physique", "chemistry": "chimie", "biology": "biologie",
    "history": "histoire", "philosophy": "philosophie", "sociology": "sociologie", "sport": "t_staps",
}
# PR T6 (owner, 2026-12-03): the former names of two BTS, still said by families (« BTS MUC », « BTS NRC »): the same tags
PHRASES.update({"muc": "t_mco", "management des unites commerciales": "t_mco", "nrc": "t_ndrc",
                "negociation et relation client": "t_ndrc", "negociation relation client": "t_ndrc"})
for _acr in ("ndrc", "mco", "sio", "gpme", "sam", "ciel", "cg", "gea", "tc", "geii", "gmp", "mmi", "rt", "qlio",
             "gaco", "cj", "mlt", "sd", "gb", "gccd", "hse", "mp", "sgm", "gim", "cs", "mpsi", "pcsi", "ptsi",
             "bcpst", "mp2i", "tsi", "ect", "pass", "las", "staps", "aes", "lea", "llcer", "miashs", "mass",
             "dcg", "cmi", "cpes", "cupge", "but", "bts", "iut", "dut", "deust", "bpjeps", "licence"):
    PHRASES.setdefault(_acr, "t_" + _acr)

# Document tags: (tag tokens, field, regex on the folded field). Deterministic, from labels.
TAG_RULES: tuple[tuple[str, str, str], ...] = (
    ("t_ndrc", "fil", r"negociation et digitalisation"),
    ("t_mco", "fil", r"management commercial operationnel"),
    ("t_sio", "fil", r"services informatiques aux organisations"),
    ("t_gpme", "fil", r"gestion de la pme"),
    ("t_sam", "fil", r"support a l action manageriale"),
    ("t_ciel", "fil", r"cybersecurite informatique et reseaux"),
    # « Comptabilité – Gestion » (a dash, 2027 map: eight CNAM double diplomas) is the same BTS
    ("t_cg", "fil", r"^comptabilite et gestion|^comptabilite gestion"),
    ("t_gea", "fil", r"gestion des entreprises et des administrations"),
    ("t_tc", "fil", r"techniques de commercialisation"),
    ("t_geii", "fil", r"genie electrique et informatique industrielle"),
    ("t_gmp", "fil", r"genie mecanique et productique"),
    ("t_mmi", "fil", r"metiers du multimedia et de l internet"),
    ("t_rt", "fil", r"reseaux et telecommunications"),
    ("t_qlio", "fil", r"qualite logistique industrielle"),
    ("t_gaco", "fil", r"gestion administrative et commerciale des organisations"),
    ("t_cj", "fil", r"carrieres juridiques"),
    ("t_cs", "fil", r"carrieres sociales"),
    ("t_mlt", "fil", r"management de la logistique et des transports"),
    ("t_sd", "fil", r"science des donnees"),
    ("t_gb", "fil", r"genie biologique"),
    ("t_gccd", "fil", r"genie civil"),
    ("t_hse", "fil", r"hygiene securite environnement"),
    ("t_mp", "fil", r"^mesures physiques"),
    ("t_sgm", "fil", r"science et genie des materiaux"),
    ("t_gim", "fil", r"genie industriel et maintenance"),
    ("t_infocom", "fil", r"^information communication|^information et communication"),
    ("t_mpsi", "fil", r"^mpsi$"), ("t_pcsi", "fil", r"^pcsi$"), ("t_ptsi", "fil", r"^ptsi$"),
    ("t_bcpst", "fil", r"^bcpst"), ("t_mp2i", "fil", r"^mp2i$"), ("t_tsi", "fil", r"^tsi$"),
    ("t_cpge", "fili", r"^cpge$"),
    ("t_ecg", "fil", r"^ecg "), ("t_ect", "fil", r"^ect "),
    ("t_cpges", "form", r"classe preparatoire scientifique"),
    ("t_cpgel", "form", r"classe preparatoire litteraire"),
    ("t_scpo", "fil", r"^sciences po instituts d etudes politiques"),
    ("t_ecom", "fili", r"^ecole de commerce$"),
    ("t_eing", "fili", r"^ecole d ingenieur$"),
    ("t_ifsi", "fili", r"^ifsi$"),
    ("t_pass t_mmopk t_maieutique t_kine", "fili", r"^pass$"),
    ("t_las t_mmopk t_maieutique t_kine", "fili", r"^licence las$"),
    # owner, 2026-12-22: from the 2027 intake the « Licence Portail Santé » replaces PASS and L.AS (Parcoursup's official page): the
    # words of the health studies, and PASS / L.AS themselves, find it by its name (new on the 2027 map: no figure, offer_terms)
    ("t_lps t_pass t_las t_mmopk t_maieutique t_kine", "fil", r"licence portail sante"),
    ("t_staps t_kine", "fil", r"sciences et techniques des activites physiques et sportives"),
    ("t_aes", "fil", r"^administration economique et sociale$"),
    ("t_lea", "fil", r"^langues etrangeres appliquees$"),
    ("t_llcer", "fil", r"^langues litteratures et civilisations etrangeres"),
    ("t_miashs t_mass", "fil", r"^mathematiques et informatique appliquees aux sciences humaines"),
    ("t_dcg", "form", r"^dcg$"), ("t_dnmade", "form", r"^dn made$"), ("t_cmi", "form", r"^c m i|cursus master en ingenierie"),
    ("t_cpes", "form", r"^cpes$"), ("t_cupge", "form", r"^cupge"), ("t_deust", "form", r"^deust$"),
    ("t_bpjeps", "form", r"^bpjeps$"),
    ("t_veto", "form", r"ecoles veterinaires"),
    ("t_ortho", "fil", r"orthophoniste"),
    ("t_archi", "fil", r"architecture"),
    # PR T6: the formations of sales and trade (a concept tag, reached only through CONCEPTS below, never typed)
    ("t_vente", "fil", r"management commercial operationnel|negociation et digitalisation|commerce international|"
                       r"commercialisation|technico commercial|vendeur conseil|conseil vente a distance"),
    ("t_but t_iut t_dut", "fili", r"^but$"), ("t_bts", "fili", r"^bts$"),
    ("t_licence", "fili", r"^licence"),
)

# PR T6 (owner, 2026-12-03): « vente » and « commerce » named no label of the BTS MCO or NDRC, so « BTS vente » dropped the word
# and listed every BTS, industrial ones first. A word of CONCEPTS (stemmed) keeps every formation its own text matches and ADDS
# its concept's formations (TAG_RULES), weighed as a match in the formation's title; the chip says it (« Mot compris : vente →
# vente et commerce »). Never fuzzy, never a replacement: the word's own matches (« école de commerce ») stay.
CONCEPTS = {"vente": "t_vente", "vendre": "t_vente", "vendeur": "t_vente", "vendeuse": "t_vente", "commerce": "t_vente",
            "commercial": "t_vente", "commerciale": "t_vente", "commerciau": "t_vente"}
CONCEPT_SAID = {"t_vente": "vente et commerce"}

# owner, 2026-12-22 (« utilise le texte proposé »; source: Parcoursup, « Comment accéder aux études de santé ? La Licence Portail
# Santé (LPS) », updated 10 December 2026, kept in data/sources)
LPS_REMPLACE = "À la rentrée 2027, la Licence Portail Santé (LPS) remplace le PASS et les L.AS."
# Professions entered through another programme: explained, never invented.
NOTES = {
    "t_mmopk": (LPS_REMPLACE + " On candidate en médecine, pharmacie, odontologie (dentaire) ou maïeutique (sage-femme) "
                "après cette première année. L'accès y reste sélectif."),
    "t_maieutique": (LPS_REMPLACE + " On candidate aux études de sage-femme (maïeutique) après cette première année. "
                     "L'accès y reste sélectif."),
    "t_pass": LPS_REMPLACE + " Cherchez la discipline qui vous convient : chaque LPS en associe une à la santé.",
    "t_las": LPS_REMPLACE + " Cherchez la discipline qui vous convient : chaque LPS en associe une à la santé.",
    "t_lps": LPS_REMPLACE + " Chaque LPS associe la santé à une autre discipline.",
    "t_veto": ("Depuis 2021, les quatre écoles nationales vétérinaires recrutent une partie de leurs élèves "
               "directement après le bac (formations affichées). La voie classique reste la prépa BCPST : "
               "chercher « prépa véto »."),
    "t_kine": ("On entre en études de kinésithérapie après une première année de Licence Portail Santé (LPS), ou de licence "
               "STAPS ou biologie. Vérifiez sur la fiche Parcoursup que la licence choisie permet de candidater."),
}

# fil = the specific discipline (fil_lib_voe_acc); comp = complements (lib_comp, detail);
# family = the broad family (fili, form_lib) shared by many disciplines ("Droit-économie-gestion").
LANGUAGES = {"anglais", "allemand", "espagnol", "italien", "portugais", "russe", "arabe", "chinois", "japonais",
             "coreen", "hebreu", "polonais", "neerlandais", "grec", "latin", "occitan", "breton", "basque",
             "catalan", "corse", "creole", "turc", "persan", "hindi", "vietnamien", "scandinave", "suedois",
             "norvegien", "danois", "finnois", "roumain", "tcheque", "hongrois", "ukrainien", "signe", "tahitien",
             "berbere", "swahili", "indonesien", "thai", "serbe", "croate", "bulgare", "slovaque", "albanais"}
LANGUAGES_STEM = {stem(w) for w in LANGUAGES}   # index tokens are stemmed ("anglais" -> "anglai")
GENERIC_TAGS = {"t_licence", "t_bts", "t_but", "t_iut", "t_dut", "t_cpge"}   # family words: no literal bonus

FIELD_W = {"tag": 3.0, "fil": 2.6, "etab": 1.6, "loc": 1.4, "comp": 1.3, "family": 1.1}
KIND_W = {"exact": 1.0, "prefix": 0.7, "fuzzy": 0.55}


# --------------------------------------------------------------------------- index
@dataclass
class Index:
    docs: list[dict]
    postings: dict[str, dict[str, set[int]]]            # field -> token -> doc ids
    vocab: dict[str, list[str]]                          # field -> sorted tokens
    df: Counter
    places: dict[str, dict[int, float]]                  # folded place phrase -> doc -> level weight
    label_df: Counter
    by_uai: dict[str, list[int]] = field(default_factory=dict)
    by_cod: dict[str, int] = field(default_factory=dict)
    double: set[int] = field(default_factory=set)


SUMMARY = ("session", "cod_aff_form", "cod_uai", "g_ea_lib_vx", "ville_etab", "acad_mies", "dep_lib",
           "region_etab_aff", "fili", "form_lib_voe_acc", "fil_lib_voe_acc", "lib_for_voe_ins",
           "lib_comp_voe_ins", "detail_forma", "select_form", "acc_tot", "capa_fin", "taux_acces_ens",
           "subwish_flag", "low_n_flag", "lineage_id", "lineage_confidence", "lineage_years",
           "apprentissage", "internat", "distance", "amenag_sport", "amenag_art", "carto_session", "dep")
# offer options a student can require (all selected options must hold): name -> test on a doc.
# Apprenticeship is deliberately absent: the SIES statistics dropped apprenticeship programmes
# after 2022 (3 left in 2025 against ~16,700 in the cartographie), so a filter would claim there
# are almost none. A query mentioning it gets APPRENTICESHIP_NOTE instead.
OPTIONS = {
    "internat": lambda x: x.get("internat") in ("mixte", "filles", "garcons", "oui"),
    "distance": lambda x: x.get("distance") in ("partielle", "totale"),
    "sport": lambda x: x.get("amenag_sport") is True,
    "art": lambda x: x.get("amenag_art") is True,
}
# Audit PR 4 (2026-11-24): the page lists the apprenticeship offers of the cartographie (no SIES figure), so a query naming
# apprenticeship is read as an option (the word matches no label): the page keeps the formations offered in apprenticeship.
APPRENTICESHIP_NOTE = (
    "Apprentissage : les statistiques publiques de Parcoursup ne couvrent presque plus les formations en apprentissage. "
    "SupCompass les montre d'après la cartographie Parcoursup, sans taux ni zone.")
_APPRENTI = re.compile(r"\b(apprenti\w*|alternan\w*|en alternance)\b")
_INTERNAT = re.compile(r"\b(?:avec\s+(?:un\s+|l\s+)?)?internats?\b")
PUBLIC = tuple(c for c in SUMMARY if c not in ("detail_forma", "dep_lib", "region_etab_aff", "capa_fin", "dep"))


# Sprint 1 (owner, 2026-11-29): the regions before the 2016 reform (loi n° 2015-29), still named by students and families
# (« BTS électrotechnique Limousin »): each is its départements by code, a fixed table of the law. Unknown to the index, the
# name was read as a word to find in labels, and the relaxing rule then dropped the formation's own word. The search page's
# place box reads the same table (app.js ANCIENNES_REGIONS, red team SC8).
ANCIENNES_REGIONS = {
    "Alsace": ("67", "68"),
    "Aquitaine": ("24", "33", "40", "47", "64"),
    "Auvergne": ("03", "15", "43", "63"),
    "Basse-Normandie": ("14", "50", "61"),
    "Bourgogne": ("21", "58", "71", "89"),
    "Champagne-Ardenne": ("08", "10", "51", "52"),
    "Franche-Comté": ("25", "39", "70", "90"),
    "Haute-Normandie": ("27", "76"),
    "Languedoc-Roussillon": ("11", "30", "34", "48", "66"),
    "Limousin": ("19", "23", "87"),
    "Lorraine": ("54", "55", "57", "88"),
    "Midi-Pyrénées": ("09", "12", "31", "32", "46", "65", "81", "82"),
    "Nord-Pas-de-Calais": ("59", "62"),
    "Picardie": ("02", "60", "80"),
    "Poitou-Charentes": ("16", "17", "79", "86"),
    "Rhône-Alpes": ("01", "07", "26", "38", "42", "69", "73", "74"),
}


@lru_cache(maxsize=50_000)
def _place_key(s: str | None) -> str:
    s = fold(s)
    s = re.sub(r"\b\d+(er|e|eme)?\b|\barrondissement\b|\bcedex\b", " ", s)
    return " ".join(s.split())


ARR_CITIES = ("paris", "lyon", "marseille")
_ARR_NAME = re.compile(r"^(paris|lyon|marseille)\s+(\d{1,2})(?:er|e|eme)?\b")
_ARR_TOK = re.compile(r"^(\d{1,2})(er|e|eme)?$")


def _arr_key(s: str | None) -> str:
    """« Paris 12e Arrondissement » -> « paris 12e » (audit 8 eleventh pass: « Paris 12e » found nothing)."""
    m = _ARR_NAME.match(fold(s))
    return f"{m.group(1)} {_arr_said(m.group(2))}" if m else ""


def _arr_said(n: str) -> str:
    return "1er" if int(n) == 1 else f"{int(n)}e"


def _arr_tokens(toks: list[str]) -> list[str]:
    """After paris / lyon / marseille, « 12e », « 12eme », « 1er » are an arrondissement (« 12e »), « arrondissement »
    is dropped; the place reading then finds « paris 12e », or « paris » alone when that key does not exist."""
    out: list[str] = []
    for j, t in enumerate(toks):
        after = len(out) > 1 and out[-2] in ARR_CITIES and out[-1][:1].isdigit()
        if t == "arrondissement" and out and (out[-1] in ARR_CITIES or after):
            continue
        m = _ARR_TOK.match(t)
        # a bare number is an arrondissement only before « arrondissement »: « Paris 1 » / « Paris 12 » are universities
        arr = m and (m.group(2) or toks[j + 1:j + 2] == ["arrondissement"])
        out.append(_arr_said(m.group(1)) if arr and out and out[-1] in ARR_CITIES else t)
    return out


def _carto_communes(cur) -> dict:
    """The town the search card prints (the cartographie's commune): searched like the SIES town (audit 8 eleventh
    pass: « infirmier Avon » found nothing, the IFSI's card says Avon, SIES says Samois-sur-Seine)."""
    try:
        return dict(cur.execute("""SELECT cod_aff_form, any_value(commune ORDER BY carto_session DESC)
                                   FROM core.cartographie WHERE commune IS NOT NULL GROUP BY 1""").fetchall())
    except duckdb.Error:
        return {}


def build_index(con: duckdb.DuckDBPyConnection) -> Index:
    cur = con.cursor()
    communes = _carto_communes(cur)
    lieux = CS.autres_lieux(cur)
    last = cur.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
    have = {r[0] for r in cur.execute("""SELECT column_name FROM information_schema.columns
                                         WHERE table_schema = 'core' AND table_name = 'formation_year'""").fetchall()}

    def col(c: str) -> str:   # a warehouse built before a column existed still loads (as NULL)
        if c in ("lineage_id", "lineage_confidence", "lineage_years"):
            return "l." + c
        return "fy." + c if c in have else f"NULL AS {c}"
    cur.execute(f"""
      SELECT {', '.join(col(c) for c in SUMMARY)}
      FROM core.formation_year fy JOIN core.lineage l USING (session, cod_aff_form)
      QUALIFY row_number() OVER (PARTITION BY l.lineage_id ORDER BY fy.session DESC) = 1
      ORDER BY fy.cod_aff_form, fy.session""")
    cols = [d[0] for d in cur.description]
    docs = [dict(zip(cols, r)) for r in cur.fetchall()]
    postings: dict[str, dict[str, set[int]]] = {k: defaultdict(set) for k in FIELD_W}
    places: dict[str, dict[int, float]] = defaultdict(dict)
    label_df: Counter = Counter()
    by_uai: dict[str, list[int]] = defaultdict(list)
    # what each département says of its place, as the ministry writes it: the other campuses of a formation are found by it too
    dep_noms = {fold(d["dep_lib"]): (d["dep_lib"], d["acad_mies"], d["region_etab_aff"], d.get("dep")) for d in docs if d["session"] == last}
    double: set[int] = set()          # double licences "X / Y": a single discipline only half-matches
    for i, d in enumerate(docs):
        fil_f = fold(d["fil_lib_voe_acc"])
        for fld, keys in (("fil", ("fil_lib_voe_acc",)), ("family", ("fili", "form_lib_voe_acc")),
                          ("comp", ("lib_comp_voe_ins", "detail_forma"))):
            ftoks = set(tokens(" ".join(str(d[k] or "") for k in keys))) - STOP
            if fld == "comp" and re.search(r"^langues litteratures et civilisations|^langues etrangeres appliquees", fil_f):
                # LLCER / LEA: the language ("Anglais") is the discipline itself, and only the language
                for t in ftoks & LANGUAGES_STEM:
                    postings["fil"][t].add(i)
            for t in ftoks:
                postings[fld][t].add(i)
            if fld != "comp":
                label_df.update(ftoks)
        if "/" in str(d["fil_lib_voe_acc"] or ""):
            double.add(i)
        lieu = (lieux.get(d["cod_aff_form"]) if d["session"] == last else None) or {"avec": None, "villes": []}
        # a formation with several numbers: found by the map's own names too (« emlyon », which the ministry calls Ecole de management de Lyon)
        for t in set(tokens(f"{d['g_ea_lib_vx']} {lieu['avec'] or ''} {lieu.get('noms') or ''}")) - STOP:
            postings["etab"][t].add(i)
        names = [(d[k], lvl) for k, lvl in (("ville_etab", 1.0), ("dep_lib", 0.6), ("acad_mies", 0.5), ("region_etab_aff", 0.3))]
        names += [(n, 0.3) for n, codes in ANCIENNES_REGIONS.items() if d.get("dep") in codes]
        names.append((communes.get(d["cod_aff_form"]), 1.0))
        names += [(v, 1.0) for v in lieu["villes"]]          # owner, 2026-12-25: « CPES Lyon 6e » finds the CPES of the ENS and the lycée du Parc
        for *_ll, lib in lieu.get("points") or ():
            dep_lib, acad, region, dep = dep_noms.get(fold(lib), (None, None, None, None))
            names += [(dep_lib, 0.6), (acad, 0.5), (region, 0.3), *((n, 0.3) for n, codes in ANCIENNES_REGIONS.items() if dep in codes)]
        keys = [(_place_key(name), lvl) for name, lvl in names]
        keys += [(_arr_key(v), 1.0) for v in (d["ville_etab"], *lieu["villes"])]
        for key, lvl in keys:
            if key:
                places[key][i] = max(places[key].get(i, 0.0), lvl)
                for t in key.split():
                    if not t[:1].isdigit():
                        postings["loc"][stem(t)].add(i)
        folded = {"fili": fold(d["fili"]), "form": fold(d["form_lib_voe_acc"]), "fil": fold(d["fil_lib_voe_acc"])}
        tags = set()
        for tagstr, fld, rx in TAG_RULES:
            if re.search(rx, folded[fld]):
                tags.update(tagstr.split())
        if (folded["fili"] == "cpge" or folded["form"].startswith("classe preparatoire")) and PREPA_PRO_NOM.search(fold(d["lib_comp_voe_ins"])):
            tags.add(PREPA_PRO)
        if fold(lieu.get("noms")).startswith("sciences po "):      # its double degrees are licences for the ministry (« Sciences Po Reims »)
            tags.add("t_scpo")
        for t in tags:
            postings["tag"][t].add(i)
        if d["cod_uai"]:
            by_uai[str(d["cod_uai"]).upper()].append(i)
    df: Counter = Counter()
    for fld in postings:
        for t, ids in postings[fld].items():
            df[t] = max(df[t], len(ids))
    vocab = {fld: sorted(p) for fld, p in postings.items()}
    return Index(docs, {k: dict(v) for k, v in postings.items()}, vocab, df, dict(places), label_df,
                 dict(by_uai), {d["cod_aff_form"]: i for i, d in enumerate(docs)}, double)


# ---- the index, stored in the warehouse at build time (product audit, 2026-11-10) ---------------------------------
# Building it takes ~2 s (4 s measured for the first search on the live site, on every new serverless instance: the
# background warm-up gets no CPU between requests). The build stores it in mart.search_index as compressed JSON (never
# pickle: a warehouse must not be able to run code); loading takes ~0.25 s. INDEX_VERSION is the digest of this module and of carte_suivie (the other places):
# an index stored by another version of the code is ignored and rebuilt on the spot, so a stale index is never served.
INDEX_VERSION = hashlib.sha256(Path(__file__).read_bytes() + Path(CS.__file__).read_bytes()).hexdigest()[:16]


def dump_index(ix: Index) -> bytes:
    import json
    import zlib
    d = {"docs": ix.docs, "postings": {f: {t: sorted(ids) for t, ids in p.items()} for f, p in ix.postings.items()},
         "vocab": ix.vocab, "df": dict(ix.df), "places": {k: [[i, w] for i, w in v.items()] for k, v in ix.places.items()},
         "label_df": dict(ix.label_df), "by_uai": ix.by_uai, "by_cod": ix.by_cod, "double": sorted(ix.double)}
    return zlib.compress(json.dumps(d, ensure_ascii=False, separators=(",", ":")).encode(), 6)


def load_index(blob: bytes) -> Index:
    import json
    import zlib
    d = json.loads(zlib.decompress(blob))
    return Index(d["docs"], {f: {t: set(ids) for t, ids in p.items()} for f, p in d["postings"].items()}, d["vocab"],
                 Counter(d["df"]), {k: {i: w for i, w in v} for k, v in d["places"].items()}, Counter(d["label_df"]),
                 d["by_uai"], d["by_cod"], set(d["double"]))


def persist(con: duckdb.DuckDBPyConnection) -> dict:
    """Called at the end of the warehouse build: the index of THIS warehouse, by THIS version of the search code."""
    blob = dump_index(build_index(con))
    con.execute("CREATE SCHEMA IF NOT EXISTS mart")
    con.execute("CREATE OR REPLACE TABLE mart.search_index (version VARCHAR, data BLOB)")
    con.execute("INSERT INTO mart.search_index VALUES (?, ?)", [INDEX_VERSION, blob])
    return {"version": INDEX_VERSION, "bytes": len(blob)}


def stored_index(con: duckdb.DuckDBPyConnection) -> Index | None:
    """The stored index when it was built by this version of the code, else None (the caller builds it)."""
    try:
        row = con.execute("SELECT data FROM mart.search_index WHERE version = ? LIMIT 1", [INDEX_VERSION]).fetchone()
        return load_index(bytes(row[0])) if row else None
    except Exception:  # noqa: BLE001 - no table (older warehouse) or an unreadable blob: build it
        return None


_CACHE: dict[str, Index] = {}
_LOCK = threading.Lock()


def _db_key(con: duckdb.DuckDBPyConnection) -> str:
    """Identify the warehouse, not the connection object: the API opens a new cursor per
    request, so keying on id(con) would rebuild the index (~2 s) on every search."""
    row = con.execute("SELECT path FROM duckdb_databases() WHERE database_name = current_database()").fetchone()
    if row and row[0]:
        p = Path(row[0])
        return f"{p.resolve()}:{p.stat().st_mtime_ns}"   # a rebuilt warehouse gets a fresh index
    return f"memory:{id(con)}"


def get_index(con: duckdb.DuckDBPyConnection) -> Index:
    key = _db_key(con)
    with _LOCK:
        if key not in _CACHE:
            _CACHE[key] = stored_index(con) or build_index(con)
        return _CACHE[key]


# --------------------------------------------------------------------------- query
def _lev(a: str, b: str, cap: int) -> int:
    if abs(len(a) - len(b)) > cap:
        return cap + 1
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i] + [0] * len(b)
        lo = cap + 1
        for j, cb in enumerate(b, 1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb))
            lo = min(lo, cur[j])
        if lo > cap:
            return cap + 1
        prev = cur
    return prev[-1]


def _correct_to_phrases(idx: Index, q: str) -> tuple[str, list[tuple[str, str]]]:
    """Map an unknown word one typo away from a single-word phrase key onto that key."""
    keys = [k for k in PHRASES if " " not in k and len(k) >= 5]
    out, fixes = [], []
    for t in q.split():
        known = t in PHRASES or stem(t) in CONCEPTS or any(stem(t) in idx.postings[f] for f in FIELD_W if f != "tag")
        if not known and len(t) >= 5:
            cap = 2 if len(t) >= 8 else 1
            hit = min(((_lev(t, k, cap), k) for k in keys if k[:1] == t[:1]), default=(cap + 1, None))
            if hit[0] <= cap:
                fixes.append((t, hit[1]))
                t = hit[1]
        out.append(t)
    return " ".join(out), fixes


def _phrase_rx(ph: str) -> str:
    # every word may carry a plural "s"/"x" ("écoles d'ingénieurs" -> "ecole d ingenieur")
    return r"\s".join(rf"{re.escape(w)}(?:s|x)?" if len(w) > 2 else re.escape(w) for w in ph.split())


_PHRASE_RX = [(re.compile(rf"(?<= ){_phrase_rx(ph)}(?= )"), PHRASES[ph]) for ph in sorted(PHRASES, key=len, reverse=True)]


# audit 14 (pedagogy 1): a prépa and a « bac pro » in one query, in any order and with any link word (« prépa après un bac pro », « bac pro
# cuisine prépa »), are ONE concept: the classes whose official name says « destinée » or « réservée aux bacs professionnels ». A tag,
# so the engine drops the specialty or the subject typed beside it, never « bac pro » (« prépa bac pro maths » listed 289 other prépas)
PREPA_PRO, PREPA_PRO_NOM = "t_prepapro", re.compile(r"\b(?:destinee|reservee)s? aux? bacs? prof")
_PP_PREPA = re.compile(r"(?<= )(?:classes? prepa(?:ratoires?)?(?: aux? (?:grandes ecoles|etudes superieures))?|prepas?|cpge)(?= )")
_PP_BAC = re.compile(r"(?<= )(?:bacs? (?:pros?|professionnels?|professionnelles?)|bacpros?)(?= )")
_PP_LIENS = re.compile(r"(?<= )(?:(?:reserve|destine|ouvert|accessible)e?s?|eleves?|bacheliers?|titulaires?|apres|post|avec|mon|son|(?:3|trois) ans?)(?= )")


def _prepa_pro(padded: str) -> tuple[str, str | None]:
    """(the query with the concept in place of its words, the words typed) or (the query, None)."""
    bac, prepa = _PP_BAC.search(padded), _PP_PREPA.search(padded)
    if not bac or " prepa integree " in padded or not (prepa or re.search(r" (?:tsi|ect) ", padded)):
        return padded, None
    dit = " ".join(m.group(0) for m in (prepa, bac) if m)
    q = _PP_LIENS.sub("", _PP_BAC.sub("", _PP_PREPA.sub("", padded)))
    return f" {PREPA_PRO} {' '.join(q.split())} ", dit


def _apply_phrases(q: str, origin: dict[str, list[str]] | None = None) -> str:
    padded, _ = _prepa_pro(f" {q} ")
    for rx, tag in _PHRASE_RX:
        if origin is not None and tag.startswith("t_"):
            for m in rx.finditer(padded):
                origin.setdefault(tag, []).extend(stem(w) for w in m.group(0).split() if len(w) > 2)
        padded = rx.sub(tag, padded)
    return padded.strip()


# Audit PR 4 (2026-11-24): the apprenticeship offers SIES does not publish are matched in the browser on their names, so an
# acronym the engine understands (« BTS MCO », « NDRC ») found none of them (0 against 988 with the full title). offer_terms
# gives, for each word of the query, the texts one of which the offer's folded name must contain: the typed word itself, or for
# an acronym or known phrase the typed phrase and the label phrases of its tag (TAG_RULES, literal alternatives only).
_TAG_TEXT: dict[str, list[str]] = {}
for _tags, _fld, _rx in TAG_RULES:
    for _alt in _rx.split("|"):
        _alt = _alt.strip("^$").strip()
        if re.fullmatch(r"[a-z0-9 ]+", _alt):
            for _t in _tags.split():
                _TAG_TEXT.setdefault(_t, []).append(_alt)


def _typed_phrases(text: str) -> dict[str, list[str]]:
    """tag -> the folded phrases of `text` the engine read as that tag, in order (« ecole de commerce » for t_ecom)."""
    padded, dit = _prepa_pro(f" {' '.join(text.split())} ")
    typed = {PREPA_PRO: [dit]} if dit else {}
    for rx, tag in _PHRASE_RX:
        if tag.startswith("t_"):
            for m in rx.finditer(padded):
                typed.setdefault(tag, []).append(m.group(0).strip())
        padded = rx.sub(tag, padded)
    return typed


def offer_terms(q: str) -> list[list[str]]:
    """[[alternatives of word 1], ...] on the folded query, apprenticeship and internat words out (both are options); stop
    words out, generic words (« école ») out unless nothing else is left. Never fuzzy: a typed word or a tag's own label; a
    tag's alternatives are padded with spaces (whole words, matched against the padded folded name)."""
    raw = fold((q or "")[:MAX_QUERY_CHARS])
    raw = _INTERNAT.sub(" ", _APPRENTI.sub(" ", raw))
    typed = _typed_phrases(raw)
    toks = [t for t in dict.fromkeys(_apply_phrases(" ".join(raw.split())).split()) if t not in STOP and len(t) > 1]
    mou = lambda t: t in SOFT or stem(t) in SOFT  # noqa: E731 - « parcours » is « parcour » for the engine
    if any(not mou(t) for t in toks):
        toks = [t for t in toks if not mou(t)]
    # an acronym or a tag's phrase is a whole word (padded: « sio » never inside « profession »); a free word keeps matching the
    # start or the middle of a word, as before (« info » in « informatique »)
    out = [[f" {a} " for a in dict.fromkeys([*typed.get(t, []), *_TAG_TEXT.get(t, [])]) or [t[2:]]] if t.startswith("t_")
           # PR T6: a concept word (« vente ») also matches its concept's label phrases, as the engine does
           else [t, *(f" {a} " for a in _TAG_TEXT.get(CONCEPTS[stem(t)], []))] if stem(t) in CONCEPTS
           else [" parc ", " parcs "] if t == "parc" else [t]       # a whole word: never inside « parcours »
           for t in toks]
    return out[:MAX_TERMS]


PREPA_PRO_AILLEURS = "Aucune prépa destinée aux bacs professionnels à « {place} ». Voici celles des autres villes."
PLACE_AS_WORDS = "Aucune formation à « {place} » ne correspond : ces mots sont lus comme une partie d'un nom."
# words that start place names AND establishment names: a prefix of places only, never a place by itself
NAME_STARTS = frozenset({"saint", "sainte", "st", "ste", "saints", "nouvelle", "nouveau", "grand", "grande", "petit", "mont", "port",
                         "val", "bourg", "notre", "pont", "fort", "villa", "ville"})


def _extract_place(idx: Index, toks: list[str]) -> tuple[list[str], str | None, dict[int, float] | None]:
    """Longest n-gram (<= 4 tokens) naming a place. A single word is taken as a place only
    when it names more formations' locations than it appears in programme labels
    ("paris": 1,297 places vs a few labels; a discipline word never wins that test)."""
    for n in range(min(4, len(toks)), 0, -1):
        for i in range(len(toks) - n + 1):
            gram = " ".join(toks[i:i + n])
            if gram.startswith("t_"):
                continue
            if gram not in idx.places:
                # "aix" alone is only a prefix of real places ("aix en provence", "aix les bains"):
                # same test as for exact names, against all the places it prefixes
                # audit 8 fifth pass (« LGT Saint-Stanislas », « Sorbonne Nouvelle » = 0): a word that only STARTS place names
                # (« saint », « nouvelle ») is never a place on its own; it starts establishment names as often
                pref = sum(len(v) for k, v in idx.places.items() if k.startswith(gram + " ")) if n == 1 and len(gram) >= 3 and gram not in NAME_STARTS else 0
                if not pref or idx.label_df.get(stem(gram), 0) >= pref or gram in STOP or gram in SOFT:
                    continue
                ids = {}
                for key, docs in idx.places.items():
                    if key.startswith(gram + " "):
                        for d, w in docs.items():
                            ids[d] = max(ids.get(d, 0.0), w)
                return toks[:i] + toks[i + n:], gram, ids
            if n == 1 and (idx.label_df.get(stem(gram), 0) >= len(idx.places[gram]) or gram in STOP or gram in SOFT):
                continue
            ids = dict(idx.places[gram])
            if n == 1:
                # one word may name several places: "clermont" = Clermont-Ferrand, Clermont (Oise),
                # Clermont-l'Hérault; "aix" = Aix-en-Provence, Aix-les-Bains. Take them all.
                for key, docs in idx.places.items():
                    if key.startswith(gram + " "):
                        for d, w in docs.items():
                            ids[d] = max(ids.get(d, 0.0), w)
            return toks[:i] + toks[i + n:], gram, ids
    return toks, None, None


def _term_matches(idx: Index, t: str, base: set[int] | None = None) -> tuple[dict[int, float], str]:
    """doc -> best weight for one term, and the best match kind. Exact and prefix hits are
    merged (exact weighs more); typo matching is only tried when neither finds anything
    inside the place filter."""
    best: dict[int, float] = {}
    kind_seen = None
    for kind in ("exact", "prefix", "fuzzy"):
        if kind == "fuzzy" and best:
            break
        hits: dict[int, float] = {}
        for fld, w in FIELD_W.items():
            if t.startswith("t_") and fld != "tag":
                continue
            if kind == "exact":
                cands = [t] if t in idx.postings[fld] else []
            elif kind == "prefix":
                if len(t) < 4 or t.startswith("t_"):
                    continue
                v = idx.vocab[fld]
                j = bisect.bisect_left(v, t)
                cands = []
                while j < len(v) and v[j].startswith(t) and len(cands) < 60:
                    if not (t == "parc" and v[j].startswith("parcour")):      # « lycée du Parc » is no « Parcours : … »
                        cands.append(v[j])
                    j += 1
            else:
                if len(t) < 5 or t.startswith("t_") or fld == "tag":
                    continue
                cap = 2 if len(t) >= 8 else 1
                cands = [v for v in idx.vocab[fld] if v[:1] == t[:1] and _lev(t, v, cap) <= cap][:20]
            for c in cands:
                pen = 1.0 if kind != "fuzzy" else (1.0 if _lev(t, c, 2) <= 1 else 0.8)
                for d in idx.postings[fld][c]:
                    if base is not None and d not in base:
                        continue
                    s = w * KIND_W[kind] * pen * (0.85 if fld == "fil" and d in idx.double else 1.0)
                    if s > hits.get(d, 0):
                        hits[d] = s
        for d, s in hits.items():
            if s > best.get(d, 0):
                best[d] = s
        if hits and kind_seen is None:
            kind_seen = kind
    return best, kind_seen or "none"


def clean_complement(d: dict) -> str | None:
    """lib_comp_voe_ins often repeats the establishment and the family ("Université X - Licence -
    Portail Droit"): keep only what is not already shown."""
    comp = d.get("lib_comp_voe_ins")
    if not comp:
        return comp
    comp, etab = str(comp), str(d.get("g_ea_lib_vx") or "")
    # the establishment name may itself contain " - " ("Université Lumière - Lyon 2"): strip it whole
    if etab and fold(comp).startswith(fold(etab)):
        n = len(etab)
        comp = comp[n:].lstrip(" -–") if fold(comp[:n]) == fold(etab) else comp
    parts = [p.strip() for p in comp.split(" - ")]
    drop = {fold(d.get("g_ea_lib_vx")), fold(d.get("fili")), fold(d.get("fil_lib_voe_acc")), "licence", "bts", "but"}
    kept = [p for p in parts if fold(p) not in drop and fold(p) != fold(d.get("form_lib_voe_acc"))]
    return " - ".join(kept) or None


def _tiebreak(cod: str) -> str:
    return hashlib.blake2b(str(cod).encode(), digest_size=8).hexdigest()


def _either(per_term: list) -> tuple[list, set[int]] | None:
    """Audit 3: the recognised concepts (tags) of a query that no formation carries together, read as alternatives. The group is
    every tag disjoint from another tag, all pairwise disjoint (« MCO » and « NDRC », never « BTS », which both carry); the other
    terms stay required. None when there is no such group or nothing then matches."""
    tags = [p for p in per_term if p[0].startswith("t_")]
    sets = {p[0]: set(p[1]) for p in per_term}
    group = [p for p in tags if any(q is not p and not (sets[p[0]] & sets[q[0]]) for q in tags)]
    if len(group) < 2 or any(sets[a[0]] & sets[b[0]] for i, a in enumerate(group) for b in group[i + 1:]):
        return None
    docs = set().union(*(sets[p[0]] for p in group))
    for p in per_term:
        if p not in group:
            docs &= sets[p[0]]
    return (group, docs) if docs else None


def search(con: duckdb.DuckDBPyConnection, q: str, *, fili: str | None = None, academie: str | None = None,
           selective: bool | None = None, near: str | None = None, options: tuple[str, ...] = (),
           offset: int = 0, limit: int = 40, places: bool = True) -> dict:
    """places=False: no word is read as a place (the second try below).
    options: offer options that must all hold (keys of OPTIONS; unknown keys raise ValueError).
    near: the student's home académie (from their profile). It only breaks ties between
    equally relevant results; it never filters and never outranks a better match."""
    bad = [o for o in options if o not in OPTIONS]
    if bad:
        raise ValueError(f"unknown option(s): {', '.join(map(str, bad))}")
    idx = get_index(con)
    q = (q or "")[:MAX_QUERY_CHARS]
    typed = q                         # Codex (PR 237): the name retry starts from what was typed (« apprentissage » kept)
    raw = fold(q)
    interp: list[dict] = []
    notes: list[str] = []
    place = None    # Codex (PR 237): a UAI or option-only query never reaches the place reading, yet the retry below reads it
    apprenti = bool(_APPRENTI.search(raw))
    if apprenti:
        notes.append(APPRENTICESHIP_NOTE)
        q = _APPRENTI.sub(" ", raw)
        raw = fold(q)
        interp.append({"type": "option", "value": "apprentissage"})
    # "prépa avec internat lyon": no label says "internat"; the word is the internat option
    if _INTERNAT.search(raw):
        q = _INTERNAT.sub(" ", raw)
        raw = fold(q)
        options = (*options, "internat")
        interp.append({"type": "option", "value": "internat"})
    options = tuple(dict.fromkeys(options))
    base: set[int] | None = None

    uai = re.fullmatch(r"\s*(\d{7}[a-zA-Z])\s*", q or "")
    if not raw.strip() and interp and interp[-1]["type"] == "option":
        # "internat" alone: every formation with that option (the option filter does the work)
        terms, partial = [], False
        scores = {d: 1.0 for d in range(len(idx.docs))}
    elif uai:
        base = set(idx.by_uai.get(uai.group(1).upper(), []))
        interp.append({"type": "uai", "value": uai.group(1).upper()})
        terms: list[str] = []
        scores = {d: 1.0 for d in base}
        partial = False
    else:
        corrected, fixes = _correct_to_phrases(idx, raw)
        for a, b in fixes:
            interp.append({"type": "corrigé", "value": f"{a} → {b}"})
        origin: dict[str, list[str]] = {}
        phrased = _apply_phrases(corrected, origin)
        said = _typed_phrases(corrected)
        # places are matched on unstemmed words ("paris", "nantes", "tours"), then the rest is stemmed
        toks, place, place_ids = _extract_place(idx, _arr_tokens(phrased.split())) if places else (phrased.split(), None, None)
        toks = [t if t.startswith("t_") else stem(t) for t in toks]
        if place and PREPA_PRO in toks and not set(place_ids) & idx.postings["tag"].get(PREPA_PRO, set()):
            # a dozen classes in France: none there is said, and all of them are listed, never an empty page nor the town's ordinary prépas
            notes.append(PREPA_PRO_AILLEURS.format(place=place))
            place, place_ids = None, None
        place_w = place_ids or {}
        if place:
            base = set(place_ids)
            interp.append({"type": "lieu", "value": place})
        # single characters ("1", "a") are noise on their own: they can boost, never require
        required = [t for t in dict.fromkeys(toks) if t not in STOP and t not in SOFT and len(t) > 1][:MAX_TERMS]
        soft = [t for t in toks if t in SOFT or (len(t) == 1 and t.isdigit())]
        generic = [t for t in dict.fromkeys(soft) if t in SOFT]
        if not required and generic:       # "université lyon": the generic word is all we have
            required, soft = generic[:MAX_TERMS], [t for t in soft if t not in SOFT]
        for t in required:
            if t.startswith("t_") and t in NOTES and NOTES[t] not in notes:
                notes.append(NOTES[t])
        n = len(idx.docs)
        per_term = []
        typed_word = {stem(w): w for w in corrected.split()}
        for t in required:
            hits, kind = _term_matches(idx, t, base)
            if t in CONCEPTS:
                # PR T6: the word's own matches stay; its concept's formations are added at the weight of a title match
                for d in _term_matches(idx, CONCEPTS[t], base)[0]:
                    hits[d] = max(hits.get(d, 0.0), FIELD_W["fil"] * KIND_W["exact"])
                kind = "exact" if hits else kind
                interp.append({"type": "sigle", "value": f"{typed_word.get(t, t)} → {CONCEPT_SAID[CONCEPTS[t]]}"})
            idf = math.log(1 + n / (1 + len(hits))) if hits else 0.0
            per_term.append((t, hits, kind, idf))
            if t.startswith("t_"):
                # audit PR 4: the words the student typed (« ecole de commerce »), never the engine's tag name (« ecom »)
                interp.append({"type": "sigle", "value": (said.get(t) or [t[2:]])[0]})
            elif kind in ("prefix", "fuzzy"):
                interp.append({"type": "approché", "value": t})
        partial = False
        if not per_term:
            scores = {d: place_w.get(d, 1.0) for d in (base if base is not None else set())}
        else:
            matched = [p for p in per_term if p[1]]
            docs = set.intersection(*(set(p[1]) for p in per_term)) if all(p[1] for p in per_term) else set()
            unmatched = len(per_term) - len(matched)
            # Codex (PR 386): « prépa bac pro CIEL » names the student's bac, never « a prépa or a BTS CIEL »: this concept is always kept
            pro = next((p for p in matched if p[0] == PREPA_PRO), None)
            either = _either(per_term) if not docs and not unmatched and not pro else None
            if either:
                # audit 3: two recognised concepts no formation carries together (« BTS MCO NDRC », « BUT GEA TC ») are
                # alternatives: either one, with every other term still required; said as such, never « partial »
                group, docs = either
                interp.append({"type": "ou", "value": " ou ".join((said.get(p[0]) or [p[0][2:]])[0] for p in group)})
            elif not docs and matched and unmatched <= max(1, len(per_term) // 2):
                # relax: drop the terms that match nothing, then the least informative one; never
                # when most of the query is unknown (that would be a confident answer to junk)
                partial = True
                # drop free words before recognised concepts (tags), then the least informative
                pool = matched if len(matched) < len(per_term) else \
                    sorted(matched, key=lambda p: (p[0].startswith("t_"), p[3]), reverse=True)[:-1] or matched
                if pro:
                    pool, reste = [pro], set(pro[1])
                    for p in sorted(matched, key=lambda p: p[3], reverse=True):
                        if p is not pro and reste & set(p[1]):
                            pool.append(p)
                            reste &= set(p[1])
                docs = set.intersection(*(set(p[1]) for p in pool))
                dropped = [p[0] for p in per_term if p not in pool]
                # audit 3: a dropped concept is no longer « understood »: its chip goes, the « ignoré » one names what was typed
                gone = {(said.get(d) or [d[2:]])[0] for d in dropped if d.startswith("t_")}
                # PR T6 (Codex): a dropped concept word (« BTS vente maintenance ») loses its « → vente et commerce » chip too
                gone |= {f"{typed_word.get(d, d)} → {CONCEPT_SAID[CONCEPTS[d]]}" for d in dropped if d in CONCEPTS}
                interp[:] = [x for x in interp if not (x["type"] == "sigle" and x["value"] in gone)]
                interp.append({"type": "ignoré", "value": ", ".join((said.get(d) or [d[2:]])[0] if d.startswith("t_") else d for d in dropped)})
                per_term = pool
            # a programme whose own label says the word the student typed ("Parcours
            # Kinésithérapie") outranks one that only carries the access tag
            literal: dict[int, float] = defaultdict(float)
            for p in per_term:
                if p[0] in GENERIC_TAGS:
                    continue
                for w in origin.get(p[0], []):
                    for fld in ("fil", "comp", "etab"):
                        for d in idx.postings[fld].get(w, ()):
                            if d in docs:
                                literal[d] = max(literal[d], FIELD_W[fld])
            scores = {}
            for d in docs:
                s = sum(p[1].get(d, 0.0) * p[3] for p in per_term) + 1.5 * literal.get(d, 0.0)   # an alternative: either term
                if soft and any(d in idx.postings[f].get(t, ()) for f in ("fil", "family", "etab") for t in soft):
                    s += 0.5
                scores[d] = s + 2.0 * place_w.get(d, 0.0)   # the named town before the rest of its académie
        terms = required

    matched_ids = list(scores)
    tests = {
        "fili": lambda x: not fili or x["fili"] == fili,
        "academie": lambda x: not academie or x["acad_mies"] == academie,
        "selectivite": lambda x: selective is None or (x["select_form"] == "formation sélective") == selective,
    }
    for o in options:
        tests[f"opt:{o}"] = OPTIONS[o]
    src = {"fili": "fili", "academie": "acad_mies", "selectivite": "select_form"}

    def keep(d: int, skip: str | None = None) -> bool:
        x = idx.docs[d]
        return all(t(x) for k, t in tests.items() if k != skip)

    # disjunctive facets: each dimension is counted with the *other* active filters applied,
    # so every number shown is exactly what a click on it returns
    facets = {k: Counter(idx.docs[d][src[k]] for d in matched_ids if keep(d, skip=k)) for k in src}
    # options are conjunctive: the count of an option is what adding it to the current filters returns
    kept = [d for d in matched_ids if keep(d)]
    opt_facet = [{"value": o, "count": sum(1 for d in kept if t(idx.docs[d])), "active": o in options}
                 for o, t in OPTIONS.items()]

    # Ties between equally relevant results: latest campaign, then the student's académie,
    # then a deterministic hash of the formation code. The hash ignores every attribute
    # (selectivity, size, name): alphabetical order would always favour "A…" establishments
    # and capacity order would systematically favour large, accessible programmes.
    ranked = sorted(kept,
                    key=lambda d: (-round(scores[d], 6), -(idx.docs[d]["session"] or 0),
                                   0 if near and idx.docs[d]["acad_mies"] == near else 1,
                                   _tiebreak(idx.docs[d]["cod_aff_form"])))
    if place and not ranked and places:
        # audit 8 fifth pass (« lycée Saint-Louis prépa » = 0: Saint-Louis is also a town): a place that leaves nothing is read
        # again as words of a name, and the page says so; eighth pass (« Lycée Albert de Mun », « INSA Rouen » = 0): ANY place
        # that leaves nothing, not only one starting with a NAME_STARTS word (a result found WITH the place is never re-read)
        again = search(con, typed, fili=fili, academie=academie, selective=selective, near=near, options=options,
                       offset=offset, limit=limit, places=False)
        # every typed word must then be found (never a partial answer: « xyz grenoble » is not a name of Grenoble's formations)
        if again["total"] and not again["partial"]:
            again["notes"] = [*again["notes"], PLACE_AS_WORDS.format(place=place)]
            return again
    page = ranked[offset: offset + limit]
    return {
        "mode": "uai" if uai else "text", "query": q, "terms": terms, "interpretation": interp,
        "notes": notes, "partial": partial, "total": len(ranked), "offset": offset, "limit": limit,
        # every value, never a top-N: a dropdown must offer each académie the results contain, and
        # the active selection is always present so the control reflects the filter in force
        "facets": {**{k: [{"value": v, "count": c} for v, c in cnt.most_common() if v] for k, cnt in facets.items()},
                   "options": opt_facet},
        "options": list(options),
        "apprentissage": apprenti,     # audit PR 4: the query named apprenticeship (an option the page applies, never a label)
        "results": [{**{k: idx.docs[d][k] for k in PUBLIC},
                     "lib_comp_voe_ins": clean_complement(idx.docs[d])} for d in page],
    }
