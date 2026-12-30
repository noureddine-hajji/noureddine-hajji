"""FastAPI service over the DuckDB warehouse + static single-page UI.

    uvicorn suptracker.api:app --reload
"""
from __future__ import annotations

import hmac
import json
import logging
import math
import os
import threading
import time
import unicodedata
from functools import lru_cache
from pathlib import Path
from typing import Annotated
from urllib.parse import quote

import duckdb
from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Query, Request
from fastapi.encoders import jsonable_encoder
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
from starlette.requests import ClientDisconnect

from . import tables as TB
from . import admis as ADM
from . import avant as AV
from . import carte_suivie as CSV
from . import nouvelle as NV
from . import lps as LPSP
from . import analytics as A
from . import config
from . import filtres as FI
from . import apres as APRES
from . import interets as IN
from . import journey as J
from . import planb as PB
from . import voeux as VX
from . import voies as VO
from . import reorientation as RO
from . import cache as CACHE
from . import precomp as PC
from . import metiers as MT
from . import search as S
from . import success as SU
from . import observee as OBSV
from . import poursuite as PO
from . import passerelles as PA
from . import licence_master as LM
from . import insertion as INS
from . import salaires as SAL
from . import glossary as G
from . import garde as GD
from . import evidence as EV
from . import calibration as CAL
from . import rupture as RUPT
from . import calendrier as CALR
from . import kit as KIT
from . import cereq as CQ
from . import seo as SEO
from . import doublettes as DBL
from . import semblables as SB
from . import grilles as GR
from . import criteres as CRT
from . import reconnaissance as RC
from . import vie as VIE
from . import transports as TR
from . import tension as TS
from . import taux_bas as TBAS
from . import apprentissage as APP
from . import aide as AIDE
from . import aides as AID
from . import jpo as JPO
from . import robustesse as ROB
from . import robustesse_formation as ROBF
from . import rapports as RP
from . import evolution as EVO
from . import carte as CA
from . import jury as JU
from . import appel as AP
from . import selectivite as SEL
from . import observatoire as OBS
from . import onisep as ON
from . import prevision as PV
from . import sources as SRC
from . import contact as CT
from . import projet as PRJ
from . import liste as LST
from . import apres_juin as AJ
from . import diplomes as DIP
from . import multiples as MU
from . import handicap as HA
from . import quotas as QU
from . import immersion as IMM
from . import legal as LG
from . import securite as SEC
from .crosswalk import EXACT, INFERRED, continuity_report
from .indicators import PEER_METRICS
from .schema import FIELD_BY_NAME, MENTION_FIELDS, SERIES_FIELDS, VOEUX_FIELDS
from .urls import extract_cod_aff_form, is_uai

STATIC = Path(__file__).parent / "static"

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
        "bac, même type de formation, même niveau) étaient encore à 70 % ou plus un an après. Sécurité large : une sécurité solide (sans incertitude), "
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
        "petites formations et pour celles qui ont peu d'historique. " + (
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
        f"le dénominateur que SIES utilise effectivement : sur les exports {config.years_span()}, les séries s'additionnent "
        "exactement au nombre d'admis nouveaux bacheliers, et non au nombre d'admis venant de terminale. Les parts "
        "affichées sont celles publiées par SIES. "
        "Quelques lignes de l'export SIES lui-même ne s'additionnent pas ; elles sont signalées."),
}


class WarehouseMissing(RuntimeError):
    pass


def _db_path() -> Path:
    return Path(os.environ.get("SUPTRACKER_DB", config.DB_PATH))


@lru_cache(maxsize=1)  # failures are not cached, so the app picks the warehouse up once it is built
def _con() -> duckdb.DuckDBPyConnection:
    db = _db_path()
    if not db.exists():
        raise WarehouseMissing(f"warehouse {db} not found: run python -m suptracker.build")
    con = duckdb.connect(str(db), read_only=True)
    _duck_limits(con)
    _DUCK["epoch"] += 1          # a new connection (a test switching warehouse or code): nothing kept before it is served
    return con


# ---- sprint A2 « Tenir le pic »: DuckDB's own limits. By default it takes 80 % of the machine's memory and spills to a folder
# beside the database, which is read-only on Vercel: a query too large for the function would be killed with it. The limit is
# well above what the site's queries use (the heaviest answer, every zone of the map, runs under 160 MB, two at once under 256 MB of DuckDB's own accounting, not the process's memory: red team TP4); over it a
# query spills to the system's temporary folder, and fails alone if that is not enough. $SUPTRACKER_DUCKDB_MEMORY overrides it.
def _duck_memory(value: str | None, default: str = "512MB") -> str:
    """A memory size DuckDB reads (« 512MB », « 1GB »), else the default: never an arbitrary string in a SET statement."""
    import re
    v = (value or "").strip().upper()
    if not re.fullmatch(r"[1-9]\d{0,4}(MB|GB)", v):
        return default
    mb = int(v[:-2]) * (1024 if v.endswith("GB") else 1)
    return v if 64 <= mb <= 64 * 1024 else default          # under 64 MB the site's own queries would fail


DUCK_MEMORY = _duck_memory(os.environ.get("SUPTRACKER_DUCKDB_MEMORY"))
# shown: how DuckDB prints DUCK_MEMORY back (« 488.2 MiB »), learnt on the first connection; epoch: the number of connections
# this process has opened (one in production; a test opens one per warehouse or per seeded bug)
_DUCK = {"shown": None, "epoch": 0}


def _duck_tmp() -> str:
    import tempfile
    return str(Path(tempfile.gettempdir()) / "suptracker-duckdb")


def _duck_limits(con) -> None:
    """Sets the memory limit and the spill folder on this database instance unless they already are (the server keeps ONE
    connection per process, `_con`: this runs once). The settings belong to the instance, which a test may share through a
    connection of its own: DuckDB refuses to move a spill folder already in use, the instance then keeps its own."""
    mem, tmp = con.execute("SELECT current_setting('memory_limit'), current_setting('temp_directory')").fetchone()
    if mem != _DUCK["shown"]:
        con.execute(f"SET memory_limit='{DUCK_MEMORY}'")
        _DUCK["shown"] = con.execute("SELECT current_setting('memory_limit')").fetchone()[0]
    want = _duck_tmp()
    if tmp != want:
        try:
            con.execute("SET temp_directory='" + want.replace("'", "''") + "'")
        except duckdb.Error:
            pass


def rows(sql: str, params: list | None = None) -> list[dict]:
    cur = _con().cursor()
    cur.execute(sql, params or [])
    cols = [d[0] for d in cur.description]
    out = []
    for r in cur.fetchall():
        out.append({c: (None if isinstance(v, float) and math.isnan(v) else v) for c, v in zip(cols, r)})
    return out


def fold(s: str) -> str:
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()


VALEUR_MAX = 300          # characters of one value; the longest the page sends is the name of a diploma


async def _adresse_connue(request: Request):
    """Audit 12, lot 2: a shared answer is kept by its whole address, so `?x=1`, `?x=2`... each made the server read again and filled
    the CDN with copies. On a public API route, a parameter the route does not have, a repeated one or an endless value is refused
    before any work (422, never kept). The routes that are never shared keep their own rules."""
    route = request.scope.get("route")
    path = request.url.path
    if not path.startswith("/api/") or (CACHE.policy(path) or (CACHE.NO_STORE,))[0] == CACHE.NO_STORE:
        return
    recus = request.query_params.multi_items()
    if not recus:
        return
    connus = {p.alias for p in route.dependant.query_params}
    noms = [k for k, _ in recus]
    if set(noms) - connus or len(noms) != len(set(noms)):
        raise HTTPException(422, "paramètre inconnu ou répété", headers={"Cache-Control": CACHE.NO_STORE})
    if any(len(v) > VALEUR_MAX for _, v in recus):
        raise HTTPException(422, "valeur trop longue", headers={"Cache-Control": CACHE.NO_STORE})


# owner, 2026-12-02 (red team of 2 Dec): no API documentation in production; /docs and /redoc loaded Google fonts and jsDelivr
app = FastAPI(title="SupCompass", version="1.0", docs_url=None, redoc_url=None, openapi_url=None, dependencies=[Depends(_adresse_connue)])
# load test, 26 December 2026: level 6, not the library's 9: 0.06 s instead of 0.26 s of processor for the zones (900 KB), 4 % heavier
app.add_middleware(GZipMiddleware, minimum_size=1024, compresslevel=6)


def _signature(exc, statut: int, request: Request) -> str:
    """The route's template (`/api/formation/{cod}`), never the address asked."""
    return A.signature_erreur(exc, statut, getattr(request.scope.get("route"), "path", None))


@app.middleware("http")
async def _count_server_errors(request: Request, call_next):
    try:
        resp = await call_next(request)
    except Exception as e:
        # the visitor left before the answer (Starlette's own words for it): nobody reads it, and it is no error of the site
        if isinstance(e, RuntimeError) and str(e) == "No response returned." and await request.is_disconnected():
            return Response(status_code=499)
        await run_in_threadpool(A.record_server_error, False, _signature(e, 500, request))
        raise
    if resp.status_code >= 500:
        await run_in_threadpool(A.record_server_error, resp.status_code == 503 and "retry-after" in resp.headers,
                                _signature(None, resp.status_code, request))
    return resp


@app.middleware("http")
async def _cache_policy(request: Request, call_next):
    """Sprint 10: one explicit Cache-Control per route (suptracker/cache.py)."""
    resp = await call_next(request)
    h = CACHE.header(request.method, request.url.path, request.query_params.get("v"), resp.status_code,
                     _asset_version(), fine="moyenne" in request.query_params,
                     amorce=request.url.path == "/api/carte/zones" and request.query_params.get("lecture") == "prete")
    if h is not None:
        resp.headers["Cache-Control"] = h
    return resp


class _HeadOnly(Response):
    """A HEAD answer: the GET answer's status and headers exactly (Content-Length, Content-Encoding and the rest describe
    the representation a GET would get), and no body."""

    def __init__(self, status_code: int, raw_headers: list):
        self.status_code, self.background, self.raw_headers, self.body = status_code, None, list(raw_headers), b""

    async def __call__(self, scope, receive, send):
        await send({"type": "http.response.start", "status": self.status_code, "headers": self.raw_headers})
        await send({"type": "http.response.body", "body": b""})


# Sprint 1, PR 1.2 (owner, 2026-11-29): the student's personal lists never travel in an address. The host keeps the requested
# address, search parameters included, in its technical logs (an hour on the current plan) beside the IP address: a list of
# vœux there is personal data of a minor. The page asks these routes with POST {"params": "<the same query string>"}; the
# server reads it exactly as the GET (the routes do not change; a GET still works for scripts and the red teams). Never for a
# shared-cached route (its coarse profile is what makes it cacheable: said on the privacy page).
PRIVE_ROUTES = ("/api/voeux", "/api/voeux/completer", "/api/reorientation/voeux", "/api/apres-juin/voeux",
                "/api/apprentissage/voeux", "/api/liste/verifier", "/api/jpo/liste", "/api/jpo/liste.ics",
                "/api/compare", "/api/projet/liste",      # sprint A4: the comparator's basket and the projets' list too
                "/api/planb",                             # audit 8 fifth pass: a vœu's code beside the profile, never in an address
                # audit 10, PR 7: the cards' codes are the formations NEAREST the town the student gave, the first ones being in it,
                # and the typed words may hold a name: neither is left in the host's log of addresses beside the IP
                "/api/carte/chiffres", "/api/search/codes")
PRIVE_MAX = 2000


async def _lu(request: Request, cap: int) -> bytes | None:
    """The body, or None as soon as it is over `cap` bytes: the announced size is read first, an unreadable one is not trusted.
    None too when the visitor left before the end (a closed tab, a tunnel): nobody reads the answer, and it is no error of the site."""
    dit = request.headers.get("content-length", "")
    if dit.isascii() and dit.isdigit() and int(dit[:12]) > cap:
        return None
    body = b""
    try:
        async for chunk in request.stream():
            body += chunk
            if len(body) > cap:
                return None
    except ClientDisconnect:
        return None
    return body


ADRESSE = "".join(map(chr, range(33, 127)))          # what an address may hold as it is, « % » included: nothing is written twice


@app.middleware("http")
async def _prive(request: Request, call_next):
    if request.method != "POST" or request.url.path not in PRIVE_ROUTES:
        return await call_next(request)
    if (request.headers.get("content-type") or "").split(";")[0].strip().lower() != "application/json":
        return JSONResponse({"detail": "corps JSON attendu"}, status_code=415)
    # audit 11, PR 7: read up to the limit and no further (the whole body was kept in memory before its size was looked at)
    raw = await _lu(request, PRIVE_MAX + 50)
    try:
        params = json.loads(raw) if raw is not None else None
    except ValueError:
        params = None
    params = params.get("params") if isinstance(params, dict) else None
    if not isinstance(params, str) or len(params) > PRIVE_MAX:
        return JSONResponse({"detail": "paramètres invalides"}, status_code=422)
    request.scope["method"] = "GET"
    # an address is ASCII: a letter the client left as it is (« médecine ») is written the way the page writes it. The server's own
    # layer cut the connection on it (load test, 26 December 2026)
    request.scope["query_string"] = quote(params, safe=ADRESSE).encode("ascii")
    return await call_next(request)


@app.middleware("http")
async def _security(request: Request, call_next):
    """Sprint Q2: the security headers on EVERY answer, errors included (securite.py); HEAD answered as GET without a body
    (except the search, which records an event); an unhandled error is logged and answered 500 with the same headers."""
    path = request.url.path
    head = request.method == "HEAD" and SEC.head_as_get(path)
    if head:
        request.scope["method"] = "GET"
    try:
        resp = await call_next(request)
    except Exception:  # noqa: BLE001 - logged; the visitor gets a plain 500 that still carries the headers
        logging.getLogger("suptracker").exception("unhandled error on %s", path)
        resp = PlainTextResponse("Internal Server Error", status_code=500)
    if head:
        if hasattr(resp, "body_iterator"):          # a streamed GET answer: computed, its body is not sent
            async for _ in resp.body_iterator:
                pass
        resp = _HeadOnly(resp.status_code, resp.raw_headers)    # the GET's headers kept as they are (Codex)
    for k, v in SEC.headers_for(path, SEC.is_https(request.url.scheme, request.headers)).items():
        resp.headers[k] = v
    return resp


@app.exception_handler(404)
async def _not_found(request: Request, exc):
    """Sprint 17: an unknown page address answers an HTML 404 with noindex; the API keeps its JSON errors."""
    if request.url.path.startswith(("/api/", "/static/")):
        return JSONResponse({"detail": getattr(exc, "detail", "Not Found")}, status_code=404)
    return _html_404(request, "Cette page n'existe pas.")


@app.exception_handler(WarehouseMissing)
def _warehouse_missing(_: Request, exc: WarehouseMissing):
    return JSONResponse({"detail": "Entrepôt de données en cours de construction ou absent. "
                         "Réessayez dans quelques minutes."}, status_code=503)


@app.exception_handler(duckdb.OutOfMemoryException)
def _memoire_pleine(request: Request, exc: duckdb.OutOfMemoryException):
    """Audit 11 (24 to 30 lists read at once on one instance): DuckDB's own memory limit is a full site, not a broken one. On every
    route, the « très demandé » answer the page asks again by itself, never a 500; a page opened from a search engine gets a readable
    one. The reads that treat an error as « an older warehouse » let this one through (redteam_janvier JA11)."""
    logging.getLogger("suptracker").error("%s: DuckDB memory limit %s reached", request.url.path, DUCK_MEMORY)
    if request.url.path.startswith(("/api/", "/static/", "/readyz")):
        return _occupe()
    head = SEO.head_tags(f"Site très demandé | {SEO.SITE}", OCCUPE, _base(request) + "/", False, None)
    return Response(SEO.page(_shell(), head, SEO.occupe_body(OCCUPE)), status_code=503, media_type="text/html", headers={"Retry-After": "5"})


