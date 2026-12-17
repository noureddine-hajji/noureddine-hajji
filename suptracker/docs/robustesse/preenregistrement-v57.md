# Robustesse 2035 — pré-enregistrement, version 57 : le fichier InserSup republié le 17 décembre 2026

Figé le 17 décembre 2026 sur la décision du propriétaire (« Adapter la liste »).

Cette version **s'ajoute** à la version 0 et aux versions 1 à 56. Les fichiers des versions précédentes ne sont pas réécrits.

## 0. Journal des écarts

| Élément | Avant ou après lecture | Date | Ce qui avait été vu |
| --- | --- | --- | --- |
| Le schéma attendu d'InserSup (section 2) | **après** | 17 décembre 2026 | les colonnes du fichier republié (section 1) et le refus du socle qu'elles ont provoqué ; aucun résultat calculé avec le nouveau fichier |
| Ce qui peut changer (section 3) | avant le calcul refait | 17 décembre 2026 | rien d'autre que le constat de la section 1 |

## 1. Le constat

Le 17 décembre 2026, le ministère (SIES) a republié le jeu InserSup sous la date `2026_S2`. Le fichier lu par la construction des
données a **139 colonnes** au lieu des 101 lues le 10 décembre 2026 (version 11, section 9) :

- **38 colonnes ajoutées :** `dep_nom`, `dep_id`, `nb_sortants_en_emploi_sal_fr_6`, `nb_stagiaires_tardifs_6`, `part_cadres_` à 6, 12,
  18, 24 et 30 mois, et pour chacune de ces durées les trois premiers secteurs d'activité (`naf_top1_` à `naf_top3_`) avec leur part
  (`part_top1_` à `part_top3_`) ;
- **1 colonne retirée :** `id`, un identifiant de ligne qu'aucune version ne lit.

Comme le prévoit la version 11 (« une colonne en moins ou en plus = le socle n'est pas calculé, et la page le dit »), le socle n'a
pas été calculé, et les échelles des versions 12, 13 et 14 qui le lisent non plus.

## 2. La règle

1. **Le schéma attendu d'InserSup devient la liste exacte des 139 colonnes lues le 17 décembre 2026**, dans leur ordre. La liste,
   jointe par des retours à la ligne, a pour empreinte SHA-256
   `676d2b0d7d19ed45dbcbf8e1b681a9812d64b1d4c1e479c01a74168a22c5c108`.
2. **Le contrôle reste exact.** Une colonne en moins ou en plus que cette liste = le socle n'est pas calculé, et la page le dit.
3. **Rien d'autre ne change.** Toutes les colonnes que les versions 11 à 56 lisent existent toujours sous le même nom. Les colonnes
   ajoutées ne sont pas lues : aucune règle, aucun seuil, aucun poids n'est modifié.
4. Les schémas d'InserJeunes et du LIFT ne changent pas.

## 3. Ce qui peut changer

Le fichier republié est un nouveau millésime (`2026_S2`) : ses lignes et ses valeurs peuvent différer de celles du 10 décembre. Les
résultats calculés avec lui (socle, échelles 12 à 14, et ce qui les lit) peuvent donc bouger. Les écarts avec les résultats
précédents sont comptés et publiés avec le calcul refait ; ils ne justifient aucun changement de règle dans cette version.

## 4. Nombres gelés repris des versions 0 à 56

- **Simulations conjointes :** 10 000 tirages (version 8), graine 2027.
- **Test de stabilité T3 :** 5 000 perturbations ; graine 2028 pour le T3 du jour (version 50).
- **E2 :** seuil `ln 0,9` sur 2031-2035 ; centiles 5, 25, 50, 75 et 95.
- **π :** loi de Dirichlet de concentration 5 (sensibilité 2 à 20).
- **Effet minimal détectable :** au-delà d'un gain de 15 %, non concluant (versions 0 et 3).
- **Placebos :** marge d'équivalence 0,12 point de logarithme.
- **Tendances préalables :** bornes de Rambachan et Roth avec M̄ = 1.
- **Critères de retrait :** ceux de la section 5 de la version 0.

## 5. Ce que ce document n'autorise pas

Il ne change rien à ce que lisent les élèves. Il n'autorise pas à lire une colonne ajoutée, ni à changer une règle, un seuil ou un
poids au vu des résultats calculés avec le fichier republié.
