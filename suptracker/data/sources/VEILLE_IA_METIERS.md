# IA et solidité des métiers — document de veille

Arrêté au 28 novembre 2026. Fenêtre couverte : décembre 2025 à novembre 2026.
Les chiffres des sections 1 et 2 sont recalculés à partir des données ouvertes du LIFT (`data/lift/`), sauf mention contraire. Le recensement de la section 4 n'est pas exhaustif.

## 1. L'étude de référence : HEC Paris / LIFT, 24 novembre 2026

**« IA générative : les employés de bureau en première ligne »**, LIFT Policy Paper 2026-06.
Auteurs : Antonin Bergeaud et Oscar Degos (HEC Paris), Antoine Bertheau et Marco Guido Palladino (Banque de France), Simon Bunel (ENS, INSEAD).
Seuls le communiqué, le tableau de bord et les données ont été consultés ; la note complète n'a pas été lue.

### Méthode

- 16 740 savoir-faire du répertoire ROME 4.0 (France Travail) notés de 0 à 5 par des agents Claude Opus 4.7 : l'IA peut-elle réaliser seule ce savoir-faire, avec ses capacités d'avril 2026 ?
- Décotes pour l'expertise tacite, la présence physique et le contact humain. Indice d'une fiche = moyenne de `D1 × (1 − D4/5) × (1 − D5/5)`.
- Agrégation par fiche ROME (1 584), puis par famille professionnelle ; chacune des 442 lignes de professions Insee hérite de la valeur de sa famille.
- Application aux salariés de la base Insee « Tous salariés » présents au 31 décembre 2022, répartis en cinq groupes (1 = le moins exposé, 5 = le plus exposé).

### Les professions les plus exposées (au moins 100 000 salariés)

| Profession | Centile | Salariés | Femmes | CDI 21-29 ans, mars 2026 vs nov. 2022 |
|---|---|---|---|---|
| Employés des services comptables ou financiers | 99 | 263 751 | 78 % | −27 % |
| Employés qualifiés des services comptables ou financiers | 99 | 227 353 | 80 % | −26 % |
| Maîtrise et techniciens des services financiers ou comptables | 99 | 128 057 | 74 % | −10 % |
| Employés administratifs divers d'entreprises | 97 | 701 472 | 73 % | −27 % |
| Employés administratifs qualifiés des autres services | 97 | 327 925 | 73 % | −28 % |
| Employés qualifiés des services commerciaux (hors vente) | 97 | 170 040 | 72 % | −27 % |
| Employés administratifs non qualifiés | 97 | 154 620 | 68 % | −25 % |
| Secrétaires de direction (non cadres) | 95 | 129 692 | 91 % | −27 % |
| Secrétaires | 94 | 380 617 | 95 % | −30 % |
| Maîtrise et techniciens administratifs | 91 | 149 604 | 69 % | −24 % |
| Agents et adjoints administratifs (collectivités, État) | 87 | 548 307 | 72 à 86 % | non diffusé |
| Ingénieurs et cadres d'étude, R&D en informatique | 82 | 327 436 | 26 % | −44 % |

### Les professions les plus solides (au moins 100 000 salariés)

| Profession | Centile | Salariés | CDI 21-29 ans, mars 2026 vs nov. 2022 |
|---|---|---|---|
| Assistantes maternelles, gardiennes d'enfants | 1 | 288 811 | −22 % |
| Employés de maison, personnels de ménage | 2 | 119 420 | −27 % |
| Maçons qualifiés | 2 | 123 855 | −22 % |
| Surveillants et aides-éducateurs | 3 | 178 403 | non diffusé |
| Aides à domicile, aides ménagères | 4 | 322 072 | −2 % |
| Éducateurs spécialisés | 9 | 122 181 | +5 % |
| Infirmiers en soins généraux | 13 | 365 111 | −1 % |
| Cuisiniers et commis de cuisine | 16 | 150 815 | −4 % |
| Aides-soignants | 21 | 392 170 | +4 % |

