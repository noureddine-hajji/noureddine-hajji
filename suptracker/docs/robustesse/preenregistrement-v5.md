# Robustesse 2035 — pré-enregistrement, version 5 : le module de demande de T1-p, gelé avant l'effet minimal détectable

Déposé le 8 décembre 2026 dans le dépôt public de SupCompass. L'empreinte SHA-256 de ce fichier est publiée sur la page
« Comment on calcule la robustesse 2035 » (`/robustesse`), à côté de celles des versions 0 à 4.

Cette version **s'ajoute** aux versions 0, 1, 2, 3 et 4. Tout ce qu'elles fixent reste valable. Elle fait la première étape
du « gel en deux temps » de la section 2 de la version 3. La version 3 l'annonçait sous le nom de « version 4 ». Le numéro 4
a servi au classement des formations sans chiffre propre, donc ce gel porte le numéro 5. Rien d'autre ne change.

Elle gèle, avant tout calcul de l'effet minimal détectable et avant toute lecture de l'emploi postérieur à 2015 :

- la liste datée des sources d'époque et leurs empreintes (section 1) ;
- les passages de nomenclature vers les familles de métiers (section 2) ;
- l'architecture du module de demande en données publiques, ses a priori et ses hyperparamètres (section 3) ;
- la construction des concurrents et de leurs lois prédictives (section 4) ;
- le détail des tests de T1-p (section 5) ;
- le plan de la simulation de l'effet minimal détectable (section 6).

## 0. Ce qui a été vu avant ce dépôt

Seules les années 2004 à 2015 de l'emploi par famille ont été lues. Le code qui lit les portraits de la Dares refuse toute année
postérieure à 2015 tant que l'empreinte de l'effet minimal n'est pas publiée. Une vérification automatique le contrôle (TP1).

- **Unité.** Les portraits donnent 86 familles FAP-2021 de trois caractères, plus une ligne « ENS », le total, qui est
  écartée. Le total des 86 familles vaut 26,4 millions d'emplois en 2015.
- **Tendance prolongée, à des origines fictives.** La pente de la droite des logarithmes depuis 2004 prévoit l'évolution sur
  quatre ans, de la moyenne (o − 1, o) à la moyenne (o + 3, o + 4) :

  | Origine fictive o | Erreur quadratique moyenne de la tendance | De la prévision « zéro » | De la demi-tendance | Corrélation |
  | --- | --- | --- | --- | --- |
  | 2009 | 0,123 | 0,127 | 0,109 | 0,57 |
  | 2010 | 0,134 | 0,120 | 0,112 | 0,43 |
  | 2011 | 0,151 | 0,124 | 0,124 | 0,27 |

  La tendance seule perd en précision d'une origine à l'autre ; une tendance amortie fait mieux. Cela a guidé l'a priori
  de la section 3.
- **Corrélations de rangs avec l'évolution sur quatre ans aux mêmes origines** (2009, 2010, 2011) :
  - croissance annuelle de « Les métiers en 2022 », scénario central : 0,63 ; 0,49 ; 0,35 ;
  - probabilité de Frey et Osborne : −0,62 ; −0,51 ; −0,38 ;
  - part des projets difficiles de la BMO 2015 : −0,06 ; −0,03 ; −0,04.

  Une fois la tendance retirée, ces corrélations tombent entre −0,23 et 0,16.
- **Prototype du module** de la section 3, estimé sur les origines 2009 et 2010 puis essayé sur 2011 :
  - erreur quadratique moyenne 0,119, contre 0,124 pour « zéro » et 0,123 pour « Les métiers en 2022 » seul ;
  - l'intervalle central à 80 % contenait 80 % des familles.

  Les a priori ont été écrits après cet essai. Il n'est donc **pas** un test.
- **Poids des sous-codes** (section 2.2), mesurés sur 2014-2015 :
  - les prévisions des familles changent de 0,03 point par an au plus selon le point de départ du calcul ;
  - avec des poids égaux, elles changent jusqu'à 1 point par an : les poids comptent.
