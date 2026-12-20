"""Reader of the « selon mon profil » block of a Parcoursup fiche (owner, 2026-12-10).

The fiche's tab « Visualiser les chiffres d'accès à la formation » loads, per type of bac (1 général, 2 technologique,
3 professionnel), a block the ministry computes for the lycéens of terminale who applied the year before:
  * the counts of the phase principale: candidates, ranked, candidates who could receive a proposal, the ACCESS RATE of that
    bac (printed truncated), candidates who joined;
  * over the last years (1 to 3), the terminale averages of those who joined, as bands (1 student in 10, 8 in 10,
    1 in 10; fewer when two bands merge), and the combinations of specialties (or the series, the specialty) from the most to the least common;
  * whether the official simulator (« Calculer le résultat ») is offered.
Everything is read by CLOSED rules on the block's own sentences (every shape seen on 628 blocks, 2026-12-10): an unknown
sentence, a count that contradicts another or a rate that is not the truncated ratio REJECTS the block whole, with its reason;
nothing is ever guessed. Published values only, never recomputed.
"""
from __future__ import annotations

import html as _html
import re

VERSION = 2
BACS = {1: "bg", 2: "bt", 3: "bp"}
VOIE = {1: ("généraux", "général", "générale"), 2: ("technologiques", "technologique", "technologique"),
        3: ("professionnels", "professionnel", "professionnelle")}
NO_BLOCK = "Cette action n'est pas possible pour le moment"
_N = r"(\d{1,6})"


def text(page: str) -> str:
    """The visible text of a block: scripts, styles and the « En savoir plus » dialog out, tags out, spaces folded."""
    t = re.sub(r"(?is)<(script|style|dialog)[^>]*>.*?</\1>", " ", page)
    t = _html.unescape(re.sub(r"<[^>]+>", " ", t)).replace("’", "'").replace("\xa0", " ")
    return re.sub(r"\s+", " ", t).strip()


def _num(s: str) -> float:
    return float(s.replace(",", "."))


def _reject(reason: str) -> dict:
    return {"ok": False, "reason": reason}


def combinaisons(page: str) -> list[list[str]]:
    """The items of the block's « pca-liste-combinaisons » list, in page order: each item's labels (two specialties for a bac
    général, a series and its specialties or one specialty otherwise)."""
    m = re.search(r'(?is)<ul[^>]*class="[^"]*pca-liste-combinaisons[^"]*"[^>]*>(.*?)</ul>', page)
    if not m:
        return []
    out = []
    for li in re.findall(r"(?is)<li[^>]*>(.*?)</li>", m.group(1)):
        cells = re.findall(r'(?is)<div[^>]*class="[^"]*pca-liste-combinaisons-item[^"]*"[^>]*>(.*?)</div>\s*</div>', li)
        labels = [text(c) for c in cells] if cells else [text(li)]
        labels = [x for x in labels if x and x != "&"]
        if len(labels) > 1 and re.fullmatch(r"soit \d{1,3}(?:[.,]\d+)? %", labels[-1]):
            labels = labels[:-1]   # the 2027 map's fiches add each pair's share of those who joined: not a specialty
        if labels:
            out.append(labels)
    return out


