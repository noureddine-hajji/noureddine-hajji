# Robustesse 2035 — pré-enregistrement, version 4 : classer les formations sans chiffre propre

Déposé le 7 décembre 2026 dans le dépôt public de SupCompass. L'empreinte SHA-256 de ce fichier est publiée sur la page
« Comment on calcule la robustesse 2035 » (`/robustesse`), à côté de celles des versions 0, 1, 2 et 3.

Cette version **s'ajoute** aux versions 0, 1, 2 et 3. Tout ce qu'elles fixent reste valable, sauf ce que la section 1 désigne
comme remplacé. Elle répond à une question du propriétaire (7 décembre 2026) : la règle 3.8 de la version 3, calculée en ombre,
ne classe que 5 335 des 14 252 formations de la dernière campagne. Comment classer les autres sans inventer de chiffre ?

Le propriétaire a pris trois décisions le 7 décembre 2026 :

1. **BTS au chiffre Inserjeunes masqué :** un chiffre emprunté aux BTS de même intitulé, toujours affiché « Entre X et Y »,
   jamais une classe seule, et dit comme emprunté. Le seuil d'acceptation est figé ici, avant le calcul final.
2. **Écoles :** les chiffres InserSup publiés pour chaque école sont une source propre.
3. **Formations restantes :** une lecture par les métiers auxquels elles mènent, avec les classeurs « Qualité de l'emploi » de
   la Dares (contrats et salaire médian par famille professionnelle), déposés le 7 décembre 2026.

Les règles et les seuils fixés ici le sont **avant** le calcul des deux tests qu'ils définissent (sections 3.4 et 4.4).

## 0. Ce qui a été vu avant ce dépôt

- **Raisons de l'absence de niveau** (règle 3.8 en ombre, 7 décembre 2026), sur 8 917 formations sans niveau :
  - BTS : non rattaché à Inserjeunes 1 821, chiffre masqué 1 749, plusieurs lignes 425 ;
  - licence : non rattachée 358, chiffres nationaux seulement 7 ; licence « accès santé » non rattachée 33 ;
  - BUT : chiffres nationaux seulement 7, non rattaché 1 ;
  - aucun chiffre : autres formations 1 815, CPGE 986, PASS 287 ;
  - chiffres nationaux seulement : écoles d'ingénieurs 585, écoles de commerce 256, IFSI 344, EFTS 243.
- **Test exploratoire de l'emprunt des BTS, déjà regardé.** Sur les 1 356 BTS classés, 1 341 ont au moins trois autres BTS
  classés de même intitulé. Chacun a été retiré à tour de rôle et classé avec la médiane de ses pairs :
  - pairs dans l'académie 772, dans la région 196, en France 373 ;
  - écart absolu médian au chiffre propre : 7 points pour la poursuite d'études, 5,3 points pour l'emploi stable ;
  - largeur au 90ᵉ centile des écarts : la classe affichée « Entre X et Y » contenait la classe propre pour 86,7 % des BTS.
  - Ce test a guidé le choix de la largeur. Il n'est donc **pas** confirmatoire : la section 3.5 fixe le test qui l'est.
- **BTS sans niveau qui ont des pairs** (même règle) : chiffre masqué 1 507 sur 1 749, non rattaché 157 sur 1 821, plusieurs
  lignes 59 sur 425.
- **Écoles dans InserSup :** pour chaque type de diplôme d'école, le nombre de lignes par promotion et le nombre d'écoles
  reliées aux formations Parcoursup par leur identifiant Paysage. Aucun taux ni salaire d'école n'a été lu.
- **Licences publiques sans discipline B1 :** 111, dont MIASHS 37, sciences sanitaires et sociales 11, administration et
  échanges internationaux 9. Licences privées : 272.
- **Classeurs Dares « Qualité de l'emploi »** :
  - contrats : les modalités de statut, les deux périodes (2003-2005 et 2023-2025), la longueur des codes, la somme des cinq
    parts de chaque famille (égale à 1) ;
  - salaire médian : les colonnes, les deux périodes, la longueur des codes ;
  - couverture : 328 des 337 postes FAP-2021 de la table ROME → FAP-2021 ont une part de CDI en 2023-2025, 155 un salaire
    médian.
  - Aucune valeur d'une famille n'a été lue. La colonne des effectifs n'a pas été lue.