- **Une erreur trouvée avant ce dépôt.** Le red team du module a trouvé une erreur de lecture du tableau B. « D0Z-D3Z »
  regroupe deux familles, D0Z et D3Z, et non toute la plage de D0Z à D3Z : D1Z et D2Z ont leur propre ligne. Après correction,
  les chiffres ci-dessus sont inchangés au centième. L'écart d'un départ à l'autre est de 0,022 point par an au plus, et
  l'écart avec des poids égaux de 1,01 point.
- **Le Cedefop 2015 pour la France** ne publie que neuf grands groupes de professions, en graphiques. Il n'existe aucun
  chiffre par famille (section 4).

## 1. Sources d'époque, liste datée

Chaque source a été publiée avant la fin de 2015, l'année d'origine. Les fichiers sont au dépôt. Leur empreinte SHA-256 est
gelée ici : un fichier modifié est une autre source, donc une nouvelle version.

| Source | Parution | Fichier au dépôt | Empreinte SHA-256 |
| --- | --- | --- | --- |
| « Les métiers en 2022 », tableau B (France Stratégie et Dares) | avril 2015 | `data/sources/epoque/metiers2022_tableau_b.csv` | `35d2b47104e1880121d0105bd9dc52fc51c48c65bf1b1b7a34a0fcb863a28349` |
| Frey et Osborne, *The Future of Employment*, annexe | 17 septembre 2013 | `data/sources/epoque/frey_osborne_2013.csv` | `d40fa7840da172b65eb7f4478b05bca6fc4504604365dad4913e3e88278851dd` |
| Enquête BMO 2015 (Pôle emploi), sommée sur les bassins | avril 2015 | `data/sources/epoque/bmo2015_metiers.csv` | `30bcdd528ecbcf8491a52b20ca4d2109e444e9ab807463aaed1f1aaffe4a92b0` |

**Résultat** (lu jusqu'en 2015 seulement avant la publication de l'effet minimal) : les portraits statistiques de la Dares.

| Résultat | Fichier | Empreinte SHA-256 |
| --- | --- | --- |
| Emploi par famille, 2004 à 2024 (Dares) | `Dynamique de l'emploi - effectifs de 2004 à 2024.xlsx` | `0d153418abd37caa5826e1258f38f0b6c0fe868195e3e82fcac5b9e13ccdc465` |

**Tables de passage**, toutes publiées après 2015 :

| Table | Fichier | Empreinte SHA-256 |
| --- | --- | --- |
| Matrices de bascule FAP-2009 → FAP-2021 (Dares) | `Dares_Matrices_bascule_FAP2009_PCS2003_to_FAP2021.xlsx` | `74690832ddee1e5ec9b84b25077f81319355f73993e836fe9b2e03908234d2ac` |
| SOC 2010 → ISCO-08 (BLS) | `ISCO_SOC_Crosswalk.xls` | `0936c78c4ab2cb0b61d7cfe3dcf0f94d943a4e30b11dade1f11676307e2c0aae` |
| PCS 2020 × ISCO-08 (Insee) | `Matrice_PCS_ISCO_pour_programmes.csv` | `7578a98d24ef86a574be2b82c91cf5c0e10baa8914f8b1c61bb71ebddf79a55e` |
| PCS 2020 → FAP-2021 (Dares) | `Dares_Table_passage_PCS2020_FAP2021.xlsx` | `9f63a9df2cb267bbbeef5f0f00d6b0df3e71a65c3b430639112daabc5739a5ac` |

Ces tables changent de nomenclature. Elles ne donnent aucune évolution d'emploi. Une limite est déclarée : la Dares a estimé
les probabilités de bascule sur des données d'emploi postérieures à 2015. Cette fuite ne touche que la répartition entre
familles. Elle touche de la même façon le module et tous les concurrents.

**Absente :** le Cedefop 2015 n'a aucun chiffre par famille. Il n'entre ni dans le module ni dans la référence. Sa part est
répartie sur les autres termes, comme le fait le modèle publié quand une source manque.

## 2. Passages vers les 86 familles

### 2.1 Unité

Les 86 familles FAP-2021 de trois caractères des portraits, sans la ligne « ENS ». Chaque famille appartient à un domaine,
sa première lettre : 22 domaines.

### 2.2 Poids des sous-codes FAP-2009

