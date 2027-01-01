"""Source register (sprint 3): every dataset the platform uses or plans to use, with how it is
obtained, at what granularity, through which keys, and what it feeds.

`access`:
* "ods"          downloaded by the data workflow from the SIES open-data portal (config.DATASETS);
* "owner_upload" the producer's site rejects automated downloads: the owner commits the file under
                 data/sources/ (matching `file_glob`), the data workflow's fingerprint includes it;
* "planned"      not ingested yet (roadmap); listed so the journey shows what is coming and why.

`status`: "en_ligne" (served), "prevu" (planned, not obtained yet), "depose" (sprint 12: committed by the owner
under data/sources/, NOT ingested yet; `sprint` says which sprint uses it, `role` whether it is a primary source
or only a cross-check). `file_glob` is one pattern or a tuple of patterns.

Below the register, what « Qualité des données » prints of the online sources, in plain words (FICHES), with the period each
covers (`periodes`, read in the warehouse when it can move) and the day we read it (`lectures`, `DEPOTS`): `registre` serves it.
"""
from __future__ import annotations

import json
import re
from datetime import date

from . import config
from .observee import BOUT_SOURCES

LICENCE_OUVERTE = "Licence Ouverte / Open Licence 2.0"
ODBL = "Open Database License (ODbL) 1.0"
# the ministry's legal notice (read on 31 December 2026): Licence Ouverte 2.0, the information kept whole, the ministry and the date cited, and this
# sentence on the rights; no commercial or advertising use: to be read again if the site stops being free and without advertising
LICENCE_JUSTICE = "ministère de la Justice, droits de reproduction réservés et strictement limités (Licence Ouverte 2.0)"

