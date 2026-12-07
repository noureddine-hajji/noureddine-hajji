# Robustesse 2035 — pré-enregistrement, version 1 : données publiques uniquement

Déposé le 6 décembre 2026 dans le dépôt public de SupCompass. L'empreinte SHA-256 de ce fichier est publiée sur la page
« Comment on calcule la robustesse 2035 » (`/robustesse`), à côté de celle de la version 0.

Cette version **s'ajoute** à la version 0 : tout ce que la version 0 fixe reste valable, sauf ce que la section 1 ci-dessous
remplace, point par point. Le propriétaire a décidé le 6 décembre 2026 de mener la refonte **avec des données publiques
uniquement** : pas de demande d'accès au CASD. Les deux demandes gratuites (tabulation Dares, profession des diplômés au SIES)
sont envoyées quand même. Une réponse positive donnerait une version suivante, jamais une modification de celle-ci.

## 1. Ce que cette version remplace

| Version 0 | Version 1 | Raison |
| --- | --- | --- |
| E1a : emploi durable **et** de niveau cohérent, par formation et profil | E1a-p : emploi durable publié par InserSup, par diplôme ; la part d'emplois de niveau cohérent publiée par le Céreq, nationale, par groupe de diplômes, donnée **à côté** | La profession des diplômés n'est pas publiée par formation. Les deux chiffres ne sont jamais multipliés. |
| E1b : E1a et salaire au-dessus d'un seuil | E1b-p : bornes de la part des salariés au-dessus du seuil, lues sur les trois valeurs de salaire publiées par InserSup | Les salaires individuels ne sont pas publics. |
| E2 : reconversion subie, par métier | Non estimé | Aucun fichier public ne suit les mêmes personnes sur cinq ans. |
| E3 : salaire horaire médian réel, structure d'âge constante | E3-p : salaire net mensuel moyen en équivalent temps plein, par profession, publié par l'Insee, en euros constants ; la tranche des moins de 30 ans sur une deuxième ligne | L'Insee ne publie ni médiane ni structure par âge par profession. |
| T1 : origines 2007, 2012 et 2015 | T1-p : origine fin 2015 seule ; fin 2007 en analyse séparée | Seule l'origine 2015 a toutes ses sources ouvertes (inventaire T1 du 6 décembre 2026). |
| T2 : prévision glissante par secteur | T2-p : embauches par profession et par âge (section 3) | Les fichiers publics n'ont pas le secteur par profession. |
| T2 bis : placebos fin 2017 et fin 2018 | Placebos de la section 3.4 | La série publique commence en janvier 2019. |

Les tests T3 et T4, les critères de retrait (section 5 de la version 0) et les décisions encore ouvertes (section 6 de la
version 0) sont inchangés.

## 2. Ce qui a déjà été vu : déclaration

Le test T2-p porte sur des données **déjà ouvertes** par SupCompass. Il ne peut donc pas être entièrement à l'aveugle :

- **Le 29 novembre 2026**, la page de méthode a publié une vérification. Pour chaque profession Insee, elle compare
  l'exposition de l'OIT et celle du LIFT à l'écart des embauches en CDI entre mars 2026 et novembre 2022. Deux mesures sont
  lues : les 21-29 ans seuls, et les 21-29 ans moins les 30-49 ans.
- **Ce qu'elle a montré :** les deux expositions vont autant avec la baisse des embauches des jeunes. La baisse touche les
  30-49 ans de la même façon.
- **Ce qui n'a pas été fait :** aucune série mensuelle n'a été modélisée. Aucune tendance préalable, aucun placebo et aucun
  intervalle d'étude d'événement n'a été calculé.

En conséquence :

- **Analyse exploratoire :** tout calcul sur les mois de janvier 2019 à mars 2026 est publié comme tel, jamais comme une
  confirmation.
- **Analyse confirmatoire :** elle porte seulement sur les mois que le LIFT publiera **après** le dépôt de ce document : avril
  2026 à mars 2027, soit 12 mois (section 3.5).

## 3. Test T2-p : l'exposition à l'IA a-t-elle freiné l'embauche des jeunes ?

### 3.1 Données

- **Source principale :** le tableau de bord « Métiers exposés à l'IA générative » du LIFT (HEC Paris), licence CC BY 4.0.
  Fichier `embauches_professions.csv`, copie conforme des données Dares sur les mouvements de main-d'œuvre.
  - **Unité :** profession Insee (PCS 2020) × tranche d'âge (21-29, 30-49, 50 ans ou plus) × mois.
  - **Valeurs :** pour chaque flux, l'écart relatif au niveau de novembre 2022.
  - **Flux :** embauches en CDI, embauches en CDD, fins de CDI, fins de CDD.
- **Copie lue :** celle déposée dans le dépôt de SupCompass (`data/sources/ia-metiers.zip`, livraison du LIFT du 24 novembre
  2026).