Les entrées d'époque sont données en FAP-2009. Elles passent aux familles par la matrice de bascule de la Dares, avec un poids
par sous-code FAP-2009 (225 codes).

- **Emploi d'un sous-code, x(c) :** estimé par moindres carrés positifs multiplicatifs. La cible est l'emploi moyen 2014-2015
  des 228 familles détaillées FAP-2021 (feuille FAP2009 → FAP228 de la matrice de bascule). Une cellule sans l'une des deux
  années est écartée.
  - Départ uniforme : le total ciblé divisé par 225.
  - 20 000 mises à jour multiplicatives x ← x × (Aᵀy) / (AᵀAx).
- **Poids :** W(j, c) = x(c) × P(j | c). P(j | c) est la probabilité de la feuille FAP2009 → FAP86.
- **Valeur d'une famille :** la moyenne des valeurs des sous-codes qui en ont une, pondérée par W(j, c). Une famille sans
  sous-code renseigné n'a pas de valeur.

### 2.3 Les trois entrées d'époque

- **M(j), « Les métiers en 2022 », scénario central.** Croissance annuelle
  g(f) = ln(E2022 / (E2022 − créations nettes 2012-2022)) / 10, pour chaque famille f du tableau B.
  - Un sous-code appartient à la famille f par ses trois premiers caractères, ou par un regroupement du tableau
    (D0Z-D3Z, F0Z-F1Z, F2Z-F3Z).
  - Les sous-codes K0Z et X0Z prennent la ligne « Autres ».
  - Pour la référence seulement, la part des postes à pourvoir : p(f) = postes à pourvoir 2012-2022 / (E2022 − créations
    nettes).
- **B(j), BMO 2015.** La part des projets de recrutement difficiles, par sous-code : difficiles / projets, si projets > 0.
  La BMO ne couvre pas la fonction publique : P0X et X0X n'ont pas de valeur.
- **F(j), Frey et Osborne.** La probabilité d'automatisation, par trois tables officielles :
  - SOC 2010 → ISCO-08 : un groupe ISCO à 4 chiffres reçoit la moyenne des professions SOC qui lui sont liées ;
  - ISCO-08 → PCS 2020 : chaque PCS reçoit la moyenne de ses groupes ISCO, pondérée par la part publiée (PCT) ; une part
    « ns » est écartée ;
  - PCS 2020 → famille : chaque famille reçoit la moyenne de ses PCS, pondérée par la probabilité de la Dares.

  Jamais par la ressemblance des noms.

## 3. Le module de demande en données publiques

### 3.1 Ce qu'il prévoit

L'évolution de l'emploi de la famille j sur l'horizon h : y(j) = ln moyenne(fin) − ln moyenne(début). Pour le résultat
principal, h = 4 ans, de 2014-2015 à 2018-2019.

### 3.2 Architecture

y(j) = x(j)ᵀθ + η(d(j)) + ε(j), avec x(j) = (1 ; 4 × T(j) ; 4 × M(j) ; F(j) − F̄ ; B(j) − B̄).

- **T(j) :** la pente de la droite des moindres carrés de ln emploi sur l'année, de 2004 à l'origine.
- **F̄ et B̄ :** les moyennes simples sur les familles qui ont une valeur. Une famille sans B prend B̄.
- **η(d) :** un effet commun au domaine d, de loi normale de variance τ².
- **ε(j) :** un écart propre, de loi normale de variance σ².

### 3.3 A priori

θ suit une loi normale de moyennes (0 ; 0,5 ; 0,5 ; 0 ; 0) et d'écarts-types (0,03 ; 0,3 ; 0,3 ; 0,05 ; 0,05),
indépendants.

- La tendance et la projection publiée comptent chacune pour moitié a priori.
- Frey et Osborne et la BMO ne comptent pas a priori : leur effet doit venir des données.

### 3.4 Estimation, sur les seules années 2004 à 2015

- **Origines fictives :** 2009, 2010 et 2011. Pour chacune, T est recalculé de 2004 à l'origine. La cible est l'évolution de
  la moyenne (o − 1, o) à la moyenne (o + 3, o + 4).
  - M, F et B gardent leur valeur publiée, la même aux trois origines. C'est déclaré : elles ont été publiées en 2013 ou en
    2015, mais toujours avant la fin de 2015.
  - Les trois origines sont empilées comme si elles étaient indépendantes.
