# Robustesse 2035 — pré-enregistrement, version 2 : les décisions du propriétaire

Déposé le 7 décembre 2026 dans le dépôt public de SupCompass. L'empreinte SHA-256 de ce fichier est publiée sur la page
« Comment on calcule la robustesse 2035 » (`/robustesse`), à côté de celles des versions 0 et 1.

Cette version **s'ajoute** à la version 0 et à la version 1 : tout ce qu'elles fixent reste valable, sauf ce que la section 1
ci-dessous remplace. Elle enregistre les réponses du propriétaire, données le 7 décembre 2026, aux six décisions que la
section 6 de la version 0 laissait ouvertes. Elle fixe aussi, **avant tout calcul du nouveau modèle**, les règles qui en
découlent.

## 1. Les six décisions

| Décision ouverte (version 0, section 6) | Réponse du propriétaire | Ce qui est fixé |
| --- | --- | --- |
| 1. Le vocabulaire des probabilités | « Affiche des niveaux ainsi que cette info additionnel dans la bulle d'informations associée » | Section 2 |
| 2. L'OCDE et le LIFT dans l'exposition | « Fait entre LIFT et OCDE si cela a du sens sinon regarde comment les exploiter au mieux » | Section 3 |
| 3. La fin des quantiles forcés | « J'aimerais rester sur ces 5 niveaux tout en appliquant ton approche afin d'être le plus logique possible » | Section 4 |
| 4. La fin de « données insuffisantes » | « Ça me va » | Section 5 |
| 5. Les quatre profils d'entrée | « Je ne vois pas le lien avec la robustesse ? » | Section 6 |
| 6. La transition en ombre | « Ok très bien faisons une validation avant de remplacer » | Section 7 |

## 2. Ce qu'un élève lira (décision 1)

- **Le niveau reste la réponse.** Cinq niveaux, avec les mots d'aujourd'hui : « Très robuste », « Robuste », « Dans la
  moyenne », « Plus exposé(e) », « Très exposé(e) ».
- **La bulle d'informations (« i ») du niveau d'une formation** ajoute un seul chiffre : le taux d'emploi stable publié par
  InserSup pour ce diplôme (estimand E1a-p de la version 1), avec sa promotion et son nombre de sortants.
  - Phrase gelée : « Sur 100 diplômés sortis de cette formation, N étaient en emploi stable 18 mois après (InserSup, promotion
    AAAA). C'est un constat sur des diplômés passés, pas votre chance personnelle. »
  - Aucun chiffre publié : « Ce diplôme n'a pas de taux d'emploi stable publié. »
  - Le chiffre n'entre jamais dans le niveau. Il est montré à côté, comme la version 1 le prévoit.
- **Mots interdits partout :** « chance », « probabilité de réussite », « vous trouverez ». Un taux publié est toujours dit
  comme un constat sur une population passée.

## 3. L'OCDE et le LIFT (décision 2)

Ce qui a été mesuré, sur les 381 groupes ISCO-08 du site (version rm1-e, entrepôt du 6 décembre 2026) :

| Paire | Corrélation de rangs | Groupes à plus de 30 points de rang |
| --- | --- | --- |
| OIT – OCDE | −0,07 | 56 % |
| OIT – LIFT | 0,74 | 14 % |
| OIT – Eloundou (GPT-4) | 0,88 | 5 % |
| OIT – Felten | 0,84 | 8 % |
| OCDE – Eloundou | −0,18 | 59 % |
| OCDE – Felten | −0,34 | 60 % |

Et, pour le modèle publié :

- **Test de stabilité T3, exposition remplacée** (même niveau, métiers / formations) : OCDE 37 % / 59 % ; LIFT 52 % / 67 %.
- **Vérification du 29 novembre 2026 :** mélanger le LIFT à l'OIT n'améliore pas le lien avec la baisse des embauches des
  jeunes.

Décision qui en découle :

