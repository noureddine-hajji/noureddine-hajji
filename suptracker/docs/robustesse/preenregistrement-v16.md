# Robustesse 2035 — pré-enregistrement, version 16 : échelle commune, formules corrigées et lois a priori

Déposé le 11 décembre 2026 dans le dépôt public de SupCompass. L'empreinte SHA-256 de ce fichier est publiée sur la page
« Comment on calcule la robustesse 2035 » (`/robustesse`), à côté de celles des versions 0 à 15.

Cette version **s'ajoute** aux versions 0 à 15. Elle ne modifie aucune règle gelée de la version 0 ni des suivantes : elle
définit une nouvelle chaîne de calcul (rm16), calculée à côté des anciennes, qui restent calculées et publiées sur la page de
méthode. Elle suit l'étape 2 de l'ordre de construction du cahier des charges (révision 125, section 6) : « nouvelle version du
pré-enregistrement : échelle commune, formules corrigées, lois a priori de la section 7 ». Elle répond à une demande du
propriétaire du site (11 décembre 2026 : « lance le pré-enregistrement 16 […] suit tout le cahier des charges »).

La révision 125 du cahier des charges intègre une seconde relecture critique (« Audit Red Team », déposée le 11 décembre 2026
dans `data/sources/epoque/`) et le choix du propriétaire d'une échelle commune à toutes les filières.

Tout reste en ombre. Rien de ce que lit un élève ne change. Seule la page de méthode lit les résultats. La première édition de
la vue élève et parent (section 10) est une décision séparée du propriétaire.

## 0. Journal des écarts : ce qui a été fixé avant ou après lecture de données

Le cahier des charges (section 4.6) demande, pour chaque paramètre, s'il a été fixé avant ou après lecture de données, avec la
date. Les données d'insertion (InserSup, InserJeunes) et de salaire sont lues par le site depuis les sprints 7, 8 et S1 ; toutes
leurs promotions ont été lues par le socle (version 11) et par le test T4 de la version 15.

