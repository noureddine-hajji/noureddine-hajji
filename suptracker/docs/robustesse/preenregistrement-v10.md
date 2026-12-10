# Robustesse 2035 — pré-enregistrement, version 10 : le module de demande avec les BMO 2016 à 2026, origines glissantes et prévisions gelées

Déposé le 10 décembre 2026 dans le dépôt public de SupCompass. L'empreinte SHA-256 de ce fichier est publiée sur la page
« Comment on calcule la robustesse 2035 » (`/robustesse`), à côté de celles des versions 0 à 9.

Cette version **s'ajoute** aux versions 0 à 9. Elle ne change aucune règle de la version 0 ni des suivantes. Elle ajoute deux
tests du module de demande de la version 5, avec les enquêtes « Besoins en main-d'œuvre » (BMO) de 2016 à 2026 :

- **le test B**, sur le passé, à cinq origines glissantes, de 2016 à 2020. Il est **exploratoire** ;
- **le test C**, sur l'avenir : des prévisions faites à l'origine 2024, gelées aujourd'hui, jugées quand la Dares publiera les
  années suivantes. C'est le seul test **confirmatoire** de cette version.

## 0. Ce qui a été vu avant ce dépôt

- **L'emploi de 2004 à 2024** par famille (les portraits de la Dares) a été lu pour le test de 2015 (versions 5 et 9) et pour
  l'arbitrage des sources de demande du modèle publié. C'est pourquoi le test B est exploratoire.
- **Les onze fichiers BMO de 2016 à 2026**, déposés par le propriétaire le 10 décembre 2026, ont été ouverts pour leur format :
  colonnes, codes des métiers, cellules masquées. On a calculé, pour chaque année, le total national des projets et la part
  nationale des projets difficiles. **Aucun** lien entre la BMO et l'emploi d'une famille n'a été calculé.
- **« Les métiers en 2030 »** est déjà lu par le site (sprint 14) : 79 familles publiées et deux groupes calculés.
- **Aucun** chiffre des tests B et C n'a été calculé avant ce dépôt : ni une loi du module, ni un gain, ni un effet minimal.

## 1. Les sources, gelées

| Source | Parution | Fichier au dépôt | Empreinte SHA-256 |
| --- | --- | --- | --- |
| BMO 2016 (Pôle emploi) | avril 2016 | `data/sources/epoque/bmo/bmo_2016.xlsx` | `7ac4e343562b7803bae2632a3640468f1448cd532f0dce2fe3f2ab33a2e8eb54` |
| BMO 2017 | avril 2017 | `data/sources/epoque/bmo/bmo_2017.xlsx` | `ecf8d1f9dcc7eadfe8fae6a50709c60f057684aebd1b482445b90257d7a3617a` |
| BMO 2018 | avril 2018 | `data/sources/epoque/bmo/bmo_2018.xlsx` | `d665f530af7d0c6fdda32aaf2d286a42aad28a15bdbbcdfe6e75141f9c6d3309` |
| BMO 2019 | avril 2019 | `data/sources/epoque/bmo/bmo_2019.xlsx` | `f98dbd3044deb3c1e8755a0cf7e8e6fd77418ce7f0bb7997b4287cb7fa788994` |
| BMO 2020 | avril 2020 | `data/sources/epoque/bmo/bmo_2020.xlsx` | `0b35265cc28ec4e864d05233691522e9caf609d00e2d366a38d2d3a7702941c1` |
| BMO 2021 | avril 2021 | `data/sources/epoque/bmo/bmo_2021.xlsx` | `689ee816476a32080cc9fc5af64b7555d99643334e119fa646cc544f06efcf62` |
| BMO 2022 | avril 2022 | `data/sources/epoque/bmo/bmo_2022.xlsx` | `5f5d515b48e55e1ff548f494fb9a3cee0e7c4bc6e7d9218686eccd9599c1d5c3` |
| BMO 2023 | avril 2023 | `data/sources/epoque/bmo/bmo_2023.xlsx` | `9d99a0ae76627b68043937f01e7f558c86a9e0b693cafcd882c6a87dc5c79cfc` |
| BMO 2024 (France Travail) | avril 2024 | `data/sources/epoque/bmo/bmo_2024.xlsx` | `12983d7415493635e4e04bb1504f464ddbc3521c5e605d99010af1011e570ff1` |
| BMO 2025 | avril 2025 | `data/sources/epoque/bmo/bmo_2025.xlsx` | `244e71ec6514800afe6f18823cd817c20426683cc0e87e9c7c30688e99a3532a` |
| BMO 2026 | avril 2026 | `data/sources/epoque/bmo/bmo_2026.xlsx` | `735d0443b799b4c18c145055f87244a355a48b6286ee98ddbab272491d9792e0` |
| « Les métiers en 2030 » (France Stratégie et Dares), les données | mars 2022 | `data/sources/Les métiers en 2030 - Les données.xlsx` | `a7e65aa6e21ebf8dcc124a89b0cc5ed43552049f3419c0ba7a70e61f4bd34f9e` |