- **L'OCDE n'entre pas dans l'exposition.** Elle ne mesure pas la même chose que les quatre autres : son classement va même à
  l'inverse de deux d'entre elles. La moyenner avec l'OIT produirait un chiffre qui ne mesure rien. Elle reste un contrôle,
  publié à côté.
- **Le LIFT, Eloundou et Felten n'entrent pas dans le point central.** Ils vont dans le même sens que l'OIT, et les mélanger
  n'apporte rien de mesurable.
- **Leur désaccord avec l'OIT sert à élargir l'intervalle** (section 5) : c'est là qu'ils apportent quelque chose. Un métier
  sur lequel les quatre mesures s'accordent garde un intervalle étroit. Un métier sur lequel elles divergent reçoit un
  intervalle plus large, donc souvent deux niveaux.
- **Passage à l'échelle de l'OIT :** le rang de la valeur propre du métier dans chaque indice, puis le quantile
  correspondant de l'exposition de l'OIT, comme dans le test T3 (`index_ranks`). Felten est lu par rangs seulement.

## 4. Cinq niveaux par profils frontières gelés (décision 3)

Les niveaux ne sont plus découpés par quantiles forcés (10/20/40/20/10 %). Ils sont attribués par la méthode ELECTRE Tri-B,
avec quatre profils frontières gelés. Les parts de chaque niveau deviennent un résultat, publié chaque année, et non plus une
règle.

### 4.1 Critères et poids

- **Métier :** résistance à l'IA (IA) et demande (Dem), poids 0,35 et 0,25 renormalisés : 0,583 et 0,417.
- **Formation :** métiers visés (M) et diversité des débouchés (D), poids 0,60 et 0,15 renormalisés : 0,8 et 0,2.
- **Sens :** plus la valeur est haute, plus l'unité est robuste, pour chaque critère.

### 4.2 Profils frontières

- **Définition :** pour chaque critère j, quatre valeurs b1 < b2 < b3 < b4. Elles sont les 10ᵉ, 30ᵉ, 70ᵉ et 90ᵉ centiles du
  critère parmi les unités notées du modèle publié, scénario central.
- **Données :** l'entrepôt de la branche `main` au commit `6776df9` (modèles 2027.3 et 2027.9-f).
- **Gel :** ces valeurs sont calculées une fois, publiées avec leur empreinte, et ne bougent plus. Une nouvelle campagne ne les
  recalcule pas. Les changer demande une nouvelle version de ce document.

### 4.3 Règle d'affectation

- **Seuils :** pour chaque critère, indifférence q_j = 0,05 × (b4_j − b1_j) et préférence p_j = 0,15 × (b4_j − b1_j).
- **Concordance partielle** c_j(a, b) :
  - 1 si g_j(a) ≥ g_j(b) − q_j ;
  - 0 si g_j(a) ≤ g_j(b) − p_j ;
  - linéaire entre les deux.
- **Concordance globale :** C(a, b) = Σ w_j · c_j(a, b). Pas de veto.
- **Surclassement :** a surclasse b si C(a, b) ≥ λ, avec λ = 0,70.
- **Règle pessimiste :** a est comparé à b4, puis b3, b2, b1. Il reçoit le niveau juste au-dessus du premier profil qu'il
  surclasse. S'il n'en surclasse aucun : « Très exposé(e) ».
- **Règle optimiste :** a est comparé à b1, puis b2, b3, b4. Il reçoit le niveau juste en dessous du premier profil qui lui
  est strictement préféré. Si aucun ne l'est : « Très robuste ».

### 4.4 Lecture

Les deux règles donnent le même niveau quand l'unité est nettement placée. Elles diffèrent quand elle est à cheval sur un
profil : la page dit alors « Entre X et Y ». Une même valeur donne le même niveau d'une année sur l'autre.

## 5. Un intervalle à la place de « données insuffisantes » (décision 4)

Chaque critère reçoit une borne basse et une borne haute.

