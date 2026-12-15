# Robustesse 2035 — pré-enregistrement, version 40 : le niveau de tension de chaque famille, lu dans l'API de France Travail

Déposé le 14 décembre 2026 dans le dépôt public de SupCompass. L'empreinte SHA-256 de ce fichier est publiée sur la page
« Comment on calcule la robustesse 2035 » (`/robustesse`), à côté de celles des versions 0 à 39.

Cette version **s'ajoute** aux versions 0 à 39. Elle ne change aucune règle des versions 27 à 39 : elle remplit le niveau de
tension que la version 28 (section 3) laissait vide faute de source, décidé par le propriétaire le 14 décembre 2026. Le niveau est
calculé une fois, dans son propre fichier ; le calcul des modules 3.3 et 3.4 de la version 39 n'est pas refait. Tout reste en
ombre : la porte de la version 2 est fermée (version 26). Rien de ce que lit un élève ne change.

## 0. Journal des écarts

| Élément | Avant ou après lecture | Date | Ce qui avait été vu |
| --- | --- | --- | --- |
| La source du niveau : l'API « Marché du travail » de France Travail, pas le fichier complet de la Dares | après lecture | 14 décembre 2026 | le fichier complet de la Dares n'est pas déposé ; l'API sert l'indicateur de tension de 1 794 codes métiers de 2016 à 2025 ; au niveau des 225 familles de la Dares, la moyenne de ses anciens codes classe les 59 métiers publiés par la Dares en 2025 dans un ordre proche du sien (corrélation de rang 0,78) |
| L'API devient la source du niveau ; la version 27 (section 11) n'en faisait qu'un contrôle croisé du fichier de la Dares | après lecture | 14 décembre 2026 | le même constat : le fichier de la Dares n'est pas déposé, l'API couvre tous les codes métiers |
| Seuls les 531 codes du répertoire des métiers que la table officielle de la Dares relie aux familles ; les nouvelles fiches du ROME 4.0 laissées de côté | après lecture | 14 décembre 2026 | aucune table officielle ne relie les nouvelles fiches aux anciennes (l'API « Substitutions » ne liste aucun remplacement de fiche) ; un rattachement par les intitulés ajoute 265 fiches sans changer l'accord avec la Dares (0,78) |
| La moyenne simple des codes d'une famille, pas une moyenne pondérée par l'emploi | avant tout calcul | 14 décembre 2026 | l'API ne donne aucun emploi par code ; décidé par le propriétaire (« la moyenne simple de ses codes ») |
| L'échelle de la Dares par une droite ajustée sur ses 59 métiers publiés | avant tout calcul | 14 décembre 2026 | l'API et la Dares n'ont pas la même échelle (de 0,04 à 0,27 pour l'une, de −0,8 à 4 pour l'autre) ; la variation de la version 28 est calibrée sur l'échelle de la Dares |
| Le seuil d'accord de 0,5 au-dessous duquel aucun niveau n'est publié | après lecture | 14 décembre 2026 | l'accord mesuré, 0,78 |

L'accord avec la Dares a été mesuré avant ce dépôt : il est **exploratoire**. La droite, elle, n'a pas été calculée.

## 1. La source

- L'API « Marché du travail » de France Travail, indicateur `stat-perspective-employeur`, composante principale `PERSPECTIVE`
  (l'indicateur de tension), territoire national, année 2025, un appel par code métier.
- Le fichier téléchargé le 14 décembre 2026 : `data/francetravail/tension_rome.csv`, SHA-256
  `17e426029b03cb06b919ff3eb04db88288cbe12cd726a4ba62322796aa80e3e5` (mise à jour de l'API du 23 septembre 2026). Un autre
  fichier arrête le calcul.
- Le propriétaire a vérifié que les conditions d'utilisation de l'API permettent de republier ces chiffres.

## 2. Les codes et les familles

- Seuls les codes du répertoire des métiers de la table officielle de la Dares vers la nomenclature FAP-2009
  (`core.nomen_rome_fap2009`, 531 codes) sont lus. Une fiche du ROME 4.0 absente de cette table n'est pas lue.
- Une famille de « Les métiers en 2030 » reçoit les codes dont une famille FAP-2009 est l'un de ses membres (même règle que
  l'exposition à l'IA, version 28, section 4). Un code relié à deux familles compte dans chacune.
- **Niveau brut d'une famille** : la moyenne simple des valeurs 2025 de ses codes, chaque code une fois. Une famille sans aucun code
  lu n'a pas de niveau ; elle est nommée sur la page avec sa raison.

## 3. L'échelle de la Dares

- Les 59 métiers dont la Dares publie la tension 2025 (« Les tensions sur le marché du travail en 2025 », tableaux 1 et A, colonne
  « Tension »), codés en familles FAP-2021 à 225 postes.
- Pour chacun, `x` = la moyenne simple des valeurs 2025 de l'API des codes que la table officielle de la Dares (répertoire des
  métiers → FAP-2021, cinq premiers caractères) y relie ; `y` = la tension publiée par la Dares.
- Une droite `y = α + β x` est ajustée par moindres carrés ordinaires, sans poids. La page publie α, β, le R², le nombre de métiers
  et la corrélation de rang.
- **Niveau d'une famille** : `ten[r, 2025] = α + β × niveau brut[r]`.
- **Seuil.** Si la corrélation de rang est sous 0,5 ou si β n'est pas strictement positif, aucun niveau n'est publié et la page dit
  pourquoi.

## 4. Ce que le niveau devient

- La version 28 (section 3) publie la variation `ten[r, t] − ten[r, 2025]`. Quand la porte de la version 2 sera ouverte, la
  projection publiera `ten[r, t] = ten[r, 2025] + variation`, avec les mêmes centiles. Rien d'autre ne change.
- Le niveau est calculé **une fois**, dans `docs/robustesse/tension-niveau.json`, son empreinte dans son propre commit. Le calcul
  des modules 3.3 et 3.4 de la version 39 (`docs/robustesse/demande-offre-resultat.json`) n'est pas refait.

## 5. Nombres gelés repris des versions 0 à 39

- **Test de stabilité T3 :** 5 000 tirages, graine 2027 (graine 2028 pour le T3 confirmatoire des versions 6 et 26).
- **Simulations conjointes :** 10 000 tirages (version 8), graine 2027.
- **Effet minimal détectable :** au-delà d'un gain de 15 %, non concluant (versions 0 et 3).
- **Version 16 :** λ = 0,67 ; poids 0,60 et 0,40 ; une classe seule à partir de 70 %.
- **Version 26 :** la porte vers la version 2 ne s'ouvre que par le T3 confirmatoire (A, sinon B, sinon fermée).
- **Versions 27 à 39 :** inchangées.
- **Critère du stock :** 10 % près, 80 % des familles, chaque année de 2015 à 2024.
- **Placebos :** marge d'équivalence 0,12 point de logarithme.
- **Tendances préalables :** bornes de Rambachan et Roth avec M̄ = 1.
- **Critères de retrait :** ceux de la section 5 de la version 0.

## 6. Ce que ce document n'autorise pas

Il ne change rien à ce que voient les élèves, n'ouvre pas la porte de la version 2 et ne calcule aucune projection 2035 tant
qu'elle est fermée. Il ne baisse aucun seuil : un changement de seuil est une nouvelle version.
