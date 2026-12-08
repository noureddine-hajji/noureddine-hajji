# Incident pendant le pic : que faire

Procédure de SupCompass pour le propriétaire du site (sprint 1, PR 1.3, 29 novembre 2026). Elle sert surtout pendant le pic des
vœux, du 15 janvier au 1er avril, quand le site est contrôlé toutes les heures. Gel des mises en ligne du 18 janvier au 11 mars
2027 : seules des corrections partent en ligne.

## Comment vous êtes prévenu

- **Le contrôle de GitHub** (`suptracker-monitor`) ouvre un ticket « Site en panne ou dégradé » dans l'onglet *Issues* du dépôt.
  GitHub vous envoie un e-mail. Le ticket dit quels contrôles ont échoué. Il se ferme tout seul au premier contrôle vert.
- **La sonde externe** (voir plus bas) vous envoie un e-mail si l'adresse `/readyz` ne répond plus.

## Étape 1 — Regarder (2 minutes)

1. Ouvrez le ticket : lisez les lignes **ÉCHEC**.
2. Ouvrez le site sur votre téléphone. En bas de page, notez le code du commit affiché.
3. Ouvrez la page d'état de Vercel, <https://www.vercel-status.com>. Si Vercel a un incident en cours, attendez : vous ne
   pouvez rien y faire, et un retour arrière ne servirait à rien.

## Étape 2 — La dernière mise en ligne est-elle en cause ?

1. Allez sur <https://vercel.com>, ouvrez le projet du site, puis l'onglet **Deployments**.
2. Regardez l'heure du dernier déploiement marqué **Production**. Si la panne a commencé après lui, c'est probablement lui.
3. Si rien n'a été mis en ligne depuis plusieurs jours, passez aux « Cas particuliers » plus bas.

## Étape 3 — Revenir en arrière (1 minute)

Le retour arrière de Vercel (« Instant Rollback ») remet en ligne la version précédente sans rien reconstruire.

1. Dans l'onglet **Deployments**, repérez le déploiement de production **juste avant** le dernier.
2. Cliquez sur le menu **⋯** de sa ligne, puis sur **Instant Rollback** (ou **Rollback**). Confirmez.
3. Rechargez le site : le code du commit en bas de page doit être celui de la version précédente.

À savoir :

- Avec l'offre gratuite (Hobby), Vercel ne permet de revenir **qu'au déploiement de production précédent**, pas plus loin.
- Après un retour arrière, Vercel **ne met plus en ligne automatiquement** les nouvelles fusions. C'est voulu : rien ne
  remplace la version saine tant que vous ne l'avez pas décidé. L'étape 4 explique comment reprendre.

## Étape 4 — Corriger, puis reprendre les mises en ligne

1. Sur GitHub, ouvrez la pull request fusionnée en dernier (onglet **Pull requests**, filtre **Closed**).
2. Cliquez sur le bouton **Revert** en bas de la page. GitHub crée une pull request qui annule la fusion.
3. Attendez que la CI soit verte, puis fusionnez-la (bouton **Merge pull request**).
4. Dans Vercel, onglet **Deployments**, attendez le nouveau déploiement de production (GitHub l'envoie 5 à 10 minutes après
   la fusion : workflow `suptracker-deploiement`). Ouvrez son menu **⋯**, puis **Promote** (promouvoir en production).
   Les mises en ligne automatiques reprennent.
5. Vous pouvez aussi demander à Claude : « le site est en panne depuis la PR n° …, annule-la ». Il fera les étapes 1 à 3.

## Cas particuliers

- **Le site répond mais il est lent.** Regardez l'onglet **Observability** ou **Logs** du projet Vercel. Si une seule page est
  lente, ce n'est pas urgent : ouvrez un ticket pour Claude.
- **Le tableau d'audience ou le formulaire de contact ne marche plus.** Le service Upstash est peut-être en panne. Le reste du
  site marche : l'audience ne compte rien pendant la panne, le formulaire dit « non envoyé ». Rien à faire, sinon attendre.
- **Des chiffres sont faux après la mise à jour des données** (commit « Refresh SIES warehouse »). Faites d'abord le retour
  arrière de l'étape 3, puis demandez à Claude d'annuler ce commit de données.
- **GitHub est en panne.** Le site n'est pas touché : seuls les contrôles et les mises à jour de données attendent.

## La sonde externe (à installer une fois)

Les contrôles de GitHub peuvent partir avec du retard aux heures chargées. Ils ne partent pas du tout si GitHub est en panne.
Une sonde externe gratuite vérifie le site toutes les 5 minutes, depuis ailleurs.

1. Créez un compte gratuit sur un service de surveillance, par exemple UptimeRobot (<https://uptimerobot.com>).
2. Ajoutez un moniteur de type **HTTP(s)**.
3. Adresse : celle du site suivie de `/readyz` (par exemple `https://votre-site.fr/readyz`). Intervalle : **5 minutes**.
4. Contact d'alerte : votre adresse e-mail.

L'adresse `/readyz` ne compte aucune visite et n'envoie aucune donnée personnelle : la sonde ne fausse pas l'audience.

## Restaurer les données

Chaque mois, le 3 à 4 h 17 UTC, GitHub range une copie des données dans une **release** du dépôt, nommée
`miroir-AAAA-MM-JJ` : les trois dernières sont gardées. Elle contient deux archives :

- `donnees-….tar.gz` : tout le dossier `suptracker/data` sauf les bases (fichiers que vous avez déposés, fiches et rapports
  lus au fil des mois, pages officielles lues) ;
- `entrepots-….tar.gz` : les trois bases que le site sert.

Le fichier `SHA256SUMS-….txt` permet de vérifier qu'une archive n'est pas abîmée. Pour restaurer, demandez à Claude : « restaure
les données du miroir du … ». Il téléchargera l'archive, vérifiera son empreinte et ouvrira une pull request.