- **Scénarios :** l'enveloppe des trois scénarios (S1, S2, S3).
- **Exposition :** l'enveloppe des quatre mesures concordantes (OIT, LIFT, Eloundou, Felten), passées à l'échelle de l'OIT
  (section 3). Une mesure absente pour ce métier n'est pas comptée.
- **Source manquante :** un terme sans donnée prend toute sa plage, du 5ᵉ au 95ᵉ centile des unités notées.
- **Liens moins sûrs** (passage par les grands groupes, liens par le nom) : l'enveloppe sur tous les codes ISCO-08 du métier.

Le niveau affiché :

- la borne basse de chaque critère, avec la règle pessimiste, donne le niveau le plus bas ;
- la borne haute, avec la règle optimiste, donne le niveau le plus haut ;
- un seul niveau quand les deux sont égaux, sinon « Entre X et Y » ;
- s'ils couvrent les cinq niveaux, la page écrit « Tous les niveaux sont possibles », avec la raison (`manque`).

Une unité sans aucun débouché lu (aucun métier, ni direct, ni par poursuite, ni par famille) n'a pas de critère : elle reste
sans niveau, avec sa raison. C'est le seul cas.

## 6. Les profils d'entrée (décision 5)

**Le lien avec la robustesse.** La version 0 voulait estimer l'emploi après une formation **selon qui y entre** (bac général
avec ou sans mention bien, bac technologique, bac professionnel). Deux élèves de la même formation n'ont pas les mêmes taux de
sortie en emploi stable. Un seul chiffre par formation mélange les deux.

**Ce que permettent les données publiques.** InserSup ne publie pas le bac d'origine des diplômés. Son fichier ne découpe que
par genre, nationalité et régime d'inscription, et la copie lue n'a que les lignes « ensemble ». Aucun profil d'entrée ne peut
donc être estimé.

**Décision fixée :** E1a-p reste par diplôme, sans profil d'entrée. Si le SIES répond à la demande gratuite envoyée (profession
et origine scolaire des diplômés), une version suivante le dira. Celle-ci n'est jamais modifiée.

## 7. L'ombre et la validation (décision 6)

- **Calcul en ombre :** le nouveau modèle (sections 3 à 5) est calculé à chaque construction, à côté du modèle publié. Seule
  la page de méthode le lit. Un élève ne voit rien de nouveau.
- **Ce qui est publié sur la page de méthode :** les parts de chaque niveau, la part des unités « Entre X et Y », et le
  tableau croisé ancien niveau × nouveau niveau.
- **Condition de remplacement :** T1-p réussi (version 1, section 4) **et** T3 réussi sur le nouveau modèle.
- **T3 sur le nouveau modèle :** mêmes perturbations, même critère (au moins 90 % même niveau, au plus 1 % à deux niveaux,
  moitié moins de changements que la référence). Le niveau comparé est celui de la règle pessimiste sur le point central. La
  part des intervalles inchangés est publiée à côté.
- **Si T1-p est non concluant :** le modèle publié reste en place. Le nouveau modèle reste en ombre, et la page le dit.

## 8. Nombres gelés repris des versions 0 et 1

Les valeurs suivantes ne changent pas :

- **Test de stabilité T3 :** 5 000 tirages, graine 2027, coefficient de variation 25 % du plus grand poids.
- **Critère de T3 :** au moins 90 % des unités dans la même classe, au plus 1 % à deux classes d'écart.
- **Garde-fou :** recalcul des scores publiés à 0,15 point près.
- **Placebos :** marge d'équivalence 0,12 point de logarithme.
- **Tendances préalables :** bornes de Rambachan et Roth avec M̄ = 1.
- **Critères de retrait :** ceux de la section 5 de la version 0.

## 9. Ce que ce document n'autorise pas

Comme les versions 0 et 1, il ne change rien à ce que voient les élèves. Le modèle publié reste la version 2027.3 / 2027.9-f,
jusqu'à la réussite des tests de la section 7.
