# Robustesse 2035 — pré-enregistrement, version 46 : juger la stabilité sur ce que lit l'élève, et un stock qui combine les flux et la tendance

Déposé le 15 décembre 2026 dans le dépôt public de SupCompass. L'empreinte SHA-256 de ce fichier est publiée sur la page
« Comment on calcule la robustesse 2035 » (`/robustesse`), à côté de celles des versions 0 à 45.

Cette version **s'ajoute** aux versions 0 à 45. Le propriétaire l'a décidée le 15 décembre 2026 (« Oui, rédige le pré-enregistrement
46 avec les deux volets »), après lecture des résultats du test de stabilité T3 (versions 25 et 26) et du critère du stock (versions
39, 43, 44 et 45). Elle a deux volets indépendants : le test de stabilité T3 du classement (section 1) et le stock du module 3.4
(section 2). Les fichiers des versions précédentes ne sont pas réécrits. Tout reste en ombre : rien de ce que lit un élève ne change.

## 0. Journal des écarts

| Élément | Avant ou après lecture | Date | Ce qui avait été vu |
| --- | --- | --- | --- |
| T3 jugé sur la lecture affichée (section 1), au lieu de la classe la plus probable (version 16, section 7) | **après** | 15 décembre 2026 | T3 de la version 25 (81,4 % de même classe, 4,67 % à deux classes) et de la version 26 (A 81,3 % / 4,82 %, B 84,4 % / 2,44 %) ; diagnostic du 12 décembre : une lecture proche (classe perturbée parmi les classes affichées) donnait 88,6 % sur le classement de la version 25 ; elle n'a jamais été calculée sur A ni sur B de la version 26 |
| Stock = moyenne à poids égaux, en logarithme, de l'addition des flux (version 39) et de la tendance (section 2) | **après** | 15 décembre 2026 | les scores de la version 45 : module 0,0680, emploi gardé 0,0815, tendance 0,0653 ; rapport à la tendance 1,04, borne haute 1,23 ; aucune combinaison n'a été calculée |
| Conséquence connue d'avance (section 2.4) : sur 2015-2024, la règle A2 est atteinte par construction | **après** | 15 décembre 2026 | la borne haute 1,23 de la version 45 : la borne de la combinaison est au plus (1,23 + 1) / 2 ≈ 1,12, sous 1,15 |

Ce que cette version mesure sur des données déjà lues est donc **exploratoire**. Seuls les jugements sur des données jamais lues
(sections 1.4 et 2.5) sont **confirmatoires**.

## 1. Volet 1 : le test de stabilité T3 juge ce que lit l'élève

### 1.1 Pourquoi

Le diagnostic du 12 décembre a montré que l'instabilité vient des perturbations que le cahier des charges impose (seuil de salaire
± 10 %, retrait du salaire, lecture à 24 mois au lieu de 30), pas d'un manque de précision des chiffres d'entrée : ceux-ci sont déjà
les lois a posteriori du modèle 3.6, qui lisse toutes les promotions et tous les horizons d'une formation (version 16, section 4).
Une formation proche d'une frontière change de classe la plus probable sous la moindre perturbation. Or l'élève ne lit pas la
classe la plus probable : il lit une classe seule quand sa probabilité atteint 70 %, sinon « Entre X et Y » (version 16, section 6).
Le test juge désormais si **cette phrase reste vraie** sous perturbation.

### 1.2 La mesure, fixée avant tout calcul

Pour chaque formation classée et chaque perturbation :