SOURCES = (
    {"key": "parcoursup", "title": f"Parcoursup {config.years_span('-')} : vœux et réponses des établissements", "producer": "MESR-SIES",
     "access": "ods", "datasets": ("parcoursup_2022", "parcoursup_2023", "parcoursup_2024", "parcoursup_2025", "parcoursup_2026"),
     "granularity": "formation", "keys": ("cod_aff_form", "cod_uai", "etablissement_id_paysage"),
     "feeds": ("acces", "profil_admis"), "status": "en_ligne", "licence": LICENCE_OUVERTE,
     "url": "https://www.data.gouv.fr/datasets/parcoursup-2025-voeux-de-poursuite-detudes-et-de-reorientation-dans-lenseignement-superieur-et-reponses-des-etablissements"},
    {"key": "specialites", "title": "Parcoursup : enseignements de spécialité des bacheliers généraux", "producer": "MESR-SIES",
     "access": "ods", "datasets": ("specialites_2021_2024", "specialites_2025"), "granularity": "type de formation",
     "keys": ("doublette", "formation"), "feeds": ("acces",), "status": "en_ligne", "licence": LICENCE_OUVERTE,
     "url": "https://data.enseignementsup-recherche.gouv.fr/explore/dataset/fr-esr-parcoursup-enseignements-de-specialite-bacheliers-generaux-3/"},
    {"key": "cartographie", "title": "Cartographie des formations Parcoursup", "producer": "MESR-SIES", "access": "ods",
     "datasets": ("cartographie",), "granularity": "formation", "keys": ("code_formation", "etablissement_id_paysage"),
     "feeds": ("offre",), "status": "en_ligne", "licence": LICENCE_OUVERTE,
     "url": "https://data.enseignementsup-recherche.gouv.fr/explore/dataset/fr-esr-cartographie_formations_parcoursup/"},
    {"key": "etablissements", "title": "Principaux établissements d'enseignement supérieur", "producer": "MESR",
     "access": "ods", "datasets": ("etablissements",), "granularity": "établissement", "keys": ("etablissement_id_paysage", "uai"),
     "feeds": ("referentiel",), "status": "en_ligne", "licence": LICENCE_OUVERTE,
     "url": "https://www.data.gouv.fr/datasets/principaux-etablissements-d-enseignement-superieur-mesr"},
    {"key": "reussite_licence", "title": "Réussite et passage en licence par discipline et établissement (NF 2025-29)",
     "producer": "MESR-SIES", "access": "owner_upload", "file_glob": "sies_reussite_licence*.xlsx",
     "granularity": "université × grande discipline", "keys": ("nom d'établissement SIES", "discipline en L1"),
     "feeds": ("reussite", "passerelles"), "status": "en_ligne", "licence": LICENCE_OUVERTE,
     "url": "https://www.enseignementsup-recherche.gouv.fr/fr/parcours-et-reussite-en-licence-les-resultats-de-la-session-2024-100331"},
    {"key": "reussite_but", "title": "Parcours et réussite en BUT : tableaux par établissement et tableaux nationaux (NF 2025-26)",
     "producer": "MESR-SIES", "access": "owner_upload", "file_glob": "nf-sies-2025-26-*.xlsx",
     "granularity": "université (pas d'IUT ni de spécialité) ; national par spécialité, série et mention",
     "keys": ("nom d'établissement SIES",), "feeds": ("reussite", "poursuite"), "status": "en_ligne", "sprint": 6,
     "licence": LICENCE_OUVERTE,
     "url": "https://www.enseignementsup-recherche.gouv.fr/fr/parcours-et-reussite-en-iut-les-resultats-de-la-session-2024-100265"},
    {"key": "reussite_master", "title": "Parcours et réussite en master à l'université : par discipline et établissement, tableaux nationaux, poursuites d'études (NF 2025-30)",
     "producer": "MESR-SIES", "access": "owner_upload", "file_glob": "nf-sies-2025-30-*.xlsx",
     "granularity": "université × grande discipline de M1 ; national par discipline, type de bac et mention",
     "keys": ("nom d'établissement SIES", "discipline en M1"), "feeds": ("reussite", "poursuite"), "status": "en_ligne", "sprint": 6,
     "licence": LICENCE_OUVERTE,
     "url": "https://www.enseignementsup-recherche.gouv.fr/fr/parcours-et-reussite-en-master-l-universite-les-resultats-de-la-session-2024-100403"},
    # the page the share « va au bout » of a BTS quotes: its address is observee's own, never typed twice; opened and read on 2026-12-28
    {"key": "reussite_bts", "title": "Réussite en BTS (note flash n° 8 de 2026) : part des élèves entrés en BTS en 2022 sous statut scolaire qui ont obtenu le diplôme en 2 ou 3 ans",
     "producer": "MESR-SIES", "access": "download", "granularity": "France entière", "keys": (), "feeds": ("reussite",), "status": "en_ligne", "sprint": 12,
     "licence": "publication publique (source citée)", "url": BOUT_SOURCES["BTS"]["url"], "lu_le": "2026-12-28"},
    {"key": "calendrier_parcoursup", "title": "Calendrier officiel Parcoursup 2026-2027 (PDF)", "producer": "MESR (Parcoursup)",
     "access": "download", "granularity": "national (relevé par SupCompass à la source officielle)",
     "keys": ("date",), "feeds": ("calendrier",), "status": "en_ligne", "sprint": 22,
     "licence": "document public du ministère (texte et dates seulement : les illustrations ne sont pas reprises)",
     "url": "https://www.parcoursup.gouv.fr/sites/default/files/database/documents/2026-10/calendrier-parcoursup-2027-805_1.pdf"},
    {"key": "licence_portail_sante", "title": "La Licence Portail Santé (LPS) : page et infographies officielles de Parcoursup",
     "producer": "MESR (Parcoursup)", "access": "owner_upload",
     "file_glob": ("Comment acc*LPS*Parcoursup.html", "pdf-infog-lps-terminale-*.pdf"),
     "granularity": "national (texte officiel)", "keys": (), "feeds": ("diplome",), "status": "en_ligne", "sprint": "CV",
     "licence": "document public du ministère (cité avec son lien : les illustrations ne sont pas reprises)",
     "url": "https://www.parcoursup.gouv.fr/trouver-une-formation/zoom-sur-des-formations-en-sante-lps-et-ifsi/comment-acceder-aux-etudes-de-5689"},
    # ---------------------------------------------------------------- roadmap (sprints 4-8)
    {"key": "ips_lycees", "title": "Indices de position sociale des lycées (à partir de 2023)", "producer": "MENJ-DEPP",
     "access": "ods", "datasets": ("ips_lycees",), "granularity": "lycée", "keys": ("uai",), "feeds": ("profil_lycee",), "status": "en_ligne", "sprint": 4,
     "licence": LICENCE_OUVERTE, "url": "https://www.data.gouv.fr/datasets/ips-lycees-a-partir-de-2023"},
    {"key": "ival_lycees", "title": "Indicateurs de valeur ajoutée des lycées d'enseignement général et technologique", "producer": "MENJ-DEPP",
     "access": "ods", "datasets": ("ival_lycees_gt",), "granularity": "lycée", "keys": ("uai",), "feeds": ("profil_lycee",), "status": "en_ligne", "sprint": 4,
     "licence": LICENCE_OUVERTE,
     "url": "https://www.data.gouv.fr/datasets/indicateurs-de-valeur-ajoutee-des-lycees-denseignement-general-et-technologique-2"},
    {"key": "monmaster", "title": "MonMaster 2024-2026 : vœux et réponses des établissements", "producer": "MESR-SIES",
     "access": "ods", "datasets": ("monmaster_2024_2025", "monmaster_2023"), "granularity": "mention de master × établissement",
     "keys": ("etablissement",), "feeds": ("passerelles",), "status": "en_ligne", "sprint": 7, "licence": LICENCE_OUVERTE,
     "url": "https://www.data.gouv.fr/datasets/monmaster-2024-2025-voeux-de-poursuite-detudes-et-de-reorientation-en-master-et-reponses-des-etablissements"},
    {"key": "insersup", "title": "InserSup : insertion professionnelle des diplômés", "producer": "MESR-SIES",
     "access": "ods", "datasets": ("insersup",), "granularity": "établissement × diplôme × discipline",
     "keys": ("uai", "etablissement_id_paysage"), "feeds": ("insertion",), "status": "en_ligne", "sprint": 8,
     "licence": LICENCE_OUVERTE,
     "url": "https://www.data.gouv.fr/datasets/insertion-professionnelle-des-diplomes-des-etablissements-denseignement-superieur-dispositif-insersup"},
    {"key": "inserjeunes", "title": "Inserjeunes : insertion des sortants de la voie professionnelle (BTS inclus)", "producer": "MENJ-DEPP / DARES",
     "access": "ods", "datasets": ("inserjeunes_lycee", "inserjeunes_cfa"), "granularity": "établissement × formation",
     "keys": ("uai",), "feeds": ("insertion",), "status": "en_ligne", "sprint": 8, "licence": LICENCE_OUVERTE,
     "url": "https://www.data.gouv.fr/datasets/inserjeunes-voie-professionnelle-scolaire-par-etablissement-relevant-du-ministere-de-leducation-nationale-et-formation-fine"},
    {"key": "cereq_generation", "title": "Céreq, enquête Génération 2017 : chiffres clés par diplôme (3 et 6 ans)",
     "producer": "Céreq", "access": "owner_upload", "file_glob": "OpenData_Cereq*.xlsx",
     "granularity": "France entière × groupe de plus haut diplôme (niveau × grand domaine)",
     "keys": ("filière Parcoursup", "domaine NSF du BTS", "discipline B1 de la licence"), "feeds": ("cereq",),
     "status": "en_ligne", "sprint": 8, "licence": LICENCE_OUVERTE,
     "url": "https://www.cereq.fr/datavisualisation/insertion-professionnelle-des-jeunes/les-chiffres-cles-par-diplome"},
    {"key": "cereq_bref_g2021", "title": "Céreq Bref n° 487-488 (2026) : enquête 2024 auprès de la Génération 2021",
     "producer": "Céreq", "access": "owner_upload", "file_glob": "Bref_487-488*.pdf",
     "granularity": "France entière × plus haut diplôme (10 niveaux)", "keys": ("niveau de plus haut diplôme",),
     "feeds": ("cereq",), "status": "depose", "sprint": 8,
     "role": "contrôle croisé (10 niveaux seulement : ne remplace pas les groupes de diplôme de la Génération 2017)",
     "licence": "publication gratuite du Céreq (source citée)",
     "url": None},
    {"key": "cereq_echanges_gtes", "title": "Céreq Échanges n° 30 à 33 (2026) : voies professionnelle et technologique ; parcours, "
              "relation formation-métiers et promesses des bac+5", "producer": "Céreq",
     "access": "owner_upload", "file_glob": ("CEREQ_ECH_3*.pdf", "cereq-8361.epub"),
     "granularity": "études (texte), pas un tableau de données", "keys": ("niveau de diplôme",), "feeds": ("cereq",),
     "status": "depose", "sprint": 8, "role": "lecture de contexte ; le n° 32 aussi en EPUB",
     "licence": "publication gratuite du Céreq (source citée) ; n° 32 sous CC BY-NC-SA 4.0", "url": None},
    {"key": "cereq_bref_495", "title": "Céreq Bref n° 495 (2026) : l'insertion des jeunes après l'apprentissage",
     "producer": "Céreq", "access": "owner_upload", "file_glob": "Bref-495.pdf",
     "granularity": "France entière × niveau de diplôme × voie (apprentissage ou non)", "keys": ("niveau de diplôme",),
     "feeds": ("cereq",), "status": "depose", "sprint": 8, "role": "lecture de contexte (aucun chiffre repris)",
     "licence": "publication gratuite du Céreq (source citée)", "url": None},
    {"key": "socle_paires_verifiees", "title": "Socle : 200 paires formation - ligne d'insertion vérifiées à la main",
     "producer": "SupCompass (relecture du responsable du site)", "access": "owner_upload", "file_glob": "socle-paires-verifiees.xlsx",
     "granularity": "formation Parcoursup × ligne InserSup ou InserJeunes", "keys": ("cod_aff_form",), "feeds": ("robustesse_2035",),
     "status": "depose", "sprint": 13,
     "role": "contrôle des rattachements du socle (pré-enregistrement 11), lu par la page de méthode seulement",
     "licence": "document de travail du site", "url": None},
    {"key": "table_r_verifiee", "title": "Table R : barrière réglementaire d'entrée par famille de métiers, vérifiée à la main (81 familles)",
     "producer": "SupCompass (relecture du responsable du site)", "access": "owner_upload",
     "file_glob": "table-R-barriere-reglementaire-verifiee.xlsx",
     "granularity": "famille professionnelle de « Les métiers en 2030 »", "keys": ("FAP-2009",), "feeds": ("robustesse_2035",),
     "status": "depose", "sprint": "RM",
     "role": "pré-enregistrement 27, section 8 : figée dans docs/robustesse/table-R.csv (empreinte robustesse_barriere.EMPREINTE_R), relue par le contrôle RR1",
     "licence": "document de travail du site", "url": None},
    {"key": "liens_formations_metiers_verifies", "title": "Liens entre formations et métiers (titres nationaux, écoles, masters, règles annexes), relus à la main en trois relectures",
     "producer": "SupCompass (relecture du responsable du site)", "access": "owner_upload",
     "file_glob": "liens-v52-verifies.xlsx",
     "granularity": "titre national, établissement (UAI) ou mention de master × codes ROME", "keys": ("UAI", "ROME"), "feeds": ("robustesse_2035",),
     "status": "depose", "sprint": "RM",
     "role": "pré-enregistrement 54 (en préparation) : liens des formations sans métier relié, lus seulement après le gel de ce pré-enregistrement",
     "licence": "document de travail du site", "url": None},
    {"key": "liens_formations_metiers_reprises", "title": "Liens entre formations et métiers repris à la main : les 505 formations à reprendre et les propositions « Sans lien » du pré-enregistrement 54",
     "producer": "SupCompass (relecture du responsable du site)", "access": "owner_upload",
     "file_glob": "liens-v54-reprises-final.xlsx",
     "granularity": "formation (code, UAI) ou titre × codes ROME", "keys": ("UAI", "ROME"), "feeds": ("robustesse_2035",),
     "status": "depose", "sprint": "RM",
     "role": "lu par le pré-enregistrement 56 (règle de niveau, formations sans double compte), qui refait une fois la projection 2035",
     "licence": "document de travail du site", "url": None},
    {"key": "taux_nationaux_superieur", "title": "Taux nationaux de réussite, de diplomation et d'insertion du supérieur hors licence et BUT (compilation du fichier déposé, années indiquées ligne par ligne)",
     "producer": "SupCompass (compilation du responsable du site : SIES, DEPP, DREES, SIEC)", "access": "owner_upload",
     "file_glob": ("audit_superieur_hors_licence_but_2022_2025.csv", "Réussite et Insertion du Supérieur.pdf"),
     "granularity": "type de diplôme, national", "keys": ("type_diplome",), "feeds": ("robustesse_2035",),
     "status": "depose", "sprint": "RM",
     "role": "pré-enregistrement 28, section 6 : la part qui va au bout (q_dipl) par type de diplôme, chiffres repris tels quels avec leur source primaire citée, non revérifiés",
     "licence": "document de travail du site (chiffres de la statistique publique, licence ouverte)", "url": None},
    {"key": "metiers_liens_verifies", "title": "Liens par le nom des métiers sans code ROME, vérifiés à la main (59 métiers)",
     "producer": "SupCompass (relecture du responsable du site)", "access": "owner_upload", "file_glob": "Metiers.xlsx",
     "granularity": "métier Onisep × fiche ROME", "keys": ("met_id",), "feeds": ("metiers",), "status": "depose", "sprint": 13,
     "role": "décisions recopiées dans nomenclatures.TITLE_LINKS_CHECKED ; relues par le contrôle N9",
     "licence": "document de travail du site", "url": None},
    {"key": "onisep", "title": "Onisep : formations initiales, fiches formations et fiches métiers (Idéo)", "producer": "Onisep",
     "access": "owner_upload", "file_glob": "ONISEP-*",
     "granularity": "diplôme (formation) × métier", "keys": ("libelle_diplome",), "feeds": ("metiers", "parcours"), "status": "en_ligne",
     "sprint": 8, "licence": ODBL, "url": "https://opendata.onisep.fr/2-les-donnees.htm"},
    # ---- Horizon 2030 (sprints 13-16): committed by the owner, not ingested yet (status "depose")
    {"key": "metiers_2030", "title": "Les métiers en 2030 : projections par famille professionnelle (FAP-87)",
     "producer": "France Stratégie / Dares", "access": "owner_upload", "file_glob": "Les métiers en 2030*.xlsx",
     "granularity": "famille professionnelle FAP-2009 (87)", "keys": ("FAP-87",), "feeds": ("emploi_2030",),
     "status": "en_ligne", "sprint": 14, "role": "source", "licence": LICENCE_OUVERTE,
     "url": "https://dares.travail-emploi.gouv.fr/publication/les-metiers-en-2030-le-rapport-national"},
    {"key": "dares_fap", "title": "Familles professionnelles : nomenclature FAP-2021, passages ROME/PCS vers FAP, matrices de bascule FAP-2009 ↔ FAP-2021",
     "producer": "Dares", "access": "owner_upload",
     "file_glob": ("Dares_Table_passage_*", "Dares_Matrices_bascule_*", "Dares_Nomenclature_FAP2021*", "dares_nomenclature_fap2021.csv",
                   "passage_fap2009_romev3.txt", "Table de correspondance PCS-2003, Rome-V3 vers Fap-2009.xls"),
     "granularity": "ROME (+ qualification) / PCS → FAP", "keys": ("ROME", "PCS", "FAP"), "feeds": ("referentiel_metiers",),
     "status": "en_ligne", "sprint": 13, "role": "source", "licence": LICENCE_OUVERTE,
     "url": "https://www.data.gouv.fr/datasets/la-nomenclature-des-familles-professionnelles-2021"},
    {"key": "insee_pcs_isco", "title": "PCS 2020 : matrice PCS → ISCO-08, codification des libellés (G44), tables de passage PCS 2003 ↔ 2020",
     "producer": "Insee", "access": "owner_upload",
     "file_glob": ("Matrice_PCS_ISCO_*", "G44_Matrice_codification_ISCO*", "table_passage_20*.xlsx"),
     "granularity": "profession (PCS 2020) / libellé → ISCO-08", "keys": ("PCS", "ISCO-08"), "feeds": ("referentiel_metiers",),
     "status": "en_ligne", "sprint": 13, "role": "source", "licence": LICENCE_OUVERTE, "url": "https://www.insee.fr/fr/information/6205275"},
    {"key": "rome_arbo", "title": "ROME 4.0 : arborescence principale (fiches et appellations de métiers)",
     "producer": "France Travail", "access": "owner_upload", "file_glob": "*rome_arboprincipale*.xlsx",
     "granularity": "appellation de métier → fiche ROME", "keys": ("ROME", "OGR"), "feeds": ("referentiel_metiers",),
     "status": "en_ligne", "sprint": 13, "role": "rattachement par le nom des métiers sans code ROME Onisep",
     "licence": LICENCE_OUVERTE, "url": "https://www.data.gouv.fr/datasets/repertoire-operationnel-des-metiers-et-des-emplois-rome"},
    {"key": "rome_tags", "title": "ROME 4.0 : étiquettes des fiches (transitions écologique, numérique, démographique ; cadre ; réglementé)",
     "producer": "France Travail", "access": "owner_upload", "file_glob": "*fiches-rome*tag*.xlsx",
     "granularity": "fiche ROME", "keys": ("ROME",), "feeds": ("taches_ia",), "status": "en_ligne", "sprint": 15, "role": "source",
     "licence": LICENCE_OUVERTE, "url": "https://www.data.gouv.fr/datasets/repertoire-operationnel-des-metiers-et-des-emplois-rome"},
    {"key": "dares_tensions", "title": "Les tensions sur le marché du travail en 2025 (données et note méthodologique)",
     "producer": "Dares", "access": "owner_upload", "file_glob": ("Dares Résultats_données_Les tensions*", "Dares Résultats_Les tensions*", "Note méthodologique sur l'analyse des tensions*"),
     "granularity": "famille professionnelle FAP-2021 (30 métiers les plus en tension seulement)", "keys": ("FAP-228",),
     "feeds": ("emploi_2030",), "status": "depose", "sprint": 14, "role": "contexte", "licence": LICENCE_OUVERTE,
     "url": "https://dares.travail-emploi.gouv.fr/publication/les-tensions-sur-le-marche-du-travail-en-2024"},
    {"key": "bmo", "title": "Besoins en main-d'œuvre 2025-2026 (classeur retravaillé : chiffres BMO ; son passage FAP → ISCO « à dire d'expert » n'est pas utilisé)",
     "producer": "France Travail (classeur retravaillé par l'éditeur du site)", "access": "owner_upload", "file_glob": "BMO_*.xlsx",
     "granularity": "métier BMO (FAP-2021)", "keys": ("FAP-228",), "feeds": ("emploi_2030",), "status": "en_ligne", "sprint": 14,
     "role": "contexte court terme (sommes recalculées depuis les bassins)", "licence": LICENCE_OUVERTE, "url": "https://statistiques.francetravail.org/bmo"},
    {"key": "oit_genai", "title": "OIT : exposition des tâches à l'IA générative, indice affiné 2025 (WP 140), par ISCO-08",
     "producer": "Organisation internationale du travail", "access": "owner_upload", "file_glob": "Final_Scores_ISCO08_Gmyrek*.xlsx",
     "granularity": "tâche × ISCO-08 (4 chiffres)", "keys": ("ISCO-08",), "feeds": ("taches_ia",), "status": "en_ligne", "sprint": 15,
     "role": "source", "licence": "CC BY 4.0", "url": "https://github.com/pgmyrek/2025_GenAI_scores_ISCO08"},
    {"key": "onet_complementarite", "title": "O*NET : contexte de travail et Job Zones (complémentarité humaine θ, méthode FMI reconstituée) et guide de calcul",
     "producer": "U.S. Department of Labor / ETA", "access": "owner_upload",
     "file_glob": ("work_context.csv", "job_zones.csv", "Guide_ONET_Work_Context_Job_Zones*.md"),
     "granularity": "profession O*NET-SOC", "keys": ("O*NET-SOC",), "feeds": ("taches_ia",), "status": "en_ligne", "sprint": 15,
     "role": "source (reconstitution, fiabilité C)", "licence": "CC BY 4.0", "url": "https://www.onetcenter.org/database.html"},
    {"key": "specialites_libelles_officiels", "title": "Parcoursup 2021-2024 : candidats par enseignements de spécialité (export CSV avec les intitulés officiels des colonnes)",
     "producer": "SIES / MESR", "access": "owner_upload", "file_glob": "fr-esr-parcoursup-enseignements-de-specialite-bacheliers-generaux*.csv",
     "granularity": "groupe de formations × paire de spécialités × année", "keys": ("Formation", "Enseignements de spécialité"), "feeds": ("doublettes",),
     "status": "depose", "sprint": 18,
     "role": "contrôle croisé (intitulé officiel « candidats ayant confirmé au moins un vœu » ; mêmes chiffres que l'export ingéré)",
     "licence": LICENCE_OUVERTE,
     "url": "https://data.enseignementsup-recherche.gouv.fr/explore/dataset/fr-esr-parcoursup-enseignements-de-specialite-bacheliers-generaux/"},
    {"key": "rapports_publics_parcoursup", "title": "Rapports publics des commissions d'examen des vœux Parcoursup (PDF par formation), archivés par l'Internet Archive",
     "producer": "Parcoursup (MESR) ; archive : Internet Archive (Wayback Machine)", "access": "download",
     "granularity": "formation × voie de bac × paire de spécialités ; critères et textes du jury", "keys": ("g_ta_cod", "g_ea_cod", "g_ti_cod", "c_ja_cod"),
     "feeds": ("rapports_publics", "doublettes"), "status": "en_ligne", "sprint": 19,
     "role": "source (chaque rapport retenu seulement si ses candidats confirmés égalent nb_voe_pp du SIES)",
     "licence": "document administratif public (réutilisation libre, source citée)",
     "url": "https://web.archive.org/web/*/dossier.parcoursup.fr/Candidats/public/fiches/telechargerRapportPublic*"},
    {"key": "fiches_parcoursup", "title": "Fiches formations Parcoursup : grille d'examen des dossiers (poids des champs, critères et leur importance), attendus nationaux et de la formation",
     "producer": "Parcoursup (MESR) et chaque formation", "access": "download",
     "granularity": "formation (sa fiche, pour sa campagne)", "keys": ("g_ta_cod",),
     "feeds": ("grilles", "reconnaissance", "frais"), "status": "en_ligne", "sprint": 23,
     "role": "source (lue sur la fiche publique en ligne, reprise telle quelle ; la fiche fait foi)",
     "licence": "document administratif public (réutilisation libre, source citée)",
     "url": "https://dossier.parcoursup.fr/Candidats/public/fiches/afficherFicheFormation"},
    {"key": "fiches_parcoursup_profil", "title": "Fiches formations Parcoursup : chiffres d'accès « selon mon profil » (par type de bac : candidats, taux d'accès, moyennes de terminale et spécialités de ceux qui ont intégré la formation)",
     "producer": "Parcoursup (MESR)", "access": "download",
     "granularity": "formation × type de bac (lycéens de terminale, campagne précédente)", "keys": ("g_ta_cod",),
     "feeds": ("profil_officiel",), "status": "en_ligne", "sprint": "P1",
     "role": "source (le taux d'accès de chaque bac lu sur la fiche publique en ligne, repris tel quel quand son nombre de candidats est celui du ministère ; la fiche fait foi)",
     "licence": LICENCE_OUVERTE,
     "url": "https://dossier.parcoursup.fr/Candidats/public/fiches/afficherFicheFormation"},
    {"key": "crous_logement", "title": "Ensemble des logements proposés aux étudiants par le réseau des Crous",
     "producer": "Cnous / MESR", "access": "ods", "datasets": ("crous_logement",), "granularity": "résidence",
     "keys": ("coordonnées",), "feeds": ("vie",), "status": "en_ligne", "sprint": "V1", "licence": LICENCE_OUVERTE,
     "url": "https://www.data.gouv.fr/datasets/ensemble-des-logements-proposes-aux-etudiants-par-le-reseau-des-crous"},
    {"key": "crous_restauration", "title": "Ensemble des lieux de restauration des Crous", "producer": "Cnous / MESR",
     "access": "ods", "datasets": ("crous_restauration",), "granularity": "restaurant", "keys": ("coordonnées",),
     "feeds": ("vie",), "status": "en_ligne", "sprint": "V1", "licence": LICENCE_OUVERTE,
     "url": "https://www.data.gouv.fr/datasets/ensemble-des-lieux-de-restauration-des-crous"},
    {"key": "carte_loyers", "title": "« Carte des loyers » 2025 : indicateurs de loyers d'annonce par commune (appartements d'une ou deux pièces)",
     "producer": "Ministère de la Transition écologique (ANIL, SeLoger, leboncoin)", "access": "download",
     "datasets": ("loyers_app12_2025",), "granularity": "commune", "keys": ("code commune INSEE", "nom de commune et département"),
     "feeds": ("vie",), "status": "en_ligne", "sprint": "V1", "licence": LICENCE_OUVERTE,
     "url": "https://www.data.gouv.fr/datasets/carte-des-loyers-indicateurs-de-loyers-dannonce-par-commune-en-2025"},
    {"key": "communes_geo", "title": "API Géo : communes de France et leur centre (nom, code INSEE, département, coordonnées)",
     "producer": "Direction interministérielle du numérique (DINUM)", "access": "download",
     "datasets": ("communes_geo",), "granularity": "commune", "keys": ("code commune INSEE",),
     "feeds": ("vie",), "status": "en_ligne", "sprint": "V2", "licence": LICENCE_OUVERTE,
     "url": "https://geo.api.gouv.fr/decoupage-administratif/communes"},
    # service-public F2918 (apprentice contract and pay, PR 18) and F2861 (the formations' answers, PR 19): kept out of the public title
    {"key": "aides_etudiantes", "title": "Aides aux étudiants : bourse sur critères sociaux, aide au mérite, aide à la mobilité Parcoursup, droits d'inscription, CVEC, repas Crous, aides des régions, aide au logement, contrat et salaire minimum de l'apprenti ; réponses des formations sur Parcoursup (pages officielles)",
     "producer": "DILA (service-public.gouv.fr), MESR (etudiant.gouv.fr, cvec.etudiant.gouv.fr)", "access": "download",
     "granularity": "national (relevé par SupCompass à la source officielle)", "keys": ("aide",), "feeds": ("aides",),
     "status": "en_ligne", "sprint": "F", "licence": "Licence Ouverte (Etalab 2.0) pour service-public.gouv.fr ; pages publiques du ministère",
     "url": "https://www.service-public.gouv.fr/particuliers/vosdroits/F12214"},
    {"key": "rncp_france_competences", "title": "Répertoire national des certifications professionnelles (export CSV des fiches : blocs de compétences, codes ROME, voies d'accès)",
     "producer": "France Compétences", "access": "download",
     "granularity": "certification (relevé par SupCompass à la source officielle)", "keys": ("numéro RNCP", "ROME", "NSF"),
     "feeds": ("robustesse_2035", "mention_filter"), "status": "en_ligne", "sprint": "R2035",
     "role": "compétences développées par chaque diplôme (codes ROME visés, blocs de compétences cités tels quels, apprentissage possible), robustesse des formations",
     "licence": LICENCE_OUVERTE,
     "url": "https://www.data.gouv.fr/datasets/repertoire-national-des-certifications-professionnelles-et-repertoire-specifique"},
    {"key": "rome4_competences", "title": "ROME 4.0 : référentiel des compétences par fiche métier (open data CSV : catégorie, transitions numérique et écologique, mobilités)",
     "producer": "France Travail", "access": "download",
     "granularity": "compétence × fiche ROME (relevé par SupCompass à la source officielle)", "keys": ("ROME", "code OGR"),
     "feeds": ("robustesse_2035",), "status": "en_ligne", "sprint": "R2035",
     "role": "compétences transférables (« transverse » selon France Travail, ou partagées par au moins 20 fiches), robustesse des formations",
     "licence": LICENCE_OUVERTE,
     "url": "https://www.data.gouv.fr/datasets/repertoire-operationnel-des-metiers-et-des-emplois-rome"},
    {"key": "onisep_structures", "title": "Onisep : Idéo-Structures d'enseignement supérieur et d'enseignement secondaire (journées portes ouvertes des établissements)",
     "producer": "Onisep", "access": "download",
     "granularity": "établissement (UAI) ; une version gardée à chaque changement, les plus anciennes lues dans l'Internet Archive (relevé par SupCompass à la source officielle)",
     "keys": ("uai",), "feeds": ("jpo",), "status": "en_ligne", "sprint": "JPO", "licence": ODBL,
     "url": "https://www.data.gouv.fr/fr/datasets/ideo-structures-denseignement-superieur/"},
    {"key": "sites_etablissements", "title": "Sites des établissements : lignes autour de « portes ouvertes » (lien Onisep « voir », site internet de la cartographie Parcoursup)",
     "producer": "établissements d'enseignement supérieur et lycées", "access": "download",
     "granularity": "établissement (UAI) ; robots.txt respecté, coordonnées telles que publiées (relevé par SupCompass à la source officielle)",
     "keys": ("uai",), "feeds": ("jpo",), "status": "en_ligne", "sprint": "JPO",
     "licence": "pages publiques des établissements (seules les dates sont reprises, avec le lien de la page)", "url": None},
    {"key": "insee_salaires_prive_pcs", "title": "Insee, Salaires dans le secteur privé par catégorie socioprofessionnelle détaillée (salaire net moyen en équivalent temps plein, effectifs)",
     "producer": "Insee", "access": "download",
     "granularity": "profession PCS-ESE x âge (total et moins de 30 ans), France (relevé par SupCompass à la source officielle)",
     "keys": ("PCS-ESE",), "feeds": ("salaires_metier",), "status": "en_ligne", "sprint": "Salaires",
     "licence": "Licence Ouverte v2.0", "url": "https://www.data.gouv.fr/datasets/salaires-dans-le-secteur-prive-par-categorie-socioprofessionnelle-detaillee/"},
    {"key": "insee_salaires_public_pcs", "title": "Insee, Salaires dans la fonction publique par catégorie socioprofessionnelle détaillée (salaire net moyen en équivalent temps plein, effectifs)",
     "producer": "Insee", "access": "download",
     "granularity": "profession PCS-ESE x âge (total et moins de 30 ans), France hors Mayotte (relevé par SupCompass à la source officielle)",
     "keys": ("PCS-ESE",), "feeds": ("salaires_metier",), "status": "en_ligne", "sprint": "Salaires",
     "licence": "Licence Ouverte v2.0", "url": "https://www.data.gouv.fr/datasets/salaires-dans-la-fonction-publique-par-categorie-socioprofessionnelle-detaillee/"},
    {"key": "insee_pcs_nomenclatures", "title": "Insee, nomenclatures PCS 2003 (listes et niveaux) et PCS-ESE 2017 (listes, codes ajoutés à la PCS-ESE 2003)",
     "producer": "Insee", "access": "download",
     "granularity": "profession (relevé par SupCompass à la source officielle)",
     "keys": ("PCS 2003", "PCS-ESE"), "feeds": ("salaires_metier",), "status": "en_ligne", "sprint": "Salaires",
     "role": "contrôle croisé (groupes de professions indépendantes, codes de la nomenclature des salaires)",
     "licence": "Licence Ouverte v2.0", "url": "https://www.insee.fr/fr/information/2400059"},
    {"key": "insee_pcs_titres", "title": "Insee, titres de métiers que contient chaque profession (PCS-ESE 2017 et PCS 2020)",
     "producer": "Insee", "access": "download",
     "granularity": "profession (relevé à la main par SupCompass : seuls sont cités les titres qui prouvent les liens de 63 métiers, et ceux de onze professions dont le salaire des moins de 30 ans n'est pas publié, ou pas montré)",
     "keys": ("PCS-ESE",), "feeds": ("salaires_metier",), "status": "en_ligne", "sprint": "Salaires",
     "licence": "quelques titres cités, source : Insee", "url": "https://www.insee.fr/fr/information/2400059", "lu_le": "2026-12-31"},
    # owner, 31 December 2026: two workbooks and one report he sent, read by hand; only the quoted figures are in the repository
    # (data/metiers/soldes_categories.csv, revenus_droit.csv). The legal notices of both ministries were read the same day: the author, the service
    # and the year are cited, no logo; the ministry of Justice also asks for the sentence written in its licence below
    {"key": "armees_soldes", "title": "Ministère des Armées, Ecodef Statistiques n° 266 : La rémunération des personnels militaires des armées en 2023 (solde nette par catégorie de grade)",
     "producer": "Ministère des Armées, Observatoire économique de la défense", "access": "download",
     "granularity": "officiers, sous-officiers, militaires du rang ; France, hors gendarmerie (relevé à la main par SupCompass dans les figures 1 à 3) ; licence lue dans les mentions légales de defense.gouv.fr, data.gouv.fr ne la précise pas",
     "keys": ("catégorie de grade",), "feeds": ("salaires_metier",), "status": "en_ligne", "sprint": "Salaires", "licence": LICENCE_OUVERTE,
     "url": "https://www.data.gouv.fr/datasets/ecodef-ndeg-266-la-remuneration-des-personnels-militaires-des-armees-en-2023/", "lu_le": "2026-12-31"},
    {"key": "gendarmerie_soldes", "title": "Ministère des Armées, Ecodef Statistiques n° 239 : La rémunération des personnels militaires de la Gendarmerie en 2022 (solde nette par catégorie de grade)",
     "producer": "Ministère des Armées, Observatoire économique de la défense", "access": "download",
     "granularity": "officiers, sous-officiers de la gendarmerie (relevé à la main par SupCompass dans les figures 3 et 6) ; licence lue dans les mentions légales de defense.gouv.fr, data.gouv.fr ne la précise pas",
     "keys": ("catégorie de grade",), "feeds": ("salaires_metier",), "status": "en_ligne", "sprint": "Salaires", "licence": LICENCE_OUVERTE,
     "url": "https://www.data.gouv.fr/datasets/ecodef-statistiques-ndeg239-la-remuneration-des-personnels-militaires-de-la-gendarmerie-en-2022-mars-2024/", "lu_le": "2026-12-31"},
    {"key": "igf_igj_droit", "title": "Bilan des mesures de la loi de 2015 pour la croissance, l'activité et l'égalité des chances économiques relatives aux professions du droit (rapport, février 2026)",
     "producer": "Inspection générale des finances (ministère de l'Économie) et Inspection générale de la justice, publié par le ministère de la Justice", "access": "download",
     "granularity": "cinq professions du droit à leur compte, 2024 (relevé à la main par SupCompass dans les tableaux 3 et 5)",
     "keys": ("profession",), "feeds": ("salaires_metier",), "status": "en_ligne", "sprint": "Salaires", "licence": LICENCE_JUSTICE,
     "url": "https://www.justice.gouv.fr/documentation/ressources/bilan-mesures-loi-relative-aux-professions-du-droit", "lu_le": "2026-12-31"},
    {"key": "sncf_tarifs_tgv", "title": "SNCF, Tarifs TGV INOUI et OUIGO (fourchette de prix plein tarif par origine-destination et classe)",
     "producer": "SNCF Voyageurs", "access": "download",
     "granularity": "origine-destination (code UIC) ; 2de classe, « Tarif Normal » (relevé par SupCompass à la source officielle)",
     "keys": ("code UIC",), "feeds": ("transports",), "status": "en_ligne", "sprint": "Transports",
     "licence": "ODbL (Open Database License)", "url": "https://www.data.gouv.fr/datasets/tarifs-tgv-inoui-et-ouigo/"},
    {"key": "sncf_gares", "title": "SNCF, Gares de voyageurs (nom, code UIC, position géographique)",
     "producer": "SNCF Gares & Connexions", "access": "download",
     "granularity": "gare (code UIC) (relevé par SupCompass à la source officielle)",
     "keys": ("code UIC",), "feeds": ("transports",), "status": "en_ligne", "sprint": "Transports",
     "licence": "ODbL (Open Database License)", "url": "https://www.data.gouv.fr/datasets/gares-de-voyageurs-1/"},
    {"key": "prix_carburants", "title": "Prix des carburants en France, flux instantané v2 (prix par station et par carburant)",
     "producer": "Ministères économiques et financiers", "access": "download",
     "granularity": "station-service ; médiane nationale par carburant sur les prix mis à jour dans les 30 derniers jours (relevé par SupCompass à la source officielle)",
     "keys": ("station",), "feeds": ("transports",), "status": "en_ligne", "sprint": "Transports",
     "licence": "Licence Ouverte v2.0", "url": "https://www.data.gouv.fr/datasets/prix-des-carburants-en-france-flux-instantane-v2-amelioree/"},
    {"key": "sites_concours", "title": "Sites officiels des concours post-bac (Puissance Alpha, Avenir, Geipi Polytech, SESAME, Advance, ACCÈS) : lignes des webinaires et journées d'information",
     "producer": "associations et groupements des concours", "access": "download",
     "granularity": "concours (liste fixe jpo.CONCOURS) ; robots.txt respecté, coordonnées telles que publiées (relevé par SupCompass à la source officielle)",
     "keys": ("concours",), "feeds": ("jpo",), "status": "en_ligne", "sprint": "JPO",
     "licence": "pages publiques des concours (seules les dates sont reprises, avec le lien de la page)", "url": None},
    {"key": "ove_cdv2023", "title": "OVE, enquête Conditions de vie des étudiants 2023 : brochure « Repères » (dépenses mensuelles moyennes, p. 27)",
     "producer": "Observatoire national de la vie étudiante", "access": "owner_upload",
     "file_glob": ("OVE-BROCHURE-REPERES-CDV2023-1.pdf", "ove_cdv2023_depenses.csv"),
     "granularity": "France entière (moyennes nationales)", "keys": ("poste de dépense",), "feeds": ("vie",),
     "status": "en_ligne", "sprint": "V1",
     "role": "source (le PDF est conservé ; ses montants sont recopiés dans le CSV, vérifié contre le PDF par le red team)",
     "licence": "publication publique (source citée)",
     "url": "https://www.ove-national.education.fr/enquete/enquete-conditions-de-vie-des-etudiants-2023/"},
    {"key": "felten_aioe", "title": "Felten, Raj et Seamans (2021) : exposition des professions à l'IA (AIOE), annexe de données, par SOC 2010",
     "producer": "Felten, Raj, Seamans (Strategic Management Journal)", "access": "owner_upload", "file_glob": "AIOE_DataAppendix.xlsx",
     "granularity": "profession SOC 2010 (774)", "keys": ("SOC 2010",), "feeds": ("taches_ia",), "status": "depose", "sprint": 15,
     "role": "source (C-AIOE ; indice centré-réduit, échelle à valider) ; refonte, module 3.1 (2026-12-06) : comparé aux autres mesures par ses seuls rangs, jamais par son niveau",
     "licence": "données de recherche publiques",
     "url": "https://github.com/AIOE-Data/AIOE"},
    # robustesse remodel, module 3.1 (owner, 2026-12-06): one of the five exposure measures compared by ranks on the method page (shadow)
    {"key": "eloundou_gpts", "title": "Eloundou, Manning, Mishkin et Rock (« GPTs are GPTs », Science 2024) : exposition des professions aux grands modèles de langage, notes GPT-4 et humaines par profession O*NET",
     "producer": "Eloundou, Manning, Mishkin, Rock (OpenAI / University of Pennsylvania)", "access": "owner_upload",
     "file_glob": "eloundou_gpts_occ_level.csv", "granularity": "profession O*NET-SOC 2019", "keys": ("O*NET-SOC",),
     "feeds": ("robustesse_2035",), "status": "en_ligne", "sprint": "RM",
     "role": "comparaison (refonte, module 3.1) : la note GPT-4 β par profession, comparée par rangs aux autres mesures sur la page de méthode ; jamais dans le score",
     "licence": "MIT (dépôt des auteurs)", "url": "https://github.com/openai/GPTs-are-GPTs"},
    # robustesse remodel, backtest T1-p (owner upload, 2026-12-07): the Dares « portraits statistiques des métiers » (FAP-2021,
    # employment retropolated to 2004) and the FAP-2021 tree; only the employment series is planned for T1-p (a new pre-registration first)
    {"key": "dares_portraits", "title": "Dares, portraits statistiques des métiers : emploi par famille professionnelle FAP-2021 de 2004 à 2024 (rétropolé), caractéristiques, qualité de l'emploi, demandeurs d'emploi, répartition territoriale ; arborescence FAP-2021 et note de rétropolation",
     "producer": "Dares", "access": "owner_upload",
     "file_glob": ("Dynamique de l'emploi - *.xlsx", "Caractéristiques des personnes en emploi - *.xlsx",
                   "Caractéristiques des employeurs - *.xlsx", "Qualité de l'emploi - *.xlsx", "Demandeurs d'emploi - *.xlsx",
                   "Répartition territoriale - *.xlsx", "Dares_Arborescence_FAP2021*", "Dares_Note_méthodologique_rétropolation_FAP2021*"),
     "granularity": "famille professionnelle FAP-2021 (22, 86, 228 et 341 postes) × année", "keys": ("FAP-2021",),
     "feeds": ("robustesse_2035",), "status": "depose", "sprint": "RM",
     "role": "résultat du test rétrospectif T1-p (emploi par famille et par année) ; « Qualité de l'emploi » : part de CDI et salaire médian 2023-2025 par famille, lus seuls (jamais les effectifs ni 2003-2005) par la lecture par les métiers du pré-enregistrement v4, en ombre ; « évolution de la structure par statut » et « catégories employeurs » : part des non-salariés et des employeurs publics 2023-2025, citées à côté des embauches de jeunes sur les fiches métier ; les autres classeurs sont gardés pour contexte, non utilisés",
     "licence": LICENCE_OUVERTE, "url": "https://dares.travail-emploi.gouv.fr/donnees/les-portraits-statistiques-des-metiers"},
    # pre-registration v4, section 5 (owner, 2026-12-07): the ministry's own discipline of each licence title, read once through the
    # data workflow's probe (the SIES host is blocked in the sandbox); it documents the licence rules and is red team EM15's oracle.
    {"key": "sise_licence_disciplines", "title": "Principaux diplômes et formations préparés dans les établissements publics : discipline de chaque intitulé de licence LMD (rentrée 2024)",
     "producer": "MESR-SIES", "access": "owner_upload", "file_glob": "sies_licence_disciplines_2024.json",
     "granularity": "intitulé de licence LMD × grande discipline, discipline, secteur disciplinaire (effectifs inscrits, rentrée 2024)",
     "keys": ("libelle_intitule_1",), "feeds": ("robustesse_2035",), "status": "depose", "sprint": "RM",
     "role": "contrôle croisé : la discipline officielle des licences publiques sans discipline B1, base des règles de rattachement validées par le propriétaire (pré-enregistrement v4, section 5) ; export lu par la sonde du workflow de données (typ_diplome_lib = « Licence LMD », rentree = 2024)",
     "licence": LICENCE_OUVERTE,
     "url": "https://data.enseignementsup-recherche.gouv.fr/explore/dataset/fr-esr-principaux-diplomes-et-formations-prepares-etablissements-publics/"},
    # backtest T1-p, vintage material (owner upload, 2026-12-07): forecasts and exposure studies as they stood around the 2015
    # origin, and Eurostat's employment by age x ISCO-08 (pre-registration v1: a control of T2). Step 3a of v3 7 (2026-12-08):
    # Métiers 2022 Tableau B, Frey-Osborne's appendix and BMO 2015 are read into data/sources/epoque/ (robustesse_t1, red team TP).
    # owner, 2026-12-13: CSV files of the LIFT's AI trackers (HEC Paris), among them the series « offres mentionnant l'IA »
    # (share and count per month, 2019-01 to 2025-09), in data/sources/epoque/ (outside F9's top-level scan, like the era files).
    # Pre-registration 27 reads the share as a CONTROL of the adoption curve, never as its level (under 0.1 % of offers).
    {"key": "lift_offres_ia", "title": "LIFT (HEC Paris), trackers IA : offres d'emploi qui mentionnent l'IA, par mois (2019-2025), par secteur, métier ROME, zone d'emploi, taille d'entreprise et compétence",
     "producer": "LIFT, HEC Paris", "access": "owner_upload",
     "granularity": "mois × type d'IA (générative, générale, vision, langage), France ; secteur NAF, fiche ROME, zone d'emploi, taille d'entreprise",
     "keys": ("ROME", "NAF", "zone d'emploi"), "feeds": ("robustesse_2035",), "status": "depose", "sprint": "RM",
     "role": "pré-enregistrement 27, section 5 : la part mensuelle des offres qui mentionnent l'IA générative (data/sources/epoque/offres_ia_share_2026-12-13.csv) contrôle la courbe d'adoption A du module 3.3 ; elle n'en est jamais le niveau (moins de 0,1 % des offres)",
     "licence": "CC BY 4.0 (LIFT, citer la source)", "url": "https://heclift.github.io/website/ai-trackers/"},
    {"key": "t1_previsions_2015", "title": "Prévision d'époque pour l'origine 2015 : France Stratégie et Dares, « Les métiers en 2022 » (avril 2015), créations nettes et postes à pourvoir par famille FAP-87",
     "producer": "France Stratégie et Dares", "access": "owner_upload",
     "file_glob": "*Les m*tiers en 2022*.pdf",
     "granularity": "famille professionnelle FAP-2009 (87 postes), France (publication)", "keys": ("FAP-2009",),
     "feeds": ("robustesse_2035",), "status": "depose", "sprint": "RM",
     "role": "test rétrospectif T1-p : ce que les prévisions publiées en 2015 annonçaient, comparé à l'emploi observé ensuite (une pré-inscription d'abord) ; le tableau B de l'annexe (emploi 2022, créations nettes et postes à pourvoir 2012-2022 des trois scénarios, par famille) est lu dans data/sources/epoque/metiers2022_tableau_b.csv (robustesse_t1)",
     "licence": "publication publique (source citée)", "url": "https://www.strategie.gouv.fr/publications/metiers-2022"},
    # the file the owner named « France Skills forecasts up to 2025 (juin 2015) » is the 2025 edition (forecasts to 2035, April
    # 2025): read on 2026-12-07. It is NOT the vintage forecast T1-p needs; kept as context, never as the 2015 origin.
    {"key": "cedefop_note_france_2025", "title": "Cedefop, « 2025 skills forecast : France » (note pays, avril 2025, prévisions 2022-2035) ; le fichier porte à tort le nom de l'édition de juin 2015",
     "producer": "Cedefop", "access": "owner_upload", "file_glob": ("Cedefop*France Skills forecasts up to 2025*.pdf", "skills_forecast_-_france_2025.pdf"),
     "granularity": "grands groupes de professions et secteurs, France (publication)", "keys": ("ISCO-08",),
     "feeds": ("robustesse_2035",), "status": "depose", "sprint": "RM",
     "role": "contexte seulement : ce n'est pas l'édition de 2015, elle ne peut pas servir d'origine au test rétrospectif T1-p ; le fichier skills_forecast_-_france_2025.pdf est le même document (même empreinte SHA-256) sous son nom officiel",
     "licence": "publication publique (source citée)", "url": "https://www.cedefop.europa.eu/en/tools/skills-forecast"},
    # pre-registration v14 (owner upload, December 2026): where the prépa students are four years later (SIES) and the BPJEPS
    # insertion survey (INJEP), read in data/sources/epoque/ by the v14 ladder; the others were read and set aside (said).
    {"key": "sies_devenir_cpge_2025", "title": "SIES, notes d'information 2025-10, 2025-11 et 2025-14 : où sont, quatre ans après, les étudiants entrés en prépa littéraire, scientifique ou économique en 2019 (notes et classeurs « tableaux et graphiques »)",
     "producer": "Ministère de l'Enseignement supérieur (SIES)", "access": "owner_upload",
     "granularity": "voie de prépa (MPSI, PCSI, ECE, A/L, …) × établissement d'inscription quatre ans après, France", "keys": ("voie de prépa",),
     "feeds": ("robustesse_2035",), "status": "depose", "sprint": "RM",
     "role": "pré-enregistrement 14, niveau E : la feuille « Graphique 1 » des trois classeurs (data/sources/epoque/ni-sies-2025-1*-tableaux-et-graphiques*.xlsx) donne les destinations de chaque voie, lues au chiffre national InserSup de leur diplôme ; les notes PDF sont gardées à côté",
     "licence": "publication publique (source citée)", "url": "https://www.enseignementsup-recherche.gouv.fr/fr/apres-une-cpge-scientifique-7-etudiants-sur-10-poursuivent-formation-ingenieur-100293"},
    {"key": "injep_idjeps_2025", "title": "INJEP-MEDES et direction des sports, enquête IDJEPS 2025 : insertion des diplômés BPJEPS Educateur sportif ou Animateur de mai 2023 à avril 2024 (classeur d'indicateurs et note), avec le rapport 2022 sur les diplômés BPJEPS",
     "producer": "INJEP", "access": "owner_upload",
     "granularity": "spécialité Animation ou Sport (et mention pour certains indicateurs), France", "keys": ("spécialité BPJEPS",),
     "feeds": ("robustesse_2035",), "status": "depose", "sprint": "RM",
     "role": "pré-enregistrement 14, niveau E : taux d'emploi des sortants (feuille I4_1) et nature du contrat de l'emploi principal (feuille I4_6, bloc « Ensemble ») de data/sources/epoque/Donnees-BPJEPS-2025.xlsx ; la note FR_2025-08_BPJEPS.pdf et le rapport 2022 sont gardés à côté",
     "licence": "publication publique (source citée)", "url": "https://injep.fr"},
    {"key": "insee_ipc_2025", "title": "Insee, indice des prix à la consommation, base 2025, ensemble des ménages, France métropolitaine, ensemble des produits : indice mensuel (011814612), variation mensuelle (011814613) et glissement annuel (011814614), janvier 2015 à novembre 2026, révision du 11 décembre 2026",
     "producer": "Insee", "access": "owner_upload",
     "granularity": "mois, France métropolitaine", "keys": ("mois",), "feeds": ("robustesse_2035",), "status": "depose", "sprint": "RM",
     "role": "pré-enregistrement 16 : seuil gelé du critère de salaire en euros constants de 2021 (moyenne annuelle des douze indices mensuels de data/sources/epoque/serie_011814612_rev_11122026.zip ; les deux autres séries servent de contrôle)",
     "licence": "Licence Ouverte (Insee)", "url": "https://www.insee.fr/fr/statistiques/serie/011814612"},
    {"key": "dgafp_ra_2026", "title": "DGAFP, Rapport annuel sur l'état de la fonction publique, édition 2026 : fiches « Effectifs », « Caractéristiques des agents » et « Recrutements externes » (PDF et classeurs de données complémentaires)",
     "producer": "Ministère de la Transformation et de la Fonction publiques (DGAFP)", "access": "owner_upload",
     "file_glob": "ra_2026_*",
     "granularity": "versant, catégorie hiérarchique, corps ou cadre d'emplois (FPT, FPH), France", "keys": ("corps",), "feeds": ("robustesse_2035",), "status": "depose", "sprint": "RM",
     "role": "pré-enregistrement 42 : tension des familles de la fonction publique (P0Z, P1Z, P2Z, P4Z) lue dans les concours externes (figures 4 et 7 du classeur FPT, séries de certains concours)",
     "licence": "publication publique (source citée)", "url": "https://www.fonction-publique.gouv.fr/toutes-les-publications/rapport-annuel-sur-letat-de-la-fonction-publique"},
    {"key": "dgafp_concours_familles_validee", "title": "Tableau des concours DGAFP et de leur famille de métiers, validé ligne par ligne par le propriétaire (15 décembre 2026)",
     "producer": "SupCompass (relecture du responsable du site)", "access": "owner_upload",
     "file_glob": "table-concours-familles-validee.xlsx",
     "granularity": "concours, famille FAP-2009", "keys": ("concours",), "feeds": ("robustesse_2035",), "status": "depose", "sprint": "RM",
     "role": "pré-enregistrement 42 : même fichier que docs/robustesse/table-concours-familles-validee.xlsx, gelé en docs/robustesse/table-concours-familles.csv",
     "licence": "document de travail du site", "url": None},
    {"key": "dares_mmo_di2026t2", "title": "Dares, mouvements de main-d'œuvre (DMMO/EMMO puis DSN) : données annuelles 1993-2025 et trimestrielles, publication du deuxième trimestre 2026 (version corrigée)",
     "producer": "Dares", "access": "owner_upload",
     "file_glob": ("Dares_Données annuelles_Mouvements de main-doeuvre_*", "Dares_Données trimestrielles-Mouvements de main-doeuvre_*"),
     "granularity": "secteur d'activité (17 postes) x taille d'établissement, France, salariés", "keys": ("secteur",), "feeds": ("robustesse_2035",), "status": "depose", "sprint": "RM",
     "role": "lue le 15 décembre 2026 : embauches et fins de contrat par SECTEUR, pas par métier ; ne peut pas nourrir le stock d'une famille de métiers (module 3.4) ; aucun chiffre repris",
     "licence": "publication publique (source citée)", "url": "https://dares.travail-emploi.gouv.fr"},
    {"key": "metiers2030_publications", "title": "France Stratégie et Dares, « Les métiers en 2030 » : rapport national, rapport régional, synthèse et dossier de presse (2022), et le tableau des départs et créations de quinze métiers",
     "producer": "France Stratégie, Dares", "access": "owner_upload",
     "file_glob": ("Dares_m*tiers_en_2030.pdf", "Les m*tiers en 2030*.pdf", "M*tier 2030 - Synth*.pdf", "Cr*ations.csv"),
     "granularity": "famille professionnelle FAP-87, région, France", "keys": ("fap",), "feeds": ("robustesse_2035",), "status": "depose", "sprint": "RM",
     "role": "documents de la source déjà lue par les modules 3.3 et 3.4 (postes à pourvoir, départs, créations par famille) ; référence pour la demande de tableaux sur mesure à la Dares ; aucun nouveau chiffre repris",
     "licence": "publication publique (source citée)", "url": "https://www.strategie.gouv.fr"},
    {"key": "sies_pass_las_2025", "title": "SIES, note flash 2025-31 : parcours et réussite des étudiants en première année d'études de santé (PASS et L.AS)",
     "producer": "Ministère de l'Enseignement supérieur (SIES)", "access": "owner_upload",
     "granularity": "PASS, L.AS, France", "keys": ("parcours",), "feeds": ("robustesse_2035",), "status": "depose", "sprint": "RM",
     "role": "lue puis écartée par le pré-enregistrement 14 (data/sources/epoque/nf-sies-2025-31-*) : aucune insertion publique des études de santé qui suivent la PASS ; aucun chiffre repris",
     "licence": "publication publique (source citée)", "url": "https://www.enseignementsup-recherche.gouv.fr/fr/parcours-et-reussite-des-etudiants-en-premiere-annee-d-etudes-de-sante-les-resultats-de-la-session-100432"},
    {"key": "sies_diplomes_2023", "title": "SIES, note d'information 2025-13 : les diplômes délivrés en 2023 (note et classeur)",
     "producer": "Ministère de l'Enseignement supérieur (SIES)", "access": "owner_upload",
     "granularity": "type de diplôme, France", "keys": ("type de diplôme",), "feeds": ("robustesse_2035",), "status": "depose", "sprint": "RM",
     "role": "contexte seulement (data/sources/epoque/ni-sies-2025-13-*) ; aucun chiffre repris par le pré-enregistrement 14",
     "licence": "publication publique (source citée)", "url": None},
    {"key": "igac_insertion_culture_2025", "title": "Inspection générale des affaires culturelles, « L'insertion professionnelle des jeunes diplômés de l'enseignement supérieur Culture » (rapport, décembre 2025)",
     "producer": "Ministère de la Culture (IGAC)", "access": "owner_upload",
     "granularity": "enseignement supérieur Culture, France (publication)", "keys": ("école",), "feeds": ("robustesse_2035",), "status": "depose", "sprint": "RM",
     "role": "lu puis écarté par le pré-enregistrement 14 (data/sources/epoque/Rapport Insertion professionnelle.pdf) : aucun chiffre par école (secret statistique), aucune mesure de l'emploi stable",
     "licence": "publication publique (source citée)", "url": "https://www.culture.gouv.fr/espace-documentation/rapports/l-insertion-professionnelle-des-jeunes-diplomes-de-l-enseignement-superieur-culture"},
    {"key": "bmo_2015", "title": "Pôle emploi, enquête Besoins en main-d'œuvre 2015 (données consolidées par bassin et métier)",
     "producer": "Pôle emploi", "access": "owner_upload", "file_glob": "bmo_donnees_consolidees_2015.zip",
     "granularity": "métier BMO (code FAP-2009 à 5 caractères) × bassin d'emploi, France entière", "keys": ("FAP-2009",),
     "feeds": ("robustesse_2035",), "status": "depose", "sprint": "RM",
     "role": "test rétrospectif T1-p, origine 2015 : les intentions d'embauche d'époque, sommées sur les bassins par métier dans data/sources/epoque/bmo2015_metiers.csv (robustesse_t1) ; valeurs redressées, non masquées ; lue par la sonde du workflow de données le 8 décembre 2026 (adresse donnée par data.gouv.fr)",
     "licence": LICENCE_OUVERTE, "url": "https://www.data.gouv.fr/datasets/561fa564c751df4f2acdbb48"},
    {"key": "cedefop_note_france_2015", "title": "Cedefop, « France: Skills forecasts up to 2025 » (note pays, prévisions de 2015, 2013-2025)",
     "producer": "Cedefop", "access": "owner_upload", "file_glob": "France Skills forecasts up to 2025 - 2015.pdf",
     "granularity": "France : 9 grands groupes de professions (ISCO-08 à 1 chiffre), 6 secteurs (publication, chiffres dans les graphiques)", "keys": ("ISCO-08",),
     "feeds": ("robustesse_2035",), "status": "depose", "sprint": "RM",
     "role": "test rétrospectif T1-p, origine 2015 : la vraie prévision Cedefop d'époque, mais seulement la répartition des postes à pourvoir 2013-2025 (création + remplacement) entre les 9 grands groupes, lue sur un graphique ; aucune croissance par profession détaillée : elle ne peut que compléter « Les métiers en 2022 » au niveau des grands groupes, jamais le remplacer",
     "licence": "publication publique (source citée)", "url": "https://www.cedefop.europa.eu/en/tools/skills-forecast"},
    {"key": "cedefop_rapport_annuel_2015", "title": "Cedefop, Rapport annuel 2015 (rapport d'activité de l'agence, 2016)",
     "producer": "Cedefop", "access": "owner_upload", "file_glob": "Cedefop Annual Report 2015.pdf",
     "granularity": "Union européenne (publication)", "keys": ("pays",), "feeds": ("robustesse_2035",), "status": "depose", "sprint": "RM",
     "role": "contexte seulement : le rapport d'activité ne contient pas les prévisions par pays ; il renvoie aux « country reports » de 2015, qui restent à obtenir pour l'origine 2015 du test T1-p",
     "licence": "publication publique (source citée)", "url": "https://www.cedefop.europa.eu/en/publications/4145"},
    {"key": "t1_etudes_exposition", "title": "Études d'exposition d'époque : Frey et Osborne (2013), « The Future of Employment », et une version courte des mêmes auteurs ; Webb (2020), l'exposition à l'IA mesurée par les brevets, et ses notes par profession",
     "producer": "C. B. Frey et M. A. Osborne (Oxford) ; M. Webb (Stanford)", "access": "owner_upload",
     "file_glob": ("Frey et Osborne 2013*.pdf", "michael_osborne.pdf", "Webb (2020)*.pdf", "exposure_by_occ1990dd_lswt2010.*",
                   "screencapture-app-notion-p-michaelwebb-*.pdf", "final_df_out.dta", "onet_to_occ1990dd.dta"),
     "granularity": "profession SOC (Frey et Osborne, 702) ; profession occ1990dd (Webb, 341, percentiles logiciel, robots, IA) ; profession O*NET-SOC (Webb, 964, notes brutes IA, logiciel, robots)",
     "keys": ("SOC", "occ1990dd", "O*NET-SOC"), "feeds": ("robustesse_2035",),
     "status": "depose", "sprint": "RM",
     "role": "test rétrospectif T1-p : mesures d'exposition publiées avant l'IA générative, comparées par rangs ; jamais dans le score. Frey et Osborne donnent leurs 702 professions en annexe ; les notes de Webb sont dans son fichier de données (341 professions occ1990dd, un fichier CSV malgré son extension .xls), qu'il faudra relier aux professions SOC puis ISCO par des tables officielles ; l'annexe de Frey et Osborne (rang, probabilité, étiquette, code SOC 2010) est lue dans data/sources/epoque/frey_osborne_2013.csv (robustesse_t1) ; ses fichiers Stata déposés le 7 décembre 2026 donnent aussi les notes brutes par profession O*NET-SOC (final_df_out.dta, 964 professions : ai_score, software_score, robot_score) et son passage O*NET-SOC → occ1990dd (onet_to_occ1990dd.dta), ce qui permet le chemin officiel O*NET → SOC → ISCO déjà utilisé pour θ ; sa page de données (capture conservée) les dit provisoires (« work in progress ») et n'indique aucune licence",
     "licence": "publication publique (source citée)", "url": "https://www.oxfordmartin.ox.ac.uk/publications/the-future-of-employment"},
    {"key": "eurostat_lfs_age_isco", "title": "Eurostat, enquête sur les forces de travail : personnes en emploi par sexe, âge, profession (ISCO-08) et niveau d'études (lfsa_egised), structure SDMX de lfsa_egais, et extraits de lfsa_eisn2 (profession × activité) et lfsa_egai2d (profession ISCO à 2 chiffres)",
     "producer": "Eurostat", "access": "owner_upload",
     "file_glob": ("estat_lfsa_egised*.tsv.gz", "ESTAT_LFSA_EGAIS_*.xml", "lfsa_eisn2__custom_*.xlsx", "lfsa_egai2d__custom_*.xlsx"),
     "granularity": "pays × année × sexe × âge (20-64, 15 ans ou plus) × ISCO-08 (2 chiffres) × CITE", "keys": ("ISCO-08",),
     "feeds": ("robustesse_2035",), "status": "depose", "sprint": "RM",
     "role": "contrôle du test T2 (pré-inscription v1) : il ne peut que rendre T2 non concluant ; l'extrait lfsa_eisn2 déposé le 7 décembre 2026 est la vue par défaut (15 ans ou plus, toutes professions, pays × 2015-2025) : sans tranche d'âge ni profession, il ne sert pas encore au contrôle ; l'extrait lfsa_egai2d du même jour garde « toutes professions », et ce tableau ne publie que des âges larges (15-64, 15-74, 20-64, 15 ans ou plus) : aucune tranche jeune par profession à 2 chiffres ; le tableau public qui croise une tranche jeune (15-24, 25-49) et la profession est lfsa_egais, à 1 chiffre seulement",
     "licence": "CC BY 4.0 (politique de réutilisation d'Eurostat)", "url": "https://ec.europa.eu/eurostat/databrowser/view/lfsa_egised/default/table"},
    {"key": "onet_soc2019_soc2018", "title": "Passages O*NET-SOC 2019 → SOC 2018 (O*NET) et SOC 2010 ↔ SOC 2018 (BLS)",
     "producer": "O*NET Resource Center / U.S. Bureau of Labor Statistics", "access": "owner_upload",
     "file_glob": ("2019_to_SOC_Crosswalk.xlsx", "soc_2010_to_2018_crosswalk.xlsx"),
     "granularity": "profession O*NET-SOC 2019 / SOC", "keys": ("O*NET-SOC", "SOC 2018", "SOC 2010"), "feeds": ("taches_ia",),
     "status": "en_ligne", "sprint": 15, "role": "passage", "licence": "CC BY 4.0 / domaine public",
     "url": "https://www.bls.gov/soc/2018/crosswalks_used_by_agencies.htm"},
    {"key": "anthropic_aei", "title": "Anthropic Economic Index (juin 2026) : usage observé de Claude par tâche O*NET (fichiers bruts)",
     "producer": "Anthropic", "access": "owner_upload", "file_glob": "data_documentation_claude_ai.zip",
     "granularity": "profession O*NET (soc_occupation, mai 2026, Claude.ai, monde) ; grands groupes SOC en secours", "keys": ("O*NET-SOC",),
     "feeds": ("taches_ia", "robustesse_2035"), "status": "en_ligne", "sprint": "R2035",
     "role": "usage observé d'un seul outil : part augmentation / automatisation par profession (robustesse 2035)", "licence": "CC BY 4.0", "url": "https://huggingface.co/datasets/Anthropic/EconomicIndex"},
    {"key": "cedefop_skills_forecast_2026", "title": "Cedefop, Skills Forecast 2026 : emploi et besoins de remplacement par métier (ISCO-08 à 2 chiffres) et qualification, 2015-2035, par pays",
     "producer": "Cedefop", "access": "owner_upload", "file_glob": "cedefopskillsforecast2026.zip",
     "granularity": "pays × 40 groupes de métiers ISCO-08 à 2 chiffres (France incluse), un scénario de base", "keys": ("isco_2d_code",),
     "feeds": ("robustesse_2035",), "status": "en_ligne", "sprint": "R2035",
     "role": "demande future 2035 (robustesse) : la croissance de l'UE-27 remplace la française pour les groupes touchés par la rupture 2021 de l'enquête Emploi (règle du propriétaire)",
     "licence": "CC BY 4.0", "url": "https://www.cedefop.europa.eu/en/tools/skills-forecast"},
    {"key": "oecd_ai_exposure_2026", "title": "OCDE (2026), AI Papers n° 59 : mesure d'exposition à l'IA (AI Capability Gap Index) par profession O*NET, avec un scénario « +1 niveau cognitif »",
     "producer": "OCDE", "access": "owner_upload", "file_glob": "OECD AI Capability Gap Index_public data.xlsx",
     "granularity": "profession O*NET-SOC (879), 9 domaines de capacités", "keys": ("O*NET-SOC",), "feeds": ("robustesse_2035",),
     "status": "en_ligne", "sprint": "R2035",
     "role": "contrôle croisé (propriétaire, 2026-11-17) : notion et échelle différentes de l'OIT (corrélation 0,02 sur 414 groupes ISCO), donc jamais dans l'exposition ; les RANGS des deux mesures sont comparés (écart > 15 points = confiance plus basse) et le scénario « +1 niveau cognitif » règle l'exposition du scénario S1",
     "licence": "CC BY 4.0 (OCDE)", "url": "https://doi.org/10.1787/f3da0f0a-en"},
    {"key": "esco_v121_fr", "title": "ESCO v1.2.1 : classification (professions, compétences, dont l'étiquette « verte »), français, CSV",
     "producer": "Commission européenne (ESCO)", "access": "owner_upload", "file_glob": "ESCO dataset - v1.2.1 - classification - fr - csv.zip",
     "granularity": "profession ESCO et compétence", "keys": ("ISCO-08", "code ESCO"), "feeds": ("robustesse_2035",),
     "status": "en_ligne", "sprint": "R2035",
     "role": "contrôle (propriétaire, 2026-11-17) : la part des compétences « vertes » publiée par groupe ISCO à 4 chiffres est affichée à côté du scénario S3, jamais dans le score ni la confiance ; S3 reste la variante bas-carbone officielle de Métiers 2030",
     "licence": "ESCO (Commission européenne), réutilisation autorisée avec mention", "url": "https://esco.ec.europa.eu/fr/use-esco/download"},
    {"key": "passages_us_isco", "title": "Passages vers ISCO-08 : BLS ISCO-08 ↔ SOC 2010, ESCO ↔ O*NET (et ESCO ↔ NACE, non utilisé)",
     "producer": "BLS / Commission européenne (ESCO)", "access": "owner_upload",
     "file_glob": ("ISCO_SOC_Crosswalk.xls", "ONET_(Occupations)*.csv", "ESCO-NACE*.xlsx"),
     "granularity": "profession", "keys": ("SOC 2010", "O*NET-SOC", "ISCO-08"), "feeds": ("taches_ia",), "status": "en_ligne", "sprint": 15,
     "role": "source", "licence": "domaine public / CC BY 4.0", "url": "https://www.bls.gov/soc/soccrosswalks.htm"},
    {"key": "ia_classeurs_retravailles", "title": "Classeurs IA retravaillés (exposition OIT/FMI, passage Eloundou, AEI par tâche) : contrôle croisé seulement, jamais affichés",
     "producer": "classeurs retravaillés par l'éditeur du site", "access": "owner_upload",
     "file_glob": ("Exposition_IA_ISCO08_*", "Eloundou_SOC_ISCO08_*", "AEI_2026-06_*", "aei_2026-06-26_*", "README_AI_exposure*"),
     "granularity": "ISCO-08 / tâche O*NET", "keys": ("ISCO-08", "O*NET-SOC"), "feeds": ("taches_ia",), "status": "depose", "sprint": 15,
     "role": "contrôle croisé", "licence": "CC BY 4.0 (sources d'origine)", "url": None},
    # owner upload, 2026-11-28 (GitHub web); used since model 2027.3 (owner, 2026-11-28): the index per ROME sheet is a rank
    # cross-check of the OIT exposure, the CDI hiring trends by age a plain fact of the job page, the studies listed on /robustesse
    {"key": "lift_ia_metiers", "title": "Métiers exposés à l'IA générative : données ouvertes du LIFT (HEC Paris), indice par fiche ROME 4.0, embauches en CDI par âge et profession (Dares), et veille des études (novembre 2026)",
     "producer": "LIFT (HEC Paris) : Bergeaud, Bertheau, Bunel, Degos et Palladino (2026) ; embauches Dares (mouvements de main-d'œuvre) ; veille de l'éditeur du site",
     "access": "owner_upload", "file_glob": ("ia-metiers.zip", "VEILLE_IA_METIERS.md"),
     "granularity": "fiche ROME 4.0 / profession Insee (PCS)", "keys": ("ROME", "PCS"), "feeds": ("taches_ia", "robustesse_2035"),
     "status": "en_ligne", "sprint": "IA-LIFT",
     "role": "contrôle croisé (propriétaire, 2026-11-28) : l'indice par fiche ROME est comparé à l'exposition OIT par le RANG du métier (écart > 15 points = confiance plus basse), jamais dans l'exposition ni le score ; les embauches en CDI par âge sont un fait affiché à côté, hors calcul",
     "licence": "CC BY 4.0 (selon le README du dépôt LIFT)", "url": "https://heclift.github.io/website/ai-trackers/metiers-exposes/"},
)

