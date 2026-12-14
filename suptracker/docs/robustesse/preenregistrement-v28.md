# Robustesse 2035 — pré-enregistrement, version 28 : les passages entre nomenclatures et les sources des modules 3.3 et 3.4

Déposé le 14 décembre 2026 dans le dépôt public de SupCompass. L'empreinte SHA-256 de ce fichier est publiée sur la page
« Comment on calcule la robustesse 2035 » (`/robustesse`), à côté de celles des versions 0 à 27.

Cette version **s'ajoute** aux versions 0 à 27. La version 27 a fixé les sept points ouverts des modules 3.3 (demande) et 3.4
(offre). La vérification des données faite le 14 décembre 2026, avant tout calcul, a montré qu'il restait à fixer l'unité de
famille, les passages entre nomenclatures, deux sources manquantes et la définition exacte de deux contrôles. Le propriétaire a
validé ces choix le 14 décembre 2026 et déposé le même jour deux documents qui répondent à une partie des manques (section 7). Elle
est déposée **avant** tout calcul qu'elle décrit.

Tout reste en ombre : les deux modules appartiennent à la version 2 (perspective 2035), dont la porte est fermée (version 26). Rien
de ce que lit un élève ne change.

## 0. Journal des écarts

| Élément | Avant ou après lecture | Date | Ce qui avait été vu |
| --- | --- | --- | --- |
| 81 familles, pas 87 (section 1) | avant | 14 décembre 2026 | « Les métiers en 2030 » publie 81 lignes de familles, certaines regroupant plusieurs codes (colonne des membres) ; le tableau R (version 27, section 8) a les mêmes 81 |
| Niveau de tension par famille non calculé (section 3) | avant | 14 décembre 2026 | le classeur et la publication de la Dares sur 2025 ne donnent un niveau que pour 60 métiers détaillés (les trente plus tendus, les trente plus gros employeurs) ; les autres sont « en ligne », non déposés ; la série par grand domaine de 2011 à 2025 est complète |
| Part qui va au bout lue dans la compilation du propriétaire (section 6) | avant | 14 décembre 2026 | en-têtes, catégories et valeurs du fichier `audit_superieur_hors_licence_but_2022_2025.csv` et du PDF « Réussite et Insertion du Supérieur » ; aucune estimation |
| Master : taux national publié, pas 1 (section 6) | avant | 14 décembre 2026 | le brief met 1 « faute de source » ; la compilation donne la diplomation sur cohorte des primo-entrants en M1 (SIES) |
| Reconstitution du stock avec les débutants publiés, pas les sortants calculés (section 8) | avant | 14 décembre 2026 | l'entrepôt n'a les candidats Parcoursup que depuis 2022 : aucun sortant calculé n'existe pour 2015 à 2024 |
| Rayon spectral limité aux modules 3.3 et 3.4 (section 9) | avant | 14 décembre 2026 | le module 3.6 de la version 16 n'a pas de terme de tension : la boucle par l'insertion n'est pas fermée |

Aucun calcul décrit ici n'a été lancé avant le dépôt de ce document. Seuls ont été lus les en-têtes, les colonnes, les effectifs de
lignes et les valeurs publiées des fichiers cités ; aucune estimation, aucun ajustement.

## 1. L'unité de famille

`r` parcourt les **81 familles** de « Les métiers en 2030 » (Dares, France Stratégie), codes de la nomenclature FAP-2009 regroupée,
telles que l'entrepôt les lit (`core.m2030_famille`). Une famille regroupée porte la liste de ses codes (colonne des membres). Un
code FAP-2009 à cinq caractères appartient à la famille dont un membre est son préfixe de trois caractères ; un code sans famille
est listé et écarté, jamais rattaché au plus proche.

## 2. L'emploi par famille (passage de la nomenclature 2021)

La série d'emploi de la Dares (« Dynamique de l'emploi », 2004 à 2024) est en FAP-2021 (86 familles). Elle est répartie sur les
81 familles par la matrice de passage officielle de la Dares (`FAP2009_FAP86`), pondérée par les poids des sous-codes FAP-2009
tirés de l'emploi 2014-2015 (version 5, section 2.2 ; mêmes poids que les tests T1) :

- `W[j, s] = p(s → j) × x_s` pour la famille 2021 `j` et le sous-code 2009 `s` ;
- la part de `j` qui revient à la famille `r` vaut `Σ_{s ∈ r} W[j, s] / Σ_s W[j, s]` ;
- `emploi[r, t] = Σ_j part[j, r] × Y[j, t]`. Le total national est conservé ; un écart supérieur à 0,1 % arrête le calcul.