@app.api_route("/healthz", methods=["GET", "HEAD"])
def healthz():
    """Liveness: the process is up. `ready` tells whether the warehouse is queryable."""
    return {"status": "ok", "ready": _db_path().exists()}


@app.api_route("/readyz", methods=["GET", "HEAD"])
def readyz():
    """Asked every 5 minutes by the outside probe (docs/incident.md). It reads one real formation of the latest campaign, the search
    engines' page and the tables of the site's own record, not a bare `SELECT 1`: data that no longer read turn it red in minutes. The answer names
    nothing and counts no visit."""
    try:
        con = _con().cursor()                       # WarehouseMissing -> 503 until the build has finished
        cod = con.execute("""SELECT min(cod_aff_form) FROM core.formation_year
                             WHERE session = (SELECT max(session) FROM core.formation_year)""").fetchone()[0]
        r = SEO.formation(con, cod)
        lue = bool(r) and bool(r["g_ea_lib_vx"]) and cod in SEO.formation_body(r)
        rec = _record(cod, None)                    # the site's own record (its whole answer would cost five times more, 288 times a day)
        lue = lue and bool(con.execute("SELECT count(*) FROM mart.peer_rank WHERE session = ? AND cod_aff_form = ?",
                                       [rec["session"], cod]).fetchone()[0])
    except duckdb.OutOfMemoryException:             # « très demandé », 503 with Retry-After: the handler above
        raise
    except WarehouseMissing:                        # not built yet: its own handler
        raise
    except Exception:  # noqa: BLE001 - whatever the failure, the answer is the same; the host's log says which
        logging.getLogger("suptracker").exception("/readyz: a formation could not be read")
        lue = False
    return {"status": "ready"} if lue else JSONResponse({"status": "unreadable"}, status_code=503)


@app.get("/api/sante/vitesse")
def sante_vitesse():
    """Sprint « fiabilité et vitesse », PR B: has the speed real visitors live got worse? Verdicts only (bon / moyen / lent /
    insuffisant) of the last two days against the seven before, per device class: no count, no page, no visitor. Read by the
    monitor (scripts/monitor.py), which opens the « Site en panne ou dégradé » issue on a degradation. Fails open."""
    try:
        try:
            return A.vitals_health()
        except Exception:  # noqa: BLE001 - one slow answer of the store is not an outage: asked once more before the alarm
            return A.vitals_health()
    except Exception:  # noqa: BLE001 - never an error page; audit 10, PR 13: said, so the monitor turns red (it read « store off »)
        return {"mesure": False, "magasin": "injoignable"}

SUMMARY_COLS = """fy.session, fy.cod_aff_form, fy.cod_uai, fy.g_ea_lib_vx, fy.ville_etab, fy.fili,
  fy.form_lib_voe_acc, fy.fil_lib_voe_acc, fy.lib_for_voe_ins, fy.lib_comp_voe_ins, fy.acc_tot,
  fy.taux_acces_ens, fy.subwish_flag, fy.low_n_flag, l.lineage_id, l.lineage_confidence, l.lineage_years,
  fy.carto_session, fy.apprentissage, fy.internat, fy.distance, fy.amenag_sport, fy.amenag_art"""


def _warm_search_index():
    """Build the search index in the background as soon as the app loads (it takes ~2 s on a
    cold serverless start), so the student's first search does not pay for it."""
    import threading

    def run():
        try:
            S.get_index(_con().cursor())
        except Exception:  # noqa: BLE001 - warming is best effort; search builds on demand anyway
            pass
        # audit 8 ninth pass: the diploma catalogue (the map's Python layer) is NOT warmed here: its 2.7 s of Python held the
        # GIL while a fresh instance served the home's first requests (CI: no h1 after 2.5 s, red team a11y A4, twice)
    threading.Thread(target=run, daemon=True).start()


_JURY: dict = {}


def _jury_meta() -> dict:
    con = _con().cursor()
    return CA.once(_JURY, CA._fingerprint(con), lambda: JU.meta(con))


@app.get("/api/sources")
def sources_register():
    """The source register the glossary page lists (RM5, 2026-12-06): served apart, never in /api/meta, which every page
    loads (with it the phone's search list went past VT6's 9 s budget). No parameter, shared cache."""
    return SRC.public_view()


_TENUE: dict = {}


def _tenue() -> dict | None:
    """tenue.mesure, once a warehouse; None when it cannot be read: the page then says nothing about it."""
    from . import tenue as TE
    try:
        con = _con().cursor()
        return CA.once(_TENUE, CA._fingerprint(con), lambda: TE.mesure(con))
    except duckdb.OutOfMemoryException:                   # never an answer without it, kept a day by the CDN
        raise
    except Exception:  # noqa: BLE001  one sentence beside a zone, never the page itself
        return None


def _recente(illisible=None) -> int | None:
    """The campaign the fiches publish before the ministry's files (profil_officiel.recente), None when they publish none newer;
    `illisible` when the warehouse cannot be read: the home opens without it."""
    from . import profil_officiel as POF
    try:
        return POF.recente(_con().cursor())
    except Exception:  # noqa: BLE001  one sentence of the home, never the home itself
        return illisible


@app.get("/api/meta")
def meta():
    _warm_search_index()
    b = {r["key"]: r["value"] for r in rows("SELECT * FROM meta.build")}
    audit = rows("""SELECT session, canonical, upstream, status FROM meta.schema_audit
                    WHERE status IN ('missing', 'missing_file', 'alias', 'keyword') ORDER BY 1, 2""")
    return {
        "years": json.loads(b.get("years", "[]")),
        "built_at": b.get("built_at"),
        "manifest": json.loads(b.get("manifest", "{}")),
        "methodology": METHODOLOGY,
        "bulles": G.BULLES,                 # owner, 29 December 2026: the short text of each « i »; the method above is read whole on the glossary page
        "glossary": G.as_list(),
        "fields": {f.name: {"label": f.label, "stage": f.stage} for f in VOEUX_FIELDS},
        "peer_metrics": {k: {"label": v[2], "needs_n": v[1], "higher_is_more_selective": v[3]}
                         for k, v in PEER_METRICS.items()},
        "schema_audit": audit,
        "low_n_threshold": config.LOW_N_THRESHOLD,
        "filtres": FI.vocab(),             # sprint R3: one definition of every band, for the search and the map
        # owner, 2026-11-27: « Ce que regarde le jury », the five fields' cut points measured on the fiches' grids (once a warehouse)
        "jury": _jury_meta(),
        # audit PR 6: the services that help an adult go back to studies (aide.ADULTES, the same list as the help page)
        "reprise": {"intro": AIDE.ADULTES_INTRO, "verifie": AIDE.ADULTES_CHECKED, "services": AIDE.ADULTES},
        # PR T4 (owner, 2026-12-02): how often a « sécurité solide » stayed a sécurité the next campaign, MEASURED at build
        "solide": CAL.solide(_con().cursor()),
        "tenue": _tenue(),        # owner, 27 December 2026: how often a solid sécurité's rate held, per bac, type of formation and level of the rate
        # sprint A3 (owner, 2026-12-05): the indicators whose calculation changed, with what was measured at build
        "ruptures": RUPT.served(_con().cursor()),
        "fusions": CSV.lieux(_con().cursor()),   # owner, 2026-12-25: {another Parcoursup number of a formation: the formation's}
        "recente": _recente(),      # audit 10, PR 10: the campaign the fiches publish before the ministry's files
    }


# Sprint R5 (owner, 2026-11-12): the mention bands a student can pick (rattrapage and TB félicitations included) and the
# optional average (8-20) that places them inside their band (journey.resolve_mention). The average is used for this answer only:
# never stored, never in an audience event (every route that takes it is no-store, cache.py).
MENTION_PATTERN = "^(rattrapage|sansmention|ab|b|tb|tbf)$"
Campagne = Annotated[int | None, Query(ge=config.YEARS[0], le=config.LATEST_YEAR + 1)]   # sprint 4: a campaign the site does not hold is refused, never an empty answer the CDN keeps a day (one more: the fiches come before the ministry's files)
MOYENNE = Query(None, ge=8, le=20)


def _mention(mention: str | None, moyenne: float | None, default: str | None = "ab") -> tuple[str, float | None]:
    """(band, average); with neither, the route's old default mention (an average alone sets its band)."""
    if mention is None and moyenne is None:
        if default is None:
            raise HTTPException(422, "une mention ou une moyenne est requise")
        mention = default
    try:
        return J.resolve_mention(mention, moyenne)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None


@app.get("/api/search")
def search(request: Request, bg: BackgroundTasks,
           q: str = Query(..., min_length=1, max_length=2000), fili: str | None = None,
           academie: str | None = None, selective: bool | None = None, near: str | None = None,
           options: str | None = Query(None, max_length=200, description="comma-separated: " + ",".join(S.OPTIONS)),
           offset: int = Query(0, ge=0, le=20_000), limit: int = Query(40, ge=1, le=200)):
    """Student search: acronyms, places, typos, notes and facets (see suptracker/search.py).
    A pasted parcoursup.fr fiche URL or a bare formation code goes straight to that formation.
    Owner, 2026-11-16: the advanced mode of sprint R3 (filters and a profile read on the server, `avance=true`) is gone: the
    search page reads its keyword from /api/search/codes and filters in the browser. This route takes no profile any more."""
    q = q.strip()
    cod = extract_cod_aff_form(q)
    if q.lower().startswith(("http", "www.")) and not cod:
        raise HTTPException(422, "URL non reconnue : attendu une fiche parcoursup.fr contenant g_ta_cod=…")
    if cod or (q.isdigit() and len(q) <= 9):
        code = CSV.principal(_con().cursor(), cod or q)       # the other number of a formation finds it (independent review)
        res = rows(f"""
          SELECT * EXCLUDE (rn) FROM (
            SELECT {SUMMARY_COLS}, fy.acad_mies,
              row_number() OVER (PARTITION BY l.lineage_id ORDER BY fy.session DESC) AS rn
            FROM core.formation_year fy JOIN core.lineage l USING (session, cod_aff_form)
            WHERE l.lineage_id IN (SELECT l2.lineage_id FROM core.lineage l2 WHERE l2.cod_aff_form = ?))
          WHERE rn = 1""", [code])
        return {"mode": "cod_aff_form", "resolved_cod_aff_form": code, "query": q, "results": ADM.mark(_con().cursor(), res),
                "total": len(res), "offset": 0, "limit": limit, "interpretation": [], "notes": [],
                "partial": False, "facets": {}}
    opts = tuple(o for o in (options or "").split(",") if o)
    try:
        res = S.search(_con().cursor(), q, fili=fili, academie=academie, selective=selective, near=near,
                       options=opts, offset=offset, limit=limit)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    res = {**res, "results": ADM.mark(_con().cursor(), res["results"])}   # new dicts: the index documents stay untouched
    if offset == 0:   # pagination is not a new search
        refined = any(v is not None and v != "" for v in (fili, academie, selective, options))  # near = profile
        bg.add_task(A.record, "refine" if refined else "search",
                    {"q": A.clean_query(q), "total": res["total"], "partial": bool(res.get("partial"))},
                    _hdrs(request))
    return res


def keyword_codes(con, q: str, near: str | None = None) -> dict:
    """Owner, 2026-11-15: the search page (list + map) asks the search engine only for the codes its keyword matches, in the
    engine's relevance order (acronyms, places, typos, notes as before); the page applies its place and filters itself, in
    the browser. A pasted fiche URL or a bare code gives that formation (red team RS1 re-derives every answer).
    near (owner, 2026-11-16): the académie of the student's profile; the engine's own rule uses it ONLY between equally
    relevant results (never a filter, never above a better match: red team RS1)."""
    q = q.strip()
    if not q:
        raise HTTPException(422, "Recherche vide : tapez au moins un mot.")
    cod = extract_cod_aff_form(q)
    if q.lower().startswith(("http", "www.")) and not cod:
        raise HTTPException(422, "URL non reconnue : attendu une fiche parcoursup.fr contenant g_ta_cod=…")
    if cod or (q.isdigit() and len(q) <= 9):
        # an older campaign's code or fiche: its formation's latest code through the lineage (the page lists the latest
        # campaign), then the code itself (an apprenticeship offer has no lineage) (Codex)
        code = CSV.principal(con, cod or q)              # the other number of a formation finds it (independent review)
        latest = con.execute("""
            SELECT fy.cod_aff_form FROM core.formation_year fy JOIN core.lineage l USING (session, cod_aff_form)
            WHERE l.lineage_id IN (SELECT l2.lineage_id FROM core.lineage l2 WHERE l2.cod_aff_form = ?)
            ORDER BY fy.session DESC, fy.cod_aff_form LIMIT 1""", [code]).fetchone()
        codes = list(dict.fromkeys([*(latest or []), code]))
        return {"query": q, "codes": codes, "interpretation": [], "notes": [], "partial": False,
                "terms": [], "apprentissage": False, "internat": False, "mots": [0] * len(codes)}
    res = S.search(con, q, near=near or None, offset=0, limit=10 ** 6)
    # the engine answers per (formation, campaign): a code is kept once, at its best (first) rank
    codes = list(dict.fromkeys(r["cod_aff_form"] for r in res["results"]))
    lieux = {w for i in res.get("interpretation") or [] if i.get("type") == "lieu" for w in S.fold(i.get("value")).split()}
    return {"query": q, "codes": codes, "interpretation": res.get("interpretation", []),
            # January 2027, sprint 2: the job the words name (places out), told above the results: Parcoursup lists no formation « avocat »
            # a hyphenated place (« Île-de-France », « Seine-Saint-Denis ») is one typed word: dropped when all its words are the place's
            # « maçon » is also read as the town Mâcon: nothing left without the places = the words as typed
            "metiers": MT.nommes(con, " ".join(w for w in q.split() if not (S.fold(w).split() and set(S.fold(w).split()) <= lieux)) or q),
            # lot 1, PR 13: how many of the typed words (places out) each formation's own names carry, one per code in the codes'
            # order; the page puts « tous vos mots » before the distance (Léa: « licence économie gestion » around her town)
            "mots": words_matched(res, q, codes),
            "notes": res.get("notes", []), "partial": bool(res.get("partial")),
            # audit PR 4: what the page matches the apprenticeship offers' names on (the engine's acronyms included), and whether
            # the query named apprenticeship (the page then keeps the formations offered in apprenticeship)
            "terms": either_groups(S.offer_terms(q), res.get("interpretation")), "apprentissage": bool(res.get("apprentissage")),
            # Codex (PR #111): « avec internat » is an option the engine applies to its codes; the page applies it to every row,
            # the apprenticeship offers matched on their names included
            "internat": "internat" in (res.get("options") or [])}


MOTS_FIELDS = ("fili", "fil_lib_voe_acc", "lib_for_voe_ins", "lib_comp_voe_ins", "g_ea_lib_vx")   # never the domain (« Droit-économie-gestion »)


