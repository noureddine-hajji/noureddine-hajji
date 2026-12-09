# Robustesse 2035 — pré-enregistrement, version 6 : les poids sans critère de salaire, et un T3 confirmatoire

Déposé le 9 décembre 2026 dans le dépôt public de SupCompass. L'empreinte SHA-256 de ce fichier est publiée sur la page
« Comment on calcule la robustesse 2035 » (`/robustesse`), à côté de celles des versions 0 à 5.

Cette version **s'ajoute** aux versions 0, 1, 2, 3, 4 et 5. Tout ce qu'elles fixent reste valable, sauf le seul point de
la section 2. Le propriétaire a choisi ce changement le 9 décembre 2026, parmi deux options qui lui étaient présentées.

## 0. Ce qui a été vu avant ce dépôt

Ce changement est décidé **après** la lecture du test de stabilité T3 de la règle 3.8. Tout ce qui a été regardé est listé
ici, pour que le lecteur puisse juger.

- **T3 de la version 3, lu le 7 décembre 2026 :** 81,5 % des formations gardent leur niveau le plus probable, 2,07 % changent
  de deux niveaux ou plus. Le critère n'est pas rempli (90 % et 1 %).
- **Diagnostic, 9 décembre 2026.** Sans critère 2 (BTS et BUT), la version 3 donne les poids 2/3 et 1/3. Le critère 1 seul
  pèse alors 0,667, juste sous la concordance λ = 0,67 : un écart de 0,003. Le moindre tirage des poids le fait passer
  au-dessus, et le niveau change. Ces 2 168 formations gardent leur niveau dans 67,8 % des tirages seulement.
- **Ce défaut est de construction.** La version 3 voulait que le critère 1 soit nécessaire et soutenu par un autre critère.
  Avec 2/3 et 1/3, cette intention ne tient qu'à 0,003 près.
- **Deux variantes ont été mesurées, à titre exploratoire, sur l'entrepôt du 9 décembre 2026** (graine 2027, 1 000 tirages
  des poids, 500 tirages des chiffres) :
  - poids 0,50 et 0,50 sans critère 2 : 91,8 % au même niveau, 2,02 % à deux niveaux ou plus ;
  - la même chose, et aucun niveau pour une formation dont les deux niveaux les plus probables ne se touchent pas : 90,7 % et
    0,65 %, mais 3 457 formations classées au lieu de 5 335.
- **Le propriétaire a retenu la première variante seule.** La seconde n'est pas adoptée.

## 1. Pourquoi 0,50 et 0,50

- La version 3, section 4.3, fixe déjà la règle quand deux critères n'en font plus qu'un : « les poids deviennent 0,50 et
  0,50 si les critères 2 et 3 fusionnent ».
- Avec deux critères à 0,50, le critère 1 seul (0,50) reste sous λ = 0,67. Les deux critères réunis (1,00) le dépassent
  largement. L'intention de la version 3 tient alors avec une marge de 0,17 de chaque côté.
- Le choix vient d'une règle déjà écrite, pas d'une recherche du meilleur résultat. Le résultat du T3 l'a seulement révélé.

## 2. Le seul changement

- **Sans critère 2, les poids des critères 1 et 3 sont 0,50 et 0,50**, au lieu de 2/3 et 1/3.
- Cela vaut partout où la règle 3.8 classe une formation sans critère 2 : les BTS et les BUT de la règle 3.8, et les lectures
  de la version 4 qui reprennent cette règle.
- La page de méthode le dit, avec la date et le numéro de cette version.

## 3. Ce qui ne change pas

- Les poids à trois critères : 0,50, 0,25 et 0,25.
- La concordance λ = 0,67, les seuils q, p et v, le plancher, le veto.
- Les profils b1 à b4, gelés avec leur empreinte. Ils ne dépendent pas des poids.
- 10 000 tirages conjoints par formation, graine 2027 ; la classe affichée seule à partir de 70 %.
- Les tests déjà lus de la version 4 gardent leur verdict. Les relire avec ces poids est exploratoire.

## 4. Le statut du test T3

- **Le T3 recalculé avec ces poids sur les données déjà regardées est exploratoire.** La page de méthode l'écrit à côté du
  chiffre.
- **Le T3 confirmatoire** est le premier calculé sur un entrepôt dont les données d'insertion sont nouvelles, par rapport à
  celles du 9 décembre 2026 :
  - Inserjeunes : un autre millésime que « cumul 2023-2024 » ;
  - ou InserSup : une promotion plus récente que 2024.
- **Le T3 confirmatoire utilise la graine 2028 au lieu de 2027**, pour les poids comme pour les chiffres. Les tirages sont
  donc neufs. C'est la seule différence avec le T3 de la version 0.
- **Ses autres réglages et son critère sont ceux de la version 0**, rappelés à la section 6. Son verdict est publié tel
  quel, réussi ou raté.
- **La mesure du T3 exploratoire reste publiée** à côté du confirmatoire, sans être effacée.

## 5. Ce que ce document n'autorise pas

Comme les versions précédentes, il ne change rien à ce que voient les élèves. Le modèle publié reste la version 2027.3 /
2027.9-f et ses suivantes, jusqu'aux conditions de la section 7 de la version 3 : T1-p réussi et T3 réussi sur le nouveau
modèle. T1-p n'a pas battu la formule publiée reconstruite (résultat du 8 décembre 2026) : ces conditions ne sont pas
remplies.

## 6. Nombres gelés repris des versions 0 à 5

- **Test de stabilité T3 :** 5 000 tirages, graine 2027, coefficient de variation 25 % du plus grand poids.
- **Critère de T3 :** au moins 90 % des unités dans la même classe, au plus 1 % à deux classes d'écart, moitié moins de
  changements que la référence.
- **Garde-fou :** recalcul des scores publiés à 0,15 point près.
- **Placebos :** marge d'équivalence 0,12 point de logarithme.
- **Tendances préalables :** bornes de Rambachan et Roth avec M̄ = 1.
- **Critères de retrait :** ceux de la section 5 de la version 0.
- **Effet minimal détectable :** au-delà d'un gain de 15 %, non concluant (versions 0 et 3).
