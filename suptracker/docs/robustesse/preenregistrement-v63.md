# Robustesse 2035 — pré-enregistrement, version 63 : quatre corrections à la version 62, avant toute mise en ligne

Déposé le 28 décembre 2026, avant le code qui l'applique. L'empreinte SHA-256 de ce fichier sera publiée sur la page de méthode
détaillée (`/robustesse-technique`), à côté de celles des versions 0 à 62. Rien de ce que décrivent les versions 62 et 63 ne paraît sur le
site avant l'accord du propriétaire.

Cette version **s'ajoute** à la version 0 et aux versions 1 à 62. Les fichiers des versions précédentes ne sont pas réécrits.

**La règle des messages (version 62, section 2) ne change pas** : ni une coupure, ni une lecture, ni une cause, ni un message, ni un des
23 assemblages gelés. Deux relectures indépendantes de la version 62 ont trouvé les défauts corrigés ici.

## 0. Journal des écarts

| Choix | Avant ou après lecture | Date | Ce qui avait été vu |
| --- | --- | --- | --- |
| Les réglages de la mesure publiée dans la version 62, section 9 (60 reprises de 100 tirages, graine 5) | **après** | 27 décembre 2026 | ils viennent du script du jury, dont le résultat (89 %) était déjà connu. La version 62 ne le disait pas |
| La version 62 complétée une fois, avant toute publication | **après** | 27 décembre 2026 | un premier calcul avait démarré. L'ajout portait sur des nombres gelés à rappeler et sur ces réglages ; la règle n'avait pas bougé |
| 500 reprises au lieu de 60, avec une marge (section 1) | **après** | 28 décembre 2026 | avec d'autres graines, 60 reprises donnaient de 89 à 91 % ; de 250 à 500 donnaient environ 90 % |
| Une formation sans message compte dans le test A (section 2) | **avant** toute donnée du test A | 28 décembre 2026 | aucune nouvelle livraison |
| La coupure 0,40 lue avant l'arrondi (section 3) | **après** | 28 décembre 2026 | 4 métiers sur 1 010 dont la page dit « peu exposé » et la liste « plus forte » |

## 1. La mesure publiée : la règle refaite avec d'autres poids centraux

Elle remplace les réglages de la version 62, section 9. **500 reprises de 100 tirages, graine 5.** Chaque part est la moyenne des 500
reprises. Sa marge est de deux erreurs types (écart type des reprises, divisé par la racine de 500, fois 2).

La page compare la part des formations jugées qui gardent leur réponse à la barre de 90 % :

- barre à l'intérieur de la marge : la page dit que c'est à peu près la barre, sans dire « réussi » ni « raté » ;
- sinon : « moins » ou « plus » que la barre.

La part gardée par chacun des 23 assemblages gelés est aussi mesurée. Comme dans la version 62, cette mesure décrit la règle et ne décide de rien. Elle ne
fait **jamais** dire que T3 est réussi.

## 2. Le test A

- **Qui sort du compte :** seule une formation absente des données lues est « partie ». Une formation encore présente, mais qui a perdu son score ou son
  message, **n'a pas gardé** son message. Les barres ne changent pas : 90 % des formations, 21 assemblages sur 23, aucun message opposé.
- **Qui le lit :** chaque construction le calcule, garde son résultat et prévient le propriétaire quand il est raté. La page de méthode
  détaillée le dit alors.
- **Ce qui reste fait à la main :** une construction ne connaît pas la précédente. Rendre silencieux un assemblage qui a bougé jusqu'à deux
  constructions de suite, puis retirer les deux messages au deuxième échec, demande une décision et une modification du code.

## 3. L'exposition d'un métier : la coupure à 0,40

La page d'un métier lit son exposition avant l'arrondi à la quatrième décimale. La liste d'une formation lit la valeur arrondie. Un métier « peu exposé » sur sa
page ne reçoit donc jamais « plus forte » dans la liste : il reçoit « proche ». Les autres coupures de la version 62, section 4, ne changent pas.

## 4. Nombres gelés repris des versions 0 à 62

- **Loi des poids :** Dirichlet, coefficient de variation 0,25 sur le plus grand poids ; graine 2027.
- **Test de stabilité T3 :** 5 000 perturbations ; seuils 90 % et 1 %, inchangés, toujours ratés par le modèle publié.
- **Règle des messages :** 30 % à chaque bout ; 2 000 tirages, tenue 80 % ; six lectures ; médiane pour les deux moitiés ; trois métiers distincts.
- **Test B :** version 62, section 6, sans changement ; 20 000 tirages, graine 2031.
- **Placebos :** marge d'équivalence 0,12 point de logarithme.
- **Tendances préalables :** bornes de Rambachan et Roth avec M̄ = 1.
- **Critères de retrait :** ceux de la version 0, section 5, et de la version 62, sections 5 et 6.

## 5. Ce que ce document n'autorise pas

La même chose que la version 62, section 10. Un défaut trouvé ensuite demande une nouvelle version.
