"""Red team of the short help bubbles (owner, 29 December 2026): 40 words at most, the whole method one step away.

    python scripts/redteam_methode_courte.py [--real] [--browser]

MC1 coverage: every key that app.js gives to tip() has a short text and a method, no short text is left without its « i », and the text
    under a heading is the one of that heading
MC2 length and words: at most 40 words, sentences of at most 30, no jargon, « vous », never a chance but to deny it, definitions of the glossary word for word;
    the same for the « i » without a method (badges, estimate) and for the change of 2025
MC3 truth: every number is in the long method and equals the code's constant, with its direction (« au moins », « moins de »)
    and its denominator (« parmi »); the zones' sentences are played against journey._zone, a bac pro's own specialty included; the caution that prevents each misreading is there (a list written here, not read from the code)
MC4 the way to the method: the page's own viewGlossaire prints each whole method once under a stable address, opens it, escapes what it prints;
    the measured change of 2025 whole; the words in the order of the alphabet, accents apart
MC5 the « i »: the attribute, the description read aloud and the panel carry the same short text, escaped, and the link of its method
MC6 browser (--browser): every « i » of ten pages (thirteen readings, by bac) at 360 and 1280 px, of the four main ones at 320, 390 and 1440 px, light and dark: opened, whole on the screen,
    44 px, the link reached with a finger and with the keyboard, the method open on the page it leads to; back: the same tab, the same « i » with
    the focus, found again by a second back, given up once the student scrolls, held when an answer comes late
MC7 mutants: every seeded bug is caught, every bubble turned into its contrary too (MC2-MC3)
"""
from __future__ import annotations

import argparse
import html as H
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import apitext  # noqa: E402  (sprint 8.3: the server, whole)
import nodefile  # noqa: E402

STATIC = ROOT / "suptracker" / "static"
MOTS, PHRASE = 40, 30
# words of a method text that a student should not meet in a bubble
JARGON = re.compile(r"doublette|percentile|intervalle|wilson|cohorte|dénominateur|échantillon|agrég|encadrement|lignée|vivier|médian[^e]|SIES|"
                    r"probabilit|statistiquement|algorithm|\b[a-z]+_[a-z_]+\b|[\U0001F000-\U0001FFFF\u2600-\u27BF]", re.I)
FAMILIER = re.compile(r"\b(?:tu|ton|ta|tes|toi|votre niveau est|proches? du vôtre|proche de votre niveau|garanti\w*|assuré\w*)\b", re.I)
CLASSE = re.compile(r"\bmeilleure?s? (?:formation|chance)|\bplus de chances\b|\bclassement des\b", re.I)
# a sentence that names a chance denies it (« ce n'est pas », « ce ne sont pas », « jamais », « pas des »)
NIE = re.compile(r"(?:pas (?:une |des |votre )|pas votre |jamais une |donc pas une )chances?\b", re.I)
# written by hand from the long methods: what the short text must still say
# (a number with its direction, a « parmi » with its denominator: MC3 refuses the number or the « parmi » that no line here holds)
GARDE = {
    "taux_acces_ens": ["Indicateur officiel", "candidats de la phase principale", "au moins aussi bon que celui du dernier candidat appelé", "pas votre chance", "publié par le ministère"],
    "funnel": ["des vœux, des candidats classés ou appelés, puis des admis", "jusqu'à 10 vœux", "ne donne donc pas une chance d'admission"],
    "part_terminale_generale_en_position_admis_pp": ["Parmi les candidats de terminale classés assez haut", "venant de terminale générale", "le total fait 100 %", "Ce n'est pas une chance"],
    "part_terminale_techno_en_position_admis_pp": ["Parmi les candidats de terminale classés assez haut", "venant de terminale technologique", "le total fait 100 %", "Ce n'est pas une chance"],
    "part_terminale_pro_en_position_admis_pp": ["Parmi les candidats de terminale classés assez haut", "venant de terminale professionnelle", "le total fait 100 %", "Ce n'est pas une chance"],
    "serie_offer": ["L'accès estimé", "propositions reçues par ce bac", "Moins de 20 candidats : fragile", "Jamais une chance",
                    "part du taux d'accès officiel", "La zone lit d'abord un taux publié pour votre bac, s'il existe"],
    "subwish": ["partagent les mêmes candidats", "N'additionnez donc pas", "publié pour chacune"],
    "low_n": ["Avec moins de 10 admis, une seule personne change beaucoup", "Ne tirez pas de conclusion", "Ils ne servent pas non plus"],
    "peers": ["même programme", "a une valeur plus basse", "Ce n'est pas une note de qualité", "Sous 5 formations, c'est instable", "la même année"],
    "lineage": ["même établissement et même code", "le lien est déduit", "ne sont jamais reliés", "le code a changé", "noms les plus proches dans le même établissement"],
    "journey_stage1": ["parmi les candidats ayant vos deux spécialités", "au moins une proposition", "toute la France", "Ce n'est pas votre chance", "un vœu dans la filière", "années réunies"],
    "journey_gate": ["parmi les admis", "au moins 1,5 fois sa part habituelle", "Peu courante : moins de 2 % des admis", "Ce n'est pas une chance",
                     "Pour un bac général, les propositions comptent aussi"],
    "journey_cdf": ["Parmi les nouveaux bacheliers admis les années passées", "votre mention ou une mention plus basse", "tous les bacs", "ce n'est pas votre chance", "Elle réunit tous les bacs."],
    "journey_bg": ["Parmi les admis de votre bac", "votre mention ou une mention plus basse", "ne publie pas", "fourchette", "Ce n'est pas une chance",
                   "le site affiche la fourchette que ses chiffres permettent"],
    "planb": ["du même programme", "plus accessible", "admis des années passées", "ailleurs", "pour votre profil"],
    "journey_zones": ["Résultats passés, pas des chances", "Sécurité : taux d'accès d'au moins 70 %, et au moins la moitié des admis avec votre mention ou moins",
                      "accès très ouvert, cible, ambitieux, hors-profil (presque aucun admis avec cette mention)"],
    "journey_zones:bp": ["Résultats passés, pas des chances", "Sécurité : taux d'accès d'au moins 70 %. S'il réunit d'autres spécialités, il faut aussi au moins la moitié des admis avec votre mention ou moins",
                         "accès très ouvert, cible, ambitieux, hors-profil"],
    "journey_groups": ["dernier candidat de ce groupe qui a reçu une proposition"],
    "timing": ["Parmi les admis", "avant les résultats du bac, puis avant la fin de la phase principale", "Chaque part inclut la précédente", "Ce ne sont pas des chances",
               "avait déjà reçu sa proposition"],
    "offer": ["d'après la carte Parcoursup", "handicap, lisez aussi la fiche", "propose aujourd'hui"],
    "success": ["pas cette seule licence", "même profil", "passés, pas des chances", "tous les nouveaux bacheliers de l'université dans cette grande discipline", "étudiants de même profil en France"],
    "but": ["pas ce seul BUT", "profil des inscrits", "passés, pas des chances", "toutes ses spécialités de BUT", "l'âge ou la mention au bac"],
    "master": ["tous les entrants en première année de master", "pas les seuls diplômés de cette licence", "passés, pas des chances", "tient compte de leur profil"],
    "passerelles": ["Après la L1 : la part des inscrits partis l'année suivante", "postule plusieurs fois", "ce ne sont pas des chances", "les candidatures et les admis de l'université"],
    "insertion": ["en emploi salarié en France quelques mois après, parmi ceux qui ont quitté les études", "ne sont pas comptés", "Ceux qui continuent leurs études"],
    "fiabilite": ["A : solide", "B : à nuancer", "C : fragile", "ne dit pas si le chiffre est bon", "du nombre de personnes, de l'ancienneté du chiffre"],
    "lycee": ["votre lycée, pas vous", "ne change pas votre zone", "n'est jamais envoyé", "les résultats au bac comparés à ceux attendus pour ces élèves"],
    "metier_formations": ["La liste est nationale", "ce n'est pas une promesse d'emploi"],
    "licence_master": ["l'emploi salarié à 18 mois", "ne sont pas des personnes", "Ce ne sont pas des chances d'admission ou d'emploi", "dans la même grande discipline"],
    "voeux": ["accepte 10 vœux, hors sous-vœux", "Ce ne sont pas des chances d'admission", "relue pour votre profil actuel"],
    "metiers": ["Onisep", "niveau d'études minimum", "poursuivre ses études après ce diplôme"],
    "cereq": ["Parmi les jeunes en emploi", "3 et 6 ans après les études", "Chiffre national", "pas pour cette formation", "passés, pas des chances",
              "dit que son emploi correspond à sa formation", "pour ce plus haut diplôme"],
    "salaires": ["nets par mois, ramenés à un temps plein, 18 mois après le diplôme", "temps partiels compris, ne les comparez pas", "la moitié gagnait moins", "passés, pas le vôtre",
                 "Salaires du ministère", "Revenus du Céreq"],
    "prevision": ["dans 80 % des cas : il peut en sortir", "C'est une estimation, pas un chiffre officiel", "jamais une chance", "tirée des années passées", "Elle vise à contenir le vrai chiffre"],
    "repere": ["votre mention ou moins", "dans 80 % des cas", "Ce ne sont pas des chances d'admission", "pour la prochaine campagne", "Elles visent à contenir le vrai chiffre"],
    "mentions": ["Parmi les admis qui passaient le bac l'année de leur candidature", "décrivent les admis", "ce ne sont pas des chances", "publiées par le ministère"],
}
# a text that means the contrary (MC7): each word of a pair, wherever it stands in a bubble, replaced by the other
CONTRAIRES = [("au moins", "au plus"), ("moins de", "plus de"), ("Moins de", "Plus de"), ("Avec moins", "Avec plus"), ("avant", "après"), ("Après", "Avant"), ("Sous 5", "Au-dessus de 5"),
              ("nets", "bruts"), ("plus basse", "plus haute"), ("ou moins", "ou plus"), ("gagnait moins", "gagnait plus"), ("presque aucun", "presque tous"), ("très bas", "très haut"),
              ("inclut", "exclut"), ("temps plein", "temps partiel"), ("minimum", "maximum"), ("compris", "exclus"), ("plus accessible", "moins accessible"),
              ("ceux qui ont quitté les études", "tous les diplômés"), ("les jeunes en emploi", "tous les jeunes sortis"), ("armi les admis", "armi les candidats"),
              ("armi les candidats", "armi les admis"), ("candidats ayant vos deux spécialités", "candidats"), ("Ce n'est pas", "C'est"), ("ce n'est pas", "c'est"),
              ("ne sont pas", "sont"), ("ne sont jamais", "sont"), ("n'est jamais", "est"), ("ne change pas", "change"), ("ne dit pas", "dit"), ("ne donne donc pas", "donne donc"),
              ("ne servent pas", "servent"), ("ne publie pas", "publie"), ("n'est pas celui", "est celui"), (", pas ", " et "), ("hors ", "avec "), ("dernier", "premier"),
              ("solide", "fragile"), ("fragile", "solide"), ("N'additionnez donc pas", "Additionnez donc"), ("ne les comparez pas", "comparez-les"), ("Ne tirez pas", "Tirez")]
