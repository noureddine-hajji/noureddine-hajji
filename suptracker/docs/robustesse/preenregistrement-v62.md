# Robustesse 2035 — pré-enregistrement, version 62 : trois messages à la place des cinq niveaux sur les formations, et les deux tests qui les jugeront

Déposé le 27 décembre 2026, avant le code qui l'applique. L'empreinte SHA-256 de ce fichier sera publiée sur la page de méthode
détaillée (`/robustesse-technique`), à côté de celles des versions 0 à 61. Rien de ce que décrit ce document ne paraît sur le site
avant l'accord du propriétaire, qui voit le résultat avant toute mise en ligne.

Cette version **s'ajoute** à la version 0 et aux versions 1 à 61. Les fichiers des versions précédentes ne sont pas réécrits.

Elle change ce qu'un élève lit sur une **formation**. Le score d'un métier (`R`, modèle 2027.4) ne bouge pas. La projection 2035
(versions 51 à 58) et les classements A et B (versions 16 à 61) ne bougent pas non plus.

## 0. Journal des écarts

Cinq experts et deux contradicteurs ont lu la proposition du 27 décembre 2026, puis mesuré ses effets. **Toute la règle de la section 2
a donc été écrite après avoir vu les données.** Aucun chiffre obtenu aujourd'hui ne la valide : seuls les tests des sections 5 et 6,
sur des données que personne n'a vues, peuvent le faire.

| Choix | Avant ou après lecture | Date | Ce qui avait été vu |
| --- | --- | --- | --- |
| Trois messages et un silence, à la place de cinq niveaux (section 2) | **après** | 27 décembre 2026 | environ 4 formations sur 10 changent de niveau quand les poids bougent |
| La variété des métiers sort de la lecture (section 1) | **après** | 27 décembre 2026 | elle causait la plus grande part de ces changements : 60 % de niveaux gardés avec elle, 79 % sans elle |
| Coupures à 30 % (section 2.3) | **après** | 27 décembre 2026 | les parts à 25 % (4,0 et 8,3 %) et à 35 % (6,0 et 11,8 %) ; le 30 % était déjà celui des deux premiers et des deux derniers niveaux |
| 2 000 tirages, message tenu dans 80 % d'entre eux (section 2.3) | **après** | 27 décembre 2026 | à 70 % ou 90 %, au plus 7 formations changent |
| Les six lectures nommées, toutes exigées ; « 8 sur 10 » abandonné (section 2.3) | **après** | 27 décembre 2026 | la règle « 8 sur 10 » laissait passer des messages qu'une source retirée renverse |
| La lecture « sans arbitrage » ajoutée (section 2.3) | **après** | 27 décembre 2026 | elle retire 125 messages favorables et 61 « à regarder » de la proposition, prise seule |
| Les deux moitiés du bon côté de la médiane (section 2.3) | **après** | 27 décembre 2026 | des messages dont une moitié de la phrase aurait été fausse ; 60 % ou 70 % à la place de la médiane réduisait beaucoup les groupes |
| Aucun message net pour une licence ou une licence option santé (section 2.2) | **après** | 27 décembre 2026 | une même mention recevait plusieurs messages selon l'université |
| Aucun message net pour un lien « par famille » (section 2.2) | **après** | 27 décembre 2026 | le PASS favorable sur une liste partagée de 38 métiers de même poids |
| Au moins trois métiers distincts, sauf diplôme d'un seul métier (section 2.2) | **après** | 27 décembre 2026 | des métiers aux mesures identiques comptés deux fois |
| L'OCDE montrée, jamais exigée (section 3) | **après** | 27 décembre 2026 | elle ne confirme pas 532 messages nets sur 2 160 ; l'exiger en laisserait 416 et 1 212 |
| Coupures des deux réponses de chaque métier (section 4) | **après** | 27 décembre 2026 | les tiers des 1 010 métiers notés, et la coupure 0,40 déjà utilisée par la page d'un métier |
| Une cause « hors comparaison » pour les formations sans calcul propre (section 2.4) | **après** | 27 décembre 2026 | les trois causes du jury auraient été fausses pour un titre professionnel ou une formation voisine |
| Tests A et B (sections 5 et 6) | **avant leurs données, après le passé** | 27 décembre 2026 | l'écart passé des mêmes groupes sur l'emploi de la Dares, 2004 à 2024 ; aucune donnée de 2025 à 2027 |

