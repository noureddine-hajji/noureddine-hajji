# Plan des sprints 17 à 26 (1er janvier 2027)

Suite de `sprints_janvier_2027.md`, après trois audits indépendants du site entier le 1er janvier 2027. Les rapports et les fiches
détaillées restent hors du dépôt ; ce fichier donne la liste, l'ordre et les règles.

## Ce qui est accepté

- Le 1er janvier 2027, le propriétaire a accepté les **20 PR du noyau** (colonne « Noyau ») : codées et fusionnées en autonomie, chacune quand tout est
  vert et que sa note atteint 85 sur 100. Les mots entre « » du journal `.claude/decisions.md` font foi.
- Toute autre PR, et tout chiffre, règle ou texte qui n'est pas dans sa fiche, attend son accord.
- Gel du 18 janvier au 11 mars 2027 : des corrections seulement. Dernière mise en ligne risquée le 15 janvier. Si le temps manque, on retire d'abord
  17.6, puis 19.3, 18.7 et 19.4.
- Une autre session suit `sprints_janvier_2027.md` (13.1 à 15.8). Le sprint 20 touche « Mes vœux » : il attend ses PR 13.1 à 13.3.

## La porte : 85 sur 100

Codex relit le brouillon sur GitHub ; la session qui mène vérifie et note elle-même, sur le résultat réel (propriétaire, 2 janvier 2027 ; avant : deux
relecteurs indépendants). Chaque critère doit atteindre 70 % de ses points, sans défaut majeur
ouvert. Une note sous 85 revient au codeur, deux fois au plus, puis la question va au propriétaire.

| Critère | Points |
|---|---|
| Le résultat est juste, recompté à part | 25 |
| La preuve attrape les bugs semés, y compris ceux du relecteur | 10 |
| Vu en vrai : téléphone, sombre et clair, clavier, 0 erreur | 10 |
| Les mots : français simple, vouvoiement, 30 mots au plus | 15 |
| Le code : lisible, sans doublon, au bon endroit | 15 |
| Un seul sujet, sans effet de bord | 10 |
| La suite complète passe sur GitHub | 15 |

## Ordre et taille

