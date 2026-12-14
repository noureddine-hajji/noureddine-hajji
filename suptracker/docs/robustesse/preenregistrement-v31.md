# Robustesse 2035 — pré-enregistrement, version 31 : deux erreurs de code des modules 3.3 et 3.4

Déposé le 14 décembre 2026 dans le dépôt public de SupCompass. L'empreinte SHA-256 de ce fichier est publiée sur la page
« Comment on calcule la robustesse 2035 » (`/robustesse`), à côté de celles des versions 0 à 30.

Cette version **s'ajoute** aux versions 0 à 30. Elle ne change aucune règle : elle corrige deux erreurs de code signalées par la
relecture automatique du code sur le résultat de la version 30, comme la version 19 l'a fait pour la chaîne de la version 16.

Tout reste en ombre : la porte de la version 2 est fermée (version 26). Rien de ce que lit un élève ne change.

## 0. Journal des écarts

| Élément | Avant ou après lecture | Date | Ce qui avait été vu |
| --- | --- | --- | --- |
| Résidus `υ` calculés avec l'espérance de la loi tronquée de `ρ_C` | après lecture du résultat de la version 30 | 14 décembre 2026 | le résultat de la version 30 (SHA-256 `bd908acae1b1bc0ad7d99b54f5b7c4d0b84f1b46c3282b90fdfc1052e6cfed54`) : écarts-types de `υ` de 0,25 (prépas) à 1,47 (formations sociales) ; les lois de `ρ_C` publiées (centre 4,735 et écart-type 8,14 pour la loi commune ; 0,972 et 0,259 pour les BTS ; −0,572 et 0,119 pour les prépas) |
| Parts `π` pondérées par code FAP-2009, pas par famille | après lecture du résultat de la version 30 | 14 décembre 2026 | le même résultat ; aucun nombre publié ne lit les valeurs de `π`, seulement le fait qu'elles existent |

Aucun autre nombre n'a été recalculé avant ce dépôt. Les espérances citées en section 1 sont calculées à partir des lois déjà
publiées, par la formule de la loi normale tronquée.

## 1. Les deux erreurs et leur correction

- **`υ` (version 29, section 2).** « Les résidus prennent pour `ρ_C` la moyenne de la loi de son type. » Pour une loi normale
  tronquée à [0 ; 0,99], cette moyenne est son **espérance** : `μ + σ × (φ(α) − φ(β)) / (Φ(β) − Φ(α))`, avec
  `α = (0 − μ) / σ` et `β = (0,99 − μ) / σ`. Le code prenait `μ`, le centre de la loi avant troncature, une valeur que la loi ne
  peut pas tirer (4,735 pour la loi commune). Espérances des lois publiées : loi commune 0,500, BTS 0,777, prépas 0,023. La loi
  uniforme garde son milieu, 0,495, qui est son espérance.
- **`π` (version 28, section 5).** « Dans un code ROME, chaque code FAP-2009 » compte autant. Le code donnait le même poids à chaque
  **famille** atteinte par le code ROME, quel que soit le nombre de ses codes FAP-2009. La correction : chaque code FAP-2009 du
  code ROME reçoit la même part, puis les parts sont additionnées par famille. Un code FAP-2009 sans famille garde sa part hors de
  `π`, qui est ensuite ramené à une somme de 1 comme avant.
- Aucune autre quantité n'est touchée. Les lois de `ρ_C` gardent leur centre et leur écart-type publiés : les tirages lisaient déjà
  la loi tronquée, pas son centre.

## 2. Le résultat de la version 30, gardé à part

- Le fichier du calcul de la version 30 est gardé tel quel sous le nom
  `docs/robustesse/demande-offre-resultat-code-fautif-v30.json`, avec son empreinte. Aucun critère ni aucune page ne le lit comme
  résultat ; la page de méthode dit qu'il existe et pourquoi. Le fichier fautif de la version 29 reste lui aussi à part.
- Le calcul de la version 29 (section 7, « maintenant »), corrigé par la version 30, est refait **une fois**, en entier, avec la
  même graine, dans `docs/robustesse/demande-offre-resultat.json`, son empreinte dans son propre commit. Tout ce qui ne dépend ni de
  `υ` ni de `π` doit être identique au calcul de la version 30 ; un écart ailleurs arrête tout.
- Chaque loi de `ρ_C` publie aussi son espérance.

## 3. Nombres gelés repris des versions 0 à 30

- **Test de stabilité T3 :** 5 000 tirages, graine 2027 (graine 2028 pour le T3 confirmatoire des versions 6 et 26).
- **Simulations conjointes :** 10 000 tirages (version 8), graine 2027.
- **Effet minimal détectable :** au-delà d'un gain de 15 %, non concluant (versions 0 et 3).
- **Version 16 :** λ = 0,67 ; poids 0,60 et 0,40 ; une classe seule à partir de 70 %.
- **Version 26 :** la porte vers la version 2 ne s'ouvre que par le T3 confirmatoire (A, sinon B, sinon fermée).
- **Versions 27 à 30 :** inchangées sauf `υ` et `π`.
- **Placebos :** marge d'équivalence 0,12 point de logarithme.
- **Tendances préalables :** bornes de Rambachan et Roth avec M̄ = 1.
- **Critères de retrait :** ceux de la section 5 de la version 0.

## 4. Ce que ce document n'autorise pas

Il ne change rien à ce que voient les élèves, n'ouvre pas la porte de la version 2 et ne calcule aucune projection 2035 tant
qu'elle est fermée. Il ne change aucune règle ni aucun seuil : un changement de règle est une nouvelle version.
