# Robustesse 2035 — pré-enregistrement, version 34 : une capacité publiée à zéro reste zéro

Déposé le 14 décembre 2026 dans le dépôt public de SupCompass. L'empreinte SHA-256 de ce fichier est publiée sur la page
« Comment on calcule la robustesse 2035 » (`/robustesse`), à côté de celles des versions 0 à 33.

Cette version **s'ajoute** aux versions 0 à 33. Elle ne change aucune règle : elle corrige une erreur de code trouvée à la
relecture du calcul de la version 33, comme la version 19 l'a fait pour la chaîne de la version 16.

Tout reste en ombre : la porte de la version 2 est fermée (version 26). Rien de ce que lit un élève ne change.

## 0. Journal des écarts

| Élément | Avant ou après lecture | Date | Ce qui avait été vu |
| --- | --- | --- | --- |
| Une capacité publiée à zéro limite les sortants à zéro | après lecture du calcul de la version 33 | 14 décembre 2026 | le calcul de la version 33 (SHA-256 `112e8d17dfb89cae8462d3f39576d0fe57dc06d273f9b0e6b879d4cb5128f51e`) et une remarque de relecture : le code lisait une capacité publiée à zéro comme une capacité absente, donc sans limite ; compté ensuite sur l'entrepôt : 4 formations ont une capacité 2025 à zéro, dont 2 avec une part d'admis positive les années précédentes (un BPJEPS et un BTS) |

Aucun autre nombre n'a été recalculé avant ce dépôt.

## 1. L'erreur et sa correction

- La version 28 (section 6) écrit G_sort = min(K, p C) q_dipl (1 − q_pours), K étant la capacité publiée de la dernière campagne.
  Une formation sans capacité publiée n'a pas de limite.
- Le code testait la capacité comme une valeur vraie ou fausse : une capacité publiée à **zéro** devenait « absente », donc sans
  limite, et la formation gardait des sortants calculés avec sa part d'admis des campagnes passées.
- La correction : seule une capacité **non publiée** est absente ; une capacité publiée à zéro limite les sortants à zéro.

## 2. Les calculs gardés à part

- Le calcul de la version 33 est gardé tel quel sous le nom `docs/robustesse/demande-offre-resultat-code-fautif-v33.json`, avec
  son empreinte. Aucun critère ni aucune page ne le lit comme résultat ; la page de méthode dit qu'il existe et pourquoi. Les
  fichiers des versions 29 à 32 restent eux aussi à part.
- Le calcul est refait **une fois**, en entier, avec la même graine, sur le même entrepôt que le calcul de la version 33, dans
  `docs/robustesse/demande-offre-resultat.json`, son empreinte dans son propre commit. Comparé au calcul de la version 33, il ne
  peut différer que dans les sortants des types de ces formations (`sortants`, `sortants_sans_lien`, `part_sortants_sans_lien`) ;
  un écart ailleurs arrête tout.

## 3. Nombres gelés repris des versions 0 à 33

- **Test de stabilité T3 :** 5 000 tirages, graine 2027 (graine 2028 pour le T3 confirmatoire des versions 6 et 26).
- **Simulations conjointes :** 10 000 tirages (version 8), graine 2027.
- **Effet minimal détectable :** au-delà d'un gain de 15 %, non concluant (versions 0 et 3).
- **Version 16 :** λ = 0,67 ; poids 0,60 et 0,40 ; une classe seule à partir de 70 %.
- **Version 26 :** la porte vers la version 2 ne s'ouvre que par le T3 confirmatoire (A, sinon B, sinon fermée).
- **Versions 27 à 33 :** inchangées sauf la lecture d'une capacité publiée à zéro.
- **Placebos :** marge d'équivalence 0,12 point de logarithme.
- **Tendances préalables :** bornes de Rambachan et Roth avec M̄ = 1.
- **Critères de retrait :** ceux de la section 5 de la version 0.

## 4. Ce que ce document n'autorise pas

Il ne change rien à ce que voient les élèves, n'ouvre pas la porte de la version 2 et ne calcule aucune projection 2035 tant
qu'elle est fermée. Il ne change aucune règle ni aucun seuil : un changement de règle est une nouvelle version.
