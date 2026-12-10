# Robustesse 2035 — pré-enregistrement, version 8 : passerelles entre métiers, afflux de diplômés, simulations et test sur le passé à l'origine 2012

Déposé le 10 décembre 2026 dans le dépôt public de SupCompass. L'empreinte SHA-256 de ce fichier est publiée sur la page
« Comment on calcule la robustesse 2035 » (`/robustesse`), à côté de celles des versions 0 à 7.

Cette version **s'ajoute** aux versions 0 à 7. Elle ne change aucune règle déjà fixée. Elle fixe, **avant** tout calcul de leurs
résultats, quatre pièces du cahier des charges que les données publiques permettent : les passerelles entre métiers (module 3.5),
l'afflux de diplômés vers les métiers (partie statique du module 3.4), les simulations et la sensibilité par groupes (module 3.7)
et le test sur le passé à l'origine 2012 (section 4.2). Le propriétaire a demandé ces quatre pièces le 10 décembre 2026, avec une
contrainte : la BMO 2012 n'est pas disponible (le site de France Travail ne propose rien avant 2014).

## 0. Ce qui a été vu avant ce dépôt

- **Référentiel ROME 4.0** (`data/rncp/rome_toutes_donnees.zip`, version 462) :
  - 1 923 fiches ; 286 portent la mention « emploi réglementé » ;
  - la rubrique « mobilités » compte 18 601 liens entre fiches ;
  - la table « cohérence item » compte 124 910 lignes, pour 32 432 savoirs et compétences distincts ; 22 031 lignes sont
    marquées « Principale » ; une fiche en a 63 en médiane.
- **Admis 2025** : 660 752, dont 635 719 (96,2 %) dans des formations dont les métiers de débouché sont connus.
- **Familles atteintes** : un premier passage des débouchés vers les familles détaillées de la Dares (228 familles) a montré
  que 183 familles reçoivent des admis, dont 182 ont un emploi publié. Un ordre de grandeur des entrées pour 100 emplois a été
  regardé (10ᵉ centile 0,11 ; médiane 1,57 ; 90ᵉ centile 10,12), avec des unités non vérifiées. Ces chiffres ne servent pas aux
  règles ci-dessous, qui passent par les 87 familles de « Les métiers en 2030 ».
- **Métiers notés** : 1 010 métiers ont un score et leurs trois scénarios S1, S2 et S3 stockés.
- **Emploi des familles, 2004 à 2024** : lu en entier pour le test T1-p de 2015 (version 5). Tout test sur le passé à une
  origine antérieure est donc **exploratoire** (section 4).
- **Aucun** résultat des règles ci-dessous n'a été calculé avant ce dépôt : ni l'aire sous la courbe de la section 1, ni une
  corrélation, ni un classement d'afflux, ni un indice de sensibilité, ni un gain de T1-p à l'origine 2012.

## 1. Passerelles entre métiers (module 3.5, en données publiques)

Le critère 3 de la version 3 (optionalité O) compte les familles joignables par la rubrique « mobilités », toutes au même coût.
Cette section ajoute une variante, **O_d**, où chaque famille compte selon sa distance en compétences. Elle est calculée en ombre,
**à côté** du critère 3, et ne le remplace pas.

### 1.1 Distance de compétences

- **Compétences d'une fiche r, S(r) :** tous les savoirs et compétences (code OGR) de la table « cohérence item » de la fiche,
  sans pondération. La fréquence des compétences dans les offres d'emploi, que le cahier des charges demande, n'est pas publique.
