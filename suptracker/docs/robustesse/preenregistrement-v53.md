# Robustesse 2035 — pré-enregistrement, version 53 : la liste des champs que la correction des masters peut changer

Déposé le 16 décembre 2026 dans le dépôt public de SupCompass. L'empreinte SHA-256 de ce fichier est publiée sur la page
« Comment on calcule la robustesse 2035 » (`/robustesse`), à côté de celles des versions 0 à 52.

Cette version **s'ajoute** à la version 0 et aux versions 1 à 52. Elle ne change aucune règle de calcul : elle complète la liste
des champs que le calcul refait par la version 52 avait le droit de changer, comme la version 37 l'a fait pour la version 36. Les
fichiers des versions précédentes ne sont pas réécrits.

Rien de ce que lit un élève ne change : la projection n'est publiée que sur la page de méthode.

## 0. Journal des écarts

| Élément | Avant ou après lecture | Date | Ce qui avait été vu |
| --- | --- | --- | --- |
| Les sortants de chaque formation (`G_sort` du fichier des formations) peuvent changer, pour les seules formations absentes de la dernière campagne de leur source | **après** | 16 décembre 2026 | l'arrêt du calcul refait selon la version 52 : 92 878 écarts hors de sa liste, aucun fichier écrit ; le script listait d'abord les écarts du fichier des familles, puis ceux du fichier des formations, et les 40 écarts affichés étaient tous des sortants (`G_sort`) du fichier des formations, ceux d'un master absent de la dernière session MonMaster ; aucun autre chiffre de ce calcul n'a été lu |

## 1. Ce qui manquait à la version 52

- Le fichier des formations publie, pour chaque formation qui a une sortie, ses sortants par année (`G_sort`). La correction de la
  version 52 met à zéro les candidats d'un master absent de la dernière session MonMaster à partir de l'année qui suit sa propre
  dernière session : ses sortants changent donc, par construction. La liste de la version 52 ne les nommait pas.
- Le calcul refait s'est arrêté comme prévu et n'a rien écrit. Aucun résultat de ce calcul n'est gardé.

## 2. La liste complétée

Le calcul de la version 51 est refait **une fois** encore, avec le code, les graines, les lois et l'entrepôt de la version 52.
Le résultat est comparé au calcul de la version 51 gardé à part. Peuvent changer, et rien d'autre :

- les champs nommés par la version 52 : pour chaque famille, `stock`, `niveau_tension` et `variation_tension` ; dans les
  sensibilités, `stock_2035_median` et `variation_tension_2035_mediane` ; les champs qui nomment la version (`preenregistrement`,
  `version`, `precisions`) ;
- dans le fichier des formations, `G_sort` des **seules** formations dont la dernière campagne précède la dernière campagne de
  leur source (les masters absents de la dernière session MonMaster, comptés par la version 52 : 786 + 1 807 codes).

Un écart ailleurs arrête tout. Cette fois, le script garde alors le calcul arrêté à part, avec son empreinte et la liste complète
de ses écarts, et rien n'est publié.

## 3. Nombres gelés repris des versions 0 à 52

- **Simulations conjointes :** 10 000 tirages (version 8), graine 2027 ; Sobol 2 048 points, 200 rééchantillonnages, seuil 90 %.
- **Test de stabilité T3 :** 5 000 perturbations ; graine 2028 pour le T3 du jour, 2029 pour le T3 de contrôle (version 50).
- **E2 :** seuil `ln 0,9` sur 2031-2035 ; centiles 5, 25, 50, 75 et 95.
- **Stock :** poids égaux 0,5 et 0,5 en logarithme (version 46).
- **π :** loi de Dirichlet de concentration 5 (sensibilité 2 à 20).
- **Indice de confiance :** ceux de la version 50, inchangés.
- **Entrepôt du calcul :** `entrepot-2026-12-15-587b73b2c012` (version 51).
- **Effet minimal détectable :** au-delà d'un gain de 15 %, non concluant (versions 0 et 3).
- **Placebos :** marge d'équivalence 0,12 point de logarithme.
- **Tendances préalables :** bornes de Rambachan et Roth avec M̄ = 1.
- **Critères de retrait :** ceux de la section 5 de la version 0.

## 4. Ce que ce document n'autorise pas

Il ne change rien à ce que lisent les élèves, ni aucune loi, aucun poids, aucun seuil, aucune graine ou règle de calcul. Le
nouveau lien entre formations et métiers (écoles, DCG, diplômes paramédicaux, masters sans lien) passera par la version 54, qui
dira si la projection est refaite.