- **Mois suivants :** ils sont lus sur le dépôt public du LIFT (`github.com/heclift/website`, branche `gh-pages`). Chaque copie
  est datée et gardée.
- **Case vide :** une valeur non diffusée (secret statistique, moins de 30 mouvements par mois) est **manquante**, jamais nulle.

### 3.2 Résultat et exposition

- **Résultat principal :** y = ln(1 + écart) des embauches en CDI. Le niveau de novembre 2022 est propre à chaque série :
  l'effet fixe de série l'absorbe.
- **Résultats secondaires :** embauches en CDD, fins de CDD.
- **Exposition principale :** celle de l'OIT 2025, la seule du modèle publié.
  - **Passage aux professions :** chaque fiche ROME reçoit la moyenne de ses codes ISCO-08 à quatre chiffres (liens officiels
    du sprint 13). Chaque profession reçoit la moyenne de ses fiches, pondérée par la part de salariés du fichier
    `rome_professions.csv` du LIFT.
  - **Sans lien :** une profession sans fiche liée est exclue, et son nombre est publié.
- **Expositions secondaires :** Eloundou (GPT-4, β), Felten (par rangs seulement), OCDE et LIFT, passées aux professions de la
  même façon. Elles sont publiées, mais n'entrent pas dans le critère de succès.
- **Forme de l'exposition :** le rang centile de la profession (0 à 1) parmi les professions retenues, puis son appartenance au
  cinquième le plus exposé.

### 3.3 Modèle

Triple différence, estimée par moindres carrés pondérés :

y(p, a, t) = α(p, a) + γ(a, t) + δ(p, t) + β · E(p) · jeune(a) · après(t) + ε

- **Indices :** p = profession, a = âge, t = mois.
- **Comparaison :** les 21-29 ans contre les 30-49 ans de la même profession. L'effet fixe profession × mois absorbe tout choc
  commun à la profession, conjoncture comprise.
- **Dates :** « après » commence en décembre 2022, le mois suivant le lancement public de ChatGPT. Les mois de mars 2020 à juin
  2021 (crise sanitaire) sont exclus.
- **Poids :** les effectifs salariés de la profession au 31 décembre 2022 (`professions.csv`), pour que chaque profession pèse
  ce qu'elle emploie.
- **Erreurs types :** regroupées par famille professionnelle (FAP), pour tenir compte des chocs communs à une famille.
- **Étude d'événement :** la même équation, avec un coefficient par semestre. Le dernier semestre avant décembre 2022 sert de
  référence.

### 3.4 Placebos et tendances préalables

- **Fausses dates :** traitement fictif en décembre 2020 puis en décembre 2021, fenêtre close en novembre 2022.
- **Exposition permutée :** 5 000 permutations entre professions d'une même famille FAP, graine 2027. L'effet réel doit dépasser
  le 95ᵉ centile des effets permutés.
- **Résultat témoin :** les 50 ans ou plus à la place des 21-29 ans.
- **Exposition témoin :** un indice d'automatisation antérieur à l'IA générative (Frey et Osborne, 2013), passé aux professions
  par les tables officielles SOC → ISCO-08.
- **Tendances préalables :** bornes de Rambachan et Roth avec M̄ = 1, comme dans la version 0.
- **Marge d'équivalence :** 0,12 point de logarithme, comme dans la version 0.

### 3.5 Analyse confirmatoire

- **Données :** les 12 mois d'avril 2026 à mars 2027.
- **Lecture :** la première copie du LIFT qui les contient tous. Ils sont lus une seule fois, avec le code gelé à la date de
  cette version. Si le LIFT cesse de publier avant mars 2027, l'analyse porte sur les mois publiés, dit combien, et elle est
  déclarée non concluante sous 6 mois.
- **Prévision sans exposition :** profession × âge, tendance et saisonnalité estimées jusqu'en mars 2026.
- **Prévision avec exposition :** la même, plus le terme β estimé jusqu'en mars 2026.
- **Métrique :** l'erreur quadratique moyenne de chaque prévision sur les 12 mois, en écart de ln(1 + écart) des 21-29 ans moins
  celui des 30-49 ans.
- **Comparaison :** l'écart d'erreur entre les deux prévisions, avec un intervalle obtenu par bootstrap par familles FAP
  entières (5 000 tirages, graine 2027).
- **Succès :** les quatre conditions suivantes sont réunies.
  - L'erreur baisse avec l'exposition (seuil unilatéral de 5 %).
  - Les placebos de la section 3.4 sont tous équivalents à zéro.
  - β garde son signe entre l'analyse exploratoire et l'analyse confirmatoire.
  - Le placebo « 50 ans ou plus » donne un effet au moins deux fois plus petit que l'effet sur les jeunes.
