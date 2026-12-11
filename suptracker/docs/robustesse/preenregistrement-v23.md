# Robustesse 2035 — pré-enregistrement, version 23 : l'horizon lu pour un BTS extrapolé et pour les lois de remplacement

Déposé le 11 décembre 2026 dans le dépôt public de SupCompass. L'empreinte SHA-256 de ce fichier est publiée sur la page
« Comment on calcule la robustesse 2035 » (`/robustesse`), à côté de celles des versions 0 à 22.

Cette version **s'ajoute** aux versions 0 à 22. Elle ne change aucune règle gelée : elle ramène le code des classes de la chaîne
rm16 aux règles de la version 16 (section 6, plafond d'un critère non publié) et de la version 17 (section 2.10, perturbations du
test T3), sur deux points trouvés par la relecture automatique du code après le calcul des classes de la version 22. Elle est
déposée **avant** le nouveau calcul des classes ; elle suit la révision 125 du cahier des charges.

Tout reste en ombre. Rien de ce que lit un élève ne change.

## 0. Journal des écarts

| Élément | Avant ou après lecture | Date | Ce qui avait été vu |
| --- | --- | --- | --- |
| BTS lu à 24 mois par le modèle (section 1) | **après** | 11 décembre 2026 | les classes et le test T3 de la version 22 (81,2 % de même classe, 4,69 % à deux classes d'écart, non réussi) |
| Lois de remplacement à l'horizon lu (section 2) | **après** | 11 décembre 2026 | les mêmes résultats |

## 1. Un BTS dont le taux à 24 mois n'est pas publié

Un BTS relié à sa propre ligne InserJeunes est classé à 24 mois. Quand sa promotion lue ne publie pas le taux à 24 mois, le modèle
l'extrapole depuis les horizons publiés : ce critère n'est alors **pas publié** à l'horizon classé, et le plafond de la version 16
(section 6) s'applique quand son écart-type dépasse (b4 − b1) / 3. Le code le comptait publié dans tous les cas.

## 2. Les lois de remplacement sont lues à l'horizon classé

Les lois prédictives qui remplacent un critère (la loi du type quand le lien est retiré, le salaire quand la preuve de salaire est
retirée, version 17 section 2.10) sont celles de **l'horizon classé** : l'horizon lu par la formation, et 24 mois quand la
perturbation « autre horizon » du test T3 lit l'alternative à 24 mois. Le code prenait toujours la loi à 30 mois (18 mois pour un
BUT), même quand la formation était classée à un autre horizon. Sans loi du type à cet horizon, le remplacement n'a pas lieu,
comme avant.

## 3. Les classes et le test T3 refaits

Les classes et le test T3 sont recalculés avec ce code, par les règles inchangées des versions 16 à 22 (5 000 perturbations,
graine 2027, 500 tirages communs). L'effet minimal détectable, le test T4 rétrospectif et les prévisions de la promotion 2025 ne
lisent pas ce code : ils ne changent pas. La porte vers la version 2 lit le nouveau T3.

## 4. Nombres gelés repris des versions 0 à 22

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
- **Version 21 :** la composition et le salaire d'une classe sont ceux de la promotion lue.
- **Version 22 :** sans cellule propre ni type couvert, l'échelle est lue au niveau E, puis D, puis C en dernier recours.

## 5. Ce que ce document n'autorise pas

Il ne change rien à ce que voient les élèves. Le modèle publié reste la version 2027.4 / 2027.11-f.
