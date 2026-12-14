# Robustesse 2035 — pré-enregistrement, version 36 : une ligne Inserjeunes masquée compte dans le rattachement unique

Déposé le 14 décembre 2026 dans le dépôt public de SupCompass. L'empreinte SHA-256 de ce fichier est publiée sur la page
« Comment on calcule la robustesse 2035 » (`/robustesse`), à côté de celles des versions 0 à 35.

Cette version **s'ajoute** aux versions 0 à 35. Elle ne change aucune règle : elle corrige une erreur de code trouvée à la
relecture du calcul de la version 35, comme la version 19 l'a fait pour la chaîne de la version 16.

Tout reste en ombre : la porte de la version 2 est fermée (version 26). Rien de ce que lit un élève ne change.

## 0. Journal des écarts

| Élément | Avant ou après lecture | Date | Ce qui avait été vu |
| --- | --- | --- | --- |
| Le taux de poursuite propre d'un BTS n'est lu que si son rattachement Inserjeunes a une seule ligne, masquée comprise | après lecture du calcul de la version 35 | 14 décembre 2026 | le calcul de la version 35 (SHA-256 `31ded38b8b147ef236362961db5b7be4ed9b8b2f12bf34060dfe5ecadff5802a`) et une remarque de relecture : le code retirait les lignes au taux masqué avant de vérifier qu'il n'en restait qu'une ; compté ensuite sur l'entrepôt : 135 BTS ont un rattachement à plusieurs lignes dont une seule publie son taux |

Aucun autre nombre n'a été recalculé avant ce dépôt.

## 1. L'erreur et sa correction

- La version 29 (section 3) lit le taux de poursuite propre d'un BTS par la règle du socle : une seule ligne Inserjeunes pour son
  rattachement, sinon « plusieurs lignes » et le taux moyen de sa voie.
- Le code gardait seulement les lignes au taux publié, puis vérifiait qu'il en restait une : un rattachement à deux lignes dont une
  masquée était lu comme une ligne unique, et son taux comme celui de la formation.
- La correction : l'unicité se vérifie sur **toutes** les lignes du rattachement, masquées comprises. Une ligne unique au taux
  publié donne le taux propre ; une ligne unique masquée, ou plusieurs lignes, donnent le taux moyen de la voie.
- Le taux moyen de la voie garde seulement les taux publiés, comme avant.

## 2. Les calculs gardés à part

- Le calcul de la version 35 est gardé tel quel sous le nom `docs/robustesse/demande-offre-resultat-code-fautif-v35.json`, avec
  son empreinte. Aucun critère ni aucune page ne le lit comme résultat ; la page de méthode dit qu'il existe et pourquoi. Les
  fichiers des versions 29 à 34 restent eux aussi à part.
- Le calcul est refait **une fois**, en entier, avec la même graine, sur le même entrepôt que le calcul de la version 35, dans
  `docs/robustesse/demande-offre-resultat.json`, son empreinte dans son propre commit. Comparé au calcul de la version 35, il ne
  peut différer que dans les sortants par type (`sortants`, `sortants_sans_lien`, `part_sortants_sans_lien`) ; un écart ailleurs
  arrête tout.

## 3. Nombres gelés repris des versions 0 à 35

- **Test de stabilité T3 :** 5 000 tirages, graine 2027 (graine 2028 pour le T3 confirmatoire des versions 6 et 26).
- **Simulations conjointes :** 10 000 tirages (version 8), graine 2027.
- **Effet minimal détectable :** au-delà d'un gain de 15 %, non concluant (versions 0 et 3).
- **Version 16 :** λ = 0,67 ; poids 0,60 et 0,40 ; une classe seule à partir de 70 %.
- **Version 26 :** la porte vers la version 2 ne s'ouvre que par le T3 confirmatoire (A, sinon B, sinon fermée).
- **Versions 27 à 35 :** inchangées sauf le rattachement unique d'un BTS à Inserjeunes.
- **Placebos :** marge d'équivalence 0,12 point de logarithme.
- **Tendances préalables :** bornes de Rambachan et Roth avec M̄ = 1.
- **Critères de retrait :** ceux de la section 5 de la version 0.

## 4. Ce que ce document n'autorise pas

Il ne change rien à ce que voient les élèves, n'ouvre pas la porte de la version 2 et ne calcule aucune projection 2035 tant
qu'elle est fermée. Il ne change aucune règle ni aucun seuil : un changement de règle est une nouvelle version.
