# Robustesse 2035 — pré-enregistrement, version 0

Déposé le 6 décembre 2026 dans le dépôt public de SupCompass. L'empreinte SHA-256 de ce fichier est publiée sur la page
« Comment on calcule la robustesse 2035 » (`/robustesse`). Une version suivante ne remplace jamais celle-ci : elle s'ajoute, avec
sa propre empreinte, et dit ce qui change.

Ce document fixe, **avant toute estimation**, ce que la refonte de la robustesse 2035 doit mesurer, contre quoi elle sera
comparée et à quelles conditions elle sera publiée ou retirée. Il suit le cahier des charges de la refonte (sections 2, 4 et
4.5). Rien de ce qui est fixé ici ne peut être changé après l'ouverture des données qu'il protège.

## 1. Ce qui est déjà mesuré : la référence

La référence est le modèle publié aujourd'hui : version 2027.3 pour les métiers, 2027.9-f pour les formations. Deux mesures
portent sur elle seule. Elles ne demandent aucune donnée nouvelle, et leurs règles sont fixées ici avant leur publication.

### 1.1 Diagnostics 1.8 (seuils d'alerte)

| Diagnostic | Calcul | Alerte |
| --- | --- | --- |
| Redondance des projections | Corrélation de rangs (Spearman) entre Cedefop et « Les métiers en 2030 », par famille professionnelle (FAP-87) ; Cedefop lu par les liens officiels ROME → ISCO-08 de la famille | > 0,8 |
| Dimension de la demande | Part de la première composante principale des trois termes de demande (matrice des corrélations) | > 70 % |
| Poids effectifs | Indice de premier ordre corr(x, R)² et part de variance w·cov(x, R)/var(R) de chaque terme, contre son poids nominal | écart > 10 points |
| Redondance de l'optionalité | Spearman entre diversité des débouchés et compétences transférables | > 0,7 |
| Données manquantes | Score de chaque formation avec et sans son insertion publiée, à métiers identiques | écart moyen > la plus étroite des trois classes intérieures |

### 1.2 Test de stabilité T3

- **Objet :** le niveau en cinq classes (10/20/40/20/10 %) du scénario central, pour chaque métier noté et chaque formation
  notée sur ses propres débouchés, et son rang.
- **Perturbations :** 5 000 tirages par famille, graine 2027.
  - Poids : loi de Dirichlet centrée sur les poids nominaux. Sa concentration donne au plus grand poids un coefficient de
    variation de 25 % : c ≈ 10,6 pour 58/42. Les trois étages sont tirés ensemble et séparément : métier (IA, demande),
    demande (Cedefop, Métiers 2030, BMO), formation (métiers, diversité).
  - Retrait d'une source à la fois : Cedefop, Métiers 2030, BMO, et la part d'augmentation (AEI, remplacée par sa moyenne).
  - Indice d'exposition remplacé par celui de l'OCDE, puis par celui du LIFT, en gardant le rang du métier dans cet indice.
  - Normalisation : min-max, centrage-réduction, rangs.
  - Tables de passage : un tirage parmi les codes ISCO-08 de chaque métier, en proportion de leur nombre d'intitulés.
- **Critère du cahier des charges :** au moins 90 % des unités dans la même classe, au plus 1 % à deux classes d'écart.
- **Garde-fou :** les perturbations ne sont lues que si le recalcul redonne les scores publiés à 0,15 point près.
- **Lecture :** la stabilité n'est pas la validité. Un classement constant réussirait ce test. T3 est nécessaire, jamais
  suffisant, et ne compte que si T1 est réussi.

## 2. Ce que le nouveau modèle estimera

| Estimand | Unité | Définition | Horizon |
| --- | --- | --- | --- |
| E1a | Formation × profil d'entrée | Probabilité d'être en emploi durable et de niveau cohérent après la sortie | 30 mois (24 de CAP à BTS) |
| E1b | Idem | E1a et salaire net en équivalent temps plein au moins égal à un seuil fixe par niveau, en euros constants, gelé | Idem |
| E2 | Métier | Probabilité, pour un salarié de 25 à 54 ans en CDI, d'une reconversion subie (6 mois sans emploi, ou autre famille et autre employeur avec au moins 10 % de salaire réel en moins) | 5 ans |
| E3 | Métier | Variation du logarithme du salaire horaire réel médian, à structure d'âge constante | 5 ans |

Règles fixes :

- **Emploi durable :** CDI, titulaire de la fonction publique, ou non-salarié actif depuis 12 mois.
- **Niveau cohérent :** table gelée. Bac+5 : cadres. Bac+2 et bac+3 : professions intermédiaires ou plus. CAP et bac :
  employés et ouvriers qualifiés ou plus.
