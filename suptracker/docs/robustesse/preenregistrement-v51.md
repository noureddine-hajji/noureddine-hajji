# Robustesse 2035 — pré-enregistrement, version 51 : la projection 2035 des familles de métiers et des formations

Déposé le 16 décembre 2026 dans le dépôt public de SupCompass. L'empreinte SHA-256 de ce fichier est publiée sur la page
« Comment on calcule la robustesse 2035 » (`/robustesse`), à côté de celles des versions 0 à 50.

Cette version **s'ajoute** à la version 0 et aux versions 1 à 50. Les fichiers des versions précédentes ne sont pas réécrits.

Le propriétaire l'a demandée le 16 décembre 2026 : « Oui, rédige le pré-enregistrement 51 », puis, après un audit du brouillon,
« corrige le brouillon avec ta recommandation ». La version 50 a ouvert la porte vers la version 2 du cahier des charges
(classement B, indice de confiance d'ensemble « moyenne »). Elle prévoit que la projection 2035 soit calculée selon les versions 16,
27, 28, 46 et 47 (section 4.4). Ce calcul n'a jamais été écrit. Ce document fixe, **avant tout tirage de la projection**, ce qu'il
a fallu trancher pour l'écrire, et corrige une règle de la version 39 qui l'aurait faussée.

## 0. Journal des écarts

| Élément | Avant ou après lecture | Date | Ce qui avait été vu |
| --- | --- | --- | --- |
| La porte est lue dans `porte-v50.json` (version 50), et non plus dans `v16-classes.json` (section 1) | **après** | 16 décembre 2026 | le résultat de la version 50 : porte ouverte, classement B, confiance « moyenne » |
| L'emploi de départ, la tendance, η et σ_g lisent le pont adopté par la version 47 (section 2) | **après** | 16 décembre 2026 | l'adoption du pont et la lecture réussie du stock combiné sur ce pont ; η et σ_g n'ont pas été recalculés sur ce pont |
| Les entrées du stock : les postes à pourvoir publiés, plus l'écart des sortants des formations à leur niveau de 2024, au lieu des sortants seuls et des « autres entrants » de la version 39 (section 3) | **après** | 16 décembre 2026 | des sommes nationales, sans aucun tirage : postes à pourvoir 756 000 par an ; débutants publiés 635 000 ; « autres entrants » 120 000, négatifs pour 36 familles sur 81 ; sortants des formations 269 000, dont 171 000 reliés à une famille ; la règle de la version 39 aurait fait entrer 291 000 personnes par an |
| La classe codée pour la sensibilité à σ (section 6) | **après** | 16 décembre 2026 | les classes du classement B publiées par la version 50 |
| La perspective de chaque formation (section 5) | avant | 16 décembre 2026 | rien : aucune projection n'a été tirée |
| Les indices de Sobol par groupe et la règle « dépendante de la méthode » (section 7), absents des versions 27 à 29 | avant | 16 décembre 2026 | rien |
| Les sensibilités sur les 2 000 premiers tirages de la référence (section 6) | avant | 16 décembre 2026 | rien |
| Les indices de Sobol de l'événement E2 non calculés (section 7) | avant | 16 décembre 2026 | rien |
| Le test T2 du module 3.2 ajouté aux contrôles qui peuvent abaisser la confiance (section 10) | avant | 16 décembre 2026 | rien : T2 n'est pas publié |

Aucun nombre de la projection n'a été calculé avant ce dépôt : ni tirage, ni centile, ni E2, ni indice de Sobol.

## 1. La porte, le moment du calcul et ce qui n'est pas calculé

- La projection n'est calculée que si `docs/robustesse/porte-v50.json` existe, que son empreinte est celle enregistrée par la
  version 50, et que sa porte est franchie. Sinon le script refuse.
- Le module 3.4 est accepté au sens de la version 46 (section 2.6) : la lecture du stock combiné sur le pont adopté est réussie
  (`pont-v47.json`, exploratoire). Le module 3.3 est accepté : contrôles préalables réussis, T1 pas raté (version 29, section 6).
- Le calcul est fait **une fois**, sur l'entrepôt `entrepot-2026-12-15-587b73b2c012` (empreinte de `suptracker.duckdb` :
  `c87cea6e8eeaf5cd62548786dbd85b997867fe3323a34e671cf461766e90c513`). Le script refuse tout autre entrepôt. Il n'est refait ni
  avec une autre graine, ni avec d'autres lois.