| PR | Sujet | Taille | Audit | Noyau |
|---|---|---|---|---|
| **Sprint 17** | **Urgent : aider, ne pas tomber, ne pas afficher de faux** (du 2 au 6 janvier) |  |  |  |
| 17.1 | Un diplôme absent ne casse plus une page | petite | Serveur | oui |
| 17.2 | Le 3114 en haut de la page d'aide | petite | Conseils | oui |
| 17.3 | Bachelors : le chiffre du bachelor d'abord, puis le cas d'un bac + 5 | moyenne | Chiffres | oui |
| 17.4 | Écoles vétérinaires : fermées à qui a déjà le bac | petite | Conseils | oui |
| 17.5 | Frais en francs Pacifique : ne plus les lire en euros | petite | Chiffres | oui |
| 17.6 | Page métier : le taux 2026 en premier | petite | Chiffres | oui |
| 17.7 | Liste partagée : signaler une formation absente de la carte 2027 | petite | Règles officielles | oui |
| **Sprint 18** | **Trouver : portes ouvertes, mots, villes** (du 6 au 12 janvier) |  |  |  |
| 18.1 | Portes ouvertes : les deux séances du même jour | moyenne | Serveur | oui |
| 18.2 | Portes ouvertes : deux sources, deux dates | petite | Chiffres |  |
| 18.3 | La recherche comprend les mots courants | moyenne | Serveur | oui |
| 18.4 | Ville non reconnue : le dire là où l'élève regarde | petite | Interface | oui |
| 18.5 | « Psychologue » : ne plus l'annoncer comme métier principal | petite | Conseils |  |
| 18.6 | Apprentissage : corriger « aucune statistique » | moyenne | Chiffres |  |
| 18.7 | « Portes ouvertes » dans les deux menus | petite | Interface | oui |
| **Sprint 19** | **Rien ne fuit, rien ne se perd** (du 8 au 15 janvier) |  |  |  |
| 19.1 | Partage d'une liste : le lien et son message | petite | Vie privée | oui |
| 19.2 | Transfert vers un autre appareil : le message final | petite | Vie privée | oui |
| 19.3 | Partage hors terminale : la case du profil | petite | Vie privée | oui |
| 19.4 | Plusieurs onglets ouverts : le profil | petite | Vie privée | oui |
| 19.5 | Projet motivé : ne pas perdre un texte non enregistré | petite | Vie privée |  |
| 19.6 | Mode classe : une phrase exacte sur l'onglet fermé | petite | Vie privée |  |
| 19.7 | Agenda : une phrase juste pour tous | petite | Conseils |  |
| **Sprint 20** | **« Mes vœux » : des conseils justes** (du 10 au 15 janvier, si l'autre session a fini 13.1, 13.2 et 13.3) |  |  |  |
| 20.1 | Académie inconnue : « solide seulement si… » | moyenne | Conseils | oui |
| 20.2 | La page du parent dit la même chose que l'élève | petite | Conseils | oui |
| 20.3 | Sans moyenne : dire que le nombre peut être trop optimiste | petite | Conseils | oui |
| 20.4 | Garder visible le conseil d'un deuxième vœu solide | petite | Conseils | oui |
| 20.5 | Plan B : une licence limitée à 5 % n'est plus « plus accessible » | petite | Conseils | oui |
| 20.6 | « Compléter ma liste » : le vrai diplôme et l'année | petite | Conseils |  |
| 20.7 | Une panne ne ressemble plus à une liste vide | petite | Interface |  |
| 20.8 | Adultes et IFSI : dire la voie hors Parcoursup | petite | Conseils |  |
| 20.9 | « Avant de confirmer » : frais des concours et Sciences Po Paris | petite | Règles officielles |  |
| **Sprint 21** | **Début du gel : des chiffres bien nommés** (du 18 au 31 janvier) |  |  |  |
| 21.1 | Écrire la règle des prévisions avant de voir 2026 | moyenne | Règles officielles |  |
| 21.2 | « Solide » en bac techno et pro : dire quel taux est relu l'année d'avant | petite | Règles officielles |  |
| 21.3 | Deux écoles d'un même vœu de BUT : ne pas annoncer deux vœux solides | petite | Conseils |  |
| 21.4 | Comparateur en réorientation : d'abord le chiffre de la personne | petite | Chiffres |  |
| 21.5 | Dire de qui parle chaque chiffre de sortie | petite | Chiffres |  |
| 21.6 | « Où je me situe » : dire qui est compté | petite | Chiffres |  |
| 21.7 | Liste partagée : expliquer les zones avec la règle du bac de l'élève | petite | Conseils |  |
| 21.8 | Robustesse 2035 : dire la limite sur la fiche | petite | Conseils |  |
| **Sprint 22** | **Suite du gel : petites corrections** (février 2027) |  |  |  |
| 22.1 | Des contrôles moins longs avant chaque correction | moyenne | Technique |  |
| 22.2 | « Où je me situe » : toute la liste, au clavier aussi | petite | Interface |  |
| 22.3 | « Vraie sélectivité » : plus de choix cassés | petite | Interface |  |
| 22.4 | Menu « Plus » visible à 200 % de zoom | petite | Interface |  |
| 22.5 | Estimation au-dessus de 100 % : écrire qu'elle est plafonnée | petite | Chiffres |  |
| 22.6 | Budget : dire la limite du loyer, et n'en compter aucun à distance | petite | Chiffres |  |
| 22.7 | Emplois saisonniers : montrer la vraie incertitude | petite | Chiffres |  |
| 22.8 | Salaire d'un métier : nommer la profession du bas de la fourchette | petite | Chiffres |  |
| 22.9 | Robustesse 2035 : remplacer « quels que soient nos réglages » | petite | Conseils |  |
| 22.10 | Salaires : sans le fichier d'exceptions, ne rien afficher de faux | petite | Technique |  |
| 22.11 | « Ma liste en une page » tient sur une feuille, ou garde l'essentiel devant | moyenne | Interface |  |
| 22.12 | « 360 formations » et noms courts des spécialités | petite | Conseils |  |
| 22.13 | Un seul nom pour les « autres paires » de spécialités | petite | Conseils |  |
| 22.14 | Le sigle MELEC dans la liste du profil | petite | Conseils |  |
| 22.15 | Plan B : dire la bonne distance | petite | Conseils |  |
| 22.16 | Lieu 2027 : la bonne ville pour le loyer | petite | Chiffres |  |
| 22.17 | Carte : les cercles ne se cachent plus entre eux | petite | Interface |  |
| **Sprint 23** | **Passage au 12 mars et aux données 2026** (prêt fin février, en ligne avant le 12 mars) |  |  |  |
| 23.1 | Après le 11 mars : ne plus conseiller d'ajouter une formation | moyenne | Conseils |  |
| 23.2 | Un candidat d'écart ne retire plus un rapport de jury | petite | Chiffres |  |
| 23.3 | Garder le chiffre du bac de l'élève quand 2026 n'en a pas | petite | Chiffres |  |
| 23.4 | Une ligne datée dans « Mes vœux » le jour du passage à 2026 | petite | Conseils |  |
| 23.5 | Construction des données : signaler une perte avant le blocage | petite | Technique |  |
| **Sprint 24** | **Juin : les réponses** (en ligne avant le 1er juin) |  |  |  |
| 24.1 | Du 1er au 7 juin : classer ses vœux en attente | moyenne | Règles officielles |  |
| 24.2 | « Après le 1er juin » : que faire après des refus | petite | Conseils |  |
| **Sprint 25** | **Après le 11 mars : vos choix** (printemps 2027) |  |  |  |
| 25.1 | « Privé (payant) » au lieu de « Privé hors contrat (payant) » | moyenne | Interface |  |
| 25.2 | Recherche : le formulaire s'affiche tout de suite | moyenne | Interface |  |
| 25.3 | Recherche : la page ne saute plus pendant le chargement | petite | Interface |  |
| 25.4 | Ouvrir une offre en apprentissage par son numéro | moyenne | Chiffres |  |
| 25.5 | « Mes vœux » : trois raccourcis | petite | Interface |  |
| 25.6 | Haut de la fiche au téléphone | moyenne | Interface |  |
| 25.7 | Comparateur : un lien visible | petite | Interface |  |
| 25.8 | Baisse de fiabilité : comparer la ligne de l'élève quand elle existe aux deux campagnes | moyenne | Règles officielles |  |
| 25.9 | Boursiers : le taux minimum dans « Mes vœux » | petite | Chiffres |  |
| 25.10 | Fin de séance : pouvoir effacer seulement sa séance | petite | Vie privée |  |
| 25.12 | Retirer une coordonnée : une procédure complète | moyenne | Vie privée |  |
| 25.13 | « Je ne sais pas quoi faire » : dire que le bac n'est pas pris en compte | petite | Conseils |  |
| 25.14 | « Je ne sais pas quoi faire » : prépa ECT et BUT Science des données | moyenne | Conseils |  |
| 25.15 | D'une académie à toutes les formations du diplôme en France | petite | Interface |  |
| 25.16 | Compter les partages et les dates ajoutées à un agenda | petite | Vie privée |  |
| 25.17 | « Où je me situe » dans les menus | petite | Interface |  |
| 25.18 | Une page qui liste tous les métiers | petite | Interface |  |
| 25.19 | « Retirer » un vœu peut s'annuler | petite | Interface |  |
| 25.20 | « Je me réoriente » : chercher par mot et mieux dire les listes vides | petite | Conseils |  |
| 25.21 | Une page « Après un bac pro » | moyenne | Conseils |  |
| **Sprint 26** | **Après le 11 mars : ménage du code** (printemps 2027) |  |  |  |
| 26.1 | Un plafond pour le poids du script | petite | Technique |  |
| 26.2 | Le README dit comment le site est vraiment mis en ligne | petite | Technique |  |
| 26.3 | Retirer la mesure « solide » que plus aucune page ne lit | petite | Technique |  |
| 26.4 | Retirer Docker et simplifier le lancement local | petite | Technique |  |
| 26.5 | Menus : de vraies adresses pour les pages publiques | petite | Interface |  |
| 26.6 | Boutons alignés, même écriture et en-tête plus court | petite | Interface |  |
| 26.7 | Charger à part les pages rarement ouvertes | grande | Technique |  |
| 26.8 | Ranger les 14 étapes de la robustesse dans une seule fonction | moyenne | Technique |  |