# the words that stand just before an « i », by key: the text of another heading cannot be put under this one (read by hand, 29 December 2026)
TITRES = {
    "taux_acces_ens": r"Taux d'accès(?: officiel| \(phase principale\)|, et part des bacs généraux parmi les appelés)", "funnel": r"trois étapes distinctes|à chaque étape",
    "peers": r"Position dans la filière.*", "lineage": r"Historique de la lignée|d'une année à l'autre.*", "planb": r"plus accessible pour vous", "success": r"Réussite en licence|vu le profil des inscrits",
    "but": r"Réussite en BUT|vu le profil des inscrits", "master": r"le master|vu le profil des inscrits|entrés en L1", "fiabilite": r"· fiabilité", "passerelles": r"entrer en master",
    "licence_master": r"chaque master côte à côte", "prevision": r"Prévision.*|</strong>", "metiers": r"Les métiers visés", "cereq": r"Le métier correspond-il à la formation \?",
    "insertion": r"Insertion (?:professionnelle|après le BUT)", "salaires": r"Combien gagnent les diplômés \?", "offer": r"Bon à savoir", "timing": r"Quand arrivent les propositions \?|Proposition dès l'ouverture",
    "mentions": r"Admis par mention au bac|par série de bac", "low_n": r"moins de \$\{META\.low_n_threshold\} admis\.", "journey_groups": r"Votre groupe d'appel", "voeux": r"Mes vœux",
    "metier_formations": r"Du métier aux formations", "journey_bg": r"avec votre mention ou moins\"\}", "subwish": r"non additionnables\.",
}
# the glossary's own definitions, reused word for word (owner's rule: 40 words or fewer and the same thing said)
REPRIS = {"taux_acces_ens": "taux_acces", "journey_groups": "groupe_appel", "planb": "plan_b", "voeux": "mes_voeux",
          "metier_formations": "du_metier_aux_formations", "metiers": "metiers_onisep", "insertion": "insertion"}


def base(k: str) -> str:
    """« key:serie » is the short text of one bac: its method is the key's."""
    return k.split(":")[0]


def module(src: str):
    """glossary.py from its text (a mutant is never written on the disk)."""
    import types
    m = types.ModuleType("suptracker.glossary_rt")
    m.__package__ = "suptracker"
    exec(compile(src, "glossary.py", "exec"), m.__dict__)
    return m


class Ctx:
    def __init__(self):
        from suptracker import api
        self.js = (STATIC / "app.js").read_text(encoding="utf-8")
        self.css = (STATIC / "style.css").read_text(encoding="utf-8")
        self.api = apitext.API.read_text(encoding="utf-8")
        self.src = (ROOT / "suptracker" / "glossary.py").read_text(encoding="utf-8")
        self.methode = dict(api.METHODOLOGY)
        self.lire()

    def lire(self):
        m = module(self.src)
        self.bulles, self.glossaire, self.liste = dict(m.BULLES), dict(m.GLOSSARY), m.as_list()


CHECKS: list = []          # (title, function), in the order of the file


def check(titre: str):
    def deco(f):
        CHECKS.append((titre, f))
        return f
    return deco


def mots(t: str) -> list[str]:
    return t.split()                                  # the strict count: a lone « : » counts too


def phrases(t: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.!?])\s+", t.strip()) if s]


def cles(js: str) -> tuple[set, list]:
    """Every key given to tip(), and the calls whose key cannot be read here."""
    out, inconnus = set(), []
    for m in re.finditer(r"(?<![\w.$])tip\(((?:[^()]|\([^()]*\))*)\)", js):
        a = m.group(1).strip()
        if js[max(0, m.start() - 12): m.start()].endswith("function "):
            continue
        lit = re.fullmatch(r'"([a-z0-9_:]+)"', a)
        choix = re.fullmatch(r'\w+ === "\w+" \? "([a-z0-9_:]+)" : "([a-z0-9_:]+)"', a)
        if lit:
            out.add(lit.group(1))
        elif choix:
            out |= set(choix.groups())
        elif a == "partVoie(p)[0]":                   # the three official shares, one per bac
            out |= set(re.findall(r'"(part_terminale_\w+)"', js[js.index("const PART_GEN = "):js.index("const partVoie = ")]))
        else:
            inconnus.append(a[:60])
    return out, inconnus


# ---------------------------------------------------------------- checks
@check("MC1 every « i » has its short text")
def mc1(c) -> list:
    k, inconnus = cles(c.js)
    bad = [("tip() of an unread key", x) for x in inconnus]
    bad += [("an « i » without a text", x) for x in sorted(k - set(c.bulles))] + [("a text without its « i »", x) for x in sorted(set(c.bulles) - k)]
    bad += [("no long method", x) for x in sorted({base(k) for k in c.bulles} - set(c.methode))]
    # the text under a heading is the text of that heading
    for m in re.finditer(r'(?<![\w.$])tip\("([a-z_]+)"\)', c.js):
        avant = c.js[max(0, m.start() - 120): m.start()].split("\n")[-1]
        if m.group(1) in TITRES and not re.search(rf"(?:{TITRES[m.group(1)]})\s*(?:\$\{{|\"\s*\+\s*)$", avant):
            bad.append(("an « i » under another heading", m.group(1), avant[-60:]))
    if 'tip(serie === "bp" ? "journey_zones:bp" : "journey_zones")' not in c.js:
        bad.append("a bac pro reads the zones of another bac")
    if len(k) < 30:
        bad.append(f"{len(k)} keys only")
    return bad


@check("MC2 40 words at most, plain words")
def mc2(c) -> list:
    bad = []
    for k, t in c.bulles.items():
        if not t or len(mots(t)) > MOTS:
            bad.append((k, f"{len(mots(t))} words"))
        bad += [(k, f"a sentence of {len(mots(s))} words") for s in phrases(t) if len(mots(s)) > PHRASE]
        bad += [(k, m.group(0)) for r in (JARGON, FAMILIER, CLASSE) for m in r.finditer(t)]
        if len(re.findall(r"\bchances?\b", t, re.I)) != len(NIE.findall(t)):
            bad.append((k, "a chance that is not denied"))
        if t.strip()[-1:] not in ".":
            bad.append((k, "no full stop"))
        if len(mots(c.methode.get(base(k), ""))) > MOTS and len(mots(t)) >= len(mots(c.methode[base(k)])):
            bad.append((k, "no shorter than its method"))
    bad += [(k, "not the glossary's own words") for k, g in REPRIS.items() if c.bulles.get(k) != c.glossaire[g][1]]
    for nom, t in libres(c).items():                  # the « i » without a method: the badges, the estimate, the change of 2025
        bad += [(nom, f"{len(mots(t))} words")] if not t or len(mots(t)) > MOTS and nom not in LONGS else []
        bad += [(nom, f"a sentence of {len(mots(s))} words") for s in phrases(t) if len(mots(s)) > PHRASE]
        bad += [(nom, m.group(0)) for m in FAMILIER.finditer(t)] + [(nom, "a chance that is not denied")] * bool(re.search(r"\bchances?\b", t) and not re.search(r"\bn(?:i|'est pas) une chance", t))
        bad += [(nom, "without", w) for w in LIBRES[nom] if w not in t]
    return bad


