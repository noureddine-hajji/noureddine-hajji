# Data licence

<!-- Generated from suptracker/suptracker/sources.py (`data_license_md`): edit the register, never this file. -->

The source code of SupCompass and the data it serves are two different things. This file is about the data:
the databases this repository publishes (`suptracker/data/suptracker.duckdb`, `suptracker/data/rapport_textes.duckdb`,
`suptracker/data/sources_brutes.duckdb`) and the figures the site shows.

## Tables derived from ODbL sources

The databases contain tables derived from the following sources, published under the Open Database License (ODbL) 1.0.
Those derived tables are made available under the same licence, the ODbL 1.0
(https://opendatacommons.org/licenses/odbl/1-0/): you may reuse them if you cite the source and share any database you
derive from them under the ODbL.

- **Onisep : formations initiales, fiches formations et fiches métiers (Idéo)** (Onisep) — https://opendata.onisep.fr/2-les-donnees.htm
- **Onisep : Idéo-Structures d'enseignement supérieur et d'enseignement secondaire (journées portes ouvertes des établissements)** (Onisep) — https://www.data.gouv.fr/fr/datasets/ideo-structures-denseignement-superieur/
- **SNCF, Tarifs TGV INOUI et OUIGO (fourchette de prix plein tarif par origine-destination et classe)** (SNCF Voyageurs) — https://www.data.gouv.fr/datasets/tarifs-tgv-inoui-et-ouigo/
- **SNCF, Gares de voyageurs (nom, code UIC, position géographique)** (SNCF Gares & Connexions) — https://www.data.gouv.fr/datasets/gares-de-voyageurs-1/

Two small tables outside the databases are extracts of Onisep's job sheets, under the ODbL as well:
`suptracker/data/metiers/salaires_debutant.csv` (its sentences on a beginner's salary, quoted word for word) and
`suptracker/data/metiers/soldes_metiers.csv` (the words that give a military job its rank).

## Every other source

Every other figure keeps the licence of its producer, listed below (most are under the Licence Ouverte / Open Licence 2.0
of Etalab: reuse is free when the source and the date of the last update are cited). SupCompass adds no restriction.
The licence of the two workbooks of the ministry of the Armed Forces (Ecodef Statistiques n° 239 and 266) was read in the legal notice of
defense.gouv.fr on 31 December 2026: their pages on data.gouv.fr say « notspecified ».

| Source | Producer | Licence |
|---|---|---|
| Parcoursup 2022-2025 : vœux et réponses des établissements | MESR-SIES | Licence Ouverte / Open Licence 2.0 |
| Parcoursup : enseignements de spécialité des bacheliers généraux | MESR-SIES | Licence Ouverte / Open Licence 2.0 |
| Cartographie des formations Parcoursup | MESR-SIES | Licence Ouverte / Open Licence 2.0 |
| Principaux établissements d'enseignement supérieur | MESR | Licence Ouverte / Open Licence 2.0 |
| Réussite et passage en licence par discipline et établissement (NF 2025-29) | MESR-SIES | Licence Ouverte / Open Licence 2.0 |
| Parcours et réussite en BUT : tableaux par établissement et tableaux nationaux (NF 2025-26) | MESR-SIES | Licence Ouverte / Open Licence 2.0 |
| Parcours et réussite en master à l'université : par discipline et établissement, tableaux nationaux, poursuites d'études (NF 2025-30) | MESR-SIES | Licence Ouverte / Open Licence 2.0 |
| Réussite en BTS (note flash n° 8 de 2026) : part des élèves entrés en BTS en 2022 sous statut scolaire qui ont obtenu le diplôme en 2 ou 3 ans | MESR-SIES | publication publique (source citée) |
| Calendrier officiel Parcoursup 2026-2027 (PDF) | MESR (Parcoursup) | document public du ministère (texte et dates seulement : les illustrations ne sont pas reprises) |
| La Licence Portail Santé (LPS) : page et infographies officielles de Parcoursup | MESR (Parcoursup) | document public du ministère (cité avec son lien : les illustrations ne sont pas reprises) |
| Indices de position sociale des lycées (à partir de 2023) | MENJ-DEPP | Licence Ouverte / Open Licence 2.0 |
| Indicateurs de valeur ajoutée des lycées d'enseignement général et technologique | MENJ-DEPP | Licence Ouverte / Open Licence 2.0 |
| MonMaster 2024-2026 : vœux et réponses des établissements | MESR-SIES | Licence Ouverte / Open Licence 2.0 |
| InserSup : insertion professionnelle des diplômés | MESR-SIES | Licence Ouverte / Open Licence 2.0 |
| Inserjeunes : insertion des sortants de la voie professionnelle (BTS inclus) | MENJ-DEPP / DARES | Licence Ouverte / Open Licence 2.0 |
| Céreq, enquête Génération 2017 : chiffres clés par diplôme (3 et 6 ans) | Céreq | Licence Ouverte / Open Licence 2.0 |
| Les métiers en 2030 : projections par famille professionnelle (FAP-87) | France Stratégie / Dares | Licence Ouverte / Open Licence 2.0 |
| Familles professionnelles : nomenclature FAP-2021, passages ROME/PCS vers FAP, matrices de bascule FAP-2009 ↔ FAP-2021 | Dares | Licence Ouverte / Open Licence 2.0 |
| PCS 2020 : matrice PCS → ISCO-08, codification des libellés (G44), tables de passage PCS 2003 ↔ 2020 | Insee | Licence Ouverte / Open Licence 2.0 |
| ROME 4.0 : arborescence principale (fiches et appellations de métiers) | France Travail | Licence Ouverte / Open Licence 2.0 |
| ROME 4.0 : étiquettes des fiches (transitions écologique, numérique, démographique ; cadre ; réglementé) | France Travail | Licence Ouverte / Open Licence 2.0 |
| Besoins en main-d'œuvre 2025-2026 (classeur retravaillé : chiffres BMO ; son passage FAP → ISCO « à dire d'expert » n'est pas utilisé) | France Travail (classeur retravaillé par l'éditeur du site) | Licence Ouverte / Open Licence 2.0 |
| OIT : exposition des tâches à l'IA générative, indice affiné 2025 (WP 140), par ISCO-08 | Organisation internationale du travail | CC BY 4.0 |
| O*NET : contexte de travail et Job Zones (complémentarité humaine θ, méthode FMI reconstituée) et guide de calcul | U.S. Department of Labor / ETA | CC BY 4.0 |
| Rapports publics des commissions d'examen des vœux Parcoursup (PDF par formation), archivés par l'Internet Archive | Parcoursup (MESR) ; archive : Internet Archive (Wayback Machine) | document administratif public (réutilisation libre, source citée) |
| Fiches formations Parcoursup : grille d'examen des dossiers (poids des champs, critères et leur importance), attendus nationaux et de la formation | Parcoursup (MESR) et chaque formation | document administratif public (réutilisation libre, source citée) |
| Fiches formations Parcoursup : chiffres d'accès « selon mon profil » (par type de bac : candidats, taux d'accès, moyennes de terminale et spécialités de ceux qui ont intégré la formation) | Parcoursup (MESR) | Licence Ouverte / Open Licence 2.0 |
| Ensemble des logements proposés aux étudiants par le réseau des Crous | Cnous / MESR | Licence Ouverte / Open Licence 2.0 |
| Ensemble des lieux de restauration des Crous | Cnous / MESR | Licence Ouverte / Open Licence 2.0 |
| « Carte des loyers » 2025 : indicateurs de loyers d'annonce par commune (appartements d'une ou deux pièces) | Ministère de la Transition écologique (ANIL, SeLoger, leboncoin) | Licence Ouverte / Open Licence 2.0 |
| API Géo : communes de France et leur centre (nom, code INSEE, département, coordonnées) | Direction interministérielle du numérique (DINUM) | Licence Ouverte / Open Licence 2.0 |
| Aides aux étudiants : bourse sur critères sociaux, aide au mérite, aide à la mobilité Parcoursup, droits d'inscription, CVEC, repas Crous, aides des régions, aide au logement, contrat et salaire minimum de l'apprenti ; réponses des formations sur Parcoursup (pages officielles) | DILA (service-public.gouv.fr), MESR (etudiant.gouv.fr, cvec.etudiant.gouv.fr) | Licence Ouverte (Etalab 2.0) pour service-public.gouv.fr ; pages publiques du ministère |
| Répertoire national des certifications professionnelles (export CSV des fiches : blocs de compétences, codes ROME, voies d'accès) | France Compétences | Licence Ouverte / Open Licence 2.0 |
| ROME 4.0 : référentiel des compétences par fiche métier (open data CSV : catégorie, transitions numérique et écologique, mobilités) | France Travail | Licence Ouverte / Open Licence 2.0 |
| Sites des établissements : lignes autour de « portes ouvertes » (lien Onisep « voir », site internet de la cartographie Parcoursup) | établissements d'enseignement supérieur et lycées | pages publiques des établissements (seules les dates sont reprises, avec le lien de la page) |
| Insee, Salaires dans le secteur privé par catégorie socioprofessionnelle détaillée (salaire net moyen en équivalent temps plein, effectifs) | Insee | Licence Ouverte v2.0 |
| Insee, Salaires dans la fonction publique par catégorie socioprofessionnelle détaillée (salaire net moyen en équivalent temps plein, effectifs) | Insee | Licence Ouverte v2.0 |
| Insee, nomenclatures PCS 2003 (listes et niveaux) et PCS-ESE 2017 (listes, codes ajoutés à la PCS-ESE 2003) | Insee | Licence Ouverte v2.0 |
| Insee, titres de métiers que contient chaque profession (PCS-ESE 2017 et PCS 2020) | Insee | quelques titres cités, source : Insee |
| Ministère des Armées, Ecodef Statistiques n° 266 : La rémunération des personnels militaires des armées en 2023 (solde nette par catégorie de grade) | Ministère des Armées, Observatoire économique de la défense | Licence Ouverte / Open Licence 2.0 |
| Ministère des Armées, Ecodef Statistiques n° 239 : La rémunération des personnels militaires de la Gendarmerie en 2022 (solde nette par catégorie de grade) | Ministère des Armées, Observatoire économique de la défense | Licence Ouverte / Open Licence 2.0 |
| Bilan des mesures de la loi de 2015 pour la croissance, l'activité et l'égalité des chances économiques relatives aux professions du droit (rapport, février 2026) | Inspection générale des finances (ministère de l'Économie) et Inspection générale de la justice, publié par le ministère de la Justice | ministère de la Justice, droits de reproduction réservés et strictement limités (Licence Ouverte 2.0) |
| Prix des carburants en France, flux instantané v2 (prix par station et par carburant) | Ministères économiques et financiers | Licence Ouverte v2.0 |
| Sites officiels des concours post-bac (Puissance Alpha, Avenir, Geipi Polytech, SESAME, Advance, ACCÈS) : lignes des webinaires et journées d'information | associations et groupements des concours | pages publiques des concours (seules les dates sont reprises, avec le lien de la page) |
| OVE, enquête Conditions de vie des étudiants 2023 : brochure « Repères » (dépenses mensuelles moyennes, p. 27) | Observatoire national de la vie étudiante | publication publique (source citée) |
| Eloundou, Manning, Mishkin et Rock (« GPTs are GPTs », Science 2024) : exposition des professions aux grands modèles de langage, notes GPT-4 et humaines par profession O*NET | Eloundou, Manning, Mishkin, Rock (OpenAI / University of Pennsylvania) | MIT (dépôt des auteurs) |
| Passages O*NET-SOC 2019 → SOC 2018 (O*NET) et SOC 2010 ↔ SOC 2018 (BLS) | O*NET Resource Center / U.S. Bureau of Labor Statistics | CC BY 4.0 / domaine public |
| Anthropic Economic Index (juin 2026) : usage observé de Claude par tâche O*NET (fichiers bruts) | Anthropic | CC BY 4.0 |
| Cedefop, Skills Forecast 2026 : emploi et besoins de remplacement par métier (ISCO-08 à 2 chiffres) et qualification, 2015-2035, par pays | Cedefop | CC BY 4.0 |
| OCDE (2026), AI Papers n° 59 : mesure d'exposition à l'IA (AI Capability Gap Index) par profession O*NET, avec un scénario « +1 niveau cognitif » | OCDE | CC BY 4.0 (OCDE) |
| ESCO v1.2.1 : classification (professions, compétences, dont l'étiquette « verte »), français, CSV | Commission européenne (ESCO) | ESCO (Commission européenne), réutilisation autorisée avec mention |
| Passages vers ISCO-08 : BLS ISCO-08 ↔ SOC 2010, ESCO ↔ O*NET (et ESCO ↔ NACE, non utilisé) | BLS / Commission européenne (ESCO) | domaine public / CC BY 4.0 |
| Métiers exposés à l'IA générative : données ouvertes du LIFT (HEC Paris), indice par fiche ROME 4.0, embauches en CDI par âge et profession (Dares), et veille des études (novembre 2026) | LIFT (HEC Paris) : Bergeaud, Bertheau, Bunel, Degos et Palladino (2026) ; embauches Dares (mouvements de main-d'œuvre) ; veille de l'éditeur du site | CC BY 4.0 (selon le README du dépôt LIFT) |

## What is not data

Quoted official texts (Parcoursup fiches and jury reports, service-public.gouv.fr pages, the Parcoursup calendar) are
quoted with their link and date of reading; they remain their authors' texts. E-mail addresses and phone numbers
published by formations on their public Parcoursup fiches, jury reports, ranking criteria and open-day pages are kept as
published so students can reach formations, unless removed on request via `/contact` (`suptracker/coordonnees.py`,
`RETIRES`, as described on `/confidentialite`).