Le stock `N` de la version 27 (section 8, journal) est cet emploi.

## 3. La tension

- **Niveau.** La Dares ne publie dans les fichiers déposés le niveau de tension 2025 que pour 60 métiers détaillés. Aucun niveau par
  famille n'est calculé ni estimé. La chaîne publie la **variation** de la tension depuis 2025,
  `ten[r, t] − ten[r, 2025] = h × Σ(τ = 2026..t) (Δln L[r, τ] − Δln N[r, τ])`, et la page dit que le niveau attend le fichier
  complet de la Dares (« données complètes en ligne »). Quand il sera déposé, le niveau d'une famille sera la moyenne des métiers
  détaillés qui la composent (passage `FAP2009_FAP228`), pondérée par leur emploi publié, sans autre version.
- **Calibrage de h** (version 27, section 1). Les 21 grands domaines du graphique 2 de la Dares (la ligne « Industrie », un
  agrégat, est écartée) sont rapprochés des domaines de la série d'emploi (codes d'une lettre) par leur libellé, à la casse, aux
  accents et à la ponctuation près. Un domaine sans correspondance exacte est listé et écarté.

## 4. L'exposition latente `a` et son erreur `u` par famille

- **Chaîne.** Famille → codes ROME de la famille (table officielle ROME → FAP-2009, `core.nomen_rome_fap2009`) → groupes de base
  ISCO-08 de chaque code ROME (table officielle ROME → ISCO, `core.nomen_rome_isco`) → exposition `e` du modèle commun du module 3.1
  (`facteur-resultat.json`, version 7).
- **Poids.** Chaque code ROME de la famille compte autant ; dans un code ROME, chaque groupe ISCO distinct compte autant ; un groupe
  sans exposition publiée est retiré et les poids restants sont renormalisés.
- `a[r]` = la moyenne pondérée des `e` ; `se[r]` = la moyenne pondérée des écarts-types des groupes, lus de leur intervalle à 80 %
  (`(haut − bas) / (2 × 1,2816)`), ce qui suppose les erreurs des groupes parfaitement liées (choix prudent).
- `u[r]` suit une loi normale centrée d'écart-type `se[r]`, tirée à chaque tirage (groupe « Mesure »).
- Une famille sans aucun groupe exposé prend la moyenne de `a` sur les familles, pondérée par l'emploi 2019, et l'écart-type de `a`
  entre familles ; elle est listée sur la page.

## 5. La répartition π des sortants entre familles

- **Chaîne.** Formation Parcoursup → fiche formation Onisep (`core.onisep_link`, la dernière campagne) ; master MonMaster → fiche
  Onisep (`core.master_onisep`, sprint 16) → métiers de la fiche (`core.onisep_formation_metier`) → codes ROME du métier
  (`core.onisep_metier_rome`) → codes FAP-2009 (`core.nomen_rome_fap2009`) → famille (section 1).
- **Poids.** Chaque métier compte autant ; dans un métier, chaque code ROME ; dans un code ROME, chaque code FAP-2009. `π[k → ·]`
  est le vecteur de ces parts, de somme 1, centre de la loi de Dirichlet de concentration 5 (version 27, section 8).
- Une formation sans lien n'attribue ses sortants à aucune famille. La part des sortants sans lien est publiée par type de diplôme.

## 6. Les sortants `G_sort`

`G_sort[k, t + τ_k] = min(K[k], p[k] × C[k, t]) × q_dipl[k] × (1 − q_pours[k])`.

- **K** : la capacité publiée de la dernière campagne (`capa_fin` ; masters : capacité MonMaster).
- **C** : les vœux confirmés en phase principale (`nb_voe_pp`) ; masters : candidats MonMaster des deux phases (version 27).
- **p** : `acc_tot / nb_voe_pp` moyenné sur les campagnes où les deux sont publiés ; masters : acceptés / candidats MonMaster.
- **τ** : la table de la version 27, section 7. Les formations « sans sortie » n'ont pas de `G_sort`.
- **q_dipl, la part qui va au bout** — compilation déposée par le propriétaire le 14 décembre 2026, chaque valeur avec sa source
  primaire citée :

