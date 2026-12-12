# Robustesse 2035 — pré-enregistrement, version 18 : le salaire à 12 et 18 mois et le chiffre du niveau D

Déposé le 11 décembre 2026 dans le dépôt public de SupCompass. L'empreinte SHA-256 de ce fichier est publiée sur la page
« Comment on calcule la robustesse 2035 » (`/robustesse`), à côté de celles des versions 0 à 17.

Cette version **s'ajoute** aux versions 0 à 17. Elle ne change aucune règle gelée de la version 0 ni des suivantes, sauf les
promotions du seuil et des profils de salaire à 12 et 18 mois (section 1). Elle précise ensuite le chiffre d'une formation du
niveau D quand la version 13 ne lui donne qu'un intervalle (section 2). Elle est déposée **avant** l'écriture des profils et de
tout fichier de la chaîne rm16 ; elle suit la révision 125 du cahier des charges, inchangée depuis la version 16.

Tout reste en ombre. Rien de ce que lit un élève ne change.

## 0. Journal des écarts

| Élément | Avant ou après lecture | Date | Ce qui avait été vu |
| --- | --- | --- | --- |
| Seuil et profils de salaire à 12 et 18 mois sur les promotions 2020 à 2022 (section 1) | **après** | 11 décembre 2026 | un essai à blanc de la chaîne rm16, avec des profils calculés en mémoire et jamais écrits : 824 formations sans classe faute de profil de salaire à leur horizon, et les comptes de formations par classe des autres ; aucun résultat du test T4 ni de T3 |
| Centre du niveau D donné par un intervalle (section 2) | **après** | 11 décembre 2026 | le même essai à blanc : 967 formations sans source parce que la version 13 leur donne un intervalle et pas de chiffre |
| Décision du propriétaire | — | 11 décembre 2026 | « Prendre 2020-2022 » pour la section 1, choisi entre cette option et l'absence de classe pour ces formations |

C'est un **écart au cahier des charges** (révision 125, section 3.0 : « médiane nationale par type de diplôme, promotions 2019 à
2021 » ; section 3.8 : profils « des promotions 2019 à 2021 »), décidé par le propriétaire.

## 1. Le salaire à 12 et 18 mois

InserSup ne publie le salaire à 12 et 18 mois qu'à partir de la promotion 2020 : la ligne nationale de la promotion 2019 porte
« nd » à ces deux horizons, pour tous les types de diplôme. Le seuil de la version 17 (section 2.5) et les profils de salaire de la
version 16 (section 6) ne peuvent donc pas être calculés à 12 et 18 mois. Une formation lue à l'un de ces horizons (le BUT,
provisoire, et quelques formations dont l'horizon publié le plus long est 12 ou 18 mois) n'aurait pas de classe.

À **12 et 18 mois seulement** :

- le seuil d'un type est la valeur du milieu des lignes nationales des promotions **2020, 2021 et 2022**, chacune convertie en
  euros de 2021 (indice de 2021 / indice de l'année promotion + 2) ;
- les profils frontières du rapport de salaire sont les mêmes centiles pondérés, sur les promotions **2020 à 2022** ;
- les profils d'E1 base restent ceux des promotions 2019 à 2021, comme à 24 et 30 mois ;
- le BUT, qui ne publie aucun salaire, garde la règle de la version 17 (section 2.6) : la loi prédictive de la licence
  professionnelle, avec la règle du plafond.

À 24 et 30 mois, rien ne change. La page le dit, avec les promotions lues à chaque horizon.

## 2. Le chiffre d'une formation du niveau D

Pour une formation rattachée à plusieurs groupes du Céreq, la version 13 donne l'intervalle [bas ; haut] sans chiffre unique.
Son chiffre est le **milieu** (bas + haut) / 2 et sa demi-largeur (haut − bas) / 2, comme le dit la version 17 (section 2.9).
C'est déjà le chiffre de toutes les formations des niveaux D et E qui en ont un : sur l'entrepôt du 11 décembre 2026, le milieu de
leur intervalle est leur chiffre à 0,02 point près pour 2 708 formations sur 2 708.

## 3. Nombres gelés repris des versions 0 à 17

- **Test de stabilité T3 :** 5 000 tirages, graine 2027 (graine 2028 pour le T3 confirmatoire de la version 6).
- **Garde-fou :** recalcul des scores publiés à 0,15 point près.
- **Placebos :** marge d'équivalence 0,12 point de logarithme.
- **Tendances préalables :** bornes de Rambachan et Roth avec M̄ = 1.
- **Critères de retrait :** ceux de la section 5 de la version 0.
- **Effet minimal détectable :** au-delà d'un gain de 15 %, non concluant (versions 0 et 3).
- **Version 16 :** 2 000 tirages, graine 2027 (rétrospectif), graine 2028 (confirmatoire) ; λ = 0,67 ; poids 0,60 et 0,40 ; une
  classe seule à partir de 70 % ; profils aux 10ᵉ, 30ᵉ, 70ᵉ et 90ᵉ centiles pondérés des promotions 2019 à 2021 (salaire à 12 et
  18 mois : 2020 à 2022) ; q = 2 points et 0,02 ; 500 tirages communs pour T3.
- **Version 17 :** clé InserSup avec l'UAI ; demi-largeur d'un type sans source = (haut − bas) / 2, lue comme un intervalle à 90 %.

## 4. Ce que ce document n'autorise pas

Il ne change rien à ce que voient les élèves. Le modèle publié reste la version 2027.4 / 2027.11-f.
