# Robustesse 2035 — pré-enregistrement, version 3 : retour au cahier des charges

Déposé le 7 décembre 2026 dans le dépôt public de SupCompass. L'empreinte SHA-256 de ce fichier est publiée sur la page
« Comment on calcule la robustesse 2035 » (`/robustesse`), à côté de celles des versions 0, 1 et 2.

Cette version **s'ajoute** aux versions 0, 1 et 2. Tout ce qu'elles fixent reste valable, sauf ce que la section 1 désigne
comme remplacé. Elle répond à une relecture faite le 7 décembre 2026 : la version 2 enregistrait bien les décisions du
propriétaire, mais s'écartait du cahier des charges de la refonte sur quatre points. Le propriétaire a demandé de les corriger
« afin de coller au mieux au cahier des charges ».

Les règles fixées ici le sont **avant tout calcul** des critères qu'elles définissent.

## 0. Ce qui a été vu avant ce dépôt

- **Portraits statistiques de la Dares** (emploi par famille FAP-2021, 2004-2024) : seuls les noms de colonnes, les années, la
  liste des familles et les totaux nationaux par domaine ont été lus. Aucune valeur d'emploi d'une famille postérieure à 2015.
- **Autres classeurs Dares** (salaire médian, demandeurs d'emploi, contrats, ancienneté) : leur structure seulement (colonnes,
  périodes, années).
- **InserSup :** le nombre de cellules renseignées par type de diplôme, promotion et horizon. Les taux et salaires d'InserSup
  sont affichés sur le site depuis 2026 : ils ne sont pas inédits, mais aucun critère de cette version n'a été calculé avec.
- **Graphe des mobilités du ROME 4.0 :** déjà lu par le modèle publié (compétences transférables).

## 1. Ce que cette version corrige

| Écart relevé | Où | Correction |
| --- | --- | --- |
| « La FAP-2021 n'a pas de table de passage publique vers la FAP-2009. » C'est faux : la Dares publie les matrices de bascule FAP-2009 × PCS 2003 → FAP-2021, déposées dans le dépôt. | version 1, section 4 | Section 2 : T1-p redéfini |
| Les cinq niveaux classaient les composantes de l'ancien score (IA et demande ; métiers et diversité), poids 0,583 / 0,417 et 0,8 / 0,2, sans veto. Le cahier des charges (3.8) classe trois critères (emploi durable, salaire, optionalité), poids 0,50 / 0,25 / 0,25, avec veto. | version 2, section 4 | Section 4 : règle du cahier des charges. L'ancienne règle devient une variante de transition, calculée en ombre pour comparaison, qui ne remplace jamais le modèle publié |
| L'intervalle était une enveloppe (borne basse, borne haute), sans probabilité. Le cahier des charges affiche une classe probabilisée. | version 2, section 5 | Section 5 : classe probabilisée |
| L'OCDE était écartée de l'exposition par une décision écrite. Le cahier des charges (3.1) mesure l'exposition par un facteur latent sur au moins cinq indices. | version 2, section 3 | Section 3 : le modèle à un facteur estime le poids de chaque indice |
| L'emploi stable était lu à 18 mois. Le cahier des charges fixe 30 mois (24 de CAP à BTS). InserSup publie l'horizon de 30 mois pour les promotions 2019 à 2021. | version 1, section 5 | Section 4.1 : 30 mois, 24 pour les BTS |
| L'affichage venait avant les modules. Le cahier des charges (section 6) construit d'abord la demande, l'offre et le backtest, puis le modèle de court terme, puis l'affichage. | version 2, section 7 | Section 7 : l'ordre du cahier des charges |

**Lecture de la décision 2 du propriétaire** (« Fait entre LIFT et OCDE si cela a du sens, sinon regarde comment les exploiter
au mieux ») : le modèle à un facteur est la façon de vérifier si cela a du sens. Chaque indice entre avec le poids que les
données lui donnent, et ce poids est publié. Un indice dont le poids n'est pas distinct de zéro n'entre pas, par le calcul et
non par décision.

