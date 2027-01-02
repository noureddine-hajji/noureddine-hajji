---
paths:
  - "suptracker/front/20-metiers.js"
  - "suptracker/front/23-calendrier-interets.js"
  - "suptracker/front/24-metiers-apres.js"
  - "suptracker/suptracker/metiers.py"
  - "suptracker/suptracker/interets.py"
  - "suptracker/suptracker/diplomes.py"
  - "suptracker/scripts/redteam_interets.py"
  - "suptracker/tests/test_interets.py"
  - "suptracker/scripts/redteam_metier_chemin.py"
  - "suptracker/tests/test_metier_chemin.py"
  - "suptracker/scripts/redteam_metier_page.py"
  - "suptracker/tests/test_metier_page.py"
  - "suptracker/scripts/redteam_metier_recherche.py"
  - "suptracker/tests/test_metier_recherche.py"
  - "suptracker/scripts/redteam_reperes.py"
  - "suptracker/tests/test_reperes.py"
  - "suptracker/suptracker/onisep.py"
  - "suptracker/suptracker/parcours.py"
---

# Job pages and « Je ne sais pas quoi faire »

- **Job pages agree (PR M1, owner 2026-12-01).** Every internal link opens a route the router has (MP1: `#/metier/` landed on the
  home). « Pour commencer » = DISTINCT formations of the job's routes (`parcours.start_counts`, `n_depart`), on the list and in
  L'essentiel; routes with the same formations and steps are ONE route (diploma + its parcours/options, `merge_routes`, 80 % prefix
  recomputed on the merged routes, serve time); a family rule's school diploma is printed generically with the school « par exemple »
  (`generic_step`, `SCHOOL_STEP`: ingenieur, commerce, iep); the title = the sheet's masculine / feminine forms (`metiers.titre`,
  `core.onisep_metier_genre`). Red team `redteam_metier_page.py` (MP1-MP7).
- **Job search by interest (PR M2, owner 2026-12-01).** `#/metiers` = cards (title, first whole sentence of the Onisep
  presentation, level badge, start count); without typing, Onisep's 32 « centres d'intérêt » as published (`core.onisep_metier_interet`)
  and a level band narrow the catalogue (AND, by title in French order, never by a figure; a query is never re-ranked by them);
  everything in the browser, the catalogue has no parameter, stored choices validated. Red team `redteam_metier_recherche.py` (MR1-MR5).
- **Job page: one list per route (PR M3, owner 2026-12-01).** Tab « Comment y arriver »: each route drawn as steps; its own formations
  (whole, `FORMATIONS_MAX` 600) are the ONE list, rows with the official rate and places as published + the vœu button; order = the
  came-from formation, then distance from « Mon profil »'s town (browser only), else the profile's académie, never a figure (the town printed is the campus the distance goes to, `carte.ville_cours`: Codex, MQ7); 10 rows
  then a counted button; the diplomas folded in one list; the sheet's presentation, interests and « métiers proches » (ODbL). Every
  formation of the job's diplomas is in a route (MQ1). Red team `redteam_metier_chemin.py` (MQ1-MQ6).
- **Salary tile, countdown, kit by period (PR T8, 2026-12-03; decision 5 of 2026-12-02).** Job page L'essentiel: « Salaire »
  (`metierSalaireTile`) = the card's `fourchette` (min-max of the professions' PUBLISHED Insee means), private AND public on two lines
  each with its year (owner, 2026-12-03: « les deux »), never an average or « vous gagnerez »; no figure = « — » + why; the profession named under
  the figure when it is not the job's own name (sprint 12); one private figure among several professions = the tab's figures and order (`ouverture`); opens « Combien on gagne ». Countdown: ONE reading (`calNext` / `calLine`, `calLoad` = memoised `/api/calendrier`, `calFill` per page marker) on the
  home, Mes vœux (both situations: an empty list under its explanation, a list as the first line of « Avant de confirmer », never
  in the heading: PC7's 2.5 phone screens), the calendar heading and the kit: a started step puts every earlier one behind; an UNVERIFIED next
  step gets no count (« à vérifier sur parcoursup.gouv.fr »); nothing sent. Kit: `KIT_SESSIONS` (découvrir, vœux, confirmer, réponses),
  each 45 minutes SUMMED plus one step of 5 in option, three actions + a check list on the sheet; `kitPhase` from verified dates only (none = first session, said);
  the teacher picks another; official rules never rewritten in our words. Red team `redteam_reperes.py` (RC1-RC6; RC6 nightly).
- **« Je ne sais pas quoi faire », part 1 (owner, 2026-12-11).** `interets.py`, `GET /api/interets` (no parameter, shared cache,
  once per warehouse): Onisep's centres d'intérêt -> the jobs carrying them -> the families of diplomas their job-page routes
  (the routes the job page shows OPEN: `parcours.open_entries`, merged first, never the flags stored before the merge: Codex) start from: a `diplomes.py` page, or a whole type for a whole-filière route (PASS, L.AS, business schools);
  a double licence or a L.AS mention never. `interets.lire` (oracle of the page's twin): 1 to 3 ticks that ADD UP (253 pairs of
  496 share no job with a route); jobs carrying ALL the ticked interests first, then two, then one (owner), equal ones by title;
  families of the best jobs first, then n / base compared as integers (never by raw count: prépas and engineering schools would
  lead for 16 interests of 32); named from `MIN_METIERS` jobs and above average, all shown under `PETIT` jobs; a family
  >= `GENERALE` of all jobs listed apart; `peu` said under `PEU`. Counts of jobs only, never an admission figure or advice;
  the ticks never leave the browser. STAPS: `onisep.LICENCE_PARCOURS` (ONE explicit label; a new one needs the owner) takes all
  the mention's parcours sheets (rule `licence_parcours`), never a prefix match otherwise. Red team `redteam_interets.py` (IN1-IN7).
  Part 2, the page `#/interets` (tab Explorer, closed route `interets`): fifth home door `.door-wide` (a link; the hero keeps the ONE
  primary action) + a link on the jobs page; 1 to 3 ticks (`INT_MAX`, a fourth refused), kept in the session only and re-validated
  (`interetsChoix`); jobs grouped by ticked interests carried (3, then 2, then 1), 8 shown then folded; families the same, general
  ones under « Des voies qui mènent à beaucoup de métiers »; a family opens the search (shared-search address) and its diploma page.
  `interetsLire` = twin of `interets.lire`: the answer serves its jobs by (title, id) and the page sorts equal jobs by INDEX. No
  percentage, no advice, one parameter-less request, no event. The click handler lives on the page's own section (`#int-form`), never on `#view`, which outlives every visit (Codex). On a phone only (`narrow()`), the interests fold under `INT_THEMES`
  (owner, 2026-12-11: our own grouping, SAID on the page; labels Onisep's verbatim; an unnamed label under `INT_AUTRES`, never
  dropped; a theme holding a tick open; a new Onisep label needs its theme: IN12 fails on real data). Red team IN8-IN12 (IN11
  browser, in `browser_nightly.SUITE`).
