# Incident pendant le pic : que faire

Procédure de SupCompass pour le propriétaire du site (sprint 1, PR 1.3, 29 novembre 2026 ; revue le 24 décembre 2026). Elle sert
surtout pendant le pic des vœux, du 15 janvier au 1er avril. Gel des mises en ligne du 18 janvier au 11 mars
2027 : seules des corrections partent en ligne.

## Comment vous êtes prévenu

- **La sonde externe UptimeRobot** interroge l'adresse `/readyz` toutes les 5 minutes et vous écrit si elle ne répond plus. C'est
  elle qui vous prévient vite. Une fois avant le 18 janvier, vérifiez qu'une alerte d'essai vous arrive bien.
- **Le contrôle de GitHub** (`suptracker-monitor`) vérifie davantage de choses, mais GitHub le lance souvent avec plusieurs heures
  de retard. Il ouvre un ticket « Site en panne ou dégradé » dans l'onglet *Issues* du dépôt.
  GitHub vous envoie un e-mail. Le ticket dit quels contrôles ont échoué. Il se ferme tout seul au premier contrôle vert.

- **Un ticket « Mise en ligne en échec »** : une nouvelle version n'a pas passé ses contrôles. Dans presque tous les cas, le site garde la
  version précédente et marche normalement : le ticket dit comment le savoir. Rien d'urgent, demandez la cause à Claude.

## Étape 1 — Regarder (2 minutes)

1. Ouvrez le ticket : lisez les lignes **ÉCHEC**.
2. Ouvrez le site sur votre téléphone. En bas de page, notez le code du commit affiché.
   Si vous voyez un message de Vercel avec **402**, ou un site « en pause », passez à « Le compte Vercel est bloqué » plus bas :
   un retour arrière n'y changerait rien.
3. Ouvrez la page d'état de Vercel, <https://www.vercel-status.com>. Si Vercel a un incident en cours, attendez : vous ne
   pouvez rien y faire, et un retour arrière ne servirait à rien.

## Étape 2 — La dernière mise en ligne est-elle en cause ?

1. Allez sur <https://vercel.com>, ouvrez le projet du site, puis l'onglet **Deployments**.
2. Regardez l'heure du dernier déploiement marqué **Production**. Si la panne a commencé après lui, c'est probablement lui.
3. Si rien n'a été mis en ligne depuis plusieurs jours, passez aux « Cas particuliers » plus bas.

## Étape 3 — Revenir en arrière (1 minute)

Le retour arrière de Vercel (« Instant Rollback ») remet en ligne la version précédente sans rien reconstruire.

1. **Arrêtez d'abord les mises en ligne** : sur GitHub, onglet **Actions**, workflow `suptracker-deploiement`, menu **⋯**,
   puis **Disable workflow**. Sans cela, la prochaine mise à jour des données remettrait la version en panne : chaque mise en ligne prend l'adresse du site.
2. Dans Vercel, onglet **Deployments**, repérez le déploiement de production **juste avant** le dernier.
3. Cliquez sur le menu **⋯** de sa ligne, puis sur **Instant Rollback** (ou **Rollback**). Confirmez.
4. Rechargez le site : le code du commit en bas de page doit être celui de la version précédente.

À savoir :

- Si la version précédente est elle aussi en panne, essayez une version plus ancienne de la même liste.
- Les mises en ligne restent arrêtées jusqu'à l'étape 4.

## Étape 4 — Corriger, puis reprendre les mises en ligne

1. Sur GitHub, ouvrez la pull request fusionnée en dernier (onglet **Pull requests**, filtre **Closed**).
2. Cliquez sur le bouton **Revert** en bas de la page. GitHub crée une pull request qui annule la fusion.
3. Attendez que la CI soit verte, puis fusionnez-la (bouton **Merge pull request**).
   Si les données ont été reconstruites depuis cette pull request, l'ancien code peut ne pas lire tout l'entrepôt récent :
   onglet **Actions**, workflow `suptracker-data`, **Run workflow** (branche `main`), et attendez sa fin avant le point 4.
4. Sur GitHub, onglet **Actions**, workflow `suptracker-deploiement`, cliquez sur **Enable workflow**, puis sur **Run workflow**
   (branche `main`). Le site est remis en ligne 5 à 10 minutes plus tard.
5. Rechargez le site et regardez le code du commit en bas de page. S'il n'a pas changé, ouvrez dans Vercel le menu **⋯** du
   nouveau déploiement de production, puis **Promote** (promouvoir en production).
6. Vous pouvez aussi demander à Claude : « le site est en panne depuis la PR n° …, annule-la ». Il fera les étapes 1 à 3.

## Pendant le gel : la voie rapide d'une correction

Du 18 janvier au 11 mars, une correction urgente suit toujours le même chemin.

1. **D'abord, faites cesser la panne** : le retour arrière de l'étape 3 prend une minute. Une correction en prend au moins quarante.
2. Demandez la correction à Claude. Elle ne change qu'une chose, avec un contrôle qui échoue avant et réussit après.
3. **Le contrôle `test` doit être vert** sur la pull request, suite complète comprise (30 à 45 minutes). Personne ne désactive un
   test. Les contrôles longs sans lien avec la correction passent la nuit suivante : regardez le lendemain qu'aucun ticket ne s'est ouvert.
4. **Vous seul dites oui** à la fusion. Une correction urgente ne se fusionne jamais sans votre réponse.
5. Après la fusion, si vous aviez arrêté les mises en ligne, faites **seulement les points 4 et 5 de l'étape 4** : n'annulez rien, la
   correction est déjà dans le site. Vérifiez ensuite le code du commit en bas de page.

