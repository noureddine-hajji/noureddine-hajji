# Déployer le site depuis GitHub (sprint A5.2)

Les trois bases de données du site (`suptracker.duckdb`, `rapport_textes.duckdb`, `sources_brutes.duckdb`) sortent peu à
peu de git. Chaque construction des données les publie dans une **release** GitHub. Le dépôt garde seulement un petit
fichier, `suptracker/data/entrepot.json`, qui donne le nom de la release et l'empreinte de chaque fichier.

Le workflow **suptracker-deploiement** construit le site sur GitHub avec ces fichiers, puis l'envoie à Vercel déjà construit.
Vercel ne dépense donc aucune minute de construction.

## Étape 1 : donner à GitHub un jeton Vercel (une seule fois)

1. Ouvrez https://vercel.com/account/settings/tokens (connecté à votre compte Vercel).
2. Cliquez sur **Create Token**.
   - Nom : `github-suptracker`.
   - **Scope** : choisissez l'équipe `hajjin-6392s-projects` (celle du projet `noor-h-suptrack`).
   - **Expiration** : 1 an.
3. Cliquez sur **Create**, puis **copiez le jeton** (il ne sera plus affiché).
4. Ouvrez https://github.com/noureddine-hajji/noureddine-hajji/settings/secrets/actions
   (dépôt → **Settings** → **Secrets and variables** → **Actions**).
5. Cliquez sur **New repository secret**.
   - Name : `VERCEL_TOKEN`.
   - Secret : collez le jeton.
6. Cliquez sur **Add secret**.

Les identifiants de l'équipe et du projet ne sont pas secrets : ils sont déjà écrits dans le workflow.

## Étape 2 : un essai en aperçu (sans toucher au site en ligne)

Cette étape attend que la construction des données ait publié une première release : le fichier
`suptracker/data/entrepot.json` doit exister sur `main`. Pour le créer tout de suite, une seule fois :

1. Ouvrez https://github.com/noureddine-hajji/noureddine-hajji/actions/workflows/suptracker-data.yml
2. Cliquez sur **Run workflow**, branche `main`, puis sur le bouton vert **Run workflow**.
3. Attendez le cercle vert (environ 45 minutes) : un commit « Refresh SIES warehouse » ajoute `entrepot.json`.
   Les données ne changent pas : ce sont les bases déjà dans le dépôt qui sont publiées.

Ensuite :

1. Ouvrez https://github.com/noureddine-hajji/noureddine-hajji/actions/workflows/suptracker-deploiement.yml
2. Cliquez sur **Run workflow** (à droite).
3. Branche : `main`. Laissez la case **production** décochée.
4. Cliquez sur le bouton vert **Run workflow**.
5. Quand le cercle devient vert (environ 5 minutes), ouvrez le run : le résumé donne l'adresse de l'aperçu
   (`https://….vercel.app`). Le contrôle « Aperçu Vercel » se lance tout seul sur cette adresse.

Si le run est vert mais dit « le secret VERCEL_TOKEN est absent », reprenez l'étape 1.

## Étape 3 : la mise en production (quand l'aperçu est bon)

Même chemin que l'étape 2, mais cochez **production**. Ce n'est possible que depuis `main`.

Le site en ligne est alors celui construit par GitHub. Le pied de page affiche toujours le commit déployé.
En cas de souci, la procédure de retour en arrière de `docs/incident.md` reste valable (Instant Rollback sur Vercel).

## Ensuite

Quand l'étape 3 a marché, dites-le à Claude. Une seconde PR :

- retirera les bases de données de git (l'historique n'est pas réécrit) ;
- arrêtera les constructions Vercel déclenchées par git ;
- lancera ce workflow à chaque fusion sur `main`.
