# Robustesse 2035 — pré-enregistrement, version 52 : les masters absents de la dernière session MonMaster

Déposé le 16 décembre 2026 dans le dépôt public de SupCompass. L'empreinte SHA-256 de ce fichier est publiée sur la page
« Comment on calcule la robustesse 2035 » (`/robustesse`), à côté de celles des versions 0 à 51.

Cette version **s'ajoute** à la version 0 et aux versions 1 à 51. Elle ne change aucune règle : elle corrige une erreur de code
trouvée par une relecture du calcul unique de la version 51, comme la version 30 l'a fait pour la version 29. Les fichiers des
versions précédentes ne sont pas réécrits.

Rien de ce que lit un élève ne change : la projection n'est publiée que sur la page de méthode.

## 0. Journal des écarts

| Élément | Avant ou après lecture | Date | Ce qui avait été vu |
| --- | --- | --- | --- |
| Un master absent de la dernière session MonMaster a zéro candidat à partir de l'année qui suit sa dernière session | **après** | 16 décembre 2026 | le résultat de la version 51 (SHA-256 `e3bdf60181957a05c4d1cec5be725e31f41d6b26948e8778a765d7a1feb76750` et `404877342db94516a00a1379697c3615d1018bed3a192e40c091fca6e7dd40f0`) ; une remarque de relecture : le code donnait à chaque master la dernière session de MonMaster (2026), même quand il en était absent, et y plaçait les candidats de sa propre dernière session ; compté ensuite sur l'entrepôt du calcul : 786 masters ont leur dernière session en 2024, 1 807 en 2025, 7 467 en 2026 |

Aucun autre nombre n'a été recalculé avant ce dépôt.

## 1. L'erreur et sa correction

- La première précision d'écriture de la version 51 dit : une formation absente de la dernière campagne publiée garde 0 candidat
  cette année-là et ensuite. Le code ne l'appliquait pas aux masters : il prenait la dernière session **de la source** (2026) comme
  dernière campagne de chaque master, prolongeait ses candidats jusqu'à 2026 et y plaçait le nombre de sa propre dernière session.
  Un master vu pour la dernière fois en 2024 ou en 2025 avait donc des candidats en 2026, puis une projection à partir de 2027.
- La correction, qui précise la première précision : la dernière campagne d'une formation est **sa propre** dernière campagne
  publiée (Parcoursup : la dernière campagne, toutes les formations lues y sont ; MonMaster : la dernière session de son code).
  Elle garde le nombre de candidats de cette campagne (un 0 publié reste 0, version 35). À partir de l'année qui suit, et jusqu'à
  2034, elle a 0 candidat : pas de candidats prolongés, pas de projection.
- Les années publiées avant gardent leurs candidats, et la deuxième précision de la version 51 (une année manquante entre deux
  campagnes publiées prend la valeur publiée d'avant) ne change pas.
- Le résumé des sortants par type de la version 39 (`sortants_par_type`) n'est pas touché : c'est la quantité publiée par la
  version 39, recopiée telle quelle.

## 2. Le premier résultat, gardé à part

- Les deux fichiers du calcul de la version 51 sont gardés tels quels sous les noms
  `docs/robustesse/demande-offre-projection-v51-code-fautif.json` et
  `docs/robustesse/demande-offre-projection-formations-v51-code-fautif.json`, avec leurs empreintes. Aucune page ne les lit comme
  résultat ; la page de méthode dit qu'ils existent et pourquoi.
- Le calcul de la version 51 est refait **une fois**, en entier, avec les mêmes graines, les mêmes lois et le même entrepôt
  (`entrepot-2026-12-15-587b73b2c012`), dans `docs/robustesse/demande-offre-projection.json` et
  `docs/robustesse/demande-offre-projection-formations.json`, leurs empreintes dans leur propre commit.
- **Ce qui peut changer**, et rien d'autre : pour chaque famille, le stock (`stock`), le niveau de tension (`niveau_tension`) et sa
  variation (`variation_tension`) ; dans les sensibilités, le stock médian de 2035 (`stock_2035_median`) et la variation médiane de
  la tension en 2035 (`variation_tension_2035_mediane`) ; et les champs qui nomment la version (`preenregistrement`, `version`,
  `precisions`). L'emploi, E2, le choc de l'IA, la tendance, les indices de Sobol, les contrôles, les calibrages et tout le fichier
  des formations doivent être identiques au premier calcul ; un écart ailleurs arrête tout, et le résultat n'est pas publié.

## 3. Nombres gelés repris des versions 0 à 51

- **Simulations conjointes :** 10 000 tirages (version 8), graine 2027 ; Sobol 2 048 points, 200 rééchantillonnages, seuil 90 %.
- **Test de stabilité T3 :** 5 000 perturbations ; graine 2028 pour le T3 du jour, 2029 pour le T3 de contrôle (version 50).
- **E2 :** seuil `ln 0,9` sur 2031-2035 ; centiles 5, 25, 50, 75 et 95.
- **Stock :** poids égaux 0,5 et 0,5 en logarithme (version 46).
- **π :** loi de Dirichlet de concentration 5 (sensibilité 2 à 20).
- **Indice de confiance :** ceux de la version 50, inchangés.
- **Effet minimal détectable :** au-delà d'un gain de 15 %, non concluant (versions 0 et 3).
- **Placebos :** marge d'équivalence 0,12 point de logarithme.
- **Tendances préalables :** bornes de Rambachan et Roth avec M̄ = 1.
- **Critères de retrait :** ceux de la section 5 de la version 0.

## 4. Ce que ce document n'autorise pas

Il ne change rien à ce que lisent les élèves. Il ne change aucune loi, aucun poids, aucun seuil, aucune graine ni aucune règle
d'entrée en dehors de la dernière campagne des masters. Le nouveau lien entre formations et métiers (écoles, DCG, diplômes
paramédicaux, masters sans lien) passera par la version 53, qui dira si la projection est refaite.
