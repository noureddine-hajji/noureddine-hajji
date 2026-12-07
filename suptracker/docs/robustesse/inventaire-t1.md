# Inventaire des données d'époque pour le backtest T1

Refonte de Robustesse 2035, module 3.1, 6 décembre 2026. Le backtest T1 du pré-enregistrement (`preenregistrement-v0.md`)
rejoue le modèle comme s'il avait été calculé à une date d'origine passée, avec les SEULES sources publiées avant cette
date, puis compare ses niveaux à l'emploi observé ensuite. Ce document liste ce qui existait à chaque origine envisagée
(fin 2007, fin 2012, fin 2015) et ce qu'il faudrait obtenir.

**Statut : inventaire, rien n'est téléchargé ni calculé.** Les dates viennent des pages officielles, des notices des
éditeurs ou des couvertures, citées par des résultats de recherche ; l'API de data.gouv.fr a été lue directement. Les
hôtes strategie-plan.gouv.fr, vie-publique.fr et cedefop.europa.eu étaient bloqués par le réseau de la session : « NV »
marque ce qui n'a pas pu être vérifié sur le document lui-même.

## Constat principal

La première prévision européenne du Cedefop date de **février 2008** : aucune origine fin 2007 ne peut l'utiliser. Le
terme Cedefop du modèle actuel (poids 0,5 dans la demande) n'a donc pas d'équivalent d'époque en 2007.

## Origine fin 2007

| Source | Titre | Éditeur | Date vérifiée | Unité | Horizon | Téléchargeable | Remarque |
|---|---|---|---|---|---|---|---|
| Métiers 2015 | *Les métiers en 2015* (groupe « Prospective des métiers et qualifications », O. Chardon, M.-A. Estrade) | Centre d'analyse stratégique + Dares | en ligne le 2 janvier 2007 (PDF de janvier 2007) | familles FAP, ~20 domaines (nombre de familles NV) | 2005 → 2015 | PDF : https://www.vie-publique.fr/files/rapport/pdf/074000007.pdf (non ouvert) | PDF seulement, aucune table de données trouvée |
| Cedefop | *Future skill needs in Europe: medium-term forecast* (pub. 4078) | Cedefop | février 2008 | ISCO 2 chiffres (NV) | 2006 → 2015 | https://www.cedefop.europa.eu/files/4078_en.pdf | **Après la date d'origine : exclu** |
| BMO 2007 | Enquête Besoins en main-d'œuvre 2007 | Unédic / Assédic avec le Crédoc | 2007 | ~100 métiers × 371 bassins | intentions de l'année | **aucun fichier officiel trouvé** (data.gouv.fr commence en 2015) | à demander à France Travail |
| IA / automatisation | aucun indice d'IA avant 2008 ; substitut d'époque : intensité routinière d'Autor, Levy et Murnane (QJE 2003, NV) | — | — | tâches DOT (États-Unis) | — | article | demande une table DOT → ISCO |

## Origine fin 2012

| Source | Titre | Éditeur | Date vérifiée | Unité | Horizon | Téléchargeable | Remarque |
|---|---|---|---|---|---|---|---|
| Métiers 2020 | « Les métiers en 2020 », Dares Analyses n° 2012-022 | Dares + CAS | mars 2012 (communiqué commun du 15 mars 2012) | FAP, 87 familles probable (NV) | 2010 → 2020 | ancien lien http://www.travail-emploi-sante.gouv.fr/IMG/pdf/2012-022.pdf (NV) | le rapport complet annoncé « plus tard en 2012 » n'a pas été retrouvé |
| Cedefop 2010 | *Skills supply and demand in Europe: medium-term forecast up to 2020* (pub. 3052) | Cedefop | avril 2010 | ISCO par pays (chiffres NV) | → 2020 | https://www.cedefop.europa.eu/en/publications/3052 | PDF |
| Cedefop 2012 | *Future skills supply and demand in Europe: Forecast 2012*, Research Paper 26 (pub. 5526) | Cedefop | 2012 (résultats en ligne le 27 mars 2012 ; une notice dit décembre 2012) | ISCO par pays | → 2020 | https://www.cedefop.europa.eu/en/publications/5526 | **aucune archive des millésimes de données** : à demander à skills-forecast@cedefop.europa.eu |
| BMO 2012 | Enquête BMO 2012 | Pôle emploi | 2012 (NV) | métiers BMO fondés sur la FAP (NV) | année | **absent de data.gouv.fr** | à demander à France Travail |
| IA / automatisation | Autor et Dorn (AER 2013) paru après l'origine ; d'époque : Autor-Levy-Murnane 2003 ou Goos-Manning-Salomons 2009 (NV) | — | — | — | — | — | — |

