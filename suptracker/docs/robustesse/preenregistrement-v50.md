# Robustesse 2035 — pré-enregistrement, version 50 : tout juger avec les données publiques disponibles aujourd'hui, une porte ouverte et un indice de confiance

Déposé le 15 décembre 2026 dans le dépôt public de SupCompass. L'empreinte SHA-256 de ce fichier est publiée sur la page
« Comment on calcule la robustesse 2035 » (`/robustesse`), à côté de celles des versions 0 à 49.

Cette version **s'ajoute** à la version 0 et aux versions 1 à 49. Les fichiers des versions précédentes ne sont pas réécrits.

Le propriétaire l'a décidée le 15 décembre 2026 : « La robustesse doit pouvoir être calculée à partir des données en source ouverte
et publique disponibles à ce jour », puis « Oui, rédige le pré-enregistrement 50 », puis « je souhaiterais que la porte reste ouverte
avec un indicateur de confiance ». Jusqu'ici, la porte vers la projection 2035
(version 2 du cahier des charges) attendait un test de stabilité refait sur des données d'insertion plus récentes que 2024 (versions
26 et 46). Ces données ne sont pas publiées. Cette version remplace cette attente par une mesure faite aujourd'hui, et le test de stabilité ne
ferme plus la porte : il fixe un **indice de confiance**, pour l'ensemble et pour chaque formation.

## 0. Journal des écarts

| Élément | Avant ou après lecture | Date | Ce qui avait été vu |
| --- | --- | --- | --- |
| Porte jugée sur les données publiées aujourd'hui, sans attendre de nouvelles données (sections 1 et 3) | **après** | 15 décembre 2026 | le T3 exploratoire de la version 46 : A 88,27 % stables et 2,20 % à deux classes ; B 91,25 % stables et 1,32 % à deux classes ; échec des deux |
| Profils lus sur toutes les promotions publiées (section 2) | **après** | 15 décembre 2026 | les mêmes résultats ; aucun profil ni aucune classe n'a été calculé sur une autre fenêtre de promotions |
| Écart au cahier des charges : profils sur les promotions 2019 à 2021 seulement | **après** | 15 décembre 2026 | décision du propriétaire : utiliser toutes les données publiques disponibles |
| Écart au cahier des charges : la porte ne demande plus de réussir le T3 ; le T3 fixe un indice de confiance (sections 3 et 4) | **après** | 15 décembre 2026 | décision du propriétaire ; les mêmes résultats de la version 46 ; les seuils de l'indice sont fixés ici, avant tout calcul de la version 50 |

Tout ce que cette version mesure porte sur des données **déjà vues** : ses résultats sont publiés comme tels. Elle ne change rien à ce
que lit un élève tant que le propriétaire n'a pas décidé, sur une maquette, d'afficher la projection (section 4).

## 1. Le principe

La robustesse est calculée et jugée avec les seules données ouvertes et publiques **disponibles le jour du calcul**. Aucune étape
n'attend un fichier futur pour être calculée ou pour ouvrir la porte. Les données publiées plus tard servent de **contrôles** : elles
confirment un résultat ou abaissent sa confiance (section 5).

## 2. Les profils lisent toutes les promotions publiées

Les profils de classe (version 16, section 6 ; version 17, section 2.5 ; version 18, section 1) sont les centiles 10, 30, 70 et 90,
pondérés par le nombre de sortants, de chaque cellule (unité, promotion), une cellule comptant une fois. Seule la fenêtre change :

- **Emploi stable (E1), à chaque horizon :** toutes les promotions où InserSup publie la cellule dans l'entrepôt du calcul. Dans
  l'entrepôt actuel, à partir de 2019 ; les plus récentes sont 2023 à 24 et 30 mois et 2024 à 12 et 18 mois.
- **Salaire rapporté au seuil :** les mêmes promotions, quand le salaire de la cellule est publié.
- **BTS (Inserjeunes, emploi à 24 mois) :** toutes les promotions publiées ; dans l'entrepôt actuel, 2019 à 2023.

**Inchangés :** le seuil de salaire (médiane des trois médianes nationales des versions 17 et 18, en euros de 2021), les centiles,
les pondérations, les lois des formations (modèle 3.6, qui lisait déjà toutes les promotions), λ = 0,67, les poids 0,60 et 0,40, le
plafond, la règle des 70 % pour une classe seule, et les classements A et B de la version 26.

Ce changement rend les profils plus représentatifs. **Il n'est pas fait pour rendre le classement plus stable**, et rien ne garantit
qu'il le fasse : les frontières bougent, les formations proches d'une frontière aussi.

## 3. Le test de stabilité du jour

1. **Les classes** sont recalculées une fois, pour A et pour B, avec les profils de la section 2 et les 2 000 tirages de la version 16.
2. **Le T3** est celui de la version 46, section 1 (lecture affichée), inchangé : 5 000 perturbations, leurs lois, 500 tirages
   communs. Il est tiré avec la **graine 2028**, celle que les versions 6, 26 et 46 réservaient au test confirmatoire, et qui n'a
   jamais servi.
3. **Sa mesure d'ensemble est inchangée :** part des formations stables, part à deux classes d'écart ou plus, rapport aux changements
   de la référence. La règle de la version 46 (90 %, 1 %, la moitié) est toujours calculée et publiée : « réussi » ou « raté ».