Les autres fichiers sont ceux de la version 5, avec leurs empreintes : « Les métiers en 2022 », Frey et Osborne, la matrice de
bascule, les tables de passage, les portraits. Un fichier modifié est une autre source, donc une nouvelle version.

## 2. Lecture de la BMO

- **Lignes :** chaque fichier publie une ligne par bassin d'emploi, département et métier BMO. Une ligne qui répète exactement
  une autre (même bassin, même métier, même code de département, mêmes trois nombres) est comptée une fois.
- **Cellules masquées :** à partir de 2018, une cellule « * » est masquée. Pour un métier, la part des projets difficiles est
  B(c) = somme des projets difficiles / somme des projets, sur les seules lignes où les deux nombres sont publiés.
- **Codes :** de 2016 à 2023, les métiers BMO sont des sous-codes FAP-2009. Ils passent aux familles comme à la section 2 de la
  version 5. De 2024 à 2026, ce sont des codes FAP-2021. Un code y appartient à la famille de ses trois premiers caractères ; la
  part de la famille est la somme de ses projets difficiles sur la somme de ses projets, sur les mêmes lignes.
- La BMO ne couvre pas la fonction publique. Une famille sans valeur prend B̄, comme à la section 3.2 de la version 5.

## 3. Test B : cinq origines glissantes, de 2016 à 2020 (exploratoire)

### 3.1 Entrées à l'origine o

- **M(j) et p(j) :** « Les métiers en 2022 », scénario central, comme à la section 2.3 de la version 5. C'est la projection la
  plus récente publiée à chacune des cinq origines.
- **B(j) :** la BMO de l'année o, lue comme à la section 2. Elle paraît en avril de l'année o.
- **F(j) :** Frey et Osborne, comme à la section 2.3 de la version 5.
- **Poids des sous-codes :** la règle de la section 2.2 de la version 5, avec l'emploi moyen des années o − 1 et o.

### 3.2 Module et concurrents

- **Module :** celui de la section 3 de la version 5, sans aucun changement de forme, d'a priori ou de grille.
  - Origines fictives o − 6, o − 5 et o − 4. T recalculé de 2004 à chacune. Cible de la moyenne (o − 1, o) à la moyenne
    (o + 3, o + 4).
  - M, F et B gardent la valeur de l'origine o aux trois origines fictives, comme à la section 3.4 de la version 5.
  - Covariance de θ multipliée par 3.
