# Robustesse 2035 — pré-enregistrement, version 32 : la poursuite d'études des écoles

Déposé le 14 décembre 2026 dans le dépôt public de SupCompass. L'empreinte SHA-256 de ce fichier est publiée sur la page
« Comment on calcule la robustesse 2035 » (`/robustesse`), à côté de celles des versions 0 à 31.

Cette version **s'ajoute** aux versions 0 à 31. Elle ne change aucune règle : elle corrige une erreur de code signalée par la
relecture automatique du code sur le résultat de la version 31, comme la version 19 l'a fait pour la chaîne de la version 16.

Tout reste en ombre : la porte de la version 2 est fermée (version 26). Rien de ce que lit un élève ne change.

## 0. Journal des écarts

| Élément | Avant ou après lecture | Date | Ce qui avait été vu |
| --- | --- | --- | --- |
| Poursuite d'études d'une école lue dans sa propre ligne InserSup | après lecture du résultat de la version 31 | 14 décembre 2026 | le résultat de la version 31 (SHA-256 `073fa840ac34feaafd61602fc3804fcdadccf090385706b7b2983f9ae32f6458`) : les 585 formations d'écoles d'ingénieurs et les 256 d'écoles de commerce lisent toutes la part nationale de leur type ; sortants de la dernière promotion estimés à 17 859,8 et 12 632,2 |

Aucun autre nombre n'a été recalculé avant ce dépôt.

## 1. L'erreur et sa correction

- La version 29 (section 3) dit : « q_pours InserSup : `c / (n + c)` de la cellule du socle (poursuivants `c`, sortants `n`, à
  l'horizon et la promotion de la cellule) ; part nationale de son type » sinon.
- La cellule du socle d'une école (version 4, sa propre ligne InserSup) gardait les sortants `n` mais pas les poursuivants `c`,
  alors que la ligne lue les publie. La part nationale était donc prise pour toutes les écoles, même celles qui ont leur chiffre.
- La correction : la cellule d'une école garde aussi `c`, lu sur la même ligne, au même horizon et à la même promotion que `n`.
  Aucun autre nombre du socle ne change (le taux d'emploi stable ne lit pas `c`).
- L'entrepôt est reconstruit avec cette cellule avant le nouveau calcul.

## 2. Le résultat de la version 31, gardé à part

- Le fichier du calcul de la version 31 est gardé tel quel sous le nom
  `docs/robustesse/demande-offre-resultat-code-fautif-v31.json`, avec son empreinte. Aucun critère ni aucune page ne le lit comme
  résultat ; la page de méthode dit qu'il existe et pourquoi. Les fichiers fautifs des versions 29 et 30 restent eux aussi à part.
- Le calcul est refait **une fois**, en entier, avec la même graine, dans `docs/robustesse/demande-offre-resultat.json`, son
  empreinte dans son propre commit. Tout ce qui ne dépend pas de la poursuite d'études des écoles doit être identique au calcul de
  la version 31 ; un écart ailleurs arrête tout.

## 3. Nombres gelés repris des versions 0 à 31

- **Test de stabilité T3 :** 5 000 tirages, graine 2027 (graine 2028 pour le T3 confirmatoire des versions 6 et 26).
- **Simulations conjointes :** 10 000 tirages (version 8), graine 2027.
- **Effet minimal détectable :** au-delà d'un gain de 15 %, non concluant (versions 0 et 3).
- **Version 16 :** λ = 0,67 ; poids 0,60 et 0,40 ; une classe seule à partir de 70 %.
- **Version 26 :** la porte vers la version 2 ne s'ouvre que par le T3 confirmatoire (A, sinon B, sinon fermée).
- **Versions 27 à 31 :** inchangées sauf la poursuite d'études des écoles.
- **Placebos :** marge d'équivalence 0,12 point de logarithme.
- **Tendances préalables :** bornes de Rambachan et Roth avec M̄ = 1.
- **Critères de retrait :** ceux de la section 5 de la version 0.

## 4. Ce que ce document n'autorise pas

Il ne change rien à ce que voient les élèves, n'ouvre pas la porte de la version 2 et ne calcule aucune projection 2035 tant
qu'elle est fermée. Il ne change aucune règle ni aucun seuil : un changement de règle est une nouvelle version.