- Il sert la **ligne 3** de la version 2 du cahier des charges : « perspective des métiers visés en 2035 ». Le classement de la
  version 2 (optionalité du module 3.5, dérive de l'emploi stable du module 3.6) n'est **pas** calculé ici : il demande une version
  future.
- Ne sont pas couverts non plus, et la page le dit : la variante de Shapley (section 3.7 du cahier des charges), la propagation de
  l'incertitude des tables de passage entre nomenclatures, l'erreur de sondage de l'emploi dans E2, et le contrôle de « dérive
  bornée » (module 3.6).

## 2. Ce qui est repris, ce qui est recalculé une fois

- **Repris tels que publiés** dans `demande-offre-resultat.json` (calcul unique de la version 39, empreinte enregistrée) : la loi
  de `h`, les lois de `ρ_C` par type, `a` et `se` (arrondis à 4 décimales, tels que publiés), la table `R`, et les lois a priori
  (`λ_IA`, `ρ`, `D`, `t_m`, `n`, `ψ`).
- **Lus dans l'entrepôt du calcul**, selon les versions 28 et 29 : les formations (candidats, capacités, parts, durées, liens vers
  les familles), `m_k` et l'écart-type de `υ`. Le script vérifie que le résumé des formations est identique à celui de la version
  39 ; sinon il s'arrête.
- **Recalculés une fois sur le pont adopté par la version 47**, avec les règles inchangées de la version 29 (section 4 bis) :
  l'écart-type de `η` et `σ_g`. Avec eux : l'emploi de 2024 de chaque famille (`L[r, 2024] = N[r, 2024]`), les poids de `Λ̄`, et la
  tendance de la section 3. Les valeurs de la version 39 (pont de la version 28) sont publiées à côté, sans servir.
- **Unités** : « Les métiers en 2030 » publie des milliers, la série Dares des personnes ; tout est converti en personnes
  (version 30).

## 3. Le stock dans la projection

### 3.1 La correction des entrées

La version 39 faisait entrer chaque année les sortants des formations reliés à une famille, plus des « autres entrants »
(postes à pourvoir moins débutants publiés). Mais les débutants publiés (635 000 par an) comptent les jeunes de **tous** les
niveaux d'études, alors que les sortants des formations ne couvrent que Parcoursup et MonMaster, et seulement ceux qui sont reliés
à une famille (171 000 par an). Les entrées seraient tombées à 291 000 par an contre 756 000 postes à pourvoir : le stock aurait
baissé d'environ 1,6 % par an et la tension serait montée, par construction. Le stock a été validé sur le passé (versions 39, 45 à
47) avec les **postes à pourvoir** ; la projection les garde, et les formations ne font bouger les entrées que par leur **écart** à
leur niveau de 2024.

### 3.2 Les équations

Pour chaque tirage et chaque famille `r`, pour `t` = 2024 à 2034 :

- `N39[r, t + 1] = N39[r, t] × (1 − d[r]) + P[r] + Σ_k π̃[k → r] × (G_sort[k, t] − G_sort[k, 2024]) + η[r, t] × N39[r, t]`, de
  `N39[r, 2024] = L[r, 2024]` ;
  - `P[r] = (départs[r] + créations[r]) / 11`, en personnes : les postes à pourvoir de « Les métiers en 2030 » (version 39) ;
  - `G_sort[k, t]` : les sortants de la formation `k` qui finissent leurs études l'année `t`, entrés l'année `t − τ_k` (version
    28, section 6 ; version 29, section 2). `G_sort[k, 2024]` vient des candidats publiés (ou de la première campagne publiée,
    version 29) : il ne dépend d'aucun tirage, et l'écart est nul en 2024 ;
  - `π̃[k → r]` : la répartition tirée de la formation (section 4) ; une formation sans lien n'entre pas dans la somme ;
