# Robustesse 2035 — pré-enregistrement, version 39 : la version 38 complétée des nombres gelés qu'elle omettait

Déposé le 14 décembre 2026 dans le dépôt public de SupCompass. L'empreinte SHA-256 de ce fichier est publiée sur la page
« Comment on calcule la robustesse 2035 » (`/robustesse`), à côté de celles des versions 0 à 38.

Cette version **s'ajoute** aux versions 0 à 38. Elle reprend mot pour mot les règles de la version 38 (le stock reçoit tous les
postes à pourvoir, décidé par le propriétaire le 14 décembre 2026 après le diagnostic du critère du stock) et ajoute à sa section 5
trois nombres gelés de la version 0 qu'elle omettait. Aucune règle ne change ; aucun calcul n'a été fait entre les deux dépôts. Tout reste en ombre : la porte de la version 2 est fermée
(version 26). Rien de ce que lit un élève ne change.

## 0. Journal des écarts

| Élément | Avant ou après lecture | Date | Ce qui avait été vu |
| --- | --- | --- | --- |
| Les entrées du stock = départs + créations de « Les métiers en 2030 », pas les seuls débutants | après lecture | 14 décembre 2026 | le calcul de la version 37 (critère du stock raté : 31 % des familles à 10 % près en 2024) et un diagnostic : les débutants publiés couvrent en médiane 93 % des départs, le stock calculé baisse de 26,3 à 26,0 millions de 2015 à 2024 quand l'emploi Dares monte à 28,6 millions ; une reconstitution qui suit la croissance publiée par « Les métiers en 2030 » garde 58 % des familles à 10 % près en 2024 |
| Les nombres gelés de la version 0 (placebos, tendances préalables, critères de retrait) repris en section 5 | avant tout calcul | 14 décembre 2026 | le contrôle automatique des pré-enregistrements : la version 38 ne les reprenait pas |
| Deux repères affichés à titre d'information : emploi 2015 gardé, tendance 2005-2015 de chaque famille | après lecture | 14 décembre 2026 | les mêmes mesures : 37 % et 63 % des familles à 10 % près en 2024 |

Tout ce que cette version mesure sur 2015-2024 est donc **exploratoire** : ces années ont été lues avant le dépôt.

## 1. L'équation corrigée

- La version 28 (section 8) faisait entrer dans le stock de chaque famille les seuls débutants publiés :
  `N[r, t + 1] = N[r, t] × (1 − d[r]) + débutants[r] / 11`.
- « Les métiers en 2030 » publie les postes à pourvoir de 2019 à 2030 : départs + créations nettes. Ils sont pourvus par les
  débutants **et** par d'autres entrants (changements de métier, retours à l'emploi, arrivées). L'équation oubliait ces autres
  entrants.
- La reconstitution devient : `N[r, t + 1] = N[r, t] × (1 − d[r]) + (départs[r] + créations[r]) / 11`, les trois nombres publiés
  en milliers et convertis en personnes (version 30), de `N[r, 2015]` = l'emploi Dares de 2015 à 2024, `η` à sa moyenne nulle.
- La projection (après 2025, calculée seulement quand la porte est ouverte) reçoit, en plus des sortants des formations
  `Σ π G_sort`, les autres entrants `(départs[r] + créations[r] − débutants[r]) / 11` par an, pour la même raison.

## 2. Le critère, inchangé

- À 10 % près de l'emploi Dares observé pour au moins 80 % des familles, chaque année de 2015 à 2024 (version 27, section 10).
- S'il est raté, le module 3.4 reste non accepté, et la page le dit.

## 3. Les repères, à titre d'information

- Deux reconstitutions simples sont calculées et publiées à côté, année par année, avec la même mesure (part des familles à 10 %
  près) : l'emploi de 2015 gardé tel quel ; l'emploi de 2015 prolongé par la tendance de chaque famille de 2005 à 2015
  (`exp(10 × pente)` sur la série Dares).
- Ils n'entrent dans aucun verdict : ils disent seulement si l'équation fait mieux qu'eux.

## 4. Les calculs gardés à part

- Le calcul de la version 37 est gardé tel quel sous le nom `docs/robustesse/demande-offre-resultat-v37.json`, avec son empreinte.
  Ce n'est pas un calcul fautif : c'était la règle de la version 28. La page dit qu'il existe et pourquoi il a été remplacé.
- Le calcul est refait **une fois**, en entier, avec la même graine, sur le même entrepôt, dans
  `docs/robustesse/demande-offre-resultat.json`, son empreinte dans son propre commit. Comparé au calcul de la version 37, il ne
  peut différer que dans le critère du stock (`criteres/stock`) et ses repères ; un écart ailleurs arrête tout.

## 5. Nombres gelés repris des versions 0 à 38

- **Test de stabilité T3 :** 5 000 tirages, graine 2027 (graine 2028 pour le T3 confirmatoire des versions 6 et 26).
- **Simulations conjointes :** 10 000 tirages (version 8), graine 2027.
- **Effet minimal détectable :** au-delà d'un gain de 15 %, non concluant (versions 0 et 3).
- **Version 16 :** λ = 0,67 ; poids 0,60 et 0,40 ; une classe seule à partir de 70 %.
- **Version 26 :** la porte vers la version 2 ne s'ouvre que par le T3 confirmatoire (A, sinon B, sinon fermée).
- **Versions 27 à 37 :** inchangées sauf les entrées du stock (sections 1 et 3) ; la version 38 est remplacée par ce texte.
- **Critère du stock :** 10 % près, 80 % des familles, chaque année de 2015 à 2024.
- **Placebos :** marge d'équivalence 0,12 point de logarithme.
- **Tendances préalables :** bornes de Rambachan et Roth avec M̄ = 1.
- **Critères de retrait :** ceux de la section 5 de la version 0.

## 6. Ce que ce document n'autorise pas

Il ne change rien à ce que voient les élèves, n'ouvre pas la porte de la version 2 et ne calcule aucune projection 2035 tant
qu'elle est fermée. Il ne baisse aucun seuil : un changement de seuil est une nouvelle version.