ACCESS = ("ods", "download", "owner_upload", "planned")
STATUS = ("en_ligne", "prevu", "depose")


def globs(s: dict) -> tuple:
    """The file pattern(s) of an owner-uploaded source."""
    g = s.get("file_glob")
    return () if not g else (g,) if isinstance(g, str) else tuple(g)


def public_view() -> list[dict]:
    """What the "Sources" page shows: no internal dataset keys."""
    keep = ("key", "title", "producer", "access", "granularity", "feeds", "status", "sprint", "role", "licence", "url")
    return [{k: s.get(k) for k in keep} for s in SOURCES]


# ---------------------------------------------------------------- « Sources des données » on « Qualité des données » (2026-12-30)
MESR, EDUC = "le ministère de l'Enseignement supérieur", "le ministère de l'Éducation nationale"
# the online sources a visitor reads, in the page's order: group, then (key, name, published by, used for, period). Plain words: the
# register's titles are written for developers. No period = it moves with the data: `PERIODES` reads it in the warehouse, never typed
FICHES = (
    ("Admission sur Parcoursup", (
        ("parcoursup", "Résultats de Parcoursup par formation", MESR, "les candidats, les admis et les taux d'accès", None),
        ("specialites", "Spécialités des bacheliers généraux sur Parcoursup", MESR, "la page « Spécialités »", None),
        ("cartographie", "Carte des formations Parcoursup", MESR, "la liste, l'adresse et le lien de chaque formation", None),
        ("etablissements", "Principaux établissements d'enseignement supérieur", MESR, "relier une formation à son établissement", "liste en cours"),
        ("fiches_parcoursup", "Fiches des formations sur Parcoursup", "Parcoursup et chaque formation", "les critères du jury, les attendus, les frais et les portes ouvertes", None),
        ("fiches_parcoursup_profil", "Chiffres « selon mon profil » des fiches Parcoursup", "Parcoursup", "le taux d'accès et les moyennes par type de bac", None),
        ("rapports_publics_parcoursup", "Rapports publics des jurys", "Parcoursup ; copies anciennes : Internet Archive",
         "ce que les jurys ont regardé et les résultats par bac", None),
        ("calendrier_parcoursup", "Calendrier officiel de Parcoursup", MESR, "les dates de la page « Calendrier »", "année 2026-2027"),
        ("licence_portail_sante", "Page officielle sur la Licence Portail Santé", "Parcoursup", "les explications sur les études de santé", "rentrée 2027"))),
    ("Réussite, poursuite d'études et emploi", (
        ("reussite_licence", "Réussite et passage en licence", MESR, "la réussite en licence et les réorientations", "résultats de 2024"),
        ("reussite_but", "Réussite en BUT", MESR, "la réussite en BUT et la suite des études", "résultats de 2024"),
        ("reussite_master", "Réussite en master à l'université", MESR, "la réussite en master et la suite des études", "résultats de 2024"),
        ("reussite_bts", "Réussite en BTS", MESR, "la part des élèves de BTS qui obtiennent le diplôme", "élèves entrés en BTS en 2022"),
        ("monmaster", "MonMaster : candidatures et admissions", MESR, "les masters possibles après une licence", None),
        ("insersup", "InserSup : emploi des diplômés", MESR, "l'emploi et le salaire après l'université ou une école", None),
        ("inserjeunes", "InserJeunes : emploi après un BTS", f"{EDUC} et le ministère du Travail", "l'emploi et la poursuite d'études après un BTS", None),
        ("cereq_generation", "Enquête Génération du Céreq", "le Céreq", "l'emploi trois et six ans après le diplôme", "jeunes sortis d'études en 2017"))),
    ("Portes ouvertes", (
        ("onisep_structures", "Établissements de l'Onisep", "l'Onisep", "les dates de portes ouvertes", "liste en cours"),
        ("sites_etablissements", "Sites des établissements", "les lycées, les universités et les écoles", "les dates de portes ouvertes absentes de l'Onisep", "pages en cours"),
        ("sites_concours", "Sites de six concours d'écoles", "les organisateurs des concours", "les dates des réunions d'information", "pages en cours"))),
    ("Vivre et payer ses études", (
        ("crous_logement", "Logements des Crous", "le réseau des Crous", "les résidences proches et leurs loyers", "liste en cours"),
        ("crous_restauration", "Restaurants des Crous", "le réseau des Crous", "les restaurants universitaires proches", "liste en cours"),
        ("carte_loyers", "Carte des loyers", "le ministère de la Transition écologique", "le loyer d'un petit logement, commune par commune", "2025"),
        ("communes_geo", "Communes de France", "l'État (direction du numérique)", "les distances entre deux communes", "liste en cours"),
        ("aides_etudiantes", "Pages officielles sur les aides", f"Service-public et {MESR}", "les bourses, les aides et les droits d'inscription", None),
        ("ove_cdv2023", "Enquête sur les conditions de vie des étudiants", "l'Observatoire national de la vie étudiante", "les dépenses moyennes par mois", "2023"),
        ("sncf_tarifs_tgv", "Tarifs des TGV", "SNCF Voyageurs", "le prix d'un trajet en train", "tarifs en cours à la lecture"),
        ("sncf_gares", "Gares de voyageurs", "SNCF Gares & Connexions", "la gare la plus proche", "liste en cours"),
        ("prix_carburants", "Prix des carburants", "le ministère de l'Économie", "le coût d'un trajet en voiture", "30 jours avant la lecture"))),
    ("Lycées", (
        ("ips_lycees", "Indice de position sociale des lycées", EDUC, "situer votre lycée", None),
        ("ival_lycees", "Résultats des lycées au bac", EDUC, "les résultats de votre lycée", None))),
    ("Métiers et salaires", (
        ("onisep", "Fiches formations et métiers de l'Onisep", "l'Onisep", "les pages métiers et les métiers après une formation", "fichiers de septembre et novembre 2026"),
        ("rome_arbo", "Répertoire des métiers", "France Travail", "les noms des métiers", "octobre 2026"),
        ("dares_fap", "Familles de métiers", "le ministère du Travail (Dares)", "relier un métier à sa famille", "édition 2021"),
        ("insee_pcs_isco", "Professions et catégories sociales", "l'Insee", "relier un métier aux autres listes de métiers", "édition 2020"),
        ("insee_salaires_prive_pcs", "Salaires dans le secteur privé", "l'Insee", "le salaire moyen par métier", None),
        ("insee_salaires_public_pcs", "Salaires dans la fonction publique", "l'Insee", "le salaire moyen par métier", None),
        ("insee_pcs_nomenclatures", "Anciennes listes de professions", "l'Insee", "relier un salaire à un métier", "éditions 2003 et 2017"),
        ("insee_pcs_titres", "Titres de métiers de chaque profession", "l'Insee", "relier 63 métiers à leur propre profession", "éditions 2017 et 2020"),
        ("armees_soldes", "Salaires des militaires", "le ministère des Armées (Observatoire économique de la défense)", "le salaire moyen des officiers, des sous-officiers et des militaires du rang", "2023"),
        ("gendarmerie_soldes", "Salaires des gendarmes", "le ministère des Armées (Observatoire économique de la défense)", "le salaire moyen des officiers et des sous-officiers de la gendarmerie", "2022"),
        ("igf_igj_droit", "Rapport sur les professions du droit", "le ministère de la Justice, pour deux inspections : celle des finances (ministère de l'Économie) et celle de la justice",
         "le revenu des notaires et de quatre autres professions à leur compte", "2024, rapport de février 2026"),
        ("bmo", "Besoins en main-d'œuvre", "France Travail ; tableau remis en forme par SupCompass", "les projets d'embauche par métier", None),
        ("metiers_2030", "Les métiers en 2030", "France Stratégie et le ministère du Travail (Dares)", "les postes à pourvoir d'ici 2030", "édition 2022"))),
    ("Avenir des métiers, Robustesse 2035", (
        ("rome_tags", "Étiquettes des métiers", "France Travail", "repérer les métiers réglementés ou en transition", "octobre 2026"),
        ("rome4_competences", "Compétences par métier", "France Travail", "comparer les compétences des métiers", "version non connue"),
        ("rncp_france_competences", "Répertoire des diplômes et des titres", "France Compétences", "relier un diplôme à des métiers", "édition du 18 novembre 2026"),
        ("oit_genai", "Métiers et IA générative", "l'Organisation internationale du travail", "mesurer les tâches que l'IA peut faire", "2025"),
        ("onet_complementarite", "Conditions de travail par métier, États-Unis", "le ministère américain du Travail", "mesurer la part humaine d'un métier", "version non connue"),
        ("eloundou_gpts", "Étude « GPTs are GPTs »", "Eloundou et trois autres chercheurs", "comparer les mesures sur l'IA", "2024"),
        ("onet_soc2019_soc2018", "Tables de passage des métiers américains", "le ministère américain du Travail",
         "relier les études américaines aux métiers français", "éditions 2010, 2018 et 2019"),
        ("anthropic_aei", "Usage de l'IA Claude par tâche", "Anthropic", "observer où l'IA est déjà utilisée", "édition du 26 juin 2026"),
        ("cedefop_skills_forecast_2026", "Prévisions d'emploi en Europe", "le Cedefop, agence européenne", "l'emploi prévu par grand groupe de métiers",
         "2015 à 2035, édition 2026"),
        ("oecd_ai_exposure_2026", "Métiers et capacités de l'IA", "l'OCDE", "comparer les mesures sur l'IA", "2026"),
        ("esco_v121_fr", "Compétences européennes par métier", "la Commission européenne", "repérer les compétences liées à l'écologie", "version 1.2.1"),
        ("passages_us_isco", "Tables entre métiers américains, européens et internationaux", "le ministère américain du Travail et la Commission européenne",
         "relier les listes de métiers entre elles", "version non connue"),
        ("lift_ia_metiers", "Métiers exposés à l'IA générative", "HEC Paris (LIFT) ; embauches : ministère du Travail",
         "comparer les mesures sur l'IA et suivre les embauches des jeunes", "novembre 2026"))),
)