### Ce dont cette version s'écarte

- **Version 0, section 7** (« Il ne change rien à ce que voient les élèves », tant que les tests ne le permettent pas) : ce que
  lisent les élèves change.
- **Version 2, section 2** (« Cinq niveaux, avec les mots d'aujourd'hui ») : les cinq mots quittent les écrans des formations.
- **Version 2, section 4** (cinq niveaux par profils frontières) : ces profils ne sont pas utilisés ici.
- **Version 2, section 7** (condition de remplacement : T1-p **et** T3 réussis) et **version 3, section 7, étape 5** (la même
  condition, rappelée) : le changement est fait **sans** que cette condition soit remplie. **T1-p est « non concluant ». T3 n'est pas
  réussi.** Cette condition visait le nouveau modèle, resté en ombre. Ce nouveau modèle ne remplace toujours rien : les trois
  messages relisent le score actuel des métiers, plus prudemment.

Refaire toute la règle avec d'autres poids centraux ne fera **jamais** dire que T3 est réussi. La plus grande part des messages gardés
vient de formations silencieuses par règle.

## 1. Ce qui est lu

1. **Le score d'une formation** : la moyenne pondérée des scores centraux (scénario S2, tels qu'ils sont publiés, au dixième) de ses
   métiers notés, arrondie au dixième. Les poids sont ceux des débouchés de la formation, ramenés à 1 sur les métiers notés. La
   variété des métiers, l'insertion et les compétences n'y entrent pas.
2. **La référence** : les formations de la dernière campagne qui ont leur propre calcul, une voix par formation. Une formation qui
   hérite, qui emprunte, ou qui est lue par la fiche d'une offre ou par une certification n'entre pas dans la référence. Elles sont
   13 278 aujourd'hui.
3. **Une place** : la part des formations de référence strictement en dessous, et la part strictement au-dessus. Une égalité ne
   compte ni en dessous ni au-dessus.

## 2. La règle

Chaque formation notée reçoit un message et un seul : `favorable`, `regarder`, `pas_net` ou `non_calcule`.

### 2.1 L'ordre

L'étape A dit si la formation est jugée. L'étape B donne un message net. L'étape C dit le reste.

### 2.2 Étape A : la formation n'est pas jugée (`non_calcule`)

La première cause qui s'applique est retenue, dans cet ordre :

1. `masters` : la filière Parcoursup est « Licence » ou « Licence_Las » ;
2. `apres_etudes` : les métiers viennent d'un lien « par famille » (classes préparatoires, PASS, écoles) ;
3. `peu_de_metiers` : moins de 3 métiers **distincts** sont notés, sauf si le diplôme est fait pour un seul métier (liste fermée
   `METIERS_DIPLOME`).

Deux métiers comptent pour un seul quand leurs cinq mesures sont égales : exposition, part d'usage qui aide, Cedefop, Métiers 2030 et
enquête BMO.

### 2.3 Étape B : un message net

Les quatre conditions sont **toutes** exigées :

1. **La place :** au moins 70 % des formations de référence sont strictement en dessous (côté `favorable`), ou strictement
   au-dessus (côté `regarder`).
2. **Les poids :** la formation reste à ce bout dans au moins 80 % de **2 000** tirages de poids. Les poids du métier (0,35 et 0,25)
   et ceux de la demande (0,50, 0,30 et 0,20) sont tirés ensemble, selon la loi de Dirichlet déjà utilisée par T3 (coefficient de
   variation 0,25 sur le plus grand poids), graine 2027. Chaque tirage reclasse toutes les formations.
