# Robustesse 2035 — pré-enregistrement, version 12 : un chiffre pour chaque formation, avec son niveau de confiance

Déposé le 10 décembre 2026 dans le dépôt public de SupCompass. L'empreinte SHA-256 de ce fichier est publiée sur la page
« Comment on calcule la robustesse 2035 » (`/robustesse`), à côté de celles des versions 0 à 11.

Cette version **s'ajoute** aux versions 0 à 11. Elle ne change aucune règle de la version 0 ni des suivantes ; en particulier, la
couverture principale de la version 11 (part des admis dont la formation a son propre chiffre, hors CPGE, seuil 60 %) reste
calculée et publiée telle quelle.

Elle répond à une demande du propriétaire du site (10 décembre 2026) : couvrir **toutes** les formations de la dernière
campagne, CPGE comprises, chacune avec une méthode dite et un niveau de confiance clair. Elle suit le cahier des charges
(révision 109) : quand une formation n'a pas son propre chiffre, « le modèle hiérarchique du module 3.6 prend le relais, avec un
intervalle élargi » (section 2.1), et le module 3.6 est accepté sur une « calibration non rejetée » (section 5).

Tout reste en ombre. Rien de ce que lit un élève ne change. Les résultats sont rangés à côté de l'entrepôt et seule la page de
méthode les lit.

## 0. Ce qui a été vu avant ce dépôt

- **Version 11 sur l'entrepôt du 10 décembre 2026** : la couverture principale (60,2 % des admis hors CPGE), la couverture par
  filière, et le nombre de formations sans chiffre par raison (BTS : 1 749 masquées, 1 821 non rattachées, 425 à plusieurs
  lignes ; BUT : 433 masqués ; écoles d'ingénieurs : 191 non rattachées ; écoles de commerce : 189 non rattachées, 40 à deux
  types ; licences : 267 non rattachées ; IFSI, EFTS, PASS et « autres formations » : sans cellule).
- **Les filières sans cellule** : leurs groupes (`fil_lib_voe_acc`), le nombre de formations et d'admis de chacun ; pour les
  « autres formations », le type de diplôme de la carte (`carte.diplome_of`) et ses admis ; pour les CPGE, leurs 20 voies.
- **Céreq, enquête Génération 2017** (classeur déposé) : la liste des groupes de diplômes et les définitions des indicateurs
  (feuilles « Information »). **Aucune valeur** d'un indicateur n'a été lue pour ce dépôt.
- **InserSup** : la liste des types de diplôme (`type_diplome_long`). Ni les IFSI, ni les formations sociales, ni les DN MADE,
  ni le DCG n'y figurent. Pour chaque type, les promotions dont la ligne nationale publie la part d'emplois stables à 30 mois
  (2019 à 2023 pour les cinq types de la section 6.3) : leur présence seulement, pas leurs valeurs.
- **Version 4** (7 décembre 2026) : son test d'emprunt entre BTS de même intitulé (classes justes à 87,9 % contre 51,2 % pour
  la règle naïve) portait sur l'ancien indicateur ; il n'est **pas** repris ici, le test est refait sur E1.
- **Aucune** erreur d'emprunt, **aucune** prédiction du modèle et **aucune** comparaison Céreq / InserSup n'ont été calculées
  avant ce dépôt.

## 1. Unités et périmètre

