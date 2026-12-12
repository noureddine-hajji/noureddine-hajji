# Robustesse 2035 — pré-enregistrement, version 19 : trois corrections de la chaîne rm16 trouvées en relecture

Déposé le 11 décembre 2026 dans le dépôt public de SupCompass. L'empreinte SHA-256 de ce fichier est publiée sur la page
« Comment on calcule la robustesse 2035 » (`/robustesse`), à côté de celles des versions 0 à 18.

Cette version **s'ajoute** aux versions 0 à 18. Elle ne change aucune règle gelée : elle corrige trois écarts entre le code de
la chaîne rm16 et les règles des versions 16 et 17, trouvés par la relecture automatique du code après le premier calcul des
classes et du test T3. Elle est déposée **avant** l'écriture des nouveaux profils et le nouveau calcul des classes ; elle suit la
révision 125 du cahier des charges, inchangée depuis la version 16.

Tout reste en ombre. Rien de ce que lit un élève ne change.

## 0. Journal des écarts

| Élément | Avant ou après lecture | Date | Ce qui avait été vu |
| --- | --- | --- | --- |
| Profils : chaque promotion compte (section 1) | **après** | 11 décembre 2026 | les profils écrits dans `profils-v16.json`, les classes de 14 251 formations et le test T3 (82,4 % de même classe, 4,95 % à deux classes d'écart, non réussi) |
| Loi prédictive du BTS en apprentissage (section 2) | **après** | 11 décembre 2026 | les mêmes résultats |
| Empreinte des entrées des classes (section 3) | **après** | 11 décembre 2026 | les mêmes résultats |

Les trois corrections ont été signalées par la relecture automatique du code de la demande de fusion, pas choisies au vu d'un
résultat. Elles ramènent le code aux règles déjà gelées ; aucune règle n'est ajoutée ni retirée.

## 1. Les profils lisent chaque promotion

La version 16 (section 6) fixe les profils frontières sur les valeurs observées **des promotions 2019 à 2021** (salaire à 12 et
18 mois : 2020 à 2022, version 18) ; la version 17 (section 2.8) dit qu'une cellule compte une fois, quelle que soit la quantité de
formations Parcoursup qui la lisent. Une cellule est une ligne InserSup d'une promotion : sa clé est celle de la version 17
(section 1) **et** la promotion. Le code de `profils-v16.json` repérait une cellule sans sa promotion : il ne gardait que la
première promotion publiée de chaque ligne (410 valeurs par horizon), ce qui n'est pas la règle.

- Les profils sont recalculés **une fois** par la règle de la version 16, chaque promotion de la fenêtre comptant pour une
  valeur, et écrits dans `docs/robustesse/profils-v19.json`, empreinte publiée dans son propre enregistrement **avant** le nouveau
  calcul des classes ; ils ne sont jamais recalculés.
- `profils-v16.json` reste dans le dépôt avec son empreinte, marqué « code fautif » ; aucune classe ne le lit plus.
- L'effet minimal détectable, le test T4 rétrospectif et les prévisions de la promotion 2025 ne lisent pas les profils : ils
  restent tels qu'ils ont été publiés.
- Le profil des BTS (échelle « emploi à 24 mois ») lisait déjà chaque cumul : il ne change pas.

## 2. La loi prédictive d'un BTS en apprentissage

La version 17 (section 2.10) dit qu'au retrait d'InserJeunes, chaque BTS prend la loi prédictive **de son type**. Un BTS dont la
cellule InserJeunes est celle d'un centre de formation d'apprentis prend la loi du type « BTS en apprentissage », un BTS de lycée
ou sans cellule la loi du type « BTS de lycée ». Le code prenait la loi du lycée pour tous. La même règle vaut pour un BTS dont la
cellule est portée par plusieurs lignes (source 2 de la version 16).

## 3. L'empreinte des entrées des classes

Le fichier des classes porte l'empreinte de ce qu'il lit, pour ne jamais garder des classes calculées sur d'autres données. Elle
ajoute les poids des masters (admis MonMaster de la dernière session, version 17, section 2.7) et les compositions des admis
(version 16, section 4 ; version 17, section 2.3), qui manquaient. Ce n'est pas une règle de calcul.

## 4. Les classes et le test T3 refaits

Les classes et le test T3 sont recalculés avec le code corrigé, par les règles inchangées des versions 16 à 18 (5 000
perturbations, graine 2027, 500 tirages communs). La porte vers la version 2 lit ce nouveau T3. Le premier T3, mesuré sur le code
fautif, est gardé dans `docs/robustesse/v16-t3-code-fautif.json` avec son empreinte et la page le dit : « mesuré sur un code
fautif, remplacé ». Un T3 a donc déjà été vu avant ce nouveau calcul ; aucune règle n'en a été tirée.

## 5. Nombres gelés repris des versions 0 à 18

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

## 6. Ce que ce document n'autorise pas

Il ne change rien à ce que voient les élèves. Le modèle publié reste la version 2027.4 / 2027.11-f.
