---
paths:
  - "suptracker/suptracker/robustesse.py"
  - "suptracker/suptracker/robustesse_formation.py"
  - "suptracker/suptracker/robustesse_message.py"
  - "suptracker/suptracker/observee.py"
  - "suptracker/suptracker/methode_robustesse.py"
  - "suptracker/suptracker/parcours.py"
  - "suptracker/scripts/redteam_observee.py"
  - "suptracker/tests/test_observee.py"
  - "suptracker/scripts/redteam_porte_v50.py"
  - "suptracker/tests/test_porte_v50.py"
  - "suptracker/scripts/redteam_robustesse.py"
  - "suptracker/tests/test_robustesse.py"
  - "suptracker/scripts/redteam_robustesse_formations.py"
  - "suptracker/tests/test_robustesse_formations.py"
  - "suptracker/scripts/redteam_robustesse_messages.py"
  - "suptracker/tests/test_robustesse_messages.py"
  - "suptracker/scripts/redteam_robustesse_vue.py"
  - "suptracker/tests/test_robustesse_vue.py"
  - "suptracker/scripts/redteam_v16.py"
---

# What the site shows: jobs, formations, messages, observed version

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