# every other text an « i » shows: written in app.js, with what it must still say
# one exception to the 40 words, by name: the owner's text of 13 December 2026 on the fees, kept word for word until they choose another
LONGS = {"FRAIS_NE_HELP"}
LIBRES = {
    "LAS_HELP": ["enseignements de santé", "médecine, maïeutique, odontologie, pharmacie ou kinésithérapie", "Ce n'est pas la formation classique", "remplace le PASS et les L.AS", "À la rentrée 2027"],
    "PAID_HELP": ["frais de scolarité", "fiche Parcoursup"], "FRAIS_HELP": ["La fiche fait foi", "boursiers"], "FRAIS_LIRE_HELP": ["la fiche fait foi"],
    "FRAIS_NE_HELP": ["La fiche Parcoursup cite un coût de formation de plus de 1 000 € par an pour les étudiants non éligibles au financement de la Région. C'est le cas par exemple de certaines personnes en reprise d'études. Un employeur ou un organisme de formation professionnelle peut alors le prendre en charge. Les étudiants éligibles à ce financement ne le paient pas. La fiche fait foi : lisez « Combien ça coûte » sur la page de la formation."],
    "ESTIM_DEF": ["pas un chiffre officiel, ni une chance"], "CARTE_APP_NOTE": ["ni zone, ni taux d'accès", "trouver un employeur"], "RETIREE_TXT(ABS.session)": ["Vérifiez sur Parcoursup"], "absenteText(ABS.session)": ["Vérifiez sur Parcoursup"],
    "ruptureTxt(true)": ["Depuis 2025", "n'est plus calculé comme avant", "ne comparez pas les taux de 2025 et d'avant", "notre constat", "les rapports publics des formations", "Nous n'avons pas trouvé d'annonce du ministère"],
    "ruptureTxt(true, RUPT_RANGS)": ["Depuis 2025, les rangs publiés du dernier candidat appelé ne sont plus comptés comme avant", "ne comparez pas les rangs de 2025 et d'avant", "notre constat",
                                     "les chiffres du ministère", "Nous n'avons pas trouvé d'annonce"],
}


def decl(js: str, nom: str) -> str:
    """A top-level constant (one line) or function of app.js."""
    m = re.search(rf"^const {nom} = .*$", js, re.M) or re.search(rf"^function {nom}\(.*?^}}", js, re.M | re.S)
    return m.group(0) + "\n"


# what the build measured (rupture.served), the numbers of the page of 29 December 2026
MESURE = {"taux_acces_ens": {"depuis": 2025, "apres": {"n": 10865, "egal": 0.999, "ecart": 0.0}, "avant": {"n": 412, "egal": 0.61, "ecart": 3.7},
                             "strates": {"selective": {"apres": {"n": 5000, "egal": 0.999, "ecart": 0.0}, "avant": {"n": 352, "egal": 0.55, "ecart": 4.3}},
                                         "non_selective": {"apres": {"n": 5865, "egal": 0.999, "ecart": 0.0}, "avant": {"n": 60, "egal": 0.97, "ecart": 0.1}}}},
          "rang_dernier_appele": {"depuis": 2025, "apres": {"n": 14191, "egal": 0.9999, "ecart": 0.0}, "avant": {"n": 41086, "egal": 0.283, "ecart": 10.6}}}
RUPT = ("fmt", "RUPT_TAUX", "ruptureOf", "ruptureTxt")


def libres(c) -> dict:
    """The texts, by the name app.js gives them; a name this file does not know is a failure (KeyError)."""
    noms = set(re.findall(r"(?<!const )tipTxt\(((?:[^()]|\([^()]*\))+)\)", c.js)) | set(re.findall(r'data-tip="\$\{esc\(((?:[^()]|\([^()]*\))+)\)\}"', c.js))
    noms = (noms - {"t"}) | {"ruptureTxt(true)", "ruptureTxt(true, RUPT_RANGS)"}
    if noms != set(LIBRES):
        raise KeyError(f"an « i » this file does not read: {sorted(noms ^ set(LIBRES))}")
    prog = f"const META = {json.dumps({'ruptures': MESURE})}, ABS = {{ session: 2027 }};\n" + "".join(decl(c.js, n) for n in (*RUPT, "ABSENTE_POURQUOI", *sorted({x.split("(")[0] for x in noms} - set(RUPT))))
    return noeud(prog + "process.stdout.write(JSON.stringify({" + ", ".join(f"{json.dumps(n)}: {n}" for n in sorted(noms)) + "}));")


def nombres(t: str) -> set:
    return set(re.findall(r"\d+(?:[,.]\d+)?", t))


@check("MC3 true, with its caution")
def mc3(c) -> list:
    from suptracker import calibration as CAL
    from suptracker import config
    from suptracker import journey as J
    bad = [(k, "without its caution", w) for k, ws in GARDE.items() for w in ws if w not in c.bulles.get(k, "")]
    bad += [(k, "no caution listed here") for k in c.bulles if k not in GARDE]
    for k, t in c.bulles.items():
        reste = t
        for w in sorted(GARDE.get(k, []), key=len, reverse=True):
            reste = reste.replace(w, " ")
        bad += [(k, "a number or a denominator without its guard", m) for m in re.findall(r".{0,20}(?:\d|\b[Pp]armi\b).{0,20}", reste)]
        # « Parcoursup accepte 10 vœux » is the glossary's own approved sentence; the method says 30, the site's own limit
        dans = nombres(c.methode.get(base(k), "")) | ({"10"} if k == "voeux" else set())
        bad += [(k, "a number its method does not hold", n) for n in sorted(nombres(t) - dans)]
    z, g = J.ZONE_RULES, J.GATE_RULES
    attendu = {"journey_zones": {f"{z['securite_access']:g}"}, "journey_zones:bp": {f"{z['securite_access']:g}"}, "low_n": {str(config.LOW_N_THRESHOLD)}, "peers": {str(config.MIN_PEERS)},
               "journey_gate": {f"{g['predilection_lift']:g}".replace(".", ","), f"{100 * g['atypique_share']:g}"},
               "serie_offer": {str(J.PAIR_MIN_CONFIRMED)}, "prevision": {f"{100 * CAL.LEVEL:g}"}, "repere": {f"{100 * CAL.LEVEL:g}"}}
    bad += [(k, "not the code's threshold", v) for k, v in attendu.items() if nombres(c.bulles.get(k, "")) != v]
    # the zones' sentences, played word for word against the code, for every rate and share: « très bas » is under 30 % or 15 in 100
    # (the method's numbers), « presque aucun » under 2 in 100. ouverte: a non-selective licence of the student's secteur, whose
    # « accès très ouvert » takes the place of the three others (journey.OUVERT_REMPLACE)
    def lue(k: str, taux: float, part: float, spe: bool, ouverte: bool = False) -> set:
        t = c.bulles.get(k, "")
        s = float((re.search(r"Sécurité : taux d'accès d'au moins (\d+) %", t) or [0, "nan"])[1])
        reste = set(re.split(r", ", (re.search(r"Sinon : ([^.]+)\.$", t) or [0, ""])[1]))
        if k.endswith(":bp"):
            if "S'il réunit d'autres spécialités, il faut aussi au moins la moitié des admis" not in t:
                return set()
            sec = taux >= s and (spe or part >= 0.5)
            return {"securite"} if sec else {z for z, m in (("ouvert", "accès très ouvert"), ("cible", "cible"), ("ambitieux", "ambitieux"), ("hors_profil", "hors-profil")) if m in reste}
        if ", et au moins la moitié des admis" not in t:
            return set()
        if taux >= s and part >= 0.5:
            return {"securite"}
        if ouverte:
            return {"ouvert"} if "accès très ouvert" in reste else {"cible"}
        if part < 0.02 and "hors-profil (presque aucun admis avec cette mention)" in reste:
            return {"hors_profil"}
        if (taux < 30 or part < 0.15) and "ambitieux" in reste:
            return {"ambitieux"}
        return {"cible"} if "cible" in reste else set()

    def codee(taux: float, part: float, spe: bool, ouverte: bool = False) -> str:
        zone = J._zone(taux, part, spe)
        return "ouvert" if ouverte and zone in J.OUVERT_REMPLACE else zone
    grille = [(t, p) for t in (0, 10, 29.9, 30, 50, 69.9, 70, 85, 90, 100) for p in (0, 0.019, 0.02, 0.10, 0.149, 0.15, 0.3, 0.49, 0.5, 0.8, 1)]
    for k, spe in (("journey_zones", False), ("journey_zones:bp", False), ("journey_zones:bp", True)):
        for licence in (False, True):
            cas = [(t, p, licence and J.tres_ouvert("Licence", "formation non sélective", {"taux": t, "source": "fiche", "candidats": 50})) for t, p in grille]
            faux = [(t, p, codee(t, p, spe, o)) for t, p, o in cas if codee(t, p, spe, o) not in lue(k, t, p, spe, o)]
            bad += [(k, "the rule says otherwise", f"own specialty: {spe}, open licence: {licence}", faux[:3])] if faux else []
    # why a bac pro has its own: the sentence of the others is false for a rate read on the specialty
    if not any(J._zone(t, p, True) not in lue("journey_zones", t, p, True) for t, p in grille):
        bad.append(("journey_zones:bp", "no longer needed"))
    return bad


