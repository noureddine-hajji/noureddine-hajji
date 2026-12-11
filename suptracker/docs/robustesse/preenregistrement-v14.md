# Robustesse 2035 — pré-enregistrement, version 14 : les prépas et le BPJEPS par des chiffres publiés enchaînés

Déposé le 11 décembre 2026 dans le dépôt public de SupCompass. L'empreinte SHA-256 de ce fichier est publiée sur la page
« Comment on calcule la robustesse 2035 » (`/robustesse`), à côté de celles des versions 0 à 13.

Cette version **s'ajoute** aux versions 0 à 13. Elle ne change aucune règle de la version 0 ni des suivantes. En particulier,
les échelles des versions 12 et 13 restent calculées et publiées telles quelles : la version 14 est une **troisième** échelle,
qui reprend celle de la version 13 telle qu'elle est rangée et n'en change qu'une partie du niveau D.

Elle répond à une demande du propriétaire du site (décembre 2026, « oui, vas-y », « la prépa MP2I pourrait utiliser les
chiffres de la MPSI ») : remplacer, là où des sources publiques le permettent, le chiffre national du Céreq du niveau D par un
chiffre plus proche de la formation, toujours avec un niveau de confiance dit.

Tout reste en ombre. Rien de ce que lit un élève ne change. Les résultats sont rangés à côté de l'entrepôt et seule la page de
méthode les lit.

## 0. Ce qui a été vu avant ce dépôt : cette version est exploratoire

Les règles de cette version ont été choisies **après** avoir vu les sources et un premier calcul. Ses résultats ne sont donc pas
des tests de confirmation ; la page le dit. Ce qui a été vu, sur l'entrepôt du 10 décembre 2026 :

- **Les parts du niveau D de la version 13** par filière : CPGE 42 086 admis, « autres formations » 41 759, IFSI 30 572, PASS
  26 485, formations sociales 7 014.