| Élément | Avant ou après lecture | Date | Ce qui avait été vu |
| --- | --- | --- | --- |
| Échelle commune à toutes les filières hors BTS (section 6) | **après** | 11 décembre 2026 | les classes par filière de la règle 3.8 (versions 3 et 6) et leur test T3, raté ; les niveaux du modèle publié 2027.4 / 2027.11-f |
| Résultat attendu du module 3.2 (effet de l'IA probablement « non identifié ») | **après** | novembre 2026 | les écarts entre quintiles extrêmes de la livraison du LIFT de novembre 2026, cités par le cahier des charges |
| Couverture (section 9) | **après** | 10 et 11 décembre 2026 | 60,2 % des admis hors CPGE avec leur propre chiffre (version 11) ; 66,0 % au grain établissement × type (cahier des charges, section 2.2) |
| Structure du modèle 3.6 : effet persistant de la formation, processus autorégressif entre horizons et entre promotions (section 4) | **après** | 11 décembre 2026 | le test T4 rétrospectif de la version 15 (raté : gain de +1,3 % puis +5,2 % contre le dernier taux publié ; intervalles trop larges) |
| Licence générale pondérée par la part de poursuivants (section 3) | **après** | 11 décembre 2026 | la règle de la version 4 (masters de la même université et discipline) et ses résultats |
| Version 1 à deux critères, emploi stable 0,60 et salaire 0,40 (section 6) | avant tout calcul de classe à deux critères | 11 décembre 2026 | les taux et salaires publiés, lus par le site ; aucune classe calculée avec ces poids |
| Seuils q, p, v, λ et règle d'affectation (section 6) | avant tout calcul | 11 décembre 2026 | — |
| Profils frontières (section 6) | règle fixée avant calcul ; valeurs calculées une fois, après ce dépôt | 11 décembre 2026 | les taux publiés des promotions 2019 à 2021, lus par le site |
| Indicateur « aller au bout » (section 2) | avant lecture | 11 décembre 2026 | le jeu des diplômes délivrés n'a pas été lu |
| Lois a priori et contrôles préalables (section 8) | avant toute estimation des modules 3.2 à 3.5 | 11 décembre 2026 | des points de départ proposés par la seconde relecture |
| Approximation normale du modèle 3.6 (section 4) | avant toute estimation de ce modèle | 11 décembre 2026 | — |
| Porte entre la première et la seconde version, règle de retrait (section 9) | avant lecture | 11 décembre 2026 | — |
| Clé de la cellule avec la région, ordre de lecture fixé (section 4) | **après** | 11 décembre 2026 | le résultat rétrospectif de la version 15 changeait selon l'ordre de 300 unités publiées une fois par région (PR #203) |
| **Toutes les formations classées, prépas comprises** (section 6, « qui est classé ») : écart à la section 2.2 du cahier des charges, qui laisse les CPGE et les formations sans diplôme suivi hors classement | **après** | 11 décembre 2026, décision du propriétaire (« garde les prépas dans le classement, assure-toi de couvrir les 100 % de formations ») | les chiffres des niveaux C, D et E de l'échelle de confiance (versions 12 à 14) |

Conséquence : tout test calculé sur des promotions déjà publiées est **exploratoire** et publié comme tel. Seules les prévisions
de la promotion 2025, gelées avant sa publication (section 5), sont confirmatoires.

## 1. Ce que cette version fixe

Le cahier des charges sépare deux paliers (section 5) :

- **la version 1** : ce que la vue élève et parent affiche d'observé. Le socle, le module 3.6 (socle), le classement 3.8 à deux
  critères, la validation T4 et T3. Cette version 16 en fixe toutes les règles (sections 2 à 7) ;
- **la version 2** : la couche prospective 2035 (modules 3.1 à 3.5 et 3.7, backtest T1, ligne 3 de la vue). Elle n'est construite
  que si la porte de la section 9 est franchie. Cette version 16 en fixe seulement les lois a priori et les trois contrôles
  préalables (section 8).

Les calculs en ombre déjà déposés (versions 1 à 15, dont le facteur commun d'exposition, les passerelles, les 10 000 tirages et
les tests T1) restent calculés et publiés sur la page de méthode. Ils ne sont pas des livrables de la version 2 tant que la porte
n'est pas franchie.

## 2. Les estimands et les indicateurs

- **E1, emploi stable, formation k, promotion y, horizon m :** part des sortants de dernière année en emploi salarié stable ou en
  emploi non salarié en France, sans condition d'ancienneté. Calculé exactement à partir des taux publiés d'InserSup :
  E1 = 100 × (t_sal × p_stable + t_ns), en points de pourcentage comme `robustesse_socle.e1_at`, avec t_sal = `tx_sortants_en_emploi_sal_fr_m` / 100, p_stable =
  `tx_sortants_en_emploi_stable_m` / 100 (part des emplois stables parmi les salariés en emploi, la lecture du socle de la
  version 11), t_ns = `tx_sortants_en_emploi_non_sal_m` / 100. Pour les BTS : `taux_emploi_24_mois` d'InserJeunes (emploi salarié à 24 mois),
  sans stabilité, déjà en points de pourcentage. E1 est en points de pourcentage partout dans ce document (sections 4 à 6).
- **Horizon :** 30 mois quand il est publié ; sinon le plus long horizon publié à partir de 12 mois, signalé. Chaque horizon a
  ses propres profils (section 6).
- **Secret statistique :** une cellule de moins de 20 sortants n'est pas lue ; le modèle de la section 4 donne la loi de la
  formation, avec un intervalle élargi.
- **Salaire :** le salaire net médian des sortants salariés (`salaire_q2_m`), rapporté au **seuil gelé** : la médiane nationale
  du type de diplôme, promotions 2019 à 2021, en euros constants de 2021. La conversion lit l'indice des prix à la consommation
  de l'Insee déposé le 11 décembre 2026 (`data/sources/epoque/serie_011814612_rev_11122026.zip` : base 2025, ensemble des
  ménages, France métropolitaine, ensemble des produits, valeurs mensuelles de janvier 2015 à novembre 2026, révision du
  11 décembre 2026). L'indice d'une année est la moyenne de ses douze valeurs mensuelles, une année incomplète n'est pas lue ;
  année de la mesure = promotion + 2. Le fichier est lu par ses en-têtes exacts (identifiant 011814612, libellé, base 2025) :
  un en-tête différent ou un mois manquant arrête le calcul. Les séries 011814613 (variation mensuelle) et 011814614
  (glissement annuel), déposées avec lui, servent de contrôle : elles doivent se déduire de la première à l'arrondi publié
  près. Tant que ce fichier n'est pas inscrit au registre des sources, le seuil, le critère de salaire et les classes ne sont
  pas calculés, et la page le dit.