4. **Sa mesure par formation est nouvelle :** pour chaque formation, la part des 5 000 perturbations où sa classe perturbée reste dans
   sa lecture affichée (sa **stabilité**), et la part où elle s'en écarte de deux classes ou plus.
5. **Un seul essai.** Le résultat est écrit une fois et n'est jamais refait sur ces données. Il n'est permis ni de changer un seuil,
   ni de choisir une autre fenêtre de promotions, ni de refaire un tirage.

## 4. La porte reste ouverte, avec un indice de confiance

### 4.1 La porte

La porte vers la version 2 s'ouvre quand la couverture atteint 60 % et que le T4 de la version 16 est réussi (conditions inchangées).
**Le T3 ne la ferme plus.** Le classement retenu est **A si A réussit la règle de la version 46, sinon B**, dans l'ordre de la version
26, sans autre choix.

### 4.2 L'indice de confiance d'ensemble (classement retenu)

- **Élevée :** la règle de la version 46 est réussie (au moins 90 % stables, au plus 1 % à deux classes d'écart).
- **Moyenne :** au moins 85 % stables et au plus 2 % à deux classes d'écart.
- **Faible :** sinon.

### 4.3 L'indice de confiance de chaque formation

- **Élevée :** stabilité d'au moins 90 % et au plus 1 % des perturbations à deux classes d'écart.
- **Moyenne :** stabilité d'au moins 70 % et au plus 5 % à deux classes d'écart.
- **Faible :** sinon.

L'indice d'une formation ne dépasse jamais l'indice d'ensemble. Il ne remplace pas la confiance de son chiffre d'emploi stable
(échelle des versions 12 à 14, 49) : les deux sont publiés côte à côte, chacun avec ce qu'il mesure.

### 4.4 Ce qui est publié

La projection 2035 est calculée selon les versions 16, 27, 28, 46 et 47 et publiée sur la page de méthode, avec son indice de
confiance d'ensemble, la répartition des formations entre les trois niveaux, et la mention « mesuré sur des données déjà vues ». Elle
ne remplace rien sur les pages des élèves avant que le propriétaire ait vu une maquette et décidé.

## 5. Les données futures deviennent des contrôles

Chaque jugement que les versions précédentes renvoyaient à de nouvelles données reste prévu, avec ses règles figées, mais il ne
bloque plus rien :

- le T3 sur des données d'insertion plus récentes que 2024, graine 2029 ;
- les prévisions gelées de la promotion 2025 (T4 prospectif, version 16) et le test C de la version 10 ;
- l'emprunt des BTS (prochain millésime d'Inserjeunes) ;
- le stock (version 46, section 2.5) sur la première année d'emploi publiée par la Dares après 2024 ;
- le niveau D (Céreq, Génération 2021 par diplôme) ;
- LIFT, quand ses séries s'allongent.

**Règle :** un contrôle réussi ne change que la mention (« confirmé »). Un contrôle raté abaisse d'un niveau l'indice de confiance
d'ensemble de la projection (jamais sous « faible »), ou remet en ombre un élément qui n'a pas d'indice ; la page le dit. Les critères de retrait de la version 0, section 5, s'appliquent en plus.

## 6. Le calcul

Fait une fois par un script, qui doit d'abord :

1. retrouver exactement les profils publiés (version 16, fenêtres 2019-2021 et 2020-2022), sinon il s'arrête sans rien écrire ;
2. vérifier que l'entrepôt du calcul est celui dont l'empreinte est enregistrée avec les classes de la version 26.

Il écrit `docs/robustesse/porte-v50.json` (profils, classes A et B, T3, porte, indices de confiance), avec l'empreinte de ce document ; l'empreinte du
fichier est publiée dans son propre commit.

## 7. Nombres gelés repris des versions 0 à 49

- **Test de stabilité T3 :** 5 000 perturbations ; 500 tirages communs ; seuils 90 % et 1 % ; au plus la moitié des changements de
  la référence ; lecture affichée de la version 46.
- **Classes :** λ = 0,67 ; poids 0,60 et 0,40 ; une classe seule à partir de 70 % ; centiles 10, 30, 70 et 90.
- **Porte :** couverture d'au moins 60 % ; T4 de la version 16 ; ordre A puis B (version 26).
- **Indice de confiance (section 4) :** ensemble 90 % / 1 % (élevée), 85 % / 2 % (moyenne) ; formation 90 % / 1 % (élevée),
  70 % / 5 % (moyenne).
- **Graines :** 2027 pour les tirages exploratoires des versions précédentes, 2028 pour le T3 du jour (section 3), 2029 pour le T3
  de contrôle sur de nouvelles données (section 5).
- **Simulations conjointes :** 10 000 tirages (version 8), graine 2027.
- **Effet minimal détectable :** au-delà d'un gain de 15 %, non concluant (versions 0 et 3).
- **Placebos :** marge d'équivalence 0,12 point de logarithme.
- **Tendances préalables :** bornes de Rambachan et Roth avec M̄ = 1.
- **Critères de retrait :** ceux de la section 5 de la version 0.

## 8. Ce que ce document n'autorise pas

Il ne change rien à ce que lisent les élèves. Il n'autorise pas à refaire le T3 du jour, à choisir entre A et B autrement que dans
l'ordre de la version 26, ni à changer la règle des 70 %, un seuil de l'indice de confiance ou la fenêtre des promotions au vu du
résultat.