## 2. Test T1-p, redéfini

Remplace la section 4 de la version 1.

- **Unité :** la famille professionnelle FAP-2021 au niveau 86 (« FAP86 »), le plus proche des 87 familles de la FAP-2009.
- **Résultat :** l'emploi par famille des portraits statistiques de la Dares, rétropolé en FAP-2021 de 2004 à 2024 par la
  Dares (note méthodologique déposée).
  - **Principal :** log de la moyenne 2018-2019 moins log de la moyenne 2014-2015, avant la crise sanitaire.
  - **Secondaire :** log de la moyenne 2023-2024 moins log de la moyenne 2014-2015, soit la cible 2020-2025 du cahier des
    charges sans 2020-2021. La même mesure avec 2020-2021 est publiée à part.
- **Passage des entrées d'époque :** une famille FAP-2009 est répartie sur les familles FAP-2021 selon les probabilités de la
  matrice de bascule de la Dares (feuille FAP2009 → FAP86). Une profession ISCO-08 passe par les tables officielles déjà au
  dépôt, jamais par la ressemblance des noms.
- **Sources d'époque nécessaires**, absentes du dépôt au 7 décembre 2026 :
  - les tableaux par famille de « Les métiers en 2022 » (avril 2015) ;
  - les prévisions du Cedefop pour la France (juin 2015) ;
  - l'enquête BMO 2015 (ouverte sur data.gouv.fr) ;
  - Frey et Osborne (2013).
- **Concurrents** (version 0, section 3) :
  - la tendance prolongée, droite des logarithmes de 2004 à 2015 par famille ;
  - la projection publiée seule (« Les métiers en 2022 », scénario central) ;
  - le Cedefop seul ;
  - les poids égaux ;
  - la référence reconstituée : la formule 58/42, puis 0,5 / 0,3 / 0,2, appliquée aux entrées d'époque, Frey et Osborne à la
    place de l'OIT.
- **Métriques et règle de succès :** celles de la version 0, sans changement. Gain de CRPS positif au seuil unilatéral de 5 %
  contre chaque concurrent, bootstrap par blocs de domaines entiers (22 domaines) ; rangs non inférieurs ; calibration non
  rejetée.
- **Gel en deux temps :**
  1. La version 4 gèlera l'architecture du module de demande en données publiques, ses a priori et ses hyperparamètres, et la
     liste datée des sources d'époque.
  2. L'effet minimal détectable est ensuite simulé sur les seules années 2004 à 2015, puis publié avec son empreinte. S'il
     dépasse un gain de 15 %, T1-p est déclaré non concluant, ni réussi ni raté.
- **Garde-fou :** le code qui lit les portraits refuse toute année postérieure à 2015 tant que l'empreinte de l'effet minimal
  détectable n'est pas publiée. Une vérification automatique le contrôle.
- **Simulation de l'effet minimal :**
  - marche aléatoire avec dérive par famille, chocs corrélés au sein d'un domaine, estimés sur 2004-2015 ;
  - 1 000 répétitions de la comparaison complète ;
  - l'effet minimal est le plus petit gain de CRPS détecté au seuil de 5 % dans 80 % des répétitions.

## 3. L'exposition à l'IA : un facteur latent (module 3.1)

Remplace la section 3 de la version 2, sauf sa table des corrélations, qui reste la mesure de départ.

- **Indices :** OIT, OCDE, LIFT, Eloundou (GPT-4, β) et Felten, sur les 381 groupes ISCO-08 à quatre chiffres du site, par les
  liens officiels de la version rm1-e.
- **Mise à l'échelle :** chaque indice continu est transformé en scores normaux par ses rangs. L'indice de l'OIT entre par ses
  gradients ordinaux, avec un lien probit ordonné.