# the day the owner's files entered the repository: the only commit of each path in its WHOLE history (GitHub, read on 2026-12-30; a
# shallow clone gives its own edge instead). Files replaced later take the day of the new ones
DEPOTS = {
    "reussite_licence": "2026-11-01", "reussite_but": "2026-11-01", "reussite_master": "2026-11-01", "cereq_generation": "2026-11-02",
    "onisep": "2026-11-05", "metiers_2030": "2026-11-05", "dares_fap": "2026-11-05", "insee_pcs_isco": "2026-11-05", "rome_tags": "2026-11-05",
    "bmo": "2026-11-05", "oit_genai": "2026-11-05", "onet_complementarite": "2026-11-05", "anthropic_aei": "2026-11-05", "passages_us_isco": "2026-11-05",
    "rome_arbo": "2026-11-06", "onet_soc2019_soc2018": "2026-11-06", "ove_cdv2023": "2026-11-15", "cedefop_skills_forecast_2026": "2026-11-17",
    "oecd_ai_exposure_2026": "2026-11-17", "esco_v121_fr": "2026-11-17", "lift_ia_metiers": "2026-11-28", "eloundou_gpts": "2026-12-06",
    "licence_portail_sante": "2026-12-22",
}

# two licences were spelled in four ways: one short name each, else the register's own words
LICENCES = {LICENCE_OUVERTE: "Licence Ouverte 2.0", "Licence Ouverte v2.0": "Licence Ouverte 2.0", ODBL: "ODbL 1.0", "ODbL (Open Database License)": "ODbL 1.0",
            "CC BY 4.0 (OCDE)": "CC BY 4.0", "CC BY 4.0 (selon le README du dépôt LIFT)": "CC BY 4.0", "MIT (dépôt des auteurs)": "MIT"}

