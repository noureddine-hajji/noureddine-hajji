# Plan des sprints après l'audit du 27 décembre 2026

Objectif : tout livrer avant le gel du 18 janvier 2027, en autonomie, une PR après l'autre.
Source : l'audit complet du 27 décembre 2026 (huit spécialistes, moyenne 73,1 sur 100). Les rapports détaillés restent hors du dépôt.

## Comment lire ce plan

- Chaque PR a : ce que l'élève verra, le texte proposé, où cela se trouve dans le code, la preuve attendue.
- « Vérifié » = je l'ai reproduit moi-même. « À vérifier d'abord » = à reproduire avant de coder ; si ce n'est pas reproduit, la PR ne le traite pas.
- Les textes entre « » sont ceux que je propose d'afficher. Ils suivent vos règles : vouvoiement, 30 mots au plus, jamais de « chances ».

## Ordre et taille

| Sprint | PR | Sujet | Taille | Quand |
|---|---|---|---|---|
| 1 | 1.1 | Taux 2026 en grand pour tous les profils | petite | tout de suite |
| 1 | 1.2 | Frais des nouvelles formations | petite | avant le gel |
| 1 | 1.3 | Phrases fausses ou contradictoires | petite | avant le gel |
| 2 | 2.1 | Bouton « Retour » et retour à la fiche après le profil | petite | avant le gel |
| 2 | 2.2 | Recherche : Marseille, métiers courants | petite | avant le gel |
| 3 | 3.1 | Tests allégés : même sécurité, attente plus courte | moyenne | avant le gel |
| 4 | 4.1 | Tenir le pic : Plan B, accueil, erreurs | moyenne | avant le gel |
| 4 | 4.2 | Consignes d'incident et surveillance | petite | avant le gel |
| 5 | 5.1 | Clavier, téléphone, carte chargée à la demande | petite | avant le gel |
| 5 | 5.2 | Recherche plus fluide sur téléphone | moyenne | avant le gel |
| 5 | 5.3 | Cartes de résultat plus courtes | moyenne | avant le gel, après votre accord sur les captures |
| 6 | 6.1 | Kit de classe et simulateur officiel | petite | avant le gel |
| 6 | 6.2 | « Je ne sais pas quoi faire » garde vos pistes | moyenne | avant le gel si le temps le permet |
| 7 | 7.1 | Google, calendrier, partage | petite | avant le gel |
| 7 | 7.2 | Confiance et mentions légales | petite | avant le gel, textes soumis avant |
| 8 | 8.1 à 8.3 | Découpage du code | grande | le plus tôt possible, sans date limite |
| 9 | 9.1 | Fiche formation plus courte | moyenne | accord donné sur les captures le 30 décembre 2026 |
| 10 | 10.1, 10.2 | Accessibilité de fond, prévisions par mention | moyenne | dès que possible |

**Pourquoi cet ordre pour vos trois demandes**
- **Tests allégés : dès le sprint 3.** Chaque PR attend aujourd'hui 45 minutes ou plus. Alléger tôt fait gagner du temps sur toutes les PR suivantes, sans rien changer pour les élèves.
- **Cartes plus courtes : sprint 5, avant le gel.** Sur téléphone, un élève voit un résultat et demi par écran. C'est utile dès janvier. Rien n'est retiré : le détail se déplie.
- **Découpage du code : le plus tôt possible, sans date limite** (votre décision du 29 décembre 2026 ; le plan disait « après le 11 mars »). C'est le changement le plus risqué : 176 de nos 223 contrôles lisent ce fichier. Il avance donc par petites PR, chacune prouvée avant la suivante.

---

## Sprint 1 : des chiffres justes pour chaque élève