- **Loi prédictive :** h = 4, de la moyenne (o − 1, o) à la moyenne (o + 3, o + 4), comme à la section 3.5 de la version 5.
- **Concurrents :** les quatre de la section 4.1 de la version 5 (tendance, « Les métiers en 2022 » seul, référence
  reconstituée avec la BMO de l'année o, poids égaux). Leurs lois par régression isotonique distributionnelle, sur les trois
  origines fictives de l'origine o.

### 3.3 Mesures

- **Résultat principal :** les cinq origines réunies, 5 × 86 prévisions. Le CRPS moyen porte sur toutes les paires (origine,
  famille).
- **Bootstrap :** par blocs de 22 domaines. Un tirage reprend les domaines avec remise ; un domaine tiré apporte ses familles
  aux cinq origines. 10 000 tirages, graine 2027.
- **Mesures :** celles de la section 5 de la version 5 (gain contre chacun des quatre concurrents, rangs, calibration), sur
  l'ensemble réuni. La règle de succès de la version 5 est lue, mais le verdict reste exploratoire.
- **Publiés à part :**
  - chaque origine seule ;
  - les deux origines dont aucune fenêtre ne contient l'année 2020 : 2018 et 2019. Toutes les autres touchent la crise
    sanitaire, ce que la page dit.
- **Effet minimal :** le plan de la section 6 de la version 5, appliqué aux cinq origines.
  - Processus simulé estimé sur 2005 à 2015, comme à la version 5, puis trajectoires simulées de 2004 à 2024.
  - À chaque répétition, le module et les concurrents sont estimés aux cinq origines sur les années simulées.
  - 1 000 répétitions, 1 000 tirages bootstrap chacune, graine 2027, grille de κ de 0 à 0,60 par pas de 0,05.
  - Au-delà d'un gain de 15 %, le test B est non concluant.
- **Ordre :** l'effet minimal est publié dans un fichier JSON, puis son empreinte est inscrite dans le code dans un dépôt à
  part. Seulement ensuite, le test est lancé une fois. Son résultat est publié tel quel et n'est jamais recalculé.

## 4. Test C : prévisions gelées à l'origine 2024 (confirmatoire)

### 4.1 Entrées à l'origine 2024

- **M(j) :** « Les métiers en 2030 », scénario de référence. Croissance annuelle
  g(f) = ln((E2019 + créations nettes 2019-2030) / E2019) / 11, par famille FAP-2009 publiée.
  - Un sous-code FAP-2009 appartient à la famille de ses trois premiers caractères, ou au groupe calculé qui le contient
    (D0Z + D3Z, F0Z à F3Z). Le site signale déjà ces deux groupes comme calculés.
  - K0Z et X0Z n'ont pas de ligne : pas de valeur.
- **p(j) :** les postes à pourvoir 2019-2030 / E2019, pour la référence.
- **B(j) :** la BMO 2024, lue comme à la section 2.
- **F(j) :** Frey et Osborne, comme à la section 2.3 de la version 5.
- **Poids des sous-codes :** la section 2.2 de la version 5, avec l'emploi moyen 2023-2024.

### 4.2 Module, concurrents et prévisions

- **Module :** celui de la section 3 de la version 5. Origines fictives 2018, 2019 et 2020, cibles jusqu'à la moyenne
  2023-2024. Elles contiennent la crise sanitaire : c'est dit.
- **Concurrents :** tendance, « Les métiers en 2030 » seul, référence reconstituée, poids égaux, comme à la section 4.1 de la
  version 5 avec ces entrées.
- **Prévisions :** de la moyenne 2023-2024 à la moyenne (2024 + h − 1, 2024 + h), pour h = 1, 2, 3 et 4. La loi du module et
  celle de chaque concurrent, pour les 86 familles.
- **Sensibilité :** les mêmes prévisions avec la BMO 2025, puis la BMO 2026, à la place de la BMO 2024. Elles sont gelées aussi.
  Elles sont publiées à part et n'entrent pas dans la règle.
- **Gel :** toutes ces lois sont écrites une fois dans un fichier JSON. Son empreinte SHA-256 est inscrite dans le code et sur la
  page. Le fichier n'est jamais réécrit. Le code de prévision ne lit aucune année après 2024.

### 4.3 Le jugement

- **Quand :** chaque fois que la Dares publie une nouvelle année de ses portraits, les horizons disponibles sont jugés par le code
  gelé, avec les mesures de la section 5 de la version 5. Bootstrap : 10 000 tirages, graine 2028.
- **Résultat principal :** h = 4, de 2023-2024 à 2027-2028, avec la règle de succès de la version 5. Les horizons 1 à 3 sont
  publiés comme « intermédiaires », hors règle.
- **Effet minimal :** calculé par le plan de la section 6 de la version 5, sur les années 2004 à 2024 pour le processus simulé,
  et publié avant le premier jugement. Au-delà d'un gain de 15 %, le test C est non concluant.
- **Si la Dares change ses familles ou retropole autrement :** le test est jugé sur les familles et les années comparables, et la
  page le dit. Si moins de 80 % des 86 familles restent comparables, le test est déclaré non concluant.

## 5. Ce que cette version ne fait pas

- Elle ne fait entrer la BMO dans aucun chiffre lu par un élève.
- Le test B ne compte pas dans la règle de succès de T1-p : il est exploratoire.
- Elle ne rouvre pas le test de 2015 ni celui de 2012 : leurs résultats publiés restent tels quels.

## 6. Nombres gelés repris des versions 0 à 9

- **Test de stabilité T3 :** 5 000 tirages, graine 2027 (graine 2028 pour le T3 confirmatoire de la version 6).
- **Garde-fou :** recalcul des scores publiés à 0,15 point près.
- **Placebos :** marge d'équivalence 0,12 point de logarithme.
- **Tendances préalables :** bornes de Rambachan et Roth avec M̄ = 1.
- **Critères de retrait :** ceux de la section 5 de la version 0.
- **Effet minimal détectable :** au-delà d'un gain de 15 %, non concluant (versions 0 et 3).
- **Bootstrap de T1-p :** 10 000 tirages par blocs de domaines, graine 2027 (version 5, section 5).

## 7. Ce que ce document n'autorise pas

Comme les versions précédentes, il ne change rien à ce que voient les élèves. Le modèle publié reste la version
2027.4 / 2027.11-f jusqu'aux conditions de la section 7 de la version 3.