- `NT[r, t] = L[r, 2024] × exp(g10[r] × (t − 2024))`, `g10[r] = ln(E[r, 2024] / E[r, 2014]) / 10` : la tendance des dix dernières
  années observées, sur le pont adopté ;
- **le stock projeté** `ln Ñ[r, t] = 0,5 × ln N39[r, t] + 0,5 × ln NT[r, t]` (version 46, section 2.6), pour `t` = 2024 à 2035 ;
- si un `N39` est nul ou négatif dans un tirage, le script s'arrête sans rien écrire.

### 3.3 La tension

- Variation : `ten[r, t] − ten[r, 2025] = h × Σ(2026..t) (Δln L[r] − Δln Ñ[r])` (version 29, section 1), avec ce stock.
- Niveau 2035 = niveau 2025 + variation, pour les 81 familles. Le niveau 2025 est celui des versions 40 à 43. Pour les quatre
  familles de la fonction publique (P0Z, P1Z, P2Z, P4Z), il est **tiré** à chaque tirage dans une loi normale de moyenne `niveau`
  et d'écart-type `ecart_type` lus dans `docs/robustesse/tension-concours.json`, bloc `calage.niveaux` (le seuil de la version 42
  est atteint).
- `h` est calibré sur la série de l'indicateur principal de tension de la Dares par domaine ; les niveaux 2025 sont exprimés sur la
  même échelle (droite vers les tableaux de la Dares, versions 40 et 42). La page le dit.

## 4. Les tirages

- **10 000 tirages conjoints**, graine 2027, un générateur par groupe (`SeedSequence(2027).spawn(6)`), dans l'ordre de la version
  29 (section 4). Ajouts, chacun **après** les tirages existants de son groupe, pour ne changer aucun tirage déjà publié :
  - comportement : `ψ3` (loi de la version 27), après `h` ; il n'agit que si `σ > 0` ;
  - mesure : après `u`, un seul tableau normal centré réduit de forme (tirages, 4), colonnes dans l'ordre P0Z, P1Z, P2Z, P4Z,
    multiplié par l'écart-type puis ajouté à la moyenne de chaque famille.
- **Nombres propres à une formation**, générateur de clé `(g, bloc, paquet)` (blocs de 500 formations dans l'ordre de leur clé,
  paquets de 500 tirages) : dans le groupe comportement, `m_k` puis `υ` année par année (de la première année non publiée à 2035) ;
  dans le groupe structure, `π̃`. Un seul `π̃` par tirage et par formation, constant sur les années, sert au stock et à la
  perspective. Il suit une loi de Dirichlet de concentration 5 sur les seules familles où `π > 0`.
- Types de `ρ_C` dans l'ordre Unicode de leur nom.
- **Les années des tableaux.** `η`, `n` et l'erreur de `g` sont tirés sur les onze années 2025 à 2035 (version 29). `Δln L` de la
  colonne `j` est la variation de l'année `2025 + j`. Dans le stock, le `η` de la colonne `j` sert au pas qui va de `t = 2024 + j`
  à `t + 1`.
- **λ_IA garde sa loi a priori centrée**, normale (0 ; 0,15) : le test T2 du module 3.2 n'est pas encore publié. L'IA ne déplace
  donc pas le centre de la projection, elle n'y ajoute que de l'incertitude. Le centre est la croissance publiée de « Les métiers
  en 2030 », déplacée en moyenne de la moitié des écarts des scénarios « bas carbone » et « crise » (`s` uniforme sur [0 ; 1],
  version 27, section 3). La page le dit ainsi.
- `σ = 0` dans le calcul de référence : aucune classe n'est montrée aux élèves.
- Le calcul se fait par blocs ; les tirages complets ne sont pas gardés, ils se refont à l'identique depuis la graine.

## 5. Les sorties