# key: (the values that carry the years, the words before one year, before several)
PERIODES = {
    "parcoursup": ("SELECT DISTINCT session FROM core.formation_year", "campagne ", "campagnes "),
    "specialites": ("SELECT DISTINCT session FROM core.specialites", "", ""),
    "cartographie": ("SELECT max(carto_session) FROM core.cartographie UNION SELECT max(carto_session) FROM core.carto_nouvelle", "carte ", "cartes "),
    "fiches_parcoursup": ("SELECT DISTINCT session FROM core.fiche_grille", "campagne ", "campagnes "),
    "fiches_parcoursup_profil": ("SELECT DISTINCT annee FROM core.fiche_profil", "campagne ", "campagnes "),
    "rapports_publics_parcoursup": ("SELECT DISTINCT session FROM core.rapport", "campagne ", "campagnes "),
    "monmaster": ("SELECT DISTINCT session FROM core.monmaster", "", ""),
    "insersup": ("SELECT DISTINCT promo FROM core.insersup", "diplômés de ", "diplômés de "),
    "inserjeunes": ("SELECT DISTINCT annee FROM core.inserjeunes_bts", "sortants de ", "sortants de "),
    "aides_etudiantes": ("SELECT json_extract_string(data, '$.bourse.annee') FROM core.aides", "année ", "année "),
    "ips_lycees": ("SELECT max(rentree) FROM ref.lycee", "année ", "année "),
    "ival_lycees": ("SELECT DISTINCT session FROM ref.lycee_ival", "session ", "sessions "),
    "insee_salaires_prive_pcs": ("SELECT DISTINCT annee FROM core.salaire_pcs WHERE secteur = 'prive'", "", ""),
    "insee_salaires_public_pcs": ("SELECT DISTINCT annee FROM core.salaire_pcs WHERE secteur = 'public'", "", ""),
    "bmo": ("SELECT DISTINCT annee FROM core.bmo_metier", "", ""),
}


