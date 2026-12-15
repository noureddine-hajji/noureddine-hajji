# Robustesse 2035 — pré-enregistrement, version 45 : juger le stock contre des méthodes simples et sur sa dérive

Déposé le 15 décembre 2026 dans le dépôt public de SupCompass. L'empreinte SHA-256 de ce fichier est publiée sur la page
« Comment on calcule la robustesse 2035 » (`/robustesse`), à côté de celles des versions 0 à 44.

Cette version **s'ajoute** aux versions 0 à 44. Elle change la règle qui décide si le critère du stock du module 3.4 est atteint,
sur décision du propriétaire le 15 décembre 2026 (« Figer A D et C »), après lecture des résultats des versions 39, 43 et 44. Le
critère « 10 % près pour 80 % des familles » reste calculé et publié, à titre d'information : il ne décide plus. Les fichiers des
versions 39, 43 et 44 ne sont pas réécrits. Tout reste en ombre : la porte de la version 2 est fermée (version 26). Rien de ce que lit
un élève ne change.

## 0. Journal des écarts

| Élément | Avant ou après lecture | Date | Ce qui avait été vu |
| --- | --- | --- | --- |
| La règle d'acceptation du stock devient A (comparaison à deux méthodes simples) et D (dérive), au lieu de « 10 % près pour 80 % des familles chaque année » (version 27, écart au cahier des charges, section 3.4) | après lecture | 15 décembre 2026 | les parts de familles à 10 % près en 2024 : version 39, 43 % ; version 43, 48 % ; version 44, 42 % (47 % sur l'emploi lissé) ; emploi de 2015 gardé, 37 à 40 % ; tendance 2005-2015, 63 à 68 % ; croissance de « Les métiers en 2030 », 58 % (calcul de diagnostic) ; aucune erreur moyenne pondérée, aucune erreur signée par année, aucun intervalle par tirage de domaines n'a été calculé |
| La part de l'emploi à 10 % près (C) publiée à côté | après lecture | 15 décembre 2026 | rien de plus que la ligne précédente |

Tout ce que cette version mesure sur 2015-2024 est donc **exploratoire**. Seul le jugement sur une année jamais lue (section 5)
est **confirmatoire**.

## 1. Pourquoi changer la règle

- Le critère de la version 27 demande que 80 % des familles restent à 10 % près pendant neuf ans. L'emploi d'une famille vient d'une
  enquête par sondage et bouge d'environ 2 % par an de lui-même : même une méthode qui suit bien les familles le rate. La tendance
  passée, souvent la meilleure méthode simple, n'atteint que 63 à 68 %.
- La norme en prévision juge un modèle **par rapport à des méthodes simples** sur la même période (règle A), en pondérant par
  l'emploi pour que les petites familles bruitées pèsent moins (lecture C).
- Le rôle du stock dans le module 3.4 est de vérifier que l'addition « entrées moins sorties » ne dérive pas : la règle D teste que
  l'erreur reste centrée et ne grandit pas avec l'horizon.

## 2. Ce qui est jugé

- **Le module :** la reconstitution de la version 39, celle que la projection utiliserait : `N[r, t + 1] = N[r, t] × (1 − d[r]) +
  postes[r] / 11`, en personnes, partant de l'emploi Dares de 2015, flux de « Les métiers en 2030 », `η` à sa moyenne nulle, lue sur
  l'emploi **observé** (pas lissé). Mêmes 81 familles, même série et même passage que la version 28.
- **Les deux méthodes simples (repères de la version 39, inchangés) :**
  - **P, emploi gardé :** `N[r, t] = E[r, 2015]` ;
  - **T, tendance :** `N[r, t] = E[r, 2015] × exp(g[r] × (t − 2015))`, `g[r] = ln(E[r, 2015] / E[r, 2005]) / 10`.
- **Années :** 2016 à 2024 (horizons 1 à 9) ; 2015 est le point de départ commun.
- **Lues à côté, à titre d'information :** les mêmes mesures pour la reconstitution de la version 44 (flux de « Les métiers en 2022 »)
  et pour celle de la version 43 (emploi lissé, avec ses propres repères : emploi lissé de 2015 gardé, tendance lissée 2006-2015).
  Elles ne décident rien.

## 3. Les mesures, fixées avant tout calcul

- **Erreur d'une famille :** `e[r, t] = ln(N[r, t] / E[r, t])`, l'écart en logarithme (signé).
- **Poids :** `w[r] = E[r, 2015] / Σ E[2015]`, connus au départ et fixes.
- **Score d'une méthode :** `S = (1 / 9) × Σ_t Σ_r w[r] × |e[r, t]|`, la moyenne sur 2016-2024 de l'erreur absolue pondérée.
- **Intervalles :** 5 000 tirages, graine 2027, par **domaine professionnel** (la lettre du code de la famille : on tire les domaines
  avec remise, chaque domaine apporte toutes ses familles ; les poids sont renormalisés dans chaque tirage). Intervalle à 90 % =
  quantiles 5 % et 95 % des tirages.

