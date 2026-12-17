# Robustesse 2035 — pré-enregistrement, version 59 : le niveau du site pour les CUPGE et les préparations au professorat

Figé le 17 décembre 2026 sur la décision du propriétaire (« Figer le 59 »).

Cette version **s'ajoute** à la version 0 et aux versions 1 à 58. Les fichiers des versions précédentes ne sont pas réécrits.

Le propriétaire l'a demandée le 17 décembre 2026 (« Rédiger le 59 »), après avoir demandé si le CUPGE de Vannes pouvait être
adossé à un autre cycle préparatoire en mathématiques et informatique.

## 0. Journal des écarts

| Élément | Avant ou après lecture | Date | Ce qui avait été vu |
| --- | --- | --- | --- |
| Le remplacement des deux règles de la section 6 de la version 57 | **après** | 17 décembre 2026 | mesuré sur l'entrepôt avant tout code publié : `cupge_licence` ne donne aucun niveau (le CMI 36346 n'en a pas) ; `pppe_professeur_ecoles` donne une confiance de 0,32, sous le plancher de 0,40 |
| Le choix des prépas d'appui (section 2) | **après** | 17 décembre 2026 | aucun des 15 CUPGE n'a de niveau sur le site ni de perspective 2035 ; les classes préparatoires MP2I, MPSI, PCSI, PTSI, TSI et BCPST ont toutes le même niveau (« parmi les plus robustes », médiane 66,9, confiance 0,475, méthode « famille ») |
| La confiance gardée (section 4) | **après** | 17 décembre 2026 | la réduction habituelle (× 0,8) fait passer ces niveaux sous le plancher ; la même solution existe déjà pour les bachelors des écoles d'ingénieurs (2027.11-f) |

## 1. Ce qui est repris, ce qui est remplacé

- La projection 2035 n'est pas touchée : les versions 57 et 58 restent telles quelles. Les classes préparatoires n'y ont pas de
  perspective à prêter, leurs élèves étant comptés à la sortie de l'école suivante.
- La section 6 de la version 57 (les règles `cupge_licence` et `pppe_professeur_ecoles` avec la confiance × 0,8) n'a jamais été
  publiée. Elle est **remplacée** par les sections 2 à 4 ci-dessous.

## 2. Les CUPGE : la classe préparatoire de leur discipline

Un CUPGE « Sciences, technologie, santé » sans niveau prend celui de la classe préparatoire scientifique de sa discipline. La
discipline est lue dans son intitulé Parcoursup, dans cet ordre (la première règle qui s'applique décide) :

1. sciences de la vie, agro ou véto : **BCPST** ;
2. informatique : **MP2I** ;
3. chimie : **PCSI** ;
4. « sciences pour l'ingénieur » : **PTSI** ;
5. sinon (mathématiques et physique, ou intitulé sans discipline) : **MPSI**.

Comme pour les autres règles d'emprunt, toutes les classes de cette filière doivent avoir un niveau, et le même ; sinon le CUPGE
reste sans niveau. Mesuré avant ce document : 15 CUPGE, dont celui de Vannes (36350, informatique : MP2I).

## 3. Les préparations au professorat : le métier de professeur des écoles

Une formation dont l'intitulé Parcoursup cite le professorat (« professorat », « PPPE ») et qui n'a pas de niveau prend celui du
métier « Professeur des écoles » : les métiers Onisep du code ROME K2106, notés comme une formation qui mène directement à ces
métiers. Mesuré avant ce document : 4 formations (36321, 39949, 45906, 48012) ; les autres préparations au professorat ont déjà un
niveau par leur licence et ne changent pas.

## 4. La confiance

- La confiance de la formation d'appui est **gardée**, sans la réduction × 0,8, et elle est dite **« réduite »**, comme pour les
  bachelors des écoles d'ingénieurs. Une confiance sous le plancher (0,40) ne donne pas de niveau.
- La page de la formation dit d'où vient son niveau : « le niveau de la classe préparatoire MP2I » pour un CUPGE, « le niveau du
  métier de professeur des écoles, après un master et un concours » pour une préparation au professorat.
- Modèle **2027.12-f**, inscrit au journal des versions de la page de méthode.

## 5. Nombres gelés repris des versions 0 à 58

- **Simulations conjointes :** 10 000 tirages (version 8), graine 2027.
- **Test de stabilité T3 :** 5 000 perturbations ; graine 2028 pour le T3 du jour (version 50).
- **E2 :** seuil `ln 0,9` sur 2031-2035 ; centiles 5, 25, 50, 75 et 95.
- **π :** loi de Dirichlet de concentration 5 (sensibilité 2 à 20).
- **Effet minimal détectable :** au-delà d'un gain de 15 %, non concluant (versions 0 et 3).
- **Placebos :** marge d'équivalence 0,12 point de logarithme.
- **Tendances préalables :** bornes de Rambachan et Roth avec M̄ = 1.
- **Critères de retrait :** ceux de la section 5 de la version 0.

## 6. Ce que ce document n'autorise pas

- Aucune autre formation sans niveau (autres prépas, PASS, diplômes d'établissement) ne reçoit de niveau par cette version.
- Aucun seuil, aucune loi, aucun tirage n'est modifié ; la projection 2035 ne bouge pas.
- Le niveau emprunté n'est jamais une chance d'emploi ni une probabilité pour une personne.