Faible exposition et bonne santé des embauches ne coïncident pas toujours : les maçons ou les employés de maison sont peu exposés mais recrutent nettement moins, pour des raisons sans lien avec l'IA.

### Exposition moyenne par grande famille (centile pondéré par les salariés)

| Famille | Salariés | Centile moyen |
|---|---|---|
| Administration et gestion | 4,0 M | 91 |
| Informatique | 0,8 M | 81 |
| Banque et assurance | 0,6 M | 78 |
| Commerce | 2,3 M | 66 |
| Autres | 8,5 M | 41 |
| Industrie et technique | 6,7 M | 39 |
| Santé | 1,7 M | 25 |

### Profil des salariés par groupe d'exposition

| Indicateur | G1 (solide) | G2 | G3 | G4 | G5 (exposé) | Ensemble |
|---|---|---|---|---|---|---|
| Femmes | 52,4 % | 47,4 % | 45,3 % | 39,8 % | 62,7 % | 49,5 % |
| Moins de 30 ans | 18,3 % | 24,7 % | 18,1 % | 16,8 % | 23,3 % | 20,3 % |
| Salaire horaire net | 13,9 € | 15,1 € | 16,3 € | 21,6 € | 16,2 € | 16,7 € |
| CDI | 50,9 % | 58,5 % | 69,1 % | 88,8 % | 76,4 % | 68,8 % |
| Apprentis | 2,7 % | 4,4 % | 2,5 % | 2,0 % | 5,4 % | 3,4 % |
| Secteur public | 40,2 % | 27,5 % | 21,1 % | 4,3 % | 16,7 % | 21,9 % |

Le groupe 4 est celui des cadres du privé (salaire le plus élevé, 89 % de CDI) : exposé, mais moins que les employés de bureau du groupe 5.

### Trois enseignements

1. **La ligne de partage est l'écran.** Traiter de l'information sur ordinateur expose ; travailler la matière ou auprès des personnes protège.
2. **La qualification joue en sens opposé selon le milieu.** Au bureau, l'employé est plus exposé que le cadre (expertise, contact humain). À l'usine ou sur le chantier, c'est l'ingénieur qui est plus exposé que l'ouvrier. Selon le communiqué, l'indice d'un assistant comptable est environ quatre fois celui d'un directeur administratif et financier.
3. **Les métiers du numérique ne sont pas un refuge.** Côté fiches ROME : développeur web (centile 99), traducteur (98), data analyst (96), data scientist (88), ingénieur en IA (79).

### Territoires

Les zones d'emploi les plus exposées sont les grandes métropoles tertiaires : Paris (centile moyen 58), Versailles-Saint-Quentin (57), Lyon (55), Aix-en-Provence (55), Toulouse (54). Les moins exposées sont rurales ou ultramarines.

## 2. Ce que montrent les embauches (LIFT / Banque de France, octobre 2026)

