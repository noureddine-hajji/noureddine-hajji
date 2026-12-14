# Robustesse 2035 — pré-enregistrement, version 29 : les précisions de calcul des modules 3.3 et 3.4

Déposé le 14 décembre 2026 dans le dépôt public de SupCompass. L'empreinte SHA-256 de ce fichier est publiée sur la page
« Comment on calcule la robustesse 2035 » (`/robustesse`), à côté de celles des versions 0 à 28.

Cette version **s'ajoute** aux versions 0 à 28. Comme la version 17 pour la chaîne de la version 16, elle fixe les détails que les
versions 27 et 28 laissent ouverts et qu'il a fallu trancher en écrivant le code, **avant** le premier calcul réel. Le propriétaire
a demandé le 14 décembre 2026 de figer la version 28 et de coder les modules.

Tout reste en ombre : la porte de la version 2 est fermée (version 26). Rien de ce que lit un élève ne change.

## 0. Journal des écarts

| Élément | Avant ou après lecture | Date | Ce qui avait été vu |
| --- | --- | --- | --- |
| Part de poursuivants des BTS lue dans InserJeunes (section 3), au lieu de 0 | avant | 14 décembre 2026 | la colonne « taux de poursuite d'études » des lignes BTS d'InserJeunes (cumul 2023-2024) ; la version 28 ne citait qu'InserSup pour la part propre |
| h calculé pendant l'écriture du code | après lecture de h seul | 14 décembre 2026 | ĥ = 0,944, erreur type 0,702, 273 couples domaine × année, 21 domaines sur 21 rapprochés ; la règle de h était entièrement fixée par les versions 27 et 28, ce document n'y touche pas |
| Pont de l'emploi : deux codes sans famille | avant | 14 décembre 2026 | K0Z et X0Z (FAP-2009) n'ont pas de ligne dans « Les métiers en 2030 » ; ils pèsent 0,37 % de l'emploi en moyenne ; le total national est conservé à 0,1 % près |

Aucun autre nombre du modèle n'a été calculé avant ce dépôt : ni ρ_C, ni υ, ni η, ni σ_g, ni tirage, ni contrôle préalable.

## 1. Le temps et les niveaux de départ

- L'année de base est **2024**, la dernière de la série d'emploi de la Dares. `L[r, 2024] = N[r, 2024]` = l'emploi de la famille
  (version 28, section 2). Les années projetées vont de 2025 à 2035.
- `Δln L[r, t]` est tiré pour t = 2025 à 2035 ; `ΔA[2025] = 0` (version 27, section 5) ; `z` et `n` s'appliquent dès 2025.
- `Λ̄` est pondéré par l'emploi de 2024.
- `N[r, t + 1] = N[r, t] × (1 − d[r]) + Σ_k π[k → r] × G_sort[k, t] + η[r, t] × N[r, t]` pour t = 2024 à 2034 : `η` est une
  variation relative, sur la même échelle que la variation du logarithme de l'emploi qui la calibre (version 27, section 2).
- `ten[r, t] − ten[r, 2025]` somme `Δln L − Δln N` de 2026 à t (version 28, section 3).

## 2. Les candidats et les sortants

- **Candidats observés.** Pour une année d'entrée déjà publiée, `C` est la valeur publiée ; pour une année antérieure à la
  première publiée, la première valeur publiée de la formation ; pour une année postérieure, la valeur projetée.
- **Projection.** `ln C[k, s] = (1 − ρ_C) × m_k + ρ_C × ln C[k, s − 1] + υ[k, s]` à partir de la dernière année publiée (2025 pour
  Parcoursup, 2026 pour MonMaster). Les termes `ψ1 × ins` et `ψ2 × ln sal` entrent en écart à leur moyenne sur la période où `m_k`
  est mesuré ; l'entrepôt ne garde qu'une promotion publiée par formation (la cellule du socle), cet écart est donc nul : les deux
  termes sont **inertes** dans cette version, et la page le dit. `ψ3 × σ × cl` est nul (σ = 0).
