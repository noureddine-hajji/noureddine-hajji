# Robustesse 2035 — pré-enregistrement, version 11 : le socle et le rapport de couverture

Déposé le 10 décembre 2026 dans le dépôt public de SupCompass. L'empreinte SHA-256 de ce fichier est publiée sur la page
« Comment on calcule la robustesse 2035 » (`/robustesse`), à côté de celles des versions 0 à 10.

Cette version **s'ajoute** aux versions 0 à 10. Elle ne change aucune règle de la version 0 ni des suivantes. Elle ouvre le
travail sur la révision 109 du cahier des charges (10 décembre 2026), dont le corps se limite aux données ouvertes. Elle en
construit la première étape (section 6 du cahier) : le **socle** du module 3.0 et le **rapport de couverture** de la section 2.2.

Tout reste en ombre. Rien de ce que lit un élève ne change. Les résultats sont rangés à côté de l'entrepôt et seule la page de
méthode les lit.

## 0. Ce qui a été vu avant ce dépôt

- **InserSup** (jeu « 2026_S1 ») : le nombre de lignes par type de diplôme et par promotion, et, parmi elles, le nombre de lignes
  d'établissement qui publient un taux à 30, 18 et 12 mois. Les promotions 2019 à 2023 publient le taux à 30 mois ; la promotion
  2024 ne le publie pas encore. Le salaire à 30 mois n'est publié que pour les promotions 2019 à 2021. La licence générale n'est
  publiée que pour l'université entière (« Toute licence générale »). Le BUT n'a que la promotion 2024, à 12 et 18 mois.
- **InserJeunes** (BTS) : aucune des 12 312 lignes ne publie le taux d'emploi à 24 mois ; 3 132 publient celui à 12 mois.
- **Admis de la campagne 2025** par filière : leur somme seulement (CPGE : 42 086 admis).
- **LIFT** (livraison du 24 novembre 2026) : les en-têtes de `fap.csv` (208 familles FAP-2009 détaillées), `professions.csv`,
  `rome_professions.csv` et `embauches_professions.csv`.
- **Aucun** rattachement d'une formation à une ligne n'a été compté. **Aucune** couverture, **aucun** contrôle national et
  **aucune** table de passage n'ont été calculés avant ce dépôt.

## 1. Unités et périmètre