- **Distance :** D(r, r') = 1 − |S(r) ∩ S(r')| / |S(r) ∪ S(r')| (Jaccard), entre 0 et 1.

### 1.2 Test de validité, lu exactement

- **Paires liées :** les liens de la rubrique « mobilités » entre deux fiches différentes qui ont toutes deux des compétences.
- **Paires non liées :** autant de paires (r, r'), r ≠ r', tirées au hasard parmi celles qu'aucun lien ne relie, graine 2027.
- **Mesure :** l'aire sous la courbe de −D pour séparer les paires liées des non liées (ex æquo comptés pour moitié).
- **Seuil :** 0,70. En dessous, O_d n'est pas calculé et la page le dit.

### 1.3 Optionalité d'un métier

- **Échelle s :** la médiane de D sur les paires liées, mesurée.
- **Familles :** les 87 familles FAP-2009 de « Les métiers en 2030 », comme pour le critère 3. Les fiches d'une famille sont
  celles que les tables officielles ROME → FAP-2009 y rattachent. Une fiche « emploi réglementé » n'est jamais une destination
  (barrière d'entrée F du cahier des charges).
- **Distance à une famille :** D*(m, F) = la plus petite distance entre une fiche du métier m et une fiche non réglementée de F.
- **O_d(m)** = somme, sur les familles F hors des familles de m, de p(F) × w(F) × exp(−D*(m, F) / s).
  - p(F) et w(F) sont ceux du critère 3 : part de F dans l'emploi 2019, salaire moyen relatif.
  - Une fiche scindée en deux ne change pas O_d (somme sur les familles, plus petite distance).
- **Formation :** la moyenne des O_d de ses métiers, pondérée comme le critère 3.

### 1.4 Publié en ombre

L'aire sous la courbe ; s ; la corrélation de Spearman entre O_d et le critère 3, sur les métiers et sur les formations ; la part
de O_d qui vient de familles hors de la rubrique « mobilités ».

### 1.5 Ce qui manque, dit sur la page

- Les poids du coût ne sont pas estimés : aucune transition observée entre métiers n'est publique. La distance est un coût
  fixé a priori.
- Le coût fixe commun ω₀ est omis : il ne change aucun rang.
- L'éloignement géographique Γ et la sortie subie q ne sont pas calculés.
- La validation par les mois sans emploi lors des transitions n'est pas possible.

### 1.6 Ce que O_d ne fait pas

O_d n'entre pas dans la règle 3.8. La remplacer changerait le protocole du test T3 confirmatoire de la version 6. Seule une
version ultérieure peut le faire, après ce T3 confirmatoire, avec un nouveau T3.

## 2. Afflux de diplômés (partie statique du module 3.4)

### 2.1 Flux vers les familles

- **Admis d'une formation, A(f) :** les admis de la dernière campagne publiée (des personnes, pas des vœux).
- **Débouchés :** les poids ω(f, m) du modèle publié, normalisés à 1 par formation. Une formation sans débouché sort du calcul ;
  la part des admis couverts est publiée.
- **Familles d'un métier :** ses familles FAP-2009 de « Les métiers en 2030 » (règle du critère 3), à parts égales.
- **Flux G(F)** = somme, sur les formations et leurs métiers de F, de A(f) × ω(f, m) / nombre de familles de m.

### 2.2 Pression

- **Postes ouverts par an :** les « postes à pourvoir » 2019-2030 de « Les métiers en 2030 », divisés par 11.
- **Pression P(F) = G(F) / postes par an**, pour les familles qui ont un flux et des postes.
- **Seul le rang est publié :** le rang centile de P(F) parmi ces familles. Le rapport lui-même n'est jamais montré comme un
  excès ou un manque : les admis ne sont pas des diplômés, et Parcoursup ne couvre pas toutes les entrées des jeunes.

### 2.3 Test de validité, lu exactement

- **Mesure :** la corrélation de Spearman entre G(F) et les « jeunes débutants » 2019-2030 de « Les métiers en 2030 », sur les
  familles qui ont les deux.
- **Seuil :** 0,30. En dessous, la pression n'est pas publiée comme un classement et la page le dit.

### 2.4 Formation

L'afflux d'une formation est la moyenne des rangs centiles de pression des familles de ses métiers, pondérée par ω et partagée
à parts égales entre les familles d'un métier.

### 2.5 Ce qui manque, dit sur la page

- Pas de taux de diplômés ni de répartition π des sortants entre métiers : elle n'est pas publique.
- Pas de dynamique du stock, de réaction des candidatures (ψ, ν), d'immigration ni de mobilités T.
- Pas de formation hors Parcoursup : CAP, bac professionnel, apprentissage sans admis publiés.

## 3. Simulations et sensibilité par groupes (module 3.7), sur le modèle publié

La version 3 (section 5) fixe la sensibilité de la règle 3.8 avec deux groupes ; elle reste à calculer telle quelle. Cette
section ajoute celle du **modèle publié** (2027.4 / 2027.11-f), que lisent aujourd'hui les élèves.

### 3.1 Base et garde-fou

- **Base :** le scénario central S2. Les métiers notés et les formations dont le bloc est le leur, avec leur score national.
- **Garde-fou :** sans aucune perturbation, le calcul doit redonner les scores stockés à 0,15 point près. Sinon rien n'est
  calculé.

### 3.2 Groupes, indépendants entre eux

1. **Technologie :** t, uniforme sur [0 ; 1]. Le score de chaque métier devient S2 + t × (S1 − S2), S1 étant le scénario
   « l'IA s'accélère » stocké.
2. **Macroéconomie :** u, uniforme sur [0 ; 1]. Le score de chaque métier reçoit en plus u × (S3 − S2), S3 étant le scénario
   « bas carbone » stocké.
3. **Mesure :**
   - pour chaque métier, un code ISCO tiré parmi les siens selon les poids publiés (comme le test T3 « correspondances ») ;
   - pour chaque ensemble de débouchés distinct, ses poids tirés dans une loi de Dirichlet centrée sur les poids nominaux, de
     concentration telle que le coefficient de variation du plus grand poids vaut 25 %.
4. **Structure :**
   - les poids du métier (IA, demande), de la demande (Cedefop, Métiers 2030, BMO) et de la formation (métiers, diversité),
     tirés dans des lois de Dirichlet de même concentration (coefficient de variation 25 %) ;
   - l'indice d'exposition, tiré parmi OIT, OCDE et LIFT avec une chance sur trois chacun (substitution par les rangs du test
     T3).

**Démographie et Comportement** sont vides : aucune entrée publique ne les nourrit (âges de départ, immigration, ψ, ν). La page
le dit.

### 3.3 Indices

- **Sortie :** le score national de chaque formation, non arrondi.
- **Estimateurs :** premier ordre de Saltelli (2010) et indice total de Jansen, par groupe. 2 000 points de base, graine 2027,
  soit 2 000 × (4 + 2) = 12 000 évaluations de la chaîne. La chaîne est évaluée directement, sans émulateur.
- **Variance :** celle des 4 000 sorties des deux matrices de base. Une formation de variance inférieure à 10⁻⁹ n'a pas
  d'indice.
- **Convergence :** les indices sont recalculés sur les 1 000 premiers points. Si la médiane de l'indice total d'un groupe
  bouge de plus de 0,05, les indices sont publiés « à confirmer ».

### 3.4 Alerte et publication

- **Alerte :** une formation est « dépendante de la méthode » quand l'indice total du groupe Structure dépasse celui de chacun
  des trois autres groupes.
- **Publié :** la médiane des indices par groupe, la part de formations « dépendantes de la méthode », et pour chaque formation
  ses trois groupes à plus forte variance.

### 3.5 Classe probabilisée du modèle publié

- **Tirages :** 10 000 tirages conjoints des quatre groupes, graine 2027, à la suite des tirages de Sobol dans le même
  générateur.
- **Classe :** chaque tirage est arrondi comme en production (score du métier, puis score de la formation, à 0,1). Ses seuils
  sont ceux des scores nationaux stockés, comme le test T3.
- **Règle de la version 3 :** un niveau seul si sa probabilité atteint 70 %, sinon « Entre X et Y ».
- **Publié :** la part de chaque cas, et la part dont le niveau ainsi lu diffère du niveau affiché.

## 4. Test sur le passé à l'origine 2012 (T1-p, exploratoire)

### 4.1 Statut

L'emploi de 2004 à 2024 a été lu pour le test de 2015. Ce test est donc **exploratoire**, dit ainsi partout. Il ne compte pas dans
la règle de succès de T1-p.

### 4.2 Entrées d'époque

- **« Les métiers en 2020 »** (Centre d'analyse stratégique et Dares, 2012), scénario central : croissance annuelle par famille,
  calculée comme M(j) à la section 2.3 de la version 5.
  - **Le fichier doit être déposé par le propriétaire** dans `data/sources/epoque/`. Une version 9 n'ajoutera que son empreinte
    SHA-256 et sa date de parution, avant toute lecture du résultat. Aucune autre règle ne pourra changer.
- **Sans la BMO :** la BMO 2012 n'est pas disponible (rien avant 2014 sur le site de France Travail). La BMO 2014 est postérieure
  à l'origine : elle n'est pas utilisée. Le terme B est retiré.
- **Sans Frey et Osborne :** leur annexe paraît en 2013, après l'origine. Le terme F est retiré.

### 4.3 Module

- **Architecture :** y(j) = x(j)ᵀθ + η(d(j)) + ε(j), avec x(j) = (1 ; 4 × T(j) ; 4 × M(j)).
- **A priori :** moyennes (0 ; 0,5 ; 0,5), écarts-types (0,03 ; 0,3 ; 0,3), ceux de la version 5 pour ces trois termes.
- **Estimation :** origines fictives 2007 et 2008, T recalculé de 2004 à chacune, cible de la moyenne (o − 1, o) à la moyenne
  (o + 3, o + 4). σ, τ et la covariance de θ comme à la section 3.4 de la version 5, la covariance multipliée par 2, le nombre
  d'origines empilées.
- **Loi prédictive :** h = 4, de 2011-2012 à 2015-2016, comme à la section 3.5 de la version 5.

### 4.4 Concurrents

1. **Tendance prolongée :** T(j).
2. **« Les métiers en 2020 », scénario central, seul :** M(j).
3. **Référence reconstituée :** sans Frey et Osborne ni BMO, il ne reste que la part des postes à pourvoir de « Les métiers en
   2020 », normalisée comme celle de « Les métiers en 2030 ».

« Poids égaux » se confond avec la référence (un seul terme) : il n'est pas construit à part. Chaque concurrent reçoit sa loi par
régression isotonique distributionnelle, comme à la section 4.2 de la version 5, sur les origines 2007 et 2008.

### 4.5 Mesures

- **Mesures de la section 5 de la version 5**, contre les trois concurrents : bootstrap par blocs de 22 domaines, 10 000
  tirages, graine 2027.
- **Réunion des origines :** les origines 2012 et 2015 sont aussi réunies dans un seul bootstrap par blocs de domaines,
  publié à part. Les mesures de 2015 n'y sont pas recalculées : ce sont celles du fichier publié.
- **Effet minimal :** calculé par le plan de la section 6 de la version 5, sur les années 2004 à 2012 et les trois
  concurrents. Il est publié à côté, puisque le test est exploratoire.

## 5. Ce que cette version ne fait pas

- **Aucun niveau affiché ne change.** Les quatre pièces sont calculées en ombre et lues par la page de méthode seulement.
- **La règle 3.8 n'est pas modifiée** : ni O_d ni l'afflux n'y entrent.
- **Aucun chiffre d'afflux n'est montré comme « trop » ou « pas assez » de diplômés.**

## 6. La suite

1. Le calcul des sections 1 à 3, avec leurs vérifications automatiques, et leur publication sur la page de méthode,
   réussies ou non.
2. Le dépôt de « Les métiers en 2020 » par le propriétaire, la version 9 (son empreinte seule), puis le test de la section 4.
3. La sensibilité de la règle 3.8 (version 3, section 5), avec les estimateurs de la section 3.3.

## 7. Nombres gelés repris des versions 0 à 7

- **Test de stabilité T3 :** 5 000 tirages, graine 2027 (graine 2028 pour le T3 confirmatoire de la version 6).
- **Garde-fou :** recalcul des scores publiés à 0,15 point près.
- **Placebos :** marge d'équivalence 0,12 point de logarithme.
- **Tendances préalables :** bornes de Rambachan et Roth avec M̄ = 1.
- **Critères de retrait :** ceux de la section 5 de la version 0.
- **Effet minimal détectable :** au-delà d'un gain de 15 %, non concluant (versions 0 et 3).
- **Classe probabilisée :** 10 000 tirages, un niveau seul à partir de 70 % (version 3, section 5).

## 8. Ce que ce document n'autorise pas

Comme les versions précédentes, il ne change rien à ce que voient les élèves. Le modèle publié reste la version
2027.4 / 2027.11-f jusqu'aux conditions de la section 7 de la version 3.