- **Capacité des masters.** MonMaster ne publie pas de capacité : `K = +∞` pour un master, et la page le dit.
- **p** des masters : acceptés / candidats, moyennés sur les sessions publiées.
- **Ensemble estimé de ρ_C** : formations présentes dans les quatre campagnes avec au moins 20 vœux ; la régression a une
  constante (effet commun de l'année) dans les deux étapes ; le F de première étape est le carré du t de l'instrument.
- **Types de ρ_C** : les onze filières Parcoursup (`fili`), la liste du socle. L'estimation commune retire la moyenne de chaque
  filière dans les deux étapes (effet du type). Le bootstrap tire les formations avec remise à l'intérieur de chaque filière ; ses
  générateurs ont la clé `(6, i)` sous la graine 2027 (`i` = rang de la filière dans l'ordre alphabétique, le dernier rang pour
  l'estimation commune), après les six groupes de la section 4.
- **Loi de l'estimation commune** (type faible, masters) : normale tronquée centrée sur elle, écart-type `2 × max(2 × se ; 0,05)`.
- **υ** : les résidus prennent pour ρ_C la moyenne de la loi de son type (le milieu de [0 ; 0,99] si la loi est uniforme).
- **m_k** : la moyenne de `ln C` sur les campagnes publiées de la formation ; son erreur type, l'écart-type intra-formation divisé
  par la racine du nombre de campagnes (0 avec une seule campagne).
- **υ** est indépendant par formation et par année.

## 3. Les durées et les parts

- **Type de diplôme** = la filière Parcoursup (`fili`), « master » pour MonMaster. La filière « Autre formation » est classée par
  son libellé (liste fermée, la première règle qui s'applique) :

| Libellé (début ou contenu) | Type | τ | q_dipl (version 28) |
| --- | --- | --- | --- |
| « Année préparatoire », « Classe préparatoire », « Cycle pluridisciplinaire », « Préparation aux concours », « mise à niveau » | préparatoire | sans sortie | — |
| « Diplôme de Comptabilité et de Gestion » | DCG | 3 | 0,43 |
| « Licence professionnelle » | licence professionnelle | 1 | 1 |
| « DTS » | DTS | 2 | 0,586 |
| « Spécialité », « Animation », « BPJEPS », « Certificat de spécialisation » | BPJEPS, CS | 1 | 1 |
| « FCIL » | FCIL | 1 | 1 |
| « Sciences Po », « Instituts d'études politiques », « Architecture », « écoles supérieure d'art » | école | 5 | 1 |
| « D.E », « Certificat de capacité d'Orthoptiste » | DE paramédical | 3 | 1 |
| « Certificat de capacité d'Orthophoniste » | orthophonie | 5 | 1 |
| un « Bac + N » écrit dans le libellé | autre | N | 1 |
| tout le reste | autre (durée non publiée) | 3 | 1 |

- **Filières** : BTS 2 ; BUT 3 ; Licence 3 ; Licence_Las, PASS, CPGE sans sortie ; Ecole d'Ingénieur et Ecole de Commerce 5 ;
  IFSI et EFTS 3 ; master 2 (version 27, section 7).
- **q_pours d'un BTS** (écart au journal) : le taux de poursuite d'études publié par InserJeunes pour la ligne BTS rattachée à la
  formation (même lien et même règle « une seule ligne » que le socle) ; sinon la moyenne des lignes BTS publiées de la même voie
  (lycée ou apprentissage) ; sinon 0.
- **q_pours InserSup** : `c / (n + c)` de la cellule du socle (poursuivants `c`, sortants `n`, à l'horizon et la promotion de la
  cellule) ; part nationale de son type = la même part sur toutes les lignes InserSup du type de la dernière promotion (à 6 mois,
  lignes `diplome = all`, ensemble des genres, nationalités et régimes, diplômés). Les types InserSup sont lus par leur libellé
  exact : licence « Licence générale », BUT « Bachelor universitaire de technologie », licence professionnelle « Licence
  professionnelle », master « Master LMD » et « Master MEEF », école d'ingénieurs « Diplôme d'ingénieurs », école de commerce
  « Diplôme visé niveau bac + 5 grade master ».
- **q_pours d'un BUT** (version 28, section 6) : la poursuite d'études publiée de son établissement (`core.but_success`, ligne
  « poursuite », lien `core.but_success_link` de la dernière campagne), sinon la ligne nationale publiée, sinon 0.
- **Taux nationaux de réussite** (licence et BUT) : la ligne nationale publiée (`__national__`, « toutes » disciplines pour la
  licence), jamais une somme sur des lignes qui la contiennent.

## 4. Les tirages

- Un générateur par groupe (`numpy` PCG64, graine 2027, `SeedSequence(2027).spawn(6)` dans l'ordre technologie, macroéconomie et
  chocs, démographie, comportement, mesure, structure). Les nombres propres à une formation (`m_k`, `υ`, Dirichlet de `π`) viennent
  d'un générateur dérivé de celui de son groupe par (bloc de 500 formations, paquet de 500 tirages) : la même formation reçoit les
  mêmes nombres quel que soit l'ordre du calcul.
- **Groupes.** Technologie : `λ_IA`, `ρ`, `D`, `t_m`. Macroéconomie et chocs : `s_bc`, `s_cr`, l'erreur de `g`, `n`, `η`.
  Démographie : vide (`d` est pris tel que publié). Comportement : `ρ_C`, `m_k`, `υ`, `ψ`, `h`. Mesure : `u`. Structure : `π`.
- Une loi normale tronquée ou positive est tirée par rejet.
- **Ordre des tirages**, chacun dans le générateur de son groupe : technologie `λ_IA`, `ρ`, `D`, `t_m` ; macroéconomie `s_bc`,
  `s_cr`, l'erreur de `g` (tirage, famille, année), `n`, `η` ; comportement `ρ_C` (un par type, types dans l'ordre alphabétique),
  `h` ; mesure `u` (tirage, famille).

## 4 bis. Les calibrages sur des séries passées

- **η** : les variations annuelles du logarithme de l'emploi de chaque famille de 2016 à 2024 (neuf par famille, dans la fenêtre
  2015-2024), chacune diminuée de la moyenne de sa famille ; écart-type de l'ensemble (diviseur n − 1).
- **σ_g** : les familles détaillées de « Les métiers en 2020 » sont regroupées sur les 81 familles par la règle des membres
  (version 28, section 1), en sommant l'emploi 2020 et l'emploi 2010 (`emploi 2020 − créations 2010-2020`) ; croissance prévue
  `ln(somme 2020 / somme 2010) / 10` ; croissance observée `ln(N[2020] / N[2012]) / 8` avec l'emploi de la section 2 de la
  version 28 ; `σ_g` = l'écart-type (diviseur n − 1) des écarts sur les familles qui ont les deux.

## 5. Les contrôles préalables (version 27, section 10)

- « Avant toute estimation » : les lois qui ne dépendent pas d'une estimation sur les données du modèle gardent leur forme ; `ρ_C`
  prend sa loi sans estimation (uniforme sur [0 ; 0,99]) et `h` sa demi-normale d'échelle 1 ; `σ_g` et l'écart-type de `η`, des
  calibrages sur des séries passées, sont pris tels que calculés.
- **Emploi.** La variation sur cinq ans est `exp(Σ Δln L) − 1` sur 2026-2030 et sur 2031-2035 ; le contrôle passe quand au moins
  95 % des couples (tirage, famille) sont entre −35 % et +35 % **pour chacune** des deux fenêtres.
- **Choc d'IA.** `exp(Σ(t = 2026..2035) choc[r, t]) − 1`, où `choc = ((Λ − Λ̄) + (1 − ρ) Λ̄) × ΔA` ; au moins 95 % des couples
  (tirage, famille) entre −15 % et +15 %.
- **Rayon spectral** (version 28, section 9) : `max(max des ρ_C tirés, max_r(1 − d[r]))`, inférieur à 1 dans au moins 90 % des
  tirages.

## 6. Les critères d'acceptation

- **Espérance de Λ − Λ̄.** `λ_IA` est centré et indépendant du reste : l'espérance de `Λ[r] − Λ̄` est exactement nulle pour chaque
  famille, ce qui satisfait le critère de 0,001. La moyenne des 10 000 tirages des contrôles préalables (section 5) est publiée à
  côté, avec son erreur de Monte-Carlo ; elle doit rester, pour chaque famille, à moins de trois erreurs de zéro, sinon le code est
  faux et le calcul s'arrête.
- **T1 pas raté** : aucun des verdicts publiés (`t1p-resultat.json`, `t1o-2012-resultat.json`, `t1r-b-resultat.json`) ne vaut
  « raté » ; ils ne sont jamais refaits.
- **Double compte** : test sans données (version 27, section 10) et contrôle sur les données : une formation sans sortie a des
  sortants nuls ; une formation qui a une sortie a une part de poursuivants dans [0 ; 1[, appliquée à ses sortants.
- **Formations sans lien** (version 28, section 5) : sans fiche Onisep reliée, une formation n'attribue ses sortants à aucune
  famille ; le nombre de formations et la part des sortants sans lien sont publiés par type, calculés avec la dernière campagne.

## 7. Ce qui est calculé tant que la porte est fermée, et les sorties

La version 27 (section 13) interdit toute projection 2035 tant que la porte de la version 2 est fermée (`porte.franchie` du fichier
`v16-classes.json`). Le calcul se fait donc en deux temps :

- **Maintenant** : les calibrages et estimations (h, ρ_C, m_k, υ, η, σ_g, `a`, `se`, π, les parts et les durées), les trois
  contrôles préalables (tirages des seules lois a priori, section 5), les critères qui ne projettent rien (espérance de Λ − Λ̄,
  verdicts T1, double compte, rayon spectral, reconstitution du stock de 2015 à 2024). Ils vont dans
  `docs/robustesse/demande-offre-resultat.json`, écrit une fois par `scripts/demande_offre_calcul.py` avec son empreinte dans son
  propre commit.
- **À l'ouverture de la porte seulement** : les 10 000 tirages conjoints avec les lois estimées, et par famille et par année les
  centiles 5, 25, 50, 75 et 95 de l'emploi, du choc d'IA cumulé, du stock et de la variation de tension, `E2[r]`, et par formation
  les mêmes centiles de `G_sort` (`demande-offre-projection.json`). Le script refuse de les calculer tant que la porte est fermée.
- Si un contrôle préalable échoue, aucune estimation n'est publiée comme utilisable, et la page le dit (version 27, section 10).

## 8. Nombres gelés repris des versions 0 à 28

- **Test de stabilité T3 :** 5 000 tirages, graine 2027 (graine 2028 pour le T3 confirmatoire des versions 6 et 26).
- **Simulations conjointes :** 10 000 tirages (version 8), graine 2027.
- **Effet minimal détectable :** au-delà d'un gain de 15 %, non concluant (versions 0 et 3).
- **Version 16 :** λ = 0,67 ; poids 0,60 et 0,40 ; une classe seule à partir de 70 %.
- **Version 26 :** la porte vers la version 2 ne s'ouvre que par le T3 confirmatoire (A, sinon B, sinon fermée).
- **Versions 27 et 28 :** inchangées sauf ce que ce document dit.
- **Placebos :** marge d'équivalence 0,12 point de logarithme.
- **Tendances préalables :** bornes de Rambachan et Roth avec M̄ = 1.
- **Critères de retrait :** ceux de la section 5 de la version 0.

## 9. Ce que ce document n'autorise pas

Il ne change rien à ce que voient les élèves, n'ouvre pas la porte de la version 2 et ne calcule aucune projection 2035 tant
qu'elle est fermée. Un changement après le premier calcul réel est une nouvelle version, jamais une modification de celle-ci.
