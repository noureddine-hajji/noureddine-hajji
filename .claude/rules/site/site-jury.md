---
paths:
  - "suptracker/front/08-fiche-profils.js"
  - "suptracker/suptracker/jury.py"
  - "suptracker/scripts/redteam_criteres.py"
  - "suptracker/tests/test_criteres.py"
  - "suptracker/scripts/redteam_jury.py"
  - "suptracker/tests/test_jury.py"
  - "suptracker/scripts/browser_nightly.py"
---

# What the jury looks at: grids and ranking criteria on the formation page

- **Ce que regarde le jury (owner, 2026-11-27).** `jury.py`: the five fields of the fiche's grid (`core.fiche_champ` of VERIFIED grids;
  a field not listed = 0 %), FIVE levels each (owner, 2026-11-28; three before: « Très peu / Peu / Moyennement / Beaucoup / Énormément »,
  keys n1..n5 so a stored three-level choice is dropped), cut points MEASURED by one fixed rule (four among 1 and the multiples of 5,
  a cut at 1 = « 0 % », the field not counted, a level of its own; every band >= a twentieth, nearest a fifth each, smallest first;
  never typed), served in `META.jury` (once per warehouse); the
  weights in the layer's BASE (`jury`, the CHAMPS order = app.js `JURY_KEYS`). ONE dropdown, five fieldsets, gradation bars 1-5 (aria-hidden,
  the words written), OR inside a field, AND between, no grid = left out and SAID (dropdown + list, `carteNoGrid`); the card's folded
  block prints the published weights (« la fiche fait foi »). Never a score, a sort or a chance. The search has no robustesse filter nor
  line (v62, `robustesse.md`). Red team `redteam_jury.py` (JU1-JU8).
- **Ranking criteria in the jury tab (owner, 2026-12-19: « Affiche les critères de classement sur la fiche formation (dans
  l'onglet ce que le jury attend) »).** `criteresCard(d.criteres, r.fiche_url)` after the grid and before the report
  (`grHtml + crHtml + repHtml`; `jury_tab.kind` « criteres » when it is alone); the student's bac first (`crPick`: général, own
  techno series else another techno one, pro, else « Tous les candidats »), the others in a `select[data-cr-classe]` (>= 44 px,
  `bindCriteres`). Coefficients « X sur Y » with a bar, never a percentage; subjects folded with their source; the specialty
  marked by its FULL name only (`crNorm` keeps « spécialité »: « Mathématiques » is any pupil's); « être classé ne veut pas dire
  recevoir une proposition »; the fiche link https only; « la fiche Parcoursup fait foi ». Red team `redteam_criteres.py`
  CR6 (Node), CR7 (browser, in `browser_nightly.SUITE`), CR9 (mutants).