## 1. Ce que cette version change

| Point | Où | Changement |
| --- | --- | --- |
| Une école n'avait que le chiffre national de son type. | version 3, section 4.1, « autres formations » | Section 2 : le chiffre InserSup de l'école elle-même |
| Un BTS sans ligne Inserjeunes utilisable n'avait pas de niveau. | version 3, section 4.1, BTS | Section 3 : emprunt aux BTS de même intitulé |
| Une formation sans aucun chiffre propre n'avait pas de niveau. | version 3, section 4.1 | Section 4 : lecture par les métiers, si son test passe |
| Les profils bac+5 n'existaient pas faute de base. | version 3, section 4.3 | Section 2.4 : la base bac+5 est celle des écoles |
| Une licence publique sans discipline B1 n'était pas rattachée. | version 3, section 4.1, licence | Section 5 : une règle par intitulé, validée par le propriétaire |

Le garde-fou de T1-p (version 3, section 2) reste entier : la section 4.2 dit ce que la lecture par les métiers lit et ce
qu'elle ne lit jamais.

## 2. Écoles : InserSup de l'école (décision 2)

### 2.1 Quelles formations

- Les formations des filières « École d'ingénieurs » et « École de commerce » de la dernière campagne.
- Le niveau de sortie est lu dans l'intitulé Parcoursup de la formation (« Bac + 3 », « Bac + 4 », « Bac + 5 »).
- Les « autres formations » n'entrent pas ici : leur intitulé ne dit pas à quel diplôme d'école elles mènent. Elles passent
  par la section 4.

### 2.2 Quelle ligne InserSup

L'école est reconnue par l'identifiant Paysage résolu de la formation (`ref.formation_etablissement.id_resolu`), jamais par
son nom.

| Formation | Type InserSup lu |
| --- | --- |
| École d'ingénieurs, Bac + 5 | « Formation ingénieur » |
| École d'ingénieurs, Bac + 3 | « Diplôme visé niveau bac + 3 ou bac + 4 grade licence » ou « Diplôme visé niveau bac + 3 » |
| École de commerce, Bac + 5 | « Diplôme visé niveau bac + 5 grade master » ou « Diplôme visé niveau bac + 5 » |
| École de commerce, Bac + 4 | « Diplôme visé niveau bac + 4 » ou « Diplôme visé niveau bac + 3 ou bac + 4 grade licence » |
| École de commerce, Bac + 3 | « Diplôme visé niveau bac + 3 ou bac + 4 grade licence » ou « Diplôme visé niveau bac + 3 » |

- Quand l'école publie **les deux** types d'une case, aucune n'est choisie : pas de chiffre propre, raison « plusieurs
  lignes » (même règle que les BTS).
- Une école d'ingénieurs ne prête jamais le chiffre du diplôme d'ingénieur à son bachelor (règle du propriétaire du 20 novembre
  2026, inchangée).
- La promotion, l'horizon et la conversion sont ceux de la version 3 : 30 mois, promotions 2019 à 2021 pour la base, E(k) =
  emploi salarié en France × part d'emploi stable parmi ces salariés.
- InserSup publie un seul chiffre par école et par type (« Tout diplôme … ») : si l'école a plusieurs programmes du même type,
  ils sont confondus. La page le dit.

### 2.3 Critères

- **Critère 1 :** E1a = P(diplôme) × [P(poursuite) × E(poursuite) + (1 − P(poursuite)) × E(diplômé sorti)]
  + (1 − P(diplôme)) × E(non diplômé).
  - P(diplôme) : aucun taux de réussite n'est publié par école. L'abandon est tiré uniformément entre 0 et 50 %, comme
    l'abandon en première année d'un BTS (version 3).
  - P(poursuite) : poursuivants / (sortants + poursuivants) de la même ligne InserSup, à 30 mois. C'est un chiffre propre.
  - E(poursuite) : la valeur nationale des types bac+5 de la version 3 (InserSup, convertie). C'est une composante sans
    chiffre propre (± 15 points).
  - E(diplômé sorti) : la ligne InserSup de l'école (section 2.2).
  - E(non diplômé) : la sortie du Céreq au niveau bac, selon la voie du bac des admis, comme pour la licence.