def either_groups(groups: list[list[str]], interp: list | None) -> list[list[str]]:
    """Audit 5 (Yanis): the words the engine read as alternatives (« Au choix : mco ou ndrc », search._either) make ONE group, so
    an apprenticeship offer named after either still matches (« BTS MCO NDRC apprentissage » kept no CFA)."""
    alts = {S.fold(w).strip() for i in interp or [] if i.get("type") == "ou" for w in str(i.get("value") or "").split(" ou ")}
    if len(alts) < 2:
        return groups
    out, merged = [], None
    for g in groups:
        if g and S.fold(g[0]).strip() in alts:
            if merged is None:
                merged = []
                out.append(merged)
            merged.extend(a for a in g if a not in merged)
        else:
            out.append(g)
    return out


def word_groups(q: str, interp: list) -> list[list[str]]:
    """The typed words the page counts (search.offer_terms: a word, or an acronym's own label phrases), a place out."""
    # every word of a recognised place: offer_terms splits « aix en provence » into « aix », « provence » (Codex, PR #123)
    place_words = {w for i in interp or [] if i.get("type") == "lieu" for w in S.fold(i.get("value")).split()}
    return [g for g in either_groups(S.offer_terms(q), interp) if not any(set(a.split()) <= place_words for a in g)]


def words_matched(res: dict, q: str, codes: list[str]) -> list[int]:
    """Per code, the number of word groups found in the padded folded names of its first (best-ranked) result: the
    formation's labels and its establishment's name (never a figure, never a place)."""
    groups = word_groups(q, res.get("interpretation"))
    first = {}
    for r in res["results"]:
        first.setdefault(r["cod_aff_form"], r)
    out = []
    for c in codes:
        r = first[c]
        text = f" {S.fold(' '.join(str(r.get(k) or '') for k in MOTS_FIELDS))} "
        out.append(sum(any(a in text for a in g) for g in groups))
    return out


@app.get("/api/search/codes")
def search_codes(request: Request, bg: BackgroundTasks, q: str = Query(..., min_length=1, max_length=200),
                 near: str | None = Query(None, max_length=60)):
    """The keyword of the search page; records the same audience event as /api/search (the typed words only: never `near`,
    the profile's académie that breaks ties between equally relevant results)."""
    d = keyword_codes(_con().cursor(), q, near)
    d["total"] = len(d["codes"])
    bg.add_task(A.record, "search", {"q": A.clean_query(d["query"]), "total": d["total"], "partial": d["partial"]}, _hdrs(request))
    return d


def _record(cod: str, session: int | None) -> dict:
    sql = """SELECT fy.*, l.lineage_id, l.lineage_confidence, l.lineage_years
             FROM core.formation_year fy JOIN core.lineage l USING (session, cod_aff_form)
             WHERE fy.cod_aff_form = ?"""
    params: list = [cod]
    if session:
        sql += " AND fy.session = ?"
        params.append(session)
    r = rows(sql + " ORDER BY fy.session DESC LIMIT 1", params)
    if not r:
        raise HTTPException(404, f"formation {cod} introuvable" + (f" en {session}" if session else ""))
    return r[0]


def _warnings(rec: dict, peers: list[dict] | None = None) -> list[dict]:
    w = []
    if rec["low_n_flag"]:
        w.append({"code": "low_n", "text": f"Peu d'admis ({rec['acc_tot']}) : les parts d'admis par bac, par mention ou par "
                  "origine reposent sur trop peu d'élèves, et la formation n'entre pas dans les comparaisons avec sa filière."})
    if TBAS.avis(rec):          # owner, 2026-12-26: the ministry's rate stays as published, the page says that it reads too low
        w.append({"code": "taux_bas", "text": TBAS.avis(rec)})
    if rec["subwish_flag"]:
        w.append({"code": "subwish", "text": "Sous-vœu de vœu multiple / concours commun : les "
                  "effectifs de vœux sont partagés avec d'autres formations, et ne sont pas additionnables."})
    if rec.get("series_sum_mismatch") or rec.get("mention_sum_mismatch"):
        w.append({"code": "sies_identity", "text": "Incohérence dans l'export SIES : la décomposition par "
                  + ("série" if rec.get("series_sum_mismatch") else "mention")
                  + " ne s'additionne pas exactement aux admis nouveaux bacheliers. Données reprises telles quelles."})
    if rec["lineage_confidence"] == INFERRED:
        w.append({"code": "lineage", "text": "Historique reconstitué avec au moins un appariement inféré "
                  "(changement de code formation)."})
    if peers and any(p["unstable"] for p in peers if p["n_peers"]):
        w.append({"code": "peers", "text": f"Moins de {config.MIN_PEERS} formations comparables "
                  "pour certains indicateurs : percentiles instables."})
    return w


def _grouped(rec: dict) -> dict:
    stages: dict[str, dict] = {"candidates": {}, "ranked_offered": {}, "admitted": {}, "indicator": {}}
    for name, f in FIELD_BY_NAME.items():
        if f.stage:
            stages[f.stage][name] = rec.get(name)
    return stages


@app.get("/api/formation/{cod}")
def formation(cod: str, session: Campagne = None):
    with TB.une_reponse():          # audit 12, lot 2: the blocks below ask the warehouse the same things many times over
        return _formation(cod, session)


def _formation(cod: str, session: int | None):
    cod = CSV.principal(_con().cursor(), cod)
    try:
        rec = _record(cod, session)
    except HTTPException:
        n = NV.page(_con().cursor(), cod)          # audit 10, PR 2: new on the newest map, no ministry record yet: its own short page
        if n is None:
            raise
        return n
    vie = VIE.for_formation(_con().cursor(), rec["cod_aff_form"])
    peers = rows("""SELECT r.metric, r.value, r.in_reference, r.peer_percentile, d.n_peers, d.p10, d.p25, d.p50, d.p75, d.p90,
                           d.unstable FROM mart.peer_rank r LEFT JOIN mart.peer_distribution d
                             ON d.session = r.session AND d.metric = r.metric AND d.fil_lib_voe_acc IS NOT DISTINCT FROM r.fil_lib_voe_acc
                           WHERE r.session = ? AND r.cod_aff_form = ?""",
                 [rec["session"], rec["cod_aff_form"]])
    order = list(PEER_METRICS)
    peers.sort(key=lambda p: order.index(p["metric"]))
    return {"record": rec, "stages": _grouped(rec), "peers": peers, "admis": ADM.repartition(rec),
            "reorientation": RO.for_formation(_con().cursor(), rec["cod_aff_form"], rec["session"]),
            "history": _annees(rec["lineage_id"]), "warnings": _warnings(rec, peers),
            "success": SU.for_formation(_con().cursor(), rec["cod_aff_form"], rec.get("fili"), rec.get("contrat_etab")),
            "but": _but_block(rec),
            "master": PO.master_for_formation(_con().cursor(), rec["cod_aff_form"], rec.get("fili"), rec.get("contrat_etab")),
            "passerelles": PA.for_licence(_con().cursor(), rec["cod_aff_form"], rec.get("fili"), rec.get("contrat_etab")),
            "licence_master": LM.for_licence(_con().cursor(), rec["cod_aff_form"], rec.get("fili"), rec.get("contrat_etab")),
            "insertion": _insertion_block(rec),
            # PR S1 (owner, 2026-12-01): what the graduates earned (InserSup, as published); the Céreq figure stays in "cereq"
            "salaires": SAL.for_formation(_con().cursor(), rec["cod_aff_form"], rec.get("fili"), rec.get("contrat_etab")),
            "prevision": PV.for_formation(_con().cursor(), rec["cod_aff_form"], rec["session"]),
            "cereq": CQ.for_formation(_con().cursor(), rec["cod_aff_form"]),
            "metiers": ON.for_formation(_con().cursor(), rec["cod_aff_form"]),
            # sprint "Doublettes": per route for this formation, per doublette for its group (national); the profile
            # picks the student's row in the browser, it is never sent
            "doublettes": DBL.for_formation(_con().cursor(), rec["cod_aff_form"], rec["session"]),
            # sprint "Rapports publics": this formation's own report (doublettes as published, the jury's criteria and texts)
            "rapport": RP.for_formation(_con().cursor(), rec["cod_aff_form"], rec["session"]),
            # owner, 2026-12-19: the next campaign's report (SIES not published yet), its rates computed as the official ones
            "suivant": RP.profil_suivant(_con().cursor(), rec["cod_aff_form"], rec["session"]),
            "campagne_suivante": RP.campagne_suivante(_con().cursor(), rec["cod_aff_form"], rec["session"]),
            "fiche_suivante": _fiche_suivante_block(rec),
            # owner, 2026-12-05: the diploma page(s) listing this formation (latest campaign only; two for a double licence)
            "diplomes": DIP.for_formation(_con().cursor(), rec["cod_aff_form"]),
            # the verified reports of similar formations (same diploma and mention), read where the own report lacks a part
            "semblables": SB.for_formation(_con().cursor(), rec["cod_aff_form"], rec["session"]),
            # the evaluation grid (field weights, criteria and their importance) and the expected skills, as the LIVE
            # Parcoursup fiche publishes them for its own campaign (grilles.py); verbatim, never a chance
            "grille": GR.for_formation(_con().cursor(), rec["cod_aff_form"]),
            # owner, 2026-12-19: how the commission ranked the files of its last campaign (criteres.py), one description per bac
            "criteres": CRT.for_formation(_con().cursor(), rec["cod_aff_form"]),
            # sprint V1: the State label the fiche prints (one badge, the label verbatim) and the cost of studying there
            # (local rent and Crous, national items of the OVE survey, the fiche's tuition fees verbatim): ranges, sources
            "reconnaissance": RC.for_formation(_con().cursor(), rec["cod_aff_form"]),
            # audit PR 7: the vœu multiple the fiche names, when other formations share it (one vœu on Parcoursup)
            "voeu_multiple": MU.for_formation(_con().cursor(), rec["cod_aff_form"]),
            # audit PR 8: what tells this formation apart (its parcours), by THE rule Plan B and Mes vœux show it with
            "complement": PB.complement_fiche(rec),
            "lieux": CA.lieu_dit(CSV.autres_lieux(_con().cursor()).get(rec["cod_aff_form"]), rec["g_ea_lib_vx"], rec["ville_etab"],
                                 CA.ville_cours(_con().cursor()).get(rec["cod_aff_form"])),   # owner, 2026-12-25: taught elsewhere too
            # sprint 1: the cartographie's commune when the formation is taught far from the ministry's town (carte.ville_cours)
            "ville_cours": CA.ville_cours(_con().cursor()).get(rec["cod_aff_form"]),
            # lot 1, PR 12: in the latest Parcoursup map or not (liste.presence: the rule « Avant de confirmer » uses)
            "carte": {**(ici := LST.presence(_con().cursor(), rec["cod_aff_form"])),
                      "lps": ici["retiree"] and rec.get("fili") in LPSP.SANTE_FILI and LPSP.sante_remplacee(_con().cursor())},
            "vie": vie,
            # sprint F: the student aids as the official pages state them, adapted to this place and these fees
            "aides": AID.for_formation(_con().cursor(), rec["cod_aff_form"], vie),
            "tension": TS.for_formation(_con().cursor(), rec["cod_aff_form"], rec["session"]),
            # robustesse 2035 per formation (owner, 2026-11-17): outlets, skills, insertion, an estimation of the model
            "robustesse": ROBF.for_formation(_con().cursor(), rec["cod_aff_form"]) or ROBF.absent(rec),
            # « version observée » (owner 2026-12-15, pre-registration v48): employment figure + share going to the end
            "observee": OBSV.for_formation(_con().cursor(), str(rec["cod_aff_form"]), rec.get("fili"), rec.get("fil_lib_voe_acc")),
            "apprenti": APP.for_formation(_con().cursor(), rec["cod_aff_form"], rec["session"]),
            # the apprenticeship offers of the same establishment for the same diploma (cartographie, no statistics)
            "apprentissage": CA.for_formation(_con().cursor(), rec["cod_aff_form"]),
            # how far the list was called, every campaign (published ranks; a share only with one calling group)
            "appel": AP.for_formation(_con().cursor(), rec["cod_aff_form"]),
            # the establishment's open days of the season (Onisep, checked on its own site), else a period from past seasons
            "jpo": JPO.for_formation(_con().cursor(), rec["cod_aff_form"]),
            # sprint 4: what the fiche says of disability support and a student ambassador (never the contact itself), and
            # the sentences of its own texts about immersions and mini-stages, verbatim
            "handicap": HA.for_formation(_con().cursor(), rec["cod_aff_form"]),
            "immersion": IMM.for_formation(_con().cursor(), rec["cod_aff_form"]),
            # lot N part 2: the rates of the fiche's « égalité d'accès » callout (boursiers, bac pro / techno, non-residents)
            "quotas": QU.for_formation(_con().cursor(), rec["cod_aff_form"]),
            # PR 2 of the audit (2026-11-23): the access rate of each bac route exactly as the search card shows it
            "bacs": _bacs_block(rec),
            "fiche_profil": _fiche_profil_block(rec), "fiche_moyennes": _fiche_moyennes_block(rec)}


def _bacs_block(rec: dict) -> dict | None:
    """The access rate of each bac route the search card prints (carte.bac_lines: the formation's own cross-checked report of
    the latest campaign, else the site's estimation, a masked table = none), so that the formation page prints the SAME figure
    under the same name. Only on the latest campaign's page (the search lists that campaign); None elsewhere."""
    con = _con().cursor()
    if rec["session"] != con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]:
        return None
    e = CA.bac_lines(con).get(rec["cod_aff_form"])
    return e["bacs"] if e else None


def _fiche_profil_block(rec: dict) -> dict | None:
    """PR 2 (owner, 2026-12-11): per bac route, the rate the formation's Parcoursup fiche PUBLISHES for the lycéens of the
    campaign (profil_officiel.route: only a usable row), on the page of THAT campaign only; None elsewhere."""
    from . import profil_officiel as PO
    con = _con().cursor()
    out = {b: PO.route(con, [rec["cod_aff_form"]], b, rec["session"]).get(rec["cod_aff_form"]) for b in PO.BACS}
    return out if any(out.values()) else None


def _fiche_suivante_block(rec: dict) -> dict | None:
    """Rule 6 (owner, 2026-12-18): the next campaign's figures per bac as the fiche prints them (profil_officiel.suivante)."""
    from . import profil_officiel as PO
    return PO.suivante(_con().cursor(), rec["cod_aff_form"], rec["session"])


def _fiche_moyennes_block(rec: dict) -> dict | None:
    """Owner, 2026-12-12: the terminale averages of the lycéens who JOINED the formation, per bac, as its Parcoursup fiche
    prints them (profil_officiel.moyennes), on the page of THAT campaign only. Displayed; no zone reads them."""
    from . import profil_officiel as PO
    return PO.moyennes(_con().cursor(), rec["cod_aff_form"], rec["session"])


def _insertion_block(rec: dict) -> dict | None:
    """Sprint 8: BTS (Inserjeunes, this establishment) or licence (InserSup, the university's masters)."""
    con = _con().cursor()
    b = INS.for_bts(con, rec["cod_aff_form"], rec.get("fili"))
    if b is not None and "rows" in b:
        b["titre"] = rec.get("fil_lib_voe_acc")    # audit 7: Inserjeunes' lower-case label printed as the page's title when it IS it
    return b or INS.for_licence(con, rec["cod_aff_form"], rec.get("fili"), rec.get("contrat_etab"))


def _but_block(rec: dict) -> dict | None:
    """Sprint 6 BUT card, plus (sprint 7) the BUT 3 graduates admitted in the university's masters."""
    b = PO.but_for_formation(_con().cursor(), rec["cod_aff_form"], rec.get("fili"), rec.get("contrat_etab"))
    if b is not None:
        b["masters_but3"] = PA.for_but(_con().cursor(), b.get("etab"))
        b["insertion"] = INS.for_but(_con().cursor(), b.get("etab"), (b.get("specialite") or {}).get("code"), b.get("lien"))
    return b


