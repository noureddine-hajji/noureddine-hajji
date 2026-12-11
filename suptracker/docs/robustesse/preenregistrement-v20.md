# Robustesse 2035 — pré-enregistrement, version 20 : la composition des admis dans le modèle du test T4

Déposé le 11 décembre 2026 dans le dépôt public de SupCompass. L'empreinte SHA-256 de ce fichier est publiée sur la page
« Comment on calcule la robustesse 2035 » (`/robustesse`), à côté de celles des versions 0 à 19.

Cette version **s'ajoute** aux versions 0 à 19. Elle ne change aucune règle gelée : elle ramène le code du test T4 de la chaîne
rm16 à la règle de la version 16 (section 5), qui ajuste le modèle T4 « avec la même structure » que le modèle des classes, donc
avec la composition des admis (version 16, section 4 ; version 17, section 2.3). L'écart a été trouvé par la relecture
automatique du code, après la publication de l'effet minimal détectable, du test T4 rétrospectif et des prévisions de la
promotion 2025. Elle est déposée **avant** le nouveau gel des prévisions ; elle suit la révision 125 du cahier des charges.

Tout reste en ombre. Rien de ce que lit un élève ne change.

## 0. Journal des écarts

| Élément | Avant ou après lecture | Date | Ce qui avait été vu |
| --- | --- | --- | --- |
| Composition des admis dans le modèle du test T4 (sections 1 à 3) | **après** | 11 décembre 2026 | l'effet minimal détectable, le test T4 rétrospectif (« réussi »), les prévisions gelées de la promotion 2025, les classes et le test T3 ; aucune observation de la promotion 2025 |

## 1. Une composition n'est lue que là où le modèle peut l'estimer

Une composition existe pour une cellule dont la session Parcoursup d'entrée (promotion − durée nominale) est dans l'entrepôt,
soit 2022 ou après. Quand **aucune** cellule d'entraînement d'une source n'a de composition, ses coefficients ne peuvent pas être
estimés : toutes les cellules de cette source, cibles comprises, sont alors lues « composition absente ». La même règle vaut pour
le choix de λ, qui laisse de côté la dernière promotion : si les promotions d'ajustement n'ont aucune composition, les cellules
de validation sont lues « composition absente ».

## 2. L'effet minimal détectable et le test T4 rétrospectif ne changent pas

Sur la transition 2022 et pour les promotions 2023 et 2024 visées, **aucune** cellule d'entraînement n'a de composition, dans
InserSup comme dans InserJeunes (mesuré le 11 décembre 2026 sur l'entrepôt de ce jour : 0 cellule). Par la section 1, le modèle
avec composition est donc exactement celui qui a été calculé. L'effet minimal détectable (`edm-t4-v16.json`) et le résultat
rétrospectif (`t4-v16-resultat.json`) restent tels qu'ils ont été publiés, avec leurs empreintes ; ils ne sont pas recalculés.

## 3. Les prévisions de la promotion 2025 sont gelées une seconde fois

Pour la promotion 2025, les cellules d'entraînement d'InserJeunes du cumul 2023-2024 ont une composition (2 332 cellules) ; les
prévisions de `t4-v16-previsions-2025.json` ont été calculées sans elle. Elles sont donc recalculées **une fois** :

- chaque cellule d'entraînement porte sa composition (version 17, section 2.3) ;
- une cellule visée de la promotion 2025 porte la composition des admis de **sa** session d'entrée (2025 − durée nominale),
  centrée par la moyenne des cellules observées, celle du modèle des classes ;
- tout le reste est inchangé : graine 2027, 2 000 tirages, quantiles, cellules visées.

Elles sont écrites dans `docs/robustesse/t4-v20-previsions-2025.json`, empreinte publiée dans son propre enregistrement, hors du
paquet du site. Ce sont elles que juge le test T4 confirmatoire de la version 16 (graine 2028). `t4-v16-previsions-2025.json`
reste dans le dépôt avec son empreinte, marqué « sans la composition », et n'est jamais jugé. InserSup n'a aucune composition
avant la promotion 2025 : ses prévisions doivent être identiques dans les deux fichiers, et le contrôle le vérifie.

## 4. Nombres gelés repris des versions 0 à 19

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

## 5. Ce que ce document n'autorise pas

Il ne change rien à ce que voient les élèves. Le modèle publié reste la version 2027.4 / 2027.11-f.