- **Modèle :** x(q, i) = α(q) + λ(q) · e(i) + ς(g(q), i) + ε(q, i).
  - e(i) est l'exposition du groupe i, de loi normale centrée réduite. λ(OIT) est positif : l'OIT fixe le sens de l'échelle.
  - Les autres λ sont libres, y compris de signe.
  - ς est l'erreur commune aux indices notés par un modèle de langage (OIT, Eloundou, LIFT), avec une seule charge commune au
    groupe. L'OCDE et Felten n'ont pas d'erreur commune.
- **Estimation :** maximum de vraisemblance, intégrale sur e par quadrature de Gauss-Hermite à 40 points.
  - Incertitude des paramètres : 200 rééchantillonnages des groupes ISCO.
  - Tirages de e : la loi a posteriori de chaque groupe, pour chaque rééchantillonnage.
- **Poids publié de chaque indice :** sa charge λ avec un intervalle à 90 %. Un indice dont l'intervalle contient zéro est dit
  « sans poids mesurable ».
- **Critère d'acceptation** (fiche du module 3.1) : un indice est retiré à la fois et le modèle réestimé sans lui. L'intervalle
  à 80 % du facteur, ramené à l'échelle de l'indice retiré, doit couvrir sa valeur pour 70 % à 90 % des groupes, pour chaque
  indice retiré.
- **En cas d'échec :** l'exposition reste celle de l'OIT seule, et la page de méthode publie l'échec.
- **Automatisation et assistance :** a = expit(e) × (1 − y) et u = expit(e) × y. y est la part d'usages d'assistance de
  l'Anthropic Economic Index, mise en commun par famille FAP-2009, chaque groupe tiré vers la moyenne de sa famille à
  proportion de son manque d'observations.
- **Usage :** e, a et u ne servent qu'au module de demande (section 7). Ils ne sont pas un critère de classement : le cahier des
  charges fait passer l'IA par l'emploi, jamais par une note.

## 4. Classement en cinq niveaux : la règle 3.8 du cahier des charges

Remplace la section 4 de la version 2.

### 4.1 Critères d'une formation, en données publiques

Une formation est une formation Parcoursup de la dernière campagne : on la juge pour ses **entrants** (intention de traiter).

**Critère 1 (poids 0,50) — emploi stable à 30 mois d'un entrant (E1a-p).** Il est calculé en deux facteurs, comme au 2.1 du
cahier des charges : la somme, sur les types de sortie k, de P(k | formation) × E(k).

- **E(k) est une part des SORTANTS** (tous ceux qui ont quitté les études), jamais une part des seuls salariés.
  - InserSup publie le taux d'emploi stable parmi les sortants EN EMPLOI SALARIÉ en France, pas parmi les sortants. Pour toute
    sortie lue dans InserSup, E(k) = taux d'emploi salarié en France parmi les sortants × part d'emploi stable parmi ces
    salariés (soit les effectifs publiés : sortants en emploi stable / sortants). Exemple : 60 % en emploi salarié et 80 %
    d'emploi stable parmi eux donnent E(k) = 48 %, jamais 80 %.
  - Le Céreq publie la part d'emplois à durée indéterminée parmi les EMPLOYÉS : elle est multipliée par le taux d'emploi parmi
    tous les sortants du même groupe et du même horizon.
  - Une cellule dont l'un des deux facteurs est masqué n'a pas de chiffre propre (règle de la composante sans chiffre propre).

