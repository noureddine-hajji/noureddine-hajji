# Robustesse 2035 — pré-enregistrement, version 47 : un pont vers les familles de métiers ancré sur l'emploi publié de chaque famille

Déposé le 15 décembre 2026 dans le dépôt public de SupCompass. L'empreinte SHA-256 de ce fichier est publiée sur la page
« Comment on calcule la robustesse 2035 » (`/robustesse`), à côté de celles des versions 0 à 46.

Cette version **s'ajoute** aux versions 0 à 46. Le propriétaire l'a décidée le 15 décembre 2026 (« oui, prépare le
pré-enregistrement 47 »), après lecture d'un défaut trouvé en calculant la version 46 : le pont de l'emploi vers les 81 familles
du module 3.4 (version 28, section 2) donne un emploi nul à cinq familles. Les fichiers des versions précédentes ne sont pas
réécrits. Tout reste en ombre : rien de ce que lit un élève ne change.

## 0. Journal des écarts

| Élément | Avant ou après lecture | Date | Ce qui avait été vu |
| --- | --- | --- | --- |
| Pont ancré sur l'emploi publié de chaque famille (section 2) | **après** | 15 décembre 2026 | cinq familles à un emploi nul (C1Z, B3Z, M0Z, F5Z, L3Z) ; en 2019, l'emploi du pont de la version 28 est à moins de 10 % de celui que publie « Les métiers en 2030 » pour 43 % des familles, écart médian 13,5 % ; L0Z à 658 000 contre 379 000 publiés, E0Z à 354 000 contre 191 000 ; aucun pont corrigé n'a été calculé |
| Lectures du stock refaites sur ce pont (section 4) | **après** | 15 décembre 2026 | les lectures des versions 39, 45 et 46 sur le pont de la version 28 (version 46 : A1, A2 et D1 atteintes, D2 ratée) |

Ce que cette version mesure sur des données déjà lues est donc **exploratoire**. Seul le jugement sur une année d'emploi jamais lue
(section 5) est **confirmatoire**.

## 1. Le défaut

L'emploi annuel de la Dares (2004-2024) est publié dans la nomenclature FAP-2021. Le module 3.4 raisonne sur 81 familles de la
nomenclature FAP-2009, celles de « Les métiers en 2030 ». Le pont de la version 28 passe de l'une à l'autre en deux temps :

1. un poids `x(s)` par sous-code FAP-2009 de 225 postes, estimé par moindres carrés non négatifs multiplicatifs pour retrouver
   l'emploi FAP-2021 à 228 postes de 2014-2015 au travers de la matrice de bascule de la Dares (version 5, section 2.2) ;
2. la part de chaque famille FAP-2021 qui revient à chaque famille FAP-2009, proportionnelle à `p(s → j) × x(s)`.

L'étape 1 n'est pas identifiée : plusieurs sous-codes alimentent les mêmes postes FAP-2021. Quand un sous-code n'alimente que des
postes que d'autres sous-codes expliquent déjà, l'algorithme lui donne un poids nul. C'est le cas des seuls sous-codes de cinq
familles (C1Z40, B3Z20, M0Z60, F5Z70, L3Z80) : leur emploi part chez leurs voisines. Le total national reste juste, mais la
répartition entre familles est fausse bien au-delà de ces cinq familles.

## 2. Le pont corrigé, fixé avant tout calcul

Le poids des sous-codes est estimé **avec une seconde série de contraintes** : l'emploi que la Dares publie pour chaque famille
FAP-2009, que l'ancien pont ignorait.

- **Bloc A (inchangé) :** pour chaque poste FAP-2021 à 228 postes dont l'emploi 2014 et 2015 est publié,
  `Σ_s p(s → t) × x(s) = (emploi 2014 + emploi 2015) / 2`.
- **Bloc B (nouveau) :** pour chacune des 81 familles `r`, `Σ_{s ∈ r} x(s) = κ × M_r`, où `M_r` est l'emploi de la famille dans
  le tableau B de « Les métiers en 2022 » (moyenne 2010-2012, en milliers, multiplié par 1 000), somme des lignes de ses membres
  (les lignes fusionnées « D0Z-D3Z », « F0Z-F1Z » et « F2Z-F3Z » comptent une fois). `κ` = total du bloc A / total des `M_r` : il
  ramène les niveaux 2010-2012 au niveau national de 2014-2015 sans changer la répartition entre familles.
