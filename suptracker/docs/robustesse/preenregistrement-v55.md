# Robustesse 2035 — pré-enregistrement, version 55 : le type de diplôme dans les résultats par formation

Figé le 16 décembre 2026, après la relecture de Codex sur la PR #241 (défaut signalé, déclaré ici).

Cette version **s'ajoute** à la version 0 et aux versions 1 à 54. Les fichiers des versions précédentes ne sont pas réécrits.

## 0. Journal des écarts

| Élément | Avant ou après lecture | Date | Ce qui avait été vu |
| --- | --- | --- | --- |
| Le défaut (section 1) | **après** | 16 décembre 2026 | le résultat publié de la version 54 : 1 815 formations comptées sous « Autre formation », et un tiret à la place de la part de leurs sortants sans lien sur la page |
| La correction (section 2) et la liste des champs qui peuvent changer (section 3) | avant le calcul refait | 16 décembre 2026 | aucune projection faite avec la correction |

## 1. Le défaut

Dans les versions 51 à 54, le type écrit dans chaque ligne du fichier par formation (`type`) et dans le résumé par type
(`par_type`) est celui qui choisit la loi de persistance des candidatures (`ρ_C`) : « master » pour MonMaster, sinon la **filière
Parcoursup**. Pour la filière « Autre formation », il range ensemble les DCG, les diplômes d'État paramédicaux, les DN MADE et les
autres diplômes. Le résumé des sortants par type (`sortants_par_type`) lit, lui, le **type de diplôme** classé par la version 28.
Les deux résumés ne se rejoignent donc pas, et la page ne peut pas donner la part des sortants sans lien de ce groupe.

Le choix de la loi de `ρ_C` n'est pas touché : il suit toujours la filière (précision 7 de la version 51).

## 2. La correction

- Le type écrit dans chaque ligne par formation et dans `par_type` devient le **type de diplôme** classé (`type`), le même que
  celui de `sortants_par_type`, y compris les types corrigés par la section 4 de la version 54.
- La page de méthode imprime les empreintes des fichiers de la projection qu'elle montre (version 55, sinon 54, sinon 53).

## 3. La projection refaite

- La projection de la version 54 est refaite **une fois**, avec la même graine, les mêmes lois, les mêmes liens et l'entrepôt
  épinglé des versions 51 à 54.
- Le calcul s'arrête sans rien écrire si un champ bouge hors de cette liste : dans le fichier des familles, `formations.par_type`
  (et la version, l'empreinte du pré-enregistrement et les précisions) ; dans le fichier par formation, le champ `type` de chaque
  ligne (et la version et l'empreinte du pré-enregistrement). Tout le reste doit être identique à la version 54. Un calcul arrêté
  est gardé à part avec son empreinte.
- La projection de la version 54 reste publiée avec son empreinte ; celle de la version 55 devient la référence de la page.

## 4. Nombres gelés repris des versions 0 à 54

- **Simulations conjointes :** 10 000 tirages (version 8), graine 2027.
- **Test de stabilité T3 :** 5 000 perturbations ; graine 2028 pour le T3 du jour (version 50).
- **E2 :** seuil `ln 0,9` sur 2031-2035 ; centiles 5, 25, 50, 75 et 95.
- **π :** loi de Dirichlet de concentration 5 (sensibilité 2 à 20).
- **Effet minimal détectable :** au-delà d'un gain de 15 %, non concluant (versions 0 et 3).
- **Placebos :** marge d'équivalence 0,12 point de logarithme.
- **Tendances préalables :** bornes de Rambachan et Roth avec M̄ = 1.
- **Critères de retrait :** ceux de la section 5 de la version 0.

## 5. Ce que ce document n'autorise pas

Il ne change rien à ce que lisent les élèves. Il ne lit pas les liens repris par le propriétaire
(`liens-v54-reprises-final.xlsx`), qui passeront par une version à part. Il n'autorise pas à refaire la projection plus d'une fois.