def corps(js: str, debut: str, fin: str) -> str:
    i = js.index(debut)
    return js[i: js.index(fin, i)]


def noeud(prog: str):
    r = nodefile.run(["node", "-e", prog], capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise RuntimeError(r.stderr[-500:])
    return json.loads(r.stdout)


def esc_js(js: str) -> str:
    return corps(js, "const esc = ", "\n") + "\n"


def glossaire(c, glossary: list, methodology: dict, adresse: str) -> dict:
    """The page's own viewGlossaire, with elements that only remember what they were given."""
    return noeud(esc_js(c.js) + f"const META = {{ glossary: {json.dumps(glossary)}, methodology: {json.dumps(methodology)}, ruptures: {json.dumps(MESURE)} }};\n"
                 + "".join(decl(c.js, n) for n in RUPT)
                 + "const vus = {}, faits = {};\nconst el = (id) => (vus[id] = vus[id] || { id, innerHTML: '', value: '', dataset: {} });\n"
                 "const titre = { dataset: {}, tagName: 'H2', scrollIntoView() { faits.la = 'h2'; } }, resume = { dataset: {}, tagName: 'SUMMARY', scrollIntoView() { faits.la = 'summary'; } };\n"
                 "const mot = { offsetTop: 0, querySelector: () => titre };\n"
                 "const $view = { innerHTML: '' }, window = { innerHeight: 600 }, ACCESS_LABEL = {}, a11yScrollRegions = () => {}, api = () => new Promise(() => {});\n"
                 "const document = { getElementById: (id) => { if (!id.startsWith('methode-')) return el(id); if (!el('gl-list').innerHTML.includes(`id=\"${id}\"`)) return null;\n"
                 "  faits.but = id; return faits.d = { closest: () => mot, querySelector: () => resume, offsetTop: 100, open: false }; } };\n"
                 + corps(c.js, "function viewGlossaire(q) {", "\n}\n") + "\n}\n"
                 + f"viewGlossaire({json.dumps(adresse)});\n"
                 "process.stdout.write(JSON.stringify({ liste: el('gl-list').innerHTML, champ: /value=\"([^\"]*)\"/.exec($view.innerHTML)[1], but: faits.but || null, "
                 "ouvert: !!(faits.d && faits.d.open), la: faits.la || null, focus: titre.dataset.arrivee || null }));")


@check("MC4 the whole method at its address")
def mc4(c) -> list:
    bad = []
    r = glossaire(c, c.liste, c.methode, "")
    for k in {base(x) for x in c.bulles}:
        n = r["liste"].count(f'id="methode-{k}"')
        if n != 1:
            bad.append((k, f"{n} addresses on the glossary page"))
            continue
        bloc = r["liste"][r["liste"].index(f'id="methode-{k}"'):].split("</details>")[0]
        if c.methode.get(k, "?") not in H.unescape(bloc):
            bad.append((k, "its method is not whole under its address"))
    # a method shared by two words opens on the word it is about
    ou = {g["methode"]: g["key"] for g in c.liste if g.get("ancre")}
    bad += [(k, "opens on another word", ou.get(k)) for k, w in {"taux_acces_ens": "taux_acces", **{k: g for k, g in REPRIS.items()}}.items() if ou.get(k) != w]
    # the change of 2025: what was measured, whole and unchanged (rupture.phrase), once, under the method its « i » leads to
    from suptracker import rupture as RU
    phrase = RU.phrase(MESURE["taux_acces_ens"])
    bloc = H.unescape(r["liste"][r["liste"].index('id="methode-taux_acces_ens"'):].split("</details>")[0])
    if phrase not in bloc or H.unescape(r["liste"]).count(phrase) != 1 or not all(w in phrase for w in ("99,9 % des 10\u202f865", "55 % des 352")):
        bad.append(("the measured change is not whole on the glossary page", bloc[-200:]))
    # the order a reader expects: an accent changes nothing (« Étapes » at E, never after Z)
    plat = lambda t: t.lower().translate(str.maketrans("àâäéèêëîïôöùûüç", "aaaeeeeiioouuuc")).replace("œ", "oe")  # noqa: E731
    termes = [plat(g["terme"]) for g in c.liste]
    bad += [("out of the alphabet", b) for a, b in zip(termes, termes[1:]) if a > b]
    if [plat(H.unescape(x)) for x in re.findall(r"<h2>(.*?)</h2>", r["liste"])] != termes:
        bad.append("the page prints another order")
    a = glossaire(c, c.liste, c.methode, "methode-planb")
    if (a["but"], a["ouvert"], a["la"], a["focus"], a["champ"]) != ("methode-planb", True, "h2", "1", ""):
        bad.append(("the address of a method", {k: v for k, v in a.items() if k != "liste"}))
    m = glossaire(c, c.liste, c.methode, "mention")                             # a word searched keeps working
    if m["champ"] != "mention" or 'id="g-mention"' not in m["liste"] or 'id="g-boursier"' in m["liste"]:
        bad.append(("a searched word", m["champ"]))
    f = glossaire(c, c.liste, c.methode, "methode-inconnue")
    if f["but"] or "gl-item" not in f["liste"]:
        bad.append("an unknown method empties the page")
    x = '"><img src=x onerror=alert(1)>'
    h = glossaire(c, [{"key": x, "terme": x, "definition": x, "methode": x, "ancre": True}], {x: x}, x)
    if "<img" in h["liste"] or "<img" in h["champ"]:
        bad.append("a hostile text reaches the glossary page unescaped")
    if '"bulles": G.BULLES,' not in c.api or '"methodology": METHODOLOGY,' not in c.api or '"glossary": G.as_list(),' not in c.api:
        bad.append("/api/meta does not serve the short texts, the methods and the glossary")
    return bad


@check("MC5 the same text shown and read aloud, with the link")
def mc5(c) -> list:
    bad = []
    prog = esc_js(c.js) + "let META = %s;\n" + corps(c.js, "const tip = (key) => {", "\n};") + "\n};\nprocess.stdout.write(JSON.stringify(%s));"
    r = noeud(prog % (json.dumps({"bulles": c.bulles, "methodology": c.methode}), "Object.fromEntries(%s.map((k) => [k, tip(k)]))" % json.dumps(sorted(c.bulles))))
    for k, h in r.items():
        a = {n: H.unescape(v) for n, v in re.findall(r'([a-z-]+)="([^"]*)"', h)}
        if a.get("data-tip") != c.bulles[k] or not a.get("aria-description", "").endswith(c.bulles[k]) or len(a.get("aria-description", "")) > len(c.bulles[k]) + 20:
            bad.append((k, "the bubble and the description are not the short text"))
        if a.get("data-methode") != base(k) or a.get("aria-haspopup") != "dialog" or a.get("aria-label") != "i : explication":
            bad.append((k, "no way to its method"))
    x = '"><img src=x>'
    h = noeud(prog % (json.dumps({"bulles": {x: x}}), f"[tip({json.dumps(x)}), tip('rien')]"))
    if "<img" in h[0] or h[1] != "":
        bad.append(("hostile or unknown key", h))
    if noeud(prog % (json.dumps({"methodology": {"but": "long"}}), "tip('but')")).count("long") != 2:
        bad.append("an answer of the day before leaves the page without its « i »")
    # the « i » of the change of 2025: the access rate's leads to its method; the ranks' has its own words, and no method tells its change
    n = noeud(esc_js(c.js) + f"const META = {json.dumps({'ruptures': MESURE})};\n" + "".join(decl(c.js, x) for x in (*RUPT, "RUPT_WHAT", "ruptureCut", "ruptureNote"))
              + "process.stdout.write(JSON.stringify([[ruptureNote([2024, 2025]), ruptureTxt(true)], [ruptureNote([2024, 2025], RUPT_RANGS), ruptureTxt(true, RUPT_RANGS)]]));")
    for (note, dit), (sujet, autre, cle, boite) in zip(n, (("taux d'accès", "rangs", "taux_acces_ens", "dialog"), ("rangs publiés", "taux d'accès", None, None))):
        a = {x: H.unescape(v) for x, v in re.findall(r'([a-z-]+)="([^"]*)"', note)}
        if a.get("data-tip") != dit or a.get("aria-description") != dit or a.get("data-methode") != cle or a.get("aria-haspopup") != boite:
            bad.append(("the note of the change", note[-300:]))
        if sujet not in H.unescape(note.split("<button")[0]) or sujet not in dit or autre in dit:
            bad.append(("the « i » explains something else than its note", sujet, dit))
    p = corps(c.js, "const TIP_LONG = 600;", "// the phone turned")
    lien = noeud(esc_js(c.js) + corps(c.js, "const methodeLien = ", "\n") + "\nprocess.stdout.write(JSON.stringify([methodeLien('but'), methodeLien('\"><img>')]));")
    if lien[0] != '<a href="#/glossaire/methode-but">Lire la méthode complète</a>' or "<img" in lien[1]:
        bad.append(("the link", lien))
    bad += [w for w in ("const cle = tip.dataset.methode;", "if (!cle && (!narrow() ||", '${cle ? methodeLien(cle) : ""}<button type="button">Fermer</button>') if p.count(w) != 1]
    if 'if (a === "glossaire") return viewGlossaire(b || "");' not in c.js:
        bad.append("the address of a method is not read")
    # the heading that holds an « i » names the page without it
    bad += [("a page named with its « i »", m) for m in re.findall(r"<h1>[^<`]*\$\{tip\(", c.js)]
    if 'content: attr(data-tip) "\\A Appuyez sur « i » pour lire la méthode complète."' not in c.css:
        bad.append("the bubble of a computer does not say how to read on")
    return bad


NAVIGUE = r"""
const { chromium } = require("playwright");
(async () => {
  const [B, F, MODE] = [process.argv[1], JSON.parse(process.argv[2]), JSON.parse(process.argv[3])];
  const b = await chromium.launch(), bad = [], vus = new Set(); let lectures = 0;
  const bg = { serie: "bg", spe1: "MATHS", spe2: "PC", mention: "ab", academie: "Lyon", statut: "terminale", lycee: F.lycee }, bt = { serie: "bt", mention: "b", academie: "Lyon", statut: "terminale" };
  const [w, h, dark] = MODE, tel = w <= 720;
  const c = await b.newContext({ viewport: { width: w, height: h }, hasTouch: tel, isMobile: tel, colorScheme: dark ? "dark" : "light" });
  const p = await c.newPage(); p.on("pageerror", (e) => bad.push(["JS", String(e).slice(0, 200)]));
  const [fic, a0, z0] = JSON.parse(process.argv[5] || "[]");          // a bug seeded in a file, read from the disk
  if (fic) await p.route(`**/${fic}*`, async (r) => { const s = require("fs").readFileSync(process.argv[6] + "/" + fic, "utf8"); if (!s.includes(a0)) bad.push(["anchor"]);
    await r.fulfill({ contentType: fic.endsWith("css") ? "text/css" : "text/javascript", body: s.replace(a0, () => z0) }); });
  await p.goto(B + "/#/info/aide", { waitUntil: "networkidle" });
  const go = async (hash, prof, sel) => {
    await p.evaluate(([x, l]) => { localStorage.setItem("profile", JSON.stringify(x)); if (l) { localStorage.setItem("voeux", JSON.stringify(l)); localStorage.setItem("basket", JSON.stringify(l)); } }, [prof, F.liste]);
    await p.goto("about:blank"); await p.goto(B + "/" + hash, { waitUntil: "networkidle" });
    await p.waitForSelector(sel || ".tip[data-methode]", { timeout: 20000 }).catch(() => bad.push([hash, "no « i »"])); await p.waitForTimeout(500);
  };
  // every « i » in sight: opened, measured, closed
  const pages = new Set(), tous = async (nom) => {
    pages.add(nom.split(" ")[0]); lectures++;
    const r = await p.evaluate(async () => {
      const out = [], pause = () => new Promise((f) => requestAnimationFrame(() => f()));
      document.querySelectorAll("#view details").forEach((d) => { d.open = true; });
      const vu = (e) => e.getClientRects().length > 0 && getComputedStyle(e).visibility !== "hidden";
      // a note and its « i » speak of the same thing: the ranks of the last candidate called, or the access rate
      document.querySelectorAll(".rupt-note .tip").forEach((t) => { const rangs = t.parentNode.textContent.includes("les rangs publiés"), d = t.dataset;
        out.push({ k: rangs ? "note rangs" : "note taux", e: (rangs ? d.tip.includes("les rangs publiés") && !d.methode : d.tip.includes("le taux d'accès") && d.methode === "taux_acces_ens") ? "" : "the note's « i » speaks of something else" }); });
      const une = async () => { for (const t of [...document.querySelectorAll(".tip")].filter(vu)) {
        const dit = t.dataset.tip, m = t.dataset.methode, k = Object.keys(META.bulles).find((x) => META.bulles[x] === dit) || (m || "") + " " + dit.slice(0, 40); if (out.some((x) => x.k === k)) continue;
        const nb = dit.trim().split(/\s+/).length; if (nb > 40) { out.push({ k, e: `${nb} words` }); continue; }          // with a method or without
        if (!m) { out.push({ k, e: "" }); continue; }
        t.scrollIntoView({ block: innerWidth > 720 ? "end" : "center" });      // low on a computer: the panel then opens above
         await pause(); t.click(); await pause();
        const e = document.getElementById("tip-panneau"); if (!e) { out.push({ k, e: "closed" }); continue; }
        const r = e.getBoundingClientRect(), x = e.querySelector(".tip-texte"), a = e.querySelector("a"), f = e.querySelector("button"), A = a.getBoundingClientRect(), Z = f.getBoundingClientRect();
        const haut = document.elementFromPoint(A.left + 5, A.top + 5), pb = [];
        if (x.textContent.replace(/\u00a0/g, " ") !== dit.replace(/\u00a0/g, " ") || a.getAttribute("href") !== "#/glossaire/methode-" + m || !(k in META.bulles ? k.split(":")[0] === m : m === "taux_acces_ens" && dit === ruptureTxt(true))) pb.push("text");
        if (r.top < 0 || r.left < 0 || r.bottom > innerHeight + 1 || r.right > innerWidth + 1) pb.push("out of the screen " + [r.left, r.top, r.right, r.bottom].map(Math.round));
        if (x.scrollHeight > x.clientHeight + 1) pb.push("scrolls"); if (A.height < 44 || Z.height < 44) pb.push("under 44 px");
        if (!e.contains(haut)) pb.push("hidden"); if (document.documentElement.scrollWidth > innerWidth) pb.push("the page scrolls sideways");
        if (getComputedStyle(t, "::after").display !== "none" && getComputedStyle(t, "::after").content !== "none") pb.push("the bubble too");
        f.click(); await pause(); if (document.getElementById("tip-panneau")) pb.push("stays");
        out.push({ k, e: pb.join(", ") }); } };
      const onglets = [...document.querySelectorAll('[data-tabs] [role="tab"]')];
      if (!onglets.length) await une(); else for (const o of onglets) { o.click(); await pause(); document.querySelectorAll("#view details").forEach((d) => { d.open = true; }); await une(); }
      return out;
    });
    for (const x of r) { vus.add(x.k); if (x.e) bad.push([nom, x.k, x.e]); }
  };
  // the « i » of a tab, its method, back: the same tab, the same « i » at the same place; the address never says the tab, a plain visit opens the first
  const ouvert = () => p.$eval('[data-tabs] [aria-selected="true"]', (t) => t.dataset.tabKey + (document.getElementById(t.getAttribute("aria-controls")).hidden ? " hidden" : "")).catch(() => "none");
  const compte = () => p.evaluate(() => { if (!window.vrai) { window.vrai = window.track; window.envois = 0; window.track = (t, x) => { if (x && x.a === "onglet") window.envois++; return window.vrai(t, x); }; } return window.envois; });
  const retour = async (url, onglet, methodes) => {
    await compte(); let lu = null;
    await p.locator(`[data-tab-key="${onglet}"]`).click(); const ici = p.url();
    if (!ici.endsWith(url)) bad.push(["address", ici]);
    for (const m of methodes) {
      await p.keyboard.press("Shift");                                   // a gesture: the place found again is given up
      const i = p.locator(`[id$="-${onglet}"] .tip[data-methode="${m}"]`).first(), haut = () => i.evaluate((e) => (e.getClientRects().length && !e.closest("details:not([open])") ? Math.round(e.getBoundingClientRect().top) : null)).catch(() => null);
      await i.evaluate((e) => { for (let d = e.closest("details"); d; d = d.parentElement.closest("details")) d.open = true; e.scrollIntoView({ block: "center" }); }); await p.waitForTimeout(400);
      const avant = await haut(), nb = await compte(); await i.click(); await p.locator("#tip-panneau a").click(); await p.waitForTimeout(500);
      if (!p.url().endsWith("#/glossaire/methode-" + m)) bad.push([m, "no method", p.url()]);
      await p.goBack(); await p.waitForSelector("[data-tabs]", { timeout: 20000 }).catch(() => 0); await p.waitForTimeout(500);
      if (p.url() !== ici || await ouvert() !== onglet) { bad.push([m, "back to another tab", p.url(), await ouvert()]); return; }
      let apres = await haut(); for (let k = 0; k < 6 && (apres === null || Math.abs(apres - avant) > 3); k++) { await p.waitForTimeout(400); apres = await haut(); }      // a late answer of the page
      if (apres === null || Math.abs(apres - avant) > 3) bad.push([m, "back to another place", avant, apres]);
      if (await compte() !== nb) bad.push([m, "a tab counted again", nb, await compte()]);
      lu = { m, i, haut, avant };
    }
    if (lu) {
      // the « i » has the focus, its bubble closed; forward and back again, without a gesture: the same; Tab goes on from there
      const clavier = async (quand) => { const [la, dit] = await lu.i.evaluate((e) => [document.activeElement === e, getComputedStyle(e, "::after").display]); if (!la) bad.push([lu.m, quand, "the keyboard is elsewhere"]); else if (dit !== "none") bad.push([lu.m, quand, "the bubble is open"]); };
      const revenu = async () => { await p.waitForSelector("[data-tabs]", { timeout: 20000 }).catch(() => 0); await p.waitForTimeout(900); };
      const y = () => p.evaluate(() => Math.round(scrollY));
      await clavier("back"); await p.keyboard.press("Meta+ArrowRight"); await p.goForward();   // Cmd + arrow: forward on a Mac, not a gesture
      await p.waitForTimeout(600); await p.goBack(); await revenu();
      if (!(await p.evaluate(() => Array.isArray(history.state && history.state.i))) || Math.abs(await lu.haut() - lu.avant) > 3) bad.push([lu.m, "the second back", lu.avant, await lu.haut()]);
      await clavier("back again"); const y0 = await y(); await p.keyboard.press("Tab"); await p.waitForTimeout(200);
      if (Math.abs(await y() - y0) > h) bad.push(["Tab throws the page away", y0, await y()]);
      // the student scrolls: from now on back finds the place they chose, never the « i » 900 px away (a late answer may move the page a little)
      await p.mouse.move(w / 2, h / 2); await p.mouse.wheel(0, -900); await p.waitForTimeout(500); const y1 = await y(); if (Math.abs(y1 - y0) < 300) bad.push(["no scroll", y0, y1]);
      await p.evaluate(() => { location.hash = "#/info/aide"; }); await p.waitForTimeout(500); await p.goBack(); await revenu();
      if (Math.abs(await y() - y1) > 300) bad.push([lu.m, "back to the « i » after the student scrolled away", y1, await y()]);
    }
    const premier = await p.$eval("[data-tabs] [role=tab]", (t) => t.dataset.tabKey);
    await p.evaluate(() => { location.hash = "#/info/aide"; }); await p.waitForTimeout(500);
    await p.goBack(); await p.waitForSelector("[data-tabs]", { timeout: 20000 }).catch(() => 0); await p.waitForTimeout(400); if (await ouvert() !== onglet) bad.push([url, "back to another tab", await ouvert()]);
    await p.goForward(); await p.waitForTimeout(500);
    await p.evaluate((x) => { location.hash = x; }, url); await p.waitForSelector("[data-tabs]"); await p.waitForTimeout(500);
    if (await ouvert() !== premier) bad.push([url, "a plain visit opens another tab", await ouvert()]);
  };
  await go("#/f/" + F.licence, bg); await retour("#/f/" + F.licence, "emploi", ["metiers", "cereq"]);
  // an answer that comes after the page (Plan B, above): the « i » stays where it was, in a browser that does not hold the scroll by itself (Safari)
  { await p.addStyleTag({ content: "* { overflow-anchor: none !important; }" }); await p.locator('[data-tab-key="admission"]').click(); await p.waitForSelector('#panel-fiche-admission .tip[data-methode="planb"]').catch(() => 0);
    const i = p.locator('#panel-fiche-admission .tip[data-methode="timing"]').first(), haut = () => i.evaluate((e) => Math.round(e.getBoundingClientRect().top)).catch(() => null);
    await i.evaluate((e) => { for (let d = e.closest("details"); d; d = d.parentElement.closest("details")) d.open = true; e.scrollIntoView({ block: "center" }); }); await p.waitForTimeout(400);
    const avant = await haut(); await i.click(); await p.locator("#tip-panneau a").click(); await p.waitForTimeout(400);
    let tard = 0; await p.route("**/api/planb*", (r) => setTimeout(() => { tard++; r.continue().catch(() => 0); }, 1200));
    await p.goBack(); await p.waitForSelector("[data-tabs]", { timeout: 20000 }).catch(() => 0); await p.waitForTimeout(2600); const apres = await haut();
    if (!tard) bad.push(["no late request"]); if (apres === null || Math.abs(apres - avant) > 3) bad.push(["a late answer moves the « i »", avant, apres]);
    await p.unroute("**/api/planb*"); }
  const mt = await p.$eval('#panel-fiche-emploi a[href^="#/metiers/"]', (x) => x.getAttribute("href")).catch(() => null);
  if (!mt) bad.push(["no job page"]); else { await go(mt, bg, '[data-tabs="metier"]'); await retour(mt, "avenir", []); }                 // the other page with tabs
  if (process.argv[4] === "onglets") { console.log(JSON.stringify({ bad, vus: [] })); await b.close(); return; }
  await go("#/parcours", bg); await p.locator("[data-type]").first().waitFor();
  if (!(await p.$('[data-type="licence sciences juridiques"]'))) await p.locator("#allf").click();   // a phone opens on five filières
  await p.locator('[data-type="licence sciences juridiques"]').click(); await p.waitForSelector('#stage3 .tip[data-methode="journey_zones"]'); await p.waitForTimeout(500);
  await tous("parcours bg");
  // the link, with a finger or with the keyboard alone
  const t = p.locator('#stage3 .tip[data-methode="journey_zones"]').first();
  if (tel) { await t.tap(); await p.locator("#tip-panneau a").tap(); }
  else {
    await p.evaluate(() => document.activeElement.blur()); await p.mouse.move(2, 2); await t.scrollIntoViewIfNeeded(); await t.hover();
    const dit = await t.evaluate((e) => getComputedStyle(e, "::after").content); if (!dit.includes("Appuyez sur") || !dit.includes("d'au moins 70 %")) bad.push(["bubble", dit]);
    await t.click(); if (await t.evaluate((e) => getComputedStyle(e, "::after").display) !== "none" || !(await p.$("#tip-panneau"))) bad.push(["click", "the bubble too"]);
    await p.keyboard.press("Escape"); await p.mouse.move(2, 2); if (await p.$("#tip-panneau")) bad.push(["Escape", "stays"]);
    await t.focus(); await p.keyboard.press("Enter"); await p.keyboard.press("Tab");
    if (await p.evaluate(() => document.activeElement.textContent) !== "Lire la méthode complète") bad.push(["keyboard", "the link is not the next stop"]);
    await p.keyboard.press("Enter");
  }
  await p.waitForTimeout(700);
  const g = await p.evaluate(() => { const d = document.getElementById("methode-journey_zones"), r = d && d.getBoundingClientRect(); return { url: location.hash, open: !!d && d.open, whole: !!d && d.querySelector("p").textContent.replace(/\u00a0/g, " ") === META.methodology.journey_zones.replace(/\u00a0/g, " "),
    vue: !!d && r.top >= 0 && r.top < innerHeight * 0.75, focus: document.activeElement.dataset.arrivee === "1", reste: !!document.getElementById("tip-panneau"), large: document.documentElement.scrollWidth - innerWidth }; });
  if (g.url !== "#/glossaire/methode-journey_zones" || !g.open || !g.whole || !g.vue || !g.focus || g.reste || g.large > 0) bad.push(["glossary", g]);
  await p.goBack(); await p.waitForTimeout(600); if (!/parcours/.test(p.url())) bad.push(["back", p.url()]);
  await go("#/voeux", bg); if (await p.title() !== "Mes vœux — SupCompass") bad.push(["title", await p.title()]); await tous("voeux");
  await go("#/metiers", bg); if (await p.title() !== "Du métier aux formations — SupCompass") bad.push(["title", await p.title()]); await tous("metiers");
  await go("#/f/" + F.licence, bg); await tous("licence");
  if (!process.argv[4]) {
    await go("#/parcours", bt); await tous("parcours bt");
    // no filière left from the reading before: its « i » would answer the wait, and the page drawn again under the check (a slow answer) would lose it
    await p.evaluate(() => localStorage.removeItem("drill")); await go("#/parcours", { ...bt, serie: "bp" }); await p.locator("[data-type]").first().click(); await p.waitForSelector('#stage3 .tip[data-methode="journey_zones"]'); await p.waitForTimeout(500);
    if (await p.$eval('#stage3 .tip[data-methode="journey_zones"]', (e) => e.dataset.tip !== META.bulles["journey_zones:bp"])) bad.push(["a bac pro reads another zone rule"]);
    await tous("parcours bp");
    for (const [n, cod, pr] of [["but", F.but, bg], ["bts", F.bts, bt], ["bts pro", F.bts, { ...bt, serie: "bp" }], ["sous-voeu", F.sous, bg]]) { await go("#/f/" + cod, pr); await tous(n); }
    await go("#/evolution/" + F.licence, bg); await tous("evolution");
    await go("#/compare", bg); await tous("compare");
    await go("#/qualite", bg); await tous("qualite");
  }
  console.log(JSON.stringify({ bad, vus: [...vus].sort(), pages: pages.size, lectures }));
  await b.close();
})();
"""
PAGES = (10, 13)          # ten pages, some for several bacs: thirteen readings
ECRANS = [(320, 568, 0), (360, 640, 1), (390, 844, 0), (1280, 800, 0), (1440, 900, 1)]


def formations(db: Path) -> dict:
    import duckdb
    con = duckdb.connect(str(db), read_only=True)

    def un(cond):
        return con.execute(f"SELECT cod_aff_form FROM core.formation_year WHERE session = (SELECT max(session) FROM core.formation_year) AND {cond} "
                           "ORDER BY voe_tot DESC, cod_aff_form LIMIT 1").fetchone()[0]
    f = {"licence": un("lib_for_voe_ins ILIKE 'Licence - Droit%'"), "but": un("lib_for_voe_ins ILIKE 'BUT - Informatique%'"),
         "bts": un("lib_for_voe_ins ILIKE 'BTS%Maintenance%'"), "sous": un("subwish_flag"), "lycee": None}
    con.close()
    f["liste"] = [f["licence"], f["but"]]
    return f


class Site:
    """The application on a free port."""

    def __init__(self, db: Path):
        self.db = db

    def __enter__(self):
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
        s.close()
        env = {**os.environ, "SUPTRACKER_ANALYTICS_DIR": tempfile.mkdtemp(), "SUPTRACKER_DB": str(self.db)}
        self.p = subprocess.Popen([sys.executable, "-m", "uvicorn", "suptracker.api:app", "--port", str(port), "--log-level", "warning"], cwd=str(ROOT), env=env)
        for _ in range(120):
            try:
                socket.create_connection(("127.0.0.1", port), 0.5).close()
                break
            except OSError:
                time.sleep(0.5)
        return f"http://127.0.0.1:{port}"

    def __exit__(self, *a):
        self.p.terminate()


def visite(base: str, f: dict, ecran: tuple, court: bool | str, seme: tuple = ()) -> dict:
    r = nodefile.run(["node", "-e", NAVIGUE, base, json.dumps(f), json.dumps(ecran), court if isinstance(court, str) else "court" if court else "", json.dumps(seme), str(STATIC)],
                     capture_output=True, text=True, timeout=300)
    return json.loads(r.stdout) if r.returncode == 0 else {"bad": [["crash", r.stderr[-400:]]], "vus": []}


@check("MC6 browser (--browser): every « i » opened, whole on the screen, its link followed")
def mc6(c, browser, db: Path) -> tuple[list, str]:
    if not browser:
        return [], "skipped (run with --browser)"
    f, bad, vus, lu = formations(db), [], set(), (0, 0)
    with Site(db) as base:
        for e in ECRANS:                          # every page on one phone and one computer, the four main ones on the others
            d = visite(base, f, e, e not in (ECRANS[1], ECRANS[3]))
            bad += [(e[0], *x) for x in d["bad"]]
            vus |= set(d["vus"])
            lu = max(lu, (d.get("pages", 0), d.get("lectures", 0)))
    from suptracker import prevision as PV
    # « lycee » needs a stored lycée; the ranges leave the pages once their campaign is over (prevision.passee)
    absents = (set(c.bulles) | {"note rangs", "note taux"}) - vus - {"lycee"} - ({"prevision", "repere"} if PV.passee(PV.HOLDOUT + 1) else set())
    if absents:
        bad.append(("never seen", sorted(absents)))
    if lu != PAGES:                               # the numbers of the docstring and of the README
        bad.append(("pages read", lu))
    return bad, f"{len(vus)} different « i » opened, {lu[0]} pages read {lu[1]} times, {len(ECRANS)} screens"


# (where, name, anchor, replacement, the check that must fail)
MUTANTS = (
    ("js", "a dead key again", 'data-title="Mes vœux">Mes vœux ${tip("voeux")}</h1>${overTen}', 'data-title="Mes vœux">Mes vœux ${tip("mes_voeux")}</h1>${overTen}', "MC1"),
    ("js", "a key computed", 'tip("planb")}</h3>', "tip(x.cle)}</h3>", "MC1"),
    ("src", "a text forgotten", '    "subwish": (', '    "subwich": (', "MC1"),
    ("src", "forty-one words", "N'additionnez donc pas ces nombres.", "N'additionnez donc pas ces nombres, même quand les écoles sont voisines, que leurs chiffres se ressemblent et que tout le monde le fait.", "MC2"),
    ("src", "a chance promised", "Résultats passés, pas des chances de \"\n                \"réussite.", "Ce sont vos chances de \"\n                \"réussite.", "MC2"),
    ("src", "jargon", "le lien est déduit des noms", "la lignée est déduite des noms", "MC2"),
    ("src", "a definition reworded", '"planb": _mot("plan_b")', '"planb": "Une formation du même programme, d\'après les admis des années passées."', "MC2"),
    ("src", "« proche du vôtre »", "au moins la moitié des admis avec \"\n                      \"votre mention ou moins", "des admis au niveau \"\n                      \"proche du vôtre", "MC2"),
    ("src", "a sentence that never ends", "pas pour cette formation. Résultats passés, pas des chances.", "pas pour cette formation, ce sont des résultats passés, pas des chances, à lire avec prudence.", "MC2"),
    ("src", "another threshold", "d'au moins 70 %", "d'au moins 80 %", "MC3"),
    ("src", "a number of nowhere", "dans 80 % des cas. Ce ne sont pas", "dans 95 % des cas. Ce ne sont pas", "MC3"),
    ("src", "« or lower » lost", "des admis avec \"\n                      \"votre mention ou moins.", "des admis avec \"\n                      \"votre mention.", "MC3"),
    ("src", "the estimate not said", "L'accès estimé pour votre bac", "L'accès pour votre bac", "MC3"),
    ("src", "a typed limit", '{config.MIN_PEERS} formations', "6 formations", "MC3"),
    ("src", "the link opens on another word", "premier.setdefault(m, k)", "premier[m] = k", "MC4"),
    ("src", "no address", '"ancre": bool(m) and premier[m] == k', '"ancre": False', "MC4"),
    ("src", "a method printed nowhere", 'niveau. En cas de handicap, lisez aussi la fiche Parcoursup.", "offer")', 'niveau. En cas de handicap, lisez aussi la fiche Parcoursup.", None)', "MC4"),
    ("js", "two methods at the same address", '${g.ancre ? ` id="methode-${esc(g.methode)}"` : ""}', ' id="methode-${esc(g.methode)}"', "MC4"),
    ("js", "the method cut", "${esc(META.methodology[g.methode])}</p>", "${esc(META.methodology[g.methode].slice(0, 200))}</p>", "MC4"),
    ("js", "the address searched as a word", 'if (but) q = "";', "", "MC4"),
    ("js", "the method stays folded", "  d.open = true;\n  // the word", "  // the word", "MC4"),
    ("js", "the method's address raw", 'id="methode-${esc(g.methode)}"', 'id="methode-${g.methode}"', "MC4"),
    ("js", "the focus left behind", '  la.dataset.arrivee = "1";\n', "", "MC4"),
    ("api", "the short texts not served", '        "bulles": G.BULLES,', '        # "bulles"', "MC4"),
    ("js", "the long text back in the bubble", "META?.bulles?.[key] || META?.methodology?.[cle]", "META?.methodology?.[cle]", "MC5"),
    ("js", "the long text read aloud", 'aria-description="Méthodologie : ${esc(t)}" data-tip="${esc(t)}" data-methode', 'aria-description="Méthodologie : ${esc(META.methodology?.[key])}" data-tip="${esc(t)}" data-methode', "MC5"),
    ("js", "the bubble raw", 'data-tip="${esc(t)}" data-methode', 'data-tip="${t}" data-methode', "MC5"),
    ("js", "no way to the method", ' data-methode="${esc(cle)}"', "", "MC5"),
    ("js", "an address of one bac", 'data-methode="${esc(cle)}"', 'data-methode="${esc(key)}"', "MC5"),
    ("js", "the change of 2025 without its method", ' data-methode="${RUPT_TAUX}"', "", "MC5"),
    ("js", "the change of 2025 whole in the bubble", "t = ruptureTxt(true, ind);", "t = ruptureTxt(false, ind);", "MC5"),
    ("js", "the note on the ranks explains the access rate", "t = ruptureTxt(true, ind);", "t = ruptureTxt(true);", "MC5"),
    ("js", "the note on the ranks leads to the access rate", '${ind === RUPT_RANGS ? "" : ` data-methode', '${false ? "" : ` data-methode', "MC5"),
    ("js", "the change said by the ministry", "Nous n'avons pas trouvé d'annonce du ministère.\"", "Le ministère l'annonce.\"", "MC2"),
    ("js", "the measure cut from the glossary", "<strong>Ce changement, mesuré :</strong> ${esc(ruptureTxt())}", "${esc(ruptureTxt(true))}", "MC4"),
    ("js", "the measure under two words", "g.ancre && g.methode === RUPT_TAUX", "g.methode === RUPT_TAUX", "MC4"),
    ("js", "the owner's text on the fees cut", " Les étudiants éligibles à ce financement ne le paient pas.", "", "MC2"),
    ("js", "a badge's text too long", "const LAS_HELP = \"", "const LAS_HELP = \"Cette formation est proposée par une université partenaire. \" + \"", "MC2"),
    ("js", "the L.AS without its caution", " Ce n'est pas la formation classique.", "", "MC2"),
    ("js", "the salaries' text under another heading", 'Insertion professionnelle ${tip("insertion")}', 'Insertion professionnelle ${tip("salaires")}', "MC1"),
    ("js", "a bac pro reads the others' rule", 'tip(serie === "bp" ? "journey_zones:bp" : "journey_zones")', 'tip("journey_zones")', "MC1"),
    ("src", "a bac pro asked for both on their specialty", "S'il réunit d'autres spécialités, \"\n                         \"il faut", "\"\n                         \"Il faut", "MC3"),
    ("src", "« Hors-profil » called ambitieux", ", hors-profil (presque aucun admis avec \"\n                      \"cette mention)", "\"\n                      \"", "MC3"),
    ("src", "« Accès très ouvert » unnamed", "Sinon : accès très ouvert, cible, ambitieux, hors-profil (", "Sinon : cible, ambitieux, hors-profil (", "MC3"),
    ("src", "« Accès très ouvert » unnamed for a bac pro", "Sinon : accès très ouvert, cible, \"", "Sinon : cible, \"", "MC3"),
    ("src", "« Étapes » after « Zones »", "_ordre(kv[1][0])", "kv[1][0].lower()", "MC4"),
    ("js", "a panel without its link", '${cle ? methodeLien(cle) : ""}', "", "MC5"),
    ("js", "the link elsewhere", "#/glossaire/methode-${esc(k)}", "#/glossaire/${esc(k)}", "MC5"),
    ("js", "a computer without the panel", "if (!cle && (!narrow() ||", "if ((!narrow() ||", "MC5"),
    ("js", "« Mes vœux i » in the tab", '<h1 data-title="Du métier aux formations">', "<h1>", "MC5"),
    ("css", "the bubble does not say how to read on", ' "\\A Appuyez sur « i » pour lire la méthode complète."', "", "MC5"),
)
# what only a browser sees: (screen, name, file, anchor, replacement, a word of the failure)
VIVANTS = (
    (1280, "the panel far from its « i »", "app.js", "  tipPlace();\n  el.firstChild", "  el.firstChild", "out of the screen"),
    (1280, "the panel under the edge of the window", "app.js", "bas + h > window.innerHeight && haut > 0 ? haut : bas", "bas", "out of the screen"),
    (1280, "the bubble under the panel", "style.css", ".tip.tip-ouvert::after { display: none; }", "", "the bubble too"),
    (360, "a link too low for a finger", "style.css", "display: flex; align-items: center; min-height: 44px; width: fit-content;", "", "under 44 px"),
    (360, "a phone's panel as wide as a computer's", "style.css", "left: 12px; right: 12px; width: auto; bottom", "left: 12px; width: 420px; bottom", "out of the screen"),
    (320, "the method at the bottom of a small screen", "app.js", "d.offsetTop - mot.offsetTop > window.innerHeight / 2", "false", "glossary"),
    (360, "back opens the first tab", "app.js", "=== garde)) open(garde, true);", "=== garde)) void 0;", "back to another tab"),
    (360, "back leaves the « i » elsewhere", "app.js", "la ? [t, i[2]] :", "la ? [t, 0] :", "back to another place"),
    (1280, "back leaves the keyboard at the top", "app.js", 't.classList.add("tip-off"); t.focus({ preventScroll: true }); }\n    return la;', "}\n    return false;", "the keyboard is elsewhere"),
    (1280, "back opens the bubble", "app.js", 'debut < 4000) { t.classList.add("tip-off"); ', "debut < 4000) { ", "the bubble is open"),
    (360, "a Mac's « forward » keys forget the « i »", "app.js", "(e.altKey || e.metaKey)", "(e.altKey)", "the second back"),
    (360, "the page's own scroll forgets the « i »", "app.js", "html.scrollHeight === long && Math.abs(window.scrollY - pose) > 2", "true", "the second back"),
    (360, "the « i » kept after the student left it", "app.js", "{ ...(history.state || {}), i: null }", "{ ...(history.state || {}) }", "scrolled away"),
    (360, "a tab counted at each back", "app.js", "    if (rendu) return;\n", "", "counted again"),
    (360, "a late answer pushes the « i » away", "app.js", "  if (vue) { vue.observe($view); vue.observe(document.body); }", "", "a late answer"),
    (1280, "the tab in the address", "app.js", 'onglet: k }, "")', 'onglet: k }, "", location.hash + "?" + k)', "address"),
    (360, "every visit opens the last tab", "app.js", "const garde = history.state && history.state.onglet;", "const garde = window.der = (history.state && history.state.onglet) || window.der;", "a plain visit opens another tab"),
)
ONGLETS = ("back to another tab", "back to another place", "address", "a plain visit opens another tab", "the keyboard is elsewhere", "the bubble is open", "the second back",
           "scrolled away", "counted again", "a late answer")          # seen by the first visit alone
PAR_NOM = {"MC1": mc1, "MC2": mc2, "MC3": mc3, "MC4": mc4, "MC5": mc5}


@check("MC7 mutants: every seeded bug is caught, in the browser too (--browser)")
def mc7(c, browser: bool = False, db: Path | None = None) -> tuple[list, str]:
    import copy
    bad, n = [], 0
    for ou, nom, a, z, attendu in MUTANTS:
        vrai = getattr(c, ou)
        if vrai.count(a) < 1 or a == z:
            bad.append((nom, "anchor"))
            continue
        m = copy.copy(c)
        setattr(m, ou, vrai.replace(a, z))
        n += 1
        try:
            if ou == "src":
                m.lire()
            pris = bool(PAR_NOM[attendu](m))
        except Exception:  # noqa: BLE001  a broken module or page is a caught bug
            pris = True
        if not pris:
            bad.append((nom, "not caught"))
    # every text turned into its contrary, one word at a time
    for k, t in c.bulles.items():
        for a, z in CONTRAIRES:
            for x in re.finditer(re.escape(a), t):
                m = copy.copy(c)
                m.bulles = {**c.bulles, k: t[: x.start()] + z + t[x.end():]}
                n += 1
                if not (mc3(m) or mc2(m)):
                    bad.append((k, f"« {a} » read « {z} »", "not caught"))
    if browser:
        f = formations(db)
        with Site(db) as base:
            for w, nom, fic, a, z, mot in VIVANTS:
                n += 1
                d = json.dumps(visite(base, f, next(e for e in ECRANS if e[0] == w), "onglets" if mot in ONGLETS else True, (fic, a, z))["bad"], ensure_ascii=False)
                if mot not in d or "anchor" in d:
                    bad.append((nom, d[:200]))
    return bad, f"{n} tried" + ("" if browser else ", those of the browser skipped")


def run(real: bool = False, browser: bool = False, db: Path = ROOT / "data" / "suptracker.duckdb", checks: set | None = None) -> list[dict]:
    c, out = Ctx(), []
    for titre, f in CHECKS:
        k = titre.split()[0]
        if checks and k not in checks:
            continue
        try:
            bad, info = f(c, browser, Path(db)) if k in ("MC6", "MC7") else (f(c), f"{len(c.bulles)} texts")
        except Exception as e:  # noqa: BLE001
            bad, info = [f"{type(e).__name__}: {e}"], "crash"
        out.append({"check": titre, "ok": not bad, "detail": f"{info} {bad[:8] if bad else ''}".strip()})
    if real and not checks:                               # the answer the pages read, not the module
        from fastapi.testclient import TestClient
        from suptracker.api import app
        m = TestClient(app).get("/api/meta").json()
        ok = m.get("bulles") == c.bulles and m.get("methodology") == c.methode and m.get("glossary") == c.liste
        out.append({"check": "MC8 /api/meta serves them", "ok": ok, "detail": f"{len(m.get('bulles') or {})} texts"})
    return out


def main() -> int:
    a = argparse.ArgumentParser()
    a.add_argument("--real", action="store_true")
    a.add_argument("--browser", action="store_true")
    a.add_argument("--db", type=Path, default=ROOT / "data" / "suptracker.duckdb")
    a = a.parse_args()
    res = run(a.real, a.browser, a.db)
    for r in res:
        print("PASS" if r["ok"] else "FAIL", r["check"], "|", r["detail"][:2500])
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    raise SystemExit(main())
