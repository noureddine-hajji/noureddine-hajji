---
paths:
  - "suptracker/suptracker/insertion.py"
  - "suptracker/suptracker/salaires.py"
  - "suptracker/suptracker/success.py"
  - "suptracker/suptracker/passerelles.py"
  - "suptracker/suptracker/licence_master.py"
  - "suptracker/suptracker/cereq.py"
  - "suptracker/scripts/redteam_salaires.py"
  - "suptracker/tests/test_salaires.py"
  - "suptracker/suptracker/metiers.py"
  - "suptracker/suptracker/poursuite.py"
---

# Success, gateways, insertion, graduates' pay

- **B1 success in licence.**
  - Figures are per university × broad discipline (never per formation), and the page says so.
  - The national reference is the "Inscriptions principales" row, never "Etudiants".
  - Universities are linked by **Paysage id** first (`success.SIES_PAYSAGE`); the name rules (one explicit
    rule per university, an ambiguous site stays unlinked) are only the fallback for formations without an
    id, graded B, and an independent cross-check in the red team.
  - Masked cells (`ns`, `nd`, `.`) are NULL, never 0.
  - The ministry site rejects automated downloads: the owner commits the workbook.
- **Repère (sprint 5).**
  - Never a probability: only next-campaign RANGES of published indicators, with the hold-out coverage
    printed as measured, never hard-coded. SC-07 (owner's yes, 30 December 2026): the range of the share of admits is per
    size AND mention (`calibration.pick_cdf`), at least one admit wide, withheld over half the scale with a plain sentence; the page prints the
    coverage measured for the student's own mention (`cdf_by_mention`), never the overall one. Never an access rate by mention:
    candidates by mention are not published.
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
  - An IMPOSSIBLE published rate (outside [0, 100]: the InserSup file of 17 December 2026 has stable rates of 101-107 % at 18 months)
    is never served, never clamped (`licence_master.taux_publie` = None; owner 2026-12-17). Red teams L3 (2 mutants), I5 (counted).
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
- **Combien gagnent les diplômés ? (PR S1, owner 2026-12-01).** `salaires.py`, card after the insertion card in « Emploi et métiers ».
  InserSup's THREE published values (net monthly, full-time equivalent, salaried employment in France, 18 months), as published, with
  the class and who is counted; the salary class is read from the type's national row (`salary_year`: 2022 when employment reaches 2024),
  never assumed; licence = the university's masters of its discipline (by leavers, NEVER by salary; masked counted, parts named) + totals
  + « toute licence générale »; schools = their own totals (Paysage id), all entry routes (said); BUT = « pas de salaire publié ». The
  Céreq median income (3 and 6 years, NOT full time) lives in this card only (one figure, one place). Never « vous gagnerez ». Recruitment
  firms' salary guides are NOT used (owner, 2026-12-01: reuse reserved, placements-based, executives in Île-de-France). Red team
  `redteam_salaires.py` (SA1-SA5).
