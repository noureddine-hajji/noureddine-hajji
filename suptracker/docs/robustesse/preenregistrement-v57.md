# Robustesse 2035 — pré-enregistrement, version 57 : la perspective empruntée des formations sans sortie

Figé le 17 décembre 2026 sur la décision du propriétaire (« Figer le 57 »).

Cette version **s'ajoute** à la version 0 et aux versions 1 à 56. Les fichiers des versions précédentes ne sont pas réécrits.

Le propriétaire l'a demandée le 17 décembre 2026 : « Oui, rédige le pré-enregistrement 57 », après avoir demandé si les
60 formations devenues « sans sortie » par la version 56 pouvaient avoir une robustesse.

## 0. Journal des écarts

| Élément | Avant ou après lecture | Date | Ce qui avait été vu |
| --- | --- | --- | --- |
| Le principe de l'emprunt (section 2) | **après** | 17 décembre 2026 | le résultat de la version 56 : ces 60 formations n'ont pas de perspective ; le site donne déjà aux 57 mises à niveau le niveau du BTS MHR (règle `mise_a_niveau_bts_mhr`, modèle 2027.11-f) |
| Les formations d'arrivée (section 3) | **après** | 17 décembre 2026 | les formations des mêmes établissements dans l'entrepôt ; les perspectives publiées par la version 56 des 82 BTS MHR (variation médiane de l'emploi des métiers visés entre 0,73 % et 0,90 %) et des licences de l'Université Bretagne Sud à Vannes |
| La famille d'arrivée des deux préparations au professorat (section 3) | **après** | 17 décembre 2026 | le commentaire du propriétaire (« le professorat demande ensuite un master MEEF et le concours ») ; la table officielle ROME → FAP-2009 de la Dares : K2106 « Enseignement des écoles » → W0Z80, famille W0Z |
| Les deux règles du site (section 6) | **après** | 17 décembre 2026 | les 3 formations sans bloc de robustesse sur le site |

## 1. Ce qui est repris

- Les fichiers publiés de la version 56, gelés par leurs empreintes (`robustesse_projection_gel.py`) : la famille, le stock, la
  tension et les tirages de chaque famille ne sont pas recalculés autrement.
- La liste des 60 formations « sans sortie » de la version 56 (section 4 de la version 56) : 57 mises à niveau en
  hôtellerie-restauration, le CUPGE « Parcours Informatique / Mathématiques » de l'Université Bretagne Sud à Vannes (code 36350), et
  les deux préparations au professorat « Sciences et société » du lycée Henri IV (45906) et de l'Université de Strasbourg (36321).

## 2. Le principe

- Une formation sans sortie reçoit les métiers visés de la formation, ou de la famille de métiers, où vont ses élèves : sa
  répartition `π̃` devient celle de sa ou ses formations d'arrivée (moyenne simple, chaque formation d'arrivée pèse autant).
- **Elle reste sans sortie** : ses sortants `G_sort` restent nuls. Ses élèves ne sont comptés qu'une fois, à la sortie de la
  formation d'arrivée. Le stock, la tension et toutes les familles sont donc inchangés.
- Sa perspective `V[k]` est calculée par la formule de la version 51 (section 5), avec ce `π̃` emprunté, sur les mêmes tirages des
  familles. Elle n'ajoute aucun tirage.
- Elle est marquée **« empruntée »**, avec le nom de la formation ou de la famille d'arrivée et la confiance **faible**.

## 3. Les formations d'arrivée, fixées ici

1. **Les 57 mises à niveau en hôtellerie-restauration** : le ou les BTS « Management en hôtellerie restauration » du même
   établissement (même UAI). Mesuré avant ce document : chacune des 57 en a au moins un, relié dans la version 56.
2. **Le CUPGE de Vannes (36350)** : les formations du même établissement dont la filière nomme l'une des disciplines de son
   parcours (« Informatique », « Mathématiques ») : les licences Informatique 35541 et 35543 et le CMI Mathématiques 36346, chacune
   pesant un tiers.
3. **Les deux préparations au professorat (45906, 36321)** : la famille W0Z (enseignants), par le code ROME K2106 « Enseignement des
   écoles », la seule voie après le master MEEF et le concours. Elles ne lisent pas leur licence, dont la filière « Sciences et
   société » n'a pas de lien.

Une formation d'arrivée absente, sans lien ou sans sortie arrête le calcul.

## 4. La projection refaite une fois

- Le script `scripts/projection_v57_calcul.py` refait la projection de la version 56 une seule fois, avec ce seul changement. Il
  refuse de tourner si ses fichiers existent.
- Il compare son résultat aux fichiers de la version 56. Seules peuvent changer, et seulement pour les 60 formations : `lie`,
  `variation_metiers`, `E2`, `trois_groupes`, `dependante` et la nouvelle marque `emprunt`. Les familles, les comptes par type de la
  version 55 (sauf le nombre de formations sans sortie et sans lien, qui baisse de 60) et tout le reste doivent être identiques. Sinon, le calcul
  s'arrête et ne publie rien.

## 5. Ce qui est publié

- Sur la page de méthode : les 60 perspectives empruntées, comptées par formation d'arrivée, avec leur confiance faible ; la phrase
  qui dit qu'une perspective empruntée est celle des métiers visés par la formation suivante, pas une mesure de la formation
  elle-même.
- Rien ne change sur les pages des élèves sans une maquette validée par le propriétaire.

## 6. Les deux règles du site (modèle 2027.12-f)

Le site donne déjà aux 57 mises à niveau le niveau du BTS MHR (règle `mise_a_niveau_bts_mhr`). Les 3 autres formations n'ont pas de
niveau ; deux règles d'emprunt s'ajoutent, sur le modèle des règles existantes (`NEIGHBOUR_RULES`, confiance × 0,8) :

1. **`cupge_licence`** : un CUPGE emprunte le bloc des formations du même établissement définies à la section 3, point 2.
2. **`pppe_professeur_ecoles`** : une préparation au professorat sans bloc reçoit le bloc du métier « Professeur des écoles »
   (code ROME K2106), avec la confiance × 0,8.

Les autres préparations au professorat (84 formations sur 86) ont déjà un bloc par leur licence et ne changent pas.

## 7. Nombres gelés repris des versions 0 à 56

- **Simulations conjointes :** 10 000 tirages (version 8), graine 2027.
- **Test de stabilité T3 :** 5 000 perturbations ; graine 2028 pour le T3 du jour (version 50).
- **E2 :** seuil `ln 0,9` sur 2031-2035 ; centiles 5, 25, 50, 75 et 95.
- **π :** loi de Dirichlet de concentration 5 (sensibilité 2 à 20).
- **Effet minimal détectable :** au-delà d'un gain de 15 %, non concluant (versions 0 et 3).
- **Placebos :** marge d'équivalence 0,12 point de logarithme.
- **Tendances préalables :** bornes de Rambachan et Roth avec M̄ = 1.
- **Critères de retrait :** ceux de la section 5 de la version 0.

## 8. Ce que ce document n'autorise pas

- Aucune autre formation sans sortie (prépas, PASS, L.AS, autres) ne reçoit de perspective empruntée par cette version. Elles
  feront l'objet d'une version à part, présentée au propriétaire.
- Aucun seuil, aucune loi, aucun tirage de famille n'est modifié.
- La perspective empruntée n'est jamais une chance d'emploi ni une probabilité pour une personne.