OFFER = ("carto_session", "apprentissage", "internat", "distance", "amenag_sport", "amenag_art")
DECOMP = ("series_sum_mismatch", "mention_sum_mismatch", "acc_tot", "acc_term", "acc_neobac", "acc_at", *SERIES_FIELDS, *MENTION_FIELDS, "acc_brs",
          "acc_tot_f", "pct_f", "pct_bours", "pct_aca_orig", "pct_etab_orig", "pct_bg", "pct_bt", "pct_bp",
          "pct_tb", "pct_tbf", "taux_acces_ens", "part_terminale_generale_en_position_admis_pp",
          "part_terminale_techno_en_position_admis_pp", "part_terminale_pro_en_position_admis_pp",
          "voe_tot", "nb_voe_pp", "nb_cla_pp", "prop_tot", "capa_fin", "low_n_flag", "subwish_flag",
          "acc_pp", "acc_pc", "pct_acc_debutpp", "pct_acc_datebac", "pct_acc_finpp", "acc_internat")


def _annees(lineage_id: str) -> list[dict]:
    """The campaigns of a lineage: all that the formation page shows of it (audit 12, lot 2: it also computed the evolution page's
    links, reports and quartiles, then dropped them)."""
    cols = ", ".join(f"fy.{c}" for c in DECOMP)
    res = rows(f"""SELECT fy.session, fy.cod_aff_form, fy.cod_uai, fy.lib_for_voe_ins, l.link_to_next,
                          l.lineage_confidence, {cols}
                   FROM core.lineage l JOIN core.formation_year fy USING (session, cod_aff_form)
                   WHERE l.lineage_id = ? ORDER BY fy.session""", [lineage_id])
    if not res:
        raise HTTPException(404, "lignée inconnue")
    return res


@app.get("/api/lineage/{lineage_id}")
def lineage(lineage_id: str):
    res = _annees(lineage_id)
    # Links joining consecutive campaigns of this lineage, with match type and score.
    links = rows("""SELECT k.session_from, k.cod_aff_form_from, k.session_to, k.cod_aff_form_to,
                           k.link_type, k.score
                    FROM core.crosswalk_link k JOIN core.lineage l
                      ON l.session = k.session_from AND l.cod_aff_form = k.cod_aff_form_from
                    WHERE l.lineage_id = ? ORDER BY k.session_from""", [lineage_id])
    present = {r["session"] for r in res}
    return {"lineage_id": lineage_id, "years": res, "links": links,
            "missing_years": [y for y in config.YEARS if y not in present],
            "rapports": RP.lineage_pairs(_con().cursor(), res), "contexte": EVO.contexte(_con().cursor(), res), "prudence": EVO.PRUDENCE}


def _carto_nom(cod: str) -> str | None:
    try:
        r = _con().cursor().execute(
            "SELECT nom_long FROM core.cartographie WHERE cod_aff_form = ? ORDER BY carto_session DESC LIMIT 1",
            [cod],
        ).fetchone()
        return " ".join(r[0].split()) if r and isinstance(r[0], str) else None
    except duckdb.OutOfMemoryException:
        raise
    except Exception:
        return None


# owner, 2026-12-23 « allège aussi le comparateur avant le gel »: one column of the comparator depends on the formation and its
# campaign only (nothing of the student, no date), so it is kept, serialised, until the warehouse changes. A comparison takes
# ONE turn for the columns not known yet, and none when all are.
COMPARE_BYTES = 8_000_000
COMPARE_MAX = 6          # the comparator's basket: six formations at most (the front-end's own limit)
COMPARE_KEYS = ("record", "complement", "carto_nom", "admis", "peers", "history", "warnings", "reconnaissance", "vie", "tension",
                "apprenti", "taux_suivant", "hors_carte")
# eight turns (three refused one comparison in four at 50 visitors, for a work of 0.1 s, less than the unbounded routes beside
# it); with the zones' and the figures' queues, at most 20 of the server's 40 threads can wait doing nothing
COMPARE_PARALLEL, COMPARE_WAIT, COMPARE_QUEUE = 8, 8.0, 6
COMPARE_GARDE = GD.Memo(COMPARE_BYTES, COMPARE_PARALLEL, COMPARE_WAIT, COMPARE_QUEUE)


def _hors_carte(con, cod: str) -> int | None:
    """The newest map's session when it leads the lists and the formation is not on it (liste.absentes, Mes vœux's rule)."""
    a = LST.absentes(con)
    return a["carte_session"] if a.get("retirees") and cod in a["codes"] else None


def _compare_item(cod: str, session: int | None = None) -> dict:
    """Only the fields /api/compare returns (avoids ~25 discarded DuckDB queries per formation)."""
    rec = _record(cod, session)
    con = _con().cursor()
    vie = VIE.for_formation(con, rec["cod_aff_form"])
    peers = rows("""SELECT r.metric, r.value, r.in_reference, r.peer_percentile, d.n_peers, d.p10, d.p25, d.p50, d.p75, d.p90,
                           d.unstable FROM mart.peer_rank r LEFT JOIN mart.peer_distribution d
                             ON d.session = r.session AND d.metric = r.metric AND d.fil_lib_voe_acc IS NOT DISTINCT FROM r.fil_lib_voe_acc
                           WHERE r.session = ? AND r.cod_aff_form = ?""",
                 [rec["session"], rec["cod_aff_form"]])
    order = list(PEER_METRICS)
    peers.sort(key=lambda p: order.index(p["metric"]))
    cols = ", ".join(f"fy.{c}" for c in DECOMP)
    hist = rows(f"""SELECT fy.session, fy.cod_aff_form, fy.cod_uai, fy.lib_for_voe_ins, l.link_to_next,
                           l.lineage_confidence, {cols}
                    FROM core.lineage l JOIN core.formation_year fy USING (session, cod_aff_form)
                    WHERE l.lineage_id = ? ORDER BY fy.session""", [rec["lineage_id"]])
    if not hist:
        raise HTTPException(404, "lignée inconnue")
    comp = PB.complement_fiche(rec)
    return {"record": {k: rec.get(k) for k in
                       ("session", "cod_aff_form", "g_ea_lib_vx", "ville_etab", "fil_lib_voe_acc",
                        "lib_for_voe_ins", "lib_comp_voe_ins", "detail_forma", "lineage_id", "lineage_confidence", "fiche_url",
                        *DECOMP, *OFFER)},
            "complement": comp, "carto_nom": _carto_nom(rec["cod_aff_form"]),
            "admis": ADM.repartition(rec), "peers": peers, "history": hist, "warnings": _warnings(rec, peers),
            # audit 10, PR 4: the 2026 rate of the page and of the card, and the map's session when the formation is off it
            "taux_suivant": RP.taux_suivants(con, [rec["cod_aff_form"]]).get(rec["cod_aff_form"]) if rec["session"] == config.LATEST_YEAR else None,
            "hors_carte": _hors_carte(con, rec["cod_aff_form"]),
            # sprint V1: the State label and the cost lines the formation page shows (same answers)
            "reconnaissance": RC.for_formation(con, rec["cod_aff_form"]), "vie": vie,
            # sprint V2: the demand per place and the apprenticeship block (same answers as the formation page)
            "tension": TS.for_formation(con, rec["cod_aff_form"], rec["session"]),
            "apprenti": APP.for_formation(con, rec["cod_aff_form"], rec["session"])}


def _compare_answer(ids: str, session: int | None = None):
    # audit 12 (2026-12-26): six codes are kept BEFORE they are resolved. Every code of the address was resolved first
    # (about 10 ms each): 12,000 unknown codes in one address held a worker for more than two minutes.
    cur = _con().cursor()
    cods = [CSV.principal(cur, c) for c in [c.strip() for c in ids.split(",") if c.strip()][:COMPARE_MAX]]
    stamp = (TB.stamp(_con().cursor()), _DUCK["epoch"])
    known = {c: COMPARE_GARDE.peek(stamp, (c, session)) for c in cods} if stamp[0] else {}

    def _run():
        out = []
        for c in cods:
            if known.get(c) is None:
                f = _compare_item(c, session)
                known[c] = _json_bytes(jsonable_encoder({k: f.get(k) for k in COMPARE_KEYS}))
                if stamp[0]:
                    COMPARE_GARDE.keep(stamp, (c, session), known[c])
            out.append(known[c])
        return b'{"formations":[' + b",".join(out) + b"]}"

    try:
        body = _run() if all(known.get(c) for c in cods) else COMPARE_GARDE.run(_run)
        return Response(body, media_type="application/json")
    except (GD.Occupe, duckdb.OutOfMemoryException):
        return _occupe()


@app.get("/api/compare")
def compare(ids: str = Query(..., max_length=299), session: Campagne = None):   # the bound of every list route
    return _compare_answer(ids, session)


@app.get("/api/specialites")
def specialites(session: Campagne = None, formation_type: str | None = None):
    """Admission profile by Terminale specialty doublette, for one type of formation.

    The SIES specialty exports publish, per (type of formation, doublette), the candidates
    (people with at least one vœu in the group; the SIES column is named "voeux"), those
    with at least one proposal, and those who accepted. The matrix shows each doublette's
    share of the type's accepted students: a composition of one stage.

    The 2025 export stacks three aggregation levels (0 = all bacheliers, 1 = a group of
    formations, 2 = its detailed formations, which repeat the level-1 totals). Only
    levels 0-1 are read, so no acceptance is counted twice. 2021-2024 have one level.
    """
    level = "coalesce(aggregation_level, '1') IN ('0', '1')"
    session = session or config.LATEST_YEAR
    types = [r["formation_type"] for r in rows(
        f"""SELECT formation_type FROM core.specialites WHERE session = ? AND formation_type IS NOT NULL
           AND {level} GROUP BY 1 ORDER BY sum(n_accepte) DESC NULLS LAST, 1""", [session])]
    ftype = formation_type if formation_type in types else (types[0] if types else None)
    res = rows(f"""
      SELECT session, formation_type, doublette, n_candidats, n_proposition, n_accepte,
        round(100.0 * n_accepte / nullif(sum(n_accepte) OVER (), 0), 1) AS pct_acceptations,
        round(100.0 * n_proposition / nullif(sum(n_proposition) OVER (), 0), 1) AS pct_propositions
      FROM core.specialites WHERE session = ? AND formation_type = ? AND {level}
      ORDER BY n_accepte DESC NULLS LAST, doublette""", [session, ftype])
    return {"session": session, "formation_type": ftype, "formation_types": types, "rows": res,
            "totals": {"n_accepte": sum(r["n_accepte"] or 0 for r in res),
                       "n_proposition": sum(r["n_proposition"] or 0 for r in res)}}


@app.get("/api/filiere")
def filiere(fil: str, session: Campagne = None):
    """National track totals. Sub-wishes of one concours commun are counted once."""
    session = session or config.LATEST_YEAR
    r = rows("""
      WITH dedup AS (
        SELECT coalesce(subwish_group_id, cod_aff_form) AS unit, max(voe_tot) AS voe_tot,
               max(nb_voe_pp) AS nb_voe_pp, sum(acc_tot) AS acc_tot, sum(capa_fin) AS capa_fin,
               count(*) AS n_formations, bool_or(subwish_flag) AS has_subwish
        FROM core.formation_year WHERE session = ? AND fil_lib_voe_acc = ? GROUP BY 1)
      SELECT count(*) AS n_units, sum(n_formations) AS n_formations,
             sum(voe_tot) AS voe_tot_dedup_subwish, sum(nb_voe_pp) AS nb_voe_pp_dedup_subwish,
             sum(acc_tot) AS acc_tot, sum(capa_fin) AS capa_fin, sum(has_subwish::INT) AS n_subwish_groups
      FROM dedup""", [session, fil])[0]
    r["note"] = ("Totaux de vœux : chaque groupe de sous-vœux n'est compté qu'une fois. Les vœux ne "
                 "sont pas des candidats uniques : un même candidat apparaît dans plusieurs formations.")
    r["distribution"] = rows("SELECT * FROM mart.peer_distribution WHERE session = ? AND fil_lib_voe_acc = ?",
                             [session, fil])
    return r


@app.get("/api/verification")
def verification():
    """Latest ground-truth verification report written by scripts/verify_ground_truth.py."""
    path = _db_path().parent / "verification" / "verification.json"
    if not path.exists():
        raise HTTPException(404, "aucun rapport de vérification publié")
    rep = json.loads(path.read_text())
    return {k: rep.get(k) for k in ("generated_at", "overall", "n_failed_checks", "identities", "taux_raw",
                                    "taux_live", "structure")}


def _journey_ready():
    try:
        rows("SELECT 1 FROM mart.spe_filiere LIMIT 1")
        rows("SELECT 1 FROM core.taxonomy_link LIMIT 1")
    except duckdb.CatalogException:
        raise HTTPException(503, "Couche « parcours » absente de cet entrepôt : relancer python -m suptracker.build")


def _dkey(spe1: str, spe2: str) -> str:
    a, b = spe1.upper(), spe2.upper()
    if a not in J.SPECIALTIES or b not in J.SPECIALTIES or a == b:
        raise HTTPException(422, "Choisir deux enseignements de spécialité distincts")
    return J.doublette_key(a, b)


@app.get("/api/journey/persona")
def journey_persona():
    """Latest persona calibration report written by scripts/verify_persona.py."""
    path = _db_path().parent / "verification" / "persona.json"
    if not path.exists():
        raise HTTPException(404, "aucun rapport de calibration publié")
    return json.loads(path.read_text())


@app.get("/api/carte")
def carte_facets():
    """Sprint "Carte": every type of diploma and its mentions, with their counts (two-level filter)."""
    return CA.facets(_con().cursor())


@app.get("/api/carte/absentes")
def carte_absentes():
    """lot 1, PR 12: formations of the latest SIES campaign absent from the latest Parcoursup map (no parameter)."""
    return LST.absentes(_con().cursor())


@app.get("/api/carte/avant")
def carte_avant(cod: str):
    """Owner, 2026-12-22: « Ce qui existait avant » for a formation new on the newest Parcoursup map (no profile)."""
    cod = CSV.principal(_con().cursor(), cod)
    res = AV.lire(_con().cursor(), cod) if cod.isascii() and cod.isdigit() and len(cod) <= 9 else None
    return res or {"cod_aff_form": cod[:9], "genre": None, "formations": [], "autres": 0}     # nothing linked: an answer, not an error


@app.get("/api/frais")
def frais_signales():
    """Sprint A1: formations outside the paid contracts whose fiche prints a year's fee of at least `seuil` euros (no parameter)."""
    return VIE.signal(_con().cursor())


@app.get("/api/carte/formations")
def carte_formations(diplome: str, mention: str | None = None):
    """Sprint "Carte": the neutral layer of a type of diploma (and mention); no profile, no position."""
    res = CA.public(CA.formations(_con().cursor(), diplome, mention or None))
    if res is None:
        raise HTTPException(404, "type de diplôme inconnu")
    return {**res, "formations": ADM.mark(_con().cursor(), res["formations"], session=res["session"],
                                          only=lambda f: f.get("stats") is not False)}   # apprenticeship offers: no SIES figure


@app.get("/api/carte/couche")
def carte_couche(request: Request, partie: str = Query("base", pattern="^(base|details)$")):
    """Sprint Q3: the whole neutral layer of the map in one compact answer (carte.couche), built and compressed once per
    warehouse: "base" (the list, the map, the filters) then "details" (the cards); base + details = the same formations and
    values as /api/carte/formations for every type of diploma (red team VT1)."""
    con = _con().cursor()
    # audit 8, eighth pass (owner's decision 4): the answers this warehouse's build stored, when they are its own (same stamp)
    st = PC.stored(con, f"carte_couche_{partie}")
    return _body(request, con, st if st is not None else CA.couche(con, ADM.mark, partie))


