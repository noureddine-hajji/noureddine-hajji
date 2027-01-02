---
paths:
  - "suptracker/front/22-reorientation.js"
  - "suptracker/suptracker/reorientation.py"
  - "suptracker/scripts/redteam_adulte.py"
  - "suptracker/tests/test_adulte.py"
  - "suptracker/scripts/redteam_reorientation.py"
  - "suptracker/tests/test_reorientation.py"
  - "suptracker/scripts/redteam_veto_reorientation.py"
  - "suptracker/tests/test_veto_reorientation.py"
  - "suptracker/scripts/redteam_reprise.py"
  - "suptracker/tests/test_reprise.py"
  - "suptracker/suptracker/aide.py"
  - "suptracker/suptracker/aides.py"
  - "suptracker/scripts/aides_fetch.py"
---

# Outside terminale: reorientation, adults

- **Je me réoriente ou je reprends mes études (sprint 21, owner 2026-11-11).** The group outside terminale (reorientation,
  return to studies, other routes) is PUBLISHED by SIES ("autres candidats": `nb_voe_pp_at`, `nb_voe_pc_at`, `prop_tot_at`), used as
  published, never rebuilt from the series (review); none when proposals exceed candidates (58 rows of 2023-2024). "Accès estimé hors
  terminale" = `taux_acces_ens` x (group proposal rate / all proposal rate), capped at 100 and flagged, none below 20 candidates:
  always an ESTIMATION with its counts. NO zone (no mention or series is published for them), NO Plan B, NO "Compléter ma liste",
  the old bac series is not asked. Every read of the bac, specialties or mention goes through `bacProfile()` (null outside terminale);
  an académie picked with no profile is kept apart (`reoAcademie`), never a profile without a bac or a status. Profile `statut` ("terminale" / "reorientation", validated in `vxProfile`): Mon parcours opens
  `#/reorientation`, the summary tile shows the estimate instead of the zone, Mes vœux reads `/api/reorientation/voeux` (codes only,
  no-store, no analytics), the profile bar makes no zone request. The list (latest campaign, SIES formations of a cartographie type,
  never apprenticeship offers) is sorted by the student's académie then name, never by a figure; the académie stays in the browser.
  Red team `redteam_reorientation.py` (E1-E8).
- **Reorientation, completed (audit PR 6, owner 2026-11-24).** Outside terminale (`isReo`) a search card shows the estimated
  access outside terminale through `reoCell` (map layer detail `reo` = `reorientation.latest`, a DETAIL_KEYS entry), never the rates
  per bac, the most represented line or « Indiquez votre profil ». The adults' services are ONE list (`aide.ADULTES`: help page +
  folded card on « Je me réoriente » via `META.reprise`); every link is an official page read by the `suptracker-aides` workflow
  (`ADULTES_TITRES`, its own title) or a link such a page prints (`via`); our words only, never an amount, an age or a condition.
  The hero names « Je me réoriente » in one link (`homeReo`, never a second primary action, not repeated outside terminale).
  Red team `redteam_reprise.py` (RP1-RP8).
- **The adult path, finished (lot 1, PR 12, owner 2026-11-26).** Outside terminale « Y entrer » opens on the estimate (reoCard, its counts under
  it), before the first card and every fold; in terminale it stays folded. Absent from the latest map = `liste.presence` / `liste.absentes` (THE rule of
  « Avant de confirmer »): page warning and search badge « vérifiez qu'elle existe toujours », never « fermée », `/api/carte/absentes` (no
  parameter, public). A « formation continue » fee line gets `fcNote` (our words, no amount, age or condition). IFSI pages quote the official
  parcoursup.gouv.fr sentence on the formation professionnelle continue (`aides.r_ifsi_fpc`, verbatim, one line; the page is in
  data/aides/request.json). parcoursup.gouv.fr refuses robots its HTML pages (403, or a redirect to its sign-in page): never read around it (no archive copy, no other host);
  the owner's browser copy `data/aides/depot/*.html` is read instead (`aides_fetch.depot_answer`, only for its OWN canonical URL, logged `via`
  « depot »); no copy = the item waits in `aides.EN_ATTENTE` (said in the audit, card hidden). Outside terminale the lycée aids are folded, the help page opens on the adults, the share card names a relative or
  adviser. Red team `redteam_adulte.py` (AD1-AD9).
- **Veterinary schools (17.4).** The four écoles nationales vétérinaires (type « Formations des écoles vétérinaires » AND status Public, never a word of the name) show Parcoursup's refusal, its exception and its link there, never an estimate nor a share (`reorientation.VETO`, PR 17.4, `redteam_veto_reorientation.py`); in terminale nothing changes.
