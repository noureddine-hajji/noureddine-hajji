# Robustesse 2035 — pré-enregistrement, version 15 : le modèle d'insertion à court terme et le test T4

Déposé le 11 décembre 2026 dans le dépôt public de SupCompass. L'empreinte SHA-256 de ce fichier est publiée sur la page
« Comment on calcule la robustesse 2035 » (`/robustesse`), à côté de celles des versions 0 à 14.

Cette version **s'ajoute** aux versions 0 à 14. Elle ne change aucune règle de la version 0 ni des suivantes. Elle suit
l'étape 2 du cahier des charges (révision 109, section 6) : « module 3.6 seul, sans projection : premières prévisions
horodatées T4 ». Elle répond à une demande du propriétaire du site (11 décembre 2026, « oui, lance l'étape 2 après la fusion »).

Elle contient deux tests du même modèle :

- **le test T4 rétrospectif**, sur les promotions 2023 et 2024 déjà publiées. Il est **exploratoire** (section 0) ;
- **le test T4 confirmatoire** : des prévisions pour la promotion suivante, gelées avec leur empreinte avant sa publication,
  jugées quand InserSup et InserJeunes la publieront.

Tout reste en ombre. Rien de ce que lit un élève ne change. Seule la page de méthode lit les résultats.

## 0. Ce qui a été vu avant ce dépôt : le test rétrospectif est exploratoire

- **Les fichiers InserSup et InserJeunes** sont lus par le site depuis les sprints 7 et 8, et le socle (version 11) a lu toutes
  leurs promotions, 2019 à 2024 pour InserSup et les cumuls 2018-2019 à 2023-2024 pour InserJeunes.
- **Pour préparer ce dépôt**, on a compté les cellules par promotion, type de diplôme et horizon, et mesuré l'erreur absolue
  moyenne de deux concurrents sur les formations d'InserSup, en points de taux d'emploi :

  | Horizon | Promotion visée | Formations | Dernier taux publié | Moyenne du type de diplôme |
  | --- | --- | --- | --- | --- |
  | 6 mois | 2023 | 2 307 | 8,65 | 11,94 |
  | 12 mois | 2023 | 2 320 | 8,52 | 10,92 |
  | 18 mois | 2023 | 2 320 | 8,63 | 10,45 |
  | 6 mois | 2024 | 2 190 | 9,32 | 11,52 |
  | 12 mois | 2024 | 2 202 | 8,04 | 10,74 |
  | 18 mois | 2024 | 2 202 | 7,86 | 10,98 |

  La moyenne des taux passés de la formation a aussi été calculée (de 7,24 à 8,72). Ce n'est pas un concurrent du cahier des
  charges ; elle ne sert à rien d'autre ici.
- **Le lien de la référence (section 4)** a été compté : 359 lignes InserSup rattachées à au moins une formation Parcoursup
  ayant un score, dont 144 unités qui ont une cellule de la promotion 2023. Aucun taux de ces cellules n'a été comparé au score.
- **Le code** a été essayé sur des données fictives, et la lecture des cellules réelles a été comptée (InserSup : de 2 337 à 2 604
  cellules par promotion et par horizon ; InserJeunes : de 3 132 à 3 715).
- **Aucun** chiffre du modèle de la section 3 n'a été calculé avant ce dépôt : ni une loi prédictive, ni un gain, ni un effet
  minimal détectable.

Les promotions visées par le test rétrospectif ont donc été vues. Ses résultats sont publiés comme exploratoires. Seul le test de
la section 6 est confirmatoire.

## 1. Ce que le test mesure

- **La grandeur prévue :** le taux d'emploi des sortants d'une formation, à 6, 12 et 18 mois, tel que la source le publie.
  - **InserSup :** taux d'emploi salarié en France + taux d'emploi non salarié (`tx_sortants_en_emploi_sal_fr_h` +
    `tx_sortants_en_emploi_non_sal_h`). La colonne de l'emploi à l'étranger est vide dans le fichier : elle n'est pas lue, et la
    page le dit.
  - **InserJeunes (BTS, lycées et CFA) :** `taux_emploi_6_mois` et `taux_emploi_12_mois`, tels quels.
- **L'unité :**
  - InserSup : (identifiant Paysage actuel, sinon Paysage ; type de diplôme ; code du diplôme ; intitulé ; secteur
    disciplinaire), lignes d'une seule promotion. Les lignes « 2022&2023 » et semblables, qui réunissent deux promotions, ne
    sont pas lues. Les lignes « tout l'établissement » (`all`) et les lignes nationales ne sont pas des unités.
  - InserJeunes : (source lycée ou CFA ; UAI ; code de formation), par cumul de deux ans.
- **Une cellule** = une unité × un horizon × une promotion (ou un cumul). Une cellule compte quand son taux est publié. Pour
  InserSup, il faut aussi au moins 20 sortants à cet horizon : c'est le seuil de diffusion du ministère.
- **La promotion visée T** et ses données d'entraînement :

  | Test | Source | Visée | Entraînement |
  | --- | --- | --- | --- |
  | Rétrospectif, année 1 | InserSup | promotion 2023 | promotions 2019 à 2022 |
  | Rétrospectif, année 1 | InserJeunes | cumul 2022-2023 | cumuls 2018-2019 à 2021-2022 |
  | Rétrospectif, année 2 | InserSup | promotion 2024 | promotions 2019 à 2023 |
  | Rétrospectif, année 2 | InserJeunes | cumul 2023-2024 | cumuls 2018-2019 à 2022-2023 |
  | Confirmatoire | InserSup | promotion 2025 | promotions 2019 à 2024 |
  | Confirmatoire | InserJeunes | cumul 2024-2025 | cumuls 2018-2019 à 2023-2024 |

  Une cellule de l'entraînement n'est lue que si sa promotion est antérieure à T, à tous les horizons. Une cellule visée n'est
  jugée que si son unité a au moins une promotion d'entraînement publiée au même horizon.
- Les cumuls d'InserJeunes se recouvrent : le cumul 2022-2023 et le cumul 2023-2024 partagent les sortants de 2023. Le dernier
  taux publié y est donc un concurrent plus fort. La page le dit et donne les résultats par source.

## 2. L'échelle

- Les taux sont lus sur l'échelle logit : z = ln(p / (100 − p)), le taux p étant borné à [0,5 ; 99,5].
- **Bruit d'échantillonnage** d'une cellule InserSup de n sortants : s² = 1 / (n × q × (1 − q)), avec q = p / 100 borné à
  [0,02 ; 0,98]. InserJeunes ne publie aucun effectif : s² = 0, ce bruit est compté dans σ² (section 3).

## 3. Le modèle (module 3.6 du cahier des charges, version publique)

Pour une source et un horizon h donnés, chaque cellule s'écrit :

z(k, t) = μ(k) + δ(type, t) + a(k) + b(k, t) + e(k, t)

- **μ(k), la mise en commun :** une régression ridge sur l'échelle logit, sur les cellules d'entraînement, avec
  - un effet du type de diplôme, non pénalisé ;
  - des effets de la discipline (secteur disciplinaire d'InserSup ; pour InserJeunes, le groupe NSF lu dans les chiffres 4 à 6
    du code de formation), de l'établissement (Paysage ou UAI) et de la région, pénalisés ;
  - pour InserJeunes, le « type » est le BTS en lycée ou le BTS en apprentissage (CFA) ;
  - une pénalité λ choisie dans {1 ; 3 ; 10 ; 30 ; 100}, par validation en laissant de côté la dernière promotion
    d'entraînement (la pénalité qui donne la plus petite erreur quadratique est gardée ; égalité = la plus grande).
- **δ(type, t), le choc de l'année :** la moyenne des résidus de la régression pour ce type de diplôme et cette promotion. Pour la
  promotion visée, δ est inconnu : sa prévision est la moyenne des δ passés du type, et sa variance v_δ est la variance de ces
  δ passés (au moins deux promotions, sinon v_δ = la variance de tous les δ passés de la source et de l'horizon).
- **a(k), l'effet de la formation :** loi normale de variance τ².
- **b(k, t), l'effet formation × promotion :** loi normale de variance σ². Il porte la dépendance entre les horizons d'une même
  promotion.
- **e(k, t) :** le bruit d'échantillonnage s² (section 2).
- **Estimation de τ² et σ² :** par les moments, sur les résidus r = z − μ − δ des cellules d'entraînement :
  - σ² = variance intra-formation des résidus moins la moyenne des s², bornée à 0,001 au moins ;
  - τ² = variance des moyennes des formations moins la moyenne de (σ² + s²) / nombre de promotions, bornée à 0,001 au moins.
- **Loi de a(k) sachant le passé :** normale, de précision P = 1/τ² + Σ 1/(σ² + s²) et de moyenne (Σ r / (σ² + s²)) / P.
- **Loi prédictive de la cellule visée :** normale sur l'échelle logit, de moyenne μ(k) + δ̂ + â(k) et de variance 1/P + σ² +
  s²(T) + v_δ, où s²(T) prend le dernier effectif publié de l'unité. Elle est rendue en **2 000 tirages** (graine 2027), puis
  ramenée en taux.
- **Ce que la version publique n'a pas** (dit sur la page) :
  - la composition des admis (type de bac, mention, boursiers) : elle n'existe que pour les diplômes accessibles après le bac, et
    les masters et licences professionnelles, l'essentiel d'InserSup, n'en ont pas ;
  - la tension du marché du travail : elle demande l'API France Travail (étapes 3 et 4) ; il n'y a donc ni γ₁ ni γ₂ ;
  - l'estimation commune de tous les horizons : chaque horizon est estimé à part, et l'effet b ne lie pas les horizons entre eux ;
  - le salaire : ce n'est pas l'objet de T4.

## 4. Les concurrents

Le cahier des charges en nomme trois. Chacun reçoit une loi, pour être jugé par les mêmes scores.

- **C1, le dernier taux publié de la formation**, au même horizon.
- **C2, la moyenne du type de diplôme** : la moyenne des taux de toutes les cellules d'entraînement du même type et du même
  horizon.
- **La loi de C1 et de C2 :** leur valeur plus leurs propres erreurs, mesurées sur la transition précédente (prévoir T − 1 avec
  les promotions avant T − 1), par type de diplôme et horizon, lissées par un noyau gaussien de largeur de Silverman. Rendue en
  2 000 tirages, graine 2027. Une transition précédente sans au moins 30 erreurs mesurées prend les erreurs de toute la source
  à cet horizon.
- **C3, la référence (le modèle publié 2027.4 / 2027.11-f), sur les rangs seulement** : elle ne prévoit pas un taux. Son score
  est le score national rangé (`score_national` de `r35_formation`). Une unité InserSup reçoit la médiane des scores des formations
  Parcoursup que le socle (version 11) rattache à sa ligne (même identifiant Paysage, type, code du diplôme et intitulé). On compare
  la corrélation de Spearman (rangs moyens en cas d'égalité) entre ce score et le taux réalisé, et la même corrélation pour la
  moyenne de la loi du modèle, sur les mêmes cellules. Moins de 30 cellules rattachées : la comparaison n'est pas calculée, et la
  page le dit. Cette comparaison est publiée ; elle ne décide pas.

## 5. Les scores et la règle de décision

- **Score principal : le CRPS** (en points de taux), calculé sur les 2 000 tirages : CRPS = moyenne |X − y| − ½ moyenne |X − X'|,
  par la formule des tirages triés.
- **Gain** contre un concurrent c : G = 1 − CRPS moyen du modèle / CRPS moyen de c, sur les cellules jugées des deux.
- **Score logarithmique :** densité de chaque loi au taux réalisé, par un noyau gaussien sur les tirages (largeur de Silverman),
  bornée à 10⁻⁶. Il est publié, il ne décide pas.
- **Calibration :** couverture des intervalles centraux à 50 % et à 80 %, avec un intervalle de confiance à 95 % par bootstrap
  par établissement. « Non rejetée » quand la valeur nominale est dans cet intervalle. L'histogramme des PIT (10 classes) est
  publié.
- **Inférence :** bootstrap par blocs d'établissements (Paysage ou UAI), 2 000 rééchantillonnages, graine 2027 pour le test
  rétrospectif, graine 2028 pour le test confirmatoire. Toutes les cellules d'un établissement entrent ou sortent ensemble, toutes
  sources et tous horizons confondus.
- **Réussite d'une année :** contre C1 **et** contre C2, la borne inférieure unilatérale à 5 % du gain (5e centile du bootstrap)
  est positive, toutes sources et tous horizons réunis.
- **Réussite du test :** deux années de suite réussies, comme le cahier des charges le demande. Les résultats par source et par
  horizon sont publiés ; ils ne décident pas.
- **Effet minimal détectable, avant toute loi visée :** sur la transition précédant la première année du test (viser 2022 avec
  2019 à 2021 ; pour InserJeunes, le cumul 2021-2022 avec les cumuls précédents), on calcule l'écart-type bootstrap ET du gain du
  modèle contre C1, par la même procédure. L'effet minimal détectable vaut 2,486 × ET (5 % unilatéral, puissance 80 %). Il est
  écrit dans `docs/robustesse/edm-t4.json`, son empreinte est publiée dans son propre enregistrement, **avant** que le test ne soit
  lancé. Au-delà d'un gain de 15 %, le test est déclaré **non concluant**, ni réussi ni raté (règle des versions 0 et 3).
- **Une seule exécution.** Le test rétrospectif est lancé une fois, par un script, et son résultat est écrit dans
  `docs/robustesse/t4-resultat.json`. Il n'est jamais relancé ; une autre règle est une nouvelle version.

## 6. Le test confirmatoire

- Les lois de la promotion 2025 d'InserSup et du cumul 2024-2025 d'InserJeunes sont calculées par la section 3 sur toutes les
  données publiées le 11 décembre 2026, et écrites dans `docs/robustesse/t4-previsions-2025.json` (quantiles 1 à 99 de chaque
  cellule, et la graine). Son empreinte est publiée dans son propre enregistrement. Le fichier n'est jamais réécrit.
- Il sera jugé, avec les règles de la section 5 et la graine 2028, à la première construction de l'entrepôt qui contient la
  promotion 2025 d'InserSup **et** le cumul 2024-2025 d'InserJeunes. Le jugement est rangé et n'est jamais refait. Une source
  publiée seule attend l'autre.
- La deuxième année du test confirmatoire sera la promotion 2026, gelée de la même façon par une version ultérieure.
- **Règle de retrait du cahier des charges :** si le modèle ne bat pas le dernier taux publié deux années de suite, la
  publication des classes est suspendue ; seules les données observées restent affichées. Le modèle n'étant pas publié, cette
  règle s'appliquera à son éventuelle publication.

## 7. Stockage et page

- Le module `robustesse_t4.py` (version t4-0) calcule ; les scripts écrivent les trois fichiers JSON ; la construction de
  l'entrepôt ne réestime rien. La page de méthode lit les fichiers et n'importe pas numpy.
- La page dit : ce qui est prévu, les trois concurrents, le statut exploratoire du test rétrospectif, l'effet minimal détectable,
  les gains et leurs intervalles, la calibration, ce que la version publique n'a pas (section 3), et la date attendue du jugement
  confirmatoire.

## 8. Ce que cette version ne fait pas

- Elle ne montre rien aux élèves et ne change aucun niveau.
- Elle ne prévoit ni l'horizon 2035, ni l'effet de l'IA : le cahier des charges le dit, T4 « ne valide ni l'horizon 2035 ni le
  terme d'IA ».
- Elle ne prévoit pas les formations sans chiffre publié (prépas, PASS, IFSI…) : T4 ne juge que des taux publiés.

## 9. Nombres gelés repris des versions 0 à 14

- **Test de stabilité T3 :** 5 000 tirages, graine 2027 (graine 2028 pour le T3 confirmatoire de la version 6).
- **Garde-fou :** recalcul des scores publiés à 0,15 point près.
- **Placebos :** marge d'équivalence 0,12 point de logarithme.
- **Tendances préalables :** bornes de Rambachan et Roth avec M̄ = 1.
- **Critères de retrait :** ceux de la section 5 de la version 0.
- **Effet minimal détectable :** au-delà d'un gain de 15 %, non concluant (versions 0 et 3).
- **Socle (version 11) :** seuil de couverture 60 %, contrôle national à 0,5 point, 200 paires (graine 2027), au moins 190 « Oui ».
- **Échelle (version 12) :** B au moins 30 unités et 0,8 fois l'erreur naïve ; C 5 plis par établissement (graine « 2027: »), au
  moins 30 unités ; D 4 paires sur 5 à 10 points, demi-largeur au moins 5 points.
- **Échelle (version 13) :** C couverture à 80 % au moins 0,72, à 50 % au moins 0,42 ; D corrigé de l'écart médian, demi-largeur
  = le plus grand reste laissé de côté, au moins 5 points ; confirmation par Génération 2021 par diplôme, que le Céreq annonce pour
  décembre 2027.
- **Échelle (version 14) :** niveau E gardé quand sa demi-largeur est au plus 12 points.

## 10. Ce que ce document n'autorise pas

Comme les versions précédentes, il ne change rien à ce que voient les élèves. Le modèle publié reste la version
2027.4 / 2027.11-f jusqu'aux conditions de la section 7 de la version 3.