def _essai(f):
    """f(), or None when this source cannot be read: it then has no date or no period, never a guessed one."""
    import duckdb
    try:
        return f()
    except duckdb.OutOfMemoryException:                   # never an answer without it, kept a day by the CDN
        raise
    except Exception:  # noqa: BLE001  one source, never the others
        return None


def _periode(con, sql: str, un: str, des: str) -> str | None:
    vals = [str(r[0]) for r in con.execute(sql).fetchall() if r[0] is not None]
    if len(vals) == 1 and re.fullmatch(r"\d{4}-\d{4}", vals[0]):                       # one school year, as printed
        return un + vals[0]
    ans = sorted({int(y) for v in vals for y in re.findall(r"\d{4}", v)})
    if not ans:
        return None
    if len(ans) > 2 and ans[-1] - ans[0] == len(ans) - 1:
        return f"{des}{ans[0]} à {ans[-1]}"
    return un + str(ans[0]) if len(ans) == 1 else f"{des}{', '.join(map(str, ans[:-1]))} et {ans[-1]}"


def periodes(con) -> dict:
    """{key: the years the served data covers}, for the sources whose period moves with it."""
    return {k: p for k, a in PERIODES.items() if (p := _essai(lambda: _periode(con, *a)))}


def _jour(t) -> str:
    """The day of a stored stamp: « 2026-12-30T15:44:48 » or « 20261230154448 »; anything else is refused."""
    t = str(t)
    return date.fromisoformat(f"{t[:4]}-{t[4:6]}-{t[6:8]}" if re.match(r"\d{8}", t) else t[:10]).isoformat()


