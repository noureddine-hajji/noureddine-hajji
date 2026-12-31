"""A5 glossary (V1): the words of Parcoursup and of the statistics the site shows, in plain French
for a Terminale student. Each entry can point to the detailed method (METHODOLOGY key)."""
from __future__ import annotations

import unicodedata

from . import config
from . import prevision as PV  # PR T3 (Codex): the hold-out year is read, never typed

# The name of the answer « oui, si »: the box of « Après le 1er juin » and the two entries below follow this line. Parcoursup may now call it
# otherwise; once its new name is read in an official text (owner, 29 December 2026), it goes here, in the three sentences of app.js that name
# the answer, and in the red team's NOM (redteam_ouisi.py). SYNONYMES does not move: students will still type the former name
OUI_SI = "« oui, si »"

# what the search of the glossary page also finds an entry by; never displayed
SYNONYMES = {"oui_si": "Réponse « oui, si »", "proposition": "Réponse « oui, si »"}

GLOSSARY = {
    "voeu": ("Vœu", "Une demande d'admission que vous faites sur Parcoursup pour une formation. Vous pouvez formuler jusqu'à "
             "10 vœux (hors sous-vœux). Les chiffres de candidatures sont des vœux, pas des personnes : un même élève "
             "est compté dans chaque formation demandée.", None),
    "sous_voeu": ("Sous-vœu", "Un choix à l'intérieur d'un vœu multiple (par exemple plusieurs écoles d'un même concours "
                  "commun, ou plusieurs lycées pour un même BTS). Pour les BTS, BUT et prépas : 10 au plus par vœu, 20 au total. "
                  "Dans un concours commun, les candidatures sont partagées entre les écoles et ne s'additionnent pas.", "subwish"),
    "phase_principale": ("Phase principale", "La période où les formations envoient leurs propositions d'admission, en "
                         "juin et au début de juillet. Dès juin aussi, la phase complémentaire propose les places restées libres.", "timing"),
    "proposition": ("Proposition d'admission", f"Une réponse « oui » ou {OUI_SI} d'une formation à un vœu. Vous pouvez "
                    "l'accepter ou y renoncer. Les admis sont ceux qui ont accepté.", None),
    # owner, 29 December 2026 (« Texte validé »), word for word; red team scripts/redteam_ouisi.py
    "oui_si": (f"Réponse {OUI_SI}", "Une proposition d'admission à condition de suivre un accompagnement, par exemple des cours de "
               "remise à niveau. Dans certaines formations, les études durent alors un an de plus. Lisez la proposition dans votre "
               "dossier Parcoursup avant de répondre.", None),
    "admis": ("Admis", "Les candidats qui ont accepté définitivement la proposition d'une formation (phase principale et "
              "complémentaire).", None),
    "taux_acces": ("Taux d'accès", "Indicateur officiel publié par le ministère. C'est la part des candidats de la phase "
                   "principale dont le rang était au moins aussi bon que celui du dernier candidat appelé. "
                   "Ce n'est pas votre chance personnelle d'être admis.", "taux_acces_ens"),
    "neo_bachelier": ("Nouveau bachelier", "Un élève qui passe le bac l'année de sa candidature (par opposition à un étudiant "
                      "déjà dans le supérieur qui se réoriente). Les chiffres officiels disent « néo-bachelier ».", "mentions"),
    "mention": ("Mention au bac", "Sans mention : de 10 à 12 (le bac au rattrapage y est compté). Assez bien : de 12 à 14. Bien : de 14 à 16. "
                "Très bien : de 16 à 18. Très bien avec félicitations : 18 et plus. Les chiffres « avec votre mention ou moins » "
                "décrivent les admis des années passées. Ce n'est pas une chance.", "journey_bg"),
    "moyenne": ("Moyenne visée", "Facultative, de 8 à 20 : elle vous place à l'intérieur de votre mention (12,1 et 13,9 sont deux "
                "« assez bien » très différents). Les notes des admis ne sont pas publiées : votre position dans la mention est une "
                "estimation, donnée en fourchette, jamais une chance.", "moyenne"),
    "doublette": ("Paire de spécialités (« doublette »)", "Les deux enseignements de spécialité gardés en terminale (par "
                  "exemple Mathématiques + SES). On dit aussi « doublette ». Les options comme Mathématiques expertes ne font pas "
                  "partie de la paire et ne sont pas publiées dans les données.", "journey_stage1"),
    "serie": ("Série du bac", "Bac général, bac technologique (STMG, STI2D, ST2S…) ou bac professionnel. Les chiffres "
              "nationaux du ministère regroupent toutes les séries technologiques, et toutes les spécialités du bac pro. Le rapport du jury "
              "d'une formation donne souvent un chiffre par série : quand il existe, il passe en premier.", "serie_offer"),
    "groupe_appel": ("Groupe d'appel", "Les candidats d'une formation sont classés par groupes (par exemple « bacheliers "
                     "technologiques »). Le rang du dernier appelé est la place du dernier candidat de ce groupe qui a "
                     "reçu une proposition.", "journey_groups"),
    "secteur": ("Secteur (licences)", "Pour une licence non sélective, les candidats de l'académie de l'université sont "
                "prioritaires ; la part d'admis venant de l'académie le montre.", None),
    "boursier": ("Boursier", "Élève qui reçoit une bourse de lycée. Les formations ont un taux minimum de boursiers fixé "
                 "par le recteur.", None),
    "selective": ("Formation sélective", "Une formation qui classe et choisit ses candidats (BUT, BTS, CPGE, écoles, "
                  "certaines licences). Une licence non sélective dit « oui » tant qu'il reste des places.", None),
    "las_pass": ("PASS et L.AS", "Les deux anciennes voies d'accès aux études de santé, jusqu'à la campagne 2026. À la rentrée "
                 "2027, la Licence Portail Santé (LPS) remplace le PASS et les L.AS.", None),
    "cohorte": ("Cohorte", "Un groupe de personnes suivies ensemble, par exemple les bacheliers inscrits en L1 en 2023. "
                "Chaque chiffre du site dit de quelle cohorte il parle.", None),
    "taux_attendu": ("Taux attendu (« simulé »)", "Le taux de réussite qu'on observerait si les inscrits d'une université "
                     "réussissaient comme la moyenne nationale des étudiants de même profil. L'écart au taux observé "
                     "s'appelle la valeur ajoutée.", "success"),
    "valeur_ajoutee": ("Valeur ajoutée", "La différence, en points, entre le taux observé et le taux attendu. Elle se lit "
                       "avec prudence et ne classe pas les universités.", "success"),
    "fiabilite": ("Fiabilité (A, B, C)", "Une note qui dit à quel point un chiffre est solide (nombre de personnes, ancienneté "
                  "de la cohorte, façon de relier les sources). Elle ne dit pas si le chiffre est bon ou mauvais pour vous.", "fiabilite"),
    "ips": ("Indice de position sociale (IPS)", "Un indice publié par le ministère de l'Éducation nationale qui résume le milieu "
            "social des élèves d'un lycée (profession des parents). Plus il est élevé, plus il est favorisé en moyenne. C'est un "
            "indicateur du lycée, pas le vôtre.", "lycee"),
    "va_lycee": ("Valeur ajoutée d'un lycée", "L'écart entre les résultats du lycée au bac (réussite, mentions, accès de la "
                 "seconde au bac) et ceux qu'on attendrait vu le profil de ses élèves. Un chiffre positif veut dire que le lycée "
                 "fait mieux qu'attendu.", "lycee"),
    "repere": ("Repère (fourchette)", "Pour la prochaine campagne, l'intervalle où devraient se trouver le taux d'accès et la "
               "part d'admis avec votre mention ou moins. Il est vérifié sur les années passées : on affiche combien de fois la vraie "
               "valeur est tombée dedans. Ce n'est pas une chance d'admission.", "repere"),
    "du_metier_aux_formations": ("Du métier aux formations", "Pour un métier, les diplômes qui y mènent d'après l'Onisep et les "
                                 "formations Parcoursup qui préparent ces diplômes. La liste est nationale : ce n'est pas "
                                 "une promesse d'emploi.", "metier_formations"),
    "mes_voeux": ("Mes vœux", "Votre liste de formations, relue pour votre profil actuel. Parcoursup accepte 10 vœux, hors sous-vœux et apprentissage. "
                  "Chaque vœu reçoit sa zone, puis des règles simples comptent les zones de la liste. Ce ne "
                  "sont pas des chances d'admission.", "voeux"),
    "metiers_onisep": ("Métiers visés (Onisep)", "Les métiers auxquels prépare un diplôme, d'après l'Onisep, avec le niveau "
                       "d'études minimum pour y accéder. Certains demandent de poursuivre ses études après ce diplôme.", "metiers"),
    "cereq": ("Lien formation-emploi (Céreq)", "La part des jeunes en emploi qui disent que leur emploi correspond à leur "
              "formation, quelques années après la fin de leurs études, d'après l'enquête Génération du Céreq. C'est un "
              "chiffre national, pour tous ceux dont c'est le plus haut diplôme, pas pour une formation précise.", "cereq"),
    "prevision": ("Prévision (fourchette n+1)", "Pour la prochaine campagne, l'intervalle où devrait se trouver un indicateur "
                  "publié (taux d'accès, admis, part des terminales générales...), d'après les campagnes passées. Elle est "
                  f"testée sur l'année {PV.HOLDOUT}, cachée pendant le réglage : on affiche combien de vraies valeurs sont tombées dedans. "
                  + PV.CAL.taux_phrase() + "C'est une estimation, pas une chance d'admission.", "prevision"),
    "but": ("BUT (bachelor universitaire de technologie)", "Un diplôme en 3 ans préparé dans un IUT (institut universitaire de "
            "technologie), qui fait partie d'une université. Les chiffres de réussite publiés par le SIES sont donnés par "
            "université, toutes spécialités confondues.", "but"),
    "master": ("Master (M1, M2)", "Le diplôme en 2 ans après la licence (bac + 5). Les chiffres de réussite en master portent sur "
               "tous les étudiants entrés en M1 dans l'université et la discipline, d'où qu'ils viennent.", "master"),
    "reorientation": ("Réorientation", "Changer de formation après une année, par exemple quitter la licence après la L1 pour un BTS, "
                      "un BUT ou une école. Les chiffres du site disent combien d'inscrits en L1 l'ont fait, et vers quoi.", "passerelles"),
    "monmaster": ("MonMaster", "La plateforme nationale de candidature en master (comme Parcoursup après le bac). Ses chiffres "
                  "comptent des candidatures (vœux) et des admis, formation par formation.", "passerelles"),
    "insertion": ("Insertion professionnelle", "Ce que deviennent les diplômés après leurs études : la part en emploi salarié en France "
                  "quelques mois après, parmi ceux qui ont quitté les études. Ceux qui continuent leurs études ne sont pas comptés.", "insertion"),
    "paysage": ("Identifiant Paysage", "Le code officiel d'un établissement dans le référentiel du ministère. Il sert à relier "
                "une formation Parcoursup aux autres sources (réussite, insertion) sans se tromper d'université.", None),
    "zone": ("Zones (sécurité, accès très ouvert, cible, ambitieux)", "Un repère pour équilibrer votre liste, calculé à partir des admis des "
             "années passées. Sécurité : la plupart des candidats ont été appelés et beaucoup d'admis avaient un niveau au bac "
             "égal ou inférieur au vôtre. Ambitieux : peu de candidats ont été appelés, ou peu d'admis avaient votre niveau. "
             "Cible : entre les deux. Accès très ouvert : une licence non sélective de votre secteur qui a appelé presque tous les "
             "candidats de votre bac ou de vos deux spécialités. Ce ne sont pas des probabilités d'admission.", "journey_zones"),
    "estimation": ("Estimation", "Un chiffre calculé par SupCompass à partir de chiffres officiels publiés, quand le chiffre "
                   "officiel n'existe pas (par exemple pour vos deux spécialités dans une formation). Chaque estimation dit "
                   "comment elle est calculée. Ce n'est pas un chiffre officiel, ni une chance d'admission.", None),
    "en_position": ("Classé assez haut pour recevoir une proposition", "Un candidat dont le rang de classement a été atteint pendant la phase principale. La "
                    "formation lui a fait une proposition, ou lui en aurait fait une s'il n'avait pas déjà renoncé à ce vœu. "
                    "Les rapports des jurys et les chiffres du ministère comptent ces candidats.", "taux_acces_ens"),
    "plan_b": ("Plan B", "Une formation du même programme, ailleurs, plus accessible pour votre profil d'après les admis des "
               "années passées.", "planb"),
    # owner, 29 December 2026: the methods behind an « i » that no word of the glossary carried; each definition is also its bubble (BULLES)
    "etapes": ("Étapes de la sélection (vœux, classés, admis)", "Chaque étape compte autre chose : des vœux, des candidats classés ou "
               "appelés, puis des admis. Un même candidat peut faire jusqu'à 10 vœux. Diviser une étape par une autre ne donne donc pas "
               "une chance d'admission.", "funnel"),
    "part_generale": ("Part des terminales générales parmi les appelés", "Parmi les candidats de terminale classés assez haut pour "
                      "recevoir une proposition, la part venant de terminale générale. Avec les terminales technologique et "
                      "professionnelle, le total fait 100 %. Ce n'est pas une chance d'admission.",
                      "part_terminale_generale_en_position_admis_pp"),
    "part_techno": ("Part des terminales technologiques parmi les appelés", "Parmi les candidats de terminale classés assez haut pour "
                    "recevoir une proposition, la part venant de terminale technologique. Avec les terminales générale et "
                    "professionnelle, le total fait 100 %. Ce n'est pas une chance d'admission.",
                    "part_terminale_techno_en_position_admis_pp"),
    "part_pro": ("Part des terminales professionnelles parmi les appelés", "Parmi les candidats de terminale classés assez haut pour "
                 "recevoir une proposition, la part venant de terminale professionnelle. Avec les terminales générale et "
                 "technologique, le total fait 100 %. Ce n'est pas une chance d'admission.",
                 "part_terminale_pro_en_position_admis_pp"),
    "petit_effectif": (f"Petit effectif (moins de {config.LOW_N_THRESHOLD} admis)", f"Avec moins de {config.LOW_N_THRESHOLD} admis, une seule personne change beaucoup les "
                       "pourcentages. Ne tirez pas de conclusion de ces chiffres. Ils ne servent pas non plus à comparer les "
                       "formations de la filière.", "low_n"),
    "position_filiere": ("Position dans la filière", "La formation est comparée à celles du même programme, la même année. Le nombre "
                         "après « P » dit quelle part des autres a une valeur plus basse. Ce n'est pas une note de qualité. Sous "
                         f"{config.MIN_PEERS} formations, c'est instable.", "peers"),
    "historique": ("Historique d'une formation (lien exact ou inféré)", "Exact : même établissement et même code d'une année à "
                   "l'autre. Inféré : le code a changé, le lien est déduit des noms les plus proches dans le même établissement. "
                   "Les cas douteux ne sont jamais reliés.", "lineage"),
    "predilection": ("Filière de prédilection", "De prédilection : parmi les admis, votre profil y a au moins 1,5 fois sa part "
                     "habituelle. Peu courante : moins de 2 % des admis. Pour un bac général, les propositions comptent aussi. "
                     "Ce n'est pas une chance d'admission.", "journey_gate"),
    "part_mention": ("Admis avec votre mention ou moins", "Parmi les nouveaux bacheliers admis les années passées, la part qui avait "
                     "votre mention ou une mention plus basse. Elle réunit tous les bacs. Elle décrit des admis : ce n'est pas votre "
                     "chance d'être admis.", "journey_cdf"),
    "options": ("Options d'une formation (internat, apprentissage, à distance)", "Ce que la formation propose aujourd'hui, d'après la "
                "carte Parcoursup : internat, apprentissage, enseignement à distance, aménagements pour sportifs ou artistes de haut "
                "niveau. En cas de handicap, lisez aussi la fiche Parcoursup.", "offer"),
    "salaires": ("Salaires des diplômés", "Salaires du ministère : nets par mois, ramenés à un temps plein, 18 mois après le diplôme. "
                 "Revenus du Céreq : temps partiels compris, ne les comparez pas. Médiane : la moitié gagnait moins. Des salaires "
                 "passés, pas le vôtre.", "salaires"),
    "masters_cote": ("De la licence au master", "Chaque master de l'université dans la même grande discipline : ses admis, ses "
                     "candidatures, l'emploi salarié à 18 mois et les métiers visés. Les candidatures ne sont pas des personnes. Ce ne "
                     "sont pas des chances d'admission ou d'emploi.", "licence_master"),
}


