# Robustesse 2035 — pré-enregistrement, version 24 : le salaire de l'alternative à 24 mois du test T3

Déposé le 11 décembre 2026 dans le dépôt public de SupCompass. L'empreinte SHA-256 de ce fichier est publiée sur la page
« Comment on calcule la robustesse 2035 » (`/robustesse`), à côté de celles des versions 0 à 23.

Cette version **s'ajoute** aux versions 0 à 23. Elle ne change aucune règle gelée : elle ramène le code du test T3 aux règles de la
version 16 (section 6 : plafond d'un critère non publié, salaire absent lu par la loi N(1, σ)) et de la version 17 (section 2.10 :
perturbation « autre horizon »), sur deux points de la lecture à 24 mois, l'un trouvé par la relecture automatique du code, l'autre
en vérifiant le même passage. Elle est déposée **avant** le nouveau calcul des classes ; elle suit la révision 125 du cahier des
charges.

Tout reste en ombre. Rien de ce que lit un élève ne change.

## 0. Journal des écarts

| Élément | Avant ou après lecture | Date | Ce qui avait été vu |
| --- | --- | --- | --- |
| Publication du salaire de l'alternative (section 1) | **après** | 11 décembre 2026 | les classes et le test T3 de la version 23 (81,1 % de même classe, 4,70 % à deux classes d'écart, non réussi) |
| Salaire absent de l'alternative (section 2) | **après** | 11 décembre 2026 | les mêmes résultats |

## 1. Le salaire de l'alternative garde son propre statut

Quand la perturbation « autre horizon » lit une formation à 24 mois, son salaire est celui de la promotion et de l'horizon lus à
24 mois, **avec son statut** : publié seulement si la formation publie son salaire à cette promotion et à cet horizon (version 21,
section 3). Le code gardait le statut du salaire à 30 mois.

## 2. Un salaire absent à 24 mois n'est jamais celui de 30 mois

Quand l'alternative à 24 mois n'a pas de salaire (aucun seuil à cet horizon pour son type), le critère est lu par la loi N(1, σ)
de la version 16 (section 6), non publié. Le code reprenait les tirages du salaire à 30 mois, comparés aux frontières de 24 mois.

## 3. Les classes et le test T3 refaits

Les classes et le test T3 sont recalculés avec ce code, par les règles inchangées des versions 16 à 23 (5 000 perturbations,
graine 2027, 500 tirages communs). L'effet minimal détectable, le test T4 rétrospectif et les prévisions de la promotion 2025 ne
lisent pas ce code : ils ne changent pas. La porte vers la version 2 lit le nouveau T3.

## 4. Nombres gelés repris des versions 0 à 23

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
- **Version 23 :** un BTS extrapolé à 24 mois n'est pas publié ; les lois de remplacement sont lues à l'horizon classé.

## 5. Ce que ce document n'autorise pas

Il ne change rien à ce que voient les élèves. Le modèle publié reste la version 2027.4 / 2027.11-f.