def _entre(stamps) -> dict | None:
    js = sorted(_jour(t) for t in stamps if t)
    return {"du": js[0], "au": js[-1]} if js else None


def lectures(con, textes=None, calendrier=None) -> dict:
    """{key: {"du", "au"}}: the days we read the version shown of each source we fetch ourselves (« du » None: only the last one is
    told). `textes`: the file beside the warehouse; `calendrier`: the folder of the calendar's fetch log. The day of a VERSION: a file
    read again unchanged keeps its first day, so never « dernière vérification »."""
    from . import calendrier as CALR
    from . import jpo as JPO
    from . import rapports as RP
    from . import transports as TR
    un = lambda q: con.execute(q).fetchone()  # noqa: E731

    def voisin(table: str, q: str):                       # a table of the warehouse (tests) or of the file beside it
        try:
            con.execute(f"SELECT 1 FROM core.{table} LIMIT 0")
            return con.execute(q.replace("{p}", "core.")).fetchone()
        except Exception as e:  # noqa: BLE001
            if type(e).__name__ == "OutOfMemoryException" or textes is None:
                raise
        return RP._texts_con(str(textes), textes.stat().st_mtime_ns).cursor().execute(q.replace("{p}", "")).fetchone()

    out = {}
    manifest = _essai(lambda: json.loads(un("SELECT value FROM meta.build WHERE key = 'manifest'")[0]))
    for s in SOURCES:                                     # the oldest of a source's files: all of them were read since that day
        if isinstance(manifest, dict) and s.get("datasets"):
            j = _essai(lambda: _entre(m["fetched_at"] for d in s["datasets"] if (m := manifest.get(d)) and m.get("fetched_at")))
            out[s["key"]] = j and {"du": j["du"], "au": j["du"]}
    out["fiches_parcoursup"] = _essai(lambda: _entre(un("SELECT min(lu_le), max(lu_le) FROM core.fiche_grille")))
    out["rapports_publics_parcoursup"] = _essai(lambda: {"du": None, "au": _jour(un("SELECT max(capture) FROM core.rapport WHERE source = 'live'")[0])})
    out["aides_etudiantes"] = _essai(lambda: _entre([un("SELECT json_extract_string(data, '$.lu_le') FROM core.aides")[0]]))
    out["onisep_structures"] = _essai(lambda: _entre(voisin("jpo_date", "SELECT min(as_of), max(as_of) FROM {p}jpo_date WHERE source = 'onisep' AND latest")))
    # a site that no longer answers keeps the dates read before: its last successful reading is then older than every « ok »
    out["sites_etablissements"] = _essai(lambda: _entre(voisin("jpo_site", """SELECT min(j), max(j) FROM (
        SELECT checked AS j FROM {p}jpo_site WHERE status = 'ok' UNION ALL
        SELECT as_of FROM {p}jpo_date d WHERE source IN ('site', 'site_agenda') AND latest
          AND NOT EXISTS (SELECT 1 FROM {p}jpo_site s WHERE s.uai = d.uai AND s.status = 'ok' AND s.checked >= d.as_of))""")))
    out["sites_concours"] = _essai(lambda: _entre(voisin("jpo_concours_site", "SELECT min(checked), max(checked) FROM {p}jpo_concours_site WHERE status = 'ok'")))
    if out["sites_concours"]:                             # one day for six sites: those that did not answer are named beside it
        rates = _essai(lambda: voisin("jpo_concours_site", "SELECT list(concours) FROM {p}jpo_concours_site WHERE status <> 'ok'")[0]) or []
        out["sites_concours"]["non_lus"] = [c[1] for c in JPO.CONCOURS if c[0] in rates]
    trajets = _essai(lambda: TR.payload(con)["lu_le"]) or {}
    for k, f in (("sncf_tarifs_tgv", "tarifs_tgv"), ("sncf_gares", "gares"), ("prix_carburants", "carburants")):
        out[k] = _essai(lambda: _entre([trajets[f]]))
    out["calendrier_parcoursup"] = _essai(lambda: _entre(v["fetched"] for v in CALR.versions(calendrier or CALR.DIR)))
    for s in SOURCES:
        if s.get("lu_le"):
            out[s["key"]] = _entre([s["lu_le"]])
    return {k: v for k, v in out.items() if v}


