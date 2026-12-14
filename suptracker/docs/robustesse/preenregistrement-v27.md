# Robustesse 2035 — pré-enregistrement, version 27 : la demande (module 3.3) et l'offre (module 3.4)

Déposé le 14 décembre 2026 dans le dépôt public de SupCompass. L'empreinte SHA-256 de ce fichier est publiée sur la page
« Comment on calcule la robustesse 2035 » (`/robustesse`), à côté de celles des versions 0 à 26.

Cette version **s'ajoute** aux versions 0 à 26. Elle fixe les sept points que la révision 125 du cahier des charges laisse ouverts
pour les modules 3.3 (demande) et 3.4 (offre), tels que les liste le brief de développement du propriétaire (section 8), et la
réponse aux vérifications de données de ce brief (section 9). Le propriétaire a validé ces sept choix le 13 décembre 2026. Elle est
déposée **avant** tout calcul qu'elle décrit.

Tout reste en ombre : les deux modules appartiennent à la version 2 (perspective 2035), dont la porte est fermée (version 26). Rien de
ce que lit un élève ne change.

## 0. Journal des écarts

| Élément | Avant ou après lecture | Date | Ce qui avait été vu |
| --- | --- | --- | --- |
| Tension de départ en 2025, pas en 2022 (section 1) | avant | 13 décembre 2026 | la publication de la Dares sur les tensions ne donne un niveau par famille que pour sa dernière année (2025) ; une série par grand domaine de 2011 à 2025 |
| Stock = emploi (section 8) | avant | 13 décembre 2026 | aucune série ouverte d'actifs par famille ; la série d'emploi de la Dares (enquête Emploi) va de 2004 à 2024, 2025 manque |
| Variables de scénario réduites aux scénarios publiés (section 3) | avant | 13 décembre 2026 | « Les métiers en 2030 » ne publie par famille que les scénarios de référence, d'avant crise, Covid, bas-carbone et Covid + bas-carbone |
| Adoption de l'IA : la série d'offres du LIFT en contrôle, pas en niveau (section 5) | avant | 13 décembre 2026 | la part mensuelle des offres qui mentionnent l'IA (tracker du LIFT, 2019-01 à 2025-09) : en-têtes et quelques mois lus ; elle reste sous 0,1 % des offres |
| ρ_C par l'estimateur d'Anderson et Hsiao, pas le jackknife de demi-panel (section 2) | avant | 14 décembre 2026 | aucune donnée : la relecture automatique de ce document (Codex) a montré qu'un demi-panel de deux campagnes n'identifie pas la pente ; corrigé avant la fusion |
| Sorties gardées en quantiles, pas en tables longues (section 9) | avant | 13 décembre 2026 | 10 000 tirages × 87 familles × 14 années dépassent la taille d'un fichier du dépôt ; les tirages se refont à l'identique depuis la graine |

Aucun calcul décrit ici n'a été lancé avant le dépôt de ce document. Pour la section 9 du brief, seuls ont été lus les en-têtes,
les premières lignes et les années couvertes des fichiers cités ; aucune estimation, aucun ajustement.

## 1. h : de l'écart demande-offre à la tension

- **Niveau de départ.** `ten[r, 2025]` = l'indicateur de tension de la Dares (« Les tensions sur le marché du travail en 2025 »,
  tableau par famille), agrégé de la famille détaillée (228) à la famille regroupée (87) en moyenne pondérée par l'emploi publié.
  L'équation de la section 4.1 du brief part donc de 2025, pas de 2022 (écart au journal).
- **Calibrage de h.** Sur les grands domaines de la Dares, années 2012 à 2024 (2025 laissé de côté, il n'y a pas d'emploi 2025) :
  régression sans constante, par moindres carrés pondérés par l'emploi, de la variation annuelle de la tension du domaine sur la
  variation annuelle du logarithme de son emploi (série Dares agrégée par domaine). Faute de série d'actifs, l'offre est tenue fixe
  dans ce calibrage ; la page le dit.
- **Loi.** Si l'estimation ĥ est positive et dépasse son erreur type `se`, `h` suit une loi normale de moyenne ĥ et d'écart-type
  2 × se, tronquée à zéro. Sinon, `h` suit une demi-normale d'échelle 1, et la page le dit.