- **Intention de traiter :** E1 porte sur les entrants. L'abandon et la réorientation font partie du résultat.
- **Probabilité conditionnelle, pas valeur ajoutée :** E1 ne mesure pas l'effet causal de la formation.
- **Emploi hors champ :** E1 est donné avec deux bornes (compté comme échec, puis comme succès).
- **Hors horizon :** au-delà de 5 ans d'études (médecine, doctorat), seules les fiches métier sont publiées.

## 3. Tests externes et concurrents

| Test | Concurrents | Métrique | Succès |
| --- | --- | --- | --- |
| T1 Backtest (origines 2007, 2012, 2015) | Tendance prolongée ; projection publiée seule ; Cedefop seul ; poids égaux ; référence reconstituée | CRPS, Brier, rangs, calibration | Gain de CRPS positif au seuil unilatéral de 5 % contre chaque concurrent, toutes origines réunies ; rangs non inférieurs ; calibration non rejetée |
| T2 Prévision glissante 2022-2026 | Modèle saisonnier sectoriel sans exposition ; référence sur les rangs | Erreur à 4 trimestres hors échantillon | Gain significatif à l'intérieur des secteurs |
| T2 bis Placebos | — | Tests d'équivalence, marge 0,12 point de logarithme | Tous équivalents à zéro ; sinon l'effet de l'IA est déclaré non identifié |
| T3 Stabilité | Référence sous les mêmes perturbations | Changements de classe et de rang | ≥ 90 % même classe ; ≤ 1 % à deux classes ; moitié moins de changements que la référence |
| T4 Prévisions horodatées | Tendance ; référence sur les rangs | CRPS annuel cumulé | Supériorité deux exercices de suite |

Règles de comparaison :

- **Métriques de rang pour tous :** corrélation de Spearman avec le réalisé, aire sous la courbe pour « l'emploi du métier
  recule », réalisé moyen par décile de score.
- **Loi prédictive attribuée :** un concurrent sans loi propre en reçoit une par régression isotonique du résultat sur son
  score, estimée sur des données antérieures à l'origine.
- **Pas de comparaison hors objet :** dans T2 et T4, la référence n'est comparée que sur l'ordre.
- **Incertitude de T1 :** bootstrap par blocs de domaines professionnels entiers, toutes origines ensemble.
- **Effet minimal détectable de T1 :** calculé par simulation et publié **avant** l'ouverture des données postérieures aux
  origines. S'il dépasse un gain de 15 %, T1 est déclaré non concluant, ni réussi ni raté.
- **Placebos de T2 bis :**
  - traitement fictif fin 2017 puis fin 2018, fenêtre close au 4ᵉ trimestre 2019 ;
  - exposition permutée 5 000 fois entre métiers d'une même famille ;
  - indices d'automatisation antérieurs (exposition témoin) ;
  - embauches des 50 ans et plus (résultat témoin).
- **Tendances préalables :** bornes de Rambachan et Roth avec M̄ = 1.

## 4. Gel et publication

- **Avant chaque estimation :** l'architecture, les a priori et les hyperparamètres du module concerné sont ajoutés à ce
  document dans une nouvelle version, avec leur empreinte, avant d'ouvrir les données qu'ils concernent.
- **Données d'époque de T1 :** n'utiliser que les publications parues avant la fin de l'année d'origine. Leurs dates de parution
  sont vérifiées et listées dans la version qui gèle T1.
- **À chaque édition :** les lois prédictives des jalons sont gelées et leur empreinte publiée.
- **Chaque année :** un tableau compare l'algorithme, la référence et la tendance sur les réalisations nouvelles, avec le
  diagramme de calibration.

## 5. Critères de retrait

La publication des classes est suspendue, et seules les données observées restent affichées, si l'une de ces conditions est
remplie deux exercices de suite :

- l'algorithme ne bat pas la tendance prolongée (gain de CRPS non significatif au seuil unilatéral de 5 %) ;
- sa couverture est rejetée par le test par blocs.

## 6. Décisions du propriétaire encore ouvertes

Elles doivent être prises, et ajoutées dans une version suivante, **avant tout changement de ce qu'un élève lit** :

1. Le vocabulaire des probabilités affichées (E1a est une probabilité sur une population, jamais une chance personnelle).
2. L'entrée de l'OCDE et du LIFT dans le facteur d'exposition (aujourd'hui de simples contrôles).
3. La fin des niveaux par quantiles forcés et des repères, remplacés par des profils frontières gelés (ELECTRE Tri-B).
4. La fin de « données insuffisantes », remplacé par un intervalle plus large.
5. Les quatre profils d'entrée publiés (bac général avec mention bien ou très bien ; bac général sans ; bac technologique ;
   bac professionnel).
6. La transition : le nouveau modèle tourne d'abord en ombre, sans rien afficher, jusqu'à la réussite de T1 et T3.

## 7. Ce que ce document n'autorise pas

Il ne change rien à ce que voient les élèves. Le modèle publié reste la version 2027.3 / 2027.9-f, jusqu'à ce que les
décisions de la section 6 soient prises et que les tests de la section 3 le permettent.