- **Licence :**
  - P(diplôme) : le taux de réussite en 3 ou 4 ans de l'université et de la discipline (SIES).
  - P(master | diplôme) : le taux national de poursuite en master (SIES).
  - Diplômé sorti : l'emploi stable à 30 mois parmi les sortants de la licence générale de l'université et de la discipline
    (InserSup, converti comme ci-dessus).
  - Diplômé passé par un master : la moyenne des masters de l'université et de la discipline (chacun converti comme ci-dessus),
    pondérée par les admis MonMaster.
  - Non diplômé : la sortie la plus proche publiée par le Céreq (Génération 2017, sortants au niveau bac, à 3 ans, emploi à
    durée indéterminée × taux d'emploi), selon la voie
    du bac. Elle est mélangée selon la composition publiée des admis de la formation (bac général, technologique, professionnel).
- **BUT :**
  - P(diplôme) et P(poursuite | diplôme) : les taux de l'université (SIES).
  - Diplômé sorti : InserSup du BUT de l'université, converti comme ci-dessus. Seuls 18 mois sont publiés ; l'écart d'horizon
    est dit.
  - Poursuite : la moyenne nationale à 30 mois des licences professionnelles et des masters (InserSup, chacune convertie comme
    ci-dessus), pondérée par les parts publiées de chaque poursuite.
  - Non diplômé : comme pour la licence.
- **BTS :**
  - Inserjeunes partage les élèves de dernière année en trois parts publiées par établissement : poursuite d'études, emploi,
    autres situations. Ses taux d'emploi ne comptent que ceux qui ont quitté les études.
  - P(poursuite | dernière année) : la part publiée qui poursuit ses études (Inserjeunes, établissement).
  - Sortant de dernière année, de poids 1 − P(poursuite) : le taux d'emploi à 24 mois d'Inserjeunes de l'établissement. Il
    compte tout emploi : il est multiplié par la part d'emplois à durée indéterminée parmi les emplois publiée par le Céreq pour
    les BTS (national).
  - Poursuite : la moyenne nationale à 30 mois des licences professionnelles (InserSup, convertie comme ci-dessus), seule
    poursuite courante après un BTS dont InserSup publie l'emploi stable. Ce n'est pas un chiffre propre à l'établissement.
  - Abandon en première année : aucune donnée publique par établissement. Sa part est tirée uniformément entre 0 et 50 %, et son
    résultat est celui des non-diplômés.
- **Autres formations** (CPGE, écoles, santé, autres) : le chiffre national publié de leur type de sortie, s'il existe,
  converti en part des sortants comme ci-dessus.
- **Composante sans chiffre propre :** elle prend la valeur nationale publiée de son type, tirée uniformément à ± 15 points
  autour (bornée à 0 et 100). La sensibilité à ± 25 points est publiée.
- **Formation dont aucune composante n'a de chiffre propre :** pas de niveau, avec la raison « chiffres nationaux seulement ».
- **Ce qui manque au cahier des charges, dit sur la page :**
  - « emploi stable » est l'emploi salarié en France en CDI ou titulaire (InserSup) ; les non-salariés ne sont pas comptés ;
  - le niveau cohérent n'est pas publié par diplôme : la part nationale du Céreq est donnée à côté, jamais multipliée ;
  - l'emploi à l'étranger est hors champ.

**Critère 2 (poids 0,25) — salaire au-dessus du seuil, parmi les emplois stables (E1b-p).**

- **Seuil par niveau de sortie** (bac+3, bac+5) : la médiane nationale à 30 mois des promotions 2019 à 2021 (InserSup), en
  euros de la promotion, pondérée par les sortants.
  - Une promotion plus récente sera déflatée par l'indice des prix à la consommation de l'Insee, déposé avant son usage.
  - Le seuil est absolu : toutes les formations peuvent le franchir ensemble.
- **Population :** InserSup publie ses quartiles de salaire parmi les salariés en France, pas parmi les seuls emplois stables.
  Le critère les lit tels quels, et la page dit cet écart au cahier des charges.
- **Valeur :** la part au-dessus du seuil est bornée par les quartiles publiés, comme au 5 de la version 1.
  - Elle est tirée uniformément entre ses bornes.
  - Valeur centrale : interpolation linéaire entre quartiles ; 87,5 % sous le premier, 12,5 % au-dessus du troisième.
- **Mélange des types de sortie :** pondération par P(k) × E(k), comme le veut « sachant E1a ».
- **BTS :** aucun salaire publié par établissement. Le critère est retiré pour toute la famille BTS, et les poids deviennent
  2/3 et 1/3. La page le dit.

**Critère 3 (poids 0,25) — optionalité O.**

- **Optionalité d'un métier m :** O(m) = somme, sur les familles F atteignables, de p(F) × w(F).
  - Familles atteignables : les familles FAP-2009 joignables par la rubrique « mobilités » du ROME 4.0 depuis les fiches de m,
    hors la ou les familles de m.
  - Une fiche étiquetée « réglementé » n'est pas atteignable : c'est la barrière d'entrée F du cahier des charges.
  - p(F) : la part de F dans l'emploi total (« Les métiers en 2030 », emploi 2019). Les portraits de la Dares ne sont pas lus
    ici (garde-fou de T1-p).
  - w(F) : le salaire moyen en équivalent temps plein des professions de F (Insee, privé), rapporté à la moyenne nationale.
  - La somme porte sur des familles et non sur des fiches : O ne change pas si une fiche est scindée en deux.
- **Optionalité d'une formation :** la moyenne des O de ses métiers, pondérée comme dans le modèle publié (métiers Onisep à
  parts égales ; masters pondérés par leurs admis).