- **E2** (recul de l'emploi d'une famille de 10 % entre 2030 et 2035) appartient à la version 2.
- **Indicateurs affichés hors classement :**
  - **« aller au bout »** : le nombre de diplômes délivrés par un établissement public dans un secteur disciplinaire (jeu ouvert
    des diplômes délivrés, SISE) pour 100 admis Parcoursup du même établissement et du même secteur trois ans plus tôt. Seuls
    les admis 2018 et 2019 sont appariables (le jeu s'arrête à 2021-2022). La valeur est publiée brute, au-dessus de 100 compris,
    avec la mention « entrées en cours de cursus ». Les BTS, BUT et écoles privées reçoivent le taux national de leur type de
    diplôme, saisi et daté. Les quatre limites du cahier des charges (période, champ, biais vers le haut, appariement) sont
    écrites sur la fiche. L'appariement fiche → secteur fait partie du socle et de son contrôle sur 200 paires ;
  - **le repère commun** : le taux d'emploi salarié à 24 mois, publié par les deux sources (`tx_sortants_en_emploi_sal_fr_24`,
    `taux_emploi_24_mois`), affiché pour toutes les formations, BTS compris ;
  - **la borne haute « étranger »**, la part d'emplois de cadre ou de profession intermédiaire, le salaire proposé dans les
    offres : calculés quand leur source est lue, sinon absents et dits.

## 3. La licence générale

- E1 de la licence = p_pours × E1 des masters associés + (1 − p_pours) × E1 des sortants de L3.
- **p_pours** = `nb_poursuivants_30` / (`nb_sortants_30` + `nb_poursuivants_30`) de la ligne InserSup « Licence générale » de la
  même université (identifiant Paysage) et du même secteur disciplinaire, à l'horizon lu.
- **Masters associés :** ceux de la même université et de la même discipline (le lien du sprint 16), pondérés par leurs admis
  MonMaster de la dernière session.
- **Les deux termes sont affichés séparément** : « sortants après la L3 », puis « diplômés d'un master de la même université »,
  précédé de « si l'élève obtient ce master ».
- Un terme non publié est remplacé par sa loi prédictive (section 4). Les deux non publiés : la licence prend sa loi prédictive.

## 4. Le modèle 3.6, socle

Le cahier des charges écrit, pour la cellule (formation k, promotion y, horizon m) :

s ~ BêtaBinomiale(n, θ, φ) ;
logit θ = α(m, type) + α(discipline) + α(établissement) + α(région) + α(k) + α(k, y, m) + x′b + Σ π ζ + ξ(y) [η base]
          + Σ π [γ₁ Δtension + γ₂ ΔO] [Δη proj] ;
α(k) ~ N(0, σ_k²) ; α(k, y, 6) = ρ_y α(k, y − 1, 6) + ν ; α(k, y, m) | α(k, y, m − 6) ~ N(ρ_m α(k, y, m − 6), σ_α² (1 − ρ_m²)).

La version 1 l'estime ainsi :

- **La formation k, sans ambiguïté :** la cellule InserSup est repérée par (identifiant Paysage, type, diplôme, libellé, secteur,
  **région**). La version 15 omettait la région : 300 unités (la ligne « tous diplômes » d'un établissement présent dans plusieurs
  régions, une fois par région) y portaient la même clé, et son résultat rétrospectif dépendait de l'ordre de lecture (constaté le
  11 décembre 2026, PR #203). Les cellules sont lues dans un ordre fixé (tri sur toutes les colonnes de la clé), et un calcul qui
  rencontre deux cellules de même clé s'arrête.

