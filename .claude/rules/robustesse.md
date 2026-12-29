---
paths:
  - "suptracker/suptracker/robustesse*.py"
  - "suptracker/suptracker/methode_robustesse.py"
  - "suptracker/suptracker/observee.py"
  - "suptracker/scripts/redteam_observee.py"
  - "suptracker/scripts/observee_stabilite.py"
  - "suptracker/scripts/licence_sortants_calcul.py"
  - "suptracker/tests/test_observee.py"
  - "suptracker/docs/robustesse/**"
  - "suptracker/scripts/redteam_robustesse*.py"
  - "suptracker/scripts/redteam_regle38.py"
  - "suptracker/scripts/redteam_emprunts.py"
  - "suptracker/scripts/redteam_socle.py"
  - "suptracker/scripts/redteam_echelle*.py"
  - "suptracker/scripts/redteam_facteur.py"
  - "suptracker/scripts/redteam_diagnostics.py"
  - "suptracker/scripts/redteam_v8.py"
  - "suptracker/scripts/redteam_v16.py"
  - "suptracker/scripts/redteam_t1*.py"
  - "suptracker/scripts/redteam_t4.py"
  - "suptracker/scripts/redteam_barriere.py"
  - "suptracker/tests/test_barriere.py"
  - "suptracker/scripts/redteam_demande_offre.py"
  - "suptracker/tests/test_demande_offre.py"
  - "suptracker/scripts/demande_offre_calcul.py"
  - "suptracker/scripts/v16_chaine.py"
  - "suptracker/scripts/t1*.py"
  - "suptracker/scripts/t4*.py"
  - "suptracker/scripts/facteur_calcul.py"
  - "suptracker/tests/test_robustesse*.py"
  - "suptracker/suptracker/robustesse.py"
  - "suptracker/suptracker/robustesse_diagnostics.py"
  - "suptracker/suptracker/robustesse_echelle.py"
  - "suptracker/suptracker/robustesse_echelle13.py"
  - "suptracker/suptracker/robustesse_echelle14.py"
  - "suptracker/suptracker/robustesse_emprunts.py"
  - "suptracker/suptracker/robustesse_facteur.py"
  - "suptracker/suptracker/robustesse_formation.py"
  - "suptracker/suptracker/robustesse_indices.py"
  - "suptracker/suptracker/robustesse_regle38.py"
  - "suptracker/suptracker/robustesse_socle.py"
  - "suptracker/suptracker/robustesse_t1.py"
  - "suptracker/suptracker/robustesse_t1o.py"
  - "suptracker/suptracker/robustesse_t1p.py"
  - "suptracker/suptracker/robustesse_t1r.py"
  - "suptracker/suptracker/robustesse_t4.py"
  - "suptracker/suptracker/robustesse_v16.py"
  - "suptracker/suptracker/robustesse_v8.py"
  - "suptracker/scripts/redteam_echelle.py"
  - "suptracker/scripts/redteam_echelle13.py"
  - "suptracker/scripts/redteam_echelle14.py"
  - "suptracker/scripts/redteam_robustesse.py"
  - "suptracker/scripts/redteam_robustesse_formations.py"
  - "suptracker/scripts/redteam_robustesse_vue.py"
  - "suptracker/scripts/redteam_t1.py"
  - "suptracker/scripts/redteam_t1o.py"
  - "suptracker/scripts/redteam_t1p.py"
  - "suptracker/scripts/redteam_t1r.py"
  - "suptracker/scripts/t1_edm.py"
  - "suptracker/scripts/t1_essai.py"
  - "suptracker/scripts/t1_sources.py"
  - "suptracker/scripts/t1o_edm.py"
  - "suptracker/scripts/t1o_essai.py"
  - "suptracker/scripts/t1r_essai.py"
  - "suptracker/tests/test_robustesse_formations*.py"
  - "suptracker/tests/test_robustesse_vue*.py"
  - "suptracker/scripts/messages_v62.py"
  - "suptracker/scripts/porte_v50_calcul.py"
  - "suptracker/scripts/porte_v61_calcul.py"
  - "suptracker/scripts/redteam_porte_v50.py"
  - "suptracker/tests/test_porte_v50.py"
---
# Robustesse rules (split from CLAUDE.md, A5.3)

Robustesse 2035: the student-facing model (jobs, formations) and the shadow remodel (pre-registrations, ladder, v16 chain, backtests). Loaded when a robustesse file is read or edited.

