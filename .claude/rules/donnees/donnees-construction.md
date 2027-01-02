---
paths:
  - "suptracker/suptracker/ingest.py"
  - "suptracker/suptracker/build.py"
  - "suptracker/suptracker/schema.py"
  - "suptracker/suptracker/harmonize.py"
  - "suptracker/suptracker/config.py"
  - "suptracker/suptracker/cache.py"
  - "suptracker/suptracker/carte_suivie.py"
  - "suptracker/suptracker/rupture.py"
  - "suptracker/suptracker/sources.py"
  - "suptracker/scripts/redteam_annees.py"
  - "suptracker/tests/test_annees.py"
  - "suptracker/scripts/redteam_carte_suivie.py"
  - "suptracker/tests/test_carte_suivie.py"
  - "suptracker/scripts/redteam_classe.py"
  - "suptracker/tests/test_classe.py"
  - "suptracker/scripts/redteam_confiance.py"
  - "suptracker/tests/test_confiance.py"
  - "suptracker/scripts/redteam_donnees.py"
  - "suptracker/tests/test_donnees.py"
  - "suptracker/scripts/redteam_justes.py"
  - "suptracker/tests/test_justes.py"
  - "suptracker/scripts/redteam_rapports.py"
  - "suptracker/tests/test_rapports.py"
  - "suptracker/scripts/redteam_sante_lps.py"
  - "suptracker/tests/test_sante_lps.py"
  - "suptracker/scripts/redteam_solidite.py"
  - "suptracker/tests/test_solidite.py"
---

# Build, caches, campaigns, daily refresh, safety of the data

- **Foundation (sprint 3).**
  - Link sources by **Paysage id** (`ref.formation_etablissement.id_resolu`), never by name when an id exists.
    The 2025 SIES export has EMPTY ids: they come from the cartographie, then the previous campaign.
  - Successions are data-derived (transition or UAI vote, ≥ 80 % and ≥ 5 formations); a UAI shared by
    two establishments never votes.
  - Every journey figure is a `evidence.maillon` with a rule-based grade; the chain is never multiplied.
  - Every dataset is in `sources.py` (red team F9 fails otherwise).