- **Formation :** une formation de la dernière campagne publiée par le SIES (2025 aujourd'hui, `config.YEARS`), **CPGE
  comprises**. Son poids est son nombre d'admis (`acc_tot`) de cette campagne.
- **E1 :** la part des sortants en emploi stable, au sens de la section 2 de la version 11 (InserSup : salariés stables en France
  plus non-salariés ; InserJeunes, pour les BTS : taux d'emploi, la stabilité n'étant pas publiée).
- **Une seule source par formation :** le premier niveau de l'échelle (section 2) qui lui donne un chiffre. Un niveau supérieur
  remplace toujours un niveau inférieur ; deux chiffres ne sont jamais montrés côte à côte.

## 2. L'échelle

| Niveau | D'où vient le chiffre | Confiance |
|---|---|---|
| **A** | La cellule propre de la formation (version 11, section 2) | « élevée » à 30 mois ; « moyenne » à 18 ou 24 mois ; « réduite » à 12 mois |
| **B** | Une règle d'emprunt fixe (section 4), si son test passe | « moyenne » |
| **C** | Le modèle hiérarchique réduit du module 3.6 (section 5), si son test passe pour la famille | « réduite » |
| **D** | Le groupe de diplômes national du Céreq que la formation prépare ou vers lequel elle mène (section 6), si son test passe | « faible » |

- **Sans chiffre :** une formation qu'aucun niveau accepté ne couvre. La raison est enregistrée (niveau refusé par son test, ou
  formation hors de toute règle). L'objectif est 100 % ; il n'est pas garanti, et l'écart est publié.
- **Intervalle :** chaque chiffre des niveaux B, C et D porte un intervalle (sections 4 à 6). Le niveau A n'en porte pas : c'est
  le chiffre publié.

## 3. Niveau A

La cellule propre de la version 11, sans aucun changement : InserSup (section 2.1), InserJeunes (2.2), licence avec ses masters
(2.3), BUT de la même spécialité (2.4), écoles (2.5). L'horizon retenu donne le mot de confiance (section 2).

## 4. Niveau B : deux règles d'emprunt

### 4.1 Les règles

- **B1, BUT :** un BUT sans chiffre propre prend E1 de la ligne « tous les BUT » de la même université (identifiant Paysage), à
  18 mois sinon 12, lue par la section 2.1 de la version 11 (la variante « tous les BUT » de la version 11).
- **B2, BTS :** un BTS sans chiffre propre prend la **médiane** des E1 de niveau A des BTS de **même intitulé** (clé
  `insertion.bts_key` du libellé de la formation) dans la même académie (`acad_mies`) s'il y en a au moins 3 ; sinon dans la
  même région (`region_etab_aff`) s'il y en a au moins 3 ; sinon en France s'il y en a au moins 3 ; sinon pas de chiffre B.

### 4.2 Le test (un par règle)

