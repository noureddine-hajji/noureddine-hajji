# Robustesse 2035 — pré-enregistrement, version 42 : la tension des familles de la fonction publique, lue dans les concours

Déposé le 15 décembre 2026 dans le dépôt public de SupCompass. L'empreinte SHA-256 de ce fichier est publiée sur la page
« Comment on calcule la robustesse 2035 » (`/robustesse`), à côté de celles des versions 0 à 41.

Cette version **s'ajoute** aux versions 0 à 41. Elle remplace, pour les familles qu'elle mesure, la valeur neutre de la version 41
(la médiane) par un niveau tiré des concours de la fonction publique, décidé par le propriétaire le 15 décembre 2026 (dépôt du
rapport annuel 2026 de la DGAFP, puis validation ligne par ligne du tableau des concours). Le fichier de la version 40
(`docs/robustesse/tension-niveau.json`) n'est pas réécrit ; le calcul des modules 3.3 et 3.4 de la version 39 n'est pas refait.
Tout reste en ombre : la porte de la version 2 est fermée (version 26). Rien de ce que lit un élève ne change.

## 0. Journal des écarts

| Élément | Avant ou après lecture | Date | Ce qui avait été vu |
| --- | --- | --- | --- |
| L'indice d'un concours : rareté des présents par poste 45 %, postes non pourvus 40 %, absentéisme 15 % | avant tout calcul | 15 décembre 2026 | l'analyse déposée par le propriétaire le 15 décembre 2026 ; aucun indice calculé |
| Le tableau des concours, leur famille et leur rôle (mesuré, repère, écarté) | après lecture des intitulés et des colonnes « postes » et « présents » 2024 | 15 décembre 2026 | les nombres de postes et de présents 2024 imprimés dans le tableau soumis au propriétaire ; ni indice, ni admis par poste, ni corrélation calculés |
| Sept familles corrigées par le propriétaire (conservateurs en U0Z, élagueur en A0Z, électrotechnique en G0A, trois concours d'ATSEM en T2B) et la pondération par les postes | avant tout calcul | 15 décembre 2026 | le même tableau |
| Le seuil de 10 postes, la règle des trois dernières sessions, la règle des colonnes manquantes | avant tout calcul | 15 décembre 2026 | les colonnes publiées par chaque figure (l'IRA ne publie pas ses postes, l'INSP pas ses inscrits) |

Les niveaux des familles repères (version 40) ont été lus avant ce dépôt, mais pas l'indice des concours : la correspondance entre
les deux n'a jamais été calculée. Le résultat sera publié une fois, quel qu'il soit.

## 1. Les données

- **Source :** le rapport annuel sur l'état de la fonction publique, édition 2026 (DGAFP), fiche « Recrutements externes », classeurs
  de données complémentaires déposés par le propriétaire (`data/sources/ra_2026_recrutements_externes.zip`, empreinte gelée dans le
  code).
- **Les concours lus et leur famille :** le tableau gelé `docs/robustesse/table-concours-familles.csv` (62 lignes, empreinte gelée
  dans le code), tiré du classeur validé par le propriétaire (`docs/robustesse/table-concours-familles-validee.xlsx`), ses sept
  corrections appliquées. Une ligne « écarté » n'est pas lue.
- **Trois lecteurs, chacun lisant le total femmes et hommes :**
  - concours externes de la fonction publique territoriale, 2024 (figure 4 du classeur FPT) : postes, inscrits, présents, admis ;
  - concours de la Ville de Paris et de son centre d'action sociale, 2024 (figure 7 du classeur FPT) : postes, inscrits, présents,
    admis ;
  - séries longues de certains concours (classeur « indicateurs pour certains concours ») : le bloc du concours externe nommé dans le
    tableau, ses lignes postes, inscrits, présents et admis par année.
- **Sessions :** une ligne de 2024 donne une session. Une série donne ses trois dernières années où postes (ou admis, voir plus bas)
  et présents sont publiés.

## 2. L'indice d'un concours

Pour chaque session :

- **rareté** = − ln(présents / postes) ;
- **postes non pourvus** = max(0, 1 − admis / postes) ;
- **absentéisme** = 1 − présents / inscrits.

Une série qui ne publie pas ses postes (l'IRA) prend ses admis comme postes : sa rareté est − ln(présents / admis) et ses postes non
pourvus manquent. Une série qui ne publie pas ses inscrits (l'INSP) n'a pas d'absentéisme. Une composante d'un concours est la
moyenne de ses sessions.

- Un concours de moins de 10 postes (moyenne de ses sessions) ou sans présent n'est pas retenu.
- Chaque composante est centrée et réduite sur l'ensemble des concours retenus, mesurés et repères ensemble (moyenne simple,
  écart-type avec n − 1).
- **Indice** = 0,45 × rareté + 0,40 × postes non pourvus + 0,15 × absentéisme, centrées-réduites. Quand une composante manque, les
  poids des autres sont ramenés à une somme de 1.

Un indice élevé veut dire peu de candidats présents par poste, des postes non pourvus et beaucoup d'absents : une forte tension.

## 3. L'indice d'une famille

- La moyenne des indices de ses concours retenus, **pondérée par leurs postes** (moyenne des sessions), à la demande du propriétaire.
- Une famille sans concours retenu n'a pas d'indice.

## 4. Le passage à l'échelle de la Dares

- Les familles **repères** ont un indice des concours et un niveau publié par la version 40.
- Droite y = α + β x par moindres carrés ordinaires, une famille par point, sans pondération : y est le niveau de la version 40, x
  l'indice des concours.
- **Seuil :** au moins 8 familles repères, une corrélation de rang (Spearman) d'au moins 0,5 et β strictement positif. Les trois sont
  fixés avant le calcul et ne changeront pas au vu du résultat.
- **Si le seuil est atteint :** chaque famille mesurée (P0Z, P1Z, P2Z, P4Z) reçoit le niveau α + β x. Son incertitude est l'écart-type
  des résidus de la droite (n − 2 au dénominateur). Une simulation tire ce niveau dans une loi normale de cette moyenne et de cet
  écart-type.
- **Confiance :** « réduite » ; « faible » quand la famille ne repose que sur un seul concours retenu. La page de méthode nomme ce que
  les concours ne couvrent pas : la police nationale, la gendarmerie, l'armée et les corps de l'État autres que les attachés et les
  administrateurs.
- **Si le seuil n'est pas atteint :** rien ne change, la valeur neutre de la version 41 reste, et la page le dit avec la corrélation
  mesurée.
- Une famille mesurée sans indice garde la valeur neutre de la version 41.

## 5. Le calcul

- Calculé une seule fois, quand ce document est publié avec son empreinte, et écrit dans `docs/robustesse/tension-concours.json`.
  L'empreinte de ce fichier est gelée dans le code, dans son propre commit.
- La valeur se lit ensuite à partir de ce seul fichier gelé.

## 6. Nombres gelés repris des versions 0 à 41

- **Test de stabilité T3 :** 5 000 tirages, graine 2027 (graine 2028 pour le T3 confirmatoire des versions 6 et 26).
- **Simulations conjointes :** 10 000 tirages (version 8), graine 2027.
- **Effet minimal détectable :** au-delà d'un gain de 15 %, non concluant (versions 0 et 3).
- **Version 16 :** λ = 0,67 ; poids 0,60 et 0,40 ; une classe seule à partir de 70 %.
- **Version 26 :** la porte vers la version 2 ne s'ouvre que par le T3 confirmatoire (A, sinon B, sinon fermée).
- **Versions 27 à 39 :** inchangées.
- **Version 40 :** seuil d'accord 0,5 ; β strictement positif ; moyenne simple des codes d'une famille.
- **Version 41 :** la médiane et l'écart-type des familles mesurées, confiance faible, pour une famille sans mesure.
- **Critère du stock :** 10 % près, 80 % des familles, chaque année de 2015 à 2024.
- **Placebos :** marge d'équivalence 0,12 point de logarithme.
- **Tendances préalables :** bornes de Rambachan et Roth avec M̄ = 1.
- **Critères de retrait :** ceux de la section 5 de la version 0.

## 7. Ce que ce document n'autorise pas

Il ne change rien à ce que voient les élèves, n'ouvre pas la porte de la version 2 et ne calcule aucune projection 2035 tant
qu'elle est fermée. Il ne touche pas au niveau des enseignants (W0Z), mesuré par France Travail. Il ne change ni les poids, ni le
seuil, ni le tableau au vu du résultat : un changement est une nouvelle version.
