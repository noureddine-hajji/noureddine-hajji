# Robustesse 2035 — pré-enregistrement, version 26 : une meilleure loi de remplacement du salaire, deux classements côte à côte

Déposé le 12 décembre 2026 dans le dépôt public de SupCompass. L'empreinte SHA-256 de ce fichier est publiée sur la page
« Comment on calcule la robustesse 2035 » (`/robustesse`), à côté de celles des versions 0 à 25.

Cette version **s'ajoute** aux versions 0 à 25. Elle répond à l'échec du test de stabilité T3 de la version 25 (81,4 % de formations
dans la même classe pour 90 % demandés, 4,67 % à deux classes d'écart pour 1 % au plus). Le propriétaire l'a décidée le
12 décembre 2026, après avoir lu ce résultat et un diagnostic par perturbation. Elle est déposée **avant** tout calcul qu'elle
décrit, y compris le test d'adoption de la section 1 ; elle suit la révision 125 du cahier des charges, sauf l'écart de la section 2,
déclaré.

Tout reste en ombre. Rien de ce que lit un élève ne change.

## 0. Journal des écarts

| Élément | Avant ou après lecture | Date | Ce qui avait été vu |
| --- | --- | --- | --- |
| Loi de remplacement du salaire (section 1) | **après** | 12 décembre 2026 | T3 de la version 25 et son diagnostic : chaque perturbation appliquée seule, 100 fois ; le retrait du salaire seul donne 86,9 % de même classe et 3,2 % à deux classes ; la loi de remplacement du type s'écarte de 0,09 du rapport de salaire propre, en moyenne |
| Classement B (section 2) | **après** | 12 décembre 2026 | le même diagnostic ; le seuil de salaire à ± 10 % seul donne 87,8 % et 1,7 % |
| Classement B : écart à la section 3.8 du cahier des charges (« les deux sont requis » en version 1) | **après** | 12 décembre 2026 | décision du propriétaire : B peut ouvrir la porte si lui seul réussit le T3 confirmatoire |
| Taille de la promotion | — | 12 décembre 2026 | proposée au propriétaire, **non retenue** : le modèle ajusté n'a pas ce terme, et l'ajouter changerait le modèle que le test T4 a jugé |

Aucun calcul décrit ici n'a été lancé avant le dépôt de ce document.

## 1. La loi de remplacement du salaire

**La règle.** Une formation qui a sa propre cellule (source 1, hors BTS) a une loi de remplacement de son salaire, lue quand son
salaire est retiré (perturbation « retrait d'une source » du test T3). Jusqu'ici, c'était la loi du **type** de diplôme seul, à
l'horizon classé. Désormais, c'est la loi du modèle de salaire de la version 16, tel qu'il est ajusté, au type et à l'horizon
classés, avec la **discipline** (secteur disciplinaire InserSup) et la **région** de la ligne de la formation. Elle ne lit ni
l'établissement, ni l'effet propre de la ligne, ni sa composition, ni aucun chiffre de la ligne : seulement ces deux attributs. Le
choc de l'année est celui de la version 16.

Ne changent pas : la loi de remplacement de l'emploi stable (E1), les formations sans cellule propre (source 2, type couvert), les
BTS, et le salaire lu quand la formation a sa cellule.

**Le test d'adoption, fixé ici avant tout calcul.**

- Cellules : celles du modèle de salaire (InserSup, toutes les promotions et tous les horizons), telles que le modèle les lit.
- Cinq groupes par établissement : le groupe d'une cellule est le premier octet de l'empreinte SHA-256 de la clé de son
  établissement, modulo 5.
- Pour chaque groupe : la partie fixe du modèle (régression ridge, au λ retenu par le modèle ajusté) est réajustée sur les quatre
  autres groupes ; le choc type × promotion est la moyenne des résidus de ces quatre groupes (0 s'il manque).
- Pour chaque cellule du groupe laissé de côté, deux prédictions du logarithme du salaire, sans composition :
  (a) le type et l'horizon seuls ; (b) le type, l'horizon, la discipline et la région.
- Mesure : l'erreur absolue moyenne sur toutes les cellules laissées de côté.
- **Décision :** la loi (b) est adoptée si son erreur est **strictement plus petite** que celle de (a). Sinon la loi (a) est gardée,
  et la page de méthode le dit.

## 2. Deux classements côte à côte

**Classement A** : celui de la version 16, inchangé (emploi stable et salaire, poids 0,60 et 0,40, concordance 0,67, vetos,
plafonnement, une classe seule à partir de 70 %). Il lit la loi de remplacement de la section 1.

**Classement B** : mêmes profils, mêmes seuils q, p et v, mêmes vetos, même plafonnement, même règle des 70 %. Une seule différence :
la concordance ne lit que l'emploi stable (poids 1 pour E1, 0 pour le salaire). Le salaire n'agit que par son veto : un tirage dont
le salaire est sous le profil b_h de plus de v_h n'accède pas à la classe au-dessus de ce profil. L'emploi stable suffit donc pour
atteindre une classe ; le salaire ne peut que la faire descendre, quand il est très en dessous de la frontière.

- Pour les BTS (un seul critère), A et B sont identiques.
- Dans le test T3, la perturbation des poids ne change pas B, qui n'a pas de poids ; la page le dit.
- B s'écarte de la section 3.8 du cahier des charges (version 1 : « les deux sont requis ») ; l'écart est au journal.
- Les deux classements sont calculés pour toutes les formations et publiés sur la page de méthode, A d'abord.

## 3. Le test T3 et la porte

**T3 exploratoire, maintenant.** Les règles des sections 1 et 2 ont été choisies après lecture des résultats : le T3 calculé sur les
données déjà vues est **exploratoire** et le dit. Il suit les règles des versions 16 et 17 (5 000 perturbations, graine 2027,
500 tirages communs, seuils 90 % et 1 %, moitié moins de changements que la référence), avec les **mêmes** perturbations pour A et
pour B. Il n'ouvre jamais la porte.

**T3 confirmatoire.** Il est calculé sur les premières classes construites avec des données d'insertion plus récentes que celles déjà
vues : une promotion InserSup postérieure à 2024 ou un millésime InserJeunes postérieur à 2024. Mêmes règles, graine 2028. Il est
enregistré une seule fois ; une construction ultérieure le garde et ne le refait jamais.

**La porte vers la version 2.** Les conditions de couverture et de T4 de la version 16 sont inchangées. Pour le T3 :

1. si A réussit le T3 confirmatoire, la porte s'ouvre avec A ;
2. sinon, si B le réussit, elle s'ouvre avec B, et la page rappelle l'écart au cahier des charges ;
3. sinon, elle reste fermée.

La règle de retrait (deux échecs de T4 de suite) est inchangée.

## 4. Les classes refaites

Les classes A et B et le T3 exploratoire sont calculés par le code de cette version. L'effet minimal détectable, le test T4
rétrospectif et les prévisions de la promotion 2025 ne lisent ni la loi de remplacement ni les classes : ils ne changent pas.

## 5. Nombres gelés repris des versions 0 à 25

- **Test de stabilité T3 :** 5 000 tirages, graine 2027 (graine 2028 pour le T3 confirmatoire des versions 6 et 26).
- **Garde-fou :** recalcul des scores publiés à 0,15 point près.
- **Placebos :** marge d'équivalence 0,12 point de logarithme.
- **Tendances préalables :** bornes de Rambachan et Roth avec M̄ = 1.
- **Critères de retrait :** ceux de la section 5 de la version 0.
- **Effet minimal détectable :** au-delà d'un gain de 15 %, non concluant (versions 0 et 3).
- **Version 16 :** 2 000 tirages, graine 2027 (rétrospectif), graine 2028 (confirmatoire) ; λ = 0,67 ; poids 0,60 et 0,40 ; une
  classe seule à partir de 70 % ; profils aux 10ᵉ, 30ᵉ, 70ᵉ et 90ᵉ centiles pondérés des promotions 2019 à 2021 ; q = 2 points et
  0,02 ; 500 tirages communs pour T3.
- **Version 17 :** clé InserSup avec l'UAI ; demi-largeur d'un type sans source = (haut − bas) / 2, lue comme un intervalle à 90 %.
- **Version 18 :** salaire à 12 et 18 mois sur les promotions 2020 à 2022 ; chiffre d'un intervalle du niveau D = son milieu.
- **Version 19 :** une cellule des profils = une ligne et sa promotion ; la loi prédictive d'un BTS est celle du type de sa cellule.
- **Version 20 :** une composition n'est lue que là où les cellules ajustées l'identifient ; prévisions 2025 gelées avec elle.
- **Version 21 :** la composition et le salaire d'une classe sont ceux de la promotion lue.
- **Version 22 :** sans cellule propre ni type couvert, l'échelle est lue au niveau E, puis D, puis C en dernier recours.
- **Version 23 :** un BTS extrapolé à 24 mois n'est pas publié ; les lois de remplacement sont lues à l'horizon classé.
- **Version 24 :** l'alternative à 24 mois garde le statut de son propre salaire ; sans salaire, la loi N(1, σ).
- **Version 25 :** le poids de secours d'un master est son nombre de sortants à l'horizon h de la promotion t.

## 6. Ce que ce document n'autorise pas

Il ne change rien à ce que voient les élèves. Le modèle publié reste la version 2027.4 / 2027.11-f. Il n'autorise pas à choisir
entre A et B au vu du T3 exploratoire, ni à refaire le T3 confirmatoire une fois enregistré.