## Origine fin 2015

| Source | Titre | Éditeur | Date vérifiée | Unité | Horizon | Téléchargeable | Remarque |
|---|---|---|---|---|---|---|---|
| Métiers 2022 | *Les métiers en 2022* (S. Aboubadra-Pauly, S. Bessière) | France Stratégie + Dares | avril 2015 (rapport d'étape juillet 2014) | FAP (87 ou 85, NV), 22 domaines | 2012 → 2022, trois scénarios | PDF : https://www.vie-publique.fr/sites/default/files/rapport/pdf/154000293.pdf | aucune table xls par FAP trouvée (NV) |
| Cedefop 2015 | « France: Skills forecasts up to 2025 » + note « Europe's uneven return to job growth » | Cedefop | juin 2015 (prévisions par pays en ligne le 30 juin 2015) | professions ISCO, France | → 2025 | https://www.cedefop.europa.eu/files/skills_forecast_-_france_2025.pdf | PDF ; millésime de données NV |
| BMO 2015 | Enquête BMO 2015 | Pôle emploi | 2015 | métiers BMO × bassin | année | **oui** : jeu https://www.data.gouv.fr/datasets/561fa564c751df4f2acdbb48 (2015-2026) | cellules masquées arrondies à 0 |
| Frey et Osborne | *The Future of Employment* | Oxford Martin School | 17 septembre 2013 | 702 professions SOC 2010 | — | https://www.oxfordmartin.ox.ac.uk/publications/the-future-of-employment | demande SOC → ISCO (tables BLS déjà au dépôt) |
| Exclu | Arntz, Gregory et Zierahn (OCDE) | OCDE | 2016 | PIAAC | — | — | **après l'origine** |

## Séries de résultat (emploi par famille de métiers)

- Dares, « Portraits statistiques des métiers » : éditions 1982-2009 (PDF de juillet 2011) et 1982-2011 (PDF sur data.gouv.fr),
  une édition 1982-2014 citée (lien NV) ; le portail https://dares.travail-emploi.gouv.fr/donnees/portraits-statistiques-des-metiers
  couvrirait 87 FAP pour 1982-2019 et 225 FAP pour 2004-2019 (export NV). Ce portail refuse les robots (règle S2) : un fichier
  déposé par le propriétaire serait nécessaire.
- Insee, Enquête Emploi en séries longues (par PCS ; la FAP-2009 se construit depuis la PCS 2003).
- **Ruptures :** 2013 (nouveau questionnaire, PCS non rétropolée) ; 2021 (règlement européen + PCS 2020, d'où la FAP-2021,
  non comparable à la FAP-2009 sans table de passage).

## Ce que cela permet

| Origine | Demande d'époque | IA d'époque | Résultat observable | Verdict |
|---|---|---|---|---|
| fin 2007 | Métiers 2015 (PDF), pas de Cedefop, pas de BMO ouvert | substitut routinier seulement | 2012 et 2017 en FAP-2009 | partiel : la demande se réduit à Métiers 2015 |
| fin 2012 | Métiers 2020 + Cedefop 2010/2012, BMO à demander | substitut routinier | 2017 en FAP-2009 ; 2022 traverse la rupture 2021 | le plus complet si France Travail et le Cedefop fournissent leurs archives |
| fin 2015 | Métiers 2022 + Cedefop 2015 + BMO 2015 (ouvert) | Frey et Osborne 2013 | 2020 en FAP-2009 ; 2025 traverse la rupture 2021 | le seul calculable avec des fichiers ouverts aujourd'hui |

## À obtenir (démarches du propriétaire)

1. France Travail : les fichiers BMO 2007 et 2012 (nomenclature des métiers de l'époque).
2. Cedefop (skills-forecast@cedefop.europa.eu) : les millésimes de données 2010, 2012 et 2015 pour la France.
3. Dares : les tables par FAP de Métiers 2015, 2020 et 2022, et l'export des portraits statistiques 1982-2019
   (déjà demandé dans le brouillon de démarches).
4. Réseau de la session : autoriser www.strategie-plan.gouv.fr, vie-publique.fr et www.cedefop.europa.eu pour vérifier les
   points « NV ».