- **Scale (sprint 10).**
  - Every route has a policy in `cache.py` (red team S1). A route that records an audience event or carries a personal list is
    NEVER shared-cached (`no-store`); only 200 answers are cached; assets are immutable only with the live `?v=` fingerprint.
  - Counts that a CDN hit would skip are sent by the page (`journey` beacon), never by a cacheable endpoint.
  - `journey.public_stage2` drops only fields the page never reads; rounding is guarded so no printed number changes
    (`toLocaleString` rounds the exact double half away from zero). Plan B and Mes vœux use the full `stage2` rows.
  - CI: branches through their PR, `main` every night, every file (owner, 2026-12-27; weekly before), and on demand (no push trigger since 2026-11-27: a merge does not re-run the suite); a pull request leaves out the heavy files that reach no file it changed, by imports and file names, never by function (`tiers.skipped`; nothing left out on a `data/` path), a red or cancelled night opens an issue and `fraicheur.VEILLE` says a night that never started, stale runs cancelled. Ten shard runners
    (`pytest -n auto --dist loadfile --shard=i/10`, four since 2026-11-17 when two shards reached 41-45 min, five since 2026-11-19 before the vœux peak (slowest of 4: 34 of 45 min), six since 2026-11-23 (balanced shards of one plan ran 24-45 min from run to run), seven since 2026-11-24 (a shard of 4.8 thousand planned seconds hit 45 min on a slow runner), eight since 2026-11-26 (three shards
    hit 45 min on runners 1.5-2x slower on every file alike than the same files earlier that day), nine since 2026-12-12 (a different shard hit 45 min on each of four runs of PR #212, the others 17-34 min), ten since the same evening (owner, PR #213: shard 3 cut twice with no failing test, the suite measuring ~48 thousand seconds), files spread by `tests/durations.json`; a new test file goes in that table, with its
    measured seconds: each file's MINIMUM over several runs of the `measured-durations` line each CI shard prints, since the first file
    of a shard to need the shared synthetic warehouse also carries its build; 2026-11-25: the table was refreshed from one full CI run's lines, the minima having drifted 15 % under: shard 4 measured 6,200 s for 4,140 planned and hit 45 min three times); 2026-11-26: refreshed again from one full CI run's lines (shard 2 measured 6,430 s for 4,812 planned and hit 45 min: carte, robustesse_formations, securite, licence_master had doubled) plus a `timed` runner; 2026-11-26 evening: refreshed from the 8-shard run's lines after shard 8 hit 45 min (robustesse_mutants_1 measured 1,184 s for 592 planned), each shard now planned at ~2,650 s; 2026-12-01: shard 8 hit 45 min on PR S2 (metier_page, vitesse, jpo measured 2-7x their plan): every file reset to its MINIMUM over the three latest full runs' lines, ~2,767 s per shard. 2026-12-08: shard 2 hit 45 min on PR #188 (measured 4,655 s for 3,103 planned on its last full run): reset the same way, ~3,408 s per shard. 2026-12-11: on PR #201 the minima split shards 2 then 7 past 45 min (accompagnement 54 vs 470 s, nomenclatures 743 vs 1,102 s from run to run): every file now takes its MEDIAN over the four latest full runs' lines, ~5,124 s per shard. Same evening, shard 3 hit 45 min on PR #205 (robustesse_mutants_2 measured 564-1,800 s from run to run): medians refreshed from the four latest full runs, ~5,342 s per shard. 2026-12-12: shard 3 hit 45 min on PR #210 (robustesse_mutants_2 1,770 s again, 7,749 s measured): medians refreshed the same way, ~5,946 s per shard. Same day, shard 6 hit 45 min three times on PR #211 with no failing test: the new test file had moved lecture and robustesse_mutants_1 and _2 into ONE shard (robustesse_mutants_2 runs 379-1,104 s from run to run); medians refreshed from the four latest full runs put them in three shards, ~5,907 s per shard. 2026-12-19 (owner: « je suis toutes tes recommandations »): medians refreshed from the four latest green full runs (the old plan measured 5,865 s on its slowest shard for a 4,584 mean; replayed slowest/mean 1.44 -> 1.15), ~4,584 s per shard. 2026-12-23: shards cut four times on PR #296 with no failing test: xdist starts the files with the most TESTS first and queues a second file behind each running one. `conftest.start_order` now starts the longest files first, the shortest right behind them; medians refreshed from three full runs (replayed on that slow day: worst shard 46 -> 36 min). The parts of one split red team (`test_<x>_mutants_<i>.py`, `conftest.split_group`) never share a shard (2026-12-12: robustesse_mutants_1 and _2 on one runner sent shard 6 past 45 min on PR #212; shard 8 then hit 45 min on stale medians: refreshed again). A CI shard prints a `shard-progress <seconds>s start|done <test>` line per test (conftest, controller only, stderr; 2026-12-12: shards cut at 45 min had printed nothing): read the cut shard's last `start` lines without a `done` before refreshing the table or adding a shard. Every red team that calls `time.perf_counter()` (analytics, Plan B, search) runs in the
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
- **Sources committed for later sprints.** Status `depose` (owner_upload, `sprint` and `role` required): a file in data/sources is
  registered before any code uses it; processed workbooks (composite indices, expert crosswalks) are `contrôle croisé` only.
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
  weekly, after the rare fetches (aides, transports, RNCP), and ONCE a day at 10:37 UTC after the reports (daily) and the open days (Monday, Wednesday, Friday;
  owner 2026-11-27: one build a day at most), always only when the harvest changed. The live harvest reads first the fiches with no
  report of the newest report session read. Tests: `tests/test_campaign.py`.
- **Solidité avant le pic (sprint 3, owner 2026-11-21).**
  - The six raw staging tables (MonMaster, InserSup, Inserjeunes x2, IPS, IVAL raw) live in `data/sources_brutes.duckdb` beside the
    warehouse (`staging.move` at the end of the build), committed by the data workflow, out of the Vercel bundle; a red team reads them
    through `staging.relation()`, never `ref.<raw>` directly. The site never reads them.
  - The build ends with `staging.compact` (COPY FROM DATABASE into a fresh file: DuckDB never shrinks a file), then
    `staging.compact_textes` on the texts file (audit fix P0, 2026-12-20: the Vercel function at 234.1 MB of 250): the long-text
    tables of `TEXTES_ZSTD` copied with ZSTD forced (58.2 -> 46.1 MB, lookups 1-3 ms slower), every other table with DuckDB's own
    choice; a view, index or macro in the texts file stops the copy. A new long-text table there goes in `TEXTES_ZSTD`. Red team SO10. `mart.peer_rank` keeps
    value + percentile only; the route joins `mart.peer_distribution` (never repeat a group's figures on every row again).
  - Budget: warehouse < 85 MB (the workflow warns above, fails at 95 MB; ~8 MB per SIES campaign), measured 71 MB, 72.6 MB once the « Contacter » tab was read (2026-11-21).
  - Campaign switch: the harvest's probe reads the fiches' campaign; a newer one sends every fiche read for an older one to the
    front (once a day). Campaign = « analysent les candidatures en … », else the capacity line « N places en YYYY ».
  - Load test `scripts/charge.py` (127.0.0.1 only, no analytics store, fails on any error); never against the live site. One process:
    50 simultaneous visitors without error, ~12 requests/s at saturation. Every answer built once per warehouse goes through
    `carte.once` (one build under a re-entrant lock: 50 first requests built the map layer at once, red team SO9).
    26 December 2026: `--paliers` and `--pause`; the search page's zones of every bac général profile are pieces stored at the build
    (`carte.zones_morceaux`, red team `redteam_classe.py`): a column that starts to depend on both the pair and the mention stores nothing.
  - Red team `redteam_solidite.py` (SO1-SO8), grilles GR11.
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
  fiches unread (newest map's formations only), an aid whose rule stopped matching (EN_ATTENTE never alarms), the map held while the site's
  list does not follow it (`fraicheur.carte_suivie_ok`, owner 2026-12-26), archive >= 3.5 GB. 2027 map guard: a carto session >= `CARTO_GUARD_FROM` (2027) is served only when it lists >= 80 % of the previous
  session's formations (`harmonize.carto_guard`, `meta.carto_garde`; the lists follow the NEWEST map even while it is held: `carte_suivie.py`, red team `redteam_carte_suivie.py`, owner 2026-12-22, see the decisions journal; the PASS and L.AS it no longer holds lead to the LPS, one sentence (`sante_remplacee`, `redteam_sante_lps.py`); 80 %, owner-confirmed 2026-12-02, not 90 %: the complete 2026 map lists 89.5 % of 2025's, DS6). A HELD map is expected while a new campaign's map fills (owner, 2026-12-20: the 2027 map listed 72.7 % on 19 December): the checks then require the previous session served whole and the report saying it (`fraicheur.carte_retenue_problems`, red team donnees DS6 real, DS8 crafted), never a failing suite. Decision 9: archive >= 3.5 GB -> scheduled builds Mon/Wed/Fri
  only (`fraicheur.py --rythme` in harvest-changed); weekly and manual builds never ask. Red team `redteam_donnees.py` (DS1-DS10).
- **Ready for 2026 (PR T3, 2026-12-02).** Years come from `config.YEARS` only: `calibration.HOLDOUT` = latest, `CALIBRATION_TARGETS` =
  the two before, `PERSISTENCE_TARGETS` = the two latest transitions, `prevision.CALIBRATION_TARGET` = hold-out - 1. A student-facing
  span is `config.years_span()` / `years_a()` (Python) or `yearsSpan()` / `yearsA()` from `META.years` (page): NEVER a typed
  « 2022–2025 » (red team AN1 scans the package's strings and the page files); the method texts, the glossary and the repère note
  read their calibration / hold-out years from `calibration` / `prevision` (`summary` serves `calibration`), never typed (Codex, AN7). `tests/test_rehearsal.py` builds a 2026 campaign (config
  patched in a fresh process): forecasts 2027 from 2026. Decision 7: `config.YEARS` ends in 2025 until 11 March 2027 included (AN5);
  the switch = add 2026 to config.YEARS + the data workflow, nothing else. Red team `redteam_annees.py` (AN1-AN6).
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
