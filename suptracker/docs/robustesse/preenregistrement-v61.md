# Robustesse 2035 — pré-enregistrement, version 61 : plus de salaire tiré au hasard, et les bachelors des écoles de commerce lus aussi « sous condition de poursuite d'études »

Figé le 18 décembre 2026 sur la décision du propriétaire (« Figer le 61 », avec ses commentaires, repris dans les sections 2 à 4). L'empreinte SHA-256 de ce fichier sera publiée sur la page « Comment on calcule la
robustesse 2035 » (`/robustesse`), à côté de celles des versions 0 à 60.

Cette version **s'ajoute** à la version 0 et aux versions 1 à 60. Les fichiers des versions précédentes ne sont pas réécrits.

Le propriétaire l'a demandée le 18 décembre 2026 : « prépare le pré-enregistrement des deux défauts », puis l'a validée avec trois
commentaires : un score lu sur le diplôme suivant est dit « sous condition de poursuite d'études » ; quand le bachelor a son propre
score, les deux sont montrés, pour ne jamais comparer un diplôme de poursuite d'études à un bachelor ; quand une formation n'a pas de
salaire, on prend celui de formations très proches, car « le hasard n'apporte rien » à un élève ou à ses parents ; le classement B
reste celui retenu. Elle corrige deux défauts de
la nouvelle méthode (classements A et B, versions 16, 26 et 50), trouvés en préparant la maquette de la fiche formation. Elle ne
touche ni la projection 2035 (versions 51 à 58), ni ce que lisent les élèves.

## 0. Journal des écarts

| Élément | Avant ou après lecture | Date | Ce qui avait été vu |
| --- | --- | --- | --- |
| Plus de salaire tiré au hasard ; pas de veto sur un salaire non publié (section 2) | **après** | 18 décembre 2026 | les classes publiées de la version 50 : 2 450 formations du classement B (2 628 du A) lues « entre 1 et 3 », presque toutes sans salaire publié (prépas, IFSI, PASS, écoles du social, autres formations) |
| Les bachelors des écoles de commerce lus aussi sur le diplôme suivant, les deux lectures montrées (sections 3 et 4) | **après** | 18 décembre 2026 | les mêmes classes : 181 écoles de commerce en classe 1 du classement B ; 178 sont des bachelors (bac + 3 ou + 4) lus par la loi nationale de leur type, à environ 20 % d'emploi stable |
| Classes et T3 recalculés sur l'entrepôt du jour (section 4) | avant le calcul | 18 décembre 2026 | aucun résultat calculé avec les règles de cette version |

Ces deux règles sont écrites **après** avoir vu des résultats. Elles ne sont pas faites pour améliorer la stabilité, et rien ne
garantit qu'elles le fassent. Tout ce que cette version mesure est publié comme « mesuré sur des données déjà vues ».

## 1. Les deux défauts

