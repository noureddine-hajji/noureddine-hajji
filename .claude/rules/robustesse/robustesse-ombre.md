---
paths:
  - "suptracker/docs/robustesse/**"
  - "suptracker/suptracker/robustesse_diagnostics.py"
  - "suptracker/suptracker/robustesse_echelle.py"
  - "suptracker/suptracker/robustesse_echelle13.py"
  - "suptracker/suptracker/robustesse_echelle14.py"
  - "suptracker/suptracker/robustesse_emprunts.py"
  - "suptracker/suptracker/robustesse_facteur.py"
  - "suptracker/suptracker/robustesse_indices.py"
  - "suptracker/suptracker/robustesse_regle38.py"
  - "suptracker/suptracker/robustesse_socle.py"
  - "suptracker/suptracker/robustesse_t4.py"
  - "suptracker/suptracker/robustesse_v16.py"
  - "suptracker/suptracker/robustesse_v8.py"
  - "suptracker/scripts/redteam_diagnostics.py"
  - "suptracker/scripts/redteam_echelle.py"
  - "suptracker/scripts/redteam_echelle13.py"
  - "suptracker/scripts/redteam_echelle14.py"
  - "suptracker/scripts/redteam_emprunts.py"
  - "suptracker/scripts/redteam_regle38.py"
  - "suptracker/scripts/redteam_socle.py"
  - "suptracker/scripts/redteam_t4.py"
  - "suptracker/scripts/redteam_v16.py"
  - "suptracker/scripts/redteam_v8.py"
---

# Shadow models: phase 1, rule 3.8, socle, ladders, T4, v4, v8, v16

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