3. **Les sources :** la formation reste à ce bout dans **chacune** de ces six lectures :
   - l'indice du LIFT à la place de l'exposition de l'OIT, par le rang ;
   - sans le Cedefop ;
   - sans Métiers 2030 ;
   - sans l'enquête BMO ;
   - sans la part d'usage qui aide (AEI) : sa moyenne pour tous les métiers ;
   - **sans arbitrage** : le Cedefop et Métiers 2030 gardés tous les deux, même là où la Dares avait écarté l'un des deux.

   Un métier dont la seule source de demande est retirée garde son score publié.
4. **Les deux moitiés :** au moins la moitié des formations de référence sont strictement moins bien placées pour **l'exposition brute** à
   l'IA générative (moyenne pondérée de `exposition`, à la quatrième décimale, plus bas est mieux), et au moins la moitié pour **la
   demande** (moyenne pondérée au dixième du terme de demande des métiers). Pour `regarder`, c'est l'inverse : au moins la moitié
   strictement mieux placées, pour chacune des deux.

La condition 4 rend vraie chaque moitié de la phrase lue par l'élève.

### 2.4 Étape C : tout le reste

- **`pas_net`**, avec la cause `milieu` quand la formation reste au milieu (ni l'un ni l'autre bout) dans au moins 80 % des 2 000
  tirages et dans les six lectures ; sinon avec la cause `partage`.
- **Une formation qui hérite** de son diplôme copie le message, la cause et la confirmation de ce diplôme.
- **Une formation voisine, une offre lue par sa fiche, une certification** ne reçoivent jamais de message net. Elles sont `non_calcule`,
  avec la première cause de l'étape A qui s'applique, sinon la cause `hors_comparaison`.
- **Une formation sans score** n'a pas de message : elle garde la raison déjà affichée.

### 2.5 Ce que la règle donne aujourd'hui

| Message | Formations | Assemblages de métiers |
| --- | --- | --- |
| `favorable` | 598 (4,5 %) | 10 |
| `regarder` | 1 562 (11,8 %) | 13 |
| `pas_net` | 3 355 (25,3 %) : 136 `milieu`, 3 219 `partage` | |
| `non_calcule` | 7 763 (58,5 %) : 3 521 `masters`, 2 624 `apres_etudes`, 1 618 `peu_de_metiers` | |

Un « assemblage » est une liste pondérée de métiers. Des formations du même diplôme partagent souvent le même.

**Les 23 assemblages nets, gelés :**

- **favorable (10) :** IFSI (344 formations), BUT génie biologique (83), BTS management économique de la construction (42), BTS travaux
  publics (32), BTS fluides-énergies-domotique option froid (31), BUT génie civil (30), BTS métiers des services à l'environnement
  (20), prothésiste dentaire (7), orthoprothésiste (6), podo-orthésiste (3) ;
- **regarder (13) :** BTS MCO (350), gestion de la PME (277), NDRC (250), support à l'action managériale (234), tourisme (118),
  transports et logistique (60), assurance (45) ; BUT TC (86), GEA (81), MLT (24), GACO (22), carrières juridiques (14) ; DEUST accueil
  en tourisme (1).

Ils sont écrits avec leurs métiers, leurs poids et leurs familles de métiers dans `docs/robustesse/messages-v62.json`, dont
l'empreinte est publiée avec celle de ce document.

## 3. L'OCDE : montrée, jamais décisive

L'indice de l'OCDE remplace l'exposition de l'OIT, par le rang, et la formation est replacée. Si elle quitte le bout de son message,
`ocde_confirme` est faux et la page le dit. Le message ne change pas. C'est un contrôle, comme dans la version 2, section 3.

## 4. Les deux réponses de chaque métier

Chaque métier noté de la liste d'une formation reçoit deux réponses :

