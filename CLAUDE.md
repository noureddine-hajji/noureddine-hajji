# SupCompass — project memory for Claude Code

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
  commits. opentelemetry-api stays below 1.46 until that workflow is green with it. Red team `redteam_versions.py` (VS1-VS7).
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
   - When « tests rapides » is green, mark it ready: this runs the whole suite (`test`) and triggers the Codex review.
     Merge only on a green `test` check on the head. Fix every valid finding: add a
     red-team check that catches it, reply on the thread with the commit, then resolve it.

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
  - Same `fil_lib_voe_acc`, a strictly better zone or +15 points; no fragile or closed readings;
    no same concours pool (`same_pool`).
  - At most 2 per establishment; académie, then distance.
  - Fee-charging private institutions ("Privé enseignement supérieur" / "hors contrat") only on
    request, flagged.
- **B1 success in licence.**
  - Figures are per university × broad discipline (never per formation), and the page says so.
  - The national reference is the "Inscriptions principales" row, never "Etudiants".
  - Universities are linked by **Paysage id** first (`success.SIES_PAYSAGE`); the name rules (one explicit
    rule per university, an ambiguous site stays unlinked) are only the fallback for formations without an
    id, graded B, and an independent cross-check in the red team.
  - Masked cells (`ns`, `nd`, `.`) are NULL, never 0.
  - The ministry site rejects automated downloads: the owner commits the workbook.
- **Foundation (sprint 3).**
  - Link sources by **Paysage id** (`ref.formation_etablissement.id_resolu`), never by name when an id exists.
    The 2025 SIES export has EMPTY ids: they come from the cartographie, then the previous campaign.
  - Successions are data-derived (transition or UAI vote, ≥ 80 % and ≥ 5 formations); a UAI shared by
    two establishments never votes.
  - Every journey figure is a `evidence.maillon` with a rule-based grade; the chain is never multiplied.
  - Every dataset is in `sources.py` (red team F9 fails otherwise).
- **Lycée profile (sprint 4).**
  - The lycée is CONTEXT only: no open data crosses admissions with the lycée of origin, so it never
    changes a positioning. The one published lycée effect is `pct_etab_orig` (formation in the lycée).
  - IPS references are per lycée type × sector; IVAL's académie label is truncated: use the IPS one.
  - Privacy: `/api/lycees` takes no parameter and is searched in the browser; the lycée is never sent.
- **Repère (sprint 5).**
  - Never a probability: only next-campaign RANGES of published indicators, with the hold-out coverage
    printed as measured (76.6 % / 76.5 % for a nominal 80 %), never hard-coded.
  - The method is fixed before the hold-out: predictor chosen on 2024, ranges from the 2023-2024 errors.
  - Zone stability is shown for bac général only. It is measured with the zone the page shows
    (`calibration.zone_of`, which calls `journey.zone_reading`, also used by stage 2): never the all-series reading.
- **Success beyond licence (sprint 6).**
  - BUT figures are per UNIVERSITY (no IUT, no specialty); specialty, series and mention rates are national margins,
    never crossed. Master figures are per university × B1 discipline and cover every M1 entrant, not this licence's graduates.
  - The reference is "Inscriptions principales" (BUT, master). Masked below 100 (BUT) and 50 (master) entrants.
  - Workbooks are recognised by content (`poursuite.detect`); every SIES spelling maps to a B1 name via `NAME_ALIASES`.
  - IUT links: `BUT_SITE_OVERRIDES` (IUT de Nîmes → Montpellier, owner-confirmed; only over an id with no BUT row), then
    the Paysage id, then `BUT_NAME_RULES` (IUT de Toulouse → Toulouse 3); the Polynesia antenna stays unlinked.
  - The student's profile picks national rows in the browser: it is never sent.
  - Red team P9: every SIES spelling shares a distinctive word and its numbers with its university (explicit exceptions with a reason);
    P10 re-reads the national workbooks with its own label rules (a SIES specialty code -> journey code by a word of its label).
