# Robustesse 2035 — pré-enregistrement, version 21 : la promotion lue pour la composition et le salaire des classes

Déposé le 11 décembre 2026 dans le dépôt public de SupCompass. L'empreinte SHA-256 de ce fichier est publiée sur la page
« Comment on calcule la robustesse 2035 » (`/robustesse`), à côté de celles des versions 0 à 20.

Cette version **s'ajoute** aux versions 0 à 20. Elle ne change aucune règle gelée : elle ramène le code des classes de la chaîne
rm16 aux règles de la version 17 (sections 2.3 et 2.6), sur trois points trouvés par la relecture automatique du code après le
calcul des classes et du test T3 de la version 20. Elle est déposée **avant** le nouveau calcul des classes ; elle suit la
révision 125 du cahier des charges.

Tout reste en ombre. Rien de ce que lit un élève ne change.

## 0. Journal des écarts

| Élément | Avant ou après lecture | Date | Ce qui avait été vu |
| --- | --- | --- | --- |
| Composition de la promotion lue (section 1) | **après** | 11 décembre 2026 | les classes et le test T3 de la version 20 (81,5 % de même classe, 3,86 % à deux classes d'écart, non réussi) |
| Salaire d'un type sans promotion convertible (section 2) | **après** | 11 décembre 2026 | les mêmes résultats |
| Salaire « publié » à la promotion lue (section 3) | **après** | 11 décembre 2026 | les mêmes résultats |

## 1. La composition est celle de la promotion lue

La version 17 (section 2.3) donne à chaque cellule la composition des admis de **sa** session d'entrée. Le code des classes
gardait, pour chaque ligne, la composition de sa dernière cellule publiée, quelle que soit la promotion lue : un BTS lu à 24 mois
sur la promotion 2023 recevait la composition de la promotion 2024. La loi d'une formation lue à la promotion t prend désormais la
composition de la cellule (ligne, t) ; sans elle, l'indicateur « composition absente ».

## 2. Le salaire d'un type sans promotion convertible

La version 17 (section 2.6) dit qu'un type sans aucune promotion convertible a un salaire non publié et prend la loi prédictive
de la licence professionnelle. Le code regardait si le type avait un salaire publié à n'importe quelle promotion, même au-delà de
la dernière convertible. Un type est désormais lu par son propre salaire seulement s'il a une cellule de salaire à une promotion
convertible (au plus tard la dernière dont l'année de mesure a ses douze mois dans l'indice des prix). Sur l'entrepôt du
11 décembre 2026, aucun type n'est dans ce cas : la règle ne change aucun chiffre aujourd'hui.

## 3. Un salaire n'est « publié » qu'à la promotion lue

Le critère de salaire d'une formation compte comme publié, et échappe donc au plafond de la version 16 (section 6), seulement si
la formation publie son propre salaire **à l'horizon et à la promotion lus**. Le code le comptait publié dès qu'une promotion
quelconque le publiait à cet horizon.

## 4. Les classes et le test T3 refaits

Les classes et le test T3 sont recalculés avec ce code, par les règles inchangées des versions 16 à 20 (5 000 perturbations,
graine 2027, 500 tirages communs). L'effet minimal détectable, le test T4 rétrospectif et les prévisions de la promotion 2025 ne
lisent pas ce code : ils ne changent pas. La porte vers la version 2 lit le nouveau T3 ; le T3 de la version 20 est remplacé.

## 5. Nombres gelés repris des versions 0 à 20

- **Test de stabilité T3 :** 5 000 tirages, graine 2027 (graine 2028 pour le T3 confirmatoire de la version 6).
- **Garde-fou :** recalcul des scores publiés à 0,15 point près.
- **Placebos :** marge d'équivalence 0,12 point de logarithme.
- **Tendances préalables :** bornes de Rambachan et Roth avec M̄ = 1.
- **Critères de retrait :** ceux de la section 5 de la version 0.
- **Effet minimal détectable :** au-delà d'un gain de 15 %, non concluant (versions 0 et 3).
- **Version 16 :** 2 000 tirages, graine 2027 (rétrospectif), graine 2028 (confirmatoire) ; λ = 0,67 ; poids 0,60 et 0,40 ; une
  classe seule à partir de 70 % ; profils aux 10ᵉ, 30ᵉ, 70ᵉ et 90ᵉ centiles pondérés des promotions 2019 à 2021 ; q = 2 points et
  0,02 ; 500 tirages communs pour T3.
- **Version 17 :** clé InserSup avec l'UAI ; demi-largeur d'un type sans source = (haut − bas) / 2, lue comme un intervalle à 90 %.
- **Version 18 :** salaire à 12 et 18 mois sur les promotions 2020 à 2022 ; chiffre d'un intervalle du niveau D = son milieu.
- **Version 19 :** une cellule des profils = une ligne et sa promotion ; la loi prédictive d'un BTS est celle du type de sa cellule.
- **Version 20 :** une composition n'est lue que là où les cellules ajustées l'identifient ; prévisions 2025 gelées avec elle.

## 6. Ce que ce document n'autorise pas

Il ne change rien à ce que voient les élèves. Le modèle publié reste la version 2027.4 / 2027.11-f.
