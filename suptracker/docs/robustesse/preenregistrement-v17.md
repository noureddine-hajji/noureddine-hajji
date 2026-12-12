# Robustesse 2035 — pré-enregistrement, version 17 : la clé des cellules et les précisions de calcul de la version 16

Déposé le 11 décembre 2026 dans le dépôt public de SupCompass. L'empreinte SHA-256 de ce fichier est publiée sur la page
« Comment on calcule la robustesse 2035 » (`/robustesse`), à côté de celles des versions 0 à 16.

Cette version **s'ajoute** aux versions 0 à 16. Elle ne change aucune règle gelée de la version 0 ni des suivantes, sauf la clé
des cellules InserSup de la version 16 (section 1). Elle précise ensuite, **avant tout calcul** de la chaîne rm16 (profils,
effet minimal détectable, test T4, prévisions, classes, test T3), les points que la version 16 laisse ouverts (section 2). Elle
suit la révision 125 du cahier des charges, relue le 11 décembre 2026 et inchangée depuis le dépôt de la version 16. Elle répond
à une demande du propriétaire du site (11 décembre 2026 : « lance la chaîne de calcul de la version 16 en t'assurant de suivre
les règles de la toute dernière version du cahier des charges »).

Tout reste en ombre. Rien de ce que lit un élève ne change.

## 0. Journal des écarts

| Élément | Avant ou après lecture | Date | Ce qui avait été vu |
| --- | --- | --- | --- |
| UAI ajouté à la clé des cellules InserSup (section 1) | **après** | 11 décembre 2026 | 125 couples (clé de la version 16, promotion) portés par deux lignes ou plus, avant tout calcul de la chaîne rm16 ; avec l'UAI, aucun |
| Précisions de la section 2 | avant tout calcul de la chaîne rm16 | 11 décembre 2026 | les colonnes et les années publiées des fichiers (InserSup, InserJeunes, MonMaster, indice des prix) ; aucun modèle de la version 16 estimé, aucun profil ni aucune classe calculés |
| Contrôles préalables reportés (section 3) | avant tout calcul | 11 décembre 2026 | le texte du cahier des charges (révision 125), dont les équations des modules 3.3 et 3.4 ne sont pas écrites |

## 1. La clé des cellules InserSup

La version 16 (section 4) repère une cellule InserSup par (identifiant Paysage, type, diplôme, libellé, secteur, région) et
arrête le calcul quand deux cellules portent la même clé. Sur le fichier lu le 11 décembre 2026, 125 couples (clé, promotion)
portent deux lignes ou plus : un établissement à plusieurs sites dans une même région (écoles d'art, Institut Mines-Télécom,
Junia, universités) publie une ligne par site, repérée par l'UAI (`etablissement`). La version 16 se serait donc arrêtée.

La clé devient (identifiant Paysage, type, diplôme, libellé, secteur, région, **UAI**). Avec elle, aucune clé n'est portée par
deux lignes ; la règle d'arrêt de la version 16 reste en vigueur. La lecture reste triée sur toutes les colonnes de la clé.
La clé des cellules InserJeunes reste (source, UAI, code de formation, cumul) : aucune n'est portée par deux lignes.

## 2. Précisions de la chaîne rm16, fixées avant tout calcul

1. **Estimation par source.** Le modèle de la section 4 de la version 16 est estimé séparément sur InserSup et sur InserJeunes
   (les BTS ont leur propre ordonnée). Partie fixe d'abord (ridge, λ choisi en laissant de côté la dernière promotion), puis
   les chocs ξ(type, promotion) comme moyenne des résidus du type à la promotion, tous horizons ensemble, puis les
   hyperparamètres sur ces résidus. Le maximum a posteriori est cherché par la méthode du simplexe de Nelder et Mead
   (paramètres en logarithme pour les écarts-types, en logit pour les corrélations ; départ σ = 0,3, ρ = 0,8 ; arrêt quand
   l'écart des valeurs du simplexe est sous 10⁻⁶ ou après 2 000 évaluations).
2. **Corrélation du processus.** Pour une même promotion, entre les horizons m et m′ : ρ_m^{|m − m′| / 6}. Entre deux promotions
   y et y′ : ρ_y^{|y − y′|} × ρ_m^{(m − 6) / 6} × ρ_m^{(m′ − 6) / 6}, le chemin du processus passant par l'horizon de 6 mois.
   Un cumul InserJeunes « cumul A-B » est la promotion B.
3. **Composition des admis.** Session d'entrée = promotion − durée nominale : 3 ans pour la licence et le BUT, 2 pour le BTS,
   N pour une école « Bac + N ». Une session absente de l'entrepôt (avant 2022) donne x = 0 et l'indicateur « composition
   absente » du type. Le nombre de cellules qui ont une composition est publié.
4. **T4.** La grandeur jugée et ses horizons sont ceux de la version 15 : InserSup à 6, 12 et 18 mois, InserJeunes à 6 et
   12 mois ; le modèle est estimé sur tous les horizons publiés. **E1 base à 30 mois** est jugé sur la promotion 2023 (publiée à
   30 mois), dans le même fichier de résultat, comme exploratoire.
5. **Seuil de salaire.** Pour chaque type et chaque horizon : la ligne nationale d'InserSup (identifiant « all », diplôme
   « all ») de chaque promotion 2019, 2020 et 2021, convertie en euros de 2021 (indice de l'année 2021 / indice de l'année
   promotion + 2), puis la valeur du milieu des trois. Le BUT, dont la première promotion est 2024, n'a pas de ligne de 2019
   à 2021 : il prend le seuil de la licence professionnelle (même niveau, diplôme professionnel). Tout autre type sans ligne
   nationale n'a pas de seuil, et son critère de salaire est non publié.