- **Critère 2 :** les quartiles de salaire de la même ligne, lus contre le seuil du niveau de sortie (bac+3 ou bac+5), comme
  au 4.1 de la version 3. Une formation Bac + 4 lit le seuil bac+3 : InserSup réunit bac+3 et bac+4 dans un même type.
  Les non-diplômés lisent la médiane du Céreq, comme pour la licence.
- **Critère 3 :** l'optionalité de la version 3, sans changement.

### 2.4 Profils bac+5

- La version 3 prévoyait des profils bac+5, mais aucune formation de base n'avait un chiffre propre de ce niveau.
- Les écoles Bac + 5 dont la ligne vient des promotions 2019 à 2021 sont cette base.
- Les profils sont calculés par la règle de la version 3 (10ᵉ, 30ᵉ, 70ᵉ, 90ᵉ centiles), une seule fois, publiés avec leur
  empreinte, puis gelés en valeur **avant** la lecture de la classe d'une école Bac + 5.
- Moins de 100 formations de base : pas de profils bac+5, et pas de niveau pour les écoles Bac + 5 (raison dite).

## 3. BTS : emprunt aux BTS de même intitulé (décision 1)

### 3.1 Quels BTS

Les BTS de la dernière campagne dont la raison est « chiffre masqué », « non rattaché » ou « plusieurs lignes ». Pour ces
derniers, le chiffre n'est jamais pris dans l'une de leurs lignes : il vient des pairs.

### 3.2 Les pairs

- **Pairs :** les BTS classés par un chiffre propre (version 3), de même intitulé Parcoursup (`fil_lib_voe_acc`), jamais le
  BTS lui-même.
- **Ordre :** au moins 3 pairs dans l'académie ; sinon au moins 3 dans la région ; sinon au moins 3 en France. Moins de 3 en
  France : pas d'emprunt.
- **Valeurs empruntées :** la médiane des pairs pour la part qui poursuit ses études et pour l'emploi stable des sortants.
  Les autres composantes (poursuite en licence professionnelle, non-diplômés, abandon) restent celles de la version 3.
- **Largeur :** chaque valeur empruntée est tirée uniformément à ± L autour de la médiane, bornée à 0 et 100.
  - L est le 90ᵉ centile des écarts absolus « médiane des pairs − chiffre propre », mesuré à chaque construction sur tous les
    BTS classés qui ont des pairs, chacun retiré à son tour.
  - L est publié.
- **Optionalité :** celle du BTS lui-même (version 3) : elle ne vient pas d'Inserjeunes.

### 3.3 Ce qui est affiché

- **Toujours « Entre X et Y »**, jamais une classe seule, même quand une classe atteint 70 %.
- X et Y sont les deux classes les plus probables sur les 10 000 tirages.
- Si une seule classe a une probabilité non nulle, la deuxième est sa voisine du côté de « Dans la moyenne ». Pour « Dans la
  moyenne » elle-même, c'est « Plus exposée » (prudence, comme l'affectation pessimiste).
- Le plancher de la version 3 s'applique.
- **Libellé :** « chiffre emprunté aux BTS de même intitulé », avec le niveau des pairs (académie, région ou France) et leur
  nombre.

### 3.4 Contrôle à chaque construction

Il est calculé sur les BTS classés qui ont des pairs, chacun retiré à son tour et classé par l'emprunt.

- **Contenance :** la part des BTS dont la classe propre est X ou Y doit atteindre **85 %**.
- **Référence naïve :** « Entre » les deux classes les plus fréquentes parmi tous les BTS classés. L'emprunt doit la dépasser
  d'au moins **5 points**.
- Si l'une des deux conditions manque, aucun BTS n'a de niveau emprunté. La page publie le résultat.
- Ce contrôle porte sur des données déjà regardées (section 0) : il garde la règle, il ne la confirme pas.

### 3.5 Test confirmatoire