| Type | q_dipl | Source citée dans la compilation |
| --- | --- | --- |
| Licence publique | la réussite en 3 ou 4 ans de la licence (`core.licence_success`, cohorte 2020), sinon la nationale du même calcul | SIES, parcours et réussite en licence |
| BUT | la réussite nationale en 3 ans (`core.but_success`, cohorte 2021, somme des réussites sur somme des inscrits) | SIES |
| BTS, BTSA, DTS | 0,586 | SIES, diplomation sur cohorte, primo-entrants STS 2022 (session 2025) |
| Master | 0,780 | SIES, diplomation en 2 ou 3 ans, primo-entrants M1 2022 (session 2025) |
| IFSI (diplôme d'État d'infirmier) | 0,760 | DREES, diplômés 2022 / entrants 2019 |
| Formations sociales (EFTS) | 0,89 | DREES, taux de réussite aux examens 2023 ; un taux d'examen surestime la part qui va au bout, la page le dit |
| DCG | 0,43 | SIEC, réussite des candidats diplômables, session 2025 ; même réserve |
| Autres (écoles d'ingénieurs et de commerce, DN MADE, DEUST, BPJEPS, titres RNCP, écoles spécialisées) | 1 | « aucun taux national » selon la compilation ; les sortants sont alors surestimés, la page le dit |

- **q_pours, la part de poursuivants** : la part publiée de la formation dans InserSup (poursuivants / (sortants + poursuivants),
  première horizon publiée de la dernière promotion) ; BUT : la poursuite d'études publiée (`core.but_success`) ; sinon la part
  nationale de son type dans InserSup ; sinon 0, et la page le dit.

## 7. Les sources déposées le 14 décembre 2026

- `audit_superieur_hors_licence_but_2022_2025.csv` et « Réussite et Insertion du Supérieur.pdf » : compilation des taux nationaux
  publiés par le SIES, la DEPP, la DREES et le SIEC, faite et déposée par le propriétaire. Les chiffres sont repris tels quels, avec
  la source primaire que la compilation cite ; ils ne sont pas revérifiés ici (les sites de ces producteurs sont bloqués depuis
  l'environnement de calcul), et la page le dit.
- « Dares Résultats — Les tensions sur le marché du travail en 2025 » (4 pages) et sa note méthodologique (mise à jour 2026) :
  documentation du niveau de tension ; aucun chiffre par famille n'en est tiré au-delà des 60 métiers des tableaux.

## 8. La reconstitution du stock (critère du module 3.4)

Les sortants calculés n'existent pas avant les entrants 2022. Le critère de la version 27 (section 10) est appliqué avec le **flux
d'entrée publié** par « Les métiers en 2030 » à la place de `Σ π G_sort` :

`N[r, t + 1] = N[r, t] × (1 − d[r]) + débutants[r] / 11`, de `N[r, 2015]` = l'emploi Dares de 2015 (section 2) à 2024, `η` à sa
moyenne nulle. Le critère ne change pas : à 10 % près de l'emploi Dares observé pour au moins 80 % des familles, chaque année.

## 9. Le rayon spectral

Le système linéarisé des modules 3.3 et 3.4 a pour état, par tirage, le logarithme des candidats de chaque formation (pente `ρ_C`
de son type) et le stock de chaque famille (pente `1 − d[r]`) ; les sortants vont des candidats vers le stock sans retour. Son rayon
spectral vaut donc `max(max ρ_C, max_r(1 − d[r]))`. La boucle qui reviendrait des familles vers les candidats passe par l'insertion
(module 3.6) : le module 3.6 de la version 16 n'a pas de terme de tension, la boucle n'est pas fermée, et la page le dit. Elle sera
ajoutée au rayon quand le module 3.6 en aura un, par une nouvelle version.

## 10. Nombres gelés repris des versions 0 à 27

- **Test de stabilité T3 :** 5 000 tirages, graine 2027 (graine 2028 pour le T3 confirmatoire des versions 6 et 26).
- **Simulations conjointes :** 10 000 tirages (version 8), graine 2027, un générateur par groupe de paramètres (version 27).
- **Effet minimal détectable :** au-delà d'un gain de 15 %, non concluant (versions 0 et 3).
- **Version 16 :** λ = 0,67 ; poids 0,60 et 0,40 ; une classe seule à partir de 70 %.
- **Version 26 :** la porte vers la version 2 ne s'ouvre que par le T3 confirmatoire (A, sinon B, sinon fermée).
- **Version 27 :** les sept points des modules 3.3 et 3.4 et leurs contrôles, inchangés sauf ce que ce document dit.
- **Placebos :** marge d'équivalence 0,12 point de logarithme.
- **Tendances préalables :** bornes de Rambachan et Roth avec M̄ = 1.
- **Critères de retrait :** ceux de la section 5 de la version 0.

## 11. Ce que ce document n'autorise pas

Il ne change rien à ce que voient les élèves, n'ouvre pas la porte de la version 2 et ne calcule aucune projection 2035 tant
qu'elle est fermée. Il n'autorise pas à changer une loi, une table ou un passage au vu d'un résultat : un changement est une
nouvelle version.
