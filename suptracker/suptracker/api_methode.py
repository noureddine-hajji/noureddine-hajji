"""The method in plain French: the texts of METHODOLOGY, sent by /api/meta and read on the glossary page."""
from __future__ import annotations

from . import config
from . import calibration as CAL
from . import prevision as PV

METHODOLOGY = {
    "funnel": (
        "Les trois étapes ne se divisent pas entre elles. Les vœux comptent des "
        "vœux, et non des personnes. Les classés et les proposés comptent des candidats "
        "classés ou ayant reçu une proposition. Les admis comptent les candidats qui ont "
        "accepté définitivement. Un candidat peut formuler jusqu'à 10 vœux (et des sous-vœux), donc les "
        "ratios entre étapes n'ont pas de sens statistique."),
    "taux_acces_ens": (
        "Indicateur officiel SIES : il est repris tel quel et n'est jamais recalculé. Il mesure la part "
        "des candidats en phase principale dont le rang de classement était au moins égal à celui du "
        "dernier candidat appelé. Il est restreint à la phase principale parce que c'est la seule phase "
        "qui produit un classement unique et complet : les vœux de la phase complémentaire (et des "
        "procédures ultérieures) portent sur des places restantes, avec un vivier et un calendrier "
        "différents. Diviser le nombre de propositions par le nombre de vœux mélangerait ces phases et compterait des vœux au lieu "
        "de candidats." + "".join(
            f" À partir de {y}, ce taux n'est plus calculé comme avant : nous constatons qu'il reprend le chiffre du rapport "
            f"public de la formation. Les taux de {y} et ceux d'avant ne se comparent donc pas directement : le site ne trace "
            "pas de tendance entre les deux et n'en tire pas de prévision. "
            "C'est notre constat, fait sur les données : nous n'avons pas trouvé d'annonce du ministère."
            for y in config.RUPTURES.get("taux_acces_ens", ()) if min(config.YEARS) < y <= max(config.YEARS))),
    "part_terminale_generale_en_position_admis_pp": (
        "Indicateur officiel SIES : parmi les candidats de terminale classés assez haut pour recevoir "
        "une proposition en phase principale, la part de ceux qui viennent de terminale générale. C'est une "
        "composition, pas une chance d'accès : avec les parts techno et pro, elle fait 100 % (vérifié sur "
        "99,9 % des formations 2025). 100 % en CPGE scientifique veut dire que les candidats appelés étaient tous "
        "en terminale générale, pas que tous les candidats de terminale générale ont été appelés."),
    # Sprint 1 (owner, 2026-11-29): the same composition for the student's own route (a bac pro read « terminale générale 8 % »)
    "part_terminale_techno_en_position_admis_pp": (
        "Indicateur officiel SIES : parmi les candidats de terminale classés assez haut pour recevoir "
        "une proposition en phase principale, la part de ceux qui viennent de terminale technologique. C'est une "
        "composition, pas une chance d'accès : avec les parts générale et pro, elle fait 100 %."),
    "part_terminale_pro_en_position_admis_pp": (
        "Indicateur officiel SIES : parmi les candidats de terminale classés assez haut pour recevoir "
        "une proposition en phase principale, la part de ceux qui viennent de terminale professionnelle. C'est une "
        "composition, pas une chance d'accès : avec les parts générale et techno, elle fait 100 %."),
    "serie_offer": (
        "SIES ne publie pas de taux d'accès par série du bac. L'accès estimé pour votre série part du taux "
        "d'accès officiel de la formation (tous candidats) et l'ajuste selon la réussite de votre série : il est "
        "multiplié par le rapport entre le taux de proposition de votre série (candidats de votre série ayant reçu "
        "une proposition, toutes phases, rapportés aux candidats de votre série) et celui de l'ensemble des "
        "candidats, puis plafonné à 100 %. C'est une estimation : elle suppose que l'écart entre séries est le "
        "même pour l'accès que pour les propositions. Le taux de proposition de votre série et le taux d'accès "
        "officiel sont affichés à côté. En dessous de 20 candidats de votre série, le taux est jugé fragile. "
        "SIES ne distingue pas les "
        "séries technologiques entre elles (STMG, STI2D, ST2S…) ni les spécialités du bac professionnel : "
        "« bac technologique » les regroupe toutes."),
    "subwish": (
        "Vœu multiple ou concours commun : les sous-vœux partagent un même vivier de candidats. Leurs "
        "effectifs de vœux sont publiés à l'identique pour chaque école et ne doivent jamais être "
        "additionnés. Les agrégats ne retiennent donc qu'une seule fois chaque groupe."),
    "low_n": (
        f"Moins de {config.LOW_N_THRESHOLD} admis : les pourcentages de profil (mentions, boursiers, "
        "sexe, origine) sont très instables. La formation est exclue des distributions de référence de "
        "sa filière et aucun percentile ne lui est attribué."),
    "peers": (
        "Les pairs sont les formations de la même filière détaillée (même intitulé de programme) pour la même "
        "session. Le percentile est un rang médian (les ex-æquo partagent la position moyenne). La "
        f"distribution est jugée instable en dessous de {config.MIN_PEERS} pairs."),
    "lineage": (
        "Lien sûr : même établissement et même code de formation d'une campagne à l'autre. Lien déduit : le code "
        "de la formation a changé, et le lien a été inféré au sein du même établissement et de la même filière "
        "agrégée, d'après la similarité des libellés (meilleur candidat mutuel, avec une marge minimale). "
        "Les cas ambigus ne sont jamais reliés."),
    "journey_stage1": (
        "Étape 1, au niveau national : données SIES « enseignements de spécialité », dont l'unité est le "
        "candidat (et non le vœu). Taux de proposition : candidats ayant cette paire de spécialités qui ont reçu au moins "
        "une proposition dans la filière, rapportés aux candidats ayant cette paire qui ont fait au moins un vœu "
        "dans cette filière. Indice de représentation : part de la paire parmi les admis de la filière, "
        "divisée par sa part parmi l'ensemble des admis bacheliers généraux. Part de destination : part des "
        f"admis ayant cette paire qui ont accepté cette filière. Les années {config.years_span()} sont cumulées. On ne somme "
        "jamais entre filières, et seuls les niveaux d'agrégation 0–1 de l'export 2025 sont lus."),
    "journey_gate": (
        "Filières de prédilection : la paire de spécialités représente au moins 2 % des admis, son indice de "
        "représentation est d'au moins 1,5, et son taux de proposition est au moins égal à celui de "
        "l'ensemble des candidats de la filière. Filières atypiques : la paire représente moins de 2 % "
        "des admis bacheliers généraux. Les autres filières sont accessibles ; pour un bac technologique ou professionnel, "
        "on dit seulement « on y trouve des bacs technos » (ou « des bacs pros ») : au moins 2 % des admis viennent de "
        "ce bac. En dessous de 100 candidats "
        "cumulés, l'effectif est jugé insuffisant."),
    "journey_cdf": (
        "Part des admis ayant au plus votre mention : parmi les admis nouveaux bacheliers de la formation dont "
        "la mention est connue, la part qui a une mention inférieure ou égale à la vôtre, cumulée sur la "
        f"lignée {config.years_span()}. L'intervalle est un intervalle de Wilson à 95 %. SIES publie les mentions "
        "pour tous les nouveaux bacheliers (général, technologique et professionnel), sans croisement avec la "
        "série : la part de bacheliers généraux est donc affichée à côté. Ce n'est pas une probabilité "
        "d'admission individuelle : c'est la composition d'une cohorte d'admis."),
    "journey_bg": (
        "Vous êtes placé parmi les admis de votre série du bac seulement (général, technologique ou "
        "professionnel). Les explications ci-dessous valent pour chaque série. SIES ne publie pas "
        "la répartition des mentions par série du bac, seulement le nombre d'admis de chaque série ayant une "
        "mention, et la répartition des mentions toutes séries confondues. La part des bacheliers généraux "
        "admis avec votre mention ou moins n'est donc connue qu'à un encadrement près : un encadrement exact, "
        "car toute répartition compatible avec les chiffres publiés donne une valeur dans cet intervalle, et "
        "les deux bornes sont atteintes par l'une d'elles. Quand la formation n'admet que des bacheliers "
        "généraux, l'encadrement se réduit à une valeur exacte. La marge affichée ajoute l'incertitude "
        "d'échantillonnage (Wilson à 95 %) à chaque borne. Pour la zone, la part toutes séries est ramenée "
        "dans l'encadrement (la valeur la plus proche compatible avec les données), et la formation est "
        "marquée incertaine si une valeur de la marge la placerait dans une autre zone. En dessous de 10 "
        "admis bac général cumulés, ou si les chiffres publiés se contredisent, la part toutes séries est "
        "affichée à la place."),
    "planb": (
        "Plan B : les formations de la même filière détaillée (même intitulé de programme), placées pour votre "
        "profil avec la méthode de « Où je me situe ». Une formation est proposée si elle est dans une zone plus "
        "favorable que la formation visée (et pas incertaine), ou dans une zone au moins égale avec un accès "
        "supérieur d'au moins 15 points sans position de mention moins bonne. Sont écartées : les formations "
        "fermées à votre série, les lectures fragiles (moins de 20 candidats de votre série, moins de 5 admis), "
        "les écoles du même concours commun (même vivier de candidats) et, par défaut, les établissements privés "
        "hors contrat ou d'enseignement supérieur privé, qui peuvent demander des frais de scolarité élevés. Au "
        "plus 2 propositions par établissement ; ordre : votre académie, puis la distance à la formation visée. "
        "Ce sont des parts d'admis des années passées, pas des chances d'admission."),
    "journey_zones": (
        "Hors-profil : moins de 2 % des admis ont votre mention ou moins. Ambitieux : taux d'accès "
        "inférieur à 30 %, ou votre mention se situe dans les 15 % inférieurs de la cohorte admise. "
        "Sécurité : taux d'accès d'au moins 70 % et au moins la moitié des admis avec votre mention ou "
        "moins. Accès très ouvert : une licence non sélective de votre secteur où le taux publié pour votre bac, ou pour vos deux "
        "spécialités, atteint 90 %, "
        "pour au moins 20 candidats. Ce repère remplace alors hors-profil, ambitieux ou cible. Il ne dit rien de la réussite. "
        "Cible : tous les autres cas. Une formation est marquée « incertaine » quand une valeur "
        "comprise dans l'intervalle à 95 % la placerait dans une autre zone. Une sécurité est « solide » à partir de 80 % : d'une "
        "campagne à l'autre, un taux bouge souvent de plus de 10 points, quel que soit le nombre de candidats. Entre 70 et 80 %, il est "
        "repassé sous 70 % environ une fois sur deux. Elle n'est pas solide non plus quand moins de 70 taux comparables sur 100 (même "
        "bac, même type de formation, même niveau) étaient encore à 70 % ou plus un an après. Entre 80 et 90 %, il nous faut aussi la "
        "preuve que des taux comparables tiennent un an après. Sinon, la sécurité n'est pas solide. Exception : les classes préparatoires et les "
        "écoles d'ingénieurs et de commerce, dont les taux ont mieux tenu pour le bac général. Sécurité large : une sécurité solide (sans incertitude), "
        "avec un taux d'accès d'au moins 85 % et, même au bas de l'intervalle à 95 %, au moins 60 % des admis "
        "avec votre mention ou moins (bac général). Le taux lu est celui de vos deux spécialités quand le "
        "rapport public de la formation le publie pour au moins 20 candidats. Sinon, c'est le taux du bac général publié "
        "sur la fiche Parcoursup, puis le taux d'accès officiel. Pour un bac technologique ou professionnel, le taux lu est "
        "celui de votre bac publié sur la fiche Parcoursup, puis le total de votre bac dans le rapport public, sinon "
        "l'accès estimé de votre bac (une estimation). La stabilité d'une zone lue sur la fiche n'est mesurée que pour "
        "une sécurité solide, sur les deux dernières campagnes publiées, quand au moins 50 formations comparables le permettent."),
    "journey_groups": (
        "Groupe d'appel : le groupe de classement Parcoursup qui s'applique à un bachelier "
        f"général, avec le rang du dernier candidat appelé dans ce groupe. Dans les données SIES {config.years_span()}, "
        "aucun groupe n'est découpé par enseignement de spécialité ; les groupes portent sur la série du "
        "bac, le sexe, le campus ou la voie CEP. Le rang du dernier appelé n'est pas une probabilité : la "
        "taille du groupe n'est pas publiée."),
    "timing": (
        "Indicateurs officiels SIES repris tels quels : part "
        "des admis ayant reçu leur proposition d'admission à l'ouverture de la phase principale, avant les "
        "résultats du baccalauréat, puis avant la fin de la phase principale. Les trois parts sont cumulées : "
        "chacune inclut la précédente. Le dénominateur est l'ensemble des admis de la formation, phase "
        f"complémentaire comprise (vérifié sur toutes les lignes {config.years_span()}) : le reste correspond aux admis "
        "après la phase principale. Ce sont des parts d'admis, et non des chances d'admission : elles disent "
        "quand les futurs admis ont reçu leur proposition, au fil des désistements."),
    "offer": (
        "Options issues de la cartographie des formations Parcoursup (dernière session publiée) : internat de "
        "l'établissement, formation en apprentissage, enseignement à distance (total ou partiel), aménagements "
        "pour sportifs ou artistes de haut niveau. Elles décrivent l'offre actuelle, pas une campagne passée. "
        "L'apprentissage est aussi lu dans l'intitulé SIES. Les aménagements pour les candidats en situation de "
        "handicap ne figurent pas dans ces données : chaque fiche Parcoursup indique le référent handicap."),
    "success": (
        "Réussite en licence : chiffres publiés par le SIES (ministère de l'Enseignement supérieur) pour "
        "l'ensemble des nouveaux bacheliers inscrits en première année de licence d'une université dans une grande "
        "discipline (droit ; économie-AES ; arts, lettres, langues et sciences humaines ; sciences-santé ; "
        "STAPS). Ils ne portent pas sur cette seule licence, et ne sont pas publiés formation par formation. "
        "Trois cohortes : le devenir un an après l'entrée en L1 (passage en L2, redoublement, réorientation, "
        "sortie de l'enseignement supérieur), la licence obtenue en 3 ans, et en 3 ou 4 ans. Les taux sont "
        "repris tels quels. Le taux attendu (« simulé » par le SIES) est celui qu'on observerait si les inscrits "
        "réussissaient comme la moyenne nationale des étudiants de même profil ; l'écart (« valeur ajoutée ») "
        "se lit avec prudence et ne classe pas les universités. La référence nationale porte sur la même "
        "discipline. Les petits effectifs sont masqués par le SIES (« ns ») ou signalés ici en dessous de 100 "
        "inscrits. Ce sont des résultats de cohortes passées, pas des chances de réussite."),
    "but": (
        "Réussite en BUT : chiffres publiés par le SIES (ministère de l'Enseignement supérieur) pour les nouveaux bacheliers "
        "2021 inscrits en première année de BUT. Par établissement, le SIES ne publie qu'un taux par université, toutes "
        "spécialités et tous IUT confondus : il ne porte pas sur ce seul BUT. La réussite est attribuée à l'université "
        "d'inscription en première année, même si le diplôme a été obtenu ailleurs. Le taux attendu (« simulé ») tient "
        "compte du profil des inscrits (sexe, âge, série et mention au bac, origine sociale, spécialité de BUT) ; l'écart "
        "(« valeur ajoutée ») se lit avec prudence et ne classe pas les universités. Rien n'est publié en dessous de 100 "
        "inscrits. Les taux par spécialité, par série et spécialités du bac, et par mention sont nationaux, et ce sont des "
        "marges : le SIES ne les croise pas (aucun taux « maths-SES avec mention assez bien » n'existe). La poursuite "
        "d'études porte sur les diplômés en 3 ans, inscrits dans le supérieur l'année suivante. Ce sont des résultats de "
        "cohortes passées, pas des chances de réussite."),
    "master": (
        "Et après la licence : chiffres publiés par le SIES pour les étudiants inscrits pour la première fois en master 1 "
        "(M1) dans l'université, dans la même grande discipline que cette licence. Ils portent sur tous les entrants en "
        "M1, d'où qu'ils viennent, et pas sur les diplômés de cette licence : le site ne les multiplie pas avec la "
        "réussite en licence. Deux cohortes : le devenir un an après l'entrée en M1 (passage en M2, redoublement, "
        "réorientations, sortie), et le master obtenu en 2 ou 3 ans. Taux attendu et écart se lisent comme pour la "
        "licence. En référence nationale : la part des diplômés de licence qui s'inscrivent en master l'année suivante, "
        "et le parcours complet des bacheliers 2017 entrés en L1 (licence en 3 ou 4 ans, master en 5 à 7 ans), selon le "
        "type de bac ou la mention, jamais les deux à la fois. Ce sont des résultats de cohortes passées, pas des "
        "chances de réussite."),
    "passerelles": (
        "Passerelles : deux sources du ministère de l'Enseignement supérieur (SIES). 1) Après la L1 : parmi les nouveaux bacheliers "
        "entrés en L1 dans l'université et la grande discipline de cette licence, la part qui s'inscrit l'année suivante dans "
        "une autre formation que la licence, et vers quoi : hors de l'université (BTS, classe préparatoire, écoles de "
        "commerce ou d'ingénieurs) ou à l'université (BUT, diplôme d'infirmier). Ce sont des parts des inscrits en L1 ; le "
        "détail publié n'est pas complet. 2) Les masters de l'université dans cette grande discipline, d'après MonMaster (la "
        "plateforme nationale de candidature en master) : candidatures, admis et origine des admis. Les candidatures sont "
        "des vœux : une même personne postule à plusieurs masters, on ne peut donc pas en tirer une chance d'admission. La "
        "part des admis déjà inscrits dans l'université et la répartition par origine sont calculées à partir des effectifs "
        "publiés. Les masters de l'enseignement (MEEF), ouverts à toutes les licences, sont comptés à part. Ce sont des "
        "résultats passés, pas des chances."),
    "insertion": (
        "Insertion professionnelle : deux sources officielles. Pour un BTS, Inserjeunes (ministère de l'Éducation nationale) "
        "donne, dans l'établissement même, la part des élèves de dernière année qui poursuivent leurs études et la part de ceux "
        "qui ont quitté les études et sont en emploi salarié en France 6, 12 et 24 mois après (deux années de sortie réunies). "
        "Quand un BTS a plusieurs options publiées séparément, chacune garde ses chiffres. Un BTS rénové ou nouveau n'a pas "
        "encore de sortants : pas de chiffre. Pour une licence ou un BUT, InserSup (ministère de l'Enseignement supérieur) donne, "
        "pour chaque master (ou spécialité de BUT) de l'université, la part des diplômés sortis des études en emploi salarié en "
        "France 18 mois après, et, parmi ceux qui ont un emploi salarié, la part en emploi stable ; le ministère ne publie pas de taux par discipline. Moins de 20 "
        "sortants : deux promotions sont réunies. Les petits effectifs sont masqués. Ce sont des résultats de promotions "
        "passées, pas des chances d'emploi."),
    "fiabilite": (
        "Fiabilité d'un chiffre, notée par des règles fixes, les mêmes partout sur le site. A (solide) : au moins 100 "
        "personnes, une cohorte de 3 ans au plus, un rattachement par l'identifiant officiel de l'établissement "
        "(Paysage). B (à nuancer) : moins de 100 personnes, une cohorte plus ancienne, ou un rattachement fait par le "
        "nom de l'établissement. C (fragile) : moins de 30 personnes. Un chiffre masqué par le producteur n'a ni note ni "
        "valeur. La fiabilité ne dit pas si le chiffre est bon ou mauvais pour vous : elle dit à quel point il est "
        "solide. Chaque étape du parcours décrit une population différente : les chiffres ne se multiplient pas entre eux."),
    "lycee": (
        "Votre lycée, en contexte. L'indice de position sociale (IPS, ministère de l'Éducation nationale) résume le milieu "
        "social des élèves d'un lycée : plus il est élevé, plus il est favorisé en moyenne. Il est comparé aux lycées du même "
        "type (général et technologique, polyvalent, professionnel) et du même secteur (public, privé sous contrat), dans "
        "l'académie et en France. La valeur ajoutée (IVAL) compare les résultats du lycée au bac (réussite, mentions, accès "
        "de la seconde au bac) à ceux qu'on attendrait vu le profil de ses élèves. Ce sont des indicateurs du lycée, pas de "
        "vous. Aucune donnée publique ne relie les admissions Parcoursup au lycée d'origine : votre lycée ne modifie donc pas votre "
        "positionnement. Une seule exception est publiée : quand une formation (BTS, CPGE) se trouve dans votre lycée, la part "
        "de ses admis qui venaient de ce même lycée. Votre lycée reste dans votre navigateur : il n'est jamais envoyé au site."),
    "metier_formations": (
        "Pour un métier, la page liste les diplômes dont la fiche Onisep (Idéo, licence ODbL) cite ce métier, du moins "
        "élevé au plus élevé, puis les formations Parcoursup de la dernière campagne qui préparent ces diplômes. C'est la "
        "carte « Les métiers visés » lue à l'envers : les deux pages disent toujours la même chose. Pour chaque diplôme, "
        "l'Onisep donne le niveau d'études minimum du métier : s'il est plus élevé que celui du diplôme, le métier demande "
        "une poursuite d'études. La liste est nationale : un établissement figure parce qu'il prépare le diplôme, pas parce "
        "que ses étudiants exercent ce métier. Ce n'est pas une promesse d'emploi, et les formations ne sont pas classées "
        "par chances d'admission. La recherche se fait dans votre navigateur : ce que vous cherchez n'est pas envoyé au site."),
    "referentiel_metiers": (
        "Les codes officiels d'un métier servent à le relier aux statistiques de l'emploi. La fiche Onisep donne son ou ses "
        "codes ROME (le répertoire des métiers de France Travail). La Dares publie le passage du code ROME vers sa famille "
        "professionnelle (FAP-2021, et l'ancienne FAP-2009 qu'utilisent les projections « Les métiers en 2030 ») : pour "
        "beaucoup de codes ROME, la famille dépend de la qualification du poste (ouvrier, employé, technicien, cadre, "
        "indépendant…). On montre toutes les familles possibles, avec la qualification à laquelle chacune s'applique, sans "
        "en choisir une pour vous. Les codes ISCO-08 (la classification internationale du BIT) viennent des intitulés de "
        "profession : la Dares relie chaque intitulé à un code ROME, l'Insee code ce même intitulé en ISCO-08. Un métier a "
        "donc souvent plusieurs codes ISCO possibles ; le nombre indiqué est celui des intitulés de profession derrière "
        "chaque code, pas une part des emplois. Certains intitulés ne permettent qu'un code ISCO partiel (par exemple 21xx) : "
        "il est signalé comme tel. Quand la fiche Onisep ne donne pas de code ROME, on cherche le nom du métier parmi les "
        "intitulés de profession de la Dares, puis parmi les appellations du ROME de France Travail : le code ainsi trouvé "
        "est signalé comme moins sûr, avec le nombre de métiers (dont l'Onisep donne le code) sur lesquels la méthode a été "
        "vérifiée et retrouve un bon code. Ce sont des codes, pas des chiffres sur l'emploi."),
    "emploi_2030": (
        "La Dares et France Stratégie ont projeté l'emploi de chaque famille de métiers entre 2019 et 2030 (« Les métiers "
        "en 2030 », 2022). Pour chaque famille : les postes à pourvoir (départs en fin de carrière plus créations nettes "
        "d'emploi, qui peuvent être négatives) et les jeunes débutants attendus. L'écart entre les deux est donné dans le "
        "scénario de référence et dans quatre variantes (pré-crise, Covid+, bas-carbone, Covid+ et bas-carbone) : on montre "
        "la fourchette. Si l'écart reste positif dans tous les scénarios, les jeunes débutants ne suffiraient pas à pourvoir "
        "les postes : le métier recruterait aussi d'autres profils ; s'il reste négatif, il y aurait plus de débutants que "
        "de postes ; sinon, on ne conclut pas. La famille vient des codes officiels du métier ; quand elle dépend de la "
        "qualification du poste, chaque famille est montrée. Six familles d'ouvriers ne sont publiées qu'au sein de leur "
        "domaine : leur groupe est calculé (domaine moins familles publiées). C'est une projection sous hypothèses, pas une "
        "prévision ni une promesse. Aucune projection officielle par métier n'existe au-delà de 2030 : pas de chiffre pour 2035."),
    "bmo_2026": (
        "Les recrutements prévus en 2026 viennent de l'enquête Besoins en main-d'œuvre (BMO) de France Travail : chaque "
        "année, les employeurs déclarent combien de recrutements ils envisagent, et lesquels ils pensent difficiles. Ce sont "
        "des intentions, pas des offres d'emploi ni des embauches, pour une seule année : elles ne disent rien de l'emploi "
        "en 2030. Les chiffres sont additionnés ici à partir des bassins d'emploi publiés ; France Travail masque les "
        "valeurs inférieures à 5, comptées pour 0 : un total est donc un minimum (« au moins »). Une part (difficile, "
        "saisonnière) est calculée sur les cases publiées ; quand les cases masquées pourraient la déplacer de plus de 5 "
        "points, elle est signalée comme fragile. La famille vient des codes officiels du métier (FAP-2021) ; quand elle "
        "dépend de la qualification du poste, chaque famille est montrée."),
    "ia_exposition": (
        "L'Organisation internationale du travail (OIT, 2025) a noté chacune des tâches de chaque métier de la "
        "classification internationale ISCO-08 selon la part que l'IA générative pourrait en faire (de 0 à 1), puis classé "
        "chaque métier : non exposé, exposition minimale, ou exposé avec un gradient de 1 (le plus faible) à 4 (le plus "
        "fort). Un métier a souvent plusieurs codes ISCO (retrouvés par les intitulés de profession) : chacun est montré "
        "avec sa note moyenne publiée et son gradient, et la page donne l'écart entre le plus bas et le plus haut, jamais "
        "une moyenne. C'est un potentiel technique des tâches, pas une prévision de pertes d'emplois ni un risque pour "
        "vous : l'OIT souligne qu'un métier exposé est plus souvent transformé que remplacé. France Travail indique en plus "
        "si la fiche ROME du métier est liée à la transition numérique. La complémentarité humaine reprend la méthode du "
        "FMI (Pizzinelli et al., 2023) sur les données américaines O*NET 31.0 : six traits du métier (communication, "
        "responsabilité, conditions physiques, criticité des décisions, travail peu routinier, durée de formation), notés de "
        "0 à 100 et moyennés à poids égaux, donnent une note de 0 à 1. C'est une estimation adaptée (fiabilité C), pas le "
        "score publié par le FMI : O*NET a depuis fusionné deux niveaux de formation. Elle rejoint les codes ISCO par les "
        "tables officielles O*NET et BLS ; chaque code montre l'écart entre ses professions américaines, jamais une "
        "moyenne, et elle n'est jamais combinée avec la note de l'OIT."),
    "licence_master": (
        "Sur une page de licence, chaque master de l'université dans la même grande discipline (MonMaster, dernière "
        "session) est montré côte à côte. On voit les admis (des personnes) et les vœux (des candidatures additionnées, pas des "
        "personnes). On voit aussi l'emploi salarié à 18 mois parmi les diplômés sortis des études (InserSup, même université, même "
        "intitulé), et les métiers de la fiche nationale Onisep du master au même intitulé (deux règles d'orthographe "
        "explicites : STAPS écrit en entier, « MEEF » retiré). Pour ces métiers, on donne l'écart entre la plus basse et la "
        "plus haute note d'exposition des tâches à l'IA générative (OIT) et de complémentarité humaine (estimation "
        "adaptée), jamais une moyenne, et le nombre de métiers selon la projection 2030 (règle fixe). Un repère n'apparaît "
        "que si l'écart du master et celui des débouchés directs de la licence ne se chevauchent pas. Un master sans fiche "
        "Onisep affiche « métiers non documentés ». Ce ne sont jamais des chances d'admission ou d'emploi."),
    "voeux": (
        "« Mes vœux » relit votre liste (jusqu’à 30 formations, sous-vœux compris) pour votre profil actuel, avec le même "
        "calcul que « Où je me situe » et le plan B : chaque vœu reçoit sa zone (sécurité, accès très ouvert, cible, ambitieux, hors-profil), "
        "recalculée si vous changez de mention, de spécialités ou de série. La lecture de la liste ne fait que COMPTER ces "
        "zones avec des règles fixes (par exemple : aucun vœu de sécurité solide, plus de la moitié ambitieux, un vœu fermé à "
        "votre série). Elle ne combine jamais les vœux en une chance d'être admis quelque part : les zones décrivent les admis "
        "des campagnes passées et les vœux ne sont pas indépendants. Une sécurité « incertaine », ou lue sur moins de 5 admis de votre bac, ne compte pas comme "
        "solide. Une formation qui limite les candidats d'un autre secteur non plus, si votre académie n'est pas la sienne. "
        "Sur Parcoursup, les vœux ne sont pas classés. Votre liste reste dans votre navigateur ; la page envoie les codes et votre "
        "profil pour la lire, rien n'en est enregistré sur le serveur. Le site compte seulement, sans savoir de quelle formation "
        "il s'agit, qu'un vœu a été ajouté (mesure d'audience par un pseudonyme qui change chaque jour, sans cookie, désactivée si votre navigateur demande de ne pas être suivi)."),
    "metiers": (
        "Les métiers auxquels prépare ce diplôme, d'après les fiches de l'Onisep (Idéo, licence ODbL). La liste est celle "
        "du diplôme au niveau national, pas propre à cet établissement : un BTS ou un BUT est relié à la fiche Onisep du "
        "même diplôme par son intitulé, une licence par sa mention, un IFSI ou une école du travail social par son diplôme "
        "d'État. Pour chaque métier, l'Onisep donne le niveau d'études minimum pour y accéder : s'il est plus élevé que "
        "ce diplôme, le métier demande une poursuite d'études. Ce n'est pas une promesse d'emploi."),
    "cereq": (
        "Le Céreq interroge les jeunes sortis d'études en 2017 (enquête Génération), 3 ans puis 6 ans après (en 2020 et en "
        "2023). Il publie les résultats par groupe de plus haut diplôme obtenu, pour la France entière : par exemple les "
        "bac+2 de spécialité tertiaire, les licences et bac+4 de lettres-droit-gestion, les masters de sciences. Le lien "
        "entre la formation et l'emploi est déclaré par les jeunes en emploi. Pour une formation Parcoursup, on montre le "
        "groupe du diplôme qu'elle prépare : la spécialité d'un BTS (industrielle ou tertiaire) vient de son code officiel, "
        "la discipline d'une licence vient des tableaux de réussite. Ce ne sont pas les élèves de cette formation : ce sont "
        "tous ceux dont c'est le plus haut diplôme. Quelqu'un qui poursuit ses études rejoint un autre groupe. Les petits "
        "groupes reposent sur peu de réponses. Ce sont des résultats passés, pas des chances."),
    "salaires": (
        "Le ministère de l'Enseignement supérieur (InserSup) publie le salaire des diplômés à partir des déclarations des "
        "employeurs : salaire net mensuel, ramené à un temps plein, des diplômés en emploi salarié en France, 18 mois après "
        "le diplôme. Il donne trois repères : un quart gagnait moins que le premier, la moitié moins que le deuxième (la "
        "médiane), un quart plus que le troisième. Les petits effectifs sont masqués. Le salaire n'est publié que pour des "
        "promotions plus anciennes que les taux d'emploi, et pas pour le BUT. Le Céreq donne, pour la France entière, le "
        "revenu mensuel médian des jeunes en emploi 3 et 6 ans après la fin des études, selon leur plus haut diplôme : il "
        "n'est pas ramené à un temps plein. Ce sont des salaires passés, pas ce que vous gagnerez."),
    "prevision": (
        "Prévision pour la campagne suivante (la dernière publiée + 1) : pour chaque indicateur publié avec au moins deux "
        "campagnes d'historique, une fourchette à 80 %. Le point de départ est la moyenne des deux dernières campagnes, la "
        f"dernière, ou la moyenne de toutes, celle qui s'est le moins trompée en {PV.CALIBRATION_TARGET}. La largeur de la fourchette vient des "
        "erreurs passées de formations de même taille : elle est plus large pour les petites formations. La méthode a été "
        f"réglée sur {PV.CALIBRATION_TARGET}, puis testée sur {PV.HOLDOUT} sans l'avoir vue : pour chaque indicateur, la part des vraies valeurs {PV.HOLDOUT} "
        "tombées dans leur fourchette est affichée telle quelle (l'objectif est 80 %). Le taux d'accès reprend la fourchette "
        "du repère de « Où je me situe ». " + CAL.taux_phrase() + "Un indicateur dont le calcul a changé à la dernière campagne "
        "n'a pas de fourchette tant qu'il n'a pas deux campagnes calculées de la même façon. Chaque fourchette est calculée séparément : les trois parts de terminales n'ont pas à "
        "faire 100 % ensemble. C'est une estimation, pas un chiffre officiel, et jamais une chance d'admission."),
    "repere": (
        f"Repère pour la prochaine campagne : deux fourchettes et une stabilité, calculées sur les campagnes {config.years_a()}. "
        "Fourchette du taux d'accès officiel et fourchette de la part d'admis ayant votre mention ou moins (tous bacs confondus), "
        f"à 80 % : la méthode a été réglée sur {CAL.CALIBRATION_TARGETS[0]} et {CAL.CALIBRATION_TARGETS[1]}, puis testée sur {CAL.HOLDOUT} sans l'avoir vue ; la part des vraies "
        f"valeurs {CAL.HOLDOUT} tombées dans leur fourchette est affichée telle quelle. Les fourchettes sont plus larges pour les "
        "petites formations et pour celles qui ont peu d'historique. "
        "Quand la fourchette de la part d'admis est affichée, sa largeur dépend aussi de votre mention : cette part bouge peu avec « très bien », "
        "beaucoup plus sans mention. La fourchette de la part d'admis représente toujours au moins un admis. Si elle couvre plus de la moitié de l'échelle, elle n'est pas affichée : "
        "il y a trop peu d'élèves ou d'années publiées. À côté de ces fourchettes, la page donne la fiabilité mesurée pour votre mention, sur les seules fourchettes affichées. " + (
            CAL.taux_phrase() + "La stabilité des zones est mesurée de la même façon, sans traverser ce changement. "
            if CAL.taux_phrase() else "") + "La stabilité dit dans combien de cas comparables la zone "
        "(sécurité, cible, ambitieux, hors profil) a été confirmée l'année suivante ; elle est mesurée avec la même lecture "
        "que la zone affichée pour le bac général (part des admis bac général encadrée par les chiffres publiés). Ce ne sont pas des chances d'admission : "
        "les données publiques ne donnent pas les mentions des candidats, seulement celles des admis."),
    "moyenne": (
        "Sprint R5. Votre moyenne visée (de 8 à 20) vous place à l'intérieur de votre mention. Les notes des admis ne sont pas "
        "publiées, seulement leurs mentions : sans mention (le bac au rattrapage y est compté), assez bien (12 à 14), bien (14 à 16), "
        "très bien (16 à 18), très bien avec félicitations (18 et plus). La part des admis sous votre moyenne est donc une "
        "estimation : la part publiée des mentions plus basses, plus une fraction de votre propre mention. Cette fraction suit deux "
        "hypothèses qui donnent une fourchette : une courbe en cloche centrée au milieu de la mention (11 pour sans mention, de 8 à "
        "12 avec le rattrapage, 13 pour assez bien, 15, 17 et 19), d'écart-type 1 point, et une répartition égale dans la mention. "
        "La zone se lit avec la courbe en cloche ; elle est dite incertaine quand la répartition égale donne une autre zone. Sans "
        "moyenne, la lecture reste celle du haut de la mention. Les mentions ne sont pas publiées par série : la part est lue pour "
        "tous les bacs, puis ramenée dans l'encadrement exact du bac général quand il existe. Votre moyenne reste dans votre "
        "navigateur : le site n'envoie que votre mention, reçoit les effectifs publiés de cette mention et place lui-même votre "
        "moyenne dedans, avec la même règle que le serveur. Aucune page ne l'envoie, la recherche non plus. Ce sont des repères tirés des admis passés, jamais une chance d'admission."),
    "mentions": (
        "Les décompositions par série et par mention portent sur les admis nouveaux bacheliers, "
        f"le dénominateur que SIES utilise effectivement. Sur les exports {config.years_span()}, les séries s'additionnent "
        "exactement à ce nombre, et non au nombre d'admis venant du même établissement. Les parts "
        "affichées sont celles publiées par SIES. "
        "Quelques lignes de l'export SIES lui-même ne s'additionnent pas ; elles sont signalées."),
}