def registre(con=None, textes=None, calendrier=None) -> list[dict]:
    """/api/sources: the ONLINE sources in the page's order, each with its plain words, its period and its day of reading. Without a
    warehouse the list stands, without the dates and periods read there."""
    from . import jpo as JPO
    vues = {r["key"]: r for r in public_view() if r["status"] == "en_ligne"}
    lus, per = (lectures(con, textes, calendrier), periodes(con)) if con is not None else ({}, {})
    out = []
    for groupe, fiches in FICHES:
        for key, nom, publie, sert, periode in fiches:
            r = vues.pop(key)
            out.append({**r, "groupe": groupe, "nom": nom, "publie": publie, "sert": sert, "periode": per.get(key) or periode, "lu": lus.get(key),
                        "depose_le": DEPOTS.get(key), "licence_courte": LICENCES.get(r["licence"], r["licence"]),
                        "liens": [{"nom": c[1], "url": c[3]} for c in JPO.CONCOURS] if key == "sites_concours" else []})
    if vues:
        raise LookupError(f"online sources without plain words: {sorted(vues)}")
    return out


def adresse(key: str) -> str:
    """The address of one source of the register."""
    return next(s["url"] for s in SOURCES if s["key"] == key)


def is_odbl(s: dict) -> bool:
    lic = s.get("licence") or ""
    return "ODbL" in lic or "Open Database License" in lic


def data_license_md() -> str:
    """DATA-LICENSE.md at the repository root (red team 2 Dec 2026, PR T1), written from this register only: a test fails when
    the committed file differs. The databases the repository publishes (data/*.duckdb) hold tables derived from ODbL sources:
    those are offered under the ODbL 1.0 (share-alike), every other figure keeps its producer's licence; the source is cited."""
    live = [s for s in SOURCES if s["status"] == "en_ligne"]
    odbl = [s for s in live if is_odbl(s)]
    lines = [
        "# Data licence",
        "",
        "<!-- Generated from suptracker/suptracker/sources.py (`data_license_md`): edit the register, never this file. -->",
        "",
        "The source code of SupCompass and the data it serves are two different things. This file is about the data:",
        "the databases this repository publishes (`suptracker/data/suptracker.duckdb`, `suptracker/data/rapport_textes.duckdb`,",
        "`suptracker/data/sources_brutes.duckdb`) and the figures the site shows.",
        "",
        "## Tables derived from ODbL sources",
        "",
        "The databases contain tables derived from the following sources, published under the Open Database License (ODbL) 1.0.",
        "Those derived tables are made available under the same licence, the ODbL 1.0",
        "(https://opendatacommons.org/licenses/odbl/1-0/): you may reuse them if you cite the source and share any database you",
        "derive from them under the ODbL.",
        "",
    ]
    lines += [f"- **{s['title']}** ({s['producer']}){' — ' + s['url'] if s.get('url') else ''}" for s in odbl]
    lines += [
        "",
        "Two small tables outside the databases are extracts of Onisep's job sheets, under the ODbL as well:",
        "`suptracker/data/metiers/salaires_debutant.csv` (its sentences on a beginner's salary, quoted word for word) and",
        "`suptracker/data/metiers/soldes_metiers.csv` (the words that give a military job its rank).",
        "",
        "## Every other source",
        "",
        "Every other figure keeps the licence of its producer, listed below (most are under the Licence Ouverte / Open Licence 2.0",
        "of Etalab: reuse is free when the source and the date of the last update are cited). SupCompass adds no restriction.",
        "The licence of the two workbooks of the ministry of the Armed Forces (Ecodef Statistiques n° 239 and 266) was read in the legal notice of",
        "defense.gouv.fr on 31 December 2026: their pages on data.gouv.fr say « notspecified ».",
        "",
        "| Source | Producer | Licence |",
        "|---|---|---|",
    ]
    cell = lambda t: str(t).replace("|", "/").replace("\n", " ")  # noqa: E731
    lines += [f"| {cell(s['title'])} | {cell(s['producer'])} | {cell(s['licence'])} |" for s in live if not is_odbl(s)]
    lines += [
        "",
        "## What is not data",
        "",
        "Quoted official texts (Parcoursup fiches and jury reports, service-public.gouv.fr pages, the Parcoursup calendar) are",
        "quoted with their link and date of reading; they remain their authors' texts. E-mail addresses and phone numbers",
        "published by formations on their public Parcoursup fiches, jury reports, ranking criteria and open-day pages are kept as",
        "published so students can reach formations, unless removed on request via `/contact` (`suptracker/coordonnees.py`,",
        "`RETIRES`, as described on `/confidentialite`).",
        "",
    ]
    return "\n".join(lines)