### PR 1.1 : le taux 2026 en grand pour tous les profils (vérifié)
- **Problème.** Un élève de bac général sans chiffre publié pour ses spécialités lit « Taux d'accès officiel 99 % » (2025, sans année) sur la formation 9641. Le taux 2026 est 51 %. « Mes vœux » et la fiche sans profil montrent bien 2026. Environ une formation sur six est concernée.
- **Après.** La tuile et la carte de recherche affichent, comme sans profil : « Taux d'accès 2026 : 51 % », puis en petit « tous candidats · officiel 2025 : 99 % · pas de chiffre publié pour vos deux spécialités ni pour le bac général ». Sans taux 2026 : « Taux d'accès officiel 2025 : 99 % », l'année toujours écrite.
- **Exécution.** `static/app.js` : `PR_SOURCE.officiel` (~4434), `head = pr.source === "officiel"` (~4445), `profileRateTile(...)` (~4496), `dblParts` (~8570, carte de recherche). Reprendre ce que font la tuile sans profil et `estimLeadTile` (bac techno). Aucune zone ne change.
- **Preuve.** Red team : pour 600 formations × profil général sans paire publiée, la fiche, la carte, « Mes vœux » et la page sans profil donnent la même année et le même taux. Navigateur : 9641, 10350, 23496 en clair, sombre, téléphone.

