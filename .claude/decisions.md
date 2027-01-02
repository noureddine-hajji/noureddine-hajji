# Decisions journal (the former CLAUDE.md, moved here on 2026-12-19)

This file is NOT loaded at launch. It keeps, word for word, every dated decision and detailed rule that CLAUDE.md held until
2026-12-19 (owner: « Oui » to the lighter rules). Read it before changing a behaviour the owner chose. A new dated decision is
added at the END of this file, under « Decisions since 2026-12-19 ». Where this file and CLAUDE.md disagree on a principle,
CLAUDE.md wins: tell the owner. Red teams read it through `scripts/memoire.py`.


## The former CLAUDE.md (2026-12-20)

The site's name is **SupCompass** (renamed from SupTracker on 2026-11-07, owner's choice: "Sup" of Parcoursup + compass).
Only the visible brand changed: the package, folder, workflows and env vars keep the technical name `suptracker`
(renaming them would break the owner's Vercel and GitHub settings). Never "Parcoursup" alone as the site's name.

Student-facing web app over the official SIES / Parcoursup open data 2022–2025: search, formation
pages, comparator, "Mon parcours" (positioning by bac series, specialties and mention), Plan B,
audience dashboard. The owner (Noureddine) speaks French: **answer him in French, simply, with
concrete click-by-click steps when Vercel or GitHub settings are involved.** Code, commits, PRs in English.

## Layout (everything under `suptracker/`)
- `suptracker/` package
  - **Pipeline:** `ingest.py` downloads SIES ODS parquet, `harmonize.py` builds `core.formation_year`,
    `core.cartographie` and the specialty tables, `crosswalk.py` builds the lineages, `build.py`
    assembles the warehouse.
  - **Schema:** `schema.py` (VOEUX_FIELDS, aliases, labels; add a field here to ingest it).
  - **Serving and features:** `api.py` (FastAPI + METHODOLOGY texts), `search.py` (search engine),
    `journey.py` ("Mon parcours"), `planb.py`, `analytics.py`, `success.py` (B1).
  - **Foundation (sprint 3):** `referentiel.py` (Paysage ids, register, successions), `evidence.py`
    (maillon + A/B/C reliability), `sources.py` (source register), `glossary.py` (A5).
  - **Lycée (sprint 4):** `lycee.py` (IPS + IVAL from the Education ministry portal, `config.Dataset.base`).
  - **Repère (sprint 5):** `calibration.py` (next-campaign ranges, hold-out 2025, zone stability).
  - **Beyond licence (sprint 6):** `poursuite.py` (BUT per university, master per university × discipline, national margins).
  - **Gateways (sprint 7):** `passerelles.py` (reorientation detail after L1, MonMaster per university × discipline).
  - **Insertion (sprint 8):** `insertion.py` (Inserjeunes BTS per establishment, InserSup per diploma).
  - **Céreq (sprint 8 follow-up):** `cereq.py` (training-job match by highest diploma, national; owner-uploaded workbook).
  - **Onisep (sprint 8 follow-up):** `onisep.py` (jobs a diploma leads to, national, by title; owner-uploaded Idéo XML).
  - **Scale (sprint 10):** `cache.py` (one HTTP cache policy per route), `journey.public_stage2` (lighter answers), `scripts/monitor.py`.
  - **Du métier aux formations (sprint 12):** `metiers.py` (job catalogue searched in the browser, job page = the jobs card read backwards).
  - **Job reference (sprint 13):** `nomenclatures.py` (ROME → FAP-2021 / FAP-2009 → ISCO-08, official Dares and Insee tables, `core.nomen_*`).
  - **Employment to 2030 (sprint 14):** `emploi2030.py` (Métiers 2030 per FAP-87 family, scenario ranges, job page); `bmo.py` (BMO 2026 hiring intentions, short-term context).
  - **AI and tasks (sprint 15):** `ia_exposition.py` (ILO 2025 generative-AI exposure per ISCO-08 unit group, France Travail "transition numérique" tag, IMF human complementarity θ rebuilt from O*NET, job page).
  - **Licence → master (sprint 16):** `licence_master.py` (each master of the licence's university side by side: MonMaster, InserSup, Onisep jobs with sprints 13-15 ranges and counts; `core.metier_axes` precomputed per job).
  - **Indexable pages (sprint 17):** `seo.py` (`/formation/<code>`, `/metier/<id>`, sitemap, robots; the app boots on these paths).
  - **Doublettes:** `doublettes.py` (proposal rates per doublette for a group, national; per bac route for a formation; `mart.spe_group`, `mart.spe_break`).
  - **Mes vœux (sprint 11):** `voeux.py` (the student's list of up to 10 vœux read for the current profile, `#/voeux`).
  - **Prévision n+1:** `prevision.py` (calibrated next-campaign ranges of every indicator with a history, formation page).
  - **Comprendre l'appel / Vraie sélectivité:** `appel.py` (how far each list was called, offer timing per type), `selectivite.py` (access rate x mention matrix).
  - **Formations semblables:** `semblables.py` (pooled doublettes and jury counts from the verified reports of the same diploma and mention).
  - **Qui sont les admis:** `admis.py` (néo-bacheliers vs other admits: formation page bar, list label).
  - **Bac techno / pro row (sprint 20):** `voies.py` (report rows of bac techno and pro keyed to the student's series or specialty).
  - **Je me réoriente (sprint 21):** `reorientation.py` (candidates outside terminale from published counts, estimated access, `#/reorientation`).
  - **Accompaniment (sprint 22):** `calendrier.py` (official Parcoursup calendar read from the PDFs fetched by `suptracker-calendrier`, .ics);
    `#/accompagner`, `#/premiere`, `#/liste` (shared list) in `app.js`.
  - **Étudier là-bas (sprint V1):** `reconnaissance.py` (the State label printed on each live fiche, one badge), `vie.py` (local rent
    and Crous, national OVE items, the fiche's fees: what a year there costs).
  - **Financer ses études (sprint F):** `aides.py` (student aids read from the official pages fetched by `suptracker-aides`).
  - **Voie pro, demand, distance (sprint V2):** `tension.py` (vœux per place placed among its type), `apprentissage.py` (apprenticeship
    card, BTS routes compared), API Géo communes in `vie.py` (distance computed in the browser).
  - **Plain language (sprint Q4):** `aide.py` (the help page "Se faire aider", served like the legal.py pages).
  - **Solidité (sprint 3):** `staging.py` (raw staging rows beside the warehouse in `sources_brutes.duckdb`, final compaction), `scripts/charge.py` (load test).
  - **Vérifier ma liste (sprint 5):** `liste.py` (what SupCompass can check on the list before the Parcoursup deadlines), `calendrier.regles`.
  - **Places réservées (lot N part 2):** `quotas.py` (the fiche's « égalité d'accès » rates, verbatim, `core.fiche_quota`).
  - **Accompagnement et découverte (sprint 4):** `handicap.py` (disability support and student ambassador from the fiche's « Contacter » tab),
    `immersion.py` (the fiche's own sentences about immersions and mini-stages).
  - **Front-end:** `static/` with `app.js` (vanilla SPA, hash router), `stats.js` (the dashboard),
    `style.css` and `index.html`.
- `scripts/`
  - `verify_ground_truth.py --strict` (SIES identities) and `verify_persona.py --strict`;
  - search evaluation: `eval_search.py`, `holdout*_search.py`;
  - `redteam_*.py`, one per feature, each runnable with `--real`.
- `tests/`
  - `synthetic.py` (realistic fixture that mirrors SIES quirks), one `test_*.py` per feature;
  - `test_release.py` fails if a shipped feature loses its front-end entry point.
- **Data:** `data/suptracker.duckdb` is built **by the GitHub Action `suptracker-data`** (the SIES host is blocked in this
  sandbox) and published as a release asset (sprint A5.2: NOT in git). After changing ingestion, push, then trigger the
  workflow on the branch (`workflow_dispatch`, ref = branch), then `git pull` the "Refresh SIES warehouse" commit (it moves
  `data/entrepot.json`) and run `python scripts/entrepot.py recuperer` before working on real data. DuckDB is pinned to `==2.0.0`.

## Deploy
- **Vercel** (FastAPI preset, root `suptracker`, entrypoint `suptracker.api:app`, slim `requirements.txt`).
  Pinned libraries (owner, 2026-12-04, after opentelemetry-api 1.46.0 made FastAPI 0.165 answer every request of a fresh Vercel
  build with a 500): requirements.txt and pyproject.toml pin EVERY serving library exactly, the same list (the closed set on
  Python 3.12); a pin moves only in a PR. `suptracker-versions` (weekly, Monday 05:17 UTC) installs the latest of each
  (`scripts/versions.py --names`, duckdb exact), runs `--smoke` on the committed warehouse (no parameter-less GET route >= 500,
  MUST_200 pages 200), opens « Bibliothèques : une mise à jour casserait le site » or lists « … mises à jour testées »; never
  commits. opentelemetry-api 1.46.1 with FastAPI 0.168.1 was green there (2026-12-14) and is pinned since 2026-12-19. Red team `redteam_versions.py` (VS1-VS7).
  The production branch must be `main`.
- **`.vercelignore` is read from the REPOSITORY root:** a pattern with an inner slash must start with `**/` (`data/sources/`
  alone matched nothing and overflowed the 225 MB function limit); red team M7 simulates Vercel's reading.
- **Fewer Vercel builds (owner, 2026-12-07, after the free account was blocked: 402 everywhere).** `vercel.json` `ignoreCommand` =
  `bash vercel_ignore.sh`: skip a build only when no DEPLOYED file changed since the branch's last successful deployment
  (`VERCEL_GIT_PREVIOUS_SHA`; deployed = under suptracker/ and kept by `.vercelignore`, read with git's matcher from the repository root),
  a preview also when only data/ changed; any doubt BUILDS (`SUPTRACKER_FORCE_BUILD=1` forces). A new ignored folder needs nothing
  more; a file the site needs must never be in .vercelignore. Red team `redteam_vercel_ignore.py` (VI1-VI6).
- **Databases out of git (sprint A5.2, owner 2026-12-06; step 2 done 2026-12-08).**
  - The three databases are NOT in git (`.gitignore`; history not rewritten). The data workflow publishes them as the assets of ONE
    release per content (`scripts/entrepot.py publier`, tag `entrepot-<day>-<12 hex>`, never « latest », 60 kept, `miroir-*` never
    touched), then commits ONLY the pointer `data/entrepot.json` (tag + SHA-256 + size per file), written after GitHub's stored copy
    matched; never `git add` / `git checkout` of a .duckdb in a workflow.
  - `entrepot.py recuperer` downloads from github.com only: temporary file, size and digest checked, then renamed. A wrong file is
    refused and never retried; a cut connection is retried. Every job that reads a database calls `.github/actions/entrepot` right
    after its checkout (cache keyed by the pointer, then recuperer + verifier: a cached copy is checked too); a new such job does too,
    or gets an exemption with its reason in red team ET9 (`SANS_BASE`).
  - `.github/workflows/suptracker-deploiement.yml`: push to main = production, to `claude/**` = preview (then `suptracker-apercu`,
    dispatched), after a data-committing workflow (`workflow_run`, success, this repository) its branch, by hand always (production
    only ticked and from main). Target from `scripts/deploiement.py cible`; deploys only when `vercel_ignore.sh` says a deployed file
    changed since the branch's previous deployment (`deploiement.py precedent`, Vercel API, the `commit`/`branche` metadata every
    deployment carries; any doubt deploys). Then: fetch + `verifier`, `bundle.py --elaguer` (`vercel build` on a runner packs EVERY
    file: the first run hit 521.88 MB of 500), pinned uv, `vercel build`, `vercel deploy --prebuilt` (pinned CLI), and after a
    production deployment `suptracker-enligne` with `chauffe`. Vercel's git deployments are OFF (`vercel.json` `git.deploymentEnabled`).
    A data workflow it follows must never run on a pull request; the event's text reaches a shell through env only. One secret,
    `VERCEL_TOKEN` (the owner's, `docs/deploiement.md`); the team and project ids are written in the workflow.
  - Red team `redteam_entrepot.py` (ET1-ET10).
- **Live version check:** the footer and `GET /api/version` show the commit. Assets carry a
  `?v=<content hash>`.
- **Analytics** use Upstash Redis (`KV_REST_API_URL` / `KV_REST_API_TOKEN`) plus
  `SUPTRACKER_STATS_TOKEN` and `SUPTRACKER_ANALYTICS_SALT`, all set by the owner on Vercel.

## Workflow (how every feature has been shipped)
1. **Branch.** Work on `claude/vigilant-shannon-dqq1iw`, the ONLY work branch (owner, 2026-12-07: « garder une branche et éviter le bazar »):
   never a side branch, every PR comes from it; after each merge, `git merge --ff-only origin/main`.
2. **Check the data first.** Before coding, check what SIES really publishes on real data: units,
   denominators, sums, coverage, edge rows. Many features changed design because of this.
3. **Implement**, then write `scripts/redteam_<feature>.py`:
   - independent re-derivation, invariants, hostile inputs, UI escaping, wording;
   - a `--real` mode;
   - a **mutation test**: seed bugs and check each is caught. Strengthen the red team until it is.
4. **Test and look.**
   - `tests/test_<feature>.py` runs the red team on the synthetic fixture and on the real warehouse
     (skip if absent). `python -m pytest -q -n auto --dist loadfile` must pass (pytest-xdist), then the timed tests
     (`tests/test_analytics.py tests/test_planb.py tests/test_search.py`) alone.
   - Check the UI with Playwright (preinstalled; `require('playwright')`): light, dark and mobile,
     0 JS errors, no horizontal scroll. Look at the screenshots.
5. **Ship.**
   - Write a README section for the feature.
   - Commit; the message ends with the Co-Authored-By / Claude-Session lines.
   - Push and open a **draft PR**, then subscribe to its activity. A draft runs the « rapide » tier only (A5 rule below).
   - When « tests rapides » is green, comment « @codex review » on the DRAFT and fix its findings (owner, 2026-12-19: one full
     run, on the reviewed head), then mark it ready: this runs the whole suite (`test`) and Codex once more.
     Merge only on a green `test` check on the head. Fix every valid finding: add a
     red-team check that catches it, reply on the thread with the commit, then resolve it.

## Where the rules live (A5.3, owner 2026-12-13: « allège la mémoire du projet »)
- This file holds what EVERY session needs (it loads at launch; keep it under 40,000 characters). Each domain's rules live in
  `.claude/rules/`, loaded only when Claude Code reads or edits a file its `paths` frontmatter names:
  - `robustesse.md`: Robustesse 2035 (jobs, formations) and the shadow remodel (pre-registrations, ladder, v16 chain, backtests);
  - `donnees.md`: the pipeline, the sources and the modules that read them (what each figure means, denominators, links);
  - `site.md`: the student-facing pages (wording, design, search, map, Mes vœux, speed, accessibility, security).
- Before working in a domain, read its rules file if it has not loaded. A new rule goes in its domain's file (never this one,
  unless every session needs it); a rule file names in `paths` the modules its rules talk about.
- Red teams read the WHOLE memory through `scripts/memoire.py` (`memoire.texte()`), never one file: a rule moved between files
  stays found. Red team `redteam_memoire.py` (MM1-MM6).

## Statistical and product rules (do not regress)
- **Official indicators are never recomputed** (`taux_acces_ens`, `pct_*`). Derived numbers are
  labelled as such ("estimation").
- **Never a probability of admission.** Show "parts d'admis, pas des chances".
- **Units.** Per-formation candidate counts summed across formations are vœux, not people; count
  people with admits.
- **`part_terminale_*` is a COMPOSITION.** Gen + tech + pro = 100 % on 99 % of rows; it is NOT an
  access rate.
- **Offer timing.** `pct_acc_debutpp ≤ datebac ≤ finpp` are cumulative shares of `acc_tot`.
  Zero-admit rows carry 0 % shares: suppress them.
- **Mentions by series are not published.** Only `acc_{bg,bt,bp}_mention` (any mention) exists.
  - `journey.series_cdf_bounds` gives sharp partial-identification bounds, computed **per
    campaign then summed**.
  - A campaign is used only if both margin halves agree.
  - `pct_bg_mention` is over `acc_neobac`.
- **No series access rate exists.**
  - The estimated series access is `taux_acces_ens × (series proposal rate / all proposal rate)`,
    capped at 100. DuckDB `least(100, NULL) = 100`: guard NULLs.
  - Fewer than 20 series candidates means zone "indéterminé".
  - A low share means "rare", never "closed", for bac techno and pro.
- **Calling groups.** All 23 real `lib_grp` labels × 3 series are tested ("sauf … et …", "STI2D",
  "Voie d'accès générale" = ordinary route, not bac général).
- **Cartographie offer attributes.**
  - `amg` is distance teaching or sport/art arrangements, **not disability**.
  - Apprenticeship is nearly absent from SIES stats after 2022, so search has no filter (note). The map lists the cartographie's
    apprenticeship offers apart, with no figure (see Carte).
- **Plan B.**
  - Same `fil_lib_voe_acc` or a related one (`voeux.related_filieres`, audit 8 F1), a strictly better zone or +15 points; no fragile or closed readings;
    no same concours pool (`same_pool`).
  - At most 2 per establishment; distance first (owner, 2026-12-18; was académie, then distance), the académie printed.
  - Fee-charging private institutions ("Privé enseignement supérieur" / "hors contrat") only on
    request, flagged.
- **Analytics.** No IP, user agent or identifier; daily HMAC pseudonym; k = 3; DNT/GPC honoured;
  closed lists; fail-open.
  Sprint 18 (owner, 2026-11-11): three closed actions (`action`: voeu, planb, onglet + a closed tab list), counted as events and
  distinct visitors, NEVER with the formation concerned; Mes vœux has a feedback box and says what is counted. Red team R23-R26.
- **UI for 16-20 year olds (lot 1).** Phone first: bottom tab bar (since R1: Explorer, Mon profil, Mes vœux, Calendrier, Plus), the
  top menu only on wide screens; VOUVOIEMENT in every student-facing text, the owner's choice (no "tu/ton/ta/tes/toi", no tu-imperatives); no column
  name in what a student reads (method texts, glossary, labels); controls ≥ 44 px on a phone; search filters (the
  dropdown bar, sprint H) folded under "Filtrer" on a phone; home = four doors (sprint 21 added "Je me réoriente ou je reprends mes études"). Red team `redteam_ux.py` (X1-X8; `--browser` measures phone screens).
- **Plain language and human help (sprint Q4, owner 2026-11-13).** No "doublette" (say « paire de spécialités » / « vos deux
  spécialités »; the official word only as « on dit aussi « doublette » » and in the glossary title), no « en position de recevoir »
  (« classés assez haut pour recevoir une proposition »), no « votre ligne » (« votre bac ») in anything a student reads (page strings,
  method texts, glossary, legal.py pages, module messages). Every computed figure is labelled by `estimTag(detail, block, plain)`
  (same `ESTIM_DEF` explanation; `plain` inside a button), never a hand-written "estimation" badge; a new renderer goes in red team
  LA2's ESTIMATE_RENDERERS. Zone meanings come from `zoneHelp` (written from ZONE_RULES, never a typed threshold); pills and badges
  carry it as a title; the folded `zoneLegend()` sits on every page that shows zones. "Et maintenant ?" (`nextSteps(kind)`): links
  only, no figure, always ending with the help page. Help page `aide.py` (`/aide`, `#/info/aide`): official services and hosts only,
  numbers as the services publish them (red team's own table), never opening hours. An association is never among them: `aide.ASSOCIATIONS` (owner, 2026-12-13: Inspire's student volunteers) is its own block after the public services, « pas des services publics », only what the association's site says, its https host in `ASSO_HOSTS`, never a label, a figure or a phone number (LA5). Short texts: sentences <= 30 words,
  Kandel-Moles >= 70. Audit PR 3 (2026-11-23): no raw code or internal label either: no « (PP) » / « (PC) » (« phase
  principale / complémentaire »), « cohorte finale », « cod_aff_form », « an(s) », « n<10 », gate names (« Atypique… »), « Reconnu »;
  specialty codes printed by their short names (`SPE_SHORT` = `journey.SPECIALTY_SHORT`, `speName`); report labels through ONE
  helper (`rpLabel`: « Autres doublettes » -> « Autres paires de spécialités », STMG « Msgn/ X » -> « Management (X) »), display
  only (rules read the keys). Red team `redteam_langage.py` (LA1-LA10; `scripts/jstext.py` reads the page strings; LA10 reads the
  TEXT of the real pages in a browser, folded blocks opened, for a bac général and a bac techno profile).
- **Nightly browser checks (owner, 2026-11-19).** CI has no browser: browser checks skip there. `scripts/browser_nightly.py` runs
  them all (`SUITE`: one entry per red team with a browser check) on the committed warehouse and FAILS on any skip; `.github/workflows/suptracker-browser.yml`
  runs it nightly and by hand (Playwright 1.56.1 global + `NODE_PATH`, Chromium `--with-deps`, runner PINNED to `ubuntu-24.04`:
  `ubuntu-latest` moved to 26.04, which Playwright 1.56.1 cannot install on, and the nightly ran no check for three nights; BN4), opens/comments the issue
  « Contrôles navigateur en échec » on failure, closes it when green. A NEW browser check goes in `SUITE` (red team
  `redteam_navigateur.py` BN1 fails otherwise: title says « browser », body skips without one).
- **Workflow pushes (audit PR A, owner 2026-11-24).** Every workflow step that commits pushes through `scripts/git_push_retry.sh
  "$GITHUB_REF_NAME"` (fetch, rebase, push, up to 5 tries with a growing wait; a conflict aborts the rebase and fails; NEVER a
  force-push). A new committing workflow uses it too. Red team `redteam_enregistrement.py` (EN1-EN5; EN2 runs it on real repos).
- **Anti-breakage tooling (lot 1, PR 9, owner 2026-11-26).** Red teams run Node through `scripts/nodefile.py` (`run` = `subprocess.run`,
  a `-e` program written to a temp file: one argv string is capped at 128 KiB), never `subprocess.run([node, "-e", …])` (OU2). Before
  pushing a change, run `python scripts/blast.py --run --certain` (red teams holding a text the diff removed) and look at its « possible »
  list (red teams naming a touched function). Red team `redteam_outillage.py` (OU1-OU7; OU4 replays audit PR 8: 10/10 named).
  OU7 (2026-11-28, live « moyRange is not defined » on « Où je me situe »): every camelCase function app.js / stats.js call is DECLARED
  in them or is a browser global (`JS_GLOBALS`); removing a helper means removing every call to it.
  OU8 (2026-11-30, Codex): every browser program a red team keeps as a module constant parses (`node --check`, placeholders = 0);
  never a trailing `//` comment on a one-line callback.
- **Public repository (owner, 2026-11-27).** The repository is public (GitHub Actions on standard runners is free there). Contacts
  (owner, 2026-12-18, « Tous les contacts », told the repository is public and some addresses name a person; reverses the masking
  of 2026-11-27): every e-mail address and phone number a public source prints (fiches, jury reports, ranking criteria, open days)
  is kept as printed and shown clickable (`app.js` `contactLinks`: tel:, mailto: with a pre-filled subject and text naming the
  page). One rule, `suptracker/coordonnees.py`: a contact whose owner asks for its removal goes in `RETIRES` and is masked by every
  reader and again at build (`RETIRE_MASK`, never the older masks: a text still carrying those is read again). Red team
  `redteam_coordonnees.py` (CO1-CO6). Report PDFs only in the parser's frozen test set
  (`data/rapports/probe/pdf`, 10 official reports, red team rapports R1/R7/R8), never written again. No secret in a tracked file (the site's tokens live on Vercel only). A workflow a pull request triggers reads no
  secret, cannot write, never interpolates pull-request text; never `pull_request_target`. Cost rules: no suite re-run on `main`
  after a merge, reports daily only in the campaign, one data build a day, monitor every 4 h (hourly 15 January - 1 April), artifacts kept 7 days.
  Red team `redteam_public.py` (PB1-PB7).
- **Roadmap decisions (owner, 2026-11-29).** Sprints 1-4 agreed (before the map opens on 17 December: quick fixes, minors' privacy,
  peak monitoring, the 2027 fiche reader; then « ce que regarde le jury », money, adults and refusals). FREEZE from 18 January to
  11 March 2027 (the vœux phase): only fixes, the already-tested money sprint and the 2026 SIES switch (decision 7) ship. The success indicator follows the recommendation
  (a closed yes/no « la liste a au moins une sécurité sûre », never the formation, k = 3, said on the privacy page; PR 1.2). A teacher
  tests the site with a class in January.
- **Red team of 2 Dec 2026: the owner's answers (2026-12-02).** Five independent red teams + a judged synthesis
  (scratchpad rt1202). Owner: (1) Prévision n+1 is KEPT; fix only its « pas encore publiés » sentence and PREPARE the 2026
  SIES data so the ranges move to 2027 (years read from `config.YEARS`, never typed); (2) « sécurité sûre » -> « sécurité
  solide » in what a student reads, with the measured stability (bac général only, read from `mart.zone_persistence`); the
  « aucune sécurité » alert is UNCHANGED (sure sécurités, not « large » only; the indicator keeps its internal name);
  (3) the five analyst pages of « Plus » (appel, sélectivité, observatoire, spécialités, qualité) go behind ONE entry
  « Comprendre les chiffres » (reverses R1 2026-11-11); (4) the « côte à côte » robustesse card of Mes vœux is FOLDED
  (reverses 2026-11-17); (5) the job page's L'essentiel gets a « Salaire » tile = the published range of the professions'
  means, never a computed average; (6) Robustesse keeps its FIVE levels; (7) amended 2026-12-19: SWITCH to the 2026 SIES data DURING the freeze once all of it is published, previous years' methods unchanged (donnees.md « Campagne suivante »);
  (8) « Compléter ma liste » puts 100 %-distance formations LAST (amends the 2026-11-10 order); (9) when the GitHub archive
  nears 4 GB, at most 3 data builds a week (amends 2026-11-27); (10) /docs, /redoc and /openapi.json are OFF in production
  (reverses the Q2 choice: they loaded Google fonts and jsDelivr); (11) the pair estimate stays a point estimate (no range,
  no « incertain » on « Autres paires »); (12) Robustesse and the job pages are NOT frozen (every change runs the full suite).
- **Before the merge (sprint « fiabilité et vitesse », PR A, owner 2026-11-30).** The browser checks run on every pull request
  (`suptracker.yml` job « browser », `browser_nightly.py --shard i/3`, « test » waits for it; a new red team's seconds go in
  `browser_nightly.SECONDS`) and nightly on main. Every Vercel preview is checked by `scripts/apercu.py` from
  `suptracker-apercu.yml` (repository_dispatch `vercel.deployment.success`, main's code, check « Aperçu Vercel » on the deployed
  commit; only `https://<name>.vercel.app`, outside data through env, exit 3 = protected = neutral; the bypass secret
  `VERCEL_AUTOMATION_BYPASS_SECRET` to the deployment's host only, never across a redirect to another host (`monitor.SameOrigin`,
  Codex); the browser gets only Vercel's bypass COOKIE scoped to that host, never the secret, and reaches no other host; the one CSP refusal of Vercel's injected preview toolbar `vercel.live/_next-live/` is not an error,
  nothing else, AP9). Red teams `redteam_apercu.py` (AP1-AP9), BN6.
  A code change to what the map layer, its details or /api/reconnaissance print needs the DATA WORKFLOW on the branch: without
  a stored brotli body the server falls back to gzip (2026-11-30: +2.4 s for the phone's list, VT6); VT10 fails on the committed
  warehouse then.
  Lighter zones (2026-11-30, VT6 zones 11.1-11.7 s for 11): `/api/carte/zones` carries every formation's `lectures` (3.5 MB) only
  when the profile has an AVERAGE (`avg`, the page reads the zones with it); otherwise the served zones are the zones and the cards'
  ingredients come page by page with `/api/carte/chiffres?…&mention_bac=` (`carte.chiffres` → `zones(…, codes=)`, the same rows),
  kept in `carteUI.lec` per profile and band and asked again for a kept figure without them (Codex).
  Red team VT12.
- **Three test tiers (sprint A5, owner 2026-12-06).** `scripts/tiers.py`, run by the CI's `plan` job on the HEAD commit, picks the tier:
  « rapide » for a push to a DRAFT pull request (the push's own diff `before..after`: blast.py's readers, certain and possible, the
  edited test files, the test files importing an edited script, the readers of an edited stylesheet / page shell / asset
  (test files and red teams NAMING the file, `asset_readers`: Codex), the importers of a package module whose diff touches a line
  outside every function (a constant: `module_level`, `module_readers`, Codex), + `ALWAYS`; timed files on their own runner; a file planned >= `HEAVY_SECONDS` (400) gets a runner of its own (PR #179); browser red teams =
  nightly `SUITE` ∩ selection), « complet » otherwise (ready PR, `ready_for_review`, weekly main, manual) and for a draft push touching
  a `BROAD` path (build, synthetic fixture, sharding, requirements, the workflow, a warehouse); « nuit » = the nightly browser run.
  Only « complet » writes the `test` check (a failed plan makes it red); « rapide » answers « tests rapides ». Fixing a red PR:
  convert it to draft, push, mark it ready again (one full run on the final head). A new always-needed file goes in `BROAD` or
  `ALWAYS`. Owner, 2026-12-19: a push to a READY PR first runs its rapide files (`tiers.first_plan`, output `first`; none for
  ready_for_review / BROAD / ALWAYS alone / > `FIRST_MAX_SECONDS`); shard, timed and browser need `rapide-gate` (skipped = `test`
  red); fail-fast matrices, no job write permission. Red team `redteam_paliers.py` (TI1-TI9).
- **Audit 8 (owner, 2026-12-14; red team `redteam_audit8.py` AU1-AU10).** Plan B prints `tauxZone` (never a row's `taux_acces_ens`,
  the older route estimate for bac techno / pro), `zoneBadgeOf` and Mes vœux's position; the search card names a formation's own
  reading; ONE zone summary for the shared and one-page lists (`upZonesHtml`); « sécurité solide » in the kit, parents' page and next
  steps; a profile figure's counts are « candidats … classés assez haut ». Owner's decisions: the « aucune sécurité » alert explains
  why for a bac without a mention (`vxSansMentionNote`, threshold unchanged); outside terminale the apprentice pay summary quotes the
  18-20 AND the oldest age columns (second pass, lot B); « Compléter ma liste » reads related filières (`voeux.FILIERE_ALIAS`: Economie = Economie et gestion; a double
  licence « A, B » whose parts are filière labels under each part; each formation in its own type; a new alias only with the owner);
  Mes vœux shows the profile's figure FIRST, named as on the search card. Money's door is a « Financer ses études » block first on the help page (an adult reads their own block first, AD7)
  (`aide.FINANCER`: official pages of `aides.PAGES` by their own titles, AU11), never a menu entry.
  Second pass (78.9, owner « lance les lots A et B »): lot A = the average placed among the admits of the student's OWN bac
  (`lire` `position_serie`), « peu d'admis : chiffre fragile » under 30 (AU12-AU14). Lot B (`redteam_audit8b.py` AB1-AB9): a bac
  techno / pro zone reads the student's OWN series / specialty row (`journey.voie_rates`: cross-checked report, >= 20 confirmed,
  never « Autres »; else the route's published rate), every zone route takes `voie` (`VO.valid`), no measured stability; Compléter's
  `LOIN_KM` 150 and far suggestions behind « Voir quand même »; adults: the IFSI page's resumption sentence, VAE / CPF card in the
  help page's words, apprenticeship offers on « Je me réoriente ».
  Third pass (78.2, owner « Lancer lots C et D », 2026-12-14; red team `redteam_audit8c.py`): D1 the profile figure on every page is
  the rate the zone reads (`zoneRatePick` = journey.stage2's chain: own line >= 20 recoupée, fiche, report's route total >= 20, then
  the official rate for bac général / the route's estimate for techno-pro; reverses 2026-12-11's « Autres » before the route);
  D2 a bac général share under MIN_GENERAL_SHARE = « rare » (indéterminé) when bac général got proposals in the latest campaign
  (`bg_prop_latest`) or the profile has a figure; else « non ouvert » (CPGE ECT; fifth pass, lot G decision 1, 2026-12-15); D3
  « Prévision » hidden once its campaign is over (`prevision.passee`); D4 outside terminale the PUBLISHED share of proposals leads
  (`reoShare`), the estimate second. D5 REFUSED (owner: « je souhaite maintenir la robustesse »): Robustesse 2035 stays in L'essentiel.
  Fourth pass (81.1, owner « Oui lance e et f », 2026-12-15; red team `redteam_audit8d.py`): F1 Plan B reads related filières
  (`voeux.related_filieres`, amends the « same `fil_lib_voe_acc` » rule); F2 an official 100 % = 100 for every bac
  (`series_access_sql`); F3 outside terminale an estimate > `REO_FAR` (1.5) × the published share is folded; F4 « pas un risque de
  perdre son emploi » under the Robustesse tiles. A stored profile must be one a student could enter (`profileOk`): never a default pair.
  Follow-up (owner, 2026-12-15): « Je ne sais pas quoi faire » ranks families within a tier by the smoothed share of their jobs
  (`interets.LISSAGE` 10); « Où je me situe » puts the student's académie first. Nothing added for a réorienté's grades or IFSI 3 years.
  Fifth pass (80.2, owner « Lancer le lot G », 2026-12-15; red team `redteam_audit8e.py`): Mes vœux asks for a profile, never reads
  a made-up one; Plan B is a private route (PRIVE_ROUTES); « Saint- » / « Nouvelle » searched as names when the place finds nothing
  (`search.NAME_STARTS`); a typed town moves the circle (`kwTownMove`); the pooled admits share says « campagnes réunies »; a capped
  estimate outside terminale is folded; the kit's vigilance points are ONE list (`KIT_VIGILANCE`). Nothing on IFSI 3 years (decision 2).
  Sixth pass (83.7, owner « Ok », 2026-12-15; red team `redteam_audit8f.py`): reserved places of a bac pro in BTS / bac techno in BUT
  QUOTED from the fiches' sentence with a fiche link (`PLACES_PRIO`, never typed percentages); a bac techno / pro sécurité is solid
  only on TWO campaigns (`lec.une`: the previous campaign's route access >= 70, else « Sécurité incertaine »).
  Seventh pass (83.2, owner « Lance le lot I », 2026-12-16; red team `redteam_audit8g.py`): a bac techno / pro sécurité is solid
  only when read on the student's OWN series / specialty row (`lec.route`: not in `voie_rates`; no series given = none solid,
  `vxVoieNote` asks for it); the job salary tile adds the published under-30 means (private) beside the all-ages range.
  Rule 3 (owner « Oui, applique la règle 3 », 2026-12-18; red team `redteam_regle3.py` R31-R35): a BAC PRO zone read on the
  student's own specialty row (`lec.spe`) is a sécurité on the access threshold alone, no mention share (`journey._zone`, `zoneOf`).
  Rule 5 (owner « Oui », 2026-12-19; red team `redteam_regle5.py` R51-R56): the shared list's link (Mes vœux card, one-page QR and
  copy) carries the average (`y`, `validMoyenne`) ONLY when « Joindre aussi ma moyenne » is ticked, which needs the profile box; read
  in the browser (`voeuxLocal`), never sent to the server; never outside terminale, never the académie, the town or the lycée.
  Rule 8 (owner « Ok », 2026-12-19; red team `redteam_regle8.py` R81-R85): no IFSI fiche writes the three years of contributions
  (0/339 stored, 0/38 live): the IFSI card QUOTES Parcoursup's FAQ sentence (`aides.r_ifsi_3ans`, a waiting page: the owner's saved
  copy in data/aides/depot/), verbatim, with its link, IFSI only; never the condition in our words, never widened.
- **META stays light (RM5, 2026-12-06).** Every page loads `/api/meta` before its first screen (VT6's phone list was at 8,984 ms of
  9,000 on main): a block only ONE page reads gets its own parameter-less, shared-cached route, never META. The source register is
  `/api/sources` (glossary page only, race-checked; red team F10 + F13 mutants).
- **Front-end.** Never send an empty query parameter (`session=` is a 422); errors go through `apiErrorText` (a 422's detail is a
  list: never shown raw). Escape every stored string with `esc()`. Async renders must check that their
  target element is still the one on the page (navigation races).

## Status (2026-12-07, rule 3.8 in shadow merged with PR #181; pre-registration v4 in shadow on PR #183; sprints A5 and A6 started)
- **Live in `main`:** every feature of the Layout section above, through PR #173 (sprints A1, A2, A3, A4). Warehouse 75.0 MB
  (campaigns 2022-2025), `rapport_textes.duckdb` 39.6 MB, repository 2.15 GB.
- **Sprints A5 and A6 (owner, 2026-12-06: « lance a5 et a6 »):** A5 = three test tiers, warehouses out of git (owner's
  choice: release assets + a Vercel deploy from a GitHub Action, history NOT rewritten), this file split; A6 = « ma liste en une
  page pour mon professeur principal » and the jury read across a list, both before the 18 January freeze. A6's 2026 campaign waits
  for SIES (not published on 2026-12-06: `fr-esr-parcoursup` holds 2025) (decision 7: switched as soon as it is published).
- **Calendar:** the Parcoursup map opens 17 December 2026; FREEZE 18 January - 11 March 2027 (fixes only); `config.YEARS` ends in
  2025 until SIES publishes 2026 (then switched, freeze or not: decision 7).
- **Global audit of 2026-12-05, findings NOT yet fixed** (A1 fixed the journeys, A2 the zones route, DuckDB limits, the data
  fingerprint, missed-run alarms, the bundle check and the contact cap):
  - Figures: fixed by sprint A3 (rule above). The national pair ratio, which had no skill over the bac général access
    alone, was removed on 2026-12-13 (rule « Doublettes »). A bac techno / pro zone reading the estimate where the report
    publishes the route total: already fixed by PR 3 of the fiche profile (rule in donnees.md, `journey.profil_rates`); re-measured
    2026-12-19: 0 formations left (bt and bp, latest campaign). The comparator shows no zone (`cmpNote` = the « ancien calcul » break, CJ6).
  - Peak: GitHub cron delivered 34 % of the monitor's runs (the owner installs the external probe of docs/incident.md); the
    suite costs ~970 runner-minutes per merged PR.
- **Decided:** Robustesse 2035 keeps five levels; it LEFT the formation's L'essentiel (owner, 2026-12-18, reverses 2026-12-14), its card stays in « Emploi et métiers ». The three cards (owner,
  2026-12-15, follows the recommendation): travel costs and immersion KEPT; the Céreq card (national, by highest diploma) is FOLDED
  under its title when the formation publishes its own insertion figures (`ownInsertion`: an Inserjeunes rate, InserSup masters, a
  BUT), open otherwise (red team Céreq C7). EVERY date useful to a student stays shown on the formation page (open days on site and
  online, webinars, the concours's sessions, dates read on the establishment's site marked « à vérifier »): no « Onisep-confirmed
  only » default; « Après le 1er juin » stays shown (not hidden until May).
- **History:** sprint 9 removed (2026-11-02); C-AIOE not computed (needs a validated positive AIOE scale).

## Decisions since 2026-12-19

- 2026-12-19: CLAUDE.md became a short constitution; this journal keeps the rest (owner « Oui »).
- 2026-12-20: a HELD cartographie session is expected while a new campaign's map fills (the 2027 map listed 72.7 % on
  19 December, under the 80 % guard): the checks require the previous session served whole and the « Données pas à jour »
  issue open, never a failing suite (owner « Oui réadapte le contrôle »; donnees.md, red team donnees DS6 / DS8).
- 2026-12-20: the « antenne de Polynésie française » of the IUT de Bordeaux belongs to the Université de la Polynésie française
  (campus d'Outumaoro, Faaa; owner's information): it is never linked to Bordeaux's BUT figures (`poursuite.BUT_SITE_UNLINKED`).
- 2026-12-21: public e-mail addresses and phone numbers published by formations on Parcoursup and their websites stay visible
  and accessible (with removal on request via `/contact` and `coordonnees.RETIRES`); `DATA-LICENSE.md` (`sources.data_license_md`)
  is aligned with `/confidentialite` section 5 instead of claiming they are masked (owner).

- **Queued workflow runs start from the latest commit (owner, 2026-12-22: « Corriger le conflit »).** On 2026-12-21 the daily
  reports harvest, queued behind a profile harvest started by hand, was checked out at its trigger's commit, read the same
  fiches again and lost its day on the rebase conflict of `git_push_retry.sh`. Every checkout of a committing workflow is now
  followed by `git pull --ff-only` of its own branch (red team `redteam_enregistrement.py` EN6).

- **The site follows the newest Parcoursup map (owner, 2026-12-22: « Assure toi de n'afficher et rendre accessible seulement
  les formations disponible depuis cette référence », « Oui, applique tes recommandations », « Oui, ajoute les nouvelles
  formations dans la même PR »).** From the 2027 map on, the newest map decides the lists even while the 80 % guard holds it.
  An initial formation off it leaves the search, the map, Mon parcours, Plan B and « Compléter ma liste »; its page stays reachable
  and says « formation sans doute fermée ou renommée » (this reverses « never « fermée » » for that case only, in the owner's
  words). The newest map's new formations are listed with no figure. Apprenticeship offers follow the newest map once it lists
  90 % of the session before's; until then a missing offer stays, marked « pas encore sur la carte ». `carte_suivie.py`, red team
  `redteam_carte_suivie.py`.

- **Health studies follow the Licence Portail Santé (owner, 2026-12-22: « corrige la recherche santé dans la PR 288, avec les
  documents uploader […] et si besoin utilise le texte propose »).** The owner's words on the site: « À la rentrée 2027, la Licence
  Portail Santé (LPS) remplace le PASS et les L.AS. », always with Parcoursup's page. Found by the EdTech audit: PR 288 had left
  « PASS » with 0 result. No figure, zone or chance is derived for an LPS from PASS or L.AS. Red team `redteam_carte_suivie.py` CV11.

- **A vœu off the newest map has no zone (owner, 2026-12-22: « oui retire la zone des formations absentes de la carte 2027 dans
  Mes vœux »).** It has no zone nor reliability and is counted in none (alerts included); the zone's place says « sans doute fermée
  ou renommée », with the map's year. The vœu and its past figures stay until the student removes it. One rule for Mes vœux, the
  one-page list, the shared list and print (`voeux.evaluate`, `hors_carte`). Red team `redteam_hors_carte.py`.

- **One plan, one AI on the code, merges without asking (owner, 2026-12-22: « Je suis ce plan dans cet ordre tu pourras fusionner
  sans moi, juste pose moi des questions seulement lorsque tu as besoin de mes recommandations et point de vue »).** Order before
  the freeze: (1) PR 288, the 2027 map; (2) no zone off the map in Mes vœux; (3) « sécurité solide » against the 2026 figures;
  (4) renamed formations linked to the ones they replace, then LPS to PASS / L.AS; (5) failures said in French with a retry;
  (6) a blank session on a shared computer; (7) monitoring and a realistic load test; (8) GitHub actions pinned; (9) open days
  « no date published » apart from « site not read »; (10) keyboard, print, values under charts; (11) the « Autres » mix in the
  statistics. This covers the PRs of this plan only, each on a green `test` with no open review finding; a real choice about what a
  student reads still goes to the owner. The site is on Vercel's paid plan (owner, same day).

- **« Sécurité solide » is confronted with the next campaign's published figure (owner, 2026-12-22, step 3 of the plan).** When a
  jury report or a fiche already gives the 2026 figure for the student's bac or pair and it is under 70 %, the sécurité keeps its
  zone but is no longer « solide »: reliability « moyenne », never « large », the figure printed with its year. It only withdraws a
  reassurance, never adds one, and stops by itself once the ministry publishes that campaign (`journey.rates_after`). Count on
  22 December 2026: 14 to 19 % of the solid sécurités of the five bac général profiles measured. Withdrawn at the same time:
  « environ 9 sécurités solides sur 10 » (measured on the official rate, before 2026) and the « Repère 2026 » ranges (campaign
  over). Red team `redteam_suite.py` (removed the same day, see the next entry).

- **The 2026 figures come first, zones included (owner, 2026-12-22: « Assure toi de présenter proprement les taux 2026. Pas besoin de
  longues explications, juste appliqué la même méthode de calcul des taux officiels et taux par doublette etc a l'image de ce que
  l'on peut analyser l'an dernier. », then « Oui, passe les zones sur les taux 2026 »).** It replaces the entry just above: no
  reassurance is withdrawn any more, the zone itself reads the 2026 report line, then the 2026 fiche, then the 2026 report total, from
  20 candidates on, and the 2025 figures where 2026 is missing. The all-candidates 2026 rate is computed (the ministry has not
  published it), labelled so, and never replaces the official 2025 one. Count that day: 20 to 27 % of the formations change zone,
  depending on the profile. `journey.rates_next`, `carte.suivants`, red team `redteam_taux_suivant.py`.

- **A new formation shows what existed before it (owner, 2026-12-22: « donner une indication […] taux d'accès les années précédentes etc ou
  bien donner accès aux anciennes fiches, je te laisse évaluer la meilleure option », step 4 of the plan).** Linked only on the same
  establishment and the same printed name, one to one, or a Licence Portail Santé to its university's L.AS of the same subject and PASS.
  The older formations' official rates are quoted under their own name and year; nothing is derived for the new one. A diploma renamed
  under the same code (307 BTS SAM on the 2027 map) keeps its page and figures: nothing to link. Red team `redteam_avant.py`.

- **The shared-computer mode opens on a blank session (owner, 2026-12-22, step 6 of the plan; external audit SC-11).** It used to move the
  data found on the computer into the new session: the next student met the previous one's. They are now neither shown nor erased without a
  word: the page asks. This changes the mode of 2026-11-29 (« the box moves the data »). Red team `redteam_partage.py`.

- **2026-12-23, the comparator before the freeze** (owner: « Oui, allège aussi le comparateur avant le gel »). Its columns are kept per
  formation and campaign, its turns go from three to eight; no figure and no wording changes. README « The comparator at the peak ».

- **Open days in three states (owner's plan of 2026-12-22, step 9; audit SC-18).** « No date » is said only of an establishment's site that
  was read; else the page says SupCompass could not check it. Red team `redteam_jpo_etats.py`.

- **Stability of « Autres » (owner's plan of 2026-12-22, step 11; audit SC-08).** Never a transition between a named line and « Autres »;
  « Autres » both years is measured once per formation. Red team `redteam_zone_paire.py` ZP5.

- **Accessibility (owner's plan of 2026-12-22, step 10; audit 9).** Focus and announcement after every list change, values under every
  chart, tiles and zone on paper. Red team `redteam_acces.py`.

- **The zone filter names what « Autre ou non situé » held (owner, 2026-12-24: « Oui »).** Four boxes replace it: « Hors-profil », « Rare pour
  votre bac », « En apprentissage », « Nouvelle ou sans chiffres publiés »; and « Sécurité à confirmer » holds the sécurités that are not
  solid, which no box listed. No zone changes. The map keeps one grey ring for the four. Red team `redteam_filtre_zone.py`.

- **The texts say the one-day rule of typed searches (SC-12, owner: « Préparer SC-18 et SC-12 », 2026-12-22; texts on 2026-12-24).** The rule went
  live on 22 December: a typed search shows on the dashboard only when 3 distinct visitors typed it on one same day. The privacy page, the
  dashboard and the README still said « des jours différents ». Red team `redteam_confiance.py` (CF2 now runs the rule).

- **The place named in the search words replaces the one the page chose (owner, 2026-12-24: « Oui, corrige la recherche et fusionne dès que c'est
  vert »).** « infirmière Bordeaux » from the académie de Lille gave 0 result. A place the student typed is never replaced. Red team
  `redteam_lieu_nomme.py`.

- **« Sécurité solide » from 80 % (owner, 2026-12-24: « Oui, prépare la PR sur la marge d'erreur », then « Assure toi de propose une lecture et
  méthodologie solide digne de grand expert en économétrie et éducation »).** The margin of error was measured and rejected: at the same
  level a rate read on 300 candidates holds no better than one read on 30. The distance to the threshold decides
  (`docs/methode-securite-solide.md`). The zone never changes. Replaces, in the definition, « si le chiffre de la campagne suivante … passe
  sous 70 % »: since 22 December the newest figure already replaces the older one. No stability figure in the definition (owner, 2026-12-22):
  the reason is said only in « Pourquoi cette zone ? » and in the method help.
- 2026-12-24, audit 10 (69 / 100 on average, 68 on 22 December): **ten PRs before the freeze, in this order, each merged when the full suite
  is green and Codex has no open remark (owner: « Oui lance les prs et fusionne quand c'est vert »).** 1 lists of « Mon profil »; 2 new 2027
  formations (page, Mes vœux, no zone); 3 LPS and teaching licences in the interests and jobs; 4 the 2026 rate everywhere, comparator warning;
  5 « sécurité solide » from 5 admits of the student's bac (10 before), 70 % at the previous campaign for a bac général too, two messages;
  6 shared computer; 7 privacy; 8 failures; 9 speed and accessibility; 10 texts. Rejected with measures: a margin of error on the rates, a
  threshold per filière.
- 2026-12-24, audit 10 PR 2: a formation new on the 2027 map has a page and joins « Mes vœux », **without a zone**, counted apart from the
  safeties. The sentence « aucun chiffre d'admission n'est encore publié » was untrue (more than 600 of the 1,760 publish 2026 figures on
  their fiche): the site says it is not in the ministry's 2025 figures, and quotes the published 2026 one.
- 2026-12-24, audit 10 PR 4: the 2026 all-candidates rate stands first in every list, on paper and in the comparator, as on the card
  (application of the 22 December decision); the ministry's 2025 rate stays under it, named « officiel ».
- 2026-12-24, the owner: the 2026 rate stays the large figure, also when the student's own figure is an estimate (« mets le taux 2026 en grand,
  ne touche à rien »); asked instead for a check of our 2026 figures against the ones the Parcoursup fiches print.
- 2026-12-24, the owner: « remplace 2026 (estimation) par 2026 », once our 2026 all-candidates rates were checked against 292 live fiches
  (all equal within 0.1 point). Everywhere the figure is shown; the sentence that says who counted and who divided stays.
- 2026-12-24, audit 10 PR 5: « solide » from **5** admits of the student's bac (10 since 2 December); a bac général sécurité is not solid
  when the fiche published the previous campaign's bac général rate under 70 %; a missing figure is never held against a formation. The
  list says to aim for two solid safeties, and that our figures are missing (techno, pro) instead of blaming the list.
- 2026-12-24, audit 10 PR 6: « Ordinateur partagé »: only the tab that ticked the box over its own data takes them back; elsewhere the
  data are erased, or found by leaving the mode (« C'est mon ordinateur »). `#/classe` always starts blank, even in a tab left open.
- 2026-12-24, audit 10 PR 7: the codes of the search page's cards and the typed words travel in the body, codes sorted by number; typed
  searches purged daily by the monitoring call; the one-page sheet prints no académie; the shared link names what it leaves out.
- 2026-12-24, audit 10 PR 9: a help button's name is « i : explication » and its text its description (the text was its name since the ninth
  pass of audit 8); after a search the focus goes to the count (it stayed in the field since lot 1 PR 11).
- 2026-12-24, audit 10 PR 10: the home says what SupCompass adds and that 2026 figures are shown when the fiches publish them; the step after
  the profile is « Où je me situe » (`#/carte` before); MonProjetSup is named and linked as the official site for ideas.
- 2026-12-24, owner: « Ajoute les PR 11 à 14 après la dixième, avec la même règle de fusion » (no student stuck; figures explained; hold in
  January; publish more safely): merged on a green full suite with no open Codex finding. PR 11: without a word or a town the fee-charging
  private schools are listed after the others (shown and counted as before); typed « je ne sais pas » opens `#/interets`.
- 2026-12-24, audit 10 PR 12: a formation leading to one job shows that job's Robustesse level, never one of its own; « Emploi stable » is
  labelled as computed; a re-coded licence lists the older ones of its mention (a list, never « the same formation »).
- 2026-12-24, audit 10 PR 13: a hanging statistics store is dropped, never waited for; the monitor says it, and says the visitors' errors
  when they triple; completer and stage2 are bounded; the cards' figures are kept per formation.
- 2026-12-24, audit 10 PR 14: a production version is checked on its own address before the site serves it; the pipeline's packages are locked
  with their digests; the build job gives the repository's key to its last step only (a package installed there could still read it at that step).
- 2026-12-25, owner: « je trouve bizarre le classement des formations » (CPES of the ENS de Lyon and of Montpellier called « nouvelle »), then
  « Corriger en premier »: « nouvelle » is said only of a formation the newest map lists first (it was said of every formation absent from the
  ministry's figures since 22 December); « ouverte en 2026 », « sans chiffres 2025 » and « nouveau code » otherwise. Before the ten pull
  requests of audit 11. Then: « je souhaite que les fiches fusionnent [...] la différence est liée au n° Parcoursup seulement »: a second number
  with no page on Parcoursup opens its formation everywhere, both numbers printed. And « attention de ne pas mélanger les formations entre
  elles »: merged only when the group, the school and the full title are the same (Montpellier's three CPES stay three, the ENS de Lyon's two stay two).
- 2026-12-25, owner: « lance les dix PR de l'audit dans cet ordre, après les PR 12 à 14, avec la même règle de fusion » (audit 11). PR 1:
  a fiche's 0 or 1 proposal is read and said in words; a sécurité read on last year's figure falls when this year's all-candidates rate is
  under 70 % (it never raises a zone; one rate for every mention, so a cible whose new rate is under 30 % becomes ambitieux); a formation off the newest map has no zone on its own page either.
- **25 December 2026 (owner: « lance les dix PR de l'audit dans cet ordre »), audit 11, PR 2**: a fiche that caps the candidates of another
  sector under 50 % lowers the reliability to « moyenne » for a student of another académie, and a sécurité there is not solid. The category
  never moves. At 50 % the cap rarely bites (18 % of the formations against 78 % under it): it stays on the formation page only.
- 25 December 2026, audit 11, PR 3 (same owner sentence): « Je ne sais pas quoi faire » lists the own diplomas of a job left without one, and
  the routes of the jobs without studies after the bac in a block of their own. The owner's order of 11 December (three interests, two, one) is unchanged.
- 25 December 2026, audit 11, PR 4 (same owner sentence): the search opened from « Compléter ma liste » starts with the filières of the list and the
  close ones (same jobs on Onisep's sheets). « Où je me situe » is ordered by académie then distance, no longer by position among the admits (15 December).
- 25 December 2026, audit 11, PR 6 (same owner sentence): the class kit goes from one hour to 45 minutes plus 5 in option. The licence success of the
  bacs techno and pro is quoted beside a sécurité in licence; the goal « one solid safety » is unchanged (the question stays with the owner).
- 25 December 2026, audit 11, PR 7 (same owner sentence): a removed contact is written as a keyed digest, never in clear.
- **26 December 2026 (owner: « Plutôt que ne pas compter la visite, je trouve cela inutile. L'objectif est surtout d'être anonymise »)**: no box
  « Ne pas compter mes visites » (the choice of 20 December stands, DNT / GPC only). The privacy page says first that the count is anonymous.
- 25 December 2026, audit 11, PR 8 (same owner sentence): the new formations of the 2027 map are indexed (they were not since 24 December: no
  figure), the withdrawn ones no longer are; the indexable page quotes the 2026 figures (rule 6 of 18 December kept them out of it).
- 26 December 2026 (owner: « Assure toi que les nouvelles formations soient accessibles sur Google »): confirmed, for every new formation of the
  2027 map, in the sitemap and indexable.
- **26 December 2026 (owner: « Oui, ajoute ces règles dans CLAUDE.md après l'audit »)**, after asking whether several sessions can work on the
  site at once: yes, two at most before the freeze (CLAUDE.md, section 3). 41 of the last 60 PRs changed `app.js`, GitHub keeps one data
  build waiting and cancels the others, and every merge makes the open PRs take main in again.
- **26 December 2026 (owner: « Ok » to a short caution on the page of the 12 formations whose official 2025 rate is too low)**: the ministry's
  figure and the zone stay as they are; the page says that the rate seems too low (`taux_bas.py`, more than 10 points under the proposals made).
- **26 December 2026, audit 12 (owner: « Commencer le lot 1. Et prépare tout le reste en autonome [...] Consulte moi pour des recommandations
  clés et nécessaire »)**: seven independent reviewers (product, data, security, engineering, accessibility, growth, guidance) scored the
  site 74/100 on average. Lot 1 (five small PRs): the comparator's list bounded; no « Hors-profil » on an open licence of the student's
  sector; the « emploi stable » estimate withheld where it does not hold; « chiffre fragile » on a 2026 rate under 20 candidates; the count
  of vœux for BTS, BUT and CPGE once the official rule is confirmed. Each PR that changes what a student reads waits for the owner's yes.
- **26 December 2026, audit 12, lot 1**: a 2026 all-candidates rate read on fewer than 20 candidates says « N candidats seulement : chiffre
  fragile » wherever it is printed (511 formations). No « estimation » word added: the owner's exception of 24 December stands.
- **26 December 2026 (owner: « Accès très ouvert », then « filet bac général seulement »)**: a non-selective licence of the student's sector,
  with a published rate of 90 % or more for their profile, will read « Accès très ouvert » instead of « Hors-profil », « ambitieux » or « cible ».
  It counts as a safety net for the bac général only: of the licences at 90 % or more in 2025, 96,7 % were still at 70 % or more in 2026
  for the bac général, 87,5 % for the bac technologique, 83,7 % for the bac professionnel. Read on two specialties, it is a net only where
  the whole bac général is at 90 % or more too (added after the independent review: the figure above is measured on the whole bac).
- **26 December 2026 (owner: « Oui, prépare le test de charge pour début janvier », then « Oui » to correcting the zones of the search page)**:
  the test runs on one local server (`scripts/charge.py --paliers --pause`), never on Vercel without its written yes (its guide reserves load
  tests to Enterprise). The zones of every bac général profile are prepared at the build; no figure and no text changes.
- **26 December 2026 (owner: « Oui, prépare la PR sécurité solide pour techno et pro »)**: a techno or pro sécurité read on the whole route's
  published rate is solid when the fiche publishes 90 % or more at two campaigns running. Relaxes the decision of 16 December (own series line
  only). The owner was first shown 80 %; the measure on the « Autres » lines raised it to 90 % (`docs/methode-securite-solide.md`, 4 ter).
- **26 December 2026, audit 12, lot 1 (« emploi stable »)**: the estimate is withheld where the diploma's own exit figures are not published:
  State health and social diplomas, PASS, and the CPGE read without the schools that follow them (the 682 others keep theirs). The same range
  was printed on every one of them. The page says why there is no figure. This revisits the display examined with the owner in December.
- **26 December 2026 (announced with the solid techno / pro sécurités; owner: « n'attend pas après moi pour fusionner ou ouvrir les prochaines
  prs »)**: « Compléter ma liste » offers, on request, solid sécurités of filières that lead to the same jobs (Onisep), licences last for a bac
  techno or pro.
- **27 December 2026 (owner: « Oui écarte les formations qui n'ont fait aucune proposition en 2026 au type de bac de l'élève du plan B »)**:
  Plan B never offers a formation whose newest fiche says no candidate of the student's bac received a proposal. The search, the formation's page
  and Mes vœux still show it.
- **27 December 2026 (owner, on the stricter net of « Accès très ouvert »: « Oui je suis d'accord »)**: the condition is kept. A marker read on
  the rate of two specialties counts as a safety net only where the whole bac général is at 90 % or more too (Sciences de la vie at the
  institut Champollion: 95 % for the pair, 63 % for the whole bac, so no net).
- **27 December 2026 (owner: « Oui, prépare la PR de mise à jour des bibliothèques »)**: fastapi 0.168.3, starlette 1.11.2, uvicorn 0.58.0 and
  opentelemetry-api 1.46.2, the versions the weekly check of 21 December found safe; not the two FastAPI releases that came out since.
- **27 December 2026 (owner: « Oui, arrête les aperçus Vercel automatiques »)**, after asking how to spend less on Vercel builds (10.21 of
  14.97 dollars): a push or a data run on a work branch no longer sends a preview; only by hand. Reverses the automatic previews of
  8 December. Production is unchanged: a version is still checked on its own address before visitors see it.
- **27 December 2026 (owner: « Oui, retire le badge « Apprentissage » sur ces deux formations »)**: licences 42866 (« apprentissages à l'école
  primaire ») and 31728 (« apprentissage par problème ») lose the badge « Apprentissage », wrongly read from their name since the offer options
  were added. Applied when the data is built, so visible after the rebuild that follows the merge. The « Préparation à l'apprentissage » labels are unchanged.
- **27 December 2026 (owner: « Oui, prépare cette PR sur la fiabilité moyenne »)**: a « cible » or an « ambitieux » whose rate is under 5
  points from the threshold that holds it is « fiabilité moyenne » at best, with the reason said. Extends to these two categories what the 80 %
  rule does for a sécurité. Proposed with the measure (63 % and 48 % of such zones kept their category, 86 % and 91 % ten points away);
  the « Autres » line keeps its reliability (82 % against 80 % for a named pair).
- 27 December 2026 (owner, after the eight-function audit of that day, mean 73.1/100): « Oui, lance le sprint 1 et fusionne dès que c'est vert. Détaillé bien chaque sprint avant que je bascule la session sur opus 5.6. Mon souhait est de préparer en amont de manière clair les différents sprints et prs associé pour qu'en suite cela soit géré de manière autonome autant que faire se peut », then « Le découpage du code, les cartes plus courtes et l'allègement des tests doivent aussi entrer dans les sprints a prévoir maintenant je te laisse choisir a quel moment ». The plan is `suptracker/docs/sprints_janvier_2027.md` (ten sprints, one PR at a time, its last section holds the operating rules). Chosen order for the three additions: lighter tests in sprint 3 (every later PR waits less), shorter result cards in sprint 5 before the freeze (owner sees before/after screenshots first), the split of `app.js` and `api.py` after 11 March (no gain for a student in January, 176 of 223 red teams read `app.js`). Merge on green is given for sprint 1 only; the owner is asked for the others. Later the same day the owner wrote « C'est parti je te lisse travailler en autonomie »: read as the go for the whole plan, one PR after the other, each merged when its full suite is green with no open remark. Still asked first: PR 5.3 and PR 9.1 (before/after screenshots), PR 7.2 (legal and trust texts) and every line of the plan's « Vos décisions ».
- 27 December 2026 (sprint 1, PR 1.1; owner's « Oui, lance le sprint 1 et fusionne dès que c'est vert »): with no figure published for the profile (bac général, no line for the pair, no total for the bac), the big figure is the newest campaign's all-candidates rate with its year (« Taux d'accès 2026 »), the ministry's rate beside it with its year, on the formation page and in every list. This applies the owner's 24 December « mets le taux 2026 en grand » to the one profile it had missed. Guarded by `scripts/redteam_taux_tous.py`.
- **27 December 2026 (owner, after « Je vérifie d'abord »: supplied Parcoursup's page « Formuler ses vœux », campaign 2027)**: a BTS, BUT, DN MADE,
  DCG, prépa, diploma of social work or DNA asked in several establishments counts as ONE vœu and as many sous-vœux, 10 per vœu and 20 in
  all. The Licences Portail Santé of Île-de-France are one vœu; a paramedical filière takes 5 vœux at
  most. Reverses the 25 November reading (« the same BTS in several lycées is counted one by one »). The official text is in
  `suptracker/data/regles/sous_voeux_2027.txt`; to read again at each campaign.
- 27 December 2026 (sprint 1, PR 1.2; same go-ahead, then the owner's « C'est parti je te lisse travailler en autonomie »): a formation new on the 2027 map quotes its fiche's fees (« Combien ça coûte ») and carries the fee badge by the rule already in force (`vie.signal`, 1,000 € a year outside « privé payant »); 303 of 1,708 were silent, four Licences Portail Santé included. A fee the line gives only for students from outside the EU is not one (two public formations at 178 €). No rent nor total for them until the ministry publishes them. Guarded by `scripts/redteam_frais_nouvelles.py`.
- **27 December 2026 (owner: « oui, prépare les trois corrections »), 1 of 3, PASS et L.AS vers la LPS**: « Où je me situe », the lists and the page of a
  retired PASS or L.AS give the owner's sentence of 22 December and the link to the Licences Portail Santé, in place of a button that
  opened an empty list. The past figures stay.
- **27 December 2026 (owner: « oui, prépare les trois corrections »), 2 of 3, rates above 100 %**: in 2023 and 2024 the ministry publishes, for some
  formations, more proposals than candidates for a bac. Same day: « Oui retire aussi cette estimation pour ces années-là si cela est
  incompréhensible », then « garde en tête si cela est proche de 100% de le redresser et se caler a 100% comme dans la formation 8590 ». So: up to a
  tenth more reads 100 %, and the page says so; beyond, neither rate nor estimated access, with the reason. The tenth is Claude's, told to the owner. The same rule
  removes the « 366,7 % » of three ended formations outside terminale.
- 27 December 2026 (sprint 1, PR 1.3; same go-ahead): the last rank called is never told as proposals; the two 2026 publications of the whole bac are folded and explained once « Pour votre profil » is answered by a 2026 figure (they stay open when they are the only 2026 answer, also beside a 2025 figure); a shared exam (seven Sciences Po, eight sites, the only one that publishes a single list) divides its candidates by the places of the whole exam, and the observatoire says that the other shared exams are counted in each school; « publié » and « estimation » never name one figure: with an average, « Où je me situe » keeps « (estimation) » and the shared list says « calculé » (open question for the owner: the card, L'essentiel and « Mes vœux » keep « publié » on that computed range, the wording chosen on 18 December 2026). Guarded by `scripts/redteam_phrases.py`.
- **27 December 2026 (owner: « oui, prépare les trois corrections »), 3 of 3, the class tab**: a tab opened by `#/classe` stays in the shared mode until it
  is closed, even when another tab says « C'est mon ordinateur ». The button of 24 December stays. Extended by Claude after
  the review to the tabs opened during the class session (a student's second tab had the same defect), told to the owner. The box ticked
  at home marks no tab.
- 27 December 2026 (sprint 2, PR 2.1; plan approved by the owner): « Retour » redraws the page of the address (`popstate`), and a profile
  created from a formation page leads back to it. The formation is kept in the tab's memory only, not in `sessionStorage` as the plan
  said: nothing to erase on a shared computer.
- 27 December 2026 (sprint 2, PR 2.2; plan approved by the owner): « Marseille » is a place of the search (the middle of its formations),
  and a typed job name leads to its page above the results, only when the words ARE its name. The « BUT informatique » near Rennes case
  waits for after 11 March (more than a small fix).
- 27 December 2026 (owner, on the ten questions of audit 13): (1) « fiabilité forte » SHOWS the stability measured by filière, even though
  it changes the rule « no stability figure » (to build); (2) a list with « aucune sécurité » is offered the most reachable formations, and
  when none is a sécurité, the suitable ones closest to the student in zone cible (to build); (3) « Hors profil » on low-reliability
  figures accepted as it is; (4) the « Emploi stable » tile of a licence says it counts only those who stop studying (to build); (5) Robustesse
  2035: analyse what is missing for a high-quality, understandable indicator, then propose; (6) shorter search cards, checked on
  iPhone, Pixel and Redmi Note screens (screenshots first); (7) a midday data rebuild during the peak accepted; (8) contacts in the
  downloadable databases accepted; (9) the 26 December decision on the audience count stands. The report's « Autres » line: unchanged.
- 27 December 2026 (sprint 3, PR 3.1; plan approved by the owner, « l'allègement des tests »): a pull request leaves out the heavy test files
  that reach no file it changed; main runs every file every night instead of once a week, and a red or cancelled night opens an issue.
  Reverses the weekly run of 27 November. No test is removed. The first version chose by function name and missed real readers (the map's and the
  open days' mutation tests, Robustesse): the rule is now by file, and any data change runs everything. The gain on a pull request is
  therefore almost nothing: on the last twelve merged, one would have saved 10 minutes of 728 and the others none, not the third first
  hoped for. What the change brings is the nightly full run.
- **28 December 2026 (owner: « Oui, corrige les deux consignes et fusionne dès que c'est vert »)**: the class kit sends to the class link (`#/classe`) instead of the
  box, and names « Fin de séance : tout effacer maintenant » instead of « Tout effacer de ce navigateur ».
- 27 December 2026 (« ajoute la même précision entre but et licence »): « Emploi stable » of a BUT says, like a licence's, that it counts only
  those who stop studying (InserSup: about one BUT graduate in three; 820 formations). No figure changes.
- **28 December 2026 (owner, shown the exact sentences: « Oui, fusionne la PR des deux textes dès qu'elle est verte »)**: (1) the pages Google reads say the report's rate counts
  « tous les candidats », not « tous les candidats de terminale »; (2) the BTS share of « Aller au bout » says whom it counts (school status,
  no apprenticeship, no agricultural or maritime BTS, no private school « hors contrat ») and links the ministry's note.
- **28 December 2026 (owner: « Essaie d'être le plus autonome possible tout en me posant si besoin les questions clés pouvant impacter en profondeur
  l'app »)**: Claude goes ahead alone and keeps its questions for the choices that could change the app in depth.
- 28 December 2026 (decision 2 of 27 December, built): in « Compléter ma liste », a filière with no solid sécurité near the student shows up to three
  of the most reachable formations of that filière near them (sécurité on thin figures, « Accès très ouvert », cible, by rate), never called a
  sécurité. A formation whose out-of-sector cap applies to the student comes after all the others (Claude's choice, told to the owner).
- **28 December 2026 (owner, shown the exact sentences: « oui, publie les deux textes dès que c'est vert »)**: (1) the privacy page prints the date of its own
  last text (one date a page); (2) « Que veulent dire les zones ? » says that the reliability tells whether our figures are enough to read the
  zone, that it is not a chance of admission, and that an ambitieux with a « forte » reliability is clearly ambitieux.
- 28 December 2026 (owner: « Stabilité mesuré : oui cela me convient », after the screenshots): the zone's explanation shows how often comparable rates held from 2025 to 2026, and a « vœu de sécurité » whose comparable rates held fewer than 70 times in 100 reads « fiabilité : moyenne », never « forte », and no longer counts as a solid sécurité (`journey.ZONE_RULES["tenue_min"]`, `tenue.basse`, the rounded share a student reads). Measured on five profiles: 0 to 9 % of the solid sécurités change, none for the bac pro one. Extends the decision of 27 December (« fiabilité moyenne », PR 357). Guarded by `scripts/redteam_tenue.py` (TN8).
- **28 December 2026 (owner, told that 475 of the 832 hiring figures of the job pages were another profession's: « oui, corrige les fiches métier puis
  construis le tableau avec 2019 comme année de comparaison sur tout le site »)**: a job page shows the youth CDI hires of the job's own Insee
  profession (reviewed table), named, compared with 2019 instead of November 2022 (kept in the detail). No sure profession: no figure.
  Reverses the choice of 28 November (main profession of the ROME sheet). Claude's own choices: words instead of an exact percentage, twelve
  months instead of the last one, no figure for public researchers and the technicians of shows and films. Against 2019 the page gives a range,
  because the source's smoothing puts the Covid fall in the end of that year (first 6, 9 or 12 months; the first 3 are too low on every series the
  raw counts can check); no figure when 2019 moves by more than 20 points (waiters, cooks, hotel staff). No figure for the podiatrist, the speech
  therapist and the orthoptist, mostly on their own account and under other jobs' figure. From a quarter of the Dares family on, the page says
  who is not counted (own account, public employers), with the Dares share. Civil servants and soldiers read « concours » or
  « employeurs non comptés », no longer « no sure figure ». The check of the method page keeps November 2022 and says so.
- 28 December 2026 (owner, shown the exact sentence: « Oui ajoute cette phrase sur les fiches métiers »): beside a fall of 15 % or more since the end
  of 2022, a job page says « Ces embauches ont baissé dans la plupart des professions depuis fin 2022. » The script counts it at each new
  delivery; the page stops saying it if it is no longer true.
- 27 December 2026 (decision 6, on captures; « Les cartes de recherche plus courtes me conviennent »): the search card shows its essentials and
  folds the rest under « Détail », on every screen. Reverses, for the card only, option A of 13 December on two points: the all-candidates rate and
  the source's full words are no longer inside the bubbles. A height budget is checked on four phones (`redteam_cartes_courtes.py`).
- **28 December 2026 (owner, on three proposals for a jobs and studies table: same message, « puis construis le tableau »)**: the page « Quels métiers après
  chaque parcours ? » (`#/metiers-apres`), the first proposal. Claude's own choices: alphabetical order, never by hires; no salary nor
  admission figure on it; jobs open without studies after the bac shown apart. The second proposal (« Mes vœux et les métiers au bout ») can follow.
- 29 December 2026 (« Oui tu peux ajouter cette phrase pour les élèves qui ont déjà une sécurité solide »): « Mes vœux » says « Votre liste a une
  sécurité solide. Il vous reste 4 vœux : une formation qui vous attire vraiment, même ambitieuse, ne retire rien aux autres. », with the real number
  left. Not said to a list mostly ambitious, nor when the last vœu left should be a second sécurité, nor after the official last day.
- 29 December 2026 (owner: « Oui fait les quatre améliorations, une PR chacune, et fusionne les dès que c'est vert »), improvement 1: on a phone, the two
  lists of « Où je me situe » open on five rows and grow in three steps (filières 5, 15, all; formations 5, 20, 80 or all). A computer keeps 15 and
  20. The order of 25 December stays (académie, then distance, never chances); the first five are never called the best.
- 29 December 2026 (owner: « Oui fait les quatre améliorations, une PR chacune, et fusionne les dès que c'est vert »), improvement 2: on a phone, « Voir la
  carte » under the count of the search page and « Revenir à la liste » above the map. The list stays before the map (16 November 2026), no switch, the
  count's sentence unchanged. Claude's own choice: on a phone the map's legend goes under the map, so that the map is seen whole. The link
  « Voir ces formations sur la carte → » of « Où je me situe » now lands on the map on a phone (it landed at the top of the page, the list before the map). `redteam_vers_carte.py`.
- 28 December 2026 (owner, on the recommendations of audit 14: « On est d'accord avec deux des trois recommandations : fiabilité et pistes sauf les adresses personnelles »): (1) a « cible » or an « ambitieux » is never « fiabilité : forte » when the rate published for the student's bac was in another band (under 30 %, 30 to 70 %, from 70 %) the campaign before; no zone moves (`journey.saut`, red team `redteam_saut.py`). (2) The privacy page names the « pistes » a student keeps in the browser (with the pistes PR). (3) Refused: the public email addresses of the formations' contacts stay in the public files as the source prints them; do not propose it again.
- **29 December 2026 (owner: « Oui fait les quatre améliorations, une PR chacune, et fusionne les dès que c'est vert »)**: the site says how
  wrong its own estimate can be, in the fold « Estimation pour votre profil » of the formation page only, for a bac techno or pro. The owner
  approved the idea on two example figures (one time in ten from 20 candidates of the bac, one in five below) and was told that the true ones
  would be written if the measure differed. It does: those figures mixed the estimates of 100 %, nearly always right, with the others. The
  page says, beyond 13 points: one time in three under 20 candidates, one in four from 20 to 49, one in ten from 50, nothing for an estimate
  of 100 % (measured on 2025, `redteam_estimation.py` ES10). The rejection of 24 December stands: no margin beside a figure, none on an
  official one.
- **29 December 2026 (owner, the help bubbles, fourth of the improvements approved together: « Oui fait les quatre améliorations, une PR
  chacune, et fusionne les dès que c'est vert »)**: a help bubble says 40
  words at most (`glossary.BULLES`); the method itself is not shortened and is read whole on the glossary page, `#/glossaire/methode-<key>`, by the link of the panel that the
  « i » opens. Changes PR 372 on one point: on a computer too, a click on the « i » of a method opens this panel (the mouse still shows the bubble).
  After an independent review (82/100), Claude's own choices: the « i » of the 2025 change and of the L.AS come under 40 words too, the one of the fees « selon le financement » keeps the owner's text (the
  measured figures stay whole on the glossary page); a bac pro reads their own sentence on the zones; back from the method finds the same tab and the same « i ».
  After a second one (91/100): the note on the ranks of the last candidate called has its own « i », both zone sentences name « accès très ouvert », and back puts the
  keyboard on the « i » too.
- 27 December 2026 (Robustesse 2035 of the formations; the owner asked for this version after an expert panel read the first proposal; prepared, the owner's yes is pending): a formation says one of two clear messages, « Signaux plutôt favorables pour ses métiers » or « Métiers à regarder de près », or an explained silence. It REVERSES, for formations only, « Robustesse keeps its FIVE levels » (decision 6 above); the job pages keep theirs, headed « Sa place parmi les métiers ». Why: about 4 formations in 10 changed level when the weights moved (« variety of jobs » caused most of it), where our own rule asks for 1 in 10. The rule is pre-registration 62, written after seeing the data, so only new figures can confirm it. Four points taken with the panel's recommended answer, for the owner to confirm: the amended rule (4.5 % favourable, 11.8 % « à regarder »); the OECD measure as a line, not a veto; the search filter removed (its own commit, revertible alone); a merge before 18 January if the owner agrees. Also gone from the formation screens: the gauge, the line on the search cards, the ranks in the filière and among all formations. Not done, needs people: reading the 23 job lists by hand, a test with pupils and teachers. 28 December 2026, after two independent reviews and before anything was published: pre-registration 63 corrects four points without touching the rule (the published stability measured on 500 re-runs with its margin, the count of test A, the 0.40 cut, the honest journal of v62), and the card gives its own sentence to a diploma that leads to one job. Left to the owner, by a later amendment: whether the one-profession health diplomas linked by family (ergothérapeute, orthophoniste, about 180 formations), silent today, should be judged like orthoprothésiste. Guarded by `scripts/redteam_robustesse_messages.py`.
- 28 December 2026 (owner: « Robustesse 2035: oui publié la mais assure toi tjs la validation de la rd team elite économétrie spécialité éducation et monde du travail »): the version of 27 December (messages, pre-registrations 62 and 63, no filter in the search, the OECD as a line) is approved for publication, on condition that an expert jury validates it. Jury: an econometrician, an expert in education, one in labour markets, one reader for pupils and families, then two contradictors. First vote, unanimous: publish after corrections, of words only; the rule, the calculation and the 2,160 clear messages were re-derived without a difference. The corrections are listed in the README section and locked by `scripts/redteam_robustesse_messages.py`. Second reading on the corrected pages, 28 December 2026: the four experts vote « publier », no blocking nor important point left; their minor points of wording were applied.
- **« Oui, si » is explained by SupCompass itself (owner, 29 December 2026: « Texte validé »)**: a box at the end of « Les réponses des formations, et ce que vous
  pouvez faire » on « Après le 1er juin », marked « Explication de SupCompass », a glossary entry « Réponse « oui, si » », and « Proposition d'admission » corrected (« Vous
  pouvez l'accepter ou y renoncer »). Changes one point of 28 November 2026 (PR 19): the meaning of the answers was only quoted; no official page read here
  explains this one. The words are the owner's: none changes without him. The same day the owner said yes to one corrected sentence (« vos cours peuvent aussi
  avoir lieu sur un autre campus »: the university assigns, the student does not choose) and to publishing without waiting for the new name
  « Oui, avec aménagement », seen only in a search engine: the official 2027 calendar writes « Oui-si », and Parcoursup refuses our reader. If an official text confirms the
  new name, it goes on the line `glossary.OUI_SI` (the box's title and both entries follow), in the two sentences
  of `app.js` that name the answer, and in the red team (`NOM` of `redteam_ouisi.py`). The glossary's search keeps « oui, si » as a synonym, never displayed.
- 28 December 2026 (owner, on audit 14's three recommendations: « On est d'accord avec deux des trois recommandations : fiabilité et pistes sauf les
  adresses personnelles »): the ideas kept in « Je ne sais pas quoi faire » (up to ten diplomas, in this browser) are named on the privacy page, which says
  they are never sent to the site and that the transfer link carries them. The establishments' addresses stay in the public files as they are.
- 29 December 2026 (owner, on the trust texts sent for approval: « valide les texte 1 a 5 »): word for word, the About page says who pays for the site and
  what would happen if it stopped (announced in advance on the home page); the privacy page opens with three lines, says the contact counter is kept under a
  pseudonym drawn from the IP address (it said « anonyme »), and names the right to restriction; the home says « Gratuit, indépendant, sans compte. » under its
  button. Two touches accepted the same day (« Oui j'accepte ces deux retouches des textes »): the summary names the académie, sent too when the student gave
  it; the line after the button no longer repeats « sans compte ». Not answered, so unchanged: the article of the LCEN quoted in the legal notice, a phone number for the host.
- 30 December 2026 (owner, on four sentences a review had found inexact: « J'accepte les quatre corrections de phrases de la PR « confiance » »): the About page
  says to print the list before the site stops, because it will no longer show afterwards; the privacy page's opening lines say the searched words are received,
  counted and kept 62 days at most; the storage provider also keeps, two days, the counter that limits abuse; to find a message again, give its day, a few of its
  words and the e-mail address if one was left (the page said no message was linked to an identity, false when an address is left).
- **The code split, the shorter formation page and the background work no longer wait for 11 March (owner, 29 December 2026)**: « N'attend pas le le 11 mars
  pour le découpage du code, fiche formation plus courte et travaux de fond », then « Aucune date fixée comme date limite du découpage du code, le plus tôt
  sera le mieux ». Reverses the calendar of sprints 8, 9 and 10 in `suptracker/docs/sprints_janvier_2027.md`. Unchanged: the shorter formation page
  still needs the owner's yes on screenshots before its merge. These words do not name the freeze (18 January - 11 March 2027): its rule stands until the
  owner says otherwise.
- 30 December 2026, later (owner: « remplace « publié » par « calculé » sur ces fourchettes »): the wide range of the admits, read inside the student's mention
  over several campaigns, says « calculé » on the card, in L'essentiel, in « Mes vœux » and in « Pourquoi cette zone ? », as the shared list already did. The
  counts of one campaign keep « chiffres publiés ».
- Sprint 8.2, Claude's own choices under that decision (30 December 2026): `static/app.js` stays committed and served as it is, and `front/` holds the same
  text by domain (`scripts/decoupe.py`); no minified script (the « script plus petit » of the plan is not delivered). PR 8.1 (one reader for the checks) is postponed.
- Incident of 30 December 2026 (Claude's own fix, under the owner's go-ahead of 23 December): the ministry's export of the map was cut at 40,000 rows and the
  data of 15:30 UTC went online without the 2027 map. Every export is now asked whole and counted, and the publication gate wants the newest map.

- 30 December 2026, PR 8.3: `api.py` is cut into ten parts by moving its code, as the decision of 29 December above allows. No address, answer or word
  changes (README, « The server in parts »).
- **SC-07, a range per mention (owner, 30 December 2026)**: asked « J'adopte les fourchettes calculées pour chaque mention, avant l'arrivée des données 2026 ? », the owner
  typed « oui, adopte les fourchettes par mention ». The message before the question said: announced right 8 times in 10, the range really held about 6 times in 10 for
  a student without a mention in 2025; with a width per mention, about 7.5 in 10 without a mention and 9 in 10 with « très bien »; the price is clearly wider ranges without a
  mention and with « assez bien »; when a range would be too wide, a sentence says so instead; no range shows today, only the method text changes. What it does: the « Repère » range of
  the share of admits (« Où je me situe », bac général without an average) takes the errors of the student's own mention, and the page prints the coverage measured for that
  mention. Measured: one width for every mention, announced at 80 %, held 58.5 % (sans mention), 62.8 % (assez bien), 86.0 % (bien) and 98.5 % (très bien) of the 2025 values.
  Per mention: 73.9 / 75.2 / 76.9 / 84.4 %; as served 74.4 / 75.7 / 77.8 / 89.9 %. Average width in 2025: sans mention 20.5 to 30.9 points, assez bien 20.1 to 26.8,
  bien 14.9 to 13.2, très bien 10.8 to 8.3; 16.6 to 19.8 over all, the ranges withheld included. Over the ranges really shown: 25.6 / 26.3 / 12.6 / 7.6 points.
  2025 had been read before this choice: the method text's « testée sur 2025 sans l'avoir vue » is exact for the widths, not for the choice of one width per mention.
  Claude's own choices under that yes, not put to the owner one by one: a range is at least one admit wide (« La fourchette de la part d'admis représente toujours au moins un admis. »); the threshold of half the scale for « trop peu d'élèves ou d'années
  publiées pour une fourchette utile » (14.6 % of the formations sans mention); over a quarter, « fourchette large, car peu d'élèves ou peu d'années publiées » (over half of the
  ranges sans mention or assez bien); « part des admis avec votre mention ou moins » (« part des admis sans mention » for a student without one) in place of
  « votre mention ou moins »; the sentences added to the method text. Never an access rate by mention (candidates by mention are not published). No range shows before
  `config.YEARS` gains 2026; it must be merged and the data rebuilt before that switch, freeze or not.

- **30 December 2026, a shorter formation page (sprint 9.1): approved on the before/after screenshots (owner: « oui, publie la fiche formation plus
  courte », answering « Je publie la fiche formation plus courte telle que sur les captures ? »).** On every screen « Y entrer » opens on « Portes ouvertes,
  coût, dossier », then Plan B, and folds the other cards under their own titles. It changes two earlier decisions of the owner. (1) 4 December 2026,
  « two plans B shown first »: on a phone they are now all behind « Voir les N plans B », except for an « ambitieux » or a « hors-profil », which keeps
  the first one in view. (2) 6 December 2026 (sprint A4), « each tab opens on its answer »: « Y entrer » loses this paragraph when L'essentiel, just
  above, already gives the profile's figure; the other tabs keep theirs. Two more points shown with the screenshots and approved with them: without a
  profile the detail of the rates is folded, but the published rates of the three bacs stay in sight, in the title of « Tous les taux d'accès »; a fee
  the site does not know is said (« Frais de la formation : non connus ici, à demander à l'établissement. »). Kept: outside terminale the student's own
  estimate opens the tab (26 November 2026). An independent review scored the first version 78/100, a second one the corrected version 88/100, before
  its last corrections; their points are locked by `redteam_fiche_courte.py`.

- 2026-12-30 (sprint 10), the comparator with a formation no longer published. The owner accepted the sentences with one change, word for word: « définir
  plutot le titre raccourci de celle ci que le no de la formation ». The page says « Une formation de votre comparateur ([titre]) n'est plus publiée :
  elle n'est pas dans ce tableau. », button « La retirer du comparateur », in the plural when there are several; when none is published any more, « Les
  formations de votre comparateur ne sont plus publiées : il n'y a rien à afficher. » The title is the one of the search cards, establishment
  included; it is kept in the browser with the list. A list made before this change and not opened since has no title: its number is said.
- 30 December 2026, a stored profile with neither mention nor average is no profile (it was read « assez bien »): the rule « an impossible stored
  profile is no profile » applied, no new sentence.
- 2026-12-30 (sprint 10), three pending decisions closed. The owner, word for word: « Oui j'accepte les trois recommandations (1, 2 et 3) et leurs textes ».
  (1) A licence stays a solid sécurité (« solide » describes the entry, not success); for a bac pro or techno whose solid sécurités are all licences, a
  sentence with the ministry's rate says so right after their count, in « Mes vœux » and on the one-page list, instead of the earlier warning. (2) After
  « Enregistrer mon profil », « Et maintenant ? » offers three buttons (two outside terminale), never « Mes vœux ». (3) The card « Après la formation »
  says that the Céreq's surveys also count jobs abroad, one reason for our correction downwards. The texts of the éducateur spécialisé and of the
  ascensoriste, the fourth pending item, had been settled by the messages v62. The sentence of (1) is the third one of `app.js` to name « oui, si »: a new name goes
  there too.

- **31 December 2026, sprint 12.3: the caveat beside every rate a search engine reads.** The owner typed « oui, lance le sprint 12 » on
  30 December 2026, after the plan that describes this correction. The indexable pages of 710 new formations of the 2027 map printed a 2026
  access rate without the site's own sentence « Des résultats des campagnes passées, pas des chances d'admission. »; it now stands under the
  rate, as on the other pages (`redteam_google11.py` GO10 locks it for every page type). No figure changes and no earlier decision is
  changed. The sentence is the site's existing one; the owner then typed « Lance le plan complet en
  autonomie comme précédemment » (30 December 2026), and reads the words of each correction when it is published.

- **31 December 2026, sprint 12.4: the page of a formation back after a year without ministry figures leads with its 2026 rate.** The owner
  typed « oui, lance le sprint 12 » on 30 December 2026, after the plan that describes this correction. The search card and « Mes vœux »
  printed the 2026 rate of 30203, 36155, 43425 and 45607 while their page, its title and its description printed 2024 alone. Two others were
  found by query, 8633 and 13416 (« Mes vœux » and page; they are not on the 2027 map). It extends the owner's rule of 18 December 2026
  (rule 6 of `donnees.md`: the next campaign's figures « on SIES's latest campaign page only »): such a formation has no such page, so its
  own newest record's page shows them; an older page of any formation still shows none. The rule of 24 December (the 2026 rate as the large
  figure) then applies as it is. Claude's own choices, not put to the owner one by one: the official 2024 rate and the 2026 one are not
  calculated alike, so nothing compares them and one sentence says so; the description a search engine quotes says « chiffre fragile »
  under 20 candidates, on every formation page, and « ancien calcul » beside a 2024 rate that follows a 2026 one. On these pages the estimate
  for a bac techno or pro (owner, 18 December 2026: folded under the official rate) says in sight that it is made on 2024, under the former
  calculation, and carries no margin (29 December 2026: the margins were measured within one campaign). The owner then typed « Lance le plan complet
  en autonomie comme précédemment » (30 December 2026), and reads the words of each correction when it is published. An independent review
  scored the first version 84/100 and the corrected one 92/100 (`redteam_revenues.py`).

- **31 December 2026, whose salary a job page shows (sprint 12, correction 12.7).** The owner typed « oui, lance le sprint 12 » on 30 December 2026
  after the plan that describes this correction, then « Lance le plan complet en autonomie comme précédemment »; the words and the list of
  the jobs concerned are given to the owner when it is published. It changes two earlier decisions. (1) PR S2 (1 December 2026), « the range over the professions of the job's
  families » on every job reached: 116 jobs lose that headline, because every profession the official tables reach is another job (greffier,
  notaire and commissaire de justice read the « Avocats », avocat read the « Juristes », gendarme read the police, the firemen and the prison
  staff). (2) PR T8 (3 December 2026), the « Salaire » tile « moyennes par profession »: it now names the profession, or says how many. Measured on
  the 1,124 jobs: 116 withheld, 161 named, 744 with several professions, 7 already right, 96 without a figure. Kept: every published figure, unchanged,
  and the splits of PR S4: no new one was added. For some of the 116, Insee does publish the right profession under a code that only
  a new split, confirmed by the owner, would reach (train drivers, welders, dancers): that is a later choice, and it needs a data build.
  An independent review scored the first version, with 82 jobs, 84/100: five more jobs broke its own rule (secrétaire administratif, facteur,
  soigneur d'animaux, cordiste, responsable des espaces verts). Every kept page was read again with the same rule: 31 jobs added, and the red
  team now holds the table line by line. A second one scored 88/100 and found three more: directeur d'agences de voyages (heads of companies),
  secrétaire de mairie and conseiller en développement rural (managers of the civil service, for jobs entered at bac and bac + 2). The jobs kept
  despite a doubt are listed for the owner. The last review: 92/100.

- **31 December 2026, no « emploi stable » after a veterinary school or a preparatory year (sprint 12, correction 12.7).** The owner typed « oui, lance le
  sprint 12 » on 30 December 2026 after the plan that describes this correction. No new sentence is written: two that the site
  already shows now appear on 134 more pages. It extends the correction of 26 December 2026 (audit 12, IFSI, social
  schools, PASS, CPGE) and changes no earlier decision. The plan asked for the PASS sentence everywhere; the 6 veterinary schools
  get the health schools' one instead, because « on continue presque toujours ses études » would be false for a school that leads to its job. The
  128 preparatory years get the PASS sentence. The ladder and its digests (v48, v49) are untouched.
- **The sources page (sprint 10).** Owner, 31 December 2026: « Oui j'accepte les textes des pages « Sources des données » et « par académie » ». « Qualité des
  données » ends with the 53 public sources in seven folded groups: who publishes each, what the site uses it for, its period, its licence and the day the
  site read it (« Lu le »), which is not its date of publication; when that day is not known, the page says so. The list replaces the glossary's table
  of 85 rows, where 33 files already read were still marked « prévue » (`sources.py`, `redteam_sources.py`).
- **One page per académie (sprint 10).** The same words of the owner (31 December 2026) accept the texts of the 31 pages `/academie/<nom>` and of `/academies`: what the
  2027 map holds near a student, by type of diploma, then in alphabetical order, public, under contract or fee-charging. No access rate and no ranking.
  « Nouvelles sur la carte 2027 » holds only what the map lists first; 100 licences with a new number stand apart under « Licences réorganisées ».

- **31 December 2026, « Où je me situe » says which formation each row is (sprint 12.1).** The owner typed « oui, lance le sprint 12 » on 30 December 2026,
  after the plan that describes this correction, then « Lance le plan complet en autonomie comme précédemment » (30 December 2026), and reads the exact
  words on the page when they are published. Each row, each point of the chart and
  each button takes the title, the mention and the parcours of the search card, and the card's « Privé hors contrat (payant) »; the Parcoursup number shows only
  where the ministry gives two offers of one school the same words. « peu de bacheliers généraux parmi les admis » shows for a bac général only. It reverses no
  decision: the order (own académie, distance, name; audit 11), the zones and the formations shown stay. It changes one line of audit 12, lot 2: `filiere`
  leaves this answer, `formation` and, when printed, `mention`, `precision` and `statut` enter it.

- **31 December 2026, two false sentences corrected (sprint 12.2).** The owner typed « oui, lance le sprint 12 » on 30 December 2026, after the plan that
  describes this correction, then « Lance le plan complet en autonomie comme précédemment » (30 December 2026), and reads the exact words when they are
  published. (1) « Admis issus de terminale » becomes « Admis venant du même
  établissement »: the ministry's field counts the admits of the same school (BTS and CPGE only), and equals its published share on every row; the quality page and the method of
  « Nouveau bachelier » (glossary) say it too, where they read « venant de terminale ». (2) The
  profile and « Où je me situe » no longer tell boursiers that the minimum rates « ne sont pas publiés formation par formation »: « Le taux minimum de
  boursiers, quand la fiche Parcoursup en publie un, est sur la page de la formation, dans « Places réservées ». » No decision is reversed: still no
  adjustment for boursiers, and no figure changes. Not done, to decide apart: a mark on that line when « boursier » is ticked, the rate in « Mes vœux ».

- **Arrows and the accessibility statement (sprint 10).** Owner, 31 December 2026: « Oui, j'accepte les flèches et les phrases de la page Accessibilité ». 13 links that open
  a new tab without saying so (12 on « Réorientation », « carte » on a formation page) end with « ↗ ». The Onisep links of « Les métiers visés » keep none:
  « Ok, laisse les liens Onisep sans flèche » (the list can hold more than 20 jobs; a screen reader is told). The statement names WCAG 2.2, the version
  axe-core is now asked, and says that tables announce their headers. It still says « non conforme »: no RGAA audit has been made.

- **31 December 2026, a job page never opens on one private figure alone when public ones exist (follow-up of the correction 12.7).** The owner typed
  « Lance le plan complet en autonomie comme précédemment » on 30 December 2026. Measured on the 1,124 jobs: 22 kept pages with several professions
  opened on a single private figure, sometimes another job's (conseiller principal d'éducation: « 1 845 € », the « Surveillants », while the CPE's own
  3,146 € of the public sector stood in the table below; the teachers opened on the « Maîtres auxiliaires »). 21 of them now open on both sectors, each
  with its profession and its year, first the profession closest to the job among those the official tables link to it; the tile gives the same figures
  in the same order. Which one is the closest was read by hand, job by job (`data/metiers/salaires_premieres.csv`, 19 jobs with one, 2 without). The
  22nd, directeur de bibliothèque-médiathèque, loses its headline under the rule of the correction 12.7 (116 jobs become 117): it reaches the
  « Sous-bibliothécaires » (425A), one level below, and private managers (372F), while Insee counts category A librarians and curators apart (351A, 3,432 €
  in the public sector, 2024), a profession the tables do not link to it. Linking it is a later choice for the owner. This completes PR S2 (1 December
  2026) and PR T8 (3 December 2026) for these 22 pages, and changes no published figure. « Selon la profession » is no longer said over a single figure.
  Not changed: the order of the table (private headcount, PR S2), and the 129 pages with several private figures, whose tab opens on the private range
  alone: a later choice for the owner. The small tables a page reads are now read next to the package, not in `SUPTRACKER_DATA`, and copied in the
  Docker image.
- **Off the 2027 map, « à vérifier » (after sprint 10).** Owner, 31 December 2026: « Oui, ajoute le bloc « Absentes de la carte 2027 » avec une alerte "a vérifier". En effet ayant
  fait une vérification directement sur le site internet du lycée Déodat de Séverac et les ptsi et pcsi sont bien listées comme classe prepa ». The académie pages
  gain that fold. The text first proposed said « sans doute fermées »; after the owner's check it says that they may have closed, changed name or been
  reorganised, and that a school may still announce them. It holds what left the map between 2026 and 2027 (15 in Toulouse, where the proposal counted 63 with
  those already gone in 2026 and the reorganised licences).
- **« À vérifier » replaces « sans doute fermée ou renommée » everywhere.** Owner, 31 December 2026: « Oui, remplace partout par le texte « à vérifier » ». This reverses the
  words of 22 December on the formation page, its badge, « Mes vœux », « Avant de confirmer », the shared and printed lists, the comparator and the page a search engine reads.
  One text: « Absente de la carte des formations Parcoursup 2027 : à vérifier. Elle a pu fermer, changer de nom ou être réorganisée. Demandez à l'établissement si elle est
  toujours proposée. » The rest stands: out of the lists, no zone, no add button. Red team `redteam_carte_suivie.py` CV5 holds the wording in its five places.
- **Health studies in the académies without an LPS.** Owner, 31 December 2026: « Oui ajoute le texte sur les études de santé aux pages de Rennes, Strasbourg, Guadeloupe et
  Mayotte ». Their 94 PASS and L.AS of 2025 are off the 2027 map and no Licence Portail Santé stands there; the page said nothing of it. The text says « où l'académie n'a pas non plus
  de Licence Portail Santé (LPS) » where the proposal wrote « aucune […] n'y figure », which could be read of the whole map.
- **Two touch-ups of the health texts.** Owner, 31 December 2026: « Oui, applique les deux retouches aux textes santé ». (1) In the four académies without an LPS the notice is titled
  « Médecine, pharmacie, dentaire, sage-femme : à vérifier » and ends « comment entrer dans ces études »: « Études de santé » also named the nursing schools, which are on the map.
  (2) The page of a former PASS or L.AS says it is off the map, that the LPS replaces it, and « Demandez à votre université comment entrer dans ces études. »; no « à vérifier » nor
  « toujours proposée » there, since the reason is known. Every other formation keeps « à vérifier ».
- **Library updates of the weekly check, second time.** 31 December 2026, under the owner's standing go-ahead: fastapi 0.169.1 and annotated-types 0.9.0 (issue
  376). 2,975 requests (every GET route, ordinary and odd values) answered by the old and the new version: the same answers.


- **31 December 2026, the keyboard keeps its place (points a11y-1 and a11y-2 of the audit).** The owner typed « Lance le plan complet en autonomie comme
  précédemment » (30 December 2026); the correction is Claude's, inside that plan. No sentence, figure or zone changes, and nothing on the screen changes with a mouse or a
  finger. One exception to « after every navigation the focus moves to the h1 » (sprint R8, 12 November 2026): a list that opens a page (« Session », « Type de
  diplôme », « Discipline »...), changed at the keyboard, keeps the focus and its place on the screen, replaces the history entry instead of adding one, and says the
  choice. Until its page comes, the figures before it stand under the new choice: « Chargement… », words the site already had, is shown beside the list. An
  independent review scored the first versions 74/100 and 82/100, the corrected ones 92/100 then 94/100 (`redteam_focus_listes.py`). Added after that last review: the text of
  an « i » closed with Escape, on the card of the map, stays closed when the late figures come.
  The first full run on GitHub (Chromium 141; 158 where it was written) then showed that « Mes vœux », drawn again after a vœu added or removed, left the student near the top or at the end of
  the page: true for a student with such a browser, and before this change too. The place is now kept, also after a removal (`tientPlace`), whose title was pushed off the screen in every version. The same words
  and cards, in the same order. Not reviewed again.


- **31 December 2026, the pages of farm and forestry jobs say who their salary leaves out.** The owner, asked about the plan of the missing job salaries,
  typed: « Oui, et si tu as la possibilité de trouver d'autres sources fiable open source pour enrichir les fiches métiers ». The plan reported this
  defect of pages already online. Insee's private file covers the private sector « hors salariés de l'agriculture et des particuliers employeurs »: a
  berger read 1,790 €, the mean of the « Ouvriers de l'élevage » that no farm employs. 35 pages now say « Les salariés des exploitations agricoles et
  forestières ne sont pas comptés dans ce chiffre. » (« des entreprises de pêche et d'aquaculture » for the aquaculteur). The plan counted 25, on the workers alone;
  10 more read the farm foremen (480A) beside technicians and engineers of the same field. It completes PR S2 (1 December 2026) and changes no
  figure. Seen and not changed, a question for the owner: the same scope leaves out the staff of private households. The pages of the assistant maternel and
  of the assistant familial do not count those whom parents employ. Less certain, and to be read first: the home helps (technicien de l'intervention sociale
  et familiale, accompagnant éducatif et social) and the « Jardiniers » (ouvrier and technicien paysagiste).

- **31 December 2026, 62 job pages get the salary of their own profession, through Insee's job titles.** The owner's go-ahead, word for word: « Oui, et si tu as
  la possibilité de trouver d'autres sources fiable open source pour enrichir les fiches métiers ». It answers the plan of the missing job salaries: 55
  links proven by a title of Insee's own lists (PCS-ESE 2017), by another name Onisep gives the job or by the competition that leads to it, and 7
  accepted ones. It is the « later choice » left open by the correction 12.7 of the same day, without a data build: 42 of the 117 withheld jobs show a
  figure again, this time their own profession's (greffier 2,565 €, not the lawyers'; conducteur de train 3,481 €), and 20 pages that showed none have one.
  It completes PR S4 (1 December 2026: a code is split only with the owner's confirmation): the link is made job by job, not
  by splitting a code for every job, because a split would give the circus artists' salary to the dancers. Each profession is read in one sector; two or three professions
  stand side by side, never averaged. The page names the profession, says that the job is counted in it, who else is, and that own-account incomes are not in the figure.
  The lawyers' under-30 mean (1,643 €) is not shown: trainees of the bar are counted in it. Every line was read again against Insee's titles and figures
  before being written. One was refused by the review: the ingénieur forestier. Its title (« Ingénieur O.N.F. ») is right, but the ONF is registered in forestry
  (NAF 02.40Z), an activity the private file leaves out: the figure would count almost no forest engineer. The job stays withheld. Animateur 2D et 3D keeps one
  profession (465A) of the two first considered. A mean is never given as the job's own when it is a wider group's: officers of the fire service are « comptés
  dans » a figure of mostly administrative staff. The sentences are Claude's, from the plan's; the owner reads them when they are published. To confirm by the
  owner: if the table of links is ever missing, no job page shows a salary, rather than 42 of them another job's. To check: the reuse terms of Insee's title lists; until then the public
  pages say « quelques titres cités, source : Insee ». A second review (89/100) corrected the own-account profession of the encadreur and of the sculpteur sur bois: « Artisans
  d'art » (214E), not « Artisans de l'ameublement ». It also made the page of the officier de sapeur-pompier say that the military are not counted, and the under-30s are
  explained only where their column is shown.
  Not decided yet: Onisep's sentence on a beginner's gross salary (part A3 of the plan).

- **31 December 2026, the job pages quote Onisep's sentence on a beginner's gross salary.** The owner typed: « oui, affiche la phrase de l'Onisep avec
  l'avertissement ». It answers part A3 of the plan of the missing job salaries, left open by the entry above. 58 pages show the sentence as Onisep prints it
  (« A partir de 2295 euros brut par mois »), in a block of its own, with the warnings: gross, not to be compared with the net salaries, no year and no
  method given. 47 of them had no salary of their own; the 11 others keep Insee's figure first. It is never converted, never on the « Salaire » tile. A sentence with an
  amount under today's gross Smic (Service Public, F2918: 1 897,35 €) is out of date: it is not shown, and 21 pages without any figure say so (« au moins un des
  montants » on the four where another amount is above it). The
  agent des finances publiques says that Onisep does not tell whether bonuses are counted. Danseur/euse is not in it: that page has Insee's own profession now, and Onisep's
  sentence mixes a month's pay with fees per day. The sentences around the quote are Claude's, from the plan's. One word of an earlier
  text moved with it: 26 withheld pages now say « Pas de salaire moyen affiché », because « Pas de salaire affiché » above a beginner's salary was false;
  to be confirmed by the owner. Not done here: the mean pay of the military categories, the legal professions, the directeur de bibliothèque.

- **31 December 2026, the job pages show the pay of soldiers and gendarmes, and the income of five legal professions.** The owner sent the documents of the two ministries
  that day and typed: « ok préviens-moi quand les fiches armées et droit sont en prod ». It closes what the entry above left open. 32 military jobs show the mean pay of
  their category (ministère des Armées: armed forces 2023, gendarmerie 2022), net and with bonuses, or say why there is none (three jobs whose rank Onisep does not name).
  Two categories are two lines, never a range nor a mean of both: three jobs of the Navy, and the drone pilot (Army: non-commissioned officer; Air Force: officer). Five legal professions show the median income of the offices per professional on their own
  account, per year, from a report of February 2026: an estimate, never called a salary. The administrateur judiciaire has no mean and says « chiffre
  fragile », like the mandataire. The directeur de bibliothèque joins the jobs linked by Insee's titles (351A, 3 432 € net, civil service, 2024). The détecteur/trice
  loses the salaries of four show-business professions, which was a mistake of the official tables' chain: it is a job of the Navy. Reuse terms read that day: Licence
  Ouverte 2.0 for both; the ministry of Justice also asks for its sentence on the rights, and forbids a commercial or advertising use, so its notice is read again
  if the site changes its model.
  The sentences are Claude's, from the plan's. To confirm by the owner: the three titles (« Combien gagnent les militaires ? », « Combien gagnent les gendarmes ? » on the two
  pages of the gendarmerie, « Combien gagne-t-on à son compte dans ce métier ? »), the pilote de chasse shown as an officer with the words « L'Onisep range les pilotes de chasse parmi les officiers de l'armée de l'Air »,
  the drone pilot's two lines, « ni le revenu d'un débutant » on the five legal pages, and the library director without Onisep's sentence on a beginner's salary.
- **1 January 2027, the legal notice cites article 1-1 of the 2004 law.** Point 6 of the trust texts of 29 December. The owner sent the Légifrance page of
  law no. 2004-575 (version of 31 December 2026): article 1-1, in force since 23 May 2024, holds the rule on « personnes éditant à titre non professionnel ».
  Only the article's number and the page's date changed. Point 7 (the host's phone number) is closed by the same text: 1-1, II asks a non-professional
  publisher for the host's name and address only.

- **31 December 2026, the job pages show the salary of the under-30s of the civil service.** The owner typed that day: « ok préviens-moi quand les salaires des moins de 30 ans sont
  prêts ». Insee's public file gives this mean for 52 professions (2024) and the pages showed the private one alone. It is shown as the private one is, with its sector and its year, and said
  to be an age band, not a first salary; civil servants and contract staff are counted, apprentices are not (Insee's description of the dataset). It completes PR S2 (1 December 2026) and the
  salary tile of 16 December 2026. Three professions are refused, like the lawyers: the pupil inspectors of the taxes and customs, the doctoral students and the pupil psychologists of the
  school system are paid while they still learn the job, and Insee counts them in a small group. When a single profession of a page has an under-30 mean, the page names that profession
  and the tile gives nothing. That rule also corrects 28 pages already online, not the mouleur-noyauteur and the agronome alone: they gave one profession's private figure as the job's.
  The sentences are Claude's; the owner reads them when they are published.
  The inspecteurs des douanes and des finances publiques get no under-30 range at all: their own profession is one of the three, and the range would be other professions' (the page says
  so before the table). Insee's private file counts « alternants » and « stagiaires » (its description of the dataset): every page with a private under-30 mean now says it, beside the
  civil service's « pas les apprentis ». Insee's titles also put the « policiers adjoints » among the police officers: said on their pages.
  Nine jobs get no range either because Insee has no under-30 mean for their own profession (conservateur du patrimoine, puériculteur, garde, directeur d'agence bancaire, sapeur-pompier, surveillant
  pénitentiaire, convoyeur de fonds, enquêteur privé, chargé de recherche): the same rule, and the page says why. Insee's titles name neither the préfet nor the ambassadeur, so nothing was guessed for
  them. The tab and the tile say how many professions a range covers, counted in its own sector.
  The soldiers' pages with one category now say « Pour la moyenne, ce sont ceux qui y étaient affectés toute l'année »: the ministry gives that scope for the mean, not for the median and the
  deciles (Codex, PR 442).
  To confirm by the owner: the three refusals (Insee publishes no share of the people in training: it is a judgement), the 26 other pages corrected, those nine jobs, and those two sentences.

- **31 December 2026, the class link and the end of a session (sprint 13.4).** The owner typed « Lance le plan complet en autonomie comme précédemment »
  (30 December 2026), and reads the exact words when they are published. (1) On a phone, `#/classe` asks « Est-ce votre téléphone, ou un appareil du
  lycée ? »; « Mon téléphone » opens the normal mode with everything kept, and asks « Est-ce bien à vous ? » before it brings back data the mode had set aside; a computer or a tablet is asked nothing. (2) What was on the device before the
  session, and a list at its end, are erased only after a question that says what goes. (3) « Mes vœux » says that the list goes with the tab, and that earlier data are still on the device when there are some. (4) One block
  « Fin de séance »: take the list away, then erase, then « Tout est effacé. Fermez maintenant cet onglet. ». (5) The kit gives the phones the site's
  address and the room's computers the class link, and tells the teacher alone which example list has a « sécurité solide ». No decision is reversed: the
  class link still starts the shared mode, and on a computer or a tablet its tab still offers no return to an earlier person's data (26 and 27 December 2026), the button is still called
  « Fin de séance : tout effacer maintenant » (28 December 2026), and the kit keeps its 45 minutes, its two lists and its sheet on one page.
  (6) The owner, 31 December 2026: « Oui », to the question « remplacer ordinateur par appareil dans ces deux phrases, sur téléphone seulement ». On a
  phone, « Mon profil » says « Vous êtes sur votre propre appareil ? » and « C'est mon appareil : quitter ce mode »; a computer, and a tablet, keep
  « ordinateur » and the button of 24 and 27 December 2026.
- **31 December 2026, the average is not shown to whoever comes next (sprint 13.5).** The owner typed « Lance le plan complet en autonomie comme
  précédemment » (30 December 2026), and reads the exact words when they are published. (1) The home page, and the header and the phone bar of every page, print neither the average nor the mention (« Mon profil » says both): the
  mention goes whole, because hiding « bac au rattrapage » alone would tell it. (2) « Ce n'est pas vous ? » on the home page and at the top of « Mon profil » leads
  to « Effacer », after a question, and to « Ouvrir une séance vide » (the shared mode, which stays on until someone leaves it in
  « Mon profil »: the button says so, and the home page and « Mes vœux » then say that earlier data are still there); a phone answers on the home page itself. (3) A printed shared list says the average only if « Imprimer aussi la moyenne » is ticked, as the one-page list already did; « bac au rattrapage » goes under the same box on both, and paper then says « sans mention », which is true, and « zones lues avec un résultat plus précis (non affiché) », the same words as for a « sans mention » profile whose average is hidden. (4) The class tab no longer sends to a new tab; « C'est mon ordinateur : quitter ce mode » (« mon appareil » on a phone, entry above) stays (24 and 27
  December 2026) and first asks « Est-ce bien à vous ? »; « Ouvrir une séance vide » also clears the lists and the transfer read before it in the page's memory. (5) The transfer address is cleaned as soon as it is read, installed or not; its content stays in
  the tab's storage until it is installed or left, then in the page's memory until the tab is closed, loaded again or erased. No decision is reversed: the transfer link still carries the average for its owner alone (PR 17), the shared link still only on a tick. No figure or
  zone changes, one key is added for the tab alone (`transfertLu`), and nothing new leaves the browser. The header of the other pages, « bac au rattrapage » on paper and the page's memory follow the independent review of 31 December 2026.

- **30 December 2026, no measure, no « fiabilité : forte » under 90 % (owner: « oui, applique la règle dans le sprint 12 »)**, after this explanation: « Entre 80 et
  90 %, sans preuve que le taux tient : « moyenne » au lieu de « forte ». À 90 % ou plus : rien ne change, car 90 taux sur 100 ont tenu. Prépas, écoles
  d'ingénieurs et de commerce : elles gardent « forte ». La formation reste un vœu de sécurité et son taux ne bouge pas, mais elle ne compte plus comme
  « sécurité solide ». » The owner was also told: about ten formations per profile without a mention, a hundred or more with one. **It reverses the decision
  of 27 December 2026 on the report's « Autres » line** (« unchanged »), which rested on the « cible » measure (82 % against 80 %); for a sécurité from 80 to
  90 % that line held 62 times in 100 (345 rates, 2025 to 2026). It applies to every source without a measured band and to every bac. For the profiles
  measured, « about ten » is too low: a bac général with two specialities loses 16 to 28 formations without a mention (8 to 21 of them on the « Autres » line) and 104 to
  214 with one. Without its two specialities it loses 14 without a mention, 68 to 109 with one. A bac techno loses 0 to 13, a bac pro none. The three types
  spared held 81, 96 and 86 times in 100 on that line (53, 56 and 21 rates): Claude's own choice, a named list (`tenue.EPARGNEES`), the third being too small for a
  measure the site would publish; TN10 of `redteam_tenue.py` fails when one falls under 70, and the owner then decides again. Not extended at 90 % and more,
  even to a family that held less. The words (independent review, 91/100): « nous n'avons pas la preuve », never « pas mesuré », because the project did measure the
  « Autres » line; and « ont mieux tenu pour le bac général », because the proof of the exception is that bac's only. The definitions of
  « sécurité solide » were made simpler after a second independent review (92/100); the owner reads them before the merge.

- **30 December 2026, two reliability tests read the right figure (sprint 12, corrections of audit findings, no new rule).** The owner's decision of 15 December (two
  campaigns for a bac techno or pro) reads the rate the fiche published for the campaign before, our estimate only where it published none: the official
  figure comes first. The owner's rule of 27 December (never « forte » under 5 points from the threshold) applies « only on the side where the rate decides », as written: a zone
  held by the share of admits is no longer lowered. No zone or rate changes; three sentences for a bac techno or pro name the figure read (the fiche's, else
  our estimate), because the page may show both on two sides of 70 %. Not done: capping the old estimates built on more proposals
  than candidates, because it would change printed figures (points of 2023 and 2024 on « Où je me situe », the estimate for candidates outside terminale on nine fiches of 2023 and 2024).

- **31 December 2026, the alert « Aucun vœu de sécurité solide » made short and useful (sprint 13.1, corrections of audit 12, no rule of zone or threshold changed).**
  The box said everything at once: 86 to 212 words, 421 to 1,026 px on a phone. It now says the fact, one action and who to talk to; the rest is under
  « Pourquoi ? », closed, with the reason of the student's own vœux first. Nothing true was removed. Claude's own choices, for the owner to read: a bac
  techno or pro whose series is not said is sent to « Mon profil » first; the button towards the search counts before it opens, says « 1 solide, 22 à
  confirmer », puts the solid ones first and, for a bac général, also ticks « Accès très ouvert » (the net of 26 December 2026, unchanged); where the
  student's place holds none, it offers the places around with their counts. « Trop sélectif » is no longer said of a licence that called everybody.

- **1 January 2027, the browsers the site answers for: iOS 15.0 and later (a technical floor Claude chose, for the owner to read).** Since 18 December 2026 a pattern
  with a lookbehind stopped the whole page script on every iPhone before iOS 16.4: the app's pages showed « Cette page n'a pas pu se charger ». Four more faults hid
  behind it on iOS 15 (a merged number read with `Object.hasOwn`, « Mon profil » saved with `requestSubmit`, the coloured tiles unreadable in the dark theme, one page
  that slid sideways). All five are corrected with the same links, words and figures. Under iOS 15.0 (iPhone 6 and older) nothing is promised. Red team NA1-NA7 holds the floor.

- **1 January 2027, twenty PRs accepted in one yes (core of sprints 17 to 26, `suptracker/docs/sprints_17_a_26.md`).** Question put: « Voulez-vous que je lance les
  20 PR du noyau en autonomie, avec les choix recommandés, et que je fusionne chacune dès que tout est vert et que sa note atteint 85 ? » Owner:
  « Oui ». It covers 17.1 to 17.7, 18.1, 18.3, 18.4, 18.7, 19.1 to 19.4 and 20.1 to 20.5, with the texts of their sheets; anything else is asked again.
  Two auditors score each draft, the lower score counts. **It reverses one point of 13 November 2026** (no opening hours on the help page): the
  3114 is said « gratuit, jour et nuit », because these hours never change; every other service keeps the old rule.

- **1 January 2027, a bachelor's own figure first, then the case of a bac + 5 (PR 17.3).** Owner, on a sheet that removed the bac + 5 figures: « je souhaite garder l'emploi
  en cas de poursuite en bac +5 sur la même école et les formations les plus adaptés au Bachelor. Et bien noté que ces chiffres sont en lien avec une poursuite
  d'études et obtention du master. Si des chiffres dispo pour le Bachelor les mettre en avant puis commenter le cas de la poursuite d'études ». The owner reads
  the captures before that merge.

- **1 January 2027, the owner (« Je suis d'accord pour publier cette seconde partie de l'alerte de « Mes vœux », une fois cette correction relue et les tests verts »): a task that can be done
  where solid sécurités are almost absent (sprint 13.1, second part).** It changes
  when the alert of 24 December 2026 is lifted. In the académie, a bac pro commerce without a mention finds fewer than 5 solid sécurités in 30 académies of
  32, a bac général at the rattrapage none in any: « ajoutez-en une » could not be done. Where the 50 km of the town and the académie together hold fewer than
  5 (every filière, fee-charging schools left out) and « Compléter ma liste » has no solid one near to offer, the task becomes « Gardez au moins deux vœux de
  sécurité à confirmer, et parlez-en à votre professeur principal », and is done with two. The 80 % threshold, the rule of 30 December 2026 and the word «
  solide » do not move. Claude's own choices: 5 (and not 3 or 10), the two places together (the 50 km alone lifted the alert in Saint-Malo, 114 solid ones in
  the académie), and, for a bac général, the very open licence of the net counted among the two, because at the rattrapage the académie holds nothing else.
  After an independent review (1 January 2027): two are never asked for where the area holds fewer than two (a bac techno at the rattrapage: none in France; a bac pro
  commerce at the rattrapage: 22 académies of 32); the step is then a talk with the professeur principal or a CIO, done outside the site. A sécurité where fewer than 5 pupils of the bac
  went in the end does not count among the two. After a second one (same day): nor does a licence whose fiche limits the other secteurs, for a student of another one or whose académie is not given
  (two of them lifted an alert in Clermont-Ferrand); two lycées of one vœu multiple are one vœu; the count says how many are entirely at a distance; without an académie, the académie is asked for first.
  After a third one (same day, 92/100, no blocking fault): beside the button, one sentence says how many of the formations to confirm count among the two, and why the others do not (19 of 48 in Clermont-Ferrand).
  After a fourth one (same day, 93/100): where fewer than two count within 50 km of the town (Auch: none of 2), the sentence says how many count in the académie (15 of 58 to confirm, 16 very open ones) and a button opens it.

- **1 January 2027, four small texts accepted in one answer.** Owner, on four recommended points: « Oui applique a tout ces quatre recommandations ». 1) Job page (17.6): where the bac's
  figure and the zone are is said once, under the lists. 2) Under the 3114: « Sourd ou malentendant : en cas d'urgence, contactez le 114 par SMS. » 3) The help page's last line:
  « Sauf pour les numéros d'urgence, les horaires changent pendant l'année ». 4) A sentence, with the official link, on the housing aid that the 2027 finance law removes for some
  students over 20 from 1 September 2027, its decree still to come (with the next data rebuild, which brings the official page's new text).

- **2 January 2027, the 20 core PRs delivered in a loop, Codex the only outside reviewer.** Owner: « Oui, fusionne #456, allège les règles et lance la boucle », then, on the
  review step: « Pour l'etape 3 codex est utilisé dans la CI github. Considéré que juste cela serait possible. Assure toi d valider cela toi-même ». One PR at a time:
  coded from its sheet, tested here, one push, Codex, checked and scored by the leading session, merged on a green `test` and 85 or more. **It reverses the two
  auditors of 1 January 2027**; the score, the immediate refusals and the owner's look at the captures of 17.3 stay. The rule files are cut by subject, word for word.

- **2 January 2027, two sessions share the remaining core PRs.** Owner: « Oui, d'accord avec ce partage, relis et fusionne #460 et #461 », then « Assure-toi de bien collaborer avec lui ».
  Claude Code: 17.4, 17.5, 17.6, 18.1, 18.3, 18.4, the data rebuilds, the review and the merge of every PR. Antigravity: 18.7, 19.1 to 19.4, up to the draft PR. Sprint 20
  is shared out after sprint 19. Each looks at the open PRs before starting a sheet; one full suite at a time.
