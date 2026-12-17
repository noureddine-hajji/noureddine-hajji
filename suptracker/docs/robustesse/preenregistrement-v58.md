# Robustesse 2035 — pré-enregistrement, version 58 : une formation d'arrivée sans sortants à elle

Figé le 17 décembre 2026 sur la décision du propriétaire (« Figer le 58 »).

Cette version **s'ajoute** à la version 0 et aux versions 1 à 57. Les fichiers des versions précédentes ne sont pas réécrits.

La version 57 a été codée mais son calcul unique n'a jamais tourné : avant tout tirage, sa règle « une formation d'arrivée absente,
sans lien ou sans sortie arrête le calcul » a arrêté le programme. La licence Informatique 35543, l'une des trois arrivées que la
version 57 nomme pour le CUPGE de Vannes (36350), est une licence accès santé : elle est reliée à des métiers, mais n'a pas de
sortants à elle (ses élèves poursuivent dans d'autres formations).

## 0. Journal des écarts

| Élément | Avant ou après lecture | Date | Ce qui avait été vu |
| --- | --- | --- | --- |
| La condition sur les formations d'arrivée (section 2) | **après** | 17 décembre 2026 | l'arrêt du programme de la version 57 sur la licence 35543 (reliée, sans sortants à elle) ; aucun résultat de la projection version 57 n'existe |

## 1. Ce qui est repris

Toute la version 57 (sections 1 à 8), sauf la phrase de sa section 3 : « Une formation d'arrivée absente, sans lien ou sans sortie
arrête le calcul. » Les formations d'arrivée restent celles que la version 57 nomme, dont les licences Informatique 35541 et 35543 et
le CMI Mathématiques 36346 pour le CUPGE 36350, chacune pesant un tiers.

## 2. La condition sur les formations d'arrivée

- Une formation d'arrivée doit être présente et **reliée à des métiers** : sa perspective `V[k]` existe dans chaque tirage. Elle n'a
  pas besoin d'avoir des sortants à elle : la perspective empruntée vient des métiers visés, pas des sortants.
- Une formation d'arrivée absente, sans lien, ou dont `V[k]` manque dans un tirage arrête le calcul.

## 3. Le calcul unique

- Le script `scripts/projection_v58_calcul.py` fait une seule fois le calcul que la version 57 prévoyait, avec cette seule
  condition changée. Il refuse de tourner si ses fichiers (`demande-offre-projection-v58.json` et
  `demande-offre-projection-formations-v58.json`) existent.
- Il compare son résultat aux fichiers publiés de la version 56, avec la règle de la section 4 de la version 57 : seules peuvent
  changer, et seulement pour les 60 formations, `lie`, `variation_metiers`, `E2`, `trois_groupes`, `dependante` et la marque
  `emprunt` ; le nombre de formations sans sortie et sans lien baisse de 60. Sinon le calcul s'arrête et ne publie rien.
- Les fichiers portent la version `rm58` et l'empreinte de ce document.

## 4. Nombres gelés repris des versions 0 à 57

- **Simulations conjointes :** 10 000 tirages (version 8), graine 2027.
- **Test de stabilité T3 :** 5 000 perturbations ; graine 2028 pour le T3 du jour (version 50).
- **E2 :** seuil `ln 0,9` sur 2031-2035 ; centiles 5, 25, 50, 75 et 95.
- **π :** loi de Dirichlet de concentration 5 (sensibilité 2 à 20).
- **Effet minimal détectable :** au-delà d'un gain de 15 %, non concluant (versions 0 et 3).
- **Placebos :** marge d'équivalence 0,12 point de logarithme.
- **Tendances préalables :** bornes de Rambachan et Roth avec M̄ = 1.
- **Critères de retrait :** ceux de la section 5 de la version 0.

## 5. Ce que ce document n'autorise pas

- Aucune autre formation d'arrivée, aucune autre formation qui emprunte, aucun seuil, aucune loi, aucun tirage n'est modifié.
- La perspective empruntée n'est jamais une chance d'emploi ni une probabilité pour une personne.
