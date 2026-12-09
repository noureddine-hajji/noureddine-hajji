# Robustesse 2035 — pré-enregistrement, version 7 : le modèle commun d'exposition à l'IA, précisé avant son calcul

Déposé le 9 décembre 2026 dans le dépôt public de SupCompass. L'empreinte SHA-256 de ce fichier est publiée sur la page
« Comment on calcule la robustesse 2035 » (`/robustesse`), à côté de celles des versions 0 à 6.

Cette version **s'ajoute** aux versions 0 à 6. Elle ne change aucune règle déjà fixée. La section 3 de la version 3 décrit le
modèle à un facteur du module 3.1. Elle laisse des choix de calcul ouverts. Cette version les fixe tous, **avant** que le modèle
soit estimé sur les données réelles. Le propriétaire a demandé ce modèle le 9 décembre 2026.

## 0. Ce qui a été vu avant ce dépôt

- La table des corrélations de rangs entre les cinq indices (version rm1-e), publiée depuis le 6 décembre 2026.
- La couverture des groupes ISCO du site, lue le 9 décembre 2026 : sur 382 groupes, 368 ont les cinq indices, 5 en ont
  quatre, 3 en ont trois, 4 en ont deux et 2 un seul.
- La répartition publiée des groupes de l'OIT par gradient : 231 « Not Exposed », 84 « Minimal Exposure », puis 17, 44, 38
  et 13 groupes pour les gradients 1 à 4 (tous les groupes ISCO de l'OIT, pas seulement ceux du site).
- Aucune estimation du modèle sur les données réelles, aucune charge, aucun résultat du critère d'acceptation n'a été calculé
  avant ce dépôt. Le programme a seulement été essayé sur des données simulées à partir du modèle lui-même (section 4).

## 1. Données

- **Groupes :** les groupes ISCO-08 à quatre chiffres du site (le périmètre de la version rm1-e), mesurés au calcul.
- **Un groupe entre dans le modèle s'il a au moins deux des cinq indices.** Un groupe avec un seul indice n'a pas
  d'exposition commune.
- **Indices continus** (OCDE, Eloundou GPT-4 β, Felten, LIFT) : scores normaux par les rangs, Φ⁻¹((r − 0,5) / n), r étant
  le rang moyen (ex æquo) parmi les n groupes du périmètre qui ont l'indice.
- **OIT :** son gradient publié, en six classes ordonnées : « Not Exposed », « Minimal Exposure », puis les gradients 1, 2,
  3 et 4. Cinq seuils croissants, une erreur de variance 1 (probit ordonné).

## 2. Modèle et estimation

- **Modèle :** celui de la version 3, section 3. L'erreur commune ς touche l'OIT, Eloundou et LIFT avec une seule charge γ.
  γ est positif ou nul (le signe de ς n'est pas identifié). λ(OIT) est positif.
- **Variances propres :** une par indice continu, au moins 0,01.
- **Intégrale :** sur e et sur ς, chacun par Gauss-Hermite à 40 points, soit 1 600 nœuds par groupe.
- **Algorithme :** maximum de vraisemblance par quasi-Newton (BFGS), avec le gradient exact (identité de Fisher : la moyenne a
  posteriori du gradient de la vraisemblance complète) et une recherche de pas. Arrêt quand la log-vraisemblance gagne moins
  de 1e-7 en valeur relative, ou après 2 000 itérations. La version 3 ne fixait pas l'algorithme : seul le maximum compte.
- **Départ :** λ = 0,7, γ = 0,3, variances 0,5, seuils tirés des parts observées des six classes de l'OIT.

## 3. Incertitude

- **Rééchantillonnage :** 200 tirages des groupes avec remise, graine 2027. Chaque réestimation part du modèle estimé sur
  tous les groupes, avec ou sans l'indice retiré.
- **Charge de chaque indice :** l'estimation sur tous les groupes, avec l'intervalle des 5ᵉ et 95ᵉ centiles des 200
  réestimations. Un intervalle qui contient zéro dit l'indice « sans poids mesurable ».
- **Exposition d'un groupe :** le mélange, à poids égaux, de ses 200 lois a posteriori, chacune calculée avec les paramètres
  d'un rééchantillonnage et les indices du groupe. Elle est publiée par sa moyenne et son intervalle à 80 %. Ces lois sont
  calculées sur une grille fine de e (pas de 0,025 entre −6 et 6), l'intégrale sur ς gardant ses 40 points.

## 4. Critère d'acceptation, lu exactement

- **Pour chaque indice q, à tour de rôle,** et pour chacun des 200 rééchantillonnages :
  1. le modèle est réestimé sans q ;
  2. l'équation de q est réestimée sur l'exposition de ce modèle, tous ses autres paramètres fixés : α(q), λ(q) et la variance
     propre de q (pour l'OIT, ses cinq seuils et λ(OIT)). La charge commune γ reste celle du modèle sans q. C'est ce que veut
     dire « ramené à l'échelle de l'indice retiré ».
- **Pourquoi cette lecture.** Une simulation où le modèle est exact l'a montré avant ce dépôt : appliquer à l'exposition du
  modèle sans q la charge de q dans le modèle complet fait échouer un modèle exact (65 % de couverture pour Felten). Sans q,
  l'exposition n'est plus tout à fait la même combinaison des indices.
- **Valeur prédite de q pour un groupe :** α(q) + λ(q) · e + γ(q) · ς + ε(q), (e, ς) suivant la loi a posteriori du modèle
  sans q, sachant les AUTRES indices du groupe. γ(q) est nul pour l'OCDE et Felten. L'erreur propre ε(q) est comprise.
- **Couvert :** la probabilité prédite sous la valeur observée (sa place dans la loi prédite) est entre 10 % et 90 %. Elle est
  lue sur 10 tirages par rééchantillonnage, 2 000 par groupe, graine 2027 avec un flux par indice. Pour l'OIT, la classe observée c couvre la part de
  l'intervalle [F(c − 1) ; F(c)] comprise entre 10 % et 90 % : une classe ne peut pas être « à moitié » sans cette règle.
- **Groupes comptés :** ceux qui ont q et au moins deux autres indices.
- **Réussite :** la part couverte est entre 70 % et 90 %, bornes comprises, pour chacun des cinq indices. Un seul indice hors
  de ces bornes fait échouer le modèle. Sur 380 groupes simulés à partir du modèle lui-même (20 rééchantillonnages), les
  cinq parts vont de 79,1 % à 79,8 %.
- **En cas d'échec :** l'exposition reste celle de l'OIT seule. La page de méthode publie l'échec et les cinq parts.

## 5. Ce que ce modèle ne fait pas encore

- **Aucun niveau affiché ne change.** Le modèle est calculé en ombre et lu par la page de méthode seulement.
- **a et u ne sont pas calculés.** La version 3 les réserve au module de demande, et le module de demande gelé par la version
  5 ne les utilise pas. Ils viendront avec le premier module qui s'en sert, dans un nouveau pré-enregistrement.
- **Aucun indice n'est déclaré « meilleur ».** Le poids de chacun est sa charge mesurée, avec son intervalle.

## 6. Nombres gelés repris des versions 0 à 6

- **Test de stabilité T3 :** 5 000 tirages, graine 2027 (graine 2028 pour le T3 confirmatoire de la version 6).
- **Garde-fou :** recalcul des scores publiés à 0,15 point près.
- **Placebos :** marge d'équivalence 0,12 point de logarithme.
- **Tendances préalables :** bornes de Rambachan et Roth avec M̄ = 1.
- **Critères de retrait :** ceux de la section 5 de la version 0.
- **Module 3.1 :** 40 points de Gauss-Hermite, 200 rééchantillonnages, intervalle à 90 % des charges, couverture entre 70 %
  et 90 % (version 3, section 3).