**Par famille et par année (2025 à 2035)** : les centiles 5, 25, 50, 75 et 95 de l'emploi `L`, du choc d'IA cumulé depuis 2026
(`exp(Σ choc) − 1`), du stock `Ñ`, de la variation de tension et du niveau de tension ; et **E2[r]**, la part des tirages où
`Σ(2031..2035) Δln L[r, t] < ln 0,9`.

**Par formation** : les mêmes centiles de `G_sort` pour chaque année de sortie de 2025 à 2035 ; et sa **perspective**, fixée ici
avant tout tirage :

- `V[k] = Σ_r π̃[k → r] × Σ(2031..2035) Δln L[r, t]` ;
- publiés : les centiles 5, 25, 50, 75 et 95 de `exp(V[k]) − 1`, la **variation moyenne de l'emploi des métiers visés** de 2030 à
  2035, pondérée par la répartition des sortants entre familles (pas par l'emploi) ; et **E2[k]**, la part des tirages où
  `V[k] < ln 0,9` ;
- `V[k]` est calculée pour toute formation reliée à au moins une famille, y compris une formation « sans sortie » (prépa, PASS,
  L.AS) : ce sont les métiers de sa fiche ;
- une formation sans lien n'a pas de perspective ; leur nombre et la part de leurs sortants sont publiés par type.

**Contrôles repris** : la part des tirages où le rayon spectral est sous 1, avec les lois estimées de `ρ_C` (version 27,
section 9) ; et le contrôle LIFT de la version 27 (section 5), publié sans modifier aucun tirage.

**Ce que E2 dit et ne dit pas.** E2[r] et E2[k] sont des parts de tirages du modèle, sous les lois écrites ici. Ce ne sont ni une
probabilité pour une personne, ni une chance d'emploi : la page écrit qu'elles ne disent rien du parcours d'un élève.

## 6. Les sensibilités (versions 27 et 28)

Chacune reprend les **2 000 premiers tirages de la référence** (les mêmes nombres, tirés avec `n` = 10 000), ne change que le
paramètre étudié, et est publiée à côté, jamais retenue à la place de la référence :

- `t_m` fixé à 2026 (adoption rapide) ;
- concentration de `π̃` à 2, puis à 20 (mêmes générateurs, autre concentration) ;
- `σ` = 0,1, 0,2 et 0,3. La classe `cl` d'une formation Parcoursup est celle du classement B de `porte-v50.json`, jointe par le
  code de la formation : `cl` = classe − 3, de −2 (« Très exposée ») à +2 (« Très robuste ») ; la moyenne des deux pour « Entre X et
  Y » ; 0 pour une formation sans classe et pour les masters.

## 7. Les indices de Sobol par groupe (cahier des charges, section 3.7)

- 2 048 points de base, deux matrices indépendantes A et B : générateurs de clés `(7, g)` et `(8, g)` sous la graine 2027 pour les
  nombres des familles, `(7, g, bloc, paquet)` et `(8, g, bloc, paquet)` pour ceux des formations (paquets de 512 points), `g` le
  rang du groupe. Soit 2 048 × (6 + 2) = 16 384 évaluations.
- Indices de premier ordre (estimateur de Saltelli, 2010) et totaux (estimateur de Jansen), pour les six groupes de la version 29
  (démographie vide : indice nul).
- Sorties : pour chaque famille, `Σ(2031..2035) Δln L` ; pour chaque formation, `V[k]`. Une sortie dont la variance est nulle a des
  indices « non définis ». Le cahier des charges demande aussi les indices de l'événement E2 : ils ne sont pas calculés ici (un
  indicateur 0 ou 1 rare donne des indices instables), et la page le dit.
- Chaque famille et chaque formation publient les trois groupes qui portent le plus de variance (indice total).
- Une formation est dite **dépendante de la méthode** quand l'indice total du groupe structure dépasse celui de chacun des autres
  groupes dans au moins 90 % de 200 rééchantillonnages bootstrap des 2 048 points (générateur de clé `(9,)`). Dans ce modèle, le
  groupe structure ne porte que la répartition `π̃` des sortants ; la page le dit.
- Le rang et la probabilité de dépasser une frontière de classe attendent le classement de la version 2 : ils ne sont pas calculés.