- **Unités de test :** les formations de niveau A de la filière (BUT pour B1, BTS pour B2).
- **Prédiction :** la règle appliquée à l'unité comme si son chiffre propre n'existait pas (pour B2, l'unité est retirée des pairs).
- **Règle naïve :** la médiane des E1 de niveau A de la filière, l'unité retirée.
- **Mesures :** l'erreur absolue moyenne de la règle (EAM_B) et de la règle naïve (EAM_N), en points, sur les unités que la règle
  sait prédire.
- **Acceptation :** au moins 30 unités prédites et EAM_B ≤ 0,8 × EAM_N.
- **Intervalle publié :** le chiffre ± le 80ᵉ centile des erreurs absolues du test, arrondi au point supérieur, borné à [0, 100].

## 5. Niveau C : le modèle hiérarchique réduit (module 3.6)

### 5.1 Familles et données

- **Familles :** BTS ; BUT ; licence (licences et L.AS) ; écoles d'ingénieurs ; écoles de commerce. Un modèle par famille.
- **Unités d'apprentissage :** les formations de niveau A de la famille ; y = logit(E1 / 100), E1 borné à [1, 99].
- **Effet fixe :** l'horizon de la cellule (une moyenne par horizon).
- **Effets aléatoires**, chacun absent quand la famille n'a pas le champ :
  - discipline : BTS, la clé `insertion.bts_key` ; BUT, la spécialité (`poursuite.SPECIALTY_ALIASES`) ; licence, la grande
    discipline du sprint B1 ; écoles, aucune ;
  - établissement : BTS, l'UAI (`cod_uai`) ; les autres, l'identifiant Paysage (`etablissement_id_paysage`) ;
  - région : `region_etab_aff`.

### 5.2 Estimation

Rétro-ajustement déterministe, effets nuls au départ, 200 passes au plus (arrêt quand aucun effet ne bouge de plus de 10⁻⁸) :

1. effet horizon = moyenne des résidus partiels par horizon ;
2. pour chaque effet aléatoire k, dans l'ordre discipline, établissement, région : û = Σ résidus partiels / (n + λ_k), avec
   λ_k = σ² / τ²_k ;
3. σ² = moyenne des carrés des résidus ; τ²_k = max(10⁻⁴, variance des moyennes par niveau des résidus partiels − σ² × moyenne
   des 1/n par niveau).

### 5.3 Prédiction

- **Point :** ŷ = effet de l'horizon de référence de la famille (BTS 12 mois, BUT 18 mois, autres 30 mois ; à défaut l'horizon le
  plus fréquent) + les û des niveaux connus de la formation (0 pour un niveau absent de l'apprentissage).
- **Variance :** v = σ² + Σ_k [τ²_k × λ_k / (n + λ_k) si le niveau est connu, τ²_k sinon].
- **Intervalles :** ŷ ± z √v sur l'échelle logit, ramenés en pourcentage (z = 0,6745 pour 50 %, 1,2816 pour 80 %). L'intervalle
  publié est celui à 80 %.

### 5.4 Le test (un par famille)

- **Plis :** 5 plis par établissement : pli = entier(SHA-256(« 2027: » + établissement)) modulo 5.
- **Pour chaque pli :** le modèle est ajusté sans le pli, puis prédit les formations de niveau A du pli, chacune à son propre
  horizon.
- **Mesures :** couverture des intervalles à 50 % et à 80 % ; EAM du modèle ; EAM de la règle naïve (médiane des unités
  d'apprentissage de la famille hors pli).
- **Acceptation :** au moins 30 unités ; couverture à 80 % dans [0,72 ; 0,88] ; couverture à 50 % dans [0,42 ; 0,58] ;
  EAM du modèle ≤ EAM naïve.
- **Le modèle publié** est celui ajusté sur toutes les unités de la famille.

## 6. Niveau D : le groupe de diplômes national du Céreq

### 6.1 Le chiffre d'un groupe

- **Source :** Céreq, enquête Génération 2017, trois ans après la sortie (octobre 2020), le classeur déposé, groupe par
  « code ».
- **Formule :** E1_Céreq(g) = `taux_emploi` × `taux_edi` / 100. Le Céreq définit `taux_edi` parmi les jeunes en emploi : CDI,
  fonctionnaires et non-salariés, la même notion que l'emploi stable d'E1.
- **Différences dites :** autre promotion (2017), autre horizon (36 mois), emploi à l'étranger compris, groupe national et non la
  formation.

### 6.2 Le groupe de chaque formation

Une règle par filière, puis par type de diplôme de la carte pour les « autres formations ». Quand la suite des études n'est pas
connue, la formation reçoit **plusieurs** groupes : son chiffre D est alors un intervalle sans point (« entre X et Y »).

| Formation | Groupe(s) Céreq |
|---|---|
| BTS | 411 |
| BUT | 411 et 441 |
| Licence, L.AS | 441 |
| École d'ingénieurs | 523 |
| École de commerce | 522 |
| IFSI, EFTS | 420 |
| PASS | 532 et 441 (études de santé ou licence) |
| CPGE scientifique (`cereq.CPGE_SCI`) | 523 |
| CPGE ECG, ECT (`cereq.CPGE_ECO`) | 522 |
| Autre CPGE | 512 |
| Études de santé (diplômes d'État) | 420 |
| Formations d'art et de design | 512 si le titre dit « Bac + 5 » ou « DNSEP », sinon 442 |
| Certificats de spécialisation et FCIL | 321 et 411 |
| DCG | 442 |
| Diplômes d'université ou d'établissement | par le « Bac + N » du titre : N ≤ 2 → 411, N = 3 ou 4 → 441, N ≥ 5 → 511 ; sans « Bac + N » → 400 et 500 |
| Formations préparatoires à l'enseignement supérieur | 400 et 500 |
| Formations Bac + 5 | 521 |
| Sciences Po - Instituts d'études politiques | 512 |
| DEUST | 411 |
| Formation valant grade de licence ; Formations Bac + 3 ; CPES | 441 |
| C.M.I - Cursus Master en Ingénierie | 513 |
| CUPGE | 523 |
| Licence professionnelle | 431 |
| Formations aux métiers de l'hôtellerie restauration | par le « Bac + N » du titre comme ci-dessus ; sans « Bac + N » → 413 |
| Formations des écoles vétérinaires | 532 |
| Formations aux métiers du sport | 411 si le titre dit « DEJEPS » ou « DESJEPS », sinon 321 |
| Diplôme de spécialisation professionnelle | 411 |
| Tout autre type, ou une formation sans type | 400 et 500 (« lu par le niveau d'études seulement ») |

### 6.3 Le test

- **Paires comparées :** la ligne nationale InserSup de cinq types, E1 lu par la section 2.1 de la version 11 à 30 mois sur la
  **plus ancienne** promotion qui le publie, face au groupe Céreq du même diplôme :
  Licence professionnelle ↔ 431 ; Licence générale ↔ 441 ; Master LMD ↔ 511 ; Diplôme d'ingénieurs ↔ 523 ; Diplôme visé niveau
  bac + 5 grade master ↔ 522.
- **Écart :** E1_Céreq − E1_InserSup national, en points.
- **Acceptation :** |écart| ≤ 10 points pour au moins 4 des 5 paires.
- **Demi-largeur w :** le plus grand |écart| des 5 paires, arrondi au point supérieur, au moins 5 points.
- **Intervalle publié :** un groupe : E1_Céreq ± w ; plusieurs groupes : [min − w ; max + w] ; borné à [0, 100].
- **Refus :** le niveau D n'est pas montré ; les formations concernées sont « sans chiffre », la raison écrite.

## 7. Rapport de couverture

- **Couverture totale :** la part des admis de **toutes** les formations (CPGE comprises) qui ont un chiffre, et la part par niveau
  A, B, C, D.
- **Publiés à part :** la même chose hors CPGE ; par filière ; le nombre de formations sans chiffre par raison.
- **Ce qui n'est pas un seuil :** la version 12 ne fixe aucun seuil d'édition. Le seuil de la version 11 (60 % de niveau A hors
  CPGE) reste le seul.

## 8. Stockage et page

- **Module :** `robustesse_echelle.py`, version `rm12`, lancé après le socle de la version 11 et en réutilisant ses cellules.
- **Tables :** `r12_echelle` (résultats de la page : tests, couverture) et `r12_detail` (le chiffre de chaque formation, son niveau,
  son intervalle et sa confiance, compressé), à côté de l'entrepôt.
- **Lecteur :** la page de méthode seulement. Aucune page d'élève, aucune API publique.

## 9. Ce que cette version ne fait pas

- Elle ne montre rien aux élèves. Afficher l'échelle demande une décision du propriétaire et une version ultérieure.
- Elle ne classe pas les formations en cinq niveaux : c'est l'étape 3 du cahier.
- Elle n'estime ni la tension, ni l'optionalité, ni le salaire du module 3.6 complet : le modèle est **réduit** aux effets de la
  section 5.1, sans les a priori γ₁, γ₂ du cahier.
- Elle ne remplace pas le test T4 (prévision de la promotion suivante).

## 10. Nombres gelés repris des versions 0 à 11

- **Test de stabilité T3 :** 5 000 tirages, graine 2027 (graine 2028 pour le T3 confirmatoire de la version 6).
- **Garde-fou :** recalcul des scores publiés à 0,15 point près.
- **Placebos :** marge d'équivalence 0,12 point de logarithme.
- **Tendances préalables :** bornes de Rambachan et Roth avec M̄ = 1.
- **Critères de retrait :** ceux de la section 5 de la version 0.
- **Effet minimal détectable :** au-delà d'un gain de 15 %, non concluant (versions 0 et 3).
- **Socle (version 11) :** seuil de couverture 60 %, contrôle national à 0,5 point, 200 paires (graine 2027), au moins 190 « Oui ».

## 11. Ce que ce document n'autorise pas

Comme les versions précédentes, il ne change rien à ce que voient les élèves. Le modèle publié reste la version
2027.4 / 2027.11-f jusqu'aux conditions de la section 7 de la version 3.