LIFT Working Paper 2026-02 et Policy Paper 2026-02, « IA générative : un gel des embauches de jeunes dans les métiers exposés ». Données Dares (mouvements de main-d'œuvre), secteur privé, janvier 2019 à mars 2026.

Écart des embauches en CDI à leur niveau de novembre 2022, en mars 2026 (groupes définis en cinquièmes de professions) :

| Âge | G1 (solide) | G2 | G3 | G4 | G5 (exposé) |
|---|---|---|---|---|---|
| 21-29 ans | −10 % | −9 % | −14 % | −18 % | −29 % |
| 30-39 ans | −12 % | −18 % | −19 % | −23 % | −30 % |
| 40-49 ans | −12 % | −17 % | −17 % | −20 % | −27 % |
| 50 ans et plus | −12 % | −12 % | −8 % | −15 % | −18 % |

Ces valeurs viennent de la livraison du 24 novembre et diffèrent légèrement de celles de la note d'octobre (−28,3 % contre −7,5 % chez les 21-29 ans).

Autres résultats de la note d'octobre :
- Les fins de CDI reculent aussi (−23 % dans les métiers les plus exposés, −6 % dans les moins exposés) : on embauche moins, on part moins. C'est un gel, pas une vague de licenciements.
- Enquête Banque de France (environ 6 000 entreprises) : les utilisatrices intensives d'IA ont recruté 17 à 25 % de jeunes en CDI en moins que leurs concurrentes en 2025, sans écart net sur l'effectif total.
- Causalité non établie : correction post-Covid de l'informatique, hausse des taux, télétravail et essor de l'apprentissage jouent aussi.

## 3. Lecture critique

| Point | Portée |
|---|---|
| Potentiel technique, pas effet observé | L'indice ne dit rien de l'usage réel ni des suppressions de postes. Il ne sépare pas l'IA qui remplace de l'IA qui assiste. |
| Photographie d'avril 2026 | À rafraîchir à chaque génération de modèles. |
| Une IA note ce que l'IA sait faire | Reproductible et peu coûteux, mais non validé par des experts métiers. |
| Héritage par famille | Deux professions d'une même famille ont le même indice. Préférer l'indice de la fiche ROME quand il existe. |
| Salariés seulement | Indépendants et professions libérales hors champ. |
| Stock d'emploi non mesuré | Les notes portent sur les flux d'embauche ; l'étude norvégienne, qui mesure le stock, ne trouve pas d'écart. |

## 4. Recensement des études (12 derniers mois)

La version exploitable par programme est `data/sources_etudes.csv`.

### France

| Date | Source | Apport |
|---|---|---|
| 24 nov. 2026 | HEC LIFT, Policy Paper 2026-06 | Indice d'exposition par métier (section 1) |
| 17 nov. 2026 | France Travail, Éclairages & Synthèses n° 90 et 91 | Plus de 16 000 employeurs : 38 % utilisent ou testent l'IA, 6 % la voient concurrencer l'humain sur leur métier principal d'ici 5 ans |
| 17 nov. 2026 | Coface / OEM, indicateur AI-LERT | Dix points d'exposition de plus = 12,4 % d'offres d'emploi en moins depuis ChatGPT, à secteur identique (T3 2026) |
| 8-9 oct. 2026 | HEC LIFT / Banque de France, Working Paper 2026-02 | Gel des embauches de jeunes (section 2) |
| 30 juin 2026 | DG Trésor, Trésor-Éco n° 391 | Effet net sur l'emploi encore indéterminé ; les métiers qualifiés sont désormais concernés |
| Mai 2026 | Apec, « Les cadres et l'IA » | Enquêtes de mars 2026 auprès de 2 000 cadres et 1 000 entreprises |
| Avril 2026 | IGF-IGAS-IGA, IA dans les administrations publiques | Un agent public sur cinq sur un poste théoriquement exposé (chiffre repris par HEC) |
| 24 mars 2026 | Insee, note de conjoncture | Recul de l'emploi salarié dans l'informatique, en France comme aux États-Unis |
| Mars 2026 | Coface / OEM, cartographie des tâches | 16 % des emplois français, environ 5 millions, jugés menacés |

### International

| Date | Source | Apport |
|---|---|---|
| Oct. 2026 | Esade, « Replace, augment, support » | Indice à trois niveaux emboîtés sur tout O*NET |
| Août 2026 | Stanford Digital Economy Lab, « Canaries in the Coal Mine? » | Paie ADP jusqu'à juin 2026 : les 22-25 ans des métiers exposés à −19 % par rapport à leurs pairs |
| 7 juil. 2026 | OCDE, Perspectives de l'emploi 2026 | Pas de baisse généralisée ; rôle des LLM jugé limité dans les difficultés des jeunes |
| Mai 2026 | OCDE, document de travail | Indicateurs de capacités de l'IA cartographiés par profession |
| Mai 2026 | PNAS Nexus, indice AISE | Exposition mesurée par l'activité des start-up d'IA |
| 14 mai 2026 | Fed de New York, Liberty Street Economics | Les entreprises reforment plus qu'elles ne réduisent les effectifs exposés |
| 2026 | BCE, Bulletin économique 4/2026 | États-Unis : part des emplois à fort risque de substitution passée de 35 % à 33 % |
| 5 mars 2026 | Anthropic, « observed exposure » | Mesure croisant capacité théorique et usage réel ; pas de hausse du chômage des plus exposés |
| 5 mars 2026 | OIT, rapport sur 84 pays | 29 % des professions féminisées exposées contre 16 % des professions masculinisées |
| 3 fév. 2026 | Institut de la statistique du Québec | 59 % de la main-d'œuvre québécoise sur un emploi très exposé en 2024 |
| 2026 | Yale Budget Lab, suivi mensuel | Pas de signal net d'effet de l'IA à ce stade |
| Janv. 2026 | FMI, Staff Discussion Note 2026/001 | Métiers intermédiaires de bureau comprimés ; les extrémités de l'échelle gagnent |
| 6 janv. 2026 | Fed de Dallas | Le recul des jeunes exposés explique peu de la hausse du chômage global |
| 2026 | JRC (Commission européenne), Working Paper 2026/02 | Exposition en Europe 2008-2024 via 352 benchmarks d'IA et 127 professions |

Date de publication non vérifiée : Brookings (indice de capacité d'adaptation des travailleurs), OpenAI (cadre de transition des emplois), Bruegel (exposition à l'IA générative sur le marché du travail européen).

## 5. Bases de données ouvertes

| Base | Contenu | Accès |
|---|---|---|
| Tracker LIFT « Métiers exposés » | 11 CSV, CC BY 4.0 (copie dans `data/lift/`) | https://heclift.github.io/website/ai-trackers/metiers-exposes/ |
| ROME 4.0 | Référentiel français des métiers et savoir-faire | France Travail |
| Base « Tous salariés » | Effectifs et profils par profession | Insee |
| O*NET | Référentiel américain de tâches, socle des indices internationaux | onetonline.org |
| Yale Budget Lab | Classeur Excel du suivi mensuel | https://budgetlab.yale.edu/research/tracking-impact-ai-labor-market |
| Stanford AI Economic Indicators | Tableau de bord « Canaries », Transformation Tracker | digitaleconomy.stanford.edu |
| Google AI & Economy Atlas | Usage observé de Gemini par tâche | cité par le LIFT |

## 6. Synthèse

1. **Les classements convergent** : l'information sur écran est exposée, le physique et le relationnel résistent.
2. **L'ajustement passe par l'entrée de carrière** : HEC, Stanford, Fed de Dallas et Coface décrivent un gel des recrutements de débutants.
3. **L'effet agrégé reste invisible** : OCDE, Yale et Trésor ne voient pas de baisse générale de l'emploi.
4. **La cause est débattue** : conjoncture post-Covid, taux, télétravail et apprentissage sont des explications concurrentes.

Conséquence pour l'orientation : l'exposition d'un métier renseigne sur la transformation probable de ses tâches et sur la difficulté d'y entrer comme débutant, pas sur sa disparition.

## Sources principales

- HEC Paris, communiqué du 24 novembre 2026 : https://www.hec.edu/fr/news-room/ia-generative-les-metiers-de-bureau-en-premiere-ligne-les-femmes-davantage-exposees-selon-une-nouvelle-etude-hec-paris
- HEC Paris, étude d'octobre 2026 : https://www.hec.edu/fr/dare/technologie-ia/l-embauche-des-jeunes-recule-davantage-dans-les-metiers-exposes-l-ia
- Tracker LIFT : https://heclift.github.io/website/ai-trackers/metiers-exposes/
- Les autres liens figurent dans `data/sources_etudes.csv`.
