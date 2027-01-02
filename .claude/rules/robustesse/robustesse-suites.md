---
paths:
  - "suptracker/suptracker/methode_robustesse.py"
---

# Follow-ups of the published model and the LIFT control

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