- **Échelle :** z = logit(E1 / 100), E1 borné à [0,5 ; 99,5]. **Approximation normale** de la loi bêta-binomiale :
  z = η + α(k) + α(k, y, m) + e, e ~ N(0, s² + ω²), avec s² = 1 / (n q (1 − q)), q = E1 / 100 borné à [0,02 ; 0,98], n les
  sortants de la cellule ; ω² tient lieu de la surdispersion φ. InserJeunes ne publie pas d'effectif : s² = 0 et ω² porte tout le
  bruit. Cet écart à la bêta-binomiale est déclaré au journal (section 0).
- **Partie fixe :** α(m, type) et ξ(y) non pénalisés ; α(discipline), α(établissement), α(région) en ridge, λ choisi dans
  {1 ; 3 ; 10 ; 30 ; 100} en laissant de côté la dernière promotion (règle de la version 15). Les BTS ont leur propre ordonnée.
- **Composition des admis x :** parts de bac général, technologique et professionnel, part de mentions bien ou très bien, part de
  boursiers parmi les admis de la session Parcoursup d'entrée (promotion − durée nominale), pour les seules lignes rattachées à
  une formation Parcoursup par le socle. Les autres lignes prennent x = 0 (variables centrées) et un indicateur « composition
  absente » par type.
- **Termes absents de la version 1 :** Σ π ζ (la matrice π est un livrable du module 3.4) et Δη proj (modules 3.3 à 3.5). La
  dérive ΔE1 proj vaut donc 0 en version 1 et la ligne « tenir dans la durée » porte « projection en construction ».
- **Partie aléatoire, tous horizons ensemble** (InserSup 6, 12, 18, 24, 30 mois ; InserJeunes 6, 12, 18, 24 mois) : α(k) et le
  processus α(k, y, m) ci-dessus, stationnaire (α(k, y, 6) de variance σ_α²).
- **Hyperparamètres** (σ_k, σ_α, ρ_y, ρ_m, ω) : maximum a posteriori de la vraisemblance normale marginale, avec ρ_y et ρ_m de
  loi Bêta(8 ; 2) (section 8) et σ_k, σ_α, ω de loi demi-normale d'écart-type 1 (conventionnelles). Ils sont ensuite fixés.
  Sachant eux, la loi des effets est normale et exacte, formation par formation.
- **Choc de la promotion visée :** ξ inconnu, de moyenne et de variance celles des ξ passés du type (règle de la version 15).
- **Salaire :** le logarithme de `salaire_q2_m` suit le même modèle (effets type, discipline, établissement, région, α(k)), avec
  le bruit s² = (π / 2) × ((q3 − q1) / 1,349)² / (n_sal × q2²), n_sal les sortants salariés en France.
- **Loi de la formation :** 2 000 tirages, graine 2027 : la loi a posteriori de θ à la dernière promotion publiée (lissée par
  le modèle) ; pour une formation sans cellule publiée, la loi prédictive. **E1 base** = expit(η base) à l'horizon lu.
- **Acceptation (cahier des charges, section 5) :** sur la promotion 2023 mise de côté, la couverture des intervalles à 50 % et à
  80 % dans l'intervalle de confiance à 95 % du bootstrap par établissement ; la corrélation prédite entre les résidus à 6 et à
  30 mois à 0,10 près de la corrélation observée. Exploratoire (section 0).

## 5. Le test T4 du modèle de la version 16

