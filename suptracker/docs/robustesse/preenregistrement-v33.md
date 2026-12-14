# Robustesse 2035 — pré-enregistrement, version 33 : l'intitulé d'un master lu sur sa dernière session

Déposé le 14 décembre 2026 dans le dépôt public de SupCompass. L'empreinte SHA-256 de ce fichier est publiée sur la page
« Comment on calcule la robustesse 2035 » (`/robustesse`), à côté de celles des versions 0 à 32.

Cette version **s'ajoute** aux versions 0 à 32. Elle ne change aucune règle : elle corrige une erreur de code trouvée en comparant
le calcul de la version 32 à celui de la version 31, comme la version 19 l'a fait pour la chaîne de la version 16.

Tout reste en ombre : la porte de la version 2 est fermée (version 26). Rien de ce que lit un élève ne change.

## 0. Journal des écarts

| Élément | Avant ou après lecture | Date | Ce qui avait été vu |
| --- | --- | --- | --- |
| Intitulé d'un master = celui de sa dernière session MonMaster | après lecture du calcul de la version 32 | 14 décembre 2026 | le calcul de la version 32 (SHA-256 `45095a837d0e747305381b6a6e12d529a20271c602a3d07e063bcfe0fb700d05`), arrêté par sa propre règle (section 2 de la version 32) : en plus des écoles, un master (`2000131TMJY6`) passait de « sans lien vers un métier » à « avec lien » ; la cause, cherchée ensuite : 26 masters ont plusieurs intitulés selon la session, et le code gardait celui de la dernière ligne lue, dans un ordre que l'entrepôt ne fixe pas |

Aucun autre nombre n'a été recalculé avant ce dépôt.

## 1. L'erreur et sa correction

- La version 28 (sections 5 et 6) relie un master à ses métiers par son intitulé (`core.master_onisep`). Un même master (`ifc`)
  peut changer d'intitulé d'une session à l'autre : 26 masters sont dans ce cas.
- Le code gardait l'intitulé de la dernière ligne lue, sans ordre fixé : le lien vers les métiers pouvait changer d'un entrepôt à
  l'autre sans qu'aucune donnée ne change.
- La correction : l'intitulé d'un master est celui de sa **session la plus récente** (`max(session)`), quel que soit l'ordre des
  lignes. Aucune autre lecture du calcul ne dépend de l'ordre des lignes (vérifié : licences, BUT, BTS et formations Parcoursup ont
  une seule ligne par clé).

## 2. Les calculs gardés à part

- Le calcul arrêté de la version 32 est gardé tel quel sous le nom `docs/robustesse/demande-offre-resultat-arrete-v32.json`, avec
  son empreinte. Aucun critère ni aucune page ne le lit comme résultat ; la page de méthode dit qu'il existe et pourquoi. Les
  fichiers des versions 29, 30 et 31 restent eux aussi à part.
- Le calcul est refait **une fois**, en entier, avec la même graine, sur le même entrepôt que le calcul arrêté, dans
  `docs/robustesse/demande-offre-resultat.json`, son empreinte dans son propre commit. Comparé au calcul arrêté, il ne peut
  différer que dans les liens des masters vers les métiers et ce qui en découle (`sans_lien`, `sortants_sans_lien`,
  `part_sortants_sans_lien` des masters) ; un écart ailleurs arrête tout.

## 3. Nombres gelés repris des versions 0 à 32

- **Test de stabilité T3 :** 5 000 tirages, graine 2027 (graine 2028 pour le T3 confirmatoire des versions 6 et 26).
- **Simulations conjointes :** 10 000 tirages (version 8), graine 2027.
- **Effet minimal détectable :** au-delà d'un gain de 15 %, non concluant (versions 0 et 3).
- **Version 16 :** λ = 0,67 ; poids 0,60 et 0,40 ; une classe seule à partir de 70 %.
- **Version 26 :** la porte vers la version 2 ne s'ouvre que par le T3 confirmatoire (A, sinon B, sinon fermée).
- **Versions 27 à 32 :** inchangées sauf l'intitulé des masters.
- **Placebos :** marge d'équivalence 0,12 point de logarithme.
- **Tendances préalables :** bornes de Rambachan et Roth avec M̄ = 1.
- **Critères de retrait :** ceux de la section 5 de la version 0.

## 4. Ce que ce document n'autorise pas

Il ne change rien à ce que voient les élèves, n'ouvre pas la porte de la version 2 et ne calcule aucune projection 2035 tant
qu'elle est fermée. Il ne change aucune règle ni aucun seuil : un changement de règle est une nouvelle version.