## 8. Ce qui est publié, et où

- Sur la **page de méthode seulement** : les familles (centiles, E2, tension, trois groupes de Sobol), le résumé des formations
  (répartition de E2[k] et de la variation médiane, formations sans lien, formations dépendantes de la méthode), les sensibilités,
  les contrôles de la section 5, l'indice de confiance d'ensemble de la version 50 **et la répartition des formations entre ses
  trois niveaux**, avec la mention « mesuré sur des données déjà vues ».
- Rien ne change sur les pages des élèves. Si le propriétaire décide plus tard, sur une maquette, de montrer la perspective, la
  décision vaut pour toutes les formations qui en ont une, jamais formation par formation.
- Les fichiers : `docs/robustesse/demande-offre-projection.json` (familles et résumés) et
  `docs/robustesse/demande-offre-projection-formations.json` (par formation). Le second n'est pas servi par le site : la fonction
  déployée pèse environ 214 Mo, mesurés le 15 décembre 2026 par le contrôle automatique TP7 du dépôt, sur une limite de 225 Mo. La
  page publie son empreinte et son résumé.

## 9. Le calcul

Fait une fois par un script qui, avant de tirer :

1. vérifie l'empreinte de l'entrepôt, de `porte-v50.json`, de `demande-offre-resultat.json` et de `pont-v47.json`, et que la porte
   est franchie ;
2. refait les contrôles préalables de la version 29 (section 5) avec les valeurs de la version 39 (pont de la version 28) et doit
   retrouver exactement ceux publiés, sinon il s'arrête sans rien écrire ;
3. refait les mêmes contrôles avec les valeurs recalculées sur le pont de la version 47. S'ils échouent, aucune projection n'est
   écrite, et la page le dit ;
4. vérifie que le résumé des formations est celui de la version 39.

Il écrit les deux fichiers de la section 8, avec l'empreinte de ce document. Leurs empreintes sont publiées dans leur propre commit.

## 10. Ce qui peut encore abaisser la confiance (version 50, section 5)

Restent prévus : le jugement confirmatoire du stock (versions 46 et 47, première année Dares après 2024), le T3 sur des données
d'insertion après 2024, les autres contrôles de la version 50, et le test T2 du module 3.2. Un contrôle raté abaisse d'un niveau
l'indice de confiance de la projection, **jamais sous « faible »**, ou remet en ombre un élément qui n'a pas d'indice ; la page
le dit. Une série publique du taux d'adoption de l'IA,
ou la publication de T2, changerait des lois : ce serait une nouvelle version, jamais une modification de celle-ci.

## 11. Nombres gelés repris des versions 0 à 50

- **Simulations conjointes :** 10 000 tirages (version 8), graine 2027.
- **Test de stabilité T3 :** 5 000 perturbations ; graine 2028 pour le T3 du jour, 2029 pour le T3 de contrôle (version 50).
- **E2 :** seuil `ln 0,9` sur 2031-2035 ; centiles 5, 25, 50, 75 et 95.
- **Stock :** poids égaux 0,5 et 0,5 en logarithme (version 46).
- **π :** loi de Dirichlet de concentration 5 (sensibilité 2 à 20).
- **Indice de confiance :** ceux de la version 50, inchangés.
- **Effet minimal détectable :** au-delà d'un gain de 15 %, non concluant (versions 0 et 3).
- **Placebos :** marge d'équivalence 0,12 point de logarithme.
- **Tendances préalables :** bornes de Rambachan et Roth avec M̄ = 1.
- **Critères de retrait :** ceux de la section 5 de la version 0.

## 12. Ce que ce document n'autorise pas

Il ne change rien à ce que lisent les élèves. Il n'autorise pas à refaire la projection, à changer une loi, un poids, un seuil, une
graine ou une règle d'entrée au vu du résultat, ni à retenir une sensibilité à la place de la référence. Un lien nouveau entre
formations et métiers (écoles, DCG, diplômes paramédicaux, masters sans lien) passera par une version à part, qui dira si la
projection est refaite.
