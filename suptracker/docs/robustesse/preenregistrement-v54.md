# Robustesse 2035 — pré-enregistrement, version 54 : les liens entre formations et métiers validés par le propriétaire

Figé le 16 décembre 2026 sur la décision du propriétaire (« Figer le 54 »).

Cette version **s'ajoute** à la version 0 et aux versions 1 à 53. Les fichiers des versions précédentes ne sont pas réécrits.

Le propriétaire l'a demandée le 16 décembre 2026 : « Préparé le travail aussi de lien avec les métiers des formations : toutes les
écoles d'ingénieurs et de commerce, des DCG, des diplômes paramédicaux et de 31 % des masters », puis, après avoir renvoyé la
table consolidée de trois relectures, « rédige le pré-enregistrement 54 avec ces cinq règles ». La version 51 dit qu'un lien
nouveau passe par une version à part, qui dit si la projection est refaite.

## 0. Journal des écarts

| Élément | Avant ou après lecture | Date | Ce qui avait été vu |
| --- | --- | --- | --- |
| Les routes qui ont produit les liens proposés (section 2) | **après** | 16 décembre 2026 | une étude de faisabilité : pour chaque route, le nombre de formations et de sortants reliés ; la précision jugée à l'œil sur des échantillons (écoles d'ingénieurs 14 sur 15, écoles de commerce 12 sur 15, masters 15 sur 15, diplômes d'État et DCG 12 sur 12) ; la route par le nom de l'école dans le RNCP écartée (8 bonnes sur 15) |
| Les cinq règles de lecture de la table validée (section 3) | **après** | 16 décembre 2026 | la table consolidée du propriétaire et ses comptes : 538 lignes, 305 « Oui », 233 « Non » ; 4 519 formations reliables, 505 à reprendre ; aucune projection faite avec ces liens |
| La règle de niveau (section 3, règle 3) | **après** | 16 décembre 2026 | la même table, où elle est déjà appliquée par les relectures |
| Le poids égal de chaque code (section 3, règle 4) | **après** | 16 décembre 2026 | le conseil des relectures de ne pas répartir à parts égales, sans source publique d'autres poids |
| La projection est refaite une fois avec les liens nouveaux (section 6) | avant | 16 décembre 2026 | la décision est prise ici, quel que soit le résultat de la version 53 |

## 1. Ce qui est concerné

- Les formations de la campagne de la version 51 qui n'ont **aucun lien** vers une famille de métiers (`π` vide) : toutes les
  écoles d'ingénieurs et de commerce, les DCG, les diplômes d'État paramédicaux et une partie des masters.
- Les liens existants (versions 28 et 31) ne changent pas.

## 2. Les liens proposés

Chaque formation sans lien a reçu au plus un lien proposé, par la **première** de ces routes qui lui donne au moins une famille :
R0, les codes métiers du site (titre du métier) ; R1, la fiche Onisep du diplôme national ; R2, les fiches Onisep de
l'établissement (même UAI) ; R3, la fiche RNCP nationale du titre ; R4, le repli sur la discipline ; puis les règles annexes (CMI,
écoles d'art, IEP, licences professionnelles). Ces liens ont été réunis dans `docs/robustesse/liens-v52-a-valider.xlsx`, une ligne
par titre national, par établissement (UAI), par mention de master, par repli ou par règle annexe.

## 3. Les cinq règles de lecture de la table validée

La table validée est `data/sources/liens-v52-verifies.xlsx` (consolidation de trois relectures par le propriétaire, 16 décembre
2026), gelée par son empreinte SHA-256. Elle est lue par les noms exacts de ses feuilles et de ses colonnes ; un nom qui manque
arrête le calcul.

1. **Ligne « Oui ».** Les codes ROME proposés sont gardés tels quels. Les « pistes complémentaires » ne sont pas lues.
2. **Ligne « Non » dont le type de correction est « Codes ROME à corriger » (seul ou avec « Code ROME invalide à corriger ») ou
   « filtrer les familles par niveau ».** Les codes de la colonne « Codes justes (ROME v3) » remplacent ceux proposés.
3. **Règle de niveau.** Une formation n'est reliée qu'aux familles de la colonne « Familles FAP-2009 cibles (règle de niveau
   Dares) » de sa ligne. Chacune doit être atteinte par au moins un des codes de la ligne dans la table officielle ROME → FAP-2009 de
   la Dares (version 28) ; une famille cible qu'aucun code n'atteint est écartée et comptée. Une ligne dont aucune famille cible
   n'est atteinte reste sans lien.