- **What a formation says: a message or an explained silence (pre-registration v62, 27 December 2026, model 2027.13-f; published
  on the owner's yes of 28 December 2026, once the expert jury validated it).** It replaces the five levels, the tile, the search line and the search filter for FORMATIONS; a JOB keeps its
  five levels, headed « Sa place parmi les métiers ». Where an older bullet below speaks of a formation's level or repère, this one wins.
  - `robustesse_message.py` (build only, NumPy): `favorable`, `regarder`, `pas_net` (`milieu`, `partage`), `non_calcule` (`masters`,
    `apres_etudes`, `peu_de_metiers`, `hors_comparaison`). A clear message needs four conditions: the outer 30 %, 80 % of 2,000 weight
    draws, each of six readings, exposure and demand both on its side of the median. The OECD reading is a line, never a veto.
  - The page (`formationRobustesseCard`, `ROB_MSG`, `ROB_POURQUOI`, `ROB_AJOUT`): title, reason, added line; then the caveats; every
    detail folded. On a BTS or BUT with a clear message: « ce diplôme seul » and the published share who go on studying, with its year.
    `ocde_confirme` false always prints its line and never removes the message. The change of method is said until 1 September 2027
    (`ROB_SAISON`). Each job carries two answers on fixed cuts (`reponses`), against the jobs, never against the formations; a diploma
    with too many tied jobs lists them all (`metiers.liste`).
  - Never a colour, a gauge or a warning icon for a formation; never on a search card, a filter, a sort or Plan B. Mes vœux: the
    message in muted text beside the zone, never merged with it. The score stays in « Détail du calcul »; `echelle`, `repere` and
    `repere_national` stay STORED (frozen versions read them) and are never sent to a page.
  - Words banned in every formation string: protégé, sûr, sécurité, garanti, à l'abri, menacé, « une grande partie des tâches », and the
    five level words. Sentences of at most 30 words. Never claim that the stability test T3 is passed. The published re-run (500, v63) is 90.3 ± 0.5 % for a bar of 90 %: « à peu
    près la barre », never a side of it inside the margin.
  - A diploma that leads to one job, a list of jobs that share their measures, the preparation for primary teaching: `robPourquoi` gives
    each its own sentence, the stored `cause` does not change. No sentence may contradict the number of jobs printed below it.
  - `docs/robustesse/messages-v62.json` freezes the 23 clear mixes for tests A and B (`scripts/messages_v62.py`); never edit it.
    Every build runs test A and prints a GitHub warning when it fails or an alarm rings; what follows is decided by hand (README).
  - Words the jury of 28 December 2026 fixed: only the formation's PLACE is tried by the draws and the six readings, never « le message tient »;
    one or two linked jobs are never « son métier »; the silence `peu_de_metiers` is our rule's, never « ni un bon ni un mauvais signe »; no
    share of robust jobs in the folds of a formation without a trend; « en moyenne » before the two reasons.
  - Red team `redteam_robustesse_messages.py` (MS1-MS16).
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
  source » (Métiers 2030, BMO, OIT, codes: folded, never removed). Red team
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
  famille = « souvent après d'autres études »). Both are stored, shown nowhere since v62.
  Main jobs listed only when the cut does not split a tie. data/rncp (workflow `suptracker-rncp`) is in the data fingerprint and out
  of the Vercel bundle. Red team `redteam_robustesse_formations.py` (RF1-RF10).
- **Robustesse follow-ups (owner, 2026-11-17; model 2027.2 / 2027.2-f).** AEI observed use (`pct`, global, May 2026, detailed
  occupations only) per ISCO = MEAN over the official O*NET links; a second RANK cross-check of the OIT exposure (> 15 points lowers
  the agreement, floor 0.5), NEVER in the exposure, score or scenarios (RB12). Mes vœux: `robVoeuxCard` = zone and message in
  SEPARATE cells, list order kept, never one mark, from `/api/reconnaissance` (`robustesse` key, `robustesse_formation.compact`; no
  new request). Method page `methode_robustesse.py` (`/robustesse`, a legal.SLUGS page): weights read from the constants, `CHANGELOG`
  lists every MODEL_VERSION (bump the version AND the changelog together). RF9-RF10.
  Owner, 2026-12-15 (« accessible au plus grand nombre »): `/robustesse` = `page()`, for parents and lycéens: no jargon (RF10
  `JARGON`, whole words), no model version, the messages and level names as the site prints them, every
  figure read from the modules or stored results (weights, level shares, `stabilite_simple` from the stored re-runs of the message rule, the hiring check, T1
  verdicts with today's formula as their comparator, v16's T3 and gate), no promise either way. `/robustesse-technique` = `technique()`: every source, formula,
  test and the CHANGELOG. Audited by 4 readers (parent, lycéen, teacher, statistician), rubric in the PR.
  A licence goes through its masters with >= MIN_MASTERS masters or >= MIN_MASTER_JOBS jobs (`enough_masters`; owner 2026-11-18:
  first 2 / 5, re-set the same day to 1 / 1, model 2027.4-f); otherwise its own jobs (else family), masters kept, reason said.
  Owner, 2026-11-18: the formation card shows the PUBLISHED insertion of a BTS (Inserjeunes, own establishment, each option apart)
  or a BUT (InserSup: specialty at the university, else all its BUT, else the specialty in France) in its own block BESIDE the
  score, never in it (`robInsPublie`). RF11: the search has no robustesse line, filter or sort (v62), an old link still opens.
  Owner, 2026-11-22 (model 2027.8-f; STORED only since v62): five levels among the Parcoursup formations
  on the national basis (jobs + diversity), 10/20/40/20/10 % (« Très robuste », « Robuste », « Dans la moyenne », « Plus exposée »,
  « Très exposée »; `ECHELLE`, `ECHELLE_PARTS`, `niveau5`, `with_echelle`), placed PER SCENARIO among that scenario's scores of the
  formations' OWN blocks (borrowed/inherited/offer/certification blocks placed, never counted; ties never above/below); scenarios
  that disagree = both levels stored. Never a min-max 0-100 (1 raw point = 3 shown). RF18 (independent oracle, crafted + real).
  Owner, 2026-11-20 (model 2027.5-f): an apprenticeship offer SIES does not publish takes its DIPLOMA's block
  (`robustesse_formation.inherited`) only when EVERY latest-campaign formation of the same type and mention (`carte.diplome_of`,
  acronym prefix « BTS - » dropped from a closed list) has a scored block and all are identical; `herite` says it, it is added after
  the repères (never ranked). Still no zone, rate or SIES figure. RF13.
  An offer whose diploma SIES never publishes is scored on its OWN national sheet (`offer_blocks`, « direct »): no filière repère,
  the national repère PLACED among SIES rows only (never added), `diplome_offre` = the rule. RF14.
  Neighbours (owner, 2026-11-20, model 2027.6-f): a formation with no outlets that leads DIRECTLY to a scored one borrows its block
  (`NEIGHBOUR_RULES`: CMI -> licence of the same mention and UAI; mise à niveau hôtellerie-restauration -> BTS MHR), every neighbour
  scored and identical, confidence x 0.8, no filière repère, national repère placed, `voisine` said on the card. Literary CPGE and
  ENS D1/D2 were refused (weak links). RF15.
  No score on purpose (owner, 2026-11-20): an engineering school's bachelor (« Formation Bac + 3 / 4 ») never borrows the engineer's
  block (another diploma, the engineering cycle is not automatic); `absent` (`ABSENT_RULES`) sends the reason, the card
  says it, never a figure; only « Formation Bac + 3 / + 4 » (never + 5). A borrowed block keeps its national repère's
  `apres_etudes`; the neighbour notice is two sentences (<= 30 words). RF15, RF16.
  RNCP certification (owner, 2026-11-20, model 2027.7-f): an offer « FP - … » with no Onisep sheet is read through the RNCP fiche
  of the SAME title (`cert_title` / `cert_key`, format only), only when every ACTIVE fiche of that title has the SAME ROME codes
  (several certifiers with other codes = no figure; expired alone = none); jobs = Onisep jobs of those codes, method « certification »
  (x 0.5), no filière repère, national repère placed, said on the card (« lien moins direct »). RF17.
  Engineering bachelors (owner, 2026-12-09, model 2027.11-f; REVERSES « no score on purpose » of 2026-11-20): a bachelor
  (« Formation Bac + 3 / 4 ») borrows the engineering cycles of the SAME UAI (`bachelor_cycle_ingenieur` in NEIGHBOUR_RULES, every cycle
  scored and identical), confidence value KEPT (`VOISIN_WEIGHTS`: the cycle's block already reads the engineering family at half
  weight; any cut sends it under the floor) and its confidence read « réduite » (`VOISIN_REDUITE`); the card says « si vous y poursuivez »,
  « pas ceux de la spécialité du bachelor » (every engineering cycle has the same family block: no specialty exists in the data).
  No cycle at that UAI = `absent` as before, worded « Parcoursup n'en liste aucun à cette adresse ». RF15, RF16.
  National diplomas through their RNCP fiche (owner, 2026-12-09, model 2027.11-f): a SIES formation with no block whose diploma is in
  `SIES_CERT` (BTS, CS, BPJEPS, DEJEPS, DEUST, DSP, DE sanitaire; one rule per type) reads the RNCP fiche of the same TYPE
  (`abrege`) and title (`typed_index`; JEPS by spécialité|mention, `jeps_key`), active, same ROME codes; a title with only inactive
  fiches follows France Compétences' own « nouvelle certification » link (`successors`, said on the card).
  Method « certification » (x 0.5), no filière repère, national repère placed; after the neighbours, before the offers' inheritance.
  FCIL, DU / DE d'établissement, licences, CPGE, preparatory years: never (no national fiche of their own). RF20.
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
- **Backtest T1-p (done, 2026-12-08):** MDE 18.8 % (> 15 %: « non concluant » before opening; three competitors already
  beaten with no skill in the simulated world, said), digest in `EMPREINTE_EDM`; test run once (`t1p-resultat.json`): module beats
  the trend (+11.1 %) and Métiers 2022 (+8.2 %), not the rebuilt published formula (+0.9 %, p5 −7.7 %) nor equal weights; calibration
  rejected (intervals too wide). Never re-run; a new test = a new pre-registration.
- **Pre-registration v4 (PR #183):** frozen and computed in shadow (rule above). Licence rules: 22 validated on 2026-12-07
  in two rounds (78 licences): 9 from the same-title master, 13 from the licence's own row of the ministry's « Principaux diplômes »
  table; Droit-Économie and two titles with no row stay without; the confirmatory BTS test waits for the next Inserjeunes vintage.
- **Modules 3.3 and 3.4, pre-registration v27 (owner, 2026-12-13: « Oui pour le pré-enregistrement 27 »).** Frozen before any
  calculation (`docs/robustesse/preenregistrement-v27.md`, digest in `PREENREGISTREMENT`): the seven open points of CDC rev 125
  (h, ρ_C/μ_k/υ/ψ/η/n, z = published Métiers 2030 scenarios only, g and d after 2030, A an S curve, σ = 0, τ_k), the stock = Dares
  employment 2015-2024, tension from 2025, outputs as quantiles (seed 2027). The LIFT « offres mentionnant l'IA » series
  (`lift_offres_ia`, CC BY 4.0) CONTROLS the adoption curve's direction, never its level (< 0.1 % of offers). The R table is shown to
  the owner before any run; the France Travail API is a cross-check only, its key a GitHub secret (never in the repository). Shadow
  only, version 2 (gate closed): nothing a student reads changes.
- **Table R, the regulatory barrier (pre-registration v27 section 8; owner-validated 2026-12-14).** `robustesse_barriere.py` reads the
  owner's checked workbook (`data/sources/table-R-barriere-reglementaire-verifiee.xlsx`: « Oui » keeps the proposed scores, « Non »
  takes the comment's first line « Monopole x Quota y Responsabilité z R = w », the rest is the reason; any doubt raises) and the
  table is FROZEN as `docs/robustesse/table-R.csv`, digest `EMPREINTE_R` (`table()` refuses another). 81 families, 55 corrected by
  the owner, R = 1 for V1Z and V2Z only (the owner: concours and posts opened are not training quotas; a rule covering part of a
  family is 0.5). A change = a new pre-registration. Shadow only. Red team `redteam_barriere.py` (RR1-RR6).
- **Modules 3.3 and 3.4 in shadow (owner, 2026-12-14: « fige le pré-enregistrement 28 et code les modules »).**
  `robustesse_demande_offre.py` (rm28) follows v27, v28 (families, passages, sources) and v29 (precisions frozen BEFORE the first real
  run); numpy imported on first use (the method page reads `stored` only). `scripts/demande_offre_calcul.py` writes
  `docs/robustesse/demande-offre-resultat.json` ONCE (refused unless v29 and v30 are registered and the faulty run is kept), digest in
  its own commit (`EMPREINTE_RESULTAT`); estimates, prior checks and non-projecting criteria only: `projection()` refuses while the
  version-2 gate is closed (v27 13). v30: the first run added Métiers 2030's entrants in THOUSANDS to the Dares employment in PERSONS
  (stock criterion); kept apart (`demande-offre-resultat-code-fautif.json`, `EMPREINTE_FAUTIF`), unit converted (`MILLIERS`), rerun
  differs only in the stock. v31 (Codex): υ residuals read each ρ_C law's MEAN after truncation to [0, 0.99]
  (`esperance_loi`, `rho_moyens`, published as `esperance`), never its location; π weighs each FAP-2009 code of a ROME code equally,
  then sums by family; v30's run kept apart (`demande-offre-resultat-code-fautif-v30.json`, `EMPREINTE_FAUTIF_V30`), the rerun differs
  only in υ and the laws' means. v32 (Codex): a school's socle cell keeps its continuers `c` (`robustesse_socle._ecole`), read for
  q_pours; v31's run kept apart (`EMPREINTE_FAUTIF_V31`), rerun after a warehouse rebuild, differs only in the continuation
  shares and leavers per type. That run STOPPED itself (a master moved too: its title was the last row read, no fixed order);
  v33: a master's title = its latest session's (`mention_recente`), the stopped run kept apart (`EMPREINTE_ARRETE_V32`), rerun on
  the same warehouse moved only the masters' links. v34 (Codex): a capacity published at ZERO limits leavers to zero
  (`capacite`: only an unpublished one is absent, never a truthiness test); v33's run kept apart (`EMPREINTE_FAUTIF_V33`), the
  rerun moved only the leavers per type (a BPJEPS and a BTS). v35 (Codex): leavers read the latest campaign's candidate count, a
  published ZERO included (`C_dernier`, `derniers_candidats`), never the campaign before; the ln C panel keeps positive counts;
  v34's run kept apart (`EMPREINTE_FAUTIF_V34`), only leavers per type moved. v36 (Codex): a BTS's own continuation share needs ONE InserJeunes row for
  its link, masked rows counted (`lignes_ij`, the socle's rule); v35's run kept apart (`EMPREINTE_FAUTIF_V35`); v36's run STOPPED
  (the BTS count by continuation source, `q_pours`, moved too, unnamed in its list: `EMPREINTE_ARRETE_V36`); v37 names it, the rerun
  equals the stopped run but the version. A rerun's allowed-difference list names EVERY field the fix touches, counts included. v39
  (owner, after the stock diagnosis; v38 replaced, it omitted version-0 frozen numbers, DG7 `REMPLACEE_PAR`): the stock receives
  every post to fill, departures + creations (`postes_a_pourvoir`; entrants alone replace ~93 % of departures); the projection adds
  `autres_entrants`; two references for information only (2015 held, 2005-2015 trend); v37's run kept apart (`EMPREINTE_V37`). A published zero is a value: never a truthiness test
  on a count, rate or capacity. Any read keyed on a non-unique column needs an explicit rule, never row order. Measured: prior checks pass, E[Λ − Λ̄] and T1 pass, the stock criterion FAILS (v39: 43 % in 2024, 80 % needed; references 37 % and 63 %):
  module 3.4 not accepted; a correction = a new pre-registration. Units: every Métiers 2030 count is in thousands. Red team
  `redteam_demande_offre.py` (DO1-DO12, 36 mutants; DO10 redoes the run: floats within 1e-9 relative, `REPRO_REL`, since the CI's
  InserSup republished (owner 2026-12-17, « Oui »): DO10 reproduces only on the rows the result was computed on
  (`EMPREINTE_INSERSUP`, order-independent digest of the staged rows); on other rows the v39 result stands as published (IT8's
  precedent), the formation count still checked.
  numpy build and CPU sum in another order, every other leaf exact).
- **Tension level per family, pre-registration v40 (owner, 2026-12-14: « Oui »).** The France Travail API « Marché du travail »
  (indicator `stat-perspective-employeur`, component PERSPECTIVE, national, 2025) downloaded by `suptracker-francetravail.yml`
  (secrets `FRANCE_TRAVAIL_CLIENT_ID` / `_SECRET` only; at most 10 calls/s, ROME APIs 1 call/s) into
  `data/francetravail/tension_rome.csv`, frozen by `EMPREINTE_TENSION_API`. Only the ROME codes of the official Dares tables are read
  (ROME 4.0 sheets added since: no official link, the Substitutions API lists 0 job replacements); a family's raw level = the SIMPLE mean
  of its codes (a code in two families counts in each); the Dares scale by an OLS line on its 59 published 2025 jobs at the 228 level
  (a 341 code's first five characters = its parent); no level when the rank agreement < 0.5 or β <= 0. Written ONCE by
  `scripts/tension_niveau_calcul.py` into `docs/robustesse/tension-niveau.json` (`EMPREINTE_NIVEAU`, own commit); the v39 3.3/3.4 run is
  NOT redone. Measured: agreement 0.78, R² 0.57, 77 of 81 families; P0Z, P1Z, P2Z, P4Z without (public service, not measured by France
  Travail), named on the method page (`tension_niveau_html`, family labels from table R). Shadow only. Red team
  `redteam_tension_niveau.py` (TN1-TN9, 18 mutants).
- **Families nobody measures, pre-registration v41 (owner, 2026-12-14: « je suis tes recommandations pour les 4 familles »).** A
  family v40 leaves without any code read (P0Z, P1Z, P2Z, P4Z: recruitment by concours; no value in the API, the Dares or BMO 2026; a
  Métiers 2030 imbalance proxy ranks at 0.06 with the measured levels, not used) gets the MEDIAN of the measured levels and their
  standard deviation (n − 1) as its law, confidence « faible », computed at read time from v40's frozen file
  (`robustesse_demande_offre.niveaux_complets`, no new result file); nothing is filled when v40 published no level. The method page
  says « valeur neutre, non mesurée » (`imputees_html`), never a measure. Replaced only by a new pre-registration (e.g. DGAFP
  candidates per post, if the owner uploads them). TN9.
- **Public-service families from the concours, pre-registration v42 (owner, 2026-12-15: « Voici le fichier revu »).**
  `robustesse_concours.py` (rm42) reads the DGAFP « Recrutements externes » 2026 zip (owner upload, `EMPREINTE_SOURCE`) through the
  owner-validated corps table frozen as `docs/robustesse/table-concours-familles.csv` (`EMPREINTE_TABLE`; a row's role: mesurée,
  repère or écarté; readers FPT figure 4, Ville de Paris figure 7, the long series by block name, a trailing « * » ignored). Index =
  0.45 z(−ln present/posts) + 0.40 z(max(0, 1 − admitted/posts)) + 0.15 z(1 − present/registered), session means, pooled z (n − 1),
  missing component = weights back to 1; < 10 posts or no one present set aside; family = POSTS-weighted mean; OLS on the repère
  families (>= 8, Spearman >= 0.5, β > 0). Written ONCE by `scripts/tension_concours_calcul.py` (`EMPREINTE_RESULTAT`). Measured:
  agreement 0.82, P0Z/P1Z « faible » (one concours), P2Z/P4Z « réduite », residual sd 0.59. It REPLACES v41's neutral value only for
  the families it measures (`imputees_html` says which); the v39 3.3/3.4 run is not redone. Method page only. Red team
  `redteam_tension_concours.py` (TC1-TC7, 21 mutants); TN7 reads the v40 sentence itself (the v42 table names the families too).
- **Stock criterion on the smoothed employment, pre-registration v43 (owner, 2026-12-15: « oui, prépare le pré-enregistrement 43 »).**
  `robustesse_demande_offre.stock_lisse`: v39's equation started from the smoothed 2015 employment and compared with the smoothed
  employment (`lisse`, trailing mean over `LISSAGE` = 3 years, never centred); references on the same reading (trend 2006-2015 over
  nine years). Frozen before any smoothed reading; ONE attempt (no other window, tolerance or centring: a new try = a new version).
  `scripts/stock_lisse_calcul.py` writes `docs/robustesse/stock-lisse-v43.json` once, after reproducing v39's shares exactly
  (`EMPREINTE_STOCK_LISSE`). Measured: 48 % in 2024 (v39 43 %), references 40 % / 68 %: NOT met, module 3.4 stays not accepted;
  exploratory. Method page `stock_lisse_html` (both readings). Red team `redteam_stock_lisse.py` (SL1-SL5, 12 mutants).
- **Stock fed by « Les métiers en 2022 », pre-registration v44 (owner, 2026-12-15: « Préparer le 44 »).**
  `robustesse_demande_offre.stock_m2022`: v39's stock fed by the forecast of the tested period (Tableau B 2012-2022, central, digest
  `EMPREINTE_TABLEAU_B`); pairs « X-Y » = X and Y, « AUTRES » out, a pair across two v39 families or a missing family raises
  (`flux_m2022`); d = (posts − creations) / emploi_2012 / 10, emploi_2012 = emploi_2022 − creations; verdict on the OBSERVED
  employment, the smoothed reading published beside. `scripts/stock_m2022_calcul.py` writes `docs/robustesse/stock-m2022-v44.json` once
  (`EMPREINTE_STOCK_M2022`). Measured: 42 % in 2024 (smoothed 47 %): NOT met, module 3.4 stays not accepted; exploratory. Method page
  `stock_m2022_html`. Red team SL6-SL9 (23 mutants in all).
- **Stock judged against simple methods and on its drift, pre-registration v45 (owner, 2026-12-15: « Figer A D et C »).**
  `robustesse_demande_offre.criteres_v45` judges v39's reconstitution (observed employment) by the mean absolute LOG error 2016-2024
  weighted by 2015 employment (`_juge`): A1 ratio to the 2015 employment held, upper bound (95 %) < 1; A2 ratio to the 2005-2015 trend,
  upper bound <= `V45_A2_MARGE` (1.15); D1 |lower weighted median signed error of 2024| <= 0.05 (`mediane_ponderee`); D2 |OLS slope of
  the yearly medians| <= 0.01 AND its 90 % interval contains 0; intervals = 5,000 draws of DOMAINS (the code's letter, weights
  renormalised), seed 2027. C (employment share within 10 %, `part_emploi`) and v27's family shares published, never deciding; v44
  and v43 read the same way for information. Written ONCE by `scripts/stock_criteres_calcul.py` (`EMPREINTE_STOCK_CRITERES`). Measured:
  A1 0.84 (upper 0.98) met, A2 1.04 (upper 1.23) NOT, D1 −3.9 % met, D2 −0.52 point/year met: not met, module 3.4 stays not accepted;
  exploratory. CONFIRMATORY = `confirmatoire_v45` on the first Dares year after 2024 (A1/A2/D1 on that year alone, D2 on 2016..a, seed
  2028), written once by `--confirmatoire` into `stock-criteres-v45-confirmatoire.json`. Method page `stock_criteres_html`. Red team
  SL10-SL13 (40 mutants in all).
- **Pre-registration v46 (owner, 2026-12-15: « Figer le 46 »), two parts.** STOCK: `stock_v46` = exp(0.5 ln N39 + 0.5 ln NT)
  (`combine_v46`, `V46_POIDS`), judged by v45's `_juge` unchanged (seed 2027, 5,000 domain draws); written ONCE by
  `scripts/stock_v46_calcul.py` (`EMPREINTE_STOCK_V46`), which first finds v45's published reading of v39 on the same draws. A2 passes
  by construction (bound (R_T39 upper + 1) / 2), said on the page. Measured: A1/A2/D1 met, D2 NOT (slope −0.41 point/year, interval
  excludes 0): module 3.4 stays not accepted. Confirmatory `confirmatoire_v46` (seed 2028). Both confirmatory scripts read
  `derniere_annee_dares()` first, never a year the file lacks (Codex; SL17). Page `stock_v46_html`; red team SL14-SL17.
  T3: judged on the DISPLAYED reading (`t3` keys `lecture`, `B.lecture`; `lecture()` = `affichee` of the unperturbed first 500
  draws, `ecart_lecture` = distance to the nearest shown class); same thresholds, perturbations and 70 % rule; the gate (`porte`)
  reads the confirmatory `lecture.reussi` (A, else B), never v16's same-class measure. Written ONCE by `scripts/t3_v46_calcul.py`
  (reproduces v26's T3 first) into `t3-v46.json` (`EMPREINTE_T3_V46`): A 88.3 % / 2.2 %, B 91.3 % / 1.3 %: both fail; exploratory.
  Page `t3_lecture_html`; red team VK7-VK9.
- **v47, the anchored employment bridge (owner 2026-12-15).** Block B: each family's sub-code weights sum to its « Les métiers en
  2022 » employment (merged rows once) x block A's total ratio; relative rows; same NNLS (`poids_souscodes_v47`, `nnls_relatif`).
  Adopted only if, against M2030's 2019 employment (never read by the bridge), no family is under half and the median gap <= 0.135.
  Written ONCE by `scripts/pont_v47_calcul.py` (reproduces v46 on v28 first) into `pont-v47.json` (`EMPREINTE_PONT_V47`): adopted
  (8.3 %, none under half; v28 13.5 %, 8 under half); v46 redone on it: A1, A2, D1, D2 met: module 3.4 ACCEPTED, exploratory.
  Tableau B is read at its 2010-2012 base (`emploi_2022 − creations_central`), NEVER its 2022 projection: a first run did (Codex),
  kept as `pont-v47-erreur.json` (`EMPREINTE_PONT_V47_ERREUR`), said on the page.
  The confirmatory runs read `pont_adopte()` with the weights FROZEN at adoption (`pont-v47-poids.json`, `EMPREINTE_POIDS_V47`,
  `poids_v47_geles` read before any refit; Codex). T1-p keeps its own weights. Page `pont_v47_html`; red team SL18-SL22.
- **« Version observée » on the formation page (owner 2026-12-15: « Coder cette version », « N'oublie pas de passer le test de
  stabilité »; pre-registration v48).** `observee.py`: a tile « Emploi stable » (« En emploi » for a BTS) in L'essentiel and the
  card « Après la formation » (aller au bout / trouver un emploi / métiers visés en 2035) in « Emploi et métiers »; NEVER a class,
  a score or a chance. Figure = the v14 ladder: A published, C/D/E an estimated range (a D line spanning two Céreq groups has a
  range and no point: still shown). A published figure is alone only when its group passed v48's S1 (frozen file
  `observee-stabilite.json`, digest `EMPREINTE_RESULTAT`): licence, masters, schools passed; BTS failed = its two latest cumuls;
  BUT = « une seule promotion, chiffre provisoire ». S1 is never re-run; a rule change is a new pre-registration. A licence tile
  shows the leavers' figure, the master figure beside it. Aller au bout: licence own (`success` reussite34), else national;
  BUT/BTS/IFSI cohort shares, EFTS/DCG exam rates said as such (`BOUT_NATIONAL`). Codex, PR #236: a licence's figure is the whole
  university's (all disciplines) and a school's the whole level's; a licence's estimate (v13 model, frozen) pools leavers and master graduates (`licence_master`): `portee` says each on the tile and the card; a licence's tile
  carries the leavers' own horizon (`h_licence`), never the minimum pooled with its masters'. v49 (owner « Je t'autorise a recalculer »): a level-C licence reads v13's model refit on its LEAVERS (`e1_licence` at `h_licence`), written once by `scripts/licence_sortants_calcul.py` (`licence-sortants-v49.json`, `EMPREINTE_LICENCE`; accepted, 288 licences, `sortants`); a target with no figure there is not served. L'essentiel on a phone (MB5): « Emploi stable » REPLACES « Métiers visés », order zone, robustesse, admis, emploi; the tile's note drops « publié » (the card keeps it). Red team `redteam_observee.py` (OB1-OB7).
- **No drawn salary, commerce bachelors also on the following diploma (owner 2026-12-18, pre-registration v61).** A salary is
  the formation's own published one (v21 3), else the same type and level's model law with >= 5 published salaries
  (`V61_MIN_SALAIRES`), else NONE (E1 alone, A and B); never the N(1, sd) draw nor another type's law. The salary's veto applies
  only to a published salary. A business-school bachelor (bac + 3 / + 4) is also read « sous condition de poursuite d'études »
  (school's bac + 5 grade master cell, else France's), always said with the diploma read; when it has its own figure BOTH readings
  are shown, never one alone, never compared as one diploma. One run, `scripts/porte_v61_calcul.py` (`porte-v61.json`,
  `EMPREINTE_PORTE_V61`, T3 seed 2030). Without a published salary B reads E1 alone: neither the salary's veto NOR its cap touches
  it (Codex, PR #251; the first run, which capped B, is kept as `porte-v61-code-fautif.json`); a salary T3 withdraws without a
  replacement law leaves none (E1 alone), never the withdrawn one (Codex, PR #251; the rerun was byte-identical); the « suite »
  reads the school's « bac + 5 grade master » cell only (`cellule_bac5_master`), never its plain bac + 5 one (Codex, PR #251; that
  run kept as `porte-v61-code-fautif-2.json`). Red team `redteam_v16.py` VK11.
- **Today's public data, the gate kept open (owner 2026-12-15: « La robustesse doit pouvoir être calculée à partir des données en
  source ouverte et publique disponibles à ce jour », « je souhaiterais que la porte reste ouverte avec un indicateur de
  confiance »; pre-registration v50).** Nothing waits for a future file: the profiles read every promotion published from 2019
  (`fenetres_v50`; the salary threshold unchanged), the classes A and B are recomputed once, the T3 of the day (v46's reading, seed
  2028) is written once by `scripts/porte_v50_calcul.py` (`porte-v50.json`, `EMPREINTE_PORTE_V50`), labelled « mesuré sur des
  données déjà vues ». The gate opens on coverage and T4 alone; A if A passes v46's rule, else B; T3 sets the confidence index
  (overall 90/1 élevée, 85/2 moyenne; per formation 90/1, 70/5, never above the overall one). Later data (InserSup 2025, Dares,
  Céreq, LIFT) are CONTROLS: a failed one lowers the overall index by one level. The published profiles reproduce with MonMaster
  session 2025 (`SESSION_PROFILS_V19`), the session they were written with; the v50 profiles and the laws read today's latest. The
  projection is shown on the method page first; nothing changes for students before the owner sees a mockup. Red team
  `redteam_porte_v50.py` (PV1-PV5).
- **The 2035 projection, pre-registration v51 (owner 2026-12-16: « Fige le 51 et calcule »).** `robustesse_projection.py` (rm51)
  computes ONCE, gate of v50 open (`porte_v50`), warehouse pinned (`ENTREPOT_TAG`/`ENTREPOT_SHA`): families (employment, stock by
  v46 on v47's bridge, tension from v40/v42's 2025 levels, E2) and formations (perspective 2030-2035, E2; unlinked counted by type),
  10,000 draws seed 2027 keyed by group, 4 sensitivities, Sobol (6 groups, « dépendante de la méthode » >= 90 % of 200 resamples).
  Writing precisions committed BEFORE the run are in `PRECISIONS` (a ρ_C law with acceptance < 1e-3 is drawn by inversion: the same
  law). Written by `scripts/projection_v51_calcul.py` (refuses an existing file); digests in `robustesse_projection_gel.py`, the ONLY
  reader the site imports (TR12: never NumPy). The per-formation file is in `.vercelignore`. Method page only (`projection_html`);
  E2 is never « une chance ». Red team `redteam_projection.py` (PJ1-PJ9, 27 mutants).
  v52 (Codex, PR #241): a formation's last campaign is its OWN (MonMaster: its code's latest session, `avec_derniere`), 0 candidates
  from the year after when the source published a later one; the v51 run kept apart (`*-v51-code-fautif.json`, out of the bundle);
  the rerun (`scripts/projection_v52_calcul.py`) may move only `V52_CHAMPS_MOBILES`, else it writes nothing (`ecarts_v52`, PJ8).
  v53: that rerun STOPPED (92,878 differences, all the per-formation `G_sort` of masters absent from the latest session, unnamed);
  v53 adds them for those formations only (`ecarts_v53`, `absents_derniere`); a stopped run is kept apart, never written as the result;
  `scripts/projection_v53_calcul.py`.
- **Links between formations and jobs, pre-registration v54 (owner 2026-12-16: « Figer le 54 »).** Frozen before any projection
  with them. The owner's consolidated table `data/sources/liens-v52-verifies.xlsx` (three reviews, registered
  `liens_formations_metiers_verifies`) is read by exact sheet and column names under five rules: « Oui » keeps the proposed codes;
  « Non » of type « Codes ROME à corriger » / « filtrer les familles par niveau » takes « Codes justes (ROME v3) »; only the row's
  « Familles FAP-2009 cibles » reached by its codes in the Dares table are kept (level rule); equal weight per code (v31), said as a
  limit; « Séparer », replis, « Vérifier le diplôme lu », « pas de consensus » and the « Sans lien » proposals stay WITHOUT link,
  counted (505 formations, 56 proposals; `docs/robustesse/liens-v54-a-reprendre.xlsx`, back as `liens-v54-reprises.xlsx` = a later
  version). The projection is redone ONCE; it stops without writing if a field moves outside v54's list. Method page only.
  Code: `robustesse_liens.py` (`table`, `proposes`, `sans_sortie`, `liens`; every proposed row matched before the warehouse is
  read) and `robustesse_projection.applique_liens_v54` (after υ and the v39 summary): π only where it was empty, DN MADE typed with
  the BPJEPS -> « autre_sans_duree » τ 3, the « Sans lien » preparatory years / établissement diplomas with no source -> τ None.
  A NEW link draws π̃ from its own stream (`_gen_formation(..., v54=True)`, key + `V54_FLUX` 54): the formations linked before
  keep their exact v53 draws (a gamma of shape 0 draws nothing). `scripts/projection_v54_calcul.py` writes
  `demande-offre-projection*-v54.json` (digests in `robustesse_projection_gel`), v53 kept published. Red teams
  `redteam_liens.py` (LI1-LI6) and PJ10. Measured (single run, 2026-12-16): nothing moved outside v54's list, 47 families' stock moved
  (W0Z −3.7 % in 2035), employment / E2 / Sobol unchanged; the method page reads v54 first (`robustesse_projection_gel.stored_v54`).
  v55 (Codex): the per-formation `type` and `par_type` are the classified diploma type (`type_nom` = `f["type"]`), never the
  filière `_type` (which only picks ρ_C); the rerun `scripts/projection_v55_calcul.py` may move only those (`ecarts_v55`); the page
  shows v55, else v54, else v53, with THAT version's digests (`affichee`). The owner's `liens-v54-reprises-final.xlsx` is registered,
  not read: a later version fixes its rules (v56 below).
  v56 (owner 2026-12-16, « Figer le 56 »): that file is READ by `robustesse_liens.reprises` (digest `EMPREINTE_REPRISES`, exact
  sheet and column names, codes found anywhere in a cell) and `liens_v56` (level rule `NIVEAUX_FAP` on the FAP code's fourth
  character, fallback to all families counted, `pi_niveau`); `applique_liens_v56` runs after v54 (π only where empty, refuses a
  key absent or already linked), « Non » without code = « sans sortie » (τ None); new links draw on key + `V56_FLUX` 56. The
  rerun `scripts/projection_v56_calcul.py` may move only `ecarts_v56`'s list; v55 stays published, the page shows v56
  (`affichee`). Measured: 672 linked, 60 without exit, 1 without family, 22,223 of 24,312 linked. Red teams LI7-LI9, PJ12.
  v57/v58 (owner 2026-12-17): the 60 « sans sortie » BORROW an outlook (`emprunts_v57`: MAN → BTS MHR of the same UAI, CUPGE 36350 →
  35541/35543/36346, PPPE 36321/45906 → W0Z), still without exit (no double count); an arrival must be LINKED (v58), not have its own
  exit. Only the 60 rows and « sans lien » counts may move (`ecarts_v57`). Red team PJ13.
  v59 (owner 2026-12-17, live site, model 2027.12-f): `cupge_cpge` (CUPGE « Sciences » → CPGE of its discipline by title) and
  `pppe_professeur_ecoles` (ROME K2106) keep the borrowed confidence, read « réduite » (`VOISIN_REDUITE`): a x 0.8 cut falls under
  the 0.4 floor. Measured 20 CUPGE and 4 PPPE. Red team RF15.