def _mot(cle: str) -> str:
    return GLOSSARY[cle][1]


# owner, 29 December 2026: what an « i » shows, at most 40 words, per METHODOLOGY key; the method stays whole on the glossary page
# (« Méthode détaillée », #/glossaire/methode-<key>). A definition above that already says it is read word for word; the others answer
# the student's question first and keep the caution that prevents a misreading. Red team scripts/redteam_methode_courte.py
BULLES = {
    "taux_acces_ens": _mot("taux_acces"), "journey_groups": _mot("groupe_appel"), "planb": _mot("plan_b"), "voeux": _mot("mes_voeux"),
    "metier_formations": _mot("du_metier_aux_formations"), "metiers": _mot("metiers_onisep"), "insertion": _mot("insertion"),
    "funnel": _mot("etapes"), "low_n": _mot("petit_effectif"), "peers": _mot("position_filiere"), "lineage": _mot("historique"),
    "part_terminale_generale_en_position_admis_pp": _mot("part_generale"),
    "part_terminale_techno_en_position_admis_pp": _mot("part_techno"), "part_terminale_pro_en_position_admis_pp": _mot("part_pro"),
    "journey_gate": _mot("predilection"), "journey_cdf": _mot("part_mention"), "offer": _mot("options"), "salaires": _mot("salaires"),
    "licence_master": _mot("masters_cote"),
    "serie_offer": ("L'accès estimé pour votre bac part du taux d'accès officiel, corrigé selon les propositions reçues par ce bac. La "
                    "zone lit d'abord un taux publié pour votre bac, s'il existe. Moins de 20 candidats : fragile. Jamais une "
                    "chance d'admission."),
    "subwish": ("Plusieurs écoles partagent les mêmes candidats : un vœu multiple ou un concours commun. Le même nombre de vœux est "
                "publié pour chacune. N'additionnez donc pas ces nombres."),
    "journey_stage1": ("Taux de proposition : parmi les candidats ayant vos deux spécialités et un vœu dans la filière, la part qui a "
                       "reçu au moins une proposition. Chiffres de toute la France, années réunies. Ce n'est pas votre chance "
                       "d'admission."),
    "journey_bg": ("Parmi les admis de votre bac, la part qui avait votre mention ou une mention plus basse. Le ministère ne publie pas "
                   "ce détail : le site affiche la fourchette que ses chiffres permettent. Ce n'est pas une chance d'admission."),
    "journey_zones": ("Résultats passés, pas des chances. Sécurité : taux d'accès d'au moins 70 %, et au moins la moitié des admis avec "
                      "votre mention ou moins. Sinon : accès très ouvert, cible, ambitieux, hors-profil (presque aucun admis avec "
                      "cette mention)."),
    # « :bp »: the same « i » for a bac pro (journey._zone, spe): a rate read on the student's own specialty makes a sécurité alone
    "journey_zones:bp": ("Résultats passés, pas des chances. Sécurité : taux d'accès d'au moins 70 %. S'il réunit d'autres spécialités, "
                         "il faut aussi au moins la moitié des admis avec votre mention ou moins. Sinon : accès très ouvert, cible, "
                         "ambitieux, hors-profil."),
    "timing": ("Parmi les admis, la part qui avait déjà reçu sa proposition : à l'ouverture, avant les résultats du bac, puis avant la "
               "fin de la phase principale. Chaque part inclut la précédente. Ce ne sont pas des chances."),
    "success": ("Ces chiffres comptent tous les nouveaux bacheliers de l'université dans cette grande discipline, pas cette seule "
                "licence. Le taux attendu est celui d'étudiants de même profil en France. Résultats passés, pas des chances de "
                "réussite."),
    "but": ("Les chiffres de l'université réunissent toutes ses spécialités de BUT, pas ce seul BUT. Le taux attendu tient compte du "
            "profil des inscrits, comme l'âge ou la mention au bac. Résultats passés, pas des chances de réussite."),
    "master": ("Les chiffres de l'université comptent tous les entrants en première année de master de la discipline, pas les seuls "
               "diplômés de cette licence. Le taux attendu tient compte de leur profil. Résultats passés, pas des chances de réussite."),
    "passerelles": ("Après la L1 : la part des inscrits partis l'année suivante vers une autre formation, et laquelle. En master : les "
                    "candidatures et les admis de l'université. Une même personne postule plusieurs fois : ce ne sont pas des chances."),
    "fiabilite": ("A : solide. B : à nuancer. C : fragile. La note dépend du nombre de personnes, de l'ancienneté du chiffre et de la "
                  "façon de relier les sources. Elle ne dit pas si le chiffre est bon pour vous."),
    "lycee": ("Le milieu social des élèves (IPS), et les résultats au bac comparés à ceux attendus pour ces élèves. Ces chiffres décrivent "
              "votre lycée, pas vous. Votre lycée ne change pas votre zone et n'est jamais envoyé au site."),
    "mentions": ("Parmi les admis qui passaient le bac l'année de leur candidature, la part de chaque mention ou de chaque bac. Ces parts "
                 "sont publiées par le ministère. Elles décrivent les admis : ce ne sont pas des chances."),
    "cereq": ("Parmi les jeunes en emploi, la part qui dit que son emploi correspond à sa formation, 3 et 6 ans après les études. Chiffre national "
              "pour ce plus haut diplôme, pas pour cette formation. Résultats passés, pas des chances."),
    "prevision": ("Une fourchette pour la campagne suivante, tirée des années passées. Elle vise à contenir le vrai chiffre dans 80 % des "
                  "cas : il peut en sortir. C'est une estimation, pas un chiffre officiel, jamais une chance d'admission."),
    "repere": ("Deux fourchettes pour la prochaine campagne : le taux d'accès, et la part d'admis avec votre mention ou moins. Elles "
               "visent à contenir le vrai chiffre dans 80 % des cas. Ce ne sont pas des chances d'admission."),
}


def _ordre(terme: str) -> str:
    """« Étapes » is read at E, not after Z."""
    return "".join(c for c in unicodedata.normalize("NFD", terme.lower()) if not unicodedata.combining(c))


def as_list() -> list[dict]:
    """`ancre`: the one entry per method that the link of its bubble opens (the first written above, when two words share a method).
    `cherche`: the entry's synonym, on the entries that have one."""
    premier: dict = {}
    for k, (_t, _d, m) in GLOSSARY.items():
        premier.setdefault(m, k)
    return [{"key": k, "terme": t, "definition": d, "methode": m, "ancre": bool(m) and premier[m] == k,
             **({"cherche": SYNONYMES[k]} if k in SYNONYMES else {})}
            for k, (t, d, m) in sorted(GLOSSARY.items(), key=lambda kv: _ordre(kv[1][0]))]