4. **Poids.** Chaque code ROME pèse autant que les autres ; à l'intérieur, chaque code FAP-2009 gardé par la règle 3 pèse autant
   (version 31) ; les poids sont sommés par famille. Les relectures conseillent de ne pas répartir à parts égales, mais aucune donnée
   publique ne donne d'autres poids (InserSup ne publie pas la profession) : la page le dit comme une limite. Un code signalé « à
   pondérer faiblement » garde le même poids, et il est compté.
5. **Ce qui reste sans lien.** Les lignes « Non » dont le type de correction contient « Séparer les formations ou niveaux »,
   « Rattacher chaque formation à son titre exact » (les replis sur la discipline), « Vérifier le diplôme lu » ou « Codes à
   préciser (pas de consensus) » restent **sans lien**, de même que les propositions de la feuille « Sans lien », qui ne sont pas
   validées. Leur nombre et leurs sortants sont publiés par type. Elles pourront entrer plus tard par une nouvelle version, après la
   validation du propriétaire (fichier `liens-v54-a-reprendre.xlsx`, à renvoyer sous le nom `liens-v54-reprises.xlsx`).

Mesuré sur la table, avant toute projection : 2 286 formations gardent leur lien tel quel, 474 le gardent avec la règle de niveau,
1 759 prennent les codes justes, 505 restent sans lien (écoles à séparer 255, replis 178, masters sans accord 71, un titre national),
et 56 propositions « Sans lien » attendent la validation.

## 4. Les types corrigés

- Neuf « DN MADE mention animation » étaient rangés avec les BPJEPS : ils prennent le type des DN MADE.
- Les années préparatoires et les diplômes d'établissement restés sans aucune source deviennent « sans sortie » : leurs élèves
  poursuivent leurs études, comme ceux des prépas (version 28).

## 5. La répartition `π` et la loi

- `π` d'une formation reliée par cette version suit les règles 3 et 4. La concentration de la loi de Dirichlet reste 5
  (version 51).

## 6. La projection refaite

- La projection de la version 53 est refaite **une fois**, avec les liens nouveaux et les mêmes règles : même graine 2027, mêmes
  lois, mêmes sensibilités, mêmes indices de Sobol.
- Elle lit l'entrepôt courant au moment du calcul, épinglé dans le script par son étiquette et son empreinte, comme les versions 51
  à 53.
- Le calcul s'arrête sans rien écrire si un champ bouge hors de cette liste : `π` et la liste des formations reliées, les types de
  la section 4, et ce qui en découle (sortants vers chaque famille, stock, tension et leurs sensibilités ; perspective, E2 et indices
  de Sobol des formations nouvellement reliées ; comptes par type). Un calcul arrêté est gardé à part avec son empreinte.
- La projection de la version 53 reste publiée. La page montre les deux, et celle de la version 54 devient la référence.

## 7. Ce qui est publié

- La part des sortants reliés avant et après, par type de formation.
- Le nombre de formations et de sortants par règle (1, 2, 3, 5), et les familles cibles écartées par la règle 3.
- La limite de la règle 4 et le nombre de codes « à pondérer faiblement ».
- Sur la page de méthode seulement. Rien ne change sur les pages des élèves.

## 8. Nombres gelés repris des versions 0 à 53

- **Simulations conjointes :** 10 000 tirages (version 8), graine 2027.
- **Test de stabilité T3 :** 5 000 perturbations ; graine 2028 pour le T3 du jour (version 50).
- **E2 :** seuil `ln 0,9` sur 2031-2035 ; centiles 5, 25, 50, 75 et 95.
- **π :** loi de Dirichlet de concentration 5 (sensibilité 2 à 20).
- **Effet minimal détectable :** au-delà d'un gain de 15 %, non concluant (versions 0 et 3).
- **Placebos :** marge d'équivalence 0,12 point de logarithme.
- **Tendances préalables :** bornes de Rambachan et Roth avec M̄ = 1.
- **Critères de retrait :** ceux de la section 5 de la version 0.

## 9. Ce que ce document n'autorise pas

Il ne change rien à ce que lisent les élèves. Il n'autorise pas à choisir une route, un lien, un code ou une famille au vu de la
projection, ni à refaire la projection plus d'une fois.
