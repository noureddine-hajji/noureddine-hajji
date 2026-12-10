# Robustesse 2035 — pré-enregistrement, version 9 : l'empreinte de « Les métiers en 2020 »

Déposé le 10 décembre 2026 dans le dépôt public de SupCompass. L'empreinte SHA-256 de ce fichier est publiée sur la page
« Comment on calcule la robustesse 2035 » (`/robustesse`), à côté de celles des versions 0 à 8.

Cette version **s'ajoute** aux versions 0 à 8. Comme l'annonçait la section 4.2 de la version 8, elle n'ajoute que l'empreinte
SHA-256 et la date de parution de « Les métiers en 2020 », la source d'époque du test sur le passé à l'origine 2012. **Aucune règle
ne change.** Le test reste celui de la section 4 de la version 8, exploratoire.

## 0. Ce qui a été vu avant ce dépôt

- **Le fichier** a été déposé par le propriétaire le 10 décembre 2026 : `data/sources/epoque/2012-022-2.pdf`, le numéro 022 de
  Dares Analyses, « Les métiers en 2020 : progression et féminisation des emplois les plus qualifiés ; dynamisme des métiers
  d'aide et de soins aux personnes ». Sa première page porte « MARS 2012 • N° 022 ».
- **Sa lecture** : le « Tableau de synthèse » a été lu par `pdftotext -layout`. Le texte du tableau est gardé au dépôt, avec le
  tableau en CSV. On y trouve 82 lignes de famille, avec les mêmes codes que « Les métiers en 2022 » (dont les regroupements
  « D0Z-D3Z », « F0Z-F1Z » et « F2Z-F3Z »), puis la ligne « Autres », 20 lignes de domaine et la ligne « Ensemble ».
- **Ses contrôles** : sur chaque ligne, les postes à pourvoir 2010-2020 valent les créations nettes plus les départs en fin de
  carrière, à 1 millier près. Les familles s'additionnent en leur domaine, et les domaines plus « Autres » en « Ensemble », aux
  arrondis publiés près.
- **Aucun** chiffre du test n'a été calculé avant ce dépôt : ni M(j), ni une corrélation avec l'emploi, ni un gain, ni l'effet
  minimal détectable de l'origine 2012.
- **Les enquêtes BMO 2015 à 2026**, déposées le même jour, ne servent pas à ce test : la section 4.2 de la version 8 le fait sans
  la BMO. Elles serviront à une version suivante.

## 1. La source, gelée

| Source | Parution | Fichier au dépôt | Empreinte SHA-256 |
| --- | --- | --- | --- |
| « Les métiers en 2020 », Dares Analyses n° 022 (Dares et Centre d'analyse stratégique) | mars 2012 | `data/sources/epoque/2012-022-2.pdf` | `7378e8b862fad262519ff6770b9b589c326df82a12869f039207970b22df68ff` |
| Son tableau de synthèse, en CSV | lu le 10 décembre 2026 | `data/sources/epoque/metiers2020_synthese.csv` | `e447c1ded96d38e17e0a96dad2d91f10bd1deb59007eb175c59b2b0e034fa844` |
| Le texte du tableau (`pdftotext -layout`) | lu le 10 décembre 2026 | `data/sources/epoque/metiers2020_synthese.txt` | `d68652b9d71ee61077910dfd08c0e09d83b5bbfe9e392c13b98131d04286f026` |

Un fichier modifié est une autre source, donc une nouvelle version.

## 2. Lecture des colonnes, sans règle nouvelle

Les règles sont celles de la section 4 de la version 8, qui renvoie à la section 2.3 de la version 5. Pour ce tableau, elles se
lisent ainsi :

- **M(j)** : croissance annuelle g(f) = ln(E2020 / (E2020 − créations nettes 2010-2020)) / 10, pour chaque famille f du tableau.
  « Les métiers en 2020 » ne publie qu'un scénario, le scénario central.
- **Part des postes à pourvoir**, pour la référence : p(f) = postes à pourvoir 2010-2020 / (E2020 − créations nettes 2010-2020).
- **Passage aux familles** : les règles de la section 2.3 de la version 5, inchangées (trois premiers caractères, les trois
  regroupements du tableau, « Autres » pour K0Z et X0Z).
- **Poids des sous-codes** : ceux de la section 2.2 de la version 5, que la version 8 ne change pas. Ils sont estimés sur
  l'emploi de 2014-2015, après l'origine 2012. Cette information postérieure ne touche que la répartition entre familles. Elle
  touche de la même façon le module et ses concurrents. La page de méthode le dit.

## 3. Nombres gelés repris des versions 0 à 8

- **Test de stabilité T3 :** 5 000 tirages, graine 2027 (graine 2028 pour le T3 confirmatoire de la version 6).
- **Garde-fou :** recalcul des scores publiés à 0,15 point près.
- **Placebos :** marge d'équivalence 0,12 point de logarithme.
- **Tendances préalables :** bornes de Rambachan et Roth avec M̄ = 1.
- **Critères de retrait :** ceux de la section 5 de la version 0.
- **Effet minimal détectable :** au-delà d'un gain de 15 %, non concluant (versions 0 et 3).
- **Bootstrap de T1-p :** 10 000 tirages par blocs de domaines, graine 2027 (version 5, section 5).

## 4. Ce que ce document n'autorise pas

Comme les versions précédentes, il ne change rien à ce que voient les élèves. Le modèle publié reste la version
2027.4 / 2027.11-f jusqu'aux conditions de la section 7 de la version 3.