- **Lecture de référence `L`** : la lecture affichée (règle de la version 16 : une classe seule à partir de 70 %, sinon les deux plus
  probables ; égalité de probabilité : la plus haute d'abord), calculée **sans perturbation** sur les mêmes 500 tirages communs que
  le T3 de la version 16 (pas sur les 2 000 tirages de la classe publiée).
- **Classe perturbée `c′`** : la classe la plus probable sous la perturbation (égalité : la plus haute), sur ces 500 tirages,
  exactement comme dans la version 16.
- **Stable** quand `c′` appartient à `L`.
- **Écart de deux classes ou plus** quand la distance de `c′` à la classe la plus proche de `L` atteint 2.

Les perturbations, leur nombre (5 000), leurs lois, les tirages communs, le plafond et les classements A et B sont ceux des versions
16, 17 et 26, inchangés. La règle des 70 % n'est pas modifiée : un seuil plus haut donnerait plus de « Entre X et Y » et un test plus
facile ; il reste celui de la version 16.

### 1.3 La règle de réussite (seuils inchangés)

- au moins **90 %** des formations stables (moyenne sur les 5 000 perturbations) ;
- au plus **1 %** à deux classes d'écart ou plus ;
- au plus la moitié des changements de la référence (le modèle publié, qui n'affiche qu'un niveau : sa mesure de la version 17,
  section 2.10, est inchangée).

Publiés à côté, sans décider : la part des formations dont la lecture de référence est une classe seule, pour A et pour B ; la mesure
de la version 16 (même classe la plus probable), qui reste calculée.

### 1.4 Exploratoire, confirmatoire et porte

- **Exploratoire, maintenant :** sur les classes déjà construites, graine 2027, pour A et B. Il n'ouvre jamais la porte.
- **Confirmatoire :** au premier entrepôt qui contient des données d'insertion plus récentes que celles déjà vues (règle de la version
  26 : une cellule du modèle, emploi stable ou salaire, postérieure à 2024), graine 2028, mêmes règles. Il est enregistré une seule
  fois et n'est jamais refait.
- **La porte vers la version 2** lit ce T3 confirmatoire, dans l'ordre de la version 26 : A s'il réussit, sinon B, sinon fermée. La
  mesure de la version 16 ne décide plus. Les conditions de couverture et de T4 et la règle de retrait sont inchangées.

### 1.5 Le calcul

Fait une fois par un script, qui doit d'abord retrouver exactement le T3 exploratoire publié de la version 26 (même classe et deux
classes, pour A et B) avec la mesure de la version 16, sinon il s'arrête sans rien écrire. Écrit dans
`docs/robustesse/t3-v46.json`, avec l'empreinte de ce document ; son empreinte dans son propre commit.

## 2. Volet 2 : un stock qui combine l'addition des flux et la tendance

### 2.1 Pourquoi

Le stock de la version 39 additionne chaque année les flux de « Les métiers en 2030 » sans jamais tenir compte de l'emploi observé :
une erreur de flux s'accumule. La tendance passée suit mieux l'emploi, mais elle ne sait pas faire réagir le stock à un scénario. La
norme en prévision est de **combiner** les deux. Les poids égaux sont fixés d'avance : estimer le poids demanderait une période passée
où les flux publiés à l'époque couvraient les mêmes années, et, sur des échantillons courts, des poids égaux font en général aussi bien
que des poids estimés.

### 2.2 Le stock combiné

Pour chaque famille `r` et chaque année `t` :

`ln Ñ[r, t] = 0,5 × ln N39[r, t] + 0,5 × ln NT[r, t]`

- `N39` : la reconstitution de la version 39, telle qu'elle est jugée par la version 45 (départ : emploi Dares de 2015 ; flux de
  « Les métiers en 2030 » ; emploi observé, pas lissé) ;
- `NT` : la tendance de la version 45, `E[r, 2015] × exp(g[r] × (t − 2015))`, `g[r] = ln(E[r, 2015] / E[r, 2005]) / 10`.

Rien d'autre ne change : mêmes 81 familles, même série, même passage.

### 2.3 Le jugement : les règles de la version 45, telles quelles