def _body(request: Request, con, c: dict) -> Response:
    """An answer built and compressed once per warehouse ({"json", "gzip", "etag"}): a matching If-None-Match is a 304;
    sprint Vitesse: the brotli body stored at build for exactly these JSON bytes (precomp) goes to a browser that accepts
    it, with its own ETag; else gzip, else plain JSON. Every variant decodes to the same bytes."""
    if not PC.accepts_br(request):
        br = None
    elif "br" in c:                                  # a body stored with its warehouse (decision 4): its own brotli, if any
        br = c["br"]
    else:
        br = PC.lookup(con, c["json"])
    etag = c["etag"][:-1] + '-br"' if br is not None else c["etag"]
    if request.headers.get("if-none-match") in (etag, c["etag"]):
        return Response(status_code=304, headers={"ETag": etag, "Vary": "Accept-Encoding"})
    headers = {"ETag": etag, "Vary": "Accept-Encoding"}
    if br is not None:
        headers["Content-Encoding"] = "br"
        return Response(br, media_type="application/json", headers=headers)
    if "gzip" in (request.headers.get("accept-encoding") or "").lower():
        headers["Content-Encoding"] = "gzip"
        return Response(c["gzip"], media_type="application/json", headers=headers)
    if c["json"] is None:                            # a stored body: the plain JSON is its gzip, decompressed (rare client)
        import gzip as _gz
        return Response(_gz.decompress(c["gzip"]), media_type="application/json", headers=headers)
    return Response(c["json"], media_type="application/json", headers=headers)


_RECO: dict = {}


def _reco_body(con) -> dict:
    """/api/reconnaissance as bytes, built and compressed once per warehouse (no parameter: the same for every visitor)."""
    import gzip
    import hashlib
    def build():
        raw = PC.json_bytes(PC.reconnaissance_payload(con), sort_keys=True)
        return {"json": raw, "gzip": gzip.compress(raw, 6, mtime=0), "etag": '"' + hashlib.sha256(raw).hexdigest()[:20] + '"'}
    return CA.once(_RECO, CA._fingerprint(con), build)        # one request builds it (sprint 3 load test)


# ---- sprint A2 « Tenir le pic »: the zones of the map are the site's heaviest answer (about 2 s and 180 MB for each request
# the CDN does not hold, measured on 2026-12-05) and depend on a coarse profile only. Before: any unknown parameter, any
# spelling of a specialty, any made-up diploma made an address the CDN had never seen and a full computation, with no bound on
# how many ran at once. Now: unknown or repeated parameters and unknown specialties are refused before any work (422, never
# cached); a type or mention no formation carries gets the empty answer at once; each coarse profile is computed once per
# warehouse and kept as bytes (garde.Memo, 24 MB at most); two computations at a time, the others wait their turn at most
# ZONES_WAIT seconds and are then told to retry (503, Retry-After, never cached). An answer read for an AVERAGE is personal:
# bounded the same way, never kept.
ZONES_BYTES, ZONES_PARALLEL, ZONES_WAIT = 24_000_000, 2, 8.0
ZONES_QUEUE = 8                  # requests waiting at once; one more is refused at once (each holds a worker thread, 40 in all)
ZONES_MEMO = GD.Memo(ZONES_BYTES, ZONES_PARALLEL, ZONES_WAIT, ZONES_QUEUE)
# /api/carte/chiffres reads the same rows for 40 codes at most (1 to 2 s, any set of codes a new address): bounded apart, so
# the cards' figures never take the zones' turns (red team of A2: 40 such requests held every route 11 s). Asked with POST since
# audit 10, so no shared cache answers any more: each formation's figures are kept here instead (`_chiffres_body`), 18 MB.
CHIFFRES_PARALLEL, CHIFFRES_WAIT, CHIFFRES_QUEUE = 3, 4.0, 6
CHIFFRES_GARDE = GD.Memo(18_000_000, CHIFFRES_PARALLEL, CHIFFRES_WAIT, CHIFFRES_QUEUE)
# Audit 10, PR 13 (sécurité 6): « Compléter ma liste » (up to 3 s) and « Où je me situe » (6 MB) ran without a bound. Answers of one
# student's list or average: bounded, never kept. With the zones', the figures' and the comparator's queues, at most 26 of the
# server's 40 threads can wait.
# Two at once (review of PR 13, measured on one processor): « Compléter » costs 2 s of it alone, so six at once took 21 s each, after
# the page had given up (15 s, API_WAIT_MS), for the same number of answers a minute. Keep wait + at once x cost under those 15 s.
LISTE_PARALLEL, LISTE_WAIT, LISTE_QUEUE = 2, 8.0, 6
LISTE_GARDE = GD.Memo(1, LISTE_PARALLEL, LISTE_WAIT, LISTE_QUEUE)
# Audit 11: « Mes vœux » and « Plan B » (0.1 to 0.2 s each) had no bound: 30 at once on one processor went over DuckDB's memory (up to
# 15 in 30 answered 500). One bound for both, never kept; whoever is refused is served by the page's own second request. With the
# other queues, at most 31 of the server's 40 threads can wait.
VOEUX_PARALLEL, VOEUX_WAIT, VOEUX_QUEUE = 12, 8.0, 5
VOEUX_GARDE = GD.Memo(1, VOEUX_PARALLEL, VOEUX_WAIT, VOEUX_QUEUE)
OCCUPE = "Le site est très demandé en ce moment. Réessayez dans quelques secondes."