- **Formation :** une formation de la dernière campagne publiée par le SIES (2025 aujourd'hui, `config.YEARS`). Son poids est
  son nombre d'admis (`acc_tot`) de cette campagne.
- **Périmètre du dénominateur :** toutes ces formations sauf les CPGE (filière « CPGE »), comme le demande la section 2.2.
- **Cellule :** une ligne (établissement × diplôme) d'InserSup ou d'InserJeunes, dans le dernier jeu publié au moment de la
  construction. Le jeu lu est daté sur la page (InserSup : `date_jeu` ; InserJeunes : `annee`).
- **Famille :** une des 87 familles professionnelles regroupées de la Dares (FAP-2009), c'est-à-dire les trois premiers caractères
  d'un code FAP-2009.

## 2. E1 d'une cellule

### 2.1 InserSup

- **Formule :** à l'horizon h, en pourcentage des sortants,
  E1(h) = t_sal(h) × p(h) / 100 + t_ns(h), avec :
  - t_sal = `tx_sortants_en_emploi_sal_fr` (emploi salarié en France) ;
  - p = `tx_sortants_en_emploi_stable` (part des emplois stables parmi ces salariés) ;
  - t_ns = `tx_sortants_en_emploi_non_sal` (emploi non salarié).

  Les trois doivent être publiés ; une valeur « nd » ou absente = pas d'E1 à cet horizon.
- **Horizon :** 30 mois si une promotion de la cellule le publie ; sinon le plus long de 24, 18 et 12 mois. Jamais 6 mois. Un
  horizon de moins de 30 mois est signalé (`horizon_court`).
- **Promotion :** parmi celles qui publient E1 à l'horizon retenu, la plus récente promotion simple. Une promotion cumulée
  (« 2021&2022 ») n'est prise que si aucune promotion simple ne publie ; elle est signalée (`promotions_cumulees`). Plusieurs
  lignes pour la même promotion = pas de chiffre (publié en plusieurs parties).
- **Sortants :** n = `nb_sortants` de la ligne retenue, à l'horizon retenu.

### 2.2 InserJeunes (BTS)

- **Formule :** E1 = `taux_emploi_24_mois` s'il est publié, sinon 18 mois, sinon 12 mois. C'est la part des sortants en emploi
  salarié ; InserJeunes ne publie ni la stabilité ni le salaire (dit sur la page).
- **Écart déclaré :** InserJeunes ne publie pas les 24 mois que demande le cahier. L'horizon de 12 mois est signalé.
- **Voie :** la ligne de la voie scolaire (lycée), sinon celle de l'apprentissage du même établissement, comme à la règle 3.8 de
  la version 3. Plusieurs lignes sous cette clé = pas de chiffre, jamais l'une d'elles.

### 2.3 Licence générale

- **Règle du cahier :** la cellule L est la ligne « Licence générale » de l'université (la seule publiée). Les masters M sont les
  lignes « Master LMD » de la même université et de la même grande discipline que la licence (le champ `discipline` d'InserSup,
  comme à la règle 3.8).
- **Formule :** E1(licence) = (s × E1(L) + c × Ē1(M)) / (s + c), avec :
  - s et c, les sortants et les poursuivants de la ligne L retenue, à son horizon ;
  - Ē1(M), la moyenne des E1 des masters pondérée par leurs sortants, chaque master suivant la section 2.1.
- **Sans master publié :** E1(licence) = E1(L), signalé (`sans_master`).
- **Horizon publié :** le plus court des horizons des parties, signalé s'il est sous 30 mois.
- **Biais :** celui de la section 1.3 du cahier (l'accès au master est supposé), signalé.

### 2.4 BUT

- **Cellule :** la ligne BUT de la même université (identifiant Paysage) et de la **même spécialité**. La spécialité est lue comme
  la page de la formation la lit (sprint 6 ; libellés InserSup par `poursuite.SPECIALTY_ALIASES`).
- **Formule :** E1 de la section 2.1, à 18 mois sinon 12. Toujours signalé « provisoire ».
- **Pas de repli :** la ligne « tous les BUT » de l'université n'est pas le diplôme : elle ne compte pas dans la couverture
  principale. Elle est comptée dans une variante, publiée à part.

### 2.5 Écoles d'ingénieurs et de commerce

- **Règle :** celle de la section 2 de la version 4, inchangée. Le type InserSup est lu dans le « Bac + N » du titre Parcoursup ;
  deux types présents = pas de chiffre ; la ligne est celle de l'établissement (identifiant Paysage `id_resolu`).
- **Formule :** E1 de la section 2.1.

### 2.6 Autres filières

Les IFSI, EFTS, PASS, « autres formations » et toute formation sans cellule propre ne sont **pas couvertes**. Aucun chiffre
national n'en tient lieu.

## 3. Table de passage 1 : formation → cellule

Les rattachements déjà construits par le site sont repris tels quels, chacun nommé sur la page :

- **BTS :** `core.bts_insertion_link` (établissement et libellé normalisé, sprint 8), statut « ok ».
- **Licence et L.AS :** `core.licence_success_link` (identifiant Paysage, sinon la table des universités du sprint B1).
- **BUT :** `core.but_success_link` (université et spécialité, sprint 6).
- **Écoles :** `ref.formation_etablissement.id_resolu` (identifiant Paysage).

Le **taux d'appariement** publié est la part des admis dont la formation a une cellule rattachée, chiffre ou non.

## 4. Rapport de couverture

- **Couverte :** une formation dont E1 se calcule par la section 2 à partir de sa propre cellule (pour une licence, la ligne de son
  université).
- **Couverture principale :** C = somme des admis des formations couvertes / somme des admis du périmètre (section 1).
- **Seuil :** 60 % des admis hors CPGE, la proposition du cahier, pré-enregistrée ici. Au-dessus, la page dit que « la couverture
  permet une première édition » ; en dessous, qu'elle ne la permet pas. Dans les deux cas, rien n'est montré aux élèves.
- **Publiés à part :**
  - la couverture par filière ;
  - la couverture par horizon (30 mois ; 18 ou 24 mois ; 12 mois) ;
  - les formations rattachées sans chiffre (cellule masquée), avec leurs admis ;
  - la variante qui compte la ligne « tous les BUT » de l'université. Elle n'est jamais la couverture principale.

## 5. Contrôle des 200 paires

- **Tirage :** 200 formations couvertes, tirées sans remise avec la graine 2027 (`numpy.random.default_rng(2027)`, parmi les codes
  triés), une seule fois, à la première construction de cette version.
- **Fichiers :** le tirage est écrit une fois dans `docs/robustesse/socle-paires.json` (codes et cellules, empreinte inscrite dans
  le code) avec un classeur pour le propriétaire, `docs/robustesse/socle-paires.xlsx`. Le tirage n'est jamais refait.
- **Ce qui est vérifié à la main :** une paire est **exacte** si la cellule est le diplôme de la formation dans son établissement.
  - Pour une licence : la ligne de son université.
  - Un diplôme renommé compte comme exact.
  - Un autre site du même établissement compte comme exact seulement si InserSup ne publie qu'une ligne pour l'établissement.
- **Retour :** le propriétaire remplit « Oui » ou « Non » pour chaque paire et dépose le classeur sous
  `data/sources/socle-paires-verifiees.xlsx`. La construction lit ce fichier et refuse une paire qui n'est pas dans le tirage.
- **Critère :** au moins 190 « Oui » sur 200 (95 %). La page publie le compte et son intervalle de Wilson à 95 %. Tant que le
  fichier n'est pas déposé : « en attente de vérification ».
- **En cas d'échec :** la règle en défaut est nommée ; sa correction est une nouvelle version.

## 6. Contrôle d'un taux national InserSup

- **Le taux contrôlé :** le taux d'emploi salarié en France à 30 mois du « Master LMD », promotion 2021.
- **Recalcul :** somme de `nb_sortants_en_emploi_sal_fr_30` / somme de `nb_sortants_30`, sur les lignes d'établissement
  (identifiant Paysage ≠ « all », diplôme = « all », promotion simple 2021) où les deux nombres sont publiés.
- **Critère :** l'écart au taux de la ligne nationale est d'au plus 0,5 point.
- **Publié à part :** le même recalcul pour chaque type de diplôme et chaque promotion simple de 2019 à 2023 qui a une ligne
  nationale. Ces écarts sont descriptifs ; seul le taux contrôlé ci-dessus décide.

## 7. Table de passage 2 : formation → familles

- **Chaîne :** débouchés ω de la formation (ceux du modèle publié, `robustesse_formation`, inchangés) → codes ROME de chaque métier
  (`job_romes` de la règle 3.8, parts égales) → PCS 2003 (`rome_professions.csv` du LIFT, colonne `part_salaries` normalisée par
  code ROME) → FAP-2009 détaillée (`professions.csv` du LIFT, lignes de ce code PCS 2003 pondérées par leurs salariés) → famille.
- **Résultat :** π0(f, r), la répartition déclarative des débouchés de la formation f entre les familles r, de somme 1 sur ce qui
  est trouvé.
- **Codes perdus :** un code ROME absent de la table du LIFT est écarté et compté ; si rien n'est trouvé, la formation n'a pas
  de π0. La part des admis qui ont un π0 est publiée.
- **Incertitude :** la loi de Dirichlet de concentration 5 autour de π0 appartient au module 3.4. Elle n'est pas tirée ici.

## 8. Table de passage 3 : profession → famille

- **Règle :** `professions.csv` du LIFT : chaque profession (colonne `pcs`) → son code FAP-2009 → sa famille (trois premiers
  caractères).
- **Contrôle :** chaque profession de `embauches_professions.csv` (sauf « ensemble ») doit trouver une famille. Les professions
  sans famille sont publiées avec leur nombre.

## 9. Copies datées et contrôle de schéma

- **Schéma attendu :**
  - InserSup : les 101 colonnes lues le 10 décembre 2026 ;
  - InserJeunes : 17 colonnes (lycées) et 18 (apprentissage) ;
  - LIFT : les en-têtes des quatre fichiers de la section 0.

  Une colonne en moins ou en plus = le socle n'est pas calculé, et la page le dit.
- **Dates et empreintes :** la date de chaque jeu (InserSup, InserJeunes, livraison du LIFT) et l'empreinte SHA-256 de l'archive
  du LIFT sont rangées avec le résultat.
- **Fraîcheur du LIFT :** si la dernière livraison a plus de neuf mois à la date de la construction, une alerte est rangée. Elle
  servira au module 3.2.

## 10. Les sept vérifications de la section 6 du cahier

Leur état est rangé et publié, chacun selon une règle fixe :

1. **Séries d'emploi de la Dares :** « faite » si le fichier des portraits est présent dans `data/sources`.
2. **Données de « Les métiers en 2030 » :** « faite » si le classeur est présent.
3. **API Marché du travail de France Travail :** « à faire » tant qu'aucune clé n'est enregistrée.
4. **Fichiers Postes et Salariés de l'Insee :** « à faire » (pas encore vérifiés).
5. **Indices d'Eloundou, de Felten et de l'Anthropic Economic Index datés :** « faite » si les trois fichiers sont présents.
6. **Code de la référence :** « faite » (il est dans ce dépôt).
7. **Unité des séries du LIFT et fichiers détail de l'enquête Emploi depuis 2007 :**
   - l'unité est lue dans le `README.md` du LIFT ;
   - les fichiers de l'enquête Emploi sont « à faire » (seuls 2024 et 2025 ont été vus).

## 11. Ce que cette version ne fait pas

- **Taux national de passage :** la règle 1 de la section 2.1 du cahier demande de l'afficher à côté d'E1. Il sera saisi depuis
  les notes du SIES dans la version suivante.
- **Modèle et classement :** aucune loi d'E1, aucune prévision et aucun classement ne sont calculés. Le module 3.6 et le test T4
  viennent ensuite, dans leur propre version.
- **Calculs déjà en place :** la règle 3.8 des versions 3 et 6, les emprunts de la version 4 et les modules des versions 7 à 10
  restent calculés tels quels.

## 12. Nombres gelés repris des versions 0 à 10

- **Test de stabilité T3 :** 5 000 tirages, graine 2027 (graine 2028 pour le T3 confirmatoire de la version 6).
- **Garde-fou :** recalcul des scores publiés à 0,15 point près.
- **Placebos :** marge d'équivalence 0,12 point de logarithme.
- **Tendances préalables :** bornes de Rambachan et Roth avec M̄ = 1.
- **Critères de retrait :** ceux de la section 5 de la version 0.
- **Effet minimal détectable :** au-delà d'un gain de 15 %, non concluant (versions 0 et 3).

## 13. Ce que ce document n'autorise pas

Comme les versions précédentes, il ne change rien à ce que voient les élèves. Le modèle publié reste la version
2027.4 / 2027.11-f jusqu'aux conditions de la section 7 de la version 3.