Le stock combiné est jugé par les règles A1, A2, D1 et D2 de la version 45, avec ses mesures, ses poids, ses 5 000 tirages par
domaine et ses repères P (emploi gardé) et T (tendance), sur 2016-2024, graine 2027. La lecture C et le critère de la version 27
sont publiés à côté, sans décider. Une seule tentative : ni autre poids, ni autre période de tendance.

### 2.4 Ce qu'on sait d'avance

L'erreur de la combinaison est la moyenne des deux erreurs : `ẽ = 0,5 × e39 + 0,5 × eT`. Donc, tirage par tirage, son score est au
plus la moyenne des deux scores, et son rapport à la tendance au plus `(R + 1) / 2`, `R` le rapport de la version 39. Avec la borne
haute 1,23 publiée par la version 45, la borne de la combinaison est au plus 1,12 : **A2 est atteinte par construction** sur
2016-2024. Ce résultat n'apporte donc rien sur A2 ; ce qui informe, ce sont A1, D1, D2, le rapport à la tendance publié (la
combinaison fait-elle mieux que la tendance seule ?) et le jugement confirmatoire. La page le dit.

### 2.5 Le jugement confirmatoire

Au premier entrepôt dont la série d'emploi Dares contient une année après 2024, selon la section 5 de la version 45 (année `a` seule
pour A1, A2 et D1 ; pente de 2016 à `a` pour D2 ; graine 2028), appliquée au stock combiné. Atteint, le module 3.4 est accepté
(confirmatoire) ; raté, il ne l'est pas. Écrit une fois, jamais recalculé.

### 2.6 Dans la projection

Si le module 3.4 est accepté et que la porte de la version 2 s'ouvre, la projection prend la même moyenne en logarithme : la
trajectoire de la version 39 (avec ses autres entrants) et la tendance des dix dernières années observées, prolongée. Aucune
projection n'est calculée tant que la porte est fermée.

### 2.7 Le calcul

Fait une fois par un script, qui retrouve d'abord exactement les scores et intervalles publiés par la version 45 pour le module et
ses deux repères, sinon il s'arrête sans rien écrire. Écrit dans `docs/robustesse/stock-v46.json`, avec l'empreinte de ce document ;
son empreinte dans son propre commit.

## 3. Nombres gelés repris des versions 0 à 45

- **Test de stabilité T3 :** 5 000 tirages, graine 2027 (graine 2028 pour le T3 confirmatoire des versions 6, 26 et 46) ; 500 tirages
  communs ; seuils 90 % et 1 % ; au plus la moitié des changements de la référence.
- **Version 16 :** λ = 0,67 ; poids 0,60 et 0,40 ; une classe seule à partir de 70 %.
- **Version 26 :** classement B (emploi stable seul dans la concordance, salaire par son veto) ; la porte ne s'ouvre que par le T3
  confirmatoire (A, sinon B, sinon fermée).
- **Version 45 :** règles A1 (borne haute sous 1), A2 (borne haute au plus 1,15), D1 (au plus 0,05), D2 (au plus 0,01 par an,
  intervalle contenant 0) ; 5 000 tirages par domaine, graine 2027 ; confirmatoire graine 2028.
- **Simulations conjointes :** 10 000 tirages (version 8), graine 2027.
- **Effet minimal détectable :** au-delà d'un gain de 15 %, non concluant (versions 0 et 3).
- **Placebos :** marge d'équivalence 0,12 point de logarithme.
- **Tendances préalables :** bornes de Rambachan et Roth avec M̄ = 1.
- **Critères de retrait :** ceux de la section 5 de la version 0.

## 4. Ce que ce document n'autorise pas

Il ne change rien à ce que voient les élèves, n'ouvre pas la porte de la version 2 et ne calcule aucune projection 2035 tant qu'elle
est fermée. Il n'autorise pas à choisir entre A et B au vu du T3 exploratoire, ni à changer le poids de la combinaison au vu de son
résultat, ni à refaire un jugement confirmatoire une fois enregistré.