def parse(page: str, bac: int) -> dict:
    """The block of one type of bac. {"ok": False, "reason"} when it is not a block or is not coherent; else the published
    values: vide (no lycéen of that bac applied), annee, candidats, classes (None when « tous les candidats (*) » leaves it
    unknown), tous_classes ("" / "oui" / "sauf_diplome"), propositions, taux (None when not printed), integres, secteur
    (figures of the reference geographic sector), simulateur, base_ans (years the profile is computed on, None when no
    profile), moyennes ((share out of 10, min, max) bands, shares adding to 10, or None), combinaisons (list of label lists)."""
    if bac not in BACS or not isinstance(page, str):
        return _reject("type de bac inconnu")
    pl, sg, fem = VOIE[bac]
    t = text(page)
    if re.search(rf"Aucun lycéen de terminale {fem} n'a confirmé de vœu pour cette formation", t):
        if not re.search(rf"Lycéens bac {sg}\b", t):
            return _reject("bloc vide d'un autre bac")
        return {"ok": True, "reason": "", "vide": True, "annee": None, "candidats": 0, "classes": None, "tous_classes": "",
                "propositions": None, "taux": None, "integres": None, "secteur": False, "simulateur": False, "base_ans": None,
                "moyennes": None, "combinaisons": []}
    if not re.search(rf'class="pca-chiffres-type-bac"[^>]*data-type-bac="{bac}"', page):
        return _reject("pas un bloc")
    m = re.match(rf"Les chiffres d'accès à cette formation pour les bacs {pl} en (\d{{4}}) Étape de lecture : 2 Lycéens bac {sg} "
                 rf"Calculés pour les lycéens de la voie {fem} , candidats à cette formation en (\d{{4}}) (.*?) "
                 rf"Étape de lecture : 3 (.*?) Étape de lecture : 4 (.*)$", t)
    if not m:
        return _reject("en-tête inconnu")
    if m.group(1) != m.group(2):
        return _reject("deux années")
    annee, head, etape3, rest = int(m.group(1)), m.group(3), m.group(4), m.group(5)
    base3 = rf"Quelles ont été les possibilités d'accès à la formation des lycéens de terminale {fem}"
    if etape3 == base3 + " ?":
        secteur = False
    elif etape3 == base3 + ", issus du secteur géographique de référence de la formation ?":
        secteur = True
    else:
        return _reject("étape 3 inconnue")

    # ---- the four sentences of the timeline, each one of a closed list of shapes
    star = " (*) à l'exception de ceux dont le diplôme ne permet pas d'accéder à cette formation."
    sauf = head.endswith(star)
    if sauf:
        head = head[:-len(star)]
    g = re.match(rf"(?:{_N} candidats ont postulé|(Un) candidat a postulé) à cette formation (.*?) "
                 rf"(?:{_N} candidats ont pu recevoir une proposition d'admission Soit un taux d'accès de (\d{{1,3}}) %"
                 rf"(?: En savoir plus sur le taux d'accès)?"
                 rf"|(Un seul) candidat a pu recevoir une proposition|(Aucun) candidat n'a pu recevoir de proposition) "
                 rf"Les candidats ont refusé ou accepté cette formation "
                 rf"(?:{_N} candidats ont choisi|(Un seul) candidat a choisi|(Aucun) candidat n'a choisi) d'intégrer cette formation$",
                 head)
    if not g:
        return _reject("phrases inconnues")
    cand = int(g.group(1)) if g.group(1) else 1
    if g.group(4):
        prop, taux = int(g.group(4)), int(g.group(5))
    else:
        prop, taux = (1 if g.group(6) else 0), None
    integ = int(g.group(8)) if g.group(8) else (1 if g.group(9) else 0)
    c = g.group(3)
    tous = ""
    refuses = None
    if (k := re.fullmatch(rf"La formation a classé {_N} candidats \. {_N} ont donc été refusés", c)):
        classes, refuses = int(k.group(1)), int(k.group(2))
    elif (k := re.fullmatch(rf"La formation a classé {_N} candidats \. Un seul a été refusé", c)):
        classes, refuses = int(k.group(1)), 1
    elif (k := re.fullmatch(rf"La formation a classé un seul candidat \. {_N} ont donc été refusés", c)):
        classes, refuses = 1, int(k.group(1))
    elif c == "La formation a classé un seul candidat . L'autre a donc été refusé":
        classes, refuses = 1, 1
    elif c == "La formation a classé tous les candidats . Aucun n'a été refusé":
        classes, refuses, tous = cand, 0, "oui"
    elif c == "La formation a classé tous les candidats (*)":
        if not sauf:
            return _reject("renvoi (*) sans sa note")
        classes, tous = None, "sauf_diplome"
    elif c == "La formation a classé tous les candidats":
        classes, tous = cand, "oui"
    elif c == "La formation a refusé tous les candidats . Aucun n'est classé":
        classes, refuses = 0, cand
    elif c == "Aucun candidat n'est classé. La formation a refusé ce candidat":
        classes, refuses = 0, 1
    elif c == "La formation a classé ce candidat":
        classes, refuses = 1, 0
    else:
        return _reject("phrase des classés inconnue")
    if sauf and tous != "sauf_diplome":
        return _reject("note (*) sans son renvoi")
    # ---- the counts agree with one another, the rate is the truncated ratio
    if cand < 1:
        return _reject("aucun candidat dans un bloc plein")
    if refuses is not None and classes + refuses != cand:
        return _reject("classés + refusés != candidats")
    if not integ <= prop <= (cand if classes is None else classes) <= cand:
        return _reject("comptes incohérents")
    if taux is not None and (prop < 2 or taux != 100 * prop // cand):
        return _reject("taux différent du rapport tronqué")
    if taux is None and prop >= 2:
        return _reject("taux absent")

    # ---- step 4: the profile of those who joined
    simulateur = "Calculer le résultat" in rest
    prof = rest.rsplit(f"Quel est le profil des lycéens de terminale {fem} qui ont choisi d'intégrer cette formation ?", 1)
    if len(prof) != 2:
        return _reject("étape 4 inconnue")
    p = prof[1].strip()
    if p == f"Aucun lycéen de terminale {fem} n'a intégré cette formation.":
        return {"ok": True, "reason": "", "vide": False, "annee": annee, "candidats": cand, "classes": classes,
                "tous_classes": tous, "propositions": prop, "taux": taux, "integres": integ, "secteur": secteur,
                "simulateur": simulateur, "base_ans": None, "moyennes": None, "combinaisons": []}
    # 2025 fiches open step 4 with the years the profile is computed on; the 2027 map's fiches (campaign 2026) open it with a
    # fixed sentence on the weighting of the three last campaigns and give the years in « Parmi les élèves ... » instead
    b = re.match(r"Calculé à partir des données (?:des (\d) dernières années|(de l'année précédente))\b", p)
    hdr = re.match(r"Le calcul des possibilités d'accès prend en compte(?:, si elles existent,)? les données des trois dernières "
                   r"années\. Pour refléter l'évolution du nombre de candidats et de vœux, les données les plus récentes sont "
                   r"davantage prises en compte\. Concrètement, les données de l'année (\d{4}) ont deux fois plus de poids dans le "
                   r"calcul que l'année (\d{4}), qui a elle-même deux fois plus de poids que l'année (\d{4})\.(?: |$)", p)
    if b:
        base = int(b.group(1)) if b.group(1) else 1
    elif hdr:
        if [int(y) for y in hdr.groups()] != [annee, annee - 1, annee - 2]:
            return _reject("années de pondération inattendues")
        yrs = re.findall(r"Parmi les élèves qui ont intégré cette formation (?:les (\d) dernières années|(l'année dernière))", p)
        if len({y for y in yrs}) > 1:
            return _reject("période du profil inconnue")
        base = (int(yrs[0][0]) if yrs[0][0] else 1) if yrs else None
        if base is not None and not 1 <= base <= 3:
            return _reject("période du profil inconnue")
    else:
        return _reject("période du profil inconnue")
    lines = re.findall(r"(\d+) élèves? sur 10 avai(?:en)?t entre ([\d,]+) et ([\d,]+) de moyenne générale", p)
    moyennes = None
    if lines:
        # the bands are deciles of those who joined: 1 + 8 + 1, or fewer bands when two of them merge (1 + 9, 9 + 1, 10)
        if [int(x[0]) for x in lines] not in ([1, 8, 1], [1, 9], [9, 1], [10]):
            return _reject("tranches de moyenne inattendues")
        moyennes = [(int(n), _num(a), _num(z)) for n, a, z in lines]
        flat = [v for band in moyennes for v in band[1:]]
        if flat != sorted(flat) or flat[0] < 0 or flat[-1] > 20:
            return _reject("moyennes incohérentes")
    if len(lines) != len(re.findall(r"sur 10\b", p)):
        return _reject("ligne de moyenne inconnue")
    combos = combinaisons(page)
    if bac == 1 and any(len(it) != 2 for it in combos):
        return _reject("paire de spécialités incomplète")
    if not moyennes and not combos and "ne permettent malheureusement pas d'afficher" not in p:
        return _reject("profil ni publié ni déclaré absent")
    if not moyennes and not combos:
        base = None
    elif base is None:
        return _reject("période du profil inconnue")
    return {"ok": True, "reason": "", "vide": False, "annee": annee, "candidats": cand, "classes": classes, "tous_classes": tous,
            "propositions": prop, "taux": taux, "integres": integ, "secteur": secteur, "simulateur": simulateur, "base_ans": base,
            "moyennes": moyennes, "combinaisons": combos}
