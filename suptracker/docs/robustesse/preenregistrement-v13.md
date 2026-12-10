# Robustesse 2035 — pré-enregistrement, version 13 : l'échelle de confiance jusqu'à 100 % des formations

Déposé le 10 décembre 2026 dans le dépôt public de SupCompass. L'empreinte SHA-256 de ce fichier est publiée sur la page
« Comment on calcule la robustesse 2035 » (`/robustesse`), à côté de celles des versions 0 à 12.

Cette version **s'ajoute** aux versions 0 à 12. Elle ne change aucune règle de la version 0 ni des suivantes. En particulier,
l'échelle de la version 12 reste calculée et publiée telle quelle, avec ses tests et sa couverture (72 % des admis) : la version
13 est une **seconde** échelle, calculée à côté.

Elle répond à une demande du propriétaire du site (10 décembre 2026, « oui, lance le pré-enregistrement 13 ») : couvrir
**toutes** les formations de la dernière campagne, CPGE comprises, chacune avec une méthode dite et un niveau de confiance clair.

Tout reste en ombre. Rien de ce que lit un élève ne change. Les résultats sont rangés à côté de l'entrepôt et seule la page de
méthode les lit.

## 0. Ce qui a été vu avant ce dépôt : cette version est exploratoire

Les trois changements de cette version ont été choisis **après** avoir vu les résultats de la version 12 sur l'entrepôt du
10 décembre 2026. Ses tests ne sont donc pas des tests de confirmation ; la page le dit à côté de chaque résultat. Ce qui a été vu :

- **Niveau B :** les deux règles refusées (B1 : erreur 11,34 points contre 12,48 pour la règle naïve ; B2 : 8,85 contre 9,30).
- **Niveau C, par famille :** BTS accepté (couvertures 0,799 et 0,515) ; BUT accepté (0,794 et 0,508) ; licence refusée avec des
  couvertures **trop hautes** (0,939 et 0,616) et une erreur plus petite que la règle naïve (7,96 contre 8,70) ; écoles
  d'ingénieurs refusées de la même façon (0,893 et 0,634 ; 5,03 contre 5,12) ; écoles de commerce non testées (23 formations).
- **Niveau D :** les cinq écarts Céreq − InserSup : licence professionnelle + 6,236 ; licence générale + 19,241 ; master
  + 16,860 ; diplôme d'ingénieur + 12,607 ; école de commerce + 21,228. Une seule paire dans la marge de 10 points.
- **La présence d'un chiffre Céreq** pour chacun des groupes de la section 6.2 de la version 12.
- **Le test du niveau D corrigé (section 4.3) a été calculé à la main** à partir de ces cinq écarts avant ce dépôt : 4 paires
  sur 5 dans la marge, la licence professionnelle en dehors. Ce test n'est donc qu'une description ; seul celui de la
  section 4.4 sera une confirmation.
- **N'ont pas été calculés** avant ce dépôt : le modèle des écoles réunies (section 3) et aucune prédiction de la version 13.

## 1. Ce qui ne change pas

- Le périmètre, les unités, E1 et la règle « une seule source par formation » : version 12, section 1.
- Le niveau A : version 12, section 3.
- Le niveau B : version 12, section 4, règles, test et seuils inchangés.
- Le modèle du niveau C : version 12, sections 5.1 à 5.3, pour le BTS, le BUT et la licence (familles, effets, estimation,
  prédiction, intervalle publié à 80 %).
- Les groupes Céreq de chaque formation : version 12, section 6.2, inchangés.
- Les mots de confiance : A « élevée », « moyenne » ou « réduite » selon l'horizon ; B « moyenne » ; C « réduite » ; D « faible ».

## 2. Changement 1 : le test du niveau C refuse un modèle trop sûr, plus un modèle trop prudent

- **Raison :** un intervalle qui contient plus de valeurs publiées qu'annoncé est trop large, donc prudent ; il ne trompe pas le
  lecteur sur la précision. La version 12 refusait aussi ce cas.
- **Acceptation (remplace la version 12, section 5.4) :** au moins 30 unités ; couverture à 80 % **au moins 0,72** ; couverture à
  50 % **au moins 0,42** ; EAM du modèle ≤ EAM naïve. Il n'y a plus de borne haute.
- **Plis, mesures, modèle publié :** inchangés (version 12, section 5.4).

## 3. Changement 2 : les écoles d'ingénieurs et de commerce forment une seule famille

- **Raison :** les écoles de commerce sont trop peu nombreuses pour être testées seules (23 formations de niveau A pour un
  minimum de 30).
- **Famille « écoles » :** les formations des filières « Ecole d'Ingénieur » et « Ecole de Commerce ». Elle remplace les deux
  familles « écoles d'ingénieurs » et « écoles de commerce » de la version 12.
