# Robustesse 2035 — pré-enregistrement, version 56 : les liens repris par le propriétaire

Figé le 16 décembre 2026 sur la décision du propriétaire (« Figer le 56 »).

Cette version **s'ajoute** à la version 0 et aux versions 1 à 55. Les fichiers des versions précédentes ne sont pas réécrits.

Le propriétaire l'a demandée le 16 décembre 2026 : « prépare le pré-enregistrement 56 avec mes reprises de liens ». La version 54
avait laissé sans lien 505 formations « à reprendre » et 56 propositions « Sans lien », et dit qu'elles pourraient entrer par une
nouvelle version après la validation du propriétaire.

## 0. Journal des écarts

| Élément | Avant ou après lecture | Date | Ce qui avait été vu |
| --- | --- | --- | --- |
| Les règles de lecture des reprises (section 2) | **après** | 16 décembre 2026 | le fichier repris par le propriétaire et ses comptes (section 5) ; aucune projection faite avec ces liens |
| La règle de niveau (section 3) | **après** | 16 décembre 2026 | la feuille « Méthode et sources » du fichier, qui l'énonce ; le nombre de codes qui n'atteignent aucune famille du niveau du diplôme |
| Les formations « sans double compte » deviennent sans sortie (section 4) | **après** | 16 décembre 2026 | le principe écrit par le propriétaire dans la même feuille |
| Le nom du fichier | **après** | 16 décembre 2026 | la version 54 demandait `liens-v54-reprises.xlsx` ; le fichier déposé s'appelle `liens-v54-reprises-final.xlsx`. C'est lui qui est lu, gelé par son empreinte |
| La projection est refaite une fois avec les liens nouveaux (section 6) | avant | 16 décembre 2026 | la décision est prise ici, quel que soit le résultat de la version 55 |

## 1. Le fichier lu

`data/sources/liens-v54-reprises-final.xlsx`, déposé par le propriétaire le 16 décembre 2026, gelé par son empreinte SHA-256
`e4a42a6e322663614056b89e2721c6989714694f42b15da50d5d1ce0b94f2eb3`. Il est lu par les noms exacts de ses feuilles (« À reprendre »,
« Sans lien – propositions », « Sans lien – formations ») et de ses colonnes ; un nom qui manque, une clé absente de la projection
de la version 55 ou une formation qui y a déjà un lien arrêtent le calcul.

Un code ROME est lu partout de la même façon : toute suite d'une lettre de A à N et de quatre chiffres, quel que soit le séparateur
(espace, virgule, retour à la ligne). Un code absent de la table officielle ROME → FAP-2009 de la Dares (version 28) arrête le calcul.

## 2. Les règles de lecture

1. **Feuille « À reprendre ».** Chaque ligne est une formation, reconnue par son « Code formation ». Ses liens sont les codes de la
   colonne « Codes ROME justes ». La colonne « Familles cibles proposées » n'est pas lue : elle vise les codes d'origine, pas les
   codes repris.
2. **Feuille « Sans lien – propositions ».** Chaque ligne est un groupe (type et formation). « Oui » garde les codes de la colonne
   « Proposition (codes ROME v3) » ; « Non » avec des codes prend ceux de « Codes ROME justes » ; « Non » sans code laisse le groupe
   sans lien.
3. **Feuille « Sans lien – formations ».** Chaque ligne est une formation de l'un de ces groupes. « Oui » sans code prend le choix de
   son groupe (règle 2) ; « Non » avec des codes prend ses propres codes ; « Non » sans code reste sans lien.
4. **Poids.** Chaque code ROME pèse autant que les autres ; à l'intérieur, chaque code FAP-2009 gardé par la règle de niveau pèse
   autant (version 31) ; les poids sont sommés par famille. C'est la limite déjà dite par la version 54.
5. **Confiance.** La mention « [Confiance haute] » ou « [Confiance moyenne] » au début du commentaire est comptée et publiée, jamais
   utilisée comme un poids. Les « lignes à vérifier » que nomme la feuille « Méthode et sources » sont publiées telles quelles.

## 3. La règle de niveau

- Le niveau du diplôme est lu dans son intitulé (« Bac + N »), sinon par son type : master 5, licence 3, BUT 3, BTS 2. Un autre type
  sans « Bac + N » n'a pas de niveau lu.
- Le niveau d'un code FAP-2009 est celui de la nomenclature : son quatrième caractère 9 = cadres, 7 ou 8 = professions
  intermédiaires (techniciens, agents de maîtrise), 0 à 6 = employés et ouvriers.