- **Ce qui manque :** le coût d'une transition n'est pas estimé, faute de transitions observées publiques. Le lien
  formation-métier reste celui des fiches (biais normatif, cahier des charges 1.3). Les deux sont dits.

### 4.2 Les métiers

Le critère 1 d'un métier est 1 − E2 (reconversion subie), qui n'est pas estimable sans données fines (version 1). Le cahier des
charges le rend nécessaire au classement.

- **Aucun niveau de métier n'est recalculé** par cette règle tant qu'E2 n'existe pas.
- **Les pages métiers gardent le modèle publié** (2027.3).
- **Un substitut déclaré ne sera proposé** qu'avec le module de demande validé par T1-p (section 7) : la probabilité que
  l'emploi de la famille ne recule pas d'ici 2035. Il fera l'objet d'une version suivante.

### 4.3 Profils frontières et seuils

- **Profils b1 à b4 :** les 10ᵉ, 30ᵉ, 70ᵉ et 90ᵉ centiles des valeurs centrales des formations de base, **par niveau de
  sortie** (bac+2, bac+3, bac+5).
  - Formations de base : celles dont un chiffre propre vient des promotions 2019 à 2021.
  - Les profils sont calculés une fois, publiés avec leur empreinte, puis gelés en valeur.
- **Indifférence q :** 2 points de probabilité pour les critères 1 et 2 ; 2 % de l'écart b4 − b1 pour l'optionalité.
- **Veto v :** l'écart entre le profil et le profil inférieur (pour b1 : b2 − b1).
- **Préférence p :** min(2q, v/2). Quand p vaut v/2, q est ramené à p/2.
- **Concordance λ :** 0,67. Le critère 1 est donc nécessaire : les critères 2 et 3 réunis (0,50) ne suffisent pas.
- **Affectation pessimiste :** la classe la plus haute dont le profil bas est surclassé, sans veto d'aucun critère.
- **Plancher :** une formation ne dépasse pas « Dans la moyenne » si la probabilité que son critère 2 ou son critère 3 soit
  sous b1 dépasse 50 %.
- **Redondance :** la matrice de corrélation des trois critères est publiée.
  - Si deux critères sont corrélés à plus de 0,7 sur la base, ils sont fusionnés par le minimum de leurs positions relatives
    aux profils.
  - Les poids deviennent 0,50 et 0,50 si les critères 2 et 3 fusionnent ; 0,70 et 0,30 si le critère 1 fusionne.
- **Variante géométrique :** le produit pondéré des trois critères ramenés entre 0 et 1, calculé seulement comme contrôle.
- **Les mots restent ceux d'aujourd'hui :** « Très robuste », « Robuste », « Dans la moyenne », « Plus exposée »,
  « Très exposée ».

### 4.4 La variante de transition

La règle de la section 4 de la version 2 est calculée en ombre, à côté, et son tableau croisé avec la règle 3.8 est publié.
Elle ne peut jamais remplacer le modèle publié.

## 5. Classe probabilisée, rangs et sensibilité

Remplace la section 5 de la version 2.