- **Même concurrents, scores et règles que la version 15** (sections 4 et 5) : le dernier taux publié (C1), la moyenne du type de
  diplôme (C2), la référence sur les rangs (C3) ; CRPS, gain, score logarithmique, calibration ; bootstrap par blocs
  d'établissements, 2 000 rééchantillonnages, graine 2027 (rétrospectif), graine 2028 (confirmatoire). La grandeur jugée est
  celle de la version 15 (taux d'emploi à 6, 12 et 18 mois : emploi salarié en France + non salarié, stable ou non), qui n'est pas
  E1. Pour T4, le modèle de la section 4 est donc **ajusté une seconde fois**, avec la même structure, les mêmes lois a priori et
  les mêmes règles, sur cette grandeur (en points de pourcentage) ; ses observations et ses trois concurrents portent sur elle.
  Les lois d'E1 ne sont jamais jugées contre le taux d'emploi : E1 base l'est par le point ci-dessous.
- **Effet minimal détectable d'abord :** recalculé pour ce modèle sur la transition 2022, écrit dans
  `docs/robustesse/edm-t4-v16.json`, empreinte publiée dans son propre enregistrement avant le test. Au-delà d'un gain de 15 % :
  non concluant (versions 0 et 3).
- **T4 rétrospectif :** promotion 2023 (cumul 2022-2023 pour InserJeunes), puis promotion 2024, lancé une seule fois par un script
  dans `docs/robustesse/t4-v16-resultat.json`. **Exploratoire** : la version 15 a déjà lu ces promotions avec un autre modèle.
  Le cahier des charges (section 5) en fait le critère de la porte : un gain positif au seuil unilatéral de 5 % contre le dernier
  taux publié sur la promotion 2023.
- **T4 confirmatoire :** les lois de la promotion 2025 (cumul 2024-2025) par ce modèle, gelées dans
  `docs/robustesse/t4-v16-previsions-2025.json`, empreinte publiée dans son propre enregistrement, jugées avec la graine 2028 à la
  première construction de l'entrepôt qui les contient. Elles s'ajoutent à celles de la version 15, qui restent les premières
  gelées : chacune est jugée par ses règles, aucune ne remplace l'autre.
- **E1 base à 30 mois** est jugé avec un an de retard, dès la promotion 2023 à 30 mois, par les mêmes scores. La dérive ΔE1 proj
  n'est jugée par aucun test avant 2033, et c'est pourquoi elle est affichée à part (cahier des charges, section 4.2).

## 6. Le classement, version 1 (cahier des charges, section 3.8)

- **Critères :** E1 base (poids 0,60) et salaire rapporté au seuil gelé (poids 0,40). Seuil de concordance **λ = 0,67** : les
  deux critères sont requis. Affectation **pessimiste**.
- **Échelle commune :** les profils sont communs à toutes les formations hors BTS, pour comparer un BUT, une licence et une école.
  Ce choix du propriétaire (11 décembre 2026) est pris après lecture de résultats (section 0).
- **Profils frontières b¹ à b⁴ :** les 10ᵉ, 30ᵉ, 70ᵉ et 90ᵉ centiles pondérés, par horizon (12, 18, 24 et 30 mois), des valeurs
  observées des formations Parcoursup hors BTS des promotions 2019 à 2021, calculées par les sections 2 et 3, pondérées par leurs
  sortants. Centile pondéré = la plus petite valeur dont le poids cumulé atteint la part visée. Ils sont calculés **une fois** par
  un script, écrits dans `docs/robustesse/profils-v16.json`, empreinte publiée dans son propre enregistrement **avant** tout calcul
  de classe, et ne sont jamais recalculés : un changement est une nouvelle version.
- **Seuils :** indifférence q = 2 points de probabilité pour E1, 0,02 pour le rapport de salaire. Veto v(bʰ) = bʰ − bʰ⁻¹ ; pour
  le profil le plus bas, v(b¹) = b² − b¹. Préférence p = min(2q ; v / 2) ; quand p = v / 2, q est ramené à p / 2.
- **Concordance partielle** du critère j au profil bʰ : 1 si g_j ≥ bʰ_j − q_j ; 0 si g_j ≤ bʰ_j − p_j ; linéaire entre les
  deux. Concordance globale C = Σ w_j c_j. **Veto :** g_j < bʰ_j − v_j interdit l'accès à la classe. La formation surclasse bʰ
  quand C ≥ λ sans veto. Sa classe est 1 + le plus haut h surclassé (affectation pessimiste).
- **Tirage par tirage :** la procédure s'applique à chacun des 2 000 tirages de la section 4, sur la valeur du tirage, jamais
  sur une médiane. La probabilité d'une classe est la part des tirages qui y tombent.
- **Classe affichée :** seule à partir de 70 % de probabilité ; sinon les deux plus probables (« Entre X et Y »).
- **Critère non publié :** aucune renormalisation des poids ; il est remplacé par sa loi prédictive. La classe n'est plafonnée à
  « dans la moyenne » que si l'écart-type a posteriori de ce critère dépasse une largeur de classe, (b⁴ − b¹) / 3 de ce critère
  à cet horizon.
- **Noms des classes :** ceux de la règle 3.8 (« Très exposée », « Plus exposée », « Dans la moyenne », « Robuste », « Très
  robuste »), du bas vers le haut.
- **BTS, échelle à part « emploi à 24 mois » :** un seul critère en version 1, l'emploi salarié à 24 mois (l'optionalité n'existe
  pas encore), sans salaire imputé. Profils = les mêmes centiles des cellules BTS des cumuls 2018-2019, 2019-2020 et 2020-2021,
  **à poids égaux** : InserJeunes ne publie aucun effectif (écart déclaré). q = 2 points ; v et p par la règle ci-dessus ; λ =
  0,67. La fiche dit que cette classe n'est pas comparable à celle des autres formations.
