# Robustesse 2035 — pré-enregistrement, version 43 : le critère du stock lu sur l'emploi lissé sur trois ans

Déposé le 15 décembre 2026 dans le dépôt public de SupCompass. L'empreinte SHA-256 de ce fichier est publiée sur la page
« Comment on calcule la robustesse 2035 » (`/robustesse`), à côté de celles des versions 0 à 42.

Cette version **s'ajoute** aux versions 0 à 42. Elle ajoute une seconde lecture du critère du stock du module 3.4, décidée par le
propriétaire le 15 décembre 2026 (« oui, prépare le pré-enregistrement 43 ») : la reconstitution part de l'emploi Dares lissé et
est comparée à l'emploi Dares lissé, moyenne des trois dernières années. Le calcul de la version 39
(`docs/robustesse/demande-offre-resultat.json`) n'est pas réécrit ; sa lecture du critère reste publiée telle quelle. Tout reste en
ombre : la porte de la version 2 est fermée (version 26). Rien de ce que lit un élève ne change.

## 0. Journal des écarts

| Élément | Avant ou après lecture | Date | Ce qui avait été vu |
| --- | --- | --- | --- |
| Le stock comparé à l'emploi Dares lissé sur trois ans, au départ comme à l'arrivée | après lecture | 15 décembre 2026 | le calcul de la version 39 (critère raté : 43 % des familles à 10 % près en 2024 ; repères 37 % et 63 %) et un diagnostic : les séries d'emploi par famille viennent d'une enquête par sondage et bougent d'environ 2 % par an ; aucune lecture lissée n'a été calculée |
| Écart au cahier des charges : il dit « l'emploi observé », cette version lit sa moyenne sur trois ans | après lecture | 15 décembre 2026 | le même calcul |

Tout ce que cette version mesure sur 2015-2024 est donc **exploratoire** : ces années ont été lues avant le dépôt. Aucune lecture
lissée du stock n'a été calculée avant ce dépôt.

## 1. Pourquoi lisser

- L'emploi de chaque famille vient de l'enquête Emploi de l'Insee, un sondage : d'une année à l'autre, une famille bouge en médiane
  d'environ 2 % sans que l'emploi réel change d'autant.
- La version 39 part de l'emploi d'une seule année (2015) et compare chaque année à l'emploi d'une seule année : le bruit du sondage
  compte deux fois, au départ et à l'arrivée.
- Une moyenne sur trois années consécutives réduit ce bruit sans rien supposer sur le métier.

## 2. La règle, fixée avant tout calcul

- **Emploi lissé d'une année t :** la moyenne simple de l'emploi Dares des années t − 2, t − 1 et t, par famille, avec la même
  série et le même passage aux 81 familles que la version 28 (section 2). Moyenne « en arrière » : l'année 2024 n'utilise aucune
  année après 2024.
- **Départ :** `N[r, 2015]` = l'emploi lissé de 2015 (moyenne 2013-2015).
- **Reconstitution :** l'équation de la version 39, inchangée :
  `N[r, t + 1] = N[r, t] × (1 − d[r]) + (départs[r] + créations[r]) / 11`, en personnes (version 30), `η` à sa moyenne nulle.
- **Critère, inchangé :** à 10 % près de l'emploi lissé pour au moins 80 % des familles, chaque année de 2015 à 2024.
- **Repères, à titre d'information :** les deux repères de la version 39 (section 3) refaits sur la même lecture lissée : l'emploi
  lissé de 2015 gardé tel quel ; l'emploi lissé de 2015 prolongé par la tendance de chaque famille, `exp(pente × années)`, la pente
  lue de l'emploi lissé de 2006 (moyenne 2004-2006, la série lue commençant en 2004) à celui de 2015, sur neuf ans. Ils n'entrent
  dans aucun verdict.

## 3. Le verdict

- Si le critère lissé est atteint chaque année de 2015 à 2024, le module 3.4 est **accepté en lecture lissée**, avec la mention
  « exploratoire » et l'écart au cahier des charges du journal ; la lecture de la version 39, ratée, reste publiée à côté.
- S'il est raté, le module 3.4 reste non accepté, et la page le dit.
- **Une seule tentative :** aucune autre fenêtre de lissage (deux, quatre, cinq ans), aucune moyenne centrée, aucune autre tolérance
  ne sera essayée sur ces années. Un autre essai serait une nouvelle version, et son journal le dirait.

## 4. Le calcul

- Fait **une fois**, par un script, sur des données identiques à celles de la version 39 : le script refait d'abord la lecture non
  lissée de la version 39 (même code, mêmes familles, même série Dares 2004-2024) et doit retrouver exactement ses parts publiées
  année par année et ses deux repères ; sinon il s'arrête sans rien écrire.
- Écrit dans `docs/robustesse/stock-lisse-v43.json`, avec l'empreinte de ce document ; son empreinte dans son propre commit.
- La page de méthode publie les deux lectures du critère côte à côte, la lissée marquée « exploratoire », avec la part des familles
  à 10 % près année par année et les deux repères.

## 5. Nombres gelés repris des versions 0 à 42

- **Test de stabilité T3 :** 5 000 tirages, graine 2027 (graine 2028 pour le T3 confirmatoire des versions 6 et 26).
- **Simulations conjointes :** 10 000 tirages (version 8), graine 2027.
- **Effet minimal détectable :** au-delà d'un gain de 15 %, non concluant (versions 0 et 3).
- **Version 16 :** λ = 0,67 ; poids 0,60 et 0,40 ; une classe seule à partir de 70 %.
- **Version 26 :** la porte vers la version 2 ne s'ouvre que par le T3 confirmatoire (A, sinon B, sinon fermée).
- **Versions 27 à 39 :** inchangées ; cette version ajoute une lecture du critère du stock, elle ne remplace pas celle de la
  version 39.
- **Critère du stock :** 10 % près, 80 % des familles, chaque année de 2015 à 2024.
- **Versions 40 à 42 :** inchangées.
- **Placebos :** marge d'équivalence 0,12 point de logarithme.
- **Tendances préalables :** bornes de Rambachan et Roth avec M̄ = 1.
- **Critères de retrait :** ceux de la section 5 de la version 0.

## 6. Ce que ce document n'autorise pas

Il ne change rien à ce que voient les élèves, n'ouvre pas la porte de la version 2 et ne calcule aucune projection 2035 tant
qu'elle est fermée. Il ne baisse aucun seuil : un changement de seuil est une nouvelle version.