- **Échec :** l'effet de l'IA sur l'embauche des jeunes est déclaré **non identifié**. Le facteur d'exposition reste un a priori
  centré sur zéro, et la page de méthode le dit.

### 3.6 Deuxième vérification : Eurostat

- **Données :** l'enquête européenne sur les forces de travail, emploi en France par métier ISCO-08 à deux chiffres et par âge,
  en moyenne annuelle (tableau `lfsa_egai2d`). Les tranches d'âge publiées n'ont pas pu être vues ici (hôte bloqué) : la règle
  suivante est fixée sans les connaître.
- **Tranches comparées :** la plus jeune tranche publiée qui finit avant 30 ans, contre la tranche suivante qui finit avant 50
  ans.
- **Modèle :** même triple différence au niveau annuel. « Après » = 2023 et suivantes. Les années 2021 et 2022 sont la
  référence, car l'enquête change de questionnaire en 2021.
- **Rôle :** un contrôle seulement, publié à côté. Il ne peut que rendre T2-p non concluant, si son signe contredit celui de
  T2-p avec un intervalle qui exclut zéro. Il ne peut jamais le faire réussir.
- **Vrai test :** l'année 2026, publiée en 2027.

## 4. Test T1-p : backtest depuis fin 2015

- **Sources d'époque (toutes ouvertes) :**
  - « Les métiers en 2022 » (avril 2015) ;
  - les prévisions du Cedefop pour la France (juin 2015) ;
  - l'enquête BMO 2015 (data.gouv.fr) ;
  - Frey et Osborne (2013) pour l'exposition.
  Chaque date de parution est vérifiée et listée dans la version qui gèle T1, comme le prévoit la version 0.
- **Résultat :** l'emploi par famille professionnelle FAP-87, d'après les portraits statistiques des métiers de la Dares.
  Le portail de la Dares refuse les robots : le propriétaire dépose le fichier.
  - **Principal :** moyenne 2018-2019 contre moyenne 2014-2015, avant la crise sanitaire.
  - **Secondaire :** 2020, publié à part.
  - Aucune donnée au-delà de 2020 : la FAP-2021 n'a pas de table de passage publique vers la FAP-2009.
- **Une seule origine :** l'effet minimal détectable est simulé et publié **avant** l'ouverture des données 2018-2020, comme le
  prévoit la version 0. S'il dépasse un gain de 15 %, T1-p est déclaré non concluant.
- **Origine fin 2007 :** la demande se réduit à « Les métiers en 2015 », sans Cedefop ni BMO. Elle est publiée comme une analyse
  séparée, jamais réunie à l'origine 2015 pour le critère de succès.

## 5. Estimands en données publiques

- **E1a-p, emploi durable :** le taux d'emploi stable publié par InserSup, par diplôme, comme publié (18 mois après la sortie).
  - La part d'emplois de niveau cohérent du Céreq (Génération 2017, nationale, par plus haut diplôme) est donnée à côté, avec
    son dénominateur.
  - Les deux chiffres ne sont jamais multipliés : la chaîne n'est jamais multipliée (règle du sprint 3).
- **E1b-p, salaire au-dessus du seuil :** avec trois valeurs publiées (premier quartile, médiane, troisième quartile), la part
  des salariés au-dessus d'un seuil s est bornée :
  - au moins 75 % sous Q1 ;
  - entre 50 % et 75 % entre Q1 et la médiane ;
  - entre 25 % et 50 % entre la médiane et Q3 ;
  - au plus 25 % au-dessus de Q3.

  Le seuil par niveau reste celui que gèlera la version qui fixe E1, en euros constants.
- **E3-p, salaires :** le salaire moyen net mensuel en équivalent temps plein, publié par l'Insee par profession (PCS-ESE),
  privé et public à part, déflaté par l'indice des prix à la consommation.
  - Variation sur cinq ans.
  - La structure d'âge n'est pas contrôlée, et la page le dit.
  - La tranche des moins de 30 ans est donnée sur une deuxième ligne.
- **E2 :** non estimé. Si une équipe de recherche partenaire le calcule un jour sur données fines, une version suivante le dira.

## 6. Reproductibilité

- **Sources :** chaque fichier lu est inscrit au registre des sources de SupCompass (`sources.py`), avec sa licence.
- **Fichiers déposés à la main :** ceux qui refusent le téléchargement automatique (Dares, Céreq) sont déposés par le
  propriétaire dans le dépôt public, à côté du code.
- **Code :** le code qui calcule T1-p et T2-p est public. Ses paramètres (dates, graine, nombre de tirages, marges) sont des
  constantes qu'une vérification automatique compare à ce document.

## 7. Ce que ce document n'autorise pas

Comme la version 0, il ne change rien à ce que voient les élèves. Le modèle publié reste la version 2027.3 / 2027.9-f.
