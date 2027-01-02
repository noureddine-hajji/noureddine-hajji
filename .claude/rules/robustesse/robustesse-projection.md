---
paths:
  - "suptracker/suptracker/robustesse_projection*.py"
  - "suptracker/suptracker/robustesse_liens.py"
  - "suptracker/scripts/redteam_liens.py"
  - "suptracker/tests/test_liens.py"
  - "suptracker/scripts/redteam_projection.py"
  - "suptracker/tests/test_projection.py"
---

# Projection 2035 and links between formations and jobs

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
