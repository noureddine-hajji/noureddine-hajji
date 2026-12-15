# Robustesse 2035 — pré-enregistrement, version 41 : un niveau de tension pour les familles que personne ne mesure

Déposé le 14 décembre 2026 dans le dépôt public de SupCompass. L'empreinte SHA-256 de ce fichier est publiée sur la page
« Comment on calcule la robustesse 2035 » (`/robustesse`), à côté de celles des versions 0 à 40.

Cette version **s'ajoute** aux versions 0 à 40. Elle ne change aucune règle des versions 27 à 40 : elle donne un niveau de tension
aux familles que la version 40 laissait sans niveau, décidé par le propriétaire le 14 décembre 2026 (« je suis tes
recommandations pour les 4 familles »). Le fichier de la version 40 (`docs/robustesse/tension-niveau.json`) n'est pas réécrit ; le
calcul des modules 3.3 et 3.4 de la version 39 n'est pas refait. Tout reste en ombre : la porte de la version 2 est fermée
(version 26). Rien de ce que lit un élève ne change.

## 0. Journal des écarts

| Élément | Avant ou après lecture | Date | Ce qui avait été vu |
| --- | --- | --- | --- |
| Une valeur neutre, la médiane des familles mesurées, pour une famille sans code lu | après lecture | 14 décembre 2026 | les quatre familles sans niveau de la version 40 (P0Z, P1Z, P2Z, P4Z) recrutent par concours ; ni l'API de France Travail (aucune valeur pour leurs anciennes fiches), ni la Dares, ni l'enquête BMO 2026 ne mesurent leur tension ; un indicateur tiré de « Les métiers en 2030 » (postes à pourvoir moins jeunes débutants, rapportés à l'emploi) ne suit pas la tension des 77 familles mesurées (corrélation de rang 0,06) et n'est pas retenu |
| L'incertitude : l'écart-type des niveaux des familles mesurées | avant tout calcul | 14 décembre 2026 | rien : l'écart-type n'a pas été calculé |

Les niveaux des 77 familles mesurées ont été lus avant ce dépôt : la règle est **exploratoire**.

## 1. Les familles concernées

- Une famille de « Les métiers en 2030 » que la version 40 (section 2) laisse sans aucun code lu, et seulement elle : sa liste est
  celle du fichier de la version 40 (`sans_code`), lue telle quelle.
- Rien ne s'applique si la version 40 n'a publié aucun niveau (section 3, seuil) : sans niveau mesuré, pas de médiane.

## 2. La valeur et son incertitude

- **Niveau** : la médiane des niveaux publiés par la version 40 (échelle de la Dares), la moyenne des deux valeurs du milieu quand
  leur nombre est pair.
- **Incertitude** : l'écart-type des mêmes niveaux, avec n − 1 au dénominateur. Une simulation qui lit le niveau d'une telle famille
  le tire dans une loi normale de cette moyenne et de cet écart-type ; une famille mesurée garde son niveau tel quel.
- **Confiance** : « faible ». La page de méthode nomme chaque famille, dit « non mesuré : valeur médiane » et pourquoi (recrutement
  par concours, aucune source publique de tension).
- La valeur se calcule à la lecture, à partir du seul fichier gelé de la version 40 : aucun nouveau fichier de résultat.

## 3. Ce qui la remplacera

- Un indicateur tiré des concours de la fonction publique (candidats par poste offert, rapport annuel sur l'état de la fonction
  publique de la DGAFP), si le propriétaire en dépose les tableaux. Il demandera une nouvelle version, figée avant son calcul.

## 4. Nombres gelés repris des versions 0 à 40

- **Test de stabilité T3 :** 5 000 tirages, graine 2027 (graine 2028 pour le T3 confirmatoire des versions 6 et 26).
- **Simulations conjointes :** 10 000 tirages (version 8), graine 2027.
- **Effet minimal détectable :** au-delà d'un gain de 15 %, non concluant (versions 0 et 3).
- **Version 16 :** λ = 0,67 ; poids 0,60 et 0,40 ; une classe seule à partir de 70 %.
- **Version 26 :** la porte vers la version 2 ne s'ouvre que par le T3 confirmatoire (A, sinon B, sinon fermée).
- **Versions 27 à 39 :** inchangées.
- **Version 40 :** seuil d'accord 0,5 ; β strictement positif ; moyenne simple des codes d'une famille.
- **Critère du stock :** 10 % près, 80 % des familles, chaque année de 2015 à 2024.
- **Placebos :** marge d'équivalence 0,12 point de logarithme.
- **Tendances préalables :** bornes de Rambachan et Roth avec M̄ = 1.
- **Critères de retrait :** ceux de la section 5 de la version 0.

## 5. Ce que ce document n'autorise pas

Il ne change rien à ce que voient les élèves, n'ouvre pas la porte de la version 2 et ne calcule aucune projection 2035 tant
qu'elle est fermée. Il ne présente jamais la valeur médiane comme une mesure.
