---
paths:
  - "suptracker/suptracker/prevision.py"
  - "suptracker/suptracker/ingest.py"
  - "suptracker/suptracker/config.py"
  - "suptracker/suptracker/calibration.py"
  - "suptracker/scripts/fiches_grilles.py"
  - "suptracker/scripts/redteam_annees.py"
---

# Data: the yearly forecast and the switch to a new campaign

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
- **Ready for 2026 (PR T3, 2026-12-02).** Years come from `config.YEARS` only: `calibration.HOLDOUT` = latest, `CALIBRATION_TARGETS` =
  the two before, `PERSISTENCE_TARGETS` = the two latest transitions, `prevision.CALIBRATION_TARGET` = hold-out - 1. A student-facing
  span is `config.years_span()` / `years_a()` (Python) or `yearsSpan()` / `yearsA()` from `META.years` (page): NEVER a typed
  « 2022–2025 » (red team AN1 scans the package's strings and the page files); the method texts, the glossary and the repère note
  read their calibration / hold-out years from `calibration` / `prevision` (`summary` serves `calibration`), never typed (Codex, AN7). `tests/test_rehearsal.py` builds a 2026 campaign (config
  patched in a fresh process): forecasts 2027 from 2026. Decision 7: `config.YEARS` ends in 2025 until 11 March 2027 included (AN5);
  the switch = add 2026 to config.YEARS + the data workflow, nothing else. Red team `redteam_annees.py` (AN1-AN6).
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
