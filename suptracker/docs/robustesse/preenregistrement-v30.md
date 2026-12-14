# Robustesse 2035 — pré-enregistrement, version 30 : une erreur d'unité dans le critère du stock

Déposé le 14 décembre 2026 dans le dépôt public de SupCompass. L'empreinte SHA-256 de ce fichier est publiée sur la page
« Comment on calcule la robustesse 2035 » (`/robustesse`), à côté de celles des versions 0 à 29.

Cette version **s'ajoute** aux versions 0 à 29. Elle ne change aucune règle : elle corrige une erreur de code trouvée en lisant le
premier résultat de la version 29, comme la version 19 l'a fait pour la chaîne de la version 16.

Tout reste en ombre : la porte de la version 2 est fermée (version 26). Rien de ce que lit un élève ne change.

## 0. Journal des écarts

| Élément | Avant ou après lecture | Date | Ce qui avait été vu |
| --- | --- | --- | --- |
| Débutants de « Les métiers en 2030 » convertis en personnes dans le critère du stock | après lecture du premier résultat | 14 décembre 2026 | le résultat de la version 29 (SHA-256 `7a924ae197dc896524e3d37572138b21954aa412339193ede266984e267a24ee`) : critère du stock raté, 8,6 % des familles à 10 % près en 2024 ; stock refait national 2024 de 20,8 millions pour 28,6 millions observés ; la cause, cherchée ensuite : les débutants sont publiés en milliers, l'emploi de la Dares en personnes |

Aucun autre nombre n'a été recalculé avant ce dépôt.

## 1. L'erreur et sa correction

- « Les métiers en 2030 » publie l'emploi, les créations, les départs et les débutants **en milliers**. La série d'emploi de la Dares
  (version 28, section 2) est **en personnes**.
- Le critère du stock (version 28, section 8) ajoutait `débutants[r] / 11` à un stock en personnes : il ajoutait mille fois trop peu
  de débutants. La correction : `N[r, t + 1] = N[r, t] × (1 − d[r]) + 1 000 × débutants[r] / 11`.
- Aucune autre quantité n'est touchée. `g`, `d`, `β_bc` et `β_cr` sont des rapports entre deux nombres en milliers ; `σ_g` et `η`
  sont des variations de logarithme ; `Λ̄` est pondéré par l'emploi, quelle que soit son unité ; `h` lit des variations.

## 2. Le premier résultat, gardé à part

- Le fichier du premier calcul est gardé tel quel sous le nom `docs/robustesse/demande-offre-resultat-code-fautif.json`, avec son
  empreinte. Aucun critère ni aucune page ne le lit comme résultat ; la page de méthode dit qu'il existe et pourquoi.
- Le calcul de la version 29 (section 7, « maintenant ») est refait **une fois**, en entier, avec la même graine, dans
  `docs/robustesse/demande-offre-resultat.json`, son empreinte dans son propre commit. Tout ce qui ne dépend pas du stock doit être
  identique au premier calcul ; un écart ailleurs arrête tout.
- Le critère du stock est publié tel qu'il sort, réussi ou raté. Sa règle (10 % près, 80 % des familles, chaque année de 2015 à
  2024) ne change pas.

## 3. Nombres gelés repris des versions 0 à 29

- **Test de stabilité T3 :** 5 000 tirages, graine 2027 (graine 2028 pour le T3 confirmatoire des versions 6 et 26).
- **Simulations conjointes :** 10 000 tirages (version 8), graine 2027.
- **Effet minimal détectable :** au-delà d'un gain de 15 %, non concluant (versions 0 et 3).
- **Version 16 :** λ = 0,67 ; poids 0,60 et 0,40 ; une classe seule à partir de 70 %.
- **Version 26 :** la porte vers la version 2 ne s'ouvre que par le T3 confirmatoire (A, sinon B, sinon fermée).
- **Versions 27, 28 et 29 :** inchangées sauf l'unité des débutants.
- **Placebos :** marge d'équivalence 0,12 point de logarithme.
- **Tendances préalables :** bornes de Rambachan et Roth avec M̄ = 1.
- **Critères de retrait :** ceux de la section 5 de la version 0.

## 4. Ce que ce document n'autorise pas

Il ne change rien à ce que voient les élèves, n'ouvre pas la porte de la version 2 et ne calcule aucune projection 2035 tant
qu'elle est fermée. Il ne change aucune règle ni aucun seuil : un changement de règle est une nouvelle version.