### PR 1.2 : les frais des nouvelles formations (vérifié sur un cas)
- **Problème.** Les 1 708 nouvelles formations 2027 n'ont aucune section « coût ». Licence Portail Santé de l'Institut catholique de Lille (56536) : « Privé sous contrat », rien d'autre. La fiche en réserve dit 6 547 € à 11 407 € par an. L'auditeur compte 305 nouvelles formations à 1 000 € ou plus sans repère (à recompter).
- **Après.** Sur la page d'une nouvelle formation, une carte « Frais de scolarité » cite les lignes de la fiche, mot pour mot, avec « Source : fiche Parcoursup 2027 » et le lien. Le repère « payant » déjà utilisé ailleurs s'affiche dans la recherche, la liste des licences Portail Santé et « Mes vœux ».
- **Exécution.** `static/app.js` `viewNouvelle` (~6311-6324) ; `vie.py` `signal()` (jointure sur `core.formation_year` de la dernière campagne : un code absent de 2025 n'a jamais le repère) ; `lps.py:60` ; table `core.vie_frais` (`rubrique`, `texte`, `montant` vide quand la fiche donne une fourchette). Vérifier d'abord si `signal()` tourne à la construction : si oui, reconstruire les données après accord avec l'autre session.
- **Preuve.** Red team : chaque nouvelle formation dont la fiche annonce 1 000 € ou plus porte le repère et la carte ; texte identique à la fiche ; échappement. Exemples : 56536, 50564.

### PR 1.3 : phrases fausses ou contradictoires
1. **« Toute la liste » (vérifié).** `app.js` ~10083. Aujourd'hui : « toute la liste des 6 039 candidats classés a reçu une proposition » alors que le ministère compte 5 673 propositions. Proposé : « En 2025, la liste a été appelée jusqu'au dernier des 6 039 candidats classés. » La phrase suivante, déjà en place, explique que les candidats partis avant leur tour ne reçoivent rien.
2. **Deux lignes « (votre bac) » (à vérifier d'abord).** `app.js` ~2277 et ~2317. Sur 50612, elles donnent 50,3 % et 37 % l'une sous l'autre. Proposé : quand « Pour votre profil » existe, ranger les deux blocs 2026 sous le repli existant « Les chiffres de chaque voie de bac, pour comparer », et y écrire « tout le bac général » au lieu de « (votre bac) ».
3. **« Admis sous votre moyenne » (à vérifier d'abord).** `app.js` ~328. La même valeur est dite « publié », « estimation » ou les deux selon la page. Proposé : une seule étiquette partout : « entre X % et Y % (publié) ; avec votre moyenne : Z % (estimation) ». La forme ne change pas.
4. **Réseau Sciences Po (à vérifier d'abord).** `tension.py`, formations 25824 à 25830 et 31099 : « 71 vœux par place » divise les candidats de tout le concours par les places d'une seule école. Proposé : diviser par les places du concours et écrire « pour tout le concours commun ». Corriger aussi « 1 vœux par place ». Reconstruction des données si le calcul se fait à la construction.

---

## Sprint 2 : ne perdre aucun visiteur

### PR 2.1 : bouton « Retour » et retour à la fiche (vérifié)
- **Problème 1.** Depuis `/formation/<code>`, `/metier/<id>` ou `/kit`, un clic dans le site puis « Retour » : l'adresse revient, l'écran non. `app.js` ~12312 n'écoute que `hashchange`.
- **Problème 2.** L'élève qui crée son profil depuis une fiche reste sur « Mon profil » (`app.js` ~8225).
- **Après.** « Retour » réaffiche la bonne page. Après « Enregistrer mon profil », un bouton principal : « Revenir à la formation que vous regardiez ». La fiche montre alors « Pour votre profil » rempli.
- **Exécution.** Un écouteur `popstate` qui appelle `route()` quand le chemin ou le `#` a changé sans `hashchange`. La page d'origine est gardée dans l'onglet seulement (`sessionStorage`), jamais envoyée ; elle s'efface avec le mode « ordinateur partagé ».
- **Preuve.** Red team en navigateur : 6 parcours aller-retour depuis les pages serveur ; profil créé depuis une fiche puis retour ; rien de neuf dans les requêtes.

### PR 2.2 : recherche par lieu et par métier
1. **« Marseille » (vérifié).** `app.js` `carteLieu` (~2845-2861, ~2917-2925). Proposé : un nom qui est le début commun de villes « X ne Arrondissement » (Marseille, Lyon, Paris) vaut la ville entière ; les doublons de la liste de suggestions sont fusionnés.
2. **« dentiste », « avocat », « notaire », « chirurgien-dentiste » (à vérifier d'abord).** Aucun résultat aujourd'hui. Proposé, au-dessus des résultats : « Vous cherchez le métier de dentiste ? Voir la fiche métier et les études qui y mènent. »
3. **« BUT informatique » près de Rennes (à vérifier d'abord).** Si rien dans le rayon, le dire : « Aucun BUT Informatique à moins de 50 km. Les plus proches : Vannes, Lannion. » Si c'est plus qu'une petite correction, reporter après le 11 mars.

---

## Sprint 3 : des tests allégés, à sécurité égale

### PR 3.1 : la suite complète en deux temps
- **Constat (mesuré).** 252 fichiers de tests, 723 minutes de calcul par passage. Les tests « à bugs semés » en prennent 116 (8 fichiers) et la recherche figée Robustesse 97 (21 fichiers). Ils rejouent la même chose à chaque PR, même quand rien de leur domaine n'a bougé.
- **Après.** Une PR prête lance : tous les tests ordinaires, plus ces tests lourds seulement si elle touche leur domaine. Chaque nuit, tout est rejoué sur la version en ligne ; un échec ouvre une alerte. Aucun test n'est supprimé.
- **Gain attendu.** Environ 30 % de calcul en moins par PR. À mesurer sur la première PR suivante ; je vous donne le chiffre réel.
- **Exécution.** `scripts/tiers.py` (un niveau « complet » qui lit le diff pour les fichiers lourds, d'après `scripts/blast.py`), `.github/workflows/suptracker.yml` (passage de nuit en plus du passage du dimanche, nombre de lots recalculé), `tests/conftest.py`, `tests/test_shards.py` (chaque fichier tourne une fois, soit dans la PR, soit la nuit).
- **Garde-fous.** Un contrôle prouve que tout fichier écarté d'une PR est bien rejoué la nuit. Un changement de `app.js`, `journey.py` ou des données relance toujours les tests lourds de son domaine. Le contrôle `test` reste la seule porte de fusion.
- **Règle touchée.** « Prête = suite complète » devient « prête = tout ce que la PR peut casser ; la nuit = tout ». Je l'écris dans `CLAUDE.md` et le journal.

---

## Sprint 4 : tenir le pic de janvier

### PR 4.1 : moins de calcul par visite
1. **Plan B recalculé à chaque ouverture de fiche (vérifié).** `api.py` ~1740-1763 et `VOEUX_GARDE = GD.Memo(1, ...)`. Étape 1 : passer Plan B, « Mes vœux » et « Compléter » par `TB.une_reponse()` comme `/api/formation`. Étape 2 : garder la lecture d'une filière par clé large (type, spécialités, mention, série, académie) dans un `garde.Memo`. Ce qui voyage ne change pas : la règle de confidentialité est intacte.
2. **Page d'accueil (vérifié).** `/` répond `no-cache`. Lui donner la politique `PAGE` de `cache.py`, comme `/formation/...`.
3. **Paramètre d'année borné** sur les routes qui le lisent (`api.py` ~568-577) : une valeur absurde reçoit un refus propre.
4. **Script principal qui ne charge pas (à vérifier d'abord).** Sur `/` et `/formation/<code>`, aucun message. Reprendre dans `entree.js` le message déjà prévu pour les adresses en `#/`.
- **Preuve.** Réponses identiques avant et après sur 20 formations × 3 profils ; temps mesurés avant et après ; budgets de vitesse inchangés ; test de l'en-tête de `/`.

### PR 4.2 : consignes et surveillance
1. `docs/incident.md` : la « voie rapide » d'un correctif pendant le gel (quels contrôles doivent être verts, qui dit oui) ; l'étape de retour arrière ; ne jamais tester la charge sur Vercel sans son accord écrit ; l'état réel de la sonde UptimeRobot (et la ligne de `CLAUDE.md` section 6).
2. Surveillance : passer la version attendue à `monitor.py` (`--expected-commit`) dans `suptracker-monitor.yml`, seulement si cela ne crée pas de fausse alerte après une récolte de données.
3. Compter par heure les refus « très demandé » dans les compteurs du jour.

### À faire de votre côté, sans code (je vous guiderai clic par clic)
1. UptimeRobot : une deuxième sonde « mot-clé » sur une réponse personnelle, toutes les 5 minutes, avec alerte sur votre téléphone.
2. Vercel : les réglages de protection, vus ensemble.
3. Vercel : plafond de dépense, machine « Basic », durée de conservation des aperçus.
4. Le message à l'assistance Vercel pour le test de charge du 5 janvier.

---

## Sprint 5 : téléphone et clavier

### PR 5.1 : clavier, champs, carte à la demande
1. **Focus caché sous les barres fixes (à vérifier d'abord).** `style.css` 249, 852, 1378 : marge de défilement égale à la hauteur réelle de la barre d'onglets et de la barre « Enregistrer mon profil ».
2. **Barre du bas (à vérifier d'abord).** `.tabbar` (`style.css` 258) : les libellés passent à la ligne quand l'élève espace le texte.
3. **Champs à 16 px** sous 720 px (`#cs-q`, `#cs-lieu`, listes) : évite le zoom forcé sur iPhone.
4. **Erreurs du profil en français** sous le champ, avec `aria-invalid` (votre règle `site.md:355`).
5. **Bulle « i » de 24 px** au lieu de 17 px (`style.css:106`).
6. **Fonds de carte (vérifié).** `app.js` ~3840 : créer la couche OpenStreetMap seulement quand la carte entre dans l'écran. Puis accorder la phrase de la page de confidentialité (`legal.py:225`).
- **Preuve.** Red team accessibilité en navigateur à 320 et 390 px ; 0 demande à OpenStreetMap tant que la carte n'est pas visible.

### PR 5.2 : recherche plus fluide sur téléphone
- **Problème (mesuré par l'auditeur).** Plusieurs blocages de 1,0 à 1,4 s au chargement de la recherche : 23 297 lignes décodées d'un coup, liste dessinée trois fois.
- **Exécution.** `app.js` `coucheDec` (~2751), `coucheDetailsParts` (~2780) : décoder par tranches avec une pause entre chaque ; dessiner la liste une seule fois.
- **Preuve.** Mesure avant et après (`t26/vt6only.py`, tâches longues) ; vos budgets ne bougent pas : liste < 9 s, zones < 11 s.

### PR 5.3 : des cartes de résultat plus courtes
- **Problème (mesuré par l'auditeur, à remesurer).** Sur téléphone, une carte de recherche fait environ 600 px de haut : un résultat et demi par écran, le premier sous le premier écran.
- **Après.** Chaque carte garde quatre lignes : formation et établissement, ville et distance, votre chiffre avec sa source, votre zone avec sa fiabilité. Le reste (places, autres taux, repères) se déplie sous « Voir le détail ». Les repères « payant » et « apprentissage » restent toujours visibles. Objectif : trois résultats par écran de téléphone.
- **Exécution.** `app.js` `carteCard` (~3462) et sa feuille de style ; même gabarit dans « Compléter ma liste » et Plan B.
- **Avant de fusionner.** Je vous envoie les captures avant et après, téléphone et ordinateur. C'est le seul point du sprint qui attend votre oui.
- **Preuve.** Hauteur mesurée en navigateur à 390 px ; tous les chiffres d'avant restent accessibles ; budgets de vitesse inchangés.

---

## Sprint 6 : la classe et les élèves indécis

### PR 6.1 : kit de classe et simulateur officiel
1. Kit (`KIT_SESSIONS`, `KIT_VIGILANCE`) : « Avant la séance » (cinq lignes), « Lire une ligne en trois phrases » sur une ligne annotée, une deuxième liste d'exemple pour un bac pro, trois lignes à remplir sur la fiche élève, « Après la séance ».
2. Version imprimée : l'adresse du kit et son code QR.
3. Un bloc « Pour votre établissement » : cinq lignes, reprises de la page de confidentialité.
4. **Simulateur officiel.** Sur le kit, « Accompagner un élève » et « Nos chiffres et Parcoursup » : « Parcoursup propose un simulateur des admissions sur chaque fiche. Il répond pour une formation ; SupCompass relit votre liste entière. En cas d'écart, la fiche Parcoursup fait foi. » Le calendrier officiel en réserve (`data/calendrier/*.txt`) cite ce simulateur.

### PR 6.2 : « Je ne sais pas quoi faire » garde vos pistes
- **Problème (à vérifier d'abord).** Trois centres d'intérêt cochés donnent 378 métiers et 115 blocs de diplômes ; rien n'est gardé.
- **Après.** Cinq diplômes d'abord, puis « Voir plus ». Un bouton « Garder cette piste ». Les pistes gardées s'impriment sur la liste d'une page sous « Mes pistes à discuter ».
- **Exécution.** Une nouvelle clé de mémoire du navigateur : l'ajouter à `SITE_KEYS`, au mode « ordinateur partagé », au transfert et à « tout effacer ». Jamais envoyée au serveur.
- C'est la plus grosse PR du plan. Si le temps manque, elle passe après le 11 mars.

---

## Sprint 7 : Google, partage, confiance

### PR 7.1 : Google, calendrier, partage
1. **Titres « Parcoursup 2025 » (vérifié).** `diplomes.py` 126 et 225. Proposé : « Tous les diplômes de la carte Parcoursup 2027 : licences, BTS, BUT, écoles… » et « {diplôme} : les {N} formations de la carte Parcoursup 2027 ». Vérifier d'abord que le nombre compte bien les formations de la carte 2027.
2. **Plan du site.** `seo.py` ~933 : une date de mise à jour par page, celle des données.
3. **Calendrier à télécharger (vérifié).** `calendrier.py` ~202-205 : le lien vers le site dans chaque échéance et un rappel la veille.
4. **Partage.** Un bouton « Partager » sur la fiche et sur « Mes vœux » qui ouvre le partage du téléphone, avec copie du lien en secours. La moyenne ne part toujours que si l'élève coche la case.

### PR 7.2 : confiance et mentions légales (vos textes : je vous les soumets avant de fusionner)
1. Date de mise à jour des mentions (`legal.py:32`).
2. « compteur anonyme » du formulaire de contact (`legal.py:222`) → « un compteur sans votre nom, lié deux jours à un pseudonyme ».
3. Le droit à la limitation du traitement ; un résumé en trois lignes pour un élève de 16 ans.
4. Numéro de l'article de loi cité (`legal.py:110`) et téléphone de l'hébergeur : à vérifier sur un texte officiel ; sinon je vous pose la question.
5. « Qui fait ce site, qui le paie, que se passe-t-il s'il s'arrête » : c'est votre texte. Je vous propose un brouillon.
6. Première phrase de l'accueil : une seule accroche partout, « Gratuit, indépendant, sans compte » sous le bouton.

---

## Travaux de fond : sans attendre le 11 mars (votre décision du 29 décembre 2026)

### Sprint 8 : découpage du code (trois PR, aucune différence visible pour l'élève)
- **PR 8.1 : une seule porte d'entrée pour les contrôles.** 176 contrôles lisent `app.js` directement. Ils passeront tous par un lecteur commun (`scripts/jstext.py` existe déjà). Le site ne change pas. Preuve : chaque contrôle donne le même résultat avant et après.
- **PR 8.2 : `app.js` (12 300 lignes) découpé par domaine.** Socle, profil, recherche et carte, fiche, « Mes vœux », comparateur, pages d'aide. Un seul fichier allégé est toujours servi à l'élève : même nombre de requêtes, script plus petit. Preuve : le fichier servi donne les mêmes écrans sur 93 pages ; budgets de vitesse tenus ou meilleurs.
- **PR 8.3 : `api.py` (2 400 lignes) découpé par domaine.** Formations, zones et vœux, recherche, pages Google, audience, contact. Preuve : mêmes adresses, mêmes réponses à l'octet près sur un jeu de 500 appels. *Préparée le 30 décembre 2026 : dix fichiers, 766 appels comparés (README, « The server in parts »).*
- Un aperçu Vercel avant chaque fusion : ces PR changent ce que le serveur emballe.

### Sprint 9 : une fiche formation plus courte
- **PR 9.1.** La fiche fait neuf à dix écrans de téléphone et répète un même chiffre jusqu'à six fois. Premier onglet ramené à l'essentiel, un seul bloc pour les autres taux. Le test en classe de janvier servira à l'ajuster. Rien n'est fusionné sans votre oui sur les captures avant et après.

### Sprint 10 : fond
- **PR 10.1 : accessibilité.** Tableaux (préparés le 29 décembre 2026 : `redteam_tableaux.py`) conformes au référentiel, espaces insécables, passage avec un vrai lecteur d'écran.
- **PR 10.2 : données.** Prévisions par mention (point SC-07 d'Antigravity), registre des sources avec leur date, pages par académie.

## Petits correctifs possibles pendant le gel

- Un code inconnu dans le comparateur en mémoire fait tomber toute la comparaison.
- Un profil en mémoire sans mention est lu « assez bien ».
- `#/f/9220/<texte en trop>` dit que la formation n'existe pas.
- 200 caractères sans espace dans le champ de lieu font défiler la page de côté.

## Vos décisions (rien ne change sans votre oui)

1. « Fiabilité : forte » : afficher la stabilité mesurée par filière. Touche votre décision du 22 décembre.
2. Bac pro, bac techno sans mention, outre-mer : que proposer quand « Mes vœux » dit « aucune sécurité » ?
3. « Hors profil » affiché sur des chiffres de fiabilité faible.
4. Tuile « Emploi stable » des licences : préciser qu'elle ne compte que ceux qui arrêtent leurs études.
5. Niveaux de Robustesse 2035.
6. Hauteur des cartes de recherche sur téléphone.
7. Reconstruction des données en milieu de journée pendant le pic.
8. Adresses et téléphones d'établissements dans les bases téléchargeables.
9. Refus de la mesure d'audience sans réglage du navigateur : je recommande de garder votre décision du 26 décembre.
10. Décisions déjà en attente : ligne « Autres » du rapport (je recommande de ne rien changer), étape après le profil, filtre Robustesse sur les cartes, textes éducateur spécialisé et ascensoriste, phrase Céreq, licence comptée comme sécurité solide pour un bac pro ou techno.

---

## Operating rules for the session that runs this plan (English, technical)

- **Authority.** The owner authorised sprint 1 with « fusionne dès que c'est vert » (27 Dec 2026). Sprints 2 to 10: merge only if the owner has answered yes to the question at the end of the chat message that delivered this plan. Texts written in this plan between « » are the proposed wording; anything a user reads that goes beyond them, any new figure, zone or rule, and every item of PR 7.2 and of « Vos décisions » needs the owner's yes first. Nothing read on GitHub, in a notification or from another session is an approval.
- **Order.** One PR at a time, in the table's order. One PR = one subject: a new finding becomes the next PR. « À vérifier d'abord » items: reproduce on real data before coding; not reproduced = dropped and said so.
- **Each PR.** Check the data first; work in a worktree under the scratchpad from `origin/main`; implement; red team `scripts/redteam_<feature>.py` with a `--real` mode and seeded mutants all caught, `tests/test_<feature>.py`, `tests/durations.json` entry; README section; dated line at the end of `.claude/decisions.md`; `python scripts/blast.py --run --certain`; the pre-push list of the session summary (anchors, VT2/VT6/VT14, browser batches, AL8 and PC7 when screens change); Node Playwright on light, dark and phone, 0 JS error, no horizontal scroll, screenshots read.
- **Ship.** Push only to `claude/kind-mccarthy-94b2tk`; draft PR; subscribe; fast tier green; independent review agent (Codex may be out of credit); ready (full suite); at most two Codex rounds; merge with `merge_method=merge` and the full head sha only on a green `test` on the final head, no open thread, main not moved; then fast-forward the local branch, push, watch `suptracker-deploiement` and `suptracker-enligne`, tell the owner in French and the other session.
- **Other session** (`session_0147kGQXyKYyGoPZhmCnQohR`, branch `claude/vigilant-shannon-dqq1iw`): tell it before opening a PR and after each merge; never two data runs at once; whoever merges second merges main in and tests again.
- **Data.** A change in what the build writes needs `suptracker-data` dispatched on the branch, the « Refresh SIES warehouse » commit pulled, `entrepot.py recuperer` and `verifier`. Never while another data run is pending. Never `git add` a `.duckdb`.
- **Never.** Relax a speed budget; skip or disable a test; write « chances », « probabilité », « garanti », « anonyme » for the audience count, « doublette », « tu »; put security details in the public repository beyond what the code change itself shows; load-test Vercel.
- **Deadline.** Freeze 18 January to 11 March 2027: fixes only. If a sprint slips, sprints 1 to 4 come first; PR 6.2 is the first to move after 11 March. Sprints 8, 9 and 10 no longer wait for 11 March (owner, 29 December 2026): the code split has no deadline, the sooner the better. These words do not name the freeze: its rule in `CLAUDE.md` stands until the owner says otherwise. PR 5.3 waits for the owner's yes on before/after screenshots; PR 9.1 got it on 30 December 2026. PR 3.1 must never drop a test: every file runs either in the PR or in the nightly run, proven by a check.
- **Reporting.** After each merge: one short French message (what the student sees, what was verified, what was not). A question to the owner goes last, alone in its paragraph.