Un chiffre faux, une page qui ne s'ouvre pas ou une fuite de données : c'est urgent. Une phrase à améliorer peut attendre le 12 mars.

## Cas particuliers

- **Le compte Vercel est bloqué** (toutes les pages répondent **402**, ou le site est « en pause »). C'est arrivé le 7 décembre 2026,
  avant le passage à l'offre payante. Dans Vercel, ouvrez **Settings**, puis **Billing** : vérifiez la carte bancaire et la facture.
  Ouvrez ensuite **Spend Management** : si un plafond de dépenses met le site en pause, relevez-le ou retirez la pause.
- **Beaucoup de pages disent « très demandé, réessayez ».** Le site se protège : il refuse quelques demandes lourdes pour que les
  autres pages répondent. La page redemande toute seule. Si cela dure plus d'une heure, prévenez Claude.
  Votre tableau d'audience (« Qualité de la mesure ») dit combien de fois, et à quelles heures.
- **Vous voulez savoir si le site tiendrait plus de monde.** N'envoyez jamais de visites en masse sur l'adresse du site, ni sur un aperçu
  Vercel, sans l'accord écrit de Vercel : ses protections pourraient prendre l'essai pour une attaque et bloquer le site.

- **Le site répond mais il est lent.** Regardez l'onglet **Observability** ou **Logs** du projet Vercel. Si une seule page est
  lente, ce n'est pas urgent : ouvrez un ticket pour Claude.
- **Le tableau d'audience ou le formulaire de contact ne marche plus.** Le service Upstash est peut-être en panne. Le reste du
  site marche : l'audience ne compte rien pendant la panne, le formulaire dit « non envoyé ». Le ticket le dit (« statistics and
  contact store »). Regardez sur <https://console.upstash.com> si la limite de l'offre est atteinte. Pour couper les mesures en
  attendant : dans Vercel, **Settings**, **Environment Variables**, ajoutez `SUPTRACKER_ANALYTICS` avec la valeur `off`, puis
  relancez `suptracker-deploiement`.
- **Le ticket dit « errors met by visitors ».** Des élèves rencontrent trois fois plus d'erreurs que la semaine d'avant. Regardez si
  une mise en ligne a eu lieu juste avant (étape 2), sinon demandez à Claude d'en chercher la cause.
  Si le ticket dit « occupe », rien n'est cassé : le site refuse trop souvent des élèves (« très demandé »), sur deux jours ou pendant une heure de pointe. Il est trop petit pour
  l'affluence : regardez l'offre Vercel (mémoire et nombre d'instances), puis demandez à Claude de mesurer la charge sur sa propre machine.
- **Le ticket dit « new server error ».** Une erreur nouvelle, ou devenue dix fois plus fréquente, touche des élèves. Le ticket nomme
  l'endroit du programme qui échoue. Donnez cette ligne à Claude : c'est le point de départ de sa recherche. N'attendez pas :
  au bout d'une semaine environ, le contrôle repasse au vert même si l'erreur dure. Après la correction, il peut rester rouge
  jusqu'à deux jours : il lit aujourd'hui et hier.
- **Des chiffres sont faux après la mise à jour des données** (commit « Refresh SIES warehouse »). Faites d'abord le retour
  arrière de l'étape 3, puis demandez à Claude d'annuler ce commit de données.
- **GitHub est en panne.** Le site n'est pas touché : seuls les contrôles et les mises à jour de données attendent.

## À vérifier une fois avant le 18 janvier

1. **Vercel, Settings, Billing :** la carte bancaire est valable au moins jusqu'en avril.
2. **Vercel, Spend Management :** les alertes par e-mail sont actives. La pause automatique du site est désactivée, ou son plafond est
   très au-dessus de votre facture habituelle.
3. **Upstash :** la limite de l'offre laisse de la marge pour le pic.
4. **UptimeRobot :** mettez une fausse adresse dans le moniteur pendant dix minutes. L'e-mail d'alerte doit arriver. Remettez la bonne.

## La sonde externe

Elle est en place sur UptimeRobot depuis décembre 2026. Si vous devez la recréer : un moniteur de type **HTTP(s)**, l'adresse du
site suivie de `/readyz`, un intervalle de **5 minutes**, et votre adresse e-mail comme contact d'alerte.

L'adresse `/readyz` ne compte aucune visite et n'envoie aucune donnée personnelle : la sonde ne fausse pas l'audience.
Elle lit aussi une vraie fiche. Si cette fiche ne se lit plus, vous recevez un e-mail en quelques minutes.

## Restaurer les données

Chaque mois, le 3 à 4 h 17 UTC, GitHub range une copie des données dans une **release** du dépôt, nommée
`miroir-AAAA-MM-JJ` : les trois dernières sont gardées. Elle contient deux archives :

- `donnees-….tar.gz` : tout le dossier `suptracker/data` sauf les bases (fichiers que vous avez déposés, fiches et rapports
  lus au fil des mois, pages officielles lues) ;
- `entrepots-….tar.gz` : les trois bases que le site sert.

Le fichier `SHA256SUMS-….txt` permet de vérifier qu'une archive n'est pas abîmée. Pour restaurer, demandez à Claude : « restaure
les données du miroir du … ». Il téléchargera l'archive, vérifiera son empreinte et ouvrira une pull request.