- **Pondération :** chaque ligne des deux blocs est divisée par sa cible (on minimise les écarts **relatifs**), si bien qu'une ligne
  pèse autant qu'une autre, quelle que soit sa taille.
- **Résolution :** la même méthode que la version 5 (moindres carrés non négatifs multiplicatifs, 20 000 itérations, départ
  uniforme), sur les deux blocs empilés.
- **Étape 2 :** inchangée (version 28, section 2), avec ces nouveaux poids ; la tolérance sur le total national reste 0,1 %.

Le tableau B est le fichier gelé de la version 5 (empreinte vérifiée avant le calcul). Le test T1-p (versions 3 à 10) garde ses
propres poids : cette version ne change que le pont du module 3.4.

## 3. La règle d'adoption, fixée avant tout calcul

Le pont corrigé est comparé, **en 2019**, à l'emploi que publie « Les métiers en 2030 » pour chaque famille (colonne
`emploi_2019`), qui n'entre pas dans son calcul. Il est **adopté** si les deux conditions tiennent :

- **aucune famille** n'a un emploi 2019 inférieur à la moitié de celui publié ;
- l'**écart relatif médian** entre familles est au plus 0,135 (celui du pont de la version 28, lu avant ce document).

Sinon, le pont de la version 28 reste en place, les cinq familles restent signalées sur la page de méthode, et ce document ne
change rien d'autre. La part des familles à moins de 10 % de l'emploi publié est publiée à côté, sans décider.

## 4. Ce qui est refait sur le pont adopté (une fois, exploratoire)

Si le pont est adopté :

- la lecture de la version 46 (stock combiné à poids égaux, règles A1, A2, D1 et D2 de la version 45, 5 000 tirages par domaine,
  graine 2027) est refaite une fois sur le nouveau pont ; le module 3.4 n'est accepté que si ce jugement est réussi ;
- les parts de familles de la version 27 et la part d'emploi C (version 45) sont publiées à côté, sans décider ;
- la règle A2 reste atteinte d'avance pour le stock combiné (version 46, section 2.4), ce que la page redit.

Les lectures publiées des versions 39, 45 et 46 ne sont pas réécrites : la nouvelle lecture s'ajoute à côté.

## 5. Le jugement confirmatoire

À la première année d'emploi de la Dares après 2024, le jugement confirmatoire des versions 45 et 46 (section 5 de la version 45 :
cette année seule pour A1, A2 et D1, la pente de 2016 à cette année pour D2, graine 2028) est calculé une fois sur le pont adopté
par cette version (celui de la version 28 s'il n'est pas adopté), avec les poids du bloc A et du bloc B gelés tels que calculés ici.

## 6. Le calcul

Un script calcule une fois le nouveau pont, la règle d'adoption et, si le pont est adopté, la lecture de la section 4. Il refait
d'abord, sur le pont de la version 28, la lecture publiée de la version 46 (mêmes tirages) et doit la retrouver exactement, sinon il
s'arrête sans rien écrire. Le résultat est publié une fois, quel qu'il soit ; son empreinte SHA-256 est ajoutée dans un commit séparé.

## 7. Nombres gelés repris des versions 0 à 46

- **Pont :** 20 000 itérations, départ uniforme (version 5) ; tolérance sur le total national 0,1 % (version 28).
- **Version 45 :** règles A1 (borne haute sous 1), A2 (borne haute au plus 1,15), D1 (au plus 0,05), D2 (au plus 0,01 par an,
  intervalle contenant 0) ; 5 000 tirages par domaine, graine 2027 ; confirmatoire graine 2028.
- **Version 46 :** stock combiné à poids égaux (0,5 et 0,5, en logarithme).
- **Simulations conjointes :** 10 000 tirages (version 8), graine 2027.
- **Effet minimal détectable :** au-delà d'un gain de 15 %, non concluant (versions 0 et 3).
- **Placebos :** marge d'équivalence 0,12 point de logarithme.
- **Tendances préalables :** bornes de Rambachan et Roth avec M̄ = 1.
- **Critères de retrait :** ceux de la section 5 de la version 0.

## 8. Ce que ce document n'autorise pas

Il ne change rien à ce que voient les élèves, n'ouvre pas la porte de la version 2 et ne calcule aucune projection 2035 tant
qu'elle est fermée. Il n'autorise pas à changer la pondération des blocs, la source des contraintes ou les seuils d'adoption au vu
du résultat, ni à refaire le calcul une fois publié. Un autre essai est une nouvelle version.