- **Données :** le prochain millésime d'Inserjeunes publié après ce dépôt.
- **Unités :** les BTS qui n'ont pas de chiffre propre aujourd'hui et en ont un dans ce millésime.
- **Mesure :** leur classe propre, calculée par la version 3 sur ce millésime, est comparée à leur classe empruntée
  d'aujourd'hui, gelée avec son empreinte avant la publication.
- **Succès :** contenance d'au moins 85 % et au moins 5 points au-dessus de la référence naïve.
- **Échec :** l'emprunt est retiré, et la page le dit.
- **Moins de 100 BTS concernés :** le test est déclaré non concluant, et l'emprunt reste en ombre.
- Un BTS masqué l'est souvent parce que sa promotion est petite : ces BTS peuvent différer des BTS classés. La page le dit.

## 4. Lecture par les métiers (décision 3)

### 4.1 Quelles formations

- Les formations encore sans niveau après les sections 2 et 3, qui ont des métiers de sortie dans le modèle publié (méthodes
  « direct », « poursuite » ou « famille » de `r35_formation`).
- Une méthode n'est lue que si le test de la section 4.4 porte sur au moins **200** formations classées de cette méthode. Les
  CPGE et la PASS passent par la méthode « famille ». Si aucune formation classée n'a cette méthode, elles n'ont pas de niveau,
  et la raison est dite.

### 4.2 Ce qui est lu

- **Métier → famille :** les codes ROME du métier (ceux du modèle publié, repli par le nom compris), puis la table officielle
  ROME × qualification → FAP-2021 de la Dares (postes à cinq ou six caractères).
  - Un code sans chiffre publié prend celui de son code parent publié par la Dares (cinq, puis trois caractères).
  - Plusieurs familles selon la qualification : leur moyenne à poids égaux. Aucune n'est choisie.
- **J1 (emploi stable) :** la part « CDI » des emplois de la famille, période 2023-2025, telle que la Dares la définit.
- **J2 (salaire) :** le salaire mensuel net médian de la famille, période 2023-2025.
- **Valeur d'une formation :** la moyenne de J1 (et de J2) sur ses métiers, pondérée par les poids ω du modèle publié.
- **Jamais lu :** la colonne des effectifs et la période 2003-2005. Le lecteur les refuse, et une vérification automatique le
  contrôle. Les niveaux d'emploi par famille restent réservés à T1-p (version 3, section 2).

### 4.3 Passage à l'échelle des critères

J1 et J2 ne mesurent pas la même chose que les critères 1 et 2 : l'emploi de tous les âges, pas la sortie des entrants. On ne
les compare donc jamais directement aux profils. Le passage se fait par les rangs, **par niveau de sortie** (bac+2, bac+3,
bac+5).

- **Apprentissage :** les formations classées par un chiffre propre de ce niveau (versions 3 et section 2, jamais un emprunt).
- **Critère 1 :** le centile de J1 de la formation parmi ces formations donne le même centile de leurs valeurs centrales du
  critère 1 (interpolation linéaire).
- **Critère 2 :** pareil avec J2, sauf pour un niveau où le critère 2 est retiré (bac+2).
- **Critère 3 :** l'optionalité de la version 3, calculée pour la formation elle-même.
- **Largeur :** chaque critère passé ainsi est tiré uniformément à ± L autour de sa valeur, bornée à 0 et 100. L est le
  90ᵉ centile des écarts absolus mesurés par le test de la section 4.4, par niveau et par critère. L est publié.
- **Affichage :** comme la section 3.3, toujours « Entre X et Y ». **Libellé :** « lu par les métiers de sortie ».
- **Moins de 100 formations d'apprentissage pour un niveau :** pas de lecture par les métiers pour ce niveau.

### 4.4 Test, figé avant son calcul

- **Unités :** les formations classées par un chiffre propre, par niveau de sortie.
- **Découpage :** 5 groupes, graine 2027. Toutes les formations d'un même intitulé tombent dans le même groupe : sinon une
  formation retrouverait ses propres métiers dans l'apprentissage.
