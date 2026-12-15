# Robustesse 2035 — pré-enregistrement, version 44 : le critère du stock nourri par « Les métiers en 2022 »

Déposé le 15 décembre 2026 dans le dépôt public de SupCompass. L'empreinte SHA-256 de ce fichier est publiée sur la page
« Comment on calcule la robustesse 2035 » (`/robustesse`), à côté de celles des versions 0 à 43.

Cette version **s'ajoute** aux versions 0 à 43. Elle ajoute une troisième lecture du critère du stock du module 3.4, décidée par le
propriétaire le 15 décembre 2026 (« Préparer le 44 ») : les entrées et les départs de chaque famille viennent de « Les métiers en
2022 » (France Stratégie et Dares, avril 2015), la prévision publiée pour la période testée, au lieu de « Les métiers en 2030 »
(2019-2030). Les lectures des versions 39 et 43 restent publiées telles quelles ; aucun de leurs fichiers n'est réécrit. Tout reste
en ombre : la porte de la version 2 est fermée (version 26). Rien de ce que lit un élève ne change.

## 0. Journal des écarts

| Élément | Avant ou après lecture | Date | Ce qui avait été vu |
| --- | --- | --- | --- |
| Les entrées et les départs du stock tirés de « Les métiers en 2022 » (scénario central), pas de « Les métiers en 2030 » | après lecture | 15 décembre 2026 | les calculs des versions 39 (43 % des familles à 10 % près en 2024) et 43 (48 %) ; le diagnostic : les postes à pourvoir de « Les métiers en 2030 » sont une moyenne prévue pour 2019-2030, appliquée à 2015-2024 ; le tableau B de « Les métiers en 2022 » est dans le dépôt depuis la version 5 (test T1) ; aucune reconstitution du stock n'a été calculée avec lui |
| Le passage des familles de « Les métiers en 2022 » aux 81 familles | après lecture des codes | 15 décembre 2026 | la liste des codes des deux tableaux : 79 familles identiques, deux familles regroupées (D0Z+D3Z, F0Z+F1Z+F2Z+F3Z) que le tableau B publie en paires (« D0Z-D3Z », « F0Z-F1Z », « F2Z-F3Z ») ; aucun nombre lu |

Tout ce que cette version mesure sur 2015-2024 est donc **exploratoire** : ces années ont été lues avant le dépôt (versions 39 et
43). Aucune reconstitution nourrie par « Les métiers en 2022 » n'a été calculée avant ce dépôt.

## 1. Pourquoi « Les métiers en 2022 »

- Le critère juge la reconstitution du stock sur 2015-2024. Les versions 39 et 43 la nourrissent avec les postes à pourvoir de
  « Les métiers en 2030 », une moyenne prévue pour 2019-2030 : une famille qui a vraiment grandi ou rétréci entre 2015 et 2019
  n'y est pas suivie.
- « Les métiers en 2022 », publié en avril 2015, donne pour chaque famille l'emploi prévu en 2022, les créations nettes et les
  postes à pourvoir de 2012 à 2022 : ce qu'on savait en 2015 sur la période testée. Son fichier est gelé depuis la version 5
  (`data/sources/epoque/metiers2022_tableau_b.csv`, empreinte `35d2b47104e1880121d0105bd9dc52fc51c48c65bf1b1b7a34a0fcb863a28349`).

## 2. La règle, fixée avant tout calcul

- **Scénario :** le scénario central du tableau B (`creations_central`, `postes_central`), en milliers ; les scénarios « cible » et
  « crise » ne sont pas lus.
- **Familles :** une famille des 81 reçoit la somme des lignes « famille » du tableau B dont tous les codes (une paire « X-Y » se lit
  X et Y) sont parmi ses membres. D0Z+D3Z reçoit « D0Z-D3Z » ; F0Z+F1Z+F2Z+F3Z reçoit « F0Z-F1Z » et « F2Z-F3Z ». La ligne
  « AUTRES » n'est pas lue. Une famille des 81 qui ne reçoit aucune ligne, ou une ligne lue deux fois, arrête le calcul.
