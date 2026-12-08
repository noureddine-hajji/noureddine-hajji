# Déployer le site depuis GitHub (sprint A5.2)

Les trois bases de données du site (`suptracker.duckdb`, `rapport_textes.duckdb`, `sources_brutes.duckdb`) ne sont plus
dans git. Chaque construction des données les publie dans une **release** GitHub. Le dépôt garde seulement un petit
fichier, `suptracker/data/entrepot.json`, qui donne le nom de la release et l'empreinte de chaque fichier.

Le workflow **suptracker-deploiement** construit le site sur GitHub avec ces fichiers, puis l'envoie à Vercel déjà construit.
Vercel ne dépense donc aucune minute de construction, et Vercel ne construit plus rien tout seul depuis git
(`vercel.json`, réglage `git.deploymentEnabled`).

## Ce qui se passe tout seul (étape 2, depuis le 8 décembre 2026)

- **Une fusion sur `main`** : le site en ligne (**production**) est mis à jour en 5 à 10 minutes. Ensuite le workflow
  `suptracker-enligne` chauffe les caches et mesure la vitesse sur téléphone.
- **Une poussée sur une branche `claude/…`** : un **aperçu** (`https://….vercel.app`) est construit, puis le contrôle
  « Aperçu Vercel » le vérifie.
- **Une mise à jour des données** (par exemple le commit « Refresh SIES warehouse ») : la même chose, sur la branche où elle
  a eu lieu.
- Rien n'est envoyé quand aucun fichier du site n'a changé depuis le déploiement précédent de la branche (même règle
  qu'avant). Un aperçu n'est jamais construit pour des données seules.

Vous n'avez **rien à cliquer** chez Vercel : le réglage est dans le dépôt.

## Lancer un déploiement à la main

1. Ouvrez https://github.com/noureddine-hajji/noureddine-hajji/actions/workflows/suptracker-deploiement.yml
2. Cliquez sur **Run workflow** (à droite).
3. Branche : `main` pour le site en ligne. Cochez **production** pour le mettre en ligne ; sinon c'est un aperçu.
   La case **production** ne marche que depuis `main`.
4. Cliquez sur le bouton vert **Run workflow**.
5. Quand le cercle devient vert (environ 5 minutes), ouvrez le run : le résumé donne l'adresse déployée.

À la main, le déploiement a toujours lieu, même si rien n'a changé.

## Le jeton Vercel (déjà fait le 8 décembre 2026 ; à refaire quand il expire)

Le jeton dure un an. Quand il expire, les runs restent verts mais disent « le secret VERCEL_TOKEN est absent » ou
échouent à l'étape « Build and deploy ». Pour le remplacer :

1. Ouvrez https://vercel.com/account/settings/tokens (connecté à votre compte Vercel).
2. Cliquez sur **Create Token**.
   - Nom : `github-suptracker`.
   - **Scope** : choisissez l'équipe `hajjin-6392s-projects` (celle du projet `noor-h-suptrack`).
   - **Expiration** : 1 an.
3. Cliquez sur **Create**, puis **copiez le jeton** (il ne sera plus affiché).
4. Ouvrez https://github.com/noureddine-hajji/noureddine-hajji/settings/secrets/actions
   (dépôt → **Settings** → **Secrets and variables** → **Actions**).
5. Sur la ligne `VERCEL_TOKEN`, cliquez sur le crayon (**Update**), collez le nouveau jeton, puis **Update secret**.

Les identifiants de l'équipe et du projet ne sont pas secrets : ils sont déjà écrits dans le workflow.

## En cas de souci

La procédure de retour en arrière de `docs/incident.md` reste valable (Instant Rollback sur Vercel, puis **Promote** du
nouveau déploiement de production). Le pied de page du site affiche toujours le commit déployé.