6. **Horizon et promotion lus.** L'horizon d'abord, comme le socle de la version 11 (section 2.1) : 30 mois si une promotion
   de la formation le publie, sinon le plus long publié à partir de 12 mois (BUT : 18, sinon 12) ; puis la dernière promotion
   qui publie cet horizon. E1 base y est lu (la loi a posteriori lissée de la version 16, section 4). Un BTS est lu à 24 mois,
   l'horizon de son échelle : à la dernière promotion qui le publie, sinon par la loi du modèle à 24 mois à sa dernière
   promotion, et la fiche le dit. Un type sans cellule propre (source 2 de la version 16, section 6) prend sa loi prédictive à
   l'horizon de son échelle (30 mois, BUT 18, BTS 24) et à la dernière promotion de son type qui le publie. Le modèle du
   salaire est estimé sur le logarithme du salaire publié, en euros courants (les chocs ξ absorbent les prix). La loi d'une
   formation est lue au même horizon, à la plus récente des promotions qui ne dépasse ni celle d'E1 base ni la dernière dont
   l'année de mesure (promotion + 2) a ses douze mois dans l'indice, puis convertie en euros de 2021. Une formation dont le type n'a aucune promotion convertible (le BUT aujourd'hui) a un critère de salaire non
   publié : sa loi est la loi prédictive de la licence professionnelle à cette promotion, avec la règle du plafond.
7. **Licence.** InserSup ne publie la ligne « Licence générale » que pour l'université entière (« tous secteurs
   disciplinaires ») : c'est elle qui donne les sortants de L3 et p_pours, comme dans le socle de la version 11. Le rapport de
   salaire de la licence combine, avec le même p_pours, le rapport de chaque terme à son propre seuil
   (« Licence générale » pour les sortants de L3, « Master LMD » pour les masters). Les masters associés sont pondérés par
   leurs admis MonMaster de la dernière session (même université, même discipline, même intitulé normalisé que le lien du
   sprint 16) ; un master sans admis publiés compte par ses sortants.
8. **Profils.** Une cellule compte une fois, quelle que soit la quantité de formations Parcoursup qui la lisent ; son poids est
   son nombre de sortants à l'horizon. Une licence compte par sa ligne « Licence générale » (université, discipline), avec la
   valeur de la section 3 de la version 16 à la même promotion, et le poids de ses sortants de L3.
9. **Types sans source.** Le chiffre et la demi-largeur sont ceux de la version 14 (niveau E, sinon D) : demi-largeur =
   (haut − bas) / 2. L'écart-type du rapport de salaire est celui des rapports des formations qui ont leur propre salaire, à
   30 mois.
10. **Test T3.** Le retrait d'InserJeunes retire les cellules propres des BTS : chaque BTS prend la loi prédictive de son type.
    Le retrait du salaire remplace le salaire de chaque formation par sa loi prédictive, avec la règle du plafond. La part de
    changements de la référence est la moyenne des parts de formations qui changent de classe sous les deux perturbations à
    5 000 tirages du test T3 de la version 0 qui ont un équivalent ici, les poids et les tables de passage, telles que stockées
    par le module de diagnostic (`r35_diagnostic`, clés `poids` et `correspondances`).
11. **Rangs.** Le décile dans la filière est publié par formation ; la règle des 90 % ordonne deux formations à la demande et
    n'est pas calculée pour toutes les paires.

## 3. Les trois contrôles préalables

Le cahier des charges (section 7) les calcule sur les modules 3.3 et 3.4, dont la révision 125 ne donne pas les équations : la
forme de Λ, le système linéarisé de la boucle et le passage de la tension à ΔE1 proj restent à écrire. Les trois contrôles sont
donc calculés dans la version qui écrira ces équations, avant toute estimation de ces modules, comme le prévoit la section 8 de
la version 16. Ils ne bloquent rien dans la version 1, qui n'estime pas ces modules. La page le dit.

## 4. Nombres gelés repris des versions 0 à 16

- **Test de stabilité T3 :** 5 000 tirages, graine 2027 (graine 2028 pour le T3 confirmatoire de la version 6).
- **Garde-fou :** recalcul des scores publiés à 0,15 point près.
- **Placebos :** marge d'équivalence 0,12 point de logarithme.
- **Tendances préalables :** bornes de Rambachan et Roth avec M̄ = 1.
- **Critères de retrait :** ceux de la section 5 de la version 0.
- **Effet minimal détectable :** au-delà d'un gain de 15 %, non concluant (versions 0 et 3).
- **Version 16 :** 2 000 tirages, graine 2027 (rétrospectif), graine 2028 (confirmatoire) ; λ = 0,67 ; poids 0,60 et 0,40 ; une
  classe seule à partir de 70 % ; profils aux 10ᵉ, 30ᵉ, 70ᵉ et 90ᵉ centiles pondérés des promotions 2019 à 2021 ; q = 2 points
  et 0,02 ; 500 tirages communs pour T3.

## 5. Ce que ce document n'autorise pas

Il ne change rien à ce que voient les élèves. Le modèle publié reste la version 2027.4 / 2027.11-f.