- **Les trois notes du ministère** (SIES, notes d'information 2025-10, 2025-11 et 2025-14) et leurs classeurs, voie par voie.
- **Les demi-largeurs calculées avec les règles de la section 3** : MPSI 7,29 ; PCSI 6,30 ; PTSI 6,85 ; BCPST 17,20 ; TSI 17,35 ;
  TB 22,30 ; TPC 15,20 ; ECE 8,20 ; ECS 4,80 ; ECT 18,10 ; D1 7,80 ; D2 11,40 ; A/L 24,35 ; B/L 24,69 ; Chartes 26,59.
- **L'enquête IDJEPS 2025 de l'INJEP** (BPJEPS) : taux d'emploi des sortants, nature du contrat des diplômés en emploi.
- **Ce qui a été écarté après lecture :** la note 2025-31 sur la PASS et la L.AS (aucune insertion publique des études de santé
  qui suivent) ; le rapport de l'inspection générale des affaires culturelles de décembre 2025 (aucun chiffre par école, aucune
  mesure de l'emploi stable) ; la note 2025-13 (diplômes délivrés en 2023 : contexte seulement).

## 1. Ce qui ne change pas

- Le périmètre, les unités, E1 et la règle « une seule source par formation » : version 12, section 1.
- Les niveaux A, B, C et D de la version 13, **tels qu'ils sont rangés** : la version 14 les lit, ne les recalcule pas.
- Une formation aux niveaux A, B ou C de la version 13 y reste toujours.
- Les mots de confiance : A « élevée », « moyenne » ou « réduite » selon l'horizon ; B « moyenne » ; C « réduite » ; D « faible ».

## 2. Le niveau E : « chiffres publiés enchaînés »

- **Place :** il passe **avant** le niveau D, jamais avant A, B ou C. L'ordre d'usage est A, B, C, E, D.
- **Qui :** une formation au niveau D (ou sans niveau) dans la version 13, qui est une voie de prépa de la section 3.2 ou un BPJEPS
  de la section 4.2.
- **Confiance :** « réduite ».
- **Chiffre :** un intervalle [bas ; haut] ; le point publié est son milieu, jamais lu seul.

## 3. Les prépas

### 3.1 Les sources

Les classeurs « tableaux et graphiques » des notes d'information du SIES, feuille « Graphique 1 » : où sont inscrits, à la rentrée
2023, les étudiants entrés en première année de prépa en 2019, voie par voie.

- **Note 2025-11 (prépas scientifiques)** : colonnes MPSI, PCSI, PTSI, BCPST, TSI1, TB1, TPC1 ; lignes ENS, formation vétérinaire,
  formation d'ingénieur dans l'une des 23 écoles les plus sélectives, formation d'ingénieur dans une autre école, master, licence,
  autres formations, sortants et assimilés.
- **Note 2025-14 (prépas économiques)** : colonnes ECE, ECS, ECT, D1, D2 ; lignes écoles du top 12, autres écoles de commerce,
  autres IEP, autres écoles d'ingénieurs, magistère, université (master), université (licence), autres formations, sortants.
- **Note 2025-10 (prépas littéraires)** : colonnes A/L, B/L, Chartes ; lignes université, IEP, école de commerce, ENS et ENC,
  école d'art et d'architecture, école d'ingénieur, autres, sortants.
- **Lecture :** par les libellés exacts (accents, espaces et casse mis à part). Une ligne inattendue, absente ou en double : la
  note n'est pas lue, aucune de ses voies n'a de chiffre, et la page dit pourquoi. Une case blanche (effectif trop petit) est une
  part inconnue.

### 3.2 Les voies

Le libellé Parcoursup de la prépa (`fil_lib_voe_acc`) donne sa voie :

| Libellé Parcoursup | Voie | Règle |
|---|---|---|
| MPSI, PCSI, PTSI, BCPST, TSI, TB, TPC | la même | voie |
| MP2I | MPSI | **proxy** (demande du propriétaire : la MP2I, créée en 2021, n'existe pas dans la cohorte 2019) |
| ECG - Mathématiques appliquées + … | ECE | **proxy** (l'ECG a remplacé l'ECE et l'ECS en 2021 ; les mathématiques appliquées suivent l'ancienne ECE) |
| ECG - Mathématiques approfondies + … | ECS | **proxy** (les mathématiques approfondies suivent l'ancienne ECS) |
| ECT - … | ECT | voie |
| ENS Rennes D1, ENS Cachan D2 | D1, D2 | voie |
| Lettres ; B/L - … ; Ecole nationale des Chartes | A/L ; B/L ; Chartes | voie |

Les autres prépas (Saint-Cyr, ENS Paris-Saclay arts et design) n'ont pas de voie : elles restent au niveau D.

### 3.3 Le chiffre de chaque destination

- **Diplôme d'ingénieur** (les deux lignes d'ingénieur et « autres écoles d'ingénieurs ») : la ligne nationale InserSup « Diplôme
  d'ingénieurs ».
- **École de commerce** (top 12, autres écoles de commerce, école de commerce) : « Diplôme visé niveau bac + 5 grade master ».
- **Master** (master, université (master), magistère) : « Master LMD ».
- **Licence** (licence, université (licence)) : « Licence générale ».
- **Université** sans distinction (prépas littéraires) : entre la licence générale et le master.
- **Sans chiffre** : ENS, formation vétérinaire, IEP, ENS et ENC, école d'art et d'architecture, autres formations, autres,
  sortants, les cases blanches et ce qui manque pour arriver à 100.
- **Chiffre national :** E1 à 30 mois (version 11) de la ligne nationale (tous établissements, tous diplômés), dans la **dernière**
  promotion d'une seule année qui le publie.

### 3.4 L'intervalle et le test

- **Bas :** la somme des parts connues multipliées par le chiffre de leur destination (pour « université », le plus bas des deux),
  les parts sans chiffre comptées à 0.
- **Haut :** la même somme (pour « université », le plus haut des deux), les parts sans chiffre comptées à 100.
- Si les parts imprimées dépassent 100 (arrondis), elles sont ramenées à 100 en proportion.
- **Acceptation :** demi-largeur (haut − bas) / 2 **au plus 12 points**, la demi-largeur du niveau D de la version 13 mesurée le
  10 décembre 2026. Une voie plus large reste au niveau D ; la page dit sa demi-largeur.

## 4. Le BPJEPS

### 4.1 La source

Le classeur de l'enquête IDJEPS 2025 (INJEP-MEDES, direction des sports) : diplômés BPJEPS « Educateur sportif » ou « Animateur »
entre mai 2023 et avril 2024, interrogés début 2025.

- **Taux d'emploi des sortants** : feuille I4_1, colonnes Animation et Sport.
- **Nature du contrat de l'emploi principal** : feuille I4_6, bloc « Ensemble » (indépendant ; CDD, intérim ; CDI ou assimilés ;
  autres ; ensemble = 100 à 0,5 point près, sinon pas de chiffre).

### 4.2 Les formations

Le type « Formations aux métiers du sport » de la carte et un libellé qui commence par « Spécialité Educateur sportif » (Sport) ou
« Spécialité Animateur » (Animation). Un DEJEPS (« Perfectionnement sportif ») n'est jamais lu.

### 4.3 L'intervalle

- **Bas :** taux d'emploi × (indépendant + CDI ou assimilés) / 100 : l'emploi stable de E1.
- **Haut :** la même chose plus les contrats « autres ».
- **Acceptation :** la même règle qu'en section 3.4.
- **Horizon :** de 9 à 20 mois après le diplôme ; la page le dit.

## 5. Rapport de couverture

Celui de la version 13, avec le niveau E : part des admis de toutes les formations (CPGE comprises) par niveau ; la même chose hors
CPGE ; par filière ; le nombre de prépas et de BPJEPS passés au niveau E et leurs admis.

## 6. Stockage et page

- **Module :** `robustesse_echelle14.py`, version `rm14`, lancé juste après l'échelle de la version 13, sur les mêmes entrées et
  sur le détail rangé de la version 13.
- **Tables :** `r14_echelle` (résultats de la page) et `r14_detail` (le chiffre de chaque formation, son niveau, son intervalle,
  sa source et sa confiance, compressé), à côté de l'entrepôt.
- **Lecteur :** la page de méthode seulement. Elle montre les trois échelles, dans l'ordre des versions.

## 7. Ce que cette version ne fait pas

- Elle ne montre rien aux élèves et ne remplace pas les échelles des versions 12 et 13.
- Elle ne dit rien de la PASS et de la L.AS, des IFSI, des formations sociales ni des écoles de la Culture : leur niveau D reste
  celui de la version 13.
- Elle ne tient pas compte du fait que les élèves de prépa vont souvent dans les écoles les plus sélectives : la destination est lue
  au chiffre **national** de son diplôme. C'est une limite, dite sur la page.
- La cohorte suivie est entrée en 2019 ; les admis de la dernière campagne ne sont pas suivis.

## 8. Nombres gelés repris des versions 0 à 13

- **Test de stabilité T3 :** 5 000 tirages, graine 2027 (graine 2028 pour le T3 confirmatoire de la version 6).
- **Garde-fou :** recalcul des scores publiés à 0,15 point près.
- **Placebos :** marge d'équivalence 0,12 point de logarithme.
- **Tendances préalables :** bornes de Rambachan et Roth avec M̄ = 1.
- **Critères de retrait :** ceux de la section 5 de la version 0.
- **Effet minimal détectable :** au-delà d'un gain de 15 %, non concluant (versions 0 et 3).
- **Socle (version 11) :** seuil de couverture 60 %, contrôle national à 0,5 point, 200 paires (graine 2027), au moins 190 « Oui ».
- **Échelle (version 12) :** B au moins 30 unités et 0,8 fois l'erreur naïve ; C 5 plis par établissement (graine « 2027: »), au
  moins 30 unités ; D 4 paires sur 5 à 10 points, demi-largeur au moins 5 points.
- **Échelle (version 13) :** C couverture à 80 % au moins 0,72, à 50 % au moins 0,42 ; D corrigé de l'écart médian, demi-largeur
  = le plus grand reste laissé de côté, au moins 5 points ; confirmation par Génération 2021 par diplôme, que le Céreq annonce pour
  décembre 2027.

## 9. Ce que ce document n'autorise pas

Comme les versions précédentes, il ne change rien à ce que voient les élèves. Le modèle publié reste la version
2027.4 / 2027.11-f jusqu'aux conditions de la section 7 de la version 3.