- **Rang dans la filière :** le décile de la médiane d'E1 base parmi les formations du même type de diplôme. **Rangs :** deux
  formations sont ordonnées si la probabilité que l'une dépasse l'autre atteint 90 %.
- **Qui est classé : toutes les formations de la dernière session Parcoursup** (décision du propriétaire, section 0). Chacune
  prend la loi de son critère d'emploi par la première source qui existe, dans cet ordre, et la source est écrite à côté de la
  classe avec sa confiance :
  1. **sa propre cellule publiée** (InserSup, InserJeunes), lue par le modèle de la section 4 ;
  2. **un type couvert par une source mais sans cellule propre** (BTS, licence générale et L.AS, BUT — provisoire, lu à 12 ou
     18 mois sur l'échelle de son horizon —, écoles couvertes par InserSup) : la loi prédictive du modèle de la section 4 ;
  3. **un type sans source** (prépas, PASS, IFSI, formations sociales, « autres formations ») : le chiffre du niveau E de la
     version 14 (chiffres publiés enchaînés : destinations des notes du SIES × E1 national de chaque diplôme ; INJEP pour les
     BPJEPS), sinon celui du niveau D de la version 13 (Céreq, Génération 2017, corrigé de l'écart médian). Sa loi est une loi
     normale de moyenne ce chiffre et d'écart-type sa demi-largeur divisée par 1,645, bornée à [0 ; 100] (convention de ce dépôt :
     la demi-largeur est lue comme un intervalle à 90 %). Il est placé sur l'échelle commune de 30 mois. Confiance « réduite »
     (niveau E) ou « faible » (niveau D), dite.
- **Salaire d'un type sans source :** le rapport vaut 1 (le salaire médian national des diplômes de destination rapporté à leur
  propre seuil), avec l'écart-type des rapports des formations de ces types ; c'est un critère non publié, soumis à la règle du
  plafond ci-dessus.
- **Une formation qu'aucune des trois sources n'atteint** n'a pas de classe ; elle est nommée sur la page avec sa raison, et la
  page donne la part des admis classés. L'objectif est 100 % des formations ; tout manque est un écart publié.
- **Ajout de l'optionalité en version 2 :** il peut déplacer des classes ; un tableau des changements accompagnera cette édition.

## 7. Le test de stabilité T3, version 1 (cahier des charges, section 4.5)