- **Effets aléatoires :** discipline = la filière (« Ecole d'Ingénieur » ou « Ecole de Commerce ») ; établissement =
  l'identifiant Paysage ; région = `region_etab_aff`. Horizon de référence : 30 mois.
- **Estimation, prédiction et test :** ceux des sections 5.2 et 5.3 de la version 12 et de la section 2 ci-dessus.

## 4. Changement 3 : le niveau D est corrigé de l'écart moyen entre le Céreq et InserSup

### 4.1 Raison

Le Céreq compte l'emploi à trois ans, à l'étranger compris, sur une autre promotion ; il est plus haut qu'InserSup sur les cinq
paires de la version 12. Ce décalage commun est retiré ; ce qui reste d'écart sert à élargir l'intervalle.

### 4.2 Le chiffre

- **Écart de chaque paire :** écart_k = E1_Céreq − E1_InserSup national, les cinq paires de la version 12, section 6.3.
- **Correction :** δ = la **médiane** des cinq écarts.
- **Chiffre D d'un groupe :** E1_D(g) = E1_Céreq(g) − δ, borné à [0, 100].
- **Plusieurs groupes :** comme la version 12, un intervalle sans point.

### 4.3 Le test (validation croisée « une paire laissée de côté »)

- **Pour chaque paire k :** δ₋k = la médiane des quatre **autres** écarts ; résidu r_k = écart_k − δ₋k.
- **Acceptation :** |r_k| ≤ 10 points pour au moins 4 des 5 paires (le seuil de la version 12, inchangé).
- **Demi-largeur w :** le plus grand |r_k| des 5 paires, arrondi au point supérieur, au moins 5 points.
- **Intervalle publié :** un groupe : E1_D ± w ; plusieurs groupes : [min des E1_D − w ; max des E1_D + w] ; borné à [0, 100].
- **Refus :** le niveau D n'est pas montré ; la raison est écrite.

### 4.4 Le test de confirmation, plus tard

Quand le Céreq publiera l'enquête Génération 2021 **par groupe de diplômes** (le classeur au même format que celui de 2017), la
correction δ de cette version sera appliquée **sans être recalculée** aux groupes 2021 des cinq paires, face aux lignes
nationales InserSup de la promotion 2021 à 30 mois. Le test de la section 4.3 (4 paires sur 5 à 10 points) est alors confirmatoire.
Tant que ce classeur n'est pas déposé, la page écrit « en attente de Génération 2021 par diplôme ».

## 5. Rapport de couverture

Celui de la version 12, section 7, calculé pour cette seconde échelle : part des admis de toutes les formations (CPGE comprises)
qui ont un chiffre, par niveau ; la même chose hors CPGE ; par filière ; les formations sans chiffre par raison. L'objectif est
100 % ; il n'est pas garanti, et l'écart est publié.

## 6. Stockage et page

- **Module :** `robustesse_echelle13.py`, version `rm13`, lancé juste après l'échelle de la version 12 et sur les mêmes entrées.
- **Tables :** `r13_echelle` (résultats de la page) et `r13_detail` (le chiffre de chaque formation, son niveau, son intervalle et
  sa confiance, compressé), à côté de l'entrepôt.
- **Lecteur :** la page de méthode seulement. Elle montre les deux échelles, la version 12 d'abord, et dit que la version 13 a
  été choisie après avoir vu les résultats de la version 12.

## 7. Ce que cette version ne fait pas

- Elle ne montre rien aux élèves.
- Elle ne remplace pas l'échelle de la version 12, qui reste publiée.
- Elle ne change pas les groupes Céreq des formations : un groupe mal choisi reste mal choisi ; la confiance « faible » le dit.
- Elle ne classe pas les formations en cinq niveaux et ne remplace pas le test T4.

## 8. Nombres gelés repris des versions 0 à 12

- **Test de stabilité T3 :** 5 000 tirages, graine 2027 (graine 2028 pour le T3 confirmatoire de la version 6).
- **Garde-fou :** recalcul des scores publiés à 0,15 point près.
- **Placebos :** marge d'équivalence 0,12 point de logarithme.
- **Tendances préalables :** bornes de Rambachan et Roth avec M̄ = 1.
- **Critères de retrait :** ceux de la section 5 de la version 0.
- **Effet minimal détectable :** au-delà d'un gain de 15 %, non concluant (versions 0 et 3).
- **Socle (version 11) :** seuil de couverture 60 %, contrôle national à 0,5 point, 200 paires (graine 2027), au moins 190 « Oui ».
- **Échelle (version 12) :** B au moins 30 unités et 0,8 fois l'erreur naïve ; C 5 plis par établissement (graine « 2027: »), au
  moins 30 unités ; D 4 paires sur 5 à 10 points, demi-largeur au moins 5 points.

## 9. Ce que ce document n'autorise pas

Comme les versions précédentes, il ne change rien à ce que voient les élèves. Le modèle publié reste la version
2027.4 / 2027.11-f jusqu'aux conditions de la section 7 de la version 3.