- **Gateways (sprint 7).**
  - Reorientation rates are shares of L1 ENTRANTS; the published destinations are not exhaustive: never compute a
    remainder. Masked below 100 entrants. Link through B1's (university, discipline).
  - MonMaster (2024-2026, owner 2026-12-13: 2026 served; 2023 has another layout): applications summed over programmes are vœux, admits are people;
    never show a proposals / applications ratio. MEEF masters are kept apart (2026's « Masters enseignement (M2E et MEEF) » too, `passerelles.MEEF_LABELS`); mixed droit-éco or theology get no discipline.
- **Insertion (sprint 8).**
  - Inserjeunes (BTS, lycées and CFA, "cumul 2023-2024"): continuing + employed 6 months + other = 100; employment rates are
    among the LEAVERS. A BTS links to its OWN establishment (UAI) and normalised label; options are shown apart, never averaged;
    renamed BTS get no figure. No headcount is published: no reliability grade.
  - InserSup (master, BUT, LP): employment rates among the leavers, the STABLE rate among the salaried employed (say so), `nd` = NULL, pooled classes flagged `*` (< 20 leavers), served at
    18 months, latest class per diploma. No discipline aggregate exists per university: masters are listed one by one.
    A diploma is (Paysage id, diploma, label, sector), NEVER the UAI: merged universities keep their former UAIs with old classes.
    Only the latest national class is served (closed diplomas counted, not shown); several parts that year = no figure.
    InserSup BUT labels go through `poursuite.SPECIALTY_ALIASES` (Parcoursup spellings, Science des données = STID).
  - Only a profile and the usable rows are staged (`insertion.KEEP`): the warehouse must stay under 95 MB.
- **Céreq (sprint 8 follow-up).**
  - Génération 2017, national, by group of HIGHEST diploma (not this formation's students; whoever goes on joins another
    group). `correspondance_ok` (3 and 6 years) and `competence_ok` (3 years only) are among the EMPLOYED and self-declared;
    the employment rate is among ALL leavers. Say each denominator. Never sum the published job categories.
  - The file comes from a button of the Céreq data visualisation: the owner commits it under data/sources/ (detected by content).
  - Link per filière: BTS by the NSF of the diploma (MEFSTAT11 digits 7-9, CFD digits 4-6, same title or its options,
    any establishment); licence by B1 discipline (+ master "si tu poursuis"); IFSI/EFTS health-social; schools; CPGE sci ->
    engineering, ECG/ECT -> business. BUT (absent from the 2017 cohort), PASS, literary CPGE, others: no figure.
- **Onisep jobs (sprint 8 follow-up).**
  - Idéo-Fiches formations + Idéo-Fiches métiers, committed by the owner under data/sources/ (detected by XML root). ODbL:
    credit "Source : Onisep, Idéo (licence ODbL)" on the card.
  - The list is NATIONAL and belongs to the diploma, never to the establishment; never a promise of a job.
  - Link by national title: BTS same title or all its options; BUT specialty without parcours; licence mention (never a
    licence pro); IFSI = DE infirmier; EFTS = the named DE. Other filières: no card.
  - `onisep.BTS_SPELLING` (owner, 2026-11-20): one explicit rule per SIES BTS label Onisep spells otherwise (renamed option,
    abbreviation, « Spécialité » for « option »), read after the general rules, never fuzzy (rule `bts_ecriture`). Red team O6.
  - National titles (owner, 2026-11-20): CS, DEUST, BPJEPS (« Autre formation ») and the apprenticeship offers' CS/CSA, DEUST,
    BPJEPS and titres professionnels (`match_offer`) take the Onisep sheet of the SAME type and exact title (`national_key`: format
    only, brackets dropped on the RAW title); a FCIL never; `NATIONAL_SPELLING` = explicit rules for renamed/abbreviated titles
    (rule `titre_national_ecriture_*`); one with no sheet keeps `<type>_sans_fiche` and shows the « pas de fiche » jobs card
    (owner, 2026-11-20: kept). Red teams O7, O8.
  - Access flag: job minimum level vs diploma level (BTS 2, BUT/licence/IFSI/EFTS 3); unknown level = no flag.
- **Scale (sprint 10).**
  - Every route has a policy in `cache.py` (red team S1). A route that records an audience event or carries a personal list is
    NEVER shared-cached (`no-store`); only 200 answers are cached; assets are immutable only with the live `?v=` fingerprint.
  - Counts that a CDN hit would skip are sent by the page (`journey` beacon), never by a cacheable endpoint.
  - `journey.public_stage2` drops only fields the page never reads; rounding is guarded so no printed number changes
    (`toLocaleString` rounds the exact double half away from zero). Plan B and Mes vœux use the full `stage2` rows.
  - CI: branches through their PR, `main` weekly and on demand (no push trigger since 2026-11-27: a merge does not re-run the suite), stale runs cancelled. Ten shard runners
    (`pytest -n auto --dist loadfile --shard=i/10`, four since 2026-11-17 when two shards reached 41-45 min, five since 2026-11-19 before the vœux peak (slowest of 4: 34 of 45 min), six since 2026-11-23 (balanced shards of one plan ran 24-45 min from run to run), seven since 2026-11-24 (a shard of 4.8 thousand planned seconds hit 45 min on a slow runner), eight since 2026-11-26 (three shards
    hit 45 min on runners 1.5-2x slower on every file alike than the same files earlier that day), nine since 2026-12-12 (a different shard hit 45 min on each of four runs of PR #212, the others 17-34 min), ten since the same evening (owner, PR #213: shard 3 cut twice with no failing test, the suite measuring ~48 thousand seconds), files spread by `tests/durations.json`; a new test file goes in that table, with its
    measured seconds: each file's MINIMUM over several runs of the `measured-durations` line each CI shard prints, since the first file
    of a shard to need the shared synthetic warehouse also carries its build; 2026-11-25: the table was refreshed from one full CI run's lines, the minima having drifted 15 % under: shard 4 measured 6,200 s for 4,140 planned and hit 45 min three times); 2026-11-26: refreshed again from one full CI run's lines (shard 2 measured 6,430 s for 4,812 planned and hit 45 min: carte, robustesse_formations, securite, licence_master had doubled) plus a `timed` runner; 2026-11-26 evening: refreshed from the 8-shard run's lines after shard 8 hit 45 min (robustesse_mutants_1 measured 1,184 s for 592 planned), each shard now planned at ~2,650 s; 2026-12-01: shard 8 hit 45 min on PR S2 (metier_page, vitesse, jpo measured 2-7x their plan): every file reset to its MINIMUM over the three latest full runs' lines, ~2,767 s per shard. 2026-12-08: shard 2 hit 45 min on PR #188 (measured 4,655 s for 3,103 planned on its last full run): reset the same way, ~3,408 s per shard. 2026-12-11: on PR #201 the minima split shards 2 then 7 past 45 min (accompagnement 54 vs 470 s, nomenclatures 743 vs 1,102 s from run to run): every file now takes its MEDIAN over the four latest full runs' lines, ~5,124 s per shard. Same evening, shard 3 hit 45 min on PR #205 (robustesse_mutants_2 measured 564-1,800 s from run to run): medians refreshed from the four latest full runs, ~5,342 s per shard. 2026-12-12: shard 3 hit 45 min on PR #210 (robustesse_mutants_2 1,770 s again, 7,749 s measured): medians refreshed the same way, ~5,946 s per shard. Same day, shard 6 hit 45 min three times on PR #211 with no failing test: the new test file had moved lecture and robustesse_mutants_1 and _2 into ONE shard (robustesse_mutants_2 runs 379-1,104 s from run to run); medians refreshed from the four latest full runs put them in three shards, ~5,907 s per shard. The parts of one split red team (`test_<x>_mutants_<i>.py`, `conftest.split_group`) never share a shard (2026-12-12: robustesse_mutants_1 and _2 on one runner sent shard 6 past 45 min on PR #212; shard 8 then hit 45 min on stale medians: refreshed again). A CI shard prints a `shard-progress <seconds>s start|done <test>` line per test (conftest, controller only, stderr; 2026-12-12: shards cut at 45 min had printed nothing): read the cut shard's last `start` lines without a `done` before refreshing the table or adding a shard. Every red team that calls `time.perf_counter()` (analytics, Plan B, search) runs in the
    `timed` job only (red team S6 enforces it). The `test` job gates them all.
  - Carte C8 (mutation test, 12 min on real data) runs in `tests/test_carte_mutants_{1,2,3}.py` (`run(..., checks={"C8"}, part=)`);
    split any red team whose single real-data file grows past ~10 min the same way. The verification tests on a doctored export or
    warehouse live in `tests/test_pipeline_verif.py`, each on its own `cached_build` copy (2026-11-22: three full builds in a row made
    test_pipeline a 40-minute file). Robustesse RF8 (115 mutants) runs in `tests/test_robustesse_mutants_{1,2,3}.py` (`run(...,
    checks={"RF8"}, part=(i, 3))`), its baseline read on the crafted data like the mutants (2026-11-23: one 30-minute file).
  - Synthetic warehouses come from `synthetic.cached_build` (keyed by every input, shared through a file lock); never call
    `build.build` on `make_raw` output in a new test. `tests/test_shards.py` checks each file runs in exactly one shard.
  - Monitor: `suptracker-monitor.yml` on `vars.SUPTRACKER_URL`, every 4 hours all year (owner, 2026-11-27) and every hour of the
    vœux peak (sprint 1, PR 1.3; red teams S6, PI1), `DNT: 1` + robot UA (never counted).
- **Du métier aux formations (sprint 12).**
  - The job page is the formation jobs card read backwards (same sheets, same link, same flag): red team M3 checks both ways.
  - The diploma level is the matched Onisep sheet's (`onisep.sheet_level`; 3-year BTS orthoprothésiste / podo-orthésiste are bac+3);
    the filière's usual level is only a fallback.
  - `/api/metiers` takes no parameter: the search runs in the browser (`metierMatch`, accent/case-insensitive, labels and synonyms;
    a close match is shown as such and never outranks a full one). National list, no promise, no ranking by chances.
- **Job reference (sprint 13).**
  - ROME × qualification → FAP-2021 / FAP-2009 are official Dares code-to-code tables; when the family depends on the
    qualification, every family is shown with its classes, none is picked. FAP-2009 classes are France Travail's
    (4 = highly qualified worker): never named with FAP-2021 names. The SAS program is read; the xls is the cross-check.
  - ROME → ISCO-08 goes through job TITLES (Dares titles × Insee G44, status column from the qualification class): several
    codes per ROME, each with its count of DISTINCT titles, NEVER shown as a share of jobs. Partial codes (2100) show as 21xx.
  - Codes, not figures: no grade, no percentage. Red team N3 cross-checks via PCS (Dares PCS → FAP, Insee PCS → ISCO).
  - Jobs without a usable Onisep ROME code are linked by NAME (Dares title, else France Travail appellation, only ROME codes
    the Dares tables know): the Onisep code always wins, one method per job, flagged "moins sûr" with the method's check
    (right code for n of N jobs whose Onisep code is known) measured at build, never hard-coded. Red team N8.
  - Homonym corrections are owner-confirmed only (`TITLE_LINK_OVERRIDES`: a code by analogy with its reason, or None; several
    codes as a tuple, `override_codes`). Owner, 2026-11-20: MET.942 → H3402+H3403, MET.8064 and MET.117 → H1210, MET.402 → H1209,
    MET.442 (conseiller énergie) → F1103 (diagnostic de performance énergétique, nearest linked sheet); MET.7984 → L1302
    (MET.666 and MET.684 keep their Onisep code H3202, which has no ISCO code: no score).
  - Owner-checked name links (2026-12-09, `data/sources/Metiers.xlsx`, « Oui » on all 59 rows): `TITLE_LINKS_CHECKED`, method
    `nom_verifie` (« retrouvé par le nom … puis vérifié à la main », moins sûr, half weight in the observed-links confidence). Codes =
    the owner's comment, else the row's proposal; a ROME 4.0 sheet the Dares tables do not link is replaced by its sheet of
    attachment (the note names it); non-ROME tokens (« 05M20 ») dropped; replaces MET.60's former « homonyme » override. Red team N9
    re-reads the workbook (5 table mutants).
- **Employment to 2030 (sprint 14).**
  - "Les métiers en 2030" annex 4 tables A/B, per FAP-2009 87-group (79 published): values as published, the
    imbalance as the RANGE of the 5 scenarios plus the reference; a fixed sign rule reads it; never a chance or a promise.
  - D0Z+D3Z and F0Z..F3Z are a CALCULATED group (domain minus published families), flagged; K0Z (craftsmen, in "Autres")
    gets no figure. Every family of the job is shown (qualification), none picked; never averaged over a diploma's jobs.
  - No figure beyond 2030: no official per-job projection exists for 2035 (a Cedefop ISCO forecast would need an upload).
- **BMO 2026 (sprint 14 follow-up).**
  - Employers' hiring INTENTIONS for one year, never offers, hires or a 2030 statement. Totals are re-summed from the basin
    cells (masked "*" = 0), so they are FLOORS ("au moins"); a share is fragile when masked cells (each up to 4) could move it
    by > 5 points. Linked through sprint 13's FAP-2021 families (228 parent). No 2025 comparison (2026 adds local committees,
    more masking). The workbook's FAP → ISCO expert table and tension classes are not used.
- **AI exposure (sprint 15).**
  - ILO 2025 (Gmyrek et al., CC BY 4.0): the PUBLISHED mean, sd and class per ISCO-08 unit group are served as they are; the red
    team re-derives the task means (known upstream inconsistency: 7126 only). The class also uses the spread: never re-cut it from the mean.
  - Reached through sprint 13's 4-digit ISCO codes only (partial 21xx codes get no score); every code shown with its titles count;
    the RANGE of the means, never an average, never a composite with sprint 14/BMO figures. A technical potential of TASKS, never
    a forecast of job losses, a risk for the student or a chance.
  - France Travail's "Transition numérique" tag per ROME sheet as a fact (Oui / Non / not assessed); never the ecological column.
  - θ (IMF complementarity, `theta_onet31_adapte`): O*NET 31.0, 11 CX elements -> 0-100, automation reversed, 6 dimensions at equal
    weight, Job Zone x 20 (4 groups, codes 2-5); always "estimation adaptée", reliability C, never the IMF 2023 score. A suppressed or
    missing element = no θ. ISCO only through official tables (O*NET 2019 -> SOC 2018 -> BLS SOC 2010 -> BLS ISCO-08, 4 digits only),
    never by matching codes; per ISCO code the RANGE over its US occupations and their count, never an average, never combined with ILO.
  - C-AIOE is NOT computed: the Felten AIOE appendix is centred-reduced (negative values); needs a validated positive scale first.

- **Licence → master (sprint 16).**
  - Masters = MonMaster mentions of the licence's university (Paysage id) in the same B1 discipline, latest session (sprint 7 link).
    Admits are people, vœux are not; never a ratio. Insertion = same university, same normalised title, latest national class,
    unique (parts = no figure); a masked rate says "taux non publié".
  - Jobs = the national Onisep "master mention X" sheet of the same title (`licence_master.key`: accents off, every other character
    incl. ’ a separator, œ→oe); only two explicit spelling rules (STAPS written out, MEEF dropped); never fuzzy; no sheet = "métiers
    non documentés"; the list belongs to the diploma, not the university.
  - Over the jobs: RANGES of ILO and θ (min/max over every code), COUNTS per 2030 class (fixed rule: all read families agree, else
    incertain); never an average or a single score. Landmarks only when the master's and the licence's ranges are disjoint.
  - Per-job axes are precomputed at build (`core.metier_axes`, from `metiers.detail`): red team L2 re-derives all of them.
- **Sources committed for later sprints.** Status `depose` (owner_upload, `sprint` and `role` required): a file in data/sources is
  registered before any code uses it; processed workbooks (composite indices, expert crosswalks) are `contrôle croisé` only.
- **Mes vœux (sprint 11).**
  - Zones come from `journey.stage2(..., only=codes)`: the same row as the full type, hence the zone of "Mon parcours" and
    Plan B (red team V1-V2). Never a frozen zone: the list is re-read for the current profile.
  - The reading only COUNTS zones with fixed rules; an uncertain safety is not sure, nor one read on fewer than 10 admits of the
    student's bac (`small_cohort`, as `planb.usable`; audit 4, 2026-11-28); never a combined chance of admission.
    Parcoursup vœux are not ranked: no ordering.
  - The list lives in localStorage (codes only, validated, deduplicated, max 10); `/api/voeux` records no analytics event.
  - "Compléter ma liste" (owner, 2026-11-10): only on `aucune_securite`; Plan B's rules restricted to a SURE safety (same
    `fil_lib_voe_acc` as a listed vœu, `planb.usable`, not listed, no shared concours pool, paid only on request and flagged, 2 per
    establishment, 3 per filière, académie then distance to the nearest vœu of the filière; since PR T5 formations taught entirely at
    a distance LAST); `/api/voeux/completer` no-store, no analytics. Red team V7-V9, PC4.
- **Prévision n+1 (formation page).**
  - Ranges of published indicators for the campaign after the latest, never a probability; each range is computed apart.
  - The method is the sprint-5 one: predictor chosen on 2024, ranges from 2024 errors, tested on 2025 (coverage printed as
    measured on the range SHOWN, rounded counts included, flagged "moins fiable" below 75 %); served ranges use 2024 + 2025 errors. At least 2 campaigns of history,
    only formations in the latest campaign, only on the latest campaign's page.
  - Rates: errors in points, clipped to [0, 100]. Counts: proportional errors, rounded outwards. Zero-admit campaigns'
    `pct_*` are ignored. The access rate is NOT re-forecast: it is sprint 5's `mart.forecast` range (both pages agree), served only with two
    PUBLISHED rates (sprint 5's n_hist counts campaigns, rate or not).
- **Campaign rollover (2027 readiness).** `fr-esr-parcoursup` is the LATEST campaign, it moves when SIES publishes the next one:
  every vœux file is kept only if its own `session` column is the registry year (`ingest.check_session`); a year reads its frozen
  `_<year>` id first. `parcoursup_<NEXT_YEAR>` is an optional slot: ingested and flagged ("Nouvelle campagne SIES"), never built
  until `config.YEARS` is updated by hand. The warehouse fingerprint includes `data/rapports/harvest`; the data workflow runs
  weekly, after the rare fetches (aides, transports, RNCP), and ONCE a day at 10:37 UTC for the two daily ones (reports, open days;
  owner 2026-11-27: one build a day at most), always only when the harvest changed. The live harvest reads first the fiches with no
  report of the newest report session read. Tests: `tests/test_campaign.py`.
- **Search.**
  - The index is stored at build in `mart.search_index` (compressed JSON, never pickle; `INDEX_VERSION` = digest of `search.py`, a
    stale version is rebuilt on the spot). The first search of a serverless instance must never build it (4 s on the live site):
    after ANY change to `search.py`, run the data workflow on the branch (a test fails on a committed warehouse with another version).
  - Gold set and holdouts must stay at 100 %.
  - The tie-break is an attribute-neutral hash.
  - `clean_complement` handles establishment names containing " - ".
- **Analytics.** No IP, user agent or identifier; daily HMAC pseudonym; k = 3; DNT/GPC honoured;
  closed lists; fail-open.
  Sprint 18 (owner, 2026-11-11): three closed actions (`action`: voeu, planb, onglet + a closed tab list), counted as events and
  distinct visitors, NEVER with the formation concerned; Mes vœux has a feedback box and says what is counted. Red team R23-R26.
- **UI for 16-20 year olds (lot 1).** Phone first: bottom tab bar (since R1: Explorer, Mon profil, Mes vœux, Calendrier, Plus), the
  top menu only on wide screens; VOUVOIEMENT in every student-facing text, the owner's choice (no "tu/ton/ta/tes/toi", no tu-imperatives); no column
  name in what a student reads (method texts, glossary, labels); controls ≥ 44 px on a phone; search filters (the
  dropdown bar, sprint H) folded under "Filtrer" on a phone; home = four doors (sprint 21 added "Je me réoriente ou je reprends mes études"). Red team `redteam_ux.py` (X1-X8; `--browser` measures phone screens).
- **Design (lot 2, Claude design guidelines; Neo Brutalism since 2026-11-22).** Owner, 2026-11-22: version 3 « Neo Brutalism », balanced
  (style B « appli bento » before it). Thick ink edges (`--edge`, `--bw`) and HARD offset shadows (`--sh`, `--sh-big`, never a blur) on cards
  and controls; tilted badges and capitals ONLY on the home and the search cards (`redteam_design.ROTATE_OK` / `UPPER_OK`); data pages,
  tables and figures straight. Space Grotesk everywhere (latin + latin-ext faces, OFL). ONE yellow call to action per page (`--cta`
  `#ffd93d`, ink text; only `CTA_OK` selectors; red team MB counts them). Tiles: peach (`--tile-peach`, the access cell), pale yellow,
  pale violet, ink text in both themes through the scoped `--paper-*` tokens. Links ink, 2 px underline; selected states (tab, view,
  filter, menu, phone bar) `--select` `#c4b5fd` + ink edge; `--accent` = focus ring (`#a3005c`, dark `#e033ff`), >= 60 apart from the
  zones, the bac routes and the ramp. Dark: near-black ground, cream edges and shadows, tiles slightly dimmed. Motion: the press
  (`:active` translate) only inside `prefers-reduced-motion: no-preference`, no transition. Phone: the profile bar folds to one line
  (`.pb-toggle`, counts by their marks, « ! » from the server's `aucune_securite`), secondary text 14 px, budgets formation <= 14 screens,
  search <= 13, tabs within 2.2 (owner). Only the look changed: no block, rule or text removed. Tokens only: 5 sizes `--fs-*`, 3 radii
  `--r-*` (chart marks 2-4 px aside); zone colours are `--zone-*` tokens, never the accent; fonts self-hosted in `static/fonts/` (never a
  font host); no emoji as a marker (drawn `ICONS`). Red team `redteam_design.py` (DE1-DE10): design score = 0.6 x measured (56 static +
  44 browser) + 0.4 x the independent screenshot review (`scripts/design_review.json`, 10 criteria, a reviewer who saw only screenshots)
  >= 90, the review alone >= 80 (owner); a visible change re-runs the review. Formation page = "L'essentiel" summary first (the only
  highlighted card; zone from the Plan B answer), then tabs named after student questions; job page = summary + diplomas folded in
  `<details class="dip">`. A new card goes in a tab, never above the summary. Red team X9-X13 (+ X7 page lengths).
  Sprint 19: "Y entrer" shows 5 cards and folds the others under "Plus de chiffres sur l'admission"; the summary links to the jury
  tab from the same render; two-row header. Keep a new admission card folded unless it replaces one of the five. Red team X16-X17 « Selon votre bac » folds the national group detail by
  pair when the formation's own report gives the bac général figure (2026-11-23: the phone page went past X7's budget); the
  robustesse gauge keeps its five cells on one line (`.ech-cells`), its two words wrap only where room lacks, and in the phone
  summary tile (half width, the level word above) the cells stand alone (G11 caught a 439 px page; MB5 the tabs' position;
  X7 the search page's 13 screens, which a two-row gauge in every card exceeded).
- **Working pages (lot 3).** Mes vœux opens on `zoneTiles` (zone tokens, counts, never a chance); Mon parcours folds a stored
  profile under `profileLine` (escaped); long tables use `table.stack` + `tr.stack-head` and EVERY figure cell carries `data-label`
  (a stacked cell without a label is a bug); positioning shows 20 rows first; search pages are `searchPage()` (20 phone / 40 wide;
  the one search page's heavier cards `cartePage()`, 10 / 40);
  the comparator is `table.cmp` (sticky label column). Red team X14-X15.
- **Indexable pages (sprint 17).** Page figures are the PUBLISHED ones (same as `/api/formation`), with the "pas des chances" caveat;
  every stored string escaped in HTML, attributes and JSON-LD (`json_ld` escapes `<`, `>`, `&`). Sitemap = latest campaign's
  formations + every job + the five sprint-Q1 pages + the sprint-Q4 help page; an older formation is `noindex`; a preview (`VERCEL_ENV=preview`) is never indexed; the canonical
  origin is `VERCEL_PROJECT_PRODUCTION_URL`, never the visitor's Host. robots.txt never blocks the data the pages render from
  (only search, vœux, stats); a failed load goes through `showError`, which keeps the server summary (Codex). A new public page needs a cache policy and a sitemap
  decision. Red team `redteam_seo.py` (G1-G11; its mutants are built IN MEMORY: never write source files from a test).
- **Doublettes.** The SIES specialty column "voeux" counts CANDIDATES (`n_candidats`; acceptations = formations' bac général
  admits). Doublette figures are per GROUP of formations, national, bac général only, never per establishment; techno and pro
  have only per-formation route rates (`journey.series_rate_sql`). Rare = < 20 candidates over the campaigns; the rare ones are
  pooled into "Autres doublettes", shown only in place of a rare doublette, always "estimation". Counting-break campaigns
  (`BREAK_*`: candidates > 2x the group's minimum with proposals < 1.5x, groups with >= 2 000 proposals) are left out of every
  rate, stage 1 included, and out of that group's NATIONAL denominators too (destination share, index: same campaigns as the
  numerator, red team D11). Mon parcours shows all-"insuffisant" filières only when every one is (a student's filter is honoured);
  it says "rare" only from the rows' `rare` flags. Route colours are `--voie-*` tokens, never a zone's or the accent, always with the route's name.
  NO per-formation estimate from the group's national ratio (owner, 2026-12-13: `doublettes.estimate` / `estimateDoublette` are
  REMOVED and must not come back): measured on 2025's published pair lines, the ratio does no better than the bac général
  access alone (7 pairs of 8; MAE 7.3 vs 6.5 MATHS+PC, 9.9 vs 7.6 PC+SVT; rare pairs 9.7 vs 8.6) while moving the figure up to 20
  points in median. With no published figure and no similar-formations estimate, the pages show the formation's bac général
  figure, named « Votre bac général »: `voeux.figures` `route` (the route's estimated access, latest campaign) through `dblParts`
  (source "route", « ajusté à votre bac général : pas de chiffre pour vos deux spécialités », few candidates said), L'essentiel's
  `route()`. The group's national figures stay national (stage 1, « Détail national du groupe », the national curve); a year
  with no published line and no similar-formations estimate has no point on the pair's evolution chart.
  Red team `redteam_doublettes.py` (D1-D11; D10 keeps the estimate removed), CJ3 (the validation: the access alone must stay no worse than the ratio was).
- **Rapports publics (each formation's own report).**
  - Source: the report PDFs archived by the Internet Archive, harvested by the `suptracker-rapports` workflow (resumable;
    push `data/rapports/request.json` to continue) into `data/rapports/harvest/`. The CDX query is a PATH prefix (the
    archive sorts query parameters).
  - A report is used ONLY when verified: the code printed in its tables, or its link's `g_ti_cod` for older reports, AND
    its confirmed candidates = SIES `nb_voe_pp` for that code and session. One per (code, session), the latest capture.
    Never `ran_grp` as the identity: the report is frozen in July.
  - Rate = en_position / confirmed, the formation's access rate broken down by doublette, computed from published counts
    and shown with them. The table covers only candidates schooled in terminale in France since 2020-2021: say so.
    "Autres doublettes" is the FORMATION's own bucket. A published figure replaces the estimate, never sits beside it.
  - Jury texts live in `data/rapport_textes.duckdb` beside the warehouse (built and committed with it; they alone pushed it over 95 MB),
    read by digest (`rapports.texte`). Jury texts are verbatim and escaped, the staff's e-mail addresses and phone numbers masked (public repository, `rapports.mask_contacts`). Options (maths expertes...) are only QUOTED; never infer that an unnamed option
    does not count. The signature (a person's name) is never stored.
  - Credit: session, capture date and archived link on every card. Red team `redteam_rapports.py` (R1-R9).
  - Unread files (`--repair`, request mode "repair"): every other capture of the URL, as archived then rebuilt by qpdf
    (pikepdf); a rebuilt file is `ok_repare` only if COMPLETE (every page has text, the signature line is there), else `incomplet`
    and never used. Coverage is bounded by what the archive kept: the live fiches link the reports only during a campaign.
  - Live harvest (`scripts/rapports_live.py`, mode "live", schedule on main: daily from December to March, weekly otherwise, owner 2026-11-27): every fiche of the latest cartographie session,
    its report link(s) (relative, `&amp;`-escaped; only parcoursup.fr hosts), each PDF once (archive digest form), rows with
    `source` "live" in the SAME harvest files, hence the SAME verification. A closed site (404 / "indisponible") writes nothing
    (no daily commit). The page credits the fiche ("lu le … sur la fiche Parcoursup"), not the archive. Red team R8.
  - Not yet cross-checked (owner's choice, 2026-11-09): a LIVE report of a session SIES has not published (session > SIES's
    latest), with the formation code printed in its tables and coherent counts (confirmed > 0, en position <= confirmed), is
    kept with `recoupe` = false and marked "pas encore recoupé avec les chiffres de <session>" on both cards and in Mes vœux.
    An archived report, a published session (match or drop), a code SIES lacks in a published session: never. Red team R9.
- **Carte (map of formations).**
  - The zones are the `journey.stage2` rows (`/api/journey/stage2`), never recomputed. With no profile, there are no zones.
  - Two levels: type of diploma, then mention (`carte.diplome_of`, fixed rules on the published labels; every formation in
    exactly one type). Filters follow the Parcoursup map (statut, internat, aménagements, sélectivité, zones), each option
    with its count among what the other groups keep. Paid private institutions: the "Privés (payants)" box is unticked by
    default (Plan B's rule). Zones: `/api/carte/zones` = journey.stage2 per own type, `only=`.
  - Apprenticeship (owner's request, 2026-11-08): the offers of the LATEST cartographie session absent from the latest SIES
    campaign (`carte.apprentissage`, own codes) are LISTED only: no zone, no rate, no paid flag, never the main "Mes vœux" list (since PR 18: its own list, below), a link to their
    Parcoursup page (only `https://dossierappel.parcoursup.fr/`). Type and mention = the vote of the SIES formations carrying the
    same cartographie labels (`label_votes`); académie by UAI, else département. A private CFA outside State contract is
    `prive_app` (free for the apprentice, Code du travail L6211-1), ticked by default; never the paid `prive`. Filter
    "Apprentissage" (hors / en). Unknown selectivity is neither sélective nor non sélective. Red team C9.
  - Merge (owner, 2026-11-09): an apprenticeship offer of the SAME establishment (UAI, SIES or cartographie) for the SAME
    cartographie type and mention as an initial formation of the latest SIES campaign is attached to it (`rattachee`), never listed
    apart: the formation carries both labels ("formation initiale" + "apprentissage"; filter "hors" = `initiale`, "en" =
    `apprentissage`) and lists the CFA with its Parcoursup page (map card and formation page, "Bon à savoir"). Another
    establishment of the same town is NOT merged. Red team C10.
  - BUT by specialty (owner, 2026-11-21): a BUT's cartographie mention is « BUT - <parcours>,…,BUT - <specialty> »; `carte.but_specialite`
    takes the ONE item SIES publishes as a BUT specialty as the mention, the others as `parcours` (shown quoted on the CFA lines and on
    an offer listed apart); a BUT apprenticeship offer is attached to the initial BUT formation of the SAME specialty at the SAME UAI
    (the specialty is the mention of the merge rule), never across IUTs, even when it opens only some of its parcours (owner, 2026-11-21). `groupe_of("BUT", …)` groups SIES's « X Parcours Y » mentions
    under X. Red team `redteam_but.py` (BU1-BU7); C9 / C10 re-derive the rule.
  - Types in a list (owner, 2026-11-21): the cartographie files an initial formation under several types (« …,BTS - BTSA - BTSM ») and
    its offers under one; an offer whose labels no SIES formation carries whole takes `carte.part_votes` (the SIES formations whose
    type list CONTAINS its type, same mention label, ALL reading the same; split = raw label), and is attached at the SAME UAI to an
    initial formation of which its type is one part, same mention label and same reading (607 BTS offers read, 153 more attached).
    Since 2026-11-26 the export joins the lists with « | »: `harmonize.CARTO_LISTS` writes it back as « , » for every session
    (format only, the labels as before; red team TY6). Red team `redteam_types_liste.py` (TY1-TY6); C9 / C10 `rt_reading`.
  - Lighter mention filter (owner, 2026-11-21): only the GROUP changes, each formation keeps its label. `carte.groupes_of` (fixed
    rules): professional titles « FP - … » by the NSF domain of their RNCP fiches of the SAME title (`domaines.py`, `core.fp_domaine`
    built at build: active fiches first, one NSF 3-digit group, several in one sub-domain = its plurivalent X0 code, else « Autres
    titres : plusieurs domaines / domaine non publié »); BTS / certificate options under the diploma; BPJEPS / DEJEPS under their
    spécialité; a closed list of acronym prefixes and « - en apprentissage » out of the group name; a double licence under EACH of
    its two disciplines (`groupe2` in the layer, `carteGroupes` in the page, counted in both). Red team `redteam_filtres_mentions.py` (FM1-FM7).
  - The town and radius filter runs in the browser: no API call carries a position.
  - Each zone has its colour token AND its shape (rond, carré, triangle); every marker names its zone.
  - The base map is OpenStreetMap (owner's choice, 2026-11-08; the site's own drawn map was removed). Leaflet is self-hosted
    in `static/vendor/leaflet/` and loaded by the map page only (never the page shell, never a CDN); one tile URL
    (`CARTE_TILES`), the attribution, and a note that OpenStreetMap's servers see the IP address. The list works without the map.
  - The list is never sorted by chances. Red team `redteam_carte.py` (C1-C10).
- **Comprendre l'appel and Vraie sélectivité (owner, 2026-11-09).** The app PREPARES the choice of vœux: the student has no rank
  yet, so no page asks for one. Depth of call = SUM of the calling groups' last-called ranks (groups split the candidates) /
  ranked (`nb_cla_pp`), capped: at or beyond the ranked count it reads "toute la liste", never > 100 % (2022-2024: ~10 % of rows
  exceed). Per type: medians (depth; the three published timing shares, zero-admit rows out). Matrix: x = official
  `taux_acces_ens`, y = `pct_b + pct_tb + pct_tbf` (disjoint shares of the néo-bachelier admits); < 10 néo-bachelier admits or
  no rate = not placed; quadrant lines = medians of the selection; names describe a position, never a cause ("élite",
  "auto-censure" banned) or a chance. A formation the matrix cannot place (a quarter of a campaign) is NAMED under the graph
  with its reason (`selectivite.raison`) and its published counts, never only counted. Red team `redteam_appel.py` (A1-A7).
- **Formations semblables (owner, 2026-11-10).**
  - Used ONLY where the formation's own report lacks the part: no own bac général table (doublettes), no readable own texts
    (jury). Similar = same `fili` + `fil_lib_voe_acc`, same session. Verified reports only (`recoupe`); a concours report counts
    once (digest) WITHIN EACH group it covers, read from that group's own formation (Codex). FCIL and "Licence professionnelle" group unrelated formations, so they get none.
  - Doublette k: pooled over the reports that DETAIL k, with "all bac général" taken from the same reports; a formation's own
    "Autres doublettes" is never pooled. Thresholds: 3 reports and 20 candidates.
    The figure for the formation is an ESTIMATION: its bac général proposal rate x (k / all), capped at 100
    (`semblables.estimate`, page twin `estimateSemblable`). It comes before the bac général route figure; a published figure is
    never beside it. The formation page, the evolution chart and Mes vœux show the same figure.
  - Jury: COUNTS of reports per field and importance (the field's highest importance in each report), per specialty and per
    option cited; never a mean or a score. The card says "pas le rapport de cette formation", the fiche Parcoursup fait foi, and
    it links the formations' own pages. Precomputed at build (`mart.semblable_dbl`, `mart.semblable_jury`).
    Red team `redteam_semblables.py` (K1-K9).
- **Bac techno and bac pro, "votre ligne" (sprint 20, owner 2026-11-11).** Report rows of bac techno are a series + its two
  specialties, of bac pro the specialty; `voies.BT_RULES` (one explicit rule per printed label) and `voies.bp_key` (format-only
  normalisation; a reformed diploma keeps its own key) give each row a `voie` key. The student's row = own key, else the formation's
  own bucket, else nothing (`pick_voie`, page twin `pickVoie`); masked table = nothing, said. Published counts only, with the
  terminale-en-France caveat; zones unchanged. The choice lives in the stored profile and is sent only to `/api/voeux` (`voie=`).
  Red team `redteam_voies.py` (W1-W8).
- **Je me réoriente ou je reprends mes études (sprint 21, owner 2026-11-11).** The group outside terminale (reorientation,
  return to studies, other routes) is PUBLISHED by SIES ("autres candidats": `nb_voe_pp_at`, `nb_voe_pc_at`, `prop_tot_at`), used as
  published, never rebuilt from the series (review); none when proposals exceed candidates (58 rows of 2023-2024). "Accès estimé hors
  terminale" = `taux_acces_ens` x (group proposal rate / all proposal rate), capped at 100 and flagged, none below 20 candidates:
  always an ESTIMATION with its counts. NO zone (no mention or series is published for them), NO Plan B, NO "Compléter ma liste",
  the old bac series is not asked. Every read of the bac, specialties or mention goes through `bacProfile()` (null outside terminale);
  an académie picked with no profile is kept apart (`reoAcademie`), never a profile without a bac or a status. Profile `statut` ("terminale" / "reorientation", validated in `vxProfile`): Mon parcours opens
  `#/reorientation`, the summary tile shows the estimate instead of the zone, Mes vœux reads `/api/reorientation/voeux` (codes only,
  no-store, no analytics), the profile bar makes no zone request. The list (latest campaign, SIES formations of a cartographie type,
  never apprenticeship offers) is sorted by the student's académie then name, never by a figure; the académie stays in the browser.
  Red team `redteam_reorientation.py` (E1-E8).
- **Accompaniment (sprint 22, owner 2026-11-11).**
  - Calendar: the OFFICIAL PDF only (parcoursup.gouv.fr, fetched by the `suptracker-calendrier` workflow into data/calendrier/, every
    version kept; `calendrier_fetch.py` refuses any other host). One fixed rule per step anchored on its wording; a date is served only
    if every version prints it identically with its TRUE weekday (the first 2027 version's heading says "samedi 10 juin 2027", a
    misprint), else "date à vérifier sur parcoursup.gouv.fr". The step names are official; "Sur SupCompass" is our own text, kept apart;
    "le calendrier officiel fait foi". `/api/calendrier` and `.ics` are shared-cached (no parameter); PDFs are kept out of the Vercel bundle.
  - Seconde / première: three specialties of première -> the three terminale doublettes; each cell is stage 1's `share` of THAT
    doublette in THAT filière (composition of admits), rows ordered by destination share, never a chance or advice.
  - Shared list: `#/liste/<codes>[/<profile>]`, everything after "#" (never sent to a server, nothing stored). Codes as the stored list
    (digits, 1-9, deduplicated, max 10); the profile ONLY if the student ticks the box, whitelisted keys (series, specialties, mention,
    route, statut), never the académie or the lycée; an invalid series or mention = no profile (never a default). Zones only with a joined
    terminale profile, the estimate outside terminale, official rates otherwise. "Ajouter à ma liste" merges up to 10 and never replaces
    the recipient's list or profile. Printing hides menus and buttons and adds the date and the "pas des chances" line.
  - The adult page (`#/accompagner`) addresses parents and teachers, still in vouvoiement. Red team `redteam_accompagnement.py` (T1-T8).
- **Journey menus and "Mon profil" (sprint R1, owner 2026-11-11).** Phone bar: Explorer, Mon profil, Mes vœux, Calendrier + Plus
  (the six reading aids + Parents et professeurs); wide screen: the same four, "Comprendre ▾" (comparator, appel, sélectivité,
  spécialités, qualité, glossaire), Parents et professeurs and the profile chip (escaped, `vxProfile`, hidden on stats and a shared
  list). Explorer = Formations (the one search page, sprint H) | Métiers (`explorerViews`) + every formation page; Mon profil = `#/profil`, `#/parcours` (shown as
  "Où je me situe"), `#/reorientation`, `#/premiere`. `#/profil` is the ONE place the profile is edited (`profileForm`, `readForm`):
  situation first, only its fields, each with what it is used for; first save explicit, later changes saved at once; outside
  terminale the stored fields are kept and no bac field is invented; erase asks first. Profile prompts link `#/profil`. A new page
  needs a TAB_OF entry and a closed analytics route. Scroll (audit, 2026-11-23): each history entry keeps its position in its
  state (`savedY`), a new entry opens at the top, back/forward returns to it after drawing, `history.scrollRestoration = "manual"`.
  Red team `redteam_navigation.py` (U1-U9).
- **"Pour votre profil" (sprint R2, owner 2026-11-11).** L'essentiel shows the official access rate, then ONE figure for the profile
  with its source in words (`profileRate`, `profileRateTile`): the figure the "Selon votre bac" card shows, same rules, same order:
  bac général = own report row (doublette, else its "Autres" line) when the report has a bac général table (no row = said, never an
  estimate), else similar formations, else the card's "votre bac" row (the national-group estimate was removed on 2026-12-13); bac techno/pro = own report line
  (`pickVoie`), else the card's "votre bac" row (this formation's route proposal rate, the page's campaign, "peu de candidats"
  below 20; never Plan B's latest-campaign estimate: review). Route rates and estimates are read at the PAGE's campaign (their
trend entry; the top-level figure is the lineage's latest: Codex). Report figures carry their counts; no two distinct specialties = a
  link to Mon profil. Outside terminale the estimate takes the profile's place. Published replaces estimate, never beside it.
  Owner, 2026-11-18: the official rate and the profile's figure are ONE cell (`accesTile`, two halves + one short sentence saying
  what each is), spanning two columns; then the zone, admits, robustesse and jobs tiles: 5 tiles with a terminale profile, 4 otherwise. Two DIFFERENT specialties in terminale, one artistic at most (owner, 2026-11-12): the
  form's second list never offers the first; the pair is made distinct BEFORE it is saved (`spe2Of`, a swap), a stored identical
  pair shows "Choisissez" and a warning, never another specialty it does not carry (Codex). Red team
  `redteam_tauxprofil.py` (Z1-Z6).
- **Advanced filters (sprint R3, owner 2026-11-12).** One definition (`filtres.py`, served as META.filtres): capacité (< 20, 20-49,
  50-99, ≥ 100 places, `capa_fin` of the row's campaign), phase complémentaire (`acc_pc` > 0 of the row's campaign: past ADMITS, never
  places this year, said), statut (`carte.statut_of`), taux d'accès officiel (4 bands; no rate = no band), zone (read in the browser for the stored profile). Lower limit in, upper out, twin `filtreBand`. Owner, 2026-11-16: the
  server-side filtering (`/api/search?avance=true`, a profile read with the search) is REMOVED: `/api/search` takes no R3 or profile
  parameter (sent anyway: nothing changes, nothing recorded), `filtres.py` keeps `vocab`/`band` only; every group is counted in the
  browser with the others applied, never a sort by a figure. Red team `redteam_filtres.py` (FI1-FI9; FI2-FI4 check the removal).
- **Visual improvements (sprint R4, owner 2026-11-12).** A zone = its token + its shape + its name, through ONE helper (`zoneShape`,
  `zoneMark`, `zonePillHtml`, `zoneBadge`: rond sécurité, carré cible, triangle ambitieux, an empty ring otherwise, `--zone-autre`);
  never a zone drawn by hand, never the colour alone. Search results are the map list's `carteCard` (sprint H; `resultCard` is gone): zone token
  as the left edge only with a readable profile (never the accent), the OFFICIAL rate labelled, the bac lines (report, else an
  estimation starred and said, "peu de candidats" below 20). Colour means something only for zones, bac routes and the accent: other chart
  series use the neutral ramp `--c1..--c6` (ordered, far from every semantic colour) plus a dash (`seriesDash`, `lineLegend`); every
  chart has an accessible name; no emoji marker (drawn `ICONS`). Pill text >= 4.5:1 on every zone fill. Red team
  `redteam_visuel.py` (VI1-VI10).
- **Continuous average (sprint R5, owner 2026-11-12).** Six bands: rattrapage (8-10, counted in "sans mention" by SIES), sans mention
  (8-12, centre 11), AB 12-14 (13), B 14-16 (15), TB 16-18 (17), TBF 18-20 (19). An optional average (8-20, to the tenth) sets the band
  and places the student INSIDE it: share = (lower bands + w x the band) / known mentions, w = truncated normal (sigma 1) centred on
  the band (the zone's reading), the uniform spread the other end of the range, the band's bottom and top the published bounds; a zone
  is "incertain" when the uniform reading gives another zone; bac général bounds mixed with the same w. No average = the band's top
  (w = 1, the pre-R5 reading, unchanged). Never a chance: SIES publishes no marks and no candidates by mention. Every zone route takes
  `moyenne` (same zone everywhere); a mismatch / rattrapage >= 10 / out of range is a 422; an answer read for an average is never
  shared-cached; the repère keeps only the access-rate range then; a shared list never carries the average. The page sends the
  profile's own codes (`mentionParams`; the map's old `sm` code is read as sans mention). Twins `withinBand`, `positionMoyenne`.
  Red team `redteam_moyenne.py` (MO1-MO9).
- **The average stays in the browser (sprint R6, owner 2026-11-12).** The page sends the BAND only (`mentionParams`, rattrapage ->
  sansmention) and reads the zone itself from each row's `lec` (counts + per-campaign series bounds of the band and the band below +
  `ferme`/`fragile`): twins `lire`/`relire`/`relireVue` of stage 2 with `moyenne`, `planBLocal` / `completerLocal` over `pool=true`
  answers (every candidate the average-independent rules keep, with `dist` and `tb`), `voeuxLocal` + `readList`, `carteZonesLocal`
  (`lecture=true`). No average = the answers as served (no pool). Since sprint H no page sends the average (the search page reads
  its zones in the browser like the map). The server's `moyenne` reading stays the ORACLE: any change to
  stage 2, Plan B, Mes vœux or Compléter must keep its twin equal. JS `erf` is a ~1e-15 series (never Abramowitz-Stegun again).
  Red team `redteam_lecture.py` (LE1-LE9).
- **"Construire ma liste" (sprint R7, owner 2026-11-12).** `#/guide` (tab "Mes vœux"): five steps (profil, explorer, vœux, a SURE
  safety, partager), statuses from what is in this browser only (profile, list, flags `guideVu` set by `viewFormation`, `guidePartage`
  by the share card); step 4 reads the list with the profile bar's `vxQuery` + `voeuxLocal` (reused when the bar has it; no request
  without a readable profile, outside terminale or with an empty list); outside terminale step 4 is "sans objet" and links
  `#/reorientation`. No event of its own (the page view only, closed route list). Home card before the four doors, link in Mes vœux.
  Red team `redteam_guide.py` (GU1-GU8).
- **Accessibility, WCAG 2.1 AA (sprint R8, owner 2026-11-12).** `<main id="view" tabindex="-1">` is NEVER a live region; one
  `#sr-status` (role status) says "Page : <h1>"; after every navigation (`route` -> `routeView` -> `a11yAfterRoute`, errors included)
  the tab title is "<h1> — SupCompass" and the focus moves to the h1 (not on the first load); a route the student left before it ended (`routeSeq`) never moves the focus,
  announces or shows its error (Codex). Every page has exactly one h1, headings
  in order. A skip link is the first Tab stop. `.scroll` tables become focusable named regions (`a11yScrollRegions`, unique names).
  Tooltips: the text is the button's `aria-label`, Escape hides it. Form fields use `--line-input` (>= 3:1); text and links >= 4.5:1;
  no empty `<th>` (sr-only label); a field error sets `aria-invalid`; a link's accessible name CONTAINS its visible text (WCAG 2.5.3:
  never an `aria-label` replacing it, the explanation as `sr-only` text; axe-core runs nightly). Nothing may overflow 320 px. `seo.page` fills the shell's
  `<main id="view" ...>` whatever its attributes (it raises rather than serve a page without content). Red team `redteam_a11y.py` (A1-A6;
  A4 runs axe-core when installed).
- **Searching from the map (sprint R9, owner 2026-11-12).** Wide screen: filters + map left, list middle, chosen formation right;
  several diplomas and mention groups at once (`carteSelection`, stored selection never trusted, one cacheable answer per diploma);
  choosing in the list never moves the map. Mentions grouped by FIXED rules only (`carte.groupe_of`: double licence = unordered pair,
  `DL_DISCIPLINE` with Économie = Économie et gestion, Gestion apart (owner); `FAMILY_RULES` for CUPGE/CPES; licence near-duplicates);
  French order (`sort_key`). Formations with no SIES type are read by stage 2 under `J.SANS_TYPE`, ONLY with `only` codes (map, Mes
  vœux, Plan B and Compléter with the untyped formations of the same filière, search zones). Three figures per formation: official
  rate; the doublette figure from `voeux.figures` (shared with Mes vœux, `/api/carte/chiffres` <= 40 codes, coarse profile; bac
  techno/pro lines picked by the page, the series is never sent); the average's position among the admits as a RANGE from `lec`,
  "estimation", never an access rate or a chance (none is published by mention). Red team `redteam_carterecherche.py` (CR1-CR10).
- **Map page as on Parcoursup (sprint R10, owner 2026-11-13).** Filters left, list middle, map right (sticky); a formation chosen on
  the map is pinned atop the list. Nothing ticked in a group = everything (diplomas included: one cacheable answer each; the layer is
  built ONCE per warehouse, `carte._LAYER`); list first, zones after. Card: statut + selectivity badges, official rate, rate per bac
  route (`carte.bac_lines`: the cross-checked report's en_position / confirmes over the route's lines incl. "Autres", masked = "non
  publié" even when the report prints no line (a report exists apart from its detail rows: Codex); no report = `journey.series_access_sql` estimation, starred and named, fragile < 20), the most represented line among the
  admits (route with the most SIES admits, tie = none; that route's report line with the most `acceptes`, never "Autres"; tie =
  "ex æquo"), profile figures, Mes vœux / Comparer (basket, 6) / Fiche. Sorted stats first then name (punctuation off), never by a
  figure. Red team CR11-CR13 in `redteam_carterecherche.py`.
- **One search page (sprint H, owner 2026-11-15).** No search bar in the shell; the list search and the map are ONE page
  (`#/carte`, "Rechercher une formation"; `#/s/<mots>` opens it with its words, `carteUI.pendingQ`). Bar: keyword + place (town
  with a radius, département, région, académie: `carteLieux` / `carteLieu`, accents and case off, a code alone). The keyword goes to
  `GET /api/search/codes` (`api.keyword_codes`: the engine's codes, each ONCE at its first rank since the engine answers per
  campaign; no-store; one audience event, the cleaned words only) with, as `near`, the STORED profile's académie when the layer
  knows it (owner, 2026-11-16: the engine's own tie rule, equally relevant results only, never a filter; never the typed place, a
  filter or `reoAcademie`; never recorded); the place, the radius, every filter and the average stay in the
  browser (the layer carries `region`, `dep`, `dep_lib`). Filters = `<details class="dd">` dropdowns, one open at a time (Escape,
  outside click), a group marked only when it differs from its default, options counted with the other groups applied, one reset;
  folded under "Filtrer (n actifs)" on a phone, list before the map there. NO filter field of the earlier pages may be lost
  (owner, 2026-11-16): type, mention, statut, académie (its own dropdown, `CARTE_ACADS`), apprentissage, internat,
  aménagements, sélectivité, capacité, phase complémentaire, taux, zone, keyword, place + radius (red team RS9). Order (figures first; with a keyword, the number of typed words the formation's names carry, `api.words_matched`, lot 1 PR 13; then distance, the engine's
  relevance, name; never a figure). The home has no switch and no search field (door + hero link). Shared link (owner,
  2026-11-16): `#/recherche/<parameters>` (`carteShareLink` / `carteShareRead`, after "#", never sent): words, TYPED place + radius,
  types, mentions, groups differing from their default; NEVER "Ma ville", the zones or a profile key; every value checked on opening
  (unknown = dropped), the reader's zone filter cleared. Red team `redteam_recherche.py` (RS1-RS10).
- **Trust and compliance (sprint Q1, owner 2026-11-13).** Five pages from ONE source (`legal.py`): À propos, Contact, Mentions
  légales, Confidentialité, Accessibilité, served at `/<slug>` (indexable, sitemap, readable without JS) and to the app by
  `/api/page/<slug>` (`#/info/<slug>`); the footer links them on every page. Publisher = "M. N. HAJJI, à titre personnel", also
  publication director (owner's wording; never another name). Legal notice: host Vercel Inc. + postal address, LCEN sentence,
  every `sources.py` source "en_ligne" with its licence (generated). Privacy: every third party a page loads is named (only the
  OSM tile host today; a new external host needs its operator in the page and in red team QC2's OPERATOR table), retentions
  read from the code's constants. Accessibility: "non conforme" until an RGAA audit exists, never "partiellement/totalement
  conforme". The privacy page says every PERSONAL parameter a page sends (série, spécialités, mention band, voie, the
  académie with Plan B/stage 2/Mes vœux and the search's equal-relevance ties, the list's codes; the search sends its typed words and that académie only; never the lycée):
  red team QC2's PERSONAL table fails on a parameter sent and not said (Codex). Contact form (`contact.py`): closed subjects,
  10-1,000 characters, optional reply address, hidden field, 5 per visitor-day then 300 a day (the visitor's cap checked FIRST:
  a blocked visitor never consumes the global quota; one atomic Lua script in Redis), ONLY the form's fields + day stored (no IP,
  user agent or pseudonym), 12-month TTL per message, fails CLOSED (503 "non envoyé"; on Vercel without Redis the store is
  `Unavailable`, never /tmp), submitted off the event loop (`run_in_threadpool`), read/deleted on `#/stats` with the stats
  token (escaped). Tagline = `legal.TAGLINE`
  everywhere ("les vrais chiffres" is gone). Red team `redteam_conformite.py` (QC1-QC11).
- **Security (sprint Q2, owner 2026-11-13).** ONE definition (`securite.py`), one middleware (`_security` in api.py, the
  outermost): every answer, errors included, carries the CSP (scripts/fonts/data from 'self' only; images 'self', `data:` and
  the map's tile host = `securite.TILE_HOST` = app.js `CARTE_TILES`; inline style attributes allowed, NEVER inline script or
  eval; object-src/frame-ancestors 'none'), nosniff, Referrer-Policy strict-origin-when-cross-origin, Permissions-Policy (no
  camera/microphone/geolocation/payment/USB), X-Frame-Options DENY, COOP same-origin, HSTS on HTTPS only; FastAPI's /docs and
  /redoc alone get the wider CDN policy. An unhandled error is logged and answered with a plain 500 (headers, no traceback).
  HEAD = GET without a body on every route, except the search (it records an event). The contact form refuses a cross-site
  post (403: Sec-Fetch-Site cross-site, a foreign or `null` Origin) and a non-JSON body (415). A new external host a page
  loads needs the CSP, the privacy page and red teams QC2 and SE2. Never an inline `on…=` handler, `javascript:` URL or
  `eval` in the page code. Red team `redteam_securite.py` (SE1-SE10, SE4 = 1,827 hostile requests, SE9 browser CSP check).
- **Speed (sprint Q3, owner 2026-11-13).** The map reads ONE compact layer (`carte.couche`, `/api/carte/couche`): rows of values
  under key templates, DICT_KEYS strings sent once, built and gzipped ONCE per warehouse (round-trip checked at build; ETag, 304,
  Vary, public cache); `base` = what the list, the map and the filters read, `details` (`carte.DETAIL_KEYS` = app.js
  `CARTE_DETAIL_KEYS`: bacs, majo, offres_app, fiche) = what only the cards read, loaded after the list ("chargement…", cleared on
  failure). base + details = /api/carte/formations for every diploma (red team VT1, page twin `coucheDec`). The list, the map and
  the filters must never read a detail key. Zones: `journey.stage2(types=…)` reads several types in ONE query (same rows: each
  is read from its own lineage, VT2); `/api/carte/zones?diplome=*` = every diploma at once (the page when nothing is ticked).
  `journey.group_applies` and `_fold` are memoised (pure: never make them depend on mutable state). Budget on an emulated phone
  (Pixel 5, CPU x4, slow 4G): list < 9 s, zones < 15 s (VT6, `--browser`). Red team `redteam_vitesse.py` (VT1-VT8).
- **Speed on a phone (sprint Vitesse, owner 2026-11-16).** Search page counts: `carteFacets`, ONE pass (equal to `carteFilter`
  option by option; never a filter per option again); folded names cached (`carteText`); the sort by name = the per-layer rank
  of one `FR_COLL` (`carteNameRank`, equal names share a rank). Zones asked beside the layer; the cards' badges (`/api/reconnaissance`) are asked after it and never awaited before the first draw (2026-12-08, VT6 list 9.3-10.1 -> 7.7-8.4 s): the cards are redrawn when they come, the panel then too unless the zones' redraw is still due or the phone's « Filtrer » is folded (redrawn on opening); with a profile the details wait
  for the zones; the badges never delay the heading. Brotli bodies of the parameter-less heavy answers (layer base/details,
  `/api/reconnaissance`) are built ONCE at build (`precomp.py`, brotli in requirements-pipeline only, never at serve time),
  stored in rapport_textes.duckdb under the SHA-256 of the exact JSON, served only when that digest matches and the browser
  accepts br (own ETag, `-br`), else gzip. An answer built from SQL rows without ORDER BY is written with sorted keys
  (digest stable across processes). Mes vœux and the guide reuse the profile bar's request (`profileBar.req`). Red team
  `redteam_vitesse.py` VT9-VT11 (+ VT6 phone budgets: keyword < 2.5 s, filter < 1 s, zones < 11 s; « Où je me situe » < 5 s,
  jobs search results < 1 s, a job page's diplomas < 5 s: measured 2.4-2.7 s, 0.1-0.2 s, 2.2-3.1 s, no bottleneck found).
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
- **Home and formation page on a phone (sprint Q5, owner 2026-11-13).** The home has ONE main action, `homeCta()` in the hero
  right after the title and its sentence: "Créer mon profil" (#/profil) without a profile, "Voir où je me situe" (#/parcours) with
  one; it is the only filled (accent) control in `<main>`: other calls are outlined buttons or links (the Liste/Carte/Métiers switch
  is an outlined pill). Without a profile, the profile bar is hidden on the home only (the router passes "accueil"). On the
  formation page the main action is "Ajouter à mes vœux" (`voeuButton(cod, true)`, only when it can be added), "Comparer" is
  secondary; the tab bar is sticky (`top: 0`, opaque) and an opened tab shows its panel under it; the tabs start within two
  phone screens. The map is its own stacking context (`.leaflet-container { isolation: isolate }`): it never covers the phone's tab bar. Red team `redteam_mobile.py` (MB1-MB8; MB6 = Chromium's accessibility tree, the README gives the manual
  NVDA/VoiceOver protocol).
- **Evaluation grids of the Parcoursup fiches (owner, 2026-11-13).** Read on the LIVE fiche (`scripts/fiche_parse.py`, harvest
  `scripts/fiches_grilles.py` into data/fiches/, workflow mode "grilles", daily "quotidien" = live + grilles): global view (field
  weights, sum 100, "Au total" 100), detailed view (criterion, elements, importance 1-4 whose label and "n sur 4" agree, captions
  repeating the weight), attendus nationaux / complémentaires, conseils. Any inconsistency rejects the WHOLE fiche (reason kept);
  the build (`grilles.py`) checks again and drops a formation whole, never half shown. Published values verbatim, escaped, never
  merged, averaged or scored, never a chance; the card names the fiche's own campaign, "la fiche fait foi", "lu le …" + link.
  A one-field grid (Geipi Polytech) has no "Au total" row; an apprenticeship fiche prints "n'examine pas les candidatures"
  (kept verbatim, `info`); an error page is not a fiche (failed read, stored grid kept); `fiche_parse.VERSION` re-reads first the
  fiches an older reader could not use. E-mail addresses and phone numbers are masked at reading (the fiches name people), and so
  is every page the repository keeps. Texts once by digest (`textes.csv.gz`
  members appended; `grille_texte` and the grids' JSON `grille_data` in rapport_textes.duckdb, never in the warehouse: 95 MB budget). The fingerprint takes the content files and the (code, status) of etat.csv, never its dates (Codex); data/fiches
  stays out of the Vercel bundle. Jury tab: the grid first, then the own report (or the similar formations'). Red team
  `redteam_grilles.py` (GR1-GR9; GR1 = an independent BeautifulSoup reading of the saved pages).
  Owner, 2026-11-18: with both the fiche and the jury's OWN report, the jury tab is ONE card (`juryMerged`): the fiche first and
  prevailing (its grid replaces the report's criteria, said; its advice the report's); the report adds only what the fiche does
  not publish (specialties, options, eliminating criteria, how the files were examined, algorithm) under its session; with no grid
  the report's criteria come back, said; both sources credited. GR10.
- **From each job to Parcoursup (owner, 2026-11-14).** `parcours.py` reads each job's route BACKWARDS from the diploma Onisep
  requires (else names): direct (a Parcoursup diploma), Onisep's continuations (`poursuites_etudes`, <= 4 steps, a branch ends at a
  Parcoursup diploma), then FAMILY_RULES (one per family, written from Onisep's access texts: PASS/LAS for MMOPK, engineering, business,
  architecture, IEP, DN MADE, art, DCG, law, vet, ONE RULE PER paramedical profession to its own programme only (Codex); a master
  containing a licence's name), then the job's own name, then
  Onisep's "métiers associés" (flagged). Rules match the FOLDED text (no accent, apostrophe or hyphen). An entry = a Parcoursup group of
  the latest campaign with its count and places, counted once; per job, entries ranked by places, the prefix reaching 80 % open, the rest
  folded; places are a proxy (said). An entry lists its OWN formations (the SQL group it counts, <= 400, own title), never a search on
  its label; the architecture rule excludes computing labels (Codex). Coverage of the jobs needing higher studies measured at build (`core.parcours_mesure`, >= 80 %,
  87.1 % on 2026-11-14), printed; a job at the bac or below says "pas d'études après le bac" with its Onisep diploma links. Never a
  chance. Red team `redteam_parcours.py` (PA1-PA8, built on a copy of the warehouse).
- **Étudier là-bas (sprint V1, owner 2026-11-15).**
  - Badge = the State label the LIVE fiche prints (`fiche_parse.badges`, version 3, `data/fiches/identite.csv`), sorted by fixed rules
    on its words (`reconnaissance.RULES`), the label verbatim beside it, "la fiche fait foi". Engineer (CTI) = grade de master; a prépa
    is controlled, not a diploma; an unknown label stays "autre" and is listed in `meta.reconnaissance_audit`. No label = "Aucun label
    de l'État sur la fiche", NEVER "non reconnu"; RNCP without a label only from a Parcoursup title naming a professional title.
    Lists read `/api/reconnaissance` (no parameter, shared-cached).
  - Cost (owner's choices: a monthly TOTAL as a range, line by line with its source; a 20 m² studio): rent = 20 m² x the Carte des
    loyers 2025 interval (1-2 rooms, charges included) of the formation's town AND department, zone-predicted communes flagged, no
    match = no rent and no total; Crous residences <= 10 km (rent only when the text prints euros, closed ones out, https links);
    every other item is a NATIONAL mean of the OVE 2023 survey (brochure kept in data/sources, amounts transcribed, red team V5
    checks the PDF), POSTES_COURANTS in both bounds, POSTES_SELON in the upper one only, the survey's rent and child care never.
    Fees verbatim from the fiche; an amount only from a plain sum of euro amounts. Year = 10 months + fees + CVEC (when printed),
    only when every part is known. Always "estimation", never a budget or a promise; only the rent is local (said).
    Red team `redteam_vie.py` (V1-V9).
- **Bac techno / pro, apprenticeship, demand, distance (sprint V2, owner 2026-11-15).** The profile already carries the bac route:
  no new door, everything merged into the existing pages.
  - Demand = `nb_voe_pp / capa_fin` (published counts, labelled), placed per (campaign, `fili`): >= p90 "Forte demande" (lists),
    >= p75 "Demande élevée"; < 20 formations or no places = no position. Always "pas peu de chances", never a zone colour.
  - Apprenticeship: free tuition (L6211-1) and a salary in words with the official simulator, NEVER a computed amount (since PR 18
    the official table is QUOTED, below); links on La bonne alternance and the quoted service-public page only. The BTS route comparison is the MEDIAN OF ESTABLISHMENTS publishing (Inserjeunes has no headcount),
    >= 5 DISTINCT establishments per route (a multi-code UAI = the median of its own rows, counted once; built after insertion.build:
    Codex), labelled, on every BTS page. `propose` = an attached offer or a SIES apprenticeship formation.
  - Size: `mart.tension` stores the classes only (ratio re-read from formation_year); the communes are ONE zlib JSON value in
    `rapport_textes.duckdb` (as a warehouse table they pushed it to 95.96 MB).
  - Distance: `/api/communes` (API Géo, no parameter, public cache), searched and computed in the browser; the town lives in
    `store.villeDepart` (validated), never sent. Owner, 2026-11-15: the town is ENTERED ONLY in "Mon profil" (`villeField`,
    `bindVille`, erased with the profile); the formation page only READS it (L'essentiel line + cost tab, no input there), the map
    offers "Autour de ma ville", Mes vœux prints each vœu's distance (`kmFromHome`, the rows' lat/lon). Red team VP4, U4.
  - Grids harvest: a page titled "Fiche formation" is a fiche (never the closed-site words); failed fiches re-read next run;
    gone from the cartographie = `hors_campagne`. Red team `redteam_voiepro.py` (VP1-VP8), grilles GR5.
- **Financer vos études (sprint F, owner 2026-11-15).** Every amount, condition and link is READ from the official pages
  (`suptracker-aides` workflow, official hosts only, into data/aides; service-public, etudiant.gouv.fr, CVEC; Légifrance refuses
  robots) by ONE fixed rule per item in `aides.py`; a rule that stops matching drops its item and names it in the audit, never a
  typed fallback; data/aides is in the warehouse fingerprint. Never the student's échelon (the official simulator), never a promise,
  the bourse never subtracted. The boursier's year drops the CVEC, and the fee ONLY for a public establishment whose fiche fee is 0
  or a national tariff of the year (the official table, every row up to "Transfert d'inscription"); IFSI/EFTS = the Region's
  sentence, no Crous table; overseas = +majoration on every échelon. Mention, bac route and académie are compared in the browser
  (`aidesHint`), never sent. vie.py's CVEC and meal must equal the official pages. Page links: `.gouv.fr` https only.
  Red team `redteam_aides.py` (AI1-AI8).
- **Nos chiffres et ceux de Parcoursup (owner, 2026-11-16).** `chiffres.py`, a `legal.SLUGS` page (`/nos-chiffres`, `#/info/nos-chiffres`):
  what the fiche shows (global figures; « selon mon profil » = terminale only, by bac type, not comparable, as the fiche says), why no
  probability, what the site adds, why two figures may differ; the fiche prevails. Every red team listing the trust pages lists it.
- **Journées portes ouvertes (owner, 2026-11-16).** `jpo.py`, workflow `suptracker-jpo` (daily; `jpo_fetch.py`): Onisep Idéo-Structures
  sup + secondaire (ODbL credit on the card), every changed version kept, older ones from the Internet Archive; the establishments'
  sites (Onisep « voir » link, cartographie site; robots.txt, masked lines around « portes ouvertes » only). Season = 1 September Y-1 to
  1 May Y included (owner); the season shown contains today else the next. A future date must be in the LATEST Onisep version (or on
  the site); a passed date of the season is shown « passée ». A site date needs its year or a TRUE weekday, the keyword's own
  line (or a short heading above it), no « publié le », no collège line; it only CONFIRMS Onisep's dates where the establishment
  has some (sites show other campuses: first real run), is added « à vérifier » only where Onisep has none, never from an agenda
  page (> 4 dates a season). The formation's own fiche texts (data/fiches, attendus complémentaires / conseils / info) are read the
  same way (mostly last year's dates: the period); no date of its own = its UNIVERSITY's (Onisep « université de rattachement »,
  a university only), named « Université X » (owner, 2026-11-16). Owner, 2026-11-18: the card « Portes ouvertes et webinaires » is the
  FIRST card of « Y entrer » (before the SIES indicators; never in « Combien ça coûte »), on-site and online sessions apart (Onisep
  « en virtuel »); a formation recruited through a concours of `jpo.CONCOURS` (Puissance Alpha, Avenir, Geipi Polytech, SESAME,
  Advance, ACCÈS: label words) also shows the concours's webinars and information days read on its OFFICIAL site (same workflow,
  data/jpo/concours/, `concours_events`: event word and date on one line NAMING the concours (`CONCOURS_NAMES`: agendas list single schools'
  events), a day range from its first day, never registration/exam/results lines, > 12 a season =
  agenda), each « à vérifier » with the page and the day read; the site is shown only when read AND naming the concours. J11. The jpo_* tables live in rapport_textes.duckdb (`jpo._src`), never in the
  warehouse (it went to 95.7 MB with them). No date = a PERIOD by
  thirds of the month (1-9 début, 10-20 mi-, 21-31 fin) from at most 3 past seasons, « aux alentours de mi-janvier », never a day,
  « à confirmer ». Exact UAI only (SIES latest, then cartographie). Line in L'essentiel + card first in « Y entrer » (owner, 2026-11-18). Red team
  `redteam_jpo.py` (J1-J10).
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
- **Combien gagnent les diplômés ? (PR S1, owner 2026-12-01).** `salaires.py`, card after the insertion card in « Emploi et métiers ».
  InserSup's THREE published values (net monthly, full-time equivalent, salaried employment in France, 18 months), as published, with
  the class and who is counted; the salary class is read from the type's national row (`salary_year`: 2022 when employment reaches 2024),
  never assumed; licence = the university's masters of its discipline (by leavers, NEVER by salary; masked counted, parts named) + totals
  + « toute licence générale »; schools = their own totals (Paysage id), all entry routes (said); BUT = « pas de salaire publié ». The
  Céreq median income (3 and 6 years, NOT full time) lives in this card only (one figure, one place). Never « vous gagnerez ». Recruitment
  firms' salary guides are NOT used (owner, 2026-12-01: reuse reserved, placements-based, executives in Île-de-France). Red team
  `redteam_salaires.py` (SA1-SA5).
- **Combien on gagne, par métier (PR S2, owner 2026-12-01).** `salaires_metier.py`, job-page tab « Combien on gagne ». Insee salaries
  per detailed profession (workflow `suptracker-salaires`, data/salaires, out of the bundle, in the data fingerprint): only the MEAN net
  monthly full-time-equivalent salary is published (no median), private (2025) and public (2024) apart, + the under-30 band. Job -> ROME
  -> FAP-2009 (sprint 13) -> PCS 2003 (Dares xls) -> the SAME Insee PCS-ESE code, never a guess (2017 split codes unlinked). The RANGE
  over professions, never an average; professions by headcount, never by salary; « en moyenne / pas de médiane », the under-30 band is
  not a starting salary, name links « moins sûr », never « vous gagnerez ». The Dares portraits page refuses robots (owner may commit
  its file). Red team `redteam_salaires_metier.py` (SM1-SM9).
  PR S3 (2026-12-01): the family's professions of the self-employed PCS 2003 groups (1, 2, category 31) are named « à son compte »
  (an independent's income is not a salary: « ces chiffres ne comptent que les salariés »; Insee still has the salaried part of some,
  23x, 311C, 210X); its salaried professions with no Insee row are named « sans salaire publié », never given another's figure.
  Insee publishes NO table PCS 2003 (household, the Dares codes) -> PCS-ESE (PCS-ESE 2017 = 2003 + 17 public codes): a household
  code the PCS-ESE splits is linked only once the owner confirms its split.
  SM7 reads the groups from Insee's own PCS 2003 files (data/salaires/insee_pcs_*), never from the module's rule.
  PR S4 (owner, 2026-12-01): `PCS_ESE_SPLITS` = the confirmed splits (342e -> 342f/g/h, 342a -> 342b, 561a -> 561b/c, 461a -> 461b,
  543d -> 543g/h, 656a -> 656c; 352b is not split, Insee publishes no salary for it): a profession reached that way names the older
  one (`via`); a new split only with the owner's confirmation. SM9 checks each against Insee's own PCS 2003 / PCS-ESE 2017 lists.
- **Robustesse 2035 per job (owner's PRD, 2026-11-16).** `robustesse.py` (model 2027.1), jobs first, formations next. The owner
  LIFTED « never one composite score » for this feature only, with guardrails: « estimation du modèle », the MEDIAN of the three
  scenarios with min-max under it, components always shown, sources + years + model version, « données insuffisantes » (no number)
  when confidence < 0.4. IA = 100(1 − Exp(1 − Aug)): Exp = OIT 2025 as published, Aug = AEI May 2026 augmentation/(aug+automation)
  via official O*NET→ISCO links (else SOC major groups, flagged). Dem = 0.5 Cedefop + 0.3 Métiers 2030 + 0.2 BMO, FIXED bounds
  (BOUNDS), never min-max. Cedefop France 2021 break (owner's rule): EU-27 growth when |2020→21| > 25 % or |FR − EU| > 30 points,
  replacement French. R = (0.35 IA + 0.25 Dem)/0.6; S1 Exp × the OECD « +1 cognitive » ratio (else ×1.25, cap 1) Aug×0.8, S2 central, S3 = Métiers
  2030 low-carbon variant. Confidence = min(freshness weighted, observed links, agreement, coverage); agreement = min(Cedefop/M2030,
  OIT/OECD RANK gap: > 15 points lowers it, floor 0.5). OECD (owner, 2026-11-17) = cross-check only, NEVER in the exposure (other
  notion and scale, r = 0.02); both ranks printed side by side. ESCO green-skill share per ISCO-4 (owner, 2026-11-17) = a CONTROL printed
  beside S3 with the national median, never in the score, scenarios or confidence. The page LEADS with a repère (owner,
  2026-11-17: the scores are a tight bell): top / bottom 20 % of the scored jobs' medians (cut points measured at build,
  `with_repere`), then three plain facts (Cedefop positions per 100 jobs, AEI uses out of 10, BMO hirings out of 10); the score and
  everything else in « Détail du calcul », never before it. Reachability never enters. Tables r35_*
  in rapport_textes.duckdb (`_src`). Red team `redteam_robustesse.py` (RB1-RB11).
- **A job's robustesse read like a formation's (PR R1, owner 2026-12-01, option B).** Five levels among the scored jobs, scenario by
  scenario (`robustesse.echelle_levels` / `echelles`, the formations' `niveau5`, once per warehouse); the page leads with the CENTRAL
  scenario (S2) and says in words each other scenario that differs (« plus exposé si l'IA s'accélère »), the gauge marks every level,
  « exposé » for a job. L'essentiel: robustesse, « IA générative » in a few words (`ROB_REGIME_COURT`), « Emploi d'ici 2035 » (Cedefop
  per 100 jobs). « Avenir du métier » = one card (level, three plain lines, ONE about AI) + « Détail du calcul » + « Les chiffres par
  source » (Métiers 2030, BMO, OIT, codes: folded, never removed). A formation's main jobs carry their job's central level. Red team
  `redteam_robustesse_vue.py` (RV1-RV5).
- **Robustesse 2035 per formation (owner, 2026-11-17).** `robustesse_formation.py` (model 2027.1-f), built after the jobs, latest
  campaign only. Outlets ω, one method said: direct (Onisep sheet jobs, equal weights; = « avec ce diplôme seul »), poursuite (licence/LAS:
  the university's masters of the same discipline weighted by MonMaster admits, their Onisep jobs; licence-only jobs apart), famille
  (parcours.py routes entering the formation's group, confidence x 0.5). Skills: RNCP fiche (Onisep's France Compétences link, else
  the BTS title before options / BUT specialty + its OWN parcours (folded spelling, else the ONE parcours whose title is a prefix of
  the other; never another parcours of the specialty: Codex, PR #82); content, ACTIVE, latest decision; never fuzzy) -> its ROME codes -> ROME 4.0
  competences; portable = « Transverse » or shared by >= 20 sheets; RNCP blocks verbatim. R = 0.60 Σω R_job + 0.10 Ins (licence:
  master InserSup stable rate weighted by admits, labelled estimation; BTS 6-month insertion stays OUT) + 0.15 Div (Shannon over
  ISCO major groups / ln 10) + 0.15 Comp, renormalised over available terms. Repère among the SAME filière with the SAME terms, by
  rank (ties never above/below); < 20 formations or < 5 distinct scores = no level, its reason said (CPGE, schools, PASS, IFSI).
  Second, NATIONAL repère (owner, 2026-11-17): `score_national` = median over scenarios of (0.60 jobs + 0.15 div) / 0.75, the terms EVERY
  formation has, placed among all scored formations by the same rank rule; its line names the later studies (poursuite = master,
  famille = « souvent après d'autres études »). Both repères are shown, the filière one first; never a rank number.
  Main jobs listed only when the cut does not split a tie. data/rncp (workflow `suptracker-rncp`) is in the data fingerprint and out
  of the Vercel bundle. Red team `redteam_robustesse_formations.py` (RF1-RF10).
- **Robustesse follow-ups (owner, 2026-11-17; model 2027.2 / 2027.2-f).** AEI observed use (`pct`, global, May 2026, detailed
  occupations only) per ISCO = MEAN over the official O*NET links; a second RANK cross-check of the OIT exposure (> 15 points lowers
  the agreement, floor 0.5), NEVER in the exposure, score or scenarios (RB12). Mes vœux: `robVoeuxCard` = zone and both repères in
  SEPARATE cells, list order kept, never one mark, from `/api/reconnaissance` (`robustesse` key, `robustesse_formation.compact`; no
  new request). Method page `methode_robustesse.py` (`/robustesse`, a legal.SLUGS page): weights read from the constants, `CHANGELOG`
  lists every MODEL_VERSION (bump the version AND the changelog together). RF9-RF10.
  A licence goes through its masters with >= MIN_MASTERS masters or >= MIN_MASTER_JOBS jobs (`enough_masters`; owner 2026-11-18:
  first 2 / 5, re-set the same day to 1 / 1, model 2027.4-f); otherwise its own jobs (else family), masters kept, reason said.
  Owner, 2026-11-18: the formation card shows the PUBLISHED insertion of a BTS (Inserjeunes, own establishment, each option apart)
  or a BUT (InserSup: specialty at the university, else all its BUT, else the specialty in France) in its own block BESIDE the
  repères, never in the score (`robInsPublie`); the search page filters by both repères (`CARTE_ROB`, `robLevel`, « sans » = no
  level, read from /api/reconnaissance, hidden when not loaded), the card prints them in one line; never a sort by a repère. RF11.
  Owner, 2026-11-18: L'essentiel carries a « Robustesse 2035 » tile (`formationRobTile`); no score = « données insuffisantes ». RF12.
  Owner, 2026-11-22 (model 2027.8-f): what a student reads is a LEVEL, never the score: five levels among the Parcoursup formations
  on the national basis (jobs + diversity), 10/20/40/20/10 % (« Très robuste », « Robuste », « Dans la moyenne », « Plus exposée »,
  « Très exposée »; `ECHELLE`, `ECHELLE_PARTS`, `niveau5`, `with_echelle`), placed PER SCENARIO among that scenario's scores of the
  formations' OWN blocks (borrowed/inherited/offer/certification blocks placed, never counted; ties never above/below); scenarios
  that disagree = both levels said (« Entre … et … ») and both gauge cells filled. Never a min-max 0-100 (1 raw point = 3 shown).
  The tile, the search card, Mes vœux and the job tab lead with the level (word + `echelleJauge`, the word always written); the
  score and both repères live in « Détail du calcul »; the search filter « Robustesse 2035 » has the five levels (a formation
  between two kept by either), the filière filter stays. RF18 (independent oracle, crafted + real), RF5/9/11/12/13.
  Owner, 2026-11-20 (model 2027.5-f): an apprenticeship offer SIES does not publish takes its DIPLOMA's block
  (`robustesse_formation.inherited`) only when EVERY latest-campaign formation of the same type and mention (`carte.diplome_of`,
  acronym prefix « BTS - » dropped from a closed list) has a scored block and all are identical; `herite` says it, it is added after
  the repères (never ranked), the search card says « Repères du diplôme ». Still no zone, rate or SIES figure. RF13.
  An offer whose diploma SIES never publishes is scored on its OWN national sheet (`offer_blocks`, « direct »): no filière repère,
  the national repère PLACED among SIES rows only (never added), `diplome_offre` = the rule. RF14.
  Neighbours (owner, 2026-11-20, model 2027.6-f): a formation with no outlets that leads DIRECTLY to a scored one borrows its block
  (`NEIGHBOUR_RULES`: CMI -> licence of the same mention and UAI; mise à niveau hôtellerie-restauration -> BTS MHR), every neighbour
  scored and identical, confidence x 0.8, no filière repère, national repère placed, `voisine` said on the card. Literary CPGE and
  ENS D1/D2 were refused (weak links). RF15.
  No score on purpose (owner, 2026-11-20): an engineering school's bachelor (« Formation Bac + 3 / 4 ») never borrows the engineer's
  block (another diploma, the engineering cycle is not automatic); `absent` (`ABSENT_RULES`) sends the reason, the card and
  L'essentiel say it, never a figure; only « Formation Bac + 3 / + 4 » (never + 5). A borrowed block keeps its national repère's
  `apres_etudes`; the neighbour notice is two sentences (<= 30 words). RF15, RF16.
  RNCP certification (owner, 2026-11-20, model 2027.7-f): an offer « FP - … » with no Onisep sheet is read through the RNCP fiche
  of the SAME title (`cert_title` / `cert_key`, format only), only when every ACTIVE fiche of that title has the SAME ROME codes
  (several certifiers with other codes = no figure; expired alone = none); jobs = Onisep jobs of those codes, method « certification »
  (x 0.5), no filière repère, national repère placed, said on the search card (« lien moins sûr »). RF17.
  Engineering bachelors (owner, 2026-12-09, model 2027.11-f; REVERSES « no score on purpose » of 2026-11-20): a bachelor
  (« Formation Bac + 3 / 4 ») borrows the engineering cycles of the SAME UAI (`bachelor_cycle_ingenieur` in NEIGHBOUR_RULES, every cycle
  scored and identical), confidence value KEPT (`VOISIN_WEIGHTS`: the cycle's block already reads the engineering family at half
  weight; any cut sends it under the floor) and its level read « réduite » (`VOISIN_REDUITE`); the card says « si vous y poursuivez »,
  « pas celui de la spécialité du bachelor » (every engineering cycle has the same family block: no specialty exists in the data).
  No cycle at that UAI = `absent` as before, worded « Parcoursup n'en liste aucun à cette adresse ». RF15, RF16.
  National diplomas through their RNCP fiche (owner, 2026-12-09, model 2027.11-f): a SIES formation with no block whose diploma is in
  `SIES_CERT` (BTS, CS, BPJEPS, DEJEPS, DEUST, DSP, DE sanitaire; one rule per type) reads the RNCP fiche of the same TYPE
  (`abrege`) and title (`typed_index`; JEPS by spécialité|mention, `jeps_key`), active, same ROME codes; a title with only inactive
  fiches follows France Compétences' own « nouvelle certification » link (`successors`, said on the card and the search card).
  Method « certification » (x 0.5), no filière repère, national repère placed; after the neighbours, before the offers' inheritance.
  FCIL, DU / DE d'établissement, licences, CPGE, preparatory years: never (no national fiche of their own). RF20.
- **Travel costs (owner, 2026-11-18).** `transports.py`, workflow `suptracker-transports` (monthly; `transports_fetch.py`, official
  hosts only: SNCF « Tarifs TGV INOUI et OUIGO » + « Gares de voyageurs », ODbL; « Prix des carburants », Licence Ouverte) into
  data/transports (fingerprint, out of the bundle); ONE parameter-less answer `/api/transports` (shared-cached, a zlib JSON value in
  rapport_textes.duckdb): stations with a position, 2nd class « Tarif Normal » ranges per origin-destination (both directions pooled),
  fuel MEDIANS of the last 30 days, national and per department (>= 10 stations; the page uses the student's department fuel by fuel,
  else the national one, and says which), the fixed HYPOTHESES of the car estimate (road 1.2-1.3 x crow-fly, 5-7 L/100 km, 90-110 km/h;
  owner-reviewable, printed on the page). The page computes the round trip from `villeDepart` (never sent): car = fuel only, tolls and
  parking said not counted, estimation label, NONE across the sea or a border (`trLand`: each land with roads named by its coordinates, the continent, Corsica, Guiana,
  New Caledonia's main island, Réunion, Martinique, Guadeloupe's two bridged islands, Mayotte's Grande-Terre, Tahiti; any other place
  gets no car even next door: Codex, PR #86; checked on every formation); TGV = among EVERY fare station within 30 km of each end (a city has several), the pair
  with the lowest published normal fare, its range x 2, plus the SNCF's own « Tarif Élève - Étudiant - Apprenti » range where published
  (none when one station serves both ends); the plane (from 500 km or across the sea) and the ferry have no public
  price: a line without a figure; NO carpooling or bus line (owner, 2026-11-18: no public data); no
  third-party route planner such as Rome2rio; official open data only, refreshed monthly). Card in « Combien ça coûte » after the cost card. Red team `redteam_transports.py` (TR1-TR8).
- **Évolution de la cohorte (owner, 2026-11-22).** The evolution charts are COLOURED: categorical `--k1..--k4` (k4 = neutral
  reference) and the mention ramp `--m1..--m5` (TB félicitations darkest in BOTH themes), every theme block + print, each >= 60 from zones, routes and
  accent, lines >= 3:1, apart under three colour-blindnesses, each line its own dash (an exception to R4's grey ramp, for this page
  only; routes keep `--voie-*`). « Vous parmi les admis » (`mentionYears`): per year, admits (néo-bacheliers, mention known) with the
  student's mention or lower / strictly lower from published counts; with an average the R5 estimate below it; all bacs; browser only.
  The pair per year (`pairByYear`, `/api/lineage` `rapports` = `rapports.lineage_pairs`: THAT code's report of THAT session,
  cross-checked): own line, else « Autres » (never beside an unknown label), else no point; other years the page's estimate; a published
  point is a square, an estimate a diamond, never both the same year. The student's curve is heavier, tagged « vous » / « votre bac »;
  personal cards first; no pair card for a bac techno / pro profile. Six context curves (`evolution.py`, `/api/lineage` `contexte`, each
  campaign with its OWN code): access rate + band P25-P75 of the same `fil_lib_voe_acc` (>= 20) + prevision.py's next range (coverage as
  measured); « Votre bac » per year for techno/pro (`pickVoie` on that campaign's report, else the route rate); vœux par place vs the
  type median, « Forte demande » = type P90 in words; capped call depth; offer timing without zero-admit campaigns. Red team EV13-EV18. Red team `redteam_evolution.py` (EV1-EV12; quality >= 90 = 0.6 measured
  + 0.4 independent screenshot review `scripts/evolution_review.json`, the review alone >= 80).
- **Qui sont les admis ? (owner, 2026-11-10).** `acc_neobac` (passed the bac that year) and `acc_at` (other admits: SIES does not
  split them) are PUBLISHED counts; they add up to `acc_tot` except on 21 (2022) and 15 (2023) rows. The formation page's bar is drawn
  only when they add up, and says the mention and series shares cover néo-bacheliers only. The list label "Majorité d'admis hors
  néo-bacheliers" = counts add up, >= 10 admits, `acc_at > acc_neobac` (tie = no label), one rule in `admis.py`, added to NEW dicts
  (search results are shared index documents: never modify them). Apprenticeship offers and non-situated vœux are never labelled.
  Own tokens `--adm-*`. Red team `redteam_admis.py` (H1-H6).
- **« Sécurité large » (owner, 2026-11-19).** A NUANCE of a sure sécurité, never a zone (five zones were tested and rejected:
  less stable, little information). Bac général only: access >= `large_access` (85) AND the LOWER bound of the share's 95 %
  interval >= `large_cdf_lo` (0.60), under both within-band hypotheses with an average (`journey.is_large`, twin `isLarge` in
  `lire`). Its stability is measured on its own back-test row (`calibration.persistence_key`, « securite_large »), never typed.
  Shown wherever a zone shows (pill/badge third argument, never on an uncertain one), its own mark and help from ZONE_RULES;
  Mes vœux counts it and informs (never alerts) when no sure safety is large; the « aucune sécurité » alert and Compléter are
  unchanged. Red team `redteam_securite_large.py` (SL1-SL8); LE compares the flag, K re-derives the split.
- **Zone read on the pair rate (owner, 2026-11-19).** Bac général: the zone's access axis (`taux_zone`, twin `tauxZone`) is the
  formation's OWN cross-checked report of the latest campaign, bac général table: the student's pair line, else its « Autres »
  line; never « Autres » beside an unknown pair label (arts), never < 20 confirmed or en_position > confirmed (`journey.pick_pair`,
  same guard in `rapports.pick` / `pickRapport`); else the official rate. The official rate is still the one DISPLAYED as such;
  zone, incertain, large and Plan B's +15 read `taux_zone`; a note (`zoneAxisNote`) says what it was read on at every zone spot.
  Pair-read zones have their own back-test rows (« paire:… », `calibration.pair_persistence`). Red team `redteam_zone_paire.py` (ZP1-ZP8).
- **Cold server and phone (2026-11-19).** A page writes its h1 and names the tab BEFORE its first request (search page, formation
  page « Fiche formation » while loading; never over a `[data-seo]` summary): red team A2. The phone spacing of the formation
  page lives in ONE block at the end of style.css (tabs within two screens, MB5; page <= 13 screens, X7). Browser checks wait
  for what loads after the list (the cards' rates per bac, VI8), never a fixed delay.
- **Nightly browser checks (owner, 2026-11-19).** CI has no browser: browser checks skip there. `scripts/browser_nightly.py` runs
  them all (`SUITE`: one entry per red team with a browser check) on the committed warehouse and FAILS on any skip; `.github/workflows/suptracker-browser.yml`
  runs it nightly and by hand (Playwright 1.56.1 global + `NODE_PATH`, Chromium `--with-deps`, runner PINNED to `ubuntu-24.04`:
  `ubuntu-latest` moved to 26.04, which Playwright 1.56.1 cannot install on, and the nightly ran no check for three nights; BN4), opens/comments the issue
  « Contrôles navigateur en échec » on failure, closes it when green. A NEW browser check goes in `SUITE` (red team
  `redteam_navigateur.py` BN1 fails otherwise: title says « browser », body skips without one).
- **Observatoire (owner, 2026-11-19).** `observatoire.py`, `#/observatoire` (Comprendre / Plus), `/api/observatoire` (no parameter,
  shared cache, app-only page, not in the sitemap). Per `carte.diplome_of` type: vœux par place = SUM(nb_voe_pp) / SUM(capa_fin)
  over rows with places > 0 (vœux, not people; `tension.PRUDENCE`), the MEDIAN official rate, formation counts; followed only with
  >= 20 formations in every campaign. Per académie (latest campaign, labels FOLDED: Besançon/Besancon): same ratio, none under 5
  formations or 100 places; Paris + Créteil + Versailles = one map bubble (server sums); overseas listed apart. Same-académie share =
  SUM(acc_aca_orig) / SUM(acc_neobac), néo-bacheliers only (said), none under 100 admits or 5 formations. Académies and types may be
  ranked, never formations; never a chance. Chart: <= 5 series, own dash + shade >= 3:1 (never --c5/--c6). Red team OB1-OB8.
  Who the admits are (`observatoire.profils`, owner 2026-11-19): girls among admits (`acc_tot_f/acc_tot`) beside girls among
  vœux (`voe_tot_f/voe_tot`, vœux not people); bac routes over `acc_neobac` (rows adding up, `--voie-*` + names, « rare »
  never « fermé »); mentions over `acc_neobac` (SIES's denominator), first and latest campaigns, 2022's 356 one-admit gaps
  KEPT, rows exceeding left out; never the required level or a chance. 10 types with the most formations shown, the rest
  folded; no figure under 100 admits or 5 formations; the girls' vœux/admits gap is computed, never typed. Red team OB9-OB11.
  Indexable (owner, 2026-11-20): `/observatoire` = `seo.observatoire_body` (every table, the /api/observatoire figures, same caveats,
  Dataset JSON-LD), sitemap, PAGE cache, `pathRoute`; the app keeps the `[data-seo]` summary while loading. Red team G12.
- **Préparer mes projets de formation motivés (sprint 1, owner 2026-11-20).** `projet.py`, `/api/projet/<code>` (public cache, no
  event), page `#/projet` (tab Mes vœux, linked from the list): per vœu, the fiche's attendus, its jury's criteria from the most
  important (importance as printed, then the fiche's order; reordered only, never merged or scored) and its advice, verbatim and
  escaped, with the fiche's campaign, « lu le » and « la fiche fait foi »; no fiche = said + its parcoursup.fr link. The site NEVER
  writes the project (no model text). Ticks and draft live in localStorage (`projet`, validated by `projetLoad`) and are NEVER
  sent; the counter counts code points against 1,500 characters spaces included and says each vœu's own limit prevails.
  Red team `redteam_projet.py` (PJ1-PJ8).
- **Solidité avant le pic (sprint 3, owner 2026-11-21).**
  - The six raw staging tables (MonMaster, InserSup, Inserjeunes x2, IPS, IVAL raw) live in `data/sources_brutes.duckdb` beside the
    warehouse (`staging.move` at the end of the build), committed by the data workflow, out of the Vercel bundle; a red team reads them
    through `staging.relation()`, never `ref.<raw>` directly. The site never reads them.
  - The build ends with `staging.compact` (COPY FROM DATABASE into a fresh file: DuckDB never shrinks a file). `mart.peer_rank` keeps
    value + percentile only; the route joins `mart.peer_distribution` (never repeat a group's figures on every row again).
  - Budget: warehouse < 85 MB (the workflow warns above, fails at 95 MB; ~8 MB per SIES campaign), measured 71 MB, 72.6 MB once the « Contacter » tab was read (2026-11-21).
  - Campaign switch: the harvest's probe reads the fiches' campaign; a newer one sends every fiche read for an older one to the
    front (once a day). Campaign = « analysent les candidatures en … », else the capacity line « N places en YYYY ».
  - Load test `scripts/charge.py` (127.0.0.1 only, no analytics store, fails on any error); never against the live site. One process:
    50 simultaneous visitors without error, ~12 requests/s at saturation. Every answer built once per warehouse goes through
    `carte.once` (one build under a re-entrant lock: 50 first requests built the map layer at once, red team SO9).
  - Red team `redteam_solidite.py` (SO1-SO8), grilles GR11.
- **Handicap, ambassador, immersions (sprint 4, owner 2026-11-21).** Fiche reader version 4 reads the « Contacter » tab
  (`fiche_parse.contact`, `data/fiches/contact.csv`, in both fingerprints).
  - `handicap.py`: the disability callout verbatim, whether a referent's contact is printed (oui / néant = non / no line = unknown,
    never « non »), the establishment's paragraphs on disability with http(s) links. The CONTACT is never stored or shown (it may name a
    person): « le contact est sur la fiche » + its link. Never « accessible » / « adapté »; the student is never asked about a disability
    (same card for everyone). Card in « Réussir et poursuivre ».
  - `immersion.py`: sentences of the formation's OWN texts (conseils, attendus complémentaires, criteria, notice, « Informations
    supplémentaires »; never the national expectations) naming KEYWORDS (immersion, mini-stage, cours ouverts, étudiant d'un jour),
    verbatim, cut only over 420 characters (« … »), with their source; never a date or a promise (« contactez la formation »). Card
    « Découvrir la formation de l'intérieur » right after `jpoCard` in « Y entrer », with the ambassador line (never the contact).
  - Red team `redteam_handicap.py` (HA1-HA8).
- **Vérifier et confirmer ma liste (sprint 5, owner 2026-11-21).** Card « Avant de confirmer sur Parcoursup » in both Mes vœux views
  (`verifierCard`, `loadVerifier`; `/api/liste/verifier`, `liste.py`: codes only, no-store, no event). Rules = `calendrier.regles` (fixed
  rules on the official PDF, every version identical, else None and « vérifiez sur parcoursup.gouv.fr », never a typed number); dates =
  the calendar's verified steps (« 1er »). Concours = a NAMED common entrance exam in the labels (`jpo.concours_of`) or « concours
  commun », never harmonize's broad flag or its count-based pools; absent from the latest cartographie = « vérifiez qu'elle existe
  toujours ». Statuses in words; never « liste valide » (SupCompass does not see the Parcoursup file). Red team `redteam_liste.py` (LI1-LI7).
- **Workflow pushes (audit PR A, owner 2026-11-24).** Every workflow step that commits pushes through `scripts/git_push_retry.sh
  "$GITHUB_REF_NAME"` (fetch, rebase, push, up to 5 tries with a growing wait; a conflict aborts the rebase and fails; NEVER a
  force-push). A new committing workflow uses it too. Red team `redteam_enregistrement.py` (EN1-EN5; EN2 runs it on real repos).
- **Reorientation, completed (audit PR 6, owner 2026-11-24).** Outside terminale (`isReo`) a search card shows the estimated
  access outside terminale through `reoCell` (map layer detail `reo` = `reorientation.latest`, a DETAIL_KEYS entry), never the rates
  per bac, the most represented line or « Indiquez votre profil ». The adults' services are ONE list (`aide.ADULTES`: help page +
  folded card on « Je me réoriente » via `META.reprise`); every link is an official page read by the `suptracker-aides` workflow
  (`ADULTES_TITRES`, its own title) or a link such a page prints (`via`); our words only, never an amount, an age or a condition.
  The hero names « Je me réoriente » in one link (`homeReo`, never a second primary action, not repeated outside terminale).
  Red team `redteam_reprise.py` (RP1-RP8).
- **Formation page on a phone (audit PR 5, owner 2026-11-24).** « Emploi et métiers » opens on the jobs (metiersCard), the
  robustesse model last (the L'essentiel tile stays, owner). A link about one card carries `data-goto-card` (its card an id): the
  page scrolls to that card under the sticky tab bar (apprenticeship link -> `#app-card`, Robustesse tile -> `#robustesse`).
  « Compléter ma liste » comes right after the reading of the list. Stacked cells are `display: flow-root` (never overflow:
  hidden, which clipped the « i » buttons' 44 px zone) and a stacked table's `.scroll` shows overflow. Red team
  `redteam_fiche_telephone.py` (FT1-FT6; FT4 taps every « i » button on an emulated phone).
- **Nothing hidden without saying so (audit PR 4, owner 2026-11-24).** The search page never hides a formation silently.
  - Paid private formations stay unticked by default; the list says « N formations d'établissements privés payants masquées — les
    afficher » (`carteHiddenPaid`: the paid ones the other criteria keep), and the button ticks their box.
  - Apprenticeship offers listed apart match the engine's `terms` (`search.offer_terms`: the typed word, or an acronym's
    `TAG_RULES` label phrases, never fuzzy), so an acronym finds what its full title finds (`carteOfferMatch`).
  - A keyword naming apprenticeship is an option (« Option : apprentissage », flag `apprentissage`): the page keeps the formations
    offered in apprenticeship; never « Ignoré », never « statut scolaire ». « avec internat » likewise (flag `internat`, Codex): the
    page applies it to every row, offers included (`KW_INTERNAT` = search.OPTIONS' values).
  - Leaflet is loaded ONCE (`carteUI.leafletP`); the map bounds are kept as numbers; `draw` / `panel` never write into a page that
    is gone (the testers' « Cannot set properties of null », then « Bounds are not valid. » on the way back).
  - Filters kept from an earlier visit are named on entering, with a reset (never for a shared link; a change clears it); a search
    with no result names the active filters. Red team `redteam_masque.py` (MQ1-MQ8).
- **One figure per question (audit PR 2, owner 2026-11-23).** A name always means the same figure on every page.
  - « Taux d'accès de ce bac » = `carte.bac_lines` (own cross-checked report of the latest campaign, else the site's estimation
    starred, a masked table « non publié »), drawn by ONE function `bacAccesHtml` on the search card and in « Selon votre bac »
    (`/api/formation` `bacs`, latest campaign only); the ministry's proposal rate there is « Propositions reçues, toutes phases ».
  - « Admis avec votre mention ou moins » = the zone's reading with no average (`mentionShareOf`: the series' exact bounds,
    else the all-bacs share), ONE formatter (`mentionShareTxt`) with who it counts (`mentionWho`), on the card and in Mes vœux;
    with an average, « Admis sous votre moyenne » (the R5 range, estimation). Never the [strictly lower ; lower or equal] range.
  - « Vos deux spécialités » = `dblFigure` (voeux.figures) on the card and in Mes vœux = L'essentiel's « Pour votre profil ».
  - Red team `redteam_chiffres.py` (CH1-CH5; CH4 compares the three pages in a browser on real data).
- **Vœux multiples (audit PR 7, owner 2026-11-25).** No open data names a group (SIES and the cartographie: one row per
  formation). The LIVE fiche's heading (`h2#libelle-etab-ff`) names the vœu multiple in place of « <establishment> (<town> -
  <dep>) »; fiche reader version 5 keeps it with the formation line (`fiche_parse.voeu_multiple`, identite.csv, masked).
  `multiples.py`: a group = same fiche campaign + same name + same formation line, >= 2 formations (a lone name = no group);
  `compte` (twin `vxCompte`) counts each group once. Mes vœux « N formations, soit M vœux », one line per group, the concours
  hedge only for formations no fiche groups; the formation page note (`vmNote`). Groups a student makes freely (same BTS in
  several lycées) are never inferred; the sub-wish limit is not typed (« vérifiez sur parcoursup.gouv.fr »); the list keeps
  10 formations. Fees: « X € (droits) + Y € (CVEC) » = ONE closed shape (`vie.montant_hors_cvec`), the CVEC then counted at its
  official amount; other wordings stay text, tile « À lire ci-dessous », never a dash. Red team `redteam_multiples.py` (VM1-VM8).
- **One count, one message, one name (audit PR 8, owner 2026-11-25).** A list's size has ONE wording (`vxCompteTxt`, `vxTitre`:
  formations, then the Parcoursup vœux they make) in the list's title, its reading (both situations) and « Avant de confirmer »; `/api/voeux`
  and `/api/reorientation/voeux` rows carry `voeu_multiple` and `n_voeux`. The search page never prints « Aucune formation ne correspond »
  when hidden paid formations match: it says so with « Les afficher ». The formation page prints `planb.complement_fiche` (the parts of
  `complement_of`, THE Plan B / Mes vœux rule, that its title and h1 do not print). « Mon profil » acts on a blur-fired change after the
  blur (form still on the page). Search page: the zones are written on the layer's rows (never a copy of 21,000 formations), details decoded
  in slices (`coucheDetailsParts` = `coucheDetails`∘`coucheDecode`), details and figures redraw the cards only (`drawCards`), unchanged lines
  kept (`setHtml`), place suggestions on first use; one full draw without a profile, two with one. Red team `redteam_coherence.py` (CO1-CO8).
- **Anti-breakage tooling (lot 1, PR 9, owner 2026-11-26).** Red teams run Node through `scripts/nodefile.py` (`run` = `subprocess.run`,
  a `-e` program written to a temp file: one argv string is capped at 128 KiB), never `subprocess.run([node, "-e", …])` (OU2). Before
  pushing a change, run `python scripts/blast.py --run --certain` (red teams holding a text the diff removed) and look at its « possible »
  list (red teams naming a touched function). Red team `redteam_outillage.py` (OU1-OU7; OU4 replays audit PR 8: 10/10 named).
  OU7 (2026-11-28, live « moyRange is not defined » on « Où je me situe »): every camelCase function app.js / stats.js call is DECLARED
  in them or is a browser global (`JS_GLOBALS`); removing a helper means removing every call to it.
  OU8 (2026-11-30, Codex): every browser program a red team keeps as a module constant parses (`node --check`, placeholders = 0);
  never a trailing `//` comment on a one-line callback.
- **Plain words, the testers' list (lot 1, PR 10, owner 2026-11-26).** « nouveau(x) bachelier(s) », never « néo-bachelier » (only quoted as
  the official word, glossary); « SIES » only beside « ministère »; « Prévisions divergentes » (never « Pas de conclusion »); « N fois la
  moyenne » (never « ×N »); an académie DISPLAYED through `acadLabel` (Besançon, Étranger; keys raw); `profileRate` prints report lines
  through `rpLabel`; job-page codes (ISCO, FAP, O*NET, θ, the ILO table) only inside `details.more-card` « Détail du calcul »,
  folded, never removed. Red team `redteam_langage.py` LA11-LA13 (LA12 browser, nightly).
- **One figure per question, in percent (lot 1, PR 11, owner 2026-11-26).** The percent stays the figure (comparable across sizes, Parcoursup's
  unit), its counts printed beside it, smaller. Mes vœux, bac techno / pro: ONE « Pour votre bac » column (report line, else the zone's
  estimate labelled; never both: `vxVoieFigure`), the rate column is the OFFICIAL rate for every bac. Mes vœux's position = the search
  card's (`vxPos` + `cartePosFigure`). « Selon votre bac » opens on L'essentiel's figure (`profileLead`), the per-route table folded « pour
  comparer ». Call history says « rang ». A search card fits the visible phone screen: per-bac rates, most represented line and
  apprenticeship offers in ONE `<details>` (`carteMore`); « Rechercher » scrolls to the count on a phone (`carteJump`, status line, focus
  kept). Prévision headlines folded. Shared list: `v=` route (checked), « zones lues sans la moyenne ». Red team `redteam_unchiffre.py` (UC1-UC10).
- **The adult path, finished (lot 1, PR 12, owner 2026-11-26).** Outside terminale « Y entrer » opens on the estimate (reoCard, its counts under
  it), before « Selon votre bac »; in terminale it stays folded. Absent from the latest map = `liste.presence` / `liste.absentes` (THE rule of
  « Avant de confirmer »): page warning and search badge « vérifiez qu'elle existe toujours », never « fermée », `/api/carte/absentes` (no
  parameter, public). A « formation continue » fee line gets `fcNote` (our words, no amount, age or condition). IFSI pages quote the official
  parcoursup.gouv.fr sentence on the formation professionnelle continue (`aides.r_ifsi_fpc`, verbatim, one line; the page is in
  data/aides/request.json). parcoursup.gouv.fr refuses robots its HTML pages (403): never read around it (no archive copy, no other host);
  the owner's browser copy `data/aides/depot/*.html` is read instead (`aides_fetch.depot_row`, only for its OWN canonical URL, logged `via`
  « depot »); no copy = the item waits in `aides.EN_ATTENTE` (said in the audit, card hidden). Outside terminale the lycée aids are folded, the help page opens on the adults, the share card names a relative or
  adviser. Red team `redteam_adulte.py` (AD1-AD9).
- **The search says what it understood (lot 1, PR 13, owner 2026-11-26).** `/api/search/codes` carries `mots`: per code, the typed word
  groups (`search.offer_terms`) its own names carry (`api.words_matched`: filière, mention, labels, establishment; never the domain
  « Droit-économie-gestion », never a place); the page sorts figures first, then (keyword) more words first, then distance, rank, name;
  search.py untouched (no index rebuild). Chips (`kwChips`): recognised words with their kind (« Mot compris »…), the others « Mots cherchés » as
  typed; the order said around a town. Red team `redteam_compris.py` (SC1-SC6).
- **Ce que regarde le jury (owner, 2026-11-27).** `jury.py`: the five fields of the fiche's grid (`core.fiche_champ` of VERIFIED grids;
  a field not listed = 0 %), FIVE levels each (owner, 2026-11-28; three before: « Très peu / Peu / Moyennement / Beaucoup / Énormément »,
  keys n1..n5 so a stored three-level choice is dropped), cut points MEASURED by one fixed rule (four among 1 and the multiples of 5,
  a cut at 1 = « 0 % », the field not counted, a level of its own; every band >= a twentieth, nearest a fifth each, smallest first;
  never typed), served in `META.jury` (once per warehouse); the
  weights in the layer's BASE (`jury`, the CHAMPS order = app.js `JURY_KEYS`). ONE dropdown, five fieldsets, gradation bars 1-5 (aria-hidden,
  the words written), OR inside a field, AND between, no grid = left out and SAID (dropdown + list, `carteNoGrid`); the card's folded
  block prints the published weights (« la fiche fait foi »). Never a score, a sort or a chance. The filter « Robustesse 2035 dans sa
  filière » is gone from the page (owner), its repère kept in the payload and « Détail du calcul ». Red team `redteam_jury.py` (JU1-JU8).
- **Portes ouvertes de ma liste et près de chez moi (owner, 2026-11-27, PR 16).** Every line comes from the formation page's rules
  (`jpo.for_formation` / `for_concours`): Mes vœux reads `/api/jpo/liste?ids=` (`jpo.for_list`, codes only, no-store, no event; the
  concours once) and `/api/jpo/liste.ics` (coming dates, one all-day event per establishment, day and kind, source + « À vérifier »);
  `#/portes-ouvertes` (tab Calendrier, linked from the calendar) reads `/api/jpo/agenda` (no parameter, shared cache), built at build
  (`jpo.build_agenda`, beside the warehouse, `today` = the build day: the page flags passed dates itself), coverage MEASURED and
  printed; the town of « Mon profil » never sent (distance in the browser), an online session never filtered by distance, sorted by
  date then distance, never by a figure; five dates first in Mes vœux. An event keeps every campus of the formations it concerns (`lieux`,
  ~1 km): the distance is to the NEAREST; a date's remark (registration) is printed everywhere, the .ics included; the concours sessions
  follow the page's filters (Codex). Red team `redteam_portes.py` (PO1-PO8).
- **Transfert vers un autre appareil et kit enseignant (owner, 2026-11-27, PR 17).** « Transférer sur mon autre appareil » (Mes vœux,
  Mon profil): `#/transfert/<…>` (`transferLink` / `transferRead`, after « # », never sent, nothing stored) carries the list's codes and
  the profile WITH the average (owner: the same person, the one exception to « a shared list never carries the average »), never the
  académie, the lycée, the town, « boursier » or the drafts; every field validated, an unreadable part dropped and said, never a default.
  The other device replaces only after a second click (an empty device installs at once), keeps its own académie, lycée and boursier
  (`transferProfile`); « ajouter » merges the codes only; the hash is cleared after. QR codes: qrcode-generator 1.4.4 (MIT) vendored
  unchanged in static/vendor/qrcode (digest checked, credited on the legal page), loaded on demand, black on white, level M.
  Kit `#/kit` (tab Parents et professeurs): six timed steps, our words, no figure, never a chance, the students' sheet printed apart
  with the site's QR code. Red team `redteam_transfert.py` (TF1-TF9; TF3 = the Python qrcode package as oracle, pipeline only).
- **Public repository (owner, 2026-11-27).** The repository is public (GitHub Actions on standard runners is free there). Nothing
  kept may name a person's contacts: the Parcoursup material kept (probe pages, live probe, harvested jury texts, fiche texts) and
  the warehouse's jury texts carry no e-mail address or phone number (masked at writing, `fiche_parse.mask` /
  `rapports_harvest.masked`, and again at build, `rapports.mask_contacts`, same patterns); report PDFs only in the parser's frozen test set
  (`data/rapports/probe/pdf`, 10 official reports, red team rapports R1/R7/R8), never written again. No secret in a tracked file (the site's tokens live on Vercel only). A workflow a pull request triggers reads no
  secret, cannot write, never interpolates pull-request text; never `pull_request_target`. Cost rules: no suite re-run on `main`
  after a merge, reports daily only in the campaign, one data build a day, monitor every 4 h (hourly 15 January - 1 April), artifacts kept 7 days.
  Red team `redteam_public.py` (PB1-PB7).
- **Mes vœux en apprentissage (PR 18, owner 2026-11-28).** The owner reversed the 2026-11-08 « never Mes vœux » rule: a SEPARATE
  list of apprenticeship offers of the latest map (`voeuxApp`, localStorage key `voeuxApp`, codes cleaned like the list, 10 at most),
  its own card and counter in both Mes vœux views (empty list included), read by `/api/apprentissage/voeux` (`apprentissage.voeux`:
  codes only, no-store, no event): each offer with its Parcoursup page and the initial formation the map attaches; absent from the
  latest map = « vérifiez qu'elle existe toujours ». NO zone, NO rate, NO SIES figure, never counted in the list's reading, never a
  safety, never sent with the zones (profile bar, Plan B, Compléter, « Avant de confirmer », guide: red team AV6 lists who may read
  it). The number allowed only from `calendrier.regles` (else « vérifiez »). The transfer link carries it (`p=`). The contract and the
  minimum pay are QUOTED from service-public.gouv.fr F2918 (`aides.r_apprenti`: the table's cells verbatim, its notes, the page's two
  contract sentences, « Vérifié le », its own links; fixed checks: 3 years in order, rising with the year, never falling with the age;
  else no item, said in the audit), folded, in both apprenticeship cards; euro amounts only inside that quote, never a salary
  computed for the student. Red team `redteam_apprentissage_voeux.py` (AV1-AV8).
- **Après le 1er juin (PR 19, owner 2026-11-28).** `apres_juin.py`, page `#/apres-juin` (tab Calendrier): the answers' meaning and the
  deadlines are QUOTED, never written: the calendar PDF's sentences matched WHOLE by `calendrier.REGLES_ADMISSION` (every version identical, else
  not shown; the complementary phase's number of vœux likewise, else « vérifiez »), the answers and what to do with them from service-public F2861
  (`aides.r_reponses`: 3 answers, 4 « Si vous recevez » sentences naming the commission, the « 3e étape »; quoted verbatim; unread = a
  warning and the official link; F2861 does not define « Oui-si », only the calendar names it). Per vœu only its name and a link to its own page (how far its list was
  called) + « Comprendre l'appel »: no depth beside the list, NEVER a rank asked (a waiting-list position beside last year's last-called
  rank would make a probability). Complementary phase: the official live list first, then the latest campaign's `acc_pc` > 0 formations
  (the search filter) and how often that repeats, MEASURED on the two latest campaigns (counts, « estimation », « pas des places cette
  année »). `/api/apres-juin` public, no parameter; `/api/apres-juin/voeux` codes only, no-store, no event. Red team
  `redteam_apresjuin.py` (AJ1-AJ8).
- **L'essentiel's Robustesse 2035 tile (PR 20, owner 2026-11-28): option A, KEEP it as it is** (the alternatives, moving it into its tab
  or a one-line mention, were shown with phone measurements and declined). RF12 guards it.
- **Audit 3 fixes (PR 22, 2026-11-28).** Search: recognised words whose formations are pairwise disjoint are ALTERNATIVES
  (`search._either`, chip « Au choix »), every other word still required; a dropped concept loses its « Mot compris » chip (SC7;
  gold set and holdouts 100 %). A search card prints `planb.complement_fiche` (layer detail `precision`, CO3). The open-days box
  also reads `/api/search/codes` (words only, PO5). Outside terminale: lycée aids folded + help page linked (AI4), « Selon le bac
  des candidats en terminale » (AD7). A commune name only one commune carries is saved (VP4). `acadDe` for « académie d'… »;
  `harmonize.CARTO_QUOTES` writes « '' » back as « ' » (TY6). No PR number in a public source title. « Compléter ma liste » prints `zoneAxisNote`
  (ZP7). Ministry group names are displayed through
  `typeName` (LA11); a job-page family heading is its name, never its code.
- **LIFT, third control (owner, 2026-11-28; model 2027.3 / 2027.9-f).** `ia-metiers.zip` (HEC Paris LIFT, CC BY 4.0 per its
  README): the index per ROME sheet is ranked against the OIT exposure AMONG THE JOBS having both (`robustesse.apply_lift`, after
  `job()`, before the repères); a gap > 15 points lowers the agreement (floor 0.5) and the confidence is recomputed; NEVER in the
  exposure, the score, the scenarios or the levels. The CDI hiring trend by age (Dares via LIFT, latest month vs November 2022) of
  each sheet's main profession is a plain fact on the job card (range when several, « pas un effet prouvé de l'IA »), never in the
  score. Raw files by EXACT columns; the pack's derived tables are the red team's oracle only. Limits said in « Détail du calcul »
  (AI-scored, April 2026, salaried only). The method page lists the register's dated https rows (`r35_etudes` beside the
  warehouse) under a synthesis in our words. Red team RB13.
- **LIFT stays a control (owner's decision, 2026-11-29).** After the simulation (a 50/50 mix would move 7 % of the formations'
  levels) and the check against hiring (`robustesse.lift_validation`, per Insee profession, stored in `r35_validation`: OIT and LIFT go
  equally with the fall of young people's CDI hiring, the mix gains nothing measurable, the fall hits the 30-49 alike), LIFT never
  enters the exposure or the score. The method page prints the MEASURED figures and its sentences follow them (`validation_html`,
  thresholds `VAL_*`), never a typed number. Red team RB14.
- **Why no level (owner, 2026-11-29).** Every robustesse block without a level carries `manque` (`robustesse.manque`: no AI exposure,
  no demand source, the two demand sources disagree, else the lowest confidence component; `robustesse_formation.manque`: the jobs'
  own reasons when none has a level, one shared else « plusieurs » with counts, else the lowest component), said after « données
  insuffisantes » on every card (`ROB_MANQUE`, `robManque`; payload key `manque`); never a figure or a borrowed level. Showing a level
  despite the demand disagreement was MEASURED and declined (a floor moves 2,266 leveled formations, a level per source 4,200, all
  ranges). Red teams RB15, RF19.
- **Dares arbitration (owner, 2026-12-09; model 2027.4 / 2027.10-f).** A job whose two demand sources disagree (`demande_desaccord`) is
  arbitrated by the employment the Dares OBSERVED in its FAP-2021 families (every 228-level family of its ROME codes: the ROME tables give
  the 341 level, its parent is the nomenclature's `fap228`, never the code as read, Codex; read only through
  `robustesse_t1.portraits`, `robustesse.dares_emploi`): growth = mean of the 3 latest years / mean of the 3 years 10 years before,
  RANKED among the jobs having Cedefop, Métiers 2030 and a growth (ties averaged); the source whose rank is nearer the observed one by
  at least `ARBITRE_MARGE` (0.10) is kept with BMO, the other left out of the demand (S3 too when Cedefop is kept), demand agreement
  = `ARBITRE_ACCORD` (0.4), confidence niveau « reduite », said on the job card (`robArbitrage`: source kept, growth, years; the other
  row « écartée »), the tile, a formation's main jobs and the method page (`arbitrage_html`, counts measured at build in
  `r35_validation` « arbitrage_dares »). ONLY these jobs: the Dares series is never a fourth source. No family, no series or a margin
  under 0.10 = « données insuffisantes » as before. The stability diagnostics drop the left-out source in every term, the per-ISCO
  Cedefop lines included (Codex). Measured: 72 of 76 settled, 1,010 of 1,124 jobs leveled. Red team RB16 (own re-derivation, crafted +
  real, families re-read from the nomenclature, 14 mutants), DG2.
- **Roadmap decisions (owner, 2026-11-29).** Sprints 1-4 agreed (before the map opens on 17 December: quick fixes, minors' privacy,
  peak monitoring, the 2027 fiche reader; then « ce que regarde le jury », money, adults and refusals). FREEZE from 18 January to
  11 March 2027 (the vœux phase): only fixes and the already-tested money sprint ship. The success indicator follows the recommendation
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
  means, never a computed average; (6) Robustesse keeps its FIVE levels; (7) NO switch to the 2026 data during the freeze;
  (8) « Compléter ma liste » puts 100 %-distance formations LAST (amends the 2026-11-10 order); (9) when the GitHub archive
  nears 4 GB, at most 3 data builds a week (amends 2026-11-27); (10) /docs, /redoc and /openapi.json are OFF in production
  (reverses the Q2 choice: they loaded Google fonts and jsDelivr); (11) the pair estimate stays a point estimate (no range,
  no « incertain » on « Autres paires »); (12) Robustesse and the job pages are NOT frozen (every change runs the full suite).
- **Trust before the map opens (PR T1, 2026-12-02).** FastAPI's /docs, /redoc, /openapi.json are OFF (`docs_url=None`...; no
  CSP_DOCS, no cache rule; red teams read `api.app.openapi()` in memory). The privacy page reads the analytics code: the pseudonym
  changes daily (never « relier deux visites »), the search threshold is K_ANON VISITOR-DAYS, the day's pseudonym stays `SEEN_TTL`
  (one constant: Lua, SQLite, page) beside what it counted, and NO LONGER (Codex): the Redis `seen` set's expiry is set once, never
  pushed back; SQLite keeps members SEEN_TTL and counts distinct visitors per day key (`pc:<key>`). Prévision never says « pas encore publiés »: the official figure
  « fait foi ». `DATA-LICENSE.md` (repository root) is GENERATED by `sources.data_license_md()` (ODbL-derived tables under ODbL
  1.0, the rest under its producer's licence): edit the register, regenerate. Red team `redteam_confiance.py` (CF1-CF5).
- **Safe data (PR T2, 2026-12-02).** The daily build runs `scripts/data_gate.py` (GATE: redteam_rapports, grilles, jpo, real mode, on
  the NEW warehouse) BEFORE its commit step (timeout 90 min); a new red team of a daily harvest goes in GATE. `suptracker-fraicheur`
  (daily 13:23 UTC, `scripts/fraicheur.py`) opens « Données pas à jour » on: last data build failed, inputs waiting > 3 days (timer = first
  commit on a CONTENT path `harvest_fingerprint.sh` hashes, `fraicheur.input_paths`, never a date-only refresh: Codex), > 10 %
  fiches unread (hors_campagne not counted), an aid whose rule stopped matching (EN_ATTENTE never alarms), the map held, archive
  >= 3.5 GB. 2027 map guard: a carto session >= `CARTO_GUARD_FROM` (2027) is served only when it lists >= 80 % of the previous
  session's formations (`harmonize.carto_guard`, `meta.carto_garde`; 80 %, owner-confirmed 2026-12-02, not 90 %: the complete 2026 map lists 89.5 % of 2025's, DS6). Decision 9: archive >= 3.5 GB -> scheduled builds Mon/Wed/Fri
  only (`fraicheur.py --rythme` in harvest-changed); weekly and manual builds never ask. Red team `redteam_donnees.py` (DS1-DS7).
- **Ready for 2026 (PR T3, 2026-12-02).** Years come from `config.YEARS` only: `calibration.HOLDOUT` = latest, `CALIBRATION_TARGETS` =
  the two before, `PERSISTENCE_TARGETS` = the two latest transitions, `prevision.CALIBRATION_TARGET` = hold-out - 1. A student-facing
  span is `config.years_span()` / `years_a()` (Python) or `yearsSpan()` / `yearsA()` from `META.years` (page): NEVER a typed
  « 2022–2025 » (red team AN1 scans the package's strings and the page files); the method texts, the glossary and the repère note
  read their calibration / hold-out years from `calibration` / `prevision` (`summary` serves `calibration`), never typed (Codex, AN7). `tests/test_rehearsal.py` builds a 2026 campaign (config
  patched in a fresh process): forecasts 2027 from 2026. Decision 7: `config.YEARS` ends in 2025 until 11 March 2027 included (AN5);
  the switch = add 2026 to config.YEARS + the data workflow, nothing else. Red team `redteam_annees.py` (AN1-AN6).
- **Robustesse remodel, phase 1 (owner, 2026-12-06).** SHADOW: nothing a student reads changes. `robustesse_diagnostics.py`
  (version rm1) runs after `robustesse_formation.build(..., trace=outlets)` and stores `r35_diagnostic` beside the warehouse; only
  the method page reads it. A vectorised copy must reproduce the stored scores within `REPRO_TOL` (0.15) before any perturbation is
  read. Diagnostics 1.8 and stability T3 (5,000 draws, seed 2027, CV 25 %) with the thresholds of the pre-registration. T3's reference
  is the STORED scores (the levels a student reads) and every perturbed score is rounded to 0.1 like production (job scenario, then
  the formation's national score from the rounded ones; a z-score scale is not rounded); the unperturbed re-computation's level
  agreement is stored (`reproduction.*_niveaux`, Codex PR #175). Ranks with ties are average ranks (`avg_ranks`). The OECD / LIFT
  substitution ranks each job's OWN index value over the tested jobs (`index_ranks`), never the stored `rang_ocde` (a mean of per-ISCO
  ranks, Codex PR #175; red team DG14). Sentences follow the measured figures, never typed. `docs/robustesse/preenregistrement-v<n>.md` is FROZEN: its SHA-256 is in
  `methode_robustesse.PREENREGISTREMENT`; a change is a NEW version with its own digest, never an edit. The six owner decisions it lists
  come before any display change. Red team `redteam_diagnostics.py` (DG1-DG9).
  PUBLIC DATA ONLY (owner, 2026-12-06: no CASD; the free Dares and SIES letters are still sent): pre-registration v1 replaces, point by
  point, E1a (InserSup stable employment + the Céreq coherent-level share BESIDE it, never multiplied), E1b (bounds from the three
  published quartiles), E2 (not estimated), E3 (Insee mean FTE salary per PCS-ESE), T1 (origin 2015 only; 2007 apart) and T2 (triple
  difference on the LIFT pack's CDI hires per profession x age x month, 21-29 vs 30-49, after = December 2022, Covid months out;
  CONFIRMATORY = only the 12 months April 2026-March 2027 the LIFT publishes after the deposit, since lift_validation already looked at
  March 2026 vs November 2022; Eurostat age x ISCO-2 = a control that can only make T2 inconclusive). DG7 checks every version's digest
  and that a later version says it adds to version 0 and restates the frozen numbers it reuses.
  Module 3.1 start (2026-12-06): `robustesse_indices.py` (version rm1-e) puts five AI-exposure measures (OIT, OCDE, Eloundou GPT-4 β,
  Felten AIOE by RANKS only, LIFT) on ISCO-08 4-digit through the official links only (O*NET/SOC -> ISCO BLS, ROME -> ISCO precision 4),
  an ISCO group = the MEAN of its linked items; Spearman per pair and the share ranked > 30 points apart, on the site's own groups;
  `r35_indices` beside the warehouse, read by the method page only; never a composite, never a « best » index. DG10-DG13.
  `docs/robustesse/inventaire-t1.md` lists the vintage sources for backtest T1 (Cedefop starts in 2008: no 2007 origin from it).
  Pre-registration v2 (owner, 2026-12-07) = the six decisions: level shown, InserSup's stable-employment rate in its « i » (never a
  chance); OECD never in the exposure (control); LIFT/Eloundou/Felten widen the IA interval, never the point; five levels by
  ELECTRE Tri-B on profiles FROZEN from main 6776df9 (P10/30/70/90, q/p 5/15 % of b4-b1, λ 0.70, no veto), « Entre X et Y » from the
  pessimistic/optimistic rules on the interval's bounds, which replaces « données insuffisantes »; no entry profiles (not public);
  SHADOW until T1-p and T3 pass: nothing a student reads changes.
- **Rule 3.8 in shadow (owner, 2026-12-07, pre-registration v3).** `robustesse_regle38.py` (version rm3) runs at build after
  `robustesse_formation.build(..., trace=outlets)` and `poursuite.build`; `r38_ombre` (page figures) and `r38_detail` (zlib detail)
  live beside the warehouse; ONLY the method page reads them (nothing a student reads changes). Constants are v3's (red team RG2 reads
  the frozen text); profiles are FROZEN in value with their digest (a change = a new pre-registration, never an edit); every data gap
  is in `ECARTS` and printed; a BTS whose Inserjeunes key has several rows gets no figure (`plusieurs_lignes`), never one of them.
  The page's sentences follow the stored figures (T3 verdict, floor effect measured). Codex, PR #181: the NOMINAL class is the MOST
  PROBABLE one (`probable`, a tie to the higher class, = `label`'s), in the cross-table and in T3; T3 reads the most probable class
  under each weight vector on `N_T3_MESURE` (500) of the formation's own draws, the SAME draws for the reference (common draws), the
  floor applied, a removed criterion out of the concordance AND the veto; a job linked by name keeps ALL its fallback ROME codes;
  the BTS base reads the only Inserjeunes vintage (gap `bts_base_millesime`, the vintage printed as stored). The national components are also drawn
  ± 25 points on the same profiles (`largeur_sens`, `sensibilite_largeur`, v3 4.1: published, never the class shown). Red team
  `redteam_regle38.py` (RG1-RG16).
  Pre-registration v6 (owner, 2026-12-09): without criterion 2 (BTS, BUT) the weights are 0.50 / 0.50 (v3's 2/3 sat 0.003 under λ,
  T3 failed); version rm6, v4's readings follow. The T3 measured on the data already seen is EXPLORATORY and said so; the
  CONFIRMATORY T3 = the first warehouse with NEWER insertion data (an Inserjeunes vintage ending after 2024 or an InserSup class after
  2024; missing or older data stay exploratory: `t3_statut`, Codex), seed 2028. Both are stored (`t3`, `t3_confirmatoire`) and
  printed, confirmatory first; a later build keeps the exploratory measure and the FIRST confirmatory one from the previous block
  (`t3_blocs`, `previous`), never redraws them. Non-adjacent top-2 classes are NOT treated (owner). RG16.
- **Common AI exposure, module 3.1 (owner, 2026-12-09, pre-registration v7).** `robustesse_facteur.py` (rm7-f): one factor over the
  five indices (OIT ordered probit, others rank normal scores, one shared language-model error), every choice frozen by v7 before the
  real estimate. It takes ~1 h on 4 processors: `scripts/facteur_calcul.py` estimates it ONCE (checkpoints) into
  `docs/robustesse/facteur-resultat.json`; the build NEVER estimates, stores it only for the SAME inputs (digest), else « à refaire »
  with no figure; the file is in the data fingerprint (re-run the script when the indices or the jobs' ISCO groups change). Accepted
  on 2026-12-09 (81-84 % per index); OECD loading negative, said. Method page only, nothing a student reads. Red team FA1-FA11.
- **Socle, pre-registration v11 in shadow (owner, 2026-12-10, CDC revision 109 step 1).** `robustesse_socle.py` (rm11) runs after v8;
  `r11_socle` / `r11_detail` beside the warehouse, read by the method page only. E1 = stable employment of the leavers (InserSup
  `tx_sal_fr x tx_stable/100 + tx_non_sal`, 30 -> 24 -> 18 -> 12 months, never 6; InserJeunes 24 -> 18 -> 12; licence with its masters;
  BUT provisional; schools by « Bac + N »); coverage = admits with their OWN figure, CPGE out, threshold 60 % (60.2 % measured); national
  check <= 0.5 point; 200 pairs drawn ONCE (seed 2027, `PAIRES_EMPREINTE`), the owner's answers in
  `data/sources/socle-paires-verifiees.xlsx` (>= 190 « Oui »). Red team `redteam_socle.py` (SK1-SK13).
- **Confidence ladder, pre-registration v12 in shadow (owner, 2026-12-10: every formation, CPGE included).** `robustesse_echelle.py`
  (rm12) right after the socle (`robustesse_socle.build(..., keep=)` hands its inputs and cells); `r12_echelle` / `r12_detail` beside
  the warehouse, method page only. A = own cell; B = BUT all-BUT row / BTS same-title median, each only when its leave-one-out test
  passes (>= 30, <= 0.8 x naive); C = the reduced 3.6 model per family, only when its 5-fold test by establishment passes (80 % in
  [0.72, 0.88], 50 % in [0.42, 0.58], <= naive); D = Céreq group (3 years, emploi x EDI), only when 4 of 5 national pairs are within
  10 points. Measured once: B refused, C accepted for BTS and BUT only, D refused; 71.9 % of all admits. A rule change = a new
  pre-registration. Red team `redteam_echelle.py` (EC1-EC10).
- **Ladder v13 in shadow (owner, 2026-12-10: « oui, lance le pré-enregistrement 13 », exploratory).** `robustesse_echelle13.py` (rm13)
  right after v12, same inputs; `r13_echelle` / `r13_detail` beside the warehouse, method page only; v12 stays as it is. C one-sided
  (80 % >= 0.72, 50 % >= 0.42, no upper bound), engineering + business schools ONE family (discipline = filière); D = Céreq − δ (median
  of the 5 gaps), leave-one-out test, w = max(5, ceil max |r_k|), confirmed on Génération 2021 per diploma. Measured: C accepted for
  all four families, D accepted (δ 16.86, w 12): 100 % of the admits. Red team `redteam_echelle13.py` (EK1-EK10).
- **Ladder v14 in shadow (owner, December 2026: « oui, vas-y », MP2I as MPSI, exploratory).** `robustesse_echelle14.py` (rm14) right
  after v13, reading v13's STORED detail; `r14_echelle` / `r14_detail` beside the warehouse, method page only; v12 and v13 stay as
  they are. Level E (« chiffres publiés enchaînés », confidence « réduite ») comes before D, never over A, B or C: a prépa track =
  the SIES notes 2025-10/11/14 destinations x the national InserSup E1 of each diploma (latest class, 30 months), unknown 0 / 100,
  kept when the half-width <= 12; BPJEPS = INJEP IDJEPS 2025 (employment x permanent + self-employed). Workbooks read by exact
  labels (a mismatch = no figure, said). Measured: 682 prépas + 79 BPJEPS, 29,390 admits. PASS, Culture: set aside (no public
  figure). Red team `redteam_echelle14.py` (EL1-EL9).
- **Test T4, pre-registration v15 (owner, 2026-12-11: « oui, lance l'étape 2 »).** `robustesse_t4.py` (t4-0) = CDC module 3.6,
  public version: employment rate at 6/12/18 months (InserSup salaried in France + self-employed, single promotions, >= 20 leavers;
  InserJeunes BTS 6/12), logit ridge mean + year shock + formation and formation x promotion effects by moments, normal law, 2,000
  draws. Competitors: last published rate, diploma-type mean (laws = their own errors on the previous transition), the reference on
  ranks only. Files written ONCE by scripts, in order: `edm-t4.json` (MDE 2.76 %, `EMPREINTE_EDM`), `t4-resultat.json`
  (retrospective 2023-2024, EXPLORATORY, « raté »: +1.3 % then +5.2 % over the last rate; BTS cumuls overlap), `t4-previsions-2025.json`
  (confirmatory, 21 MB, `EMPREINTE_PREVISIONS`, out of the Vercel bundle, judged with seed 2028 when promotion 2025 is published).
  The build estimates nothing; the method page reads the files. Gap said: a lycée BTS's « NSF » digits 4-6 of MEFSTAT11 are not
  the NSF group (7-9). `vercel_ignore.sh` reads the deployed commit's ignore rules. IT8 reproduces the retrospective result EXACTLY only in the row order it was reproduced on (`ORDRE_AMBIGU` + `ORDRE_COMPLET`: the cells query has no ORDER BY and a rebuild of 2026-12-13 moved the InserJeunes rows, the result by a fourth decimal), within the tolerance otherwise; the reference's rank correlation reads the PUBLISHED model's live scores, so when they are revised (`EMPREINTE_REFERENCE` differs: MonMaster 2026 moved it, 2026-12-13) it stands as published and every other figure still reproduces. Red team `redteam_t4.py` (IT1-IT9).
- **Pre-registration v16, frozen (owner, 2026-12-11: « suit tout le cahier des charges », CDC revision 125; prépas kept).** Only the
  document is frozen (`docs/robustesse/preenregistrement-v16.md`, digest in `PREENREGISTREMENT`); the rm16 chain comes next, in shadow.
  It fixes: one common scale (every filière but BTS, which keep their own 24-month scale); corrected 3.6 formulas (E1 in percentage points everywhere;
  T4 judges the v15 employment rate through a second fit of the same model, never E1 against it; persistent
  formation effect, AR(1) across horizons and promotions, licence weighted by the share going on to a master); version 1 of the
  classement = emploi stable 0.60 + salary ratio 0.40 (threshold frozen in constant 2021 euros through the owner's Insee IPC upload
  `data/sources/epoque/serie_011814612_rev_11122026.zip`, register `insee_ipc_2025`), λ 0.67, a class alone from 70 %; EVERY
  formation classed (own cell, else the covered type's predictive law, else the ladder's level E then D, confidence said; a gap
  to CDC 2.2 decided by the owner, in its journal des écarts); the InserSup unit key gains the region (v15's 300 ambiguous units);
  priors tied to a source or declared conventional, three blocking prior predictive checks; the gate to version 2 (coverage
  >= 60 %, T4 on promotion 2023, T3) and the two-year withdrawal rule.
- **The v16 chain in shadow (owner, 2026-12-11: « lance la chaîne de calcul de la version 16 », CDC rev 125).** `robustesse_v16.py`
  (rm16), pre-registration v17 frozen first (InserSup key + UAI: 125 ambiguous multi-site keys; precisions of v16 fixed before any
  calculation). Files written ONCE in order by `scripts/v16_chaine.py` (profils -> edm -> essai -> previsions -> classes), each digest
  in its own commit; the build estimates nothing; method page only (`v16_html`, after T4). No SciPy (own Nelder-Mead). The prior
  predictive checks wait for the 3.3/3.4 equations (v17 3). v18 (owner): salary at 12/18 months on promotions 2020-2022 (2019 is
  « nd »), a ladder interval's middle. v19 (Codex review, declared): a profile cell is (unit, PROMOTION) (`profils-v16.json` kept only
  the first promotion: kept, marked faulty, read by nothing; `profils-v19.json` = 1,188 values per horizon); a BTS's predictive law is
  its linked cell's type (`bts_tag`: CFA = « BTS cfa »); the classes' input digest also hashes the MonMaster weights and the
  composition (`COMPO_SQL`). The first T3 (faulty code) is kept apart (`v16-t3-code-fautif.json`, digest), never read by the gate.
  v20 (Codex): the T4 model has the classes' structure, the admits' composition included; a composition is read only where the
  fitted cells identify it (`sans_x`: none in training = « composition absente », the λ choice too); a future target takes its own
  entry session's composition (`composition(..., cibles=)`, centred by the OBSERVED mean). MDE and retrospective unchanged (no
  training cell has one); 2025 forecasts frozen again in `t4-v20-previsions-2025.json` (InserSup identical to the v16 file, kept,
  never judged); `REGLES_CLASSES` in the classes digest (a rule change recomputes them). v21 (Codex): the classes read the
  composition and the salary at the promotion read (`spec_at`, `types_salaire`, `sal_publie`). v22 (owner's 100 % rule): no own cell
  and no covered type = the ladder E, then D, then C last (`ECHELLE_LUE`). v23 (Codex): an extrapolated BTS is not published
  (`bts_pub`); T3 replacements at the classified horizon (`alt_entry`). v24 (Codex): the 24-month alternative keeps its own salary
  status; no 24-month salary = N(1, sd), never the 30-month draws. v25 (Codex): a master's fallback weight = its leavers of the
  promotion classified (`master_weight`). Measured: T4 retro « réussi » (+7.2 % on 2023), 14,252 of 14,252 classed, T3 NOT passed
  (81.4 % same class / 4.67 % two apart): the gate stays closed. v26 (owner, 2026-12-12, after the per-perturbation diagnosis): a
  source-1 salary replacement reads type + discipline + region, kept only when it beats the type alone held out by establishment
  (adopted: 0.083 vs 0.102); classement B (E1 alone, salary veto only, a CDC 3.8 gap said) beside A; T3 on the data seen is
  EXPLORATORY (A 81.3 % / 4.82 %, B 84.4 % / 2.44 %: both fail); only the confirmatory T3 (seed 2028, newer insertion data, kept)
  opens the gate: A, else B, else closed; "newer data" = a MODEL cell (E1 or salary) after 2024, never a raw row (Codex). Red team `redteam_v16.py` (VK1-VK10, 56 mutants).
- **Pre-registration v8 in shadow (owner, 2026-12-10).** `robustesse_v8.py` (rm8) runs after v4's block with the same outlets;
  `r8_ombre` / `r8_detail` beside the warehouse, read by the method page only. Passerelles O_d (ROME « Principale » items, Jaccard
  distance, used only when the AUC of mobilités links vs random pairs >= 0.70: 0.84), inflow of graduates per FAP-87 family (rank
  centile, used only when Spearman with young entrants >= 0.30: 0.45), Sobol by four groups (technology, macro, measurement,
  structure; demography and behaviour EMPTY, said) + 10,000 joint draws (a level alone from 70 %, else « Entre X et Y »). The first
  order is computed on CENTRED outputs (SALib's way), a departure from v8 decided after the first full run and SAID on the page.
  rule 3.8's ROME / family tables are shared through `rome_tables`, `family_tables`, `job_romes`. T1-p at origin 2012 (Métiers
  2020, no BMO 2012: only PACA exists) comes in pre-registration v9. Red team `redteam_v8.py` (HT1-HT11).
- **Pre-registration v4 in shadow (owner, 2026-12-07).** `robustesse_emprunts.py` (version rm4) runs right after rule 3.8 with the
  same outlets; `r4_ombre` / `r4_detail` beside the warehouse, read by the method page only. Order: own figure, then a school's OWN
  InserSup row (type by the title's « Bac + N », `ECOLE_TYPES`; two types = none; a bachelor never reads the engineer's row), then a
  BTS's peers (median of >= 3 classed BTS of the same title: académie, region, France; ± P90 of the leave-one-out errors), then the
  outlet jobs (Dares « Qualité de l'emploi » 2023-2025 CDI share and median salary only, never headcounts or 2003-2005, by ranks
  among own-figure formations of the same exit level). A borrowed or job-read level is ALWAYS « Entre X et Y » (`entre2`). A route
  is used only when its frozen test passes (>= 85 % and +5 points over the naive label; jobs: 5 folds by title, >= 200 per method).
  Bac + 5 profiles are FROZEN in value with their digest (`PROFILS_BAC5`, computed once on 286 schools; a change = a new
  pre-registration). `LICENCE_DISCIPLINE` (owner, 2026-12-07, two rounds, dated `LICENCE_DISCIPLINE_VALIDEE`, source per rule in
  `LICENCE_SOURCE`): one rule per Parcoursup title following a ministry classification: « master » = the MonMaster master of the
  SAME title (Tourisme eco, the owner's choice although the licence row says SHS; Administration publique droit; Études européennes
  alsh; AEI eco; Sciences cognitives alsh; Vigne et vin sciences; Théologie x3 alsh, amending « theology = no discipline » for the
  robustesse only), « licence » = the licence's OWN row of the ministry's « Principaux diplômes » table
  (`data/sources/sies_licence_disciplines_2024.json`, read by the data workflow's probe): MIASHS and 4 others sciences, 3 alsh; a
  double mention only when that row gives ONE discipline (Éco-Science po droit, Droit-Informatique droit, Droit-Sciences-Innovation
  sciences, STAPS-SPI sciences, Éco-Maths eco; Droit-Économie none); a new rule only with the owner. Build: 7,436 of 14,252 with
  a level, 78 licences by rule (BTS control 87.9 % vs 51.2 %: passed; job test failed at every level: no job reading). Red team
  `redteam_emprunts.py` (EM1-EM15).
- **Backtest T1-p, era sources (2026-12-08, v3 section 7 step 3a).** `robustesse_t1.py` (version t1-0) reads Métiers 2022 Tableau B
  (83 FAP-2009 families + 20 domains + Ensemble, three scenarios), Frey-Osborne's appendix (702 SOC) and BMO 2015 (199 métiers, summed
  over basins) into `data/sources/epoque/` (`scripts/t1_sources.py`; the table's pdftotext text kept beside its CSV). `portraits()` is the
  ONLY reader of the Dares employment series: it refuses a year after `ANNEE_ORIGINE` (2015) while `EMPREINTE_EDM` is None and drops later
  rows while streaming; the digest is set only by the pre-registration that publishes the MDE. Cedefop 2015 has no per-occupation figure
  (9 major groups, charts). Red team `redteam_t1.py` (TP1-TP8; TP3 = an independent column-position reading of the PDF).
  Pre-registration v5 (2026-12-08) FREEZES the demand module before the MDE: era files and crosswalks by SHA-256 (red team TP9),
  NNLS sub-code weights, FO via SOC -> ISCO -> PCS 2020 -> FAP86, module y = x'θ + domain + error (prior means 0/0.5/0.5/0/0,
  pseudo-origins 2009-2011), competitors' laws by isotonic distributional regression, « Cedefop seul » not built (said), the MDE
  simulation plan; a change to any of it = a new version. Code `robustesse_t1p.py` (t1-1, red team `redteam_t1p.py` TQ1-TQ12; `essai` = the v5 section 5 test, written BEFORE the outcome opens, run once by `scripts/t1_essai.py` into `t1p-resultat.json` with its verdict; the method page reads the two JSON files and never imports numpy);
  « D0Z-D3Z » of Tableau B is the PAIR D0Z + D3Z, never a range. `scripts/t1_edm.py` writes the MDE once (`edm-t1p.json`), then its
  digest goes into `EMPREINTE_EDM` in its own commit; never recomputed after. Both JSON files are published results: never rewritten (TQ12 reproduces the result exactly).
  Origin 2012 (v8 section 4 + v9, EXPLORATORY: 2004-2024 was read for 2015): `robustesse_t1o.py` (t1o-0), module x = (1, 4T, 4M) with
  « Les métiers en 2020 » (`robustesse_t1.metiers2020`, digests frozen by v9, red team TP10-TP11), v5's 2014-2015 sub-code weights (said),
  no BMO (none national before 2014) and no Frey-Osborne (2013); pseudo-origins 2007-2008; competitors tendance, Métiers 2020 alone,
  reference = p normalised (« poids égaux » = the reference); 2012 and 2015 pooled in one domain bootstrap, 2015's per-family CRPS
  rebuilt by the frozen code with the published means (TO6). `scripts/t1o_edm.py` -> `edm-t1o-2012.json` once, digest in its own
  commit (`robustesse_t1o.EMPREINTE_EDM`), then `scripts/t1o_essai.py` -> `t1o-2012-resultat.json` once; method page `t1o_html`. Red team
  `redteam_t1o.py` (TO1-TO12). Tests on BMO 2016-2026 = pre-registration v10, `robustesse_t1r.py` (t1r-0): test B
  (EXPLORATORY) five rolling origins 2016-2020, each with its own BMO, pooled in one domain bootstrap, origins 2018-2019 apart, MDE
  first (`edm-t1r-b.json`, `EMPREINTE_EDM_B`), then `t1r_essai.py` once (done 2026-12-10: MDE 20.8 %, « non concluant »; beats the trend
  +10.0 % and equal weights +8.8 %, not Métiers 2022 nor the reference formula, +1.9 % each; calibration accepted); test C (CONFIRMATORY) laws at the origin 2024 (Métiers 2030,
  BMO 2024; BMO 2025/2026 sensitivity) frozen once in `t1r-c-previsions-2024.json` (`EMPREINTE_PREVISIONS_C`), judged by `juge_c` as
  the Dares series grows (seed 2028), never before C's own MDE is published (`edm_c_publie`, `EMPREINTE_EDM_C`; Codex). BMO 2016-2023 codes are FAP-2009 sub-codes, 2024-2026 FAP-2021 (family = 3 characters); masked
  « * » rows out of the share. Red team `redteam_t1r.py` (TR1-TR11).
- **Sprint 1 quick fixes (PR 1.1, 2026-11-29).** Regions before 2016 are places (`search.ANCIENNES_REGIONS` = app.js twin, SC8); the DSE
  sentence's tense follows the last official date printed (`dseDemande`, AI9); the official composition share and « peu courant » follow
  the student's route (`partVoie`, `gateLabel`, W9); a formation whose served point is > 50 km from the ministry's town shows the cartographie's
  commune everywhere its distance is shown, only when the cartographie's own point is that point (<= 5 km; Codex) (`carte.ville_cours`, CO9).
- **Personal lists out of addresses (sprint 1, PR 1.2, owner 2026-11-29).** A route that reads the student's list is in
  `api.PRIVE_ROUTES` = app.js `API_PRIVE`: the page asks it with `POST {"params": "<query string>"}` through `apiFetch` (inside
  `api()`), the `_prive` middleware reads it as the GET (415 non-JSON, 422 bad body; POST elsewhere stays 405); never a link or a
  hand-made fetch carrying the codes (the list's .ics is a button). A new no-store route taking `ids` goes in both lists. The coarse
  shared-cached routes (stage 2, map zones, Plan B) keep their GET and carry no list. The privacy page says both, and the
  pseudonym's real inputs (IP + browser + day, secret key, not stored) and legal basis. Red team `redteam_prive.py` (PV1-PV7).
- **Shared computer and success indicator (sprint 1, PR 1.2b, owner 2026-11-29).** Every read and write of the student's data
  goes through `lsStore()` (localStorage, or sessionStorage when the flag `ordiPartage` is set in localStorage); every stored key
  is in `SITE_KEYS` (a new key goes there too: PT1). « Mon profil » has the box (`partageCard`, `partageSet`, `partagePurge` at load).
  The indicator = ONE beacon `{t: "liste", sure}` from Mes vœux in terminale, closed (any other field refused), one answer per
  visitor-day, the dashboard shows nothing under K_ANON. Contact messages: 183 days (`contact.retention_months()` = 6). The privacy
  page says all three. Red team `redteam_partage.py` (PT1-PT7).
- **Holding the peak (sprint 1, PR 1.3, owner 2026-11-29).** The monitor runs every hour from 15 January to 1 April included
  (`monitor.PEAK`, UTC: three cron lines on the hours the 4-hourly one skips), checks Mes vœux by POST and the search layer, and
  opens / comments / closes the issue « Site en panne ou dégradé » (never closed by a run that checked nothing). `docs/incident.md`
  is the owner's procedure (French, click by click: Instant Rollback, Hobby = previous production deployment only, Promote to
  resume, GitHub Revert, external probe on `/readyz`); a name it quotes must be the workflows'. `suptracker-miroir.yml`: monthly
  release `miroir-YYYY-MM-DD` (data minus warehouses + the warehouses, SHA-256), three kept, only `miroir-*` deleted. Red team
  `redteam_pic.py` (PI1-PI7).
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
- **Speed lived by visitors (sprint « fiabilité et vitesse », PR B, owner 2026-11-30).** One beacon `vitesse` per page load, sent
  when the page is hidden: landing route, device class, LCP / INP / CLS / TTFB in BANDS (`analytics.VITALS` = app.js `VITALS` +
  `vitalBand`), never a time, a formation or the network; closed validation; nothing under DNT / GPC. Dashboard: verdict of the 75th
  percentile per Google's limits, nothing under `VITAL_MIN` (50) loads. `/api/sante/vitesse` = verdicts only (2 days vs 7), read by
  the monitor (a degradation opens the issue). The privacy page says it. Red team `redteam_vitesse_vecue.py` (VV1-VV9).
- **The live site after each release and every day (sprint « fiabilité et vitesse », PR B, owner 2026-11-30).**
  `suptracker-enligne.yml`: after a PRODUCTION deployment `scripts/chauffe.py` warms `WARM` (PUBLIC parameter-less routes only,
  Chrome's and Safari's encodings, the second ask from the CDN; never fails the run), then and daily `scripts/vitesse_live.py` runs
  VT6's own `PHONE_JS` and `PHONE_BUDGET_MS` against `SUPTRACKER_URL` (robot UA, DNT, no beacon; slow twice = issue « Site lent sur
  téléphone »). A new heavy parameter-less answer the first screens load goes in `WARM`. Red team `redteam_enligne.py` (EL1-EL7).
- **One zone, one answer (PR T4, 2026-12-02).** « sécurité solide » in everything a student reads (never « sûre »): not
  incertaine and >= `journey.SMALL_COHORT` admits of the student's bac (the rule of `voeux.read_list` / `planb.usable`), defined by
  `solideDef` from ZONE_RULES; its stability MEASURED (`calibration.solide_persistence`, `mart.solide_persistence`, META `solide`,
  bac général only, never typed). Every zone badge goes through `zoneBadgeOf` (small-cohort badge, such a sécurité drawn incertaine,
  never large). Zone texts follow the route (`zoneSerie`, `ZONE_TAUX`, `zoneAxis`: « spécialités » to a bac général only); « Filière
  accessible » = « On y trouve des bacs technos / pros » (`gateLabel`). Candidates and 0 proposals published = « aucune proposition »
  + count + « rare », never « 0 % » (`zero_publie`, `bac_lines` `zero`). Red team `redteam_zone_unique.py` (ZU1-ZU7).
- **Paid badge and Compléter (PR T5, 2026-12-03).** ONE paid rule (`planb.paid`) on every row that names a formation (Mes vœux read
  or not, reorientation list, job routes' rows = `entry_formations`' 10th value, Plan B, Compléter), ONE badge `paidBadge` (« privé
  payant »), never a hand-written one. Job routes COUNT their paid formations (`paPaidLine`), never reorder. Compléter: `distance` =
  « totale » last (`voeux.remote`, twin `pbOrder(…, true)`; never Plan B's order), badge « entièrement à distance »; « loin de vos
  vœux » = > `LOIN_KM` (200) km from the nearest vœu of the filière AND outside the student's académie (`voeux.loin`, twin `loinDe`);
  one suggestion per filière shown, the others folded; rules and introduction folded, the « pas des chances » line visible. Mes vœux's
  solide definition and counting caveat are folded under « Pas vos chances d'admission : comment lire ces repères ». The list's card
  starts within 2.5 phone screens (Pixel 5). Red team `redteam_payant.py` (PC1-PC7; PC7 nightly).
- **Sales words in the search (PR T6, 2026-12-03).** A word of `search.CONCEPTS` (vente, vendre, vendeur/vendeuse, commerce,
  commercial/e/aux) keeps every formation its own text matches and ADDS its concept's formations (`t_vente` in TAG_RULES: MCO, NDRC,
  commerce international, commercialisation, technico-commercial, vendeur-conseil, vente à distance), weighed as a title match; chip
  « Mot compris : <word> → vente et commerce »; `offer_terms` gives the word + the concept's literals. Never a replacement, never
  fuzzy; banking, insurance, real estate are NOT in the concept. Former names « MUC », « NRC » (and their full titles) = t_mco /
  t_ndrc. A new concept word or label needs the owner and red team `redteam_vente.py` (VE1-VE7; VE1's own label list fails on a new label).
- **Comprendre les chiffres and shorter Mes vœux (PR T7, 2026-12-03; decisions 3 and 4 of 2026-12-02).** The five analyst pages
  (appel, sélectivité, observatoire, spécialités, qualité) are listed by ONE hub `#/chiffres` (`viewChiffres`, `CHIFFRES_PAGES`: title
  + one sentence each, campaigns from `yearsSpan()`, « aucune ne donne de chances d'admission », link to « Nos chiffres »); « Comprendre »
  and « Plus » = Comparateur, Comprendre les chiffres, Glossaire (+ Parents et professeurs, Se faire aider in Plus); each page keeps its
  route, its analytics name, its indexable page and its content, and is marked under the hub's tab (TAB_OF = « chiffres »). Mes vœux
  folds the robustesse « côte à côte », share and transfer cards (`<details class="card vx-fold">`, closed, 44 px summary, content
  unchanged); the list, its reading, « Compléter ma liste » and « Avant de confirmer » stay open (phone, real data: 13.6 -> 10.5
  screens). A browser check opening a folded card opens it first. Red team `redteam_pages_courtes.py` (PG1-PG6; PG6 nightly).
- **Salary tile, countdown, kit by period (PR T8, 2026-12-03; decision 5 of 2026-12-02).** Job page L'essentiel: « Salaire »
  (`metierSalaireTile`) = the card's `fourchette` (min-max of the professions' PUBLISHED Insee means), private AND public on two lines
  each with its year (owner, 2026-12-03: « les deux »), never an average or « vous gagnerez »; no figure = « — » + why; opens « Combien
  on gagne ». Countdown: ONE reading (`calNext` / `calLine`, `calLoad` = memoised `/api/calendrier`, `calFill` per page marker) on the
  home, Mes vœux (both situations: an empty list under its explanation, a list as the first line of « Avant de confirmer », never
  in the heading: PC7's 2.5 phone screens), the calendar heading and the kit: a started step puts every earlier one behind; an UNVERIFIED next
  step gets no count (« à vérifier sur parcoursup.gouv.fr »); nothing sent. Kit: `KIT_SESSIONS` (découvrir, vœux, confirmer, réponses),
  each 60 minutes SUMMED, three actions + a check list on the sheet; `kitPhase` from verified dates only (none = first session, said);
  the teacher picks another; official rules never rewritten in our words. Red team `redteam_reperes.py` (RC1-RC6; RC6 nightly).
- **Public pages before the map opens (PR T9, owner 2026-12-03; the per-card switch was dropped).** « Nos chiffres »
  (`chiffres.nouvelle_campagne`): the map's opening date only when the official calendar verifies it, else « à vérifier »; « the
  fiches give the previous campaign » with the year READ on the fiches (`FICHE_YEAR_SEEN`) and the site's from `config.YEARS`; the
  « selon mon profil » block = Parcoursup's tool, terminale only; our zones our own reading; the fiche prevails (the simulator's wording
  was unreadable from here: name only what the saved fiches show). « Mon profil »: `.pf-saved` sticky above the phone tab bar.
  Licence → master card: `LM_FIRST` (5) masters with the most admits, the rest under « Voir les N autres masters » (`.lm-more`), the
  AI / θ columns of EVERY master in « Détail du calcul ». `/kit` (`kit.py`): ONE source, app.js's `KIT_INTRO` / `KIT_SESSIONS` /
  `KIT_ORDER` read by a strict literal reader (anything else raises), PAGE cache, sitemap, `pathRoute`. `/formation/<code>`: names
  `tidy` (own and related), « Qui sont les admis » (published shares), the OWN cross-checked report of the PAGE's campaign only
  (`rapport_of`), stacked tables with labels, masked bacs said, `rp_label` = `rpLabel`. Red team `redteam_pages_publiques.py`
  (PP1-PP6; PP6 nightly).
- **Audit 7 fixes (2026-12-03).** A report pair line prints the profile's short names (« Mathématiques + SES »; `rpLabel` stays
  ONE line, twin `seo.rp_label`; keys unchanged); a typed place reads « st »/« ste » as saint/sainte and hyphens/apostrophes as spaces
  (`lieuKey`, never a near name); Inserjeunes' row that IS the formation prints the page's title (`titre` from `api._insertion_block`),
  its table stacked; « sans mention » in `mentionWords` and `profileLine`; list rows print the diploma type (`filiTxt`, voeux `fili`); no typed contact
  retention; « classé assez haut ne veut pas dire admis » in the small-cohort help (L'essentiel's zone tile: its title, never a line, MB5); the reorientation estimate says « ajusté »; a licence's
  masters' jobs counted right above the jobs card (« les métiers ci-dessous sont ceux de la licence seule ») (`lmJobsHint` -> `#lm-card`); apprentice pay table first. Red team `redteam_lisible.py` (LS1-LS11).
- **Audit 7 round 2 (2026-12-04).** Mes vœux's sécurité tile says « dont N solide(s) » from `securite_sure` (+ one line when > 0,
  `solideCountTxt`, never « sûre »); Plan B's table stacked with `data-label`s, its techno/pro rate head « estimation »; a search card
  « sécurité » beside an official rate < `securite_access` says the axis it was read on (`carteZaxis`, nothing otherwise); vie's point =
  the list rows' point (5 decimals); an open-day date from an IUT page whose address names ANOTHER BUT specialty is dropped
  (`jpo.other_specialty_page`, `BUT_PAGE`); a fiche with a formation continue fee: the year's total names the fee it counts
  (`FC_TOTAL`, no amount; outside terminale `FC_TOTAL_REO`: that fee may be hers). Round 3: an uncertain zone is ONE badge named for
  it (`ZONES[z].unc`, « Sécurité incertaine », dashed edge), never « Vœu de sécurité » + « incertain »; the masters' jobs line names up
  to 6 jobs (masters' order, each once); a jobs list past 10 shows 8 and folds the rest; « jeunes diplômés », never « débutants ».
  Red team `redteam_lisible2.py` (RL1-RL12).
- **Audit 7 round 4 (2026-12-04).** « Compléter ma liste » prints Mes vœux's position (`cartePosFigure(vxPos(f, local))`, same heads;
  `completerLocal` keeps `position_moyenne`); the small-cohort badge says « … candidats de votre bac ont accepté une place »; Mes vœux
  names each formation once (`vxNoms`: mention / town, else code) in both situations and « Avant de confirmer »; an absence says why
  (`ABSENTE_POURQUOI`) and an older fiche's vœu multiple is said apart; the lift = « fois leur part toutes filières confondues »; the
  profile form has NO default specialty or mention (`PF_DEFAULT`, « Choisissez », a draft never gets Maths + SES), the save bar leaves
  the flow while a text field is typed in; insertion tables stacked + `INS_FIAB`; the apprentice summary QUOTES the 18-20 first-year
  cell (one line naming euros, else none); outside terminale the total quotes the fiche's formation continue line (`fcQuote`, never
  added). Red team `redteam_tour4.py` (RQ1-RQ9).
- **Audit 7 round 5 (2026-12-04).**
  - L'essentiel's zone pill takes zoneBadgeOf's weak reading (an uncertain or small-cohort sécurité = « Sécurité incertaine »).
  - Mes vœux's zone note names the « Vos deux spécialités » figure when it is the same report line (same counts and session), never
    printing it twice.
  - Bac général pairs are folded for a bac techno or pro student.
  - « Établissements qui publient ce taux »; no « audience anonyme » (the daily pseudonym is said).
  - A fiche CVEC amount other than the official one is said (`cvecFicheNote`, word-first, 50-200 €); the fee tile names the formation
    continue tariff.
  - A town the keyword names (`kwTown`, towns only, no typed place) orders by distance after the words, never filters.
  - No car duration under `TR_VILLE_KM` (20) km of road.
  - The access fold opens on « Pas vos chances d'admission ».
  - Red team `redteam_tour5.py` (RT1-RT10).
- **Audit 7 round 6 (2026-12-05).** « Explorer » = `#/carte` (both menus, `GUIDE_STEPS`, « Mon profil »; `pf-next` after the first save);
  the open days' line names the typed formation's matches first (`poHit` shared with `poKeep`, `poOrdered`); L'essentiel's estimate
  outside terminale opens `#reo-card`; « Et maintenant ? » never links its own page (`NEXT_SELF`, both situations); a search card's
  distance names its place (`carteLieuNom`, `f.distDe`); « Où je me situe » says a candidate counts in each filière (`S1_PLUSIEURS`);
  equal typed-word counts sort by the share of the title typed (`kwFit`, before the distance, words only); `vxNoms` adds the filière
  before a code; `zoneAxisNote` adds « pas sur le taux d'accès officiel » to a sécurité under `securite_access`; `carteJump` scrolls a
  wide screen whose count is below half; `carte.ville_cours_of` prints the campus's own commune when the point is > `LIEU_PROCHE_KM`
  (2) km from the ministry's town and nearer its own (CO9). Red team `redteam_tour6.py` (SX1-SX13).
- **Audit 7 round 7 (2026-12-06).** The formation continue fee is « indiqué plus loin, souvent plus élevé » (tile note, `FC_TOTAL`,
  `FC_TOTAL_REO`; never « plus bas », no amount); L'essentiel's uncertain zone names « Pourquoi cette zone ? » (never « peu de
  données »); the small-cohort badge says « … de votre bac y sont finalement entrés » (help keeps « ont accepté une place »);
  `zoneWhyHtml`'s conclusion says when the badge's name is the uncertain one; a shared list with zones prints `zoneLegend()`; the
  home's guide card reads the profile bar's own answer (`guideBarLecture`, same `vxQuery`, never a request) and is redrawn when it
  arrives (`guideCardRefresh`). Red team `redteam_tour7.py` (TS1-TS7).
- **Pourquoi cette zone ? (owner, 2026-12-04).** A folded `<details class="zwhy">` under the zone badge in Mes vœux and atop the Plan
  B card (`id="zone-why"`, only with a stored profile, never inline; the « Votre zone » tile opens it via `data-goto-card`, a folded
  details opens). `zoneWhyData` re-reads the row's `lec` with the zone's own functions (`lecAt` shared with `lire`, `classifyZone`,
  `withinBand`); a re-reading that differs from the shown zone or uncertainty prints NOTHING. It says the rate read (`tauxZone`'s
  source), the share at or below the student's level, each beside `ZONE_RULES`, the rule that decided, the reason of « incertain »
  (interval or the average's other placement), small cohort, large, or why no zone; values never rounded across a threshold
  (`zwNum`); the badge's own name; `ZONE_NOT_CHANCE` last. The Plan B target carries `lec` (server and `planBLocal`). Never a chance.
  Red team `redteam_zone_pourquoi.py` (ZW1-ZW8; ZW3 = every sampled row vs `journey.stage2`, ZW7 nightly).
- **Page par diplôme (owner, 2026-12-05).** `diplomes.py`: one indexable page per (type, mention group) of the search page's mention
  filter (`/diplome/<type-slug>/<group-slug>`, `/diplomes`; slugs accent-free, unique, « -2 » on a collision), built from the map
  layer (latest campaign, SIES rows only; a double licence on its two disciplines' pages). Rows = published rate, places, admits, by
  académie / town / establishment, never by a figure; the median of the official rates is labelled « calcul SupCompass »; `privé
  payant` badge = app.js; a page of one formation is noindex and out of the sitemap. ONE rendering (`diplomes.body`): the server page
  and `#/diplome/…` (`/api/diplome/…` html, as `/api/page`). The map link = the shared-search address with the type and group;
  the formation page links its page(s) (`/api/formation` `diplomes`, `diplomeLinks`). Red team `redteam_diplomes.py` (DP1-DP11; DP9 nightly).
  Search line (owner, 2026-12-05: NO « Diplômes » tab, it would be confused with « Formations »): `#carte-dip` names the page when the
  kept rows with figures share ONE type + group key (`diplomeOfRows`, offers aside, page n >= 2), else when typed words cover a page's
  type + group with every group word typed (`diplomeOfWords`, fewest untyped words, tie = none; « montre aussi d'autres diplômes »);
  the gap is said (paid hidden when that is the whole gap, else « vos critères »); footer link `#/diplomes`. Names put back a
  capital's accent only when the accented word is more frequent in the campaign's labels (`diplomes.accents`), display only. DP10, DP11.
- **Phone-light version (owner, 2026-12-04).** On a phone (`narrow()` + `@media (max-width: 720px)` blocks only; wide unchanged)
  blocks FOLD, never go: header tagline hidden; search card (option B) = official rate, « Vos deux spécialités », « Admis avec votre
  mention ou moins / sous votre moyenne » as lines, then ONE `carteMore(f, reo, rob)` fold (per-bac rates, jury, offers, robustesse,
  each named in its summary); formation page: tabs 3 x 2, the access tile's sentence (`sum-why`), the admits' bar (`adm-fold`, share
  + label in the summary), the report's lines (own line in sight), the call's campaigns, plans B after `PB_PHONE` (2, never inline
  Plan B); Mes vœux: short tiles (« dont N solide » kept), places in the name block, `vxMessages` folds 2+ remarks while alerts
  (« warn », « aucune sécurité ») stay open and first, notes folded with the « pas des chances » line in sight; open days: filters
  folded (`po-fold`), a day per heading, first formation named, source (« à vérifier ») in sight. Robustesse tile KEPT (owner). Every
  added summary >= 44 px. Red team `redteam_allege.py` (AL1-AL8; AL8 browser).
- **Parcours débloqués (sprint A1, owner 2026-12-05; Robustesse 2035 kept as it is).** The bac techno / pro filières table of
  « Où je me situe » is `table.stack` like the bac général one. With NO profile the Plan B card reads nothing (no request, never a
  default profile, never « pour votre profil »): it says what a profile adds and links « Mon profil ». « Compléter ma liste »: the
  alert says the card « cherche »; when no filière of the list has a solid sécurité the heading says so and points to « Où je me
  situe », the search's zone filter and the professeur principal (words only, no figure, the same-filière rule unchanged). Fees
  outside « privé payant »: `vie.signal`, `GET /api/frais` (no parameter, PUBLIC cache): latest campaign, never a paid contract,
  the fiche's « Par année » line: the amount ONLY when the line is a plain sum of at least `FRAIS_SEUIL` (1,000 €), else 0 = « frais
  à lire sur la fiche », NEVER the largest amount of the line (it may be a four-year total or an income bracket); `paidBadge` falls
  back to `fraisBadge` on every row; `planb.paid` alone still hides, orders and counts. A L.AS is named (« L.AS · option accès
  santé », `lasBadge`, `seo.las`) on the search card, the formation page and the indexable page: the ministry gives it its licence's
  name. `/metier/<id>` counts what the app counts (`seo.metier_depart` = `parcours.for_metier`'s `n_depart` and routes), never the
  formations of the job's own diploma alone, whatever the job's status (a job « sans études après le bac » with routes prints both);
  its rows are examples (said) and carry « privé payant ». Elite red team of A1 (2026-12-05): NO page waits for `/api/frais` (a row
  drawn before the answer leaves a hidden `data-frais` mark, `fraisFill` completes it; the FIRST ROW needing it asks, never the router before a page's first screen: VT6's phone list); an amount
  the line gives for students outside the EU only is not read (`vie.montants_cites`), a fee written without « € » or in pounds is
  « à lire » (`montants_nus`, `frais_a_lire`; third-party text capped at 2,000 characters); a stored profile that cannot be read is
  no profile (`lisible` in `loadPlanB`, never Maths + SES). Red team `redteam_debloques.py` (PD1-PD9; PD8 browser).
- **Left open by the A1 red team, fixed (2026-12-12).** The « privé payant », « frais » and « L.AS » badges carry the site's « i »
  (`tipTxt`, the title's own text: a phone has no hover); the phone tab bar keeps ONE row (`.tabbar { flex-wrap: nowrap }`: it is a
  `nav`, which wraps; no gaps under 360 px); a toolbar badge may wrap; « Compléter ma liste » with only some filières empty counts
  the others in its heading (`cpPartiel`); the reorientation list of Mes vœux names a L.AS (`fili`, `filiTxt`); the stacked bac
  techno / pro filières table keeps the estimate's « i » in its cells (`.tip-stack`). Red team `redteam_ouverts.py` (OV1-OV8; OV6
  browser, nightly, 320 px).
- **Tenir le pic (sprint A2, owner 2026-12-05).** `/api/carte/zones`: closed parameter list (unknown or repeated = 422), `_dkey`
  specialties, `carte.zone_key` (unknown type or mention = the empty answer, never computed); answers kept as BYTES by
  `garde.Memo` (`ZONES_MEMO`: 24 MB, one build per coarse key, 2 builds at once, 8 s wait then 503 + Retry-After 5, never cached; at most `queue` (8) requests WAIT at once, one more
  refused at once: a waiter holds one of the 40 worker threads; `/api/carte/chiffres` under its own `CHIFFRES_GARDE`, nothing kept;
  DuckDB's out-of-memory the same 503); an answer for an AVERAGE goes through `run` and is never kept; the stamp is (warehouse
  fingerprint, connection epoch). A new heavy coarse route uses a `Memo`, never an unbounded build. `carte.zones` reads the layer in
  place (never `formations()` copies). The page retries a 503 once (`apiPatient`: zones and the cards' figures; any other failure never asked twice). DuckDB: `_duck_limits` (memory
  `SUPTRACKER_DUCKDB_MEMORY`, closed shape, default 512 MB; spill folder in the system temp; settings SET only when they differ).
  Data fingerprint = `scripts/build_inputs.py` (import closure of ingest + build): a module the build imports through a COMPUTED
  name would be missed (TP5 forbids one). `fraicheur.VEILLE`: every scheduled workflow has a limit or an exemption with its reason
  (a new scheduled workflow goes there). `scripts/bundle.py` in the data workflow: alert 210 MB, fail 225 MB of Vercel's 250.
  Contact cap per address (`contact.cap_address`, IPv6 /64), never the User-Agent. Red team `redteam_tenir.py` (TP1-TP11).
- **Chiffres justes (sprint A3, owner 2026-12-05).** `config.RUPTURES` = the first campaign of a NEW calculation of an indicator
  (2025: `taux_acces_ens`, the last-called ranks), MEASURED at build (`rupture.py`, `mart.rupture`: the official rate = the public
  report's figure for 99.9 % of 2025's verified reports vs 61 % in 2024; = Σ ranks / confirmed vœux 100 % vs 27-30 %), served in
  `META.ruptures`; « un constat », never « le ministère a changé ». Only `config.meme_calcul` / `transitions` read it. NOTHING crosses
  a break: access-rate errors and ranges from in-calculation transitions (`calibration.TAUX_TARGETS`, hold-out `TAUX_HOLDOUT`, a
  forecast reads `taux_hist`), zone stability likewise, charts lift the pen (`lineChart({ cut })`, series flagged `cut`), no arrow
  or sentence compares both sides, `ruptureNote` (twin `rupture.phrase`, measured figures) wherever both are shown. Pair estimates
  (`semblables.estimate` and its page twin; `doublettes.estimate` until its removal on 2026-12-13) start from the bac général ESTIMATED ACCESS (`series` `acces`), never a
  proposal rate (measured on 2025's published lines: bias -11 -> +0.2). Bac techno / pro: ONE figure, the route's estimated access
  (`profileRate`), the zone's and the search card's. Stability of a « sécurité solide » per bac route x selectivity
  (`calibration.solide_strates`, `mart.solide_strate`, >= `STRATE_MIN` zones, `solideStrates` prints the student's route). The
  Red team `redteam_justes.py` (CJ1-CJ8).
  Elite red team (2026-12-05): the break is measured PER selectivity (`rupture.mesure(strate)`, `mart.rupture.strate`, `MIN_STRATE`;
  2024: 55 % of selective vs 97 % of non-selective formations equal to their report) and the note says so; curves are cut for all.
  The three `part_terminale_*_en_position_admis_pp` ARE declared (`config.PARTS_EN_POSITION`): `prevision.history` / `errors` read
  `meme_calcul` for every indicator, no hold-out = no range. Wording: « nous n'avons pas trouvé d'annonce du ministère », never a
  claim about the ministry; the rate's calibration / test campaigns only through `calibration.taux_phrase()` (twin `repereNote`).
  Bac techno / pro: the report's published route total (`rapport_bac`, the search card's `bacs`) comes before the estimate in
  `profileRate`; masked = the estimate. Every `lineChart(` call has a `cut` or is in CJ6's `NO_BREAK` list with its reason.
  `calibration.PAIR_TARGETS`: pair-read zones are a report figure (one calculation), measured over every transition.
- **Moins de chiffres, plus clair (sprint A4, owner 2026-12-06).** A search card shows ONE figure big, the profile's
  (`carteProfil` = L'essentiel's `profileRate`, red team MC13 on 652 real cards: bac général = `dblParts`: own report pair
  line incl. « Autres », an own bac général table without it = « — » (`bg_table`), else semblables, never the
  group's national figure or ratio (removed 2026-12-13), else the route; bac techno / pro = `pickVoie` line, else the route: a
  published `carte.bac_lines` report rate, else `/api/carte/chiffres` `route` (the route's estimated access, latest campaign);
  outside terminale = the reo estimate; a failed request says « indisponible », never « chargement » forever), its source in words, every computed one `estimTag`; the official rate small under it; the admits' position, the
  per-bac rates and the most represented line in `carteMore` (never removed). Each formation tab opens on `ficheAnswers`'s
  answer (only what the page holds, « pas vos chances d'admission »). The search starts from the stored profile's town
  (`CARTE_KM_DEFAULT` = 50 km; else its académie: audit 7 round 8, 2026-12-12, the académie first put far towns before ones 1 km
  away) only on a first visit with no shared / old link and no saved filters, said with
  « Chercher dans toute la France » (the map back to `CARTE_FRANCE`: the list keeps what the map shows, Codex); a kept « Votre zone » filter is said with its clear button. « Mon profil »: one « Ce que ça
  change » sentence per field, the rest folded; average and lycée / bourse folded. Unknown route or 404 = `viewIntrouvable` (twin
  `seo.not_found_body`, server status 404). `og:image` = `static/og.png` (1200 x 630, `scripts/og_image.js`) on the CANONICAL
  origin with its digest. A 404 / 422 of a page's own request = `viewIntrouvable` (the server's sentence kept, `NF_WHAT`); any
  other failure « Page indisponible » with one h1. The automatic place is written like the place box (`acadLieu`), stored
  with the filters (`F.auto`), never « Étranger », cleared when the student changes the place. `#trust` « D'où viennent ces chiffres ? » on `TRUST_PAGES` only (never home, info, job pages, an unknown
  page). Typed search words expire after `QUERY_RETENTION_DAYS` (62; op « w », SQLite and Lua), are never read past it
  (`query_day_kept`) and older keys are purged (SQLite store open, the dashboard's read once a day: Codex); `/api/compare` and
  `/api/projet/liste` are private POST routes (no-store). Red team `redteam_clair.py` (MC1-MC13; MC11 browser, nightly; MC13 real).
- **Three test tiers (sprint A5, owner 2026-12-06).** `scripts/tiers.py`, run by the CI's `plan` job on the HEAD commit, picks the tier:
  « rapide » for a push to a DRAFT pull request (the push's own diff `before..after`: blast.py's readers, certain and possible, the
  edited test files, the test files importing an edited script, the readers of an edited stylesheet / page shell / asset
  (test files and red teams NAMING the file, `asset_readers`: Codex), the importers of a package module whose diff touches a line
  outside every function (a constant: `module_level`, `module_readers`, Codex), + `ALWAYS`; timed files on their own runner; a file planned >= `HEAVY_SECONDS` (400) gets a runner of its own (PR #179); browser red teams =
  nightly `SUITE` ∩ selection), « complet » otherwise (ready PR, `ready_for_review`, weekly main, manual) and for a draft push touching
  a `BROAD` path (build, synthetic fixture, sharding, requirements, the workflow, a warehouse); « nuit » = the nightly browser run.
  Only « complet » writes the `test` check (a failed plan makes it red); « rapide » answers « tests rapides ». Fixing a red PR:
  convert it to draft, push, mark it ready again (one full run on the final head). A new always-needed file goes in `BROAD` or
  `ALWAYS`. Red team `redteam_paliers.py` (TI1-TI7).
- **Ma liste en une page and the juries of my list (sprint A6, owner 2026-12-06).** Mes vœux's folded card « Ce que regardent les
  jurys de ma liste » (`juryListeCard`, both situations) COUNTS the list's formations per grid field x level (the search filter's
  `META.jury` cut points, `juryLevel`), formations without a verified grid counted apart and named; never a mean, a note or a chance.
  Rows of `/api/voeux` and `/api/reorientation/voeux` carry `jury` (`jury.of_codes` = `jury.weights` restricted to the codes).
  `#/une-page` (tab Mes vœux, route name `unepage`): the list for the professeur principal on ONE A4 page for 10 vœux (profile,
  zone counts « dont N solides », the alert, per vœu zone + official rate + the profile's figure `upFig` = Mes vœux's figure shortened
  + `upJuryTop` (highest published weight, ties kept), « Avant de confirmer », next verified step, questions, QR of the shared list,
  profile in it only if ticked); same request as Mes vœux, none without a profile, the average printed only if ticked; outside
  terminale the reorientation estimate, no zone. Print sizes are `--fs-*` tokens rescaled inside `.up-page`. Red team
  `redteam_unepage.py` (UP1-UP6; UP6 nightly: one printed page for bg, bt, reo). Outside terminale the official rate is
  `v.reorientation.taux_acces_ens` (`upOfficiel`; the reorientation route has no top-level rate: Codex).
- **The fiche's « selon mon profil » block (owner, 2026-12-10; step 1 = harvest only).** Parcoursup publishes on each fiche, per type
  of bac, the lycéens' candidates, ranked, proposals, ACCESS RATE (truncated), those who joined, their terminale averages in bands
  and their specialties; measured on 199 fiches, our estimate is 2.0 points off for bac général (median), 4.1 techno, 4.8 pro, one
  techno / pro formation in five > 10 points off. `scripts/profil_parse.py` (closed sentence shapes, any doubt rejects the block
  whole) and `scripts/fiches_profil.py` (three requests per formation, `afficherPCA`, no other parameter, fiches' hosts only) fill
  `data/fiches/profil/` (`etat.csv`, `profil.csv`: one row per code x year x bac; a new year is ADDED, never replaces; never a
  formation with a bac missing; closed site = no write). Workflow `suptracker-rapports` mode `profil` + the daily run's spare time.
  Red team PR5 keeps the data fingerprint and the package readers in step. Never the official simulator's whole grid (a link).
  Red team `redteam_profil.py` (PR1-PR7).
- **Le taux pour votre profil, au plus proche des chiffres officiels (owner, 2026-12-11; three PRs).** The owner's order: (1) the
  student's OWN line of the formation's cross-checked report (pair in bac général, series + specialties in bac techno, specialty
  in bac pro; at least 20 candidates to be put forward or read by a zone); (2) else the fiche's PUBLISHED rate of the route, only
  when `profil_officiel.usable` (rate printed, fiche candidates within `CONCORDE` 5 % of the ministry's main-phase count, >= 20);
  (3) else the report's total of the route; (4) last the site's estimate, labelled. Source said in words; the present estimates
  (semblables; the pair estimate until its removal on 2026-12-13) fold under the official route rate. PR 1 (done): `profil_officiel.py`, `core.fiche_profil`
  (rows kept whole or dropped, rate never recomputed, `concorde` NULL when nothing to compare), `niveaux` = a measure for the
  owner, never served; `profil.csv` in the data fingerprint; NO page reads the table while the register says « prevu » (FO5).
  PR 2 (done): ONE order in `profileRate`, `carteProfil`, `dblParts`, `vxVoieFigure`, `upFig`: own line (its « Autres » line
  when it has none) from 20 confirmed candidates (`ligneForte`), else the fiche (`profil_officiel.route`, served by
  `voeux.figures` `fiche` / `rapport_bac` and `/api/formation` `fiche_profil`, page's own campaign), else a weaker line, the
  report's total, the estimates last; `ficheSrc` says who is counted (lycéens of the route, main phase); `carte.bac_lines`
  reads the fiche first (`source` "fiche"); a change to it needs the data workflow on the branch (layer details). PR 3 (done, owner validated the counts on 2026-12-12:
  1,007 / 1,122 / 822 zones change for bg / bt / bp, mention assez bien): the zone's rate (`taux_zone`) = the pair line (bac général,
  unchanged), else `journey.profil_rates`: the fiche's route rate, else the report's route total over >= 20 confirmed, else the
  rate of before (official for bg, the route's estimate for bt / bp); `taux_zone_source.source` "fiche" / "rapport_bac"
  (`OFFICIEL_SOURCES`); < 20 route candidates stays « indéterminé »; page twins read `taux_zone` only (no second rule). NO
  stability for these zones (`calibration.persistence_key` « publie: », no row; the note, the legend and the repère cell say
  « stabilité non mesurée »); a bac techno / pro row's `taux_acces_ens` is the estimate, never named « officiel » (`zoneOffNote`).
  The student's own bac techno / pro report line does NOT set the zone (stage 2 does not receive the series). Red team
  `redteam_zone_profil.py` (ZF1-ZF7). Red team `redteam_profil_officiel.py` (FO1-FO10).
- **Moyennes de terminale des élèves entrés (owner, 2026-12-12: « commence par l'affichage des moyennes des admis »; step 1 =
  DISPLAY only).** The fiche prints, per bac, the terminale general averages of the lycéens who JOINED, in tenths of pupils
  (shapes 1-8-1, 1-9, 9-1, 10; over 1-3 years). `profil_officiel.tranches` (closed shapes; one bad cell drops ALL the bands of
  its formation), `core.fiche_moyennes`, `profil_officiel.moyennes` -> `/api/formation` `fiche_moyennes` (the page's own
  campaign, a bac whose candidates are the ministry's only). Card `ficheMoyennesCard` in the folded « Plus de chiffres sur
  l'admission »: bands verbatim, years covered, fiche link, « la fiche fait foi », `FM_NOT_CHANCE`; a stored average is placed
  in the browser (`fmPlace`), with the sentence that the profile's average is the bac's and the fiche's the terminale's; never
  a percentage, an interpolation or a required level. NO zone, list or search reads the bands: reading the level on them
  (steps 2-3) was MEASURED and DECLINED (owner, 2026-12-12: « on ne lit pas les zones sur les moyennes de la fiche »): the bands are too wide (8 pupils in 10 in one band: four zones in five would turn « incertain », the solid sécurités of a mention assez bien fall from 1,534 to 33 in bac général) and the fiche counts the terminale average, not the bac's. The bands stay a display. Red team `redteam_moyennes_admis.py` (MA1-MA7).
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
- **Audit 7 round 8 (2026-12-12, score 87.5).** A pair or similar-formations estimate starting from fewer than `DBL_SEUIL` bac général
  candidates is never printed (`dblParts`, `profileRate`: the route says the counts); a job's lower robust / exposed scenario word starts
  with « seulement »; the apprenticeship offer's button leaves the card's fold when the search asks for apprenticeship (`carteAppTool`);
  « ambitieux » beside the admits' position gets `posAmb`; outside terminale the jury tab opens on `JURY_REO`; a bac techno / pro
  report line is « candidats « X » », never « ligne ». Red team `redteam_tour8.py` (TU1-TU9).
- **Audit 7 round 9 (2026-12-13, score 87.4; owner closed audit 7 there, option B).** A sub-wish of a vœu multiple says so on its Mes
  vœux row (`vmRowTag`, both situations); « dont 0 solide » is bold in the sécurité tile (short: PC7's 2.5 screens); a search card's
  big figure counting every bac général candidate (`fiche` / `rapport_bac`) is « Votre bac général ». Red team TU10-TU11.
- **Two key figures side by side (owner, 2026-12-13, option A; REVERSES sprint A4's fold of the position and R2's « official rate
  first » with a terminale profile).** Search card (`carteFigures`): left bubble = the profile's figure (`carteProfil`) + source + the
  official rate in small type (« Taux d'accès officiel <session> : »); right bubble = `cartePosLine` (the zone's reading, never outside
  terminale or without a profile); `CARTE_NOT_CHANCE` under both; `carteMore` no longer holds the position; `nbspPct` keeps « % »
  with its number; `carteZaxis` under the bubbles. Non-zone facts (statut, sel, L.AS, reco, tension, frais) = `.rc-tags`, one line of
  small text, « i » kept; zone badges, routes, autres, absBadge stay in `.rc-badges`. L'essentiel (`accesTile`, `accesDuo`): with a
  terminale profile and a figure, two bubbles: `profileRateTile(pr, offLine, short)` then `#sum-pos` filled by `fillPosHalf` from
  Plan B's target (`lec`, `taux_acces_ens`) with `cartePosition` (same figure as the card); otherwise as before. Mes vœux: the
  three tools fold under `.vx-outils` on a phone. Red team `redteam_bulles.py` (BB1-BB5), browser in AL8 (card <= 0.95 screen).
- **Rehearsal of the 2027 switch (owner, 2026-12-13; the map opens 17 December).** Simulated on copies of the real warehouse.
  - ONE report per formation on every page: `voeux.figures` and `carte.chiffres` ask `rapports.for_formation(con, cod, latest, …)`
    like `/api/formation`: the report of the campaign the site serves when there is one, else the most recent one, marked « pas
    encore recoupé » (with no session, Mes vœux and the search card took the new session's report while the page and the zone
    read the campaign's own). Red team R10 (rapports).
  - Circuit breaker of the grids harvest (`fiches_grilles.BREAK_MIN` 50, `BREAK_SHARE` 0.30): once 50 fiches that had a grid
    (or a State label) were read again and more than 30 % lost it, the run stops, writes nothing but `last_run.json`
    « lecteur_a_revoir » (the stored grids and labels stay) and `fraicheur.reader_broken` opens « Données pas à jour ». A fiche
    rejected alone still loses its grid (GR5). Red teams GR12 (grilles), DS2 (donnees). The profile harvest already keeps its rows.
  - Expected and NOT errors after the switch: about 2,170 formations of 2025 (716 today) say « vérifiez qu'elle existe toujours »
    (two maps apart); fiches of formations gone may count « failed » until the open data lists the 2027 map; the vœux multiples
    of a group read over two campaigns split for the few days the re-reading takes.
- **Profile bar (point 4 of the UI brief).** `#profile-bar` sits in the shell, above `<main>`, on every page except the stats.
  It shows the stored profile (escaped) and the Mes vœux zone COUNTS, read with the same query as the page (`vxQuery`).
  The alert comes only from the server's `aucune_securite` message. There is no request when the list is empty, and a prompt
  when there is no profile. Red team K7.
- **META stays light (RM5, 2026-12-06).** Every page loads `/api/meta` before its first screen (VT6's phone list was at 8,984 ms of
  9,000 on main): a block only ONE page reads gets its own parameter-less, shared-cached route, never META. The source register is
  `/api/sources` (glossary page only, race-checked; red team F10 + F13 mutants).
- **Front-end.** Never send an empty query parameter (`session=` is a 422); errors go through `apiErrorText` (a 422's detail is a
  list: never shown raw). Escape every stored string with `esc()`. Async renders must check that their
  target element is still the one on the page (navigation races).

## Status (2026-12-07, rule 3.8 in shadow merged with PR #181; pre-registration v4 in shadow on PR #183; sprints A5 and A6 started)
- **Backtest T1-p (done, 2026-12-08):** MDE 18.8 % (> 15 %: « non concluant » before opening; three competitors already
  beaten with no skill in the simulated world, said), digest in `EMPREINTE_EDM`; test run once (`t1p-resultat.json`): module beats
  the trend (+11.1 %) and Métiers 2022 (+8.2 %), not the rebuilt published formula (+0.9 %, p5 −7.7 %) nor equal weights; calibration
  rejected (intervals too wide). Never re-run; a new test = a new pre-registration.
- **Pre-registration v4 (PR #183):** frozen and computed in shadow (rule above). Licence rules: 22 validated on 2026-12-07
  in two rounds (78 licences): 9 from the same-title master, 13 from the licence's own row of the ministry's « Principaux diplômes »
  table; Droit-Économie and two titles with no row stay without; the confirmatory BTS test waits for the next Inserjeunes vintage.
- **Live in `main`:** every feature of the Layout section above, through PR #173 (sprints A1, A2, A3, A4). Warehouse 75.0 MB
  (campaigns 2022-2025), `rapport_textes.duckdb` 39.6 MB, repository 2.15 GB.
- **Sprints A5 and A6 (owner, 2026-12-06: « lance a5 et a6 »):** A5 = three test tiers, warehouses out of git (owner's
  choice: release assets + a Vercel deploy from a GitHub Action, history NOT rewritten), this file split; A6 = « ma liste en une
  page pour mon professeur principal » and the jury read across a list, both before the 18 January freeze. A6's 2026 campaign waits
  for SIES (not published on 2026-12-06: `fr-esr-parcoursup` holds 2025) and decision 7 (not before 11 March).
- **Calendar:** the Parcoursup map opens 17 December 2026; FREEZE 18 January - 11 March 2027 (fixes only); `config.YEARS` ends in
  2025 until 11 March included.
- **Fees someone else pays, the comparator across the break (owner, 2026-12-13, fixed).** `vie.pas_frais_annuels`: an amount the
  line says the Region / Conseil régional / OPCO / État pays (« pris en charge par », « couverts par »), an allowance received
  (« allocation … (1 200 €) ») and a one-off « frais de dossier » are no year's fee of the reader: never « frais à lire » on them, and
  a plain sum over FRAIS_SEUIL only thanks to its application fee is not flagged (16 formations lose a wrong badge, none gains one).
  The fee of students NOT eligible to the Region's funding (>= FRAIS_SEUIL) KEEPS « frais à lire » (owner, 2026-12-13), written « selon
  le financement » with `FRAIS_NE_HELP` (who pays: an employer or a training body may; funded students do not), `/api/frais`
  `non_eligibles`. The comparator names the row « Taux d'accès officiel »; a rate of
  the former calculation beside one of the new (a formation absent from the latest campaign) is marked « ancien calcul, <year> »
  (`cmpTauxMixte`, `cmpTauxCell`); the note under the table is PR #218's `cmpNote`. Red teams PD4 (cases, oracles, 7 mutants), CJ6.
- **Global audit of 2026-12-05, findings NOT yet fixed** (A1 fixed the journeys, A2 the zones route, DuckDB limits, the data
  fingerprint, missed-run alarms, the bundle check and the contact cap):
  - Figures: fixed by sprint A3 (rule above). The national pair ratio, which had no skill over the bac général access
    alone, was removed on 2026-12-13 (rule « Doublettes »). Left to the owner: a bac techno / pro zone reads the estimate even where the report publishes the route total;
    the comparator table says it since 2026-12-13 (`cmpNote`: `ruptureNote` under the table only when its formations' sessions sit on both sides, CJ6;
    the older rate marked « ancien calcul », rule « Fees someone else pays » above).
  - Peak: GitHub cron delivered 34 % of the monitor's runs (the owner installs the external probe of docs/incident.md); the
    suite costs ~970 runner-minutes per merged PR.
- **Awaiting the owner's decision (each reverses or amends an earlier choice):** Robustesse 2035 out of the admission flow or cut
  to three levels (28 November, 2 December; kept as it is for A1 and A2); travel costs, the Céreq card and the immersion card
  removed; the open-days agenda showing Onisep-confirmed dates only by default; « Après le 1er juin » hidden until May.
- **History:** sprint 9 removed (2026-11-02); C-AIOE not computed (needs a validated positive AIOE scale).