- **5 000 perturbations**, graine 2027, de même ampleur pour le classement de la version 16 et pour la référence (le modèle
  publié, sous les perturbations de la version 0) :
  - poids : loi de Dirichlet de coefficient de variation 25 % sur le plus grand poids ;
  - tables de passage : 10 % des liens fiche Parcoursup → ligne d'insertion retirés au hasard ;
  - retrait d'une source : InserJeunes ou le critère de salaire, tiré à pile ou face ;
  - seuil de salaire : multiplié par un facteur uniforme entre 0,9 et 1,1 ;
  - horizon retenu : 24 mois au lieu de 30 là où les deux sont publiés, une fois sur deux.
- **La classe comparée** est la plus probable (égalité : la plus haute), sous chaque perturbation, sur les mêmes 500 tirages de
  la section 4 pour la référence et pour la perturbation (tirages communs, règle de la version 3).
- **Réussite :** au moins 90 % des formations dans la même classe ; au plus 1 % à deux classes d'écart ou plus ; au plus la moitié
  des changements de la référence. La stabilité n'est pas la validité : T3 ne compte que si T4 est réussi.

## 8. Lois a priori et contrôles préalables (cahier des charges, section 7)

Toutes ces lois sont figées par ce dépôt, avant toute estimation. Le cahier des charges demande que chacune soit rattachée à une
source ou déclarée conventionnelle : aucune n'a été rattachée à une source avant ce dépôt, elles sont donc **toutes
conventionnelles** (points de départ proposés par la seconde relecture), sauf l'échelle τ, ancrée par définition sur les distances
de ROME 4.0.

| Paramètre | Module | Loi a priori | Statut |
| --- | --- | --- | --- |
| λ IA, effet de l'IA | 3.3 | Normale(0 ; 0,15) | conventionnelle |
| ρ, réallocation | 3.3 | Uniforme(0 ; 1) | conventionnelle (non identifié) |
| ϱ, rotation en CDI | 3.2 | Uniforme(0,10 ; 0,50) | conventionnelle |
| ι, écart entre sorties et entrées | 3.2 | Uniforme(−0,2 ; +0,2) | conventionnelle |
| Concentration de π | 3.4 | 5, sensibilité de 2 à 20 | conventionnelle |
| τ, échelle de distance | 3.5 | Log-normale centrée sur le 25ᵉ centile des distances de compétences non nulles, écart-type 0,35 | ancrée sur ROME 4.0 |
| γ₁, effet de la tension | 3.6 | Normale(0,15 ; 0,10), tension centrée-réduite | conventionnelle |
| γ₂, effet de l'optionalité | 3.6 | Normale(0,10 ; 0,08), optionalité centrée-réduite ; variante à zéro | conventionnelle |
| ρ_m, ρ_y, corrélations entre horizons et entre promotions | 3.6 | Bêta(8 ; 2) | conventionnelle |
| ψ₁, ψ₂ | 3.4 | Normales positives (0,30 ; 0,20) et (0,40 ; 0,25) | conventionnelles |
| ψ₃, effet de la classe affichée | 3.4 | Normale positive (0,05 ; 0,05) | conventionnelle |
| σ_k, σ_α, ω | 3.6 | Demi-normales d'écart-type 1 sur l'échelle logit | conventionnelles (ce dépôt) |

**Trois contrôles par simulation des seules lois a priori**, 10 000 tirages, graine 2027. Ils bloquent toute estimation des
modules 3.3 à 3.5 tant qu'ils ne passent pas ; un échec est publié et demande une nouvelle version :

- **emploi plausible :** 95 % des familles ont une variation d'emploi sur cinq ans comprise entre −35 % et +35 %, et 95 % des chocs
  d'IA par famille restent entre −15 % et +15 % ;
- **dérive bornée :** pour une formation moyenne, l'écart-type a priori de ΔE1 proj à l'horizon 2035 ne dépasse pas 10 points
  (aucune borne basse) ;
- **boucle stable :** le rayon spectral du module 3.4 linéarisé est inférieur à 1 dans au moins 90 % des tirages.

## 9. La porte entre la version 1 et la version 2, et le retrait