## 4. La règle d'acceptation (exploratoire sur 2015-2024)

Le critère du stock est **atteint** quand A1, A2, D1 et D2 le sont tous.

- **A1, meilleur que l'emploi gardé :** le rapport `S_module / S_P` a sa borne haute (95 %) **sous 1**.
- **A2, pas nettement pire que la tendance :** le rapport `S_module / S_T` a sa borne haute (95 %) **au plus 1,15** (marge de
  non-infériorité : 15 % d'erreur en plus tolérés pour un modèle à flux qui sait suivre des scénarios, ce que la tendance ne sait pas).
- **D1, centré :** la **médiane pondérée** (poids `w`) des erreurs signées de 2024, `m_2024`, vérifie `|m_2024| ≤ 0,05`.
- **D2, sans dérive :** la pente `β` de la droite des moindres carrés de `m_t` (médiane pondérée de chaque année) sur l'horizon
  `h = 1 … 9` vérifie `|β| ≤ 0,01` par an **et** son intervalle à 90 % contient 0.
- **Publiés, sans décider :**
  - **C :** pour chaque année et chaque méthode, la part de l'emploi observé de l'année (poids `E[r, t]`) dans les familles à 10 %
    près ;
  - le critère de la version 27 (part des familles à 10 % près, chaque année) ;
  - les scores, rapports, médianes et pentes avec leurs intervalles.
- **Une seule tentative :** ni autre marge, ni autre poids, ni autre distance, ni autre méthode simple ne sera essayé sur ces années.
  Un autre essai serait une nouvelle version.

## 5. Le jugement confirmatoire

- **Quand :** au premier entrepôt dont la série d'emploi Dares par famille contient une année après 2024 (la première, `a`).
- **Comment :** la même reconstitution, prolongée d'un pas avec le même flux, et les mêmes méthodes P et T prolongées, jugées sur
  l'année `a` seule (horizon `a − 2015`) : A1 et A2 sur l'erreur absolue pondérée de cette année ; D1 sur `m_a` ; D2 sur la pente de
  `m_t` de 2016 à `a`. Mêmes seuils, mêmes poids, 5 000 tirages par domaine, **graine 2028**.
- **Ce qu'il décide :** atteint, le critère du stock est accepté (confirmatoire) ; raté, il ne l'est pas, quoi qu'ait dit la lecture
  exploratoire. Le résultat est écrit une fois et n'est jamais recalculé.
- **Si la Dares transmet les flux observés** (demande du 15 décembre 2026) : leur emploi dans la reconstitution est une nouvelle
  version ; elle reprendra ces règles A et D telles quelles.

## 6. Le calcul

- Fait **une fois**, par un script : il refait d'abord la lecture de la version 39 et doit retrouver exactement ses parts publiées et
  celles de ses deux repères, sinon il s'arrête sans rien écrire.
- Écrit dans `docs/robustesse/stock-criteres-v45.json`, avec l'empreinte de ce document ; son empreinte dans son propre commit.
- La page de méthode publie A, D et C pour le module et les deux méthodes simples, le verdict, et les lectures des versions 43 et 44
  à titre d'information.

## 7. Nombres gelés repris des versions 0 à 44

- **Test de stabilité T3 :** 5 000 tirages, graine 2027 (graine 2028 pour le T3 confirmatoire des versions 6 et 26).
- **Simulations conjointes :** 10 000 tirages (version 8), graine 2027.
- **Effet minimal détectable :** au-delà d'un gain de 15 %, non concluant (versions 0 et 3).
- **Version 16 :** λ = 0,67 ; poids 0,60 et 0,40 ; une classe seule à partir de 70 %.
- **Version 26 :** la porte vers la version 2 ne s'ouvre que par le T3 confirmatoire (A, sinon B, sinon fermée).
- **Versions 27 à 44 :** inchangées, sauf le rôle du critère « 10 % près, 80 % des familles, chaque année de 2015 à 2024 », qui reste
  calculé et publié mais ne décide plus.
- **Placebos :** marge d'équivalence 0,12 point de logarithme.
- **Tendances préalables :** bornes de Rambachan et Roth avec M̄ = 1.
- **Critères de retrait :** ceux de la section 5 de la version 0.

## 8. Ce que ce document n'autorise pas

Il ne change rien à ce que voient les élèves, n'ouvre pas la porte de la version 2 et ne calcule aucune projection 2035 tant qu'elle
est fermée. Le module 3.4 accepté par la lecture exploratoire reste marqué « exploratoire » jusqu'au jugement confirmatoire.