- **σ et τ :** ils maximisent la vraisemblance marginale, θ intégré sous son a priori. La recherche se fait sur une grille :
  σ de 0,020 à 0,200 par pas de 0,005 ; τ de 0 à 0,100 par pas de 0,005.
- **θ :** sa loi a posteriori normale sachant σ et τ. Sa covariance est multipliée par 3, le nombre d'origines empilées,
  parce que leurs fenêtres se chevauchent.

### 3.5 Loi prédictive à l'origine 2015

- **h = 4 :** loi normale de moyenne x(j)ᵀθ̂, avec T calculé de 2004 à 2015, et de variance σ² + τ² + x(j)ᵀΣx(j).
- **Autre horizon h :** la moyenne et la variance sont multipliées par h / 4, comme une marche aléatoire.

## 4. Concurrents et leurs lois

### 4.1 Construction

1. **Tendance prolongée :** le score est T(j).
2. **« Les métiers en 2022 », scénario central, seul :** le score est M(j).
3. **Cedefop seul : non construit.** Aucun chiffre par famille n'existe pour 2015 (section 0). Il sort de la règle de succès,
   et la page le dit.
4. **Référence reconstituée :** la formule du modèle publié, avec les entrées d'époque.
   - IA = 100 × (1 − F(j)). L'augmentation n'existe pas en 2015 : elle vaut zéro.
   - Demande = (0,3 × norm(p(j)) + 0,2 × norm(B(j))) / 0,5. Les bornes de normalisation sont celles du modèle publié
     (« Les métiers en 2030 » de 0 à 0,60, BMO de 0 à 1). Le Cedefop manque, sa part est répartie. Sans B(j), la demande
     est le seul terme de « Les métiers ».
   - Score = (0,35 × IA + 0,25 × Demande) / 0,6, soit les poids 58/42.
5. **Poids égaux :** les trois termes de la référence (IA, « Les métiers », BMO), chacun à un tiers. Un terme absent est
   retiré, les autres repondérés.

Pour chaque score, une valeur plus haute annonce plus d'emploi.

### 4.2 Lois prédictives

Aucun concurrent n'a de loi propre. Chacun en reçoit une par **régression isotonique distributionnelle** (Henzi, Ziegel et
Gneiting, 2021). Elle est estimée sur les mêmes origines fictives et les mêmes cibles que le module, empilées. Le score de la
tendance est recalculé à chaque origine.

- Pour chaque seuil z parmi les cibles, la fonction de répartition F(z | score) est l'ajustement antitone, au sens des moindres
  carrés, de 1{y ≤ z} sur les scores triés. Les scores égaux sont mis en commun.
- Un score entre deux scores estimés reçoit l'interpolation linéaire de leurs deux fonctions de répartition. Un score hors de
  l'étendue reçoit celle de l'extrémité la plus proche.
- **Autre horizon h :** la loi est estimée sur l'évolution annualisée. Ses écarts à sa médiane sont multipliés par √(4 / h),
  puis l'ensemble par h. C'est la règle de la marche aléatoire, la même que pour le module.

## 5. Les tests de T1-p

- **Familles :** les 86. **Résultat principal :** h = 4, de 2014-2015 à 2018-2019.
- **CRPS :**
  - forme exacte de la loi normale pour le module ;
  - intégrale exacte de la fonction en escalier pour un concurrent.
- **Gain contre le concurrent k :** G(k) = 1 − CRPS moyen du module / CRPS moyen de k.
- **Incertitude :** bootstrap par blocs. Chaque tirage reprend 22 domaines avec remise, avec toutes leurs familles.
  10 000 tirages, graine 2027.
- **Règle de succès :**
  - **gain :** contre chacun des quatre concurrents construits, le 5ᵉ centile du gain bootstrapé est strictement positif ;
  - **rangs non inférieurs :** corrélation de Spearman entre la médiane prédite et le réalisé. Contre chaque concurrent, le
    5ᵉ centile de la différence bootstrapée (module moins concurrent) dépasse −0,05 ;
  - **calibration non rejetée :** la part des familles dans l'intervalle central à 50 % et à 80 % du module. Le calage est
    rejeté si l'intervalle bootstrapé à 97,5 % de l'une des deux parts exclut sa valeur nominale (Bonferroni sur les deux).