- **La couche prospective (version 2) n'est construite que si trois conditions sont réunies** :
  1. **couverture** d'au moins 60 % des admis Parcoursup hors CPGE au grain établissement × diplôme : la part des admis de la
     dernière session dont la formation a sa propre cellule publiée d'InserSup ou d'InserJeunes (la mesure de la version 11) ;
  2. **T4 rétrospectif** du modèle de la version 16 réussi contre le dernier taux publié sur la promotion 2023 (section 5) ;
  3. **T3** de la version 16 réussi contre la référence (section 7).
  Sinon le projet reste sur la version observée. Le résultat de la porte est publié sur la page de méthode avec ses trois
  mesures.
- **Retrait :** si le modèle ne bat pas le dernier taux publié deux années de suite sur T4, ou si sa couverture est rejetée deux
  années de suite, la publication des classes est suspendue ; seules les données observées restent affichées.

## 10. La vue élève et parent (règles fixées, non affichée)

Quand le propriétaire décidera de la première édition, la fiche d'une formation répondra en trois lignes, dans cet ordre :
« aller au bout », « trouver un emploi stable » (X sortants sur 10 en emploi stable, avec la classe sur l'échelle commune ;
pour une licence, les deux chiffres de la section 3), « perspective des métiers visés en 2035 » (« projection en construction »
en version 1). Elle suivra les règles du cahier des charges : socle et projection jamais fondus ; « Ce chiffre décrit les
sortants de cette formation, pas ce qu'elle apporterait à un autre élève », avec la composition des admis à côté ; qui est compté
(dernière année, sans poursuite d'études ; l'emploi à l'étranger n'est pas vu) ; l'âge des données ; le repère commun à 24 mois ;
l'échelle à part des BTS ; le rang dans la filière ; l'admission à côté, jamais mélangée. Jamais une probabilité d'admission,
jamais une chance pour l'élève.

## 11. Stockage et page

- Un module `robustesse_v16.py` (version rm16) calcule ; des scripts écrivent, une fois chacun et dans cet ordre, les profils, l'effet
  minimal détectable, le résultat rétrospectif et les prévisions gelées ; la construction de l'entrepôt ne réestime rien. La page
  de méthode lit les fichiers et n'importe pas numpy.
- La page dit : le journal des écarts, les estimands, le modèle et ce que la version 1 n'a pas, les profils et leur empreinte, les
  classes en ombre avec leur probabilité, T4, T3, les contrôles préalables, la porte.

## 12. Nombres gelés repris des versions 0 à 15

- **Test de stabilité T3 :** 5 000 tirages, graine 2027 (graine 2028 pour le T3 confirmatoire de la version 6).
- **Garde-fou :** recalcul des scores publiés à 0,15 point près.
- **Placebos :** marge d'équivalence 0,12 point de logarithme.
- **Tendances préalables :** bornes de Rambachan et Roth avec M̄ = 1.
- **Critères de retrait :** ceux de la section 5 de la version 0.
- **Effet minimal détectable :** au-delà d'un gain de 15 %, non concluant (versions 0 et 3).
- **Socle (version 11) :** seuil de couverture 60 %, contrôle national à 0,5 point, 200 paires (graine 2027), au moins 190 « Oui ».
- **Échelle (versions 12 à 14) :** niveau E gardé quand sa demi-largeur est au plus 12 points ; niveau D corrigé de l'écart
  médian (Génération 2021 par diplôme attendue en décembre 2027) ; ils donnent la loi des types sans source (section 6).
- **Test T4 (version 15) :** 2 000 tirages, 2 000 rééchantillonnages, graine 2027 (rétrospectif), graine 2028 (confirmatoire),
  facteur 2,486, au moins 20 sortants par cellule, au moins 30 erreurs par concurrent ; ses prévisions de la promotion 2025 restent
  les premières gelées.

## 13. Ce que ce document n'autorise pas

Il ne change rien à ce que voient les élèves. Le modèle publié reste la version 2027.4 / 2027.11-f jusqu'aux conditions de la
section 7 de la version 3 et jusqu'à une décision du propriétaire. Il n'autorise aucune construction de la version 2 avant la porte
de la section 9.