def _json_bytes(d) -> bytes:
    """The bytes FastAPI's own JSON answer would send for `d` (same separators, no ASCII escape, NaN refused)."""
    return json.dumps(d, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")


def _direct(d) -> Response:
    """A large answer made of plain values, sent without FastAPI's own walk through every field: on « Mon parcours » (2 MB) that
    walk took half of the route's time. Same bytes; a value JSON does not know goes through the walk, as before."""
    try:
        body = _json_bytes(d)
    except TypeError:
        body = _json_bytes(jsonable_encoder(d))
    return Response(body, media_type="application/json")


def _occupe() -> JSONResponse:
    return JSONResponse({"detail": OCCUPE}, status_code=503, headers={"Retry-After": "5"})


@app.get("/api/carte/zones")
def carte_zones(diplome: str = Query(..., min_length=1, max_length=200),
                mention_bac: str = Query(..., alias="mention_bac", pattern="^(sm|rattrapage|sansmention|ab|b|tb|tbf)$"),
                mention: str | None = Query(None, max_length=300), spe1: str | None = Query(None, max_length=40),
                spe2: str | None = Query(None, max_length=40),
                serie: str = Query("bg", pattern="^(bg|bt|bp)$"), moyenne: float | None = MOYENNE,
                lecture: str | None = Query(None, pattern="^(true|false|colonnes|prete)$"), voie: str | None = Query(None, max_length=120)):
    """Sprint "Carte": the zones of "Mon parcours" for these formations (journey.stage2 on their own types).
    R6 `lecture`: each zone with its reading ingredients, so the page reads it with the average it keeps
    (`colonnes`: the compact form the page asks, CA.colonnes; `true`: the plain one, for scripts; `prete`: the compact form is built
    and kept, and nothing is sent: the page asks it while the list downloads)."""
    prete = lecture == "prete"
    lecture = None if lecture == "false" else "colonnes" if prete else lecture
    _journey_ready()
    dkey = None
    if serie == "bg":
        if not spe1 or not spe2 or spe1 == spe2:
            raise HTTPException(422, "deux spécialités différentes sont requises")
        dkey = _dkey(spe1, spe2)
    # R5: "sm" was the map's old code for "sans mention", never accepted by stage 2 (the map showed no zone for it)
    band, moy = _mention("sansmention" if mention_bac == "sm" else mention_bac, moyenne)
    con = _con()
    vk = VO.valid(con.cursor(), serie, voie)              # audit 8 lot B: bac techno / pro zones read the student's own row
    key = CA.zone_key(con.cursor(), diplome, mention or None)
    if key is None:                  # no formation of this type (and mention): the empty answer, nothing computed or kept
        return CA.colonnes(CA.zones_vide(True)) if lecture == "colonnes" else CA.zones_vide(bool(lecture))

    def build() -> bytes:
        d = CA.zones(con.cursor(), key[0], key[1], dkey, band, serie, moy, lecture=bool(lecture), voie=vk)
        return _json_bytes(CA.colonnes(d) if lecture == "colonnes" else d)

    try:
        if moy is None and serie == "bg" and lecture == "colonnes" and vk is None \
                and (pret := CA.zones_pretes(con.cursor(), key, dkey, band)) is not None:
            return Response(b"{}" if prete else pret, media_type="application/json")   # joined from the build's pieces: no turn taken
        if moy is not None:
            body = ZONES_MEMO.run(build)
        else:
            body = ZONES_MEMO.get((CA._fingerprint(con.cursor()), _DUCK["epoch"]), (*key, dkey, band, serie, lecture, vk), build)
    except GD.Occupe:                                     # no turn in time: ask again
        return _occupe()
    except duckdb.OutOfMemoryException:                   # DuckDB's own limit reached: ask again, and say it in the logs
        logging.getLogger("suptracker").error("zones: DuckDB memory limit %s reached", DUCK_MEMORY)
        return _occupe()
    return Response(b"{}" if prete else body, media_type="application/json")


def _chiffres_body(cods: list[str], serie: str, dkey: str | None, band: str | None) -> bytes:
    """Audit 10, PR 13 (ingénierie 4): the figures of 40 cards took 1.5 s, and each set of codes was a new answer. They are kept PER
    formation (figure, reading ingredients) for one coarse profile, as the comparator's columns: a request computes the missing ones only,
    in one turn, and takes none when all are known. A code of no formation is never kept: made-up codes would fill the memory."""
    con, stamp = _con(), (CA._fingerprint(_con().cursor()), _DUCK["epoch"])

    def lus() -> dict:
        return {c: CHIFFRES_GARDE.peek(stamp, (c, serie, dkey, band)) for c in cods}

    def calcule() -> dict:
        got = lus()                                   # another request may have read them while this one waited its turn
        if manque := [c for c in cods if got[c] is None]:
            d = CA.chiffres(con.cursor(), manque, serie, dkey, band)
            lec = d.get("lectures") or {}
            for c in manque:
                got[c] = b"\0".join(_json_bytes(x[c]) if c in x else b"" for x in (d["chiffres"], lec))
                if got[c] != b"\0":
                    CHIFFRES_GARDE.keep(stamp, (c, serie, dkey, band), got[c])
        return got

    got = lus()
    if any(v is None for v in got.values()):
        got = CHIFFRES_GARDE.run(calcule)

    def bloc(i: int) -> bytes:
        return b"{" + b",".join(b'"%s":%s' % (c.encode(), p) for c in cods if (p := got[c].split(b"\0")[i])) + b"}"
    tete = _json_bytes({"session": CSV._latest(con.cursor()), "serie": serie, "doublette": dkey})[:-1]
    return tete + b',"chiffres":' + bloc(0) + (b',"lectures":' + bloc(1) if band else b"") + b"}"


@app.get("/api/carte/chiffres")
def carte_chiffres(codes: str = Query(..., max_length=600), serie: str = Query("bg", pattern="^(bg|bt|bp)$"),
                   spe1: str | None = None, spe2: str | None = None,
                   mention_bac: str | None = Query(None, pattern="^(sansmention|ab|b|tb|tbf)$")):
    """R9: for one page of the map's list (at most 40 codes), the figure for the student's doublette or line, exactly as
    Mes vœux shows it; bac techno / pro: the report's lines, the page picks its own. A coarse profile only (no average, no
    académie, no route key: the cards read only `lec` from the ingredients, which the route key does not change), like
    /api/carte/zones."""
    _journey_ready()
    dkey = None
    if serie == "bg":
        if not spe1 or not spe2 or spe1 == spe2:
            raise HTTPException(422, "deux spécialités différentes sont requises")
        dkey = _dkey(spe1, spe2)
    try:
        # sprint FV: with the mention band, also the cards' reading ingredients for these codes (no average: a coarse profile)
        cods = CA.chiffres_codes(codes.split(","))        # refused before any turn is taken
        return Response(_chiffres_body(cods, serie, dkey, mention_bac), media_type="application/json")
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    except GD.Occupe:
        return _occupe()
    except duckdb.OutOfMemoryException:
        logging.getLogger("suptracker").error("chiffres: DuckDB memory limit %s reached", DUCK_MEMORY)
        return _occupe()


@app.get("/api/comprendre")
def comprendre():
    """How far the lists were called and when the offers came, per type of diploma (latest campaign, published counts)."""
    return AP.by_type(_con().cursor())


@app.get("/api/observatoire")
def observatoire():
    """Observatoire (owner, 2026-11-19): trends per type of diploma, demand per académie, same-académie admits (no parameter)."""
    return OBS.build(_con().cursor())


@app.get("/api/selectivite")
def selectivite(diplome: str, mention: str | None = None):
    """The "vraie sélectivité" matrix of a type of diploma (and mention): access rate x share of admits with "Bien" or better."""
    res = SEL.points(_con().cursor(), diplome, mention or None)
    if res is None:
        raise HTTPException(404, "type de diplôme inconnu")
    return res


@app.get("/api/journey/vocab")
def journey_vocab():
    _journey_ready()
    nat = rows("""SELECT doublette_key, sum(candidats) AS candidates, sum(acceptations) AS accepted
                  FROM mart.spe_filiere WHERE type_key = ? GROUP BY 1 ORDER BY 3 DESC""", [J.NATIONAL_TYPE])
    acads = [r["acad_mies"] for r in rows("""SELECT DISTINCT acad_mies FROM core.formation_year
               WHERE session = (SELECT max(session) FROM core.formation_year) AND acad_mies IS NOT NULL ORDER BY 1""")]
    return {"specialties": [{"code": k, "label": v, "short": J.SPECIALTY_SHORT[k]} for k, v in J.SPECIALTIES.items()],
            # R5: the six bands the student picks (rattrapage = the bottom of "sans mention"), with their marks
            "mentions": [{"code": "rattrapage", "label": "Bac au rattrapage (8 à 10)", "min": 8, "max": 10}]
                        + [{"code": m, "label": J.MENTION_LABEL[m], "min": J.BANDS[m][0] if m != "sansmention" else 10,
                            "max": J.BANDS[m][1]} for m in J.MENTIONS],
            "bandes": {m: {"min": lo, "max": hi, "centre": mid} for m, (lo, hi, mid) in J.BANDS.items()},
            "sigma": J.BAND_SIGMA,
            "series": [{"code": k, "label": v} for k, v in J.SERIES_LABEL.items()],
            "academies": acads, "doublettes": nat, "zone_rules": J.ZONE_RULES, "gate_rules": J.GATE_RULES,
            "voies": VO.choices(_con().cursor())}      # sprint 20: techno series + specialties, bac pro specialties the reports detail


@app.get("/api/journey/stage1")
def journey_stage1(spe1: str | None = None, spe2: str | None = None,
                   serie: str = Query("bg", pattern="^(bg|bt|bp)$")):
    _journey_ready()
    if serie != "bg":                    # B4: no specialties for bac technologique / professionnel
        return _sante(J.stage1_series(_con().cursor(), serie))
    if not spe1 or not spe2:
        raise HTTPException(422, "Choisir deux enseignements de spécialité distincts")
    res = J.stage1(_con().cursor(), _dkey(spe1, spe2))
    if not res["national"] or not res["national"]["candidates"]:
        raise HTTPException(404, f"Paire de spécialités absente des données SIES {config.years_span()}")
    return _sante(res)


def _sante_completer(res: dict) -> dict:
    """« Compléter ma liste »: a PASS or L.AS group finds nothing because it left the map, not because it was too selective."""
    if any(g.get("fili") in LPSP.SANTE_FILI for g in res["filieres"]) and LPSP.sante_remplacee(_con().cursor()):
        res["filieres"] = [{**g, "lps": True} if g.get("fili") in LPSP.SANTE_FILI else g for g in res["filieres"]]
    return res


def _sante(res: dict) -> dict:
    """Owner, 2026-12-27: « Où je me situe » sent students to 287 PASS and 513 L.AS that Parcoursup no longer lists: the rows the
    Licence Portail Santé replaces are named, and the page prints the owner's sentence in place of their button."""
    return {**res, "lps": list(LPSP.SANTE_TYPES) if LPSP.sante_remplacee(_con().cursor()) else []}


@app.get("/api/journey/stage2")
def journey_stage2(type: str, mention: str | None = Query(None, pattern=MENTION_PATTERN),
                   spe1: str | None = None, spe2: str | None = None,
                   serie: str = Query("bg", pattern="^(bg|bt|bp)$"),
                   academie: str | None = None, sex: str | None = Query(None, pattern="^[FM]$"),
                   moyenne: float | None = MOYENNE, voie: str | None = Query(None, max_length=120)):
    _journey_ready()
    if serie == "bg" and (not spe1 or not spe2):
        raise HTTPException(422, "Choisir deux enseignements de spécialité distincts")
    dkey = _dkey(spe1, spe2) if serie == "bg" else None
    given, acad = moyenne, _academie(academie)
    mention, moyenne = _mention(mention, moyenne, default=None)
    try:
        return LISTE_GARDE.run(lambda: _stage2(dkey, mention, type, acad, sex, serie, moyenne, voie, given))
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except GD.Occupe:
        return _occupe()


@lru_cache(maxsize=1)
def _academies(db: str) -> frozenset:
    return frozenset(r["acad_mies"] for r in rows("SELECT DISTINCT acad_mies FROM core.formation_year WHERE acad_mies IS NOT NULL"))


def _academie(nom: str | None) -> str | None:
    """Audit 14: an académie the ministry's files never named is refused (422). Each invented value was a new answer to compute, kept apart by
    the edge cache; the names of all campaigns count (« Besançon » and « Besancon »), and none is « no académie »."""
    if not nom:
        return None
    if nom not in _academies(str(_db_path())):
        raise HTTPException(422, "académie inconnue")
    return nom


def _stage2(dkey, mention, type, academie, sex, serie, moyenne, voie, given) -> Response:
    res = J.stage2(_con().cursor(), dkey, mention, type, academie, sex, serie=serie, moyenne=moyenne,
                   voie=VO.valid(_con().cursor(), serie, voie))        # audit 8 lot B: the zone reads the student's own row
    # owner, 2026-12-22 (carte_suivie): the formations off the newest Parcoursup map leave the list (their page stays reachable)
    gone = set(CSV.retirees(_con().cursor()))
    if gone and isinstance(res.get("formations"), list):
        res["formations"] = [f for f in res["formations"] if f.get("cod_aff_form") not in gone]
    res["calibration"] = CAL.summary(_con().cursor())
    if not (res["calibration"] or {}).get("passee"):       # ranges for a campaign already over are neither read nor sent (J.public_stage2)
        CAL.attach(_con().cursor(), res, mention, continuous=moyenne is not None)
    res["moyenne"] = given                       # R5 (review): the student's own average, never the rattrapage's implicit 10
    return _direct(J.public_stage2(res))


LYCEE_FIELDS = ("uai", "nom", "commune", "academie", "academie_ips", "type", "secteur", "ips_etab", "ips_gt",
                "ips_national", "ips_academique", "rentree")
IVAL_FIELDS = ("session", "presents_total", "taux_reu_total", "va_reu_total", "taux_men_total", "va_men_total",
               "taux_acces_2nde", "va_acces_2nde")


@app.get("/api/lycees")
def lycees():
    """Sprint 4: every lycée with its context (IPS, IVAL), sent whole so the student's choice of
    lycée never reaches the server: the page searches and reads it locally. No parameter on purpose."""
    try:
        rows = _con().cursor().execute(f"SELECT {', '.join(LYCEE_FIELDS)} FROM ref.lycee ORDER BY uai").fetchall()
        ival = _con().cursor().execute(f"SELECT uai, {', '.join(IVAL_FIELDS)} FROM ref.lycee_ival ORDER BY uai, session DESC").fetchall()
    except duckdb.OutOfMemoryException:
        raise
    except duckdb.Error:   # warehouse built before sprint 4
        rows, ival = [], []
    by = {}
    for r in ival:
        v = dict(zip(IVAL_FIELDS, r[1:]))
        # same fixed rules as every other figure (evidence.grade): headcount, session age, official id (UAI)
        g, _ = EV.grade(v["taux_reu_total"], v["presents_total"], v["session"], "identifiant")
        by.setdefault(r[0], []).append([*r[1:], g])
    body = {"fields": LYCEE_FIELDS, "rows": [list(r) for r in rows], "ival_fields": (*IVAL_FIELDS, "fiabilite"), "ival": by}
    return JSONResponse(body, headers={"Cache-Control": "public, max-age=86400"})


@app.get("/api/planb")
def planb_prive(cod: str = Query(..., max_length=9), mention: str | None = Query(None, pattern=MENTION_PATTERN),
                serie: str = Query("bg", pattern="^(bg|bt|bp)$"), spe1: str | None = None, spe2: str | None = None,
                academie: str | None = Query(None, max_length=80), include_paid: bool = False, moyenne: float | None = MOYENNE,
                pool: bool = False, voie: str | None = Query(None, max_length=120)):
    """Audit 8 fifth pass (owner, lot G; privacy page: « jamais une formation de votre liste dans une adresse »): the page asks
    Plan B with POST (PRIVE_ROUTES), the code in the body beside the profile. Same answer as /api/planb/<code>."""
    return planb(cod, mention=mention, serie=serie, spe1=spe1, spe2=spe2, academie=academie, include_paid=include_paid,
                 moyenne=moyenne, pool=pool, voie=voie)


@app.get("/api/planb/{cod}")
def planb(cod: str, mention: str | None = Query(None, pattern=MENTION_PATTERN),
          serie: str = Query("bg", pattern="^(bg|bt|bp)$"), spe1: str | None = None, spe2: str | None = None,
          academie: str | None = Query(None, max_length=80), include_paid: bool = False, moyenne: float | None = MOYENNE,
          pool: bool = False, voie: str | None = Query(None, max_length=120)):
    """Plan B: the same programme elsewhere, more accessible for the student's profile.
    R6 `pool`: the candidates with their reading ingredients, for the page that keeps the average (planb.plan_b)."""
    _journey_ready()
    if not cod.isdigit() or len(cod) > 9:
        raise HTTPException(422, "code formation invalide")
    academie = _academie(academie)
    cod = CSV.principal(_con().cursor(), cod)
    if serie == "bg" and (not spe1 or not spe2):
        raise HTTPException(422, "Choisir deux enseignements de spécialité distincts")
    dkey = _dkey(spe1, spe2) if serie == "bg" else None
    try:
        band, moy = _mention(mention, moyenne)
        return {**VOEUX_GARDE.run(TB.reponse_unique(lambda: PB.plan_b(_con().cursor(), cod, serie=serie, dkey=dkey, mention=band, academie=academie,
                                                    include_paid=include_paid, moyenne=moy, pool=pool,
                                                    voie=VO.valid(_con().cursor(), serie, voie)))),
                "moyenne": moyenne}   # R5 (review): the average given
    except GD.Occupe:
        return _occupe()
    except LookupError as exc:
        if NV.vue(_con().cursor(), cod):           # audit 10, PR 2: nothing to compare yet: an answer, never an error
            return {"status": "non_disponible", "reason": "cette formation n'a pas de chiffres du ministère, sans zone à comparer", "target": None, "moyenne": moyenne}
        raise HTTPException(404, str(exc)) from None


@app.get("/api/projet/liste")
def projet_liste(ids: str = Query("", max_length=299)):
    """Sprint A4 (owner, 2026-12-05): the « projets de formation motivés » page asks its whole list at once, with POST (the
    codes in the body, PRIVE_ROUTES), never one public address per vœu. Same answers as /api/projet/<code>; an unknown or
    invalid code = null at its place (the page says « fiche indisponible »)."""
    cods = [c.strip() for c in ids.split(",") if c.strip()][:VX.MAX_VOEUX]  # in the page's order (one answer per code)
    out = []
    for c in cods:
        ok = c.isascii() and c.isdigit() and len(c) <= 9
        out.append(PRJ.for_formation(_con().cursor(), CSV.principal(_con().cursor(), c)) if ok else None)
    return {"formations": out}


@app.get("/api/projet/{cod}")
def projet(cod: str):
    """Sprint 1 (owner, 2026-11-20): what one vœu's fiche publishes for the « projet de formation motivé » (projet.py).
    The same answer for everyone (one code, no profile, no audience event): the draft never leaves the browser."""
    if not (cod.isascii() and cod.isdigit() and len(cod) <= 9):
        raise HTTPException(422, "code de formation invalide")
    cod = CSV.principal(_con().cursor(), cod)
    d = PRJ.for_formation(_con().cursor(), cod)
    if d is None:
        raise HTTPException(404, f"formation {cod} introuvable")
    return d


@app.get("/api/voeux")
def voeux(ids: str = Query("", max_length=299), mention: str | None = Query(None, pattern=MENTION_PATTERN),
          serie: str = Query("bg", pattern="^(bg|bt|bp)$"), spe1: str | None = None, spe2: str | None = None,
          academie: str | None = Query(None, max_length=80), voie: str | None = Query(None, max_length=120),
          moyenne: float | None = MOYENNE):
    """Sprint 11, "Mes vœux": the student's list read for the current profile. No analytics event: the list
    of formations a student considers is never counted or stored here."""
    _journey_ready()
    if serie == "bg" and (not spe1 or not spe2):
        raise HTTPException(422, "Choisir deux enseignements de spécialité distincts")
    dkey = _dkey(spe1, spe2) if serie == "bg" else None
    try:
        band, moy = _mention(mention, moyenne)
        res = VOEUX_GARDE.run(TB.reponse_unique(lambda: VX.evaluate(_con().cursor(), ids.split(","), serie=serie, dkey=dkey, mention=band,
                                                  academie=academie or None, voie=VO.valid(_con().cursor(), serie, voie), moyenne=moy)))
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    except GD.Occupe:
        return _occupe()
    marked = _with_groups(ADM.mark(_con().cursor(), res["voeux"], session=res["session"], only=lambda v: v["status"] == "ok"))
    return {**res, "moyenne": moyenne,                  # R5 (review): the average given, never the rattrapage's implicit 10
            "voeux": marked, "n_voeux": MU.compte(marked)}


def _with_groups(voeux: list[dict]) -> list[dict]:
    """Audit PR 8: each row carries the vœu multiple its fiche names (multiples.py), in NEW dicts, so the page counts the list
    in Parcoursup vœux (`vxCompte`) in its headings, like the « Avant de confirmer » card."""
    codes = [v["cod_aff_form"] for v in voeux]
    groups, para = MU.of_codes(_con().cursor(), codes), MU.paramedical(_con().cursor(), codes)
    # sprint A6 (owner, 2026-12-06): the weights the fiche's jury gives to its five fields, as published (jury.CHAMPS order;
    # None = no verified grid), read across the list by « Ce que regardent les jurys de ma liste » and the one-page list
    jw = JU.of_codes(_con().cursor(), codes)
    sante = LPSP.sante_remplacee(_con().cursor())       # owner, 2026-12-27: a list that holds a PASS or an L.AS names the LPS, once
    return [{**v, **({"lps": True} if sante and v.get("fili") in LPSP.SANTE_FILI else {}), "voeu_multiple": groups.get(v["cod_aff_form"]), "paramedical": para.get(v["cod_aff_form"]), "jury": jw.get(v["cod_aff_form"])} for v in voeux]


@app.get("/api/reorientation")
def reorientation(diplome: str, mention: str | None = None):
    """Sprint 21: every formation of a type of diploma (and mention), latest campaign, with the figures of a candidate who is
    not in terminale (estimated access, published share of other admits). No profile, no position: the page sorts by académie."""
    res = RO.listing(_con().cursor(), diplome, mention or None)
    if res is None:
        raise HTTPException(404, "type de diplôme ou mention inconnus")
    return res


@app.get("/api/calendrier")
def calendrier():
    """Sprint 22: the official Parcoursup calendar, read from the fetched PDFs (dates only where every version agrees)."""
    # audit 10, PR 11: the scholarship request's own window, as the cost card says it (aides.r_bourse, Service-public)
    b = (AID.national(_con().cursor()) or {}).get("bourse") or {}
    return {**CALR.calendar(), "bourse": {"annee": b["annee"], "demande": b["demande"], "source": b["source"], "dse": b["liens"]["dse"]}
            if b.get("demande") else None}


@app.get("/api/calendrier.ics")
def calendrier_ics(request: Request):
    """Sprint 22: the verified dates as all-day events, to add to a phone's calendar (none verified = 404: an empty
    VCALENDAR is not a valid file, review)."""
    cal = CALR.calendar()
    if not any(e["verifie"] for e in cal["evenements"]):
        raise HTTPException(404, "Les dates officielles n'ont pas pu être lues : vérifiez-les sur parcoursup.gouv.fr")
    return Response(CALR.ics(cal, _base(request)), media_type="text/calendar; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="parcoursup-{CALR.CAMPAGNE}.ics"'})


@app.get("/api/apres-juin")
def apres_juin():
    """PR 19 (owner, 2026-11-28): « Après le 1er juin »: the official calendar's admission dates and sentences, the official
    meaning of the answers (service-public, read by a fixed rule) and the measured repeat of complementary-phase admits.
    No parameter: shared cache."""
    return AJ.page(_con().cursor())


@app.get("/api/apres-juin/voeux")
def apres_juin_voeux(ids: str = Query("", max_length=299)):
    """PR 19: the names of the list's vœux and whether their own page shows how far their list was called. The list's codes
    only: never shared-cached, no analytics event (like /api/voeux)."""
    try:
        cods = [] if not ids else VX.clean_ids(ids.split(","))
    except ValueError as exc:                     # an invalid or oversized list: a 422, never a 500
        raise HTTPException(422, str(exc)) from exc
    return AJ.voeux(_con().cursor(), CSV.principaux(_con().cursor(), cods))


@app.get("/api/liste/verifier")
def liste_verifier(ids: str = Query("", max_length=299)):
    """Sprint 5 (owner, 2026-11-21): what SupCompass can check on the list before the Parcoursup deadlines (liste.py): is each
    vœu in the latest map of formations, does its label name a common entrance exam, is it an apprenticeship formation. The
    list's codes only: never shared-cached, no analytics event (like /api/voeux)."""
    try:
        cods = VX.clean_ids(ids.split(","))
    except ValueError as exc:                     # an invalid or oversized list: a 422, never a 500
        raise HTTPException(422, str(exc)) from exc
    return LST.verifier(_con().cursor(), CSV.principaux(_con().cursor(), cods))


@app.get("/api/apprentissage/voeux")
def apprentissage_voeux(ids: str = Query("", max_length=200)):
    """PR 18 (owner, 2026-11-28): « Mes vœux en apprentissage », the student's SEPARATE list of apprenticeship offers of the
    latest map (apprentissage.voeux): no zone, no rate, the offer's Parcoursup page, the official contract sentences and
    minimum-pay table. The list's codes only: never shared-cached, no analytics event (like /api/voeux)."""
    try:
        cods = VX.clean_ids(ids.split(",")) if ids else []
        if len(cods) > APP.MAX_IDS:
            raise ValueError(f"{APP.MAX_IDS} vœux en apprentissage au maximum")
    except ValueError as exc:                     # an invalid or oversized list: a 422, never a 500
        raise HTTPException(422, str(exc)) from exc
    return APP.voeux(_con().cursor(), cods)


# PR 16 (owner, 2026-11-27): « Portes ouvertes et webinaires » of the student's list (codes only, no-store, no event) and of
# the whole season (« près de chez moi »: no parameter, shared-cached; the town and the distance stay in the browser)
def _jpo_codes(ids: str) -> list[str]:
    try:
        return CSV.principaux(_con().cursor(), VX.clean_ids(ids.split(",")))
    except ValueError as exc:                     # an invalid or oversized list: a 422, never a 500
        raise HTTPException(422, str(exc)) from exc


@app.get("/api/jpo/liste")
def jpo_liste(ids: str = Query("", max_length=299)):
    """The open days and webinars of the list's formations and of their concours (jpo.for_list: the formation page's rules)."""
    return JPO.for_list(_con().cursor(), _jpo_codes(ids))


@app.get("/api/jpo/liste.ics")
def jpo_liste_ics(ids: str = Query("", max_length=299)):
    """The same coming dates as an .ics file (all-day events, each with its source and « à vérifier »)."""
    lst = JPO.for_list(_con().cursor(), _jpo_codes(ids))
    return Response(JPO.ics_list(lst), media_type="text/calendar; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="portes-ouvertes-ma-liste.ics"'})


_JPO_AGENDA: dict = {}
JPO_EMPTY = {"aujourdhui": None, "saison": None, "n_formations": 0, "n_avec_date": 0, "evenements": [], "formations": {}, "concours": {}}


def _bytes_body(store: dict, con, make) -> dict:
    """A parameter-less answer as bytes ({"json", "gzip", "etag"}), built once per warehouse; _body then sends the brotli body
    the build stored for exactly these bytes (precomp.bodies), else gzip (audit 8 eleventh pass, lot Y)."""
    import gzip
    import hashlib

    def build():
        raw = PC.json_bytes(make(), sort_keys=True)
        return {"json": raw, "gzip": gzip.compress(raw, 6, mtime=0), "etag": '"' + hashlib.sha256(raw).hexdigest()[:20] + '"'}
    return CA.once(store, CA._fingerprint(con), build)


@app.get("/api/jpo/agenda")
def jpo_agenda(request: Request):
    """Every open day of the season (built at build, jpo.agenda), read once per warehouse; empty before the first build."""
    con = _con().cursor()
    return _body(request, con, _bytes_body(_JPO_AGENDA, con, lambda: PC.jpo_agenda_payload(con) or JPO_EMPTY))


@app.get("/api/reorientation/voeux")
def reorientation_voeux(ids: str = Query("", max_length=299)):
    """Sprint 21: the student's list read for a candidate outside terminale (no zone, no Plan B). No analytics event."""
    try:
        cods = VX.clean_ids(ids.split(","))
    except ValueError as exc:                     # an invalid or oversized list: a 422, never a 500 (red team E3)
        raise HTTPException(422, str(exc)) from exc
    cods = CSV.principaux(_con().cursor(), cods)
    blocks = RO.for_codes(_con().cursor(), cods)
    # audit 8 seventh pass (Léa): a shared list without a profile showed two Lyon 2 licences under one name: the parcours too
    meta = {r["cod_aff_form"]: r for r in rows("""SELECT cod_aff_form, g_ea_lib_vx AS etablissement, lib_for_voe_ins AS formation,
        fil_lib_voe_acc AS filiere, lib_comp_voe_ins AS complement, ville_etab AS ville, acad_mies AS academie, contrat_etab, fili,
        form_lib_voe_acc, detail_forma FROM core.formation_year WHERE session = (SELECT max(session) FROM core.formation_year)
        AND list_contains(?, cod_aff_form)""", [cods])} if cods else {}
    for r in meta.values():                       # PR T5: Plan B's paid rule, the one badge of every list
        r["paid"] = PB.paid({"contrat_etab": r.pop("contrat_etab")})
        # audit 8 eighth pass (Léa): the full SIES label printed « Université … – Université … - Licence - … (code …) » and two Lyon 2
        # licences read alike: the complement cleaned by Plan B's one rule (complement_of), as /api/voeux serves it
        r["complement"] = PB.complement_of({"lib_comp_voe_ins": r.get("complement"), "g_ea_lib_vx": r.get("etablissement"),
                                            "fili": r.get("fili"), "fil_lib_voe_acc": r.get("filiere"),
                                            "form_lib_voe_acc": r.pop("form_lib_voe_acc"), "detail_forma": r.pop("detail_forma")})
    session = rows("SELECT max(session) AS s FROM core.formation_year")[0]["s"]
    voeux = _with_groups([{"cod_aff_form": c, "status": "ok", **meta[c], "reorientation": blocks.get(c)} if c in meta
                          else NV.vue(_con().cursor(), c) or {"cod_aff_form": c, "status": "absente"} for c in cods])
    VX.dater(_con().cursor(), voeux)                # audit 10, PR 4: the 2026 rate beside the official one, as on the search card
    return {"session": session, "min_candidats": RO.MIN_CANDIDATS, "voeux": voeux, "n_voeux": MU.compte(voeux)}


@app.get("/api/voeux/completer")
def voeux_completer(ids: str = Query("", max_length=299), mention: str | None = Query(None, pattern=MENTION_PATTERN),
                    serie: str = Query("bg", pattern="^(bg|bt|bp)$"), spe1: str | None = None, spe2: str | None = None,
                    academie: str | None = Query(None, max_length=80), paid: int = Query(0, ge=0, le=1),
                    voie: str | None = Query(None, max_length=120),   # audit 8 lot B: the zones read the student's own row
                    moyenne: float | None = MOYENNE, pool: bool = False, plus: bool = False):
    """"Compléter ma liste": when the list has no sure safety, safety vœux of the same filières (Plan B's rules). Same
    inputs as /api/voeux, no analytics event, never shared-cached. `plus` (audit 8 third pass): the student opened the folded
    card of a list that already has a sure safety: the suggestions are read all the same."""
    _journey_ready()
    if serie == "bg" and (not spe1 or not spe2):
        raise HTTPException(422, "Choisir deux enseignements de spécialité distincts")
    dkey = _dkey(spe1, spe2) if serie == "bg" else None
    try:
        band, moy = _mention(mention, moyenne)
        return _sante_completer(LISTE_GARDE.run(TB.reponse_unique(lambda: VX.completer(_con().cursor(), ids.split(","), serie=serie, dkey=dkey, mention=band,
                                                    academie=academie or None, include_paid=bool(paid), moyenne=moy, pool=pool,
                                                    voie=VO.valid(_con().cursor(), serie, voie), plus=plus))))
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    except GD.Occupe:
        return _occupe()


_COMMUNES: dict = {}


@app.get("/api/communes")
def communes_liste(request: Request):
    """Sprint V2: every commune and its centre, for the distance from the student's town (computed in the browser, the
    town is never sent). No parameter, shared-cached."""
    con = _con().cursor()
    return _body(request, con, _bytes_body(_COMMUNES, con, lambda: PC.communes_payload(con)))


@app.get("/api/transports")
def transports_data():
    """Owner, 2026-11-18: the official TGV fares and station positions, the median fuel prices and the fixed hypotheses of the
    car estimate. No parameter (shared-cached): the page computes the trip from the student's town, which is never sent."""
    return TR.payload(_con().cursor())


@app.get("/api/reconnaissance")
def reconnaissance_liste(request: Request):
    """Sprint V1: the State-label badge and the tuition read on the fiche, for every formation whose fiche was read, sent
    whole so the lists (search, map, Mes vœux, comparator) show them without one request per formation. No parameter.
    Sprint V2: the same answer carries the formations of strong demand (tension.compact), one request for the lists.
    Sprint Vitesse: built once per warehouse, brotli when stored at build (precomp), else gzip."""
    con = _con().cursor()
    return _body(request, con, _reco_body(con))


@app.get("/api/metiers")
def metiers():
    """Sprint 12: every Onisep job with its search labels, sent whole so the page searches it locally: what a student
    looks for never reaches the server. No parameter on purpose."""
    return MT.catalogue(_con().cursor())


@app.get("/api/interets")
def interets():
    """« Je ne sais pas quoi faire » (owner, 2026-12-11): Onisep's centres d'intérêt, the jobs carrying them and the families
    of Parcoursup diplomas those jobs' studies start from. No parameter on purpose: what a student ticks stays in the browser."""
    return IN.payload(_con().cursor())


@app.get("/api/metiers-apres")
def metiers_apres():
    """« Quels métiers après chaque parcours ? » (owner, 2026-12-28): the diplomas of Parcoursup, the jobs they lead to and the hiring
    of young people since 2019. No parameter on purpose: what a student searches stays in the browser."""
    return APRES.payload(_con().cursor())


@app.get("/api/metiers-apres/codes")
def metiers_apres_codes():
    """Which of these diplomas each formation is, sent whole: the page places the student's own vœux first without sending them."""
    return APRES.codes(_con().cursor())


@app.get("/api/metier/{met_id}")
def metier(met_id: str):
    """Sprint 12: one job, its diplomas and the Parcoursup formations preparing them (the formation card read backwards)."""
    if not MT.MET_ID.match(met_id):
        raise HTTPException(422, "identifiant de métier invalide")
    d = MT.detail(_con().cursor(), met_id)
    if d is None:
        raise HTTPException(404, "métier inconnu")
    # robustesse 2035 (owner's PRD, 2026-11-16): an estimation of the model, precomputed at build, with its sources
    d["robustesse"] = ROB.for_metier(_con().cursor(), met_id)
    return d


@app.get("/api/continuity")
def continuity():
    return {"anchor": config.LATEST_YEAR, "rows": continuity_report(_con().cursor())}


# ---------------------------------------------------------------- audience measurement
def _hdrs(request: Request) -> dict:
    """Request headers plus the socket peer, the IP fallback when no proxy header is set
    (direct uvicorn, Docker without a proxy). Always overwritten, so a client cannot forge it."""
    h = dict(request.headers)
    h[A.PEER_KEY] = request.client.host if request.client else ""
    return h


@app.post("/api/e", status_code=204)
async def event(request: Request, bg: BackgroundTasks):
    """Beacon from the front-end (see suptracker/analytics.py for what is, and is not, kept)."""
    if SEC.cross_site(request.headers, request.headers.get("x-forwarded-host") or request.headers.get("host")):
        raise HTTPException(403, "cross-site request refused")
    body = await _lu(request, A.MAX_BODY)
    if body is None:
        raise HTTPException(413, "payload too large")
    try:
        t, props = A.validate_client_event(json.loads(body or b"null"))
    except (ValueError, A.Rejected):
        await run_in_threadpool(A.record_invalid, _hdrs(request))
        raise HTTPException(422, "invalid event") from None
    bg.add_task(A.record, t, props, _hdrs(request))
    return Response(status_code=204)


def _fiche_labels(cods: list[str]) -> dict:
    try:
        rs = rows("""SELECT cod_aff_form, g_ea_lib_vx, fil_lib_voe_acc, ville_etab FROM core.formation_year
                     WHERE cod_aff_form IN (SELECT unnest(?)) QUALIFY row_number() OVER
                     (PARTITION BY cod_aff_form ORDER BY session DESC) = 1""", [cods])
    except Exception:  # noqa: BLE001 - the dashboard still works without the warehouse
        return {}
    return {r["cod_aff_form"]: {"etablissement": r["g_ea_lib_vx"], "filiere": r["fil_lib_voe_acc"],
                                "ville": r["ville_etab"]} for r in rs}


@app.get("/api/stats")
def stats(request: Request, days: int = Query(30, ge=7, le=180)):
    """Audience dashboard data. Requires `Authorization: Bearer $SUPTRACKER_STATS_TOKEN`."""
    _owner(request)
    try:
        data = A.summarize(days, labels=_fiche_labels)
    except Exception as exc:  # noqa: BLE001 - e.g. the analytics store is unreachable
        raise HTTPException(502, f"Stockage des mesures injoignable : {type(exc).__name__}") from None
    return JSONResponse(data, headers={"Cache-Control": "no-store", "X-Robots-Tag": "noindex"})


# ---------------------------------------------------------------- sprint Q1: contact form and trust pages (contact.py, legal.py)
async def _small_body(request: Request, cap: int) -> bytes:
    body = await _lu(request, cap)
    if body is None:
        raise HTTPException(413, "Message trop long.")
    return body


@app.post("/api/contact", status_code=201)
async def contact_post(request: Request):
    """A message from the contact form. Nothing about the sender is stored but what the form holds (contact.py);
    a message that could not be stored is an error (503), never a fake success. No audience event.
    Sprint Q2: a post another site makes in the visitor's browser is refused (403), and so is a body that is not JSON (415)."""
    if SEC.cross_site(request.headers, request.headers.get("x-forwarded-host") or request.headers.get("host")):
        return JSONResponse({"detail": "Envoi refusé : ce formulaire ne s'envoie que depuis SupCompass."}, status_code=403)
    if not SEC.json_body(request.headers):
        return JSONResponse({"detail": "Le formulaire envoyé est mal formé."}, status_code=415)
    body = await _small_body(request, CT.MAX_BODY)
    try:
        payload = json.loads(body or b"null")
    except ValueError:
        payload = None
    try:   # the store is reached over HTTP (Redis REST): never on the event loop (Codex)
        mid = await run_in_threadpool(CT.submit, payload, _hdrs(request))
    except CT.Invalid as e:
        return JSONResponse({"detail": str(e), "field": e.field}, status_code=422)
    except CT.Limited as e:
        return JSONResponse({"detail": str(e)}, status_code=429)
    except Exception:  # noqa: BLE001 - the store is unreachable: say the message was NOT sent
        return JSONResponse({"detail": "Message non envoyé : le service est momentanément indisponible. Réessayez plus tard."},
                            status_code=503)
    return {"ok": True, "id": mid}


# audit 11, PR 7: the owner's token opens the messages: ten wrong tries by one address in a quarter of an hour, then a wait. Counted in
# the server's memory only (the address is never written, and is forgotten after that quarter of an hour)
ESSAIS_MAX, ESSAIS_S, ESSAIS_ADRESSES = 10, 900, 1000
_ESSAIS: dict[str, list[float]] = {}
_ESSAIS_LOCK = threading.Lock()


def _owner(request: Request) -> None:
    token = os.environ.get("SUPTRACKER_STATS_TOKEN", "")
    if len(token) < 16:
        raise HTTPException(503, "Tableau de bord désactivé : définissez SUPTRACKER_STATS_TOKEN "
                                 "(au moins 16 caractères) dans les variables d'environnement.")
    qui, now = CT.cap_address(A.client_ip(_hdrs(request)) or ""), time.monotonic()   # an IPv6 home holds a whole /64: one visitor
    with _ESSAIS_LOCK:
        for k in [k for k, v in _ESSAIS.items() if now - v[-1] > ESSAIS_S]:
            del _ESSAIS[k]
        if sum(1 for t in _ESSAIS.get(qui, ()) if now - t <= ESSAIS_S) >= ESSAIS_MAX:
            raise HTTPException(429, "Trop d'essais : réessayez dans un quart d'heure.", headers={"Retry-After": str(ESSAIS_S)})
    given = request.headers.get("authorization", "")
    if not given.startswith("Bearer ") or not hmac.compare_digest(given[7:].strip().encode(), token.encode()):
        with _ESSAIS_LOCK:                                   # a request without a token guesses nothing: not counted
            if given and (qui in _ESSAIS or len(_ESSAIS) < ESSAIS_ADRESSES):
                _ESSAIS[qui] = [*_ESSAIS.get(qui, ())[-ESSAIS_MAX:], now]
        raise HTTPException(401, "Jeton invalide")


@app.get("/api/contact/messages")
def contact_messages(request: Request):
    """The messages received (owner only, stats token)."""
    _owner(request)
    try:
        msgs = CT.messages()
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(502, f"Stockage des messages injoignable : {type(exc).__name__}") from None
    return JSONResponse({"messages": msgs, "retention_days": CT.RETENTION_DAYS, "store": CT.store().kind},
                        headers={"Cache-Control": "no-store", "X-Robots-Tag": "noindex"})


@app.delete("/api/contact/messages/{mid}")
def contact_delete(mid: str, request: Request):
    _owner(request)
    try:
        ok = CT.remove(mid)
    except CT.Invalid:
        raise HTTPException(422, "identifiant de message invalide") from None
    if not ok:
        raise HTTPException(404, "message introuvable")
    return {"ok": True}


@app.get("/api/page/{slug}")
def legal_page(slug: str):
    p = LG.page(slug)
    if p is None:
        raise HTTPException(404, "page inconnue")
    return p


# audit 8 ninth pass (lot W, speed): the front-end files in brotli when the deploy wrote a copy (scripts/assets_br.py) AND
# its digest still names the file (a stale copy is never sent); else the file itself (gzip by the middleware). Declared
# before the mount, so these three paths answer here; every other static path stays with StaticFiles.
_ASSET_TYPES = {"app.js": "text/javascript; charset=utf-8", "stats.js": "text/javascript; charset=utf-8",
                "style.css": "text/css; charset=utf-8"}


@lru_cache(maxsize=8)
def _asset_br(name: str):
    import hashlib
    try:
        raw = (STATIC / name).read_bytes()
        sha = hashlib.sha256(raw).hexdigest()
        if (STATIC / f"{name}.br.sha256").read_text().strip() != sha:
            return None
        return (STATIC / f"{name}.br").read_bytes(), sha
    except OSError:
        return None


def static_asset(name: str, request: Request):
    hit = _asset_br(name) if PC.accepts_br(request) else None
    if hit is not None:
        body, sha = hit
        return Response(body, media_type=_ASSET_TYPES[name],
                        headers={"Content-Encoding": "br", "Vary": "Accept-Encoding", "ETag": f'"{sha[:20]}-br"'})
    return FileResponse(STATIC / name, media_type=_ASSET_TYPES[name])


def _asset_route(name: str):
    def serve(request: Request):
        return static_asset(name, request)
    return serve


for _name in _ASSET_TYPES:
    app.add_api_route(f"/static/{_name}", _asset_route(_name), methods=["GET"], include_in_schema=False)

app.mount("/static", StaticFiles(directory=STATIC), name="static")


FEATURES = ["search", "analytics", "offer_timing", "offer_options", "bg_mention_bounds", "series_journey", "plan_b", "plan_b_parcours", "licence_success", "glossary", "reliability", "lycee_profile", "repere", "but_success", "master_success", "passerelles", "insertion", "prevision", "cereq", "metiers", "voeux", "metier_formations", "referentiel_metiers", "emploi_2030", "bmo_2026", "ia_exposition", "licence_master", "seo_pages", "doublettes", "rapports_publics", "carte", "comprendre_appel", "selectivite", "profil_visible", "formations_semblables", "voeux_completer", "admis_neobac", "voie_rapport", "reorientation", "calendrier", "accompagner", "premiere", "liste_partagee", "mon_profil", "navigation_parcours", "taux_profil", "filtres_avances", "cartes_resultats", "moyenne_continue", "moyenne_locale", "construire_ma_liste", "accessibilite", "carte_recherche", "conformite", "parcours_metier", "reconnaissance_vie", "voie_pro_apprentissage", "financer_etudes", "recherche_unique", "observatoire", "verifier_liste"]


@lru_cache(maxsize=1)
def _asset_version() -> str:
    """Fingerprint of the front-end files: it changes with every release, so a browser never keeps
    an old app.js after a deployment (the cause of 'features disappeared' after an update)."""
    import hashlib
    h = hashlib.sha256()
    for name in ("app.js", "stats.js", "entree.js", "style.css", "index.html"):
        h.update((STATIC / name).read_bytes())
    return h.hexdigest()[:12]


def _commit() -> str | None:
    """The deployed commit (Vercel sets VERCEL_GIT_COMMIT_SHA; Docker can pass SUPTRACKER_COMMIT)."""
    sha = os.environ.get("VERCEL_GIT_COMMIT_SHA") or os.environ.get("SUPTRACKER_COMMIT")
    return sha[:7] if sha else None


@app.get("/api/version")
def version():
    """What is live: commit, branch, front-end fingerprint and features. Never cached."""
    return JSONResponse({"commit": _commit(), "branch": os.environ.get("VERCEL_GIT_COMMIT_REF"),
                         "environment": os.environ.get("VERCEL_ENV"), "assets": _asset_version(),
                         "features": FEATURES}, headers={"Cache-Control": "no-store"})


@lru_cache(maxsize=4)
def _shell_cached(static_dir: str, v: str, commit: str | None, footer: str) -> str:
    html = (Path(static_dir) / "index.html").read_text()
    for name in ("app.js", "stats.js", "entree.js", "style.css"):
        html = html.replace(f'"/static/{name}"', f'"/static/{name}?v={v}"')
    label = commit or v
    html = html.replace("<!--legal-->", footer)
    return html.replace("<!--version-->", f'<span class="muted">version {label}</span>')


def _shell() -> str:
    return _shell_cached(str(STATIC), _asset_version(), _commit(), LG.footer())


def _base(request: Request) -> str:
    return SEO.base_url(request.headers.get("x-forwarded-host") or request.headers.get("host"))


@app.get("/")
def index(request: Request):
    base, lu = _base(request), _recente(illisible=0)
    recente = lu or None
    html = SEO.page(_shell(), SEO.home_head(base + "/", recente), SEO.home_body(recente))
    # it points to the current asset fingerprint: browsers revalidate it each time, the CDN keeps it for the deployment (sprint 4, as
    # /formation/...: the January peak opens it most); never the home written without its warehouse (a sentence is missing)
    return Response(html, media_type="text/html", headers={"Cache-Control": "no-cache" if lu == 0 else CACHE.PAGE})


# ---- Sprint 17: one indexable page per formation and per job, a sitemap and robots.txt (see seo.py) ----
def _html_404(request: Request, what: str) -> Response:
    head = SEO.head_tags(f"Page introuvable | {SEO.SITE}", what, _base(request) + "/", False, None)
    return Response(SEO.page(_shell(), head, SEO.not_found_body(what)), status_code=404, media_type="text/html")


@app.get("/formation/{cod}", include_in_schema=False)          # HEAD: the security middleware (sprint Q2)
def formation_page(cod: str, request: Request):
    if (main := CSV.principal(_con().cursor(), cod)) != cod:      # owner, 2026-12-25: two numbers, one formation, one address
        return Response(status_code=301, headers={"Location": f"/formation/{main}"})
    r = SEO.formation(_con().cursor(), cod)
    if r is None and (n := NV.vue(_con().cursor(), cod)):       # audit 10, PR 2: named, with its official fiche; audit 11, PR 8: indexed
        head = SEO.head_tags(SEO.nouvelle_title(n, SEO.nouvelle_niveau(_con().cursor(), cod)), SEO.nouvelle_text(n), f"{_base(request)}/formation/{cod}", True, None)
        voisines, est_lps = NV.voisines(_con().cursor(), cod)
        n = {**n, "taux_suivant": RP.taux_suivants(_con().cursor(), [cod]).get(cod)}      # the page's own rate, few candidates included
        return Response(SEO.page(_shell(), head, SEO.nouvelle_body(n, voisines, est_lps, VIE.frais_de(_con().cursor(), cod))), media_type="text/html")
    if r is None:
        return _html_404(request, f"Cette formation n'existe pas dans les données Parcoursup {config.years_span()}.")
    url = f"{_base(request)}/formation/{r['cod_aff_form']}"
    head = SEO.head_tags(SEO.formation_title(r), SEO.formation_description(r), url, r["indexable"], SEO.formation_ld(r, url))
    return Response(SEO.page(_shell(), head, SEO.formation_body(r)), media_type="text/html")


@app.api_route("/metier/{met_id}", methods=["GET", "HEAD"], include_in_schema=False)
def metier_page(met_id: str, request: Request):
    d = MT.detail(_con().cursor(), met_id) if MT.MET_ID.match(met_id or "") else None
    if d is None:
        return _html_404(request, "Ce métier n'existe pas dans les fiches Onisep.")
    url = f"{_base(request)}/metier/{d['id']}"
    head = SEO.head_tags(SEO.metier_title(d), SEO.metier_description(d), url, True, SEO.metier_ld(d, url))
    return Response(SEO.page(_shell(), head, SEO.metier_body(d)), media_type="text/html")


@app.api_route("/lps", methods=["GET", "HEAD"], include_in_schema=False)
def lps_page(request: Request):
    """Audit 11, PR 8: the Licences Portail Santé of the newest map, by académie, with Parcoursup's own rules (lps.py)."""
    ls = LPSP.lignes(_con().cursor())
    if not ls:
        return _html_404(request, "La carte Parcoursup lue par ce site ne contient pas de Licence Portail Santé.")
    base = _base(request)
    head = SEO.head_tags(LPSP.title(ls), LPSP.description(ls), base + "/lps", True, LPSP.ld(ls, base + "/lps", base))
    return Response(SEO.page(_shell(), head, LPSP.body(ls)), media_type="text/html")


@app.get("/api/lps")
def lps_api():
    """The app's #/lps view: the same html as the indexable page."""
    ls = LPSP.lignes(_con().cursor())
    if not ls:
        raise HTTPException(404, "La carte Parcoursup lue par ce site ne contient pas de Licence Portail Santé.")
    return {"html": LPSP.body(ls)}


def _legal_route(slug: str):
    def view(request: Request):
        p = LG.page(slug)
        url = f"{_base(request)}/{slug}"
        head = SEO.head_tags(f"{p['title']} | {SEO.SITE}", p["description"], url, not SEO.is_preview(), None)
        return Response(SEO.page(_shell(), head, LG.body(slug)), media_type="text/html")
    view.__name__ = f"legal_{slug.replace('-', '_')}"
    return view


for _slug in LG.SLUGS:
    app.api_route(f"/{_slug}", methods=["GET", "HEAD"], include_in_schema=False)(_legal_route(_slug))


@app.api_route("/observatoire", methods=["GET", "HEAD"], include_in_schema=False)
def observatoire_page(request: Request):
    """Owner, 2026-11-20: the Observatoire readable by a search engine (the same figures as /api/observatoire)."""
    d = OBS.build(_con().cursor())
    url = f"{_base(request)}/observatoire"
    src = next(x["url"] for x in SRC.SOURCES if x["key"] == "parcoursup")
    head = SEO.head_tags(SEO.observatoire_title(d), SEO.observatoire_description(d), url, True, SEO.observatoire_ld(d, url, src))
    return Response(SEO.page(_shell(), head, SEO.observatoire_body(d)), media_type="text/html")


@app.api_route("/diplome/{t}/{g}", methods=["GET", "HEAD"], include_in_schema=False)
def diplome_page(t: str, g: str, request: Request):
    """Owner, 2026-12-05: one indexable page per diploma (type + mention group), every formation with its published figures."""
    d = DIP.page(_con().cursor(), t, g)
    if d is None:
        return _html_404(request, "Ce diplôme n'existe pas dans la dernière campagne Parcoursup publiée.")
    base = _base(request)
    head = SEO.head_tags(DIP.title(d), DIP.description(d), base + d["url"], d["indexable"], DIP.ld(d, base + d["url"], base))
    return Response(SEO.page(_shell(), head, DIP.body(d)), media_type="text/html")


@app.api_route("/diplomes", methods=["GET", "HEAD"], include_in_schema=False)
def diplomes_page(request: Request):
    c = DIP.catalogue(_con().cursor())
    head = SEO.head_tags(DIP.index_title(c), DIP.index_description(c), _base(request) + "/diplomes", True, None)
    return Response(SEO.page(_shell(), head, DIP.index_body(c)), media_type="text/html")


@app.get("/api/diplome/{t}/{g}")
def diplome_api(t: str, g: str):
    """The app's #/diplome/… view: the SAME html as the indexable page (rendered once, diplomes.body)."""
    d = DIP.page(_con().cursor(), t, g)
    if d is None:
        raise HTTPException(404, "diplôme inconnu")
    return {"titre": DIP.name(d), "html": DIP.body(d)}


@app.get("/api/diplomes")
def diplomes_api():
    con = _con().cursor()
    return {"html": DIP.index_body(DIP.catalogue(con)), "pages": DIP.pages_api(con)}


@app.api_route("/kit", methods=["GET", "HEAD"], include_in_schema=False)
def kit_page(request: Request):
    """PR T9 (owner, 2026-12-03): the teachers' kit readable without the script and in the sitemap (kit.py, one source: app.js)."""
    url = f"{_base(request)}/kit"
    head = SEO.head_tags(f"{KIT.TITLE} : préparer ses vœux Parcoursup | {SEO.SITE}", KIT.description(), url, True, KIT.ld(url))
    return Response(SEO.page(_shell(), head, KIT.body()), media_type="text/html")


for _seasonal_slug in SEO.SEASONAL_PAGES:
    def _make_seasonal(_slug=_seasonal_slug):
        def _seasonal_view(request: Request):
            url = f"{_base(request)}/{_slug}"
            head, body = SEO.seasonal_page(_slug, url)
            return Response(SEO.page(_shell(), head, body), media_type="text/html")
        _seasonal_view.__name__ = f"seasonal_{_slug.replace('-', '_')}_page"
        return _seasonal_view
    app.add_api_route(f"/{_seasonal_slug}", _make_seasonal(), methods=["GET", "HEAD"], include_in_schema=False)


@app.api_route("/sitemap.xml", methods=["GET", "HEAD"], include_in_schema=False)
def sitemap_xml(request: Request):
    paths = [] if SEO.is_preview() else SEO.sitemap_entries(_con().cursor())
    return Response(SEO.sitemap(_base(request), paths), media_type="application/xml")


@app.api_route("/robots.txt", methods=["GET", "HEAD"], include_in_schema=False)
def robots_txt(request: Request):
    return Response(SEO.robots(_base(request)), media_type="text/plain")


# the owner's proof for Google Search Console (their file, 26 December 2026): public by nature, served as Google gave it, for as long
# as the site stays declared there. Removing it ends the declaration
GOOGLE_PREUVE = "google5a62cea0cce6a333.html"


@app.api_route("/" + GOOGLE_PREUVE, methods=["GET", "HEAD"], include_in_schema=False)
def google_preuve():
    return Response("google-site-verification: " + GOOGLE_PREUVE, media_type="text/html")
