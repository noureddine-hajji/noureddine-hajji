# Robustesse 2035 — pré-enregistrement, version 37 : le décompte des BTS par source de leur taux de poursuite peut bouger

Déposé le 14 décembre 2026 dans le dépôt public de SupCompass. L'empreinte SHA-256 de ce fichier est publiée sur la page
« Comment on calcule la robustesse 2035 » (`/robustesse`), à côté de celles des versions 0 à 36.

Cette version **s'ajoute** aux versions 0 à 36. Elle ne change aucune règle ni aucun code : elle complète la liste de ce que le calcul de la version 36 pouvait changer, comme
la version 33 l'a fait après le calcul arrêté de la version 32.

Tout reste en ombre : la porte de la version 2 est fermée (version 26). Rien de ce que lit un élève ne change.

## 0. Journal des écarts

| Élément | Avant ou après lecture | Date | Ce qui avait été vu |
| --- | --- | --- | --- |
| Le décompte des BTS par source de leur taux de poursuite (`q_pours`) peut bouger, en plus des sortants | après lecture du calcul de la version 36 | 14 décembre 2026 | le calcul de la version 36 (SHA-256 `ec901499b5fb06eee422fd06d91838dcba4766adbd8301064e94238299119b9c`), arrêté par sa propre règle (section 2 de la version 36) : en plus des sortants des BTS, le décompte de leurs sources passait de 2 798 BTS lus sur leur propre ligne Inserjeunes et 2 553 sur la moyenne de leur voie à 2 663 et 2 688 ; la cause est la correction elle-même (135 rattachements à plusieurs lignes), que la liste de la version 36 avait oublié de nommer |

Aucun autre nombre n'a été recalculé avant ce dépôt.

## 1. Ce qui change

- Aucune règle ni aucun code : la correction de la version 36 reste telle quelle.
- La liste de ce qui peut différer du calcul de la version 35 s'agrandit : les sortants par type (`sortants`,
  `sortants_sans_lien`, `part_sortants_sans_lien`) **et** le décompte des formations par source de leur taux de poursuite
  (`q_pours`).

## 2. Les calculs gardés à part

- Le calcul arrêté de la version 36 est gardé tel quel sous le nom `docs/robustesse/demande-offre-resultat-arrete-v36.json`, avec
  son empreinte. Aucun critère ni aucune page ne le lit comme résultat ; la page de méthode dit qu'il existe et pourquoi. Le
  calcul de la version 35 et ceux des versions 29 à 34 restent eux aussi à part.
- Le calcul est refait **une fois**, en entier, avec la même graine, sur le même entrepôt, dans
  `docs/robustesse/demande-offre-resultat.json`, son empreinte dans son propre commit. Comparé au calcul arrêté de la version 36,
  il ne peut différer que dans le numéro de version ; comparé au calcul de la version 35, il ne peut différer que dans les
  sortants par type et dans le décompte par source du taux de poursuite ; un écart ailleurs arrête tout.

## 3. Nombres gelés repris des versions 0 à 36

- **Test de stabilité T3 :** 5 000 tirages, graine 2027 (graine 2028 pour le T3 confirmatoire des versions 6 et 26).
- **Simulations conjointes :** 10 000 tirages (version 8), graine 2027.
- **Effet minimal détectable :** au-delà d'un gain de 15 %, non concluant (versions 0 et 3).
- **Version 16 :** λ = 0,67 ; poids 0,60 et 0,40 ; une classe seule à partir de 70 %.
- **Version 26 :** la porte vers la version 2 ne s'ouvre que par le T3 confirmatoire (A, sinon B, sinon fermée).
- **Versions 27 à 36 :** inchangées.
- **Placebos :** marge d'équivalence 0,12 point de logarithme.
- **Tendances préalables :** bornes de Rambachan et Roth avec M̄ = 1.
- **Critères de retrait :** ceux de la section 5 de la version 0.

## 4. Ce que ce document n'autorise pas

Il ne change rien à ce que voient les élèves, n'ouvre pas la porte de la version 2 et ne calcule aucune projection 2035 tant
qu'elle est fermée. Il ne change aucune règle ni aucun seuil : un changement de règle est une nouvelle version.