- **Départs et taux de départ :** `départs = postes − créations` (2012-2022) ; l'emploi de 2012 = `emploi_2022 − créations` ;
  `d[r] = départs / emploi_2012 / 10` par an.
- **Reconstitution :** `N[r, t + 1] = N[r, t] × (1 − d[r]) + postes[r] / 10`, en personnes (milliers × 1 000), de `N[r, 2015]` =
  l'emploi Dares de 2015 à 2024 (même série et même passage aux 81 familles que la version 28), `η` à sa moyenne nulle. Les années
  2023 et 2024, au-delà de 2022, gardent le même flux annuel.
- **Critère, inchangé (version 27) :** à 10 % près de l'emploi Dares observé pour au moins 80 % des familles, chaque année de 2015
  à 2024. C'est lui qui décide.
- **Publiés à côté, à titre d'information :** la même reconstitution lue sur l'emploi lissé de la version 43 (départ de l'emploi
  lissé de 2015, comparaison à l'emploi lissé) ; et la part des familles à 10 % près des deux lectures précédentes (versions 39
  et 43), recopiées de leurs fichiers.

## 3. Le verdict

- Si le critère est atteint chaque année de 2015 à 2024, le module 3.4 est **accepté**, avec la mention « exploratoire » et le
  journal ; la projection (après 2025, porte ouverte seulement) garde alors l'équation de la version 39 nourrie par « Les métiers en
  2030 », la seule prévision publiée qui couvre 2025-2035 : ce test dit que l'équation reconstitue le stock quand on lui donne les
  flux de la période.
- S'il est raté, le module 3.4 reste non accepté, et la page le dit.
- **Une seule tentative :** ni autre scénario, ni autre règle de départs, ni autre prolongation après 2022, ni autre tolérance ne
  sera essayé sur ces années. Un autre essai serait une nouvelle version.

## 4. Le calcul

- Fait **une fois**, par un script : il refait d'abord la lecture de la version 39 et doit retrouver exactement ses parts publiées,
  vérifie l'empreinte du tableau B, sinon il s'arrête sans rien écrire.
- Écrit dans `docs/robustesse/stock-m2022-v44.json`, avec l'empreinte de ce document ; son empreinte dans son propre commit.
- La page de méthode publie les trois lectures côte à côte, année par année.

## 5. Nombres gelés repris des versions 0 à 43

- **Test de stabilité T3 :** 5 000 tirages, graine 2027 (graine 2028 pour le T3 confirmatoire des versions 6 et 26).
- **Simulations conjointes :** 10 000 tirages (version 8), graine 2027.
- **Effet minimal détectable :** au-delà d'un gain de 15 %, non concluant (versions 0 et 3).
- **Version 16 :** λ = 0,67 ; poids 0,60 et 0,40 ; une classe seule à partir de 70 %.
- **Version 26 :** la porte vers la version 2 ne s'ouvre que par le T3 confirmatoire (A, sinon B, sinon fermée).
- **Versions 27 à 43 :** inchangées ; cette version ajoute une lecture du critère du stock, elle ne remplace pas celles des versions
  39 et 43.
- **Critère du stock :** 10 % près, 80 % des familles, chaque année de 2015 à 2024.
- **Placebos :** marge d'équivalence 0,12 point de logarithme.
- **Tendances préalables :** bornes de Rambachan et Roth avec M̄ = 1.
- **Critères de retrait :** ceux de la section 5 de la version 0.

## 6. Ce que ce document n'autorise pas

Il ne change rien à ce que voient les élèves, n'ouvre pas la porte de la version 2 et ne calcule aucune projection 2035 tant
qu'elle est fermée. Il ne baisse aucun seuil : un changement de seuil est une nouvelle version.