- **Publiés sans entrer dans la règle :**
  - l'aire sous la courbe et le score de Brier pour « l'emploi de la famille recule » (y < 0) ;
  - le réalisé moyen par décile ;
  - l'histogramme des rangs de probabilité en dix classes.
- **Résultat secondaire** (h = 9, de 2014-2015 à 2023-2024) : mêmes mesures, publiées, hors règle de succès. La mesure avec
  2020-2021 est publiée à part.

## 6. L'effet minimal détectable : le plan de simulation

Il est calculé **après** ce dépôt, sur les seules années 2004 à 2015, puis publié avec son empreinte. Seulement ensuite, le
code peut lire les années suivantes.

- **Processus simulé :**
  - par famille, Δ ln emploi(j, t) = δ(j) + u(j, t), où δ(j) est la moyenne des évolutions annuelles de 2005 à 2015 ;
  - les chocs u sont normaux, d'écart-type celui des résidus de la famille ;
  - deux familles d'un même domaine ont une corrélation commune ρ : la moyenne des corrélations des résidus entre familles
    d'un même domaine, bornée à [0 ; 0,95] ;
  - deux domaines différents ne sont pas corrélés.
- **Chaque répétition :**
  - simule une trajectoire complète de 2004 à 2019, depuis l'emploi observé en 2004 ;
  - estime le module et les quatre concurrents comme aux sections 3 et 4, sur les années simulées jusqu'en 2015 ;
  - garde les entrées d'époque M, F, B telles qu'elles sont publiées : elles n'informent pas la simulation.
- **Habileté injectée :**
  - pour κ dans {0 ; 0,05 ; 0,10 ; … ; 0,60}, un prévisionniste reçoit la loi du module, la moyenne déplacée vers le
    réalisé simulé : (1 − κ) × moyenne + κ × y, écart-type inchangé ;
  - on teste son gain contre chaque concurrent avec la règle de la section 5, avec 1 000 tirages bootstrap par répétition
    au lieu de 10 000, pour le temps de calcul.
- **Répétitions :** 1 000, graine 2027.
- **Effet minimal contre le concurrent k :** le gain moyen au κ où la part de répétitions réussies atteint 80 %, par
  interpolation linéaire entre les points de la grille. L'effet minimal de T1-p est le plus grand des quatre, puisque la
  règle exige de les battre tous.
  - S'il dépasse un gain de 15 %, T1-p est déclaré non concluant, ni réussi ni raté (version 3).
  - Si 80 % n'est pas atteint sur la grille, T1-p est déclaré non concluant.
- **Publication :** le résultat est un fichier JSON. Son empreinte SHA-256 est inscrite dans le code (`EMPREINTE_EDM`), ce qui
  ouvre la lecture des années postérieures à 2015.

## 7. La suite

1. Le calcul de l'effet minimal détectable selon la section 6, et sa publication.
2. L'ouverture de T1-p, puis la publication de tous ses chiffres sur la page de méthode, réussi, raté ou non concluant.
3. Le reste de l'ordre de la section 7 de la version 3, inchangé.

## 8. Nombres gelés repris des versions 0 à 4

- **Test de stabilité T3 :** 5 000 tirages, graine 2027, coefficient de variation 25 % du plus grand poids.
- **Critère de T3 :** au moins 90 % des unités dans la même classe, au plus 1 % à deux classes d'écart, moitié moins de
  changements que la référence.
- **Garde-fou :** recalcul des scores publiés à 0,15 point près.
- **Placebos :** marge d'équivalence 0,12 point de logarithme.
- **Tendances préalables :** bornes de Rambachan et Roth avec M̄ = 1.
- **Critères de retrait :** ceux de la section 5 de la version 0.
- **Effet minimal détectable :** au-delà d'un gain de 15 %, non concluant (versions 0 et 3).

## 9. Ce que ce document n'autorise pas

Comme les versions précédentes, il ne change rien à ce que voient les élèves. Le modèle publié reste la version
2027.3 / 2027.9-f jusqu'aux conditions de la section 7 de la version 3.