1. **Un veto sur un salaire inventé.** Quand une formation n'a pas de salaire publié, le calcul lui donne un salaire tiré au hasard
   autour du seuil (loi normale de moyenne 1 et d'écart-type celui des formations qui en publient, version 17, section 2.9). Le veto
   du classement (version 16, section 6) s'applique pourtant à ce salaire. Un tirage bas met la formation en classe 1, un tirage
   moyen en classe 3 : la lecture affichée devient « entre 1 et 3 », deux classes qui ne se touchent pas. Ce n'est pas une
   information sur la formation, c'est le hasard du tirage.
2. **Des bachelors jugés sur ceux qui s'arrêtent.** Un bachelor d'école de commerce (bac + 3 ou bac + 4) sans chiffre propre lit la
   loi nationale des diplômes visés de son niveau (version 16, source 2). InserSup ne compte que les diplômés qui ne poursuivent pas
   d'études. La plupart des étudiants d'un bachelor poursuivent, souvent dans le programme grande école de la même école ; ceux
   qui s'arrêtent tôt ne représentent pas la formation.

## 2. Règle 1 : plus de salaire tiré au hasard, et pas de veto sur un salaire non publié

1. **D'où vient le salaire d'une formation**, dans cet ordre, sans aucun autre choix :
   1. **son propre salaire publié** (InserSup, à l'horizon lu) : c'est le seul « publié » ;
   2. sinon, **le salaire des formations les plus proches** : la loi du modèle 3.6 pour les formations du **même type de diplôme et
      du même niveau** (par exemple les bachelors bac + 3 des écoles de commerce entre eux), avec la discipline et la région de la
      formation quand le modèle les a (version 26, section 1). Cette loi n'est permise que si ce type publie au moins 5 salaires à
      cet horizon ; elle est dite « salaire de formations proches » ;
   3. sinon, **pas de salaire du tout**.
2. **Il n'y a plus jamais de salaire tiré au hasard** autour du seuil (la loi de moyenne 1 de la version 17, section 2.9, est
   abandonnée), ni de salaire pris à un autre type de diplôme (le repli sur la licence professionnelle de la version 17 est
   abandonné).
3. **Le veto du salaire** (`x < b - v`, version 16, section 6) ne s'applique qu'à un salaire **publié** (cas 1.1).
4. **Classement B, celui retenu :** le salaire n'y joue que par son veto (version 26, section 2). Sans salaire publié, une formation y
   est donc classée sur l'emploi stable seul.
5. **Classement A :** un salaire de formations proches entre dans la concordance avec son poids (0,40). Sans salaire du tout, la
   formation est classée sur l'emploi stable seul (poids 1).
6. **Inchangés :** le veto de l'emploi stable, les profils, les seuils `q`, `p` et `v`, λ = 0,67, les poids 0,60 et 0,40, le plafond
   « dans la moyenne » d'un critère non publié trop incertain (version 16, section 6), la règle des 70 % pour une classe seule.

## 3. Règle 2 : un bachelor d'école de commerce est lu aussi sur le diplôme suivant

1. **Qui :** une formation de type « Ecole de Commerce » dont l'intitulé dit « Bac + 3 » ou « Bac + 4 ».
2. **La lecture « sous condition de poursuite d'études » :** elle lit le diplôme visé bac + 5 grade master de la **même école**,
   quand cette école a sa propre cellule InserSup à ce niveau (même établissement, repéré comme pour les cellules des écoles,
   version 4) ; sinon, les diplômes visés bac + 5 grade master de France (modèle 3.6, à 30 mois). C'est la règle déjà appliquée en
   ligne aux bachelors des écoles d'ingénieurs, qui empruntent le cycle ingénieur de leur école (propriétaire, 9 décembre 2026). Sa
   confiance est « réduite ». Les chiffres lus ne sont pas ceux de la formation : pas de veto de salaire (règle 1).
3. **La lecture propre du bachelor :** quand la formation a son propre chiffre InserSup, elle est aussi lue sur ce chiffre, comme
   aujourd'hui (source 1). Un chiffre publié n'est jamais remplacé.
4. **Les deux lectures sont calculées et publiées côte à côte** quand les deux existent. Aucune n'est mélangée à l'autre, aucune
   n'est comparée à l'autre comme s'il s'agissait du même diplôme.
5. **La classe qui compte** dans les totaux, le T3 et l'indice de confiance est la lecture propre quand elle existe, sinon la lecture
   « sous condition de poursuite d'études ». La seconde lecture d'une formation qui a les deux a son propre T3, publié à part.
6. Le nombre de formations lues de chaque façon est publié.
7. **Ne change pas :** les bachelors des écoles d'ingénieurs (déjà lus sur le cycle ingénieur de leur école) et les écoles de
   commerce à bac + 5 (programme grande école).

## 4. Comment ces lectures sont dites

Sur la page de méthode, et plus tard sur une fiche si le propriétaire valide une maquette :

1. **Une lecture sur le diplôme suivant** est toujours dite : « sous condition de poursuite d'études », avec le nom du diplôme lu
   (« lu sur le programme bac + 5 de l'école » ou « lu sur les diplômes bac + 5 grade master de France »).
2. **Quand les deux lectures existent,** les deux sont montrées, chacune avec sa phrase : « si vous vous arrêtez après le
   bachelor » et « si vous poursuivez jusqu'au bac + 5 ». Jamais une seule des deux.
3. **Un salaire de formations proches** est dit « salaire de formations proches (même diplôme, même niveau) ». Une formation sans
   salaire le dit : « pas de salaire publié pour ce type de formation ; classée sur l'emploi stable seul ».
4. Aucune de ces lectures n'est une chance d'emploi ni une probabilité pour une personne.

## 5. Le calcul

Fait **une seule fois** par un script, sur l'entrepôt du jour (fichier InserSup du 17 décembre 2026, version 60), selon le principe de
la version 50 (section 1) :

1. **Les profils** sont recalculés par la règle de la version 50, section 2, sur l'entrepôt du jour.
2. **Les classes A et B** sont calculées avec les règles 1 et 2, avec les 2 000 tirages de la version 16 ; les bachelors qui ont
   les deux lectures reçoivent les deux classes (section 3).
3. **Une lecture de contrôle** calcule aussi les classes A et B **sans** les règles 1 et 2, sur le même entrepôt et les mêmes
   tirages. Elle sert seulement à séparer l'effet des deux règles de celui du nouveau fichier InserSup ; elle n'a pas de T3 et ne
   remplace rien.
4. **Le T3** est celui de la version 50, section 3, inchangé (5 000 perturbations, 500 tirages communs, lecture affichée), avec une
   **nouvelle graine, 2030**, jamais utilisée. La graine 2029 reste réservée au contrôle sur de nouvelles données (version 50,
   section 5).
5. **La porte, le classement retenu et les indices de confiance** suivent la version 50, section 4, sans changement : A si A réussit
   la règle de la version 46, sinon B.
6. Le script s'arrête sans rien écrire si l'entrepôt n'est pas celui dont l'empreinte est enregistrée au début du calcul.

**Ce qui est publié** dans `docs/robustesse/porte-v61.json`, avec l'empreinte de ce document : profils, classes A et B, lecture de
contrôle, T3, porte, indices de confiance, et ces comptes :

- les formations lues « entre deux classes qui ne se touchent pas », avant (version 50) et après ;
- les écoles de commerce par classe, avant et après, chaque lecture à part ;
- les formations par origine de leur salaire : publié, formations proches, aucun ;
- les changements de classe dus aux deux règles (contrôle contre calcul) et ceux dus au nouveau fichier (version 50 contre
  contrôle).

Le résultat de la version 50 reste publié avec son empreinte. La page de méthode montre celui de la version 61 et renvoie au 50.

## 6. Ce qui ne bouge pas

- La projection 2035 (versions 51 à 58) et sa porte : la porte ne dépend pas du T3 (version 50, section 4.1).
- Ce que lisent les élèves : la robustesse en ligne garde sa méthode actuelle. La nouvelle méthode ne passe sur les fiches qu'après
  une maquette validée par le propriétaire.

## 7. Nombres gelés repris des versions 0 à 60

- **Test de stabilité T3 :** 5 000 perturbations ; 500 tirages communs ; seuils 90 % et 1 % ; au plus la moitié des changements de
  la référence ; lecture affichée de la version 46.
- **Classes :** λ = 0,67 ; poids 0,60 et 0,40 ; une classe seule à partir de 70 % ; centiles 10, 30, 70 et 90 ; 2 000 tirages.
- **Porte :** couverture d'au moins 60 % ; T4 de la version 16 ; ordre A puis B (version 26).
- **Indice de confiance :** ensemble 90 % / 1 % (élevée), 85 % / 2 % (moyenne) ; formation 90 % / 1 % (élevée), 70 % / 5 % (moyenne).
- **Graines :** 2027 pour les tirages exploratoires, 2028 pour le T3 du jour de la version 50, 2029 pour le T3 de contrôle sur de
  nouvelles données, 2030 pour le T3 de cette version.
- **Simulations conjointes :** 10 000 tirages (version 8), graine 2027.
- **E2 :** seuil `ln 0,9` sur 2031-2035 ; centiles 5, 25, 50, 75 et 95.
- **π :** loi de Dirichlet de concentration 5 (sensibilité 2 à 20).
- **Effet minimal détectable :** au-delà d'un gain de 15 %, non concluant (versions 0 et 3).
- **Placebos :** marge d'équivalence 0,12 point de logarithme.
- **Tendances préalables :** bornes de Rambachan et Roth avec M̄ = 1.
- **Critères de retrait :** ceux de la section 5 de la version 0.

## 8. Ce que ce document n'autorise pas

Il ne change rien à ce que lisent les élèves. Il n'autorise pas à refaire le calcul ou le T3, à changer de graine, à montrer une seule des deux lectures d'un bachelor qui a les
deux, à rendre un salaire de formations proches « publié », à choisir entre A
et B autrement que dans l'ordre de la version 26, ni à changer une règle, un seuil ou un poids au vu du résultat. Un autre défaut
trouvé ensuite demande une nouvelle version.
