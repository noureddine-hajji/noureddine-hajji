# Robustesse 2035 — pré-enregistrement, version 35 : un nombre de candidats publié à zéro reste zéro

Déposé le 14 décembre 2026 dans le dépôt public de SupCompass. L'empreinte SHA-256 de ce fichier est publiée sur la page
« Comment on calcule la robustesse 2035 » (`/robustesse`), à côté de celles des versions 0 à 34.

Cette version **s'ajoute** aux versions 0 à 34. Elle ne change aucune règle : elle corrige une erreur de code trouvée à la
relecture du calcul de la version 34, comme la version 19 l'a fait pour la chaîne de la version 16.

Tout reste en ombre : la porte de la version 2 est fermée (version 26). Rien de ce que lit un élève ne change.

## 0. Journal des écarts

| Élément | Avant ou après lecture | Date | Ce qui avait été vu |
| --- | --- | --- | --- |
| Les sortants lisent le nombre de candidats de la dernière campagne, même publié à zéro | après lecture du calcul de la version 34 | 14 décembre 2026 | le calcul de la version 34 (SHA-256 `063518a737275c6b0f9b930957ccd92d24d1044c0d31112dd4b369bed7255c5f`) et une remarque de relecture : le code écartait les campagnes publiées avec zéro candidat, et les sortants lisaient alors la campagne d'avant ; compté ensuite sur l'entrepôt : 15 formations Parcoursup publient zéro vœu en 2025, dont 3 avec des vœux les années précédentes, et 19 masters publient zéro candidat à leur dernière session MonMaster |

Aucun autre nombre n'a été recalculé avant ce dépôt.

## 1. L'erreur et sa correction

- La version 28 (section 6) écrit G_sort = min(K, p C) q_dipl (1 − q_pours), C étant le nombre de candidats de la **dernière**
  campagne de la formation.
- Le code gardait seulement les campagnes avec au moins un candidat, puis prenait la plus récente de celles-là : une formation qui
  publie zéro candidat à sa dernière campagne gardait les candidats de la campagne d'avant, donc des sortants.
- La correction : les sortants lisent le nombre de candidats de la dernière campagne publiée de la formation (Parcoursup : la
  campagne la plus récente ; MonMaster : la dernière session du master), **zéro compris**.
- La série des logarithmes du nombre de candidats (persistance ρ_C, moyenne m_k, bruit υ) garde seulement les campagnes avec au
  moins un candidat, comme avant : un logarithme de zéro n'existe pas. Elle ne change pas.

## 2. Les calculs gardés à part

- Le calcul de la version 34 est gardé tel quel sous le nom `docs/robustesse/demande-offre-resultat-code-fautif-v34.json`, avec
  son empreinte. Aucun critère ni aucune page ne le lit comme résultat ; la page de méthode dit qu'il existe et pourquoi. Les
  fichiers des versions 29 à 33 restent eux aussi à part.
- Le calcul est refait **une fois**, en entier, avec la même graine, sur le même entrepôt que le calcul de la version 34, dans
  `docs/robustesse/demande-offre-resultat.json`, son empreinte dans son propre commit. Comparé au calcul de la version 34, il ne
  peut différer que dans les sortants par type (`sortants`, `sortants_sans_lien`, `part_sortants_sans_lien`) ; un écart ailleurs
  arrête tout.

## 3. Nombres gelés repris des versions 0 à 34

- **Test de stabilité T3 :** 5 000 tirages, graine 2027 (graine 2028 pour le T3 confirmatoire des versions 6 et 26).
- **Simulations conjointes :** 10 000 tirages (version 8), graine 2027.
- **Effet minimal détectable :** au-delà d'un gain de 15 %, non concluant (versions 0 et 3).
- **Version 16 :** λ = 0,67 ; poids 0,60 et 0,40 ; une classe seule à partir de 70 %.
- **Version 26 :** la porte vers la version 2 ne s'ouvre que par le T3 confirmatoire (A, sinon B, sinon fermée).
- **Versions 27 à 34 :** inchangées sauf la lecture d'un nombre de candidats publié à zéro.
- **Placebos :** marge d'équivalence 0,12 point de logarithme.
- **Tendances préalables :** bornes de Rambachan et Roth avec M̄ = 1.
- **Critères de retrait :** ceux de la section 5 de la version 0.

## 4. Ce que ce document n'autorise pas

Il ne change rien à ce que voient les élèves, n'ouvre pas la porte de la version 2 et ne calcule aucune projection 2035 tant
qu'elle est fermée. Il ne change aucune règle ni aucun seuil : un changement de règle est une nouvelle version.
