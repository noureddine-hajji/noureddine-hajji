# Robustesse 2035 — pré-enregistrement, version 49 : l'estimation d'une licence sur ses seuls sortants

Déposé le 15 décembre 2026 dans le dépôt public de SupCompass. L'empreinte SHA-256 de ce fichier est publiée sur la page
« Comment on calcule la robustesse 2035 » (`/robustesse`), à côté de celles des versions 0 à 48.

Cette version **s'ajoute** à la version 0 et aux versions 1 à 48. Les fichiers des versions précédentes ne sont pas réécrits.

Le propriétaire a autorisé ce nouveau calcul le 15 décembre 2026 (« Je t'autorise à recalculer »). La relecture de la PR #236 a
relevé un défaut de la version 13. Pour une licence sans chiffre publié, le modèle du niveau C apprend la cellule du socle
(version 11). Or cette cellule mêle les sortants de licence et les diplômés de master de l'université. La fiche affiche donc, pour
une licence publiée, le chiffre de ses sortants ; pour une licence estimée, un chiffre qui mêle les deux. Les deux ne décrivent pas
les mêmes personnes.

## 0. Journal des écarts

| Élément | Avant ou après lecture | Date | Ce qui avait été vu |
| --- | --- | --- | --- |
| Modèle C des licences sur les seuls sortants (sections 1 et 2) | **avant** | 15 décembre 2026 | le test et les fourchettes de la version 13 sur la cellule mêlée (accepté pour la famille licence ; 275 licences au niveau C dans la version 14) ; aucun ajustement sur les sortants seuls n'a été calculé |
| Repli sur le niveau D (section 3) | **après** | 15 décembre 2026 | le test D de la version 13, accepté (δ 16,86, demi-largeur 12), cité sans être refait |

## 1. Ce qui change

Seule la famille « licence » du niveau C change (filières Licence et Licence_Las).

1. **La cible.** Chaque unité d'apprentissage est une licence de niveau A de la version 14. Sa valeur est le chiffre de ses
   **sortants de licence** (`e1_licence` de la cellule du socle), à **son propre horizon** (`h_licence`). Le chiffre mêlé (`e1`)
   n'est plus lu.
2. **Le reste est celui de la version 13, inchangé :**
   - le modèle (`c_fit` de la version 12, sur le logit du taux) ;
   - les effets : discipline, établissement, région ;
   - les 5 plis par établissement (graine des plis « 2027: ») ;
   - l'horizon de référence : 30 mois s'il est présent parmi les unités, sinon l'horizon le plus fréquent ;
   - la fourchette affichée : l'intervalle à 80 %.
3. **Le test, celui de la version 13 :** au moins 30 unités testées, couverture à 80 % d'au moins 0,72, couverture à 50 % d'au
   moins 0,42, erreur absolue moyenne au plus égale à celle de la médiane naïve.

## 2. Ce que le résultat décide

- **Test réussi :** chaque licence que la version 14 place au niveau C (famille licence) affiche la fourchette de ce nouveau
  modèle, confiance « réduite ». Elle décrit les sortants de licence, comme le chiffre publié des autres licences.
- **Test raté :** ces licences affichent le niveau D de la version 13 (le groupe Céreq de la licence, moins δ, plus ou moins la
  demi-largeur), quand ce test D est accepté et que le groupe a un chiffre. Le Céreq décrit aussi des sortants. Sinon, aucun
  chiffre, et la fiche le dit.

Les licences de niveau A sont inchangées. Le chiffre « avec un master de l'université » reste affiché à côté, à part.

## 3. Ce qui ne change pas

- Les échelles des versions 12 à 14, telles qu'elles sont stockées, et tout ce qui les lit (versions 16 à 26, modules 3.3 et 3.4).
- Le test S1 de la version 48 et son fichier figé.
- La cellule du socle gagne deux clés de lecture (`h_licence`, `h_masters`) ; aucun chiffre ne change. Le calcul vérifie d'abord que
  la cellule recalculée redonne le chiffre stocké de chaque licence de niveau A ; sinon il s'arrête.

## 4. Le calcul

Un script l'écrit **une seule fois** dans `docs/robustesse/licence-sortants-v49.json`. L'empreinte de ce fichier est fixée dans son
propre commit. Le script refuse de tourner si le fichier existe déjà ou si cette version n'est pas enregistrée. Le fichier contient
le test, la règle appliquée et, pour chaque licence concernée, sa fourchette et son horizon. Le site lit ce fichier seulement si son
empreinte est la bonne.

## 5. Ce que cette version reprend sans le changer

- **Version 0 :** T3 à 5 000 tirages, graine 2027, critères de retrait de sa section 5 ; inchangés, et sans objet ici (aucune
  classe affichée).
- **Placebos :** marge d'équivalence 0,12 point de logarithme.
- **Tendances préalables :** bornes de Rambachan et Roth avec M̄ = 1.
- **Version 13 :** seuils du niveau C (30 unités, 0,72 et 0,42, médiane naïve) et test D (δ, demi-largeur), tels qu'ils sont stockés.

## 6. Ce que ce document n'autorise pas

Il n'autorise pas à changer la cible, les effets, les plis, les seuils ou le repli au vu du résultat, ni à refaire le calcul une
fois publié. Il n'affiche aucune classe et n'ouvre pas la porte de la version 2. Un autre essai est une nouvelle version.