- **Tirages :** 10 000 tirages conjoints par formation, graine 2027. Chaque critère est tiré dans sa loi de la section 4.1.
- **Classe probabilisée :** la règle 3.8 est appliquée à chaque tirage, avec les poids et le λ nominaux.
  - Une classe est affichée seule si sa probabilité atteint 70 %.
  - Sinon la page donne les deux classes les plus probables : « Entre X et Y ».
  - La sensibilité au seuil, entre 60 et 80 %, est publiée.
- **Rangs :** deux formations sont ordonnées si la probabilité que l'une dépasse l'autre atteint 90 %. La part des paires
  ordonnées est publiée ; aucun rang n'est montré aux élèves.
- **Sensibilité globale** (cahier des charges 3.7), par deux groupes indépendants :
  - **Mesure :** les tirages des critères.
  - **Structure :** poids tirés dans une loi de Dirichlet de concentration 15, λ entre 0,60 et 0,75, largeur ± 15 ou ± 25 points,
    seuil de classe 60 à 80 %.
  - Les indices de Sobol de premier ordre et totaux sont calculés par groupe (estimateur de Saltelli, 2 000 points de base).
  - **Alerte :** une formation est dite « dépendante de la méthode » quand l'indice total du groupe Structure dépasse celui du
    groupe Mesure.
- **Stabilité T3 :** les perturbations et le critère de la version 0, sur la classe nominale (la plus probable).

## 6. Ce que la page de méthode publiera, en ombre

- les profils gelés et leur empreinte ;
- la part de chaque niveau ;
- la part des formations « Entre X et Y » et la part sans niveau, avec leurs raisons ;
- le tableau croisé ancien niveau × nouveau niveau, et celui de la variante de transition ;
- la corrélation des trois critères ;
- les indices de Sobol et la part « dépendante de la méthode » ;
- les charges des cinq indices d'exposition et le résultat du critère d'acceptation du module 3.1.

## 7. L'ordre de construction du cahier des charges

1. **Fait :** diagnostics 1.8 et T3 sur la référence ; pré-enregistrements 0 à 3 ; brouillons des demandes d'accès aux données.
2. **Suivant :** le classement 3.8 en ombre (section 4) et le module 3.1 (section 3).
3. **Puis :**
   - le dépôt des sources d'époque ;
   - la version 4, qui gèle le module de demande en données publiques ;
   - l'effet minimal détectable ;
   - puis seulement l'ouverture de T1-p.
4. **Puis :** le modèle de court terme sur InserSup et Inserjeunes, et les prévisions horodatées T4 de leurs prochaines
   publications. Chaque prévision est gelée avec son empreinte avant la publication qu'elle prévoit.
5. **En dernier :** le remplacement de l'affichage, aux conditions de la section 7 de la version 2. T1-p réussi et T3 réussi sur
   le nouveau modèle, inchangées.

**Ce qui reste hors de portée sans données fines** :

- le module causal 3.2 et le test T2 à grain fin ;
- E2 ;
- la matrice de transition observée π ;
- les profils d'entrée.

La page le dit. Une version suivante le dira si une demande d'accès aboutit.

## 8. Nombres gelés repris des versions 0 à 2

- **Test de stabilité T3 :** 5 000 tirages, graine 2027, coefficient de variation 25 % du plus grand poids.
- **Critère de T3 :** au moins 90 % des unités dans la même classe, au plus 1 % à deux classes d'écart, moitié moins de
  changements que la référence.
- **Garde-fou :** recalcul des scores publiés à 0,15 point près.
- **Placebos :** marge d'équivalence 0,12 point de logarithme.
- **Tendances préalables :** bornes de Rambachan et Roth avec M̄ = 1.
- **Critères de retrait :** ceux de la section 5 de la version 0.
- **Phrase gelée de la bulle « i »** (version 2, section 2) : elle passe à l'horizon de 30 mois quand il est publié, sinon elle
  dit 18 mois.

## 9. Ce que ce document n'autorise pas

Comme les versions précédentes, il ne change rien à ce que voient les élèves. Le modèle publié reste la version
2027.3 / 2027.9-f jusqu'aux conditions de la section 7.
