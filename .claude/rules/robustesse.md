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
  - "suptracker/scripts/redteam_stock_lisse.py"
  - "suptracker/tests/test_stock_lisse.py"
  - "suptracker/scripts/redteam_tension_concours.py"
  - "suptracker/tests/test_tension_concours.py"
  - "suptracker/scripts/redteam_tension_niveau.py"
  - "suptracker/tests/test_tension_niveau.py"
  - "suptracker/scripts/redteam_liens.py"
  - "suptracker/tests/test_liens.py"
  - "suptracker/scripts/redteam_projection.py"
  - "suptracker/tests/test_projection.py"
  - "suptracker/suptracker/parcours.py"
---

# Robustesse rules: the index

Robustesse 2035 and the frozen pre-registrations. The rules are in `.claude/rules/robustesse/`, word for word, one file per subject; a file loads by itself
when Claude reads or edits the code it is about.

Before changing a function, a module or a sentence a student reads: `grep -rn "<its name>" .claude/rules .claude/decisions.md`, and read the whole
rule found. A file opened with the shell loads nothing: open the subject's file below yourself.

| File | Subject |
|---|---|
| `robustesse-publiee.md` | What the site shows: jobs, formations, messages, observed version |
| `robustesse-suites.md` | Follow-ups of the published model and the LIFT control |
| `robustesse-ombre.md` | Shadow models: phase 1, rule 3.8, socle, ladders, T4, v4, v8, v16 |
| `robustesse-backtests.md` | Backtests T1 |
| `robustesse-demande-offre.md` | Demand, supply, tension, concours, stock (v27 to v47) |
| `robustesse-projection.md` | Projection 2035 and links between formations and jobs |