- Comme l'écrit la feuille « Méthode et sources » : Bac + 5, cadres ; Bac + 3 ou + 4, professions intermédiaires et cadres ; Bac + 2,
  professions intermédiaires.
- Un code qui n'atteint aucune famille de ce niveau garde toutes ses familles (un repli, compté et publié). Une formation sans
  niveau lu garde toutes les familles de ses codes.

## 4. Les formations « sans double compte »

Le propriétaire écrit : « une formation dont les élèves poursuivent dans une formation déjà comptée n'a pas de lien direct ». Les
formations restées sans lien par les règles 2 et 3 (la mise à niveau en hôtellerie-restauration, le CUPGE de Bretagne Sud, les deux
préparations au professorat des écoles) deviennent **sans sortie**, comme les années préparatoires de la version 54 : leurs élèves ne
sont pas comptés à la sortie, puisqu'ils le sont dans la formation où ils poursuivent.

Les liens existants ne changent pas. Le retrait de K2106 et K2107 des licences, que cite la même feuille, ne vaut que pour les
lignes de ce fichier ; le retirer des licences déjà reliées demanderait une autre version.

## 5. Mesuré sur le fichier, avant toute projection

- **À reprendre :** 505 formations, 17 030 sortants par an, toutes absentes des liens de la version 55 ; 2 934 codes lus (123 codes
  différents). Niveau lu pour 494 d'entre elles ; 49 codes gardent toutes leurs familles faute de famille au niveau du diplôme.
  Confiance : 390 haute, 115 moyenne.
- **Sans lien :** 56 groupes (25 « Oui », 31 « Non ») et 228 formations. 168 formations reliées (3 948 sortants par an), 734 codes,
  niveau lu pour 125, 27 replis ; 60 formations sans sortie (1 265 sortants par an : 57 mises à niveau, 1 CUPGE, 2 préparations).
- Aucune formation n'est à la fois dans « À reprendre » et dans « Sans lien », et aucune clé n'est en double.

## 6. La projection refaite

- La projection de la version 55 est refaite **une fois**, avec les liens nouveaux et les mêmes règles : même graine 2027, mêmes
  lois, mêmes sensibilités, mêmes indices de Sobol, le même entrepôt épinglé.
- `π` n'est rempli que là où il était vide. Une formation nouvellement reliée tire son `π̃` dans un flux à elle (clé de la version 54
  suivie de 56) : les formations reliées avant gardent exactement leurs tirages.
- Le calcul s'arrête sans rien écrire si un champ bouge hors de cette liste : `π` et la liste des formations reliées, le passage à
  « sans sortie » de la section 4, et ce qui en découle (sortants vers chaque famille, stock, tension et leurs sensibilités ;
  perspective, E2 et indices de Sobol des formations nouvellement reliées ; comptes par type). Un calcul arrêté est gardé à part avec
  son empreinte.
- La projection de la version 55 reste publiée. La page montre celle de la version 56 avec ses empreintes, et dit celles de la 55.

## 7. Ce qui est publié

- La part des sortants reliés avant et après, par type de formation.
- Le nombre de formations et de sortants par règle (1, 2, 3, section 4), les replis de la règle de niveau, les comptes de
  confiance et les lignes à vérifier.
- Sur la page de méthode seulement. Rien ne change sur les pages des élèves.

## 8. Nombres gelés repris des versions 0 à 55

- **Simulations conjointes :** 10 000 tirages (version 8), graine 2027.
- **Test de stabilité T3 :** 5 000 perturbations ; graine 2028 pour le T3 du jour (version 50).
- **E2 :** seuil `ln 0,9` sur 2031-2035 ; centiles 5, 25, 50, 75 et 95.
- **π :** loi de Dirichlet de concentration 5 (sensibilité 2 à 20).
- **Effet minimal détectable :** au-delà d'un gain de 15 %, non concluant (versions 0 et 3).
- **Placebos :** marge d'équivalence 0,12 point de logarithme.
- **Tendances préalables :** bornes de Rambachan et Roth avec M̄ = 1.
- **Critères de retrait :** ceux de la section 5 de la version 0.

## 9. Ce que ce document n'autorise pas

Il ne change rien à ce que lisent les élèves. Il n'autorise pas à choisir un lien, un code ou une famille au vu de la projection,
ni à refaire la projection plus d'une fois.
