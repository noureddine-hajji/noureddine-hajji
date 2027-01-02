---
paths:
  - "suptracker/suptracker/robustesse_demande*.py"
  - "suptracker/suptracker/robustesse_concours.py"
  - "suptracker/suptracker/robustesse_barriere.py"
  - "suptracker/scripts/redteam_barriere.py"
  - "suptracker/tests/test_barriere.py"
  - "suptracker/scripts/redteam_demande_offre.py"
  - "suptracker/tests/test_demande_offre.py"
  - "suptracker/scripts/redteam_stock_lisse.py"
  - "suptracker/tests/test_stock_lisse.py"
  - "suptracker/scripts/redteam_tension_concours.py"
  - "suptracker/tests/test_tension_concours.py"
  - "suptracker/scripts/redteam_tension_niveau.py"
  - "suptracker/tests/test_tension_niveau.py"
---

# Demand, supply, tension, concours, stock (v27 to v47)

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
