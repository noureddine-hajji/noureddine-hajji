# Robustesse 2035 — pré-enregistrement, version 22 : le niveau C de l'échelle, dernier recours de la chaîne

Déposé le 11 décembre 2026 dans le dépôt public de SupCompass. L'empreinte SHA-256 de ce fichier est publiée sur la page
« Comment on calcule la robustesse 2035 » (`/robustesse`), à côté de celles des versions 0 à 21.

Cette version **s'ajoute** aux versions 0 à 21. Elle complète la règle de la version 16 (section 6, décision du propriétaire du
11 décembre 2026 : « couvrir 100 % des formations ») et de la version 17 (section 2.9), qui ne lisait de l'échelle de confiance
que ses niveaux E et D. Elle est déposée **avant** le nouveau calcul des classes ; elle suit la révision 125 du cahier des charges.

Tout reste en ombre. Rien de ce que lit un élève ne change.

## 0. Journal des écarts

| Élément | Avant ou après lecture | Date | Ce qui avait été vu |
| --- | --- | --- | --- |
| Niveau C de l'échelle lu par la chaîne (section 1) | **après** | 11 décembre 2026 | les classes de la version 20 : 14 251 formations classées sur 14 252, la seule sans classe étant un bachelor d'école d'ingénieurs (« Formation Bac + 4 ») sans cellule propre ni type couvert, que l'échelle place au niveau C |

## 1. La règle

Une formation sans cellule propre (source 1) et sans type couvert (source 2) lit l'échelle de confiance de la version 14 dans
l'ordre **E, D, puis C** : le niveau C (« estimé par le modèle » de la version 13) vient en dernier, seulement là où la chaîne n'a
rien d'autre. Son chiffre est lu comme ceux des niveaux E et D : une loi normale centrée sur le milieu de son intervalle
[bas ; haut], de demi-largeur (haut − bas) / 2 lue comme un intervalle à 90 % (version 17), à l'horizon de 30 mois, salaire non
publié. Confiance : « réduite », comme le niveau C de l'échelle. Un niveau A de l'échelle n'est jamais lu ici (une formation qui a
son propre chiffre a sa cellule). Une formation que rien n'atteint reste sans classe, nommée avec sa raison.

## 2. Les classes et le test T3 refaits

Les classes et le test T3 sont recalculés avec cette règle et le code de la version 21, par les règles inchangées des versions 16
à 21. L'effet minimal détectable, le test T4 rétrospectif et les prévisions de la promotion 2025 ne lisent pas cette règle : ils ne
changent pas. La porte vers la version 2 lit le nouveau T3.

## 3. Nombres gelés repris des versions 0 à 21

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

## 4. Ce que ce document n'autorise pas

Il ne change rien à ce que voient les élèves. Le modèle publié reste la version 2027.4 / 2027.11-f.
