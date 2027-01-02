---
paths:
  - "suptracker/suptracker/robustesse_t1*.py"
  - "suptracker/scripts/redteam_t1.py"
  - "suptracker/scripts/redteam_t1o.py"
  - "suptracker/scripts/redteam_t1p.py"
  - "suptracker/scripts/redteam_t1r.py"
  - "suptracker/scripts/t1r_essai.py"
---

# Backtests T1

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