- **Pour chaque groupe :** l'apprentissage (rangs et largeurs) est fait sur les quatre autres groupes. Les formations du groupe
  sont ensuite classées par la section 4.3, avec les 10 000 tirages de la version 3.
- **Contenance :** la part des formations dont la classe propre est X ou Y doit atteindre **85 %** dans chaque niveau lu.
- **Référence naïve :** « Entre » les deux classes les plus fréquentes du niveau, apprises sur les quatre autres groupes.
  La lecture doit la dépasser d'au moins **5 points**.
- **Par méthode :** le résultat est publié pour chaque méthode de débouchés. Une méthode lue (section 4.1) doit elle aussi
  passer les deux seuils.
- **Échec :** pas de niveau par cette lecture pour le niveau ou la méthode concernés. La page publie l'échec.
- **Limite dite :** les formations lues ainsi (CPGE, PASS, écoles sans ligne InserSup, IFSI, EFTS) ne ressemblent pas toujours
  aux formations du test. Le test mesure la lecture là où on peut la vérifier, pas ailleurs.

## 5. Licences publiques sans discipline (rattachement)

- Une licence publique sans discipline B1 n'est rattachée à une discipline que par une règle écrite, **une par intitulé de
  mention**, que le propriétaire valide (date et mention de sa validation dans le code).
- Jamais par ressemblance des noms, jamais par un intitulé proche.
- Une mention partagée entre deux disciplines (par exemple MIASHS) reste sans rattachement si le propriétaire ne tranche pas.
- Une fois rattachée, la licence suit la version 3 sans autre changement.
- Les licences privées restent sans niveau : leurs chiffres ne sont pas publiés par établissement.

## 6. Ordre de lecture d'une formation

1. Un chiffre propre (version 3).
2. Sinon, une école : sa ligne InserSup (section 2).
3. Sinon, un BTS : l'emprunt à ses pairs (section 3), si le contrôle 3.4 passe.
4. Sinon, la lecture par les métiers (section 4), si le test 4.4 passe pour son niveau et sa méthode.
5. Sinon, pas de niveau, avec sa raison.

Une formation ne reçoit jamais deux lectures. Les apprentissages des sections 3 et 4 n'utilisent jamais une formation classée
par emprunt ou par les métiers.

## 7. Ce que la page de méthode publiera, en ombre

- le nombre de formations classées par chaque voie (chiffre propre, école, emprunt, métiers) et le nombre restant sans niveau,
  par raison ;
- les largeurs L mesurées, les résultats du contrôle 3.4 et du test 4.4, par niveau et par méthode, avec la référence naïve ;
- les profils bac+5 et leur empreinte ;
- les règles de rattachement des licences et la date de leur validation ;
- l'état du test confirmatoire 3.5 (en attente, réussi, raté ou non concluant).

## 8. Nombres gelés repris des versions 0 à 3

- **Test de stabilité T3 :** 5 000 tirages, graine 2027, coefficient de variation 25 % du plus grand poids.
- **Critère de T3 :** au moins 90 % des unités dans la même classe, au plus 1 % à deux classes d'écart, moitié moins de
  changements que la référence.
- **Garde-fou :** recalcul des scores publiés à 0,15 point près.
- **Placebos :** marge d'équivalence 0,12 point de logarithme.
- **Tendances préalables :** bornes de Rambachan et Roth avec M̄ = 1.
- **Critères de retrait :** ceux de la section 5 de la version 0.
- **Règle 3.8 (version 3) :** poids 0,50 / 0,25 / 0,25 (2/3 et 1/3 sans critère 2), concordance λ 0,67, classe affichée seule
  à 70 %, 10 000 tirages par formation, composante sans chiffre propre à ± 15 points (sensibilité à ± 25), abandon d'un BTS
  entre 0 et 50 %, profils bac+2 et bac+3 gelés avec leur empreinte.

## 9. Ce que ce document n'autorise pas

Comme les versions précédentes, il ne change rien à ce que voient les élèves. Le modèle publié reste la version
2027.3 / 2027.9-f jusqu'aux conditions de la section 7 de la version 2, reprises par la version 3. Les classes de cette
version restent en ombre, sur la page de méthode seulement.