## 2. Lois de ρ_C, μ_k, υ, η et n

- **Candidats `C[k, t]`** : les vœux confirmés en phase principale (`nb_voe_pp`) de chaque formation Parcoursup, campagnes 2022 à
  2025 (ce champ n'est pas touché par la rupture de calcul de 2025) ; les masters lisent MonMaster 2024 à 2026 (candidats des deux
  phases). Une formation n'entre que présente dans les quatre campagnes avec au moins 20 vœux chaque fois (voir ρ_C).
- **ρ_C.** Modèle AR(1) de ln C avec effet propre par formation, estimé séparément par type de diplôme (même liste que le socle),
  par l'estimateur en différences premières d'Anderson et Hsiao (1981) : la variation 2024 → 2025 de ln C régressée sur la variation
  2023 → 2024, instrumentée par le niveau de 2022, une équation par formation (quatre campagnes Parcoursup ; une formation doit donc
  être présente dans les quatre, avec au moins 20 vœux chaque fois). L'effet propre disparaît dans les différences ; l'instrument est
  antérieur aux deux variations. Erreur type : bootstrap par formation, 1 000 tirages, graine 2027.
  - **Instrument faible.** Si le F de première étape d'un type est inférieur à 10, ce type prend l'estimation commune à tous les
    types Parcoursup (même estimateur sur toutes les formations, effet du type dans les deux étapes), écart-type doublé ; si ce F commun
    est lui aussi inférieur à 10, ρ_C suit une loi uniforme sur [0 ; 0,99] pour tous les types, et la page le dit.
  - **Masters.** MonMaster n'a que trois sessions (2024 à 2026) : l'estimateur n'est pas identifié (il faut quatre campagnes). Les
    masters prennent l'estimation commune Parcoursup, écart-type doublé, et la page le dit ; ils auront la leur quand MonMaster
    publiera une quatrième session.
  - Loi : normale centrée sur l'estimation, écart-type = le plus grand de 2 × son erreur type et 0,05, tronquée à [0 ; 0,99].
  - Le jackknife de demi-panel d'une première rédaction n'est pas identifiable avec si peu de campagnes (un demi-panel de deux années
    ne laisse aucune variation une fois l'effet propre retiré) : il a été remplacé avant la fusion de ce document, avant tout calcul.
- **μ_k.** Lié à ρ_C : `μ_k = (1 − ρ_C) × m_k`, où `m_k` est la moyenne de ln C de la formation sur ses campagnes ; `m_k` suit une
  normale de moyenne sa valeur et d'écart-type son erreur type (écart-type intra-formation / racine du nombre de campagnes).
- **υ.** Normale centrée, écart-type = l'écart-type, par type de diplôme, des résidus du modèle en niveau `ln C[k,t] − ρ_C ln C[k,t−1] − μ_k` (ρ_C estimé, μ_k = (1 − ρ_C) × m_k), sur les années qui ont une année précédente (2023 à 2025 ; 2025 et 2026 pour les masters).
- **ψ1, ψ2, ψ3.** Les lois du cahier des charges, sans réestimation : moins de cinq sessions sont disponibles.
- **η.** Normale centrée, indépendante par famille et par année ; écart-type = l'écart-type, toutes familles confondues, des
  variations annuelles du logarithme de l'emploi Dares de 2015 à 2024, chacune diminuée de la moyenne de sa famille sur ces années.
- **n.** Normale centrée, écart-type 0,02 par an, indépendante par famille et par année.

## 3. Les variables de scénario de z

- Deux variables seulement, celles que « Les métiers en 2030 » publie par famille : **bas-carbone** (`s_bc`) et **crise**
  (`s_cr`, le scénario Covid). Chacune suit une loi uniforme sur [0 ; 1], tirée une fois par tirage pour toutes les familles.
- **Sensibilités.** Pour chaque famille, `β_bc[r]` = (déséquilibre du scénario bas-carbone − déséquilibre de référence) / emploi
  2019 / 11 ans ; `β_cr[r]` de même avec le scénario Covid. Elles sont lues telles que publiées, sans les recalculer.
- `z[r, t] = s_bc × β_bc[r] + s_cr × β_cr[r]`, la même chaque année de 2023 à 2035.
- Emploi public, vieillissement, commerce extérieur et règles n'ont aucun chiffre publié par famille : ils ne sont pas dans `z`, et
  la page le dit.

## 4. Prolongation de g et de d de 2030 à 2035

- **g.** `g[r] = ln((emploi 2019 + créations 2019-2030) / emploi 2019) / 11`, le même rythme annuel jusqu'en 2035.
- **d.** `d[r] = départs 2019-2030 / emploi 2019 / 11`, le même taux annuel jusqu'en 2035.
- **Erreur de g.** Chaque année, `g` reçoit une erreur normale centrée d'écart-type `σ_g × (1 + 0,1 × max(0, t − 2030))`. `σ_g` est
  l'écart-type, toutes familles confondues, de l'écart annuel moyen entre la croissance prévue par « Les métiers en 2020 » (origine
  2012) et la croissance observée par la Dares de 2012 à 2020. L'origine 2015 reste réservée au test T1 et n'est pas lue.
- **Erreur de d.** Aucune réalisation publique des départs par famille n'existe : `d` est pris tel que publié, sans erreur, et la page
  le dit.

## 5. Trajectoire de A de 2026 à 2035

Seule la variation `ΔA` agit. `A` est un taux d'adoption de l'IA entre 0 et 1. La série du LIFT (part mensuelle des offres d'emploi
qui mentionnent l'IA, 2019 à 2025, déposée le 13 décembre 2026) mesure autre chose : la part des offres qui **citent** l'IA, sous
0,1 % des offres. La prendre comme niveau de `A` rendrait tout choc d'IA presque nul par construction. Elle sert donc de **contrôle**,
pas de niveau :

- `D` = l'adoption ajoutée de 2025 à 2035, loi uniforme sur [0,2 ; 0,8] ;
- `t_m` = l'année du milieu de la courbe, loi uniforme sur [2027 ; 2032] ;
- `F(t) = 1 / (1 + exp(−0,8 × (t − t_m)))` et `ΔA[t] = D × (F(t) − F(t − 1)) / (F(2035) − F(2025))` pour t de 2026 à 2035 ;
  `ΔA[t] = 0` avant 2026.
- **Contrôle publié.** Pour l'IA générative, la moyenne annuelle de la part d'offres de 2023, 2024 et 2025 (mois publiés). La page dit
  si elle monte d'une année sur l'autre, comme le suppose la courbe ; elle ne modifie aucun tirage.
- **Sensibilité publiée.** `t_m` fixé à 2026, la première année projetée (adoption rapide), au lieu de sa loi.

Une série publique du **taux d'adoption** (part d'entreprises ou de salariés qui utilisent l'IA) remplacerait cette loi par une
nouvelle version de ce document, jamais par une modification de celle-ci.

`λ_IA` garde sa loi a priori du cahier des charges, normale (0 ; 0,15) : le contraste du module 3.2 (test T2, mois d'avril 2026 à
mars 2027) n'est pas encore publié. Sa mise à jour viendra avec lui.

## 6. σ, la part des candidats qui voient la classe

`σ = 0` dans le calcul de référence : la classe de robustesse n'est montrée à aucun élève tant que la porte de la version 2 est
fermée. Le terme `ψ3 × σ × cl` est donc nul. Une sensibilité est publiée à côté, avec `σ` = 0,1, 0,2 et 0,3.

## 7. τ_k, la durée de la formation

| Type de diplôme | τ (années) |
| --- | --- |
| BTS, BTSA, DTS | 2 |
| BUT | 3 |
| Licence générale | 3 |
| Licence professionnelle | 1 |
| Master (après la licence) | 2 |
| École d'ingénieurs ou de commerce recrutant après le bac, DN MADE, DCG, DE paramédicaux et sociaux (IFSI, EFTS) | 5 pour les écoles, 3 pour les autres |
| BPJEPS, certificats de spécialisation | 1 |
| Prépas (CPGE), PASS, L.AS, années préparatoires | pas de sortie |

Une formation « sans sortie » ne produit aucun `G_sort` : ses élèves sont comptés à la sortie du diplôme qu'ils préparent ensuite,
par les liens de destination de l'échelle (niveau E). Un étudiant de licence ou de BTS qui poursuit n'est compté qu'à la sortie de
son diplôme final ; les admis Parcoursup et MonMaster ne sont jamais additionnés (test dédié, section 10).

## 8. Les tables manuelles fixées avant tout calcul

- **R, la barrière réglementaire.** Pour chaque famille regroupée, trois scores 0, 0,5 ou 1 (monopole d'exercice, quota de
  formation, responsabilité personnelle), `R` = leur maximum. La table est écrite et versionnée avant tout calcul, chaque score avec
  sa raison, puis montrée au propriétaire ; elle ne change plus qu'avec une nouvelle version de ce document.
- **π, la répartition des sortants entre familles** : le lien déclaratif du socle (métiers de la fiche Onisep, familles du sprint 13),
  loi de Dirichlet de concentration 5 (sensibilité 2 à 20), comme le dit le cahier des charges.

## 9. Sorties

Pour chaque famille et chaque année : les centiles 5, 25, 50, 75 et 95 des tirages de l'emploi, du choc d'IA, du stock et de la
tension ; `E2[r]` ; pour chaque formation, les mêmes centiles de `G_sort` ; le rayon spectral de chaque tirage, résumé par sa part
sous 1. Les tirages complets ne sont pas gardés : ils se refont à l'identique depuis la graine (écart au journal). Graine 2027 ;
un générateur par groupe de paramètres (technologie, macroéconomie et chocs, démographie, comportement, mesure, structure).

## 10. Contrôles et critères d'acceptation

**Contrôles préalables, bloquants**, sur 10 000 tirages des seules lois a priori, avant toute estimation :

1. au moins 95 % des familles ont une variation d'emploi sur cinq ans entre −35 % et +35 % ;
2. au moins 95 % des chocs d'IA par famille restent entre −15 % et +15 % ;
3. le rayon spectral est inférieur à 1 dans au moins 90 % des tirages.

Si l'un échoue, aucune estimation n'est faite, et la page le dit.

**Module 3.3** : l'espérance de `Λ − Λ̄` est nulle à 0,001 près quand `λ_IA` suit sa loi a priori centrée ; le test T1 n'est pas
raté (résultats déjà publiés des origines 2012 et 2015 et du test B, jamais refaits).

**Module 3.4** : le stock reconstitué de 2015 à 2024 (emploi Dares de 2015, puis l'équation de la section 4.1 du brief) reste à
10 % près de l'emploi Dares observé pour au moins 80 % des familles chaque année ; aucun double compte licence-master ; boucle
stable.

**Tests unitaires** (sans données) : `ΔA = 0` donne un effet IA nul ; `R = 1` donne `Λ = 0` ; `ρ = 1` donne une somme pondérée
des effets IA nulle ; un étudiant fictif L3 puis master n'est compté qu'une fois ; `C` très grand sature à `K`.

## 11. La clé de l'API France Travail

La tension de départ vient de la publication de la Dares (section 1). L'API « Marché du travail » de France Travail sert seulement
de contrôle croisé de ce niveau, quand la clé du propriétaire est enregistrée comme secret du dépôt GitHub (jamais dans le code ni
dans un fichier du dépôt). Sans elle, rien ne bloque.

## 12. Nombres gelés repris des versions 0 à 26

- **Test de stabilité T3 :** 5 000 tirages, graine 2027 (graine 2028 pour le T3 confirmatoire des versions 6 et 26).
- **Garde-fou :** recalcul des scores publiés à 0,15 point près.
- **Effet minimal détectable :** au-delà d'un gain de 15 %, non concluant (versions 0 et 3).
- **Simulations conjointes :** 10 000 tirages (version 8).
- **Version 16 :** λ = 0,67 ; poids 0,60 et 0,40 ; une classe seule à partir de 70 %.
- **Version 26 :** la porte vers la version 2 ne s'ouvre que par le T3 confirmatoire (A, sinon B, sinon fermée).
- **Placebos :** marge d'équivalence 0,12 point de logarithme.
- **Tendances préalables :** bornes de Rambachan et Roth avec M̄ = 1.
- **Critères de retrait :** ceux de la section 5 de la version 0.

## 13. Ce que ce document n'autorise pas

Il ne change rien à ce que voient les élèves, n'ouvre pas la porte de la version 2 et ne calcule aucune projection 2035 tant
qu'elle est fermée. Il n'autorise pas à changer une loi ou une table au vu d'un résultat : un changement est une nouvelle version.
