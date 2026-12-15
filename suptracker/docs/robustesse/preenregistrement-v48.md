# Robustesse 2035 — pré-enregistrement, version 48 : la stabilité du chiffre d'emploi affiché sur la fiche formation

Déposé le 15 décembre 2026 dans le dépôt public de SupCompass. L'empreinte SHA-256 de ce fichier est publiée sur la page
« Comment on calcule la robustesse 2035 » (`/robustesse`), à côté de celles des versions 0 à 47.

Cette version **s'ajoute** à la version 0 et aux versions 1 à 47. Le propriétaire a décidé le 15 décembre 2026 d'afficher la « version observée »
sur la fiche formation (« Coder cette version »), puis a demandé qu'elle passe un test de stabilité (« N'oublie pas de passer le
test de stabilité »). Les fichiers des versions précédentes ne sont pas réécrits.

## 0. Journal des écarts

| Élément | Avant ou après lecture | Date | Ce qui avait été vu |
| --- | --- | --- | --- |
| Test de stabilité du chiffre publié (sections 2 et 3) | **avant** | 15 décembre 2026 | les promotions publiées par source (InserSup : promotions seules 2019 à 2024 ; InserJeunes BTS : cumuls 2018-2019 à 2023-2024) ; aucun écart entre deux promotions n'a été calculé |
| Couverture des fourchettes estimées (section 4) | **après** | 15 décembre 2026 | les tests déjà faits des versions 12 à 14, cités sans être refaits |

## 1. Ce qui est affiché, et pourquoi le test T3 ne s'applique pas

La « version observée » n'affiche aucune classe de robustesse. Sur la fiche formation, elle affiche :

1. **un chiffre d'emploi** : la part des sortants en emploi stable (InserSup), ou en emploi salarié pour un BTS (InserJeunes), tel
   que l'échelle de confiance de la version 14 le donne ;
   - niveau A : le chiffre publié de la formation (licence : celui de ses sortants de licence ; le chiffre « avec un master de
     l'université » est affiché à côté) ;
   - niveaux C, D et E : une fourchette estimée, avec sa confiance ;
2. **la part qui va au bout** (licence : par université et discipline ; BUT, BTS, IFSI, formations sociales, DCG, master : un taux
   national), quand elle existe.

Le test T3 (version 16) juge la stabilité d'une **classe**. Aucune classe n'est affichée : T3 ne s'applique pas. Le risque propre à
cette version est autre : qu'un chiffre publié d'une seule promotion change beaucoup d'une promotion à l'autre, et qu'un élève lise
comme un trait durable de la formation ce qui n'est que le hasard d'une promotion. C'est ce que mesure la section 2.

## 2. Le test S1 : un chiffre publié est-il stable d'une promotion à l'autre ?

**Formations testées.** Toutes les formations de la campagne en cours dont le chiffre affiché est publié (niveau A de la
version 14).

**Le chiffre de la promotion précédente.** Les règles de la version 11 sont appliquées à nouveau, à l'identique, avec une seule
différence : dans chaque groupe de lignes qu'elles lisent (une licence d'une université, un master, un BUT d'une spécialité, un
diplôme d'une école), on retire la promotion utilisée et toutes les promotions plus récentes, ainsi que les promotions cumulées.
L'horizon est fixé à celui du chiffre affiché.

- **InserSup :** la promotion seule précédente publiée au même horizon (en général l'année d'avant).
- **Licence :** le chiffre testé est celui des sortants de licence (celui qu'affiche la case « Emploi stable »). Le chiffre
  « avec un master de l'université » est testé à part, de la même façon, sur les masters qui ont une promotion précédente.
- **BTS (InserJeunes) :** le cumul publié qui ne recoupe pas le cumul affiché (2021-2022 pour 2023-2024), même établissement, même
  libellé, même voie (lycée ou apprentissage), même horizon. Un BTS dont le cumul précédent est publié à un autre horizon n'est pas
  testé.
- **Une formation sans promotion précédente** (le BUT, qui n'a qu'une promotion publiée ; un chiffre masqué ; une ligne en
  plusieurs exemplaires) **n'est pas testée** ; elle est comptée et nommée par groupe.

**L'écart.** Δ = chiffre affiché − chiffre de la promotion précédente, en points de pourcentage, sans pondération (une formation
compte pour une).

**La règle, par groupe** (BTS, licence, licence avec master, écoles) :

- **S1a :** au moins 80 % des formations testées ont |Δ| ≤ 10 points ;
- **S1b :** au plus 5 % des formations testées ont |Δ| > 20 points ;
- **S1c :** au moins 50 formations testées ; sinon le groupe est « non concluant ».

Pourquoi ces seuils : 10 points, c'est un élève sur dix ; 80 % est le niveau des fourchettes estimées de l'échelle (version 12) ;
20 points, c'est un écart qui change la lecture d'une formation.

## 3. Ce que la règle décide pour l'affichage

- **Groupe qui réussit S1a et S1b :** le chiffre publié s'affiche seul (« 28 % »), avec la promotion et l'horizon.
- **Groupe qui échoue, ou non concluant :** le chiffre publié s'affiche **avec celui de la promotion précédente** quand il existe
  (« entre 24 % et 31 % selon la promotion ») ; sinon seul, avec « une seule promotion publiée ».
- **BUT :** une seule promotion publiée ; le chiffre s'affiche avec « une seule promotion publiée, chiffre provisoire ».
- Le résultat (taux par groupe, nombre de formations testées et non testées, répartition des écarts) est imprimé sur la page
  technique `/robustesse/technique`.

## 4. Les chiffres estimés (niveaux C, D et E)

Ils s'affichent toujours en fourchette, jamais en chiffre seul. Leur couverture hors échantillon a déjà été mesurée par les versions
12 à 14 (BTS 0,799 ; BUT 0,801 ; écoles 0,875 ; licence 0,939 pour une fourchette à 80 %) ; elle est citée, pas refaite. Le niveau
D attend sa confirmation (Céreq, Génération 2021).

## 5. Contrôles

- Un red team recalcule S1 sur des données fabriquées dont la réponse est connue, et des mutants (seuils, horizon, promotion
  cumulée, promotion la plus récente gardée) doivent être pris.
- Le calcul sur les vraies données est fait **une seule fois**, après le dépôt de ce fichier ; son résultat est écrit dans
  `docs/robustesse/observee-stabilite.json`, avec l'empreinte de ce fichier.

## 6. Ce que cette version reprend sans le changer

- **Version 0 :** T3 à 5 000 tirages, graine 2027, critères de retrait de sa section 5 ; inchangés, et sans objet ici (aucune
  classe affichée).
- **Placebos :** marge d'équivalence 0,12 point de logarithme.
- **Tendances préalables :** bornes de Rambachan et Roth avec M̄ = 1.
- **Version 14 :** l'échelle de confiance et ses fourchettes, telles qu'elles sont stockées.
- S1 ne tire rien au hasard : aucune graine.

## 7. Ce que ce document n'autorise pas

Il n'autorise pas à changer les seuils, les groupes ou la définition de la promotion précédente au vu du résultat, ni à refaire le
calcul une fois publié. Il n'affiche aucune classe et n'ouvre pas la porte de la version 2. Un autre essai est une nouvelle version.