- **exposition à l'IA générative** : « plus faible » sous 0,29 ; « proche » de 0,29 à moins de 0,40 ; « plus forte » à partir de 0,40 ;
- **besoins de recrutement** : « plus faibles » sous 47,2 ; « proches » de 47,2 à moins de 54,3 ; « plus forts » à partir de 54,3.

Ces coupures ne sont pas recalculées à chaque construction. Les changer demande une nouvelle version.

## 5. Test A : le message survit-il à de nouvelles données ?

**Quand :** à la première construction qui lit une nouvelle livraison d'une source du score d'un métier (OIT, AEI, Cedefop, Métiers
2030, BMO, LIFT, ou l'emploi de la Dares qui arbitre). Il est lu à chacune de ces constructions.

**Comment :** la règle de la section 2 est rejouée sans aucun changement. On compare avec `messages-v62.json` : 2 160 formations nettes
et 23 assemblages. Une formation qui a quitté Parcoursup sort du compte des formations, et leur nombre est publié. Un assemblage garde
son message quand **toutes** ses formations encore notées le gardent. S'il n'en a plus aucune, il compte comme non gardé.

- **Réussi :** au moins 90 % des formations nettes **et** au moins 21 des 23 assemblages gardent leur message, et aucune formation ne
  passe au message opposé.
- **Raté :** tout autre cas. Le site le dit. Chaque assemblage qui a bougé devient silencieux jusqu'à ce que son message tienne à deux
  constructions de suite. **Un deuxième échec de suite retire les deux messages nets partout.**

Ce test mesure la stabilité sur des données neuves. Il ne mesure pas la vérité du message.

## 6. Test B : les métiers se comportent-ils comme le message le dit ?

**Quand :** une seule fois, sur le premier fichier d'emploi de la Dares (séries longues par famille de métiers) qui contient 2027.

1. **Unité :** les 23 assemblages gelés, 10 contre 13, une voix par assemblage. Ils ne sont jamais réétiquetés, même si le test A en rend
   certains silencieux.
2. **Des métiers aux familles :** chaque métier est réparti sur ses familles professionnelles (FAP-2021, 228 familles, par ses codes ROME), au
   prorata de leur emploi moyen 2019-2021. Cette répartition est gelée dans `messages-v62.json`.
3. **Mesure :** croissance annuelle de l'emploi de chaque famille, en points de logarithme par an, de la moyenne 2022-2024 à la moyenne
   2025-2027 (écart des logarithmes, divisé par 3, fois 100). Une famille est comparable quand elle a au moins une année dans
   chaque période.
4. **G** = moyenne des 10 assemblages favorables moins moyenne des 13 assemblages « à regarder ». Une famille non comparable prend la
   croissance moyenne des autres.
5. **Incertitude :** les contributions à G, centrées sur la moyenne des 23 assemblages, sont sommées dans chacun des 22 domaines
   professionnels. L'erreur type est la racine de la somme de leurs carrés. Les bornes unilatérales à 95 % sont G moins et G plus le
   95ᵉ centile de la somme de ces contributions à signes tirés au hasard, 20 000 tirages, graine 2031.

**Verdict :**

- **confirmé :** la borne basse est au-dessus de 0 ;
- **réfuté :** la borne haute est en dessous de 1,0 ;
- **indécis :** tout le reste, ou moins de 80 % des familles lues qui sont comparables.

Si les bornes donnaient à la fois « confirmé » et « réfuté », le verdict serait « indécis ».

**Toujours écrit à côté du verdict :** l'écart passé des mêmes assemblages, +1,2 point par an de 2012-2014 à 2022-2024 (p = 0,13) et +1,1
de 2004-2006 à 2022-2024 (p = 0,05). Tant que la borne basse de G ne dépasse pas aussi +1,2, « confirmé » veut seulement dire « la
tendance passée a continué ».

**Sa faiblesse, dite d'avance :** sur six fenêtres passées de trois ans, l'erreur type allait de 1,0 à 2,2, médiane 1,4.

| Vrai écart | Confirmé | Réfuté | Indécis |
| --- | --- | --- | --- |
| 1,5 point par an | 27 % | 2 % | environ 70 % |
| 0 | 5 % | 17 % | 78 % |

**Conséquences :**

- **réfuté** retire les deux messages nets partout ;
- **indécis** garde la ligne « Nous n'avons pas encore pu vérifier ce message sur l'emploi des diplômés. » ;
- le jury propose de retirer les messages nets si le test est encore indécis le 31 décembre 2031. Cette date appartient au
  propriétaire : elle n'est pas gelée ici.

**Décrit, jamais décisif :** l'emploi des diplômés à 12 mois, la moitié « IA » et la moitié « demande » lues à part, et les lectures de la
Dares sur 2025 et 2026, dites « intermédiaires ».

## 7. Ce que cette règle ne sait pas

- **Si le message est vrai.** Un message stable n'est pas un message vrai.
- **Le côté favorable est mince :** 10 assemblages, et les IFSI font 58 % de ses formations. En donnant les mesures aux métiers au hasard
  (15 essais), la règle rend encore 3,4 % de messages favorables en moyenne, et jusqu'à 7,5 %. Le côté « à regarder » ressort
  davantage : 11,8 % contre 4,3 % en moyenne, au plus 10,5 %.
- **Le plus gros avertissement est contesté :** l'OCDE ne confirme pas celui du BTS MCO (350 formations).
- **Ce qui n'est pas compté :** les robots et les machines, les salaires, les conditions de travail, les budgets publics.

## 8. Alarmes de construction

La construction prévient le propriétaire, sans changer un message : un message net dont la confiance est sous 0,5 ou qui tient dans moins de
80 % de 200 tirages des codes ISCO ; un assemblage net qui entre ou qui sort ; la part des admis « à regarder » par type de bac.

## 9. Nombres gelés repris des versions 0 à 61

- **Loi des poids :** Dirichlet, coefficient de variation 0,25 sur le plus grand poids ; graine 2027.
- **Test de stabilité T3 :** 5 000 perturbations ; seuils 90 % et 1 %, inchangés, toujours ratés par le modèle publié ; 500 tirages communs
  et lecture affichée de la version 46 pour les classements A et B.
- **Classes A et B :** λ = 0,67 ; poids 0,60 et 0,40 ; une classe seule à partir de 70 % ; centiles 10, 30, 70 et 90 ; 2 000 tirages.
- **Graines :** 2027 pour les tirages exploratoires et ceux de la section 2 ; 2028, 2029 et 2030 restent celles des versions 50 et 61 ; 2031
  pour le test B.
- **Simulations conjointes :** 10 000 tirages (version 8), graine 2027.
- **E2 :** seuil `ln 0,9` sur 2031-2035 ; centiles 5, 25, 50, 75 et 95.
- **π :** loi de Dirichlet de concentration 5 (sensibilité 2 à 20).
- **Effet minimal détectable :** au-delà d'un gain de 15 %, non concluant (versions 0 et 3).
- **Placebos :** marge d'équivalence 0,12 point de logarithme.
- **Tendances préalables :** bornes de Rambachan et Roth avec M̄ = 1.
- **Critères de retrait :** ceux de la section 5 de la version 0, plus ceux des sections 5 et 6 de ce document.

La règle refaite avec d'autres poids centraux est publiée sur la page de méthode (60 reprises de 100 tirages, graine 5). Elle décrit la règle ;
elle ne décide de rien.

## 10. Ce que ce document n'autorise pas

Il n'autorise pas à changer une coupure, une lecture, une cause, un groupe ou une graine au vu d'un résultat ; à réétiqueter les 23
assemblages ; à dire que T3 est réussi ; à présenter le message comme une prévision, une chance ou une promesse d'emploi ; ni à
s'en servir pour trier ou filtrer des formations ou pour composer le Plan B. Un défaut trouvé ensuite demande une nouvelle version.
